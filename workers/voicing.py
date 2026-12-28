"""Distinguish vocal presence, pitched activity and unsupported chart time."""

import math
from bisect import bisect_left

from krk_lab.melody import validate_events


def vocal_activity(signal, witness):
    """Silero speech evidence on RMVPE's clock. Never infer a note from VAD alone."""
    import numpy as np
    from faster_whisper.vad import get_vad_model

    if not len(signal):
        return np.zeros(len(witness))
    audio = np.pad(signal.astype("float32", copy=False), (0, -len(signal) % 512))
    # Adjust only the VAD input. Do not change the recorded stems or their relative gain.
    peak = float(np.percentile(np.abs(audio), 99.9))
    if 1e-4 < peak < 0.1:
        audio = audio * min(32.0, 0.25 / peak, 0.99 / float(np.max(np.abs(audio))))
    values = get_vad_model()(audio).reshape(-1)
    return np.interp([f["t"] for f in witness], np.arange(len(values)) * 0.032, values)


def _vocal_context(swift, witness, activity, signal, backing):
    """Find sustained evidence nearby, including sung vowels with weak speech scores."""
    import numpy as np
    from scipy.ndimage import maximum_filter1d, uniform_filter1d

    strength = np.array([f["confidence"] if f["f0"] else 0.0 for f in witness], dtype=float)

    def sustained(x):
        return uniform_filter1d(np.asarray(x, dtype=float), 10, mode="constant")

    speech, pitch, joint = sustained(activity), sustained(strength), sustained(strength * swift)
    # Require simultaneous speech and pitch evidence across a syllable.
    # A short speech spike over a tonal instrument must not enable either
    # route. Weak frames can still borrow support from their own phrase.
    syllable = uniform_filter1d(np.asarray(activity) * strength, 20, mode="constant")

    def nearby(values):
        return maximum_filter1d(values, 801, mode="constant")

    # A sustained vowel can have a low speech score. Require strong tracking
    # from both models and sustained speech in the same neighbourhood.
    voiced = uniform_filter1d(np.asarray(activity, dtype=float), 20, mode="constant")
    agreement = uniform_filter1d(strength * swift, 20, mode="constant")
    phrase = (nearby(syllable) >= 0.65) | ((nearby(voiced) >= 0.5) & (nearby(agreement) >= 0.85))
    anchors = phrase & (((speech >= 0.5) & (pitch >= 0.65)) | ((speech >= 0.05) & (joint >= 0.8)))
    if backing is not None:
        # An isolated, pitched vowel may have very little speech evidence.
        # A missing or muted backing track cannot be a separation witness.
        def power(x):
            blocks = np.pad(x, (0, -len(x) % 160)).reshape(-1, 160)
            return sustained(
                np.pad(
                    np.einsum("ij,ij->i", blocks, blocks), (0, max(0, len(witness) - len(blocks)))
                )[: len(witness)]
            )

        lead, accompaniment = power(signal), power(backing)
        anchors |= (
            (joint >= 0.65)
            & (pitch >= 0.8)
            & (speech >= 0.03)
            & (accompaniment > 1e-5)
            & (lead > 4 * accompaniment)
        )
    return maximum_filter1d(anchors, 301, mode="constant")


def filter_targets(
    events,
    frames,
    witness,
    signal,
    activity,
    duration,
    backing=None,
    roles=(),
    reviews=(),
    *,
    recoveries=None,
):
    """Veto automatic targets without evidence of singing in the surrounding 1.5 s."""
    import numpy as np

    if not witness:
        return events, []
    clock = [f["t"] for f in witness]
    swift = (
        np.interp(
            clock,
            [f["t"] for f in frames],
            [f["confidence"] if f["f0"] else 0 for f in frames],
            left=0.0,
            right=0.0,
        )
        if frames
        else np.zeros(len(clock))
    )
    context = _vocal_context(swift, witness, activity, signal, backing)
    from target_pitch import PitchTrack
    from target_timing import (
        pause_mask,
        recover_contours,
        segment_targets,
        split_pauses,
        unsupported_runs,
    )
    from transition_evidence import transition_scores
    from vocal_presence import acoustic, presence, vocal_regions

    context &= vocal_regions(signal, clock)
    observations = acoustic(signal, clock, activity)
    boundary = presence(signal, clock, activity, features=observations)
    track = PitchTrack(witness, frames, signal)
    transitions = transition_scores(signal, track, observations)
    pauses = pause_mask(transitions, track, boundary, reviews)
    unsupported = unsupported_runs(transitions, witness, activity)
    for review in reviews:
        for a, b in review["scored"]:
            unsupported[bisect_left(clock, a) : bisect_left(clock, b)] = False
    protected = {
        i for i in np.flatnonzero(~unsupported[:-1] & unsupported[1:]) if track.corroborated(i)
    }
    supported = np.where(unsupported, 0.0, boundary)
    timing = np.where(pauses, 0.0, supported)
    # A rising vocal onset may precede the first reliable pitch.
    attack = np.zeros(len(clock), dtype=bool)
    speech = np.asarray(activity)
    pitch = np.asarray([f["confidence"] if f["f0"] else 0 for f in witness])
    attack[2:-5] = (
        (speech[2:-5] >= 0.5)
        & (speech[2:-5] - speech[:-7] >= 0.3)
        & (swift[7:] >= 0.5)
        & (pitch[7:] >= 0.5)
    )
    times = track.times
    result, records, proposed_cuts = [], [], []
    for e in events:
        if e["method"] == "imported" or e["eligibility"] != "eligible":
            result.append(e)
            continue
        i = min(len(clock) - 1, bisect_left(clock, (e["start"] + e["end"]) / 2))
        if not context[i] or not np.any(
            boundary[bisect_left(clock, e["start"]) : bisect_left(clock, e["end"])]
        ):
            records.append({"start": e["start"], "end": e["end"], "reason": "no-vocal-context"})
            result.append(
                dict(e, eligibility="excluded", lead_status="ambiguous", reason="no-vocal-context")
            )
            continue
        if records:
            e = _reattack(e, records[-1], clock, witness, timing)
        parts, removed = split_pauses(
            e, clock, swift, witness, signal, supported, transitions, reviews, pauses
        )
        proposed_cuts.extend(dict(c) for c in removed)
        for j, part in enumerate(parts):
            if j:
                records.append(removed[j - 1])
            floor = result[-1]["end"] if result else 0.0
            if roles:
                region = next(
                    (
                        r
                        for r in roles
                        if r["role"] == "probable-lead" and r["start"] <= part["start"] < r["end"]
                    ),
                    None,
                )
                floor = max(floor, region["start"] if region else part["start"])
            # Do not override a prior acoustic decision with an edge estimate.
            for review in reviews:
                if (
                    review["reason"] != "unresolved"
                    and review["start"] < part["start"]
                    and review["end"] > floor
                ):
                    floor = min(part["start"], review["end"])
            adjusted = _align_edges(
                part, floor, clock, witness, frames, times, signal, timing, track, protected
            )
            if adjusted["end"] < part["end"] and (
                any(r["reason"] == "aperiodic" and r["start"] == part["end"] for r in reviews)
                or any(
                    a < part["end"] and b > adjusted["end"] for r in reviews for a, b in r["scored"]
                )
            ):
                adjusted = part
            if adjusted["method"] in ("game-1.0.3", "game-all-vocals", "contour-consensus"):
                adjusted = _follow_bends(adjusted, floor, clock, witness, frames, times, timing)
            if records and adjusted["start"] < records[-1]["end"]:
                records[-1]["end"] = adjusted["start"]
                if records[-1]["end"] <= records[-1]["start"]:
                    records.pop()
            if adjusted["end"] < part["end"]:
                proposed_cuts.append(
                    {"start": adjusted["end"], "end": part["end"], "reason": "unvoiced"}
                )
                if j < len(removed):
                    removed[j]["start"] = adjusted["end"]
                else:
                    records.append(
                        {"start": adjusted["end"], "end": part["end"], "reason": "unvoiced"}
                    )
            result.append(adjusted)
        if len(removed) == len(parts):
            records.append(removed[-1])
    result, records = segment_targets(
        result,
        records,
        clock,
        track,
        timing,
        transitions,
        attack,
        roles,
        reviews,
        duration,
        protected,
    )
    result = recover_contours(
        result, records, track, context, boundary, transitions, roles, reviews
    )
    validate_events(result, duration)
    if recoveries is not None:
        for cut in proposed_cuts:
            for n in result:
                a, b = max(cut["start"], n["start"]), min(cut["end"], n["end"])
                if a < b and n["eligibility"] == "eligible":
                    recoveries.append({"original": cut, "start": a, "end": b, "note_id": n["id"]})
    return result, records


def _reattack(note, cut, clock, witness, boundary):
    """A new attack can start inside the old note's model boundary."""
    if (
        note["start"] != cut["end"]
        or cut["reason"] != "unvoiced"
        or note["method"] not in ("game-1.0.3", "game-all-vocals")
    ):
        return note
    anchor = note["pitch_midi_float"]
    index = bisect_left(clock, note["start"])
    added = []
    for f in reversed(witness[max(0, index - 4) : index]):
        if (
            not boundary[bisect_left(clock, f["t"])]
            or f["t"] <= cut["start"] + 0.01
            or not f["f0"]
            or f["confidence"] < 0.4
        ):
            break
        pitch = 69 + 12 * math.log2(f["f0"] / 440)
        if abs(pitch - anchor) > 1.5:
            break
        added.append({"t": f["t"], "f0_hz": f["f0"], "target_midi": pitch})
    if not added:
        return note
    cut["end"] = max(cut["start"], round(added[-1]["t"] - 0.005, 6))
    return dict(note, start=cut["end"], curve=added[::-1] + note["curve"])


def classify_breaks(gaps, breaks, frames, witness, alternate, activity):
    """Explain a raw gap only if multiple observations rule out a stable pitch.

    Keep raw coverage and the original timestamps for auditing. Missing audio,
    partial recovery, unavailable alternate stems and detector disputes stay open.
    """
    import numpy as np

    intervals = {(r["start"], r["end"]): r for r in breaks if r["reason"] == "aperiodic"}
    reviewed = []
    for a, b in gaps:
        record = intervals.get((a, b))
        if not record or record["scored"]:
            continue
        if record["observations"] < (b - a) * 80 or record["periodicity_peak"] >= 0.6:
            continue
        primary, second = ([f for f in source if a <= f["t"] < b] for source in (frames, alternate))
        if min(len(primary), len(second)) < (b - a) * 40 or any(f["f0"] for f in primary + second):
            continue
        local = [i for i, f in enumerate(witness) if a <= f["t"] < b]
        if len(local) < (b - a) * 90 or any(witness[i]["confidence"] >= 0.2 for i in local):
            continue
        level = float(np.percentile(np.asarray(activity)[local], 90))
        if level < 0.2:
            reviewed.append(
                {
                    "start": a,
                    "end": b,
                    "reason": "unpitched",
                    "speech_p90": level,
                    "observations": record["observations"],
                    "periodicity_peak": record["periodicity_peak"],
                }
            )
    return reviewed


def scored_reviews(records, events):
    """A later voice veto must also remove the corresponding credit from the audit."""
    scored = [e for e in events if e["eligibility"] == "eligible"]
    verified = []
    for record in records:
        open_gap = record["reason"] == "unresolved"
        spans = [(record["start"], record["end"])] if open_gap else record["scored"]
        credit = [
            [max(a, e["start"]), min(b, e["end"])]
            for a, b in spans
            for e in scored
            if a < e["end"] and b > e["start"]
        ]
        reason = "measured-attack" if open_gap and credit else record["reason"]
        if open_gap and any(
            e.get("evidence") == "measured-contour"
            and e["start"] < record["end"]
            and e["end"] > record["start"]
            for e in scored
        ):
            reason = "measured-contour"
        verified.append(dict(record, scored=credit, reason=reason))
    return verified


def _edge(signal, frame, frames, times, pitch):
    """Compare a 20 ms window with the preceding 30 ms and the expected period."""
    import numpy as np

    t = frame["t"]
    k = round(16000 * t)
    if k < 640 or k + 160 > len(signal):
        return None
    x = signal[k - 160 : k + 160].astype(float)
    x -= x.mean()
    rms = np.std(x)
    ratio = rms / (np.std(signal[k - 640 : k - 160]) + 1e-7)
    lag = 16000 / (440 * 2 ** ((pitch - 69) / 12))
    lags = range(max(12, int(lag * 0.91)), min(225, int(lag * 1.09) + 1))
    strength, period = max(
        ((float(2 * x[i:] @ x[:-i] / (x[i:] @ x[i:] + x[:-i] @ x[:-i] + 1e-12)), i) for i in lags),
        default=(0.0, 0),
    )
    j = bisect_left(times, t)
    other = min(frames[max(0, j - 1) : j + 1], key=lambda f: abs(f["t"] - t), default=None)
    confidence = 0.0
    measured = None
    for f in (frame, other):
        if not f or not f["f0"] or abs(f["t"] - t) > 0.01:
            continue
        midi = 69 + 12 * math.log2(f["f0"] / 440)
        if abs(midi - pitch) <= 1.5 and f["confidence"] > confidence:
            confidence, measured = f["confidence"], midi
    if measured is None and period and strength >= 0.65:
        estimate = 69 + 12 * math.log2(16000 / period / 440)
        if abs(estimate - pitch) <= 1.5:
            measured = estimate
    return ratio, strength, confidence, measured


def _quiet_pickup(witness, i, start, pitch):
    """Recover a measured attack when confidence rises before amplitude does."""
    frame = witness[i]
    if frame["t"] < round(start - 0.02, 6) or not frame["f0"] or frame["confidence"] <= 0.2:
        return None
    following = witness[i + 1 : i + 4]
    if len(following) != 3 or frame["confidence"] >= following[1]["confidence"]:
        return None
    if not all(f["f0"] and f["confidence"] > 0.5 for f in following):
        return None
    midi = 69 + 12 * math.log2(frame["f0"] / 440)
    if abs(midi - pitch) > 1.5 or abs(12 * math.log2(following[0]["f0"] / frame["f0"])) > 1.5:
        return None
    return midi


def _released(signal, witness, i, evidence):
    """A noisy consonant can be as loud as the vowel that preceded it."""
    import numpy as np

    ratio, periodicity, confidence, _ = evidence
    if ratio < 0.4 and periodicity < 0.55 and confidence < 0.5:
        return True
    # Protect the last measured period before a rapid loss of amplitude.
    previous, current = witness[i - 1], witness[i]
    if (
        current["f0"]
        and previous["f0"]
        and current["confidence"] >= 0.3
        and previous["confidence"] >= 0.5
        and abs(12 * math.log2(current["f0"] / previous["f0"])) < 1
    ):
        return False
    if periodicity < 0.5 and confidence < 0.45:
        k = round(witness[i]["t"] * 16000)
        window = signal[k - 160 : k + 160]
        if np.std(np.diff(window)) > np.std(window):
            return True
    # A sharp drop alone could be a quiet vowel. Require sustained pitch loss.
    following = witness[i + 1 : i + 5]
    return (
        ratio < 0.18
        and periodicity < 0.78
        and len(following) == 4
        and all(not f["f0"] or f["confidence"] < 0.25 for f in following)
    )


def _align_edges(note, floor, clock, witness, frames, times, signal, boundary, track, protected):
    """Follow a soft attack backwards and reject a decaying, non-periodic release."""
    if note["method"] not in ("game-1.0.3", "game-all-vocals"):
        return note
    from target_timing import final_period

    start, end = note["start"], note["end"]
    pitch = note["pitch_midi_float"]
    if end - start >= 0.08:
        index = bisect_left(clock, end)
        for i in reversed(range(max(0, index - 8), index)):
            if clock[i] < start + 0.05 or final_period(boundary, track, i, protected):
                break
            evidence = _edge(signal, witness[i], frames, times, pitch)
            if not evidence:
                break
            _, periodicity, confidence, _ = evidence
            # Keep a decaying but still tracked vowel. Conversely a quiet echo may
            # remain periodic even after the detectors have lost the singer.
            if (
                boundary[i] > 0.15
                and witness[i]["f0"]
                and witness[i]["confidence"] >= 0.3
                and periodicity > 0.25
            ):
                break
            echo = boundary[i] <= 0.05 and confidence < 0.5
            if not echo and not _released(signal, witness, i, evidence):
                break
            end = round(clock[i] - 0.005, 6)
    curve = [p for p in note["curve"] if p["t"] < end]
    if not curve:
        return note
    attack = []
    rising = False
    pickup_size = 0
    index = bisect_left(clock, start)
    for i in reversed(range(max(0, index - 4), index)):
        if clock[i] < floor:
            break
        evidence = _edge(signal, witness[i], frames, times, pitch)
        if not evidence:
            break
        ratio, periodicity, confidence, midi = evidence
        pickup = _quiet_pickup(witness, i, note["start"], pitch)
        if boundary[i] < 0.05:
            break
        if (
            midi is not None
            and boundary[i] > 0.15
            and 0.1 < confidence < 0.5
            and note["start"] - clock[i] < 0.015
            and i + 1 < len(clock)
            and witness[i + 1]["f0"]
            and witness[i + 1]["confidence"] >= 0.45
        ):
            pickup = midi
        if pickup is not None and ratio > 0.05:
            midi = pickup
            pickup_size = len(attack) + 1
        elif (
            midi is None
            or ratio < 0.85
            or not (periodicity > 0.6 or confidence > 0.45 or (ratio > 1.5 and periodicity > 0.25))
        ):
            break
        rising |= ratio > 1.1
        attack.append({"t": clock[i], "target_midi": midi, "f0_hz": 440 * 2 ** ((midi - 69) / 12)})
        start = max(floor, round(clock[i] - 0.005, 6))
    if not rising:
        start = (
            max(floor, round(attack[pickup_size - 1]["t"] - 0.005, 6))
            if pickup_size
            else note["start"]
        )
        attack = attack[:pickup_size]
    return dict(note, start=start, end=end, curve=attack[::-1] + curve)


def _follow_bends(note, floor, clock, witness, frames, times, boundary):
    """Follow a continuous pitch change without creating a second rhythmic attack."""
    start = note["start"]
    nominal = note["pitch_midi_float"]
    curve = {p["t"]: p for p in note["curve"]}
    run = []
    for i in range(bisect_left(clock, max(floor, start - 0.02)), bisect_left(clock, note["end"])):
        frame = witness[i]
        if not frame["f0"] or frame["confidence"] < 0.25:
            run.clear()
            continue
        t = clock[i]
        pitch = 69 + 12 * math.log2(frame["f0"] / 440)
        if abs(pitch - nominal) > 5:
            run.clear()
            continue
        j = bisect_left(times, t)
        swift = min(frames[max(0, j - 1) : j + 1], key=lambda q: abs(q["t"] - t), default=None)
        agrees = bool(
            swift
            and swift["f0"]
            and abs(swift["t"] - t) < 0.01
            and abs(12 * math.log2(frame["f0"] / swift["f0"])) < 0.8
        )
        if run and (t - clock[run[-1][0]] > 0.011 or abs(pitch - run[-1][1]) > 1.4):
            run.clear()
        run.append((i, pitch, agrees))
        run = run[-3:]
        if t < start or len(run) < 3 or sum(match for _, _, match in run) < 2:
            continue
        # Work backwards from inside the bar. A rejected pickup must not
        # leave an unmeasured interval between the new start and the bar.
        for k, midi, match in reversed(run):
            at = clock[k]
            bend = abs(midi - nominal) > 1.5
            if bend and not match:
                if at < start:
                    break
                continue
            if at < start:
                if boundary[k] < 0.2 or (
                    not bend
                    and note["method"] != "contour-consensus"
                    and witness[k]["confidence"] >= witness[k + 1]["confidence"]
                ):
                    break
            elif not bend:
                continue
            point = {"t": at, "f0_hz": witness[k]["f0"], "target_midi": midi}
            if bend:
                point["bend"] = True
            curve[at] = point
    first = min(curve)
    if first < start:
        start = max(floor, round(first - 0.005, 6))
    return dict(note, start=start, curve=[curve[t] for t in sorted(curve)])
