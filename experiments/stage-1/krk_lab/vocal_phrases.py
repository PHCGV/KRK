"""Conservative whole-phrase refinement using two independent vocal estimates."""
import numpy as np
from scipy.ndimage import maximum_filter1d, median_filter, uniform_filter1d


def _voiced_intervals(active, maximum_gap):
    edges = np.flatnonzero(np.diff(np.concatenate(([False], active, [False]))))
    merged = []
    for start, end in edges.reshape(-1, 2):
        if merged and start - merged[-1][1] <= maximum_gap:
            merged[-1] = (merged[-1][0], int(end))
        else:
            merged.append((int(start), int(end)))
    return merged


def _mix_gains(mix, accompaniment, lead):
    channels = np.column_stack((accompaniment[::8].ravel(), lead[::8].ravel()))
    target = mix[::8].ravel()
    gains, *_ = np.linalg.lstsq(channels, target, rcond=None)
    gains[np.max(abs(channels), axis=0) < 1e-6] = 1
    if np.any(gains < .2) or np.any(gains > 5):
        return None
    # Historical KARA2 exports can normalize each stem independently.
    if np.linalg.norm(channels @ gains - target) > .035 * max(np.linalg.norm(target), 1e-6):
        return None
    return gains


def _available_change(samples, change):
    active = abs(change) > 1e-7
    if not np.any(active):
        return 1.0
    directed = samples[active] * np.sign(change[active])
    return float(np.min((.999 - directed) / abs(change[active])))


def refine_vocal_phrases(mix, accompaniment, lead, all_vocals, sample_rate):
    """Return accompaniment, lead and decisions in original recording samples.

    The all-vocal model supplies phrase continuity. The karaoke separator supplies
    evidence that the phrase belongs to the lead. Leave weak or mixed votes alone.
    """
    if (sample_rate < 1000 or mix.ndim != 2 or mix.shape[1] != 2 or not mix.size
            or any(x.shape != mix.shape or not np.isfinite(x).all()
                   for x in (mix, accompaniment, lead, all_vocals))):
        raise ValueError('Expected sample-aligned, finite, nonempty stereo audio')
    result, revised_lead = accompaniment.copy(), lead.copy()
    gains = _mix_gains(mix, accompaniment, lead)
    if gains is None:
        return result, revised_lead, []
    accompaniment_gain, lead_gain = gains
    block = round(.025 * sample_rate)
    tail = (-len(mix)) % block
    shape = (-1, block, 2)
    voice = np.pad(all_vocals, ((0, tail), (0, 0))).reshape(shape)
    estimated = np.pad(lead, ((0, tail), (0, 0))).reshape(shape)
    energy = np.einsum('fsc,fsc->f', voice, voice)
    agreement = np.einsum('fsc,fsc->f', voice, estimated) * lead_gain
    rms = uniform_filter1d(np.sqrt(energy / (2 * block)), size=3)
    ceiling = float(np.percentile(rms, 95))
    if ceiling < 1e-5:
        return result, revised_lead, []
    local_level = maximum_filter1d(rms, size=65)
    quiet_threshold = np.maximum(local_level * .30, ceiling * .045)
    strong = rms >= np.maximum(local_level * .26, ceiling * .15)
    activity = _voiced_intervals(rms >= quiet_threshold, maximum_gap=8)
    fraction = np.clip(agreement / np.maximum(energy, 1e-12), 0, 1)
    stable = median_filter(fraction, size=13)
    # A sustained change of role can divide continuous singing where energy alone
    # gives no pause. Protect the quieter edges of a probable backing response.
    protected = np.zeros(len(rms), dtype=bool)
    for first, last in _voiced_intervals(strong & (stable < .62), maximum_gap=4):
        if last - first >= 10:
            protected[max(0, first-7):last+8] = True
    intervals = []
    for start, end in activity:
        cuts = np.flatnonzero(protected[start+1:end] != protected[start:end-1]) + start + 1
        boundaries = [start, *map(int, cuts), end]
        intervals.extend((first, last) for first, last in zip(boundaries,boundaries[1:])
                         if np.any(strong[first:last]))
    decisions = []
    for i, (first, last) in enumerate(intervals):
        indices = np.flatnonzero(strong[first:last]) + first
        fractions = fraction[indices]
        lower, median, upper = np.percentile(fractions, (25, 50, 75))
        has_residue = any(end-start >= 6 for start, end in
                          _voiced_intervals(strong[first:last] & (stable[first:last] < .90), maximum_gap=2))
        if protected[first] or lower < .54 or median < .69:
            role = 'keep-backing' if upper <= .36 else 'keep-uncertain'
        elif has_residue:
            role = 'replace-lead'
        else:
            role = 'keep-clean'
        left = first * block
        right = min(last * block, len(mix))
        if role == 'replace-lead':
            fade = round(.12 * sample_rate)
            previous_end = decisions[-1]['end_sample'] if decisions else 0
            upcoming = intervals[i+1][0] * block if i+1 < len(intervals) else len(mix)
            a, b = max(previous_end, left - fade, 0), min(upcoming, right + fade, len(mix))
            # Short gaps automatically share the available margins.
            if i and intervals[i-1][1] < first:
                a = max(a, (previous_end + left) // 2)
            if upcoming > right:
                b = min(b, (right + upcoming) // 2)
            transition = min(fade, (b-a)//2)
            weight = np.ones(b - a, dtype=np.float32)
            if transition:
                ramp = np.linspace(0, 1, transition, dtype=np.float32)
                weight[:transition], weight[-transition:] = ramp, ramp[::-1]
            candidate = (mix[a:b] - all_vocals[a:b]) / accompaniment_gain
            change = (candidate - accompaniment[a:b]) * weight[:, None]
            lead_change = -change * (accompaniment_gain / lead_gain)
            amount = min(1.0, _available_change(accompaniment[a:b], change),
                         _available_change(lead[a:b], lead_change))
            if amount >= .65:
                result[a:b] += amount * change
                revised_lead[a:b] += amount * lead_change
            else:
                role = 'keep-headroom'
        decisions.append({'start_sample':left,'end_sample':right,'decision':role,
                          'lead_share_p25':float(lower),'lead_share_median':float(median),
                          'replacement_fraction':amount if role=='replace-lead' else 0.0})
    return result, revised_lead, decisions
