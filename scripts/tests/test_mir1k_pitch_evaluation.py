import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.evaluate_mir1k_pitch import (align_reference_frames, parse_pitch_reference,
                                           select_tracks_for_split, summarize_pitch_metrics)


class Mir1kReferenceTests(unittest.TestCase):
    def test_split_selection_is_by_speaker_order_and_keeps_holdout_out_of_calibration(self):
        items = [{'id': f'speaker-{index}'} for index in range(20)]

        calibration, calibration_ids, split_index = select_tracks_for_split(items, 'calibration')
        evaluation, evaluation_ids, same_split_index = select_tracks_for_split(items, 'evaluation')

        self.assertEqual(split_index, 15)
        self.assertEqual(same_split_index, split_index)
        self.assertEqual([item['id'] for item in calibration], [f'speaker-{i}' for i in range(15)])
        self.assertEqual([item['id'] for item in evaluation], [f'speaker-{i}' for i in range(15, 20)])
        self.assertTrue(all(calibration_ids[item['id']] == 'calibration' for item in calibration))
        self.assertTrue(all(evaluation_ids[item['id']] == 'evaluation' for item in evaluation))

    def test_split_selection_validates_empty_and_unknown_splits(self):
        with self.assertRaises(ValueError):
            select_tracks_for_split([], 'all')
        with self.assertRaises(ValueError):
            select_tracks_for_split([{'id': 'a'}], 'testing')

    def test_parses_finite_fractional_midi_and_unvoiced_zero(self):
        self.assertEqual(parse_pitch_reference('0\n69.25\n57\n'), [0.0, 69.25, 57.0])

    def test_rejects_non_finite_or_out_of_range_pitch_labels(self):
        for contents in ('nan\n', 'inf\n', '-1\n', '128\n', ''):
            with self.subTest(contents=contents), self.assertRaises(ValueError):
                parse_pitch_reference(contents)

    def test_aligns_twenty_ms_reference_frames_to_ten_ms_predictions(self):
        frames = [
            {'t': index * .01, 'f0': value, 'eligible': value is not None}
            for index, value in enumerate([None, None, 440.0, None, 440.0])
        ]
        reference, predicted = align_reference_frames([0, 69], frames)
        self.assertEqual(reference, [0.0, 440.0])
        self.assertEqual(predicted, [440.0, 440.0])

    def test_pitch_metrics_count_voicing_false_alarms_and_pitch_errors(self):
        reference, predicted = align_reference_frames(
            [69, 69, 0, 0],
            [{'t': index * .01, 'f0': value, 'eligible': value is not None}
             for index, value in enumerate([None, None, 440.0, None, 440.0, None, None, None, 440.0])],
        )

        metrics = summarize_pitch_metrics(reference, predicted)

        self.assertEqual(metrics['reference_voiced_frames'], 2)
        self.assertEqual(metrics['correct_pitch_frames_50c'], 2)
        self.assertEqual(metrics['rpa_50c'], 1.0)
        self.assertAlmostEqual(metrics['voicing_precision'], 2 / 3)
        self.assertEqual(metrics['voicing_recall'], 1.0)
        self.assertEqual(metrics['voicing_false_alarm_frames'], 1)

    def test_negative_control_uses_no_vocal_reference(self):
        metrics = summarize_pitch_metrics(
            [440.0, 0.0, 0.0], [220.0, 330.0, None], negative_control=True)

        self.assertEqual(metrics['reference_voiced_frames'], 0)
        self.assertEqual(metrics['voicing_false_alarm_frames'], 2)
        self.assertEqual(metrics['negative_control_false_positive_ratio'], 2 / 3)
        self.assertIsNone(metrics['rpa_50c'])


if __name__ == '__main__':
    unittest.main()
