"""Segment measured targets using independent activity and pitch tracks."""

import itertools
from bisect import bisect_left

from acoustic_review import _correlations


def pause_mask(transitions, track, score, reviews):
    """Mark short interruptions on the 10 ms clock before segmenting individual notes."""
    import numpy as np

    clock = track.clock
    pauses = np.asarray(transitions) < 0.10
    # Use the same syllable window as split_pauses. Isolated dips and long
    # phrase endings remain subject to the usual silence and release checks.
    runs = np.flatnonzero(np.diff(np.r_[False, pauses, False])).reshape(-1, 2)
    for i, end in runs:
        if not 3 <= end - i <= 25:
            pauses[i:end] = False
            continue
        if not track.reliable(i + 1) and _keep_release(score, transitions, track, i):
            pauses[i] = False
        # A soft vowel can remain coherent through a dip in both classifiers.
        # Only retain connected periods at the measured pitch, never a new island.
        while i < end and pauses[i] and track.sustained(i) and track.periodicity[i] >= 0.70:
            pauses[i] = False
            i += 1
    for review in reviews:
        for a, b in review["scored"]:
            pauses[bisect_left(clock, a) : bisect_left(clock, b)] = False
    return pauses


def unsupported_runs(transitions, witness, activity):
    """A single tonal tracker cannot sustain a tail after three other cues disappear."""
    import numpy as np
    from scipy.ndimage import binary_opening

    missing = np.array([not q["f0"] for q in witness])
    unsupported = missing & (np.asarray(activity) < 0.1) & (transitions < 0.1)
    return binary_opening(unsupported, structure=np.ones(10, dtype=bool))


def final_period(score, track, i, protected=()):
    """Keep the last corroborated cycle only at a known loss of support."""
    return score[i] > 0 and (
        i in protected
        or (
            track.sustained(i)
            and track.ends_here(i)
            and i + 5 < len(score)
            and max(score[i + 1 : i + 6]) < 0.05
        )
    )


def split_pauses(event, clock, swift, witness, signal, boundary, transitions, reviews, pauses):
    """Cut sustained unvoiced portions, leaving a 10 ms release margin."""
    start, end = event["start"], event["end"]
    if (
        event["method"] not in ("game-1.0.3", "game-all-vocals", "contour-consensus")
        or end - start < 0.08
    ):
        return [event], []
    weak = []
    begin, stop = bisect_left(clock, start), bisect_left(clock, end)
    for i in range(begin, stop):
        frame = witness[i]
        # Agreement between trackers can outlast the last audible period.
        if (
            boundary[i] < 0.1
            and transitions[i] < 0.12
            and clock[i] >= start + 0.04
            and clock[i] < end - 0.04
            and max(boundary[max(begin, i - 25) : i], default=0) > 0.5
            and max(boundary[i + 1 : min(stop, i + 26)], default=0) > 0.5
        ):
            evidence = _correlations(signal, clock[i])
            if evidence is not None and max(evidence[15:]) < 0.5:
                weak.append(i)
                continue
        if pauses[i] and max(boundary[i + 1 : min(stop, i + 26)], default=0) > 0.5:
            weak.append(i)
            continue
        if boundary[i] == 0:
            weak.append(i)
            continue
        if (
            event["method"] == "contour-consensus"
            or (frame["f0"] and frame["confidence"] >= 0.5)
            or swift[i] >= 0.5
        ):
            continue
        scores = _correlations(signal, clock[i])
        if scores is None or max(scores[15:]) < 0.7:
            weak.append(i)
    # A lone correlation peak in a noisy gap is not a resumed vowel.
    weak = sorted(
        set(weak)
        | {
            i + 1
            for i, j in itertools.pairwise(weak)
            if j == i + 2 and witness[i + 1]["confidence"] < 0.4 and swift[i + 1] < 0.5
        }
    )
    cursor = start
    kept, removed = [], []
    for _, group in itertools.groupby(enumerate(weak), lambda x: x[1] - x[0]):
        run = [i for j, i in group]
        a, b = round(clock[run[0]] + 0.005, 6), round(clock[run[-1]] + 0.005, 6)
        if len(run) < 3 or a - cursor < 0.04:
            continue
        if end - b < 0.035:
            b = end
        elif len(run) < 4:
            continue
        if any(
            (b == end and r["reason"] == "aperiodic" and r["start"] == end)
            or any(x < b and y > a for x, y in r["scored"])
            for r in reviews
        ):
            continue
        # A tonal residue between pauses can pass autocorrelation with no
        # pitch samples. It cannot form a fragment or undo both cuts.
        if (
            removed
            and not any(cursor <= point["t"] < a for point in event["curve"])
            and not any(x < a and y > cursor for r in reviews for x, y in r["scored"])
            and not any(
                witness[i]["f0"] and witness[i]["confidence"] >= 0.4
                for i in range(bisect_left(clock, cursor), bisect_left(clock, a))
            )
        ):
            removed[-1]["end"] = b
            cursor = b
            continue
        kept.append((cursor, a))
        removed.append({"start": a, "end": b, "reason": "unvoiced"})
        cursor = b
    if not removed:
        return [event], []
    if cursor < end:
        kept.append((cursor, end))
    result = []
    for n, (a, b) in enumerate(kept):
        curve = [f for f in event["curve"] if a <= f["t"] < b]
        if not curve:
            return [event], []
        result.append(
            dict(event, curve=curve, start=a, end=b, id=event["id"] + (f"-split-{n}" if n else ""))
        )
    return result, removed


def _keep_release(score, transitions, track, i, protected=()):
    """Retain a fading vowel only with local evidence or a measured last period."""
    if score[i] == 0:
        return False
    if transitions[i] > 0.60 or final_period(score, track, i, protected):
        return True
    # A period at the end of a quiet vowel may be followed by a complete
    # tracker dropout. Don't cut twice when there is still waveform support.
    steady = track.sustained(i) and track.periodicity[i] > 0.94
    last = track.reliable(i) and not track.reliable(i + 1) and track.periodicity[i] > 0.45
    if transitions[i] < 0.24 and not (steady or last):
        return False
    return score[i] > 0.18 and (
        score[i] > 0.65
        or track.reliable(i)
        or (i > 0 and score[i - 1] > 0.8 and track.periodicity[i] > 0.45)
    )


def _extension(track, i, direction, nominal, score, transitions):
    """Expanding into a release requires stronger evidence than a rising attack."""
    if not score[i]:
        return None
    if score[i] > 0.1 and (not track.witness[i]["f0"] or track.witness[i]["confidence"] < 0.07):
        return track.alternate(i, nominal)
    if transitions[i] >= 0.25:
        return track.extension(i, direction, nominal) or track.continuation(i, direction, nominal)
    if direction > 0 or transitions[i] < 0.14:
        return None
    if score[i] < (0.18 if score[i + 1] > 0.8 else 0.32):
        return None
    return track.extension(i, direction, nominal)


def _refine_note(note, lo, hi, clock, track, score, transitions, attack, roles, reviews, protected):
    start, end = note["start"], note["end"]
    if roles:
        region = next(
            (r for r in roles if r["role"] == "probable-lead" and r["start"] <= start < r["end"]),
            None,
        )
        if not region:
            return note
        lo, hi = max(lo, region["start"]), min(hi, region["end"])
    keep_start = keep_end = False
    for r in reviews:
        if r["reason"] == "unresolved":
            continue
        if r["start"] < start and r["end"] > lo:
            lo = min(start, r["end"])
        if r["end"] > end and r["start"] < hi:
            hi = max(end, r["start"])

        # The periodicity audit covers an exact interval. Preserve its edges.
        if r["reason"] == "aperiodic":
            keep_start |= r["end"] == start
            keep_end |= r["start"] == end

    def competing(i):
        return (
            i not in protected
            and transitions[i] < 0.30
            and track.competing_period(i, note["pitch_midi_float"])
        )

    # Hysteresis. Require stronger negative evidence to cut a fading vowel.
    k = bisect_left(clock, end)
    for i in range(k - 1, max(-1, k - 10), -1):
        if keep_end or clock[i] - start < 0.055:
            break
        if _keep_release(score, transitions, track, i, protected) and not competing(i):
            break
        end = round(clock[i] - 0.005, 6)
    k = bisect_left(clock, start)
    # A silent prefix can be longer than the normal onset search window.
    while not keep_start and k < len(clock) and score[k] == 0 and end - clock[k] >= 0.055:
        if attack[k] and any(score[k + 1 : k + 5]):
            break
        start = round(clock[k] + 0.005, 6)
        k += 1
    for i in range(k, min(len(clock), k + 6)):
        if (
            keep_start
            or attack[i]
            or (score[i] and transitions[i] > 0.60)
            or (score[i] > 0.21 and transitions[i] >= 0.1)
            or (score[i] > 0.08 and i + 1 < len(score) and score[i + 1] > 0.8)
            or end - clock[i] < 0.055
        ):
            break
        start = round(clock[i] + 0.005, 6)
    if any(
        (a < start and b > note["start"]) or (a < note["end"] and b > end)
        for r in reviews
        for a, b in r["scored"]
    ):
        return note
    curve = [p for p in note["curve"] if start <= p["t"] < end]
    if not curve:
        return note

    # Only grow unchanged edges, one measured hop at a time.
    for direction, boundary, key in ((-1, start, "start"), (1, end, "end")):
        if boundary != note[key]:
            continue
        k = bisect_left(clock, boundary) - (direction < 0)
        for i in range(k, k + 5 * direction, direction):
            if not (
                0 <= i < len(clock) and 0 <= i - direction < len(clock) and lo <= clock[i] < hi
            ):
                break
            if abs(clock[i] - boundary) > 0.05:
                break
            # Swift repairs stop where the first detector lost the contour.
            # Require temporal evidence and waveform support for each extra hop.
            if note["method"] == "swift-periodicity" and (
                transitions[i] < 0.60 or track.periodicity[i] < 0.25
            ):
                break
            if direction > 0 and competing(i):
                break
            point = _extension(track, i, direction, note["pitch_midi_float"], score, transitions)
            if point is None and score[i] >= 0.1 and transitions[i] >= 0.45:
                point = track.measured_edge(i, direction, note["pitch_midi_float"])
            if point is None:
                break
            curve.append(point)
            if direction > 0:
                end = min(hi, round(clock[i] + 0.005, 6))
            else:
                start = max(lo, round(clock[i] - 0.005, 6))
    return dict(note, start=start, end=end, curve=sorted(curve, key=lambda p: p["t"]))


def segment_targets(
    notes,
    records,
    clock,
    track,
    score,
    transitions,
    attack,
    roles,
    reviews,
    duration,
    protected=(),
):
    result = []
    for i, note in enumerate(notes):
        if note["eligibility"] != "eligible" or note["method"] not in (
            "game-1.0.3",
            "game-all-vocals",
            "contour-consensus",
            "swift-periodicity",
        ):
            result.append(note)
            continue
        lo = max(notes[i - 1]["end"], result[-1]["end"]) if i else 0
        hi = notes[i + 1]["start"] if i + 1 < len(notes) else duration
        adjusted = _refine_note(
            note, lo, hi, clock, track, score, transitions, attack, roles, reviews, protected
        )
        result.append(track.apply(adjusted))
        for a, b in ((note["start"], adjusted["start"]), (adjusted["end"], note["end"])):
            if a < b:
                records.append({"start": a, "end": b, "reason": "unvoiced"})
    # A recovered edge can reclaim part of a previously rejected interval.
    active = [n for n in result if n["eligibility"] == "eligible"]
    audit = []
    j = 0
    for r in sorted(records, key=lambda r: r["start"]):
        a, b = r["start"], r["end"]
        while j < len(active) and active[j]["end"] <= a:
            j += 1
        k = j
        while k < len(active) and active[k]["start"] < b:
            if a < active[k]["start"]:
                audit.append(dict(r, start=a, end=active[k]["start"]))
            a = max(a, active[k]["end"])
            k += 1
        if a < b:
            if audit and audit[-1]["end"] == a and audit[-1]["reason"] == r["reason"] == "unvoiced":
                audit[-1]["end"] = b
            else:
                audit.append(dict(r, start=a))
    return result, audit


def recover_contours(notes, cuts, track, context, score, transitions, roles, reviews):
    """Recover coherent singing only inside previously reviewed open gaps."""
    from consensus import _event

    if not roles or any(n["method"] == "imported" for n in notes):
        return notes
    recovered = []
    for gap in reviews:
        if gap["reason"] != "unresolved" or gap["scored"]:
            continue
        a, b = gap["start"], gap["end"]
        if not any(
            r["role"] == "probable-lead" and r["start"] <= a and r["end"] >= b for r in roles
        ):
            continue
        if not any(
            n["eligibility"] == "eligible" and n["end"] >= a - 0.25 and n["start"] <= b + 0.25
            for n in notes
        ):
            continue
        for run in _isolated_runs(track, context, score, transitions, a, b):
            if len(run) < 6 or max(s.salience for s in run) < 0.3:
                continue
            note = _event(run, a, b, f"gap-{len(recovered)}")
            if any(
                q["start"] < note["end"] and q["end"] > note["start"]
                for q in itertools.chain(
                    notes, cuts, recovered, (r for r in reviews if r is not gap)
                )
            ):
                continue
            note["evidence"] = "measured-contour"
            recovered.append(note)

    return sorted(notes + recovered, key=lambda n: n["start"])


def _isolated_runs(track, context, score, transitions, a, b):
    from consensus import Sample

    run = []
    for i in range(bisect_left(track.clock, a), bisect_left(track.clock, b)):
        pitch = None
        if context[i] and score[i] > 0.1 and transitions[i] >= 0.5:
            pitch = track.isolated_pitch(i)
        if pitch is None or (
            run and (abs(pitch - run[-1].pitch) > 1 or track.clock[i] - run[-1].t > 0.011)
        ):
            if run:
                yield run
            run = []
        if pitch is not None:
            run.append(Sample(track.clock[i], pitch, False, 0, track.witness[i]["confidence"]))
    if run:
        yield run
