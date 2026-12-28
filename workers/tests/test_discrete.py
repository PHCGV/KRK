import unittest
import numpy as np
from discrete import reconstruct


def fixture(pitches, start=0):
    return dict(
        id=str(start),
        start=start,
        end=start + len(pitches) / 100,
        pitch_midi_float=60,
        eligibility="eligible",
        curve=[
            dict(
                t=start + i / 100,
                target_midi=float(p),
                f0_hz=440 * 2 ** ((p - 69) / 12),
            )
            for i, p in enumerate(pitches)
        ],
    )


class Chart(unittest.TestCase):
    def test_vibrato_does_not_fragment(self):
        times = np.arange(100) / 100
        notes = reconstruct(
            [fixture(60 + 0.65 * np.sin(2 * np.pi * 5 * times))], None, []
        )
        self.assertEqual([n["midi"] for n in notes], [60])
        self.assertIn("vibrato", [q["kind"] for q in notes[0]["techniques"]])

    def test_sustained_step(self):
        notes = reconstruct([fixture([60] * 35 + [61] * 35 + [62] * 35)], None, [])
        self.assertEqual([n["midi"] for n in notes], [60, 61, 62])

    def test_pause(self):
        notes = reconstruct([fixture([60] * 40), fixture([60] * 40, 0.55)], None, [])
        self.assertEqual(len(notes), 2)
        self.assertAlmostEqual(notes[0]["end"], 0.4)

    def test_repeated_onsets_and_real_silence(self):
        signal = np.zeros(16000)
        signal[6400:] = 0.2 * np.sin(2 * np.pi * 260 * np.arange(9600) / 16000)
        notes = reconstruct([fixture([60] * 40), fixture([60] * 40, 0.4)], signal, [])
        self.assertEqual(len(notes), 2)
        self.assertTrue(notes[1]["attack"])
        self.assertEqual(reconstruct([], signal, []), [])

    def test_no_melisma_across_a_multimora_kanji(self):
        rows = [{"tokens": [dict(start=0.1, end=0.6, reading="くち", surface="口")]}]
        notes = reconstruct([fixture([60] * 35 + [62] * 35)], None, rows)
        self.assertFalse(
            any(t["kind"] == "melisma" for n in notes for t in n["techniques"])
        )
