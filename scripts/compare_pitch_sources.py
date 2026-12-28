"""Compare pitch-detector coverage on stems from one recording's review windows.

The output is exploratory: detector agreement and eligibility are not note
accuracy without an independent, recording-matched reference.
"""
import argparse
import copy
import math
import os
from pathlib import Path
import re
import sys
import uuid

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / 'experiments/stage-1'
sys.path.insert(0, str(LAB))
from krk_lab.media import command, probe
from krk_lab.runner import run_stage
from krk_lab.storage import contained, digest, read_json, write_json

GAP_SECONDS = 0.5
EXPECTED_REGIONS = [(11, 14), (27, 31), (46, 50), (63, 66)]


def ordered_regions(regions):
    """Validate and chronologically sort reviewed recording-time intervals."""
    if not isinstance(regions, list) or not regions:
        raise ValueError('Review must contain at least one region')
    checked = []
    for region in regions:
        start, end = region.get('start'), region.get('end')
        if (isinstance(start, bool) or not isinstance(start, (int, float)) or
                isinstance(end, bool) or not isinstance(end, (int, float)) or
                not math.isfinite(start) or not math.isfinite(end) or start < 0 or end <= start):
            raise ValueError('Review regions must have finite, positive recording-time intervals')
        checked.append(dict(region))
    checked.sort(key=lambda region: (region['start'], region['end']))
    for previous, current in zip(checked, checked[1:]):
        if current['start'] < previous['end']:
            raise ValueError('Review regions must not overlap')
    return checked


def build_window_filter(regions, gap_seconds=GAP_SECONDS, sample_rate=16000):
    """Return an FFmpeg graph that stitches mono PCM review windows with silence."""
    regions = ordered_regions(regions)
    if not math.isfinite(gap_seconds) or gap_seconds < 0:
        raise ValueError('Gap duration must be finite and non-negative')
    labels = [f'in{index}' for index in range(len(regions))]
    graph = [f'[0:a]asplit={len(regions)}' + ''.join(f'[{label}]' for label in labels)]
    pieces = []
    for index, (region, label) in enumerate(zip(regions, labels)):
        graph.append(
            f'[{label}]atrim=start={region["start"]:.9f}:end={region["end"]:.9f},'
            f'asetpts=PTS-STARTPTS,aresample={sample_rate},'
            f'aformat=sample_fmts=s16:channel_layouts=mono[window{index}]'
        )
        pieces.append(f'[window{index}]')
        if index < len(regions) - 1 and gap_seconds:
            graph.append(
                f'anullsrc=r={sample_rate}:cl=mono:d={gap_seconds:.9f},'
                f'aformat=sample_fmts=s16:channel_layouts=mono[silence{index}]'
            )
            pieces.append(f'[silence{index}]')
    graph.append(''.join(pieces) + f'concat=n={len(pieces)}:v=0:a=1[out]')
    return ';'.join(graph)


def summarize_pitch_result(result):
    """Summarize pitch detector behavior; deliberately contains no accuracy field."""
    if result.get('melody_contract') != 'krk.melody/v1':
        raise ValueError('Unsupported melody contract')
    frames, events = result.get('melody'), result.get('melody_events')
    if not isinstance(frames, list) or not isinstance(events, list):
        raise ValueError('Melody result must include frame and event lists')
    if any(frame.get('contract') != 'krk.pitch-frame/v2' for frame in frames):
        raise ValueError('Unsupported pitch-frame contract')
    voiced = [frame for frame in frames if frame.get('voiced') and frame.get('f0') is not None]
    eligible = [frame for frame in frames if frame.get('melody_eligible')]
    ambiguous = [frame for frame in frames if frame.get('lead_status') == 'ambiguous']
    comparable = [frame for frame in frames if frame.get('detector_disagreement_cents') is not None]
    confidence = [frame.get('native_confidence') for frame in voiced
                  if isinstance(frame.get('native_confidence'), (int, float)) and
                  not isinstance(frame.get('native_confidence'), bool) and
                  math.isfinite(frame['native_confidence'])]
    denominator = len(frames)
    return {
        'frame_count': denominator,
        'voiced_frame_count': len(voiced),
        'voiced_ratio': len(voiced) / denominator if denominator else 0,
        'eligible_frame_count': len(eligible),
        'eligible_ratio': len(eligible) / denominator if denominator else 0,
        'ambiguous_frame_count': len(ambiguous),
        'ambiguous_ratio': len(ambiguous) / denominator if denominator else 0,
        'comparable_detector_frames': len(comparable),
        'detector_disagreement_ratio': (
            sum(frame.get('lead_status') == 'ambiguous' for frame in comparable) / len(comparable)
            if comparable else None
        ),
        'mean_native_confidence_on_voiced_frames': (
            sum(confidence) / len(confidence) if confidence else None
        ),
        'event_count': len(events),
        'eligible_event_count': sum(event.get('eligibility') == 'eligible' for event in events),
    }


def build_pitch_comparison(recording_sha256, candidates):
    """Build a guarded report; no independent reference means no winner/accuracy."""
    if not isinstance(recording_sha256, str) or not re.fullmatch(r'[0-9a-f]{64}', recording_sha256):
        raise ValueError('Invalid recording SHA-256')
    for value in candidates.values():
        window_sha256 = value.get('review_window_audio_sha256')
        if not isinstance(window_sha256, str) or not re.fullmatch(r'[0-9a-f]{64}', window_sha256):
            raise ValueError('Invalid candidate review-window SHA-256')
    if not isinstance(candidates, dict) or len(candidates) < 2:
        raise ValueError('At least two pitch-source candidates are required')
    return {
        'schema': 'krk.pitch-source-comparison/v1',
        'status': 'exploratory-no-independent-note-reference',
        'recording_sha256': recording_sha256,
        'review_window_audio_sha256_by_candidate': {
            name: candidate['review_window_audio_sha256'] for name, candidate in candidates.items()
        },
        'independent_note_reference': None,
        'candidates': candidates,
        'interpretation': (
            'Coverage, ambiguity, and detector agreement compare only internal detector behavior. '
            'They do not measure note accuracy or prove that detected pitch belongs to the lead singer.'
        ),
    }


def resolve_candidate_stems(report_dir, first_run, composition, runs_root):
    """Resolve manifest paths only inside managed attempt/report directories."""
    try:
        first_dir = contained(runs_root, first_run['execution']['directory'])
        stage1_stem = contained(first_dir, 'vocals.wav')
        if composition.get('strategy') in {
                'bve-direct-model-pass', 'bve-reduced-mixture-input', 'bve-backing-extraction'}:
            # Accept old report fields so prior comparisons remain auditable, but
            # always describe the BVE result as an unclassified residual candidate.
            residual_path = composition.get('residual_candidate_path', composition.get('lead_candidate_path'))
            residual_hash = composition.get('residual_candidate_sha256', composition.get('lead_candidate_sha256'))
            stage2_stem = contained(report_dir, residual_path)
            expected = (composition['first_stage_vocals_sha256'], residual_hash)
        else:
            stage2_stem = contained(report_dir, 'conditioned-vocal-candidate.wav')
            expected = (composition['first_stage_vocals_sha256'],
                        composition['second_stage_vocal_stem_sha256'])
    except (KeyError, TypeError) as error:
        raise ValueError('Malformed two-stage separation manifest') from error
    for stem, expected_hash in zip((stage1_stem, stage2_stem), expected):
        if not stem.is_file() or not isinstance(expected_hash, str) or digest(stem) != expected_hash:
            raise ValueError(f'Pitch stem is missing or its hash does not match the comparison: {stem}')
    return stage1_stem, stage2_stem


def resolve_bve_lead_difference(report_dir, composition):
    """Resolve the optional upstream-equation waveform only within the report."""
    path = composition.get('lead_difference_candidate_path')
    expected_hash = composition.get('lead_difference_candidate_sha256')
    if path is None and expected_hash is None:
        return None
    if not isinstance(path, str) or not isinstance(expected_hash, str):
        raise ValueError('Malformed BVE difference-candidate manifest')
    candidate = contained(report_dir, path)
    if not candidate.is_file() or digest(candidate) != expected_hash:
        raise ValueError(f'BVE difference candidate is missing or its hash does not match: {candidate}')
    return candidate


def _review_window_summary(result, regions, gap_seconds):
    frames = result['melody']
    events = result['melody_events']
    cursor = 0.0
    summaries = []
    for index, region in enumerate(regions):
        duration = region['end'] - region['start']
        start, end = cursor, cursor + duration
        window_frames = [frame for frame in frames if start <= frame.get('t', -1) < end]
        eligible = [frame for frame in window_frames if frame.get('melody_eligible')]
        window_events = [event for event in events if event.get('start', end) < end and event.get('end', start) > start]
        summaries.append({
            'original_start': region['start'],
            'original_end': region['end'],
            'stitched_start': start,
            'stitched_end': end,
            'frame_count': len(window_frames),
            'eligible_frames': len(eligible),
            'eligible_ratio': len(eligible) / len(window_frames) if window_frames else 0,
            'ambiguous_frames': sum(frame.get('lead_status') == 'ambiguous' for frame in window_frames),
            'events_overlapping_window': len(window_events),
        })
        cursor = end + (gap_seconds if index < len(regions) - 1 else 0)
    return summaries


def _run_pitch_worker(candidate_name, stem_path, stem_sha256, windows_path, report_dir,
                      recording_sha256, config, python_config, timeout, regions):
    safe_name = re.sub(r'[^A-Za-z0-9_-]+', '-', candidate_name).strip('-')
    job_path = report_dir / f'{safe_name}-melody-job.json'
    job_config = copy.deepcopy(config)
    job_config['python'] = python_config
    job = {'schema': 'krk.stage1/v1', 'stage': 'melody', 'audio': str(windows_path.resolve()),
           'config': job_config, 'audio_source': candidate_name}
    write_json(job_path, job)
    env = os.environ.copy()
    env['PYTHONPATH'] = str(LAB) + (os.pathsep + env['PYTHONPATH'] if env.get('PYTHONPATH') else '')
    execution = run_stage(
        LAB / 'runs', 'melody-review-' + safe_name,
        [python_config['melody'], str(LAB / 'lab.py'), '_worker', str(job_path)],
        {'recording_sha256': recording_sha256, 'input_stem_sha256': stem_sha256,
         'review_window_audio_sha256': digest(windows_path), 'config': job_config,
         'purpose': 'experimental-pitch-source-comparison'},
        env=env, timeout=timeout, reuse=False,
    )
    if execution['status'] != 'completed':
        raise RuntimeError(f'{candidate_name}: {execution["status"]}: {execution.get("reason")}')
    run_dir = LAB / 'runs' / execution['directory']
    result_path = run_dir / 'result.json'
    result = read_json(result_path)
    summary = summarize_pitch_result(result)
    return {
        'name': candidate_name,
        'source_stem_sha256': stem_sha256,
        'review_window_audio_sha256': digest(windows_path),
        'execution': execution,
        'prediction_path': str(result_path.resolve()),
        'detectors': result.get('melody_detectors'),
        'policy_version': result.get('melody_policy_version'),
        'summary': summary,
        'window_summary': _review_window_summary(result, regions, GAP_SECONDS),
    }


def run_comparison(comparison_path, runtime_config_path, local_config_path):
    comparison_path = Path(comparison_path).resolve()
    report = comparison_path.parent
    evidence = read_json(comparison_path)
    if evidence.get('schema') != 'krk.separation-comparison/v1':
        raise ValueError('Unsupported separation comparison schema')
    regions = ordered_regions(evidence['review']['regions'])
    if [(region['start'], region['end']) for region in regions] != EXPECTED_REGIONS:
        raise ValueError('Pitch comparison must use the four reviewed MIRROR windows')
    recording_sha256 = evidence['review'].get('source_sha256')
    if not isinstance(recording_sha256, str) or not re.fullmatch(r'[0-9a-f]{64}', recording_sha256):
        raise ValueError('Review does not contain a valid recording SHA-256')
    composition = evidence.get('composition') or {}
    runs = {item['name']: item for item in evidence.get('runs', [])}
    is_bve = composition.get('strategy') in {
        'bve-direct-model-pass', 'bve-reduced-mixture-input', 'bve-backing-extraction'}
    first_run_name = 'E-stage1-vocal-instrumental' if is_bve else 'D-stage1-vocal-instrumental'
    if is_bve:
        second_run_name = ('F-stage2-bve-reduced-mixture'
                           if composition.get('bve_input_mode') == 'uvr-reduced-mixture'
                           else 'E-stage2-bve-direct-model-pass')
        if second_run_name not in runs:
            second_run_name = 'E-stage2-bve-backing-vocal'
    else:
        second_run_name = 'D-stage2-conditioned-vocal'
    first_run = runs.get(first_run_name)
    if not first_run:
        raise ValueError('Two-stage separation execution is missing')
    second_run = runs.get(second_run_name)
    if not second_run:
        raise ValueError('Second-stage separation execution is missing')
    stage1_stem, stage2_stem = resolve_candidate_stems(
        report, first_run, composition, LAB / 'runs')

    runtime_config = read_json(runtime_config_path)
    local_config = read_json(local_config_path)
    config = copy.deepcopy(runtime_config)
    config['model_root'] = local_config['model_root']
    config['lock_root'] = str((LAB / 'runs').resolve())
    python_config = local_config['python']
    timeout = local_config.get('timeout_seconds', 7200)

    output_dir = report / ('pitch-source-comparison-' + uuid.uuid4().hex[:8])
    output_dir.mkdir(parents=True, exist_ok=False)
    window_records = []
    cursor = 0.0
    for index, region in enumerate(regions):
        duration = region['end'] - region['start']
        window_records.append({
            'original_start': region['start'], 'original_end': region['end'],
            'stitched_start': cursor, 'stitched_end': cursor + duration,
        })
        cursor += duration + (GAP_SECONDS if index < len(regions) - 1 else 0)

    candidate_records = {}
    second_candidate_name = 'stage2-bve-unclassified-residual' if is_bve else 'stage2-kara2-on-vocal-stem'
    pitch_inputs = [
        ('stage1-vocals', stage1_stem, first_run.get('settings')),
        (second_candidate_name, stage2_stem, second_run.get('settings')),
    ]
    if is_bve:
        difference_stem = resolve_bve_lead_difference(report, composition)
        if difference_stem is not None:
            pitch_inputs.append((
                'stage2-bve-rebalance-difference-unverified', difference_stem,
                second_run.get('settings'),
            ))
    for candidate_name, stem, candidate_config in pitch_inputs:
        windows_path = output_dir / f'{candidate_name}-review-windows.wav'
        graph = build_window_filter(regions)
        command(['ffmpeg', '-nostdin', '-v', 'error', '-xerror', '-i', str(stem.resolve()),
                 '-filter_complex', graph, '-map', '[out]', '-c:a', 'pcm_s16le', '-ar', '16000',
                 '-ac', '1', '-n', str(windows_path)])
        expected_duration = sum(record['stitched_end'] - record['stitched_start'] for record in window_records) + GAP_SECONDS * (len(regions) - 1)
        actual_duration = probe(windows_path)['duration']
        if abs(actual_duration - expected_duration) > 1 / 16000:
            raise RuntimeError(f'Review-window audio duration differs from the plan: {actual_duration}')
        candidate = _run_pitch_worker(
            candidate_name, stem, digest(stem), windows_path, output_dir,
            recording_sha256, config, python_config, timeout, regions,
        )
        candidate['stage_settings'] = candidate_config
        candidate['review_window_path'] = str(windows_path.resolve())
        candidate['review_window_segments'] = window_records
        candidate_records[candidate_name] = candidate

    document = build_pitch_comparison(recording_sha256, candidate_records)
    document.update({
        'generated_from_comparison': str(comparison_path),
        'model': first_run.get('model', 'UVR_MDXNET_KARA_2.onnx'),
        'model_sha256': first_run.get('model_sha256'),
        'settings': {
            'profile': config.get('version'), 'threads': config.get('threads'),
            'execution_device': 'CPU', 'pitch': config.get('pitch'),
            'gap_seconds': GAP_SECONDS, 'regions_chronological': window_records,
        },
        'resource_context': {
            'host_total_memory_bytes': next((
                candidate['execution'].get('resources', {}).get('after_exit', {}).get('system_total_bytes')
                for candidate in candidate_records.values()
                if candidate['execution'].get('resources', {}).get('after_exit', {}).get('system_total_bytes')
            ), None),
            'note': 'Observed host context, not a native 8 GB platform test.',
        },
    })
    result_path = output_dir / 'pitch-source-comparison.json'
    write_json(result_path, document)
    print(result_path)
    return result_path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--comparison', type=Path, required=True,
                        help='comparison.json generated by compare_separation.py')
    parser.add_argument('--runtime-config', type=Path, default=LAB / 'config.runtime.json')
    parser.add_argument('--local-config', type=Path, default=ROOT / '.local/config.json')
    args = parser.parse_args()
    run_comparison(args.comparison, args.runtime_config, args.local_config)


if __name__ == '__main__':
    main()
