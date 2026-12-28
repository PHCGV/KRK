"""Shared event-grid estimators used in the offline benchmark and by Studio."""

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Event:
    a: int
    b: int
    m: int
    line: tuple = ("line",)
    confidence: float = 1.0
    recovered: bool = False

    @property
    def d(self):
        return self.b - self.a


def blocks(chart, gap):
    block = []
    for n in chart:
        if block and (
            not n
            or n.a - block[-1].b > gap
            or not set(n.line).intersection(block[-1].line)
        ):
            yield block
            block = []
        if n:
            block.append(n)
    if block:
        yield block


def smooth(x, i, r, median):
    c = (x[i].a + x[i].b) / 2
    pairs = sorted((n.m, max(0, min(c + r, n.b) - max(c - r, n.a))) for n in x)
    total = sum(w for _, w in pairs)
    if not median:
        return int(np.floor(sum(m * w for m, w in pairs) / total + 0.5))
    acc = 0
    for m, w in pairs:
        acc += w
        if acc >= total / 2:
            return m


def segment(x, scale, duration):
    # Exact event-grid segmentation. Cost in ms * squared semitones.
    best = [0]
    parents = []
    for j, n in enumerate(x):
        candidates = []
        w = u = v = 0
        for i in range(j, -1, -1):
            e = x[i]
            w += e.d
            u += e.d * e.m
            v += e.d * e.m**2
            m = int(np.floor(u / w + 0.5))
            cost = v - 2 * m * u + m * m * w
            penalty = (48 if duration else 70) * scale
            if duration:
                penalty += 1.6 * max(0, 140 * scale - w)
            candidates.append((best[i] + cost + penalty, i, m))
        value, i, m = min(candidates)
        best.append(value)
        parents.append((i, m))
    labels = []
    j = len(x)
    while j:
        i, m = parents[j - 1]
        labels.extend([m] * (j - i))
        j = i
    return labels[::-1]


def hybrid(x, scale):
    y = [n.m for n in x]
    votes = [
        labels(x, method, scale) for method in ("median", "hysteresis", "duration")
    ]
    # Simultaneous proposals on the original sequence. No recursive smoothing.
    for i, e in enumerate(x):
        if e.recovered and e.d <= 60 * scale and e.confidence < 0.5:
            y[i] = None
            continue
        if not 0 < i < len(x) - 1:
            continue
        l, r = x[i - 1], x[i + 1]
        if not (
            l.m == r.m
            and abs(e.m - l.m) == 1
            and e.d <= 120 * scale
            and max(e.a - l.b, r.a - e.b) <= 60 * scale
            and l.d + r.d >= 1.5 * e.d
        ):
            continue
        # Veto an oscillating sequence, including overlapping ABA windows.
        if (i >= 2 and x[i - 2].m == e.m) or (i + 2 < len(x) and x[i + 2].m == e.m):
            continue
        candidate = int(
            np.floor((l.d * l.m + e.d * e.m + r.d * r.m) / (l.d + e.d + r.d) + 0.5)
        )
        if sum(vote[i] == candidate for vote in votes) >= 2:
            y[i] = candidate
    return y


def labels(x, method, scale):
    if method in ("original", "join"):
        return [n.m for n in x]
    if method in ("mean", "median"):
        return [smooth(x, i, 180 * scale, method == "median") for i in range(len(x))]
    if method == "multiscale":
        return [
            sorted(smooth(x, i, r * scale, True) for r in (90, 180, 300))[1]
            for i in range(len(x))
        ]
    if method == "hysteresis":
        y = [x[0].m]
        for i, n in enumerate(x[1:], 1):
            # Accumulate dwell of consecutive observations of the same pitch.
            dwell = n.d
            for following in x[i + 1 :]:
                if following.m != n.m:
                    break
                dwell += following.d
            y.append(y[-1] if abs(n.m - y[-1]) == 1 and dwell < 120 * scale else n.m)
        return y
    if method in ("change", "duration"):
        return segment(x, scale, method == "duration")
    if method == "hybrid":
        return hybrid(x, scale)
    raise ValueError(method)


def periodicity(signal, note):
    """YIN cumulative mean normalized difference, fixed support, no pitch prior."""
    results = []
    for ms in range(note.a + 20, note.b - 19, 10):
        buf = signal[(ms - 20) * 16 : (ms + 20) * 16]
        if len(buf) != 640 or np.std(buf) < 0.001:
            continue
        x = buf[:400]
        energy = np.r_[0.0, np.cumsum(buf**2)]
        diff = (
            np.dot(x, x)
            + energy[400:]
            - energy[:241]
            - 2 * np.correlate(buf, x, "valid")
        )
        cmnd = diff[1:] * np.arange(1, 241) / (np.cumsum(diff[1:]) + 1e-12)
        for j in range(15, 238):
            if cmnd[j] < 0.18 and cmnd[j - 1] >= cmnd[j] < cmnd[j + 1]:
                delta = (
                    0.5
                    * (cmnd[j - 1] - cmnd[j + 1])
                    / (cmnd[j - 1] + cmnd[j + 1] - 2 * cmnd[j])
                )
                results.append(float(69 + 12 * np.log2(16000 / (j + 1 + delta) / 440)))
                break
    return results
