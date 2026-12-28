"""Ground truth is consumed only by comparison/freeze, never by preparation."""
import bisect
import math
import statistics
import unicodedata
from collections import Counter

from . import SCHEMA


NOTE_REFERENCE_SAMPLE_SECONDS = 0.01
NOTE_CLASS_TOLERANCE_CENTS = 50.0


def tokens(text, language='en'):
    text = unicodedata.normalize('NFKC', text).casefold()
    cleaned = ''.join(c if c.isspace() or unicodedata.category(c)[0] in 'LN' else '' for c in text)
    return list(''.join(cleaned.split())) if language == 'ja' else cleaned.split()


def edit_distance(a, b):
    row = list(range(len(b) + 1))
    for i, left in enumerate(a, 1):
        new = [i]
        for j, right in enumerate(b, 1):
            new.append(min(new[-1] + 1, row[j] + 1, row[j - 1] + (left != right)))
        row = new
    return row[-1]


def error_rate(reference, predicted, language):
    a, b = tokens(reference, language), tokens(predicted, language)
    return edit_distance(a, b) / len(a) if a else None


def finite(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def validate_prediction(data, duration):
    if not finite(duration) or duration <= 0:
        raise ValueError('Invalid recording duration')
    previous = -1
    for word in data.get('words', []):
        start, end = word.get('start'), word.get('end')
        if not finite(start) or not finite(end) or not 0 <= start < end <= duration + .02 or start < previous:
            raise ValueError('Invalid or unordered word times')
        if not isinstance(word.get('text'), str) or not word['text'].strip():
            raise ValueError('Empty word')
        previous = start
    previous = -1
    for frame in data.get('melody', []):
        t, f0, confidence = frame.get('t'), frame.get('f0'), frame.get('confidence')
        if not finite(t) or not 0 <= t <= duration or t <= previous:
            raise ValueError('Invalid or unordered melody times')
        if f0 is not None and (not finite(f0) or not 20 <= f0 <= 5000):
            raise ValueError('Invalid fundamental frequency')
        if 'contract' in frame:
            from .pitch import CONTRACT, frame_eligible
            native = frame.get('native_confidence')
            if (frame['contract'] != CONTRACT or not isinstance(frame.get('eligible'), bool)
                or not isinstance(frame.get('voiced'), bool) or not frame.get('policy_version')
                or frame.get('detector') not in {'pyin', 'torchcrepe'}
                or (native is not None and (not finite(native) or not 0 <= native <= 1))
                or (frame['eligible'] and not frame_eligible(frame))):
                raise ValueError('Invalid versioned melody eligibility')
        elif not finite(confidence) or not 0 <= confidence <= 1:
            raise ValueError('Invalid melody confidence')
        previous = t


def validate_reference(data):
    if data.get('schema') != SCHEMA or data.get('kind') != 'reference':
        raise ValueError('Unsupported reference contract')
    if not data.get('reviewed') or not data.get('reviewer') or not data.get('version'):
        raise ValueError('Reference requires a reviewer and revision')
    validate_prediction(data, data['duration'])
    for span in [*data.get('excerpts', []), *data.get('uncertainties', [])]:
        if not finite(span.get('start')) or not finite(span.get('end')) or not 0 <= span['start'] < span['end'] <= data['duration']:
            raise ValueError('Invalid reference excerpt or uncertainty region')
    if not data.get('excerpts'):
        raise ValueError('Reference must state its annotated scope')
    if 'note_events' in data:
        note_reference = data.get('note_reference')
        track_id = data.get('track_id')
        if not isinstance(track_id, str) or not track_id.startswith('sha256:') or len(track_id) != 71:
            raise ValueError('Note chart reference must identify the recording by SHA-256 track_id')
        recording_sha256 = track_id.removeprefix('sha256:')
        if any(character not in '0123456789abcdef' for character in recording_sha256):
            raise ValueError('Note chart reference must identify the recording by SHA-256 track_id')
        if not isinstance(note_reference, dict) or note_reference.get('schema') != 'krk.note-reference/v1':
            raise ValueError('Note chart reference requires krk.note-reference/v1 provenance')
        if note_reference.get('recording_sha256') != recording_sha256:
            raise ValueError('Note reference recording hash does not match track_id')
        source_sha256 = note_reference.get('source_sha256')
        if (not isinstance(source_sha256, str) or len(source_sha256) != 64
                or any(character not in '0123456789abcdef' for character in source_sha256)):
            raise ValueError('Note reference source SHA-256 is invalid')
        if note_reference.get('independent') is not True:
            raise ValueError('Note reference must be independent of the prediction')
        if note_reference.get('reviewed') is not True or not isinstance(note_reference.get('reviewer'), str) or not note_reference['reviewer'].strip():
            raise ValueError('Note reference requires a reviewed source and reviewer')
        for field in ('source_type', 'source', 'rendition', 'target'):
            if not isinstance(note_reference.get(field), str) or not note_reference[field].strip():
                raise ValueError(f'Note reference provenance requires {field}')
        if note_reference['target'] not in {'nominal-vocal-notes', 'observed-vocal-f0'}:
            raise ValueError('Unsupported note reference target')
        events = data['note_events']
        if not isinstance(events, list) or not events:
            raise ValueError('Note chart reference must contain note events')
        previous_start, previous_end = -1.0, 0.0
        for event in events:
            start, end, midi = event.get('start'), event.get('end'), event.get('midi')
            if (not finite(start) or not finite(end) or not 0 <= start < end <= data['duration'] + .02
                or start < previous_start or start < previous_end
                or isinstance(midi, bool) or not isinstance(midi, int) or not 0 <= midi <= 127):
                raise ValueError('Invalid, polyphonic, or unordered note chart reference')
            previous_start, previous_end = start, end


def validate_corpus(corpus):
    errors = []
    tracks = corpus.get('tracks', [])
    ids = [t.get('id') for t in tracks]
    if len(ids) != len(set(ids)):
        errors.append('Duplicate audio hash in corpus')
    for language in ('pt', 'en', 'ja'):
        for split, expected in [('calibration', 6), ('evaluation', 4)]:
            group = [t for t in tracks if t.get('language') == language and t.get('split') == split]
            if len(group) != expected:
                errors.append(f'{language}/{split}: expected {expected}, found {len(group)}')
            if language == 'ja' and not any(t.get('recording', {}).get('synthetic_voice') is True for t in group):
                errors.append(f'ja/{split}: reviewed synthetic singing required')
    if len(tracks) != 30:
        errors.append('Frozen corpus requires exactly 30 recordings')
    for track in tracks:
        auth = track.get('authorization', {})
        recording = track.get('recording', {})
        if not track.get('reviewed') or not all(recording.get(k) for k in ('performer', 'version')):
            errors.append(f"{track.get('id')}: recording/language review missing")
        if auth.get('status') != 'authorized' or not auth.get('source') or not auth.get('evidence'):
            errors.append(f"{track.get('id')}: authorization evidence missing")
        if track.get('decode', {}).get('status') != 'valid':
            errors.append(f"{track.get('id')}: full decoding not validated")
    return errors


def percentile(values, fraction):
    if not values:
        return None
    values = sorted(values)
    index = (len(values) - 1) * fraction
    lo, hi = math.floor(index), math.ceil(index)
    return values[lo] + (values[hi] - values[lo]) * (index - lo)


def cents(actual, expected):
    return 1200 * math.log2(actual / expected)


def compare(reference, prediction, language):
    validate_reference(reference)
    validate_prediction(prediction, reference['duration'])
    def scoped(t):
        return any(s['start'] <= t < s['end'] for s in reference['excerpts']) and not any(
            s['start'] <= t < s['end'] for s in reference.get('uncertainties', []))
    truth = [w for w in reference.get('words', []) if scoped(w['start'])]
    predicted = [w for w in prediction.get('words', []) if scoped(w['start'])]
    left, right = ' '.join(w['text'] for w in truth), ' '.join(w['text'] for w in predicted)
    # Compare only shared text boundaries. Do not invent character timestamps
    # inside a word when Japanese annotators and the aligner tokenize differently.
    from difflib import SequenceMatcher
    def boundaries(words):
        units, starts, ends = [], {}, {}
        for word in words:
            word_units = tokens(word['text'], language)
            if word_units:
                starts[len(units)] = word['start']
                units.extend(word_units)
                ends[len(units)] = word['end']
        return units, starts, ends
    a_units, a_starts, a_ends = boundaries(truth)
    b_units, b_starts, b_ends = boundaries(predicted)
    matching = SequenceMatcher(None, a_units, b_units, autojunk=False)
    timing = []
    for block in matching.get_matching_blocks():
        for offset in range(block.size):
            a, b = block.a + offset, block.b + offset
            if a in a_starts and b in b_starts:
                timing.append(abs(a_starts[a] - b_starts[b]))
            if a + 1 in a_ends and b + 1 in b_ends:
                timing.append(abs(a_ends[a + 1] - b_ends[b + 1]))
    frames = prediction.get('melody', [])
    times = [f['t'] for f in frames]
    pitch_errors = []
    reference_voiced = 0
    for frame in reference.get('melody', []):
        if frame['f0'] is None or not scoped(frame['t']):
            continue
        reference_voiced += 1
        index = bisect.bisect_left(times, frame['t'])
        nearest = min(frames[max(0, index - 1):index + 1], key=lambda f: abs(f['t'] - frame['t']), default=None)
        if nearest and nearest['f0'] is not None and abs(nearest['t'] - frame['t']) <= .05:
            pitch_errors.append(abs(cents(nearest['f0'], frame['f0'])))
    readings = [r for r in reference.get('reading', []) if r.get('reviewed') and scoped(r.get('start', 0))]
    predicted_reading = [r for r in prediction.get('reading', []) if scoped(r.get('start', 0))]
    instrumental = [s for s in reference['excerpts'] if s.get('instrumental')]
    result = {'scope': 'reviewed-excerpts-only', 'excerpts': reference['excerpts'],
            'wer': error_rate(left, right, language), 'cer': error_rate(left, right, 'ja'),
            'timing_median_seconds': percentile(timing, .5), 'timing_p95_seconds': percentile(timing, .95),
            'timing_coverage': len(timing) / (2 * len(truth)) if truth else None,
            'melody_median_cents': percentile(pitch_errors, .5),
            'melody_octave_invariant_median_cents': percentile([abs((e + 600) % 1200 - 600) for e in pitch_errors], .5),
            'melody_coverage': len(pitch_errors) / reference_voiced if reference_voiced else None,
            'reading_cer': error_rate(''.join(r['reading'] for r in readings),
                                      ''.join(r['reading'] for r in predicted_reading), 'ja') if readings else None,
            'instrumental_word_count': sum(any(s['start'] <= w['start'] < s['end'] for s in instrumental) for w in predicted)}
    if 'note_events' in reference:
        result.update(compare_note_events(reference, prediction))
    return result


def _reviewed_note_intervals(start, end, reference):
    """Split a reference note at scope boundaries and discard uncertain spans."""
    cuts = {start, end}
    for span in [*reference.get('excerpts', []), *reference.get('uncertainties', [])]:
        if start < span['start'] < end:
            cuts.add(span['start'])
        if start < span['end'] < end:
            cuts.add(span['end'])
    ordered = sorted(cuts)
    intervals = []
    for left, right in zip(ordered, ordered[1:]):
        middle = (left + right) / 2
        in_scope = any(span['start'] <= middle < span['end'] for span in reference['excerpts'])
        uncertain = any(span['start'] <= middle < span['end'] for span in reference.get('uncertainties', []))
        if in_scope and not uncertain and right > left:
            intervals.append((left, right))
    return intervals


def _note_boundary_metrics(notes, candidates, reviewed_intervals):
    """Match notes by reviewed overlap and count only observable boundaries."""
    reviewed_starts = [left for left, _ in reviewed_intervals]
    reviewed_ends = [right for _, right in reviewed_intervals]

    def reviewed_overlap(start, end):
        if start >= end:
            return 0
        first = bisect.bisect_right(reviewed_ends, start)
        stop = bisect.bisect_left(reviewed_starts, end)
        return sum(min(right, end) - max(left, start)
                   for left, right in reviewed_intervals[first:stop])

    def boundary_observable(first, second):
        start, end = sorted((first, second))
        index = bisect.bisect_right(reviewed_ends, start)
        return index < len(reviewed_intervals) and reviewed_starts[index] < start and end < reviewed_ends[index]

    # Each stream is time-ordered and monophonic. Only visit candidate
    # intervals that could overlap a note before ranking eligible pairs.
    overlaps = []
    first_candidate = 0
    candidate_starts = [event['start'] for event in candidates]
    for note_index, note in enumerate(notes):
        while first_candidate < len(candidates) and candidates[first_candidate]['end'] <= note['start']:
            first_candidate += 1
        stop = bisect.bisect_left(candidate_starts, note['end'], lo=first_candidate)
        for candidate_index in range(first_candidate, stop):
            event = candidates[candidate_index]
            overlap = reviewed_overlap(max(note['start'], event['start']), min(note['end'], event['end']))
            if overlap > 0:
                overlaps.append((-overlap, note_index, candidate_index))

    paired_notes, paired_candidates = set(), set()
    errors = {'start': [], 'end': []}
    for _, note_index, candidate_index in sorted(overlaps):
        if note_index in paired_notes or candidate_index in paired_candidates:
            continue
        paired_notes.add(note_index)
        paired_candidates.add(candidate_index)
        for boundary, samples in errors.items():
            reference_time = notes[note_index][boundary]
            predicted_time = candidates[candidate_index][boundary]
            if boundary_observable(reference_time, predicted_time):
                samples.append(abs(reference_time - predicted_time))

    boundary_errors = errors['start'] + errors['end']
    return {
        'note_boundary_reference_count': sum(reviewed_overlap(note['start'], note['end']) > 0 for note in notes),
        'note_boundary_prediction_count': sum(reviewed_overlap(event['start'], event['end']) > 0 for event in candidates),
        'note_boundary_pair_count': len(paired_notes),
        'note_boundary_start_count': len(errors['start']),
        'note_boundary_end_count': len(errors['end']),
        'note_boundary_sample_count': len(boundary_errors),
        'note_boundary_p95_seconds': percentile(boundary_errors, .95),
    }


def compare_note_events(reference, prediction):
    """Compare candidate MIDI note events with reviewed, timed note-chart events.

    The comparison samples the annotated intervals at 100 Hz. A detected event
    counts as covered only when it is explicitly eligible; preview-only and
    ambiguous events never contribute to a positive result. Note-class success
    is the nearest-semitone criterion (absolute error no greater than 50 cents).
    Octave metrics use only samples pairing a reference note with an eligible
    prediction. The error rate is the fraction of those samples within 50 cents
    of a nonzero multiple of 1200 cents. Both metrics are None without pairs.

    Boundary pairing is greedy: longest total reviewed overlap first, ties
    resolved by earlier reference, then earlier prediction, with each event
    used at most once. Reference and prediction counts include events with
    positive reviewed duration. For P95, each observable onset or offset of a
    matched pair supplies one absolute error in seconds. The contracts carry
    no clipping flags, so both timestamps must lie strictly inside the same
    span delimited by excerpt and uncertainty endpoints. Cuts elsewhere
    cannot be recognized. With no observable boundaries, P95 is None.
    """
    validate_reference(reference)
    if prediction.get('track_id') != reference.get('track_id'):
        raise ValueError('Note prediction and reference identify a different recording')
    note_events = reference.get('note_events')
    if not note_events:
        raise ValueError('A reviewed note chart is required for note-event comparison')

    from .melody import validate_events
    all_candidates = prediction.get('melody_events', [])
    if all_candidates:
        validate_events(all_candidates, reference['duration'])
    candidates = [event for event in all_candidates
                  if event.get('eligibility') == 'eligible' and event.get('lead_status') == 'probable']
    candidates.sort(key=lambda event: event['start'])
    starts = [event['start'] for event in candidates]

    reference_duration = detected_duration = classed_duration = correct_duration = 0.0
    false_positive_duration = 0.0
    cents_errors = []
    note_starts = [note['start'] for note in note_events]
    scope_start = min(span['start'] for span in reference['excerpts'])
    scope_end = max(span['end'] for span in reference['excerpts'])
    reviewed_intervals = _reviewed_note_intervals(scope_start, scope_end, reference)
    for left, right in reviewed_intervals:
        frame_count = max(1, math.ceil((right - left) / NOTE_REFERENCE_SAMPLE_SECONDS - 1e-9))
        frame_duration = (right - left) / frame_count
        for frame_index in range(frame_count):
            t = left + (frame_index + .5) * frame_duration
            note_index = bisect.bisect_right(note_starts, t) - 1
            note = note_events[note_index] if note_index >= 0 else None
            if note is not None and not note['start'] <= t < note['end']:
                note = None
            if note is not None:
                reference_duration += frame_duration
            index = bisect.bisect_right(starts, t) - 1
            if index < 0:
                continue
            event = candidates[index]
            if not event['start'] <= t < event['end']:
                continue
            midi = event.get('pitch_midi_float')
            if not finite(midi):
                continue
            detected_duration += frame_duration
            if note is None:
                false_positive_duration += frame_duration
                continue
            classed_duration += frame_duration
            error_cents = abs((midi - note['midi']) * 100.0)
            cents_errors.append(error_cents)
            if error_cents <= NOTE_CLASS_TOLERANCE_CENTS:
                correct_duration += frame_duration

    octave_invariant_errors = [abs((error + 600) % 1200 - 600) for error in cents_errors]
    octave_error_count = sum(
        error >= 1200 - NOTE_CLASS_TOLERANCE_CENTS and folded_error <= NOTE_CLASS_TOLERANCE_CENTS
        for error, folded_error in zip(cents_errors, octave_invariant_errors)
    )

    return {
        'note_reference_duration_seconds': round(reference_duration, 6),
        'note_detected_duration_seconds': round(detected_duration, 6),
        'note_classed_duration_seconds': round(classed_duration, 6),
        'note_false_positive_duration_seconds': round(false_positive_duration, 6),
        'note_correct_duration_seconds': round(correct_duration, 6),
        'note_reference_coverage': classed_duration / reference_duration if reference_duration else None,
        'note_class_accuracy': correct_duration / classed_duration if classed_duration else None,
        'note_precision': correct_duration / detected_duration if detected_duration else None,
        'note_class_recall': correct_duration / reference_duration if reference_duration else None,
        'note_median_abs_cents': percentile(cents_errors, .5),
        'note_p95_abs_cents': percentile(cents_errors, .95),
        'note_octave_invariant_median_cents': percentile(octave_invariant_errors, .5),
        'note_octave_error_rate': octave_error_count / len(cents_errors) if cents_errors else None,
        'note_class_tolerance_cents': NOTE_CLASS_TOLERANCE_CENTS,
        'note_sample_rate_hz': 1.0 / NOTE_REFERENCE_SAMPLE_SECONDS,
        'note_scope': 'reviewed-note-chart-excerpts-only',
        **_note_boundary_metrics(note_events, candidates, reviewed_intervals),
    }


def gate(metrics, thresholds):
    if not thresholds.get('reviewed') or not thresholds.get('reviewer') or not thresholds.get('version') or not thresholds.get('limits'):
        return {'decision': 'inconclusive', 'reasons': ['Quality limits have not been calibrated and reviewed']}
    failures, missing = [], []
    for name, bounds in thresholds['limits'].items():
        value = metrics.get(name)
        if not bounds or any(k not in {'min', 'max'} or not finite(v) for k, v in bounds.items()):
            missing.append(f'{name}: uncalibrated limit')
            continue
        if not finite(value):
            missing.append(f'{name}: no reliable measurement')
        elif ('min' in bounds and value < bounds['min']) or ('max' in bounds and value > bounds['max']):
            failures.append(f'{name}: {value} outside {bounds}')
    return {'decision': 'rejected' if failures else 'inconclusive' if missing else 'approved',
            'reasons': failures + missing, 'filter_version': thresholds['version']}
