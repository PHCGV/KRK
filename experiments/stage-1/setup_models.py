"""Download pinned stage-1 candidates. Inference remains local and offline."""
import argparse
import json
import zipfile
from pathlib import Path

from krk_lab.model_setup import fetch, open_url
from krk_lab.storage import contained, digest, read_json, write_json

ROOT = Path(__file__).resolve().parent
HF = {
    'transcription': ('faster-whisper-small', 'Systran/faster-whisper-small', '536b0662742c02347bc0e980a01041f333bce120', 'mit'),
    'transcription-turbo': ('faster-whisper-large-v3-turbo', 'dropbox-dash/faster-whisper-large-v3-turbo', '0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf', 'mit'),
    'transcription-large': ('faster-whisper-large-v3', 'Systran/faster-whisper-large-v3', 'edaa852ec7e145841d8ffdb056a99866b5f0a478', 'mit'),
    'align-ja': ('align-ja', 'jonatasgrosman/wav2vec2-large-xlsr-53-japanese', 'cf031e020336460d15a417eba710bbc5bb43be9a', 'apache-2.0'),
    'align-en': ('align-en', 'facebook/wav2vec2-base-960h', '22aad52d435eb6dbaf354bdad9b0da84ce7d6156', 'apache-2.0'),
    'align-pt': ('align-pt', 'jonatasgrosman/wav2vec2-large-xlsr-53-portuguese', '634ac655299bcdc46c83bc01da9bab52d2987e4f', 'apache-2.0'),
}
SMALL_FILES = {'README.md', 'config.json', 'tokenizer.json', 'vocabulary.txt', 'vocabulary.json',
               'preprocessor_config.json', 'feature_extractor_config.json', 'vocab.json',
               'special_tokens_map.json', 'tokenizer_config.json', 'added_tokens.json'}
UVR_REVISION = '3826b05b570dbd4fbedbc807758803b35348ba1b'
NLTK_REVISION = '550b6625bcef1f2abff2ff770a5a0d272c9c6b2a'


def setup(root, selected):
    root.mkdir(parents=True, exist_ok=True)
    manifest_path = root / 'licenses.json'
    manifest = read_json(manifest_path) if manifest_path.exists() else {
        'schema': 'krk.stage1/v1', 'kind': 'model-provenance', 'reviewed': False, 'resources': {}}

    def obtain(name, url, revision, license_name, **checks):
        target = contained(root, name)
        previous = manifest['resources'].get(name, {})
        if previous and previous['source'] != url:
            raise ValueError(f'Existing model provenance differs: {name}; use a new model directory')
        print(f'Resource: {name}', flush=True)
        upstream_verified = bool(checks.get('sha256') or checks.get('git_sha1') or checks.get('uvr_md5'))
        checks['sha256'] = checks.get('sha256') or previous.get('sha256')
        checksum = fetch(url, target, **checks)
        record = {'source': url, 'revision': revision,
            'declared_license': license_name, 'sha256': checksum, 'bytes': target.stat().st_size,
            'upstream_hash_verified': upstream_verified,
            'note': None if upstream_verified else 'Initial HTTPS acquisition; SHA-256 recorded for subsequent reuse'}
        if checks.get('uvr_md5'):
            record['upstream_uvr_md5'] = checks['uvr_md5']
        manifest['resources'][name] = record
        write_json(manifest_path, manifest)
        return target

    if {'separation', 'separation-bve'} & set(selected):
        prefix = f'https://raw.githubusercontent.com/TRvlvr/application_data/{UVR_REVISION}'
        for name, source in [('download_checks.json', 'filelists/download_checks.json'),
                             ('vr_model_data.json', 'vr_model_data/model_data_new.json'),
                             ('mdx_model_data.json', 'mdx_model_data/model_data_new.json')]:
            obtain(name, f'{prefix}/{source}', UVR_REVISION, 'upstream-review-pending')
    if 'separation' in selected:
        obtain('UVR_MDXNET_KARA_2.onnx',
               'https://github.com/TRvlvr/model_repo/releases/download/all_public_uvr_models/UVR_MDXNET_KARA_2.onnx',
               'GitHub release asset 100205059', 'upstream-review-pending', size=52786726)
    if 'separation-bve' in selected:
        obtain('UVR-BVE-4B_SN-44100-1.pth',
               'https://github.com/TRvlvr/model_repo/releases/download/all_public_uvr_models/UVR-BVE-4B_SN-44100-1.pth',
               'GitHub release tag all_public_uvr_models',
               'UVR model use with MIT attribution per upstream README; checkpoint has no separate license file',
               uvr_md5='944950a9c5963a5eb70b445d67b7068a')
    if 'separation-roformer' in selected:
        # Optional lead-vocal candidate; not a replacement approved by listening.
        for name, asset, size in [
            ('mel_band_roformer_karaoke_aufr33_viperx_sdr_10.1956.ckpt', 192841139, 913096801),
            ('mel_band_roformer_karaoke_aufr33_viperx_sdr_10.1956_config.yaml', 192850484, 1726),
        ]:
            obtain(name, f'https://github.com/nomadkaraoke/python-audio-separator/releases/download/model-configs/{name}',
                   f'GitHub release asset {asset}', 'upstream-review-pending', size=size)
    for key, (directory, repo, revision, license_name) in HF.items():
        if key not in selected:
            continue
        with open_url(f'https://huggingface.co/api/models/{repo}/revision/{revision}?blobs=true') as response:
            metadata = json.load(response)
        if metadata['sha'] != revision:
            raise ValueError('Hugging Face revision does not match the pinned candidate')
        names = {item['rfilename'] for item in metadata['siblings']}
        weights = 'model.bin' if key.startswith('transcription') else 'model.safetensors' if 'model.safetensors' in names else 'pytorch_model.bin'
        if weights not in names:
            raise ValueError(f'Missing expected model weights in {repo}')
        for item in metadata['siblings']:
            name = item['rfilename']
            if name not in SMALL_FILES | {weights}:
                continue
            obtain(f'{directory}/{name}', f'https://huggingface.co/{repo}/resolve/{revision}/{name}',
                   revision, license_name, size=item['size'], sha256=item.get('lfs', {}).get('sha256'),
                   git_sha1=None if item.get('lfs') else item['blobId'])
    if 'nltk' in selected:
        archive = obtain('nltk_data/punkt_tab.zip',
            f'https://raw.githubusercontent.com/nltk/nltk_data/{NLTK_REVISION}/packages/tokenizers/punkt_tab.zip',
            NLTK_REVISION, 'upstream-resource-license; see archive README')
        with zipfile.ZipFile(archive) as bundle:
            for item in bundle.infolist():
                if item.is_dir() or not (item.filename.startswith('punkt_tab/english/') or item.filename == 'punkt_tab/README'):
                    continue
                if item.file_size > 10_000_000 or Path(item.filename).suffix not in {'.txt', '.tab', ''}:
                    raise ValueError('Unexpected NLTK resource')
                target = contained(root / 'nltk_data' / 'tokenizers', item.filename)
                data = bundle.read(item)
                if target.exists() and target.read_bytes() != data:
                    raise ValueError('Existing NLTK resource was modified')
                if not target.exists():
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(data)
                manifest['resources'][target.relative_to(root).as_posix()] = {
                    'source': manifest['resources']['nltk_data/punkt_tab.zip']['source'],
                    'revision': NLTK_REVISION, 'sha256': digest(target), 'bytes': len(data),
                    'declared_license': 'see punkt_tab/README'}
        write_json(manifest_path, manifest)
    print(f'Model provenance: {manifest_path}', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT / 'models')
    parser.add_argument('--only', nargs='+', choices=['separation', 'separation-bve', 'separation-roformer', *HF, 'nltk'])
    args = parser.parse_args()
    setup(args.root.resolve(), args.only or ['separation', 'transcription', 'align-ja', 'align-en', 'align-pt', 'nltk'])
