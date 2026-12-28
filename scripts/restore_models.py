"""Download the optional Studio 2.14 processing resources, checking every digest."""
import json
import os
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path

from restore_pc import ROOT, digest


def install(path, url, expected):
    if path.exists():
        if digest(path) != expected:
            raise ValueError(f"Modelo local diferente, preservado: {path}")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as folder:
        temp = Path(folder) / "download"
        subprocess.run(["curl", "-q", "--fail", "--location", "--proto", "=https",
                        "--retry", "2", "--connect-timeout", "30", "--silent",
                        "--show-error", "--output", str(temp), url], check=True)
        if digest(temp) != expected:
            raise ValueError(f"SHA-256 incorreto: {path.name}")
        os.link(temp, path)


def main():
    models = json.loads(Path(__file__).with_name("studio-models.json").read_text())
    profile = json.loads((ROOT / ".local/studio.json").read_text())
    music = ROOT / ".local/music"
    music.mkdir(parents=True, exist_ok=True)
    for name, (url, checksum) in models.items():
        print(name, flush=True)
        if name == ".local/music/game.zip":
            with tempfile.TemporaryDirectory(dir=music) as folder:
                archive = Path(folder) / "game.zip"
                install(archive, url, checksum)
                with zipfile.ZipFile(archive) as z:
                    for item in z.infolist():
                        if item.is_dir():
                            continue
                        dest = music / item.filename
                        if not dest.exists():
                            dest.parent.mkdir(parents=True, exist_ok=True)
                            with z.open(item) as src, dest.open("xb") as out:
                                shutil.copyfileobj(src, out)
        else:
            install(ROOT / name, url, checksum)
    for name, expected in profile["singing"]["models"].items():
        if digest(music / name) != expected:
            raise ValueError(name)
    print("Modelos do Studio conferidos.")


if __name__ == "__main__":
    main()
