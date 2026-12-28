import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'experiments/stage-1'))
from krk_lab.media import synthetic
from krk_lab.storage import digest


class WorkerTests(unittest.TestCase):
    def test_inspection_uses_real_decode_and_preserves_unicode_source(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / '日本語 (teste).wav'
            synthetic(source, seconds=1)
            before = digest(source)
            job = root / 'job.json'
            output = root / 'attempt.partial'
            job.write_text(json.dumps({'schema': 'krk.worker/v1', 'job_id': 'j1',
                'attempt_id': 'a1', 'stage': 'inspect', 'audio': str(source),
                'output': str(output), 'config': {}}))
            process = subprocess.run([sys.executable, str(ROOT / 'workers/entry.py'), str(job)], capture_output=True)
            self.assertEqual(process.returncode, 0, process.stderr.decode())
            manifest = json.loads((output / 'manifest.json').read_text())
            self.assertEqual(manifest['stage'], 'inspect')
            self.assertEqual(manifest['data']['sha256'], before)
            self.assertEqual(digest(source), before)
            self.assertEqual(manifest['data']['media']['sample_rate'], 16000)

    def test_corrupt_audio_is_not_success(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / 'broken.mp3'
            source.write_bytes(b'not audio')
            job = root / 'job.json'
            output = root / 'attempt.partial'
            job.write_text(json.dumps({'schema': 'krk.worker/v1', 'job_id': 'j2',
                'attempt_id': 'a2', 'stage': 'inspect', 'audio': str(source),
                'output': str(output), 'config': {}}))
            process = subprocess.run([sys.executable, str(ROOT / 'workers/entry.py'), str(job)], capture_output=True)
            self.assertNotEqual(process.returncode, 0)
            self.assertFalse((output / 'manifest.json').exists())


if __name__ == '__main__':
    unittest.main()
