"""Acoustic regression tests on the final chart and its review records."""

import importlib.util
import unittest

from singing_notes import make_chart


def samples(midi, count=16, confidence=0.9):
    return [
        {"t": i / 100, "confidence": confidence, "f0": 440 * 2 ** ((midi - 69) / 12) if midi else None}
        for i in range(count)
    ]


@unittest.skipUnless(importlib.util.find_spec("numpy"), "Studio numeric dependencies")
class ReviewTests(unittest.TestCase):
    def test_octave_dispute_requires_the_longer_period_in_the_waveform(self):
        import numpy as np
        from acoustic_review import review_chart

        t = np.arange(2560) / 16000
        low = np.sin(2 * np.pi * 165 * t)
        high = np.sin(2 * np.pi * 330 * t)
        frames = samples(52)
        events, _ = make_chart([(0, 0.16, 58)], frames, 0.16)
        roles = [{"start": 0, "end": 0.16, "role": "probable-lead"}]
        for audio, expected in [(high + 0.5 * low, True), (high, False), (np.zeros_like(high), False)]:
            chart, _ = review_chart(events, frames, samples(64), audio, roles, 0.16)
            eligible = [n for n in chart if n["eligibility"] == "eligible"]
            self.assertEqual(bool(eligible), expected)
            if eligible:
                self.assertAlmostEqual(eligible[0]["pitch_midi_float"], 52, delta=0.15)
                self.assertGreaterEqual(eligible[0]["end"] - eligible[0]["start"], 0.09)

    def test_short_voiced_onset_attaches_to_following_note_without_crossing_noise(self):
        import numpy as np
        from acoustic_review import review_chart

        t = np.arange(4800) / 16000
        raw = np.where(t < 0.066, 0.0, np.sin(2 * np.pi * 330 * t))
        frames = samples(None, 6) + samples(64, 24)
        for i, f in enumerate(frames):
            f["t"] = i / 100
        events, _ = make_chart([(0, 0.14, 57), (0.14, 0.3, 64)], frames, 0.30)
        roles = [{"start": 0, "end": 0.3, "role": "probable-lead"}]
        result, _ = review_chart(events, frames, frames, raw, roles, 0.3)
        bars = [e for e in result if e["eligibility"] == "eligible"]
        self.assertEqual(len(bars), 1)
        self.assertLess(bars[0]["start"], 0.1)
        self.assertGreater(bars[0]["start"], 0.05)
        self.assertAlmostEqual(bars[0]["pitch_midi_float"], 64, delta=0.15)

    def test_alternate_voice_must_match_the_primary_waveform(self):
        import numpy as np
        from acoustic_review import review_chart

        t = np.arange(2560) / 16000
        frames = samples(44)
        events, _ = make_chart([(0, 0.16, 64)], frames, 0.16)
        roles = [{"start": 0, "end": 0.16, "role": "probable-lead"}]
        for pitch, expected in [(330, True), (220, False)]:
            bars, _ = review_chart(
                events,
                frames,
                samples(44, 16, 0.1),
                np.sin(2 * np.pi * pitch * t),
                roles,
                0.16,
                alternate=samples(64),
            )
            self.assertEqual(any(n["eligibility"] == "eligible" for n in bars), expected)

    def test_duplicate_separation_is_not_a_second_vote(self):
        import numpy as np
        from acoustic_review import review_chart

        frames = samples(64)
        for i, frame in enumerate(frames):
            if not 6 <= i < 10:
                frame["f0"] = None
        events, _ = make_chart([(0, 0.16, 64)], frames, 0.16)
        roles = [{"start": 0, "end": 0.16, "role": "probable-lead"}]
        signal = np.sin(2 * np.pi * 330 * np.arange(2560) / 16000)
        for confidence, alternate in [(0.1, frames), (0.9, [])]:
            bars, _ = review_chart(
                events, frames, samples(64, 16, confidence), signal, roles, 0.16, alternate
            )
            self.assertFalse(any(n["eligibility"] == "eligible" for n in bars))

    def test_stranded_detector_frame_cannot_turn_a_transition_into_a_false_target(self):
        import numpy as np
        from acoustic_review import review_chart

        frames = samples(None, 20)
        frames[9]["f0"] = 440
        events, _ = make_chart([(0, 0.08, 60), (0.08, 0.14, 60)], frames, 0.2)
        events[0].update(id="residual-1", fragment=True)
        neighbor = dict(
            events[0],
            start=0,
            end=0.08,
            curve=[{"t": 0.07, "f0_hz": 440}],
            eligibility="eligible",
            id="consensus-1",
            method="contour-consensus",
        )
        roles = [{"start": 0, "end": 0.2, "role": "probable-lead"}]
        result, review = review_chart(
            [neighbor, *events], frames, samples(None, 20), np.zeros(3200), roles, 0.2
        )
        self.assertEqual(result, [neighbor])
        self.assertEqual(review[0]["reason"], "unsupported-fragment")
        self.assertEqual(review[0]["scored"], [])

    def test_harmonics_distinguish_a_weak_lead_from_identical_instrumental_bleed(self):
        import numpy as np
        from acoustic_review import review_breaks

        t = np.arange(19200) / 16000
        lead = sum(np.sin(2 * np.pi * 147 * k * t) for k in range(3, 8)) * 0.05
        roles = [{"start": 0, "end": 1.2, "role": "probable-lead"}]
        anchors, _ = make_chart([(0.4, 0.7, 50), (0.7, 1.2, 50)], samples(50, 120), 1.2)
        alt = samples(50, 40)
        empty, _ = review_breaks([], lead, lead * 0, roles, 1.2, alt)
        self.assertFalse(empty)
        for backing, expected in [(lead, False), (lead * 0, True)]:
            chart, records = review_breaks(anchors, lead, backing, roles, 1.2, alt)
            self.assertEqual(len(chart) > len(anchors), expected)
            if expected:
                self.assertAlmostEqual(chart[0]["pitch_midi_float"], 50, delta=0.2)
            self.assertTrue(records)

    def test_dominant_second_harmonic_only_continues_an_established_series(self):
        import numpy as np
        from acoustic_review import review_breaks

        t = (np.arange(24000) / 16000) - 0.9
        roles = [{"start": 0, "end": 1.5, "role": "probable-lead"}]
        notes, _ = make_chart([(0, 0.6, 64), (0.6, 1.1, 64)], samples(64, 150), 1.5)
        second = 0.5 * np.sin(2 * np.pi * 660 * t)
        series = second + np.where(t < 0.25, 0.4 * np.sin(2 * np.pi * 330 * t), 0)
        movement = [
            dict(f, f0=f["f0"] * 2 ** (0.45 * np.sin(f["t"] * 30) / 12)) for f in samples(64, 150)
        ]
        sung, _ = make_chart([(0, 0.6, 64), (0.6, 1.1, 64)], movement, 1.5)
        for source, signal, extend in [
            (sung, second, False),
            (notes, series, False),
            (sung, series, True),
        ]:
            chart, _ = review_breaks(source, signal, np.zeros_like(signal), roles, 1.5, [])
            if extend:
                self.assertGreater(chart[-1]["end"], 1.165)
                self.assertLess(chart[-1]["end"], 1.21)
            else:
                self.assertEqual(chart[-1]["end"], 1.1)

    def test_aperiodic_noise_has_a_diagnostic_and_never_a_scored_bar(self):
        import numpy as np
        from acoustic_review import review_breaks

        raw = np.random.default_rng(9).normal(0, 0.12, 6400)
        roles = [{"start": 0, "end": 0.4, "role": "probable-lead"}]
        chart, audit = review_breaks([], raw, np.zeros_like(raw), roles, 0.4, samples(None, 40))
        self.assertEqual(chart, [])
        self.assertEqual(audit[0]["reason"], "aperiodic")
        self.assertEqual(audit[0]["scored"], [])
