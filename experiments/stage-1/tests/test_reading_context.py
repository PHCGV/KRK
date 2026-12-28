"""Japanese reading regressions using the pinned, optional Sudachi worker runtime.

Run with ``.venv-reading/bin/python -m unittest discover -s tests
-p test_reading_context.py -v``. Core-only installations skip this integration;
an installed but broken dictionary is an error, not a reason to skip.
"""
import importlib.util
import unittest
from unittest.mock import patch

from krk_lab.worker import reading


SUDACHI_AVAILABLE = all(importlib.util.find_spec(name) is not None
                        for name in ('sudachipy', 'sudachidict_core'))


@unittest.skipUnless(SUDACHI_AVAILABLE, 'Optional Sudachi/core dictionary worker dependencies are absent')
class ReadingContextIntegrationTests(unittest.TestCase):
    def read_alignment(self, words):
        with patch('krk_lab.worker.read_json', return_value={'words': words}):
            return reading({'language': 'ja', 'alignment': 'alignment.json'})

    def test_character_units_preserve_compound_dictionary_reading(self):
        # WhisperX can emit one alignment unit per character. Pronouncing each
        # character independently produces ヒホン / ヒホンゴ instead of a word.
        for text, expected_reading in [('日本', 'ニッポン'), ('日本語', 'ニホンゴ')]:
            with self.subTest(text=text):
                boundaries = [(12.10, 12.26), (12.31, 12.92), (13.00, 13.29)]
                words = [{'text': char, 'start': start, 'end': end}
                         for char, (start, end) in zip(text, boundaries)]

                result = self.read_alignment(words)

                self.assertEqual(
                    [(item['text'], item['reading'], item['start'], item['end'])
                     for item in result['reading']],
                    [(text, expected_reading, words[0]['start'], words[-1]['end'])],
                )
                self.assertFalse(result['reading'][0]['reviewed'])
                self.assertEqual(result['reading'][0]['source'], 'dictionary')

    def test_contextual_tokens_keep_their_own_aligned_character_intervals(self):
        words = [
            {'text': '日', 'start': 5.04, 'end': 5.10},
            {'text': '本', 'start': 5.13, 'end': 5.43},
            {'text': '語', 'start': 5.46, 'end': 5.57},
            {'text': 'で', 'start': 5.60, 'end': 5.70},
            {'text': 'す', 'start': 5.72, 'end': 5.95},
        ]

        result = self.read_alignment(words)

        self.assertEqual(
            [(item['text'], item['reading'], item['start'], item['end'])
             for item in result['reading']],
            [('日本語', 'ニホンゴ', 5.04, 5.57), ('です', 'デス', 5.60, 5.95)],
        )

    def test_coarse_alignment_does_not_invent_internal_token_timestamps(self):
        # When no character boundaries exist, both dictionary tokens must retain
        # the enclosing alignment interval rather than dividing it uniformly.
        words = [{'text': '日本語です', 'start': 7.10, 'end': 8.70}]

        result = self.read_alignment(words)

        self.assertEqual(
            [(item['text'], item['reading'], item['start'], item['end'])
             for item in result['reading']],
            [('日本語', 'ニホンゴ', 7.10, 8.70), ('です', 'デス', 7.10, 8.70)],
        )


if __name__ == '__main__':
    unittest.main()
