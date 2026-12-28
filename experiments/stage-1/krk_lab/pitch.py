"""Detector-native confidence is diagnostic; scoring eligibility is a separate policy."""
import math

CONTRACT = 'krk.pitch-frame/v2'
# Native detector confidence remains diagnostic, but the default preparation
# policy must not publish MIRROR-like low-confidence pYIN frames as eligible.
# Existing callers can still provide an explicit legacy/fixture policy.
DEFAULT_POLICY = {'version': 'experimental-3', 'reviewed': False,
                  'pyin': {'min_native_confidence': .35},
                  'torchcrepe': {'min_native_confidence': .31}}


def finite(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def frame_eligible(frame):
    f0 = frame.get('f0')
    if not finite(f0) or not 20 <= f0 <= 5000:
        return False
    if 'contract' in frame:
        confidence = frame.get('native_confidence')
        return (frame['contract'] == CONTRACT and frame.get('eligible') is True
                and frame.get('voiced') is True and finite(confidence) and 0 <= confidence <= 1
                and bool(frame.get('policy_version')))
    confidence = frame.get('confidence')
    return finite(confidence) and .5 <= confidence <= 1


def normalize_frame(raw, detector, policy):
    if detector not in {'pyin', 'torchcrepe'} or not policy.get('version') or detector not in policy:
        raise ValueError('A known detector and versioned eligibility policy are required')
    threshold = policy[detector].get('min_native_confidence')
    if threshold is not None and (not finite(threshold) or not 0 <= threshold <= 1):
        raise ValueError('Invalid native-confidence threshold')
    if detector == 'torchcrepe' and threshold is None:
        raise ValueError('torchcrepe requires an explicit periodicity threshold')
    t, f0, confidence = raw.get('t'), raw.get('f0'), raw.get('native_confidence')
    if not finite(t) or t < 0:
        raise ValueError('Invalid frame time')
    f0 = float(f0) if finite(f0) and 20 <= f0 <= 5000 else None
    confidence = float(confidence) if finite(confidence) and 0 <= confidence <= 1 else None
    voiced = raw.get('voiced') is True
    eligible = voiced and f0 is not None and confidence is not None and (threshold is None or confidence >= threshold)
    return {'contract': CONTRACT, 't': t, 'f0': f0, 'native_confidence': confidence,
            'voiced': voiced, 'eligible': eligible, 'detector': detector,
            'policy_version': policy['version']}
