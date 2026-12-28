"""Immutable lyric surfaces and conservative, observed line anchors."""
from collections import Counter
from copy import deepcopy
from difflib import SequenceMatcher
import hashlib
import math
import re
import unicodedata


def normalized(text):
    return ''.join(c for c in unicodedata.normalize('NFKC', text).casefold()
                   if unicodedata.category(c)[0] in 'LN')


def interval(start, end, duration):
    return all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
               for v in (start, end, duration)) and 0 <= start < end <= duration


def _is_japanese_character(character):
    codepoint = ord(character)
    return (0x3040 <= codepoint <= 0x30ff or
            0x31f0 <= codepoint <= 0x31ff or
            0x3400 <= codepoint <= 0x4dbf or
            0x4e00 <= codepoint <= 0x9fff or
            0xff66 <= codepoint <= 0xff9f or
            0x20000 <= codepoint <= 0x2fa1f)


def _is_word_character(character):
    return character.isalpha() or character.isdigit() or unicodedata.category(character).startswith('M')


def _token_spans(text):
    """Split a line without normalizing or dropping any source code point."""
    spans = []
    cursor = 0
    while cursor < len(text):
        character = text[cursor]
        if character.isspace():
            end = cursor + 1
            while end < len(text) and text[end].isspace():
                end += 1
            spans.append(text[cursor:end])
            cursor = end
            continue
        if _is_word_character(character):
            japanese = _is_japanese_character(character)
            end = cursor + 1
            while end < len(text):
                candidate = text[end]
                if unicodedata.category(candidate).startswith('M'):
                    end += 1
                    continue
                if not _is_word_character(candidate) or _is_japanese_character(candidate) != japanese:
                    break
                end += 1
            # Keep an apostrophe inside a Latin word, including a following
            # combining mark, while leaving punctuation at the boundary intact.
            if not japanese:
                while end < len(text) and text[end] in "'\u2019" and end + 1 < len(text):
                    if _is_word_character(text[end + 1]) and not _is_japanese_character(text[end + 1]):
                        end += 1
                        while end < len(text) and unicodedata.category(text[end]).startswith('M'):
                            end += 1
                        while end < len(text) and _is_word_character(text[end]) and not _is_japanese_character(text[end]):
                            end += 1
                    else:
                        break
            spans.append(text[cursor:end])
            cursor = end
            continue
        spans.append(character)
        cursor += 1
    return spans


def _token_language(surface, fallback):
    if any(_is_japanese_character(character) for character in surface):
        return 'ja'
    if any(character.isalpha() for character in surface):
        return 'en' if fallback == 'ja' else fallback
    return fallback


def source_lines(text, language, parser=None):
    result = []
    for ordinal, surface in enumerate(text.splitlines()):
        if not surface.strip():
            continue
        ident = hashlib.sha256(f'{ordinal}\0{surface}'.encode()).hexdigest()[:20]
        tokens = []
        # The dictionary operates before timing and never across source lines.
        pieces = parser.tokenize(surface) if parser is not None and language == 'ja' else [surface]
        for piece in pieces:
            raw = piece.surface() if hasattr(piece, 'surface') else piece
            for span in _token_spans(raw):
                japanese = any(_is_japanese_character(character) for character in span)
                punctuation = not _is_word_character(span[0])
                reading = (piece.reading_form()
                           if japanese and raw == span and hasattr(piece, 'reading_form')
                           and not piece.is_oov() else None)
                tokens.append({'surface': span, 'reading': reading, 'start': None, 'end': None,
                               'timing_status': 'not-timed' if punctuation else 'unmatched',
                               'unknown': japanese and reading is None,
                               'reading_status': ('dictionary' if reading else 'unknown') if japanese
                               else 'not-applicable',
                               'reading_source': 'dictionary' if reading else None,
                               'punctuation': punctuation,
                               'language': _token_language(span, language)})
        if ''.join(t['surface'] for t in tokens) != surface:
            # Unsupported Unicode is preserved, not silently dropped by tokenization.
            tokens = [{'surface': surface, 'reading': None, 'start': None, 'end': None,
                       'timing_status': 'unmatched', 'unknown': True,
                       'reading_status': 'unknown', 'reading_source': None,
                       'punctuation': False, 'language': language}]
        result.append({'id': ident, 'ordinal': ordinal, 'surface': surface, 'tokens': tokens,
                       'start': None, 'end': None, 'status': 'unmatched',
                       'method': None, 'confidence': None, 'reason': 'no-observed-match'})
    return result


def _candidates(line, passes, duration):
    key = normalized(line['surface'])
    if not key:
        return []
    threshold = .55 if re.search(r'[\u3040-\u30ff\u3400-\u9fff]', key) else .65
    try:
        from lyric_align import Segment, align
        aligner_name = 'lyric-align-0.3.0'
    except ModuleNotFoundError:
        Segment = None
        align = None
        aligner_name = 'sequence-matcher-fallback'
    matches = []
    for pass_id, current in enumerate(passes):
        metadata = current if isinstance(current, dict) else {}
        segments = current.get('segments', []) if isinstance(current, dict) else current
        usable = sorted((s for s in segments if interval(s.get('start'), s.get('end'), duration)), key=lambda s: s['start'])
        for i, first in enumerate(usable):
            for count in range(1, 4):
                group = usable[i:i + count]
                if len(group) != count or group[-1]['end'] - first['start'] > 12:
                    break
                if any(b['start'] - a['end'] > 1.5 or b['start'] < a['end'] - .05 for a, b in zip(group, group[1:])):
                    break
                observed_text = normalized(''.join(s['text'] for s in group))
                if not observed_text:
                    continue
                if aligner_name == 'lyric-align-0.3.0':
                    segment = Segment(first['start'], group[-1]['end'], observed_text)
                    candidate = align([segment], [key], pairing=1, threshold=threshold, karaoke=False)[0]
                    matched, score = candidate.matched, candidate.score
                else:
                    score = SequenceMatcher(None, observed_text, key, autojunk=False).ratio()
                    matched = score > threshold
                if matched:
                    matches.append({'start': first['start'], 'end': group[-1]['end'],
                                    'confidence': score, 'pass': pass_id,
                                    'evidence_id': metadata.get('id') or metadata.get('model') or pass_id,
                                    'aligner': aligner_name})
    # Competing crops of the same acoustic observation are not independent evidence.
    distinct = []
    for match in sorted(matches, key=lambda m: -m['confidence']):
        if not any(min(m['end'], match['end']) > max(m['start'], match['start']) for m in distinct):
            distinct.append(match)
    return sorted(distinct, key=lambda m: m['start'])


def _select_monotonic_unique(keys, counts, candidates):
    """Choose the largest-confidence ordered subset of unique-line anchors."""
    # A local best candidate can consume the interval needed by a later, exact
    # match. Dynamic programming keeps the source order without fabricating a
    # timestamp for the skipped line.
    paths = [(0, 0.0, [])]
    for index, key in enumerate(keys):
        if counts[key] != 1:
            continue
        options = [(score, total, path) for score, total, path in paths]
        for candidate in candidates[key]:
            best = None
            for count, total, path in paths:
                if path and path[-1][1]['end'] > candidate['start']:
                    continue
                value = (count + 1, total + float(candidate['confidence']), path + [(index, candidate)])
                if best is None or value[:2] > best[:2]:
                    best = value
            if best is not None:
                options.append(best)
        # Deduplicate equivalent paths and prefer more anchors, then score.
        paths = sorted(options, key=lambda value: (value[0], value[1]), reverse=True)[:32]
    selected = {}
    if paths:
        selected.update(dict(paths[0][2]))
    return selected


def anchor_lines(lines, passes, duration):
    result = deepcopy(lines)
    keys = [normalized(line['surface']) for line in lines]
    counts = Counter(keys)
    candidates = {key: _candidates(line, passes, duration) for key, line in zip(keys, lines)}
    anchors = _select_monotonic_unique(keys, counts, candidates)
    selected = dict(anchors)
    for i, key in enumerate(keys):
        if counts[key] == 1:
            continue
        previous = max((j for j in anchors if j < i), default=-1)
        following = min((j for j in anchors if j > i), default=len(lines))
        if previous == -1 and following == len(lines):
            continue
        lower = anchors[previous]['end'] if previous >= 0 else 0
        upper = anchors[following]['start'] if following < len(lines) else duration
        occurrences = [j for j in range(previous + 1, following) if keys[j] == key]
        observed = [c for c in candidates[key] if lower <= c['start'] < c['end'] <= upper]
        if len(observed) == len(occurrences):
            selected[i] = observed[occurrences.index(i)]
    previous_end = 0
    for i, line in enumerate(result):
        chosen = selected.get(i)
        if chosen and chosen['start'] >= previous_end:
            line.update(start=chosen['start'], end=chosen['end'], status='aligned',
                        method=f"{chosen.get('aligner', 'lyric-align-0.3.0')}/observed-lines-v2",
                        confidence=chosen['confidence'], reason=None,
                        evidence_ids=([chosen['evidence_id']] if chosen.get('evidence_id') else []))
            previous_end = chosen['end']
    return result


def timeline_metrics(lines):
    """Return structural diagnostics without presenting them as accuracy."""
    scores = [line['confidence'] for line in lines
              if line.get('status') == 'aligned' and isinstance(line.get('confidence'), (int, float))]
    aligned = [line for line in lines if line.get('status') == 'aligned']
    evidence = {evidence_id for line in aligned for evidence_id in line.get('evidence_ids', [])}
    return {
        'source_line_count': len(lines),
        'aligned_line_count': len(aligned),
        'line_coverage': len(aligned) / len(lines) if lines else 0,
        'independent_anchor_count': len(aligned),
        'observation_pass_count': len(evidence),
        'alignment_mean_score': sum(scores) / len(scores) if scores else None,
        'alignment_score_median': sorted(scores)[len(scores) // 2] if scores else None,
        'timing_measurement': 'unverified',
    }
