"""GAME ONNX score transcription with independent SwiftF0 evidence on the vocal."""

from pathlib import Path
import json
import math


class Transcriber:
    def __init__(self, directory, threads=2, seed=2026):
        import onnxruntime as ort
        from swift_f0 import SwiftF0

        # The ONNX segmenter samples boundaries via RandomUniformLike.
        # Seed before creating sessions so independent workers agree on retries.
        ort.set_seed(seed)
        options = ort.SessionOptions()
        options.intra_op_num_threads = threads
        options.add_session_config_entry("session.intra_op.allow_spinning", "0")
        self.models = {
            name: ort.InferenceSession(
                str(Path(directory) / (name + ".onnx")), options, providers=["CPUExecutionProvider"]
            )
            for name in ("encoder", "segmenter", "estimator", "bd2dur")
        }
        self.swift = SwiftF0(threads=threads, spin=False)
        self.config = json.loads((Path(directory) / "config.json").read_text())
        if self.config["samplerate"] != 44100 or not self.config["loop"]:
            raise ValueError("Modelo GAME incompatível.")

    def chunk(self, samples, language):
        import numpy as np

        def run(name, **kwargs):
            return self.models[name].run(None, kwargs)

        length = len(samples) / 44100
        x, y, valid = run("encoder", waveform=samples[None], duration=np.array([length], "f"))
        initial = boundaries = np.zeros_like(valid)
        lang = np.array([self.config["languages"].get(language, 0)], dtype="int64")
        for time in (0.0, 0.25, 0.5, 0.75):
            (boundaries,) = run(
                "segmenter",
                x_seg=x,
                language=lang,
                known_boundaries=initial,
                prev_boundaries=boundaries,
                t=np.array([time], "f"),
                maskT=valid,
                threshold=np.array(0.2, "f"),
                radius=np.array(2, "int64"),
            )
        durations, mask = run("bd2dur", boundaries=boundaries, maskT=valid)
        present, scores = run(
            "estimator",
            x_est=y,
            boundaries=boundaries,
            maskT=valid,
            maskN=mask,
            threshold=np.array(0.2, "f"),
        )
        cursor = 0.0
        for duration, pitch, voiced in zip(durations[0], scores[0], present[0]):
            end = cursor + float(duration)
            if voiced and 24 <= pitch <= 100 and end > cursor:
                yield (cursor, end, float(pitch))
            cursor = end

    def transcribe(self, path, language, duration):
        import numpy as np
        from krk_lab.worker import audio_array

        samples = audio_array(path, 44100)
        notes = []
        # Keep context either side of each seam. Assign notes by midpoint.
        for start in range(0, math.ceil(duration), 16):
            left = max(0, start - 2)
            for a, b, m in self.chunk(samples[left * 44100 : (start + 18) * 44100], language):
                if start <= left + (a + b) / 2 < start + 16:
                    notes.append((round(left + a, 3), min(duration, round(left + b, 3)), m))
        contour = self.swift.detect(audio_array(path), 16000)
        t, hz, conf = contour.timestamps, contour.pitch_hz, contour.confidence
        frames = [
            {
                "t": round(float(at), 5),
                "f0": float(f) if c >= 0.5 and 60 <= f <= 1500 else None,
                "confidence": float(np.clip(c, 0, 1)),
            }
            for at, f, c in zip(t, hz, conf)
            if at <= duration
        ]
        return notes, frames


def make_chart(notes, frames, duration, roles=None, reference=None):
    """Retain model boundaries. Never bridge a silence or fold an actual octave leap."""
    import numpy as np
    from krk_lab.melody import validate_events

    t = np.array([f["t"] for f in frames])
    hz = np.array([f["f0"] or 0 for f in frames])
    midi = 69 + 12 * np.log2(np.maximum(hz, 1) / 440)
    roles = roles or []
    if reference:
        notes = [(n["start"], n["end"], n["midi"]) for n in reference]
    events, unresolved = [], []
    for a, b, p in notes:
        a = max(a, events[-1]["end"] if events else 0)
        b = min(b, duration)
        if b - a < 0.035:
            continue
        if roles:
            overlaps = [(max(0, min(b, r["end"]) - max(a, r["start"])), r) for r in roles]
            amount, region = max(overlaps, key=lambda pair: pair[0])
            if amount < (b - a) * 0.5 or region["role"] != "probable-lead":
                continue
            a, b = max(a, region["start"]), min(b, region["end"])
        inside = (t >= a) & (t < b)
        voiced = inside & (hz > 0)
        agreement = float(np.mean(np.abs(midi[voiced] - p) <= 1)) if voiced.any() else 0
        ratio = float(voiced.sum() / max(1, inside.sum()))
        supported = agreement >= 0.5 and ratio >= 0.35
        if not voiced.any():
            unresolved.append(dict(start=a, end=b, reason="no-voicing"))
            continue
        if not supported:
            unresolved.append(dict(start=a, end=b, reason="pitch-conflict"))
        # Preserve tuning and bends. Reject frames outside the musical event.
        nominal = (
            float(p)
            if reference
            else float(np.median(midi[voiced & (np.abs(midi - p) <= 1)]))
            if supported
            else float(p)
        )
        curve = []
        pitches = midi[voiced]
        for i, (at, f) in enumerate(zip(t[voiced], hz[voiced])):
            point = {"t": float(at), "f0_hz": float(f)}
            nearby = pitches[max(0, i - 1) : i + 2]
            target = float(np.median(nearby))
            if not reference and abs(target - nominal) <= 1.5 and abs(pitches[i] - target) <= 0.6:
                point["target_midi"] = target
            curve.append(point)
        events.append(
            dict(
                id=f"n-{len(events)}",
                contract="krk.melody/v1",
                schema="krk.melody/v1",
                source="lead-vocal-candidate",
                method="imported" if reference else "game-1.0.3",
                start=a,
                end=b,
                pitch_midi_float=nominal,
                pitch_hz_median=440 * 2 ** ((nominal - 69) / 12),
                lead_status="probable",
                eligibility="eligible" if supported else "preview-only",
                reason=None if supported else "pitch-conflict",
                voiced_ratio=ratio,
                confidence={"swift_agreement": agreement},
                curve=curve,
            )
        )
    validate_events(events, duration)
    return events, unresolved


def periodic_pitch(window, rate=16000):
    """First strong peak of the normalized square difference function."""
    import numpy as np

    x = window.astype("float64") - window.mean()
    if np.mean(x * x) < 1e-6:
        return
    corr = np.correlate(x, x, "full")[len(x) - 1 : len(x) + rate // 65]
    energy = np.r_[0.0, np.cumsum(x * x)]
    lag = np.arange(len(corr))
    strength = 2 * corr / np.maximum(1e-10, energy[-1] - energy[lag] + energy[len(x) - lag])
    peaks = np.where((strength[1:-1] > strength[:-2]) & (strength[1:-1] >= strength[2:]))[0] + 1
    peaks = peaks[peaks >= rate / 1200]
    if len(peaks):
        selected = peaks[strength[peaks] >= max(0.80, 0.94 * max(strength[peaks]))]
        if len(selected):
            k = selected[0]
            a, b, c = strength[k - 1 : k + 2]
            return rate / (k + 0.5 * (a - c) / (a - 2 * b + c))


def repair_contours(events, frames, roles, signal, duration):
    """Recover stable runs only where SwiftF0 and waveform periodicity agree.

    No constant-pitch extension into silent frames. Never replace eligible
    events, infer a different octave, or insert an event outside a lead region.
    """
    import numpy as np
    from bisect import bisect_left

    times = [f["t"] for f in frames]
    accepted = [e for e in events if e["eligibility"] == "eligible"]
    repairs = []
    for role in roles:
        if role["role"] != "probable-lead":
            continue
        left = role["start"]
        for note in [*accepted, dict(start=role["end"], end=role["end"])]:
            if note["end"] <= left:
                continue
            right = min(note["start"], role["end"])
            if right - left >= 0.08:
                run = []

                def emit():
                    if len(run) < 5:
                        return
                    first, last = run[0][0], run[-1][0]
                    a, b = max(left, first - 0.008), min(duration, right, last + 0.008)
                    p = round(float(np.median([m for _, m in run])))
                    if b - a >= 0.075 and 24 <= p <= 100:
                        repairs.append((a, b, p))

                for f in frames[bisect_left(times, left) : bisect_left(times, right)]:
                    t, hz = f["t"], f["f0"]
                    center = round(t * 16000)
                    estimate = (
                        periodic_pitch(signal[center - 400 : center + 400])
                        if (hz and f["confidence"] >= 0.65 and 400 <= center <= len(signal) - 400)
                        else None
                    )
                    if not estimate or abs(12 * math.log2(estimate / hz)) > 0.55:
                        emit()
                        run = []
                        continue
                    midi = 69 + 12 * math.log2(hz / 440)
                    if run and (
                        t - run[-1][0] > 0.021 or abs(midi - np.median([m for _, m in run])) > 1.15
                    ):
                        emit()
                        run = []
                    run.append((t, midi))
                emit()
            left = max(left, note["end"])
            if left >= role["end"]:
                break
    recovered, _ = make_chart(sorted(repairs), frames, duration, roles)
    for e in recovered:
        if e["eligibility"] != "eligible":
            continue
        e.update(id="periodic-" + e["id"], method="swift-periodicity")
        events[:] = [old for old in events if old["end"] <= e["start"] or old["start"] >= e["end"]]
        events.append(e)
    events.sort(key=lambda e: e["start"])
