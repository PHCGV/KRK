import contextlib
import io
import json
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from krk_lab.cli import main
from krk_lab.media import inventory, synthetic
from krk_lab.pipeline import STAGES
from krk_lab.reporting import report
from krk_lab.storage import write_json


class TechnicalReportingTests(unittest.TestCase):
    def test_failed_benchmark_returns_error_and_stops_repetitions(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write_json(root / 'corpus.json', {'tracks': [{'id': 'fixture', 'path': 'fixture.wav'}]})
            failed = {'technical_status': 'failed', 'decision': 'failed', 'result_file': str(root / 'failed.json')}
            with patch('krk_lab.pipeline.prepare', return_value=failed) as prepare, contextlib.redirect_stdout(io.StringIO()):
                code = main(['benchmark', str(root / 'corpus.json'), str(root), 'fixture',
                             '--config', str(Path(__file__).resolve().parents[1] / 'config.json'),
                             '--root', str(root / 'runs'), '--technical'])
            self.assertNotEqual(code, 0)
            self.assertEqual(prepare.call_count, 1)

    def test_performance_repetitions_require_a_batch_and_uncached_complete_stages(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for batch, cached, complete, accepted in [('batch', False, True, True),
                                                       (None, False, True, False),
                                                       ('batch', True, True, False),
                                                       ('batch', False, False, False)]:
                for repetition in (1, 2, 3):
                    write_json(root / 'results' / f'{repetition}.json', {
                        'kind': 'result', 'track_id': 'same-track', 'language': 'en',
                        'purpose': 'final-validation', 'path': 'transcription', 'split': 'calibration',
                        'decision': 'inconclusive', 'config': {'version': 'test'},
                        'benchmark': {'id': batch, 'repetition': repetition, 'scope': 'complete-recording'},
                        'stages': [{'stage': stage, 'status': 'completed', 'cached': cached,
                                    'environment': {'platform': 'Linux-test'}}
                                   for stage in (STAGES if complete else STAGES[:-1])],
                    })
                summary = report(root)
                blocker = 'en/transcription/Linux: three full performance repetitions missing'
                self.assertEqual(blocker not in summary['blockers'], accepted, (batch, cached, complete))

    def test_cli_technical_subset_is_explicit_and_reports_partial_success(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'media' / 'sample.wav'
            synthetic(source, seconds=1)
            corpus = inventory(source.parent)
            track = corpus['tracks'][0]
            track['split'] = 'calibration'
            write_json(root / 'corpus.json', corpus)
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                code = main(['run', str(root / 'corpus.json'), str(source.parent), track['id'],
                             '--config', str(Path(__file__).resolve().parents[1] / 'config.json'),
                             '--root', str(root / 'runs'), '--technical', '--language', 'en',
                             '--stages', 'normalize'])
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(output.getvalue())['technical_status'], 'partial')
            summary = report(root / 'runs', corpus)
            self.assertEqual(summary['technical']['partial'], 1)
            self.assertIsNone(summary['groups'][0]['block_rate'])
            self.assertFalse(summary['stage2_release'])

    def test_repetitions_from_different_tracks_or_partial_runs_do_not_form_a_benchmark(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for repetition in (1, 2, 3):
                write_json(root / 'results' / f'{repetition}.json', {
                    'kind': 'result', 'track_id': f'track-{repetition}', 'language': 'en',
                    'purpose': 'final-validation', 'path': 'transcription', 'split': 'calibration',
                    'decision': 'inconclusive', 'config': {'version': 'test'},
                    'benchmark': {'id': 'same-batch', 'repetition': repetition, 'scope': 'complete-recording'},
                    'stages': [{'stage': stage, 'status': 'completed', 'environment': {'platform': 'Linux-test'}}
                               for stage in STAGES],
                })
            summary = report(root)
            self.assertIn('en/transcription/Linux: three full performance repetitions missing', summary['blockers'])
