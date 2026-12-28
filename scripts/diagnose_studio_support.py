"""Offline counterfactuals for Studio 2.14. Reads local calibration JSON only.

The oracle variants deliberately consult reference annotations. They produce
aggregate diagnostics only and must never feed the preparation worker.
"""

import argparse
import json
from collections import Counter
from unittest.mock import patch

import numpy as np
from evaluate_studio import ROOT, error_paths, missed_frames, soft_frames

CACHE = ROOT / ".local/diagnosis"
GROUPS = {
    "original": ["v22/cache", "v23/new", "v23/extra", "v24/last"],
    "additional": [
        "v24/" + x
        for x in (
            "fresh",
            "blind",
            "reserve",
            "checkset",
            "replica",
            "finalset",
            "new26",
            "new26b",
            "extra26",
        )
    ],
    "fifth": ["v24/hold27", "v24/second27"],
    "seventh": ["v24/unseen29", "v24/second29"],
    "other_songs": ["v24/rank4", "v24/rank4b", "v24/rank4c"],
    "novel": ["v24/novel30"],
    "extra": ["v24/extra30"],
    "independent": ["v24/independent31"],
    "independent32": ["v24/independent32"],
    "independent33": ["v24/independent33"],
    "independent34": ["v24/independent34"],
    "sixth": ["v24/unseen28", "v24/second28"],
}
EXPECTED = {
    "original": 69,
    "additional": 125,
    "fifth": 28,
    "sixth": 28,
    "seventh": 28,
    "other_songs": 39,
    "novel": 30,
    "extra": 27,
    "independent": 14,
    "independent32": 14,
    "independent33": 14,
    "independent34": 14,
}


def recording(path):
    """Group MIR-1K stereo channels and excerpts by singer and recording."""
    name, excerpt = path.stem.rsplit("_", 1)
    number, channel = excerpt.split("-")
    if not number.isdigit() or channel not in ("0", "1") or "_" not in name:
        raise ValueError("Invalid calibration observation")
    return name


def outside_training(files, training):
    known = {recording(p) for p in training}
    if not known:
        raise ValueError("Missing training inventory")
    return [p for p in files if recording(p) not in known]


def check_new_excerpts(files, previous):
    """The two channels of a clip share one annotation timeline."""
    seen = {p.stem.rsplit("-", 1)[0] for p in previous}
    if any(p.stem.rsplit("-", 1)[0] in seen for p in files):
        raise ValueError("Repeated excerpt in independent group")


def check_training_excerpts(files, training, evaluation):
    """Extend only the existing training recordings, preserving every evaluation excerpt."""
    if not files or len({p.stem for p in files}) != len(files):
        raise ValueError("Missing or duplicate training excerpts")
    if any(not p.name.endswith("-1.json") for p in files):
        raise ValueError("Only vocal observations can extend training")
    if outside_training(files, training):
        raise ValueError("New recording cannot enter calibration")
    check_new_excerpts(files, [*training, *evaluation])


CONTROLS = ("independent", "independent32", "independent33", "independent34")


def _checked_files(group, pattern):
    files = sorted(p for directory in GROUPS[group] for p in (CACHE / directory).glob(pattern))
    if len(files) != EXPECTED[group] or len({p.stem for p in files}) != len(files):
        raise ValueError("Missing or duplicate local calibration recordings")
    if any(p.name.split("_")[0] in ("leon", "stool", "tammy", "titon", "yifen") for p in files):
        raise ValueError("Reserved voice")
    return files


def inventory(group, pattern):
    files = _checked_files(group, pattern)
    if group in CONTROLS:
        earlier = CONTROLS[: CONTROLS.index(group)]
        previous = [
            p
            for key in GROUPS
            if key not in CONTROLS or key in earlier
            for p in _checked_files(key, "*-1.json")
        ]
        check_new_excerpts(files, previous)
        if outside_training(files, inventory("additional", "*-1.json")) != files:
            raise ValueError("Training recording in independent group")
    return files


def error_runs(mask):
    """Count contiguous errors per clip, with no forgiveness window at the edges."""
    bounds = np.flatnonzero(np.diff(np.r_[False, np.asarray(mask, dtype=bool), False]))
    lengths = bounds[1::2] - bounds[::2]
    return Counter(
        runs=len(lengths),
        isolated_frames=int((lengths == 1).sum()),
        frames_in_long_runs=int(lengths[lengths >= 13].sum()),
    )


def compare(path, baseline_only=False):
    import voicing
    from acoustic_review import review_breaks, review_chart
    from consensus import reconcile, repeat_support
    from singing_notes import make_chart, repair_contours

    notes, frames, duration, witness, raw, expected = json.loads(path.read_text())
    signal = np.array(raw, dtype="float32")
    roles = [{"start": 0, "end": duration, "role": "probable-lead"}]
    events, _ = make_chart(notes, frames, duration, roles)
    repair_contours(events, frames, roles, signal, duration)
    repeated = repeat_support(events, frames, witness, signal)
    proposals = [(x["start"], x["end"], x["midi"]) for x in repeated]
    events = reconcile(events, notes + proposals, frames, duration, roles, witness)
    events, conflicts = review_chart(events, frames, witness, signal, roles, duration)
    events, breaks = review_breaks(events, signal, signal * 0, roles, duration, frames)
    activity = voicing.vocal_activity(signal, witness)
    t = np.arange(1, len(expected) + 1) * 0.02
    weak = np.isin(np.arange(1, len(expected) + 1), list(soft_frames(signal, expected)))
    unpitched = np.array(expected) == 0

    def render(track):
        result, _ = voicing.filter_targets(
            events,
            frames,
            track,
            signal,
            activity,
            duration,
            roles=roles,
            reviews=conflicts + breaks,
        )
        return coverage(result)

    def coverage(chart):
        active = np.zeros(len(t), dtype=bool)
        for event in chart:
            if event["eligibility"] == "eligible":
                active |= (event["start"] <= t) & (t < event["end"])
        return active

    if baseline_only:
        import target_timing

        # Observe a single real pass. Never send annotation masks to the worker.
        segment = target_timing.segment_targets
        stages = [coverage(events)]

        def trace(notes, *args, **kwargs):
            stages.append(coverage(notes))
            result, records = segment(notes, *args, **kwargs)
            stages.append(coverage(result))
            return result, records

        with patch.object(target_timing, "segment_targets", trace):
            active = render(witness)
        if len(stages) == 1:  # Filter returned early, no segmentation or recovery.
            stages.extend([active, active])
        stages.append(active)
        masks = [set(np.flatnonzero(mask) + 1) for mask in stages]
        soft = set(np.flatnonzero(weak) + 1)
        return {
            "base": Counter(
                false=int(sum(active & unpitched)), weak_missing=int(sum(~active & weak))
            ),
            "paths_input_before_segment_after_segment_final": error_paths(expected, soft, masks),
            "segmentation": missed_frames(expected, soft, masks[1], masks[2]),
            "recovery": missed_frames(expected, soft, masks[2], masks[3]),
            "false_runs": error_runs(active & unpitched),
            "weak_missing_runs": error_runs(~active & weak),
        }

    # Reference timestamps start at 20 ms. Map ties to the next center.
    index = np.array([int(q["t"] * 50 + 0.5) - 1 for q in witness])

    def select(mask):
        return (index >= 0) & (index < len(t)) & mask[index.clip(0, len(t) - 1)]

    muted = [
        dict(q, confidence=0.0, f0=None) if off else q
        for q, off in zip(witness, select(unpitched), strict=True)
    ]
    boosted = [
        dict(q, confidence=1.0) if on and q["f0"] else q
        for q, on in zip(witness, select(weak), strict=True)
    ]
    base = render(witness)
    variants = {
        "base": base,
        "oracle_filter": render(muted),
        "oracle_weak_confidence": render(boosted),
    }
    import target_timing
    import vocal_presence
    from target_pitch import PitchTrack

    # Only this offline counterfactual has access to the reference.
    scores = vocal_presence.presence(signal, [q["t"] for q in witness], activity)
    with patch.object(
        vocal_presence, "presence", return_value=np.where(select(unpitched), 0.0, scores)
    ):
        variants["oracle_silence"] = render(witness)
    with patch.object(
        vocal_presence, "vocal_regions", return_value=np.ones(len(witness), dtype=bool)
    ):
        variants["without_texture"] = render(witness)
    with patch.object(target_timing, "pause_mask", return_value=np.zeros(len(witness), dtype=bool)):
        variants["without_pause_mask"] = render(witness)
    with patch.object(PitchTrack, "alternate", lambda *args: None):
        variants["without_alternate"] = render(witness)
    with (
        patch.object(PitchTrack, "extension", lambda *args: None),
        patch.object(PitchTrack, "alternate", lambda *args: None),
        patch.object(PitchTrack, "continuation", lambda *args: None),
    ):
        variants["without_extension"] = render(witness)
    with patch.object(PitchTrack, "apply", lambda self, note: note):
        if not np.array_equal(base, render(witness)):
            raise ValueError(f"Pitch completion changed timing: {path.name}")
    if not np.array_equal(base, render(witness)):
        raise ValueError(f"Unstable baseline: {path.name}")
    return {
        key: Counter(
            false=int(sum(active & unpitched)),
            weak_missing=int(sum(~active & weak)),
            false_removed=int(sum(base & ~active & unpitched)),
            false_added=int(sum(~base & active & unpitched)),
            weak_removed=int(sum(base & ~active & weak)),
            weak_added=int(sum(~base & active & weak)),
        )
        for key, active in variants.items()
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("group", choices=GROUPS)
    parser.add_argument(
        "--instrument",
        action="store_true",
        help="Measure false targets in isolated backing channels.",
    )
    parser.add_argument(
        "--outside-training",
        action="store_true",
        help="Exclude whole recordings used during training, including different excerpts.",
    )
    parser.add_argument(
        "--baseline-only",
        action="store_true",
        help="Measure the current chart without counterfactuals.",
    )
    args = parser.parse_args()
    group = args.group
    pattern = "*-0.json" if args.instrument else "*-1.json"
    files = inventory(group, pattern)
    if args.outside_training:
        files = outside_training(files, inventory("additional", "*-1.json"))
        if not files:
            parser.error("No independent recordings in this group")
    totals = {"clips": len(files), "recordings": len({recording(p) for p in files})}
    for path in files:
        for key, counts in compare(path, args.baseline_only).items():
            totals.setdefault(key, Counter()).update(counts)
    print(json.dumps(totals, indent=2))


if __name__ == "__main__":
    main()
