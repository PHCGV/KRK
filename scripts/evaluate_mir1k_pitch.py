"""Evaluate pitch candidates against the CC BY MIR-1K labels (offline only)."""
import argparse
import importlib.metadata
import importlib.util
import math
import resource
import sys
import time
import types
from pathlib import Path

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
RMVPE_SOURCE_URL = ('https://github.com/RVC-Project/Retrieval-based-Voice-Conversion-WebUI/'
                    f'blob/{RMVPE_RVC_COMMIT}/infer/rmvpe.py')
REF_HOP_SECONDS = .02
REF_FIRST_FRAME_SECONDS = .02  # MIR-1K's loader assigns the first .pv line at label index 1.
DETECTOR_HOP_SECONDS = .01
PITCH_TOLERANCE_CENTS = 50.0


def parse_pitch_reference(contents):
    """Read fractional-MIDI .pv labels; 0 denotes an unvoiced frame."""
    if not isinstance(contents, str) or not contents.strip():
        raise ValueError('MIR-1K pitch reference is empty')
    values = []
    for line_number, line in enumerate(contents.splitlines(), start=1):
        try:
            value = float(line.strip())
        except (TypeError, ValueError) as error:
            raise ValueError(f'Invalid pitch label on line {line_number}') from error
        if not math.isfinite(value) or not 0 <= value <= 127:
            raise ValueError(f'Pitch label is outside [0, 127] on line {line_number}')
        values.append(value)
    if not values:
        raise ValueError('MIR-1K pitch reference is empty')
    return values


def _midi_to_hz(value):
    return 0.0 if value == 0 else 440.0 * (2 ** ((value - 69.0) / 12.0))


def align_reference_frames(reference_midi, prediction_frames, detector_hop_seconds=DETECTOR_HOP_SECONDS,
                           reference_hop_seconds=REF_HOP_SECONDS,
                           reference_first_frame_seconds=REF_FIRST_FRAME_SECONDS):
    """Sample estimates on the annotated 20 ms grid, without interpolation."""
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
        t = reference_first_frame_seconds + index * reference_hop_seconds
        prediction_index = int(round(t / detector_hop_seconds))
        frame = prediction_frames[prediction_index] if prediction_index < len(prediction_frames) else None
        value = frame.get('f0') if isinstance(frame, dict) and frame.get('eligible') is True else None
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
            value = None
        reference_hz.append(_midi_to_hz(float(midi)))
        estimated_hz.append(float(value) if value is not None else None)
    return reference_hz, estimated_hz


def _quantile(values, q):
    if not values:
        return None
    values = sorted(values)
    position = (len(values) - 1) * q
    lower, upper = math.floor(position), math.ceil(position)
    return values[lower] + (values[upper] - values[lower]) * (position - lower)


def summarize_pitch_metrics(reference_hz, estimated_hz, negative_control=False):
    """Summarize frame accuracy and voicing; no model winner is selected."""
    if len(reference_hz) != len(estimated_hz) or not reference_hz:
        raise ValueError('Reference and estimate arrays must have equal non-zero length')
    if negative_control:
        reference_hz = [0.0] * len(reference_hz)
    for value in estimated_hz:
        if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float))
                                  or not math.isfinite(value) or value <= 0):
            raise ValueError('Estimated pitch must be null or finite and positive')
    ref_active = [value > 0 for value in reference_hz]
    est_active = [value is not None for value in estimated_hz]
    n_ref = sum(ref_active)
    n_est = sum(est_active)
    joint_voiced = sum(ref and est for ref, est in zip(ref_active, est_active))
    false_alarms = sum(not ref and est for ref, est in zip(ref_active, est_active))
    errors = [1200 * math.log2(est / ref) for ref, est, ra, ea
              in zip(reference_hz, estimated_hz, ref_active, est_active) if ra and ea]
    correct = sum(abs(error) <= PITCH_TOLERANCE_CENTS for error in errors)
    unvoiced = len(reference_hz) - n_ref
    rpa = correct / n_ref if n_ref else None
    precision = correct / n_est if n_est else None
    conditional = correct / joint_voiced if joint_voiced else None
    voicing_precision = joint_voiced / n_est if n_est else None
    voicing_recall = joint_voiced / n_ref if n_ref else None
    return {
        'frame_count': len(reference_hz), 'reference_voiced_frames': n_ref,
        'candidate_voiced_frames': n_est, 'voicing_true_positive_frames': joint_voiced,
        'voicing_false_alarm_frames': false_alarms,
        'voicing_precision': voicing_precision, 'voicing_recall': voicing_recall,
        'voicing_f1': (2 * voicing_precision * voicing_recall / (voicing_precision + voicing_recall)
                       if voicing_precision is not None and voicing_recall is not None and
                       voicing_precision + voicing_recall else
                       0.0 if voicing_precision is not None and voicing_recall is not None else None),
        'voicing_false_alarm_ratio': false_alarms / unvoiced if unvoiced else None,
        'correct_pitch_frames_50c': correct, 'rpa_50c': rpa, 'precision_50c': precision,
        'pitch_accuracy_on_jointly_voiced': conditional,
        'median_signed_cents_on_jointly_voiced': _quantile(errors, .5),
        'median_absolute_cents_on_jointly_voiced': _quantile([abs(v) for v in errors], .5),
        'p95_absolute_cents_on_jointly_voiced': _quantile([abs(v) for v in errors], .95),
        'negative_control_false_positive_ratio': false_alarms / len(reference_hz) if negative_control else None,
        'negative_control': negative_control,
    }


def _load_rmvpe(source_path, weights_path, torch):
    if digest(source_path) != RMVPE_RVC_SOURCE_SHA256:
        raise ValueError('RMVPE source file does not match the pinned RVC commit')
    if digest(weights_path) != RMVPE_WEIGHT_SHA256:
        raise ValueError('RMVPE checkpoint SHA-256 does not match the pinned artifact')
    # RVC imports a CUDA graph helper on CPU; use a call-through shim and the
    # restricted PyTorch state-dictionary unpickler for this verified file.
    tools = types.ModuleType('tools'); tools.__path__ = []
    cuda_graph = types.ModuleType('tools.cuda_graph')
    cuda_graph.run_cuda_graph = lambda model, name, function, *args, **kwargs: function(*args, **kwargs)
    old_tools, old_cuda = sys.modules.get('tools'), sys.modules.get('tools.cuda_graph')
    original_load = torch.load
    sys.modules['tools'], sys.modules['tools.cuda_graph'] = tools, cuda_graph
    torch.load = lambda *args, **kwargs: original_load(*args, weights_only=True, **kwargs)
    try:
        spec = importlib.util.spec_from_file_location('krk_pinned_rmvpe_rvc', source_path)
        if spec is None or spec.loader is None:
            raise ValueError('Unable to import the pinned RMVPE source')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.RMVPE(str(weights_path), False, device='cpu')
    finally:
        torch.load = original_load
        if old_tools is None: sys.modules.pop('tools', None)
        else: sys.modules['tools'] = old_tools
        if old_cuda is None: sys.modules.pop('tools.cuda_graph', None)
        else: sys.modules['tools.cuda_graph'] = old_cuda


def _aggregate(rows):
    fields = ('frame_count', 'reference_voiced_frames', 'candidate_voiced_frames',
              'voicing_true_positive_frames', 'voicing_false_alarm_frames', 'correct_pitch_frames_50c')
    total = {key: sum(row['metrics'][key] for row in rows) for key in fields}
    nr, ne, tp, fp = (total['reference_voiced_frames'], total['candidate_voiced_frames'],
                      total['voicing_true_positive_frames'], total['voicing_false_alarm_frames'])
    unvoiced = total['frame_count'] - nr
    precision, recall = (tp / ne if ne else None), (tp / nr if nr else None)
    total.update({'rpa_50c': total['correct_pitch_frames_50c'] / nr if nr else None,
                  'precision_50c': total['correct_pitch_frames_50c'] / ne if ne else None,
                  'voicing_precision': precision, 'voicing_recall': recall,
                  'voicing_f1': 2 * precision * recall / (precision + recall)
                  if precision is not None and recall is not None and precision + recall else None,
                  'voicing_false_alarm_ratio': fp / unvoiced if unvoiced else None,
                  'negative_control_false_positive_ratio': fp / total['frame_count']
                  if rows and rows[0]['metrics']['negative_control'] else None,
                  'track_count': len({row['track_id'] for row in rows})})
    return total


def select_tracks_for_split(items, requested_split='all'):
    """Split by the manifest's speaker order; never tune on held-out speakers."""
    if requested_split not in {'all', 'calibration', 'evaluation'}:
        raise ValueError('Requested split must be all, calibration, or evaluation')
    if not isinstance(items, (list, tuple)) or not items:
        raise ValueError('MIR-1K subset contains no recordings')
    split_index = min(len(items), max(1, math.floor(len(items) * .75)))
    split_by_id = {item['id']: ('calibration' if index < split_index else 'evaluation')
                   for index, item in enumerate(items)}
    selected = [item for item in items if requested_split == 'all' or
                split_by_id[item['id']] == requested_split]
    if not selected:
        raise ValueError(f'MIR-1K subset has no tracks in the {requested_split} split')
    return selected, split_by_id, split_index


def run_evaluation(data_root, output_path, detectors, views, rmvpe_source=None, rmvpe_weights=None,
                   max_tracks=None, threads=2, rmvpe_thresholds=(.03,), requested_split='all'):
    import numpy as np
    import soundfile as sf
    import torch

    data_root, output_path = Path(data_root).resolve(), Path(output_path).resolve()
    if output_path.exists():
        raise FileExistsError(f'Refusing to overwrite benchmark output: {output_path}')
    manifest_path = data_root / 'manifest.json'
    manifest = read_json(manifest_path)
    if manifest.get('schema') != 'krk.mir1k-evaluation-subset/v1' or manifest.get('archive_md5') != DATASET_ARCHIVE_MD5:
        raise ValueError('Unsupported MIR-1K provenance manifest')
    if manifest.get('license') != DATASET_LICENSE:
        raise ValueError('MIR-1K license attribution is missing or changed')
    manifest_tracks = manifest['items'][:max_tracks] if max_tracks else manifest['items']
    tracks, split_by_id, split_index = select_tracks_for_split(manifest_tracks, requested_split)
    if not detectors or set(detectors) - {'pyin', 'torchcrepe', 'rmvpe'}:
        raise ValueError('Unknown pitch detector')
    if not views or set(views) - {'vocal', 'mono-mix', 'accompaniment'}:
        raise ValueError('Unknown MIR-1K audio view')
    if 'rmvpe' in detectors and (not rmvpe_source or not rmvpe_weights):
        raise ValueError('RMVPE requires pinned source and checkpoint paths')
    if ('rmvpe' in detectors and (not rmvpe_thresholds or any(
            isinstance(value, bool) or not isinstance(value, (int, float)) or
            not math.isfinite(value) or not 0 < value < 1 for value in rmvpe_thresholds))):
        raise ValueError('RMVPE thresholds must be finite values in (0, 1)')
    torch.set_num_threads(threads)
    rmvpe = _load_rmvpe(rmvpe_source, rmvpe_weights, torch) if 'rmvpe' in detectors else None
    config = {'sample_rate': 16000, 'hop_length': 160, 'fmin': 65.4, 'fmax': 1396.9,
              'torch_threads': threads, 'crepe_model': 'full', 'crepe_batch_size': 512,
              'crepe_silence_db': -80, 'crepe_hysteresis_lower': .19,
              'crepe_hysteresis_upper': .31, 'crepe_voiced_threshold': .31}
    start = time.perf_counter()
    rows, detector_seconds = [], {detector: 0.0 for detector in detectors if detector != 'rmvpe'}
    rmvpe_model_seconds = 0.0
    detector_names = [detector for detector in detectors if detector != 'rmvpe']
    if rmvpe:
        detector_names.extend(f'rmvpe@{threshold:.2f}' for threshold in rmvpe_thresholds)
    for track in tracks:
        audio_path, label_path = contained(data_root, track['audio_path']), contained(data_root, track['reference_path'])
        if digest(audio_path) != track['audio_sha256'] or digest(label_path) != track['reference_sha256']:
            raise ValueError(f'MIR-1K audio/reference hash mismatch: {track["id"]}')
        audio, rate = sf.read(audio_path, dtype='float32', always_2d=True)
        if rate != 16000 or audio.shape[1] != 2:
            raise ValueError(f'Expected 16 kHz stereo MIR-1K audio: {audio_path}')
        labels = parse_pitch_reference(label_path.read_text(encoding='utf-8'))
        audio_views = {'vocal': audio[:, 1], 'mono-mix': audio.mean(axis=1), 'accompaniment': audio[:, 0]}
        for view in views:
            signal = np.asarray(audio_views[view], dtype=np.float32)
            for detector in detectors:
                if detector == 'rmvpe':
                    tic = time.perf_counter()
                    mel = rmvpe.extract_mel(signal, center=True)
                    hidden = rmvpe.mel2hidden(mel).squeeze(0).detach().cpu().numpy()
                    rmvpe_model_seconds += time.perf_counter() - tic
                    for threshold in rmvpe_thresholds:
                        tic = time.perf_counter()
                        f0 = rmvpe.decode(hidden.copy(), thred=threshold)
                        detector_seconds[f'rmvpe@{threshold:.2f}'] = detector_seconds.get(
                            f'rmvpe@{threshold:.2f}', 0.0) + time.perf_counter() - tic
                        frames = [{'t': i * DETECTOR_HOP_SECONDS, 'f0': float(value) if value > 0 else None,
                                   'eligible': bool(value > 0)} for i, value in enumerate(f0)]
                        reference_hz, estimated_hz = align_reference_frames(labels, frames)
                        negative = view == 'accompaniment'
                        rows.append({'track_id': track['id'], 'split': split_by_id[track['id']],
                                     'audio_sha256': track['audio_sha256'], 'reference_sha256': track['reference_sha256'],
                                     'view': view, 'detector': f'rmvpe@{threshold:.2f}', 'threshold': threshold,
                                     'metrics': summarize_pitch_metrics(reference_hz, estimated_hz, negative)})
                    continue
                tic = time.perf_counter()
                if detector == 'pyin':
                    frames = _pyin_frames(signal, config, DEFAULT_POLICY, chunk_seconds=30)
                else:
                    frames = _torchcrepe_frames(signal, config, DEFAULT_POLICY)
                detector_seconds[detector] += time.perf_counter() - tic
                reference_hz, estimated_hz = align_reference_frames(labels, frames)
                negative = view == 'accompaniment'
                rows.append({'track_id': track['id'], 'split': split_by_id[track['id']],
                             'audio_sha256': track['audio_sha256'], 'reference_sha256': track['reference_sha256'],
                             'view': view, 'detector': detector,
                             'metrics': summarize_pitch_metrics(reference_hz, estimated_hz, negative)})
            print(f'Completed {track["id"]} · {view}', flush=True)

    aggregates = {view: {split: {detector: _aggregate([row for row in rows if row['view'] == view and
                                                       row['split'] == split and row['detector'] == detector])
                                  for detector in detector_names}
                        for split in ('calibration', 'evaluation')
                        if any(row['view'] == view and row['split'] == split for row in rows)}
                  for view in views}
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
                    'limitations': ['exploratory subset, not a randomized held-out partition',
                                    'labels were not independently re-reviewed by KRK',
                                    'does not establish performance on MIRROR or Japanese commercial recordings']},
        'status_notes': {'production_detector_changed': False, 'winner_selected': False,
                         'krk_accuracy_claim': False, 'MIRROR_ground_truth': False,
                         'selected_split': requested_split,
                         'split_policy': f'First {split_index} archive-ordered speaker IDs are calibration; remainder are held out.'},
        'runtime': {'python': sys.version.split()[0], 'torch': torch.__version__,
                    'librosa': __import__('librosa').__version__, 'threads': threads, 'device': 'CPU',
                    'sample_rate_hz': 16000, 'detector_hop_seconds': DETECTOR_HOP_SECONDS,
                    'reference_hop_seconds': REF_HOP_SECONDS, 'reference_first_frame_seconds': REF_FIRST_FRAME_SECONDS,
                    'pitch_tolerance_cents': PITCH_TOLERANCE_CENTS, 'pitch_policy': DEFAULT_POLICY,
                    'rmvpe_native_threshold': .03 if rmvpe else None,
                    'rmvpe_thresholds_swept': list(rmvpe_thresholds) if rmvpe else [],
                    'rmvpe_model_inference_seconds_shared_across_thresholds': rmvpe_model_seconds,
                    'rmvpe_source_url': RMVPE_SOURCE_URL if rmvpe else None,
                    'rmvpe_source_sha256': digest(rmvpe_source) if rmvpe else None,
                    'rmvpe_weights_sha256': digest(rmvpe_weights) if rmvpe else None,
                    'rmvpe_threshold_note': 'Upstream max-salience threshold; not calibrated for KRK.' if rmvpe else None,
                    'torchcrepe': {**config, 'version': torchcrepe_version} if 'torchcrepe' in detectors else None,
                    'detector_seconds': detector_seconds, 'wall_seconds': time.perf_counter() - start,
                    'max_rss_kib': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss},
        'aggregates_by_audio_view': aggregates, 'per_track': rows,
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
    parser.add_argument('--split', choices=('all', 'calibration', 'evaluation'), default='all',
                        help='Select manifest-ordered calibration speakers or held-out evaluation speakers.')
    parser.add_argument('--rmvpe-thresholds', default='0.03,0.05,0.10,0.20,0.30,0.50')
    parser.add_argument('--threads', type=int, default=2)
    args = parser.parse_args()
    if args.max_tracks is not None and args.max_tracks < 1:
        parser.error('--max-tracks must be positive')
    if args.threads < 1:
        parser.error('--threads must be positive')
    try:
        thresholds = [float(value.strip()) for value in args.rmvpe_thresholds.split(',') if value.strip()]
    except ValueError:
        parser.error('--rmvpe-thresholds must be comma-separated numbers')
    out = run_evaluation(args.data_root, args.out,
                         [v.strip() for v in args.detectors.split(',') if v.strip()],
                         [v.strip() for v in args.views.split(',') if v.strip()],
                         args.rmvpe_source.resolve(), args.rmvpe_weights.resolve(), args.max_tracks,
                         args.threads, thresholds, args.split)
    print(out)


if __name__ == '__main__':
    main()
