"""Compare karaoke separation models against MIR-1K's isolated channels."""
import argparse
import copy
import math
import os
from pathlib import Path
import re
import shutil
import sys
import time
import uuid

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / 'experiments/stage-1'
sys.path.insert(0, str(ROOT / 'scripts'))
from evaluate_mir1k_pitch import DATASET_ARCHIVE_MD5, DATASET_DOI, DATASET_LICENSE, select_tracks_for_split
sys.path.insert(0, str(LAB))
from krk_lab.runner import run_stage
from krk_lab.storage import contained, digest, read_json, write_json

SAMPLE_RATE = 44100
MINIMUM_MODEL_INPUT_SECONDS = 8.0
MAX_SDR_DB = 120.0
DEFAULT_MODELS = ('UVR_MDXNET_KARA_2.onnx',
                  'mel_band_roformer_karaoke_aufr33_viperx_sdr_10.1956.ckpt')


def si_sdr_db(reference, estimate):
    """Scale-invariant SDR on aligned, zero-mean mono signals, capped at 120 dB."""
    if len(reference) != len(estimate) or len(reference) < 2:
        raise ValueError('SI-SDR requires equal, non-trivial aligned signals')
    ref_values, estimate_values = [], []
    for ref, est in zip(reference, estimate):
        if (isinstance(ref, bool) or not isinstance(ref, (int, float)) or not math.isfinite(ref) or
                isinstance(est, bool) or not isinstance(est, (int, float)) or not math.isfinite(est)):
            raise ValueError('SI-SDR signals must contain only finite numeric samples')
        ref_values.append(float(ref))
        estimate_values.append(float(est))
    ref_mean = math.fsum(ref_values) / len(ref_values)
    estimate_mean = math.fsum(estimate_values) / len(estimate_values)
    ref_values = [value - ref_mean for value in ref_values]
    estimate_values = [value - estimate_mean for value in estimate_values]
    reference_power = math.fsum(value * value for value in ref_values)
    if reference_power <= 1e-20:
        raise ValueError('SI-SDR reference is silent')
    projection = math.fsum(ref * est for ref, est in zip(ref_values, estimate_values)) / reference_power
    target_power = projection * projection * reference_power
    error_power = math.fsum((est - projection * ref) ** 2
                            for ref, est in zip(ref_values, estimate_values))
    if target_power <= 1e-20:
        return -MAX_SDR_DB
    if error_power <= max(1e-20, target_power * 1e-12):
        return MAX_SDR_DB
    return 10 * math.log10(target_power / error_power)


def score_stem(reference, mixture, estimate):
    """Return SI-SDR and improvement over the unseparated, same-input mix."""
    estimate_score = si_sdr_db(reference, estimate)
    mixture_score = si_sdr_db(reference, mixture)
    return {'estimate_si_sdr_db': estimate_score, 'mixture_si_sdr_db': mixture_score,
            'si_sdr_improvement_db': estimate_score - mixture_score}


def _safe_name(value):
    return re.sub(r'[^A-Za-z0-9_-]+', '-', str(value)).strip('-') or 'track'


def prepare_synthetic_inputs(source_path, output_dir):
    """Mix MIR-1K's isolated left/right channels and save matched references."""
    import numpy as np
    import soundfile as sf
    from scipy.signal import resample_poly

    source_path, output_dir = Path(source_path).resolve(), Path(output_dir).resolve()
    if output_dir.exists():
        raise FileExistsError(f'Refusing to overwrite synthetic inputs: {output_dir}')
    audio, rate = sf.read(source_path, dtype='float32', always_2d=True)
    if rate != 16000 or audio.shape[1] != 2 or len(audio) < 2 or not np.isfinite(audio).all():
        raise ValueError('Expected finite 16 kHz stereo MIR-1K audio')
    # MIR-1K convention: channel 0 is accompaniment, channel 1 is singing voice.
    accompaniment = audio[:, 0] * .5
    vocals = audio[:, 1] * .5
    mixture = accompaniment + vocals

    output_dir.mkdir(parents=True)
    files = {}
    for label, mono in (('mix', mixture), ('reference-vocals', vocals),
                        ('reference-instrumental', accompaniment)):
        resampled = resample_poly(mono, 441, 160).astype('float32', copy=False)
        original_samples = len(resampled)
        minimum_samples = round(MINIMUM_MODEL_INPUT_SECONDS * SAMPLE_RATE)
        if original_samples < minimum_samples:
            resampled = np.pad(resampled, (0, minimum_samples - original_samples))
        stereo = np.repeat(resampled[:, None], 2, axis=1)
        path = output_dir / f'{label}.wav'
        sf.write(path, stereo, SAMPLE_RATE, subtype='FLOAT')
        files[label] = {'path': path, 'sha256': digest(path), 'bytes': path.stat().st_size,
                        'duration_seconds': len(stereo) / SAMPLE_RATE,
                        'original_duration_seconds': original_samples / SAMPLE_RATE,
                        'tail_padding_seconds': (len(stereo) - original_samples) / SAMPLE_RATE}
    return files


def _read_mono(path, expected_duration):
    import numpy as np
    import soundfile as sf

    samples, rate = sf.read(path, dtype='float32', always_2d=True)
    if rate != SAMPLE_RATE or samples.shape[1] != 2 or not np.isfinite(samples).all():
        raise ValueError(f'Expected finite {SAMPLE_RATE} Hz stereo stem: {path}')
    duration = len(samples) / rate
    if abs(duration - expected_duration) > .02:
        raise ValueError(f'Separator changed the timeline by more than 20 ms: {path}')
    return samples.mean(axis=1).tolist(), duration


def _summarize(rows):
    if not rows:
        return {'track_count': 0, 'mean_estimate_si_sdr_db': None,
                'mean_mixture_si_sdr_db': None, 'mean_si_sdr_improvement_db': None}
    return {'track_count': len(rows),
            'mean_estimate_si_sdr_db': math.fsum(row['estimate_si_sdr_db'] for row in rows) / len(rows),
            'mean_mixture_si_sdr_db': math.fsum(row['mixture_si_sdr_db'] for row in rows) / len(rows),
            'mean_si_sdr_improvement_db': math.fsum(row['si_sdr_improvement_db'] for row in rows) / len(rows)}


def run_benchmark(data_root, output_dir, config_path, models, split='evaluation', max_tracks=None,
                  threads=2):
    data_root, output_dir, config_path = (Path(data_root).resolve(), Path(output_dir).resolve(),
                                           Path(config_path).resolve())
    if output_dir.exists():
        raise FileExistsError(f'Refusing to overwrite separation benchmark: {output_dir}')
    manifest_path = data_root / 'manifest.json'
    manifest = read_json(manifest_path)
    if (manifest.get('schema') != 'krk.mir1k-evaluation-subset/v1' or
            manifest.get('archive_md5') != DATASET_ARCHIVE_MD5 or manifest.get('license') != DATASET_LICENSE):
        raise ValueError('MIR-1K provenance manifest is unsupported or incomplete')
    items = manifest['items'][:max_tracks] if max_tracks else manifest['items']
    tracks, split_by_id, split_index = select_tracks_for_split(items, split)
    if not models or len(set(models)) != len(models):
        raise ValueError('Select one or more unique separation models')
    config = read_json(config_path)
    config['threads'] = threads
    output_dir.mkdir(parents=True)
    source_root = output_dir / 'inputs'
    source_root.mkdir()
    run_root = output_dir / 'runs'
    run_root.mkdir()
    licenses = read_json(Path(config['model_root']) / 'licenses.json').get('resources', {})
    evidence = {
        'schema': 'krk.mir1k-separation-benchmark/v1',
        'status': 'running-exploratory-no-production-change',
        'dataset': {'name': 'MIR-1K', 'doi': DATASET_DOI, 'license': DATASET_LICENSE,
                    'archive_md5': manifest['archive_md5'], 'subset_manifest_sha256': digest(manifest_path),
                    'source': 'https://figshare.com/articles/dataset/MIR-1K_rar/5802891',
                    'channel_mapping': 'channel 0 accompaniment; channel 1 singing voice',
                    'mixture_formula': 'mix = 0.5 * accompaniment + 0.5 * singing voice; each reference uses the same 0.5 gain',
                    'selection': manifest['selection'],
                    'split_policy': f'First {split_index} manifest-ordered singers calibrate; remainder are held out.',
                    'selected_split': split},
        'method': {'metric': 'zero-mean scale-invariant SDR (SI-SDR), relative improvement over synthesized input mix',
                   'alignment': 'sample zero; no cross-correlation search; zero-pad inputs shorter than 8 s for MDXC compatibility and score only original samples',
                   'sample_rate_hz': SAMPLE_RATE, 'channels': 2, 'threads': threads,
                   'selection_notes': ['exploratory subset, not randomized speaker partition',
                                       'dataset-provided isolated channels are the reference, not an independent KRK review',
                                       'results do not demonstrate quality on MIRROR or Japanese commercial music']},
        'production_changed': False, 'winner_selected': False, 'models': {}, 'per_track': [],
        'failed_runs': [],
    }
    write_json(output_dir / 'comparison.json', evidence)
    env = os.environ.copy()
    env['PYTHONPATH'] = str(LAB) + (os.pathsep + env['PYTHONPATH'] if env.get('PYTHONPATH') else '')
    started = time.perf_counter()
    try:
        prepared_inputs = {}
        for track in tracks:
            input_path = contained(data_root, track['audio_path'])
            reference_path = contained(data_root, track['reference_path'])
            if digest(input_path) != track['audio_sha256'] or digest(reference_path) != track['reference_sha256']:
                raise ValueError(f'MIR-1K source/annotation hash mismatch: {track["id"]}')
            safe_id = _safe_name(track['id'])
            prepared_inputs[track['id']] = prepare_synthetic_inputs(input_path, source_root / safe_id)
        for model in models:
            model_path = contained(Path(config['model_root']), model)
            if not model_path.is_file():
                raise FileNotFoundError(f'Model is not installed: {model_path}')
            candidate_config = copy.deepcopy(config)
            candidate_config['models']['separation'] = model
            evidence['models'][model] = {'sha256': digest(model_path), 'bytes': model_path.stat().st_size,
                                         'provenance': licenses.get(model), 'tracks': []}
            for track in tracks:
                safe_id = _safe_name(track['id'])
                input_files = prepared_inputs[track['id']]
                mix_path = input_files['mix']['path']
                source_duration = input_files['mix']['duration_seconds']
                mix, _ = _read_mono(mix_path, source_duration)
                vocal_reference, _ = _read_mono(input_files['reference-vocals']['path'], source_duration)
                instrumental_reference, _ = _read_mono(input_files['reference-instrumental']['path'], source_duration)

                job_path = run_root / f'{safe_id}-{_safe_name(Path(model).stem)}.json'
                job = {'schema': 'krk.stage1/v1', 'stage': 'separate', 'audio': str(mix_path),
                       'model_root': config['model_root'], 'config': candidate_config}
                write_json(job_path, job)
                execution = run_stage(LAB / 'runs', 'mir1k-separation-benchmark',
                    [config['python']['separate'], str(LAB / 'lab.py'), '_worker', str(job_path)],
                    {'source_sha256': digest(mix_path), 'model_sha256': digest(model_path),
                     'config': candidate_config}, timeout=config.get('timeout_seconds', 7200),
                    env=env, reuse=False)
                if execution['status'] != 'completed':
                    evidence['failed_runs'].append({'model': model, 'track_id': track['id'],
                                                    'execution': execution})
                    write_json(output_dir / 'comparison.json', evidence)
                    raise RuntimeError(f'{model} / {track["id"]}: {execution.get("reason") or execution["status"]}')
                execution_dir = LAB / 'runs' / execution['directory']
                saved_stems = {}
                stem_scores = {}
                for stem, reference in (('vocals', vocal_reference), ('instrumental', instrumental_reference)):
                    stem_source = execution_dir / f'{stem}.wav'
                    estimate, estimated_duration = _read_mono(stem_source, source_duration)
                    original_samples = round(input_files['mix']['original_duration_seconds'] * SAMPLE_RATE)
                    sample_count = min(original_samples, len(reference), len(mix), len(estimate))
                    stem_scores[stem] = score_stem(reference[:sample_count], mix[:sample_count], estimate[:sample_count])
                    stem_destination = output_dir / 'stems' / safe_id / f'{_safe_name(Path(model).stem)}-{stem}.wav'
                    stem_destination.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(stem_source, stem_destination)
                    saved_stems[stem] = {'path': stem_destination.relative_to(output_dir).as_posix(),
                                          'sha256': digest(stem_destination), 'duration_seconds': estimated_duration}
                row = {'track_id': track['id'], 'split': split_by_id[track['id']],
                       'source_audio_sha256': track['audio_sha256'], 'source_reference_sha256': track['reference_sha256'],
                       'synthetic_inputs': {name: {key: value for key, value in info.items() if key != 'path'}
                                            for name, info in input_files.items()},
                       'stems': saved_stems, 'metrics': stem_scores, 'execution': execution}
                evidence['models'][model]['tracks'].append(row)
                evidence['per_track'].append({'model': model, **row})
                write_json(output_dir / 'comparison.json', evidence)
                print(f'Completed {model} · {track["id"]}', flush=True)
        evidence['aggregates'] = {
            model: {stem: _summarize([row['metrics'][stem] for row in details['tracks']])
                    for stem in ('vocals', 'instrumental')}
            for model, details in evidence['models'].items()}
        evidence['runtime'] = {'wall_seconds': time.perf_counter() - started,
                               'device': 'CPU', 'threads': threads}
        evidence['status'] = 'completed-exploratory-no-production-change'
        write_json(output_dir / 'comparison.json', evidence)
    except Exception as error:
        evidence['status'] = 'failed-partial-results-retained'
        evidence['failure'] = {'type': type(error).__name__, 'message': str(error)}
        evidence['runtime'] = {'wall_seconds': time.perf_counter() - started,
                               'device': 'CPU', 'threads': threads}
        write_json(output_dir / 'comparison.json', evidence)
        raise
    return output_dir / 'comparison.json'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-root', type=Path, default=ROOT / '.local/datasets/MIR-1K/evaluation-subset')
    parser.add_argument('--config', type=Path, default=ROOT / '.local/config.json')
    parser.add_argument('--out', type=Path, required=True, help='New report directory; existing paths are refused.')
    parser.add_argument('--models', default=','.join(DEFAULT_MODELS))
    parser.add_argument('--split', choices=('calibration', 'evaluation', 'all'), default='evaluation')
    parser.add_argument('--max-tracks', type=int)
    parser.add_argument('--threads', type=int, default=2)
    args = parser.parse_args()
    if args.threads < 1 or args.max_tracks is not None and args.max_tracks < 1:
        parser.error('--threads and --max-tracks must be positive')
    report = run_benchmark(args.data_root, args.out, args.config,
                           [model.strip() for model in args.models.split(',') if model.strip()],
                           args.split, args.max_tracks, args.threads)
    print(report)


if __name__ == '__main__':
    main()
