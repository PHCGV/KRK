"""Start the configured PC application on loopback, or check its local installation."""

import argparse
import json
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / ".local"
sys.path.insert(0, str(ROOT / "experiments/stage-1"))
from krk_lab.rmvpe import verify
from krk_lab.storage import digest


def installation():
    binary = LOCAL / "build" / ("krk-service.exe" if os.name == "nt" else "krk-service")
    config = LOCAL / "studio.json"
    for path in (config, binary, ROOT / "apps/web/dist/index.html"):
        if not path.is_file():
            raise FileNotFoundError(path)
    settings = json.loads(config.read_text(encoding="utf8"))
    for command in ("ffmpeg", "ffprobe"):
        if not shutil.which(command):
            raise RuntimeError("Comando ausente: " + command)
    for interpreter in set(settings["python"].values()):
        if not Path(interpreter).is_file():
            raise FileNotFoundError(interpreter)
    if expected := settings["singing"].get("presence_sha256"):
        if digest(ROOT / "workers" / "vocal_presence.npz") != expected:
            raise RuntimeError("Modelo de presença vocal alterado.")
    if expected := settings["singing"].get("transition_sha256"):
        if digest(ROOT / "workers" / "transition_evidence.npz") != expected:
            raise RuntimeError("Modelo de transições alterado.")
    for name, expected in settings["singing"]["models"].items():
        path = LOCAL / "music" / name
        if digest(path) != expected:
            raise RuntimeError(f"Modelo alterado: {name}")
    if folder := settings["singing"].get("rmvpe"):
        verify(Path(folder) / "rmvpe_rvc.py", Path(folder) / "rmvpe.pt")
    for stems in settings["singing"].get("stems", {}).values():
        for item in stems["files"].values():
            if digest(Path(item["path"])) != item["sha256"]:
                raise RuntimeError("Pista de referência alterada.")
    base = Path(settings["model_root"])
    models = settings["models"]
    for name in (
        models["separation"],
        "955717e8-8726e21a.th",
        models["transcription"],
        models["alignment"]["pt"],
        models["alignment"]["en"],
    ):
        if not (base / name).exists():
            raise FileNotFoundError(base / name)
    if not shutil.which("node"):
        print("Node ausente. A importação do YouTube exige Node 22 ou superior.")
    if not settings.get("processing_enabled") or (Path(settings["lock_root"]) / "CANCEL").exists():
        print("Preparação pausada. O catálogo permanece acessível.")
    return binary, config


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--playback-only", action="store_true", help="Usar o catálogo restaurado sem processar novas faixas")
    args = parser.parse_args()
    if args.playback_only:
        binary = LOCAL / "build/krk-service"
        profile = LOCAL / "playback.json"
        db = LOCAL / "data"
        web = ROOT / "apps/web/dist"
        for path in (binary, profile, db / "catalog.sqlite", web / "index.html"):
            if not path.is_file():
                raise SystemExit(f"Restaure o pacote do PC primeiro. Ausente {path}")
        settings = json.loads(profile.read_text())
        if settings.get("processing_enabled") is not False or Path(settings["lock_root"]).resolve() != db:
            raise SystemExit("O perfil de reprodução deve manter a fila pausada.")
        if args.check:
            raise SystemExit(0)
        os.chdir(ROOT)
        os.execv(binary, [str(binary), "--web", str(web), "--config", str(profile),
                          "--root", str(db), "--port", "8770"])
    try:
        binary, config = installation()
        if args.check:
            print("Arquivos locais do KRK Studio verificados.")
        else:
            os.chdir(ROOT)
            print("Endereço local do KRK Studio http://127.0.0.1:8770", flush=True)
            os.execv(binary, [str(binary), "--config", str(config), "--port", "8770"])
    except (OSError, ValueError, KeyError, RuntimeError) as exc:
        raise SystemExit(f"Confira docs/krk-studio.md. {exc}")
