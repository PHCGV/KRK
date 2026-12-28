"""Restore the private Fedora PC snapshot in a clean KRK checkout."""
import argparse
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import tempfile
import zipfile
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TAG = "snapshot-2026-12-28"
SHA = "76eaeea252188e16665e3a7e75884b4cc09954d5c27167b32e2e82373d0c70f9"
TARGETS = (".local", "apps/web/dist", "musicas para teste")


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def relocate(value, old):
    if isinstance(value, str):
        return value.replace(old + "/", str(ROOT) + "/")
    if isinstance(value, list):
        return [relocate(item, old) for item in value]
    if isinstance(value, dict):
        return {k: relocate(v, old) for k, v in value.items()}
    return value


def catalog(path, old, files, stage):
    with closing(sqlite3.connect(path)) as db, db:
        if db.execute("PRAGMA integrity_check").fetchone() != ("ok",):
            raise ValueError(path)
        for raw, in db.execute("SELECT data FROM artifacts"):
            record = json.loads(raw)
            name = (path.parent / record["path"]).relative_to(stage)
            if files.get(str(name)) != record["sha256"]:
                raise ValueError(name)
        for table in ("tracks", "jobs", "attempts", "sessions"):
            for key, raw in db.execute(f"SELECT id,data FROM {table}").fetchall():
                data = json.loads(raw)
                updated = relocate(data, old)
                if data != updated:
                    db.execute(f"UPDATE {table} SET data=? WHERE id=?", (json.dumps(updated), key))
        print(path.relative_to(stage), db.execute("SELECT count(*) FROM tracks").fetchone()[0], "faixas")


def restore(archive, stage):
    if digest(archive) != SHA:
        raise ValueError("SHA-256 incorreto. Baixe novamente o pacote original.")
    with zipfile.ZipFile(archive) as z:
        manifest = json.loads(z.read("manifest.json"))
        files, old = manifest["files"], manifest["root"]
        if shutil.disk_usage(stage).free < sum(z.getinfo(h).file_size for h in files.values()):
            raise OSError("Espaço insuficiente para restaurar o KRK.")
        copies = {}
        for name, h in files.items():
            if ".." in Path(name).parts or not any(Path(name).is_relative_to(t) for t in TARGETS):
                raise ValueError(name)
            dest = stage / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            if h in copies:
                shutil.copyfile(copies[h], dest)
            else:
                with z.open(h) as src, dest.open("xb") as out:
                    shutil.copyfileobj(src, out, 1024 * 1024)
                copies[h] = dest
            if digest(dest) != h:
                raise ValueError(name)
            if dest.name == "krk-service":
                dest.chmod(0o700)
    local = stage / ".local"
    for path in local.rglob("catalog.sqlite"):
        catalog(path, old, files, stage)
    for path in [*local.glob("*.json"), *local.glob("*/profile.json")]:
        data = relocate(json.loads(path.read_text()), old)
        path.write_text(json.dumps(data, ensure_ascii=False))
    studio = json.loads((local / "studio.json").read_text())
    studio.update(processing_enabled=False, authorized_download=False, lock_root=str(ROOT / ".local/data"))
    (local / "playback.json").write_text(json.dumps(studio))
    for target in TARGETS:
        (stage / target).rename(ROOT / target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, help="krk-pc.zip já baixado")
    args = parser.parse_args()
    for name in TARGETS:
        path = ROOT / name
        if path.exists() or path.is_symlink() or path.resolve() != path:
            raise SystemExit(f"Use um clone novo. Destino já existe ou é um link: {path}")
    os.umask(0o077)
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        stage = Path(tmp)
        archive = args.archive or stage / "krk-pc.zip"
        if not args.archive:
            print("Baixando o pacote privado do KRK (788 MiB)...", flush=True)
            subprocess.run(["gh", "release", "download", TAG, "-R", "PHCGV/KRK",
                            "-p", archive.name, "-D", tmp], check=True)
        restore(archive, stage)
    print("Para iniciar a alpha, execute python3 -B scripts/run_alpha.py")


if __name__ == "__main__":
    main()
