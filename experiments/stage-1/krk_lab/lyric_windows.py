"""Energy-based windows for controlled offline singing transcription."""
import math

from .lyrics_recovery import SAMPLE_RATE


HOP = 160
FRAME = 512
SUPPORTED_LANGUAGES = {'pt', 'en', 'ja'}


def rms_windows(audio):
    import numpy as np

    if not len(audio):
        return []
    padded = np.pad(audio, FRAME // 2)
    frames = np.lib.stride_tricks.sliding_window_view(padded, FRAME)[::HOP]
    window_squared = np.hanning(FRAME) ** 2
    # Process bounded batches rather than materializing a full-track spectrogram.
    energy = [np.sqrt((frames[i:i + 1024] ** 2 @ window_squared) / FRAME)
              for i in range(0, len(frames), 1024)]
    return windows_from_energy(np.concatenate(energy), len(audio))


def windows_from_energy(energy, sample_count):
    peak = max((value for value in energy if math.isfinite(value)), default=0)
    if peak <= 0:
        return []
    islands = []
    first = previous = None
    for index, value in enumerate(energy):
        if not math.isfinite(value) or value < .1 * peak:
            continue
        if previous is None or index - previous > 100:
            if first is not None:
                islands.append((first, previous))
            first = index
        previous = index
    if first is not None:
        islands.append((first, previous))

    windows = []
    for first, last in islands:
        first, last = max(0, first - 20), min(len(energy), last + 21)
        while last - first > 2800:
            cut = min(range(first + 2200, first + 2800), key=lambda i: energy[i])
            windows.append((first * HOP, min(sample_count, cut * HOP)))
            first = cut
        if last - first >= 35:
            windows.append((first * HOP, min(sample_count, last * HOP)))
    return windows


def decode_lyric_windows(decode, audio, windows, language, threshold):
    transcript, observations = [], []
    for first, last in windows:
        end = min(last, len(audio)) / SAMPLE_RATE
        start = first / SAMPLE_RATE
        if end <= start:
            continue
        segments, info = decode(audio[first:last], language, threshold)
        observations.append({'start': start, 'end': end, 'language': info.language,
                             'probability': info.language_probability})
        if info.language not in SUPPORTED_LANGUAGES:
            continue
        for segment in segments:
            if not 0 <= segment['start'] < segment['end'] <= end - start + .020001:
                continue
            absolute_end = min(end, round(start + segment['end'], 6))
            absolute_start = round(start + segment['start'], 6)
            if absolute_end <= absolute_start:
                continue
            words = []
            for word in segment.get('words', []):
                left = max(absolute_start, round(start + word['start'], 6))
                right = min(absolute_end, round(start + word['end'], 6))
                if left < right:
                    words.append({**word, 'start': left, 'end': right})
            transcript.append({**segment, 'start': absolute_start, 'end': absolute_end,
                               'words': words, 'language': info.language})
    return transcript, observations
