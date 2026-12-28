import unittest

import numpy as np
from singable import build_bars, simplify


def event(a, b, m):
    return {
        "id": str(a),
        "start": a,
        "end": b,
        "eligibility": "eligible",
        "midi": m,
        "pitch_midi_float": m,
        "pitch_hz_median": 440 * 2 ** ((m - 69) / 12),
        "curve": [
            {"t": a + i / 100, "f0_hz": 440 * 2 ** ((m - 69) / 12)}
            for i in range(round((b - a) * 100))
        ],
        "techniques": [],
    }


ROWS = [{"id": "line", "start": 0, "end": 2}]


class Singable(unittest.TestCase):
    def test_ornament_keeps_original_target_and_open_gaps(self):
        x = [event(0.18, 0.245, 63), event(0.275, 0.385, 62), event(0.425, 0.558, 63)]
        notes = simplify(x, ROWS)
        self.assertEqual(len({e["bar_id"] for e in notes}), 1)
        self.assertEqual([e.get("original_midi") for e in notes], [None, 62, None])
        self.assertEqual([e["attack"] for e in notes], [True, False, False])
        self.assertFalse(any(e["start"] <= 0.4 < e["end"] for e in notes))

    def test_joins_within_a_phrase_only(self):
        x = [
            event(0, 0.3, 60),
            event(0.42, 0.6, 60),
            event(0.73, 0.8, 60),
            event(0.8, 1, 60),
        ]
        result = simplify(
            x,
            [{"id": "a", "start": 0, "end": 0.8}, {"id": "b", "start": 0.8, "end": 1}],
        )
        self.assertEqual([n["attack"] for n in result], [True, False, True, True])

    def test_protect_alternation(self):
        for distance in [1, 2]:
            notes = simplify(
                [
                    event(i / 10, (i + 1) / 10, 60 + (i % 2) * distance)
                    for i in range(6)
                ],
                ROWS,
            )
            self.assertEqual(len({n["bar_id"] for n in notes}), 6)

    def test_verified_conflict_requires_both_detectors_and_waveform(self):
        e = event(0.1, 0.4, 67)
        hz = 440 * 2 ** (4 / 12)
        x = np.zeros(16000)
        x[1600:3200] = 0.2 * np.sin(2 * np.pi * hz * np.arange(1600) / 16000)
        f = [{"t": 0.1 + i * 0.01, "f0": hz, "confidence": 0.95} for i in range(8)]
        for signal, second, expected in [
            (x, f, 73),
            (x, [], 67),
            (x * 0, f, 67),
            (x, [dict(q, f0=hz / 2) for q in f], 67),
        ]:
            notes, diag = build_bars([e], signal, ROWS, f, second)
            self.assertEqual(notes[0]["midi"], expected)
            self.assertEqual(len(diag["repairs"]), int(expected == 73))

    def test_unconfirmed_recovery_blocks_continuation(self):
        low = dict(
            event(0.2, 0.25, 57),
            method="contour-consensus",
            confidence={"swift_agreement": 0.4},
        )
        a, b, c = simplify([event(0, 0.2, 60), low, event(0.26, 0.4, 60)], ROWS)
        self.assertEqual(b["eligibility"], "preview-only")
        self.assertNotEqual(a["bar_id"], c["bar_id"])

    def test_join_records_measured_reentry_without_requiring_it(self):
        signal = np.zeros(16000)
        signal[8000:] = 0.1
        for audio, expected in [(signal, True), (np.ones_like(signal), False)]:
            notes = simplify([event(0.2, 0.45, 64), event(0.5, 0.7, 64)], ROWS, audio)
            self.assertEqual(notes[1].get("reattack", False), expected)
            self.assertFalse(notes[1]["attack"])
