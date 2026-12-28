import unittest

import numpy as np
from phrase import gaps_for, reconstruct, recover


def note(t, pitch, frames=20):
    return {
        "id": str(t),
        "start": t,
        "end": round(t + frames * 0.01, 6),
        "eligibility": "eligible",
        "pitch_midi_float": pitch,
        "curve": [
            {
                "t": round(t + i * 0.01, 6),
                "target_midi": pitch,
                "f0_hz": 440 * 2 ** ((pitch - 69) / 12),
            }
            for i in range(frames)
        ],
    }


class Phrase(unittest.TestCase):
    def test_mora_is_not_an_attack(self):
        rows = [{"tokens": [{"start": 0.2, "end": 0.4, "surface": "か"}]}]
        notes = reconstruct([note(0, 60), note(0.2, 60)], None, rows)
        self.assertEqual(len(notes), 1)
        self.assertEqual(notes[0]["end"], 0.4)

    def test_measured_reattack(self):
        x = np.zeros(16000)
        x[3200:] = 0.2
        notes = reconstruct([note(0, 60), note(0.2, 60)], x, [])
        self.assertEqual(len(notes), 2)
        self.assertTrue(notes[1]["attack"])

    def test_short_gap_is_not_scored(self):
        a, b = reconstruct([note(0, 60), note(0.26, 60)], None, [])
        self.assertEqual(a["end"], 0.2)
        self.assertTrue(b["continuation"])
        self.assertFalse(b["attack"])
        self.assertEqual(gaps_for([a, b], [(0, 0.8)]), [[0.46, 0.8]])

    def test_rapid_steps_and_harmonic(self):
        es = [note(i * 0.08, m, 8) for i, m in enumerate([60, 62, 65, 67])]
        del es[0]["curve"][0]["target_midi"]
        es[0]["curve"][0]["f0_hz"] *= 2
        self.assertEqual(
            [e["midi"] for e in reconstruct(es, None, [])], [60, 62, 65, 67]
        )

    def test_vibrato_and_brief_dip(self):
        e = note(0, 60, 100)
        for p in e["curve"]:
            p["target_midi"] += 0.6 * np.sin(2 * np.pi * 5 * p["t"])
        result = reconstruct([e], None, [])
        self.assertEqual(len(result), 1)
        self.assertIn("vibrato", [q["kind"] for q in result[0]["techniques"]])
        result = reconstruct([note(0, 60), note(0.2, 59, 4), note(0.24, 60)], None, [])
        self.assertEqual(len(result), 1)

    def test_gap_needs_timed_text_and_matching_detectors(self):
        frames = [{"t": i * 0.016, "f0": 440, "confidence": 0.9} for i in range(10)]
        rows = [{"tokens": [{"start": 0, "end": 0.3}]}]
        for text, w in [
            ([], frames),
            (rows, []),
            (rows, [dict(p, f0=220) for p in frames]),
        ]:
            self.assertFalse(recover([], [(0, 0.3)], text, frames, w)[0])
        result, audit = recover([], [(0, 0.3)], rows, frames, frames)
        self.assertEqual(len(result), 1)
        self.assertEqual(audit[0]["agreement_frames"], 10)
        self.assertAlmostEqual(result[0]["end"], 0.16)
        self.assertEqual(result[0]["pitch_midi_float"], 69)
