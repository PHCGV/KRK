"""Product timeline v2 consumes observations and never invents gap timings."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'experiments/stage-1'))
sys.path.insert(0, str(ROOT / 'workers'))

from krk_lab.worker import align_observed


class ObservedTimelineWorkerTests(unittest.TestCase):
    def test_leading_asr_gap_is_not_filled_with_reference_text(self):
        asr = {
            'text': 'second line third line',
            'segments': [
                {'start': 30.0, 'end': 33.0, 'text': 'second line'},
                {'start': 40.0, 'end': 43.0, 'text': 'third line'},
            ],
        }

        result = align_observed(asr, 'first line\nsecond line\nthird line', 'en', 60.0)

        self.assertEqual(result['known_text_placement'], 'observed-asr-lines-v2')
        self.assertFalse(result['alignment']['synthetic_timing'])
        self.assertIsNone(result['lyrics_lines'][0]['start'])
        self.assertEqual((result['lyrics_lines'][1]['start'], result['lyrics_lines'][1]['end']), (30.0, 33.0))
        self.assertEqual((result['lyrics_lines'][2]['start'], result['lyrics_lines'][2]['end']), (40.0, 43.0))
        self.assertEqual([word['start'] for word in result['words']], [30.0, 40.0])

    def test_unobserved_repeated_line_is_not_duplicated(self):
        asr = {'segments': [{'start': 12.0, 'end': 15.0, 'text': 'we follow the morning light'}],
               'text': 'we follow the morning light'}

        result = align_observed(asr,
                                'The first verse\nWe follow the morning light\nThe last verse\n'
                                'We follow the morning light', 'en', 60.0)

        self.assertEqual(result['metrics']['aligned_line_count'], 0)
        self.assertTrue(all(line['status'] == 'unmatched' for line in result['lyrics_lines']))
        self.assertEqual(result['words'], [])

    def test_without_known_text_keeps_observed_segments_as_units(self):
        asr = {'segments': [{'start': 5.0, 'end': 7.0, 'text': 'automatic phrase'}],
               'text': 'automatic phrase'}

        result = align_observed(asr, None, 'en', 20.0)

        self.assertEqual(result['alignment']['source'], 'automatic-transcription')
        self.assertEqual(result['words'][0]['timing_scope'], 'observed-segment')
        self.assertEqual((result['words'][0]['start'], result['words'][0]['end']), (5.0, 7.0))


if __name__ == '__main__':
    unittest.main()
