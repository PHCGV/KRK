"""Same-input Whisper comparison. Independent text is evaluation-only, never an ASR prompt."""
import argparse
import copy
import math
import os
from pathlib import Path
import sys
import uuid

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / 'experiments/stage-1'
sys.path.insert(0, str(LAB))
from krk_lab.evaluation import error_rate
from krk_lab.media import command
from krk_lab.runner import run_stage
from krk_lab.storage import digest, read_json, write_json


def choose(rows):
    if not rows or any(row.get('reference_error') is None for row in rows):
        return {'status': 'exploratory', 'candidate': None,
                'reason': 'Referência independente insuficiente; não há vencedor de precisão demonstrado.'}
    best = min(rows, key=lambda row: (row['reference_error'], row.get('peak_rss') or math.inf, row.get('seconds') or math.inf))
    return {'status': 'provisional-on-reviewed-excerpt', 'candidate': best['model'],
            'reason': 'Menor erro no trecho; desempate por memória e duração. Não homologa corpus ou plataforma.'}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--vocals', type=Path, required=True)
    parser.add_argument('--language', choices=['pt', 'en', 'ja'], required=True)
    parser.add_argument('--start', type=float, default=0)
    parser.add_argument('--seconds', type=float, default=30)
    parser.add_argument('--reference', type=Path)
    parser.add_argument('--config', type=Path, default=ROOT / '.local/config.json')
    args = parser.parse_args()
    if not math.isfinite(args.start) or args.start < 0 or not math.isfinite(args.seconds) or not 0 < args.seconds <= 120:
        raise ValueError('Use a finite excerpt of at most 120 seconds')
    config = read_json(args.config)
    report = ROOT / '.local/comparisons' / ('whisper-' + uuid.uuid4().hex[:8])
    report.mkdir(parents=True)
    independent = read_json(args.reference) if args.reference else None
    source_hash = digest(args.source)
    if independent and (independent.get('source_sha256') != source_hash or independent.get('start') != args.start
        or independent.get('end') != args.start + args.seconds or not independent.get('reviewed') or not independent.get('reviewer')):
        raise ValueError('Independent reference must identify this exact reviewed recording excerpt')
    inputs = {}
    for name, source in [('original', args.source), ('vocals', args.vocals)]:
        clip = report / (name + '.wav')
        command(['ffmpeg', '-nostdin', '-v', 'error', '-i', str(source.resolve()), '-ss', str(args.start),
                 '-t', str(args.seconds), '-ac', '1', '-ar', '16000', '-c:a', 'pcm_s16le', '-n', str(clip)])
        inputs[name] = clip
    evidence = {'schema': 'krk.whisper-comparison/v1', 'source_sha256': source_hash,
        'vocal_sha256': digest(args.vocals), 'start': args.start, 'end': args.start + args.seconds,
        'language': args.language, 'reference': str(args.reference) if args.reference else None,
        'device': 'cpu', 'compute_type': 'int8', 'rows': []}
    for model in ['faster-whisper-small', 'faster-whisper-large-v3-turbo', 'faster-whisper-large-v3']:
        for audio_source, clip in inputs.items():
            candidate_config = copy.deepcopy(config)
            candidate_config['models']['transcription'] = model
            job_path = report / f'{model}-{audio_source}.json'
            job = {'schema': 'krk.stage1/v1', 'stage': 'transcribe', 'audio': str(clip),
                   'language': args.language, 'model_root': config['model_root'], 'config': candidate_config}
            write_json(job_path, job)
            execution = run_stage(LAB / 'runs', 'whisper-comparison',
                [config['python']['transcribe'], str(LAB / 'lab.py'), '_worker', str(job_path)],
                {'input_sha256': digest(clip), 'config': candidate_config},
                env=os.environ | {'PYTHONPATH': str(LAB)}, cancel=LAB / 'runs/CANCEL', reuse=False)
            if execution['status'] != 'completed':
                evidence['failure'] = execution
                write_json(report / 'comparison.json', evidence)
                raise RuntimeError(f'{model}: {execution["status"]}')
            result = read_json(LAB / 'runs' / execution['directory'] / 'result.json')
            evidence['rows'].append({'model': model, 'audio_source': audio_source, 'transcript': result['text'],
                'segments': result['segments'], 'metrics': result['metrics'], 'execution': execution,
                'seconds': execution['duration_seconds'], 'peak_rss': execution['resources']['peak_observed_rss_bytes'],
                'reference_error': error_rate(independent['text'], result['text'], args.language) if independent else None})
            evidence['selection'] = choose(evidence['rows'])
            write_json(report / 'comparison.json', evidence)
            print(f'{model} / {audio_source}: {execution["duration_seconds"]:.1f}s', flush=True)
    evidence['limitations'] = ['Confiança do próprio ASR não é precisão contra referência independente.',
        'Omissões, alucinações instrumentais e erros temporais precisam de referência revisada por trecho.',
        'Recortes exploratórios não substituem 30 gravações nem avaliação Windows/Linux em 8 GB.']
    write_json(report / 'comparison.json', evidence)
    print(report / 'comparison.json', flush=True)


if __name__ == '__main__':
    main()
