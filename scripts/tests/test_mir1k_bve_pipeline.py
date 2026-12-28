import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.evaluate_mir1k_bve_pipeline import (compose_instrumental_with_bve_target,
                                                 condition_bve_mix, fit_to_timeline,
                                                 is_explicit_empty_vocal_output)


class BvePipelineCompositionTests(unittest.TestCase):
    def test_conditioning_matches_upstream_reduced_mix_equation(self):
        accompaniment = [[0.4, -0.2], [0.1, 0.3]]
        vocals = [[0.2, 0.5], [-0.4, 0.1]]

        result = condition_bve_mix(accompaniment, vocals, reduction_rate=0.9)

        for actual, expected in zip(result.tolist(), [[0.24, 0.48], [-0.39, 0.13]]):
            for sample, reference in zip(actual, expected):
                self.assertAlmostEqual(sample, reference, places=6)

    def test_conditioning_rejects_invalid_rate_and_misaligned_stems(self):
        for rate in (-0.01, 1.01, float('nan')):
            with self.subTest(rate=rate), self.assertRaises(ValueError):
                condition_bve_mix([[0.1, 0.2]], [[0.3, 0.4]], rate)
        with self.assertRaises(ValueError):
            condition_bve_mix([[0.1, 0.2]], [[0.3, 0.4], [0.5, 0.6]])

    def test_karaoke_composition_adds_only_bve_target_to_first_stage_instrumental(self):
        accompaniment = [[0.2, -0.1], [0.4, -0.3]]
        target = [[-0.1, 0.3], [0.1, 0.2]]

        result = compose_instrumental_with_bve_target(accompaniment, target)

        for actual, expected in zip(result.tolist(), [[0.1, 0.2], [0.5, -0.1]]):
            for sample, reference in zip(actual, expected):
                self.assertAlmostEqual(sample, reference, places=6)

    def test_composition_rejects_nonfinite_and_misaligned_stems(self):
        with self.assertRaises(ValueError):
            compose_instrumental_with_bve_target([[0.1, 0.2]], [[0.2, float('inf')]])
        with self.assertRaises(ValueError):
            compose_instrumental_with_bve_target([[0.1, 0.2]], [[0.2, 0.3], [0.4, 0.5]])

    def test_timeline_fit_changes_only_the_tail_and_records_padding(self):
        audio = [[0.1, -0.2], [0.3, -0.4]]

        aligned, adjustment = fit_to_timeline(audio, target_samples=3, sample_rate=100,
                                              tolerance_seconds=0.02)

        for actual, expected in zip(aligned[:2].tolist(), audio):
            for sample, reference in zip(actual, expected):
                self.assertAlmostEqual(sample, reference, places=6)
        self.assertEqual(aligned[2].tolist(), [0.0, 0.0])
        self.assertEqual(adjustment, {'original_samples': 2, 'target_samples': 3,
                                      'tail_padding_samples': 1, 'tail_trim_samples': 0})

    def test_timeline_fit_rejects_large_length_changes(self):
        with self.assertRaises(ValueError):
            fit_to_timeline([[0.1, 0.2]], target_samples=5, sample_rate=100,
                             tolerance_seconds=0.02)

    def test_timeline_fit_trims_only_the_end_when_output_is_longer(self):
        audio = [[0.1, -0.2], [0.3, -0.4], [0.5, -0.6]]

        aligned, adjustment = fit_to_timeline(audio, target_samples=2, sample_rate=100,
                                              tolerance_seconds=0.02)

        self.assertEqual(aligned.shape, (2, 2))
        for actual, expected in zip(aligned.tolist(), audio[:2]):
            for sample, reference in zip(actual, expected):
                self.assertAlmostEqual(sample, reference, places=6)
        self.assertEqual(adjustment, {'original_samples': 3, 'target_samples': 2,
                                      'tail_padding_samples': 0, 'tail_trim_samples': 1})

    def test_only_explicit_missing_near_silent_vocal_target_is_recoverable(self):
        log = ('Saving Vocals stem to track_(Vocals)_BVE.wav\n'
               'Warning: stem_source array is near-silent or empty.\n')
        self.assertTrue(is_explicit_empty_vocal_output(log, vocal_output_exists=False,
                                                       instrumental_output_exists=True))
        self.assertFalse(is_explicit_empty_vocal_output(log, vocal_output_exists=True,
                                                        instrumental_output_exists=True))
        self.assertFalse(is_explicit_empty_vocal_output(log, vocal_output_exists=False,
                                                        instrumental_output_exists=False))
        self.assertFalse(is_explicit_empty_vocal_output('FileNotFoundError', vocal_output_exists=False,
                                                        instrumental_output_exists=True))


if __name__ == '__main__':
    unittest.main()
