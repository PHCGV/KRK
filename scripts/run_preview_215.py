"""Run the isolated 2.15 listening catalog, never the normal preparation queue."""

import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / ".local" / "215"


def main():
    profile = BASE / "profile.json"
    db = BASE / "preview"
    binary = BASE / "build" / ("krk-service.exe" if os.name == "nt" else "krk-service")
    for required in (
        binary,
        profile,
        db / "catalog.sqlite",
        db / "CANCEL",
        BASE / "web" / "index.html",
    ):
        if not required.is_file():
            raise SystemExit(f"Prévia indisponível. Ausente {required}")
    config = json.loads(profile.read_text(encoding="utf8"))
    if (
        config.get("processing_enabled") is not False
        or Path(config["lock_root"]).resolve() != db.resolve()
        or config.get("version") != "studio-2.15"
    ):
        raise SystemExit("A prévia exige catálogo isolado e preparo pausado.")
    os.chdir(ROOT)
    print("Prévia 2.15 em http://127.0.0.1:8771", flush=True)
    os.execv(
        binary,
        [
            str(binary),
            "--port",
            "8771",
            "--web",
            str(BASE / "web"),
            "--root",
            str(db),
            "--config",
            str(profile),
        ],
    )


if __name__ == "__main__":
    main()
