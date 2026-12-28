"""Measure the actual chart on the 14 calibration voices. No final holdouts."""

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "workers"), str(ROOT / "experiments/stage-1")]
from acoustic_review import review_breaks, review_chart
from consensus import reconcile, repeat_support
from krk_lab.rmvpe import PitchDetector
from krk_lab.worker import audio_array
from singing_notes import Transcriber, make_chart, repair_contours
from voicing import filter_targets, vocal_activity


def score_target(event, t):
    # Use the same closest valid sample as the live solo scorer.
    nominal = event["pitch_midi_float"]
    if "midi" in event:
        return nominal
    limit = 6 if event["method"] == "contour-consensus" else 1.5
    supports_bends = event["method"] in (
        "game-1.0.3", "game-all-vocals", "swift-periodicity"
    )
    valid = (
        p
        for p in event["curve"]
        if "target_midi" in p
        and abs(p["target_midi"] - nominal)
        <= (5 if supports_bends and p.get("bend") else limit)
        and abs(p["t"] - t) < 0.025
    )
    point = min(valid, key=lambda p: abs(p["t"] - t), default=None)
    return point["target_midi"] if point else nominal


def verify_archive(archive):
    with archive.open("rb") as source:
        if hashlib.file_digest(source, "sha256").hexdigest() != (
            "5bf7d2c32de6fd9246b90460effff06a99464dc019ded7ce0901b67fd2316451"
        ):
            raise ValueError("Unexpected MIR-1K archive")


def reference_labels(archive, entries, destination):
    """Read annotations for the selected calibration clips, outside chart generation."""
    verify_archive(archive)
    members = []
    for entry in entries:
        name = entry["id"]
        if name.split("_")[0] in ("leon", "stool", "tammy", "titon", "yifen"):
            raise ValueError("Holdout cannot be used in calibration")
        members.extend(
            [f"MIR-1K/UnvoicedFrameLabel/{name}.unv", f"MIR-1K/vocal-nonvocalLabel/{name}.vocal"]
        )
    subprocess.run(
        ["unrar", "e", "-inul", "-o-", str(archive), *members, str(destination) + "/"], check=True
    )
    return {
        entry["id"]: tuple(
            [int(x) for x in (destination / (entry["id"] + suffix)).read_text().split()]
            for suffix in (".unv", ".vocal")
        )
        for entry in entries
    }


def false_target_causes(expected, current, annotations):
    """Compare active targets with independent pitch and voicing labels (1-based)."""
    from bisect import bisect_left
    from collections import Counter

    sounds, vocal = annotations
    if len(sounds) != len(expected) or len(vocal) != len(expected):
        raise ValueError("Frame counts differ between reference tracks")
    pitched = [i for i, pitch in enumerate(expected, 1) if pitch]
    result = Counter()
    for n in current:
        if expected[n - 1]:
            continue
        kind = {1: "stop", 2: "fricative_affricate", 3: "h", 4: "inhalation"}.get(
            sounds[n - 1], "other"
        )
        result["false_" + (kind if vocal[n - 1] else "nonvocal")] += 1
        if not pitched:
            result["false_no_pitch_in_clip"] += 1
            continue
        i = bisect_left(pitched, n)
        previous = i and (i == len(pitched) or n - pitched[i - 1] <= pitched[i] - n)
        result["false_nearer_previous" if previous else "false_nearer_next"] += 1
    return result


def other_songs(archive, calibration, destination, rank, segment=1):
    """Distinct song per calibration singer, counting from the highest ID. Never touch reserved voices."""
    verify_archive(archive)
    names = subprocess.check_output(["unrar", "lb", str(archive)], text=True).splitlines()
    entries, members = [], []
    for original in calibration:
        singer = original["id"].split("_")[0]
        candidates = [
            Path(n).stem
            for n in names
            if n.startswith(f"MIR-1K/Wavfile/{singer}_")
            and n.endswith(f"_{segment:02}.wav")
            and Path(n).stem.split("_")[1] != original["id"].split("_")[1]
        ]
        if len(candidates) < rank:
            continue
        song = sorted(candidates, key=lambda c: int(c.split("_")[1]))[-rank]
        entries.append({"id": song, "audio_path": song + ".wav", "reference_path": song + ".pv"})
        members.extend([f"MIR-1K/Wavfile/{song}.wav", f"MIR-1K/PitchLabel/{song}.pv"])
    if not entries:
        raise ValueError("No independent songs found")
    subprocess.run(
        ["unrar", "e", "-inul", "-o-", str(archive), *members, str(destination) + "/"], check=True
    )
    print("Additional songs:", [e["id"] for e in entries], flush=True)
    return entries


def soft_frames(signal, expected):
    """Lowest energy quintile among independently annotated singing frames."""
    import numpy as np

    levels = {
        n: np.std(signal[n * 320 - 160 : n * 320 + 160])
        for n, pitch in enumerate(expected, 1)
        if pitch and n * 320 - 160 < len(signal)
    }
    if not levels:
        return set()
    limit = np.percentile(list(levels.values()), 20)
    return {n for n, value in levels.items() if value < limit}


def missed_frames(expected, soft, previous, current):
    """Separate missing weak targets from cuts introduced by this stage (1-based)."""
    missing = soft - current
    false = {n for n in current if not expected[n - 1]}
    prior_false = {n for n in previous if not expected[n - 1]}
    near = sum(any(expected[max(0, n - 4) : n + 3]) for n in false)
    return {
        "soft_missing_before_and_after": len(missing - previous),
        "soft_lost": len(missing & previous),
        "soft_recovered": len((soft & current) - previous),
        "false_kept": len(false & prior_false),
        "false_added": len(false - prior_false),
        "false_removed": len(prior_false - false),
        "false_within_60ms": near,
        "false_farther": len(false) - near,
    }


def error_paths(expected, soft, stages):
    """Trace final errors. Each bit marks an active bar at one pipeline stage."""
    from collections import Counter

    paths = Counter()
    final = stages[-1]
    for n in final | soft:
        if n in final and not expected[n - 1]:
            prefix = "false_path_"
        elif n in soft and n not in final:
            prefix = "soft_missing_path_"
        else:
            continue
        paths[prefix + "".join("1" if n in active else "0" for active in stages)] += 1
    return paths


def evaluate(additional=0, segment=1, quiet=False, diagnose=False):
    base = ROOT / ".local/datasets/MIR-1K/evaluation-subset"
    manifest = (base / "manifest.json").read_bytes()
    if (
        hashlib.sha256(manifest).hexdigest()
        != "83a800f1acab1569a87575919dd3539b5f7ad8c7115607673c24e09269e90dc9"
    ):
        raise ValueError("Unexpected evaluation set")
    detector = PitchDetector(ROOT / ".local/models/pitch", 2)
    with tempfile.TemporaryDirectory() as directory:
        entries = json.loads(manifest)["items"][:14]
        archive = base.parent / "MIR-1K.rar"
        if additional:
            entries = other_songs(archive, entries, Path(directory), additional, segment)
            base = Path(directory)
        annotations = reference_labels(archive, entries, Path(directory)) if diagnose else {}
        audio = Path(directory) / "audio.wav"
        for channel in (1, 0):
            counters = {
                k: {
                    "total": 0,
                    "voiced": 0,
                    "both": 0,
                    "correct": 0,
                    "contour": 0,
                    "false": 0,
                    "soft": 0,
                    "soft_targets": 0,
                    "soft_hits": 0,
                }
                for k in ("base", "repaired", "consensus", "acoustic", "voicing")
            }
            for entry in entries:
                if entry["id"].split("_")[0] in ("leon", "stool", "tammy", "titon", "yifen"):
                    raise ValueError("Holdout cannot be used in calibration")
                for key in () if additional else ("audio", "reference"):
                    if (
                        hashlib.sha256((base / entry[key + "_path"]).read_bytes()).hexdigest()
                        != entry[key + "_sha256"]
                    ):
                        raise ValueError("Corrupt calibration file")
                subprocess.run(
                    [
                        "ffmpeg",
                        "-v",
                        "error",
                        "-nostdin",
                        "-y",
                        "-i",
                        str(base / entry["audio_path"]),
                        "-af",
                        f"pan=mono|c0=c{channel}" + (",volume=0.03162278" if quiet else ""),
                        "-ar",
                        "44100",
                        "-ac",
                        "1",
                        "-c:a",
                        "pcm_s16le",
                        str(audio),
                    ],
                    check=True,
                )
                expected = [
                    float(v) if channel else 0
                    for v in (base / entry["reference_path"]).read_text().split()
                ]
                with wave.open(str(audio)) as f:
                    duration = f.getnframes() / f.getframerate()
                # GAME samples its boundaries. Start each song from the same
                # seed/session as an isolated studio worker, regardless of order.
                model = Transcriber(ROOT / ".local/music/GAME-1.0.3-small-onnx")
                notes, frames = model.transcribe(audio, "zh", duration)
                roles = [{"start": 0, "end": duration, "role": "probable-lead"}]
                events, _ = make_chart(notes, frames, duration, roles)
                signal = audio_array(audio)
                soft = soft_frames(signal, expected)
                previous = set()
                stages = []
                for key, total in counters.items():
                    current = set()
                    if key == "repaired":
                        repair_contours(events, frames, roles, signal, duration)
                    if key == "consensus":
                        witness = detector.detect(signal)
                        repetitions = repeat_support(events, frames, witness, signal)
                        proposals = [(r["start"], r["end"], r["midi"]) for r in repetitions]
                        events = reconcile(
                            events, notes + proposals, frames, duration, roles, witness
                        )
                    if key == "acoustic":
                        events, conflicts = review_chart(
                            events, frames, witness, signal, roles, duration
                        )
                        # The isolated channels have no second separation. Stress-test the
                        # spectral gate with the same observations and no backing veto.
                        events, breaks = review_breaks(
                            events, signal, signal * 0, roles, duration, frames
                        )
                    if key == "voicing":
                        events, _ = filter_targets(
                            events,
                            frames,
                            witness,
                            signal,
                            vocal_activity(signal, witness),
                            duration,
                            roles=roles,
                            reviews=conflicts + breaks,
                        )
                    for n, pitch in enumerate(expected, 1):
                        t = n * 0.02
                        event = next(
                            (
                                e
                                for e in events
                                if e["eligibility"] == "eligible" and e["start"] <= t < e["end"]
                            ),
                            None,
                        )
                        if event:
                            current.add(n)
                        total["total"] += 1
                        if pitch:
                            total["voiced"] += 1
                            total["soft"] += int(n in soft)
                            if event:
                                total["both"] += 1
                                target = score_target(event, t)
                                total["soft_targets"] += int(n in soft)
                                total["soft_hits"] += int(n in soft and abs(target - pitch) <= 0.5)
                                total["contour"] += int(abs(target - pitch) <= 0.5)
                                total["correct"] += int(
                                    abs(event["pitch_midi_float"] - pitch) <= 0.5
                                )
                        elif event:
                            total["false"] += 1
                    for metric, count in missed_frames(expected, soft, previous, current).items():
                        total[metric] = total.get(metric, 0) + count
                    if channel and diagnose:
                        stages.append(current)
                        if key == "voicing":
                            for metric, count in error_paths(expected, soft, stages).items():
                                total[metric] = total.get(metric, 0) + count
                        for metric, count in false_target_causes(
                            expected, current, annotations[entry["id"]]
                        ).items():
                            total[metric] = total.get(metric, 0) + count
                    previous = current
            print("voice" if channel else "instrument", json.dumps(counters), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    subset = parser.add_mutually_exclusive_group()
    subset.add_argument(
        "--other-songs",
        dest="rank",
        action="store_const",
        const=1,
        help="Last distinct song from the local archive. Requires unrar.",
    )
    subset.add_argument(
        "--new-songs",
        dest="rank",
        action="store_const",
        const=2,
        help="Penultimate distinct song from the local archive. Requires unrar.",
    )
    subset.add_argument(
        "--song-rank",
        dest="rank",
        type=int,
        choices=range(1, 5),
        help="Distinct song per calibration voice, descending by song ID. Requires unrar.",
    )
    parser.add_argument(
        "--quiet", action="store_true", help="Attenuate the input by 30 dB before transcription."
    )
    parser.add_argument(
        "--segment",
        type=int,
        choices=(1, 2, 3, 4, 5, 6, 7),
        default=1,
        help="Excerpt number for additional songs.",
    )
    parser.add_argument(
        "--diagnose",
        action="store_true",
        help="Trace errors through base, repaired, consensus, acoustic and voicing stages with MIR-1K labels. Requires unrar.",
    )
    args = parser.parse_args()
    if args.segment != 1 and not args.rank:
        parser.error("--segment 2 through 7 requires an additional song set")
    evaluate(args.rank, args.segment, args.quiet, args.diagnose)
