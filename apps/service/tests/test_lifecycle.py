"""Real service/HTTP/SQLite/FFmpeg lifecycle tests with a labelled heavy fixture.

Inspection, normalization, worker supervision, persistence, locking and restart
recovery use production code. Solo tests use a synthetic approved publication.
"""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
import json
import os
from pathlib import Path
import socket
import sqlite3
import subprocess
import sys
import tempfile
from textwrap import dedent
import time
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import uuid4
import wave

if os.name != 'nt':
    import fcntl

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'workers/tests'))
from lifecycle_fixtures import cleanup_tree, install_stage_fixture, read_tree, running_tree, wait_for

BINARY = Path(os.environ.get("KRK_SERVICE_BINARY", ROOT / 'apps/service/build/krk-service'))


def install_publication_fixture(path, blocking_separation):
    script = dedent('''\
        import hashlib
        import json
        import os
        from pathlib import Path
        import shutil
        import sys
        import wave

        job = json.loads(Path(sys.argv[-1]).read_text())
        stage = job['stage']
        if stage == 'separate' and job['title'] != 'Solo test fixture':
            os.execv(BLOCKING_SEPARATION, [BLOCKING_SEPARATION, *sys.argv[1:]])

        output = Path(job['output'])
        data = {}
        if stage == 'identify':
            data['candidates'] = [{'url': job['url'], 'title': job['title']}]
        elif stage == 'download':
            assert job['video'], 'The synthetic acquisition fixture requires video'
            data = {'audio': 'audio.wav', 'video': 'video.mp4'}
            with wave.open(str(output / data['audio']), 'wb') as audio:
                audio.setparams((1, 2, 16000, 0, 'NONE', 'not compressed'))
                audio.writeframes(bytes(32000))
            shutil.copyfile(Path(sys.argv[0]).with_name('fixture.mp4'), output / data['video'])
        elif stage == 'separate':
            for name in ('instrumental.wav', 'vocals.wav'):
                shutil.copyfile(job['audio'], output / name)
        elif stage == 'transcribe':
            data['detected_language'] = 'en'
        elif stage == 'publish':
            data = {'decision': 'approved', 'reasons': [], 'metrics': {}}
            (output / 'prediction.json').write_text(json.dumps({
                'schema': 'krk.prediction/v2', 'kind': 'prediction', 'version': job['config']['version'],
                'track_id': job['track_id'], 'time_base': 'recording-start-seconds',
                'duration': job['duration'], 'words': [], 'lyrics_lines': [],
                'melody': [], 'melody_events': [{
                    'schema': 'krk.melody/v1', 'id': 'fixture-note', 'start': 0.1, 'end': 0.8,
                    'pitch_hz_median': 440.0, 'pitch_midi_float': 69.0, 'curve': [],
                    'techniques': [{'kind':'vibrato','id':0,'start':0.15,'end':0.75}],
                    'voiced_ratio': 1.0, 'confidence': {}, 'source': 'lead-vocal-candidate',
                    'lead_status': 'probable', 'eligibility': 'eligible',
                }], 'reading': [],
                'quality': {'schema': 'krk.quality/v1', 'melody': {'status': 'passed', 'reasons': []}},
            }))
        (output / 'result.json').write_text(json.dumps(data))
        artifacts = [{'path': item.name, 'bytes': item.stat().st_size,
                      'sha256': hashlib.sha256(item.read_bytes()).hexdigest()}
                     for item in output.iterdir() if item.suffix in {'.wav', '.mp4', '.json'}]
        (output / 'manifest.json').write_text(json.dumps({
            'schema': 'krk.worker/v1', 'job_id': job['id'],
            'attempt_id': job['attempt_id'], 'stage': stage,
            'artifacts': artifacts, 'data': data,
        }))
        ''')
    path.write_text(f'#!{sys.executable}\nBLOCKING_SEPARATION = {blocking_separation!r}\n' + script)
    path.chmod(0o700)
    return str(path)


@unittest.skipIf(os.name == 'nt', 'POSIX crash/fixture tests; Windows requires native verification')
class ServiceLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='krk-service-lifecycle-')
        self.root = Path(self.temporary.name)
        self.data = self.root / 'data'
        self.lock_root = self.root / 'locks'
        self.records = []
        self.process = None
        self.log = (self.root / 'service.log').open('w+')
        self.addCleanup(self.cleanup)
        self.assertTrue(BINARY.is_file(), 'Build apps/service before running these integration tests')
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            self.port = sock.getsockname()[1]
        self.base = f'http://127.0.0.1:{self.port}'
        blocking_separation = install_stage_fixture(self.root / 'fixture-separation-interpreter')
        fixture = install_publication_fixture(self.root / 'fixture-publication', blocking_separation)
        interpreters = {stage: fixture for stage in ('separate', 'transcribe', 'align', 'melody', 'reading', 'publish')}
        interpreters['normalize'] = sys.executable
        interpreters['acquisition'] = fixture
        self.config = self.root / 'config.json'
        self.config.write_text(json.dumps({'version': 'lifecycle-fixture-1',
            'processing_enabled': True, 'lock_root': str(self.lock_root),
            'model_root': str(self.root / 'unused-fixture-models'),
            'threads': 1, 'offline': True, 'timeout_seconds': 40, 'solo_lease_ms': 3000,
            'python': interpreters}))
        self.start()

    def cleanup(self):
        if self.process and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=5)
        for path in self.data.glob('attempts/*/lifecycle-tree.json'):
            record = read_tree(path)
            if record:
                cleanup_tree(record)
        for record in self.records:
            cleanup_tree(record)
        self.log.close()
        self.temporary.cleanup()

    def start(self):
        self.process = subprocess.Popen([str(BINARY), '--root', str(self.data),
            '--config', str(self.config), '--port', str(self.port)], stdout=self.log, stderr=self.log)
        def healthy():
            if self.process.poll() is not None:
                self.fail('Service exited: ' + (self.root / 'service.log').read_text())
            try:
                return self.request('/api/health')
            except OSError:
                return None
        wait_for(healthy, description='service health')

    def crash(self):
        self.process.kill()
        self.process.wait(timeout=5)

    def request(self, path, data=None, headers=None, *, method=None, admin=True, raw=False):
        headers = {**({'X-KRK-Client': 'web'} if admin else {}), **(headers or {})}
        if isinstance(data, dict):
            data = json.dumps(data).encode()
            headers['Content-Type'] = 'application/json'
        with urlopen(Request(self.base + path, data=data, headers=headers, method=method), timeout=5) as response:
            if raw:
                return response.status, response.read()
            return json.load(response)

    def upload(self, *, sample=0, title=''):
        # A constant synthetic WAV is sufficient for lifecycle behavior.
        buffer = io.BytesIO()
        with wave.open(buffer, 'wb') as output:
            output.setnchannels(1)
            output.setsampwidth(2)
            output.setframerate(16000)
            output.writeframes(sample.to_bytes(2, 'little', signed=True) * 16000)
        self.original = buffer.getvalue()
        boundary = 'krk-lifecycle-fixture-boundary'
        body = (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; '
                'filename="lifecycle.wav"\r\nContent-Type: audio/wav\r\n\r\n').encode()
        body += self.original + (f'\r\n--{boundary}\r\nContent-Disposition: form-data; '
                f'name="title"\r\n\r\n{title}\r\n--{boundary}\r\nContent-Disposition: form-data; '
                f'name="language"\r\n\r\nen\r\n--{boundary}--\r\n').encode()
        job = self.request('/api/imports/file', body,
                           {'Content-Type': 'multipart/form-data; boundary=' + boundary})
        return job['id']

    def job(self, job_id):
        return next(job for job in self.request('/api/jobs')['jobs'] if job['id'] == job_id)

    def separate_started(self, job_id, previous_attempt=None):
        def started():
            job = self.job(job_id)
            if job['state'] in {'failed', 'cancelled'}:
                self.fail('Unexpected job failure: ' + json.dumps(job, ensure_ascii=False))
            if job['state'] != 'processing' or job['next'] != 'separate':
                return None
            if job.get('attempt_id') == previous_attempt:
                return None
            record = read_tree(self.data / 'attempts' / (job['attempt_id'] + '.partial') / 'lifecycle-tree.json')
            return (job, record) if record else None
        job, record = wait_for(started, timeout=20, description='separation fixture')
        self.records.append(record)
        self.assertEqual(len(running_tree(record)), 2)
        return job, record

    def assert_original_preserved(self, track_id):
        track = self.request('/api/tracks/' + track_id)
        self.assertEqual(Path(track['original_path']).read_bytes(), self.original)
        self.assertEqual(track['sha256'], hashlib.sha256(self.original).hexdigest())
        self.assertIsNone(track.get('publication'))

    def approved_track(self, job_id=None):
        if job_id is None:
            job_id = self.upload(title='Solo test fixture')

        def ready():
            job = self.job(job_id)
            self.assertNotIn(job['state'], {'failed', 'blocked'}, job)
            return job if job['state'] == 'ready' else None

        job = wait_for(ready, description='synthetic approved publication')
        return self.request('/api/tracks/' + job['track_id'])

    def solo_path(self):
        return '/api/solo-sessions/' + str(uuid4())

    def assert_http_error(self, status, code, path, **request):
        with self.assertRaises(HTTPError) as error:
            self.request(path, **request)
        with error.exception as response:
            self.assertEqual(response.code, status)
            self.assertEqual(json.load(response)['error']['code'], code)

    def wait_for_solo(self, path, expected):
        def reached():
            session = self.request(path)
            return session if session['state'] == expected else None

        return wait_for(reached, description=f'solo session {expected}')

    def result_payload(self, session):
        return {'prediction_artifact_id': session['artifacts']['prediction'],
                'scoring_version': 'solo-experimental-1',
                'metrics': {'start_seconds': 0, 'end_seconds': 0.9, 'pitch': 82, 'rhythm': None}}

    def test_solo_v4_checks_techniques_against_pinned_map(self):
        self.check_techniques("studio-2.15", "solo-v4")

    def test_solo_v5_checks_techniques_against_pinned_map(self):
        self.check_techniques("studio-2.16", "solo-v5")

    def test_solo_v6_checks_techniques_against_pinned_map(self):
        self.check_techniques("studio-2.17", "solo-v6")

    def test_solo_v7(self):
        self.check_techniques("studio-3.0", "solo-v7")

    def check_techniques(self, version, scoring):
        self.crash()
        config = json.loads(self.config.read_text())
        config["version"] = version
        self.config.write_text(json.dumps(config))
        self.start()
        track = self.approved_track()
        profile = self.request('/api/profiles', {'name':'Beta'})
        path = self.solo_path()
        self.request(path, {'track_id':track['id'], 'profile_id':profile['id']}, method='PUT')
        payload = self.result_payload(self.wait_for_solo(path, 'ready'))
        payload["scoring_version"] = scoring
        payload["metrics"]["rhythm"] = 90
        valid = [0,"vibrato",1]
        for cues in ([], [valid,valid], [[1,"vibrato",1]], [[0,"accent",1]], [[0,"vibrato",5]]):
            payload["metrics"]["techniques"] = cues
            self.assert_http_error(422, "invalid-result", path+"/result", data=payload, method="PUT")
        payload["metrics"]["techniques"] = [valid]
        wrong = dict(payload, scoring_version="solo-v4" if scoring=="solo-v5" else "solo-v5")
        self.assert_http_error(422, "unsupported-scoring-version", path+"/result", data=wrong, method="PUT")
        result = self.request(path+"/result", payload, method="PUT")
        self.assertEqual(result["metrics"]["techniques"], [valid])

    def test_solo_result_is_atomic_idempotent_and_persists_only_in_its_profile(self):
        track = self.approved_track()
        profile = self.request('/api/profiles', {'name': 'Ana'})
        other = self.request('/api/profiles', {'name': '佐藤'})
        history = '/api/profiles/' + profile['id'] + '/results'
        other_history = '/api/profiles/' + other['id'] + '/results'
        path = self.solo_path()
        self.request(path, {'track_id': track['id'], 'profile_id': profile['id']}, method='PUT')
        ready = self.wait_for_solo(path, 'ready')
        payload = self.result_payload(ready)
        job_id = self.upload(sample=1)
        self.assertEqual(self.job(job_id)['state'], 'queued')

        def save(body):
            status, response = self.request(path + '/result', body, method='PUT', raw=True)
            return status, json.loads(response)

        equivalent = {'metrics': {**payload['metrics'], 'pitch': 82.0},
                      'scoring_version': payload['scoring_version'],
                      'prediction_artifact_id': payload['prediction_artifact_id']}
        with ThreadPoolExecutor(max_workers=2) as clients:
            repeated, created = sorted(clients.map(save, (payload, equivalent)), key=lambda response: response[0])
        self.assertEqual((repeated[0], created[0]), (200, 201))
        saved = created[1]
        self.assertEqual(saved, repeated[1])
        self.assertEqual(saved['profile_id'], profile['id'])
        self.assertEqual(saved['track_id'], track['id'])
        self.assertEqual(saved['publication_id'], track['publication']['id'])
        self.assertEqual(saved['prediction_artifact_id'], payload['prediction_artifact_id'])
        self.assertEqual(saved['session_id'], path.rsplit('/', 1)[1])
        self.assertEqual(saved['scoring_version'], payload['scoring_version'])
        self.assertEqual(saved['metrics'], payload['metrics'])
        prediction_url = '/api/artifacts/' + ready['artifacts']['prediction']
        _, prediction = self.request(prediction_url, raw=True)
        self.assertEqual(saved['reference_version'], hashlib.sha256(prediction).hexdigest())
        ended = self.request(path)
        self.assertEqual((ended['state'], ended['reason']), ('ended', 'media-ended'))
        self.assertEqual(self.request(path, method='DELETE'), ended)
        self.assertEqual(self.request(history), {'results': [saved]})
        self.assertEqual(self.request(other_history), {'results': []})
        self.separate_started(job_id)

        self.crash()
        self.start()
        self.assertEqual(self.request(path), ended)
        self.assertEqual(self.request(history), {'results': [saved]})
        self.assertEqual(self.request(other_history), {'results': []})
        self.assertEqual(save(equivalent), (200, saved))
        as_segments = {key: value for key, value in equivalent.items() if key != 'metrics'}
        as_segments['segments'] = [equivalent['metrics']]
        self.assertNotIn('segments', saved)
        self.assertEqual(save(as_segments), (200, saved))
        changed = {**payload, 'metrics': {**payload['metrics'], 'pitch': 81}}
        self.assert_http_error(409, 'result-conflict', path + '/result', data=changed, method='PUT')

    def test_solo_result_keeps_multiple_segments_in_execution_order(self):
        track = self.approved_track()
        profile = self.request('/api/profiles', {'name': 'Trechos'})
        path = self.solo_path()
        history = '/api/profiles/' + profile['id'] + '/results'
        self.request(path, {'track_id': track['id'], 'profile_id': profile['id']}, method='PUT')
        ready = self.wait_for_solo(path, 'ready')
        payload = self.result_payload(ready)
        first = {**payload.pop('metrics'), 'start_seconds': 0.5}
        revisit = {**first, 'start_seconds': 0.1, 'end_seconds': 0.4, 'pitch': 0}
        payload['segments'] = [first, revisit, revisit]
        result_path = path + '/result'

        for invalid in (
            {**payload, 'segments': []},
            {**payload, 'segments': [first] * 33},
            {**payload, 'metrics': first},
            {**payload, 'segments': [first, {**revisit, 'end_seconds': 1.5}]},
        ):
            self.assert_http_error(422, 'invalid-result', result_path, data=invalid, method='PUT')
        self.assertEqual(self.request(path)['state'], 'ready')
        self.assertEqual(self.request(history), {'results': []})

        status, response = self.request(result_path, payload, method='PUT', raw=True)
        result = json.loads(response)
        self.assertEqual(status, 201)
        self.assertEqual(result['segments'], [first, revisit, revisit])
        self.assertEqual(result['metrics'], revisit)
        self.assertEqual(self.request(path)['reason'], 'media-ended')

        status, response = self.request(result_path, payload, method='PUT', raw=True)
        self.assertEqual((status, json.loads(response)), (200, result))
        reordered = {**payload, 'segments': [revisit, revisit, first]}
        self.assert_http_error(409, 'result-conflict', result_path, data=reordered, method='PUT')

        self.crash()
        self.start()
        self.assertEqual(self.request(history), {'results': [result]})

    def test_solo_result_rejects_ineligible_sessions_and_untrusted_payloads(self):
        track = self.approved_track()
        profile = self.request('/api/profiles', {'name': 'Perfil'})
        history = '/api/profiles/' + profile['id'] + '/results'
        body = {'track_id': track['id'], 'profile_id': profile['id']}
        path = self.solo_path()
        self.request(path, body, method='PUT')
        ready = self.wait_for_solo(path, 'ready')
        payload = self.result_payload(ready)
        for status, code, rejected in (
            (422, 'invalid-result', {**payload, 'frames': []}),
            (422, 'invalid-result', {**payload, 'audio': 'pcm'}),
            (422, 'invalid-result', {**payload, 'metrics': {**payload['metrics'], 'frames': []}}),
            (422, 'unsupported-scoring-version', {**payload, 'scoring_version': 'experimental-1'}),
            (409, 'reference-mismatch', {**payload, 'prediction_artifact_id': str(uuid4())}),
            (422, 'invalid-result', {**payload, 'metrics': {**payload['metrics'], 'pitch': 101}}),
            (422, 'invalid-result', {**payload, 'metrics': {**payload['metrics'], 'pitch': None}}),
            (422, 'invalid-result', {**payload, 'metrics': {**payload['metrics'], 'start_seconds': 1.0}}),
            (422, 'invalid-result', {**payload, 'metrics': {**payload['metrics'], 'end_seconds': 2.0}}),
        ):
            with self.subTest(rejected=rejected):
                self.assert_http_error(status, code, path + '/result', data=rejected, method='PUT')
        self.assert_http_error(403, 'forbidden', path + '/result', data=payload, method='PUT', admin=False)
        self.assert_http_error(415, 'unsupported-media-type', path + '/result', data=b'pcm', method='PUT')
        self.assert_http_error(413, 'result-too-large', path + '/result', data=b' ' * 8193, method='PUT',
                               headers={'Content-Type': 'application/json'})
        self.assertEqual(self.request(path)['state'], 'ready')
        self.assertEqual(self.request(path, method='DELETE')['reason'], 'completed')
        self.assert_http_error(409, 'session-not-completable', path + '/result', data=payload, method='PUT')

        path = self.solo_path()
        self.request(path, {'track_id': track['id']}, method='PUT')
        self.wait_for_solo(path, 'ready')
        self.assert_http_error(409, 'profile-required', path + '/result', data=payload, method='PUT')
        self.request(path, method='DELETE')
        with (self.lock_root / 'worker.lock').open('rb') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            path = self.solo_path()
            self.assertEqual(self.request(path, body, method='PUT')['state'], 'draining')
            self.assert_http_error(409, 'session-not-completable', path + '/result', data=payload, method='PUT')
            self.assertEqual(self.request(path, method='DELETE')['state'], 'aborted')
        self.assert_http_error(409, 'session-not-completable', path + '/result', data=payload, method='PUT')
        self.assertEqual(self.request(history), {'results': []})

    def test_solo_admits_only_local_approved_media_and_is_idempotent(self):
        track = self.approved_track()
        path = self.solo_path()
        body = {'track_id': track['id']}
        self.assert_http_error(403, 'forbidden', path, method='PUT', data=body, admin=False)
        self.assert_http_error(403, 'forbidden', path, method='PUT', data=body,
                               headers={'Origin': 'https://outside.example'})
        self.assert_http_error(404, 'not-found', path, method='DELETE')
        self.assert_http_error(404, 'not-found', path, method='PUT', data={'track_id': 'missing'})
        blocked_id = self.upload(sample=1)
        blocked, _ = self.separate_started(blocked_id)
        self.assert_http_error(409, 'track-not-ready', path, method='PUT', data={'track_id': blocked['track_id']})
        self.request('/api/jobs/' + blocked_id + '/cancel', {})
        wait_for(lambda: self.job(blocked_id)['state'] == 'cancelled', description='fixture cancelled')

        with (self.lock_root / 'worker.lock').open('rb') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            status, response = self.request(path, body, method='PUT', raw=True)
            self.assertEqual(status, 201)
            draining = json.loads(response)
            self.assertEqual((draining['state'], draining['reason']), ('draining', 'worker-lock-busy'))
            self.assertEqual(self.request(path, method='DELETE')['reason'], 'cancelled')
        status, response = self.request(path, body, method='PUT', raw=True)
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(response)['state'], 'aborted')

        other_path = self.solo_path()
        self.request(other_path, body, method='PUT')
        session = self.wait_for_solo(other_path, 'ready')
        self.assertEqual(session['publication_id'], track['publication']['id'])
        self.assertEqual(session['config_version'], track['publication']['config_version'])
        self.assertNotIn('reason', session)
        self.assertNotIn('profile_id', session)
        profile = self.request('/api/profiles', {'name': 'Perfil sem sessão'})
        self.assert_http_error(409, 'request-conflict', other_path, method='PUT',
                               data={**body, 'profile_id': profile['id']})
        artifacts = session['artifacts']
        self.assertNotIn('video', artifacts)
        for name, artifact_id in artifacts.items():
            self.assertEqual(artifact_id, track['publication']['artifacts'][name])
        status, content = self.request('/api/artifacts/' + artifacts['instrumental'],
                                       headers={'Range': 'bytes=0-11'}, raw=True)
        self.assertEqual(status, 206)
        self.assertEqual(content[:4], b'RIFF')
        self.assertEqual(self.request('/api/artifacts/' + artifacts['prediction'])['track_id'], track['id'])
        self.assert_http_error(409, 'request-conflict', other_path, method='PUT', data={'track_id': 'other'})
        self.assertEqual(self.request(path, method='DELETE')['state'], 'aborted')
        self.assertEqual(self.request(other_path)['state'], 'ready')
        ended = self.request(other_path, method='DELETE')
        self.assertNotIn('lease_remaining_ms', ended)
        self.assertNotIn('profile_id', ended)
        self.assertEqual(ended['artifacts'], artifacts)
        publication = self.job(track['jobs'][0]['id'])['steps']['publish']['directory']
        prediction = self.data / publication / 'prediction.json'
        prediction.write_bytes(prediction.read_bytes().replace(b'prediction/v2', b'prediction/v1'))
        self.assert_http_error(409, 'track-not-ready', self.solo_path(), method='PUT', data=body)

    def test_solo_pins_local_profile_after_validation_and_preserves_it_on_restart(self):
        track = self.approved_track()
        profile = self.request('/api/profiles', {'name': '佐藤 はる'})
        other = self.request('/api/profiles', {'name': 'Joana'})
        self.assertEqual(self.request('/api/profiles')['profiles'], [other, profile])
        path = self.solo_path()
        body = {'track_id': track['id'], 'profile_id': profile['id']}

        job_id = self.upload(sample=1)
        job, _ = self.separate_started(job_id)
        for bad_profile in ('', None, 42, 'not-an-id'):
            with self.subTest(profile_id=bad_profile):
                self.assert_http_error(422, 'invalid-profile-id', path, method='PUT',
                                       data={**body, 'profile_id': bad_profile})
        self.assert_http_error(404, 'profile-not-found', path, method='PUT',
                               data={**body, 'profile_id': str(uuid4())})
        self.assert_http_error(404, 'not-found', path)
        self.assertEqual(self.request('/api/health')['active_job'], job_id)
        self.assertEqual(self.job(job_id)['state'], 'processing')

        status, created = self.request(path, body, method='PUT', raw=True)
        self.assertEqual(status, 201)
        self.assertEqual(json.loads(created)['profile_id'], profile['id'])
        ready = self.wait_for_solo(path, 'ready')
        self.assertEqual(ready['profile_id'], profile['id'])
        for changed in ({**body, 'profile_id': other['id']}, {'track_id': track['id']}):
            with self.subTest(changed=changed):
                self.assert_http_error(409, 'request-conflict', path, method='PUT', data=changed)
        before_replay = self.request(path)
        time.sleep(.05)
        status, replay = self.request(path, body, method='PUT', raw=True)
        self.assertEqual(status, 200)
        replay = json.loads(replay)
        self.assertEqual(replay['profile_id'], profile['id'])
        self.assertLess(replay['lease_remaining_ms'], before_replay['lease_remaining_ms'])
        self.assertEqual(self.request(path + '/renew', method='POST')['profile_id'], profile['id'])

        ended = self.request(path, method='DELETE')
        self.assertEqual((ended['state'], ended['profile_id']), ('ended', profile['id']))
        self.separate_started(job_id, previous_attempt=job['attempt_id'])
        self.crash()
        self.start()
        self.assertEqual(self.request(path), ended)
        self.assertEqual(self.request(path, body, method='PUT'), ended)
        self.assertEqual(self.request('/api/profiles')['profiles'], [other, profile])

    def test_solo_pins_imported_video_and_omits_it_when_invalid(self):
        fixture = self.root / 'fixture.mp4'
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=black:s=32x32:d=1',
                        '-c:v', 'mpeg4', str(fixture)], check=True)
        url = 'https://www.youtube.com/watch?v=fixturetest'
        job = self.request('/api/imports/link', {'url': url, 'title': 'Solo test fixture', 'language': 'en'})
        job_path = '/api/jobs/' + job['id']
        wait_for(lambda: self.job(job['id'])['state'] == 'awaiting-confirmation', description='video fixture candidate')
        self.request(job_path + '/confirm', {'url': url, 'video': True})
        track = self.approved_track(job['id'])
        video_id = track['video_artifact_id']
        video_url = '/api/artifacts/' + video_id
        path = self.solo_path()
        body = {'track_id': track['id']}
        session = self.request(path, body, method='PUT')
        self.assertEqual(session['artifacts']['video'], video_id)
        status, content = self.request(video_url, headers={'Range': 'bytes=0-31'}, raw=True)
        self.assertEqual((status, content), (206, fixture.read_bytes()[:32]))

        managed_video = self.data / 'originals' / (track['sha256'] + '.mp4')
        content = managed_video.read_bytes()
        managed_video.write_bytes(content[:-1] + bytes([content[-1] ^ 1]))
        self.assert_http_error(404, 'artifact-changed', video_url)
        self.assertEqual(self.request(path)['artifacts'], session['artifacts'])
        self.assertEqual(self.request(path, body, method='PUT')['artifacts'], session['artifacts'])
        self.assertEqual(self.request(path + '/renew', method='POST')['artifacts'], session['artifacts'])
        self.assertEqual(self.request(path, method='DELETE')['artifacts'], session['artifacts'])

        for invalidity in ('changed hash', 'path outside storage'):
            with self.subTest(invalidity=invalidity):
                if invalidity == 'path outside storage':
                    managed_video.unlink()
                    managed_video.symlink_to(fixture)
                fresh_path = self.solo_path()
                fresh = self.request(fresh_path, body, method='PUT')
                self.assertEqual(fresh['state'], 'ready')
                self.assertEqual(fresh['artifacts'], {key: session['artifacts'][key]
                                                     for key in ('instrumental', 'prediction')})
                self.request(fresh_path, method='DELETE')

    def test_solo_pauses_active_worker_and_retains_manual_pause_on_end(self):
        track = self.approved_track()
        body = {'track_id': track['id']}
        job_id = self.upload(sample=1)
        job, tree = self.separate_started(job_id)
        normalized_dir = job['steps']['normalize']['directory']
        normalized = self.data / normalized_dir / 'normalized.wav'
        normalized_hash = hashlib.sha256(normalized.read_bytes()).hexdigest()
        paths = [self.solo_path(), self.solo_path()]

        def begin(path):
            try:
                status, response = self.request(path, body, method='PUT', raw=True)
                return status, path, json.loads(response)
            except HTTPError as error:
                with error:
                    return error.code, path, json.load(error)

        with ThreadPoolExecutor(max_workers=2) as clients:
            accepted, rejected = sorted(clients.map(begin, paths))
        self.assertEqual((accepted[0], rejected[0]), (201, 409))
        path = accepted[1]
        self.assertEqual(accepted[2]['reason'], 'worker-exiting')
        self.assertEqual(rejected[2]['error']['code'], 'solo-busy')
        self.wait_for_solo(path, 'ready')
        self.assertFalse(running_tree(tree))
        self.assertFalse(self.request('/api/health')['active_job'])
        with (self.lock_root / 'worker.lock').open('rb') as lock:
            with self.assertRaises(BlockingIOError):
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        self.assertEqual(self.job(job_id)['state'], 'queued')
        pause = self.lock_root / 'CANCEL'
        pause.touch()
        self.assertEqual(self.request(path, method='DELETE')['state'], 'ended')
        second_path = self.solo_path()
        self.request(second_path, body, method='PUT')
        self.wait_for_solo(second_path, 'ready')
        self.assertEqual(self.request(second_path, method='DELETE')['state'], 'ended')
        time.sleep(.3)
        self.assertTrue(pause.is_file())
        self.assertTrue(self.request('/api/health')['paused'])
        self.assertEqual(self.job(job_id)['attempt_id'], job['attempt_id'])
        pause.unlink()
        resumed, _ = self.separate_started(job_id, previous_attempt=job['attempt_id'])
        self.assertEqual(resumed['steps']['normalize']['directory'], normalized_dir)
        self.assertEqual(hashlib.sha256(normalized.read_bytes()).hexdigest(), normalized_hash)
        self.assert_original_preserved(job['track_id'])

    def test_solo_renewal_then_client_timeout_without_delete(self):
        track = self.approved_track()
        path = self.solo_path()
        body = {'track_id': track['id']}
        self.request(path, body, method='PUT')
        ready = self.wait_for_solo(path, 'ready')
        job_id = self.upload(sample=1)
        time.sleep(.4)
        replay = self.request(path, body, method='PUT')
        self.assertLess(replay['lease_remaining_ms'], ready['lease_remaining_ms'])
        renewed = self.request(path + '/renew', method='POST')
        self.assertGreater(renewed['lease_remaining_ms'], replay['lease_remaining_ms'])
        self.assertEqual(self.job(job_id)['state'], 'queued')
        expired = self.wait_for_solo(path, 'aborted')
        self.assertEqual(expired['reason'], 'client-timeout')
        self.assertNotIn('lease_remaining_ms', expired)
        self.assert_http_error(410, 'session-ended', path + '/renew', method='POST')
        self.assertEqual(self.request(path, body, method='PUT')['state'], 'aborted')
        self.separate_started(job_id)

    def test_solo_restart_guard_survives_repeated_service_exit(self):
        track = self.approved_track()
        profile = self.request('/api/profiles', {'name': 'Perfil de recuperação'})
        path = self.solo_path()
        body = {'track_id': track['id'], 'profile_id': profile['id']}
        self.request(path, body, method='PUT')
        payload = self.result_payload(self.wait_for_solo(path, 'ready'))
        job_id = self.upload(sample=1)
        for _ in range(2):
            self.crash()
            self.start()
            restarted = self.request(path)
            self.assertEqual((restarted['state'], restarted['reason']), ('aborted', 'service-restarted'))
            self.assertEqual(restarted['profile_id'], profile['id'])
            self.assert_http_error(409, 'solo-busy', self.solo_path(), method='PUT', data=body)
            self.assertFalse(self.request('/api/health')['active_job'])
            self.assertEqual(self.job(job_id)['state'], 'queued')
        self.assert_http_error(410, 'session-ended', path + '/renew', method='POST')
        self.assert_http_error(409, 'session-not-completable', path + '/result', data=payload, method='PUT')
        self.assertEqual(self.request('/api/profiles/' + profile['id'] + '/results'), {'results': []})
        self.assertEqual(self.request(path, body, method='PUT')['state'], 'aborted')
        self.separate_started(job_id)

    def test_cancel_active_stage_reaps_tree_and_keeps_original_unpublished(self):
        job_id = self.upload()
        job, record = self.separate_started(job_id)
        self.request('/api/jobs/' + job_id + '/cancel', {})
        wait_for(lambda: self.job(job_id)['state'] == 'cancelled', description='cancelled job')
        self.assertFalse(running_tree(record), 'A cancelled job must not leave live descendants')
        self.assert_original_preserved(job['track_id'])
        self.assertIsNone(self.job(job_id)['steps'].get('separate'))

    def test_local_pause_reaps_tree_and_resumes_with_valid_normalization(self):
        job_id = self.upload()
        job, record = self.separate_started(job_id)
        normalization = job['steps']['normalize']['directory']
        normalized = self.data / normalization / 'normalized.wav'
        normalized_hash = hashlib.sha256(normalized.read_bytes()).hexdigest()

        pause_signal = self.lock_root / 'CANCEL'
        pause_signal.touch()
        wait_for(lambda: self.job(job_id)['state'] == 'queued', description='paused job requeued')
        self.assertFalse(running_tree(record), 'Paused preparation must leave no live descendants')

        # Observe several scheduler ticks while the pause signal is still present.
        deadline = time.monotonic() + .5
        while time.monotonic() < deadline:
            health = self.request('/api/health')
            self.assertTrue(health['paused'])
            self.assertFalse(health['active_job'])
            paused = self.job(job_id)
            self.assertEqual(paused['state'], 'queued')
            self.assertEqual(paused['attempt_id'], job['attempt_id'])
            time.sleep(.05)

        pause_signal.unlink()
        resumed, _ = self.separate_started(job_id, previous_attempt=job['attempt_id'])
        self.assertFalse(self.request('/api/health')['paused'])
        self.assertEqual(resumed['steps']['normalize']['directory'], normalization)
        self.assertEqual(hashlib.sha256(normalized.read_bytes()).hexdigest(), normalized_hash)
        self.assertIsNone(resumed['steps'].get('separate'))
        self.assert_original_preserved(job['track_id'])

    def test_service_sigkill_reaps_tree_and_restart_resumes_unfinished_stage(self):
        job_id = self.upload()
        job, record = self.separate_started(job_id)
        completed_normalize = job['steps']['normalize']['directory']
        self.crash()
        wait_for(lambda: not running_tree(record), description='worker cleanup after service SIGKILL')
        self.start()
        recovered, _ = self.separate_started(job_id, previous_attempt=job['attempt_id'])
        self.assertEqual(recovered['steps']['normalize']['directory'], completed_normalize)
        with sqlite3.connect(self.data / 'catalog.sqlite') as database:
            old = json.loads(database.execute('SELECT data FROM attempts WHERE id=?',
                                             (job['attempt_id'],)).fetchone()[0])
        self.assertEqual(old['status'], 'interrupted')
        self.assert_original_preserved(job['track_id'])

    def test_retry_does_not_reuse_same_size_tampered_normalization(self):
        job_id = self.upload()
        job, record = self.separate_started(job_id)
        self.request('/api/jobs/' + job_id + '/cancel', {})
        wait_for(lambda: self.job(job_id)['state'] == 'cancelled', description='cancelled job')
        self.assertFalse(running_tree(record))
        original_step = job['steps']['normalize']
        normalized = self.data / original_step['directory'] / 'normalized.wav'
        expected = hashlib.sha256(normalized.read_bytes()).hexdigest()
        tampered = bytearray(normalized.read_bytes())
        tampered[-1] ^= 1
        normalized.write_bytes(tampered)
        retry = self.request('/api/tracks/' + job['track_id'] + '/retry', {})
        recovered, _ = self.separate_started(retry['id'])
        self.assertNotEqual(recovered['steps']['normalize']['directory'], original_step['directory'])
        fresh = self.data / recovered['steps']['normalize']['directory'] / 'normalized.wav'
        self.assertEqual(hashlib.sha256(fresh.read_bytes()).hexdigest(), expected)
        self.assert_original_preserved(job['track_id'])

    def test_restart_revalidates_completed_upstream_cache_before_resuming(self):
        job_id = self.upload()
        job, record = self.separate_started(job_id)
        original_step = job['steps']['normalize']
        normalized = self.data / original_step['directory'] / 'normalized.wav'
        expected = hashlib.sha256(normalized.read_bytes()).hexdigest()
        self.crash()
        wait_for(lambda: not running_tree(record), description='worker cleanup after service SIGKILL')
        tampered = bytearray(normalized.read_bytes())
        tampered[-1] ^= 1
        normalized.write_bytes(tampered)
        self.start()
        recovered, _ = self.separate_started(job_id, previous_attempt=job['attempt_id'])
        self.assertNotEqual(recovered['steps']['normalize']['directory'], original_step['directory'],
                            'Restart reused adulterated upstream normalization')
        fresh = self.data / recovered['steps']['normalize']['directory'] / 'normalized.wav'
        self.assertEqual(hashlib.sha256(fresh.read_bytes()).hexdigest(), expected)
        self.assert_original_preserved(job['track_id'])


if __name__ == '__main__':
    unittest.main()
