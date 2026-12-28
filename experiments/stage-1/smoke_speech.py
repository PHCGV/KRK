"""Optional real-model plumbing check with owned Portuguese synthetic speech.

Requires espeak-ng on PATH. This is not singing, a Vocaloid example, or an
independent musical-quality evaluation. No external lyrics or audio are fetched.
"""
import argparse
import shutil
import subprocess
import uuid
from pathlib import Path

from krk_lab.media import inventory
from krk_lab.pipeline import LAB, prepare
from krk_lab.reporting import report
from krk_lab.storage import read_json, write_json

TEXT = 'Este é um teste local de áudio. Vamos conferir as palavras e os tempos. O programa funciona neste computador.'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, default=LAB / 'config.runtime.json')
    parser.add_argument('--root', type=Path, default=LAB / 'runs/speech-smoke')
    args = parser.parse_args()
    executable = shutil.which('espeak-ng')
    if not executable:
        parser.error('Optional espeak-ng executable is required for this synthetic-speech check')
    root = args.root.resolve() / uuid.uuid4().hex[:8]
    root.mkdir(parents=True)
    source = root / 'media' / 'fala própria português.wav'
    source.parent.mkdir()
    subprocess.run([executable, '-v', 'pt-br', '-s', '130', '-w', str(source), TEXT], check=True)
    corpus = inventory(source.parent)
    track = corpus['tracks'][0]
    track.update(language_candidate='pt', split='calibration', features=['synthetic-speech-not-singing'])
    track['authorization'] = {'status': 'authorized', 'source': 'Locally authored test text rendered by espeak-ng',
                              'evidence': 'smoke_speech.py; generated fixture, not an external recording'}
    write_json(root / 'corpus.json', corpus)
    (root / 'speech.txt').write_text(TEXT, encoding='utf-8')
    lyrics = root / 'lyrics.json'
    write_json(lyrics, {'schema': 'krk.stage1/v1', 'kind': 'lyrics', 'authorized': True,
                       'source': 'Locally authored text in smoke_speech.py', 'version': '1', 'text_file': 'speech.txt'})
    config = read_json(args.config)
    config['audio_source'] = 'original'
    for path in ('transcription', 'known-lyrics'):
        result = prepare(source, track, config, root, technical=True,
                         lyrics=lyrics if path == 'known-lyrics' else None)
        print(f"{path}: {result['technical_status']} — {result['result_file']}", flush=True)
        if result['technical_status'] != 'completed':
            print(result['reasons'])
            report(root, corpus)
            return 1
    report(root, corpus)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
