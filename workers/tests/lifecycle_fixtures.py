"""Explicit non-musical heavy-stage fixture for process-lifetime tests only.

The fixture creates a real descendant that ignores SIGTERM. It never produces a
musical result or successful manifest. Real supervisors must cancel both PIDs.
"""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

import psutil


def wait_for(predicate, timeout=12, description='condition'):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        result = predicate()
        if result:
            return result
        time.sleep(.025)
    raise AssertionError('Timed out waiting for ' + description)


def install_stage_fixture(path):
    """Install an executable Python shim in the test's temporary directory."""
    path = Path(path)
    path.write_text('#!' + sys.executable + '\n' + Path(__file__).read_text(), encoding='utf-8')
    path.chmod(0o700)
    return str(path)


def process_identity(pid):
    process = psutil.Process(pid)
    return {'pid': pid, 'created': process.create_time()}


def is_alive(identity):
    try:
        process = psutil.Process(identity['pid'])
        return (process.create_time() == identity['created']
                and process.status() != psutil.STATUS_ZOMBIE)
    except psutil.NoSuchProcess:
        return False


def running_tree(record):
    return [identity for identity in (record['worker'], record['descendant']) if is_alive(identity)]


def read_tree(path):
    try:
        return json.loads(Path(path).read_text())
    except (OSError, json.JSONDecodeError):
        return None


def cleanup_tree(record):
    """Only target this fixture's recorded PIDs, with creation-time checks."""
    for identity in reversed(running_tree(record)):
        try:
            psutil.Process(identity['pid']).kill()
        except psutil.NoSuchProcess:
            pass


def fixture_main():
    if sys.argv[1] == '--descendant':
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        Path(sys.argv[2]).write_text('ready')
        while True:
            time.sleep(.1)
    # The configured interpreter receives workers/entry.py and then the job.
    job = json.loads(Path(sys.argv[-1]).read_text())
    output = Path(job['output'])
    output.mkdir(parents=True, exist_ok=True)
    ready = output / 'lifecycle-descendant.ready'
    descendant = subprocess.Popen([sys.executable, __file__, '--descendant', str(ready)])
    wait_for(ready.exists, description='fixture descendant')
    record = {'fixture': 'non-musical-blocking-process-tree', 'stage': job['stage'],
              'attempt_id': job['attempt_id'], 'worker': process_identity(os.getpid()),
              'descendant': process_identity(descendant.pid)}
    (output / 'lifecycle-tree.json').write_text(json.dumps(record))
    while True:
        time.sleep(.1)


if __name__ == '__main__':
    fixture_main()
