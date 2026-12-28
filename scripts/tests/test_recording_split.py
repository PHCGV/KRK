import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from diagnose_studio_support import outside_training


class RecordingSplitTests(unittest.TestCase):
    def test_both_channels_and_all_excerpts_from_trained_song_are_removed(self):
        trained = [Path("singer_2_04-1.json")]
        files = [
            Path(x)
            for x in (
                "singer_2_01-0.json",
                "singer_2_07-1.json",
                "singer_21_04-1.json",
                "other_2_04-0.json",
            )
        ]
        self.assertEqual(outside_training(files, trained), files[2:])

    def test_missing_training_inventory_is_not_evidence_of_independence(self):
        with self.assertRaises(ValueError):
            outside_training([Path("singer_1_01-1.json")], [])

    def test_new_excerpts_reject_reused_audio_even_on_the_other_channel(self):
        from diagnose_studio_support import check_new_excerpts

        seen = [Path("singer_2_04-1.json")]
        check_new_excerpts([Path("singer_2_05-0.json")], seen)
        with self.assertRaises(ValueError):
            check_new_excerpts([Path("singer_2_04-0.json")], seen)

    def test_extra_training_audio_stays_within_existing_training_recordings(self):
        from diagnose_studio_support import check_training_excerpts

        train = [Path("singer_2_04-1.json")]
        evaluation = [Path("singer_2_06-1.json"), Path("other_1_01-1.json")]
        new = Path("singer_2_05-1.json")
        check_training_excerpts([new], train, evaluation)
        for invalid in (
            [new, new],
            [Path("singer_2_04-1.json")],
            [Path("singer_2_06-1.json")],
            [Path("singer_2_05-0.json")],
            [Path("singer_21_05-1.json")],
            [Path("other_1_05-1.json")],
        ):
            with self.subTest(files=invalid), self.assertRaises(ValueError):
                check_training_excerpts(invalid, train, evaluation)

    def test_duration_summary_separates_isolated_errors_and_long_runs(self):
        from diagnose_studio_support import error_runs

        counts = error_runs([True, False, True, True, False] + [True] * 13)
        self.assertEqual(counts["runs"], 3)
        self.assertEqual(counts["isolated_frames"], 1)
        self.assertEqual(counts["frames_in_long_runs"], 13)
        self.assertEqual(error_runs([])["runs"], 0)
