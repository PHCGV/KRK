import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from krk_lab.lyrics_recovery import add_observations, missing_windows


class LyricsRecoveryTests(unittest.TestCase):
    def test_worker_runs_small_recovery_and_turbo_only_on_remaining_voice(self):
        from krk_lab.worker import transcribe

        calls = []

        class Model:
            def __init__(self, path, **_):
                self.name = Path(path).name

            def transcribe(self, audio, **settings):
                calls.append((self.name, len(audio) if not isinstance(audio, str) else audio,
                              settings['no_speech_threshold']))
                info = SimpleNamespace(language='en', language_probability=.9)
                if len(calls) == 3:
                    return iter([]), info
                phrase = ('start', 'small recovery', 'unused', 'turbo recovery')[len(calls) - 1]
                word = SimpleNamespace(start=.2, end=1.6, word=phrase, probability=.9)
                return iter([SimpleNamespace(start=.2, end=1.6, text=phrase, avg_logprob=-.4,
                                             no_speech_prob=.2, words=[word])]), info

        voice = [{'start': 32000, 'end': 64000}, {'start': 96000, 'end': 128000}]
        modules = {'faster_whisper': SimpleNamespace(WhisperModel=Model),
                   'faster_whisper.vad': SimpleNamespace(get_speech_timestamps=lambda *_, **__: voice)}
        with TemporaryDirectory() as root:
            Path(root, 'small').mkdir()
            turbo = Path(root, 'faster-whisper-large-v3-turbo')
            turbo.mkdir()
            (turbo / 'model.bin').touch()
            job = {'audio': 'fixture.wav', 'language': 'en', 'model_root': root, 'audio_source': 'vocals',
                   'recover_lyrics': True, 'config': {'models': {'transcription': 'small'}, 'threads': 1}}
            with patch.dict('sys.modules', modules), patch('krk_lab.worker.audio_array', return_value=range(128000)):
                result = transcribe(job)

        self.assertEqual(calls[:3], [('small', 'fixture.wav', .6), ('small', 32000, None), ('small', 32000, None)])
        self.assertTrue(all(call[0] == 'faster-whisper-large-v3-turbo' for call in calls[3:]))
        self.assertEqual([segment['start'] for segment in result['segments'][:2]], [.2, 2.2])
        self.assertEqual(result['segments'][-1]['words'][0]['start'], 6.2)
        self.assertEqual(result['segments'][-1]['observation_pass'], 'turbo-recovery')

    def test_skips_covered_voice_and_bounds_uncovered_voice(self):
        voice = [{'start': 0, 'end': 32000}, {'start': 64000, 'end': 96000}]
        existing = [{'start': 0, 'end': 2, 'text': 'already present'}]
        self.assertEqual(missing_windows(voice, existing), [(4.0, 6.0)])

    def test_recovery_keeps_base_and_rejects_overlap_and_weak_text(self):
        base = [{'start': 0, 'end': 1, 'text': 'base'}]
        candidates = [
            {'start': 0.6, 'end': 1.1, 'text': 'base again', 'avg_logprob': -.2},
            {'start': 2, 'end': 3, 'text': 'uncertain', 'avg_logprob': -2},
            {'start': 4, 'end': 5, 'text': 'new', 'avg_logprob': -.3},
        ]
        result = add_observations(base, candidates, [(0, 5)], 'small-recovery')
        self.assertEqual([segment['text'] for segment in result], ['base', 'new'])
        self.assertEqual(result[-1]['observation_pass'], 'small-recovery')

    def test_turbo_preserves_weak_spans_until_a_candidate_covers_them(self):
        base = [{'start': 0, 'end': 1, 'text': 'weak', 'avg_logprob': -1.5}]
        partial = {'start': 0, 'end': .5, 'text': 'partial', 'avg_logprob': -.2}
        complete = {**partial, 'end': .9, 'text': 'complete'}
        result = add_observations(base, [partial], [(0, 1)], 'turbo', replace_weak=True)
        self.assertEqual(result, base)
        result = add_observations(base, [complete], [(0, 1)], 'turbo', replace_weak=True)
        self.assertEqual(result, [{**complete, 'observation_pass': 'turbo'}])

    def test_exact_reference_requires_authorization(self):
        from preparation import acoustic_reference_allowed
        job = {'source_sha256': 'exact', 'audio_source': 'vocals'}
        self.assertTrue(acoustic_reference_allowed(job, {'manifest': {
            'source_sha256': 'exact', 'authorized': True}}))
        self.assertFalse(acoustic_reference_allowed(job, {'manifest': {
            'source_sha256': 'wrong', 'authorized': True}}))
        self.assertFalse(acoustic_reference_allowed(job, {'manifest': {
            'source_sha256': 'exact', 'authorized': False}}))

    def test_mixed_line_needs_ordered_acoustic_evidence_in_both_languages(self):
        from krk_lab.acoustic_lyrics import recover_lines
        from krk_lab.worker import align_observed

        asr = {'text': 'a completely different line', 'segments': [
            {'start': 7, 'end': 9, 'text': 'a completely different line'},
        ]}
        def evidence(language, requests):
            self.assertEqual([(r.text, r.start, r.end) for r in requests],
                             [('あい' if language == 'ja' else 'bright', 0, 7)])
            return [(1, 2, .8) if language == 'ja' else (2.5, 4, .9)]

        def recover(lines, duration):
            return recover_lines(lines, duration, evidence)

        result = align_observed(asr, 'あい Bright\na completely different line', 'ja', 11,
                                recover_acoustic=recover)
        recovered = result['lyrics_lines'][0]
        self.assertEqual((recovered['surface'], recovered['start'], recovered['end']), ('あい Bright', 1, 4))
        self.assertEqual(result['words'][0]['source'], 'acoustic-ctc')
        self.assertTrue(all(token['start'] is None for token in recovered['tokens']))
        self.assertEqual(result['metrics']['timing_measurement'], 'unverified')

        for bad in [None, (0.5, 1.5, .9), (2.5, 4, .1)]:
            rejected = align_observed(asr, 'あい Bright\na completely different line', 'ja', 11,
                recover_acoustic=lambda lines, duration: recover_lines(lines, duration,
                    lambda language, _: [(1, 2, .8) if language == 'ja' else bad]))
            self.assertIsNone(rejected['lyrics_lines'][0]['start'])
