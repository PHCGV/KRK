"""Decode a monophonic score inside already accepted vocal intervals only."""

import numpy as np

RATE = 16000


def contour(note):
    return np.array(
        [
            p.get("target_midi", 69 + 12 * np.log2(p["f0_hz"] / 440))
            for p in note["curve"]
        ]
    )


def tuning(events):
    centers = [
        np.median(contour(n))
        for n in events
        if n["eligibility"] == "eligible" and n["end"] - n["start"] >= 0.18
    ]
    if len(centers) < 12:
        return 0.0
    mean = np.mean(np.exp(2j * np.pi * np.array(centers)))
    return float(np.angle(mean) / (2 * np.pi)) if abs(mean) > 0.5 else 0.0


def spectral(signal, times, states):
    """Harmonic support from centered Hann windows. No delay or new voicing."""
    score = np.zeros((len(times), len(states)))
    if signal is None:
        return score
    frequencies = 440 * 2 ** ((states - 69) / 12)
    bins = (
        np.rint(frequencies[:, None] * np.arange(1, 5) * 4096 / RATE)
        .astype(int)
        .clip(0, 2048)
    )
    for ms in (40, 80, 160):
        width = 16 * ms
        centers = np.rint(times * RATE).astype(int)
        valid = np.flatnonzero(
            (centers >= width // 2) & (centers + width // 2 <= len(signal))
        )
        for k in range(0, len(valid), 128):
            ix = valid[k : k + 128]
            x = signal[centers[ix, None] + np.arange(width) - width // 2] * np.hanning(
                width
            )
            power = np.abs(np.fft.rfft(x, 4096))
            peaks = power[:, bins] @ np.array([0.48, 0.26, 0.16, 0.10])
            score[ix] += peaks / (peaks.max(axis=1, keepdims=True) + 1e-8) / 3
    return score


def decode(times, y, signal, offset):
    """Explicit-duration Viterbi, capped at 2 s per run, joining equal neighbors."""
    y = y - offset
    middle = np.median(y)
    y = np.clip(y, middle - 6, middle + 6)
    states = np.arange(round(min(y)), round(max(y)) + 1)
    if len(states) == 1:
        return [(0, len(y), int(states[0]))]
    # Reject sub-semitone drift and isolated outliers before duration decoding.
    # Existing note boundaries already protect short notes and repeated attacks.
    if (
        times[-1] - times[0] < 0.25
        or np.percentile(y, 90) - np.percentile(y, 10) < 0.85
    ):
        return [(0, len(y), int(round(middle)))]
    errors = np.minimum(abs(y[:, None] - states), 2.5) - 0.24 * spectral(
        signal, times, states + offset
    )
    cost = np.vstack([np.zeros(len(states)), errors.cumsum(axis=0)])
    best = np.zeros(len(y) + 1)
    parent = []
    for j in range(1, len(y) + 1):
        starts = np.arange(max(0, j - 200), j)
        seconds = times[j - 1] - times[starts] + 0.01
        prior = best[starts] + (starts > 0) * 10 + np.maximum(0, 0.17 - seconds) * 125
        values = cost[j] - cost[starts] + prior[:, None]
        i, n = divmod(int(values.argmin()), len(states))
        parent.append((int(starts[i]), j, int(states[n])))
        best[j] = values[i, n]
    result = []
    j = len(y)
    while j:
        i, end, midi = parent[j - 1]
        if result and result[-1][2] == midi:
            end = result.pop()[1]
        result.append((i, end, midi))
        j = i
    return result[::-1]


def energy(signal, t):
    if signal is None:
        return 0.0
    i = round(t * RATE)
    part = signal[max(0, i - 240) : i + 240]
    return float(np.sqrt(np.mean(part**2))) if len(part) else 0.0


def attack(signal, t):
    before = energy(signal, t - 0.03)
    after = energy(signal, t + 0.03)
    return after > 0.009 and after > 2.2 * before


def add(n, kind, start, end, **data):
    n["techniques"].append(dict(kind=kind, start=start, end=end, **data))


def describe(n, prev, signal, tokens):
    start, end = n["start"], n["end"]
    length = end - start
    y = contour(n) - n["midi"] - n["tuning"]
    times = np.array([p["t"] for p in n["curve"]])
    if prev and start - prev["end"] > 0.55 and prev.get("midi") is not None:
        add(n, "breath", start - 0.45, start)
    if length < 0.09 or len(y) < 4:
        return
    if (
        prev
        and "midi" in prev
        and start - prev["end"] < 0.025
        and prev["midi"] != n["midi"]
        and length >= 0.13
        and prev["end"] - prev["start"] >= 0.13
        and not attack(signal, start)
    ):
        if any(
            a < start - 0.09 and b > start + 0.09 and single for a, b, single in tokens
        ):
            add(n, "melisma", start, end)
    if length >= 0.45 and np.max(np.diff(times)) < 0.055:
        t = np.arange(times[0], times[-1], 0.01)
        x = np.interp(t, times, y)
        x -= np.mean(x)
        power = abs(np.fft.rfft(x * np.hanning(len(x)), 512)) ** 2
        band = power[19:42]
        if (
            0.12 < np.std(x) < 0.67
            and band.sum() > 0.68 * power.sum()
            and len(x) * (19 + band.argmax()) / 512 >= 2.5
        ):
            add(n, "vibrato", start, end)
        elif length >= 0.75 and np.mean(abs(y) < 0.55) > 0.88:
            add(n, "hold", start, end)
    if length >= 0.2 and not any(c["kind"] == "vibrato" for c in n["techniques"]):
        for side in ("in", "out"):
            mask = times <= start + 0.16 if side == "in" else times >= end - 0.16
            seq = y[mask]
            if len(seq) < 5:
                continue
            delta = np.median(seq[-2:]) - np.median(seq[:2])
            if (
                abs(delta) < 0.72
                or np.mean(np.diff(seq) * np.sign(delta) >= -0.07) < 0.77
            ):
                continue
            if side == "out":
                if delta < 0 and abs(seq[0]) < 0.55:
                    add(n, "fall", end - 0.16, end)
            elif abs(seq[-1]) < 0.55:
                connected = (
                    prev
                    and "midi" in prev
                    and start - prev["end"] < 0.05
                    and (n["midi"] - prev["midi"]) * delta > 0
                )
                if connected or delta > 0:
                    add(
                        n,
                        ("up" if delta > 0 else "down") if connected else "scoop",
                        start,
                        start + 0.16,
                    )
        if attack(signal, start) and energy(signal, start + 0.03) > 1.65 * max(
            0.01, energy(signal, start + 0.14)
        ):
            add(n, "accent", start, start + 0.16)


def reconstruct(events, signal, rows):
    tokens = [
        (q["start"], q["end"], len(q.get("reading") or q["surface"]) == 1)
        for r in rows
        for q in r.get("tokens", [])
        if q.get("start") is not None and q.get("end") is not None
    ]
    offset = tuning(events)
    out = []
    for e in events:
        if e["eligibility"] != "eligible" or not e["curve"]:
            out.append(e)
            continue
        times = np.array([p["t"] for p in e["curve"]])
        for i, j, m in decode(times, contour(e), signal, offset):
            start = e["start"] if not i else float(times[i])
            end = e["end"] if j == len(times) else float(times[j])
            n = dict(
                e,
                id=f"{e['id']}-{i}",
                start=start,
                end=end,
                midi=m,
                tuning=offset,
                curve=e["curve"][i:j],
                techniques=[],
                pitch_midi_float=m + offset,
                pitch_hz_median=440 * 2 ** ((m + offset - 69) / 12),
            )
            prev = out[-1] if out else None
            separate = attack(signal, start) or any(
                abs(a - start) < 0.035 for a, _, _ in tokens
            )
            if (
                prev
                and prev.get("midi") == m
                and abs(prev["end"] - start) < 1e-6
                and not separate
            ):
                prev["curve"].extend(n["curve"])
                prev["end"] = end
                continue
            n["attack"] = bool(
                not prev
                or start - prev["end"] > 0.04
                or separate
                or prev.get("midi") != m
            )
            out.append(n)
    index = 0
    for i, n in enumerate(out):
        if "midi" not in n:
            continue
        describe(n, out[i - 1] if i else None, signal, tokens)
        for cue in n["techniques"]:
            if cue["kind"] != "breath":
                cue["id"] = index
                index += 1
    return out
