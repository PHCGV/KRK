"""Generate machine-local product configuration from the existing lab setup."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / 'experiments/stage-1'
sys.path.insert(0, str(LAB))
from krk_lab.storage import write_json


def configure(source, destination, processing=True):
    config = json.loads(source.read_text(encoding='utf-8'))
    config['model_root'] = str((source.parent / config['model_root']).resolve())
    config.update(processing_enabled=processing, lock_root=str(LAB / 'runs'))
    acquisition = ROOT / 'workers/.venv-acquisition' / ('Scripts/python.exe' if sys.platform == 'win32' else 'bin/python')
    if acquisition.is_file():
        config['python']['acquisition'] = str(acquisition)
    # Adapter changes invalidate cached product stages even if model names match.
    signature = hashlib.sha256()
    for path in sorted([*(LAB / 'krk_lab').glob('*.py'), *(ROOT / 'workers').glob('*.py')]):
        signature.update(path.name.encode())
        signature.update(path.read_bytes())
    config['adapter_revision'] = signature.hexdigest()
    write_json(destination, config)
    return config


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--lab-config', type=Path, default=LAB / 'config.runtime.json')
    parser.add_argument('--output', type=Path, default=ROOT / '.local/config.json')
    parser.add_argument('--import-only', action='store_true')
    args = parser.parse_args()
    configure(args.lab_config.resolve(), args.output.resolve(), not args.import_only)
    print(f'Configuração local: {args.output}')
