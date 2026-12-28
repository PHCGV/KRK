import unittest

from lyrics import fetch_lyrics, parse_lyrics_document, LyricsSourceError


class LyricsProviderTests(unittest.TestCase):
    def test_genius_blocks_are_joined_and_page_chrome_is_removed(self):
        html = '''<div data-lyrics-container="true">8 Contributors<br>MIRROR Lyrics<br>[Verse 1]<br>目と目を合わせてよ</div>
                  <div data-lyrics-container="true">[Chorus]<br>Mirror, mirror</div>'''
        result = parse_lyrics_document('https://genius.com/Ado-mirror-lyrics', html)
        self.assertEqual(result['provider'], 'genius')
        self.assertEqual(result['text'], '目と目を合わせてよ\nMirror, mirror')
        self.assertFalse(result['authorized'])
        self.assertIn('direitos', result['conditions'])

    def test_only_allowlisted_lyrics_sources_are_accepted(self):
        for url in ('https://evil.example/lyrics', 'http://genius.com/Ado-mirror-lyrics',
                    'https://genius.com.evil.example/Ado-mirror-lyrics'):
            with self.subTest(url=url), self.assertRaises(LyricsSourceError):
                parse_lyrics_document(url, '<div data-lyrics-container="true">x</div>')

    def test_empty_source_is_explicitly_unavailable(self):
        with self.assertRaises(LyricsSourceError):
            parse_lyrics_document('https://genius.com/Ado-mirror-lyrics', '<html></html>')

    def test_uta_net_is_not_scraped_without_provider_permission(self):
        class ExplodingOpener:
            def open(self, *args, **kwargs):
                raise AssertionError('network should not be opened for a restricted provider')

        with self.assertRaisesRegex(LyricsSourceError, 'não autoriza') as context:
            fetch_lyrics('https://www.uta-net.com/song/355040/', opener=ExplodingOpener())
        self.assertEqual(context.exception.code, 'provider-restricted')


if __name__ == '__main__':
    unittest.main()
