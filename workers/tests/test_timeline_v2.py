"""Lyric timelines must follow observed text, never distribute it through silence.

All lyrics below are original synthetic fixtures, independent of commercial songs.
These tests exercise the public timeline contract without ASR or alignment models.
"""
import copy
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'experiments/stage-1'))
sys.path.insert(0, str(ROOT / 'workers'))

from timeline import anchor_lines, source_lines


class SourceLineTests(unittest.TestCase):
    def test_mixed_script_tokens_reconstruct_source_without_losing_spacing(self):
        surfaces = ['  朝の空、 Blue  sky!  ', 'か\u3099くふと café — 星の歌。']

        lines = source_lines('\n'.join(surfaces), 'ja')

        self.assertEqual([line['surface'] for line in lines], surfaces)
        for line in lines:
            self.assertEqual(''.join(token['surface'] for token in line['tokens']),
                             line['surface'])

    def test_repeated_lines_keep_distinct_stable_identities(self):
        text = '朝の空を見上げよう\n夜の海へ歩こう\n朝の空を見上げよう'

        first = source_lines(text, 'ja')
        second = source_lines(text, 'ja')

        self.assertEqual([line['id'] for line in first],
                         [line['id'] for line in second])
        self.assertEqual(len({line['id'] for line in first}), 3)
        self.assertEqual(len({line['ordinal'] for line in first}), 3)
        self.assertEqual([line['ordinal'] for line in first],
                         sorted(line['ordinal'] for line in first))

    def test_unobserved_source_has_no_timing(self):
        lines = source_lines('A paper boat\nCrosses the stream', 'en')

        for line in lines:
            self.assertEqual(line['status'], 'unmatched')
            self.assertIsNone(line['start'])
            self.assertIsNone(line['end'])
            for token in line['tokens']:
                self.assertIsNone(token.get('start'))
                self.assertIsNone(token.get('end'))

    def test_latin_text_in_japanese_song_has_no_invented_furigana(self):
        lines = source_lines('青い空、 Open the window!', 'ja')
        latin_tokens = [token for token in lines[0]['tokens']
                        if re.search(r'[A-Za-z]', token['surface'])]

        self.assertTrue(latin_tokens)
        for token in latin_tokens:
            self.assertFalse(token.get('reading'))

    def test_punctuation_is_preserved_but_is_not_a_timed_lyric_token(self):
        line = source_lines('青い空、 Open the window!', 'ja')[0]
        punctuation = [token for token in line['tokens']
                       if token['surface'] in {'、', '!', ' '}]

        self.assertTrue(punctuation)
        for token in punctuation:
            self.assertTrue(token['punctuation'])
            self.assertEqual(token['timing_status'], 'not-timed')
            self.assertIsNone(token['start'])
            self.assertIsNone(token['end'])

    def test_unicode_surface_and_combining_marks_are_retained_without_normalizing_source(self):
        surface = 'か\u3099くふと café — 星の歌。'
        line = source_lines(surface, 'ja')[0]

        self.assertEqual(line['surface'], surface)
        self.assertEqual(''.join(token['surface'] for token in line['tokens']), surface)
        self.assertIn('café', [token['surface'] for token in line['tokens']])


class ObservedAnchorTests(unittest.TestCase):
    def assert_unmatched(self, line):
        self.assertEqual(line['status'], 'unmatched')
        self.assertIsNone(line['start'])
        self.assertIsNone(line['end'])

    def test_missing_first_thirty_seconds_does_not_redistribute_reference(self):
        lines = source_lines('朝の窓を開けよう\n星の階段を登ろう\n帰り道には灯り', 'ja')
        passes = [[{'start': 34.0, 'end': 38.0, 'text': '星の階段を登ろう'},
                   {'start': 52.0, 'end': 56.0, 'text': '帰り道には灯り'}]]

        result = anchor_lines(lines, passes, 90.0)

        self.assert_unmatched(result[0])
        self.assertEqual(result[1]['status'], 'aligned')
        self.assertEqual((result[1]['start'], result[1]['end']), (34.0, 38.0))
        self.assertEqual(result[2]['status'], 'aligned')
        self.assertEqual((result[2]['start'], result[2]['end']), (52.0, 56.0))

    def test_no_asr_observations_leave_entire_song_unmatched(self):
        lines = source_lines('A silver kite\nAbove the trees', 'en')

        for passes in ([], [[]], [[], []]):
            with self.subTest(passes=passes):
                for line in anchor_lines(lines, passes, 60.0):
                    self.assert_unmatched(line)

    def test_unrelated_transcript_cannot_become_lyric_timing(self):
        lines = source_lines('星の階段を登ろう\n帰り道には灯り', 'ja')
        passes = [[{'start': 8.0, 'end': 12.0,
                    'text': 'The technician checks microphone levels.'}]]

        result = anchor_lines(lines, passes, 60.0)

        for line in result:
            self.assert_unmatched(line)

    def test_one_chorus_observation_does_not_identify_two_occurrences(self):
        lines = source_lines('We follow the morning light\n'
                             'A thousand leaves fall softly\n'
                             'We follow the morning light', 'en')
        passes = [[{'start': 40.0, 'end': 44.0,
                    'text': 'We follow the morning light'}]]

        result = anchor_lines(lines, passes, 90.0)

        self.assert_unmatched(result[0])
        self.assert_unmatched(result[2])

    def test_unique_verses_resolve_repeated_choruses_on_either_side(self):
        surfaces = ['The first train crosses the valley',
                    'We follow the morning light',
                    'The last boat reaches the harbor',
                    'We follow the morning light']
        lines = source_lines('\n'.join(surfaces), 'en')
        passes = [[{'start': start, 'end': start + 3.0, 'text': surface}
                   for start, surface in zip((4.0, 12.0, 30.0, 42.0), surfaces)]]

        result = anchor_lines(lines, passes, 60.0)

        self.assertEqual([line['status'] for line in result], ['aligned'] * 4)
        self.assertEqual([line['start'] for line in result], [4.0, 12.0, 30.0, 42.0])

    def test_punctuation_normalization_for_matching_never_changes_surface(self):
        lines = source_lines('  Open the window, softly!  \n星の階段を登ろう。', 'ja')
        before = copy.deepcopy(lines)
        passes = [[{'start': 5.0, 'end': 9.0, 'text': 'open the window softly'},
                   {'start': 14.0, 'end': 17.0, 'text': '星の階段を登ろう'}]]

        result = anchor_lines(lines, passes, 30.0)

        self.assertEqual(lines, before, 'Anchoring must not mutate its source input')
        self.assertEqual([line['surface'] for line in result],
                         [line['surface'] for line in before])
        self.assertEqual([line['id'] for line in result],
                         [line['id'] for line in before])
        self.assertEqual([line['status'] for line in result], ['aligned', 'aligned'])
        for line in result:
            self.assertEqual(''.join(token['surface'] for token in line['tokens']),
                             line['surface'])

    def test_contradictory_observations_do_not_reverse_lyric_order(self):
        lines = source_lines('The first train crosses the valley\n'
                             'The last boat reaches the harbor', 'en')
        passes = [[{'start': 4.0, 'end': 8.0,
                    'text': 'The last boat reaches the harbor'},
                   {'start': 30.0, 'end': 34.0,
                    'text': 'The first train crosses the valley'}]]

        result = anchor_lines(lines, passes, 60.0)

        self.assertEqual([line['surface'] for line in result],
                         [line['surface'] for line in lines])
        timed = [line for line in result if line['status'] == 'aligned']
        for earlier, later in zip(timed, timed[1:]):
            self.assertLessEqual(earlier['end'], later['start'])

    def test_invalid_observation_intervals_never_create_published_timing(self):
        surface = 'The paper boat reaches home'
        lines = source_lines(surface, 'en')
        for start, end in ((-4.0, -1.0), (12.0, 10.0), (14.0, 14.0),
                           (61.0, 64.0), (float('nan'), 5.0), (1.0, float('inf'))):
            with self.subTest(start=start, end=end):
                result = anchor_lines(lines, [[{'start': start, 'end': end,
                                               'text': surface}]], 60.0)
                self.assert_unmatched(result[0])


if __name__ == '__main__':
    unittest.main()
