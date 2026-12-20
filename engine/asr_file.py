"""Offline ASR benchmark for 16 kHz mono PCM WAV files.

This initial prototype transcribes a complete file, not a live stream. Model
files must already exist locally; the command does not download models.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import sys
import time
import wave

MAX_AUDIO_SECONDS = 600
SAMPLE_RATE = 16000


def read_pcm_wav(path: Path) -> tuple[bytes, float]:
    """Validate and read a short, uncompressed 16 kHz mono 16-bit WAV."""
    try:
        with wave.open(str(path), "rb") as audio:
            if (audio.getnchannels(), audio.getsampwidth(), audio.getframerate(), audio.getcomptype()) != (1, 2, SAMPLE_RATE, "NONE"):
                raise ValueError("Le fichier doit être un WAV PCM 16 bits, mono, 16 kHz non compressé.")
            frames = audio.getnframes()
            if not 0 < frames <= MAX_AUDIO_SECONDS * SAMPLE_RATE:
                raise ValueError(f"La durée doit être comprise entre 0 et {MAX_AUDIO_SECONDS} secondes.")
            pcm = audio.readframes(frames)
            if len(pcm) != frames * 2:
                raise ValueError("Fichier WAV tronqué.")
            return pcm, frames / SAMPLE_RATE
    except (wave.Error, EOFError) as exc:
        raise ValueError("Fichier WAV invalide ou tronqué.") from exc


def transcribe_file(path: Path, model, language: str) -> dict:
    """Transcribe with an injected faster-whisper-compatible model."""
    import numpy as np

    if language not in ("en", "fr"):
        raise ValueError("Langue source attendue : en ou fr.")
    pcm, duration = read_pcm_wav(path)
    samples = np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768.0
    started = time.perf_counter()
    segments, info = model.transcribe(samples, language=language, vad_filter=True, beam_size=1)
    results = []
    # faster-whisper performs inference while its segment iterator is consumed.
    for segment in segments:
        start, end = float(segment.start), float(segment.end)
        if not math.isfinite(start) or not math.isfinite(end) or start < 0 or end < start:
            raise ValueError("Horodatage de segment invalide renvoyé par le modèle.")
        results.append({"start_seconds": start, "end_seconds": end, "text": segment.text.strip()})
    elapsed = time.perf_counter() - started
    return {"schema_version": 1, "language": language, "detected_language": getattr(info, "language", None),
            "audio_seconds": round(duration, 3), "inference_seconds": round(elapsed, 3),
            "real_time_factor": round(elapsed / duration, 3), "segments": results}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wav", type=Path, help="Fichier WAV local : PCM 16 bits, mono, 16 kHz")
    parser.add_argument("--model", type=Path, required=True, help="Dossier d'un modèle CTranslate2 déjà présent localement")
    parser.add_argument("--language", choices=("en", "fr"), required=True)
    args = parser.parse_args(argv)
    try:
        if not args.model.is_dir():
            raise ValueError("Le dossier du modèle local est introuvable ; aucun téléchargement automatique n'est effectué.")
        # Validate audio before loading the potentially large model.
        read_pcm_wav(args.wav)
        from faster_whisper import WhisperModel
        model = WhisperModel(str(args.model.resolve()), device="cpu", compute_type="int8", local_files_only=True)
        result = transcribe_file(args.wav, model, args.language)
        print(json.dumps(result, ensure_ascii=False))
        return 0
    except (ValueError, OSError, ImportError, RuntimeError) as exc:
        print(f"Erreur : {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
