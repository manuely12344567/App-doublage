import contextlib
import io
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
import wave

from engine.asr_file import main, read_pcm_wav, transcribe_file


class FakeModel:
    def __init__(self):
        self.call = None

    def transcribe(self, samples, **kwargs):
        self.call = (samples, kwargs)
        return iter([SimpleNamespace(start=0.0, end=0.02, text=" Bonjour ")]), SimpleNamespace(language="fr")


class ASRTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "sample.wav"

    def wav(self, rate=16000, channels=1, data=b'\0\0' * 320):
        with wave.open(str(self.path), 'wb') as f:
            f.setnchannels(channels)
            f.setsampwidth(2)
            f.setframerate(rate)
            f.writeframes(data)

    def test_read_valid(self):
        self.wav()
        pcm, seconds = read_pcm_wav(self.path)
        self.assertEqual(len(pcm), 640)
        self.assertEqual(seconds, 0.02)

    def test_reject_wrong_sample_rate(self):
        self.wav(rate=48000)
        with self.assertRaisesRegex(ValueError, '16 kHz'):
            read_pcm_wav(self.path)

    def test_reject_empty(self):
        self.wav(data=b'')
        with self.assertRaises(ValueError):
            read_pcm_wav(self.path)

    def test_reject_truncated(self):
        self.wav()
        self.path.write_bytes(self.path.read_bytes()[:-4])
        with self.assertRaisesRegex(ValueError, 'tronqué'):
            read_pcm_wav(self.path)

    def test_transcription_and_vad_settings(self):
        self.wav()
        model = FakeModel()
        result = transcribe_file(self.path, model, 'fr')
        self.assertEqual(result['segments'][0]['text'], 'Bonjour')
        self.assertEqual(result['segments'][0]['start_seconds'], 0)
        self.assertEqual(result['audio_seconds'], .02)
        self.assertTrue(model.call[1]['vad_filter'])
        self.assertEqual(model.call[1]['language'], 'fr')
        self.assertEqual(len(model.call[0]), 320)

    def test_reject_unsupported_language(self):
        self.wav()
        with self.assertRaises(ValueError):
            transcribe_file(self.path, FakeModel(), 'de')

    def test_missing_model_does_not_download(self):
        self.wav()
        with contextlib.redirect_stderr(io.StringIO()) as output:
            result = main([str(self.path), '--model', str(self.path.parent / 'absent'), '--language', 'en'])
        self.assertEqual(result, 1)
        self.assertIn('aucun téléchargement', output.getvalue())


if __name__ == '__main__':
    unittest.main()
