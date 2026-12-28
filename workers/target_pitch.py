"""Pitch observations. This module cannot add notes or move their boundaries."""

import math
from bisect import bisect_left


class PitchTrack:
    def __init__(self, witness, frames, signal):
        self.witness = witness
        self.frames = frames
        self.signal = signal
        self.times = [f["t"] for f in frames]
        self.clock = [q["t"] for q in witness]
        self.periodicity = _pitch_periodicity(signal, witness)

    def dominant_period(self, i):
        """Independent 40 ms pitch candidate, never a vocal presence decision."""
        import numpy as np

        center = round(self.clock[i] * 16000)
        if center < 320 or center + 320 > len(self.signal):
            return None
        x = self.signal[center - 320 : center + 320].astype(float)
        x -= x.mean()
        # Normalize by the entire window. A tiny overlap with a good match
        # must not outweigh a period repeated throughout the window.
        ac = np.correlate(x, x, "full")[639:855]
        if ac[0] < 1e-9:
            return None
        peaks = np.flatnonzero((ac[25:-1] > ac[24:-2]) & (ac[25:-1] >= ac[26:])) + 25
        if not len(peaks):
            return None
        lag = peaks[ac[peaks].argmax()]
        strength = float(ac[lag] / ac[0])
        if strength < 0.18:
            return None
        left, peak, right = ac[lag - 1 : lag + 2]
        offset = 0.5 * (right - left) / (2 * peak - left - right)
        hz = 16000 / float(lag + offset)
        return 69 + 12 * math.log2(hz / 440), strength

    def competing_period(self, i, nominal):
        """A strong local tone contradicts the tracked frequency."""
        hz = self.witness[i]["f0"]
        candidate = self.dominant_period(i)
        if candidate is None:
            return False
        midi, strength = candidate

        # A louder harmonic is compatible with the same fading vowel.
        def conflicts(pitch):
            difference = abs(midi - pitch)
            return difference > 2 and abs(difference - 12) > 0.75

        return (
            strength >= 0.35
            and conflicts(nominal)
            and (not hz or conflicts(69 + 12 * math.log2(hz / 440)))
        )

    def measured_edge(self, i, direction, nominal):
        """Follow a connected slide when a tracker stalls at its edge."""
        q = self.witness[i]
        adjacent = self.witness[i - direction]
        if not adjacent["f0"] or (
            q["f0"]
            and (
                q["confidence"] - adjacent["confidence"] > 0.5
                or q["confidence"] == adjacent["confidence"]
            )
        ):
            return None
        candidate = self.dominant_period(i)
        if not candidate:
            return None
        pitch, _ = candidate
        hz = 440 * 2 ** ((pitch - 69) / 12)
        if abs(pitch - nominal) > 5 or abs(12 * math.log2(adjacent["f0"] / hz)) > 1.5:
            return None
        if q["f0"]:
            if abs(12 * math.log2(q["f0"] / hz)) > 0.75:
                return None
        elif abs(pitch - nominal) > 1.5 or adjacent["confidence"] < 0.1:
            return None
        point = {"t": q["t"], "target_midi": pitch, "f0_hz": hz}
        if abs(pitch - nominal) > 1.5:
            point["bend"] = True
        return point

    def reliable(self, i):
        if not 0 <= i < len(self.witness):
            return False
        frame = self.witness[i]
        return bool(frame["f0"] and frame["confidence"] >= 0.4)

    def ends_here(self, i):
        return not any(self.reliable(j) for j in range(i + 2, min(i + 5, len(self.clock))))

    def sustained(self, i):
        """Two consecutive measurements corroborated by the local waveform."""
        if i < 1:
            return False
        prev, now = self.witness[i - 1 : i + 1]
        return (
            prev["f0"]
            and now["f0"]
            and min(prev["confidence"], now["confidence"]) >= 0.6
            and min(self.periodicity[i - 1 : i + 1]) >= 0.4
            and abs(12 * math.log2(prev["f0"] / now["f0"])) < 1
        )

    def extension(self, i, direction, nominal):
        return _extension_point(
            i, direction, self.witness, self.frames, self.times, nominal, self.periodicity[i]
        )

    def alternate(self, i, nominal):
        """Accept a nearby SwiftF0 observation only at its measured period."""
        import numpy as np

        t = self.clock[i]
        j = bisect_left(self.times, t)
        f = min(self.frames[max(0, j - 1) : j + 1], key=lambda q: abs(q["t"] - t), default=None)
        if not f or not f["f0"] or abs(f["t"] - t) > 0.01 or f["confidence"] < 0.5:
            return None
        pitch = 69 + 12 * math.log2(f["f0"] / 440)
        if abs(pitch - nominal) > 1.5:
            return None
        center = round(t * 16000)
        lag = round(16000 / f["f0"])
        if not 1 <= lag <= 210 or center < 160 or center + 160 > len(self.signal):
            return None
        x = np.asarray(self.signal[center - 160 : center + 160], dtype=float)
        x = x - x.mean()
        a, b = x[:-lag], x[lag:]
        if 2 * (a @ b) < 0.6 * (a @ a + b @ b + 1e-12):
            return None
        return {"t": t, "target_midi": pitch, "f0_hz": f["f0"]}

    def continuation(self, i, direction, nominal):
        """Weak but continuous pitch across the edge of a syllable."""
        q = self.witness[i]
        adjacent = self.witness[i - direction]
        hz = q["f0"]
        if not hz or q["confidence"] < 0.07:
            return None
        if not adjacent["f0"]:
            return None
        if (
            q["confidence"] - adjacent["confidence"] > 0.5
            or abs(q["confidence"] - adjacent["confidence"]) < 0.001
        ):
            return None
        if self.periodicity[i] < 0.05 and q["confidence"] < 0.25:
            return None
        pitch = 69 + 12 * math.log2(hz / 440)
        diff = abs(pitch - nominal)
        if diff > 5 or abs(12 * math.log2(hz / adjacent["f0"])) > 1.8:
            return None
        point = {"t": q["t"], "target_midi": pitch, "f0_hz": hz}
        if diff > 1.5:
            if self.periodicity[i] < 0.25 and q["confidence"] < 0.4:
                return None
            point["bend"] = True
        return point

    def corroborated(self, i):
        """Both trackers and the waveform support the last period of a fading vowel."""
        q = self.witness[i]
        if not q["f0"] or self.periodicity[i] < 0.7:
            return False
        j = bisect_left(self.times, q["t"])
        return any(
            f["f0"]
            and f["confidence"] >= 0.5
            and abs(f["t"] - q["t"]) < 0.01
            and abs(12 * math.log2(f["f0"] / q["f0"])) < 0.5
            for f in self.frames[max(0, j - 1) : j + 1]
        )

    def isolated_pitch(self, i):
        """A missing Swift observation requires independent waveform support."""
        if self.periodicity[i] < 0.5:
            return None
        frame = self.witness[i]
        if not frame["f0"] or frame["confidence"] < 0.1:
            return None
        t = self.clock[i]
        j = bisect_left(self.times, t)
        # This route cannot override a competing transcription or detector.
        if any(q["f0"] and abs(q["t"] - t) < 0.01 for q in self.frames[max(j - 1, 0) : j + 1]):
            return None
        return 69 + 12 * math.log2(frame["f0"] / 440)

    def apply(self, note):
        """Fill gaps in sparse contours only inside the final interval."""
        curve = {p["t"]: p for p in note["curve"]}
        a = bisect_left(self.clock, note["start"])
        b = bisect_left(self.clock, note["end"])
        for q in self.witness[a:b]:
            if not q["f0"] or q["confidence"] < 0.2 or "target_midi" in curve.get(q["t"], {}):
                continue
            pitch = 69 + 12 * math.log2(q["f0"] / 440)
            if abs(pitch - note["pitch_midi_float"]) <= 1.5:
                curve[q["t"]] = {"t": q["t"], "f0_hz": q["f0"], "target_midi": pitch}
        # Refine only an existing target. Never move timing, change octave
        # or reinterpret a neighboring instrument as a different note.
        for i in range(a, b):
            point = curve.get(self.clock[i])
            if not point or "target_midi" not in point:
                continue
            candidate = self.dominant_period(i)
            if not candidate:
                continue
            pitch, strength = candidate
            if strength < 0.35 or not 0.25 < abs(pitch - point["target_midi"]) <= 1.25:
                continue
            limit = 5 if point.get("bend") else 1.5
            if abs(pitch - note["pitch_midi_float"]) <= limit:
                curve[self.clock[i]] = dict(
                    point, target_midi=pitch, f0_hz=440 * 2 ** ((pitch - 69) / 12)
                )
        return dict(note, curve=[curve[k] for k in sorted(curve)])


def _pitch_periodicity(signal, witness):
    """Normalized correlation at exactly the proposed period in a 40 ms window.

    Do not search for a better lag. A different periodic source must not
    corroborate a weak pitch just because it has a strong autocorrelation.
    """
    import numpy as np

    strength = np.zeros(len(witness))
    for i, frame in enumerate(witness):
        if not frame["f0"]:
            continue
        lag = round(16000 / frame["f0"])
        center = round(frame["t"] * 16000)
        if not 1 <= lag <= 210 or center < 320 or center + 320 > len(signal):
            continue
        window = signal[center - 320 : center + 320].astype(float)
        window -= window.mean()
        a, b = window[:-lag], window[lag:]
        strength[i] = 2 * (a @ b) / (a @ a + b @ b + 1e-9)
    return strength


def _extension_point(i, direction, witness, frames, times, nominal, periodicity):
    """A new sample requires measured pitch. Larger slides need independent agreement."""
    frame = witness[i]
    hz = frame["f0"]
    if frame["confidence"] - witness[i - direction]["confidence"] > 0.5:
        return None
    if not hz or frame["confidence"] < 0.10 or (frame["confidence"] < 0.4 and periodicity <= 0):
        return None
    # A steady tone continuing on both sides provides no boundary cue.
    nearby = witness[max(0, i - 1) : i + 2]
    strengths = [f["confidence"] if f["f0"] else 0 for f in nearby]
    if max(strengths) - min(strengths) < 0.001:
        return None
    pitch = 69 + 12 * math.log2(hz / 440)
    diff = abs(pitch - nominal)
    if diff > 5:
        return None
    t = frame["t"]
    point = {"t": t, "target_midi": pitch, "f0_hz": hz}
    if diff > 1.5:
        adjacent = witness[i - direction]["f0"]
        if not adjacent or abs(12 * math.log2(hz / adjacent)) > 1.5:
            return None
        j = bisect_left(times, t)
        if periodicity <= 0.5 and not any(
            f["f0"] and abs(f["t"] - t) < 0.018 and abs(12 * math.log2(hz / f["f0"])) < 1
            for f in frames[max(0, j - 1) : j + 2]
        ):
            return None
        point["bend"] = True
    return point
