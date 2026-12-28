"""Benchmark the CPU KARA2 -> UVR BVE two-stage path on MIR-1K references."""
import argparse
import copy
import hashlib
import json
import math
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / 'experiments/stage-1'
sys.path.insert(0, str(ROOT / 'scripts'))
from evaluate_mir1k_pitch import (DATASET_ARCHIVE_MD5, DATASET_DOI, DATASET_LICENSE,
                                  select_tracks_for_split)
from evaluate_mir1k_separation import (_read_mono, _safe_name, prepare_synthetic_inputs,
                                       score_stem)
sys.path.insert(0, str(LAB))
from krk_lab.runner import run_stage
from krk_lab.storage import contained, digest, read_json, write_json

FIRST_STAGE_MODEL = 'UVR_MDXNET_KARA_2.onnx'
BVE_MODEL = 'UVR-BVE-4B_SN-44100-1.pth'
SAMPLE_RATE = 44100
DEFAULT_REDUCTION_RATE = 0.9


def _audio_matrix(values, label):
    import numpy as np

    audio = np.asarray(values, dtype=np.float32)
    if (audio.ndim != 2 or audio.shape[1] != 2 or audio.shape[0] < 2 or
            not np.isfinite(audio).all()):
        raise ValueError(f'{label} must be finite, aligned stereo samples')
    return audio


def condition_bve_mix(instrumental, vocals, reduction_rate=DEFAULT_REDUCTION_RATE):
    """Mirror UVR reduce_mix_bv: vocals + (1 - rate) * first-stage instrumental."""
    if (isinstance(reduction_rate, bool) or not isinstance(reduction_rate, (int, float)) or
            not math.isfinite(reduction_rate) or not 0 <= reduction_rate <= 1):
        raise ValueError('BVE reduction rate must be finite and between 0 and 1')
    inst = _audio_matrix(instrumental, 'Instrumental input')
    vocal = _audio_matrix(vocals, 'Vocal input')
    if inst.shape != vocal.shape:
        raise ValueError('BVE conditioning stems must have identical sample-aligned shapes')
    return vocal + (1.0 - reduction_rate) * inst


def fit_to_timeline(audio, target_samples, sample_rate=SAMPLE_RATE, tolerance_seconds=.02):
    """Reconcile codec/model tail-length variance without shifting the signal origin."""
    import numpy as np

    source = _audio_matrix(audio, 'Timeline input')
    if (isinstance(target_samples, bool) or not isinstance(target_samples, int) or target_samples < 2 or
            isinstance(sample_rate, bool) or not isinstance(sample_rate, int) or sample_rate < 1 or
            not math.isfinite(tolerance_seconds) or tolerance_seconds < 0):
        raise ValueError('Timeline target, sample rate, and tolerance must be valid')
    difference = target_samples - source.shape[0]
    if abs(difference) > round(sample_rate * tolerance_seconds):
        raise ValueError('Timeline length mismatch exceeds the explicit tail tolerance')
    if difference > 0:
        aligned = np.pad(source, ((0, difference), (0, 0)), mode='constant')
    elif difference < 0:
        aligned = source[:target_samples].copy()
    else:
        aligned = source.copy()
    return aligned, {'original_samples': int(source.shape[0]), 'target_samples': target_samples,
                     'tail_padding_samples': max(0, difference), 'tail_trim_samples': max(0, -difference)}


def compose_instrumental_with_bve_target(instrumental, bve_target):
    """Mirror UVR's instrumental-with-backing composition; target role remains unverified."""
    inst = _audio_matrix(instrumental, 'First-stage instrumental')
    target = _audio_matrix(bve_target, 'BVE vocal target')
    if inst.shape != target.shape:
        raise ValueError('BVE composition stems must have identical sample-aligned shapes')
    return inst + target


def _read_stereo(path, expected_duration):
    import numpy as np
    import soundfile as sf

    audio, rate = sf.read(path, dtype='float32', always_2d=True)
    if rate != SAMPLE_RATE or audio.ndim != 2 or audio.shape[1] != 2 or not np.isfinite(audio).all():
        raise ValueError(f'Expected finite {SAMPLE_RATE} Hz stereo audio: {path}')
    if abs(len(audio) / rate - expected_duration) > .02:
        raise ValueError(f'Separation changed timeline by more than 20 ms: {path}')
    return audio


def _write_stereo(path, audio):
    import soundfile as sf

    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(path, _audio_matrix(audio, 'Output audio'), SAMPLE_RATE, subtype='FLOAT')
    return {'path': path, 'sha256': digest(path), 'bytes': path.stat().st_size,
            'duration_seconds': _audio_matrix(audio, 'Output audio').shape[0] / SAMPLE_RATE}


def _write_manifest_stem(report_root, path, audio):
    result = _write_stereo(path, audio)
    result['path'] = Path(path).resolve().relative_to(Path(report_root).resolve()).as_posix()
    return result


def is_explicit_empty_vocal_output(log_text, *, vocal_output_exists, instrumental_output_exists):
    return (not vocal_output_exists and instrumental_output_exists and
            'Saving Vocals stem to' in log_text and
            'Warning: stem_source array is near-silent or empty.' in log_text)


def _recover_silent_bve_target(execution, execution_dir, input_path):
    import numpy as np
    import soundfile as sf

    log_path = execution_dir / 'stderr.log'
    log_text = log_path.read_text(encoding='utf-8', errors='replace') if log_path.is_file() else ''
    vocal_target = execution_dir / 'vocals.wav'
    raw_vocals = list(execution_dir.glob('*_(Vocals)_*.wav'))
    instrumental = execution_dir / 'instrumental.wav'
    raw_instrumentals = list(execution_dir.glob('*_(Instrumental)_*.wav'))
    vocal_exists = vocal_target.is_file() or bool(raw_vocals)
    instrumental_exists = instrumental.is_file() or len(raw_instrumentals) == 1
    if not is_explicit_empty_vocal_output(log_text, vocal_output_exists=vocal_exists,
                                          instrumental_output_exists=instrumental_exists):
        return None
    if not instrumental.is_file():
        raw_instrumentals[0].rename(instrumental)
    source, rate = sf.read(input_path, dtype='float32', always_2d=True)
    if rate != SAMPLE_RATE or source.ndim != 2 or source.shape[1] != 2 or not np.isfinite(source).all():
        raise ValueError('Cannot recover an empty BVE vocal output from invalid input audio')
    sf.write(vocal_target, np.zeros_like(source), SAMPLE_RATE, subtype='FLOAT')
    return {'status': 'explicit-near-silent-output-recovered-for-evaluation',
            'generated_zero_vocal_target': True, 'input_samples': int(len(source)),
            'evidence': 'audio-separator logged its near-silent/empty Vocals stem and wrote the complementary Instrumental stem'}


def _run_separator(audio_path, model, base_config, run_name, run_root, env,
                   recover_empty_vocals=False):
    model_root = Path(base_config['model_root']).resolve()
    model_path = contained(model_root, model)
    if not model_path.is_file():
        raise FileNotFoundError(f'Model is not installed: {model_path}')
    config = copy.deepcopy(base_config)
    config['models']['separation'] = model
    job_path = run_root / f'{run_name}.json'
    write_json(job_path, {'schema': 'krk.stage1/v1', 'stage': 'separate',
                          'audio': str(audio_path.resolve()), 'model_root': str(model_root),
                          'config': config})
    execution = run_stage(
        LAB / 'runs', run_name,
        [config['python']['separate'], str(LAB / 'lab.py'), '_worker', str(job_path)],
        {'source_sha256': digest(audio_path), 'model_sha256': digest(model_path),
         'config': config}, timeout=config.get('timeout_seconds', 7200), env=env, reuse=False)
    execution_dir = contained(LAB / 'runs', execution['directory'])
    recovery = None
    if execution['status'] != 'completed' and recover_empty_vocals:
        recovery = _recover_silent_bve_target(execution, execution_dir, audio_path)
    if execution['status'] != 'completed' and recovery is None:
        raise RuntimeError(f'{run_name}: {execution.get("reason") or execution["status"]}')
    return execution, execution_dir, model_path, recovery


def _summarize(rows):
    if not rows:
        return {'track_count': 0, 'mean_estimate_si_sdr_db': None,
                'mean_mixture_si_sdr_db': None, 'mean_si_sdr_improvement_db': None}
    return {'track_count': len(rows),
            'mean_estimate_si_sdr_db': math.fsum(row['estimate_si_sdr_db'] for row in rows) / len(rows),
            'mean_mixture_si_sdr_db': math.fsum(row['mixture_si_sdr_db'] for row in rows) / len(rows),
            'mean_si_sdr_improvement_db': math.fsum(row['si_sdr_improvement_db'] for row in rows) / len(rows)}


def run_benchmark(data_root, output_dir, config_path, split='evaluation', threads=2,
                  reduction_rate=DEFAULT_REDUCTION_RATE):
    import soundfile as sf

    data_root, output_dir, config_path = (Path(data_root).resolve(), Path(output_dir).resolve(),
                                           Path(config_path).resolve())
    if output_dir.exists():
        raise FileExistsError(f'Refusing to overwrite BVE benchmark: {output_dir}')
    manifest_path = data_root / 'manifest.json'
    manifest = read_json(manifest_path)
    if (manifest.get('schema') != 'krk.mir1k-evaluation-subset/v1' or
            manifest.get('archive_md5') != DATASET_ARCHIVE_MD5 or manifest.get('license') != DATASET_LICENSE):
        raise ValueError('MIR-1K source manifest is unsupported or incomplete')
    tracks, split_by_id, split_index = select_tracks_for_split(manifest['items'], split)
    config = read_json(config_path)
    config['threads'] = threads
    output_dir.mkdir(parents=True)
    inputs_root = output_dir / 'inputs'
    inputs_root.mkdir()
    jobs_root = output_dir / 'jobs'
    jobs_root.mkdir()
    model_root = Path(config['model_root']).resolve()
    licenses = read_json(model_root / 'licenses.json').get('resources', {})
    first_model_path = contained(model_root, FIRST_STAGE_MODEL)
    bve_model_path = contained(model_root, BVE_MODEL)
    if not first_model_path.is_file() or not bve_model_path.is_file():
        raise FileNotFoundError('Both KARA2 and UVR BVE checkpoints must be installed locally')

    baseline_name = FIRST_STAGE_MODEL
    pipeline_name = f'{FIRST_STAGE_MODEL}+{BVE_MODEL}'
    candidate_identity = {'first_stage_sha256': digest(first_model_path),
                          'second_stage_sha256': digest(bve_model_path),
                          'bve_reduction_rate': reduction_rate,
                          'conditioning': 'vocals + (1 - reduction_rate) * instrumental',
                          'composition': 'first-stage instrumental + BVE vocal target',
                          'upstream_source_revision': 'UVR GUI master as inspected 2026-10-09'}
    candidate_sha256 = hashlib.sha256(json.dumps(candidate_identity, sort_keys=True,
                                                  separators=(',', ':')).encode('utf-8')).hexdigest()
    evidence = {
        'schema': 'krk.mir1k-separation-benchmark/v1',
        'status': 'running-exploratory-no-production-change',
        'dataset': {'name': 'MIR-1K', 'doi': DATASET_DOI, 'license': DATASET_LICENSE,
                    'archive_md5': manifest['archive_md5'], 'subset_manifest_sha256': digest(manifest_path),
                    'source': 'https://figshare.com/articles/dataset/MIR-1K_rar/5802891',
                    'channel_mapping': 'channel 0 accompaniment; channel 1 singing voice',
                    'mixture_formula': 'mix = 0.5 * accompaniment + 0.5 * singing voice',
                    'selection': manifest['selection'], 'selected_split': split,
                    'split_policy': f'First {split_index} manifest-ordered singers calibrate; remainder are held out.'},
        'method': {'metric': 'zero-mean SI-SDR and SI-SDRi against the same synthetic mix',
                   'alignment': 'sample zero; no time-shift search; score original clip duration only',
                   'sample_rate_hz': SAMPLE_RATE, 'channels': 2, 'threads': threads,
                   'two_stage': candidate_identity,
                   'interpretation_limits': [
                       'MIR-1K labels one singing-vocal channel, not separate lead and backing vocal references',
                       'the BVE target stem role is not semantically verified by the direct worker pass',
                       'an improved instrumental SI-SDR cannot establish preservation of backing vocals in MIRROR',
                       'upstream waveform composition is reproduced, but its UVR GUI model context is not'],
                   'upstream_references': [
                       'https://github.com/Anjok07/ultimatevocalremovergui/blob/master/lib_v5/spec_utils.py#L3387-L3394',
                       'https://github.com/Anjok07/ultimatevocalremovergui/blob/master/separate.py#L2864-L2901']},
        'production_changed': False, 'winner_selected': False, 'models': {}, 'per_track': [],
        'failed_runs': [],
    }
    evidence['models'][baseline_name] = {'sha256': digest(first_model_path),
                                         'provenance': licenses.get(first_model_path.name), 'tracks': []}
    evidence['models'][pipeline_name] = {
        'sha256': candidate_sha256,
        'provenance': {'kind': 'two-stage-pipeline',
                       'stage_1': {'model': FIRST_STAGE_MODEL,
                                   'sha256': digest(first_model_path),
                                   'provenance': licenses.get(first_model_path.name)},
                       'stage_2': {'model': BVE_MODEL, 'sha256': digest(bve_model_path),
                                   'provenance': licenses.get(bve_model_path.name)}},
        'pipeline_identity': candidate_identity, 'tracks': []}
    write_json(output_dir / 'comparison.json', evidence)

    env = os.environ.copy()
    env['PYTHONPATH'] = str(LAB) + (os.pathsep + env['PYTHONPATH'] if env.get('PYTHONPATH') else '')
    env.update({'OMP_NUM_THREADS': str(threads), 'MKL_NUM_THREADS': str(threads),
                'OPENBLAS_NUM_THREADS': str(threads), 'NUMEXPR_NUM_THREADS': str(threads)})
    started = time.perf_counter()
    try:
        for track in tracks:
            audio_path = contained(data_root, track['audio_path'])
            reference_path = contained(data_root, track['reference_path'])
            if digest(audio_path) != track['audio_sha256'] or digest(reference_path) != track['reference_sha256']:
                raise ValueError(f'MIR-1K source/reference hash mismatch: {track["id"]}')
            safe_id = _safe_name(track['id'])
            prepared = prepare_synthetic_inputs(audio_path, inputs_root / safe_id)
            expected_duration = prepared['mix']['duration_seconds']
            mix_path = prepared['mix']['path']
            mix, _ = _read_mono(mix_path, expected_duration)
            vocal_reference, _ = _read_mono(prepared['reference-vocals']['path'], expected_duration)
            instrumental_reference, _ = _read_mono(prepared['reference-instrumental']['path'], expected_duration)
            source_samples = round(prepared['mix']['original_duration_seconds'] * SAMPLE_RATE)

            stage1_execution, stage1_dir, _, _ = _run_separator(
                mix_path, FIRST_STAGE_MODEL, config, f'mir1k-bve-stage1-{safe_id}', jobs_root, env)
            stage1_vocals = _read_stereo(stage1_dir / 'vocals.wav', expected_duration)
            stage1_instrumental = _read_stereo(stage1_dir / 'instrumental.wav', expected_duration)
            conditioned = condition_bve_mix(stage1_instrumental, stage1_vocals, reduction_rate)
            conditioned_path = inputs_root / safe_id / 'bve-conditioned-mix.wav'
            sf.write(conditioned_path, conditioned, SAMPLE_RATE, subtype='FLOAT')

            stage2_execution, stage2_dir, _, stage2_recovery = _run_separator(
                conditioned_path, BVE_MODEL, config, f'mir1k-bve-stage2-{safe_id}', jobs_root, env,
                recover_empty_vocals=True)
            bve_target_raw = _read_stereo(stage2_dir / 'vocals.wav', expected_duration)
            bve_residual_raw = _read_stereo(stage2_dir / 'instrumental.wav', expected_duration)
            target_samples = len(stage1_instrumental)
            bve_target, target_adjustment = fit_to_timeline(bve_target_raw, target_samples)
            bve_residual, residual_adjustment = fit_to_timeline(bve_residual_raw, target_samples)
            candidate_instrumental = compose_instrumental_with_bve_target(stage1_instrumental, bve_target)

            baseline_vocals = _write_manifest_stem(output_dir, output_dir / 'stems' / safe_id / 'kara2-vocals.wav',
                                                    stage1_vocals)
            baseline_instrumental = _write_manifest_stem(output_dir,
                output_dir / 'stems' / safe_id / 'kara2-instrumental.wav', stage1_instrumental)
            candidate_vocals = _write_manifest_stem(output_dir,
                output_dir / 'stems' / safe_id / 'kara2-bve-vocal-target.wav', bve_target)
            candidate_inst = _write_manifest_stem(output_dir,
                output_dir / 'stems' / safe_id / 'kara2-bve-instrumental-candidate.wav', candidate_instrumental)
            residual_saved = _write_manifest_stem(output_dir,
                output_dir / 'stems' / safe_id / 'bve-residual-unclassified.wav', bve_residual)
            refs = {'vocals': vocal_reference[:source_samples],
                    'instrumental': instrumental_reference[:source_samples]}
            mixtures = {stem: mix[:source_samples] for stem in ('vocals', 'instrumental')}
            baseline_estimates = {'vocals': _read_mono(output_dir / 'stems' / safe_id / 'kara2-vocals.wav',
                                                       expected_duration)[0][:source_samples],
                                  'instrumental': _read_mono(output_dir / 'stems' / safe_id / 'kara2-instrumental.wav',
                                                             expected_duration)[0][:source_samples]}
            candidate_estimates = {'vocals': _read_mono(output_dir / 'stems' / safe_id / 'kara2-bve-vocal-target.wav',
                                                         expected_duration)[0][:source_samples],
                                   'instrumental': _read_mono(output_dir / 'stems' / safe_id / 'kara2-bve-instrumental-candidate.wav',
                                                              expected_duration)[0][:source_samples]}
            common = {'track_id': track['id'], 'split': split_by_id[track['id']],
                      'source_audio_sha256': track['audio_sha256'],
                      'source_reference_sha256': track['reference_sha256'],
                      'synthetic_inputs': {name: {key: value for key, value in info.items() if key != 'path'}
                                           for name, info in prepared.items()},
                      'metrics': {stem: score_stem(refs[stem], mixtures[stem], estimate)
                                  for stem, estimate in baseline_estimates.items()}}
            baseline_row = common | {'stems': {'vocals': baseline_vocals, 'instrumental': baseline_instrumental},
                                    'execution': stage1_execution}
            pipeline_row = common | {
                'metrics': {stem: score_stem(refs[stem], mixtures[stem], estimate)
                            for stem, estimate in candidate_estimates.items()},
                'stems': {'vocals': candidate_vocals, 'instrumental': candidate_inst},
                'bve_diagnostics': {'input_path': conditioned_path.relative_to(output_dir).as_posix(),
                                    'input_sha256': digest(conditioned_path),
                                    'input_formula': 'stage1 vocals + (1 - reduction_rate) * stage1 instrumental',
                                    'timeline_reconciliation': {'origin_preserved': True,
                                        'policy': 'pad or trim tail only to the stage-1 sample count; reject differences > 20 ms',
                                        'bve_vocal_target': target_adjustment,
                                        'bve_residual_adjustment': residual_adjustment},
                                    'stage2_output_recovery': stage2_recovery,
                                    'bve_residual': residual_saved,
                                    'stage1_execution': stage1_execution, 'stage2_execution': stage2_execution},
                'execution': stage2_execution}
            evidence['models'][baseline_name]['tracks'].append(baseline_row)
            evidence['models'][pipeline_name]['tracks'].append(pipeline_row)
            evidence['per_track'].extend([{'model': baseline_name, **baseline_row},
                                          {'model': pipeline_name, **pipeline_row}])
            write_json(output_dir / 'comparison.json', evidence)
            print(f'Completed BVE two-stage benchmark · {track["id"]}', flush=True)

        evidence['aggregates'] = {
            name: {stem: _summarize([row['metrics'][stem] for row in model['tracks']])
                   for stem in ('vocals', 'instrumental')}
            for name, model in evidence['models'].items()}
        stage_executions = [execution for row in evidence['models'][pipeline_name]['tracks']
                            for execution in (row['bve_diagnostics']['stage1_execution'],
                                              row['bve_diagnostics']['stage2_execution'])]
        peak_rss = [execution.get('resources', {}).get('peak_observed_rss_bytes')
                    for execution in stage_executions]
        evidence['runtime'] = {
            'wall_seconds': time.perf_counter() - started, 'device': 'CPU', 'threads': threads,
            'peak_observed_rss_bytes_across_sequential_stages': max((value for value in peak_rss if value), default=None),
            'stage_wall_seconds': {'kara2': math.fsum(row['duration_seconds'] for row in
                                                       [item['bve_diagnostics']['stage1_execution']
                                                        for item in evidence['models'][pipeline_name]['tracks']]),
                                   'bve': math.fsum(row['duration_seconds'] for row in
                                                    [item['bve_diagnostics']['stage2_execution']
                                                     for item in evidence['models'][pipeline_name]['tracks']])},
            'memory_measurement': 'Supervisor samples parent and descendants every 100 ms; peak is per sequential stage.'}
        evidence['status'] = 'completed-exploratory-no-production-change'
        write_json(output_dir / 'comparison.json', evidence)
    except Exception as error:
        evidence['status'] = 'failed-partial-results-retained'
        evidence['failure'] = {'type': type(error).__name__, 'message': str(error)}
        evidence['runtime'] = {'wall_seconds': time.perf_counter() - started, 'device': 'CPU', 'threads': threads}
        write_json(output_dir / 'comparison.json', evidence)
        raise
    finally:
        for job in jobs_root.glob('*.json'):
            job.unlink(missing_ok=True)
    return output_dir / 'comparison.json'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-root', type=Path, default=ROOT / '.local/datasets/MIR-1K/evaluation-subset')
    parser.add_argument('--config', type=Path, default=ROOT / '.local/config.json')
    parser.add_argument('--out', type=Path, required=True, help='New report directory; existing paths are refused.')
    parser.add_argument('--split', choices=('calibration', 'evaluation', 'all'), default='evaluation')
    parser.add_argument('--threads', type=int, default=2)
    parser.add_argument('--bve-reduction-rate', type=float, default=DEFAULT_REDUCTION_RATE)
    args = parser.parse_args()
    if args.threads < 1 or not math.isfinite(args.bve_reduction_rate) or not 0 <= args.bve_reduction_rate <= 1:
        parser.error('--threads must be positive and --bve-reduction-rate must be in [0, 1]')
    report = run_benchmark(args.data_root, args.out, args.config, args.split,
                           args.threads, args.bve_reduction_rate)
    print(report)


if __name__ == '__main__':
    main()
