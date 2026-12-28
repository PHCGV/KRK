"""Read-only follow-up to the hybrid experiment. No publication or queue access."""

import csv
import json
import sqlite3
import sys
from collections import Counter
from itertools import groupby

import numpy as np
import soundfile as sf
from experiment_simplification import (
    BASE,
    blocks,
    hybrid,
    run,
    smooth,
    summarize,
    track,
)
from melodic_rules import periodicity
from scipy.signal import resample_poly


def islands(chart):
    # Never compare across a rejected event, a line boundary or a dropped target.
    for x in blocks(chart, 120):
        pairs = list(zip(x, hybrid(x, 1), strict=True))
        for ok, items in groupby(pairs, lambda p: p[1] is not None):
            if ok:
                yield list(items)


def inspect_notes(chart, samples, signal, events, scale=1):
    result = {}
    for pairs in islands(chart):
        x = [n for n, _ in pairs]
        for i, (n, m) in enumerate(pairs):
            if n.d >= 120 or any(
                0 <= j < len(x) and pairs[j][1] == m for j in (i - 1, i + 1)
            ):
                continue
            left = pairs[i - 1][1] if i else None
            right = pairs[i + 1][1] if i + 1 < len(x) else None
            votes = [smooth(x, i, r * scale, True) for r in (90, 180, 300)]
            candidate = max(set(votes), key=votes.count)
            if (
                votes.count(candidate) < 2
                or candidate == m
                or candidate not in (left, right)
            ):
                candidate = None
            # Protect alternating runs of at least four and their internal notes.
            chain = any(
                x[j].m == x[j + 2].m != x[j + 1].m == x[j + 3].m
                for j in range(max(i - 3, 0), min(i + 1, len(x) - 3))
            )
            points = [y for ms, y in samples.items() if n.a <= ms < n.b]
            yin = periodicity(signal, n)
            hits = sum(abs(y - m) <= 0.6 for y in points)
            y_hits = sum(abs(y - m) <= 0.6 for y in yin)
            support = hits >= 2 or y_hits >= 2
            # A stable off-target contour is a pitch conflict, not a deletion.
            conflict = (
                len(points) >= 3
                and len(yin) >= 2
                and abs(np.median(points) - np.median(yin)) < 1
                and abs(np.median(points) - m) > 2
            )
            direction = np.array([q["target_midi"] for q in events[n.a]["curve"]])
            glide = (
                len(direction) >= 5
                and abs(direction[-1] - direction[0]) >= 2
                and np.mean(
                    np.sign(direction[-1] - direction[0]) * np.diff(direction) >= -0.1
                )
                >= 0.75
            )
            e = events[n.a]
            span = float(np.ptp([p["target_midi"] for p in e["curve"]]))
            adjacent = min(
                [
                    n.a - x[i - 1].b if i else 999,
                    x[i + 1].a - n.b if i + 1 < len(x) else 999,
                ]
            )
            if chain:
                reason = "alternância"
            elif support:
                reason = "altura sustentada"
            elif candidate is None:
                reason = "sem consenso de escala"
            elif hits or y_hits:
                reason = "apoio parcial"
            elif adjacent > 60:
                reason = "intervalo longo"
            elif n.d <= 60 or span >= 1.5 or n.confidence < 0.5:
                reason = "revisar"
            else:
                reason = "inconclusiva"
            result[n.a] = {
                "start_ms": n.a,
                "end_ms": n.b,
                "ms": n.d,
                "midi": m,
                "source": e["method"],
                "left": left,
                "right": right,
                "scales": "/".join(map(str, votes)),
                "candidate": candidate,
                "chain": chain,
                "conflict": bool(conflict),
                "glide": bool(glide),
                "dual": len(points),
                "dual_hits": hits,
                "yin": len(yin),
                "yin_hits": y_hits,
                "range_st": round(span, 2),
                "swift": round(n.confidence, 3),
                "reason": reason,
            }
    return result


def simulate(chart, rows, mode):
    bars = []
    for pairs in islands(chart):
        last = None
        for n, m in pairs:
            row = rows.get(n.a)
            if row and row["candidate"] is not None:
                if (
                    mode == "vote"
                    or (mode == "guard" and not row["chain"])
                    or (
                        mode == "safe"
                        and row["reason"] == "revisar"
                        and not row["conflict"]
                        and not row["glide"]
                        and abs(m - row["candidate"]) == 1
                    )
                ):
                    m = row["candidate"]
                elif mode == "review" and row["reason"] == "revisar":
                    last = None
                    continue
                elif (
                    mode == "small"
                    and row["reason"] == "revisar"
                    and abs(m - row["candidate"]) <= 2
                ):
                    m = row["candidate"]
            if m != last:
                bars.append([])
            bars[-1].append((n, m))
            last = m
    return bars


def main():
    db = sqlite3.connect(
        (BASE / "preview/catalog.sqlite").as_uri() + "?mode=ro", uri=True
    )
    writer = None
    for (raw,) in db.execute("select data from tracks order by id"):
        t = json.loads(raw)
        name = t["title"]
        if name not in ("メーベル", "MIRROR"):
            continue
        chart, samples, sha = track(t)
        key = t["publication"]["artifacts"]
        path = (
            BASE
            / "preview"
            / json.loads(
                db.execute(
                    "select data from artifacts where id=?", (key["vocals"],)
                ).fetchone()[0]
            )["path"]
        )
        audio, sr = sf.read(path, always_2d=True)
        signal = resample_poly(audio.mean(axis=1), 16000, sr)
        p = json.loads((BASE / "preview" / (key["prediction"] + ".json")).read_text())
        events = {round(e["start"] * 1000): e for e in p["melody_events"]}
        original = run(chart, "hybrid")
        print(name, sha, file=sys.stderr)
        for scale in (1, 0.75, 1.25):
            rows = inspect_notes(chart, samples, signal, events, scale)
            assert set(rows) == {
                b[0][0].a for b in original if b[-1][0].b - b[0][0].a < 120
            }
            assert simulate(chart, rows, "baseline") == original
            print(scale, Counter(r["reason"] for r in rows.values()), file=sys.stderr)
            for mode in ("baseline", "vote", "guard", "small", "review", "safe"):
                bars = simulate(chart, rows, mode)
                s = summarize(chart, bars, samples)
                lo, hi = (62496, 63660) if name == "MIRROR" else (78775, 79695)
                control = [b[0][1] for b in bars if b[0][0].a < hi and b[-1][0].b > lo]
                print(
                    mode,
                    {k: v for k, v in s.items() if k not in ("focus", "alternation")},
                    control,
                    file=sys.stderr,
                )
            if scale == 1:
                if writer is None:
                    writer = csv.DictWriter(
                        sys.stdout, fieldnames=["song", *next(iter(rows.values()))]
                    )
                    writer.writeheader()
                for row in rows.values():
                    writer.writerow(dict(song=name, **row))


if __name__ == "__main__":
    main()
