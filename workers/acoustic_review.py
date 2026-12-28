"""Resolve short disagreements using local evidence on the original recording clock."""

import itertools
import math
from bisect import bisect_left

from consensus import Sample, _event, _midi
from krk_lab.melody import validate_events

RATE = 16000


def _correlations(signal, t):
    """Normalized difference score over a centered 50 ms window for each lag."""
    import numpy as np

    center = round(t * RATE)
    if center < 400 or center + 400 > len(signal):
        return None
    x = signal[center - 400 : center + 400].astype("float64")
    x -= x.mean()
    core = x[320:480]
    if x @ x < 8e-4 or core.var() < 0.05 * x.var():
        return None
    energy = np.r_[0.0, np.cumsum(x * x)]
    lag = np.arange(248)
    corr = np.correlate(x, x, "full")[799 : 799 + len(lag)]
    return 2 * corr / np.maximum(1e-12, energy[-1] - energy[lag] + energy[len(x) - lag])


def _octave_run(signal, swift, local):
    """The shorter period must be measurably worse, even if its partial is loudest."""
    strong = [f for f in local if f["f0"] and f["confidence"] >= 0.4]
    if not strong:
        return []
    run = []
    for frame in swift:
        t = frame["t"]
        other = min(strong, key=lambda s: abs(t - s["t"]))
        if not frame["f0"] or abs(t - other["t"]) > 0.009 or abs(_midi(other) - _midi(frame) - 12) > 0.65:
            continue
        lag = round(RATE / frame["f0"])
        scores = _correlations(signal, t)
        if not 20 <= lag <= 245 or scores is None:
            continue
        lower = max(scores[lag - 2 : lag + 3])
        higher = max(scores[lag // 2 - 2 : lag // 2 + 3])
        if lower < 0.8 or lower - higher < 0.08:
            continue
        if run and (t - run[-1].t > 0.021 or abs(_midi(frame) - run[-1].pitch) > 0.6):
            break
        run.append(Sample(t, _midi(frame), True, float("inf"), other["confidence"]))
    return run if len(run) >= 4 and run[-1].t - run[0].t >= 0.03 else []


def _period_near(scores, pitch, tolerance=1.5):
    """Find a measured, interpolated NSDF peak near an existing pitch."""
    import numpy as np

    if scores is None:
        return None
    predicted = RATE / (440 * 2 ** ((pitch - 69) / 12))
    radius = 2 ** (tolerance / 12)
    idx = np.where((scores[1:-1] > scores[:-2]) & (scores[1:-1] >= scores[2:]))[0] + 1
    idx = idx[(idx >= max(15, predicted / radius)) & (idx <= predicted * radius)]
    if not len(idx):
        return None
    k = idx[np.argmax(scores[idx])]
    a, b, c = scores[k - 1 : k + 2]
    lag = k + 0.5 * (a - c) / (a - 2 * b + c)
    return float(69 + 12 * math.log2(RATE / lag / 440)), float(b)


def _extend(note, local, signal, reverse):
    """Follow a measured oscillation outwards from an eligible boundary."""
    if not note or note["eligibility"] != "eligible":
        return []
    edge = note["start" if reverse else "end"]
    point = note["curve"][0 if reverse else -1]
    if abs(edge - point["t"]) > 0.025:
        return []
    nominal = note["pitch_midi_float"]
    target = point.get("target_midi", nominal)
    points = []
    for frame in reversed(local) if reverse else local:
        t = frame["t"]
        if abs(t - edge) > 0.1:
            break
        scores = _correlations(signal, t)
        peak = _period_near(scores, target)
        if not peak:
            break
        pitch, strength = peak
        if strength < 0.6 or strength < max(scores[15:]) - 0.1 or abs(pitch - nominal) > 1.5:
            break
        if frame["f0"] and frame["confidence"] >= 0.4 and abs(_midi(frame) - pitch) > 1:
            break
        points.append({"t": t, "f0_hz": 440 * 2 ** ((pitch - 69) / 12), "target_midi": pitch})
        target = pitch
    return points if len(points) >= 2 else []


def _join(event, previous, following, local, signal):
    a, b = event["start"], event["end"]
    left = _extend(previous, local, signal, False) if previous and previous["end"] == a else []
    right = _extend(following, local, signal, True) if following and following["start"] == b else []
    if left and right and left[-1]["t"] >= right[-1]["t"]:
        if len(left) >= len(right):
            right = []
        else:
            left = []
    if left:
        a = min(b, round(left[-1]["t"] + 0.005, 6))
        previous.update(end=a, curve=previous["curve"] + left)
    if right:
        b = max(a, round(right[-1]["t"] - 0.005, 6))
        following.update(start=b, curve=right[::-1] + following["curve"])
    return a, b


def _local_period(signal, swift, local, proposed, secondary):
    """Two measured frames can seed a short curve. A second source must confirm."""
    seeds = []
    for f in swift:
        if f["f0"] and f["confidence"] >= 0.5:
            peak = _period_near(_correlations(signal, f["t"]), _midi(f), 1)
            if peak and peak[1] >= 0.5:
                seeds.append((f["t"], peak[0]))
    for (a, p), (b, q) in itertools.pairwise(seeds):
        if b - a > 0.035 or abs(p - q) > 0.75:
            continue
        center = (p + q) / 2
        run = []
        for f in local:
            t = f["t"]
            if not a - 0.05 <= t <= b + 0.05:
                continue
            scores = _correlations(signal, t)
            peak = _period_near(scores, center, 1)
            if not peak or peak[1] < 0.5 or peak[1] < max(scores[15:]) - 0.16:
                continue
            pitch = peak[0]
            if run and (t - run[-1].t > 0.011 or abs(pitch - run[-1].pitch) > 0.75):
                if run[-1].t >= b - 0.005:
                    break
                run = []
            match = f["f0"] and abs(_midi(f) - pitch) <= 0.85
            agreement = any(abs(at - t) <= 0.009 and abs(x - pitch) <= 0.75 for at, x in seeds)
            run.append(
                Sample(t, pitch, agreement, abs(proposed - pitch), f["confidence"] if match else 0.0)
            )
        if len(run) < 4 or run[0].t > a + 0.005 or run[-1].t < b - 0.005:
            continue
        if sum(s.salience >= 0.4 for s in run) >= 3 or (
            secondary and all(s.game_distance <= 1 for s in run)
        ):
            return run
    return []


def _unsupported(event, local, signal, swift, extra):
    """After a split, a parent pitch may have no evidence left in the child."""
    if not event.get("fragment") or event["end"] - event["start"] > 0.12 or not local:
        return False
    pitch = event["pitch_midi_float"]
    if any(f["f0"] and abs(_midi(f) - pitch) <= 1 for f in [*swift, *extra]):
        return False
    if any(f["f0"] and f["confidence"] >= 0.35 and abs(_midi(f) - pitch) <= 1 for f in local):
        return False
    # Keep ambiguous but periodic signals visible for review, including octave disputes.
    consecutive = 0
    for f in local:
        scores = _correlations(signal, f["t"])
        consecutive = consecutive + 1 if scores is not None and max(scores[15:]) >= 0.65 else 0
        if consecutive >= 3:
            return False
    return True


def review_chart(events, frames, witness, signal, roles, duration, alternate=()):
    """Reassess only automatic, unscored fragments inside probable lead regions."""
    times = [f["t"] for f in frames]
    clock = [f["t"] for f in witness]
    second = [f["t"] for f in alternate]
    result = []
    records = []
    events = [e.copy() for e in events]
    for i, event in enumerate(events):
        a, b = event["start"], event["end"]
        if (
            event["eligibility"] != "preview-only"
            or event["method"] != "game-1.0.3"
            or event.get("reason") != "pitch-conflict"
            or b - a > 0.4
            or not any(r["role"] == "probable-lead" and r["start"] <= a and b <= r["end"] for r in roles)
        ):
            result.append(event)
            continue
        local = witness[bisect_left(clock, a) : bisect_left(clock, b)]
        swift = frames[bisect_left(times, a) : bisect_left(times, b)]
        extra = alternate[bisect_left(second, a) : bisect_left(second, b)]
        previous = events[i - 1] if i else None
        following = events[i + 1] if i + 1 < len(events) else None
        start, end = _join(event, previous, following, local, signal)
        if start != a or end != b:
            scored = [[x, y] for x, y in ((a, start), (end, b)) if y > x]
            records.append({"start": a, "end": b, "reason": "continuous-period", "scored": scored})
            curve = [f for f in event["curve"] if start <= f["t"] < end]
            if end - start >= 0.035 - 1e-9 and curve:
                result.append(dict(event, start=start, end=end, curve=curve))
            continue
        run = _octave_run(signal, swift, local)
        reason = "octave-period"
        if not run:
            # A duplicate estimate on two stems does not corroborate itself.
            distinct = [
                f
                for f in extra
                if f["f0"]
                and not any(
                    v["f0"] and abs(v["t"] - f["t"]) <= 0.009 and abs(_midi(v) - _midi(f)) < 0.75
                    for v in swift
                )
            ]
            primary = swift if _context(events, a, b) else []
            for source, reason in [(primary, "lead-period"), (distinct, "alternate-period")]:
                run = _local_period(
                    signal, source, local, event["pitch_midi_float"], reason == "alternate-period"
                )
                if run:
                    break
        if run:
            note = _event(run, a, b, "review-" + event["id"])
            note["evidence"] = reason
            result.append(note)
            records.append(
                {"start": a, "end": b, "reason": reason, "scored": [[note["start"], note["end"]]]}
            )
        elif _unsupported(event, local, signal, swift, extra):
            records.append(
                {
                    "start": a,
                    "end": b,
                    "reason": "unsupported-fragment",
                    "scored": [],
                    "rejected_midi": event["pitch_midi_float"],
                }
            )
        else:
            result.append(event)
    validate_events(result, duration)
    return result, records


def _partials(signal, backing, t, anchor, interior, follow=None):
    """Look for adjacent harmonics prominent in lead and attenuated in backing."""
    import numpy as np

    center = round(t * RATE)
    if center < 480 or center + 480 > min(len(signal), len(backing)):
        return None
    window = np.hanning(960)

    def spectrum(x):
        return np.abs(np.fft.rfft(x[center - 480 : center + 480] * window, 4096)) ** 2

    power = spectrum(signal)
    if power.max() < 0.01:
        return None
    accompaniment = spectrum(backing)
    peaks = np.where((power[1:-1] > power[:-2]) & (power[1:-1] > power[2:]))[0] + 1
    peaks = peaks[(power[peaks] > 0.05 * power.max()) & (power[peaks] > 2 * accompaniment[peaks])]
    fundamental = 440 * 2 ** ((anchor - 69) / 12)
    candidates = []
    isolated = None
    for j in peaks:
        hz = j * RATE / 4096
        harmonic = round(hz / fundamental)
        if not 1 <= harmonic <= 9:
            continue
        pitch = 69 + 12 * math.log2(hz / (440 * harmonic))
        if abs(pitch - anchor) <= 0.85:
            candidates.append((harmonic, pitch, float(power[j] / power.max())))
            if (
                harmonic == follow
                and abs(pitch - anchor) < 0.4
                and power[j] >= 0.8 * power.max()
                and power[j] > 10 * accompaniment[j]
            ):
                isolated = (pitch, harmonic, False)
    # For a new onset require a richer series than for continuation of a measured note.
    best = None
    for _, pitch, _ in candidates:
        group = {}
        for h, m, strength in candidates:
            if abs(m - pitch) <= 0.38 and strength > group.get(h, (0.0, 0.0))[1]:
                group[h] = (m, strength)
        if not any(h + 1 in group for h in group):
            continue
        weight = sum(p[1] for p in group.values())
        if interior:
            if len(group) < 4 or weight < 1.1:
                continue
        elif weight < 1.05 and not (len(group) >= 3 and 1 in group and weight >= 0.45):
            continue
        if best is None or weight > best[0]:
            strongest = max(group, key=lambda k: group[k][1])
            best = (weight, sum(m * w for m, w in group.values()) / weight, strongest)
    return (best[1], best[2], True) if best else isolated


def _uncovered(events, roles, duration):
    """Only free time within probable lead. Never overwrite a review bar."""
    for region in roles:
        if region["role"] != "probable-lead":
            continue
        start, stop = region["start"], min(duration, region["end"])
        previous = None
        for note in events:
            if note["end"] <= start:
                continue
            if note["start"] >= stop:
                break
            if note["start"] - start >= 0.25:
                yield start, note["start"], previous
            start = note["end"]
            previous = note
        if stop - start >= 0.25:
            yield start, stop, previous


def _harmonic_tail(note, signal, backing, a, b):
    if not note or note["eligibility"] != "eligible":
        return []
    last = note["curve"][-1]
    if a - last["t"] > 0.02 or "target_midi" not in last:
        return []
    anchor = last["target_midi"]
    tail = []
    follow = None
    single = 0
    for tick in range(
        math.ceil(a * 100 - 1e-9), min(math.ceil(b * 100 - 1e-9), math.ceil(a * 100 - 1e-9) + 12)
    ):
        t = tick / 100
        observed = _partials(signal, backing, t, anchor, False, follow)
        if not observed and t - last["t"] <= 0.02 + 1e-9 and not tail:
            continue
        if not observed:
            break
        m, h, series = observed
        if abs(m - note["pitch_midi_float"]) > 1.5 or abs(m - anchor) > 0.75:
            break
        single = 0 if series else single + 1
        if single > 3:
            break
        follow = h if len(tail) >= 2 and h <= 2 else None
        tail.append({"t": t, "target_midi": m, "f0_hz": 440 * 2 ** ((m - 69) / 12)})
        anchor = m
    return tail if len(tail) >= 3 else []


def _hidden_runs(signal, backing, alternate, a, b):
    """Use alternate F0 for location only. Derive the actual curve from lead peaks."""
    run = []
    for frame in alternate:
        t = frame["t"]
        if not a <= t < b or not frame["f0"] or frame["confidence"] < 0.55:
            continue
        observed = _partials(signal, backing, t, _midi(frame), True)
        if not observed:
            continue
        m = observed[0]
        if run and (t - run[-1].t > 0.021 or abs(m - run[-1].pitch) > 0.65):
            yield run
            run = []
        run.append(Sample(t, m, True, math.inf, 0.0))
    if run:
        yield run


def _context(events, start, end):
    """A pitched instrument alone can produce a strong series of harmonics."""
    nearby = [
        min(e["end"], end + 1) - max(e["start"], start - 1)
        for e in events
        if e["eligibility"] == "eligible" and e["start"] < end + 1 and e["end"] > start - 1
    ]
    return len(nearby) >= 2 and sum(nearby) >= 0.5


def review_breaks(events, signal, backing, roles, duration, alternate):
    """Require spectral evidence from the lead even when all vocals suggest F0."""
    result = [e.copy() for e in events]
    recovered = []
    records = []
    for start, b, previous in _uncovered(result, roles, duration):
        a = start
        scored = []
        context = _context(events, a, a)
        tail = _harmonic_tail(previous, signal, backing, a, b) if context else []
        if tail:
            first = max(a, round(tail[0]["t"] - 0.005, 6))
            # After an interruption a stationary partial can be sustained
            # accompaniment. Require a measured inflection for a separate bar.
            pitches = [p["target_midi"] for p in tail]
            if first <= a:
                pitches.extend(
                    p["target_midi"]
                    for p in previous["curve"]
                    if p["t"] >= start - 0.12 and "target_midi" in p
                )
            if (first > a and len(tail) < 4) or max(pitches) - min(pitches) < 0.3:
                tail = []
        if tail:
            a = min(b, round(tail[-1]["t"] + 0.005, 6))
            if first <= start:
                previous.update(end=a, curve=previous["curve"] + tail)
            else:
                run = [Sample(p["t"], p["target_midi"], False, math.inf, 0.0) for p in tail]
                note = _event(run, first, a, "harmonics-" + str(len(recovered)))
                note.update(evidence="harmonic-tail", confidence={})
                recovered.append(note)
            scored.append([first, a])
        for run in _hidden_runs(signal, backing, alternate, a, b):
            if len(run) < 3 or run[-1].t - run[0].t < 0.03:
                continue
            left, right = run[0].t, run[-1].t
            if not _context(events, left, right) or not any(
                n["eligibility"] == "eligible" and n["start"] < right + 0.25 and n["end"] > left - 0.25
                for n in events
            ):
                continue
            event = _event(run, a, b, "harmonics-" + str(len(recovered)))
            event.update(evidence="harmonic-series", confidence={"alternate_agreement": 1.0})
            recovered.append(event)
            scored.append([event["start"], event["end"]])
        record = {"start": start, "end": b, "scored": scored, "reason": "harmonic-recovery"}
        if not scored:
            # Do not infer silence or the absence of singing from a tracker dropout.
            # Inspect periodicity independently and keep the original gap in metrics.
            peak = 0.0
            count = 0
            for tick in range(math.ceil(start * 100 - 1e-9), math.ceil(b * 100 - 1e-9)):
                nsdf = _correlations(signal, tick / 100)
                if nsdf is not None:
                    peak = max(peak, float(max(nsdf[15:])))
                    count += 1
            record.update(
                periodicity_peak=peak,
                observations=count,
                reason="aperiodic" if count >= (b - start) * 80 and peak < 0.6 else "unresolved",
            )
        records.append(record)
    result = sorted(result + recovered, key=lambda e: e["start"])
    validate_events(result, duration)
    return result, records
