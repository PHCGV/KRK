"""Compare discrete targets against saved reference frames without re-running separation."""

import json
import sys
import time
from collections import Counter
from pathlib import Path

from discrete import reconstruct
from evaluate_studio import score_target
from krk_lab.melody import validate_events


def compare(rows, signals=None, decoder=reconstruct):
    totals = [Counter(), Counter()]
    for row in rows:
        if row["id"].endswith("-0"):
            continue
        before = row["charts"][1]
        signal = signals[row["id"]] if signals is not None else None
        after = decoder(before, signal, [])
        validate_events(after, max([n["end"] for n in after] + [1]))
        soft = set(row["soft"])
        for chart, count in zip([before, after], totals):
            notes = [e for e in chart if e["eligibility"] == "eligible"]
            count.update(clips=1, notes=len(notes))
            k = 0
            for i, p in enumerate(row["ref"], 1):
                t = i * 0.02
                while k < len(notes) and notes[k]["end"] <= t:
                    k += 1
                if k == len(notes) or notes[k]["start"] > t:
                    if p and i in soft:
                        count["weakMissing"] += 1
                elif not p:
                    count["falseTargets"] += 1
                elif abs(score_target(notes[k], t) - p) <= 0.5:
                    count["hit"] += 1
                    count["weakHit"] += int(i in soft)
    return totals


if __name__ == "__main__":
    from phrase import reconstruct as phrase_decoder

    root = Path(sys.argv[1])
    for name in ("all", "all_untrained"):
        t = time.monotonic()
        print(
            name,
            compare(
                json.loads((root / (name + ".json")).read_text()),
                decoder=phrase_decoder if "--phrase" in sys.argv else reconstruct,
            ),
            time.monotonic() - t,
            flush=True,
        )
