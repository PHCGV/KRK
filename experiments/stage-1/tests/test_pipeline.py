import copy
import tempfile
import unittest
from pathlib import Path

from krk_lab.pipeline import prepare, validate_config, model_inventory
from krk_lab.media import inventory, synthetic
from krk_lab.storage import read_json

CONFIG = Path(__file__).resolve().parents[1] / 'config.json'


class PipelineTests(unittest.TestCase):
    def test_partial_model_download_is_not_an_inference_resource(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'valid.bin').write_bytes(b'model')
            (root / 'tmp123.download.partial').write_bytes(b'incomplete')
            self.assertEqual([m['path'] for m in model_inventory(root)], ['valid.bin'])

    def test_normalization_is_reused_and_incomplete_pipeline_not_approved(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'media' / 'teste 日本語.wav'
            synthetic(source, seconds=1)
            track = inventory(source.parent)['tracks'][0]
            track.update(language='en', split='calibration', reviewed=True)
            track['authorization'] = {'status': 'authorized', 'source': 'synthetic', 'evidence': 'generated locally'}
            result = prepare(source, track, read_json(CONFIG), root / 'runs', stages=['normalize'], model_root=root / 'models')
            self.assertEqual(result['decision'], 'inconclusive')
            self.assertEqual(result['stages'][0]['status'], 'completed')
            again = prepare(source, track, read_json(CONFIG), root / 'runs', stages=['normalize'], model_root=root / 'models')
            self.assertTrue(again['stages'][0]['cached'])

    def test_evaluation_and_authorization_are_checked_before_processing(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'media' / 'tone.wav'
            synthetic(source, seconds=1)
            track = inventory(source.parent)['tracks'][0]
            track.update(language='en', split='evaluation')
            result = prepare(source, track, read_json(CONFIG), root / 'runs')
            self.assertEqual(result['decision'], 'blocked')
            self.assertEqual(result['stages'], [])

    def test_invalid_config_is_rejected(self):
        config = read_json(CONFIG)
        config['chunk_seconds'] = 0
        with self.assertRaises(ValueError):
            validate_config(config)

    def test_technical_run_preserves_pending_review_and_never_approves(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'media' / 'unreviewed 日本語.wav'
            synthetic(source, seconds=1)
            track = inventory(source.parent)['tracks'][0]
            track.update(language_candidate='ja', split='calibration')
            original = copy.deepcopy(track)
            result = prepare(source, track, read_json(CONFIG), root / 'runs',
                             stages=['normalize'], technical=True)
            self.assertEqual(result['stages'][0]['status'], 'completed')
            self.assertEqual(result['decision'], 'inconclusive')
            self.assertEqual(result['purpose'], 'technical-validation')
            self.assertEqual(result['language'], 'ja')
            self.assertTrue(result['metadata_warnings'])
            self.assertEqual(track, original)

    def test_technical_mode_cannot_open_holdouts_or_ignore_audio_hash(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'media' / 'reserved.wav'
            synthetic(source, seconds=1)
            track = inventory(source.parent)['tracks'][0]
            track.update(language_candidate='en', split='evaluation')
            result = prepare(source, track, read_json(CONFIG), root / 'holdout', technical=True)
            self.assertEqual(result['decision'], 'blocked')
            self.assertEqual(result['stages'], [])
            track.update(split='calibration', sha256='0' * 64)
            result = prepare(source, track, read_json(CONFIG), root / 'changed', technical=True)
            self.assertEqual(result['decision'], 'blocked')
            self.assertEqual(result['stages'], [])

    def test_technical_language_must_be_available_or_explicit(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'media' / 'unknown.wav'
            synthetic(source, seconds=1)
            track = inventory(source.parent)['tracks'][0]
            track['split'] = 'calibration'
            result = prepare(source, track, read_json(CONFIG), root / 'unknown', technical=True)
            self.assertEqual(result['decision'], 'blocked')
            result = prepare(source, track, read_json(CONFIG), root / 'explicit',
                             technical=True, language='en', stages=['normalize'])
            self.assertEqual(result['stages'][0]['status'], 'completed')
            self.assertIsNone(track['language'])
