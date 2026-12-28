"""Create project-local Python 3.11 environments using the checked-in lockfiles."""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workers', action='store_true', help='Also install optional model environments (large)')
    parser.add_argument('--wheelhouse', type=Path, help='Install entirely offline from previously downloaded native wheels')
    args = parser.parse_args()
    if sys.version_info[:2] != (3, 11):
        parser.error('Run with Python 3.11 (Linux: python3.11; Windows: py -3.11)')
    environments = ['core', 'melody'] + (['separation', 'transcription', 'alignment', 'reading'] if args.workers else [])
    paths = {}
    for name in environments:
        directory = ROOT / ('.venv-' + name)
        executable = directory / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
        if not executable.exists():
            subprocess.run([sys.executable, '-m', 'venv', str(directory)], check=True)
        command = [str(executable), '-m', 'pip', 'install', '--require-hashes', '-r', str(ROOT / 'requirements' / (name + '.lock'))]
        if args.wheelhouse:
            command += ['--no-index', '--find-links', str(args.wheelhouse.resolve())]
        subprocess.run(command, check=True)
        paths[name] = str(executable)
    from krk_lab.storage import read_json, write_json
    config = read_json(ROOT / 'config.json')
    mapping = {'normalize': 'core', 'separate': 'separation', 'transcribe': 'transcription',
               'align': 'alignment', 'melody': 'melody', 'reading': 'reading'}
    config['python'] = {stage: paths[environment] for stage, environment in mapping.items() if environment in paths}
    target = ROOT / 'config.runtime.json'
    if target.exists():
        print('Existing config.runtime.json preserved. Runtime paths:', json.dumps(config['python'], indent=2))
    else:
        write_json(target, config)
        print(f'Runtime configuration: {target}')


if __name__ == '__main__':
    main()
