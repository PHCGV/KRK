import unittest
import numpy as np
from compare_note_reference import measure, compare_cover


class Comparison(unittest.TestCase):
    def test_split_cannot_double_count(self):
        ref = np.array([[0.0, 1.0, 60]])
        got = measure(ref, np.array([[0, 0.5, 60], [0.5, 1, 60]]))
        self.assertEqual(got["onset_pitch"]["hits"], 1)
        self.assertEqual(got["including_offset"]["hits"], 0)
        self.assertEqual(got["potential_splits"], 1)

    def test_cover_with_transposition_and_drift(self):
        ref = np.array(
            [
                [i, i + 0.5, n]
                for i, n in enumerate([60, 61, 62, 62, 62, 62, 65, 66, 68, 63, 60])
            ]
        )
        got = compare_cover(ref, ref * np.array([1.04, 1.04, 1]) + [0.4, 0.4, 2])
        self.assertEqual(got["transpose"], 2)
        self.assertEqual(got["matched_reference_fraction"], 1)
