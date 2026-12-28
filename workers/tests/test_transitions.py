import unittest

import numpy as np
from transitions import review_transitions


class TransitionTests(unittest.TestCase):
    def setUp(self):
        self.signal = np.random.default_rng(7).normal(0, 0.03, 16000)
        self.frames = [
            {"t": i / 100, "confidence": 0.1, "f0": None} for i in range(100)
        ]
        self.tokens = [{"start": 0.1, "end": 0.36}, {"start": 0.56, "end": 0.8}]
        self.notes = [
            {"start": 0.1, "end": 0.3, "eligibility": "eligible"},
            {"start": 0.6, "end": 0.8, "eligibility": "eligible"},
        ]

    def review(self):
        return review_transitions(
            [[0.3, 0.6]],
            self.notes,
            [{"tokens": self.tokens}],
            self.frames,
            self.frames,
            self.signal,
            self.signal,
            [],
        )

    def test_bracketed_noisy_transition_and_missing_data(self):
        self.assertEqual(len(self.review()), 1)
        self.frames[34:48] = []
        self.assertFalse(self.review())

    def test_missing_syllable_remains_open(self):
        self.tokens.append({"start": 0.37, "end": 0.55})
        self.assertFalse(self.review())

    def test_periodic_vowel_without_tracker_stays_open(self):
        self.signal[6000:8400] = 0.1 * np.sin(2 * np.pi * 240 * np.arange(2400) / 16000)
        self.assertFalse(self.review())

    def test_short_tonal_evidence_inside_a_token_is_not_a_break(self):
        for p in self.frames[30:36]:
            p.update(confidence=0.9, f0=220)
        self.assertFalse(self.review())

    def test_unbounded_or_empty_audio_stays_open(self):
        self.signal[:] = 0
        self.assertFalse(self.review())
        self.setUp()
        self.notes.pop()
        self.assertFalse(self.review())

    def test_release_and_next_pickup_are_separate_observations(self):
        self.notes[0]["midi"] = 57
        for p in self.frames[30:35] + self.frames[59:60]:
            p.update(confidence=0.9, f0=220)
        self.frames[59]["f0"] = 300
        # Use Swift's clock (16 ms) separately from the witness (10 ms).
        swift = [{"t": i * 0.016, "confidence": 0.1, "f0": None} for i in range(63)]
        for p in swift[19:23]:
            p.update(confidence=0.9, f0=220)
        swift[37].update(confidence=0.9, f0=300)
        result = review_transitions(
            [[0.3, 0.6]],
            self.notes,
            [{"tokens": self.tokens}],
            swift,
            self.frames,
            self.signal,
            self.signal,
            [],
        )
        self.assertEqual(result[0]["reason"], "release")

    def test_persistent_low_confidence_contour_blocks_automatic_review(self):
        for p in self.frames[31:55]:
            p.update(confidence=0.07, f0=180)
        self.assertFalse(self.review())
