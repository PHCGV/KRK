"""Public behavior of the final automatic target selection."""

import importlib.util
import unittest

from singing_notes import make_chart


def contour(count, silent=(), confidence=0.94):
    return [
        {"t": i / 100, "f0": None if i in silent else 220.0, "confidence": confidence}
        for i in range(count)
    ]


@unittest.skipUnless(importlib.util.find_spec("numpy"), "Studio numeric dependencies")
class VoicingTests(unittest.TestCase):
    def test_an_instrument_with_consistent_pitch_is_not_a_voice(self):
        import numpy as np
        from voicing import filter_targets

        frames = contour(500)
        chart, _ = make_chart([(0, 0.5, 57), (4, 4.5, 57)], frames, 5)
        signal = np.sin(2 * np.pi * 220 * np.arange(80000) / 16000)
        activity = np.zeros(500)
        activity[400:450] = 0.9
        result, records = filter_targets(chart, frames, frames, signal, activity, 5)
        self.assertEqual([n["start"] for n in result if n["eligibility"] == "eligible"], [4])
        self.assertEqual(records[0]["reason"], "no-vocal-context")
        self.assertEqual(chart[0]["eligibility"], "eligible")

    def test_game_bar_ends_at_release_and_splits_at_sustained_unvoiced_sound(self):
        import numpy as np
        from voicing import filter_targets

        frames = contour(100, set(range(30, 45)) | set(range(82, 100)))
        chart, _ = make_chart([(0, 1, 57)], frames, 1)
        signal = np.sin(2 * np.pi * 220 * np.arange(16000) / 16000)
        signal[4800:7200] = np.random.default_rng(1).normal(0, 0.1, 2400)
        signal[13120:] = 0
        notes, audit = filter_targets(chart, frames, frames, signal, np.ones(100), 1)
        self.assertEqual(len(notes), 2)
        self.assertAlmostEqual(notes[0]["end"], 0.3, delta=0.025 + 1e-9)
        self.assertAlmostEqual(notes[1]["start"], 0.45, delta=0.025 + 1e-9)
        self.assertAlmostEqual(notes[1]["end"], 0.82, delta=0.025 + 1e-9)
        self.assertNotEqual(notes[0]["id"], notes[1]["id"])
        self.assertEqual(len(audit), 2)

    def test_restart_before_boundary_moves_to_following_pitch(self):
        import numpy as np
        from voicing import filter_targets

        frames = contour(100, set(range(30, 48)))
        for f in frames[48:]:
            f["f0"] = 330.0
        chart, _ = make_chart([(0, 0.5, 57), (0.5, 1, 64)], frames, 1)
        signal = np.sin(2 * np.pi * 220 * np.arange(16000) / 16000)
        signal[4800:7680] = 0
        signal[7680:] = np.sin(2 * np.pi * 330 * np.arange(8320) / 16000)
        recovered = []
        notes, audit = filter_targets(
            chart, frames, frames, signal, np.ones(100), 1, recoveries=recovered
        )
        self.assertEqual(len(recovered), 1)
        self.assertEqual(recovered[0]["original"]["reason"], "unvoiced")
        self.assertEqual(recovered[0]["original"]["end"], 0.5)
        self.assertEqual(recovered[0]["start"], audit[0]["end"])
        self.assertEqual(recovered[0]["note_id"], notes[1]["id"])
        self.assertLess(notes[0]["end"], 0.34)
        self.assertAlmostEqual(notes[1]["start"], 0.475)
        self.assertEqual(audit[0]["end"], notes[1]["start"])
        self.assertEqual(notes[1]["curve"][0]["f0_hz"], 330.0)

    def test_imported_score_and_brief_detector_dropout_stay_intact(self):
        import numpy as np
        from voicing import filter_targets

        frames = contour(100, set(range(60, 62)))
        signal = np.sin(2 * np.pi * 220 * np.arange(16000) / 16000)
        for reference, voice in [([{"start": 0, "end": 1, "midi": 57}], 0), (None, 1)]:
            chart, _ = make_chart([(0, 1, 57)], frames, 1, reference=reference)
            self.assertEqual(
                filter_targets(chart, frames, frames, signal, np.full(100, voice), 1), (chart, [])
            )

    def test_weak_vowel_needs_actual_separation_contrast(self):
        import numpy as np
        from voicing import filter_targets

        frames = contour(100, confidence=0.85)
        chart, _ = make_chart([(0, 1, 57)], frames, 1)
        signal = np.sin(2 * np.pi * 220 * np.arange(16000) / 16000)
        for factor, expected in [(0, False), (1, False), (0.3, True)]:
            notes, _ = filter_targets(
                chart, frames, frames, signal, np.full(100, 0.04), 1, signal * factor
            )
            self.assertEqual(notes[0]["eligibility"] == "eligible", expected)

    def test_only_audible_aperiodic_breaks_without_vocal_evidence_are_classified(self):
        import numpy as np
        from voicing import classify_breaks

        missing = contour(40, range(40))
        for f in missing:
            f["confidence"] = 0.0
        breaks = [
            {
                "start": 0,
                "end": 0.4,
                "reason": "aperiodic",
                "scored": [],
                "observations": 34,
                "periodicity_peak": 0.46,
            }
        ]
        gaps = [[0, 0.4]]
        for alternate, level, expected in [
            (missing, 0.03, True),
            ([], 0.03, False),
            (contour(40), 0.03, False),
            (missing, 0.7, False),
        ]:
            reviewed = classify_breaks(
                gaps, breaks, missing, missing, alternate, np.full(40, level)
            )
            self.assertEqual(bool(reviewed), expected)
        self.assertFalse(classify_breaks(gaps, [], missing, missing, missing, np.zeros(40)))

    def test_later_exclusion_cannot_keep_credit_in_recovery_audit(self):
        import numpy as np
        from voicing import filter_targets, scored_reviews

        frames = contour(500)
        chart, _ = make_chart([(0, 0.5, 57), (4, 4.5, 57)], frames, 5)
        signal = np.sin(2 * np.pi * 220 * np.arange(80000) / 16000)
        activity = np.zeros(500)
        activity[400:450] = 0.9
        notes, _ = filter_targets(chart, frames, frames, signal, activity, 5)
        records = [
            {"start": 0, "end": 4.6, "reason": "harmonic-recovery", "scored": [[0, 0.3], [4, 4.5]]}
        ]
        verified = scored_reviews(records, notes)
        self.assertEqual(verified[0]["scored"], [[4, 4.5]])
        self.assertEqual(len(records[0]["scored"]), 2)

    def test_soft_attack_is_preserved_and_fading_noise_not_scored(self):
        import numpy as np
        from voicing import filter_targets

        frames = contour(100)
        signal = np.zeros(16000)
        t = np.arange(16000) / 16000
        signal[4000:12000] = 0.025 * np.sin(2 * np.pi * 220 * t[4000:12000])
        signal[12000:] = np.random.default_rng(0).normal(0, 0.0004, 4000)
        for f in frames[75:]:
            f["confidence"] = 0.22
        chart, _ = make_chart([(0.28, 0.77, 57)], frames, 1)
        result, _ = filter_targets(chart, frames, frames, signal, np.ones(100), 1)
        self.assertLess(result[0]["start"], 0.27)
        self.assertGreaterEqual(result[0]["start"], 0.24)
        self.assertLess(result[0]["end"], 0.77)

    def test_periodic_instrument_without_nearby_voice_cannot_anchor_itself(self):
        import numpy as np
        from voicing import filter_targets

        frames = contour(100)
        chart, _ = make_chart([(0, 1, 57)], frames, 1)
        signal = np.sin(2 * np.pi * 220 * np.arange(16000) / 16000)
        notes, _ = filter_targets(chart, frames, frames, signal, np.full(100, 0.1), 1)
        self.assertEqual(notes[0]["eligibility"], "excluded")

    def test_attack_can_resolve_only_the_measured_end_of_an_open_gap(self):
        import numpy as np
        from voicing import filter_targets, scored_reviews

        frames = contour(100)
        chart, _ = make_chart([(0.48, 0.85, 57)], frames, 1)
        t = np.arange(16000) / 16000
        signal = np.where(t < 0.45, 0.0, 0.05 * np.sin(2 * np.pi * 220 * t))
        for reason in ("unresolved", "aperiodic", "unsupported-fragment"):
            reviews = [{"start": 0.1, "end": 0.48, "reason": reason, "scored": []}]
            notes, _ = filter_targets(
                chart, frames, frames, signal, np.ones(100), 1, reviews=reviews
            )
            audit = scored_reviews(reviews, notes)
            if reason == "unresolved":
                self.assertLess(notes[0]["start"], 0.48)
                self.assertEqual(audit[0]["scored"], [[notes[0]["start"], 0.48]])
                self.assertEqual(audit[0]["reason"], "measured-attack")
            else:
                self.assertEqual(notes[0]["start"], 0.48)
                self.assertFalse(audit[0]["scored"])

    def test_confidence_ramp_recovers_quiet_attack_only_at_matching_pitch(self):
        import numpy as np
        from voicing import filter_targets

        for frequency in (220, 247, 330):
            frames = contour(100)
            signal = np.sin(2 * np.pi * 220 * np.arange(16000) / 16000)
            signal[:4800] *= 0.03
            frames[29].update(f0=frequency, confidence=0.32)
            chart, _ = make_chart([(0.30, 0.80, 57)], frames, 1)
            notes, _ = filter_targets(chart, frames, frames, signal, np.ones(100), 1)
            if frequency == 220:
                self.assertLess(notes[0]["start"], 0.30)
                self.assertEqual(notes[0]["curve"][0]["t"], 0.29)
            else:
                self.assertEqual(notes[0]["start"], 0.30)

    def test_high_frequency_consonant_cannot_extend_vowel_at_constant_volume(self):
        import numpy as np
        from voicing import filter_targets

        frames = contour(100)
        for frame in frames[60:]:
            frame["confidence"] = 0.3
        chart, _ = make_chart([(0.10, 0.62, 57)], frames, 1)
        signal = np.sin(2 * np.pi * 220 * np.arange(16000) / 16000)
        vowel, _ = filter_targets(chart, frames, frames, signal, np.ones(100), 1)
        self.assertEqual(vowel[0]["end"], 0.62)
        signal[9600:] = np.random.default_rng(4).normal(0, 0.7, 6400)
        notes, cuts = filter_targets(chart, frames, frames, signal, np.ones(100), 1)
        self.assertLessEqual(notes[0]["end"], 0.61)
        self.assertEqual(cuts[0]["start"], notes[0]["end"])
        self.assertEqual(cuts[0]["end"], 0.62)

    def test_last_quiet_period_keeps_credit_before_pitch_disappears(self):
        import numpy as np
        from voicing import filter_targets

        frames = contour(100, range(61, 100))
        frames[60]["confidence"] = 0.52
        chart, _ = make_chart([(0.1, 0.605, 57)], frames, 1)
        signal = np.sin(2 * np.pi * 220 * np.arange(16000) / 16000)
        signal[9440:] *= 0.07
        signal[9600:] = 0
        notes, _ = filter_targets(chart, frames, frames, signal, np.ones(100), 1)
        self.assertEqual(notes[0]["end"], 0.605)

    def test_four_missing_pitch_estimates_need_an_acoustic_pause_to_split(self):
        import numpy as np
        from voicing import filter_targets

        frames = contour(100, range(40, 44))
        chart, _ = make_chart([(0.1, 0.9, 57)], frames, 1)
        signal = np.sin(2 * np.pi * 220 * np.arange(16000) / 16000)
        continuous, cuts = filter_targets(chart, frames, frames, signal, np.ones(100), 1)
        self.assertEqual(len(continuous), 1)
        self.assertFalse(cuts)
        signal[6000:7360] = np.random.default_rng(8).normal(0, 0.1, 1360)
        notes, cuts = filter_targets(chart, frames, frames, signal, np.ones(100), 1)
        self.assertEqual(len(notes), 2)
        self.assertEqual(len(cuts), 1)
        self.assertEqual(notes[0]["end"], cuts[0]["start"])
        self.assertEqual(notes[1]["start"], cuts[0]["end"])
        self.assertLess(notes[0]["end"], notes[1]["start"])

    def test_moderate_speech_and_tonal_accompaniment_need_a_confirmed_phrase(self):
        import numpy as np
        from voicing import filter_targets

        frames = contour(300, confidence=0.77)
        chart, _ = make_chart([(0.15, 0.55, 57)], frames, 3)
        signal = np.sin(2 * np.pi * 220 * np.arange(48000) / 16000)
        activity = np.full(300, 0.62)
        for has_phrase in (False, True):
            if has_phrase:
                activity[200:250] = 0.95
            notes, _ = filter_targets(chart, frames, frames, signal, activity, 3)
            self.assertEqual(notes[0]["eligibility"] == "eligible", has_phrase)

    def test_confirmed_slide_follows_both_trackers_without_an_extra_attack(self):
        import numpy as np
        from voicing import filter_targets

        frames = contour(100)
        for i in range(46, 56):
            frames[i]["f0"] = 220 * 2 ** ((5 - abs(51 - i)) / 12)
        chart, _ = make_chart([(0.1, 0.9, 57)], frames, 1)
        signal = np.sin(2 * np.pi * 220 * np.arange(16000) / 16000)
        for witness, expected in [(contour(100), False), (frames, True)]:
            notes, _ = filter_targets(chart, frames, witness, signal, np.ones(100), 1)
            self.assertEqual(len(notes), 1)
            bends = [p for p in notes[0]["curve"] if p.get("bend")]
            self.assertEqual(bool(bends), expected)
            if expected:
                self.assertAlmostEqual(max(p["target_midi"] for p in bends), 62)
        self.assertFalse(any(p.get("bend") for p in chart[0]["curve"]))

    def test_low_energy_tail_with_no_pitch_is_cut_even_after_volume_stabilizes(self):
        import numpy as np
        from voicing import filter_targets

        frames = contour(100, range(61, 100))
        for frame in frames[61:]:
            frame["confidence"] = 0.04
        chart, _ = make_chart([(0.1, 0.63, 57)], frames, 1)
        signal = np.sin(2 * np.pi * 220 * np.arange(16000) / 16000)
        signal[9600:] *= 0.015
        notes, audit = filter_targets(chart, frames, frames, signal, np.ones(100), 1)
        self.assertLess(notes[0]["end"], 0.63)
        self.assertEqual(audit[-1]["start"], notes[0]["end"])

    def test_short_speech_spike_cannot_authorize_a_sustained_instrument(self):
        import numpy as np
        from voicing import filter_targets

        frames = contour(300)
        chart, _ = make_chart([(0.6, 2.0, 57)], frames, 3)
        signal = np.sin(2 * np.pi * 220 * np.arange(48000) / 16000)
        activity = np.full(300, 0.1)
        activity[100:110] = 0.85
        for duration, expected in [(10, False), (35, True)]:
            activity[100 : 100 + duration] = 0.85
            notes, _ = filter_targets(chart, frames, frames, signal, activity, 3)
            self.assertEqual(notes[0]["eligibility"] == "eligible", expected)

    def test_quiet_phrase_can_use_sustained_agreement_when_speech_is_moderate(self):
        import numpy as np
        from voicing import filter_targets

        frames = contour(300)
        chart, _ = make_chart([(1.0, 1.7, 57)], frames, 3)
        signal = np.sin(2 * np.pi * 220 * np.arange(48000) / 16000)
        activity = np.full(300, 0.08)
        activity[40:75] = 0.57
        for strength, expected in [(0.72, False), (0.94, True)]:
            notes, _ = filter_targets(
                chart, frames, contour(300, confidence=strength), signal, activity, 3
            )
            self.assertEqual(notes[0]["eligibility"] == "eligible", expected)

    def test_tonal_residue_after_release_does_not_keep_nominal_target(self):
        import numpy as np
        from voicing import filter_targets

        frames = contour(100)
        for frame in frames[60:]:
            frame["confidence"] = 0.32
        chart, _ = make_chart([(0.1, 0.68, 57)], frames, 1)
        signal = np.sin(2 * np.pi * 220 * np.arange(16000) / 16000)
        signal[9600:] *= 0.005
        notes, cuts = filter_targets(chart, frames, frames, signal, np.ones(100), 1)
        self.assertLess(notes[0]["end"], 0.64)
        self.assertGreaterEqual(notes[0]["end"], 0.59)
        self.assertEqual(cuts[0]["start"], notes[0]["end"])
        self.assertEqual(cuts[-1]["end"], 0.68)

    def test_measured_release_respects_lead_region_and_next_bar(self):
        import numpy as np
        from voicing import filter_targets

        frames = contour(100)
        for i in range(60, 64):
            frames[i]["confidence"] = 0.85 - (i - 60) * 0.1
        signal = np.sin(2 * np.pi * 220 * np.arange(16000) / 16000)
        for boundary in (0.615, 0.70):
            roles = [{"start": 0, "end": boundary, "role": "probable-lead"}]
            chart, _ = make_chart([(0.1, 0.60, 57), (0.62, 0.98, 57)], frames, 1)
            notes, _ = filter_targets(chart, frames, frames, signal, np.ones(100), 1, roles=roles)
            self.assertGreater(notes[0]["end"], 0.61)
            self.assertLessEqual(notes[0]["end"], min(boundary, notes[1]["start"]))
            self.assertEqual(notes[0]["curve"][-1]["t"], 0.61)

    def test_fast_vocal_rise_preserves_attack_only_with_following_pitch(self):
        import numpy as np
        from voicing import filter_targets

        signal = np.sin(2 * np.pi * 220 * np.arange(16000) / 16000)
        signal[:5280] = 0
        activity = np.ones(100)
        activity[:30] = 0.1
        for onset in (33, 38):
            frames = contour(100, range(onset))
            for frame in frames[:onset]:
                frame["confidence"] = 0
            chart, _ = make_chart([(0.3, 0.85, 57)], frames, 1)
            notes, _ = filter_targets(chart, frames, frames, signal, activity, 1)
            self.assertEqual(notes[0]["start"] == 0.3, onset == 33)

    def test_aperiodic_review_fixes_the_exact_release_boundary(self):
        import numpy as np
        from voicing import filter_targets

        frames = contour(100)
        signal = np.sin(2 * np.pi * 220 * np.arange(16000) / 16000)
        for f in frames[60:]:
            f["confidence"] = 0.85
        chart, _ = make_chart([(0.10, 0.60, 57)], frames, 1)
        reviews = [{"reason": "aperiodic", "start": 0.60, "end": 0.90, "scored": []}]
        notes, _ = filter_targets(chart, frames, frames, signal, np.ones(100), 1, reviews=reviews)
        self.assertEqual(notes[0]["end"], 0.60)

    def test_quiet_slide_can_use_verified_period_when_swift_loses_pitch(self):
        import numpy as np
        from voicing import filter_targets

        swift = contour(100, range(59, 100))
        witness = contour(100, range(61, 100))
        for frame in swift[59:]:
            frame["confidence"] = 0.05
        witness[59].update(f0=220 * 2 ** (1 / 12), confidence=0.82)
        witness[60].update(f0=220 * 2 ** (2 / 12), confidence=0.32)
        chart, _ = make_chart([(0.1, 0.6, 57)], swift, 1)
        t = np.arange(16000) / 16000
        for frequency in (witness[60]["f0"], 370):
            signal = 0.035 * np.sin(2 * np.pi * frequency * t)
            notes, _ = filter_targets(chart, swift, witness, signal, np.full(100, 0.95), 1)
            if frequency == 370:
                self.assertLessEqual(notes[0]["end"], 0.6)
            else:
                self.assertGreater(notes[0]["end"], 0.6)
                self.assertTrue(notes[0]["curve"][-1]["bend"])
                self.assertAlmostEqual(notes[0]["curve"][-1]["target_midi"], 59)

    def test_quiet_periodic_vowel_survives_speech_detector_dropout(self):
        import numpy as np
        from voicing import filter_targets

        frames = contour(100)
        swift = contour(100, range(56, 100))
        for frame in swift[56:]:
            frame["confidence"] = 0.08
        for frame in frames[55:]:
            frame["confidence"] = 0.72
        signal = np.sin(2 * np.pi * 220 * np.arange(16000) / 16000)
        signal[8800:] *= 0.1
        activity = np.ones(100)
        activity[55:] = 0.05
        chart, _ = make_chart([(0.1, 0.64, 57)], swift, 1)
        notes, _ = filter_targets(chart, swift, frames, signal, activity, 1)
        self.assertEqual(notes[0]["end"], 0.64)

    def test_trackers_cannot_turn_a_silent_hole_into_a_sung_note(self):
        import numpy as np
        from voicing import filter_targets

        signal = np.sin(2 * np.pi * 220 * np.arange(16000) / 16000)
        signal[5600:9600] = 0
        frames = contour(100)
        chart, _ = make_chart([(0.1, 0.9, 57)], frames, 1)
        for confidence in (0.35, 0.99):
            notes, cuts = filter_targets(
                chart, frames, contour(100, confidence=confidence), signal, np.ones(100), 1
            )
            self.assertFalse(
                any(n["start"] <= 0.48 < n["end"] and n["eligibility"] == "eligible" for n in notes)
            )
            if confidence > 0.5:
                self.assertEqual(len(notes), 2)
                self.assertTrue(any(c["start"] <= 0.48 < c["end"] for c in cuts))

    def test_silent_proposal_with_pitch_and_speech_is_excluded(self):
        import numpy as np
        from voicing import filter_targets

        frames = contour(100)
        chart, _ = make_chart([(0.1, 0.9, 57)], frames, 1)
        notes, _ = filter_targets(chart, frames, frames, np.zeros(16000), np.ones(100), 1)
        self.assertFalse(any(n["eligibility"] == "eligible" for n in notes))

    def test_pitch_completion_cannot_change_time_or_replace_bends(self):
        import numpy as np
        from target_pitch import PitchTrack

        frames = contour(100)
        track = PitchTrack(frames, frames, np.ones(16000))
        bend = {"t": 0.32, "target_midi": 60.0, "bend": True}
        note = {"start": 0.3, "end": 0.34, "pitch_midi_float": 57.0, "curve": [bend]}
        result = track.apply(note)
        self.assertEqual([p["t"] for p in result["curve"]], [0.30, 0.31, 0.32, 0.33])
        self.assertEqual(result["curve"][2], bend)
        self.assertEqual((result["start"], result["end"]), (0.3, 0.34))
        self.assertEqual(note["curve"], [bend])

    def test_accompaniment_veto_requires_all_overlapping_windows(self):
        from unittest.mock import patch

        import numpy as np
        from vocal_presence import vocal_regions

        model = {
            "stem_mean": np.zeros(1),
            "stem_scale": np.ones(1),
            "stem_weights": np.ones(1),
            "stem_bias": 0,
        }
        with (
            patch("vocal_presence._model", return_value=model),
            patch("vocal_presence.texture", side_effect=[np.array([-9.0]), np.array([2.0])]),
        ):
            mask = vocal_regions(np.ones(18 * 16000), [2.0, 6.0, 10.0, 15.0])
        self.assertEqual(mask.tolist(), [False, True, True, True])

    def test_long_silent_prefix_cannot_borrow_nearby_pitch(self):
        import numpy as np
        from voicing import filter_targets

        frames = contour(100)
        chart, _ = make_chart([(0.1, 0.9, 57)], frames, 1)
        signal = np.sin(2 * np.pi * 220 * np.arange(16000) / 16000)
        signal[:6400] = 0
        result, _ = filter_targets(chart, frames, frames, signal, np.ones(100), 1)
        self.assertGreaterEqual(result[0]["start"], 0.38)

    def test_pitch_trackers_cannot_bridge_sustained_unpitched_noise(self):
        import numpy as np
        from voicing import filter_targets

        frames = contour(100)
        chart, _ = make_chart([(0.1, 0.85, 57)], frames, 1)
        signal = np.sin(2 * np.pi * 220 * np.arange(16000) / 16000)
        signal[6400:9600] = np.random.default_rng(41).normal(0, 0.4, 3200)
        notes, cuts = filter_targets(chart, frames, frames, signal, np.ones(100), 1)
        self.assertEqual(len(notes), 2)
        self.assertLess(notes[0]["end"], 0.45)
        self.assertGreater(notes[1]["start"], 0.55)
        self.assertTrue(any(r["start"] < 0.5 < r["end"] for r in cuts))

    def test_lost_primary_pitch_can_use_verified_second_tracker(self):
        import numpy as np
        from voicing import filter_targets

        time = np.arange(16000) / 16000
        frames = contour(100, range(65, 100))
        primary = contour(100, range(60, 100))
        chart, _ = make_chart([(0.1, 0.6, 57)], frames, 1)
        for hz in (220, 310):
            signal = np.sin(2 * np.pi * 220 * time)
            signal[9600:10400] = 0.1 * np.sin(2 * np.pi * hz * time[9600:10400])
            signal[10400:] = 0
            notes, _ = filter_targets(chart, frames, primary, signal, np.ones(100), 1)
            if hz == 220:
                self.assertGreaterEqual(notes[0]["end"], 0.635)
                self.assertEqual(notes[0]["curve"][-1]["f0_hz"], 220.0)
            else:
                self.assertLessEqual(notes[0]["end"], 0.615)

    def test_sustained_foreign_residue_cannot_borrow_the_surrounding_pitch(self):
        import numpy as np
        from voicing import filter_targets

        frames = contour(100)
        chart, _ = make_chart([(0.1, 0.85, 57)], frames, 1)
        time = np.arange(16000) / 16000
        tone = np.sin(2 * np.pi * 220 * time)
        for residue in (False, True):
            signal = tone.copy()
            signal[6400:9600] *= 0.1
            if residue:
                signal[6400:9600] = 0.1 * np.sin(2 * np.pi * 300 * time[6400:9600])
                signal[6400:9600] += np.random.default_rng(1).normal(0, 0.072, 3200)
            notes, cuts = filter_targets(chart, frames, frames, signal, np.ones(100), 1)
            self.assertEqual(any(c["start"] <= 0.46 < c["end"] for c in cuts), residue)
            self.assertEqual(any(n["start"] <= 0.46 < n["end"] for n in notes), not residue)

    def test_sustained_pause_does_not_move_audited_break_edges(self):
        import numpy as np
        from voicing import filter_targets

        frames = contour(100)
        chart, _ = make_chart([(0.1, 0.4, 57), (0.6, 0.9, 57)], frames, 1)
        signal = np.sin(2 * np.pi * 220 * np.arange(16000) / 16000)
        signal[5600:10400] = 0
        review = {"reason": "aperiodic", "start": 0.4, "end": 0.6, "scored": []}
        notes, _ = filter_targets(chart, frames, frames, signal, np.ones(100), 1, reviews=[review])
        self.assertEqual((notes[0]["end"], notes[1]["start"]), (0.4, 0.6))

    def test_an_empty_fragment_cannot_restore_two_confirmed_pauses(self):
        import numpy as np
        from voicing import filter_targets

        frames = contour(120, range(30, 86))
        events, _ = make_chart([(0.05, 1.15, 57)], frames, 1.2)
        signal = np.sin(2 * np.pi * 220 * np.arange(19200) / 16000)
        signal[4800:13760] = 0
        signal[7680:10560] = 0.01 * np.sin(2 * np.pi * 120 * np.arange(2880) / 16000)
        notes, cuts = filter_targets(events, frames, frames, signal, np.ones(120), 1.2)
        self.assertEqual(len(notes), 2)
        self.assertTrue(any(r["start"] < 0.4 and r["end"] > 0.75 for r in cuts))

    def test_missing_transcription_requires_measured_voice_in_an_open_lead_gap(self):
        import numpy as np
        from voicing import filter_targets, scored_reviews

        frames = contour(120, range(30, 90))
        witness = contour(120, [*range(30, 45), *range(65, 90)])
        events, _ = make_chart([(0.05, 0.3, 57), (0.9, 1.1, 57)], frames, 1.2)
        for reason, role, hz in (
            ("unresolved", "probable-lead", 220),
            ("unresolved", "probable-lead", 310),
            ("aperiodic", "probable-lead", 220),
            ("unresolved", "backing", 220),
        ):
            signal = np.sin(2 * np.pi * 220 * np.arange(19200) / 16000)
            signal[4800:14400] = 0
            signal[7200:10400] = 0.15 * np.sin(2 * np.pi * hz * np.arange(3200) / 16000)
            review = {"start": 0.3, "end": 0.9, "reason": reason, "scored": []}
            roles = [{"start": 0, "end": 1.2, "role": role}]
            result, _ = filter_targets(
                events, frames, witness, signal, np.ones(120), 1.2, roles=roles, reviews=[review]
            )
            recovered = [n for n in result if n["start"] <= 0.55 < n["end"]]
            if reason == "unresolved" and role == "probable-lead" and hz == 220:
                self.assertEqual(len(recovered), 1)
                self.assertAlmostEqual(recovered[0]["pitch_midi_float"], 57)
                self.assertEqual(scored_reviews([review], result)[0]["reason"], "measured-contour")
            else:
                self.assertFalse(recovered)

    def test_long_noisy_tail_needs_more_than_one_pitch_tracker(self):
        import numpy as np
        from voicing import filter_targets

        frames = contour(150)
        for frame in frames:
            frame["f0"] = 110
        primary = [dict(q, f0=None, confidence=0.0) if i >= 80 else q for i, q in enumerate(frames)]
        events, _ = make_chart([(0.1, 1.35, 45)], frames, 1.5)
        signal = np.sin(2 * np.pi * 110 * np.arange(24000) / 16000)
        activity = np.ones(150)
        activity[80:] = 0.01
        clean, _ = filter_targets(events, frames, primary, signal, activity, 1.5)
        self.assertGreaterEqual(clean[0]["end"], 1.3)
        signal[12800:] += np.random.default_rng(1).normal(0, 0.32, 11200)
        noisy, cuts = filter_targets(events, frames, primary, signal, activity, 1.5)
        self.assertLess(noisy[0]["end"], 0.9)
        self.assertTrue(any(r["start"] < 1 < r["end"] for r in cuts))

    def test_agreement_alone_cannot_move_the_release_into_a_short_pause(self):
        import numpy as np
        from target_pitch import PitchTrack
        from target_timing import final_period

        swift = contour(100)
        primary = contour(100, range(61, 100))
        primary[60]["confidence"] = 0.2
        signal = np.sin(2 * np.pi * 220 * np.arange(16000) / 16000)
        track = PitchTrack(primary, swift, signal)
        values = np.ones(100)
        values[61:67] = 0
        self.assertTrue(track.corroborated(60))
        self.assertFalse(final_period(values, track, 60))

    def test_repaired_contour_follows_confirmed_release_only_at_its_frequency(self):
        import numpy as np
        from singing_notes import repair_contours
        from voicing import filter_targets

        swift = contour(100, range(60, 100))
        witness = contour(100)
        for i in range(60, 100):
            witness[i]["confidence"] = max(0, 0.9 - (i - 60) * 0.12)
        roles = [{"start": 0, "end": 1, "role": "probable-lead"}]
        for hz in (220, 330, 0):
            signal = np.sin(2 * np.pi * 220 * np.arange(16000) / 16000)
            signal[9600:10400] = 0.7 * np.sin(2 * np.pi * hz * np.arange(800) / 16000)
            signal[10400:] = 0
            notes = []
            repair_contours(notes, swift, roles, signal, 1)
            self.assertEqual(notes[0]["method"], "swift-periodicity")
            self.assertLess(notes[0]["end"], 0.6)
            out, _ = filter_targets(notes, swift, witness, signal, np.ones(100), 1, roles=roles)
            if hz == 220:
                self.assertGreater(out[0]["end"], 0.63)
                self.assertEqual(out[0]["curve"][-1]["target_midi"], 57)
            else:
                self.assertLessEqual(out[0]["end"], 0.615)

    def test_local_period_corrects_pitch_without_moving_or_creating_bars(self):
        import numpy as np
        from voicing import filter_targets

        frames = contour(100)
        chart, _ = make_chart([(0.20, 0.80, 57)], frames, 1)
        t = np.arange(16000) / 16000
        for hz in (232, 330):
            signal = np.sin(2 * np.pi * hz * t) + 0.4 * np.sin(4 * np.pi * hz * t)
            notes, _ = filter_targets(chart, frames, frames, signal, np.ones(100), 1)
            self.assertEqual([(n["start"], n["end"]) for n in notes], [(0.20, 0.80)])
            point = next(q for q in notes[0]["curve"] if q["t"] == 0.50)
            self.assertAlmostEqual(point["target_midi"], 58 if hz == 232 else 57, delta=0.12)

    def test_unrelated_tone_cannot_sustain_a_low_confidence_release(self):
        import numpy as np
        from target_pitch import PitchTrack
        from target_timing import segment_targets

        frames = contour(100)
        chart, _ = make_chart([(0.20, 0.80, 57)], frames, 1)
        for hz in (220, 330):
            track = PitchTrack(frames, frames, np.sin(2 * np.pi * hz * np.arange(16000) / 16000))
            transitions = np.ones(100)
            transitions[77:] = 0.27
            notes, _ = segment_targets(
                chart,
                [],
                track.clock,
                track,
                np.full(100, 0.7),
                transitions,
                np.zeros(100),
                [],
                [],
                1,
            )
            self.assertAlmostEqual(notes[0]["end"], 0.80 if hz == 220 else 0.765)

    def test_measured_attack_requires_continuity_and_vocal_evidence(self):
        import numpy as np
        from target_pitch import PitchTrack
        from target_timing import segment_targets

        frames = contour(100)
        frames[29].update(confidence=0.04)
        chart, _ = make_chart([(0.30, 0.80, 57)], frames, 1)
        for hz, onset in ((220, 0.9), (330, 0.9), (220, 0.1)):
            track = PitchTrack(frames, frames, np.sin(2 * np.pi * hz * np.arange(16000) / 16000))
            transitions = np.ones(100)
            transitions[29] = onset
            presence = np.ones(100)
            presence[:29] = 0
            notes, _ = segment_targets(
                chart, [], track.clock, track, presence, transitions, np.zeros(100), [], [], 1
            )
            self.assertEqual(notes[0]["start"], 0.285 if hz == 220 and onset > 0.5 else 0.30)

    def test_measured_pitch_tracks_known_vibrato_across_registers_and_gains(self):
        import numpy as np
        from target_pitch import PitchTrack

        time = np.arange(16000) / 16000
        for hz in (85, 110, 147, 196, 247, 330, 440, 550):
            nominal = 69 + 12 * np.log2(hz / 440)
            for amplitude in (0, 0.6):
                pitch = nominal + amplitude * np.sin(2 * np.pi * time * 5)
                phase = 2 * np.pi * np.cumsum(440 * 2 ** ((pitch - 69) / 12)) / 16000
                tone = np.sin(phase) + 0.5 * np.sin(2 * phase) + 0.3 * np.sin(3 * phase)
                for noise_db in (-40, -15):
                    noise = np.random.default_rng(36).normal(0, 10 ** (noise_db / 20), len(time))
                    for gain in (0.01, 0.4):
                        for bias in (0, 0.7, -0.7):
                            frames = [
                                {
                                    "t": i / 100,
                                    "f0": 440 * 2 ** ((midi + bias - 69) / 12),
                                    "confidence": 0.8,
                                }
                                for i, midi in enumerate(pitch[::160])
                            ]
                            track = PitchTrack(frames, frames, gain * (tone + noise))
                            note = track.apply(
                                {"curve": [], "start": 0.1, "end": 0.9, "pitch_midi_float": nominal}
                            )
                            measured = [p["target_midi"] for p in note["curve"]]
                            np.testing.assert_allclose(
                                measured, pitch[1600:14400:160], atol=0.5, rtol=0
                            )
