"""Prepare a private alpha catalog from a consistent, isolated 2.17 snapshot."""

import argparse
import hashlib
import json
import os
import shutil
import sqlite3
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / ".local/beta"
SRC = ROOT / ".local/217b"
DB = BASE / "preview"


def prepare():
    if DB.exists():
        return
    stage = BASE / ("seed-" + uuid.uuid4().hex)
    stage.mkdir(parents=True)
    (stage / "CANCEL").touch()
    with (
        sqlite3.connect(
            (SRC / "preview/catalog.sqlite").as_uri() + "?mode=ro", uri=True
        ) as source,
        sqlite3.connect(stage / "catalog.sqlite") as con,
    ):
        source.backup(con)
        if con.execute("select count(*) from jobs").fetchone()[0]:
            raise ValueError("O catálogo de ensaio contém trabalhos.")
        for key, raw in con.execute("SELECT id,data FROM artifacts").fetchall():
            rec = json.loads(raw)
            path = (SRC / "preview" / rec["path"]).resolve()
            dest = (stage / rec["path"]).resolve()
            if not dest.is_relative_to(stage) or not path.is_relative_to(
                SRC / "preview"
            ):
                raise ValueError("Caminho externo ao catálogo")
            with path.open("rb") as f:
                if hashlib.file_digest(f, "sha256").hexdigest() != rec["sha256"]:
                    raise ValueError("Artefato alterado")
            dest.parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(path, dest)
        for key, raw in con.execute("select id,data from tracks").fetchall():
            track = json.loads(raw)
            pub = track["publication"]
            old = pub["artifacts"]["prediction"]
            rec = json.loads(
                con.execute("select data from artifacts where id=?", (old,)).fetchone()[
                    0
                ]
            )
            new = str(uuid.uuid4())
            pred = json.loads((stage / rec["path"]).read_text())
            pred["version"] = "studio-3.0"
            pred["derived_from"] = rec["sha256"]
            buf = json.dumps(pred, ensure_ascii=False).encode()
            (stage / (new + ".json")).write_bytes(buf)
            rec.update(
                id=new,
                path=new + ".json",
                bytes=len(buf),
                sha256=hashlib.sha256(buf).hexdigest(),
            )
            con.execute("insert into artifacts values(?,?)", (new, json.dumps(rec)))
            pub["artifacts"]["prediction"] = new
            pub.update(id=str(uuid.uuid4()), config_version="studio-3.0")
            original = con.execute(
                "select data from artifacts where id=?",
                (track["original_artifact_id"],),
            ).fetchone()[0]
            track["original_path"] = str(DB / json.loads(original)["path"])
            con.execute("update tracks set data=? where id=?", (json.dumps(track), key))
        if con.execute("pragma integrity_check").fetchone() != ("ok",):
            raise ValueError("Banco inconsistente")
    con.close()
    config = json.loads((SRC / "profile.json").read_text())
    config.update(
        version="studio-3.0",
        processing_enabled=False,
        authorized_download=False,
        lock_root=str(DB),
    )
    (BASE / "profile.json").write_text(json.dumps(config))
    stage.rename(DB)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--prepare-only", action="store_true")
    args = parser.parse_args()
    prepare()
    config = json.loads((BASE / "profile.json").read_text())
    if (
        not (DB / "CANCEL").exists()
        or config["processing_enabled"]
        or Path(config["lock_root"]).resolve() != DB
    ):
        raise SystemExit("A prévia exige fila isolada e pausada.")
    if args.prepare_only:
        return
    exe = BASE / "build" / ("krk-service.exe" if os.name == "nt" else "krk-service")
    os.chdir(ROOT)
    os.execv(
        exe,
        list(
            map(
                str,
                [
                    exe,
                    "--port",
                    8780,
                    "--root",
                    DB,
                    "--config",
                    BASE / "profile.json",
                    "--web",
                    BASE / "web",
                ],
            )
        ),
    )


if __name__ == "__main__":
    main()
