"""Sequential subprocess supervision with atomic publication and verified reuse."""
import contextlib
import datetime
import os
import platform
import signal
import subprocess
import sys
import time
import uuid
from pathlib import Path

from . import SCHEMA
from .storage import contained, digest, fingerprint, read_json, write_json


@contextlib.contextmanager
def exclusive(root):
    root.mkdir(parents=True, exist_ok=True)
    with (root / 'worker.lock').open('a+b') as lock:
        lock.write(b'0')
        lock.flush()
        lock.seek(0)
        try:
            if os.name == 'nt':
                import msvcrt
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            raise RuntimeError('Another heavy stage is active in this laboratory') from error
        try:
            yield
        finally:
            if os.name == 'nt':
                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(lock.fileno(), fcntl.LOCK_UN)


def sample_resources(pid, observed=()):
    try:
        import psutil
    except ImportError:
        return {'available': False, 'reason': 'Install requirements/core.txt to measure resources'}
    processes = {}
    for target in [os.getpid(), pid, *observed]:
        try:
            process = psutil.Process(target)
            for item in [process, *process.children(recursive=True)]:
                processes[item.pid] = item
        except psutil.Error:
            continue
    rss, cpu = 0, 0.0
    for process in processes.values():
        try:
            rss += process.memory_info().rss
            times = process.cpu_times()
            cpu += times.user + times.system
        except psutil.Error:
            pass
    memory, swap = psutil.virtual_memory(), psutil.swap_memory()
    return {'available': True, 'rss_bytes': rss, 'cpu_seconds': cpu,
            'system_total_bytes': memory.total, 'system_available_bytes': memory.available,
            'system_used_bytes': memory.total - memory.available,
            'swap_used_bytes': swap.used, 'swap_in_bytes': swap.sin, 'swap_out_bytes': swap.sout,
            'observed_pids': sorted(processes), 'system_cpu_percent': psutil.cpu_percent()}


def terminate(process):
    if os.name == 'nt':
        if process.poll() is not None:
            return
        subprocess.run(['taskkill', '/PID', str(process.pid), '/T', '/F'], capture_output=True)
    else:
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except ProcessLookupError:
            return
    try:
        process.wait(timeout=2)
    except subprocess.TimeoutExpired:
        if os.name == 'nt':
            process.kill()
    if os.name != 'nt':
        # The parent may already have exited while a descendant ignores SIGTERM.
        # Its return code alone is not proof that the process group was released.
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    process.wait(timeout=2)


def cached_result(root, key):
    index = root / 'cache' / (key + '.json')
    try:
        result = read_json(index)
        directory = contained(root, result['directory'])
        if result['status'] != 'completed' or not result['artifacts']:
            return None
        for artifact in result['artifacts']:
            path = contained(directory, artifact['path'])
            if digest(path) != artifact['sha256'] or path.stat().st_size != artifact['bytes']:
                return None
        return dict(result, cached=True)
    except (OSError, ValueError, KeyError, TypeError):
        return None


def run_stage(root: Path, stage: str, args: list[str], identity: dict, *,
              cancel=None, timeout=7200, env=None, observed=(), reuse=True, validator=None):
    root = root.resolve()
    key = fingerprint({'stage': stage, 'args': args, 'identity': identity, 'schema': SCHEMA})
    with exclusive(root):
        if cancel and Path(cancel).exists():
            return {'schema': SCHEMA, 'stage': stage, 'status': 'cancelled', 'cached': False, 'exit_code': None}
        cached = cached_result(root, key) if reuse else None
        if cached:
            return cached
        run_id = stage + '-' + uuid.uuid4().hex
        temporary = root / 'attempts' / (run_id + '.partial')
        temporary.mkdir(parents=True)
        result = {'schema': SCHEMA, 'kind': 'execution', 'stage': stage, 'key': key,
                  'identity': identity, 'command': args, 'cached': False, 'status': 'running',
                  'started_at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
                  'environment': {'platform': platform.platform(), 'machine': platform.machine()},
                  'artifacts': []}
        write_json(temporary / 'execution.json', result)
        started = time.monotonic()
        process = None
        status, reason = 'failed', None
        peak_rss = peak_system = peak_swap = 0
        measured = False
        with (temporary / 'events.jsonl').open('w', encoding='utf-8') as events, \
             (temporary / 'resources.jsonl').open('w', encoding='utf-8') as resources, \
             (temporary / 'stdout.log').open('w', encoding='utf-8') as stdout, \
             (temporary / 'stderr.log').open('w', encoding='utf-8') as stderr:
            import json
            def event(kind, **fields):
                events.write(json.dumps({'schema': SCHEMA, 'event': kind,
                                         'elapsed_seconds': time.monotonic() - started, **fields}) + '\n')
                events.flush()
            event('start')
            try:
                launch = [sys.executable, str(Path(__file__).with_name('windows_worker.py')), *args] if os.name == 'nt' else args
                process = subprocess.Popen(launch, cwd=temporary, stdout=stdout, stderr=stderr,
                                           env=env, start_new_session=os.name != 'nt')
                while True:
                    sample = sample_resources(process.pid, observed)
                    sample['elapsed_seconds'] = time.monotonic() - started
                    resources.write(json.dumps(sample) + '\n')
                    resources.flush()
                    measured = measured or sample['available']
                    peak_rss = max(peak_rss, sample.get('rss_bytes', 0))
                    peak_system = max(peak_system, sample.get('system_used_bytes', 0))
                    peak_swap = max(peak_swap, sample.get('swap_used_bytes', 0))
                    if cancel and Path(cancel).exists():
                        status, reason = 'cancelled', 'Cancellation requested'
                        terminate(process)
                        break
                    if time.monotonic() - started >= timeout:
                        reason = 'Stage exceeded configured timeout'
                        terminate(process)
                        break
                    if process.poll() is not None:
                        status = 'completed' if process.returncode == 0 else 'failed'
                        break
                    time.sleep(.1)
                if status == 'completed':
                    terminate(process)
                    files = [p for p in temporary.rglob('*') if p.is_file() and
                             p.name not in {'execution.json', 'events.jsonl', 'resources.jsonl', 'stdout.log', 'stderr.log'}]
                    if not files:
                        raise ValueError('Worker produced no artifacts')
                    if validator:
                        validator(temporary)
                    for path in files:
                        contained(temporary, path.relative_to(temporary).as_posix())
                        result['artifacts'].append({'path': path.relative_to(temporary).as_posix(),
                                                   'sha256': digest(path), 'bytes': path.stat().st_size})
            except KeyboardInterrupt:
                status, reason = 'cancelled', 'Keyboard interrupt'
            except Exception as error:
                status, reason = 'failed', str(error)
            finally:
                if process:
                    terminate(process)
                event('complete' if status == 'completed' else 'cancelled' if status == 'cancelled' else 'error',
                      reason=reason, exit_code=process.returncode if process else None)
        result.update(status=status, reason=reason, exit_code=process.returncode if process else None,
                      duration_seconds=time.monotonic() - started,
                      resources={'measured': measured, 'sample_interval_seconds': .1,
                                 'peak_observed_rss_bytes': peak_rss if measured else None,
                                 'peak_system_used_bytes': peak_system if measured else None,
                                 'peak_swap_used_bytes': peak_swap if measured else None})
        result['resources']['after_exit'] = sample_resources(os.getpid(), observed)
        destination = temporary.with_suffix('') if status == 'completed' else temporary
        result['directory'] = destination.relative_to(root).as_posix()
        write_json(temporary / 'execution.json', result)
        if status == 'completed':
            temporary.rename(destination)
            write_json(root / 'cache' / (key + '.json'), result)
        return result
