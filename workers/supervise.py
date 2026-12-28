"""Lifetime/resource helper for a single C++-scheduled worker, never a scheduler.

EOF on stdin means the owning service died. Cancel then cleans the process group.
The native service holds the shared heavy-worker lock for the entire invocation.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'experiments/stage-1'))
from krk_lab.runner import sample_resources, terminate
from krk_lab.storage import read_json, write_json


def main(job_path, python):
    job = read_json(Path(job_path))
    output = Path(job['output'])
    output.mkdir(parents=True, exist_ok=True)
    cancel = threading.Event()
    def watch_owner():
        # Raw descriptor reads cannot hold Python's buffered-stdin lock at shutdown.
        os.read(0, 1)  # Both a byte and EOF terminate the current stage.
        cancel.set()
    threading.Thread(target=watch_owner, daemon=True).start()
    command = [python, str(ROOT / 'workers/entry.py'), job_path]
    if os.name == 'nt':
        command = [sys.executable, str(ROOT / 'experiments/stage-1/krk_lab/windows_worker.py'), *command]
    started = time.monotonic()
    peak = 0
    status = 'failed'
    with (output / 'stdout.log').open('w', encoding='utf-8') as stdout, \
         (output / 'stderr.log').open('w', encoding='utf-8') as stderr, \
         (output / 'resources.jsonl').open('w', encoding='utf-8') as resources:
        env = dict(os.environ, CUDA_VISIBLE_DEVICES='-1', NUMBA_CACHE_DIR=str(output.parent / '.numba-cache'))
        process = subprocess.Popen(command, stdout=stdout, stderr=stderr, env=env, start_new_session=os.name != 'nt')
        try:
            while process.poll() is None:
                sample = sample_resources(process.pid, [job.get('owner_pid', os.getppid())])
                sample['elapsed_seconds'] = time.monotonic() - started
                resources.write(json.dumps(sample) + '\n')
                resources.flush()
                peak = max(peak, sample.get('rss_bytes', 0))
                if cancel.wait(.1):
                    status = 'cancelled'
                    break
                if time.monotonic() - started > job['config'].get('timeout_seconds', 7200):
                    status = 'timeout'
                    break
            else:
                status = 'completed' if process.returncode == 0 else 'failed'
        finally:
            terminate(process)
    write_json(output / 'supervision.json', {'status': status, 'exit_code': process.returncode,
        'duration_seconds': time.monotonic() - started, 'peak_observed_rss_bytes': peak,
        'after_exit': sample_resources(os.getpid(), [job.get('owner_pid', os.getppid())])})
    return 0 if status == 'completed' else 1


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1], sys.argv[2]))
