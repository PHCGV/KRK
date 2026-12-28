"""Reconcile independent pitch contours inside uncovered parts of voiced phrases."""

import math
from bisect import bisect_left
from statistics import median
from typing import NamedTuple

from krk_lab.melody import validate_events


class Sample(NamedTuple):
    t: float
    pitch: float
    swift_match: bool
    game_distance: float
    salience: float


def _midi(frame):
    return 69 + 12 * math.log2(frame["f0"] / 440)


def _candidate_runs(game, witness, swift, times):
    """A witness needs either another contour or local note support at the same time."""
    run = []
    for frame in witness:
        t = frame["t"]
        index = bisect_left(times, t)
        nearest = min(swift[max(0, index - 1) : index + 1], key=lambda s: abs(t - s["t"]), default=None)
        if not frame["f0"] or frame["confidence"] < 0.2:
            continue
        pitch = _midi(frame)
        if not 24 <= pitch <= 100:
            continue
        double = (
            nearest
            and nearest["f0"]
            and abs(t - nearest["t"]) <= 0.009
            and abs(pitch - _midi(nearest)) <= 0.75
        )
        distance = min((abs(pitch - p) for a, b, p in game if a <= t < b), default=math.inf)
        if not double and not (distance <= 1 and frame["confidence"] >= 0.35):
            continue
        if run and (t - run[-1].t > 0.021 or abs(pitch - run[-1].pitch) > 2):
            yield run
            run = []
        run.append(Sample(t, pitch, bool(double), distance, frame["confidence"]))
    if run:
        yield run


def _supported(run):
    if len(run) < 4 or sum(s.salience >= 0.4 for s in run) < 3:
        return False
    if len(run) / (1 + round((run[-1].t - run[0].t) * 100)) < 0.75:
        return False
    matches = sum(s.swift_match for s in run)
    if len(run) == 4 and not matches:
        return False
    if sum(s.game_distance <= 1.25 for s in run) >= 2:
        return True
    # GAME can miss a pitch change inside a syllable. Require sustained
    # agreement between both trackers and reject octave-scale disagreements.
    return (
        matches >= 4
        and matches / len(run) >= 0.75
        and median(s.game_distance for s in run) <= 7
        and median(s.salience for s in run) >= 0.5
    )


def _event(run, start, end, index):
    pitch = median(s.pitch for s in run)
    a = max(start, round(run[0].t - 0.005, 6))
    b = min(end, round(run[-1].t + 0.005, 6))
    return {
        "id": f"consensus-{index}",
        "contract": "krk.melody/v1",
        "schema": "krk.melody/v1",
        "source": "lead-vocal-candidate",
        "method": "contour-consensus",
        "start": a,
        "end": b,
        "pitch_midi_float": pitch,
        "pitch_hz_median": 440 * 2 ** ((pitch - 69) / 12),
        "lead_status": "probable",
        "eligibility": "eligible",
        "reason": None,
        "voiced_ratio": min(1, len(run) * 0.01 / (b - a)),
        "confidence": {
            "swift_agreement": sum(s.swift_match for s in run) / len(run),
            "rmvpe_salience": median(s.salience for s in run),
        },
        "curve": [{"t": t, "f0_hz": 440 * 2 ** ((m - 69) / 12), "target_midi": m} for t, m, *_ in run],
    }


def _refine(event, clock, witness):
    """Trim long unsupported edges only when both detectors stop tracking."""
    a, b = event["start"], event["end"]
    local = witness[bisect_left(clock, a) : bisect_left(clock, b)]
    near = [
        f
        for f in local
        if f["f0"] and f["confidence"] >= 0.2 and abs(_midi(f) - event["pitch_midi_float"]) <= 1.5
    ]
    if len(near) < 2:
        return dict(event, eligibility="preview-only", reason="weak-pitch-evidence")
    support = [p["t"] for p in event["curve"]]
    support.extend(f["t"] for f in local if f["f0"] and f["confidence"] >= 0.2)
    if min(support) - a > 0.08:
        a = min(support) - 0.016
    if b - max(support) > 0.08:
        b = max(support) + 0.016
    if b - a < 0.035:
        return event.copy()
    # Swift's curve can be sparse on soft consonant boundaries. A strong
    # witness close to the note fills missing targets, never a missing voice.
    curve = {p["t"]: p for p in event["curve"]}
    for frame in local:
        if frame["f0"] and frame["confidence"] >= 0.5 and a <= frame["t"] < b:
            pitch = _midi(frame)
            if abs(pitch - event["pitch_midi_float"]) <= 1.5:
                curve[frame["t"]] = {"t": frame["t"], "f0_hz": frame["f0"], "target_midi": pitch}
    return dict(event, start=a, end=b, curve=[curve[t] for t in sorted(curve)])


def _continue_release(previous, start, end, game, clock, witness):
    """A GAME boundary can cut through the tail of a sustained pitch."""
    if not previous or previous["end"] != start or not any(a <= start < b for a, b, _ in game):
        return
    i = bisect_left(clock, start)
    if i < 3 or clock[i - 3] < previous["start"]:
        return
    nominal = previous["pitch_midi_float"]
    anchor = witness[i - 3 : i]
    if not all(f["f0"] and f["confidence"] >= 0.4 and abs(_midi(f) - nominal) <= 1.5 for f in anchor):
        return
    tail = []
    pitch = _midi(anchor[-1])
    for f in witness[i : i + 8]:
        t = f["t"]
        if t >= end or not f["f0"] or f["confidence"] < 0.2:
            break
        m = _midi(f)
        if (
            abs(m - pitch) > 0.75
            or abs(m - nominal) > 1.5
            or not any(a <= t < b and abs(m - g) <= 1.25 for a, b, g in game)
        ):
            break
        tail.append({"t": t, "f0_hz": f["f0"], "target_midi": m})
        pitch = m
    if len(tail) < 3 or len(tail) == 8:
        return
    previous.update(curve=previous["curve"] + tail, end=min(end, tail[-1]["t"] + 0.005))


def reconcile(events, notes, frames, duration, roles, witness):
    """Use the source recording clock. Never score fragments outside their acoustic support."""
    times = [s["t"] for s in frames]
    clock = [s["t"] for s in witness]
    checked = [_refine(e, clock, witness) if e["eligibility"] == "eligible" else e for e in events]
    accepted = [e for e in checked if e["eligibility"] == "eligible"]
    recovered = []
    for role in roles:
        if role["role"] != "probable-lead":
            continue
        start, stop = role["start"], min(role["end"], duration)
        previous = None
        for note in [*accepted, {"start": stop, "end": stop}]:
            if note["end"] <= start:
                continue
            end = min(note["start"], stop)
            if end - start >= 0.045:
                local = [n for n in notes if n[0] < end and n[1] > start]
                samples = witness[bisect_left(clock, start) : bisect_left(clock, end)]
                runs = [run for run in _candidate_runs(local, samples, frames, times) if _supported(run)]
                # Preserve a complete independent contour in preference to a short release.
                limit = min(end, round(runs[0][0].t - 0.005, 6)) if runs else end
                _continue_release(previous, start, limit, local, clock, witness)
                for run in runs:
                    recovered.append(_event(run, start, end, len(recovered)))
            previous = note
            start = max(start, note["end"])
            if start >= stop:
                break
    scored = sorted(accepted + recovered, key=lambda n: n["start"])
    remaining = []
    for event in checked:
        if event["eligibility"] == "eligible":
            continue
        start, end = event["start"], event["end"]
        for new in scored + [{"start": end, "end": end}]:
            if new["end"] <= start:
                continue
            stop = min(new["start"], end)
            if stop - start >= 0.035 - 1e-9:
                curve = [p for p in event["curve"] if start <= p["t"] < stop]
                if curve:
                    remaining.append(
                        dict(
                            event,
                            start=start,
                            end=stop,
                            curve=curve,
                            fragment=start != event["start"] or stop != event["end"],
                            id=event["id"] if start == event["start"] else f"residual-{len(remaining)}",
                        )
                    )
            start = max(start, new["end"])
            if start >= end:
                break
    result = sorted(accepted + remaining + recovered, key=lambda n: n["start"])
    validate_events(result, duration)
    return result


def describe_gaps(gaps, frames, witness):
    """Account for every original 250 ms gap, including unpitched audio."""
    details = []
    for a, b in gaps:
        swift = sum(1 for f in frames if a <= f["t"] < b and f["f0"])
        rmvpe = sum(1 for f in witness if a <= f["t"] < b and f["f0"] and f["confidence"] >= 0.2)
        reason = "no-stable-pitch" if swift < 3 and rmvpe < 4 else "insufficient-agreement"
        details.append(
            {"start": a, "end": b, "reason": reason, "swift_frames": swift, "rmvpe_frames": rmvpe}
        )
    return details


def repeat_support(events, frames, witness, signal):
    """Use a second occurrence as a GAME proposal, never as a replacement F0.

    Only a distinct, already supported GAME note may serve as the template.
    Two independent local measurements must back its octave in the target.
    """
    import numpy as np
    from singing_ctc import vocal_spectra

    templates = [e for e in events if e["eligibility"] == "eligible" and e["method"] == "game-1.0.3"]
    result = []
    times = [s["t"] for s in frames]
    clock = [s["t"] for s in witness]
    spec = None
    for e in events:
        if e["eligibility"] != "preview-only" or e["method"] != "game-1.0.3":
            continue
        a, b = e["start"], e["end"]
        if not 0.045 <= b - a <= 0.4:
            continue
        strong = [
            f
            for f in witness[bisect_left(clock, a) : bisect_left(clock, b)]
            if f["f0"] and f["confidence"] >= 0.4
        ]
        if len(strong) < 3:
            continue
        pitch = median(_midi(f) for f in strong)
        if (
            abs(pitch - e["pitch_midi_float"]) <= 1
            or sum(abs(_midi(f) - pitch) <= 0.75 for f in strong) < 3
        ):
            continue
        local = frames[bisect_left(times, a) : bisect_left(times, b)]
        if sum(bool(f["f0"]) and abs(_midi(f) - pitch) <= 0.75 for f in local) < 2:
            continue
        center = (a + b) / 2
        if spec is None:
            spec = vocal_spectra(signal, 160)
        i = round(center * 100) - 2
        if i < 60 or i + 60 > len(spec):
            continue
        best = None
        for ref in templates:
            ref_pitch = ref["pitch_midi_float"]
            if abs(ref_pitch - pitch) > 0.75 or ref["end"] - ref["start"] < 0.06:
                continue
            mid = (ref["start"] + ref["end"]) / 2
            if abs(mid - center) < 1.5:
                continue
            peaks = witness[bisect_left(clock, ref["start"]) : bisect_left(clock, ref["end"])]
            if (
                sum(
                    bool(f["f0"]) and f["confidence"] >= 0.4 and abs(_midi(f) - ref_pitch) <= 1
                    for f in peaks
                )
                < 3
            ):
                continue
            j = round(mid * 100) - 2
            if j < 60 or j + 60 > len(spec):
                continue
            sim = np.einsum("ij,ij->i", spec[i - 60 : i + 60], spec[j - 60 : j + 60])
            score = float(min(sim.mean(), sim[28:92].mean()))
            if score >= 0.7 and (best is None or score > best["similarity"]):
                best = {
                    "start": a,
                    "end": b,
                    "midi": ref_pitch,
                    "template_start": ref["start"],
                    "similarity": score,
                }
        if best:
            result.append(best)
    return result
