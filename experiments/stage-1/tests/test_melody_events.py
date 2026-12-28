"""Deterministic tests for lead-vocal melody event preparation.

These tests intentionally use detector-shaped fixtures rather than model
outputs.  Detector confidence is not treated as ground truth: the event
policy must reject weak, silent, ambiguous, and polyphonic candidates.
"""
import copy
import json
import math
import unittest

from krk_lab.melody import (
    DEFAULT_MELODY_POLICY,
    classify_frames,
    fuse_detector_frames,
    segment_events,
    validate_events,
)


def frame(t, f0=440.0, confidence=0.9, *, detector="pyin", voiced=True,
          rms=0.1, eligible=True, lead_status=None):
    value = {
        "contract": "krk.pitch-frame/v2",
        "t": t,
        "f0": f0,
        "native_confidence": confidence,
        "confidence": confidence,
        "voiced": voiced,
        "eligible": eligible,
        "detector": detector,
        "policy_version": "fixture-pitch-policy",
        "rms": rms,
    }
    if lead_status is not None:
        value["lead_status"] = lead_status
    return value


class MelodyEventTests(unittest.TestCase):
    def policy(self, **changes):
        policy = copy.deepcopy(DEFAULT_MELODY_POLICY)
        policy.update(changes)
        policy["detectors"] = copy.deepcopy(DEFAULT_MELODY_POLICY["detectors"])
        return policy

    def test_low_confidence_and_silence_never_become_eligible(self):
        frames = [
            frame(0.00, confidence=0.20),
            frame(0.01, confidence=0.90, voiced=False),
            frame(0.02, confidence=0.90, rms=0.0001),
            frame(0.03, confidence=0.90),
        ]

        result = classify_frames(frames, self.policy(min_rms=0.01))

        self.assertFalse(result[0]["melody_eligible"])
        self.assertFalse(result[1]["melody_eligible"])
        self.assertFalse(result[2]["melody_eligible"])
        self.assertTrue(result[3]["melody_eligible"])
        self.assertEqual(result[0]["eligibility_reason"], "low-native-confidence")
        self.assertEqual(result[1]["eligibility_reason"], "not-voiced")
        self.assertEqual(result[2]["eligibility_reason"], "below-rms-gate")

    def test_ambiguous_lead_or_detector_disagreement_is_preview_only(self):
        frames = [
            frame(0.00, lead_status="ambiguous"),
            frame(0.01, lead_status="probable"),
            frame(0.02, lead_status="excluded"),
        ]

        result = classify_frames(frames, self.policy())

        self.assertFalse(result[0]["melody_eligible"])
        self.assertTrue(result[1]["melody_eligible"])
        self.assertFalse(result[2]["melody_eligible"])
        self.assertEqual(result[0]["eligibility_reason"], "lead-status-ambiguous")
        self.assertEqual(result[2]["eligibility_reason"], "lead-status-excluded")

    def test_events_merge_short_gaps_but_do_not_cross_silence(self):
        frames = [frame(i * 0.01) for i in range(12)]
        frames[5]["melody_eligible"] = False
        frames[5]["eligibility_reason"] = "below-rms-gate"
        frames[5]["rms"] = 0.001

        events = segment_events(frames, self.policy(max_gap_seconds=0.02,
                                                    min_event_seconds=0.03))

        self.assertEqual(len(events), 2)
        self.assertLess(events[0]["end"], events[1]["start"])
        self.assertEqual(events[0]["eligibility"], "eligible")
        self.assertEqual(events[0]["source"], "lead-vocal-candidate")
        self.assertTrue(events[0]["curve"])

    def test_pitch_jump_splits_events_and_preserves_curves(self):
        frames = [frame(i * 0.01, 440.0 if i < 6 else 523.251) for i in range(12)]

        events = segment_events(frames, self.policy(max_pitch_jump_cents=80,
                                                    min_event_seconds=0.03))

        self.assertEqual(len(events), 2)
        self.assertLess(events[0]["pitch_hz_median"], 450)
        self.assertGreater(events[1]["pitch_hz_median"], 500)
        self.assertEqual(events[0]["lead_status"], "probable")

    def test_detector_fusion_marks_disagreement_ambiguous_without_claiming_truth(self):
        pyin = [frame(0.00, 440.0), frame(0.01, 441.0)]
        crepe = [frame(0.00, 466.164, detector="torchcrepe"),
                 frame(0.01, 467.0, detector="torchcrepe")]

        fused = fuse_detector_frames(pyin, crepe, self.policy(max_detector_disagreement_cents=30))

        self.assertEqual(len(fused), 2)
        self.assertEqual(fused[0]["lead_status"], "ambiguous")
        self.assertFalse(fused[0]["melody_eligible"])
        self.assertGreater(fused[0]["detector_disagreement_cents"], 30)
        self.assertEqual(fused[0]["source"], "lead-vocal-candidate")

    def test_missing_detector_pitch_is_ambiguous_and_json_finite(self):
        pyin = [frame(0.00, f0=None, confidence=None, voiced=False, eligible=False)]
        crepe = [frame(0.00, 440.0, detector="torchcrepe")]

        fused = fuse_detector_frames(pyin, crepe, self.policy())

        self.assertIsNone(fused[0]["detector_disagreement_cents"])
        self.assertEqual(fused[0]["lead_status"], "ambiguous")
        self.assertFalse(fused[0]["melody_eligible"])
        json.dumps(fused, allow_nan=False)

    def test_event_contract_rejects_invalid_order_and_eligibility(self):
        valid = segment_events([frame(0.00), frame(0.01), frame(0.02)],
                               self.policy(min_event_seconds=0.01))
        validate_events(valid, 1.0)

        with self.assertRaises(ValueError):
            validate_events([{**valid[0], "end": valid[0]["start"]}], 1.0)
        with self.assertRaises(ValueError):
            validate_events([{**valid[0], "eligibility": "eligible",
                              "lead_status": "ambiguous"}], 1.0)
        with self.assertRaises(ValueError):
            validate_events([{**valid[0], "curve": [{"t": math.nan, "f0_hz": 440.0}]}], 1.0)


if __name__ == "__main__":
    unittest.main()
