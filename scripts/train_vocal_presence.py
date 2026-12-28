"""Rebuild the offline classifier from the 125 calibration stems, never the holdouts."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from diagnose_studio_support import CACHE, EXPECTED, GROUPS
from vocal_presence import OFFSETS, acoustic, design, texture
from voicing import vocal_activity


def samples(stems):
    paths = [p for group in GROUPS["additional"] for p in sorted((CACHE / group).glob("*-1.json"))]
    if len(paths) != EXPECTED["additional"] or len({p.name for p in paths}) != len(paths):
        raise ValueError("Expected 125 distinct calibration stems")
    for path in paths:
        if path.name.split("_")[0] in ("leon", "stool", "tammy", "titon", "yifen"):
            raise ValueError("Reserved voice")
        _, _, _, frames, raw, reference = json.loads(path.read_text())
        signal = np.array(raw, dtype="float32")
        backing = path.with_name(path.name.removesuffix("-1.json") + "-0.json")
        stems.append(texture(np.array(json.loads(backing.read_text())[4], dtype="float32")))
        stems.append(texture(signal))
        clock = [q["t"] for q in frames]
        indices = 2 * np.arange(1, len(reference) + 1)
        if not np.allclose(np.asarray(clock)[indices], indices * 0.01, rtol=0, atol=1e-6):
            raise ValueError("Incompatible reference clock")
        features = acoustic(signal, clock, vocal_activity(signal, frames))
        yield np.c_[np.asarray(reference) > 0, design(features, OFFSETS)[indices]]


def main():
    from sklearn.neural_network import MLPClassifier
    from sklearn.preprocessing import StandardScaler

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    from sklearn.linear_model import LogisticRegression

    stems = []
    data = np.vstack(list(samples(stems)))
    stem_scale = StandardScaler().fit(stems)
    instrument = LogisticRegression().fit(stem_scale.transform(stems), np.arange(len(stems)) % 2)
    scale = StandardScaler().fit(data[:, 1:])
    clf = MLPClassifier((24, 12), max_iter=28, random_state=10, alpha=0.5)
    clf.fit(scale.transform(data[:, 1:]), data[:, 0])
    with args.output.open("xb") as f:
        np.savez(
            f,
            stem_mean=stem_scale.mean_,
            stem_scale=stem_scale.scale_,
            stem_weights=instrument.coef_[0],
            stem_bias=instrument.intercept_[0],
            mean=scale.mean_,
            scale=scale.scale_,
            **{f"w{i}": w for i, w in enumerate(clf.coefs_)},
            **{f"b{i}": b for i, b in enumerate(clf.intercepts_)},
        )
    print(hashlib.sha256(args.output.read_bytes()).hexdigest())


if __name__ == "__main__":
    main()
