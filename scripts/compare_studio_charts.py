"""Audit the same recording across two Studio preparations, without exporting lyrics."""

import argparse
import json
from pathlib import Path


def audit(before, after):
    if not before.get("track_id") or any(
        before[key] != after[key] for key in ("track_id", "duration", "time_base")
    ):
        raise ValueError("As previsões precisam pertencer à mesma gravação e ao mesmo relógio.")
    events = after["melody_events"]
    rows = []
    for kind, intervals in (
        ("gap", before["chart_diagnostics"]["lead_gaps"]),
        (
            "conflict",
            [
                (n["start"], n["end"])
                for n in before["melody_events"]
                if n["eligibility"] == "preview-only"
            ],
        ),
    ):
        for start, end in intervals:
            cursor, recovered, longest, pending = start, 0, 0, 0
            for event in events:
                a, b = max(event["start"], start), min(event["end"], end)
                if a >= b:
                    continue
                if event["eligibility"] == "preview-only":
                    pending += b - a
                if event["eligibility"] != "eligible":
                    continue
                if a < cursor - 1e-9:
                    raise ValueError("Barras sobrepostas ou fora de ordem")
                longest = max(longest, a - cursor)
                recovered += b - a
                cursor = b
            rows.append(
                {
                    "kind": kind,
                    "start": start,
                    "end": end,
                    "recovered_seconds": recovered,
                    "longest_uncovered": max(longest, end - cursor),
                    "review_seconds": pending,
                }
            )
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    args = parser.parse_args()
    print(
        json.dumps(
            audit(*(json.loads(file.read_text(encoding="utf8")) for file in (args.before, args.after))),
            indent=2,
        )
    )
