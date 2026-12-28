import tempfile
import unittest
from pathlib import Path

from krk_lab.corpus import freeze
from krk_lab.pipeline import load_lyrics
from krk_lab.reporting import report, reviewed_capabilities
from krk_lab.storage import digest, read_json, write_json


class ProvenanceTests(unittest.TestCase):
    def test_known_lyrics_cannot_contain_evaluation_annotations(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            (path / 'lyrics.txt').write_text('An original test lyric', encoding='utf-8')
            manifest = {'schema': 'krk.stage1/v1', 'kind': 'lyrics', 'authorized': True,
                        'source': 'written for test', 'text_file': 'lyrics.txt'}
            write_json(path / 'lyrics.json', manifest)
            self.assertEqual(load_lyrics(path / 'lyrics.json')[0], 'An original test lyric')
            manifest['words'] = [{'start': 1, 'end': 2, 'text': 'test'}]
            write_json(path / 'lyrics.json', manifest)
            with self.assertRaises(ValueError):
                load_lyrics(path / 'lyrics.json')

    def test_empty_corpus_cannot_be_frozen_or_release_stage_two(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            config = read_json(Path(__file__).resolve().parents[1] / 'config.json')
            with self.assertRaises(ValueError):
                freeze({'tracks': []}, config, path, path, 'tester')
            result = report(path)
            self.assertFalse(result['stage2_release'])
            self.assertEqual(result['decision'], 'inconclusive')

    def test_technical_lyrics_allow_deferred_review_but_not_annotations(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            (path / 'text.txt').write_text('Words written for this test', encoding='utf-8')
            manifest = {'schema': 'krk.stage1/v1', 'kind': 'lyrics', 'authorized': False,
                        'source': 'local test input; review deferred', 'text_file': 'text.txt'}
            write_json(path / 'lyrics.json', manifest)
            self.assertEqual(load_lyrics(path / 'lyrics.json', technical=True)[0],
                             'Words written for this test')
            with self.assertRaises(ValueError):
                load_lyrics(path / 'lyrics.json')
            manifest['melody'] = [{'t': 1, 'f0': 440}]
            write_json(path / 'lyrics.json', manifest)
            with self.assertRaises(ValueError):
                load_lyrics(path / 'lyrics.json', technical=True)

    def test_external_provider_metadata_is_preserved_without_authorization(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            (path / 'text.txt').write_text('Texto experimental', encoding='utf-8')
            write_json(path / 'lyrics.json', {'schema': 'krk.stage1/v1', 'kind': 'lyrics',
                'authorized': False, 'source': 'https://genius.com/example',
                'provider': 'genius', 'conditions': 'direitos pendentes',
                'source_sha256': 'a' * 64, 'text_file': 'text.txt'})
            text, provenance = load_lyrics(path / 'lyrics.json', technical=True)
            self.assertEqual(text, 'Texto experimental')
            self.assertEqual(provenance['manifest']['provider'], 'genius')

    def test_capability_decision_requires_unchanged_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / 'measurement.json'
            write_json(path, {'measurement': 'test'})
            evidence = {'capabilities': {'melody': {'decision': 'approved', 'reviewer': 'tester',
                'files': [{'path': path.name, 'sha256': digest(path)}]}}}
            self.assertEqual(reviewed_capabilities(evidence, root)['melody']['decision'], 'approved')
            write_json(path, {'measurement': 'modified'})
            self.assertEqual(reviewed_capabilities(evidence, root)['melody']['decision'], 'inconclusive')
