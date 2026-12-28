"""Review bounded articulation gaps after pitch recovery. Never create targets."""

import numpy as np
from melodic_rules import Event, periodicity


def _support(frames, a, b, hop, confidence):
    local = [f for f in frames if a <= f["t"] < b]
    times = [a, *(f["t"] for f in local), b]
    if len(local) * hop < 0.9 * (b - a) or max(np.diff(times)) > 1.6 * hop:
        return None
    return [f for f in local if f.get("f0") and f["confidence"] >= confidence]


def _runs(points, hop):
    runs = []
    for p in points:
        if not runs or p["t"] - runs[-1][-1]["t"] > 1.6 * hop:
            runs.append([])
        runs[-1].append(p)
    return runs


def _edge(group, a, b, prev):
    pitch = 69 + 12 * np.log2(np.array([p["f0"] for p in group]) / 440)
    if (
        prev is not None
        and group[-1]["t"] < a + 0.08
        and np.max(abs(pitch - prev)) < 0.75
    ):
        return "release"
    if (
        group[0]["t"] >= b - 0.08
        and b - group[-1]["t"] < 0.035
        and abs(pitch[-1] - pitch[0]) >= 1.5
    ):
        return "pickup"
    return None


def review_transitions(
    gaps, notes, rows, frames, witness, signal, alternate, explained
):
    """Only classify short, observed releases and pickups between timed syllables.
    A sustained observation from any source vetoes classification, even if the
    two trackers disagree. Keep the original time and evidence for audition.
    """
    if signal is None or alternate is None:
        return []
    tokens = [
        (q["start"], q["end"])
        for r in rows
        for q in r.get("tokens", [])
        if q.get("start") is not None and q.get("end") is not None
    ]
    accepted = [n for n in notes if n["eligibility"] == "eligible"]
    starts = {n["start"]: n for n in accepted}
    ends = {n["end"]: n for n in accepted}
    known = {(x["start"], x["end"]) for x in explained}
    reviewed = []
    for a, b in gaps:
        if (
            (a, b) in known
            or not 0.25 - 1e-9 <= b - a <= 0.4
            or a not in ends
            or b not in starts
        ):
            continue
        # A syllable in the middle, or missing timing for the pickup, needs review.
        pickup = min((x for x, y in tokens if x <= b < y), default=None)
        release = max((y for x, y in tokens if x <= a < y), default=a)
        if (
            pickup is None
            or pickup - release < 0.1
            or any(a < x and y < b for x, y in tokens)
        ):
            continue
        swift = _support(frames, a, b, 0.016, 0.65)
        rm = _support(witness, a, b, 0.01, 0.5)
        if swift is None or rm is None:
            continue
        # A persistent weak contour is evidence against closing a gap, even
        # when its confidence would never authorize a new scored note.
        weak = _support(witness, a, b, 0.01, 0)
        if any(len(group) * 0.01 >= (b - a) * 2 / 3 for group in _runs(weak, 0.01)):
            continue
        region = Event(round(a * 1000), round(b * 1000), 0)
        spans = [s[region.a * 16 : region.b * 16] for s in (signal, alternate)]
        if any(
            len(x) != region.d * 16 or not np.isfinite(x).all() or np.std(x) < 0.001
            for x in spans
        ):
            continue
        counts = [len(periodicity(s, region)) for s in (signal, alternate)]
        if max(counts) >= 8:
            continue
        # A short but corroborated pitch inside text can be a genuine fast note.
        # Allow a measured release or a moving pickup confined to an edge.
        # Count continuous support. Opposite edges do not form one vowel.
        edges = set()
        veto = False
        for points, hop in ((swift, 0.016), (rm, 0.01)):
            for group in _runs(points, hop):
                if len(group) * hop >= 0.08:
                    veto = True
                if len(group) * hop >= 0.05 and any(
                    x <= p["t"] < y for p in group for x, y in tokens
                ):
                    edge = _edge(group, a, b, ends[a].get("midi"))
                    if not edge:
                        veto = True
                    edges.add(edge)
        if veto or len(edges) > 1:
            continue
        reason = next(iter(edges), "brief-tone" if max(counts) >= 5 else "articulation")
        reviewed.append(
            {
                "start": a,
                "end": b,
                "reason": reason,
                "swift_ms": len(swift) * 16,
                "rmvpe_ms": len(rm) * 10,
                "yin_frames": counts,
            }
        )
    return reviewed
