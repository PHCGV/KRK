import unittest

from krk_lab.evaluation import compare, gate, validate_reference, validate_corpus

NOTE_REFERENCE_TRACK_ID = 'sha256:' + 'a' * 64


def note_reference_provenance(**overrides):
    provenance = {
        'schema': 'krk.note-reference/v1',
        'recording_sha256': 'a' * 64,
        'source_type': 'human-annotation',
        'source': 'reviewed-chart.txt',
        'source_sha256': 'b' * 64,
        'rendition': 'studio',
        'target': 'nominal-vocal-notes',
        'independent': True,
        'reviewed': True,
        'reviewer': 'tester',
    }
    provenance.update(overrides)
    return provenance


def candidate_note(index, start, end, midi, eligibility='eligible'):
    hz = 440.0 * 2 ** ((midi - 69) / 12)
    return {'contract': 'krk.melody/v1', 'id': f'note-{index:04d}',
            'start': start, 'end': end, 'pitch_hz_median': hz,
            'pitch_midi_float': midi,
            'curve': [{'t': start, 'f0_hz': hz},
                      {'t': (start + end) / 2, 'f0_hz': hz}],
            'lead_status': 'probable', 'eligibility': eligibility}


def note_boundary_reference(bounds, excerpts=((0, 8),), uncertainties=()):
    return {'schema': 'krk.stage1/v1', 'kind': 'reference', 'track_id': NOTE_REFERENCE_TRACK_ID,
            'version': '1', 'reviewed': True, 'reviewer': 'tester', 'duration': 8,
            'excerpts': [{'kind': 'representative', 'start': start, 'end': end} for start, end in excerpts],
            'uncertainties': [{'start': start, 'end': end} for start, end in uncertainties],
            'note_reference': note_reference_provenance(),
            'note_events': [{'midi': 69, 'start': start, 'end': end} for start, end in bounds]}


class EvaluationTests(unittest.TestCase):
    def test_text_errors_and_absolute_timing_are_independent(self):
        reference = {'schema': 'krk.stage1/v1', 'kind': 'reference', 'track_id': 'test',
                     'version': '1', 'reviewed': True, 'reviewer': 'tester', 'duration': 3,
                     'excerpts': [{'kind': 'representative', 'start': 0, 'end': 3}],
                     'words': [{'text': 'hello', 'start': 1, 'end': 1.5}],
                     'melody': [{'t': 1, 'f0': 440, 'confidence': 1}], 'reading': [], 'uncertainties': []}
        predicted = {'words': [{'text': 'hello', 'start': 1.2, 'end': 1.7}],
                     'melody': [{'t': 1, 'f0': 880, 'confidence': 1}], 'reading': []}
        result = compare(reference, predicted, 'en')
        self.assertEqual(result['wer'], 0)
        self.assertAlmostEqual(result['timing_median_seconds'], .2)
        self.assertEqual(result['melody_median_cents'], 1200)
        self.assertEqual(result['melody_octave_invariant_median_cents'], 0)

    def test_empty_unreviewed_and_invalid_reference_are_not_ground_truth(self):
        with self.assertRaises(ValueError):
            validate_reference({'reviewed': False})
        self.assertEqual(gate({}, {'reviewed': False})['decision'], 'inconclusive')
        self.assertTrue(validate_corpus({'tracks': []}))

    def test_missing_metrics_and_numeric_failure_never_pass_filter(self):
        thresholds = {'reviewed': True, 'reviewer': 'owner', 'version': 'v1',
                      'limits': {'cer': {'max': .2}, 'melody_coverage': {'min': .8}}}
        self.assertEqual(gate({'cer': .1}, thresholds)['decision'], 'inconclusive')
        self.assertEqual(gate({'cer': .4, 'melody_coverage': 1}, thresholds)['decision'], 'rejected')
        self.assertEqual(gate({'cer': .1, 'melody_coverage': 1}, thresholds)['decision'], 'approved')

    def test_japanese_timing_uses_shared_boundaries_across_tokenizations(self):
        reference = {'schema': 'krk.stage1/v1', 'kind': 'reference', 'track_id': 'ja',
                     'version': '1', 'reviewed': True, 'reviewer': 'tester', 'duration': 3,
                     'excerpts': [{'kind': 'representative', 'start': 0, 'end': 3}],
                     'words': [{'text': '日本', 'start': 1, 'end': 2}], 'melody': [], 'reading': []}
        prediction = {'words': [{'text': '日', 'start': 1, 'end': 1.5}, {'text': '本', 'start': 1.5, 'end': 2}]}
        result = compare(reference, prediction, 'ja')
        self.assertEqual(result['cer'], 0)
        self.assertEqual(result['timing_coverage'], 1)
        self.assertEqual(result['timing_median_seconds'], 0)

    def test_note_chart_metrics_measure_coverage_and_semitone_classification(self):
        reference = {'schema': 'krk.stage1/v1', 'kind': 'reference', 'track_id': NOTE_REFERENCE_TRACK_ID,
                     'version': '1', 'reviewed': True, 'reviewer': 'tester', 'duration': 2,
                     'excerpts': [{'kind': 'representative', 'start': 0, 'end': 2}],
                     'note_reference': note_reference_provenance(),
                     'words': [], 'melody': [], 'note_events': [
                         {'midi': 69, 'start': 0, 'end': 1},
                         {'midi': 71, 'start': 1, 'end': 2}],
                     'reading': [], 'uncertainties': []}
        prediction = {'track_id': NOTE_REFERENCE_TRACK_ID, 'words': [], 'melody': [], 'reading': [], 'melody_events': [
            candidate_note(1, 0, 1, 69.2),
            candidate_note(2, 1.25, 1.75, 72)]}

        result = compare(reference, prediction, 'en')

        self.assertEqual(result['note_reference_duration_seconds'], 2)
        self.assertEqual(result['note_detected_duration_seconds'], 1.5)
        self.assertEqual(result['note_correct_duration_seconds'], 1)
        self.assertAlmostEqual(result['note_reference_coverage'], .75)
        self.assertAlmostEqual(result['note_class_accuracy'], 2 / 3)
        self.assertEqual(result['note_class_recall'], .5)
        self.assertAlmostEqual(result['note_median_abs_cents'], 20)
        self.assertEqual(result['note_p95_abs_cents'], 100)

    def test_preview_only_or_uncertain_note_events_do_not_count_as_reference_hits(self):
        reference = {'schema': 'krk.stage1/v1', 'kind': 'reference', 'track_id': NOTE_REFERENCE_TRACK_ID,
                     'version': '1', 'reviewed': True, 'reviewer': 'tester', 'duration': 2,
                     'excerpts': [{'kind': 'representative', 'start': 0, 'end': 2}],
                     'words': [], 'melody': [],
                     'note_reference': note_reference_provenance(),
                     'note_events': [{'midi': 69, 'start': 0, 'end': 2}],
                     'reading': [], 'uncertainties': [{'start': .5, 'end': 1.5}]}
        prediction = {'track_id': NOTE_REFERENCE_TRACK_ID, 'words': [], 'melody': [], 'reading': [], 'melody_events': [
            candidate_note(1, 0, .5, 69, 'preview-only'),
            candidate_note(2, .5, 1.5, 69),
            candidate_note(3, 1.5, 2, 69)]}

        result = compare(reference, prediction, 'en')

        self.assertEqual(result['note_reference_duration_seconds'], 1)
        self.assertEqual(result['note_detected_duration_seconds'], .5)
        self.assertEqual(result['note_correct_duration_seconds'], .5)
        self.assertAlmostEqual(result['note_reference_coverage'], .5)
        self.assertEqual(result['note_class_accuracy'], 1)

    def test_note_metrics_penalize_eligible_events_in_reviewed_silence(self):
        reference = {'schema': 'krk.stage1/v1', 'kind': 'reference', 'track_id': NOTE_REFERENCE_TRACK_ID,
                     'version': '1', 'reviewed': True, 'reviewer': 'tester', 'duration': 2,
                     'excerpts': [{'kind': 'representative', 'start': 0, 'end': 2}],
                     'note_reference': note_reference_provenance(),
                     'words': [], 'melody': [], 'note_events': [
                         {'midi': 69, 'start': 0, 'end': 1}],
                     'reading': [], 'uncertainties': []}
        prediction = {'track_id': NOTE_REFERENCE_TRACK_ID, 'words': [], 'melody': [], 'reading': [], 'melody_events': [
            candidate_note(1, 0, 1, 69),
            candidate_note(2, 1, 2, 72)]}

        result = compare(reference, prediction, 'en')

        self.assertEqual(result['note_detected_duration_seconds'], 2)
        self.assertEqual(result['note_false_positive_duration_seconds'], 1)
        self.assertAlmostEqual(result['note_precision'], .5)
        self.assertEqual(result['note_class_recall'], 1)

    def test_note_octave_metrics_count_only_paired_samples(self):
        reference = {'schema': 'krk.stage1/v1', 'kind': 'reference', 'track_id': NOTE_REFERENCE_TRACK_ID,
                     'version': '1', 'reviewed': True, 'reviewer': 'tester', 'duration': 2,
                     'excerpts': [{'kind': 'representative', 'start': 0, 'end': 2}],
                     'words': [], 'melody': [], 'reading': [],
                     'uncertainties': [{'start': 1.25, 'end': 1.5}],
                     'note_reference': note_reference_provenance(),
                     'note_events': [{'midi': 69, 'start': 0, 'end': 1.75}]}
        prediction = {'track_id': NOTE_REFERENCE_TRACK_ID, 'melody_events': [
            candidate_note(1, 0, .5, 81.5),        # +1 octave, exactly 50 cents away
            candidate_note(2, .5, .75, 45),        # -2 octaves
            candidate_note(3, .75, 1, 81.51),      # 51 cents from +1 octave
            candidate_note(4, 1, 1.1, 69),       # correct pitch
            candidate_note(5, 1.1, 1.25, 81, 'preview-only'),
            candidate_note(6, 1.25, 1.5, 81),       # uncertain reference
            candidate_note(7, 1.75, 2, 81)]}       # reviewed silence

        result = compare(reference, prediction, 'en')

        self.assertAlmostEqual(result['note_octave_invariant_median_cents'], 50)
        # 75 octave errors among 110 paired samples, including 10 exact-pitch samples.
        self.assertAlmostEqual(result['note_octave_error_rate'], 75 / 110)
        self.assertAlmostEqual(result['note_median_abs_cents'], 1250)

    def test_note_octave_metrics_are_undefined_without_coverage(self):
        reference = {'schema': 'krk.stage1/v1', 'kind': 'reference', 'track_id': NOTE_REFERENCE_TRACK_ID,
                     'version': '1', 'reviewed': True, 'reviewer': 'tester', 'duration': 2,
                     'excerpts': [{'kind': 'representative', 'start': 0, 'end': 2}],
                     'words': [], 'melody': [], 'reading': [], 'uncertainties': [],
                     'note_reference': note_reference_provenance(),
                     'note_events': [{'midi': 69, 'start': 0, 'end': 1}]}
        prediction = {'track_id': NOTE_REFERENCE_TRACK_ID, 'melody_events': [
            candidate_note(1, 1, 2, 81)]}

        result = compare(reference, prediction, 'en')

        self.assertEqual(result['note_reference_coverage'], 0)
        self.assertEqual(result['note_false_positive_duration_seconds'], 1)
        self.assertIsNone(result['note_octave_invariant_median_cents'])
        self.assertIsNone(result['note_octave_error_rate'])

    def test_note_boundary_pairs_use_largest_overlap_then_earlier_note(self):
        reference = note_boundary_reference([(1, 3), (3, 5), (5, 7)])
        prediction = {'track_id': NOTE_REFERENCE_TRACK_ID, 'melody_events': [
            candidate_note(1, 1, 1.5, 69),
            candidate_note(2, 1.5, 4.5, 69),
            candidate_note(3, 4.5, 6, 69)]}

        result = compare(reference, prediction, 'en')

        # The middle prediction overlaps the first two notes equally and takes
        # the earlier one. The last prediction takes the third note.
        self.assertEqual(result['note_boundary_pair_count'], 2)
        self.assertEqual(result['note_boundary_reference_count'], 3)
        self.assertEqual(result['note_boundary_prediction_count'], 3)
        self.assertEqual(result['note_boundary_start_count'], 2)
        self.assertEqual(result['note_boundary_end_count'], 2)
        self.assertEqual(result['note_boundary_sample_count'], 4)
        self.assertAlmostEqual(result['note_boundary_p95_seconds'], 1.425)

    def test_note_boundary_pairing_uses_only_reviewed_overlap(self):
        reference = note_boundary_reference([(1, 5), (5, 7)], uncertainties=((2, 5),))
        prediction = {'track_id': NOTE_REFERENCE_TRACK_ID, 'melody_events': [
            candidate_note(1, 1.5, 6.5, 69)]}

        result = compare(reference, prediction, 'en')

        # The second note has more reviewed overlap even though the first has
        # more raw overlap. Only the offset of the second note is observable.
        self.assertEqual(result['note_boundary_pair_count'], 1)
        self.assertEqual(result['note_boundary_start_count'], 0)
        self.assertEqual(result['note_boundary_end_count'], 1)
        self.assertAlmostEqual(result['note_boundary_p95_seconds'], .5)

    def test_note_boundary_requires_both_times_inside_same_reviewed_span(self):
        reference = note_boundary_reference([(1, 2), (2.5, 5), (5.25, 6.75)],
                                            excerpts=((1, 7),), uncertainties=((3, 4),))
        prediction = {'track_id': NOTE_REFERENCE_TRACK_ID, 'melody_events': [
            candidate_note(1, 1.2, 2.1, 69),
            candidate_note(2, 4.1, 4.75, 69),
            candidate_note(3, 5.5, 7, 69)]}

        result = compare(reference, prediction, 'en')

        # The first onset and third offset hit excerpt edges on opposite sides
        # of the comparison. The second onset comparison crosses uncertainty.
        self.assertEqual(result['note_boundary_pair_count'], 3)
        self.assertEqual(result['note_boundary_start_count'], 1)
        self.assertEqual(result['note_boundary_end_count'], 2)
        self.assertEqual(result['note_boundary_sample_count'], 3)
        self.assertAlmostEqual(result['note_boundary_p95_seconds'], .25)

    def test_note_boundary_p95_is_undefined_without_observable_edges(self):
        reference = note_boundary_reference([(1, 3)], excerpts=((1, 3),))
        for eligibility, expected_pairs in [('eligible', 1), ('preview-only', 0)]:
            with self.subTest(eligibility=eligibility):
                prediction = {'track_id': NOTE_REFERENCE_TRACK_ID, 'melody_events': [
                    candidate_note(1, 1, 3, 69, eligibility)]}

                result = compare(reference, prediction, 'en')

                self.assertEqual(result['note_boundary_pair_count'], expected_pairs)
                self.assertEqual(result['note_boundary_prediction_count'], expected_pairs)
                self.assertEqual(result['note_boundary_sample_count'], 0)
                self.assertIsNone(result['note_boundary_p95_seconds'])

    def test_note_chart_reference_rejects_polyphony_and_invalid_midi(self):
        reference = {'schema': 'krk.stage1/v1', 'kind': 'reference', 'track_id': NOTE_REFERENCE_TRACK_ID,
                     'version': '1', 'reviewed': True, 'reviewer': 'tester', 'duration': 3,
                     'excerpts': [{'kind': 'representative', 'start': 0, 'end': 3}],
                     'note_reference': note_reference_provenance(),
                     'words': [], 'melody': [], 'reading': [], 'uncertainties': [],
                     'note_events': [{'midi': 128, 'start': 0, 'end': 2},
                                     {'midi': 60, 'start': 1, 'end': 3}]}

        with self.assertRaisesRegex(ValueError, 'Invalid, polyphonic, or unordered'):
            validate_reference(reference)

        reference['note_events'] = [{'midi': 60, 'start': 0, 'end': 2},
                                    {'midi': 64, 'start': 1, 'end': 3}]
        with self.assertRaisesRegex(ValueError, 'Invalid, polyphonic, or unordered'):
            validate_reference(reference)

    def test_note_chart_requires_independent_source_and_exact_recording_hash(self):
        reference = {'schema': 'krk.stage1/v1', 'kind': 'reference',
                     'track_id': NOTE_REFERENCE_TRACK_ID, 'version': '1',
                     'reviewed': True, 'reviewer': 'tester', 'duration': 2,
                     'excerpts': [{'kind': 'representative', 'start': 0, 'end': 2}],
                     'words': [], 'melody': [], 'reading': [], 'uncertainties': [],
                     'note_events': [{'midi': 69, 'start': 0, 'end': 1}],
                     'note_reference': note_reference_provenance(recording_sha256='c' * 64)}

        with self.assertRaisesRegex(ValueError, 'recording hash'):
            validate_reference(reference)

        reference['note_reference'] = note_reference_provenance(independent=False)
        with self.assertRaisesRegex(ValueError, 'independent'):
            validate_reference(reference)

        reference['note_reference'] = note_reference_provenance(source_sha256='not-a-hash')
        with self.assertRaisesRegex(ValueError, 'source SHA-256'):
            validate_reference(reference)

    def test_note_chart_comparison_rejects_prediction_for_another_recording(self):
        reference = {'schema': 'krk.stage1/v1', 'kind': 'reference',
                     'track_id': NOTE_REFERENCE_TRACK_ID, 'version': '1',
                     'reviewed': True, 'reviewer': 'tester', 'duration': 2,
                     'excerpts': [{'kind': 'representative', 'start': 0, 'end': 2}],
                     'words': [], 'melody': [], 'reading': [], 'uncertainties': [],
                     'note_events': [{'midi': 69, 'start': 0, 'end': 1}],
                     'note_reference': note_reference_provenance()}
        prediction = {'track_id': 'sha256:' + 'c' * 64,
                      'words': [], 'melody': [], 'reading': [],
                      'melody_events': [candidate_note(1, 0, 1, 69)]}

        with self.assertRaisesRegex(ValueError, 'different recording'):
            compare(reference, prediction, 'en')
