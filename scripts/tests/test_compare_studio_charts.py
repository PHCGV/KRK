import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from compare_studio_charts import audit


class CoverageTests(unittest.TestCase):
    def test_partial_recovery_does_not_claim_the_entire_gap(self):
        before = {
            "track_id": "a",
            "duration": 1,
            "time_base": "seconds",
            "chart_diagnostics": {"lead_gaps": [[0.1, 0.6]]},
            "melody_events": [{"start": 0.15, "end": 0.35, "eligibility": "preview-only"}],
        }
        after = dict(
            before,
            melody_events=[
                {"start": 0.15, "end": 0.25, "eligibility": "eligible"},
                {"start": 0.25, "end": 0.35, "eligibility": "preview-only"},
                {"start": 0.45, "end": 0.75, "eligibility": "eligible"},
            ],
        )
        gap, note = audit(before, after)
        self.assertAlmostEqual(gap["recovered_seconds"], 0.25)
        self.assertAlmostEqual(gap["longest_uncovered"], 0.2)
        self.assertAlmostEqual(note["review_seconds"], 0.1)
        with self.assertRaises(ValueError):
            audit(before, dict(after, track_id="b"))
