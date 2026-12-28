import sys
from pathlib import Path
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.compare_pitch_sources import (build_pitch_comparison, build_window_filter,
                                           ordered_regions, resolve_bve_lead_difference,
                                           resolve_candidate_stems,
                                           summarize_pitch_result)
from krk_lab.storage import digest


def pitch_frame(*, voiced=False, eligible=False, ambiguous=False, confidence=0.1):
    return {
        'contract': 'krk.pitch-frame/v2',
        'f0': 440.0 if voiced else None,
        'voiced': voiced,
        'melody_eligible': eligible,
        'lead_status': 'ambiguous' if ambiguous else 'probable',
        'native_confidence': confidence,
    }


class PitchSummaryTests(unittest.TestCase):
    def test_summary_reports_detector_coverage_not_note_accuracy(self):
        result = {
            'melody_contract': 'krk.melody/v1',
            'melody': [
                pitch_frame(voiced=True, eligible=True, confidence=.8),
                pitch_frame(voiced=True, ambiguous=True, confidence=.4),
                pitch_frame(),
            ],
            'melody_events': [
                {'eligibility': 'eligible', 'lead_status': 'probable'},
                {'eligibility': 'ineligible', 'lead_status': 'ambiguous'},
            ],
            'metrics': {'melody_detector_disagreement_ratio': .5},
        }

        summary = summarize_pitch_result(result)

        self.assertEqual(summary['frame_count'], 3)
        self.assertEqual(summary['voiced_frame_count'], 2)
        self.assertEqual(summary['eligible_frame_count'], 1)
        self.assertEqual(summary['ambiguous_frame_count'], 1)
        self.assertEqual(summary['event_count'], 2)
        self.assertEqual(summary['eligible_event_count'], 1)
        self.assertNotIn('accuracy', summary)
        self.assertNotIn('note_error_cents', summary)

    def test_rejects_unknown_pitch_contract_instead_of_summarizing_it(self):
        with self.assertRaisesRegex(ValueError, 'contract'):
            summarize_pitch_result({
                'melody_contract': 'krk.melody/v999',
                'melody': [], 'melody_events': [],
            })

    def test_comparison_is_explicitly_exploratory_without_reference(self):
        summary = {
            'frame_count': 1,
            'voiced_frame_count': 0,
            'voiced_ratio': 0,
            'eligible_frame_count': 0,
            'eligible_ratio': 0,
            'ambiguous_frame_count': 0,
            'ambiguous_ratio': 0,
            'event_count': 0,
            'eligible_event_count': 0,
            'mean_native_confidence': None,
            'detector_disagreement_ratio': None,
        }
        document = build_pitch_comparison(
            recording_sha256='a' * 64,
            candidates={
                'stage1-vocal': {**summary, 'review_window_audio_sha256': 'b' * 64},
                'stage2-vocal': {**summary, 'review_window_audio_sha256': 'c' * 64},
            },
        )

        self.assertEqual(document['status'], 'exploratory-no-independent-note-reference')
        self.assertIsNone(document['independent_note_reference'])
        self.assertEqual(document['review_window_audio_sha256_by_candidate'], {
            'stage1-vocal': 'b' * 64, 'stage2-vocal': 'c' * 64,
        })
        self.assertNotIn('winner', document)
        self.assertNotIn('accuracy', document)

    def test_review_windows_are_chronologically_sorted_before_stitching(self):
        regions = [{'start': 46, 'end': 50}, {'start': 11, 'end': 14},
                   {'start': 63, 'end': 66}, {'start': 27, 'end': 31}]

        ordered = ordered_regions(regions)
        graph = build_window_filter(regions)

        self.assertEqual([(item['start'], item['end']) for item in ordered],
                         [(11, 14), (27, 31), (46, 50), (63, 66)])
        self.assertIn('asplit=4', graph)
        self.assertIn('start=11.000000000:end=14.000000000', graph)
        self.assertIn('start=27.000000000:end=31.000000000', graph)
        self.assertIn('concat=n=7:v=0:a=1[out]', graph)

    def test_overlapping_review_regions_are_rejected(self):
        with self.assertRaisesRegex(ValueError, 'overlap'):
            ordered_regions([{'start': 1, 'end': 4}, {'start': 3, 'end': 6}])

    def test_manifest_cannot_escape_managed_attempt_root(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            runs = root / 'runs'
            report = root / 'report'
            report.mkdir()
            with self.assertRaisesRegex(ValueError, 'escapes'):
                resolve_candidate_stems(
                    report,
                    {'execution': {'directory': '../outside'}},
                    {'first_stage_vocals_sha256': 'a' * 64,
                     'second_stage_vocal_stem_sha256': 'b' * 64},
                    runs,
                )

    def test_manifest_stems_must_match_the_recorded_hashes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            run_dir = root / 'runs' / 'attempts' / 'attempt-1'
            report = root / 'report'
            run_dir.mkdir(parents=True)
            report.mkdir()
            stage1 = run_dir / 'vocals.wav'
            stage2 = report / 'conditioned-vocal-candidate.wav'
            stage1.write_bytes(b'first stem')
            stage2.write_bytes(b'second stem')

            resolved = resolve_candidate_stems(
                report,
                {'execution': {'directory': 'attempts/attempt-1'}},
                {'first_stage_vocals_sha256': digest(stage1),
                 'second_stage_vocal_stem_sha256': digest(stage2)},
                root / 'runs',
            )

            self.assertEqual(resolved, (stage1, stage2))

    def test_bve_manifest_uses_unclassified_residual_as_pitch_input(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            run_dir = root / 'runs' / 'attempts' / 'attempt-bve'
            report = root / 'report'
            run_dir.mkdir(parents=True)
            report.mkdir()
            stage1 = run_dir / 'vocals.wav'
            bve_residual = report / 'bve-residual-candidate.wav'
            stage1.write_bytes(b'first-stage vocal stem')
            bve_residual.write_bytes(b'BVE residual: role unclassified')

            resolved = resolve_candidate_stems(
                report,
                {'execution': {'directory': 'attempts/attempt-bve'}},
                {'strategy': 'bve-direct-model-pass',
                 'first_stage_vocals_sha256': digest(stage1),
                 'residual_candidate_path': bve_residual.name,
                 'residual_candidate_sha256': digest(bve_residual)},
                root / 'runs',
            )

            self.assertEqual(resolved, (stage1, bve_residual))

    def test_bve_manifest_resolves_hash_bound_rebalance_difference_candidate(self):
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / 'report'
            report.mkdir()
            difference = report / 'bve-lead-difference-candidate.wav'
            difference.write_bytes(b'BVE output minus master vocal; role unverified')

            resolved = resolve_bve_lead_difference(report, {
                'lead_difference_candidate_path': difference.name,
                'lead_difference_candidate_sha256': digest(difference),
            })

            self.assertEqual(resolved, difference)

    def test_bve_rebalance_difference_path_must_stay_in_report_and_match_hash(self):
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / 'report'
            report.mkdir()
            with self.assertRaisesRegex(ValueError, 'escapes'):
                resolve_bve_lead_difference(report, {
                    'lead_difference_candidate_path': '../outside.wav',
                    'lead_difference_candidate_sha256': 'a' * 64,
                })

    def test_bve_pitch_manifest_rejects_unclassified_residual_path_traversal(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            report = root / 'report'
            report.mkdir()
            run_dir = root / 'runs' / 'attempts' / 'attempt-bve'
            run_dir.mkdir(parents=True)
            with self.assertRaisesRegex(ValueError, 'escapes'):
                resolve_candidate_stems(
                    report,
                    {'execution': {'directory': 'attempts/attempt-bve'}},
                    {'strategy': 'bve-direct-model-pass',
                     'first_stage_vocals_sha256': 'a' * 64,
                     'residual_candidate_path': '../outside.wav',
                     'residual_candidate_sha256': 'b' * 64},
                    root / 'runs',
                )


if __name__ == '__main__':
    unittest.main()
