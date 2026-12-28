"""Explicit integration check. Requires built service and port 8765 free."""
import concurrent.futures
import json
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from krk_lab.runner import exclusive, run_stage


def request(path, method='POST', origin='http://127.0.0.1:5173'):
    query = urllib.request.Request('http://127.0.0.1:8765' + path, method=method, headers={'Origin': origin})
    try:
        response = urllib.request.urlopen(query, timeout=3)
    except urllib.error.HTTPError as error:
        response = error
    with response:
        return response.status, json.load(response)


def check(binary):
    with tempfile.TemporaryDirectory(prefix='krk-service-日本語-') as folder:
        root = Path(folder)
        with (root / 'service.log').open('w') as log:
            service = subprocess.Popen([str(binary.resolve()), str(root)], stdout=log, stderr=log)
            try:
                for _ in range(100):
                    if service.poll() is not None:
                        raise RuntimeError((root / 'service.log').read_text())
                    try:
                        if request('/lab/health', 'GET')[0] == 200:
                            break
                    except OSError:
                        time.sleep(.05)
                else:
                    raise RuntimeError('Service did not become ready')
                assert request('/lab/session/start', origin='https://untrusted.example')[0] == 403
                assert request('/lab/session/start')[0] == 200
                assert request('/lab/session/start')[0] == 409
                try:
                    with exclusive(root):
                        raise AssertionError('Python acquired lock during live session')
                except RuntimeError:
                    pass
                assert request('/lab/session/heartbeat')[1]['ok']
                assert request('/lab/session/stop')[0] == 200
                assert request('/lab/session/heartbeat')[0] == 409
                with exclusive(root):
                    pass
                (root / 'CANCEL').unlink()
                with concurrent.futures.ThreadPoolExecutor() as executor:
                    worker = executor.submit(run_stage, root, 'slow', [sys.executable, '-c',
                        "import time; from pathlib import Path; Path('started.txt').write_text('started'); time.sleep(30)"], {}, cancel=root / 'CANCEL')
                    for _ in range(100):
                        if list(root.glob('attempts/*/started.txt')):
                            break
                        time.sleep(.02)
                    assert request('/lab/session/start')[0] == 409
                    assert worker.result(timeout=5)['status'] == 'cancelled'
                assert request('/lab/session/start')[0] == 200
                assert request('/lab/session/stop')[0] == 200
                with sqlite3.connect(root / 'measurements.sqlite') as connection:
                    assert connection.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
                    assert connection.execute("SELECT count(*) FROM events WHERE kind='session-start'").fetchone()[0] == 2
                print('PASS: localhost service, origin rejection, shared worker lock, cancellation, heartbeat, SQLite persistence and Unicode path')
            finally:
                service.terminate()
                try:
                    service.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    service.kill()
                    service.wait(timeout=2)


if __name__ == '__main__':
    check(Path(sys.argv[1]))
