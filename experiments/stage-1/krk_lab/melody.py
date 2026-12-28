"""Lead-vocal melody policy and event segmentation.

The detector frame contract remains ``krk.pitch-frame/v2``.  This module adds
the conservative, product-facing ``krk.melody/v1`` event shape without
pretending that detector confidence is an independent musical reference.
"""
import copy
import math
import statistics


CONTRACT = "krk.melody/v1"

# These are intentionally experimental defaults.  They reject the very weak
# pYIN frames seen in MIRROR, while keeping the detector's native confidence
# untouched in the v2 frame.  Calibration must promote a new policy version.
DEFAULT_MELODY_POLICY = {
    "version": "experimental-melody-1",
    "detectors": {
        "pyin": {"min_native_confidence": 0.35},
        "torchcrepe": {"min_native_confidence": 0.31},
    },
    "min_rms": 0.01,
    "max_gap_seconds": 0.03,
    "min_event_seconds": 0.08,
    "max_pitch_jump_cents": 80.0,
    "max_detector_disagreement_cents": 80.0,
    "require_detector_agreement": True,
}


def _finite(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _cents(actual, expected):
    if not _finite(actual) or not _finite(expected) or actual <= 0 or expected <= 0:
        return math.inf
    return 1200.0 * math.log2(actual / expected)


def _policy(policy):
    value = copy.deepcopy(DEFAULT_MELODY_POLICY)
    value.update(policy or {})
    value["detectors"] = copy.deepcopy(DEFAULT_MELODY_POLICY["detectors"])
    value["detectors"].update(copy.deepcopy((policy or {}).get("detectors", {})))
    if not value.get("version"):
        raise ValueError("Melody policy requires a version")
    return value


def _frame_reason(frame, policy):
    f0 = frame.get("f0")
    if not _finite(f0) or not 20 <= f0 <= 5000:
        return "no-fundamental"
    if frame.get("voiced") is not True:
        return "not-voiced"
    detector = frame.get("detector")
    detector_policy = policy["detectors"].get(detector)
    if detector_policy is None:
        return "unknown-detector"
    confidence = frame.get("native_confidence")
    threshold = detector_policy.get("min_native_confidence")
    if not _finite(confidence) or confidence < threshold:
        return "low-native-confidence"
    if frame.get("eligible") is not True:
        return "detector-ineligible"
    rms = frame.get("rms")
    if rms is not None and (not _finite(rms) or rms < policy["min_rms"]):
        return "below-rms-gate"
    lead_status = frame.get("lead_status", "probable")
    if lead_status != "probable":
        return "lead-status-" + str(lead_status)
    disagreement = frame.get("detector_disagreement_cents")
    if disagreement is not None and (
        not _finite(disagreement) or disagreement > policy["max_detector_disagreement_cents"]
    ):
        return "detector-disagreement"
    return None


def classify_frames(frames, policy=None):
    """Apply lead-vocal eligibility without changing detector-native fields."""
    policy = _policy(policy)
    result = []
    previous = -math.inf
    for source in frames:
        frame = dict(source)
        t = frame.get("t")
        if not _finite(t) or t < 0 or t <= previous:
            raise ValueError("Melody frames must have strictly increasing times")
        previous = t
        reason = _frame_reason(frame, policy)
        frame["source"] = frame.get("source", "lead-vocal-candidate")
        frame["melody_eligible"] = reason is None
        frame["eligibility_reason"] = reason
        result.append(frame)
    return result


def _frame_step(frames):
    times = [f["t"] for f in frames if _finite(f.get("t"))]
    deltas = [right - left for left, right in zip(times, times[1:]) if right > left]
    return statistics.median(deltas) if deltas else 0.01


def _event(frames, index, step):
    points = [{"t": f["t"], "f0_hz": f["f0"]} for f in frames]
    values = [f["f0"] for f in frames if _finite(f.get("f0"))]
    if not values:
        return None
    median = statistics.median(values)
    start, end = round(frames[0]["t"], 6), round(frames[-1]["t"] + step, 6)
    detector_confidences = {}
    for frame in frames:
        values = frame.get("detector_confidences") or {
            frame.get("detector"): frame.get("native_confidence")
        }
        for detector, confidence in values.items():
            if detector and _finite(confidence):
                detector_confidences.setdefault(detector, []).append(confidence)
    return {
        "schema": CONTRACT,
        "contract": CONTRACT,
        "id": f"note-{index:04d}",
        "start": start,
        "end": end,
        "pitch_hz_median": median,
        "pitch_midi_float": 69.0 + 12.0 * math.log2(median / 440.0),
        "curve": points,
        "voiced_ratio": 1.0,
        "confidence": {detector: statistics.fmean(confidences)
                       for detector, confidences in detector_confidences.items()},
        "source": "lead-vocal-candidate",
        "lead_status": "probable",
        "eligibility": "eligible",
    }


def segment_events(frames, policy=None):
    """Group eligible lead-vocal frames into stable, timed melody events."""
    policy = _policy(policy)
    frames = list(frames)
    if not frames:
        return []
    if not all("melody_eligible" in f for f in frames):
        frames = classify_frames(frames, policy)
    step = _frame_step(frames)
    groups, current, last_seen = [], [], None

    def flush():
        nonlocal current
        if current:
            groups.append(current)
        current = []

    for frame in frames:
        if not frame.get("melody_eligible"):
            flush()
            last_seen = None
            continue
        if last_seen is not None:
            gap = frame["t"] - last_seen["t"]
            jump = abs(_cents(frame["f0"], last_seen["f0"]))
            if gap > step + policy["max_gap_seconds"] or jump > policy["max_pitch_jump_cents"]:
                flush()
        current.append(frame)
        last_seen = frame
    flush()

    events = []
    for group in groups:
        event = _event(group, len(events) + 1, step)
        if event is not None and event["end"] - event["start"] >= policy["min_event_seconds"]:
            events.append(event)
    validate_events(events, max((f["t"] for f in frames), default=0.0) + step)
    return events


def fuse_detector_frames(pyin_frames, torchcrepe_frames, policy=None, max_delta_seconds=0.015):
    """Fuse two detector passes into conservative event candidates.

    The output deliberately remains an analysis shape, not a new pitch-frame
    detector.  Each v2 detector frame is retained separately by the worker;
    disagreement only makes the candidate ambiguous and ineligible.
    """
    policy = _policy(policy)
    crepe = list(torchcrepe_frames)
    result = []
    cursor = 0
    for pyin in pyin_frames:
        while cursor + 1 < len(crepe) and abs(crepe[cursor + 1]["t"] - pyin["t"]) <= abs(crepe[cursor]["t"] - pyin["t"]):
            cursor += 1
        match = crepe[cursor] if cursor < len(crepe) and abs(crepe[cursor]["t"] - pyin["t"]) <= max_delta_seconds else None
        candidate = dict(pyin)
        candidate["source"] = "lead-vocal-candidate"
        candidate["detector_confidences"] = {"pyin": pyin.get("native_confidence")}
        if match is None:
            candidate["lead_status"] = "ambiguous" if policy["require_detector_agreement"] else "probable"
            candidate["detector_disagreement_cents"] = None
        else:
            candidate["detector_confidences"]["torchcrepe"] = match.get("native_confidence")
            left, right = pyin.get("f0"), match.get("f0")
            disagreement = abs(_cents(left, right)) if _finite(left) and _finite(right) else None
            candidate["detector_disagreement_cents"] = disagreement
            candidate["lead_status"] = (
                "probable" if disagreement is not None and disagreement <= policy["max_detector_disagreement_cents"]
                else "ambiguous" if policy["require_detector_agreement"] or disagreement is not None
                else "probable"
            )
            if disagreement is not None and disagreement <= policy["max_detector_disagreement_cents"]:
                candidate["f0"] = 2 ** ((math.log2(left) + math.log2(right)) / 2)
            elif not _finite(left) and _finite(right):
                candidate["f0"] = right
            candidate["voiced"] = pyin.get("voiced") is True and match.get("voiced") is True
            confidence_values = [v for v in (pyin.get("native_confidence"), match.get("native_confidence")) if _finite(v)]
            if confidence_values:
                candidate["native_confidence"] = min(confidence_values)
            candidate["eligible"] = pyin.get("eligible") is True and match.get("eligible") is True
        result.append(candidate)
    return classify_frames(result, policy)


def validate_events(events, duration):
    """Validate the stable event contract before publication."""
    if not _finite(duration) or duration <= 0:
        raise ValueError("Invalid melody duration")
    previous_end = -1.0
    for event in events:
        if event.get("contract") != CONTRACT:
            raise ValueError("Unsupported melody event contract")
        start, end = event.get("start"), event.get("end")
        if not _finite(start) or not _finite(end) or not 0 <= start < end <= duration + 0.02:
            raise ValueError("Invalid melody event bounds")
        if start + 1e-9 < previous_end:
            raise ValueError("Melody events overlap or are unordered")
        if event.get("lead_status") not in {"probable", "ambiguous", "excluded"}:
            raise ValueError("Invalid melody lead status")
        if event.get("eligibility") not in {"eligible", "preview-only", "excluded"}:
            raise ValueError("Invalid melody event eligibility")
        if event["eligibility"] == "eligible" and event["lead_status"] != "probable":
            raise ValueError("Only probable lead events may be eligible")
        if not _finite(event.get("pitch_hz_median")) or not 20 <= event["pitch_hz_median"] <= 5000:
            raise ValueError("Invalid event pitch")
        curve = event.get("curve")
        if not isinstance(curve, list) or not curve:
            raise ValueError("Melody event curve is required")
        previous_time = -1.0
        for point in curve:
            if (not _finite(point.get("t")) or not _finite(point.get("f0_hz"))
                    or not 20 <= point["f0_hz"] <= 5000 or point["t"] <= previous_time
                    or not start <= point["t"] < end):
                raise ValueError("Invalid melody event curve")
            previous_time = point["t"]
        previous_end = end


def melody_metrics(frames, events):
    voiced = [f for f in frames if f.get("voiced") and f.get("f0") is not None]
    eligible = [f for f in frames if f.get("melody_eligible")]
    disagreements = [f for f in frames if f.get("detector_disagreement_cents") is not None]
    covered = sum(len(event.get("curve", [])) for event in events if event.get("eligibility") == "eligible")
    confidences = [f["native_confidence"] for f in voiced if _finite(f.get("native_confidence"))]
    return {
        "melody_voiced_ratio": len(voiced) / len(frames) if frames else 0,
        "melody_eligible_ratio": len(eligible) / len(frames) if frames else 0,
        "melody_mean_confidence": statistics.fmean(confidences) if confidences else None,
        "melody_event_count": len(events),
        "melody_event_eligible_ratio": covered / len(eligible) if eligible else 0,
        "melody_detector_disagreement_ratio": sum(
            f["lead_status"] == "ambiguous" for f in disagreements
        ) / len(disagreements) if disagreements else 0,
        "melody_ambiguous_ratio": sum(f.get("lead_status") == "ambiguous" for f in frames) / len(frames) if frames else 0,
    }
