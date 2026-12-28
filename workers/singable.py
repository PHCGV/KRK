"""Studio 2.17: validate missing pitch before decoding, group only the visual targets."""

from bisect import bisect_left

import numpy as np
from discrete import attack
from melodic_rules import Event, blocks, hybrid, labels, periodicity
from phrase import reconstruct


def verified_frames(frames, witness):
    result = {}
    clock = [p["t"] for p in witness]
    if not clock:
        return result
    for f in frames:
        if not f.get("f0") or f["confidence"] < 0.8:
            continue
        i = bisect_left(clock, f["t"])
        g = min(witness[max(0, i - 1) : i + 1], key=lambda p: abs(p["t"] - f["t"]))
        if not g.get("f0") or g["confidence"] < 0.65 or abs(g["t"] - f["t"]) > 0.006:
            continue
        if abs(12 * np.log2(f["f0"] / g["f0"])) <= 0.5:
            result[round(f["t"] * 1000)] = float(
                69 + 6 * np.log2(f["f0"] * g["f0"] / 440**2)
            )
    return result


def restore(e, signal, evidence, report):
    if e["eligibility"] != "eligible" or signal is None:
        return e
    groups = []
    nominal = e["pitch_midi_float"]
    for i, p in enumerate(e["curve"]):
        ms = round(p["t"] * 1000)
        pitch = evidence.get(ms)
        if "target_midi" in p or pitch is None or not 1.5 < abs(pitch - nominal) <= 7:
            continue
        if (
            not groups
            or ms - groups[-1][-1][1] > 25
            or abs(pitch - groups[-1][-1][2]) > 1.95
        ):
            groups.append([])
        groups[-1].append((i, ms, pitch))
    curve = e["curve"][:]
    for group in groups:
        if len(group) < 3:
            continue
        a, b = group[0][1], group[-1][1] + 16
        center = float(np.median([y for _, _, y in group]))
        # Reject octave confusions and unstable jumps without waveform support.
        yin = periodicity(
            signal, Event(a, min(b, round(e["end"] * 1000)), round(center))
        )
        if sum(abs(y - center) < 0.85 for y in yin) < 2:
            continue
        for i, _, y in group:
            curve[i] = dict(curve[i], target_midi=y, verified_pitch=True)
        report.append(
            {
                "event": e["id"],
                "start_ms": a,
                "frames": len(group),
                "median": center,
                "nominal": nominal,
            }
        )
    return dict(e, curve=curve)


def simplify(notes, rows, signal=None):
    chart = []
    lookup = {}
    for n in notes:
        if n["eligibility"] != "eligible":
            chart.append(None)
            continue
        lines = tuple(
            r["id"]
            for r in rows
            if r.get("start") is not None
            and r.get("end") is not None
            and r["start"] < n["end"]
            and n["start"] < r["end"]
        )
        e = Event(
            round(n["start"] * 1000),
            round(n["end"] * 1000),
            n["midi"],
            lines,
            n.get("confidence", {}).get("swift_agreement", 1),
            n.get("method") == "contour-consensus",
        )
        chart.append(e)
        lookup[e] = n
    for group in blocks(chart, 120):
        proposals = hybrid(group, 1)
        scales = labels(group, "multiscale", 1)
        prev = None
        for i, (e, m) in enumerate(zip(group, proposals, strict=True)):
            n = lookup[e]
            if m is None:
                n.update(
                    eligibility="preview-only",
                    reason="weak-micro-recovery",
                    techniques=[],
                )
                prev = None
                continue
            if m != e.m:
                # A local return must agree with the larger context. A rejected
                # neighbour cannot become part of an ornament.
                if (
                    scales[i] != m
                    or proposals[i - 1] != m
                    or proposals[i + 1] != m
                    or any(q.get("verified_pitch") for q in n["curve"])
                ):
                    m = e.m
                else:
                    n.update(
                        original_midi=e.m,
                        midi=m,
                        pitch_midi_float=float(m),
                        pitch_hz_median=440 * 2 ** ((m - 69) / 12),
                        techniques=[],
                    )
            joined = prev is not None and prev["midi"] == m
            n.update(
                bar_id=prev["bar_id"] if joined else n["id"],
                attack=not joined,
                continuation=joined,
            )
            if joined:
                if attack(signal, n["start"]):
                    n["reattack"] = True
                n["techniques"] = [
                    c
                    for c in n["techniques"]
                    if c["kind"] not in ("accent", "scoop", "melisma", "up", "down")
                ]
            prev = n
    return notes


def build_bars(events, signal, rows, frames, witness):
    verified = verified_frames(frames, witness)
    repairs = []
    restored = [restore(e, signal, verified, repairs) for e in events]
    notes = simplify(reconstruct(restored, signal, rows), rows, signal)
    eligible = [e for e in notes if e["eligibility"] == "eligible"]
    return notes, {
        "repairs": repairs,
        "bars": len({e["bar_id"] for e in eligible}),
        "alternative_targets": sum("original_midi" in n for n in eligible),
        "reviewed": sum(n.get("reason") == "weak-micro-recovery" for n in notes),
    }
