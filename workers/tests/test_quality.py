"""Publication confidence must not confuse self-consistency with ground truth."""
from contextlib import chdir
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'experiments/stage-1'))
sys.path.insert(0, str(ROOT / 'workers'))

from krk_lab.pipeline import STAGES
from krk_lab.storage import digest, read_json, write_json
from krk_lab.worker import align_observed
from preparation import assemble


class PublicationQualityTests(unittest.TestCase):
    def publish_stage_results(self, directory, stage_data, *, filters=None, singing=False):
        records = {}
        for stage in STAGES:
            path = directory / (stage + '.json')
            write_json(path, stage_data[stage])
            records[stage] = {'path': str(path), 'sha256': digest(path)}
        job = {'track_id': 'synthetic-fixture', 'language': 'ja', 'duration': 10,
               'stage_results': records,
               'config': {'version': 'quality-test', 'filters': filters or {
                   'version': 'uncalibrated', 'reviewed': False, 'limits': {}}}}
        if singing:
            job['config']['singing'] = {'enabled': True}
        with chdir(directory):
            result = assemble(job)
        return result, read_json(directory / 'prediction.json')

    def publish_automatic_result(self, directory, *, filters=None):
        """All stage files are intact, but none has an independent reference."""
        stage_data = {
            'normalize': {},
            'separate': {},
            'transcribe': {'text': '朝の光', 'metrics': {'asr_mean_logprob': -.1}},
            'align': {
                'words': [{'text': '朝の光', 'start': 1, 'end': 2}],
                'lyrics_text': '朝の光\\n夜の鏡',
                'lyrics_provenance': {'status': 'not-found'},
                'metrics': {'alignment_coverage': 1, 'alignment_mean_score': .99,
                            'text_cer_against_asr': None},
            },
            'melody': {
                'melody': [{'t': 1, 'f0': 440, 'confidence': .99}],
                'metrics': {'melody_voiced_ratio': 1, 'melody_mean_confidence': .99},
            },
            'reading': {
                'reading': [{'text': '朝の光', 'reading': 'アサノヒカリ',
                             'start': 1, 'end': 2, 'unknown': False}],
                'metrics': {'reading_unknown_ratio': 0},
            },
        }
        return self.publish_stage_results(directory, stage_data, filters=filters)

    def test_rejected_fragment_prevents_approval_even_without_gaps_or_pending_notes(self):
        measurements = dict(cer=0, timing_p95_seconds=0, reading_cer=0, melody_median_cents=0)
        filters = dict(version='fixture', reviewed=True, reviewer='test',
                       limits={key: {'max': 1} for key in measurements})
        data = {stage: {} for stage in STAGES}
        data['align'] = {'words': [{'text': 'a', 'start': 1, 'end': 2}]}
        data['melody'] = {'melody': [{'t': 1, 'f0': 440, 'confidence': .9}]}
        for rejected in (0, 1):
            data['melody']['metrics'] = dict(measurements, lead_gaps=0, lead_coverage=.95,
                notes=1, supported_notes=1, total_lines=1, aligned_lines=1, rejected_fragments=rejected)
            with tempfile.TemporaryDirectory() as directory:
                result, prediction = self.publish_stage_results(Path(directory), data, filters=filters, singing=True)
            self.assertEqual(result['decision'], 'inconclusive' if rejected else 'approved')
            self.assertEqual(prediction['practice'], bool(rejected))

    def test_prediction_preserves_unicode_and_times_only_observed_lines(self):
        observed_surface = '  か\u3099くの cafe\u0301  Blue！  '
        repeated_surface = '灯りをたどる'
        surfaces = ['夜明けを待つ', observed_surface, repeated_surface, repeated_surface]
        source = '\n'.join(surfaces)
        asr = {
            'id': 'synthetic-asr-pass',
            'text': 'がくの café blue 灯りをたどる',
            'segments': [
                {'text': 'がくの café blue', 'start': 3, 'end': 4},
                {'text': '灯りをたどる', 'start': 7, 'end': 8},
            ],
        }
        stage_data = {
            'normalize': {},
            'separate': {},
            'transcribe': asr,
            'align': align_observed(asr, source, 'ja', 10),
            'melody': {'melody': [{'t': 3, 'f0': 440, 'confidence': .99}]},
            'reading': {},
        }
        with tempfile.TemporaryDirectory() as temporary:
            _, prediction = self.publish_stage_results(Path(temporary), stage_data)

        self.assertEqual(prediction['schema'], 'krk.prediction/v2')
        self.assertEqual(prediction['lyrics_text'], source)
        lines = prediction['lyrics_lines']
        self.assertEqual([line['surface'] for line in lines], surfaces)
        self.assertEqual([line['ordinal'] for line in lines], [0, 1, 2, 3])
        self.assertEqual(len({line['id'] for line in lines}), len(surfaces))
        self.assertEqual(
            [(line['status'], line['start'], line['end']) for line in lines],
            [('unmatched', None, None), ('aligned', 3, 4),
             ('unmatched', None, None), ('unmatched', None, None)],
        )
        for line in lines:
            with self.subTest(ordinal=line['ordinal']):
                self.assertEqual(''.join(token['surface'] for token in line['tokens']),
                                 line['surface'])
                self.assertTrue(all(token['start'] is None and token['end'] is None
                                    for token in line['tokens']))
                expected_evidence = ['synthetic-asr-pass'] if line['ordinal'] == 1 else []
                self.assertEqual(line.get('evidence_ids', []), expected_evidence)
        self.assertEqual(
            [(word['line_id'], word['text'], word['start'], word['end'], word['timing_scope'])
             for word in prediction['words']],
            [(lines[1]['id'], observed_surface, 3, 4, 'line')],
        )
        self.assertIs(prediction['alignment']['synthetic_timing'], False)
        self.assertEqual(prediction['quality']['text']['status'], 'unverified')
        self.assertEqual(prediction['quality']['alignment']['status'], 'unverified')

    def test_publication_exposes_separate_quality_dimensions_and_reasons(self):
        with tempfile.TemporaryDirectory() as temporary:
            result, prediction = self.publish_automatic_result(Path(temporary))
        self.assertIn('quality', result,
                      'Publication metadata must expose quality independently of raw metrics')
        self.assertEqual(result['quality'], prediction.get('quality'))
        self.assertEqual(prediction['lyrics_text'], '朝の光\\n夜の鏡')
        quality = result['quality']
        self.assertEqual(quality.get('schema'), 'krk.quality/v1')
        for dimension in ('text', 'alignment', 'reading', 'melody'):
            with self.subTest(dimension=dimension):
                self.assertIn(dimension, quality)
                self.assertEqual(quality[dimension]['status'], 'unverified')
                self.assertTrue(quality[dimension]['reasons'])

    def test_full_alignment_coverage_does_not_verify_automatic_lyrics(self):
        with tempfile.TemporaryDirectory() as temporary:
            result, prediction = self.publish_automatic_result(Path(temporary))
        self.assertEqual(prediction['metrics']['alignment_coverage'], 1)
        self.assertIn('quality', prediction,
                      'A fully aligned ASR transcript still needs explicit text uncertainty')
        self.assertEqual(prediction['quality']['text']['status'], 'unverified')
        self.assertNotEqual(result['decision'], 'approved')

    def test_reviewed_coverage_only_filter_cannot_approve_unverified_text(self):
        filters = {'version': 'coverage-only', 'reviewed': True,
                   'reviewer': 'deterministic-test-fixture',
                   'limits': {'alignment_coverage': {'min': .9}}}
        with tempfile.TemporaryDirectory() as temporary:
            result, prediction = self.publish_automatic_result(Path(temporary), filters=filters)
        self.assertEqual(result['decision'], 'inconclusive',
                         'Passing a structural metric is not evidence of correct lyrics')
        self.assertEqual(prediction['decision'], result['decision'])
        self.assertTrue(result['reasons'])


if __name__ == '__main__':
    unittest.main()
