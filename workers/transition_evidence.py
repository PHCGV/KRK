"""Evidence for the timing of attacks and releases. Never generates pitches."""

import hashlib
from functools import lru_cache
from io import BytesIO
from pathlib import Path

import numpy as np
from scipy.special import expit

DILATIONS = (1, 2, 4, 8, 1)
MODEL_HASH = "f8949091176c747a4de74afa0c949dec66f7437e5908067f5ccd4b26788d028d"


def _agreement(f, g):
    return np.where((f > 0) & (g > 0), np.exp(-abs(12 * np.log2((f + 1) / (g + 1)))), 0)


def _similarity(x, y):
    return 2 * (x * y).sum(1) / ((x * x + y * y).sum(1) + 1e-12)


def features(signal, track, acoustic):
    """Compare each 10 ms core with the preceding and following measured periods."""
    clock = np.asarray(track.clock)
    centers = np.rint(clock * 16000).astype(int)
    rm = np.array([q["f0"] or 0 for q in track.witness])
    strength = np.array([q["confidence"] if q["f0"] else 0 for q in track.witness])

    def align(values):
        if not track.times:
            return np.zeros_like(clock)
        return np.interp(clock, track.times, values, left=0, right=0)

    swift = align([q["confidence"] if q["f0"] else 0 for q in track.frames])
    sf = align([q["f0"] or 0 for q in track.frames])
    lags = np.rint(16000 / np.maximum(rm, 80)).astype(int)
    pad = np.pad(signal, (320, max(320, centers[-1] + 320 - len(signal))))
    windows = np.lib.stride_tricks.sliding_window_view(pad, 640)
    out = []
    previous = None
    for a in range(0, len(clock), 512):
        x = windows[centers[a : a + 512]].astype(float)
        x -= x.mean(1, keepdims=True)
        lag = lags[a : a + len(x), None]
        ix = np.arange(len(x))[:, None]
        k = np.arange(240, 400)
        center = x[:, k]
        prev = x[ix, k - lag]
        nxt = x[ix, k + lag]
        spec = abs(np.fft.rfft(x * np.hanning(640)))[:, 2:]
        norm = spec / np.sqrt((spec**2).sum(1, keepdims=True) + 1e-12)
        flux = np.r_[0 if previous is None else previous @ norm[0], (norm[:-1] * norm[1:]).sum(1)]
        previous = norm[-1].copy()
        out.append(
            np.c_[flux, _similarity(center, prev), _similarity(center, nxt), _similarity(prev, nxt)]
        )
    m = np.vstack(out)
    period = acoustic[:, -1] * 160
    stable = np.r_[0, _agreement(period[:-1], period[1:])]
    change = np.r_[0, _agreement(rm[:-1], rm[1:])]
    return np.c_[
        acoustic,
        m[:, 0],
        stable,
        m[:, 1:],
        strength,
        swift,
        track.periodicity,
        _agreement(rm, sf),
        change,
        _agreement(lags, period),
    ].astype("float32")


@lru_cache(maxsize=1)
def _model():
    payload = Path(__file__).with_suffix(".npz").read_bytes()
    if hashlib.sha256(payload).hexdigest() != MODEL_HASH:
        raise ValueError("Modelo de transições incompatível.")
    with np.load(BytesIO(payload), allow_pickle=False) as archive:
        return dict(archive)


def transition_scores(signal, track, acoustic):
    """Dilated convolutions see 160 ms on each side. Padding is per song."""
    model = _model()
    x = (features(signal, track, acoustic) - model["mean"]) / model["scale"]
    for j, d in enumerate(DILATIONS):
        padded = np.pad(x, ((d, d), (0, 0)))
        x = (
            sum(padded[k * d : k * d + len(x)] @ w for k, w in enumerate(model[f"w{j}"]))
            + model[f"b{j}"]
        )
        x *= expit(x)
    return expit(x @ model["out"] + model["bias"])
