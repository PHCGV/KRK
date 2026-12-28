"""Verify every packaged file against its recorded SHA-256 hash."""
import argparse
import hashlib
import json
from pathlib import Path


def digest(path):
    result = hashlib.sha256()
    with path.open('rb') as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b''):
            result.update(chunk)
    return result.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parent.parent)
    root = parser.parse_args().root.resolve()
    manifest = json.loads((root / 'manifest.json').read_text())
    for name, expected in manifest['files'].items():
        path = (root / name).resolve()
        if not path.is_relative_to(root):
            raise ValueError(f'Path outside package: {name}')
        if not path.is_file() or digest(path) != expected:
            raise ValueError(f'Missing or modified file: {name}')
    profile = json.loads((root / 'assets/voice-b/profile.json').read_text())
    reference = root / 'assets/voice-b' / profile['reference_file']
    if digest(reference) != profile['reference_sha256']:
        raise ValueError('Voice B reference does not match approved profile')
    if manifest['files']['assets/approved/brag.mp4'] != manifest['canonical_video_sha256']:
        raise ValueError('Canonical video hash mismatch')
    print(f"Integrity OK: {len(manifest['files'])} files; approved MP4 and voice B preserved.")


if __name__ == '__main__':
    main()
