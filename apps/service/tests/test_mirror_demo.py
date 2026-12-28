"""Loopback demo tests with a synthetic prediction and, when supplied, the pinned WAV."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import tempfile
import time
import unittest
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


BINARY = Path(os.environ.get("KRK_SERVICE_BINARY", Path(__file__).resolve().parents[1] / 'build/krk-service'))
SOURCE_SHA256 = '9b642f2b542f3ecfbde077fb1348bf2259d9116b98049122ab2637ee928e5142'
INSTRUMENTAL_SHA256 = 'c070d77b39c4e2220b3af062fac57af9d54bbae876809abac6983a035c30a786'


class MirrorDemoTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='krk-mirror-demo-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.web = self.root / 'web'
        self.web.mkdir()
        (self.web / 'index.html').write_text('<title>Local demo fixture</title>')
        self.package = self.root / 'package'
        self.package.mkdir()
        self.manifest = self.package / 'manifest.json'
        self.prediction = self.package / 'prediction.json'
        self.audio = self.package / 'instrumental.wav'
        self.ordinary_root = self.root / 'must-stay-absent'
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            self.port = sock.getsockname()[1]
        self.base = f'http://127.0.0.1:{self.port}'
        self.prediction.write_text(json.dumps({
            'schema': 'krk.prediction/v2', 'track_id': 'mirror-demo', 'duration': 179.768912,
            'time_base': 'recording-start-seconds', 'decision': 'inconclusive',
            'quality': {'schema': 'krk.quality/v1', 'melody': {'status': 'unverified'}},
            'lyrics_provenance': {'manifest': {'authorized': False, 'source_sha256': SOURCE_SHA256}},
            'lyrics_lines': [], 'melody_events': [],
        }))

    def write_manifest(self, source=SOURCE_SHA256, instrumental=INSTRUMENTAL_SHA256):
        self.manifest.write_text(json.dumps({
            'schema': 'krk.demo-mirror/v1', 'source_sha256': source,
            'artifacts': {
                'instrumental': {'path': self.audio.name, 'sha256': instrumental},
                'prediction': {'path': self.prediction.name, 'sha256': hashlib.sha256(self.prediction.read_bytes()).hexdigest()},
            },
        }))

    def command(self):
        return [str(BINARY), '--demo-manifest', str(self.manifest), '--web', str(self.web), '--port', str(self.port),
                '--root', str(self.ordinary_root), '--config', str(self.root / 'no-config.json')]

    def request(self, path, headers=None, method='GET'):
        with urlopen(Request(self.base + path, headers=headers or {}, method=method), timeout=3) as response:
            return response.status, response.read()

    def assert_status(self, status, path, **kwargs):
        with self.assertRaises(HTTPError) as rejected:
            self.request(path, **kwargs)
        with rejected.exception as response:
            self.assertEqual(response.code, status)

    def test_rejects_other_recordings_and_other_instrumentals_without_opening_catalog(self):
        self.audio.write_bytes(b'synthetic non-pinned instrumental')
        self.write_manifest(source='0' * 64)
        rejected = subprocess.run(self.command(), capture_output=True, text=True, timeout=5)
        self.assertEqual(rejected.returncode, 1)
        self.assertIn('pinned recording', rejected.stderr)

        self.write_manifest(instrumental=hashlib.sha256(self.audio.read_bytes()).hexdigest())
        rejected = subprocess.run(self.command(), capture_output=True, text=True, timeout=5)
        self.assertEqual(rejected.returncode, 1)
        self.assertIn('pinned instrumental 08', rejected.stderr)
        self.assertFalse(self.ordinary_root.exists())

    @unittest.skipUnless(os.getenv('KRK_MIRROR_DEMO_WAV'), 'Set KRK_MIRROR_DEMO_WAV to the local instrumental 08')
    def test_serves_only_pinned_assets_in_loopback_and_fails_closed_after_change(self):
        shutil.copyfile(os.environ['KRK_MIRROR_DEMO_WAV'], self.audio)
        self.write_manifest()
        process = subprocess.Popen(self.command(), stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)

        def stop():
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=5)
            process.stderr.close()

        self.addCleanup(stop)
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            if process.poll() is not None:
                self.fail(process.stderr.read())
            try:
                status, payload = self.request('/api/demo/mirror', headers={'Origin': self.base})
                break
            except URLError:
                time.sleep(.05)
        else:
            self.fail('Mirror demo never became ready')

        snapshot = json.loads(payload)
        self.assertEqual((status, snapshot['track_id'], snapshot['mode']), (200, 'mirror-demo', 'experimental'))
        self.assertEqual(snapshot['source_sha256'], SOURCE_SHA256)
        self.assertEqual(set(snapshot['artifacts']), {'instrumental', 'prediction'})
        self.assertIn(b'Local demo fixture', self.request('/')[1])
        with self.audio.open('rb') as asset:
            self.assertEqual(self.request(snapshot['artifacts']['instrumental'], {'Range': 'bytes=0-31'}),
                             (206, asset.read(32)))
        self.assertEqual(self.request(snapshot['artifacts']['prediction']), (200, self.prediction.read_bytes()))
        for path in ('/api/tracks', '/api/profiles', '/api/events/ws', '/api/demo/mirror/artifacts/guide'):
            self.assert_status(404, path)
        self.assert_status(403, '/api/demo/mirror', method='POST')
        self.assert_status(403, '/api/demo/mirror', headers={'Origin': 'http://localhost:5174'})
        self.assert_status(403, '/api/demo/mirror', headers={'Sec-Fetch-Site': 'cross-site'})
        self.assertFalse(self.ordinary_root.exists())

        with self.audio.open('r+b') as asset:
            first = asset.read(1)
            asset.seek(0)
            asset.write(bytes([first[0] ^ 1]))
        self.assert_status(404, snapshot['artifacts']['instrumental'])


if __name__ == '__main__':
    unittest.main()
