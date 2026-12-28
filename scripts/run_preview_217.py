"""Run the isolated 2.17 listening catalog, never the normal preparation queue."""

import argparse
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--revised", action="store_true", help="Abrir revisão de ritmo e transições"
    )
    revised = parser.parse_args().revised
    port = "8777" if revised else "8775"
    base = ROOT / ".local" / ("217b" if revised else "217")
    profile = base / "profile.json"
    db = base / "preview"
    binary = base / "build" / ("krk-service.exe" if os.name == "nt" else "krk-service")
    for required in (
        binary,
        profile,
        db / "catalog.sqlite",
        db / "CANCEL",
        base / "web" / "index.html",
    ):
        if not required.is_file():
            raise SystemExit(f"Prévia indisponível. Ausente {required}")
    config = json.loads(profile.read_text(encoding="utf8"))
    if (
        config.get("processing_enabled") is not False
        or Path(config["lock_root"]).resolve() != db.resolve()
        or config.get("version") != "studio-2.17"
    ):
        raise SystemExit("A prévia exige catálogo isolado e preparo pausado.")
    os.chdir(ROOT)
    print(f"Prévia 2.17 em http://127.0.0.1:{port}", flush=True)
    os.execv(
        binary,
        [
            str(binary),
            "--port",
            port,
            "--web",
            str(base / "web"),
            "--root",
            str(db),
            "--config",
            str(profile),
        ],
    )


if __name__ == "__main__":
    main()
