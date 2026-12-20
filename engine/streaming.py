"""Experimental bounded PCM streaming transcription with local agreement.

Reads raw signed 16-bit little-endian mono PCM at 16 kHz from stdin. A local
CTranslate2 Whisper model is required. JSON messages are written to stdout.
This is not a real-time performance guarantee or a translation pipeline.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

SAMPLE_RATE = 16000
BYTES_PER_SAMPLE = 2
MAX_BUFFER_SECONDS = 20
DEFAULT_INTERVAL_SECONDS = 1


class LocalAgreement:
    """Confirm the common word prefix of two successive hypotheses.

    Confirmed words are never revised. A disagreement with already committed
    words is flagged instead of silently emitting contradictory text.
    """
    def __init__(self):
        self.previous: list[str] | None = None
        self.committed: list[str] = []

    def update(self, text: str) -> dict:
        words = text.split()
        conflict = words[:len(self.committed)] != self.committed
        if conflict:
            self.previous = None
            return {"stable_delta": "", "stable": " ".join(self.committed),
                    "partial": "", "conflict": True}
        shared = 0
        if self.previous is not None:
            for a, b in zip(self.previous, words):
                if a != b:
                    break
                shared += 1
        end = max(len(self.committed), shared)
        delta = words[len(self.committed):end]
        self.committed.extend(delta)
        self.previous = words
        return {"stable_delta": " ".join(delta), "stable": " ".join(self.committed),
                "partial": " ".join(words[len(self.committed):]), "conflict": False}


class StreamingASR:
    """Buffer PCM and periodically transcribe; memory is explicitly bounded.

    The transcriber accepts raw PCM bytes and returns a hypothesis string.
    At the buffer limit, a final hypothesis closes the current window. It can
    cut a word at the boundary; no overlap or speaker separation is provided.
    """
    def __init__(self, transcriber, emit, interval_seconds=DEFAULT_INTERVAL_SECONDS,
                 max_seconds=MAX_BUFFER_SECONDS):
        if not isinstance(interval_seconds, int) or not isinstance(max_seconds, int) or not 1 <= interval_seconds <= max_seconds <= MAX_BUFFER_SECONDS:
            raise ValueError("Intervalle ou durée maximale invalide.")
        self.transcriber, self.emit = transcriber, emit
        self.interval = interval_seconds * SAMPLE_RATE * BYTES_PER_SAMPLE
        self.limit = max_seconds * SAMPLE_RATE * BYTES_PER_SAMPLE
        self.buffer = bytearray()
        self.agreement = LocalAgreement()
        self.since_pass = 0
        self.window_index = 0
        self.total_bytes = 0
        self.last_hypothesis: str | None = None
        self.last_state: dict | None = None

    def feed(self, data: bytes) -> None:
        if len(data) % 2:
            raise ValueError("Trame PCM incomplète : nombre d'octets impair.")
        position = 0
        while position < len(data):
            take = min(len(data) - position, self.interval - self.since_pass,
                       self.limit - len(self.buffer))
            self.buffer.extend(data[position:position + take])
            self.since_pass += take
            self.total_bytes += take
            position += take
            if self.since_pass == self.interval or len(self.buffer) == self.limit:
                self._run(final=len(self.buffer) == self.limit)

    def finish(self) -> None:
        if self.buffer:
            self._run(final=True)

    def _run(self, final: bool) -> None:
        if final and self.since_pass == 0 and self.last_hypothesis is not None:
            # Closing an unchanged buffer is not a second independent pass.
            hypothesis = self.last_hypothesis
            state = {**self.last_state, "stable_delta": ""}
        else:
            hypothesis = self.transcriber(bytes(self.buffer))
            if not isinstance(hypothesis, str):
                raise ValueError("La transcription doit être une chaîne de caractères.")
            state = self.agreement.update(hypothesis)
            self.last_hypothesis, self.last_state = hypothesis, state
        event = {"type": "transcript.final" if final else "transcript.partial",
                 "window": self.window_index,
                 "audio_seconds": round(self.total_bytes / (SAMPLE_RATE * BYTES_PER_SAMPLE), 3),
                 **state}
        if final:
            # Final text can differ from committed words. Surface this explicitly;
            # downstream consumers must not mistake a revision for stable output.
            event["text"] = hypothesis
        self.emit(event)
        self.since_pass = 0
        if final:
            self.buffer.clear()
            self.agreement = LocalAgreement()
            self.last_hypothesis = None
            self.last_state = None
            self.window_index += 1


def make_transcriber(model, language: str):
    import numpy as np

    def transcribe(pcm: bytes) -> str:
        samples = np.frombuffer(pcm, dtype='<i2').astype(np.float32) / 32768.0
        segments, _ = model.transcribe(samples, language=language, vad_filter=True, beam_size=1,
                                       condition_on_previous_text=False)
        return ' '.join(segment.text.strip() for segment in segments if segment.text.strip())
    return transcribe


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model', type=Path, required=True, help='Dossier local du modèle CTranslate2')
    parser.add_argument('--language', choices=('en', 'fr'), required=True)
    parser.add_argument('--interval', type=int, default=DEFAULT_INTERVAL_SECONDS,
                        help='Secondes audio entre deux passes (1 à 20)')
    args = parser.parse_args(argv)
    try:
        if not args.model.is_dir():
            raise ValueError('Dossier du modèle local introuvable ; aucun téléchargement automatique.')
        if not 1 <= args.interval <= MAX_BUFFER_SECONDS:
            raise ValueError('Intervalle attendu entre 1 et 20 secondes.')
        from faster_whisper import WhisperModel
        model = WhisperModel(str(args.model.resolve()), device='cpu', compute_type='int8', local_files_only=True)
        def emit(message):
            print(json.dumps(message, ensure_ascii=False), flush=True)
        runner = StreamingASR(make_transcriber(model, args.language), emit, args.interval)
        # Read fixed-size chunks without assuming one pipe read equals one frame.
        pending = b''
        while True:
            chunk = sys.stdin.buffer.read(640)
            if not chunk:
                break
            pending += chunk
            even = len(pending) & ~1
            if even:
                runner.feed(pending[:even])
                pending = pending[even:]
        if pending:
            raise ValueError('Flux terminé sur un échantillon PCM incomplet.')
        runner.finish()
        return 0
    except (ValueError, OSError, ImportError, RuntimeError) as exc:
        print(f'Erreur : {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
