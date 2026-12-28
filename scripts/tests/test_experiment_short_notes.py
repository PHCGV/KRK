import unittest

import numpy as np
from experiment_short_notes import inspect_notes, periodicity, simulate
from experiment_simplification import Event, run


class Short(unittest.TestCase):
    def test_yin(self):
        note = Event(0, 100, 69)
        t = np.arange(1600) / 16000
        self.assertTrue(
            all(
                abs(y - 69) < 0.2
                for y in periodicity(np.sin(2 * np.pi * 440 * t), note)
            )
        )
        self.assertEqual(len(periodicity(np.sin(2 * np.pi * 440 * t), note)), 7)
        self.assertEqual(periodicity(np.zeros(len(t)), note), [])
        self.assertEqual(periodicity(np.sin(2 * np.pi * 440 * t), Event(0, 35, 69)), [])

    def test_rapid_sequence(self):
        x = [Event(i * 100, i * 100 + 100, 59 - 2 * (i % 2)) for i in range(6)]
        ev = {e.a: {"curve": [{"target_midi": e.m}], "method": "fixture"} for e in x}
        rows = inspect_notes(x, {}, np.zeros(9600), ev)
        self.assertTrue(all(r["chain"] for r in rows.values()))
        self.assertEqual(simulate(x, rows, "guard"), run(x, "hybrid"))

    def test_no_change_on_conflict_or_glide(self):
        x = [Event(0, 300, 65), Event(300, 395, 66)]
        for tag in ("conflict", "glide"):
            info = {
                "candidate": 65,
                "reason": "revisar",
                "glide": False,
                "conflict": False,
            }
            info[tag] = True
            self.assertEqual(simulate(x, {300: info}, "safe"), run(x, "hybrid"))

    def test_barrier(self):
        x = [Event(0, 150, 60), None, Event(160, 320, 60)]
        self.assertEqual(len(simulate(x, {}, "safe")), 2)
