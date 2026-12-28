"""Parse user-confirmed timed lyric and melody references.

The parser deliberately preserves authored lyric surfaces.  It never creates
text from audio and it does not infer a MIDI lead track when more than one
track contains notes.
"""

from __future__ import annotations

import math
from pathlib import Path
import re
import struct
import xml.etree.ElementTree as ET


MAX_REFERENCE_BYTES = 8 * 1024 * 1024
MAX_REFERENCE_ITEMS = 100_000


_TIME_RE = re.compile(r"(?P<minutes>\d+):(?P<seconds>\d{2}(?:\.\d+)?)$")
_LRC_TAG_RE = re.compile(r"\[(\d{1,3}):(\d{2}(?:\.\d+)?)\]")
_LRC_INLINE_RE = re.compile(r"<(\d{1,3}):(\d{2}(?:\.\d+)?)>")
_ASS_KARAOKE_RE = re.compile(r"\{\\(?:k|K|kf|ko)(\d+)\}")
_ASS_OVERRIDE_RE = re.compile(r"\{\\[^}]*\}")
_SRT_TIME_RE = re.compile(
    r"(?P<hours>\d+):(?P<minutes>\d{2}):(?P<seconds>\d{2})[,.](?P<millis>\d{3})"
)
_ULTRASTAR_VERSION_RE = re.compile(r"1\.\d+\.\d+")
_ULTRASTAR_DECIMAL_RE = re.compile(r"\d+(?:[.,]\d+)?")
_ULTRASTAR_NOTE_RE = re.compile(r"^([^\s#])\s+(\d+)\s+(\d+)\s+(-?\d+)\s+(.+)$")


def _finite(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _validate_options(duration, offset):
    if not _finite(duration) or duration <= 0:
        raise ValueError('Reference duration must be positive and finite')
    if not _finite(offset) or offset < 0:
        raise ValueError('Reference offset must be finite and non-negative')


def _read_bytes(path):
    try:
        path = Path(path)
        if path.stat().st_size > MAX_REFERENCE_BYTES:
            raise ValueError('Reference file exceeds the 8 MiB limit')
        return path.read_bytes()
    except OSError as error:
        raise ValueError('Reference file is not readable') from error


def _decode(path):
    try:
        return _read_bytes(path).decode('utf-8')
    except UnicodeDecodeError as error:
        raise ValueError('Reference text must be readable UTF-8') from error


def _lrc_time(minutes, seconds):
    return int(minutes) * 60.0 + float(seconds)


def _parse_clock(value):
    value = value.strip()
    match = _TIME_RE.fullmatch(value)
    if match:
        return int(match.group('minutes')) * 60.0 + float(match.group('seconds'))
    match = _SRT_TIME_RE.fullmatch(value)
    if match:
        return (int(match.group('hours')) * 3600.0 + int(match.group('minutes')) * 60.0
                + int(match.group('seconds')) + int(match.group('millis')) / 1000.0)
    if re.fullmatch(r"\d+(?:\.\d+)?s", value, re.IGNORECASE):
        return float(value[:-1])
    if re.fullmatch(r"\d+(?:\.\d+)?ms", value, re.IGNORECASE):
        return float(value[:-2]) / 1000.0
    if re.fullmatch(r"\d+(?:\.\d+)?", value):
        return float(value)
    raise ValueError(f'Unsupported reference time: {value}')


def _time(value, offset):
    parsed = _parse_clock(value) + offset
    if not _finite(parsed) or parsed < 0:
        raise ValueError('Reference time is invalid')
    return parsed


def _validate_interval(start, end, duration):
    if not (_finite(start) and _finite(end) and 0 <= start < end <= duration):
        raise ValueError('Reference interval is outside the recording')


def _line(surface, start, end, *, tokens=None, end_inferred=False):
    if not isinstance(surface, str) or not surface:
        raise ValueError('Reference lyric line is empty')
    return {'surface': surface, 'start': start, 'end': end,
            'end_inferred': end_inferred,
            'tokens': tokens if tokens is not None else [
                {'surface': surface, 'start': start, 'end': end}
            ]}


def _validate_lines(lines, duration):
    if not lines:
        raise ValueError('Reference contains no timed lyric lines')
    if len(lines) > MAX_REFERENCE_ITEMS or sum(len(line.get('tokens', ())) for line in lines) > MAX_REFERENCE_ITEMS:
        raise ValueError('Reference contains too many lyric cues')
    previous = -1.0
    for line in lines:
        _validate_interval(line['start'], line['end'], duration)
        if line['start'] <= previous:
            raise ValueError('Lyric cue times must be strictly increasing')
        previous = line['start']
        for token in line['tokens']:
            if not token.get('surface'):
                raise ValueError('Reference token is empty')
            if token.get('start') is None or token.get('end') is None:
                continue
            _validate_interval(token['start'], token['end'], duration)
            if token['start'] < line['start'] or token['end'] > line['end']:
                raise ValueError('Reference token exceeds its lyric line')
    return {'kind': 'timed-lyrics', 'lines': lines}


def _parse_lrc(text, duration, offset):
    cues = []
    for raw in text.splitlines():
        tags = list(_LRC_TAG_RE.finditer(raw))
        if not tags:
            continue
        payload = raw[tags[-1].end():]
        # A line can carry more than one outer timestamp. Keep the authored
        # surface once for each cue, as LRC specifies.
        for tag in tags:
            start = _time(f'{tag.group(1)}:{tag.group(2)}', offset)
            if payload.strip():
                cues.append((start, payload))
    if not cues:
        raise ValueError('LRC contains no lyric cues')
    for previous, current in zip(cues, cues[1:]):
        if current[0] <= previous[0]:
            raise ValueError('LRC cue times must increase in source order')
    cues.sort(key=lambda cue: cue[0])
    lines = []
    for index, (start, surface) in enumerate(cues):
        next_start = cues[index + 1][0] if index + 1 < len(cues) else duration
        if start >= duration or next_start <= start:
            raise ValueError('LRC cue times must increase inside the recording')
        inline = list(_LRC_INLINE_RE.finditer(surface))
        tokens = []
        if inline:
            prefix = surface[:inline[0].start()]
            if prefix:
                tokens.append({'surface': prefix, 'start': start, 'end': _time(
                    f'{inline[0].group(1)}:{inline[0].group(2)}', offset)})
            for token_index, marker in enumerate(inline):
                token_start = _time(f'{marker.group(1)}:{marker.group(2)}', offset)
                token_end = (_time(f'{inline[token_index + 1].group(1)}:{inline[token_index + 1].group(2)}', offset)
                             if token_index + 1 < len(inline) else next_start)
                token_surface_end = inline[token_index + 1].start() if token_index + 1 < len(inline) else len(surface)
                token_surface = surface[marker.end():token_surface_end]
                if token_surface:
                    tokens.append({'surface': token_surface, 'start': token_start, 'end': token_end})
            line_surface = ''.join(token['surface'] for token in tokens)
        else:
            line_surface = surface
            tokens = [{'surface': surface, 'start': start, 'end': next_start}]
        if not line_surface.strip():
            continue
        line_end = max([token['end'] for token in tokens], default=next_start)
        line_end = min(line_end, next_start)
        lines.append(_line(line_surface, start, line_end, tokens=tokens, end_inferred=True))
    return _validate_lines(lines, duration)


def _parse_srt_time(value, offset):
    match = _SRT_TIME_RE.fullmatch(value.strip())
    if not match:
        raise ValueError('Invalid SRT timestamp')
    return _time(value, offset)


def _parse_srt(text, duration, offset, *, parse_time=_parse_srt_time, webvtt=False):
    blocks = re.split(r'\n\s*\n', text.replace('\r\n', '\n').replace('\r', '\n'))
    lines = []
    for block in blocks:
        rows = block.split('\n')
        while rows and rows[-1] == '':
            rows.pop()
        if not rows or not any(row.strip() for row in rows):
            continue
        if webvtt and re.match(r'^(?:NOTE|STYLE|REGION)(?:\s|$)', rows[0]):
            continue
        timing_index = next((i for i, row in enumerate(rows) if '-->' in row), None)
        if timing_index is None:
            continue
        timing_parts = rows[timing_index].split('-->', 1)
        if len(timing_parts) != 2 or not all(part.strip() for part in timing_parts):
            raise ValueError('Invalid SRT timing line')
        try:
            left, right = [part.strip().split()[0] for part in timing_parts]
        except IndexError as error:
            raise ValueError('Invalid SRT timing line') from error
        start, end = parse_time(left, offset), parse_time(right, offset)
        surface = '\n'.join(rows[timing_index + 1:])
        if webvtt:
            from html import unescape
            surface = unescape(re.sub(r'<[^>\n]+>', '', surface))
        if not surface:
            raise ValueError('SRT cue has no lyric text')
        _validate_interval(start, end, duration)
        lines.append(_line(surface, start, end, end_inferred=False))
    return _validate_lines(lines, duration)


def parse_caption_text(text, extension, duration):
    """Decode source timestamps on the recording clock, without fetching resources."""
    _validate_options(duration, 0)
    if extension in {'.lrc', '.elrc'}:
        return _parse_lrc(text, duration, 0)
    if extension == '.srt':
        return _parse_srt(text, duration, 0)
    if extension == '.ttml':
        return _parse_ttml(text, duration, 0)
    if extension == '.vtt':
        header, _, cues = re.sub(r'\r\n?', '\n', text).partition('\n\n')
        if not re.match(r'^WEBVTT(?:[ \t\n]|$)', header) or 'X-TIMESTAMP-MAP' in header:
            raise ValueError('WebVTT precisa usar o relógio da gravação, sem mapa de mídia.')

        def clock(value, offset):
            if re.fullmatch(r'\d{2}:\d{2}\.\d{3}', value):
                value = '00:' + value
            return _parse_srt_time(value, offset)

        return _parse_srt(cues, duration, 0, parse_time=clock, webvtt=True)
    raise ValueError('Formato de legenda não suportado.')


def _ass_clock(value, offset):
    match = re.fullmatch(r'(\d+):(\d{2}):(\d{2}(?:\.\d+)?)', value.strip())
    if not match:
        raise ValueError('Invalid ASS timestamp')
    return _time(f'{int(match.group(1)) * 60 + int(match.group(2))}:{match.group(3)}', offset)


def _parse_ass(text, duration, offset):
    lines = []
    for raw in text.replace('\r\n', '\n').replace('\r', '\n').splitlines():
        if not raw.lower().startswith('dialogue:'):
            continue
        fields = raw.split(',', 9)
        if len(fields) != 10:
            raise ValueError('ASS dialogue does not match its ten-field format')
        start, end = _ass_clock(fields[1], offset), _ass_clock(fields[2], offset)
        source = fields[9].replace('\\N', '\n').replace('\\n', '\n')
        markers = list(_ASS_KARAOKE_RE.finditer(source))
        tokens = []
        if markers:
            prefix = _ASS_OVERRIDE_RE.sub('', source[:markers[0].start()])
            if prefix:
                tokens.append({'surface': prefix, 'start': None, 'end': None})
            for index, marker in enumerate(markers):
                token_start = start + sum(int(m.group(1)) for m in markers[:index]) / 100.0
                token_end = token_start + int(marker.group(1)) / 100.0
                surface_end = markers[index + 1].start() if index + 1 < len(markers) else len(source)
                token_surface = _ASS_OVERRIDE_RE.sub('', source[marker.end():surface_end])
                if token_surface:
                    tokens.append({'surface': token_surface, 'start': token_start, 'end': token_end})
            surface = ''.join(token['surface'] for token in tokens)
        else:
            surface = _ASS_OVERRIDE_RE.sub('', source)
            tokens = [{'surface': surface, 'start': start, 'end': end}]
        if not surface.strip():
            continue
        _validate_interval(start, end, duration)
        lines.append(_line(surface, start, end, tokens=tokens, end_inferred=False))
    return _validate_lines(lines, duration)


def _xml_local(tag):
    return tag.rsplit('}', 1)[-1]


def _ttml_attr(element, name):
    if name in element.attrib:
        return element.attrib[name]
    return next((value for key, value in element.attrib.items() if _xml_local(key) == name), None)


def _parse_ttml(text, duration, offset):
    if re.search(r'<!DOCTYPE|<!ENTITY', text, re.IGNORECASE):
        raise ValueError('TTML DTD and entities are not accepted')
    try:
        root = ET.fromstring(text)
    except ET.ParseError as error:
        raise ValueError('Invalid TTML document') from error
    paragraphs = [element for element in root.iter() if _xml_local(element.tag) == 'p']
    if not paragraphs:
        raise ValueError('TTML contains no lyric paragraphs')
    raw_lines = []
    for paragraph in paragraphs:
        begin_value = _ttml_attr(paragraph, 'begin')
        end_value = _ttml_attr(paragraph, 'end')
        dur_value = _ttml_attr(paragraph, 'dur')
        start = _time(begin_value, offset) if begin_value is not None else None
        end = _time(end_value, offset) if end_value is not None else None
        if end is None and dur_value is not None and start is not None:
            end = start + _parse_clock(dur_value)
        pieces = []
        tokens = []
        if paragraph.text:
            pieces.append(paragraph.text)
            tokens.append({'surface': paragraph.text, 'start': None, 'end': None})
        for child in list(paragraph):
            child_text = ''.join(child.itertext())
            child_begin = _ttml_attr(child, 'begin')
            child_end = _ttml_attr(child, 'end')
            child_dur = _ttml_attr(child, 'dur')
            token_start = _time(child_begin, offset) if child_begin is not None else start
            token_end = _time(child_end, offset) if child_end is not None else None
            if token_end is None and child_dur is not None and token_start is not None:
                token_end = token_start + _parse_clock(child_dur)
            pieces.append(child_text)
            if child_text:
                tokens.append({'surface': child_text, 'start': token_start, 'end': token_end})
            if child.tail:
                pieces.append(child.tail)
                tokens.append({'surface': child.tail, 'start': None, 'end': None})
        surface = ''.join(pieces)
        if not surface:
            continue
        raw_lines.append({'surface': surface, 'start': start, 'end': end,
                          'tokens': tokens, 'end_inferred': end is None})
    for index, line in enumerate(raw_lines):
        if line['start'] is None:
            raise ValueError('TTML lyric paragraph requires begin')
        if line['end'] is None:
            line['end'] = (raw_lines[index + 1]['start'] if index + 1 < len(raw_lines)
                           and raw_lines[index + 1]['start'] is not None else duration)
        if not line['tokens']:
            line['tokens'] = [{'surface': line['surface'], 'start': line['start'], 'end': line['end']}]
        line_obj = _line(line['surface'], line['start'], line['end'],
                         tokens=line['tokens'], end_inferred=line['end_inferred'])
        raw_lines[index] = line_obj
    return _validate_lines(raw_lines, duration)


def _read_varlen(data, index):
    value = 0
    for _ in range(4):
        if index >= len(data):
            raise ValueError('Truncated MIDI variable-length value')
        byte = data[index]
        index += 1
        value = (value << 7) | (byte & 0x7f)
        if not byte & 0x80:
            return value, index
    raise ValueError('Invalid MIDI variable-length value')


def _parse_midi(data, duration, offset, midi_track):
    if len(data) < 14 or data[:4] != b'MThd':
        raise ValueError('Invalid MIDI header')
    header_length, format_type, track_count, division = struct.unpack('>IHHH', data[4:14])
    if header_length < 6 or division == 0 or division & 0x8000 or track_count == 0 or track_count > 256:
        raise ValueError('Unsupported MIDI timing header')
    cursor = 8 + header_length
    tracks = []
    tempo_events = [(0, 500000)]
    for track_index in range(track_count):
        if cursor + 8 > len(data) or data[cursor:cursor + 4] != b'MTrk':
            raise ValueError('Invalid MIDI track')
        length = struct.unpack('>I', data[cursor + 4:cursor + 8])[0]
        body = data[cursor + 8:cursor + 8 + length]
        if len(body) != length:
            raise ValueError('Truncated MIDI track')
        cursor += 8 + length
        tick = 0
        index = 0
        running = None
        active = {}
        notes = []
        while index < len(body):
            delta, index = _read_varlen(body, index)
            tick += delta
            if index >= len(body):
                raise ValueError('Truncated MIDI event')
            status = body[index]
            if status & 0x80:
                index += 1
                if status < 0xf0:
                    running = status
            elif running is not None:
                status = running
            else:
                raise ValueError('MIDI event has no running status')
            if status == 0xff:
                if index >= len(body):
                    raise ValueError('Truncated MIDI meta event')
                event_type = body[index]
                index += 1
                size, index = _read_varlen(body, index)
                payload = body[index:index + size]
                if len(payload) != size:
                    raise ValueError('Truncated MIDI meta payload')
                index += size
                if event_type == 0x51 and size == 3:
                    tempo_events.append((tick, int.from_bytes(payload, 'big')))
                if event_type == 0x2f:
                    break
                continue
            if status in (0xf0, 0xf7):
                size, index = _read_varlen(body, index)
                index += size
                if index > len(body):
                    raise ValueError('Truncated MIDI sysex event')
                continue
            event = status >> 4
            size = 1 if event in (0xc, 0xd) else 2
            if index + size > len(body):
                raise ValueError('Truncated MIDI channel event')
            first, second = body[index], body[index + 1] if size == 2 else None
            index += size
            if event == 0x9 and second:
                if first in active:
                    raise ValueError('Polyphonic or overlapping MIDI note track')
                active[first] = tick
            elif event == 0x8 or (event == 0x9 and not second):
                if first not in active:
                    raise ValueError('MIDI note-off has no matching note-on')
                notes.append((first, active.pop(first), tick))
        if active:
            raise ValueError('MIDI track ends with an active note')
        tracks.append(notes)
    note_tracks = [index for index, notes in enumerate(tracks) if notes]
    if midi_track is None:
        if len(note_tracks) != 1:
            raise ValueError('Select a MIDI track when multiple tracks contain notes')
        selected = note_tracks[0]
    else:
        if isinstance(midi_track, bool) or not isinstance(midi_track, int) or not 0 <= midi_track < len(tracks):
            raise ValueError('MIDI track selection is out of range')
        selected = midi_track
        if not tracks[selected]:
            raise ValueError('Selected MIDI track contains no notes')
    tempo_events.sort(key=lambda item: item[0])
    tempo_map = []
    for tick, tempo in tempo_events:
        if not 1 <= tempo <= 0xffffff:
            raise ValueError('Invalid MIDI tempo')
        if tempo_map and tempo_map[-1][0] == tick:
            tempo_map[-1] = (tick, tempo)
        else:
            tempo_map.append((tick, tempo))
    def seconds_at(target):
        seconds = 0.0
        previous_tick, tempo = tempo_map[0]
        for change_tick, change_tempo in tempo_map[1:]:
            if change_tick >= target:
                break
            seconds += (change_tick - previous_tick) * tempo / 1_000_000.0 / division
            previous_tick, tempo = change_tick, change_tempo
        seconds += (target - previous_tick) * tempo / 1_000_000.0 / division
        return seconds + offset
    note_events = []
    for midi, start_tick, end_tick in tracks[selected]:
        start, end = seconds_at(start_tick), seconds_at(end_tick)
        _validate_interval(start, end, duration)
        note_events.append({'midi': midi, 'start': start, 'end': end})
    note_events.sort(key=lambda note: note['start'])
    if any(previous['end'] > current['start']
           for previous, current in zip(note_events, note_events[1:])):
        raise ValueError('Selected MIDI track is polyphonic')
    return {'kind': 'melody', 'track': selected, 'note_events': note_events}


def _parse_ultrastar(text, duration, offset, ultrastar_voice):
    text = text.removeprefix('\ufeff')
    headers, body = {}, []
    in_body = False
    for line_number, raw in enumerate(text.replace('\r\n', '\n').replace('\r', '\n').splitlines(), 1):
        if len(raw) > 65_536:
            raise ValueError(f'UltraStar line {line_number} exceeds the 64 KiB limit')
        stripped = raw.strip()
        if not stripped:
            continue
        if stripped == 'E':
            break
        if stripped.startswith('#'):
            if in_body:
                raise ValueError(f'UltraStar header appears after the body at line {line_number}')
            match = re.fullmatch(r'\s*#([^:\s]+)\s*:(.*)', raw)
            if not match:
                raise ValueError(f'Invalid UltraStar header at line {line_number}')
            key, value = match.group(1).upper(), match.group(2).strip()
            if key == 'RELATIVE':
                raise ValueError('UltraStar #RELATIVE timing semantics are unsupported')
            if key in {'BPM', 'GAP', 'VERSION'}:
                if key in headers:
                    raise ValueError(f'Duplicate UltraStar {key} header')
                headers[key] = value
            continue
        in_body = True
        body.append((line_number, raw))
        if len(body) > MAX_REFERENCE_ITEMS:
            raise ValueError('UltraStar chart contains too many events')

    bpm_text = headers.get('BPM', '')
    if not _ULTRASTAR_DECIMAL_RE.fullmatch(bpm_text):
        raise ValueError('UltraStar chart requires a valid #BPM header')
    bpm = float(bpm_text.replace(',', '.'))
    if not math.isfinite(bpm) or bpm <= 0:
        raise ValueError('UltraStar BPM must be positive and finite')
    version = headers.get('VERSION')
    if version is not None and not _ULTRASTAR_VERSION_RE.fullmatch(version):
        raise ValueError('Only UltraStar format version 1 is supported')
    gap_text = headers.get('GAP', '0')
    if not _ULTRASTAR_DECIMAL_RE.fullmatch(gap_text):
        raise ValueError('UltraStar #GAP must be finite non-negative milliseconds')
    gap_seconds = float(gap_text.replace(',', '.')) / 1000.0
    if not math.isfinite(gap_seconds):
        raise ValueError('UltraStar #GAP must be finite non-negative milliseconds')
    if ultrastar_voice is not None and (
            isinstance(ultrastar_voice, bool) or not isinstance(ultrastar_voice, int)
            or not 1 <= ultrastar_voice <= 9):
        raise ValueError('UltraStar voice selection must be an integer from 1 to 9')

    seconds_per_beat = 60.0 / (4.0 * bpm)
    current_voice = 1
    voices_with_notes = set()
    parsed_notes = []
    for line_number, raw in body:
        stripped = raw.strip()
        voice_match = re.fullmatch(r'P([0-9])', stripped)
        if voice_match:
            current_voice = int(voice_match.group(1))
            if current_voice == 0:
                raise ValueError(f'Invalid UltraStar voice at line {line_number}')
            continue
        if stripped.startswith('-') and re.fullmatch(r'-\s*\d*', stripped):
            continue
        match = _ULTRASTAR_NOTE_RE.fullmatch(raw)
        if not match:
            raise ValueError(f'Invalid UltraStar event at line {line_number}')
        note_type, start_text, duration_text, pitch_text, _note_text = match.groups()
        if max(len(start_text), len(duration_text), len(pitch_text.lstrip('-'))) > 15:
            raise ValueError(f'UltraStar numeric field is too large at line {line_number}')
        start_beat, beat_length, pitch = int(start_text), int(duration_text), int(pitch_text)
        if beat_length <= 0:
            raise ValueError(f'UltraStar note duration must be positive at line {line_number}')
        voices_with_notes.add(current_voice)
        start = offset + gap_seconds + start_beat * seconds_per_beat
        end = offset + gap_seconds + (start_beat + beat_length) * seconds_per_beat
        _validate_interval(start, end, duration)
        if note_type not in {':', '*'}:
            continue
        midi = 60 + pitch
        if not 0 <= midi <= 127:
            raise ValueError(f'UltraStar pitch is outside MIDI range at line {line_number}')
        parsed_notes.append((current_voice, {'midi': midi, 'start': start, 'end': end}))

    if ultrastar_voice is None:
        if len(voices_with_notes) > 1:
            raise ValueError('Select an UltraStar voice when the chart contains a duet')
        selected_voice = next(iter(voices_with_notes), None)
    else:
        selected_voice = ultrastar_voice
        if selected_voice not in voices_with_notes:
            raise ValueError('Selected UltraStar voice contains no chart notes')
    note_events = [note for voice, note in parsed_notes if voice == selected_voice]
    if not note_events:
        raise ValueError('Selected UltraStar voice contains no pitched notes')
    note_events.sort(key=lambda note: note['start'])
    if any(previous['end'] > current['start']
           for previous, current in zip(note_events, note_events[1:])):
        raise ValueError('Selected UltraStar voice contains overlapping notes')
    return {'kind': 'melody', 'source_format': 'ultrastar-v1',
            'source_version': version or 'unversioned', 'voice': selected_voice,
            'bpm_header': bpm, 'gap_seconds': gap_seconds,
            'note_events': note_events}


def parse_reference(path, duration, *, offset=0.0, midi_track=None, ultrastar_voice=None):
    """Parse an explicitly supplied timed reference file.

    ``offset`` is applied after parsing and must be non-negative.  All parsed
    intervals are required to fit inside ``duration``.
    """
    _validate_options(duration, offset)
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix in {'.lrc', '.elrc'}:
        return _parse_lrc(_decode(path), duration, offset)
    if suffix == '.srt':
        return _parse_srt(_decode(path), duration, offset)
    if suffix in {'.ass', '.ssa'}:
        return _parse_ass(_decode(path), duration, offset)
    if suffix == '.ttml':
        return _parse_ttml(_decode(path), duration, offset)
    if suffix in {'.mid', '.midi'}:
        data = _read_bytes(path)
        return _parse_midi(data, duration, offset, midi_track)
    if suffix == '.txt':
        return _parse_ultrastar(_decode(path), duration, offset, ultrastar_voice)
    raise ValueError(f'Unsupported reference format: {suffix or "none"}')
