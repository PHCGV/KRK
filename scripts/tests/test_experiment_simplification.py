import unittest

from experiment_simplification import METHODS, Event, run, summarize


class Experiments(unittest.TestCase):
    def test_barriers(self):
        a = Event(0, 80, 60)
        for chart in (
            [a, None, Event(90, 200, 60)],
            [a, Event(201, 300, 60)],
            [a, Event(90, 200, 60, ("other",))],
        ):
            for method in METHODS:
                self.assertEqual(len(run(chart, method)), 2, method)

    def test_bridge_does_not_score_gap(self):
        chart = [Event(0, 335, 60), Event(455, 670, 60)]
        for method in METHODS[1:]:
            data = summarize(chart, run(chart, method), {10: 60, 400: 60, 600: 60})
            self.assertEqual(
                (data["bars"], data["bridged_ms"], data["samples"]), (1, 120, 2)
            )

    def test_isolated_excursion_and_chain(self):
        chart = [Event(0, 65, 63), Event(95, 205, 62), Event(245, 378, 63)]
        bars = run(chart, "hybrid")
        self.assertEqual(len(bars), 1)
        self.assertEqual([m for n, m in bars[0]], [63, 63, 63])
        alternation = [Event(i * 100, i * 100 + 100, 60 + i % 2) for i in range(6)]
        self.assertEqual(len(run(alternation, "hybrid")), 6)

    def test_review_is_not_reassigned(self):
        chart = [Event(0, 50, 54, confidence=0.4, recovered=True), Event(80, 265, 58)]
        d = summarize(chart, run(chart, "hybrid"), {0: 54, 100: 58})
        self.assertEqual((d["dropped_ms"], d["samples"], d["hits"]), (50, 2, 1))
