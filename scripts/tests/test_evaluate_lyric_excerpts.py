import unittest

from scripts.evaluate_lyric_excerpts import compare_excerpts


class LyricExcerptEvaluationTests(unittest.TestCase):
    def setUp(self):
        self.reference = {'schema': 'krk.lyric-excerpts/v1', 'recording_sha256': 'a' * 64,
                          'reviewed': True, 'independent': True, 'reviewer': 'fixture', 'duration': 5,
                          'excerpts': [{'start': 0, 'end': 2, 'kind': 'ja', 'text': '林檎', 'alternatives': ['りんご']},
                                       {'start': 2, 'end': 4, 'kind': 'instrumental'}]}
        self.prediction = {'recording_sha256': 'a' * 64, 'segments': [
            {'start': .5, 'end': 1.5, 'text': 'りんご', 'words': [
                {'start': .6, 'end': 1.2, 'text': 'りんご'}]},
            {'start': 2.5, 'end': 3.5, 'text': 'fake'},
        ]}

    def test_distinguishes_reviewed_spellings_and_instrumental_insertions(self):
        report = compare_excerpts(self.prediction, self.reference)
        self.assertGreater(report['categories']['ja']['strict_cer'], 0)
        self.assertEqual(report['categories']['ja']['reviewed_variant_cer'], 0)
        self.assertEqual(report['categories']['instrumental']['emitted_characters'], 4)
        self.assertIsNone(report['categories']['instrumental']['strict_cer'])
        self.assertEqual(report['segment_timestamp_fallbacks'], 1)

    def test_rejects_unreviewed_or_wrong_recording(self):
        for changes in ({'independent': False}, {'reviewed': False}, {'recording_sha256': 'b' * 64}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                compare_excerpts(self.prediction, {**self.reference, **changes})
