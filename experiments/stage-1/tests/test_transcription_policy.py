import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from krk_lab.worker import transcribe


class TranscriptionPolicyTests(unittest.TestCase):
    def run_transcription(self, settings):
        # The model boundary reproduces Whisper's no-speech rejection of singing.
        class Model:
            def __init__(self, *args, **kwargs):
                pass

            def transcribe(self, audio, **options):
                segment = SimpleNamespace(start=4.6, end=29.8, text='test singing',
                                          avg_logprob=-1.1, no_speech_prob=.95,
                                          words=[SimpleNamespace(start=4.6, end=8.2,
                                                                 word='test', probability=.8)])
                rejected = options.get('no_speech_threshold', .6) is not None
                return iter([] if rejected else [segment]), SimpleNamespace(language='en', language_probability=1)

        with tempfile.TemporaryDirectory() as folder:
            Path(folder, 'model').mkdir()
            job = {'audio': 'unused.wav', 'language': 'en', 'model_root': folder,
                   'config': {'models': {'transcription': 'model'}, 'threads': 1,
                              'transcription': settings}}
            with patch.dict('sys.modules', {'faster_whisper': SimpleNamespace(WhisperModel=Model)}):
                return transcribe(job)

    def test_opt_in_singing_policy_does_not_silently_drop_high_no_speech_window(self):
        result = self.run_transcription({'no_speech_threshold': None})
        self.assertEqual(result['segments'][0]['start'], 4.6)
        self.assertEqual(result['metrics']['transcript_mean_no_speech'], .95)
        self.assertIsNone(result['decoding']['no_speech_threshold'])
        self.assertEqual(result['segments'][0]['words'][0]['text'], 'test')
        self.assertEqual(result['segments'][0]['words'][0]['start'], 4.6)

    def test_default_remains_conservative(self):
        self.assertEqual(self.run_transcription({})['segments'], [])

    def test_rejects_invalid_thresholds(self):
        for value in [-.1, 1.1, float('nan'), True, 'off']:
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.run_transcription({'no_speech_threshold': value})
