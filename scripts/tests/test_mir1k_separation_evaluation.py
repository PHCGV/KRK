import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.evaluate_mir1k_separation import si_sdr_db, score_stem


class Mir1kSeparationMetricsTests(unittest.TestCase):
    def test_si_sdr_is_scale_invariant_for_a_clean_target(self):
        reference = [1.0, -1.0, 1.0, -1.0]
        self.assertEqual(si_sdr_db(reference, [3.0 * value for value in reference]), 120.0)

    def test_si_sdr_reports_zero_db_for_equal_power_orthogonal_interference(self):
        reference = [1.0, -1.0, 1.0, -1.0]
        interference = [1.0, 1.0, -1.0, -1.0]
        estimate = [left + right for left, right in zip(reference, interference)]
        self.assertAlmostEqual(si_sdr_db(reference, estimate), 0.0, places=8)

    def test_score_stem_measures_improvement_over_the_same_mixture(self):
        reference = [1.0, -1.0, 1.0, -1.0]
        mixture = [2.0, -2.0, 2.0, -2.0]
        estimate = [3.0 * value for value in reference]
        result = score_stem(reference, mixture, estimate)
        self.assertEqual(result['estimate_si_sdr_db'], 120.0)
        self.assertEqual(result['mixture_si_sdr_db'], 120.0)
        self.assertEqual(result['si_sdr_improvement_db'], 0.0)

    def test_si_sdr_rejects_malformed_or_silent_references(self):
        with self.assertRaises(ValueError):
            si_sdr_db([1.0], [1.0, 2.0])
        with self.assertRaises(ValueError):
            si_sdr_db([0.0, 0.0], [1.0, -1.0])
        with self.assertRaises(ValueError):
            si_sdr_db([1.0, float('nan')], [1.0, 0.0])


if __name__ == '__main__':
    unittest.main()
