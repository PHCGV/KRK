"""Compare local monophonic guides. Keep DTW exploration separate from timed evaluation."""

import argparse
import json
from pathlib import Path
import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import maximum_bipartite_matching


def notes(data):
    events = data["melody_events"] if isinstance(data, dict) else data
    result = np.array(
        [
            [n["start"], n["end"], n["pitch_midi_float"]]
            for n in events
            if n.get("eligibility", "eligible") == "eligible"
        ],
        float,
    )
    if (
        not len(result)
        or len(result) > 5000
        or not np.isfinite(result).all()
        or np.any(result[:, 0] < 0)
        or np.any(result[:, 1] <= result[:, 0])
        or np.any(result[1:, 0] < result[:-1, 1] - 1e-8)
    ):
        raise ValueError("Referência monofônica inválida")
    return result


def measure(reference, estimate):
    # Sparse maximum-cardinality matching. Never credit one note twice.
    edges = [[], []]
    split = merged = 0
    overlaps = np.zeros(len(estimate), int)
    for i, (a, b, pitch) in enumerate(reference):
        intersection = np.minimum(estimate[:, 1], b) - np.maximum(estimate[:, 0], a)
        substantial = intersection >= 0.5 * np.minimum(
            b - a, estimate[:, 1] - estimate[:, 0]
        )
        split += int(substantial.sum() > 1)
        overlaps += substantial
        ok = (abs(estimate[:, 0] - a) <= 0.05000001) & (
            abs(estimate[:, 2] - pitch) <= 0.50000001
        )
        for j in np.flatnonzero(ok):
            edges[0].append((i, j))
            if abs(estimate[j, 1] - b) <= max(0.05, 0.2 * (b - a)) + 1e-8:
                edges[1].append((i, j))
    out = {"potential_splits": split, "potential_merges": int((overlaps > 1).sum())}
    for name, pairs in zip(("onset_pitch", "including_offset"), edges):
        hits = 0
        if pairs:
            graph = csr_matrix(
                (np.ones(len(pairs)), tuple(zip(*pairs))),
                shape=(len(reference), len(estimate)),
            )
            hits = int(
                (maximum_bipartite_matching(graph, perm_type="column") >= 0).sum()
            )
        out[name] = dict(
            hits=hits,
            precision=hits / len(estimate),
            recall=hits / len(reference),
            f1=2 * hits / (len(estimate) + len(reference)),
        )
    return out


def compare_cover(reference, estimate):
    from librosa.sequence import dtw

    if len(reference) * len(estimate) > 4_000_000:
        raise ValueError("Compare por seção")

    # Estimate the interval from pitch-class histograms, then constrain time warp.
    def chroma(x):
        return np.bincount(
            np.rint(x[:, 2]).astype(int) % 12, weights=x[:, 1] - x[:, 0], minlength=12
        )

    a, b = chroma(reference), chroma(estimate)
    shift = max(range(-6, 6), key=lambda k: np.roll(a, k) @ b)
    delta = abs((reference[:, None, 2] + shift - estimate[:, 2] + 6) % 12 - 6)
    time = abs(
        reference[:, None, 0] / reference[-1, 1] - estimate[:, 0] / estimate[-1, 1]
    )
    _, path = dtw(C=delta + time * 24, global_constraints=True, band_rad=0.15)
    matched = [(int(i), int(j)) for i, j in path[::-1] if delta[i, j] <= 0.5]
    return dict(
        exploratory=True,
        transpose=int(shift),
        matched_reference_fraction=len({i for i, j in matched}) / len(reference),
        anchors_seconds=[[reference[i, 0], estimate[j, 0]] for i, j in matched],
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("reference", type=Path)
    cli.add_argument("estimate", type=Path)
    cli.add_argument("--cover", action="store_true")
    args = cli.parse_args()
    print(
        json.dumps(
            (compare_cover if args.cover else measure)(
                *[
                    notes(json.loads(p.read_text()))
                    for p in (args.reference, args.estimate)
                ]
            )
        )
    )
