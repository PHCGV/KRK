"""Verify actual worker imports and local model hashes, without processing songs."""
import argparse
import datetime
import os
from pathlib import Path
import subprocess
import sys

from krk_lab import SCHEMA
from krk_lab.pipeline import LAB, validate_config
from krk_lab.storage import contained, digest, read_json, write_json

OFFLINE = """import socket
def offline(*args, **kwargs):
    raise RuntimeError('Network disabled in preflight')
socket.create_connection = offline
socket.socket.connect = offline
"""

PROBES = {
    'normalize': "import psutil,subprocess; subprocess.run(['ffmpeg','-version'],check=True,stdout=subprocess.DEVNULL); subprocess.run(['ffprobe','-version'],check=True,stdout=subprocess.DEVNULL)",
    'separate': "import onnx,onnxruntime; from audio_separator.separator.architectures.mdx_separator import MDXSeparator; assert 'CPUExecutionProvider' in onnxruntime.get_available_providers()",
    'transcribe': "from faster_whisper import WhisperModel; import ctranslate2; assert 'int8' in ctranslate2.get_supported_compute_types('cpu')",
    'align': "import whisperx.alignment,torch; assert torch.version.cuda is None",
    'melody': "import librosa; assert callable(librosa.pyin)",
    'reading': "from sudachipy import dictionary; assert dictionary.Dictionary(dict='core').create().tokenize('日本語')",
}


def check_process(executable, code, timeout=120):
    env = dict(os.environ, HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1',
               HF_HUB_DISABLE_TELEMETRY='1', CUDA_VISIBLE_DEVICES='-1', OMP_NUM_THREADS='2')
    try:
        completed = subprocess.run([str(executable), '-c', OFFLINE + code], env=env,
                                   capture_output=True, text=True, encoding='utf-8',
                                   errors='replace', timeout=timeout, check=False)
        return {'status': 'ready' if completed.returncode == 0 else 'failed',
                'executable': str(executable), 'exit_code': completed.returncode,
                'detail': (completed.stderr + completed.stdout)[-6000:]}
    except (OSError, subprocess.TimeoutExpired) as error:
        return {'status': 'failed', 'executable': str(executable), 'detail': str(error)}


def check_models(root, required):
    errors, count = [], 0
    try:
        resources = read_json(root / 'licenses.json')['resources']
        for name in required:
            if name not in resources:
                errors.append(f'Missing provenance: {name}')
        for name, record in resources.items():
            path = contained(root, name)
            if not path.is_file() or path.stat().st_size != record['bytes'] or digest(path) != record['sha256']:
                errors.append(f'Missing or mismatched model resource: {name}')
            else:
                count += 1
    except (OSError, ValueError, KeyError, TypeError) as error:
        errors.append(str(error))
    return {'status': 'failed' if errors else 'ready', 'verified_files': count,
            'errors': errors, 'license_review': 'not-evaluated'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, default=LAB / 'config.runtime.json')
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    config = read_json(args.config)
    validate_config(config)
    checks = {}
    for stage, code in PROBES.items():
        checks[stage] = check_process(config.get('python', {}).get(stage, sys.executable), code)
        print(f"{stage}: {checks[stage]['status']}", flush=True)
    root = LAB / config['model_root']
    required = [config['models']['separation'], 'download_checks.json', 'mdx_model_data.json', 'vr_model_data.json',
                f"{config['models']['transcription']}/model.bin", f"{config['models']['transcription']}/tokenizer.json"]
    for name in config['models']['alignment'].values():
        required += [f'{name}/config.json', f'{name}/vocab.json',
                     f"{name}/{'model.safetensors' if (root / name / 'model.safetensors').exists() else 'pytorch_model.bin'}"]
    checks['models'] = check_models(root, required)
    checks['tokenizers'] = {'status': 'ready' if all((root / 'nltk_data/tokenizers/punkt_tab/english' / name).is_file()
                            for name in ('abbrev_types.txt', 'collocations.tab', 'ortho_context.tab', 'sent_starters.txt')) else 'failed'}
    ready = all(check['status'] == 'ready' for check in checks.values())
    result = {'schema': SCHEMA, 'kind': 'technical-preflight', 'ready': ready, 'checks': checks,
              'created_at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
              'scope': 'Imports and local integrity only; not musical accuracy, hardware acceptance or legal review'}
    if args.out:
        write_json(args.out, result)
    print(f"models: {checks['models']['status']}; tokenizers: {checks['tokenizers']['status']}; ready: {ready}")
    return 0 if ready else 1


if __name__ == '__main__':
    raise SystemExit(main())
