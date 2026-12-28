"""One invocation, one heavy stage. Imports model dependencies only on demand."""
import importlib.metadata
import hashlib
import math
import os
from pathlib import Path

from . import SCHEMA
from .evaluation import error_rate, tokens
from .media import normalize, probe
from .storage import read_json, write_json


def audio_array(path, rate=16000):
    import numpy as np
    import subprocess
    pcm = subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-i', str(path), '-f', 'f32le',
                          '-ac', '1', '-ar', str(rate), '-'], capture_output=True, check=True).stdout
    return np.frombuffer(pcm, dtype='<f4')


def separation_options(config):
    settings = config.get('separation', {})
    overlap, denoise = settings.get('overlap', .25), settings.get('denoise', False)
    if not isinstance(overlap, (int, float)) or not math.isfinite(overlap) or not 0 <= overlap <= .75:
        raise ValueError('Separation overlap must be finite and between 0 and .75')
    if not isinstance(denoise, bool):
        raise ValueError('Separation denoise must be a boolean')
    return {'hop_length': 1024, 'segment_size': 256, 'overlap': overlap,
            'batch_size': 1, 'enable_denoise': denoise}


def separate(job):
    method = job['config'].get('separation', {}).get('method', 'karaoke')
    if method not in ('karaoke', 'phrase-demucs'):
        raise ValueError('Unknown separation method')
    from audio_separator.separator import Separator
    import onnxruntime
    if 'CPUExecutionProvider' not in onnxruntime.get_available_providers():
        raise RuntimeError('ONNX CPU provider unavailable')
    model_root = Path(job['model_root'])
    filename = job['config']['models']['separation']
    if not (model_root / filename).is_file():
        raise FileNotFoundError(f'Missing local separation model: {model_root / filename}')
    separator = Separator(model_file_dir=str(model_root), output_dir=str(Path.cwd()),
                          output_format='WAV', sample_rate=44100,
                          mdx_params=separation_options(job['config']))
    separator.load_model(model_filename=filename)
    outputs = separator.separate(job['audio'])
    result = {}
    for output in outputs:
        path = Path(output)
        if not path.is_absolute():
            path = Path.cwd() / path
        lower = path.name.lower()
        kind = 'instrumental' if 'instrumental' in lower else 'vocals' if 'vocals' in lower else None
        if kind:
            target = Path(kind + '.wav')
            if path.resolve() != target.resolve():
                path.rename(target)
            result[kind] = str(target)
    if set(result) != {'vocals', 'instrumental'}:
        raise ValueError('Separator did not provide recognizable vocal and instrumental stems')
    if method == 'phrase-demucs':
        del separator
        result['vocal_phrases'] = refine_separation(job, result)
    return result


def refine_separation(job, stems):
    import soundfile as sf
    from .demucs_vocals import MODEL_FILE, MODEL_SHA256, estimate_vocals
    from .vocal_phrases import refine_vocal_phrases

    mix, rate = sf.read(job['audio'], dtype='float32', always_2d=True)
    tracks = [sf.read(stems[role], dtype='float32', always_2d=True) for role in ('instrumental','vocals')]
    if rate != 44100 or mix.shape[1] != 2 or any(sr != rate or x.shape != mix.shape for x, sr in tracks):
        raise ValueError('Phrase refinement requires aligned 44.1 kHz stereo input and stems')
    accompaniment, lead = (track[0] for track in tracks)
    weights = Path(job['model_root']) / MODEL_FILE
    voice = estimate_vocals(mix, weights, job['config']['threads'])
    if job['config'].get('singing'):
        sf.write('all_vocals.wav', voice, rate, subtype='PCM_24')
    accompaniment, lead, decisions = refine_vocal_phrases(mix, accompaniment, lead, voice, rate)
    if any(phrase['decision'] == 'replace-lead' for phrase in decisions):
        sf.write(stems['instrumental'], accompaniment, rate, subtype='PCM_24')
        sf.write(stems['vocals'], lead, rate, subtype='PCM_24')
    return {'method':'phrase-demucs', 'model_sha256':MODEL_SHA256,
            'sample_rate':rate, 'phrases':decisions}


def _decode(model, audio, language, threshold, **options):
    segments, info = model.transcribe(audio, language=language, beam_size=5,
                                     word_timestamps=True, vad_filter=False, condition_on_previous_text=False,
                                     no_speech_threshold=threshold, **options)
    output = []
    for segment in segments:
        words = []
        for word in getattr(segment, 'words', None) or ():
            if not hasattr(word, 'start') or not hasattr(word, 'end'):
                continue
            words.append({'start': word.start, 'end': word.end, 'text': word.word,
                          'probability': getattr(word, 'probability', None)})
        output.append({'start': segment.start, 'end': segment.end, 'text': segment.text,
                       'avg_logprob': segment.avg_logprob, 'no_speech_prob': segment.no_speech_prob,
                       **({'words': words} if words else {})})
    return output, info


def transcribe(job):
    from faster_whisper import WhisperModel
    from .lyrics_recovery import add_observations, decode_windows, missing_windows, weak_observation

    settings = job['config'].get('transcription', {})
    threshold = settings.get('no_speech_threshold', .6)
    if threshold is not None and (isinstance(threshold, bool) or not isinstance(threshold, (int, float))
                                  or not math.isfinite(threshold) or not 0 <= threshold <= 1):
        raise ValueError('Transcription no_speech_threshold must be null or finite in [0, 1]')
    model_root = Path(job['model_root'])
    model_name = job['config']['models']['transcription']
    audio_source = job.get('audio_source', job['config'].get('audio_source'))

    def load(name):
        path = model_root / name
        if not path.is_dir():
            raise FileNotFoundError(f'Missing local transcription model: {path}')
        return WhisperModel(str(path), device='cpu', compute_type='int8',
                            cpu_threads=job['config']['threads'], num_workers=1, local_files_only=True)

    model = load(model_name)
    if settings.get('segmentation', 'native') == 'vocal-rms':
        return _transcribe_vocal_windows(model, model_name, job, audio_source, threshold)
    if settings.get('segmentation', 'native') != 'native':
        raise ValueError('Unknown transcription segmentation')
    output, info = _decode(model, job['audio'], job['language'], threshold)
    rescue = []
    if job.get('recover_lyrics') and audio_source == 'vocals' and info.language in ('en', 'pt', 'ja'):
        from functools import partial
        from faster_whisper.vad import get_speech_timestamps

        audio = audio_array(job['audio'])
        voice = get_speech_timestamps(audio, min_speech_duration_ms=240, max_speech_duration_s=12)
        windows = missing_windows(voice, output)
        previous_count = len(output)
        if windows and threshold is not None:
            recovered = decode_windows(partial(_decode, model), audio, windows, info.language, None)
            output = add_observations(output, recovered, windows, 'silence-recovery')
            rescue.append({'pass': 'silence-recovery', 'model': model_name, 'windows': len(windows),
                           'accepted_segments': len(output) - previous_count})
        del model

        turbo_name = 'faster-whisper-large-v3-turbo'
        windows = missing_windows(voice, [segment for segment in output if not weak_observation(segment)])
        if windows and turbo_name != model_name:
            if (model_root / turbo_name / 'model.bin').is_file():
                attempt = {'pass': 'turbo-recovery', 'model': turbo_name, 'windows': len(windows)}
                try:
                    turbo = load(turbo_name)
                    recovered = decode_windows(partial(_decode, turbo), audio, windows, info.language, None)
                    output = add_observations(output, recovered, windows, 'turbo-recovery', replace_weak=True)
                    attempt['accepted_segments'] = sum(segment.get('observation_pass') == 'turbo-recovery'
                                                       for segment in output)
                except (OSError, RuntimeError, ValueError) as error:
                    attempt.update(status='failed', reason=type(error).__name__)
                rescue.append(attempt)
            else:
                rescue.append({'pass': 'turbo-recovery', 'model': turbo_name, 'status': 'model-unavailable'})

    return {'segments': output, 'text': ' '.join(s['text'].strip() for s in output) if rescue
            else ''.join(s['text'] for s in output),
            'model': model_name, 'audio_source': audio_source,
            **({'recovery': rescue} if rescue else {}),
            'decoding': {'no_speech_threshold': threshold, 'vad_filter': False,
                         'condition_on_previous_text': False},
            'detected_language': info.language, 'language_probability': info.language_probability,
            'metrics': {'transcript_mean_logprob': sum(s['avg_logprob'] for s in output) / len(output) if output else None,
                        'transcript_mean_no_speech': sum(s['no_speech_prob'] for s in output) / len(output) if output else None}}


def _transcribe_vocal_windows(model, model_name, job, audio_source, threshold):
    from collections import Counter
    from functools import partial
    from faster_whisper.audio import decode_audio
    from .lyric_windows import SUPPORTED_LANGUAGES, decode_lyric_windows, rms_windows

    mode = job['config']['transcription'].get('language_mode', 'track')
    if mode not in ('track', 'window-auto'):
        raise ValueError('Unknown transcription language mode')
    vocal_path = job.get('vocal_audio') if audio_source == 'original' else job['audio']
    if not vocal_path:
        raise ValueError('Vocal RMS requires a vocal stem from this recording')
    audio = decode_audio(job['audio'])
    vocal = decode_audio(vocal_path) if audio_source == 'original' else audio
    if abs(len(audio) - len(vocal)) > 800:
        raise ValueError('Vocal and transcription audio have incompatible durations')
    windows = rms_windows(vocal)
    language = job['language'] if mode == 'track' else None
    decode = partial(_decode, model, temperature=0.)
    segments, observations = decode_lyric_windows(decode, audio, windows, language, threshold)
    durations = Counter()
    for observation in observations:
        detected = observation['language']
        if detected in SUPPORTED_LANGUAGES:
            durations[detected] += observation['end'] - observation['start']
    # Preserve an explicitly selected catalogue language even if a window is bilingual.
    primary = job['language'] or (durations.most_common(1)[0][0] if durations else None)
    probability = max((item['probability'] for item in observations if item['language'] == primary), default=None)
    return {'segments': segments, 'text': ' '.join(segment['text'].strip() for segment in segments),
            'model': model_name, 'audio_source': audio_source, 'detected_language': primary,
            'language_probability': probability, 'windows': observations,
            'decoding': {'segmentation': 'vocal-rms-v1', 'language_mode': mode,
                         'no_speech_threshold': threshold, 'temperature': 0.},
            'metrics': {'transcript_mean_logprob': sum(s['avg_logprob'] for s in segments) / len(segments) if segments else None,
                        'transcript_mean_no_speech': sum(s['no_speech_prob'] for s in segments) / len(segments) if segments else None}}


def alignment_segments(asr, known_text, language, max_seconds, total_duration=None):
    """Only automatic ASR windows and optional plain lyrics; never reviewed times."""
    segments = asr['segments']
    if known_text is not None:
        units = list(known_text) if language == 'ja' else known_text.split()
        if not segments:
            span = total_duration or max_seconds
            count = max(1, math.ceil(span / max_seconds))
            return [{'start': span * i / count, 'end': span * (i + 1) / count,
                     'text': ('' if language == 'ja' else ' ').join(units[round(i / count * len(units)):round((i + 1) / count * len(units))])}
                    for i in range(count)]
        # Preserve ASR anchors but add synthetic windows for leading/trailing
        # regions it labelled as non-speech. This prevents omitted singing from
        # disappearing merely because no ASR segment was emitted.
        span = total_duration or max(segments[-1]['end'], segments[0]['start'])
        anchored = list(segments)
        if anchored[0]['start'] > 0:
            anchored.insert(0, {'start': 0, 'end': anchored[0]['start'], 'text': ''})
        if anchored[-1]['end'] < span:
            anchored.append({'start': anchored[-1]['end'], 'end': span, 'text': ''})
        gap_units = max(1, len(units) / max(span, 1))
        weights = [max(1, round((s['end'] - s['start']) * gap_units)) if not s['text']
                   else max(1, len(tokens(s['text'], language))) for s in anchored]
        total = sum(weights)
        assigned, cursor = [], 0
        for segment, weight in zip(anchored, weights):
            end = round((sum(weights[:len(assigned)]) + weight) / total * len(units))
            text = ('' if language == 'ja' else ' ').join(units[cursor:end])
            assigned.append(dict(segment, text=text))
            cursor = end
        segments = assigned
    windows = []
    for segment in segments:
        count = max(1, math.ceil((segment['end'] - segment['start']) / max_seconds))
        units = list(segment['text']) if language == 'ja' else segment['text'].split()
        for i in range(count):
            text = ('' if language == 'ja' else ' ').join(units[round(i / count * len(units)):round((i + 1) / count * len(units))])
            if text.strip():
                windows.append({'start': segment['start'] + (segment['end'] - segment['start']) * i / count,
                                'end': segment['start'] + (segment['end'] - segment['start']) * (i + 1) / count,
                                'text': text})
    return windows


def restore_word_time(word, offset):
    # WhisperX emits millisecond times. Sum at microsecond precision so equal
    # window boundaries cannot reverse by floating-point noise (e.g. 93.8).
    return {'text': word['word'], 'start': round(word['start'] + offset, 6),
            'end': round(word['end'] + offset, 6), 'score': word.get('score')}


def _valid_asr_segments(asr, duration):
    """Keep only observed ASR intervals; never create gap or lyric intervals."""
    segments = []
    for index, segment in enumerate(asr.get('segments', [])):
        start, end = segment.get('start'), segment.get('end')
        if not isinstance(start, (int, float)) or isinstance(start, bool):
            continue
        if not isinstance(end, (int, float)) or isinstance(end, bool):
            continue
        if not math.isfinite(start) or not math.isfinite(end) or not 0 <= start < end <= duration:
            continue
        text = segment.get('text', '')
        if not isinstance(text, str) or not text.strip():
            continue
        segments.append({**segment, 'start': float(start), 'end': float(end),
                         'text': text, 'id': segment.get('id', f'segment-{index}')})
    return segments


def align_observed(asr, known_text, language, duration, passes=None, *, recover_acoustic=None):
    """Build a v2 timeline from observed ASR text only.

    The v1 laboratory path still uses ``alignment_segments``. Product workers
    call this function so missing ASR observations remain unmatched rather than
    receiving proportional timestamps.
    """
    try:
        from timeline import anchor_lines, source_lines, timeline_metrics
    except ModuleNotFoundError:
        from workers.timeline import anchor_lines, source_lines, timeline_metrics

    if not isinstance(duration, (int, float)) or isinstance(duration, bool) or not math.isfinite(duration):
        duration = max((segment.get('end', 0) for segment in asr.get('segments', [])), default=0)
    raw_passes = passes if passes is not None else asr.get('passes')
    if not raw_passes:
        raw_passes = [asr]
    observed_passes = []
    for pass_index, current in enumerate(raw_passes):
        payload = current if isinstance(current, dict) else {'segments': current}
        segments = _valid_asr_segments(payload, duration)
        if segments:
            observed_passes.append({
                'id': payload.get('id') or payload.get('model') or f'pass-{pass_index}',
                'model': payload.get('model'),
                'audio_source': payload.get('audio_source'),
                'segments': segments,
            })

    if known_text is None:
        words = [{'text': segment['text'].strip(), 'start': segment['start'], 'end': segment['end'],
                  'score': None, 'timing_scope': 'observed-segment', 'source': 'automatic-transcription'}
                 for current in observed_passes for segment in current['segments']]
        return {
            'words': words,
            'lyrics_lines': [],
            'lyrics_text': None,
            'alignment': {'schema': 'krk.timeline/v2', 'source': 'automatic-transcription',
                          'synthetic_timing': False, 'algorithm_version': 'observed-lines-v2',
                          'passes': [
                              {key: value for key, value in current.items() if key != 'segments'}
                              | {'segment_count': len(current['segments'])}
                              for current in observed_passes]},
            'metrics': {'source_line_count': 0, 'aligned_line_count': 0,
                        'line_coverage': 0, 'independent_anchor_count': 0,
                        'alignment_coverage': 0, 'alignment_mean_score': None,
                        'text_cer_against_asr': None, 'timing_measurement': 'unverified'},
            'text_source': 'automatic-transcription',
            'known_text_placement': None,
        }

    lines = source_lines(known_text, language)
    anchor_passes = [current for current in observed_passes]
    anchored = anchor_lines(lines, anchor_passes, duration)
    if recover_acoustic is not None:
        anchored = recover_acoustic(anchored, duration)
    acoustic_count = sum(line['method'] == 'acoustic-ctc-v1' for line in anchored)
    diagnostics = timeline_metrics(anchored)
    if recover_acoustic is not None:
        diagnostics['acoustic_line_count'] = acoustic_count
    asr_text = asr.get('text', '')
    diagnostics.update({
        # This is a structural line ratio, retained under the old name only
        # for consumers that still read stage1 artifacts. It is not accuracy.
        'alignment_coverage': diagnostics['line_coverage'],
        'text_cer_against_asr': error_rate(known_text, asr_text, language) if asr_text else None,
    })
    words = []
    for line in anchored:
        if line.get('status') != 'aligned':
            continue
        words.append({'text': line['surface'], 'start': line['start'], 'end': line['end'],
                      'score': line.get('confidence'), 'line_id': line['id'],
                      'timing_scope': 'line', 'source': ('acoustic-ctc' if line['method'] == 'acoustic-ctc-v1'
                                                        else 'observed-asr')})
    return {
        'words': words,
        'lyrics_lines': anchored,
        'lyrics_text': known_text,
        'alignment': {'schema': 'krk.timeline/v2', 'source': 'observed-asr-and-ctc' if acoustic_count else 'observed-asr',
                      'synthetic_timing': False,
                      'reference_text_sha256': hashlib.sha256(known_text.encode('utf-8')).hexdigest(),
                      'algorithm_version': 'observed-lines-ctc-v1' if recover_acoustic else 'observed-lines-v2',
                      'lyric_align_version': '0.3.0',
                      'passes': [{key: value for key, value in current.items() if key != 'segments'}
                                 | {'segment_count': len(current['segments'])}
                                 for current in observed_passes]},
        'metrics': diagnostics,
        'text_source': 'local-text-file',
        'known_text_placement': 'observed-asr-lines-v2',
    }


def align(job):
    asr = read_json(job['transcription'])
    known = job.get('known_text')
    if job.get('timeline_version') == 'krk.prediction/v2':
        recover_acoustic = None
        acoustic_failures = {}
        if known is not None and job.get('acoustic_lyrics'):
            from .acoustic_lyrics import evidence_for_job, recover_lines

            audio = None

            def evidence(language, requests):
                nonlocal audio
                if audio is None:
                    audio = audio_array(job['audio'])
                try:
                    return evidence_for_job(job, language, requests, audio)
                except (ImportError, OSError, RuntimeError, ValueError, LookupError) as error:
                    acoustic_failures[language] = type(error).__name__
                    return [None] * len(requests)

            def recover_acoustic(lines, duration):
                return recover_lines(lines, duration, evidence)

        result = align_observed(asr, known, job['language'], job.get('duration', float('inf')),
                                recover_acoustic=recover_acoustic)
        if acoustic_failures:
            result['alignment']['acoustic_failures'] = acoustic_failures
        return result
    import whisperx
    import torch
    import nltk
    # WhisperX may try to download tokenizers on demand. Fail before that path offline.
    nltk.data.path.insert(0, str(Path(job['model_root']) / 'nltk_data'))
    nltk.data.find('tokenizers/punkt_tab/english/')
    torch.set_num_threads(job['config']['threads'])
    model_path = Path(job['model_root']) / job['config']['models']['alignment'][job['language']]
    if not model_path.is_dir():
        raise FileNotFoundError(f'Missing local alignment model: {model_path}')
    model, metadata = whisperx.load_align_model(language_code=job['language'], device='cpu', model_name=str(model_path))
    asr = asr
    known = known
    windows = alignment_segments(asr, known, job['language'], job['config']['chunk_seconds'], job.get('duration'))
    audio = audio_array(job['audio'])
    words, unaligned = [], 0
    for window in windows:
        start, end = window['start'], min(window['end'], len(audio) / 16000)
        clip = audio[int(start * 16000):int(end * 16000)]
        result = whisperx.align([{'start': 0, 'end': len(clip) / 16000, 'text': window['text']}],
                                model, metadata, clip, 'cpu', return_char_alignments=False)
        for word in result['word_segments']:
            if 'start' not in word or 'end' not in word or word['end'] <= word['start']:
                unaligned += 1
                continue
            restored = restore_word_time(word, start)
            if restored['start'] >= job.get('duration', float('inf')):
                unaligned += 1
                continue
            restored['end'] = min(restored['end'], job.get('duration', restored['end']))
            if restored['end'] <= restored['start']:
                unaligned += 1
                continue
            words.append(restored)
    scores = [w['score'] for w in words if w['score'] is not None]
    expected = len(tokens(known if known is not None else asr['text'], job['language']))
    coverage = min(1, sum(len(tokens(w['text'], job['language'])) for w in words) / expected) if expected else 0
    return {'words': words, 'lyrics_text': known, 'unaligned_words': unaligned,
            'metrics': {'alignment_coverage': coverage,
                        'alignment_mean_score': sum(scores) / len(scores) if scores else None,
                        'text_cer_against_asr': error_rate(known, asr['text'], 'ja') if known is not None else None},
            'text_source': 'local-text-file' if known is not None else 'automatic-transcription',
            'known_text_placement': 'ASR-proportional-windows' if known is not None else None}


def _rms_at(audio, start, width=2048):
    """Calculate a small, dependency-free RMS gate for one pitch frame."""
    values = [float(value) for value in audio[max(0, start):max(0, start) + width]]
    return math.sqrt(sum(value * value for value in values) / len(values)) if values else None


def _pyin_frames(audio, config, pitch_policy, chunk_seconds):
    import librosa
    import numpy as np
    from .pitch import normalize_frame

    rate, hop = config['sample_rate'], config['hop_length']
    chunk = int(chunk_seconds * rate)
    overlap = 2048
    frames = []
    for offset in range(0, len(audio), chunk):
        left, right = max(0, offset - overlap), min(len(audio), offset + chunk + overlap)
        f0, voiced, probabilities = librosa.pyin(
            audio[left:right], fmin=config['fmin'], fmax=config['fmax'],
            sr=rate, hop_length=hop, frame_length=2048, fill_na=np.nan)
        for i, value in enumerate(f0):
            t = (left + i * hop) / rate
            if offset / rate <= t < min(offset + chunk, len(audio)) / rate:
                native = float(value) if np.isfinite(value) else None
                confidence = float(probabilities[i]) if np.isfinite(probabilities[i]) else None
                frame = normalize_frame({'t': t, 'f0': native,
                    'native_confidence': confidence, 'voiced': bool(voiced[i])},
                    'pyin', pitch_policy)
                frame['rms'] = _rms_at(audio, left + i * hop)
                # Retain the diagnostic alias for old readers.
                frame['confidence'] = frame['native_confidence'] or 0
                frames.append(frame)
    return frames


def _torchcrepe_frames(audio, config, pitch_policy):
    import torch
    import torchcrepe
    from .pitch import normalize_frame

    rate, hop = config['sample_rate'], config['hop_length']
    # ``audio_array`` is backed by ``bytes`` and therefore read-only.  Some
    # torchcrepe thresholds operate in place, so give PyTorch an owned buffer.
    tensor = torch.tensor(audio, dtype=torch.float32).unsqueeze(0)
    torch.set_num_threads(config.get('torch_threads', 2))
    fmax = min(config['fmax'], torchcrepe.MAX_FMAX)
    pitch, periodicity = torchcrepe.predict(
        tensor, rate, hop_length=hop, fmin=config['fmin'], fmax=fmax,
        model=config.get('crepe_model', 'full'), decoder=torchcrepe.decode.viterbi,
        return_periodicity=True, batch_size=config.get('crepe_batch_size', 512),
        device='cpu', pad=True)
    # Silence and hysteresis are detector post-processing, not proof of a
    # lead vocal.  Their output remains subject to melody.py's policy.
    # torchcrepe's loudness scale is calibrated below -60 dB for ordinary
    # normalized PCM in this CPU runtime; the independent RMS gate still
    # rejects genuinely quiet frames.  Keep this detector threshold explicit
    # and versioned in the job configuration.
    periodicity = torchcrepe.threshold.Silence(
        config.get('crepe_silence_db', -80))(periodicity, tensor, rate, hop, True)
    if float(periodicity.max()) <= 0:
        # Avoid torchcrepe's nanmean warning and make the all-silence result
        # explicit before serializing pitch frames.
        pitch = torch.full_like(periodicity, float('nan'))
    else:
        pitch = torchcrepe.threshold.Hysteresis(
            lower_bound=config.get('crepe_hysteresis_lower', .19),
            upper_bound=config.get('crepe_hysteresis_upper', .31))(pitch, periodicity)
    pitch_values = pitch[0].detach().cpu().tolist()
    confidence_values = periodicity[0].detach().cpu().tolist()
    frames = []
    threshold = config.get('crepe_voiced_threshold', .31)
    for i, (value, confidence) in enumerate(zip(pitch_values, confidence_values)):
        t = i * hop / rate
        if t >= len(audio) / rate:
            break
        f0 = float(value) if math.isfinite(float(value)) else None
        confidence = float(confidence) if math.isfinite(float(confidence)) else None
        frame = normalize_frame({'t': t, 'f0': f0,
            'native_confidence': confidence,
            'voiced': f0 is not None and confidence is not None and confidence >= threshold},
            'torchcrepe', pitch_policy)
        frame['rms'] = _rms_at(audio, i * hop)
        frame['confidence'] = frame['native_confidence'] or 0
        frames.append(frame)
    return frames


def _annotate_primary_frames(primary, candidates):
    by_time = {round(frame['t'], 6): frame for frame in candidates}
    output = []
    for frame in primary:
        enriched = dict(frame)
        candidate = by_time.get(round(frame['t'], 6))
        if candidate is not None:
            for field in ('source', 'lead_status', 'detector_disagreement_cents',
                          'melody_eligible', 'eligibility_reason'):
                if field in candidate:
                    enriched[field] = candidate[field]
        output.append(enriched)
    return output


def melody(job):
    from .melody import (CONTRACT, DEFAULT_MELODY_POLICY, classify_frames,
                         fuse_detector_frames, melody_metrics, segment_events)
    from .pitch import DEFAULT_POLICY

    config = job['config']['pitch']
    rate = config['sample_rate']
    audio = audio_array(job['audio'], rate)
    pitch_policy = config.get('eligibility', DEFAULT_POLICY)
    event_policy = config.get('melody_policy', DEFAULT_MELODY_POLICY)
    requested = config.get('detector', 'ensemble')
    if requested not in {'pyin', 'torchcrepe', 'ensemble'}:
        raise ValueError('pitch.detector must be pyin, torchcrepe, or ensemble')
    pyin = []
    crepe = []
    if requested in {'pyin', 'ensemble'}:
        pyin = _pyin_frames(audio, config, pitch_policy, job['config']['chunk_seconds'])
    if requested in {'torchcrepe', 'ensemble'}:
        try:
            crepe = _torchcrepe_frames(audio, config, pitch_policy)
        except ModuleNotFoundError:
            if requested == 'torchcrepe':
                raise
            # The core smoke environment intentionally contains only pYIN.
            # The production melody environment has both detectors; record the
            # fallback rather than pretending that a comparison happened.
            crepe = []
    if requested == 'ensemble' and crepe:
        candidates = fuse_detector_frames(pyin, crepe, event_policy)
        primary = _annotate_primary_frames(pyin, candidates)
        detectors = ['pyin', 'torchcrepe']
    elif requested == 'torchcrepe':
        candidates = classify_frames(crepe, event_policy)
        primary, detectors = candidates, ['torchcrepe']
    else:
        candidates = classify_frames(pyin, event_policy)
        primary, detectors = candidates, ['pyin']
    events = segment_events(candidates, event_policy)
    metrics = melody_metrics(candidates, events)
    metrics['melody_detector_count'] = len(detectors)
    metrics['melody_torchcrepe_available'] = 1 if crepe else 0
    return {'melody': primary, 'melody_events': events,
            'melody_contract': CONTRACT, 'melody_detectors': detectors,
            'melody_policy_version': event_policy['version'],
            'duration': len(audio) / rate, 'metrics': metrics}


def reading(job):
    if job['language'] != 'ja':
        return {'reading': [], 'metrics': {'reading_unknown_ratio': 0}, 'applicable': False}
    from sudachipy import dictionary, tokenizer
    parser = dictionary.Dictionary(dict='core').create()
    readings = []
    words = read_json(job['alignment'])['words']
    groups = []
    for word in words:
        if not groups or word['start'] - groups[-1][-1]['end'] > 1:
            groups.append([])
        groups[-1].append(word)
    for group in groups:
        text = ''.join(word['text'] for word in group)
        boundaries = [word for word in group for _ in word['text']]
        for token in parser.tokenize(text, tokenizer.Tokenizer.SplitMode.C):
            covered = boundaries[token.begin():token.end()]
            if not covered or not token.surface().strip():
                continue
            readings.append({'text': token.surface(), 'reading': token.reading_form(),
                             'start': covered[0]['start'], 'end': covered[-1]['end'],
                             'unknown': token.is_oov(), 'source': 'dictionary', 'reviewed': False,
                             'timing_scope': 'aligned-units', 'ambiguous': token.is_oov()})
    return {'reading': readings, 'metrics': {'reading_unknown_ratio':
            sum(r['unknown'] for r in readings) / len(readings) if readings else 1}, 'applicable': True}


def execute(job):
    config = job['config']
    os.environ['CUDA_VISIBLE_DEVICES'] = '-1'
    os.environ['OMP_NUM_THREADS'] = str(config['threads'])
    os.environ['HF_HUB_OFFLINE'] = '1'
    os.environ['TRANSFORMERS_OFFLINE'] = '1'
    os.environ['HF_HUB_DISABLE_TELEMETRY'] = '1'
    if config['offline']:
        # Python-level network guard also catches auxiliary on-demand downloads.
        import socket
        def offline(*args, **kwargs):
            raise RuntimeError('Network access disabled in offline worker')
        socket.create_connection = offline
        socket.socket.connect = offline
    stage = job['stage']
    if stage == 'normalize':
        result = {'media': normalize(Path(job['audio']), Path('normalized.wav'), 44100, 2)}
    else:
        result = {'separate': separate, 'transcribe': transcribe, 'align': align,
                  'melody': melody, 'reading': reading}[stage](job)
    versions = {d.metadata['Name']: d.version for d in importlib.metadata.distributions()}
    result.update(schema=SCHEMA, kind='artifact', stage=stage, time_base='recording-start-seconds', packages=versions)
    write_json(Path('result.json'), result)
