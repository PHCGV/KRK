"""Real Linux/POSIX supervision; no model inference is substituted as evidence."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from lifecycle_fixtures import cleanup_tree, install_stage_fixture, read_tree, running_tree, wait_for

ROOT = Path(__file__).resolve().parents[2]


@unittest.skipIf(os.name == 'nt', 'POSIX executable fixture; Windows requires its native lifetime tests')
class SupervisionLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='krk-supervisor-lifecycle-')
        self.root = Path(self.temporary.name)
        self.output = self.root / 'stage.partial'
        self.job = self.root / 'job.json'
        self.job.write_text(json.dumps({'schema': 'krk.worker/v1', 'stage': 'separate',
            'job_id': 'fixture-job', 'attempt_id': 'fixture-attempt',
            'output': str(self.output), 'owner_pid': os.getpid(),
            'config': {'timeout_seconds': 30}}))
        fixture = install_stage_fixture(self.root / 'fixture-interpreter')
        self.log = (self.root / 'supervisor.log').open('w+')
        self.process = subprocess.Popen([sys.executable, str(ROOT / 'workers/supervise.py'),
            str(self.job), fixture], stdin=subprocess.PIPE, stdout=self.log, stderr=self.log)
        self.record = None
        self.addCleanup(self.cleanup)
        self.record = wait_for(lambda: read_tree(self.output / 'lifecycle-tree.json'),
                               description='real worker and descendant to start')
        self.assertEqual(len(running_tree(self.record)), 2)

    def cleanup(self):
        if self.process.stdin and not self.process.stdin.closed:
            self.process.stdin.close()
        if self.process.poll() is None:
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=5)
        if self.record:
            cleanup_tree(self.record)
        self.log.close()
        self.temporary.cleanup()

    def assert_cancelled_and_reaped(self):
        self.assertEqual(self.process.wait(timeout=8), 1)
        wait_for(lambda: not running_tree(self.record), description='the entire worker tree to exit')
        supervision = json.loads((self.output / 'supervision.json').read_text())
        self.assertEqual(supervision['status'], 'cancelled')
        self.assertNotEqual(supervision['exit_code'], 0)
        self.assertFalse((self.output / 'manifest.json').exists())
        self.assertFalse(self.output.with_suffix('').exists())

    def test_explicit_cancel_byte_terminates_sigterm_resistant_descendant(self):
        self.process.stdin.write(b'X')
        self.process.stdin.flush()
        self.assert_cancelled_and_reaped()

    def test_owner_pipe_eof_terminates_worker_tree_without_cancel_byte(self):
        self.process.stdin.close()
        self.assert_cancelled_and_reaped()


if __name__ == '__main__':
    unittest.main()
