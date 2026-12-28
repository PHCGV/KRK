"""Measure pitch tracking on stems from the hash-bound MIR-1K separation run."""
import argparse
import importlib.metadata
import math
import resource
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / 'experiments/stage-1'
sys.path.insert(0, str(ROOT / 'scripts'))
from evaluate_mir1k_pitch import (DATASET_ARCHIVE_MD5, DATASET_DOI, DATASET_LICENSE,
                                  _aggregate, _load_rmvpe, align_reference_frames,
                                  parse_pitch_reference, summarize_pitch_metrics)
sys.path.insert(0, str(LAB))
from krk_lab.pitch import DEFAULT_POLICY
from krk_lab.storage import contained, digest, read_json, write_json
from krk_lab.worker import _pyin_frames, _torchcrepe_frames, audio_array

PITCH_CONFIG = {'sample_rate': 16000, 'hop_length': 160, 'fmin': 65.4, 'fmax': 1396.9,
                'crepe_model': 'full', 'crepe_batch_size': 512, 'crepe_silence_db': -80,
                'crepe_hysteresis_lower': .19, 'crepe_hysteresis_upper': .31,
                'crepe_voiced_threshold': .31}
RMVPE_THRESHOLD = .03


def detector_output_names(detectors, rmvpe_thresholds):
    names = [detector for detector in detectors if detector != 'rmvpe']
    if 'rmvpe' in detectors:
        names.extend(f'rmvpe@{threshold:.2f}' for threshold in rmvpe_thresholds)
    return names


def reference_for_stem(labels, stem):
    if stem == 'vocals':
        return list(labels), False
    if stem == 'instrumental':
        return [0.0] * len(labels), True
    raise ValueError('Expected a vocals or instrumental separation stem')


def _nearest_midi_note(frequency_hz):
    if frequency_hz is None:
        return None
    midi = 69.0 + 12.0 * math.log2(frequency_hz / 440.0)
    return math.floor(midi + 0.5)


def summarize_note_class_metrics(reference_hz, estimated_hz, negative_control=False):
    """Compare quantized, observed F0 to nearest equal-tempered MIDI notes.

    This is a frame-level note-label proxy derived from MIR-1K's fractional
    MIDI pitch contour, not a comparison with a score or karaoke note chart.
    """
    if len(reference_hz) != len(estimated_hz) or not reference_hz:
        raise ValueError('Reference and estimate arrays must have equal non-zero length')
    if not isinstance(negative_control, bool):
        raise ValueError('Negative-control flag must be boolean')
    for value in reference_hz:
        if (isinstance(value, bool) or not isinstance(value, (int, float)) or
                not math.isfinite(value) or value < 0):
            raise ValueError('Reference pitch must be finite and non-negative')
    for value in estimated_hz:
        if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float))
                                  or not math.isfinite(value) or value <= 0):
            raise ValueError('Estimated pitch must be null or finite and positive')

    reference_voiced = [value > 0 for value in reference_hz]
    if negative_control:
        reference_voiced = [False] * len(reference_hz)
    estimate_voiced = [value is not None for value in estimated_hz]
    reference_count = sum(reference_voiced)
    estimate_count = sum(estimate_voiced)
    joint_count = sum(ref and est for ref, est in zip(reference_voiced, estimate_voiced))
    false_alarm_count = sum(not ref and est for ref, est in zip(reference_voiced, estimate_voiced))
    missed_count = sum(ref and not est for ref, est in zip(reference_voiced, estimate_voiced))

    note_errors = []
    for reference, estimate, ref_active, est_active in zip(
            reference_hz, estimated_hz, reference_voiced, estimate_voiced):
        if ref_active and est_active:
            note_errors.append(_nearest_midi_note(estimate) - _nearest_midi_note(reference))
    correct_count = sum(error == 0 for error in note_errors)
    octave_error_count = sum(error != 0 and error % 12 == 0 for error in note_errors)
    other_error_count = joint_count - correct_count - octave_error_count
    precision = correct_count / estimate_count if estimate_count and not negative_control else None
    recall = correct_count / reference_count if reference_count else None
    return {
        'note_class_frame_count': len(reference_hz),
        'note_class_reference_frames': reference_count,
        'note_class_candidate_frames': estimate_count,
        'note_class_jointly_voiced_frames': joint_count,
        'note_class_correct_frames': correct_count,
        'note_class_octave_error_frames': octave_error_count,
        'note_class_other_error_frames': other_error_count,
        'note_class_false_alarm_frames': false_alarm_count,
        'note_class_missed_frames': missed_count,
        'note_class_accuracy_on_reference_voiced': recall,
        'note_class_accuracy_on_jointly_voiced': correct_count / joint_count if joint_count else None,
        'note_class_precision': precision,
        'note_class_recall': recall,
        'note_class_f1': (2 * precision * recall / (precision + recall)
                          if precision is not None and recall is not None and precision + recall
                          else 0.0 if precision is not None and recall is not None else None),
        'note_class_false_alarm_ratio': false_alarm_count / (len(reference_hz) - reference_count)
        if len(reference_hz) > reference_count else None,
        'note_class_negative_control_false_positive_ratio': estimate_count / len(reference_hz)
        if negative_control else None,
        'note_class_negative_control': negative_control,
    }


def aggregate_note_class_metrics(rows):
    """Pool note-class counts across clips before deriving aggregate rates."""
    if not rows:
        raise ValueError('At least one note-class result is required')
    fields = ('note_class_frame_count', 'note_class_reference_frames', 'note_class_candidate_frames',
              'note_class_jointly_voiced_frames', 'note_class_correct_frames',
              'note_class_octave_error_frames', 'note_class_other_error_frames',
              'note_class_false_alarm_frames', 'note_class_missed_frames')
    totals = {field: sum(row[field] for row in rows) for field in fields}
    reference_count = totals['note_class_reference_frames']
    candidate_count = totals['note_class_candidate_frames']
    joint_count = totals['note_class_jointly_voiced_frames']
    correct_count = totals['note_class_correct_frames']
    frame_count = totals['note_class_frame_count']
    negative_control = all(row['note_class_negative_control'] for row in rows)
    precision = correct_count / candidate_count if candidate_count and not negative_control else None
    recall = correct_count / reference_count if reference_count else None
    totals.update({
        'note_class_accuracy_on_reference_voiced': recall,
        'note_class_accuracy_on_jointly_voiced': correct_count / joint_count if joint_count else None,
        'note_class_precision': precision,
        'note_class_recall': recall,
        'note_class_f1': (2 * precision * recall / (precision + recall)
                          if precision is not None and recall is not None and precision + recall
                          else 0.0 if precision is not None and recall is not None else None),
        'note_class_false_alarm_ratio': totals['note_class_false_alarm_frames'] /
        (frame_count - reference_count) if frame_count > reference_count else None,
        'note_class_negative_control_false_positive_ratio': candidate_count / frame_count
        if negative_control else None,
        'note_class_negative_control': negative_control,
        'track_count': len(rows),
    })
    return totals


def run_evaluation(separation_report_path, data_root, output_path, detectors=('pyin', 'torchcrepe', 'rmvpe'),
                   threads=2, rmvpe_source=None, rmvpe_weights=None, rmvpe_thresholds=(RMVPE_THRESHOLD,)):
    import torch

    separation_report_path, data_root, output_path = (Path(separation_report_path).resolve(),
        Path(data_root).resolve(), Path(output_path).resolve())
    if output_path.exists():
        raise FileExistsError(f'Refusing to overwrite pitch evaluation: {output_path}')
    separation = read_json(separation_report_path)
    if (separation.get('schema') != 'krk.mir1k-separation-benchmark/v1' or
            separation.get('status') != 'completed-exploratory-no-production-change' or
            separation.get('dataset', {}).get('archive_md5') != DATASET_ARCHIVE_MD5):
        raise ValueError('A completed, provenance-checked MIR-1K separation report is required')
    if not detectors or set(detectors) - {'pyin', 'torchcrepe', 'rmvpe'}:
        raise ValueError('Select pitch detectors from pyin, torchcrepe, and rmvpe')
    if 'rmvpe' in detectors and (not rmvpe_source or not rmvpe_weights):
        raise ValueError('RMVPE requires the pinned source and checkpoint')
    if ('rmvpe' in detectors and (not rmvpe_thresholds or any(
            isinstance(value, bool) or not isinstance(value, (int, float)) or
            not math.isfinite(value) or not 0 < value < 1 for value in rmvpe_thresholds))):
        raise ValueError('RMVPE thresholds must be finite values in (0, 1)')
    manifest_path = data_root / 'manifest.json'
    manifest = read_json(manifest_path)
    if (manifest.get('schema') != 'krk.mir1k-evaluation-subset/v1' or
            manifest.get('archive_md5') != DATASET_ARCHIVE_MD5 or manifest.get('license') != DATASET_LICENSE):
        raise ValueError('MIR-1K source manifest is unsupported or incomplete')
    manifest_by_id = {item['id']: item for item in manifest['items']}
    torch.set_num_threads(threads)
    rmvpe = (_load_rmvpe(Path(rmvpe_source).resolve(), Path(rmvpe_weights).resolve(), torch)
             if 'rmvpe' in detectors else None)
    output_names = detector_output_names(detectors, rmvpe_thresholds)
    rows, elapsed = [], {name: 0.0 for name in output_names}
    started = time.perf_counter()
    try:
        for model, model_record in separation['models'].items():
            for separated_track in model_record['tracks']:
                track_id = separated_track['track_id']
                source = manifest_by_id.get(track_id)
                if source is None:
                    raise ValueError(f'Separation report contains an unknown MIR-1K track: {track_id}')
                if (source['audio_sha256'] != separated_track['source_audio_sha256'] or
                        source['reference_sha256'] != separated_track['source_reference_sha256']):
                    raise ValueError(f'Separation report source/reference identity mismatch: {track_id}')
                label_path = contained(data_root, source['reference_path'])
                if digest(label_path) != source['reference_sha256']:
                    raise ValueError(f'MIR-1K pitch reference hash mismatch: {track_id}')
                labels = parse_pitch_reference(label_path.read_text(encoding='utf-8'))
                for stem in ('vocals', 'instrumental'):
                    stem_record = separated_track['stems'][stem]
                    stem_path = contained(separation_report_path.parent, stem_record['path'])
                    if digest(stem_path) != stem_record['sha256']:
                        raise ValueError(f'Separated stem hash mismatch: {model} / {track_id} / {stem}')
                    # Own the decoded buffer because Torch-backed detectors may retain it.
                    signal = audio_array(stem_path, rate=16000).copy()
                    reference_midi, negative_control = reference_for_stem(labels, stem)
                    if not len(signal):
                        raise ValueError(f'Pitch input stem is empty: {stem_path}')
                    for detector in detectors:
                        tick = time.perf_counter()
                        if detector == 'pyin':
                            frames = _pyin_frames(signal, PITCH_CONFIG, DEFAULT_POLICY, chunk_seconds=30)
                            candidates = [(detector, None, frames)]
                        elif detector == 'torchcrepe':
                            frames = _torchcrepe_frames(signal, PITCH_CONFIG, DEFAULT_POLICY)
                            candidates = [(detector, None, frames)]
                        else:
                            mel = rmvpe.extract_mel(signal, center=True)
                            hidden = rmvpe.mel2hidden(mel).squeeze(0).detach().cpu().numpy()
                            candidates = []
                            for threshold in rmvpe_thresholds:
                                decode_started = time.perf_counter()
                                f0 = rmvpe.decode(hidden.copy(), thred=threshold)
                                frames = [{'t': i * .01, 'f0': float(value) if value > 0 else None,
                                           'eligible': bool(value > 0)} for i, value in enumerate(f0)]
                                output_name = f'rmvpe@{threshold:.2f}'
                                candidates.append((output_name, threshold, frames))
                                elapsed[output_name] += time.perf_counter() - decode_started
                            elapsed['rmvpe_model_inference'] = elapsed.get('rmvpe_model_inference', 0.0) + time.perf_counter() - tick
                        if detector != 'rmvpe':
                            elapsed[detector] += time.perf_counter() - tick
                        for output_name, threshold, frames in candidates:
                            reference_hz, estimate_hz = align_reference_frames(reference_midi, frames)
                            metrics = summarize_pitch_metrics(reference_hz, estimate_hz, negative_control)
                            metrics.update(summarize_note_class_metrics(reference_hz, estimate_hz, negative_control))
                            rows.append({'track_id': track_id, 'split': separated_track['split'], 'model': model,
                                         'model_sha256': model_record['sha256'], 'stem': stem,
                                         'stem_sha256': stem_record['sha256'],
                                         'source_audio_sha256': source['audio_sha256'],
                                         'reference_sha256': source['reference_sha256'], 'detector': output_name,
                                         'rmvpe_threshold': threshold,
                                         'metrics': metrics})
                print(f'Completed pitch evaluation · {model} · {track_id}', flush=True)
        aggregates = {}
        for model in separation['models']:
            aggregates[model] = {}
            for stem in ('vocals', 'instrumental'):
                aggregates[model][stem] = {}
                for detector in output_names:
                    matching = [row for row in rows if row['model'] == model and
                                row['stem'] == stem and row['detector'] == detector]
                    aggregate = _aggregate(matching)
                    aggregate.update(aggregate_note_class_metrics([row['metrics'] for row in matching]))
                    aggregates[model][stem][detector] = aggregate
        try:
            torchcrepe_version = importlib.metadata.version('torchcrepe') if 'torchcrepe' in detectors else None
        except importlib.metadata.PackageNotFoundError:
            torchcrepe_version = None
        report = {'schema': 'krk.mir1k-separated-pitch-benchmark/v1',
                  'status': 'exploratory-independent-channel-pitch-labels-not-reviewed-by-KRK',
                  'dataset': {'name': 'MIR-1K', 'doi': DATASET_DOI, 'license': DATASET_LICENSE,
                              'archive_md5': manifest['archive_md5'],
                              'subset_manifest_sha256': digest(manifest_path),
                              'source': 'https://figshare.com/articles/dataset/MIR-1K_rar/5802891',
                              'reference': 'fractional MIDI pitch contour; accompaniment stem has no vocal target'},
                  'provenance': {'separation_report': str(separation_report_path),
                                 'separation_report_sha256': digest(separation_report_path),
                                 'selected_split': separation.get('dataset', {}).get('selected_split'),
                                 'pitch_config': {**PITCH_CONFIG, 'threads': threads,
                                                  'pitch_policy': DEFAULT_POLICY,
                                                  'rmvpe_thresholds': list(rmvpe_thresholds) if rmvpe else [],
                                                  'torchcrepe_version': torchcrepe_version},
                                 'model_hashes': {model: record['sha256']
                                                  for model, record in separation['models'].items()}},
                  'status_notes': {'production_detector_changed': False, 'winner_selected': False,
                                   'KRK_accuracy_claim': False,
                                   'limitations': ['five archive-ordered evaluation speakers only',
                                                   'MIR-1K is not Japanese commercial karaoke or MIRROR',
                                                   'pitch labels and channel separation are dataset references, not re-reviewed by KRK',
                                                   'instrumental outputs are evaluated as a negative control',
                                                   'nearest-semitone labels are derived from observed F0, not an independent score or note chart']},
                  'note_classification': {'method': 'frame-level nearest equal-tempered MIDI semitone',
                                          'reference': 'MIR-1K fractional-MIDI observed pitch contour, rounded with floor(midi + 0.5)',
                                          'scope': 'quantized observed-pitch classification; not karaoke chart note-event accuracy',
                                          'production_changed': False},
                  'runtime': {'device': 'CPU', 'threads': threads, 'sample_rate_hz': 16000,
                              'detector_hop_seconds': .01, 'reference_hop_seconds': .02,
                              'pitch_tolerance_cents': 50.0, 'detector_seconds': elapsed,
                              'wall_seconds': time.perf_counter() - started,
                              'max_rss_kib': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss},
                  'aggregates_by_model_and_stem': aggregates, 'per_track': rows}
        write_json(output_path, report)
        return output_path
    finally:
        del rmvpe


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--separation-report', type=Path, required=True)
    parser.add_argument('--data-root', type=Path, default=ROOT / '.local/datasets/MIR-1K/evaluation-subset')
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--detectors', default='pyin,torchcrepe,rmvpe')
    parser.add_argument('--rmvpe-thresholds', default='0.03',
                        help='Comma-separated max-salience thresholds; none are production-calibrated.')
    parser.add_argument('--rmvpe-source', type=Path, default=ROOT / '.local/models/pitch/rmvpe_rvc.py')
    parser.add_argument('--rmvpe-weights', type=Path, default=ROOT / '.local/models/pitch/rmvpe.pt')
    parser.add_argument('--threads', type=int, default=2)
    args = parser.parse_args()
    if args.threads < 1:
        parser.error('--threads must be positive')
    try:
        rmvpe_thresholds = [float(value.strip()) for value in args.rmvpe_thresholds.split(',') if value.strip()]
    except ValueError:
        parser.error('--rmvpe-thresholds must be comma-separated numbers')
    path = run_evaluation(args.separation_report, args.data_root, args.out,
                          [value.strip() for value in args.detectors.split(',') if value.strip()],
                          args.threads, args.rmvpe_source, args.rmvpe_weights, rmvpe_thresholds)
    print(path)


if __name__ == '__main__':
    main()
