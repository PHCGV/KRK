"""External references retain authored lyrics and timing, or fail explicitly.

Fixtures use original text and hand-authored Standard MIDI events. They require
no external service and do not assume the reader's parser implementation.
"""
from pathlib import Path
import struct
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'workers'))

from reference_files import MAX_REFERENCE_BYTES, parse_reference


def midi_bytes(*tracks):
    """Wrap independently specified MIDI track bytes; division is 480 ticks/qn."""
    header = b'MThd' + struct.pack('>IHHH', 6, int(len(tracks) > 1), len(tracks), 480)
    return header + b''.join(b'MTrk' + struct.pack('>I', len(track)) + track
                             for track in tracks)


END = b'\x00\xff\x2f\x00'
# Delta 480 ticks is encoded as 0x83 0x60; delta 240 as 0x81 0x70.
C4_HALF_SECOND = b'\x00\x90\x3c\x50\x83\x60\x80\x3c\x00' + END
G4_HALF_SECOND = b'\x00\x90\x43\x50\x83\x60\x80\x43\x00' + END
TEMPO_120_BPM = b'\x00\xff\x51\x03\x07\xa1\x20'


class ReferenceFileTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name)

    def parse_text(self, suffix, content, duration=10.0, **options):
        path = self.directory / ('reference' + suffix)
        path.write_text(content, encoding='utf-8')
        return parse_reference(path, duration, **options)

    def parse_midi(self, content, duration=10.0, **options):
        path = self.directory / 'reference.mid'
        path.write_bytes(content)
        return parse_reference(path, duration, **options)

    def test_lrc_uses_next_line_and_audio_end_without_inventing_lyric_text(self):
        result = self.parse_text('.lrc', '[ar:Fixture author]\n'
                                 '[00:01.25]星の小舟\n'
                                 '[00:04.50]Drifts through the night\n', duration=8.0)

        self.assertEqual(result['kind'], 'timed-lyrics')
        self.assertEqual([(line['surface'], line['start'], line['end'])
                          for line in result['lines']],
                         [('星の小舟', 1.25, 4.5),
                          ('Drifts through the night', 4.5, 8.0)])
        self.assertTrue(all(line['end_inferred'] for line in result['lines']))

    def test_enhanced_lrc_retains_word_boundaries_and_exact_surface(self):
        result = self.parse_text('.lrc',
                                 '[00:01.00]<00:01.00>River <00:01.50>stars<00:02.25>\n'
                                 '[00:03.00]Lead us home\n')

        first = result['lines'][0]
        self.assertEqual(first['surface'], 'River stars')
        self.assertEqual([(token['surface'], token['start'], token['end'])
                          for token in first['tokens']],
                         [('River ', 1.0, 1.5), ('stars', 1.5, 2.25)])

    def test_srt_preserves_multiline_text_and_declared_end(self):
        result = self.parse_text('.srt',
                                 '1\n00:00:01,250 --> 00:00:03,750\n'
                                 '星の小舟\nDrifts away\n\n'
                                 '2\n00:00:05,000 --> 00:00:07,000\n'
                                 'Morning finds us\n')

        self.assertEqual(result['kind'], 'timed-lyrics')
        self.assertEqual([(line['surface'], line['start'], line['end'])
                          for line in result['lines']],
                         [('星の小舟\nDrifts away', 1.25, 3.75),
                          ('Morning finds us', 5.0, 7.0)])

    def test_ass_karaoke_centiseconds_are_relative_to_dialogue_start(self):
        content = ('[Script Info]\nScriptType: v4.00+\n'
                   '[Events]\n'
                   'Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n'
                   'Dialogue: 0,0:00:02.00,0:00:04.00,Default,,0,0,0,,{\\k50}River {\\k75}stars\n')

        result = self.parse_text('.ass', content)

        first = result['lines'][0]
        self.assertEqual(first['surface'], 'River stars')
        self.assertEqual((first['start'], first['end']), (2.0, 4.0))
        self.assertEqual([(token['surface'], token['start'], token['end'])
                          for token in first['tokens']],
                         [('River ', 2.0, 2.5), ('stars', 2.5, 3.25)])

    def test_ass_keeps_unmarked_prefix_without_inventing_its_time(self):
        content = ('[Events]\n'
                   'Dialogue: 0,0:00:02.00,0:00:04.00,Default,,0,0,0,,Hey {\\k50}River\n')

        first = self.parse_text('.ass', content)['lines'][0]

        self.assertEqual(first['surface'], 'Hey River')
        self.assertEqual(first['tokens'][0], {'surface': 'Hey ', 'start': None, 'end': None})
        self.assertEqual(first['tokens'][1], {'surface': 'River', 'start': 2.0, 'end': 2.5})

    def test_ttml_namespace_and_duration_preserve_authored_timing(self):
        result = self.parse_text('.ttml',
                                 '<tt xmlns="http://www.w3.org/ns/ttml"><body><div>'
                                 '<p begin="1s" dur="2.5s">星の小舟</p>'
                                 '<p begin="00:00:05.000" end="00:00:07.500">Silent water</p>'
                                 '</div></body></tt>')

        self.assertEqual([(line['surface'], line['start'], line['end'])
                          for line in result['lines']],
                         [('星の小舟', 1.0, 3.5), ('Silent water', 5.0, 7.5)])

    def test_ttml_timed_spans_form_tokens_without_dropping_spaces(self):
        result = self.parse_text('.ttml',
                                 '<tt xmlns="http://www.w3.org/ns/ttml"><body><div>'
                                 '<p begin="0s" end="4s">'
                                 '<span begin="1s" end="1.5s">River </span>'
                                 '<span begin="1.5s" dur="750ms">stars</span>'
                                 '</p></div></body></tt>')

        first = result['lines'][0]
        self.assertEqual(first['surface'], 'River stars')
        self.assertEqual([(token['surface'], token['start'], token['end'])
                          for token in first['tokens']],
                         [('River ', 1.0, 1.5), ('stars', 1.5, 2.25)])

    def test_ttml_keeps_untimed_text_around_timed_spans(self):
        result = self.parse_text('.ttml',
                                 '<tt><body><div><p begin="0s" end="4s">Hey '
                                 '<span begin="1s" end="2s">River</span>!</p></div></body></tt>')

        first = result['lines'][0]
        self.assertEqual(first['surface'], 'Hey River!')
        self.assertEqual([(token['surface'], token['start'], token['end']) for token in first['tokens']],
                         [('Hey ', None, None), ('River', 1.0, 2.0), ('!', None, None)])

    def test_explicit_offset_applies_to_lines_and_word_times(self):
        result = self.parse_text('.lrc',
                                 '[00:01.00]<00:01.00>River <00:01.50>stars<00:02.00>\n',
                                 offset=0.25)

        line = result['lines'][0]
        self.assertEqual(line['start'], 1.25)
        self.assertEqual(line['tokens'][0]['start'], 1.25)
        self.assertEqual(line['tokens'][-1]['end'], 2.25)
        self.assertLessEqual(line['end'], 10.0)

    def test_non_increasing_or_out_of_recording_cues_are_rejected(self):
        invalid = (
            '[00:05.00]River stars\n[00:02.00]Morning finds us\n',
            '[00:05.00]River stars\n[00:05.00]Morning finds us\n',
            '[00:11.00]River stars\n',
        )
        for content in invalid:
            with self.subTest(content=content), self.assertRaises(ValueError):
                self.parse_text('.lrc', content)
        with self.assertRaises(ValueError):
            self.parse_text('.lrc', '[00:01.00]River stars\n', offset=-2.0)
        with self.assertRaises(ValueError):
            self.parse_text('.srt', '1\n00:00:03,000 --> 00:00:01,000\nRiver stars\n')
        with self.assertRaises(ValueError):
            self.parse_text('.srt', '1\n00:00:08,000 --> 00:00:12,000\nRiver stars\n')

    def test_empty_reference_and_unknown_format_are_rejected(self):
        for suffix, content in (('.lrc', ''), ('.lrc', '[ar:Only metadata]\n'),
                                ('.srt', ''), ('.txt', '[00:01.00]River stars\n')):
            with self.subTest(suffix=suffix, content=content), self.assertRaises(ValueError):
                self.parse_text(suffix, content)

    def test_oversized_reference_is_rejected_before_parsing(self):
        path = self.directory / 'reference.lrc'
        with path.open('wb') as stream:
            stream.truncate(MAX_REFERENCE_BYTES + 1)

        with self.assertRaisesRegex(ValueError, '8 MiB'):
            parse_reference(path, 10.0)

    def test_ttml_dtd_and_entities_are_rejected_even_with_valid_cues(self):
        documents = (
            '<!DOCTYPE tt [<!ENTITY lyric "River stars">]>'
            '<tt><body><div><p begin="1s" end="2s">&lyric;</p></div></body></tt>',
            '<!DOCTYPE tt SYSTEM "file:///not-a-fixture">'
            '<tt><body><div><p begin="1s" end="2s">River stars</p></div></body></tt>',
        )
        for content in documents:
            with self.subTest(content=content), self.assertRaises(ValueError):
                self.parse_text('.ttml', content)

    def test_midi_tempo_changes_are_integrated_in_seconds(self):
        # 480 ticks at 120 BPM = .5s, then 480 ticks at 60 BPM = 1s.
        track = (TEMPO_120_BPM +
                 b'\x00\x90\x3c\x50\x83\x60\x80\x3c\x00' +
                 b'\x00\xff\x51\x03\x0f\x42\x40' +
                 b'\x00\x90\x3e\x50\x83\x60\x80\x3e\x00' + END)

        result = self.parse_midi(midi_bytes(track))

        self.assertEqual(result['kind'], 'melody')
        self.assertEqual([(note['midi'], note['start'], note['end'])
                          for note in result['note_events']],
                         [(60, 0.0, 0.5), (62, 0.5, 1.5)])

    def test_midi_requires_track_choice_only_when_multiple_tracks_contain_notes(self):
        conductor = TEMPO_120_BPM + END
        with self.assertRaises(ValueError):
            self.parse_midi(midi_bytes(conductor, C4_HALF_SECOND, G4_HALF_SECOND))

        result = self.parse_midi(midi_bytes(conductor, G4_HALF_SECOND))
        self.assertEqual([note['midi'] for note in result['note_events']], [67])

    def test_midi_track_selection_keeps_only_the_selected_lead_vocal(self):
        result = self.parse_midi(
            midi_bytes(TEMPO_120_BPM + END, C4_HALF_SECOND, G4_HALF_SECOND),
            midi_track=2, offset=0.25)

        self.assertEqual([(note['midi'], note['start'], note['end'])
                          for note in result['note_events']], [(67, 0.25, 0.75)])

    def test_polyphonic_lead_track_is_rejected(self):
        overlapping = (TEMPO_120_BPM + b'\x00\x90\x3c\x50' +
                       b'\x81\x70\x90\x40\x50' +
                       b'\x81\x70\x80\x3c\x00' +
                       b'\x81\x70\x80\x40\x00' + END)

        with self.assertRaises(ValueError):
            self.parse_midi(midi_bytes(overlapping))

    def test_midi_invalid_selection_empty_file_and_out_of_range_notes_are_rejected(self):
        with self.assertRaises(ValueError):
            self.parse_midi(midi_bytes(TEMPO_120_BPM + END))
        with self.assertRaises(ValueError):
            self.parse_midi(midi_bytes(C4_HALF_SECOND), midi_track=9)
        with self.assertRaises(ValueError):
            self.parse_midi(midi_bytes(C4_HALF_SECOND), duration=0.25)
        with self.assertRaises(ValueError):
            self.parse_midi(midi_bytes(C4_HALF_SECOND), offset=-0.25)
        invalid_division = b'MThd' + struct.pack('>IHHH', 6, 0, 1, 0) + b'MTrk\x00\x00\x00\x04' + END
        with self.assertRaisesRegex(ValueError, 'timing header'):
            self.parse_midi(invalid_division)

    def test_ultrastar_v1_converts_beats_gap_and_pitch_to_timed_notes(self):
        chart = ('#VERSION:1.0.0\n#BPM:100\n#GAP:500\n'
                 'P1\n: 0 4 0 C4\n* 4 2 2 D4\nR 6 2 99 spoken\n'
                 ': 8 1 -2 A-sharp3\n- 9\nE\n')

        result = self.parse_text('.txt', chart, duration=3.0)

        self.assertEqual(result['kind'], 'melody')
        self.assertEqual(result['source_format'], 'ultrastar-v1')
        self.assertEqual(result['voice'], 1)
        self.assertEqual([note['midi'] for note in result['note_events']], [60, 62, 58])
        for note, start, end in zip(result['note_events'],
                                    (0.5, 1.1, 1.7), (1.1, 1.4, 1.85)):
            self.assertAlmostEqual(note['start'], start)
            self.assertAlmostEqual(note['end'], end)

    def test_ultrastar_requires_explicit_voice_for_duet_and_ignores_unpitched_notes(self):
        chart = ('#VERSION:1.1.0\n#BPM:120\n#GAP:0\n'
                 'P1\n: 0 2 0 lead\nF 2 2 4 freestyle\n'
                 'P2\n: 0 2 7 backing\n')

        with self.assertRaisesRegex(ValueError, 'Select an UltraStar voice'):
            self.parse_text('.txt', chart)

        result = self.parse_text('.txt', chart, ultrastar_voice=2)
        self.assertEqual(result['voice'], 2)
        self.assertEqual([(note['midi'], note['start'], note['end'])
                          for note in result['note_events']], [(67, 0.0, 0.25)])

    def test_ultrastar_rejects_ambiguous_or_invalid_chart_timing(self):
        invalid = (
            '#VERSION:2.0.0\n#BPM:120\n: 0 1 0 note\n',
            '#VERSION:1.0.0\n#BPM:120\n#RELATIVE:yes\n: 0 1 0 note\n',
            '#BPM:0\n: 0 1 0 note\n',
            '#BPM:120\n#GAP:-10\n: 0 1 0 note\n',
            '#BPM:120\n: 0 0 0 note\n',
            '#BPM:120\n: 0 1 0 note\n: 0 1 2 overlap\n',
        )
        for chart in invalid:
            with self.subTest(chart=chart), self.assertRaises(ValueError):
                self.parse_text('.txt', chart, duration=5.0)
        with self.assertRaisesRegex(ValueError, 'outside the recording'):
            self.parse_text('.txt', '#BPM:120\nF 1000 1 0 freestyle\n', duration=5.0)

    def test_ultrastar_accepts_legacy_bom_decimal_comma_and_explicit_offset(self):
        chart = ('\ufeff#BPM:100,5\n#GAP:250\n: 1 1 0 syllable\n')

        result = self.parse_text('.txt', chart, duration=2.0, offset=0.1)

        self.assertEqual(result['source_version'], 'unversioned')
        expected_start = 0.25 + 0.1 + 60 / 402
        self.assertAlmostEqual(result['note_events'][0]['start'], expected_start)
        self.assertAlmostEqual(result['note_events'][0]['end'], expected_start + 60 / 402)

    def test_ultrastar_enforces_line_size_and_rejects_duplicate_timing_headers(self):
        with self.assertRaisesRegex(ValueError, '64 KiB'):
            self.parse_text('.txt', '#BPM:120\n' + 'x' * 65_537)
        with self.assertRaisesRegex(ValueError, 'Duplicate UltraStar BPM'):
            self.parse_text('.txt', '#BPM:120\n#BPM:130\n: 0 1 0 note\n')


if __name__ == '__main__':
    unittest.main()
