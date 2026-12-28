"""Bounded acoustic alignment of authorized source lines between observations."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from itertools import groupby
import math
from pathlib import Path
import unicodedata


@dataclass(frozen=True)
class AcousticSpan:
    text: str
    start: float
    end: float


def _spans(line):
    pieces = []
    for token in line['tokens']:
        text = unicodedata.normalize('NFKC', token['surface']).lower()
        text = ''.join(c for c in text if unicodedata.category(c)[0] in 'LN')
        if text:
            pieces.append((token['language'], text))
    for language, group in groupby(pieces, key=lambda piece: piece[0]):
        separator = '' if language == 'ja' else ' '
        yield language, separator.join(text for _, text in group)


def recover_lines(lines, duration, acoustic_evidence):
    """Recover a unique missing line in a short gap with all language spans evidenced."""
    from .evaluation import tokens

    counts = Counter(tuple(tokens(line['surface'], 'ja')) for line in lines)
    requests = defaultdict(list)
    pending = []
    for index, line in enumerate(lines):
        if line['status'] != 'unmatched' or counts[tuple(tokens(line['surface'], 'ja'))] != 1:
            continue
        previous = lines[index - 1] if index else None
        following = lines[index + 1] if index + 1 < len(lines) else None
        start = previous['end'] if previous else 0
        end = following['start'] if following else duration
        if start is None or end is None or not .4 <= end - start <= 12:
            continue
        spans = []
        for language, text in _spans(line):
            spans.append((language, len(requests[language])))
            requests[language].append(AcousticSpan(text, start, end))
        if spans:
            pending.append((line, start, end, spans))

    observations = {language: acoustic_evidence(language, spans) for language, spans in requests.items()}
    for line, lower, upper, keys in pending:
        parts = [observations[language][index] for language, index in keys]
        if not all(p is not None and lower <= p[0] < p[1] <= upper and .55 <= p[2] <= 1 for p in parts):
            continue
        if any(not 0 <= right[0] - left[1] <= .8 for left, right in zip(parts, parts[1:])):
            continue
        line.update(start=parts[0][0], end=parts[-1][1], status='aligned', method='acoustic-ctc-v1',
                    confidence=min(part[2] for part in parts), reason=None,
                    evidence_ids=[f'acoustic-ctc:{line["id"]}'])
    return lines


def evidence_for_job(job, language, requests, audio):
    from faster_whisper.vad import get_speech_timestamps
    import nltk
    import torch
    import whisperx

    root = Path(job['model_root'])
    name = job['config']['models'].get('alignment', {}).get(language)
    if not name or not (root / name).is_dir():
        return [None] * len(requests)
    nltk.data.path.insert(0, str(root / 'nltk_data'))
    nltk.data.find('tokenizers/punkt_tab/english/')
    torch.set_num_threads(job['config']['threads'])
    model, metadata = whisperx.load_align_model(language_code=language, device='cpu', model_name=str(root / name))
    results = []
    for request in requests:
        text = request.text
        expected = text.replace(' ', '')
        if len(expected) < 2 or any(char not in metadata['dictionary'] for char in expected):
            results.append(None)
            continue
        first, last = round(request.start * 16000), round(request.end * 16000)
        clip = audio[first:last]
        voice = get_speech_timestamps(clip, min_speech_duration_ms=120)
        if not voice:
            results.append(None)
            continue
        alignment = whisperx.align([{'start': 0, 'end': len(clip) / 16000, 'text': text}],
                                   model, metadata, clip.copy(), 'cpu', return_char_alignments=True)
        chars = [char for segment in alignment['segments'] for char in segment.get('chars', [])
                 if char.get('char') != ' ']
        if (''.join(char['char'] for char in chars) != expected
                or any(not all(math.isfinite(char.get(key, math.nan)) for key in ('start', 'end', 'score'))
                       or char['end'] <= char['start'] or char['score'] < .12 for char in chars)):
            results.append(None)
            continue
        start, end = chars[0]['start'], chars[-1]['end']
        overlap = sum(max(0, min(end, region['end'] / 16000) - max(start, region['start'] / 16000))
                      for region in voice)
        if end <= start or overlap < (end - start) * .5:
            results.append(None)
            continue
        results.append((round(start + first / 16000, 6), round(end + first / 16000, 6),
                        sum(char['score'] for char in chars) / len(chars)))
    return results
