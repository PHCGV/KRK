import sys
import tempfile
import unittest
from pathlib import Path

from preflight import check_process, check_models
from krk_lab.storage import digest, write_json


class PreflightTests(unittest.TestCase):
    def test_real_import_failure_and_offline_guard_are_visible(self):
        self.assertEqual(check_process(sys.executable, 'import json')['status'], 'ready')
        failed = check_process(sys.executable, 'import krk_intentionally_absent_dependency')
        self.assertEqual(failed['status'], 'failed')
        self.assertIn('ModuleNotFoundError', failed['detail'])
        offline = check_process(sys.executable, "import socket; socket.create_connection(('example.com', 443))")
        self.assertEqual(offline['status'], 'failed')
        self.assertIn('Network disabled', offline['detail'])

    def test_timeout_and_missing_executable_are_reported(self):
        self.assertEqual(check_process(sys.executable, 'import time; time.sleep(5)', timeout=.1)['status'], 'failed')
        self.assertEqual(check_process('/krk/no-such-python', '')['status'], 'failed')

    def test_model_hash_and_required_assets_must_match(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            model = root / 'model.bin'
            model.write_bytes(b'model')
            manifest = {'resources': {'model.bin': {'sha256': digest(model), 'bytes': 5}}}
            write_json(root / 'licenses.json', manifest)
            self.assertEqual(check_models(root, ['model.bin'])['status'], 'ready')
            self.assertEqual(check_models(root, ['absent.bin'])['status'], 'failed')
            model.write_bytes(b'other')
            self.assertEqual(check_models(root, ['model.bin'])['status'], 'failed')
