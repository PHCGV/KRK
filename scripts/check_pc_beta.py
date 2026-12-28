"""Read-only checks for the local calibration corpus. Run from the repository root."""
import argparse
import hashlib
import json
import sqlite3
import subprocess
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(".local/data").resolve()
OUT = Path(".local/beta-pc")
ACTIVE = {"processing", "queued", "importing"}


def artifact(db, key, track_id):
    row = db.execute("SELECT data FROM artifacts WHERE id=?", (key,)).fetchone()
    if not row:
        raise ValueError(f"Artefato ausente {key}")
    info = json.loads(row[0])
    path = (ROOT / info["path"]).resolve()
    if info["track_id"] != track_id or not path.is_relative_to(ROOT):
        raise ValueError("Artefato fora da faixa")
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != info["sha256"]:
        raise ValueError(f"Conteúdo divergente {key}")
    return path


def check(db, track):
    ids = track["publication"]["artifacts"]
    paths = [artifact(db, ids[k], track["id"]) for k in ("prediction", "vocals", "instrumental")]
    result = subprocess.run(["node", OUT / "audit.cjs", *paths], capture_output=True,
                            timeout=300, text=True, check=False)
    if result.returncode:
        raise ValueError(result.stderr[:600])
    return json.loads(result.stdout)


def refresh(db, corpus, cache):
    jobs = [json.loads(r[0]) for r in db.execute("SELECT data FROM jobs ORDER BY rowid DESC")]
    tracks = {}
    for (raw,) in db.execute("SELECT data FROM tracks"):
        track = json.loads(raw)
        tracks[track["sha256"]] = track
    busy = db.execute("SELECT 1 FROM sessions WHERE json_extract(data,'$.state') IN ('ready','draining')").fetchone()
    pending = False
    rows = []
    for item in corpus:
        sha = item["sha256"]
        track = tracks.get(sha, {})
        job = next((j for j in jobs if j.get("source_sha256") == sha or
                    (not j.get("source_sha256") and j.get("filename") == Path(item["path"]).name)), {})
        pub = track.get("publication") or {}
        state = job.get("state", track.get("state", "ausente"))
        row = dict(title=track.get("title") or job.get("title") or item["path"], state=state,
                   stage=job.get("next"), message=job.get("message"), practice=pub.get("practice", False))
        rows.append(row)
        if state in ACTIVE:
            pending = True
        elif pub and (state == "ready" or pub.get("practice")):
            key = pub["artifacts"]["prediction"]
            row["reference"] = key
            if key not in cache:
                if busy:
                    pending = True
                    continue
                try:
                    cache[key] = {"audit": check(db, track)}
                except (ValueError, KeyError, OSError, subprocess.TimeoutExpired) as exc:
                    cache[key] = {"error": str(exc)}
            row.update(cache[key])
    return pending, rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--watch", action="store_true")
    args = parser.parse_args()
    corpus = json.loads(Path("experiments/stage-1/runs/corpus-technical.json").read_text())["tracks"]
    corpus = [t for t in corpus if t["split"] == "calibration"]
    db = sqlite3.connect((ROOT / "catalog.sqlite").as_uri() + "?mode=ro", uri=True, timeout=10)
    cache = {}
    previous = None
    while True:
        pending, rows = refresh(db, corpus, cache)
        if rows != previous:
            report = {"updated": datetime.now().astimezone().isoformat(), "tracks": rows}
            tmp = OUT / "checks.tmp"
            tmp.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
            tmp.replace(OUT / "checks.json")
            print(report["updated"], [(r["title"], r["stage"] or r["state"], "audit" in r) for r in rows], flush=True)
            previous = rows
        if not args.watch or not pending:
            return int(any("audit" not in row for row in rows))
        time.sleep(20)


if __name__ == "__main__":
    raise SystemExit(main())
