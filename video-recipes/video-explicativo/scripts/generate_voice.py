"""Generate sequential raw English clips with the user's approved local voice B."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import random
import re


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', type=Path, required=True)
    parser.add_argument('--script', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    voice = Path(__file__).resolve().parent.parent / 'assets/voice-b'
    profile = json.loads((voice / 'profile.json').read_text())
    reference = voice / profile['reference_file']
    if hashlib.sha256(reference.read_bytes()).hexdigest() != profile['reference_sha256']:
        raise ValueError('Wrong voice B reference')
    blocks = json.loads(args.script.read_text())
    if not isinstance(blocks, list) or not blocks:
        raise ValueError('Expected a nonempty list of narration blocks')
    ids = set()
    for block in blocks:
        identity = block['id']
        if not re.fullmatch(r'[A-Za-z0-9_-]+', identity) or identity in ids:
            raise ValueError('IDs must be unique safe filenames')
        if not isinstance(block['text'], str) or not 0 < len(block['text'].strip()) <= 300:
            raise ValueError('Narration blocks must have 1–300 characters')
        ids.add(identity)
    if args.output.exists():
        raise FileExistsError(args.output)
    runtime = args.runtime.resolve()
    cache = runtime / 'krk-chatterbox-hf'
    snapshot = cache / 'hub/models--ResembleAI--chatterbox/snapshots' / profile['model_snapshot']
    if not snapshot.is_dir():
        raise FileNotFoundError(snapshot)
    os.environ.update(HF_HOME=str(cache), HF_HUB_OFFLINE='1', HF_HUB_DISABLE_TELEMETRY='1',
                      TQDM_DISABLE='1', NUMBA_CACHE_DIR='/tmp/video-explicativo-numba')
    import numpy as np
    import soundfile as sf
    import torch
    from chatterbox.mtl_tts import ChatterboxMultilingualTTS
    if not torch.cuda.is_available():
        raise RuntimeError('This prepared Chatterbox runtime requires CUDA')
    torch.set_num_threads(2)
    model = ChatterboxMultilingualTTS.from_local(snapshot, device='cuda', t3_model='v3')
    args.output.mkdir(parents=True, exist_ok=False)
    records = []
    for block in blocks:
        random.seed(profile['seed'])
        np.random.seed(profile['seed'])
        torch.manual_seed(profile['seed'])
        torch.cuda.manual_seed_all(profile['seed'])
        print('Generating', block['id'], flush=True)
        with torch.inference_mode():
            audio = model.generate(block['text'], audio_prompt_path=str(reference), **profile['parameters'])
        samples = audio.squeeze().cpu().numpy()
        if samples.ndim != 1 or not np.isfinite(samples).all() or not len(samples) or np.max(abs(samples)) <= 1e-5:
            raise ValueError('Invalid audio output')
        sf.write(args.output / (block['id'] + '.wav'), samples, model.sr, subtype='FLOAT')
        records.append(dict(block, duration_s=len(samples) / model.sr, sample_rate=model.sr))
        (args.output / 'generation.json').write_text(json.dumps(records, ensure_ascii=False, indent=2) + '\n')
        del audio
        torch.cuda.empty_cache()
    print('Raw clips saved. Align and mix against the approved narration reference.')


if __name__ == '__main__':
    main()
