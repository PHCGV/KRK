import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

from krk_lab.runner import run_stage
from krk_lab.storage import read_json
import psutil


class RunnerTests(unittest.TestCase):
    def test_reuse_checks_artifact_hash_and_ignores_partial_output(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            args = [sys.executable, '-c', "from pathlib import Path; Path('result.txt').write_text('complete')"]
            first = run_stage(root, 'example', args, {'config': 1})
            self.assertEqual(first['status'], 'completed')
            self.assertTrue(run_stage(root, 'example', args, {'config': 1})['cached'])
            artifact = root / first['directory'] / 'result.txt'
            artifact.write_text('corrupt')
            again = run_stage(root, 'example', args, {'config': 1})
            self.assertFalse(again['cached'])
            self.assertNotEqual(first['directory'], again['directory'])
            self.assertFalse(run_stage(root, 'example', args, {'config': 2})['cached'])

    def test_nonzero_exit_does_not_publish_or_cache(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            result = run_stage(root, 'failure', [sys.executable, '-c',
                "from pathlib import Path; Path('partial').write_text('x'); raise SystemExit(3)"], {})
            self.assertEqual(result['status'], 'failed')
            self.assertEqual(result['exit_code'], 3)
            self.assertFalse(list(root.glob('cache/*.json')))

    def test_cancel_terminates_child_and_marks_result(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            cancel = root / 'CANCEL'
            timer = threading.Timer(.2, lambda: cancel.touch())
            timer.start()
            started = time.monotonic()
            try:
                result = run_stage(root, 'slow', [sys.executable, '-c', 'import time; time.sleep(60)'], {}, cancel=cancel)
            finally:
                timer.join()
            self.assertEqual(result['status'], 'cancelled')
            self.assertLess(time.monotonic() - started, 5)
            self.assertFalse(list(root.glob('cache/*.json')))

    def test_worker_exit_cannot_leave_a_resistant_descendant_running(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            child_code = "import os,signal,time; from pathlib import Path; signal.signal(signal.SIGTERM, signal.SIG_IGN); Path('descendant.pid').write_text(str(os.getpid())); time.sleep(60)"
            parent_code = ("import subprocess,sys,time; from pathlib import Path; "
                           f"subprocess.Popen([sys.executable,'-c',{child_code!r}]); "
                           "\nwhile not Path('descendant.pid').exists(): time.sleep(.01)\n"
                           "Path('result.txt').write_text('done')")
            result = run_stage(root, 'descendant', [sys.executable, '-c', parent_code], {})
            self.assertEqual(result['status'], 'completed')
            try:
                child = psutil.Process(int((root / result['directory'] / 'descendant.pid').read_text()))
            except psutil.NoSuchProcess:
                child = None
            try:
                deadline = time.monotonic() + 2
                while child and child.is_running() and child.status() != psutil.STATUS_ZOMBIE and time.monotonic() < deadline:
                    time.sleep(.02)
                self.assertTrue(child is None or not child.is_running() or child.status() == psutil.STATUS_ZOMBIE)
            finally:
                if child and child.is_running() and child.status() != psutil.STATUS_ZOMBIE:
                    child.kill()
