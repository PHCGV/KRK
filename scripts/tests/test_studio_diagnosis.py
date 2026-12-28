import unittest

from scripts.evaluate_studio import false_target_causes


class ReferenceDiagnosisTests(unittest.TestCase):
    def test_uses_vocal_label_and_resolves_ties_toward_prior_note(self):
        expected = [0, 57, 0, 60, 0, 0]
        result = false_target_causes(
            expected, {1, 2, 3, 4, 5}, ([5, 5, 2, 5, 1, 3], [0, 1, 1, 1, 1, 1])
        )
        self.assertEqual(
            result,
            {
                "false_nonvocal": 1,
                "false_fricative_affricate": 1,
                "false_stop": 1,
                "false_nearer_previous": 2,
                "false_nearer_next": 1,
            },
        )

    def test_missing_pitch_is_not_assigned_to_an_imaginary_note(self):
        result = false_target_causes([0], {1}, ([4], [1]))
        self.assertEqual(result, {"false_inhalation": 1, "false_no_pitch_in_clip": 1})

    def test_rejects_misaligned_labels(self):
        with self.assertRaises(ValueError):
            false_target_causes([57, 0], {1, 2}, ([5], [1, 0]))

    def test_changes_are_separated_from_inherited_errors(self):
        from scripts.evaluate_studio import missed_frames

        report = missed_frames([0, 57, 0, 59, 0, 60], {2, 4, 6}, {1, 2, 3}, {1, 4, 5})
        self.assertEqual(report["false_kept"], 1)
        self.assertEqual(report["false_added"], 1)
        self.assertEqual(report["false_removed"], 1)
        self.assertEqual(report["soft_recovered"], 1)
        self.assertEqual(report["soft_lost"], 1)
        self.assertEqual(report["soft_missing_before_and_after"], 1)

    def test_final_errors_retain_their_path_through_all_stages(self):
        from scripts.evaluate_studio import error_paths

        masks = [{1, 2, 4}, {1, 2, 4}, {1, 4}, {1, 4}, {1, 2}]
        paths = error_paths([0, 0, 57, 58], {3, 4}, masks)
        self.assertEqual(
            paths,
            {
                "false_path_11111": 1,
                "false_path_11001": 1,
                "soft_missing_path_00000": 1,
                "soft_missing_path_11110": 1,
            },
        )

    def test_only_marked_bends_can_widen_a_repaired_target(self):
        from scripts.evaluate_studio import score_target

        note = {
            "method": "swift-periodicity",
            "pitch_midi_float": 69,
            "curve": [
                {"t": 0.40, "target_midi": 65, "bend": True},
                {"t": 0.41, "target_midi": 64},
                {"t": 0.55, "target_midi": 65},
            ],
        }
        self.assertEqual(score_target(note, 0.41), 65)
        self.assertEqual(score_target(note, 0.55), 69)
        self.assertEqual(score_target(dict(note, method="imported"), 0.4), 69)
