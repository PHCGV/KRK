import array
import math
import shutil
import subprocess
import sys
import wave
from pathlib import Path

from . import SCHEMA
from .storage import digest

INITIAL = {
    'Ado - MIRROR.mp3': ('ja', 'calibration'),
    'Ado - うっせぇわ.mp3': ('ja', 'calibration'),
    '【Ado】メーベル 歌いました.mp3': ('ja', 'calibration'),
    'Hitorie - アンノウン・マザーグース.mp3': ('ja', 'calibration'),
    'パメラ／バルーン (self cover).mp3': ('ja', 'calibration'),
    'Kendrick Lamar - i.mp3': ('en', 'calibration'),
    'Alright.mp3': (None, 'calibration'),
    '【Ado】シャルル Prod. by キタニタツヤ.mp3': ('ja', 'evaluation'),
    '【Ado】モンストロ（Monstruo）.mp3': ('ja', 'evaluation'),
    'Yorushika - DARMA GRAND PRIX.mp3': ('ja', 'evaluation'),
}


def command(args, timeout=1800):
    result = subprocess.run(args, capture_output=True, text=True, encoding='utf-8',
                            errors='replace', timeout=timeout, check=False)
    if result.returncode:
        raise RuntimeError(f'{args[0]} exited {result.returncode}: {result.stderr[-4000:]}')
    return result.stdout


def probe(path: Path):
    import json
    data = json.loads(command(['ffprobe', '-v', 'error', '-show_format', '-show_streams',
                               '-of', 'json', str(path.resolve())]))
    streams = [s for s in data['streams'] if s['codec_type'] == 'audio']
    if not streams:
        raise ValueError('No audio stream')
    audio = streams[0]
    duration = float(audio.get('duration', data['format'].get('duration', 0)))
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError('Invalid duration')
    return {'duration': duration, 'codec': audio['codec_name'],
            'sample_rate': int(audio['sample_rate']), 'channels': audio['channels'],
            'tags': data['format'].get('tags', {})}


def decode(path: Path):
    command(['ffmpeg', '-nostdin', '-v', 'error', '-xerror', '-err_detect', 'explode',
             '-i', str(path.resolve()), '-map', '0:a:0', '-f', 'null', '-'])


def inventory(root: Path):
    root = root.resolve()
    if not root.is_dir():
        raise ValueError(f'Corpus directory not found: {root}')
    tracks = []
    for path in sorted(root.rglob('*')):
        if path.suffix.lower() not in {'.mp3', '.wav', '.flac', '.m4a', '.ogg'} or not path.is_file():
            continue
        sha = digest(path)
        language, split = INITIAL.get(path.name, (None, None))
        track = {'id': 'sha256:' + sha, 'path': path.relative_to(root).as_posix(),
                 'sha256': sha, 'bytes': path.stat().st_size,
                 'language_candidate': language, 'language': None, 'split': split,
                 'recording': {'performer': None, 'version': None, 'synthetic_voice': None},
                 'authorization': {'status': 'pending', 'source': None, 'evidence': None},
                 'reviewed': False, 'features': []}
        try:
            track['media'] = probe(path)
            decode(path)
            track['decode'] = {'status': 'valid', 'method': 'ffmpeg-full-decode'}
        except (RuntimeError, ValueError, OSError, subprocess.TimeoutExpired) as error:
            track['decode'] = {'status': 'invalid', 'reason': str(error)}
        tracks.append(track)
    missing = sorted(set(INITIAL) - {Path(t['path']).name for t in tracks})
    return {'schema': SCHEMA, 'kind': 'corpus', 'tracks': tracks, 'missing_initial': missing,
            'complete': len(tracks) >= 10 and not missing and all(t['decode']['status'] == 'valid' for t in tracks),
            'note': 'Candidate metadata is not listening review or authorization.'}


def normalize(source: Path, destination: Path, sample_rate=16000, channels=1):
    if source.resolve() == destination.resolve():
        raise ValueError('Original audio must never be overwritten')
    if destination.exists():
        raise ValueError('Output already exists')
    destination.parent.mkdir(parents=True, exist_ok=True)
    media = probe(source)
    required = int(media['duration'] * sample_rate * channels * 2 * 1.1) + 1024 * 1024
    if shutil.disk_usage(destination.parent).free < required:
        raise OSError('Insufficient disk space for PCM output')
    decode(source)
    command(['ffmpeg', '-nostdin', '-v', 'error', '-xerror', '-i', str(source.resolve()),
             '-map', '0:a:0', '-vn', '-ac', str(channels), '-ar', str(sample_rate),
             '-c:a', 'pcm_s16le', '-n', str(destination.resolve())])
    result = probe(destination)
    if abs(media['duration'] - result['duration']) > .15:
        raise ValueError('Normalization changed the recording timeline')
    return result


def mix_stems(accompaniment: Path, second_stem: Path, destination: Path):
    """Add two aligned experimental stems and cap the peak to avoid clipping."""
    accompaniment = Path(accompaniment).resolve()
    second_stem = Path(second_stem).resolve()
    destination = Path(destination).resolve()
    if accompaniment == second_stem:
        raise ValueError('Stem inputs must be different files')
    if destination in {accompaniment, second_stem}:
        raise ValueError('A mixed stem must never overwrite an input')
    if destination.exists():
        raise ValueError('Mixed-stem output already exists')

    left, right = probe(accompaniment), probe(second_stem)
    if left['sample_rate'] != right['sample_rate'] or left['channels'] != right['channels']:
        raise ValueError('Stem sample rates and channel counts must match')
    if abs(left['duration'] - right['duration']) > .02:
        raise ValueError('Stem timelines do not match')
    decode(accompaniment)
    decode(second_stem)
    destination.parent.mkdir(parents=True, exist_ok=True)
    try:
        command(['ffmpeg', '-nostdin', '-v', 'error', '-xerror',
                 '-i', str(accompaniment), '-i', str(second_stem),
                 '-filter_complex',
                 '[0:a:0][1:a:0]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,'
                 'alimiter=limit=0.95:level=0:attack=5:release=50[mix]',
                 '-map', '[mix]', '-ar', str(left['sample_rate']), '-ac', str(left['channels']),
                 '-c:a', 'pcm_f32le', '-n', str(destination)])
        mixed = probe(destination)
        decode(destination)
        if (abs(left['duration'] - mixed['duration']) > .02
            or mixed['sample_rate'] != left['sample_rate'] or mixed['channels'] != left['channels']):
            raise ValueError('Mixing changed the stem timeline or format')
        return mixed
    except Exception:
        destination.unlink(missing_ok=True)
        raise


def synthetic(path: Path, seconds=3.0, frequency=440.0, sample_rate=16000):
    """Generate owned test audio, with leading/trailing silence and bounded memory."""
    if path.exists():
        raise ValueError('Refusing to overwrite an existing signal')
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), 'wb') as audio:
        audio.setparams((1, 2, sample_rate, 0, 'NONE', 'not compressed'))
        for offset in range(0, int(seconds * sample_rate), sample_rate):
            samples = array.array('h', (int(12000 * math.sin(2 * math.pi * frequency * i / sample_rate))
                                      if .25 <= i / sample_rate < seconds - .25 else 0
                                      for i in range(offset, min(offset + sample_rate, int(seconds * sample_rate)))))
            if sys.byteorder != 'little':
                samples.byteswap()
            audio.writeframes(samples.tobytes())
