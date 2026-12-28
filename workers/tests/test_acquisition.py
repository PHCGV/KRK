import sys
from pathlib import Path
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from acquisition import SourceError, parse_link, classify_error, candidate, identify


class AcquisitionContracts(unittest.TestCase):
    def test_incomplete_public_identity_requests_help_without_download(self):
        with patch('acquisition.public_identity', return_value={'title': None, 'artist': None}):
            result = identify({'url': 'https://open.spotify.com/track/1234567890123456789012', 'config': {}})
        self.assertEqual(result['status'], 'identification-incomplete')
        self.assertEqual(result['candidates'], [])

    def test_supplied_identification_survives_provider_unavailable(self):
        with patch('acquisition.public_identity', side_effect=TimeoutError()), \
             patch('acquisition.youtube_info', return_value={'entries': [{'id': 'zsBBWBEZkFQ', 'title': 'MIRROR'}]}):
            result = identify({'url': 'https://open.spotify.com/track/1234567890123456789012',
                               'title': 'MIRROR', 'artist': 'Ado', 'config': {}})
        self.assertEqual(result['status'], 'awaiting-confirmation')
        self.assertEqual(len(result['candidates']), 1)
        self.assertEqual(result['provided']['artist'], 'Ado')

    def test_only_track_links_on_supported_public_hosts(self):
        self.assertEqual(parse_link('https://youtu.be/zsBBWBEZkFQ?t=30')['url'],
                         'https://www.youtube.com/watch?v=zsBBWBEZkFQ')
        self.assertEqual(parse_link('https://open.spotify.com/intl-pt/track/1234567890123456789012')['provider'], 'spotify')
        self.assertEqual(parse_link('https://music.apple.com/br/album/mirror/123?i=456')['id'], '456')
        for url in ['file:///etc/passwd', 'http://127.0.0.1/test', 'https://youtube.com.evil.example/watch?v=zsBBWBEZkFQ',
                    'https://www.youtube.com:444/watch?v=zsBBWBEZkFQ', 'https://user:pass@youtube.com/watch?v=zsBBWBEZkFQ',
                    'https://www.youtube.com/playlist?list=PL123', 'https://open.spotify.com/album/123']:
            with self.subTest(url=url), self.assertRaises(SourceError):
                parse_link(url)

    def test_network_failure_categories_are_not_generic(self):
        self.assertEqual(classify_error('HTTP Error 429: Too Many Requests'), 'access-limited')
        self.assertEqual(classify_error('Video unavailable'), 'source-unavailable')
        self.assertEqual(classify_error('timed out'), 'timeout')
        self.assertEqual(classify_error('Connection reset by peer'), 'network-error')

    def test_candidate_preserves_uncertainty_and_never_guesses_performer(self):
        value = candidate({'id': 'zsBBWBEZkFQ', 'title': 'MIRROR live cover', 'duration': 179})
        self.assertIsNone(value['artist'])
        self.assertIn('cover', value['version'])
        self.assertIn('ao vivo', value['version'])
        self.assertEqual(value['duration'], 179)


if __name__ == '__main__':
    unittest.main()
