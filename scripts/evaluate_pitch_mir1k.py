"""Evaluate singing-pitch candidates against the CC BY MIR-1K pitch labels.

This is an offline research harness. It never changes the production detector
or treats a benchmark result as proof of note accuracy on another recording.
"""
import argparse
import importlib.util
import math
import os
from pathlib import Path
import resource
import sys
import time
import types

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / 'experiments/stage-1'
sys.path.insert(0, str(LAB))

from krk_lab.pitch import DEFAULT_POLICY
from krk_lab.storage import contained, digest, read_json, write_json
from krk_lab.worker import _pyin_frames, _torchcrepe_frames

DATASET_DOI = '10.6084/m9.figshare.5802891.v1'
DATASET_SOURCE = 'https://figshare.com/articles/dataset/MIR-1K_rar/5802891'
DATASET_LICENSE = 'CC BY 4.0'
DATASET_ARCHIVE_MD5 = '1810d01457ccbb84a0b41c4da53eee74'
RMVPE_WEIGHT_SHA256 = '6d62215f4306e3ca278246188607209f09af3dc77ed4232efdd069798c4ec193'
RMVPE_RVC_COMMIT = '81eed5e8f68b6bed1789f682fe78cdd324495afc'
RMVPE_RVC_SOURCE_SHA256 = '074171aec63e4b68f04d8691c62af50a1d99b9bc6dc56c4d6749fad4ba64853a'
RMVPE_SOURCE_URL = (
    'https://github.com/RVC-Project/Retrieval-based-Voice-Conversion-WebUI/'
    f'blob/{RMVPE_RVC_COMMIT}/infer/rmvpe.py'
)
MIR1K_REFERENCE_HOP_SECONDS = .02
MIR1K_REFERENCE_FIRST_FRAME_SECONDS = .02
DETECTOR_HOP_SECONDS = .01
PITCH_TOLERANCE_CENTS = 50.0


def parse_pitch_reference(contents):
    """Read MIR-1K .pv values (fractional MIDI; zero means unvoiced)."""
    if not isinstance(contents, str) or not contents.strip():
        raise ValueError('MIR-1K pitch reference is empty')
    values = []
    for line_number, line in enumerate(contents.splitlines(), start=1):
        try:
            value = float(line.strip())
        except (TypeError, ValueError) as error:
            raise ValueError(f'Invalid pitch label on line {line_number}') from error
        if not math.isfinite(value) or value < 0 or value > 127:
            raise ValueError(f'Pitch label is outside [0, 127] on line {line_number}')
        values.append(value)
    if not values:
        raise ValueError('MIR-1K pitch reference is empty')
    return values


def _midi_to_hz(value):
    return 0.0 if value == 0 else 440.0 * (2.0 ** ((value - 69.0) / 12.0))


def align_reference_frames(reference_midi, prediction_frames, detector_hop_seconds=DETECTOR_HOP_SECONDS,
                           reference_hop_seconds=MIR1K_REFERENCE_HOP_SECONDS,
                           reference_first_frame_seconds=MIR1K_REFERENCE_FIRST_FRAME_SECONDS):
    """Sample detector estimates on the label grid documented by MIR-1K's loader.

    The original MIR-1K RMVPE loader starts assigning .pv line 1 at frame index
    1, i.e. 20 ms. Sampling at the same timestamp avoids interpolation that
    could hide detector onset/offset errors.
    """
    if not isinstance(reference_midi, (list, tuple)) or not reference_midi:
        raise ValueError('At least one reference frame is required')
    for step in (detector_hop_seconds, reference_hop_seconds):
        if isinstance(step, bool) or not isinstance(step, (int, float)) or not math.isfinite(step) or step <= 0:
            raise ValueError('Frame intervals must be finite and positive')
    if (isinstance(reference_first_frame_seconds, bool) or
            not isinstance(reference_first_frame_seconds, (int, float)) or
            not math.isfinite(reference_first_frame_seconds) or reference_first_frame_seconds < 0):
        raise ValueError('Reference first-frame time must be finite and non-negative')

    reference_hz, estimated_hz = [], []
    for index, midi in enumerate(reference_midi):
        if isinstance(midi, bool) or not isinstance(midi, (int, float)) or not math.isfinite(midi) or not 0 <= midi <= 127:
            raise ValueError('Invalid MIDI pitch reference')
        timestamp = reference_first_frame_seconds + index * reference_hop_seconds
        prediction_index = int(round(timestamp / detector_hop_seconds))
        frame = prediction_frames[prediction_index] if prediction_index < len(prediction_frames) else None
        pitch = frame.get('f0') if isinstance(frame, dict) and frame.get('eligible') is True else None
        if isinstance(pitch, bool) or not isinstance(pitch, (int, float)) or not math.isfinite(pitch) or pitch <= 0:
            pitch = None
        reference_hz.append(_midi_to_hz(float(midi)))
        estimated_hz.append(float(pitch) if pitch is not None else None)
    return reference_hz, estimated_hz


def summarize_pitch_metrics(reference_hz, estimated_hz, negative_control=False):
    """Compute frame metrics; they describe only this annotated corpus subset."""
    if len(reference_hz) != len(estimated_hz) or not reference_hz:
        raise ValueError('Reference and estimate arrays must have equal non-zero length')
    if negative_control:
        reference_hz = [0.0] * len(reference_hz)
    if any(value is not None and (isinstance(value, bool) or not isinstance(value, (int, float)) or
                                  not math.isfinite(value) or value <= 0) for value in estimated_hz):
        raise ValueError('Estimated pitch must be null or finite and positive')
    ref_voiced = [value > 0 for value in reference_hz]
    est_voiced = [value is not None for value in estimated_hz]
    reference_voiced_count = sum(ref_voiced)
    estimated_voiced_count = sum(est_voiced)
    true_voiced_estimates = sum(ref and est for ref, est in zip(ref_voiced, est_voiced))
    false_alarms = sum(not ref and est for ref, est in zip(ref_voiced, est_voiced))
    cents_errors = []
    for reference, estimated, ref_active, est_active in zip(reference_hz, estimated_hz, ref_voiced, est_voiced):
        if ref_active and est_active:
            cents_errors.append(1200.0 * math.log2(estimated / reference))
    correct_pitch_count = sum(abs(error) <= PITCH_TOLERANCE_CENTS for error in cents_errors)
    precision = correct_pitch_count / estimated_voiced_count if estimated_voiced_count else None
    recall = correct_pitch_count / reference_voiced_count if reference_voiced_count else None
    conditional_pitch_accuracy = correct_pitch_count / true_voiced_estimates if true_voiced_estimates else None
    f1 = (2 * precision * recall / (precision + recall)
          if precision is not None and recall is not None and precision + recall else 0.0
          if precision is not None and recall is not None else None)
    unvoiced_count = len(reference_hz) - reference_voiced_count
    return {
        'frame_count': len(reference_hz),
        'reference_voiced_frames': reference_voiced_count,
        'candidate_voiced_frames': estimated_voiced_count,
        'voicing_true_positive_frames': true_voiced_estimates,
        'voicing_false_alarm_frames': false_alarms,
        'voicing_precision': true_voiced_estimates / estimated_voiced_count if estimated_voiced_count else None,
        'voicing_recall': true_voiced_estimates / reference_voiced_count if reference_voiced_count else None,
        'voicing_f1': (2 * (true_voiced_estimates / estimated_voiced_count) *
                       (true_voiced_estimates / reference_voiced_count) /
                       ((true_voiced_estimates / estimated_voiced_count) +
                        (true_voiced_estimates / reference_voiced_count))
                       if estimated_voiced_count and reference_voiced_count and true_voiced_estimates else
                       0.0 if estimated_voiced_count and reference_voiced_count else None),
        'voicing_false_alarm_ratio': false_alarms / unvoiced_count if unvoiced_count else None,
        'correct_pitch_frames_50c': correct_pitch_count,
        'rpa_50c': correct_pitch_count / reference_voiced_count if reference_voiced_count else None,
        'precision_50c': precision,
        'pitch_accuracy_on_jointly_voiced': conditional_pitch_accuracy,
        'median_signed_cents_on_jointly_voiced': sorted(cents_errors)[len(cents_errors) // 2] if cents_errors else None,
        'median_absolute_cents_on_jointly_voiced': _quantile([abs(value) for value in cents_errors], .5),
        'p95_absolute_cents_on_jointly_voiced': _quantile([abs(value) for value in cents_errors], .95),
        'negative_control_false_positive_ratio': false_alarms / len(reference_hz) if negative_control else None,
        'negative_control': negative_control,
    }


def _quantile(values, q):
    if not values:
        return None
    ordered = sorted(values)
    position = (len(ordered) - 1) * q
    lower, upper = math.floor(position), math.ceil(position)
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower)


def _load_rmvpe(source_path, weights_path, torch):
    if digest(source_path) != RMVPE_RVC_SOURCE_SHA256:
        raise ValueError('RMVPE source file does not match the pinned RVC commit')
    if digest(weights_path) != RMVPE_WEIGHT_SHA256:
        raise ValueError('RMVPE checkpoint SHA-256 does not match the pinned artifact')

    # The upstream wrapper imports a CUDA-graph helper even on CPU. Use a
    # call-through shim, and force torch's restricted state-dict unpickler.
    tools = types.ModuleType('tools')
    tools.__path__ = []
    cuda_graph = types.ModuleType('tools.cuda_graph')
    cuda_graph.run_cuda_graph = lambda model, name, function, *args, **kwargs: function(*args, **kwargs)
    previous_tools = sys.modules.get('tools')
    previous_cuda_graph = sys.modules.get('tools.cuda_graph')
    sys.modules['tools'] = tools
    sys.modules['tools.cuda_graph'] = cuda_graph
    original_load = torch.load

    def restricted_load(*args, **kwargs):
        kwargs['weights_only'] = True
        return original_load(*args, **kwargs)

    torch.load = restricted_load
    try:
        spec = importlib.util.spec_from_file_location('krk_pinned_rmvpe_rvc', source_path)
        if spec is None or spec.loader is None:
            raise ValueError('Unable to import the pinned RMVPE source')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.RMVPE(str(weights_path), False, device='cpu')
    finally:
        torch.load = original_load
        if previous_tools is None:
            sys.modules.pop('tools', None)
        else:
            sys.modules['tools'] = previous_tools
        if previous_cuda_graph is None:
            sys.modules.pop('tools.cuda_graph', None)
        else:
            sys.modules['tools.cuda_graph'] = previous_cuda_graph


def _aggregate(rows):
    count_fields = ('frame_count', 'reference_voiced_frames', 'candidate_voiced_frames',
                    'voicing_true_positive_frames', 'voicing_false_alarm_frames', 'correct_pitch_frames_50c')
    result = {key: sum(row['metrics'][key] for row in rows) for key in count_fields}
    reference_voiced = result['reference_voiced_frames']
    candidate_voiced = result['candidate_voiced_frames']
    true_voiced = result['voicing_true_positive_frames']
    false_alarms = result['voicing_false_alarm_frames']
    unvoiced = result['frame_count'] - reference_voiced
    correct = result['correct_pitch_frames_50c']
    result.update({
        'rpa_50c': correct / reference_voiced if reference_voiced else None,
        'precision_50c': correct / candidate_voiced if candidate_voiced else None,
        'voicing_precision': true_voiced / candidate_voiced if candidate_voiced else None,
        'voicing_recall': true_voiced / reference_voiced if reference_voiced else None,
        'voicing_false_alarm_ratio': false_alarms / unvoiced if unvoiced else None,
        'negative_control_false_positive_ratio': false_alarms / result['frame_count'] if rows and rows[0]['metrics']['negative_control'] else None,
        'track_count': len({row['track_id'] for row in rows}),
    })
    return result


def run_evaluation(data_root, output_path, detectors, views, rmvpe_source=None, rmvpe_weights=None,
                   max_tracks=None, threads=2):
    import numpy as np
    import soundfile as sf
    import torch

    data_root, output_path = Path(data_root).resolve(), Path(output_path).resolve()
    if output_path.exists():
        raise FileExistsError(f'Refusing to overwrite benchmark output: {output_path}')
    manifest_path = data_root / 'manifest.json'
    manifest = read_json(manifest_path)
    if (manifest.get('schema') != 'krk.mir1k-evaluation-subset/v1' or
            manifest.get('archive_md5') != DATASET_ARCHIVE_MD5 or
            manifest.get('license') != DATASET_LICENSE):
        raise ValueError('Unsupported MIR-1K provenance manifest')
    tracks = manifest['items'][:max_tracks] if max_tracks else manifest['items']
    if not tracks:
        raise ValueError('MIR-1K subset contains no recordings')
    if not detectors or set(detectors) - {'pyin', 'torchcrepe', 'rmvpe'}:
        raise ValueError('Detectors must be selected from pyin, torchcrepe, and rmvpe')
    if not views or set(views) - {'vocal', 'mono-mix', 'accompaniment'}:
        raise ValueError('Views must be selected from vocal, mono-mix, and accompaniment')
    if 'rmvpe' in detectors and (not rmvpe_source or not rmvpe_weights):
        raise ValueError('RMVPE requires pinned source and checkpoint paths')

    torch.set_num_threads(threads)
    rmvpe = _load_rmvpe(rmvpe_source, rmvpe_weights, torch) if 'rmvpe' in detectors else None
    config = {'sample_rate': 16000, 'hop_length': 160, 'fmin': 65.4, 'fmax': 1396.9,
              'torch_threads': threads, 'crepe_model': 'full', 'crepe_batch_size': 512,
              'crepe_silence_db': -80, 'crepe_hysteresis_lower': .19,
              'crepe_hysteresis_upper': .31, 'crepe_voiced_threshold': .31}
    runtime = {'python': sys.version.split()[0], 'torch': torch.__version__,
               'librosa': __import__('librosa').__version__, 'threads': threads,
               'device': 'CPU', 'sample_rate_hz': 16000,
               'reference_hop_seconds': MIR1K_REFERENCE_HOP_SECONDS,
               'reference_first_frame_seconds': MIR1K_REFERENCE_FIRST_FRAME_SECONDS,
               'detector_hop_seconds': DETECTOR_HOP_SECONDS,
               'pitch_tolerance_cents': PITCH_TOLERANCE_CENTS,
               'pitch_policy': DEFAULT_POLICY,
               'rmvpe_native_threshold': .03 if rmvpe else None,
               'rmvpe_threshold_note': 'Upstream max-salience threshold; not calibrated for KRK.' if rmvpe else None,
               'torchcrepe': config if 'torchcrepe' in detectors else None}
    execution_start = time.perf_counter()
    rows, detector_seconds = [], {name: 0.0 for name in detectors}
    for track in tracks:
        audio_path = contained(data_root, track['audio_path'])
        reference_path = contained(data_root, track['reference_path'])
        if digest(audio_path) != track['audio_sha256'] or digest(reference_path) != track['reference_sha256']:
            raise ValueError(f'MIR-1K audio/reference hash mismatch: {track["id"]}')
        audio, sample_rate = sf.read(audio_path, dtype='float32', always_2d=True)
        if sample_rate != 16000 or audio.shape[1] != 2:
            raise ValueError(f'Expected 16 kHz stereo MIR-1K audio: {audio_path}')
        labels = parse_pitch_reference(reference_path.read_text(encoding='utf-8'))
        audio_views = {'vocal': audio[:, 1], 'mono-mix': audio.mean(axis=1),
                       'accompaniment': audio[:, 0]}
        for view in views:
            signal = np.asarray(audio_views[view], dtype=np.float32)
            for detector in detectors:
                tic = time.perf_counter()
                if detector == 'pyin':
                    frames = _pyin_frames(signal, config, DEFAULT_POLICY, chunk_seconds=30)
                elif detector == 'torchcrepe':
                    frames = _torchcrepe_frames(signal, config, DEFAULT_POLICY)
                else:
                    estimates = rmvpe.infer_from_audio(signal, thred=.03)
                    frames = [{'t': index * DETECTOR_HOP_SECONDS, 'f0': float(value) if value > 0 else None,
                               'eligible': bool(value > 0)} for index, value in enumerate(estimates)]
                detector_seconds[detector] += time.perf_counter() - tic
                reference_hz, predicted_hz = align_reference_frames(labels, frames)
                negative_control = view == 'accompaniment'
                metrics = summarize_pitch_metrics(reference_hz, predicted_hz,
                                                  negative_control=negative_control)
                rows.append({'track_id': track['id'], 'audio_sha256': track['audio_sha256'],
                             'reference_sha256': track['reference_sha256'], 'view': view,
                             'detector': detector, 'metrics': metrics})
            print(f'Completed {track["id"]} · {view}', flush=True)

    grouped = {}
    for view in views:
        grouped[view] = {}
        for detector in detectors:
            selected = [row for row in rows if row['view'] == view and row['detector'] == detector]
            grouped[view][detector] = _aggregate(selected)
    import importlib.metadata
    try:
        torchcrepe_version = importlib.metadata.version('torchcrepe') if 'torchcrepe' in detectors else None
    except importlib.metadata.PackageNotFoundError:
        torchcrepe_version = None
    report = {
        'schema': 'krk.mir1k-pitch-benchmark/v1',
        'status': 'exploratory-independent-dataset-labels-not-reviewed-by-KRK',
        'dataset': {'name': 'MIR-1K', 'doi': DATASET_DOI, 'source': DATASET_SOURCE,
                    'license': DATASET_LICENSE, 'archive_md5': manifest['archive_md5'],
                    'selection': manifest['selection'], 'subset_manifest_sha256': digest(manifest_path),
                    'reference_type': 'dataset-provided manually annotated semitone F0 contour',
                    'limitations': ['annotated subset is not a held-out randomized partition',
                                    'labels are independent of KRK predictions but were not re-reviewed by KRK',
                                    'does not establish performance on Japanese commercial recordings or MIRROR']},
        'status_notes': {'production_detector_changed': False, 'winner_selected': False,
                         'krk_accuracy_claim': False, 'mIRROR_ground_truth': False},
        'runtime': {**runtime, 'torchcrepe_version': torchcrepe_version,
                    'detector_seconds': detector_seconds,
                    'wall_seconds': time.perf_counter() - execution_start,
                    'max_rss_kib': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss},
        'aggregates_by_audio_view': grouped,
        'per_track': rows,
    }
    write_json(output_path, report)
    return output_path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-root', type=Path, default=ROOT / '.local/datasets/MIR-1K/evaluation-subset')
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--detectors', default='pyin,torchcrepe,rmvpe')
    parser.add_argument('--views', default='vocal,mono-mix,accompaniment')
    parser.add_argument('--rmvpe-source', type=Path, default=ROOT / '.local/models/pitch/rmvpe_rvc.py')
    parser.add_argument('--rmvpe-weights', type=Path, default=ROOT / '.local/models/pitch/rmvpe.pt')
    parser.add_argument('--max-tracks', type=int)
    parser.add_argument('--threads', type=int, default=2)
    args = parser.parse_args()
    if args.max_tracks is not None and args.max_tracks < 1:
        parser.error('--max-tracks must be positive')
    if args.threads < 1:
        parser.error('--threads must be positive')
    output = run_evaluation(args.data_root, args.out,
                            [item.strip() for item in args.detectors.split(',') if item.strip()],
                            [item.strip() for item in args.views.split(',') if item.strip()],
                            args.rmvpe_source.resolve(), args.rmvpe_weights.resolve(),
                            args.max_tracks, args.threads)
    print(output)


if __name__ == '__main__':
    main()
