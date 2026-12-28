import unittest

import numpy as np
from guide_reference import RATE, align, extract


class Guide(unittest.TestCase):
    def test_synth_tone_with_silent_edges(self):
        t = np.arange(RATE // 2) / RATE
        y = sum(np.sin(2 * np.pi * 440 * k * t) for k in (2, 4, 6))
        result = extract(np.pad(y, RATE), 0, 0.2)
        self.assertEqual([n["pitch_midi_float"] for n in result], [69])
        self.assertAlmostEqual(result[0]["start"], 0.8, delta=0.06)
        self.assertAlmostEqual(result[0]["end"], 1.3, delta=0.06)

    def test_short_excerpt_is_not_an_alignment(self):
        with self.assertRaises(ValueError):
            align(np.zeros(RATE), np.zeros(RATE))
