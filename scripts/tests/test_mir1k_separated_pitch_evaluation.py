import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.evaluate_mir1k_separated_pitch import (
    detector_output_names,
    aggregate_note_class_metrics,
    reference_for_stem,
    summarize_note_class_metrics,
)


class SeparatedPitchReferenceTests(unittest.TestCase):
    def test_rmvpe_threshold_sweep_has_unique_reported_candidates(self):
        self.assertEqual(detector_output_names(['pyin', 'rmvpe'], [.03, .1, .2]),
                         ['pyin', 'rmvpe@0.03', 'rmvpe@0.10', 'rmvpe@0.20'])

    def test_vocal_stem_uses_manual_pitch_labels(self):
        reference, negative = reference_for_stem([0.0, 69.5, 70.0], 'vocals')
        self.assertEqual(reference, [0.0, 69.5, 70.0])
        self.assertFalse(negative)

    def test_instrumental_stem_is_a_negative_pitch_control(self):
        reference, negative = reference_for_stem([0.0, 69.5, 70.0], 'instrumental')
        self.assertEqual(reference, [0.0, 0.0, 0.0])
        self.assertTrue(negative)

    def test_unknown_stem_is_rejected(self):
        with self.assertRaises(ValueError):
            reference_for_stem([69.0], 'mix')


class NoteClassMetricTests(unittest.TestCase):
    def test_fractional_pitch_is_compared_as_nearest_equal_tempered_semitone(self):
        reference_hz = [440.0 * (2 ** (0.49 / 12))]

        metrics = summarize_note_class_metrics(reference_hz, [440.0])

        self.assertEqual(metrics['note_class_correct_frames'], 1)
        self.assertEqual(metrics['note_class_accuracy_on_reference_voiced'], 1.0)

    def test_octave_error_is_not_a_correct_midi_note_class(self):
        metrics = summarize_note_class_metrics([440.0], [880.0])

        self.assertEqual(metrics['note_class_correct_frames'], 0)
        self.assertEqual(metrics['note_class_octave_error_frames'], 1)
        self.assertEqual(metrics['note_class_recall'], 0.0)

    def test_false_voice_on_reference_silence_reduces_precision(self):
        metrics = summarize_note_class_metrics([440.0, 0.0], [440.0, 220.0])

        self.assertEqual(metrics['note_class_correct_frames'], 1)
        self.assertEqual(metrics['note_class_precision'], 0.5)
        self.assertEqual(metrics['note_class_recall'], 1.0)
        self.assertEqual(metrics['note_class_false_alarm_ratio'], 1.0)

    def test_negative_control_reports_note_candidates_without_claiming_accuracy(self):
        metrics = summarize_note_class_metrics([440.0, 220.0], [440.0, None], negative_control=True)

        self.assertIsNone(metrics['note_class_accuracy_on_reference_voiced'])
        self.assertIsNone(metrics['note_class_recall'])
        self.assertIsNone(metrics['note_class_precision'])
        self.assertEqual(metrics['note_class_negative_control_false_positive_ratio'], 0.5)

    def test_rejects_mismatched_or_invalid_pitch_frames(self):
        with self.assertRaisesRegex(ValueError, 'equal non-zero length'):
            summarize_note_class_metrics([440.0], [])
        with self.assertRaisesRegex(ValueError, 'Estimated pitch'):
            summarize_note_class_metrics([440.0], [float('nan')])

    def test_aggregate_pools_counts_before_computing_rates(self):
        first = summarize_note_class_metrics([440.0], [440.0])
        second = summarize_note_class_metrics([440.0, 0.0], [None, 220.0])

        metrics = aggregate_note_class_metrics([first, second])

        self.assertEqual(metrics['note_class_correct_frames'], 1)
        self.assertEqual(metrics['note_class_reference_frames'], 2)
        self.assertEqual(metrics['note_class_precision'], 0.5)
        self.assertEqual(metrics['note_class_recall'], 0.5)
        self.assertEqual(metrics['track_count'], 2)


if __name__ == '__main__':
    unittest.main()
