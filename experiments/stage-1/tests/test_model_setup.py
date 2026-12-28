import hashlib
import io
import json
import os
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from krk_lab.model_setup import UVR_HASH_BYTES, fetch, uvr_model_hash, validate_url
import setup_models


class ModelSetupTests(unittest.TestCase):
    def test_large_whisper_resource_is_bounded_but_not_rejected_as_oversized(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, 'Unexpected resource size'):
                fetch('https://huggingface.co/model', Path(directory) / 'large.bin',
                      size=3_087_284_237, opener=lambda _: io.BytesIO(b'truncated fixture'))
    def test_concurrent_publication_cannot_overwrite_an_existing_resource(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / 'model.bin'
            original_link = os.link
            def competing_writer(source, destination):
                Path(destination).write_bytes(b'another complete resource')
                return original_link(source, destination)
            with patch('krk_lab.model_setup.os.link', side_effect=competing_writer):
                with self.assertRaises(FileExistsError):
                    fetch('https://huggingface.co/model', target, size=5,
                          opener=lambda _: io.BytesIO(b'model'))
            self.assertEqual(target.read_bytes(), b'another complete resource')

    def test_download_publishes_only_verified_bytes_and_reuses_valid_file(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / 'model.bin'
            body = b'owned model fixture'
            sha = hashlib.sha256(body).hexdigest()
            source = 'https://huggingface.co/owner/model/resolve/commit/model.bin'
            fetch(source, target, sha256=sha, size=len(body), opener=lambda _: io.BytesIO(body))
            self.assertEqual(target.read_bytes(), body)
            fetch(source, target, sha256=sha, size=len(body), opener=lambda _: self.fail('Cache redownloaded'))
            with self.assertRaises(ValueError):
                fetch(source, target, sha256='0' * 64, size=len(body))
            self.assertEqual(target.read_bytes(), body)

    def test_complete_verified_partial_is_recovered_without_network(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / 'model.pth'
            partial = Path(directory) / 'prior.download.partial'
            body = b'complete model left by a failed publication'
            partial.write_bytes(body)

            fetch('https://huggingface.co/model', target,
                  sha256=hashlib.sha256(body).hexdigest(), size=len(body),
                  opener=lambda _: self.fail('A verified partial should avoid another download'))

            self.assertEqual(target.read_bytes(), body)
            self.assertFalse(partial.exists())

    def test_bad_or_truncated_download_is_never_published(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / 'model.bin'
            with self.assertRaises(ValueError):
                fetch('https://huggingface.co/model', target, sha256='0' * 64, size=20,
                      opener=lambda _: io.BytesIO(b'incomplete'))
            self.assertFalse(target.exists())

    def test_uvr_model_identity_hash_is_verified_before_publication(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / 'model.pth'
            with self.assertRaisesRegex(ValueError, 'UVR model hash mismatch'):
                fetch('https://github.com/owner/repo/releases/model.pth', target,
                      uvr_md5='0' * 32, opener=lambda _: io.BytesIO(b'model bytes'))
            self.assertFalse(target.exists())

    def test_uvr_model_identity_hash_uses_the_last_10000_kibibytes(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / 'model.pth'
            target.write_bytes(b'a' * UVR_HASH_BYTES + b'expected tail')
            expected = hashlib.md5(b'a' * (UVR_HASH_BYTES - len(b'expected tail')) +
                                   b'expected tail', usedforsecurity=False).hexdigest()
            self.assertEqual(uvr_model_hash(target), expected)

    def test_bve_setup_records_uvr_attribution_and_upstream_hash(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / 'models'

            def fake_fetch(url, target, **checks):
                target = Path(target)
                target.parent.mkdir(parents=True, exist_ok=True)
                data = b'fixture'
                if target.name == 'vr_model_data.json':
                    data = json.dumps({'944950a9c5963a5eb70b445d67b7068a': {
                        'vr_model_param': '4band_v3_sn', 'primary_stem': 'Vocals',
                        'nout': 64, 'nout_lstm': 128, 'is_bv_model': True,
                        'is_bv_model_rebalanced': 0.9}}).encode()
                target.write_bytes(data)
                return hashlib.sha256(data).hexdigest()

            with patch('setup_models.fetch', side_effect=fake_fetch):
                setup_models.setup(root, ['separation-bve'])

            registry = json.loads((root / 'licenses.json').read_text(encoding='utf-8'))
            resource = registry['resources']['UVR-BVE-4B_SN-44100-1.pth']
            self.assertEqual(resource['upstream_uvr_md5'], '944950a9c5963a5eb70b445d67b7068a')
            self.assertTrue(resource['upstream_hash_verified'])
            self.assertIn('attribution', resource['declared_license'].lower())
            model_data = json.loads((root / 'vr_model_data.json').read_text(encoding='utf-8'))
            self.assertTrue(model_data['944950a9c5963a5eb70b445d67b7068a']['is_bv_model'])

    def test_network_destination_is_https_and_allowlisted(self):
        for value in ('http://huggingface.co/a', 'https://127.0.0.1/a', 'file:///tmp/a',
                      'https://huggingface.co.attacker.invalid/a', 'https://user:pass@huggingface.co/a'):
            with self.assertRaises(ValueError):
                validate_url(value)
        validate_url('https://release-assets.githubusercontent.com/file')
        validate_url('https://us.aws.cdn.hf.co/model')
