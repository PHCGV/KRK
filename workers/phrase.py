"""Joint note inference. Gaps never become scorable through interpolation."""

import numpy as np
from discrete import attack, describe, spectral


def observations(e):
    # A discarded F0 can be a harmonic, not the sung pitch. Use the same
    # bounds and nominal fallback as the continuous chart.
    nominal = e["pitch_midi_float"]
    for p in e["curve"]:
        if p.get("verified_pitch"):
            yield p
            continue
        y = p.get("target_midi", nominal)
        limit = (
            6
            if e.get("method") in ("contour-consensus", "joint-phrase")
            else 5
            if p.get("bend")
            else 1.5
        )
        yield dict(p, target_midi=y if abs(y - nominal) <= limit else nominal)


def runs(curve, signal):
    """Semi-Markov path over an uninterrupted phrase, with duration in seconds."""
    t = np.array([p["t"] for p in curve])
    y = np.array([p["target_midi"] for p in curve])
    states = np.arange(round(y.min()), round(y.max()) + 1)
    if len(states) == 1:
        return [(0, len(t), int(states[0]))]
    # Use real durations: the two detectors have different sample clocks.
    weight = np.minimum(np.diff(np.r_[t, t[-1] + 0.01]), 0.02) * 100
    distance = abs(y[:, None] - states)
    loss = np.minimum(distance, 2) + 0.65 * (distance > 0.5)
    loss -= 0.14 * spectral(signal, t, states)
    cost = np.vstack([np.zeros(len(states)), (loss * weight[:, None]).cumsum(0)])
    # A rapid scale has abrupt steps between plateaus. A continuous
    # portamento crosses the same semitones without those onsets.
    step = np.r_[True, abs(np.diff(y)) > 0.7, True]
    # Require stability across the short run, not just two jumps.
    variation = np.r_[0.0, 0.0, np.abs(np.diff(y)).cumsum()]
    verified = np.r_[0, np.cumsum([bool(q.get("verified_pitch")) for q in curve])]
    best = np.zeros(len(t) + 1)
    parent = []
    for j in range(1, len(t) + 1):
        i = np.arange(max(0, j - 300), j)
        duration = t[j - 1] - t[i] + 0.01
        rapid = step[i] & step[j] & (variation[j] - variation[i + 1] < 0.45)
        minimum = np.where(rapid, 0.075, 0.14)
        # Relax duration locally only for a run carrying multiple verified frames.
        penalty = np.where(verified[j] - verified[i] >= 3, 80, 170)
        prior = best[i] + 3.4 * (i > 0) + penalty * np.maximum(0, minimum - duration)
        # Do not create a new micro-note from the first or last samples of
        # a bend. Existing isolated attacks remain representable.
        prior[(duration < 0.07 - 1e-8) & ((i > 0) | (j < len(t)))] = np.inf
        values = cost[j] - cost[i] + prior[:, None]
        k, m = divmod(int(values.argmin()), len(states))
        parent.append((int(i[k]), int(states[m])))
        best[j] = values[k, m]
    path = []
    j = len(t)
    while j:
        i, m = parent[j - 1]
        end = path.pop()[1] if path and path[-1][2] == m else j
        path.append((i, end, m))
        j = i
    return path[::-1]


def decode(group, signal):
    curve = [p for e in group for p in observations(e)]
    path = runs(curve, signal)
    # A brief scoop returning to the nominal note is a gesture, not
    # an independent attack. Keep a clean step between two plateaus.
    if len(path) > 1:
        _, j, m = path[0]
        _, end, next_m = path[1]
        if (
            curve[j]["t"] - group[0]["start"] < 0.16
            and abs(m - next_m) == 1
            and abs(curve[0]["target_midi"] - next_m) < 0.4
            and abs(group[0]["pitch_midi_float"] - next_m) < 0.4
            and abs(curve[j]["target_midi"] - curve[j - 1]["target_midi"]) < 0.5
        ):
            path[:2] = [(0, end, next_m)]
    # An alternating vibrato must not be interpreted as a repeated scale.
    if len(path) >= 3 and np.ptp([m for _, _, m in path]) <= 2:
        center = round(float(np.median([p["target_midi"] for p in curve])))
        test = dict(
            group[0],
            midi=center,
            tuning=0,
            curve=curve,
            techniques=[],
            end=group[-1]["end"],
        )
        describe(test, None, signal, [])
        if any(c["kind"] == "vibrato" for c in test["techniques"]):
            path = [(0, len(curve), center)]
    for i, j, m in path:
        a = curve[i]["t"] if i else group[0]["start"]
        b = curve[j]["t"] if j < len(curve) else group[-1]["end"]
        sources = [e for e in group if e["start"] < b and e["end"] > a]
        base = max(sources, key=lambda e: min(b, e["end"]) - max(a, e["start"]))
        yield dict(
            base,
            start=a,
            end=b,
            id=f"{group[0]['id']}-p{i}",
            midi=m,
            source_ids=[e["id"] for e in sources],
            tuning=0.0,
            curve=curve[i:j],
            pitch_midi_float=float(m),
            pitch_hz_median=440 * 2 ** ((m - 69) / 12),
            techniques=[],
            attack=True,
        )


def unstable(e):
    if e.get("method") != "contour-consensus" or e["end"] - e["start"] >= 0.12:
        return False
    if (
        e.get("confidence", {}).get("swift_agreement", 1) < 0.5
        and e.get("confidence", {}).get("rmvpe_salience", 1) < 0.65
    ):
        return True
    y = [p["target_midi"] for p in observations(e)]
    return (
        e.get("confidence", {}).get("rmvpe_salience", 0) < 0.65
        and np.ptp(y) > 1.5
        and np.std(y) > 0.55
    )


def isolated_jump(events, k):
    if not 0 < k < len(events) - 1:
        return False
    left, e, right = events[k - 1 : k + 2]
    return (
        left["eligibility"] == right["eligibility"] == "eligible"
        and max(e["start"] - left["end"], right["start"] - e["end"]) < 0.2
        and abs(left["pitch_midi_float"] - right["pitch_midi_float"]) < 1.5
        and abs(e["pitch_midi_float"] - right["pitch_midi_float"]) > 1.7
    )


def reconstruct(events, signal, rows):
    tokens = [
        (q["start"], q["end"], len(q.get("reading") or q.get("surface", "")) == 1)
        for r in rows
        for q in r.get("tokens", [])
        if q.get("start") is not None and q.get("end") is not None
    ]
    out, group = [], []
    for k, event in enumerate(events):
        ok = event["eligibility"] == "eligible"
        if ok and unstable(event) and isolated_jump(events, k):
            event = dict(event, eligibility="preview-only", reason="unstable-recovery")
            ok = False
        if group and (
            not ok
            or event["start"] - group[-1]["end"] > 1e-6
            or attack(signal, event["start"])
        ):
            out.extend(decode(group, signal))
            group = []
        if ok:
            group.append(event)
        else:
            out.append(event)
    if group:
        out.extend(decode(group, signal))
    prev = None
    index = 0
    for n in out:
        if n["eligibility"] != "eligible":
            prev = None
            continue
        if (
            prev
            and prev["midi"] == n["midi"]
            and 0 < n["start"] - prev["end"] <= 0.08
            and not attack(signal, n["start"])
        ):
            n["attack"] = False
            n["continuation"] = True
        describe(n, prev, signal, tokens)
        for cue in n["techniques"]:
            if cue["kind"] != "breath":
                cue["id"] = index
                index += 1
        prev = n
    return out


def gaps_for(events, regions):
    accepted = [e for e in events if e["eligibility"] == "eligible"]
    gaps = []
    for start, end in regions:
        pos = start
        for e in accepted:
            if e["start"] >= end:
                break
            if e["end"] <= pos:
                continue
            if e["start"] - pos >= 0.25 - 1e-9:
                gaps.append([pos, e["start"]])
            pos = max(pos, e["end"])
        if end - pos >= 0.25 - 1e-9:
            gaps.append([pos, end])
    return gaps


def recover(events, gaps, rows, frames, witness):
    """Reconsider a veto only inside lead regions with timed text and two F0 estimates."""
    from bisect import bisect_left

    out = list(events)
    audit = []
    times = [f["t"] for f in witness]
    tokens = [
        (q["start"], q["end"])
        for r in rows
        for q in r.get("tokens", [])
        if q.get("start") is not None and q.get("end") is not None
    ]
    for a, b in gaps:
        pts = []
        for f in frames:
            if not a <= f["t"] < b or not f.get("f0") or f["confidence"] < 0.65:
                continue
            k = bisect_left(times, f["t"])
            if not times:
                continue
            g = min(witness[max(k - 1, 0) : k + 1], key=lambda p: abs(p["t"] - f["t"]))
            if not g.get("f0") or g["confidence"] < 0.5 or abs(g["t"] - f["t"]) > 0.009:
                continue
            if abs(12 * np.log2(g["f0"] / f["f0"])) > 0.6:
                continue
            pts.append(
                {
                    "t": f["t"],
                    "f0_hz": f["f0"],
                    "target_midi": float(69 + 12 * np.log2(f["f0"] / 440)),
                    "salience": g["confidence"],
                }
            )
        entry = {"start": a, "end": b, "agreement_frames": len(pts), "restored": []}
        audit.append(entry)
        groups = []
        for p in pts:
            if not groups or p["t"] - groups[-1][-1]["t"] > 0.035:
                groups.append([])
            groups[-1].append(p)
        for group in groups:
            start, end = group[0]["t"], min(b, group[-1]["t"] + 0.016)
            if end - start < 0.10 or len(group) * 0.016 < 0.7 * (end - start):
                continue
            threshold = 0.8 if end - start < 0.12 else 0.65
            if np.median([p["salience"] for p in group]) < threshold:
                continue
            # A vowel tail may continue directly after the last token.
            if not any(x < end and y > start - 0.085 for x, y in tokens):
                continue
            overlap = [e for e in out if e["start"] < end and e["end"] > start]
            if any(
                e.get("reason") not in ("no-vocal-context", "pitch-conflict")
                for e in overlap
            ):
                continue
            # Preserve all rejected evidence outside the recovered interval.
            for e in overlap:
                out.remove(e)
                for tag, l, r in [("l", e["start"], start), ("r", end, e["end"])]:
                    c = [p for p in e["curve"] if l <= p["t"] < r]
                    if c:
                        out.append(dict(e, id=e["id"] + tag, start=l, end=r, curve=c))
            m = float(np.median([p["target_midi"] for p in group]))
            out.append(
                {
                    "id": f"joint-{start}",
                    "contract": "krk.melody/v1",
                    "schema": "krk.melody/v1",
                    "source": "lead-vocal-candidate",
                    "method": "joint-phrase",
                    "start": start,
                    "end": end,
                    "pitch_midi_float": m,
                    "pitch_hz_median": 440 * 2 ** ((m - 69) / 12),
                    "lead_status": "probable",
                    "eligibility": "eligible",
                    "reason": None,
                    "curve": group,
                    "voiced_ratio": min(1, len(group) * 0.016 / (end - start)),
                    "confidence": {"agreement_frames": len(group)},
                    "line_ids": [],
                }
            )
            entry["restored"].append([start, end])
        entry["status"] = (
            "partial-recovery" if entry["restored"] else "pitch-unconfirmed"
        )
    return sorted(out, key=lambda e: e["start"]), audit
