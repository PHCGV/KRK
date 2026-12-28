import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import MagicMock, patch
import wave

from official_lyrics import _connect_public, download_caption, https_url, import_official_lyrics


class OfficialLyricsTests(unittest.TestCase):
    def test_importer_preserves_text_and_times_and_rejects_accidental_replacement(self):
        with TemporaryDirectory() as scratch:
            root = Path(scratch)
            recording = root / 'recording.wav'
            with wave.open(str(recording), 'wb') as media:
                media.setparams((1, 2, 16000, 0, 'NONE', 'not compressed'))
                media.writeframes(bytes(32000))
            caption = root / 'lyrics.vtt'
            caption.write_text('WEBVTT\n\n00:00.100 --> 00:00.900\n<c.voice>こんにちは</c>\n', encoding='utf-8')
            kwargs = dict(source='https://artist.example/recording', asset=caption, permission='Licença de teste')
            path, entry = import_official_lyrics(recording, root / 'lyrics', **kwargs)
            self.assertEqual(entry['source_sha256'], hashlib.sha256(recording.read_bytes()).hexdigest())
            self.assertEqual(entry['cues'], [{'text': 'こんにちは', 'start': .1, 'end': .9, 'end_inferred': False}])
            saved = path.read_bytes()
            with self.assertRaisesRegex(ValueError, 'Já existe'):
                import_official_lyrics(recording, root / 'lyrics', **kwargs)
            self.assertEqual(path.read_bytes(), saved)
            caption.write_text('WEBVTT\n\n00:00.100 --> 00:01.900\nFora dos limites\n', encoding='utf-8')
            with self.assertRaises(ValueError):
                import_official_lyrics(recording, root / 'lyrics', replace=True, **kwargs)
            self.assertEqual(path.read_bytes(), saved)

    def test_remote_caption_does_not_follow_redirect_or_import_html(self):
        url = https_url('https://artist.example/song.vtt')
        factory = MagicMock()
        response = factory.return_value.getresponse.return_value.__enter__.return_value
        for status, mime in [(302, 'text/vtt'), (200, 'text/html; charset=utf-8')]:
            response.status = status
            response.getheader.return_value = mime
            with self.assertRaises(ValueError):
                download_caption(url, connection_factory=factory)
        response.read.assert_not_called()
        response.status = 200
        response.getheader.return_value = 'text/vtt'
        response.read.return_value = b'WEBVTT'
        self.assertEqual(download_caption(url, connection_factory=factory), b'WEBVTT')

    def test_private_address_and_embedded_credentials_are_rejected(self):
        for url in ('http://artist.example/lyrics.srt', 'https://user@artist.example/subtitles.srt',
                    'https://artist.example/song.vtt?token=example'):
            with self.subTest(url=url), self.assertRaises(ValueError):
                https_url(url)
        with patch('official_lyrics.socket.getaddrinfo', return_value=[(2, 1, 6, '', ('127.0.0.1', 443))]), \
                patch('official_lyrics.socket.socket') as socket_factory, self.assertRaises(ValueError):
            _connect_public('artist.example', 5)
        socket_factory.assert_not_called()
