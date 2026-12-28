"""Recover observations only in untranscribed portions of a vocal stem."""
import math


SAMPLE_RATE = 16000
MIN_GAP_SECONDS = .4


def missing_windows(voice, segments):
    windows = []
    coverage = sorted((segment['start'], segment['end']) for segment in segments)
    for region in voice:
        start, end = region['start'] / SAMPLE_RATE, region['end'] / SAMPLE_RATE
        cursor = start
        for left, right in coverage:
            if right <= cursor:
                continue
            if left >= end:
                break
            if left - cursor >= MIN_GAP_SECONDS:
                windows.append((cursor, left))
            cursor = max(cursor, right)
        if end - cursor >= MIN_GAP_SECONDS:
            windows.append((cursor, end))
    return windows


def weak_observation(segment):
    score = segment.get('avg_logprob')
    return isinstance(score, (float, int)) and math.isfinite(score) and score < -1


def add_observations(existing, candidates, windows, pass_id, *, replace_weak=False):
    result = list(existing)
    for segment in candidates:
        start, end = segment['start'], segment['end']
        score = segment['avg_logprob']
        if (not isinstance(score, (float, int)) or not math.isfinite(score) or score < -1
                or not segment['text'].strip()
                or not any(left <= start < end <= right for left, right in windows)):
            continue
        overlapping = [old for old in result if start < old['end'] and end > old['start']]
        if any(not replace_weak or not weak_observation(old)
               or min(end, old['end']) - max(start, old['start']) < .8 * (old['end'] - old['start'])
               for old in overlapping):
            continue
        for old in overlapping:
            result.remove(old)
        result.append({**segment, 'observation_pass': pass_id})
    return sorted(result, key=lambda segment: segment['start'])


def decode_windows(decode, audio, windows, language, threshold):
    for start, end in windows:
        first, last = round(start * SAMPLE_RATE), round(end * SAMPLE_RATE)
        segments, _ = decode(audio[first:last], language, threshold)
        for segment in segments:
            for unit in [segment, *segment.get('words', [])]:
                unit['start'] = round(unit['start'] + first / SAMPLE_RATE, 6)
                unit['end'] = round(unit['end'] + first / SAMPLE_RATE, 6)
            yield segment
