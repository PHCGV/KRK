"""Generate an offline desktop profile. Consume only verified local assets."""

import argparse
import json
import os
from pathlib import Path

from configure import LAB, ROOT, configure, write_json
from krk_lab.rmvpe import verify
from krk_lab.storage import digest


def build(output, mirror=False):
    local = ROOT / ".local"
    py = "Scripts/python.exe" if os.name == "nt" else "bin/python"
    music = local / "music"
    python = local / "krk2" / py
    sep = local / "krk2-separator" / py
    game = music / "GAME-1.0.3-small-onnx"
    mms = music / "mms"
    files = [
        mms / "model.safetensors",
        mms / "vocab.json",
        mms / "config.json",
        *(game / (x + ".onnx") for x in ("encoder", "segmenter", "estimator", "bd2dur")),
        game / "config.json",
    ]
    for path in [python, sep, *files]:
        if not path.is_file():
            raise FileNotFoundError(path)
    config = configure(LAB / "config.runtime.json", local / "base-studio.json")
    pitch = local / "models/pitch"
    verify(pitch / "rmvpe_rvc.py", pitch / "rmvpe.pt")
    singing = {
        "rmvpe": str(pitch),
        "seed": 2026,
        "presence_sha256": digest(ROOT / "workers" / "vocal_presence.npz"),
        "transition_sha256": digest(ROOT / "workers" / "transition_evidence.npz"),
        "game": str(game),
        "mms": str(mms),
        "models": {str(x.relative_to(music)): digest(x) for x in files},
    }
    if mirror:
        folder = local / "mvp-mirror/audio"
        prov = json.loads((folder / "mirror-08-proveniencia.json").read_text())
        files = prov["inputs"]
        identity = files["original"]["sha256"]
        stems = {
            "instrumental": files["instrumental_08"],
            "all_vocals": files["demucs_all_vocals"],
            "vocals": {
                "path": str(folder / "mirror-08-vocal-complementar.wav"),
                "sha256": prov["vocal_complementary_sha256"],
            },
        }
        for f in stems.values():
            f["path"] = str((ROOT / f["path"]).resolve())
            if digest(ROOT / f["path"]) != f["sha256"]:
                raise ValueError("Pista de MIRROR 08 alterada.")
        singing["stems"] = {identity: {"files": stems, "vocal_phrases": {"phrases": prov["decisions"]}}}
        singing["experimental_text"] = [identity]
    config.update(
        version="studio-2.17",
        online_lyrics=True,
        singing=singing,
        separation={"method": "phrase-demucs"},
        threads=3,
        python={
            k: str(sep if k == "separate" else python)
            for k in ["normalize", "separate", "transcribe", "align", "melody", "reading", "acquisition"]
        },
    )
    write_json(output, config)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--output", type=Path, default=ROOT / ".local/studio.json")
    cli.add_argument("--mirror-08", action="store_true")
    args = cli.parse_args()
    build(args.output, args.mirror_08)
