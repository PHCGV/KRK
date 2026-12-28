import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from krk_lab.lyric_windows import decode_lyric_windows, windows_from_energy


class LyricWindowTests(unittest.TestCase):
    def test_keeps_short_gaps_but_excludes_long_silence(self):
        envelope = [0.] * 1000
        for start, end in [(100, 150), (200, 260), (500, 600)]:
            envelope[start:end] = [1.] * (end - start)
        self.assertEqual(windows_from_energy(envelope, 160000), [(12800, 44800), (76800, 99200)])

    def test_empty_audio_and_nonfinite_envelope_emit_no_windows(self):
        self.assertEqual(windows_from_energy([], 0), [])
        self.assertEqual(windows_from_energy([0., float('nan')] * 100, 32000), [])

    def test_same_windows_keep_language_and_time_choices_explicit(self):
        calls = []

        def decode(audio, language, threshold):
            calls.append((list(audio), language, threshold))
            return [{'start': .05, 'end': .1, 'text': 'phrase',
                     'words': [{'start': .05, 'end': .09, 'text': 'phrase'}]}], SimpleNamespace(
                         language=language or 'en', language_probability=.8)

        windows = [(1600, 3200)]
        segments, languages = decode_lyric_windows(decode, range(3200), windows, None, .6)
        self.assertEqual([(s['start'], s['end'], s['language']) for s in segments], [(.15, .2, 'en')])
        self.assertEqual(segments[0]['words'][0]['start'], .15)
        self.assertEqual(languages, [{'start': .1, 'end': .2, 'language': 'en', 'probability': .8}])
        decode_lyric_windows(decode, range(3200), windows, 'ja', .6)
        self.assertEqual([c[1:] for c in calls], [(None, .6), ('ja', .6)])
        self.assertEqual(calls[0][0], calls[1][0])

    def test_experimental_worker_uses_vocals_to_cut_original_audio(self):
        from krk_lab.worker import transcribe

        vocals, original = range(4800), range(10000, 14800)
        settings_seen = []

        class Model:
            def __init__(self, *_, **__):
                pass

            def transcribe(self, audio, **settings):
                settings_seen.append(settings)
                captured_audio.append(audio)
                segment = SimpleNamespace(start=.01, end=.09, text='phrase', avg_logprob=-.4,
                                          no_speech_prob=.01, words=[])
                return iter([segment]), SimpleNamespace(language='en', language_probability=.8)

        captured_audio = []
        modules = {'faster_whisper': SimpleNamespace(WhisperModel=Model),
                   'faster_whisper.audio': SimpleNamespace(decode_audio={'mix.wav': original, 'vocals.wav': vocals}.__getitem__)}
        with TemporaryDirectory() as root:
            Path(root, 'small').mkdir()
            job = {'audio': 'mix.wav', 'vocal_audio': 'vocals.wav', 'audio_source': 'original',
                   'language': 'ja', 'model_root': root, 'config': {'threads': 1, 'models': {'transcription': 'small'},
                       'transcription': {'segmentation': 'vocal-rms', 'language_mode': 'window-auto'}}}
            with patch.dict('sys.modules', modules), patch('krk_lab.lyric_windows.rms_windows',
                                                           return_value=[(1600, 3200)]) as windows:
                result = transcribe(job)

        windows.assert_called_once_with(vocals)
        self.assertEqual(captured_audio, [original[1600:3200]])
        self.assertIsNone(settings_seen[0]['language'])
        self.assertEqual(settings_seen[0]['temperature'], 0.)
        self.assertEqual(result['detected_language'], 'ja')
        self.assertEqual(result['segments'][0]['language'], 'en')
        self.assertEqual(result['segments'][0]['start'], .11)
