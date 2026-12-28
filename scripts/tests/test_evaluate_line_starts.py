import unittest

from scripts.evaluate_line_starts import compare_line_starts


def recording_pair(count=20):
    identity = {"recording_sha256": "a" * 64, "reference_text_sha256": "b" * 64}
    prediction = {
        **identity, "kind": "experimental-line-starts", "timeline_schema": "krk.timeline/v2",
        "recording_duration_seconds": 100,
        "lines": [
            {"ordinal": ordinal, "start": float(ordinal + 1), "status": "aligned"}
            for ordinal in range(count)
        ],
    }
    reference = {
        **identity, "schema": "krk.line-start-reference/v1",
        "reviewer": "synthetic reviewer", "reviewed": True, "independent": True,
        "anchors": [
            {"ordinal": ordinal, "start": float(ordinal + 1)}
            for ordinal in range(count)
        ],
    }
    return prediction, reference


class LineStartComparisonTests(unittest.TestCase):
    def test_counts_unmatched_and_missing_predictions_against_coverage(self):
        prediction, reference = recording_pair()
        prediction["lines"][0].update(status="unmatched", start=None)
        prediction["lines"][1].update(start=2.4)
        reference["anchors"][-1]["ordinal"] = None

        result = compare_line_starts(prediction, reference)

        self.assertEqual(result["reference_count"], 20)
        self.assertEqual(result["matched_count"], 18)
        self.assertEqual(result["coverage"], 0.9)
        self.assertAlmostEqual(result["p95_error_seconds"], 0.06)
        self.assertEqual(result["outcome"], "meets-line-start-targets")

    def test_high_error_fails_with_full_coverage(self):
        prediction, reference = recording_pair()
        prediction["lines"][0]["start"] = 1.8
        prediction["lines"][1]["start"] = 2.8

        result = compare_line_starts(prediction, reference)

        self.assertEqual(result["coverage"], 1)
        self.assertAlmostEqual(result["p95_error_seconds"], 0.8)
        self.assertEqual(result["outcome"], "below-targets")

    def test_median_at_exact_acceptance_limit_passes(self):
        prediction, reference = recording_pair()
        for ordinal, (line, anchor) in enumerate(zip(prediction["lines"], reference["anchors"])):
            anchor["start"] = 2 + ordinal * 0.001
            line["start"] = anchor["start"] + 0.350

        result = compare_line_starts(prediction, reference)

        self.assertAlmostEqual(result["median_error_seconds"], 0.350)
        self.assertEqual(result["outcome"], "meets-line-start-targets")

    def test_fewer_than_twenty_anchors_never_pass(self):
        result = compare_line_starts(*recording_pair(count=19))

        self.assertEqual(result["coverage"], 1)
        self.assertEqual(result["outcome"], "insufficient-reference")

    def test_no_pairs_has_undefined_errors(self):
        prediction, reference = recording_pair()
        for line in prediction["lines"]:
            line.update(status="unmatched", start=None)

        result = compare_line_starts(prediction, reference)

        self.assertEqual(result["coverage"], 0)
        self.assertIsNone(result["median_error_seconds"])
        self.assertIsNone(result["p95_error_seconds"])
        self.assertEqual(result["outcome"], "below-targets")

    def test_rejects_unreviewed_duplicate_and_mismatched_input(self):
        for field, value, message in (
            ("reviewed", False, "revisada"),
            ("recording_sha256", "c" * 64, "gravação"),
            ("reference_text_sha256", "c" * 64, "ordinais"),
            ("anchors", [{"ordinal": 0, "start": 1}, {"ordinal": 0, "start": 2}], "duplicado"),
        ):
            with self.subTest(field=field):
                prediction, reference = recording_pair()
                reference[field] = value
                with self.assertRaisesRegex(ValueError, message):
                    compare_line_starts(prediction, reference)
