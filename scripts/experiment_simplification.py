"""Offline comparison on published 2.16 events. No worker, service or catalog writes."""

import hashlib
import json
import sqlite3
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "workers"))
from melodic_rules import Event, blocks, hybrid, labels, smooth  # noqa: F401

BASE = ROOT / ".local/216"
METHODS = (
    "original",
    "join",
    "mean",
    "median",
    "hysteresis",
    "change",
    "multiscale",
    "duration",
    "hybrid",
)


def run(chart, method, scale=1, gap=120):
    bars = []
    for x in blocks(chart, gap):
        last = None
        for n, m in zip(x, labels(x, method, scale), strict=True):
            if m is None:
                last = None
                continue
            if method == "original" or last != m:
                bars.append([])
            bars[-1].append((n, m))
            last = m
    return bars


def track(t):
    path = BASE / "preview" / (t["publication"]["artifacts"]["prediction"] + ".json")
    data = path.read_bytes()
    p = json.loads(data)
    assert p["version"] == "studio-2.16"
    chart = [
        Event(
            round(e["start"] * 1000),
            round(e["end"] * 1000),
            e["midi"],
            tuple(e["line_ids"]),
            e["confidence"].get("swift_agreement", 1),
            e["method"] == "contour-consensus",
        )
        if e["eligibility"] == "eligible"
        else None
        for e in p["melody_events"]
    ]
    witness = json.loads((BASE / (t["id"] + ".w")).read_text())
    samples = {}
    for f in p["melody"]:
        k = round(f["t"] * 100)
        if not f.get("f0") or f["confidence"] < 0.8 or k >= len(witness):
            continue
        g = witness[k]
        if not g.get("f0") or g["confidence"] < 0.65 or abs(g["t"] - f["t"]) > 0.006:
            continue
        if abs(12 * np.log2(f["f0"] / g["f0"])) <= 0.5:
            samples[round(f["t"] * 1000)] = float(
                69 + 6 * np.log2(f["f0"] * g["f0"] / 440**2)
            )
    return chart, samples, hashlib.sha256(data).hexdigest()


def summarize(chart, bars, samples):
    before = {ms: n.m for n in chart if n for ms in range(n.a, n.b)}
    after = {ms: m for bar in bars for n, m in bar for ms in range(n.a, n.b)}
    assert after.keys() <= before.keys()
    brief = [[b[0][0].a, b[-1][0].b, b[0][1]] for b in bars]
    points = [t for t in samples if t in before]
    return {
        "bars": len(bars),
        "short": sum(b - a < 120 for a, b, _ in brief),
        "short_support": sum(sum(n.d for n, m in b) < 120 for b in bars),
        "bridged_ms": sum(b - a for a, b, _ in brief) - len(after),
        "dropped_ms": len(before) - len(after),
        "retuned_ms": sum(before[t] != m for t, m in after.items()),
        "large_shift_ms": sum(abs(before[t] - m) >= 2 for t, m in after.items()),
        "hits": sum(t in after and abs(after[t] - samples[t]) <= 0.5 for t in points),
        "samples": len(points),
        "focus": [b for b in brief if b[1] > 37080 and b[0] < 39205],
        "mirror": [b for b in brief if b[1] > 26800 and b[0] < 27800],
        "alternation": [b for b in brief if b[1] > 78775 and b[0] < 79695],
    }


def main():
    db = sqlite3.connect(
        (BASE / "preview/catalog.sqlite").as_uri() + "?mode=ro", uri=True
    )
    result = {}
    for (raw,) in db.execute("select data from tracks order by id"):
        t = json.loads(raw)
        if t["title"] not in ("メーベル", "MIRROR"):
            continue
        chart, samples, sha = track(t)
        runs = {
            method: summarize(chart, run(chart, method), samples) for method in METHODS
        }
        sweep = {
            str((s, g)): summarize(chart, run(chart, "hybrid", s, g), samples)
            for s in (0.75, 1, 1.25)
            for g in (80, 120, 160)
        }
        grid = {
            method: [
                summarize(chart, run(chart, method, scale), samples)
                for scale in (0.75, 1, 1.25)
            ]
            for method in METHODS[2:]
        }
        for summary in [
            *runs.values(),
            *sweep.values(),
            *(s for group in grid.values() for s in group),
        ]:
            if t["title"] == "MIRROR":
                summary.pop("alternation")
                summary.pop("focus")
            else:
                summary.pop("mirror")
        result[t["title"]] = {"sha256": sha, "runs": runs, "sweep": sweep, "grid": grid}
    assert len(result) == 2
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
