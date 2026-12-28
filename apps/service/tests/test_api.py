"""Real HTTP + SQLite + FFmpeg tests; no external source is simulated as verified."""
import hashlib
import os
import json
from pathlib import Path
import socket
import subprocess
import tempfile
import time
import unittest
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen
from uuid import UUID

ROOT = Path(__file__).resolve().parents[3]
LAB = ROOT / 'experiments/stage-1'


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            self.port = sock.getsockname()[1]
        self.base = f'http://127.0.0.1:{self.port}'
        self.web = self.root / 'web'
        self.web.mkdir()
        self.script = b'export const testAsset = true;\n'
        (self.web / 'solo.js').write_bytes(self.script)
        config = json.loads((LAB / 'config.runtime.json').read_text())
        config.update(processing_enabled=False, lock_root=str(self.root / 'locks'))
        self.config = self.root / 'config.json'
        self.config.write_text(json.dumps(config))
        self.log = (self.root / 'service.log').open('w+')
        self.start()

    def start(self):
        self.process = subprocess.Popen([str(Path(os.environ.get("KRK_SERVICE_BINARY", ROOT / 'apps/service/build/krk-service'))),
            '--root', str(self.root / 'data'), '--config', str(self.config),
            '--port', str(self.port), '--web', str(self.web)], stdout=self.log, stderr=self.log)
        self.wait(lambda: self.request('/api/health'))

    def stop(self):
        self.process.terminate()
        self.process.wait(timeout=10)

    def tearDown(self):
        self.stop()
        self.log.close()
        self.temporary.cleanup()

    def wait(self, predicate):
        end = time.monotonic() + 15
        while time.monotonic() < end:
            try:
                result = predicate()
                if result:
                    return result
            except (ConnectionError, OSError):
                pass
            time.sleep(.05)
        self.log.flush()
        self.fail('Timed out: ' + (self.root / 'service.log').read_text())

    def request(self, path, data=None, headers=None, raw=False, *, admin=True):
        headers = {**({'X-KRK-Client': 'web'} if admin else {}), **(headers or {})}
        if isinstance(data, dict):
            data = json.dumps(data).encode()
            headers['Content-Type'] = 'application/json'
        with urlopen(Request(self.base + quote(path, safe='/?=&'), data=data, headers=headers), timeout=5) as response:
            return (response.status, response.read(), response.headers) if raw else json.load(response)

    def upload(self, content, filename='日本語.wav'):
        boundary = 'krk-test-boundary'
        body = (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{filename}"\r\n'
                'Content-Type: audio/wav\r\n\r\n').encode() + content
        body += (f'\r\n--{boundary}\r\nContent-Disposition: form-data; name="title"\r\n\r\n'
                 f'Música 日本語\r\n--{boundary}--\r\n').encode()
        return self.request('/api/imports/file', body,
            {'Content-Type': 'multipart/form-data; boundary=' + boundary})

    def audio(self):
        source = self.root / 'original.wav'
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i',
            'sine=frequency=440:duration=1', str(source)], check=True)
        return source.read_bytes()

    def test_static_asset_accepts_same_origin_on_configured_port(self):
        self.assertNotIn(self.port, (8766, 5174, 4174))
        for host in (f'127.0.0.1:{self.port}', f'localhost:{self.port}'):
            with self.subTest(host=host):
                status, content, _ = self.request('/solo.js', headers={
                    'Host': host, 'Origin': f'http://{host}', 'Sec-Fetch-Site': 'same-origin',
                }, raw=True, admin=False)
                self.assertEqual((status, content), (200, self.script))

    def test_configured_origin_preserves_local_access_checks(self):
        other_origin = f'http://127.0.0.1:{self.port - 1}'
        for headers in (
            {'Origin': other_origin},
            {'Origin': 'http://127.0.0.1:8766'},
            {'Origin': f'http://localhost:{self.port}'},
            {'Origin': self.base, 'Sec-Fetch-Site': 'cross-site'},
            {'Origin': 'http://localhost:5174', 'Sec-Fetch-Site': 'cross-site'},
            {'Origin': self.base, 'Host': 'outside.example'},
            {'Origin': other_origin, 'Host': other_origin.removeprefix('http://')},
        ):
            with self.subTest(headers=headers):
                with self.assertRaises(HTTPError) as denied:
                    self.request('/solo.js', headers=headers, raw=True, admin=False)
                with denied.exception as response:
                    self.assertEqual(response.code, 403)
        for port in (5174, 4174):
            for host in ('127.0.0.1', 'localhost'):
                with self.subTest(development_origin=f'{host}:{port}'):
                    status, content, _ = self.request('/solo.js', headers={
                        'Origin': f'http://{host}:{port}',
                    }, raw=True, admin=False)
                    self.assertEqual((status, content), (200, self.script))
                    status, content, _ = self.request('/solo.js', headers={
                        'Host': f'{host}:{port}',
                    }, raw=True, admin=False)
                    self.assertEqual((status, content), (200, self.script))
        for admin, expected in ((False, 403), (True, 422)):
            with self.subTest(admin=admin):
                with self.assertRaises(HTTPError) as denied:
                    self.request('/api/imports/link', {}, {'Origin': self.base}, admin=admin)
                with denied.exception as response:
                    self.assertEqual(response.code, expected)

    def test_local_profiles_preserve_names_and_identity_after_restart(self):
        self.assertEqual(self.request('/api/profiles'), {'profiles': []})
        profiles = []
        for name in ('  Joana da Conceição  ', '佐藤 はる', '佐藤 はる', 'Joa\u0303o 🎤', 'は' * 100):
            with self.subTest(name=name):
                status, content, _ = self.request('/api/profiles', {'name': name, 'id': 'client-id'}, raw=True)
                self.assertEqual(status, 201)
                profile = json.loads(content)
                UUID(profile['id'])
                self.assertEqual(profile, {'id': profile['id'], 'name': name})
                profiles.append(profile)
        self.assertEqual(len({profile['id'] for profile in profiles}), len(profiles))
        expected = {'profiles': list(reversed(profiles))}
        self.assertEqual(self.request('/api/profiles'), expected)
        self.stop()
        self.start()
        self.assertEqual(self.request('/api/profiles'), expected)

    def test_local_profiles_reject_invalid_names_and_nonadministrative_access(self):
        for data in ({}, {'name': None}, {'name': 7}, {'name': ''}, {'name': '  \u3000'},
                     {'name': 'Nome\u0000'}, {'name': 'Nome\nSobrenome'}, {'name': 'は' * 101},
                     b'{"name":"\xff"}', b'{"name":"\xed\xa0\x80"}', b'{"name":"\xc0\xaf"}'):
            with self.subTest(data=data):
                with self.assertRaises(HTTPError) as denied:
                    self.request('/api/profiles', data, {'Content-Type': 'application/json'})
                with denied.exception as response:
                    self.assertEqual(response.code, 422)
        for data, headers, admin in (
            ({'name': 'Perfil local'}, {}, False),
            ({'name': 'Perfil local'}, {'Origin': 'https://outside.example'}, True),
            (None, {'Origin': 'https://outside.example'}, True),
        ):
            with self.subTest(data=data, admin=admin):
                with self.assertRaises(HTTPError) as denied:
                    self.request('/api/profiles', data, headers, admin=admin)
                with denied.exception as response:
                    self.assertEqual(response.code, 403)
        self.assertEqual(self.request('/api/profiles'), {'profiles': []})

    def test_import_search_preview_duplicate_cancel_and_restart(self):
        content = self.audio()
        imported = self.upload(content)
        track = self.wait(lambda: next(iter(self.request('/api/tracks')['tracks']), None))
        self.assertEqual(track['title'], 'Música 日本語')
        self.assertEqual(track['sha256'], hashlib.sha256(content).hexdigest())
        self.assertEqual(len(self.request('/api/tracks?q=日本語')['tracks']), 1)
        status, audio, headers = self.request('/api/artifacts/' + track['original_artifact_id'],
            headers={'Range': 'bytes=0-99'}, raw=True)
        self.assertEqual(status, 206)
        self.assertEqual(audio, content[:100])
        self.assertEqual(headers['Accept-Ranges'], 'bytes')
        duplicate = self.upload(content, 'outra origem.wav')
        self.wait(lambda: any(j.get('duplicate') for j in self.request('/api/jobs')['jobs']))
        self.assertEqual(len(self.request('/api/tracks')['tracks']), 1)
        self.assertEqual(len(self.request('/api/tracks/' + track['id'])['sources']), 2)
        self.request('/api/jobs/' + imported['id'] + '/cancel', {})
        self.assertEqual(self.request('/api/tracks/' + track['id'])['state'], 'cancelled')
        self.stop()
        self.start()
        persisted = self.request('/api/tracks/' + track['id'])
        self.assertEqual(persisted['sha256'], track['sha256'])
        retry = self.request('/api/tracks/' + track['id'] + '/retry', {})
        self.assertEqual(retry['state'], 'queued')
        events = self.request('/api/events?after=0')
        self.assertGreater(events['sequence'], 0)
        self.assertEqual((self.root / 'original.wav').read_bytes(), content)

    def test_official_lyrics_import_is_bound_to_recording_and_survives_restart(self):
        media = self.audio()
        self.upload(media)
        track = self.wait(lambda: next(iter(self.request('/api/tracks')['tracks']), None))
        path = '/api/tracks/' + track['id'] + '/official-lyrics'
        self.assertEqual(self.request(path), {'lyrics': None})
        fixture = self.root / 'caption.vtt'
        fixture.write_text('WEBVTT\n\n00:00.125 --> 00:00.750\nLetra oficial de teste\n', encoding='utf-8')
        source = 'https://artist.example/recording/caption.vtt'
        subprocess.run(['python3', '-B', str(ROOT / 'scripts/import_lyrics.py'), '--official',
            '--source', track['original_path'], '--root', str(self.root / 'data/lyrics'),
            '--file', str(fixture), '--url', source, '--permission', 'Licença de teste', '--confirm-recording'],
            check=True, capture_output=True)
        result = self.request(path)
        official = result['lyrics']
        self.assertEqual(official['source'], source)
        self.assertEqual(official['source_sha256'], track['sha256'])
        self.assertEqual(official['cues'], [{'text': 'Letra oficial de teste', 'start': .125,
                                             'end': .75, 'end_inferred': False}])
        self.assertNotIn('authorization', official)
        self.stop()
        self.start()
        self.assertEqual(self.request(path), result)
        manifest = self.root / 'data/lyrics' / (track['sha256'] + '.official.json')
        saved = json.loads(manifest.read_bytes())
        manifest.write_text(json.dumps({**saved, 'source_sha256': 'f' * 64}), encoding='utf-8')
        with self.assertRaises(HTTPError) as rejected:
            self.request(path)
        self.assertEqual(rejected.exception.code, 409)
        rejected.exception.close()

    def test_corruption_and_cross_origin_are_rejected(self):
        imported = self.upload(b'corrupt', 'broken.mp3')
        job = self.wait(lambda: next((j for j in self.request('/api/jobs')['jobs']
            if j['id'] == imported['id'] and j['state'] == 'failed'), None))
        self.assertEqual(job['state'], 'failed')
        self.assertEqual(self.request('/api/tracks')['tracks'], [])
        with self.assertRaises(HTTPError) as denied:
            self.request('/api/imports/link', {'url': 'https://youtube.com/watch?v=abc'},
                         {'Origin': 'https://untrusted.example'})
        with denied.exception as response:
            self.assertEqual(response.code, 403)

    def test_link_error_is_specific_and_can_be_retried_without_a_track(self):
        imported = self.request('/api/imports/link', {'url': 'https://untrusted.example/song'})
        job = self.wait(lambda: next((j for j in self.request('/api/jobs')['jobs']
            if j['id'] == imported['id'] and j['state'] == 'failed'), None))
        self.assertEqual(job['error_code'], 'unsupported-link')
        refined = self.request('/api/jobs/' + job['id'] + '/refine', {'title': 'Música', 'artist': 'Teste'})
        self.assertEqual(refined['url'], imported['url'])
        self.assertEqual(refined['title'], 'Música')
        self.assertEqual(refined['next'], 'identify')
        self.assertEqual(refined['state'], 'queued')


    def test_studio_reference_binding_confirmation_and_removal(self):
        imported = self.upload(self.audio())
        track = self.wait(lambda: next(iter(self.request('/api/tracks')['tracks']), None))
        path = '/api/tracks/' + track['id'] + '/references'
        self.request('/api/jobs/' + imported['id'] + '/cancel', {})
        content = b'[00:00.25]Test'
        def send(confirmed):
            body = b'--krk\r\nContent-Disposition: form-data; name="file"; filename="test.lrc"\r\n\r\n' + content
            for key, value in {'confirmed': confirmed, 'source':'fixture', 'conditions':'test'}.items():
                body += f'\r\n--krk\r\nContent-Disposition: form-data; name="{key}"\r\n\r\n{value}'.encode()
            return self.request(path, body+b'\r\n--krk--\r\n', {'Content-Type':'multipart/form-data; boundary=krk'})
        with self.assertRaises(HTTPError) as denied:
            send('false')
        self.assertEqual(denied.exception.code,422)
        ref = send('true')
        self.assertEqual(ref['kind'],'lyrics')
        self.assertEqual(ref['sha256'], hashlib.sha256(content).hexdigest())
        self.assertEqual(ref['source_sha256'],track['sha256'])
        self.assertEqual(self.request(path)['references'][0]['id'],ref['id'])
        req = Request(self.base+path+'/'+ref['id'],method='DELETE',headers={'X-KRK-Client':'web'})
        with urlopen(req,timeout=5) as response:
            self.assertTrue(json.load(response)['removed'])
        self.assertTrue(self.request(path)['references'][0]['removed'])
        self.assertTrue(self.request('/api/tracks/'+track['id'])['references_changed'])


if __name__ == '__main__':
    unittest.main()
