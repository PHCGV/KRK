"""Singable vocal activity on a 10 ms clock, independent of note and pitch tracks."""

import hashlib
from functools import lru_cache
from io import BytesIO
from pathlib import Path

import numpy as np
from scipy.ndimage import maximum_filter1d, uniform_filter1d

OFFSETS = (0, -1, 1, -3, 3, -6, 6)
MODEL_HASH = "9f041188316254c0e41c6e0016b8ca3a65a4e108173c6ad118a4e1d2f26e43c3"


@lru_cache(maxsize=1)
def _model():
    payload = Path(__file__).with_suffix(".npz").read_bytes()
    if hashlib.sha256(payload).hexdigest() != MODEL_HASH:
        raise ValueError("Modelo de presença vocal incompatível.")
    with np.load(BytesIO(payload), allow_pickle=False) as archive:
        return dict(archive)


def acoustic(signal, clock, activity):
    """Measure 40 ms of centered audio per hop, in memory-bounded batches."""
    centers = np.rint(np.asarray(clock) * 16000).astype(int)
    padded = np.pad(signal, (320, 320 + max(0, int(centers.max()) - len(signal))))
    windows = np.lib.stride_tricks.sliding_window_view(padded, 640)
    rows = []
    for start in range(0, len(clock), 512):
        x = windows[centers[start : start + 512]].astype(float)
        x -= x.mean(axis=1, keepdims=True)
        e = np.c_[np.zeros(len(x)), np.cumsum(x * x, axis=1)]
        spec = np.fft.rfft(x, n=1280)
        lags = np.arange(18, 235)
        ac = np.fft.irfft(abs(spec) ** 2)[:, lags]
        corr = 2 * ac / (1e-10 + e[:, 640 - lags] + e[:, [-1]] - e[:, lags])
        p = abs(np.fft.rfft(x * np.hanning(640))) ** 2
        bands = np.stack(
            [
                p[:, a:b].sum(axis=1)
                for a, b in [(2, 20), (20, 60), (60, 120), (120, 240), (240, 321)]
            ],
            1,
        )
        level = np.sqrt(p.sum(1) + 1.0e-10)
        concentration = np.log((p.max(1) + 1e-10) / (level**2))
        bank = np.log((bands + 1e-10) / (level[:, None] ** 2)).clip(-14, 0)
        rms = np.sqrt((e[:, 480] - e[:, 160]) / 320 + 1e-12)
        peak = corr.max(axis=1)
        # ratio of low and high frequency periodic energy and AM
        sub = x.reshape(len(x), 4, 160)
        env = np.sqrt(np.mean(sub**2, axis=2) + 1.0e-12)
        contrast = np.log(env / (np.mean(env, axis=1, keepdims=True) + 1e-12)).clip(-6, 6)
        diff = np.diff(x, axis=1)
        zcr = (x[:, 1:] * x[:, :-1] < 0).mean(axis=1)
        pitch_lag = np.argmax(corr, axis=1) + 18
        edge = np.sqrt(np.mean(diff**2, axis=1) + 1e-12)
        r = np.sqrt(np.mean(x * x, axis=1) + 1e-12)
        tilt = np.log(edge / r).clip(-5, 2)
        freq = np.fft.rfft(x, axis=1)
        freq[:, :3] = 0
        freq[:, 50:] = 0
        tone = np.fft.irfft(freq, axis=1)
        energy = np.c_[np.zeros(len(x)), np.cumsum(tone * tone, axis=1)]
        ac2 = np.fft.irfft(abs(np.fft.rfft(tone, n=1280)) ** 2)[:, lags]
        narrow = 2 * ac2 / (1e-10 + energy[:, 640 - lags] + energy[:, [-1]] - energy[:, lags])
        rows.append(
            np.c_[
                rms,
                peak,
                corr.min(axis=1),
                concentration,
                bank,
                contrast,
                zcr,
                tilt,
                narrow.max(1),
                pitch_lag / 160,
            ]
        )
    values = np.vstack(rows)
    rms = values[:, 0]
    local = maximum_filter1d(rms, 81)
    phrase = np.sqrt(np.maximum(1e-12, uniform_filter1d(rms**2, 301)))
    return np.c_[
        activity, np.log(rms / local).clip(-6, 0), np.log(rms / phrase).clip(-6, 6), values[:, 1:]
    ]


def design(a, offsets):
    return np.hstack([a[(np.arange(len(a)) + i).clip(0, len(a) - 1)] for i in offsets])


def presence(signal, clock, activity, *, features=None):
    """Predict an activity score from waveform and speech only. Never infer MIDI."""
    if not len(clock):
        return np.empty(0)
    model = _model()
    if features is None:
        features = acoustic(signal, clock, activity)
    h = (design(features, OFFSETS) - model["mean"]) / model["scale"]
    for i in range(2):
        h = np.maximum(0, h @ model[f"w{i}"] + model[f"b{i}"])
    logits = (h @ model["w2"] + model["b2"]).ravel()
    score = 1 / (1 + np.exp(-np.clip(logits, -40, 40)))
    # Silence has no pitch, even when model windows contain adjacent vowels.
    centers = np.rint(np.asarray(clock) * 16000).astype(int)
    power = np.r_[0.0, np.cumsum(np.square(signal, dtype=float))]
    energy = (
        power[(centers + 160).clip(0, len(signal))] - power[(centers - 160).clip(0, len(signal))]
    )
    return np.where(energy > 320e-12, score, 0.0)


def texture(signal):
    # centered 40 millisecond tapers; density and floor, insensitive to gain
    samples = np.lib.stride_tricks.sliding_window_view(signal, 640)[::320]
    power = abs(np.fft.rfft(samples * np.hanning(640)))[:, 2:] ** 2
    p = power / (power.sum(1, keepdims=True) + 1.0e-12)
    level = np.log(power.sum(1) + 1e-12)
    entropy = -(p * np.log(p + 1e-12)).sum(1)
    concentration = np.sort(p)[:, -5:].sum(1)
    delta = abs(np.diff(np.sqrt(p), axis=0)).sum(1)
    return np.r_[
        np.quantile(level - level.max(), [0.1, 0.25, 0.5, 0.75]),
        np.quantile(entropy, [0.1, 0.25, 0.5, 0.75, 0.9]),
        np.quantile(concentration, [0.1, 0.5, 0.9]),
        np.quantile(delta, [0.1, 0.5, 0.9]),
    ]


def vocal_regions(signal, clock):
    """Reject a sustained accompaniment only if every overlapping window agrees."""
    if len(signal) < 6 * 16000:
        return np.ones(len(clock), dtype=bool)
    model = _model()
    width = min(12 * 16000, len(signal))
    last = len(signal) - width
    starts = sorted(set(range(0, last, width // 2)) | {last})
    keep = np.zeros(len(clock), dtype=bool)
    times = np.asarray(clock) * 16000
    for a in starts:
        x = texture(signal[a : a + width])
        logit = ((x - model["stem_mean"]) / model["stem_scale"]) @ model["stem_weights"] + model[
            "stem_bias"
        ]
        # Conservative veto at odds below 1:99. Positive evidence wins overlaps.
        if logit >= -np.log(99.0):
            keep[np.searchsorted(times, a) : np.searchsorted(times, a + width, side="right")] = True
    return keep
