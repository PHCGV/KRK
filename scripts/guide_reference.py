"""Extract tentative notes of an octave-doubled synth lead, without a KRK map."""

import argparse
import json
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

RATE = 16000


def load(path):
    x, r = sf.read(path, always_2d=True)
    return resample_poly(x.mean(axis=1), RATE, r)


def chroma(x):
    f = np.abs(
        np.fft.rfft(
            np.lib.stride_tricks.sliding_window_view(x, 3200)[::640] * np.hanning(3200),
            4096,
        )
    )[:, 15:400]
    m = np.round(69 + 12 * np.log2(np.arange(15, 400) * RATE / 4096 / 440)).astype(int)
    z = ((f**1.5) @ np.eye(12)[m % 12]) ** 0.5
    z -= z.mean(0)
    return z / (np.linalg.norm(z, axis=1, keepdims=True) + 1e-7)


def align(guide, backing):
    G, A = chroma(guide), chroma(backing)
    anchors = []
    for i in range(100, min(len(A), len(G)) - 300, 250):
        q = np.array(
            [
                [
                    np.sum(np.roll(G[i + d : i + 200 + d], j, axis=1) * A[i : i + 200])
                    / 200
                    for d in range(-80, 81)
                ]
                for j in range(12)
            ]
        )
        j, d = np.unravel_index(q.argmax(), q.shape)
        anchors.append(
            {
                "time": i / 25,
                "key": int((j + 6) % 12 - 6),
                "delay": (int(d) - 80) / 25,
                "correlation": float(q.max()),
            }
        )
    if not anchors:
        raise ValueError("Insufficient accompaniment")
    key = int(np.median([a["key"] for a in anchors]))
    delay = float(np.median([a["delay"] for a in anchors]))
    if sum(
        a["key"] == key and abs(a["delay"] - delay) < 0.08 and a["correlation"] > 0.3
        for a in anchors
    ) < 0.8 * len(anchors):
        raise ValueError("Variable tempo or key: review anchors before comparing")
    return anchors, key, delay


def extract(guide, key, delay):
    # The synthetic melody is doubled one octave above the vocal register.
    notes = np.arange(53, 79)
    bins = np.rint(
        440 * 2 ** ((notes[:, None] - 69) / 12) * np.array([2, 4, 6]) * 8192 / RATE
    ).astype(int)
    windows = np.lib.stride_tricks.sliding_window_view(guide, 1600)[::320]
    frames = []
    for i in range(0, len(windows), 128):
        spec = abs(np.fft.rfft(windows[i : i + 128] * np.hanning(1600), 8192))
        peaks = np.maximum.reduce([spec[:, bins + k] for k in (-1, 0, 1)])
        strength = np.prod(peaks, axis=2) ** (1 / 3)
        for scores in strength:
            k, m = scores.argsort()[-2:]
            frames.append(
                (
                    int(notes[m] + key),
                    float(scores[m]),
                    float(scores[m] / (scores[k] + 1e-8)),
                )
            )
    floor = np.percentile([p for _, p, _ in frames], 50)
    result = []
    for i, (m, p, r) in enumerate(frames):
        t = round(0.04 + i * 0.02 - delay, 4)
        if t < 0 or p <= floor or r < 1.25:
            continue
        if (
            result
            and result[-1]["pitch_midi_float"] == m
            and t - result[-1]["end"] < 0.041
        ):
            result[-1].update(end=round(t + 0.02, 4), support=result[-1]["support"] + 1)
        else:
            result.append(
                {
                    "start": t,
                    "end": round(t + 0.02, 4),
                    "pitch_midi_float": m,
                    "support": 1,
                }
            )
    return [
        dict(n, confidence=round(n["support"] * 0.02 / (n["end"] - n["start"]), 3))
        for n in result
        if n["support"] >= 5
    ]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for arg in ("guide", "backing", "output"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    g = load(args.guide)
    anchors, key, delay = align(g, load(args.backing))
    result = {
        "anchors": anchors,
        "key": key,
        "delay": delay,
        "provisional": True,
        "melody_events": extract(g, key, delay),
    }
    args.output.write_text(json.dumps(result, indent=2))
