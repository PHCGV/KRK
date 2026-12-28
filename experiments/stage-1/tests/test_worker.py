import unittest

from krk_lab.evaluation import validate_prediction
from krk_lab.worker import alignment_segments, restore_word_time


class WorkerTimelineTests(unittest.TestCase):
    def test_known_lyrics_cover_an_asr_leading_gap(self):
        windows = alignment_segments(
            {'segments': [{'start': 30.24, 'end': 35, 'text': 'detected'}]},
            'あ' * 100, 'ja', 30, total_duration=60)
        self.assertEqual(windows[0]['start'], 0)
        self.assertGreater(windows[0]['end'], 0)
        self.assertEqual(''.join(window['text'] for window in windows), 'あ' * 100)

    def test_adjacent_windows_do_not_reverse_equal_times_by_float_rounding(self):
        first = restore_word_time({'word': 'a', 'start': .02, 'end': .04, 'score': .8}, 93.78)
        second = restore_word_time({'word': 'b', 'start': 0, 'end': .5, 'score': .8}, 93.8)
        self.assertEqual(first['start'], second['start'])
        validate_prediction({'words': [first, second]}, 180)
        self.assertEqual(first['start'], 93.8)
        self.assertEqual(first['end'], 93.82)

    def test_real_time_reversal_is_not_hidden(self):
        words = [restore_word_time({'word': 'a', 'start': 1, 'end': 2}, 0),
                 restore_word_time({'word': 'b', 'start': .9, 'end': 1}, 0)]
        with self.assertRaises(ValueError):
            validate_prediction({'words': words}, 3)
