import datetime
import json
import os
import platform
import subprocess
import sys
import uuid
from pathlib import Path

from . import SCHEMA, VERSION
from .evaluation import finite, gate, validate_prediction
from .media import decode, probe
from .runner import run_stage
from .storage import contained, digest, fingerprint, read_json, write_json

LAB = Path(__file__).resolve().parents[1]
STAGES = ['normalize', 'separate', 'transcribe', 'align', 'melody', 'reading']


def validate_config(config):
    if config.get('schema') != SCHEMA:
        raise ValueError('Unsupported configuration schema')
    if not finite(config.get('chunk_seconds')) or not 1 <= config['chunk_seconds'] <= 60:
        raise ValueError('chunk_seconds must be between 1 and 60')
    if not isinstance(config.get('threads'), int) or not 1 <= config['threads'] <= 32:
        raise ValueError('Invalid CPU thread count')
    if config.get('audio_source') not in {'original', 'vocals'}:
        raise ValueError('audio_source must be original or vocals')
    pitch = config['pitch']
    if not 20 <= pitch['fmin'] < pitch['fmax'] < pitch['sample_rate'] / 2 or pitch['hop_length'] <= 0:
        raise ValueError('Invalid pYIN configuration')
    if config.get('timeout_seconds', 0) <= 0:
        raise ValueError('Invalid timeout')


def model_inventory(root):
    root = Path(root)
    return [{'path': p.relative_to(root).as_posix(), 'sha256': digest(p), 'bytes': p.stat().st_size}
            for p in sorted(root.rglob('*')) if p.is_file() and '.cache' not in p.parts
            and not p.name.endswith('.download.partial')]


def runtime_identity(python):
    code = 'import sys,json,importlib.metadata as m; print(json.dumps({"python":sys.version,"packages":{d.metadata["Name"]:d.version for d in m.distributions()}},sort_keys=True))'
    return json.loads(subprocess.check_output([python, '-c', code], text=True, encoding='utf-8', timeout=30))


def config_identity(config):
    # Native runtime locations differ across OSes; model hashes and each OS's
    # frozen runtime record cover them independently of algorithm settings.
    return {k: v for k, v in config.items() if k not in {'python', 'model_root'}}


def runtime_record(config):
    return {'schema': SCHEMA, 'kind': 'runtime-record', 'system': platform.system(),
            'stages': {stage: runtime_identity(config.get('python', {}).get(stage, sys.executable)) for stage in STAGES}}


def load_lyrics(path, *, technical=False):
    data = read_json(path)
    allowed = {'schema', 'kind', 'authorized', 'source', 'version', 'text_file',
               'provider', 'conditions', 'source_sha256'}
    if set(data) - allowed or data.get('schema') != SCHEMA or data.get('kind') != 'lyrics' or not data.get('source'):
        raise ValueError('Known lyrics require a text-only manifest with provenance; annotations are forbidden')
    if not technical and data.get('authorized') is not True:
        raise ValueError('Known lyrics require authorization review outside technical mode')
    text = contained(Path(path).parent, data['text_file']).read_text(encoding='utf-8').strip()
    if not text or len(text) > 100_000:
        raise ValueError('Lyrics must be non-empty and at most 100,000 characters')
    return text, {'manifest': data, 'text_sha256': fingerprint(text)}


def prepare(source: Path, track, config, root: Path, *, stages=None, lyrics=None,
            frozen=None, observed=(), reuse=True, model_root=None, technical=False, language=None):
    validate_config(config)
    if language is not None and (not technical or language not in {'pt', 'en', 'ja'}):
        raise ValueError('A language override is only allowed in technical mode: pt, en or ja')
    resolved_language = (language or track.get('language') or track.get('language_candidate')) if technical else track.get('language')
    source, root = source.resolve(), root.resolve()
    stages = stages or STAGES
    if any(stage not in STAGES for stage in stages) or stages != [s for s in STAGES if s in stages]:
        raise ValueError('Stages must follow pipeline order without duplicates')
    result = {'schema': SCHEMA, 'kind': 'result', 'lab_version': VERSION, 'track_id': track['id'],
              'language': resolved_language, 'split': track.get('split'),
              'purpose': 'technical-validation' if technical else 'final-validation',
              'metadata_warnings': [], 'authorization': track.get('authorization', {}),
              'synthetic_voice': track.get('recording', {}).get('synthetic_voice'),
              'path': 'known-lyrics' if lyrics else 'transcription', 'config': config,
              'created_at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
              'decision': 'blocked', 'reasons': [], 'stages': [], 'metrics': {}}
    result['frozen_sha256'] = fingerprint(frozen) if frozen else None
    root.mkdir(parents=True, exist_ok=True)
    result_path = root / 'results' / (uuid.uuid4().hex + '.json')
    def finish():
        result['technical_status'] = ('completed' if len(result['stages']) == len(STAGES) and
                                      all(s['status'] == 'completed' for s in result['stages']) else
                                      'partial' if result['stages'] and all(s['status'] == 'completed' for s in result['stages']) else
                                      result['decision'] if result['decision'] in {'failed', 'cancelled'} else 'not-run')
        write_json(result_path, result)
        return dict(result, result_file=str(result_path))
    review_reasons = result['metadata_warnings'] if technical else result['reasons']
    if track.get('authorization', {}).get('status') != 'authorized' or not track.get('reviewed'):
        review_reasons.append('Recording and authorization require review')
    if not track.get('authorization', {}).get('source') or not track.get('authorization', {}).get('evidence'):
        review_reasons.append('Authorization provenance is missing')
    if resolved_language not in {'pt', 'en', 'ja'}:
        result['reasons'].append('A sung language or explicit technical candidate is required')
    elif technical and (language or not track.get('language')):
        review_reasons.append('Language is an experimental candidate, not a listening review')
    if technical and (track.get('split') != 'calibration' or frozen is not None):
        result['reasons'].append('Technical mode is limited to calibration recordings without a freeze')
    if digest(source) != track.get('sha256') or track['id'] != 'sha256:' + track['sha256']:
        result['reasons'].append('Audio hash no longer matches corpus record')
    if track.get('split') not in {'calibration', 'evaluation'}:
        result['reasons'].append('Corpus split is not set')
    models = model_inventory(model_root or LAB / config['model_root'])
    code_hash = fingerprint({p.name: digest(p) for p in sorted((LAB / 'krk_lab').glob('*.py'))})
    if track.get('split') == 'evaluation':
        if not frozen or frozen.get('config_sha256') != fingerprint(config_identity(config)) or frozen.get('models_sha256') != fingerprint(models) or frozen.get('code_sha256') != code_hash:
            result['reasons'].append('Evaluation requires matching frozen configuration, models and code')
        elif track not in frozen.get('tracks', []):
            result['reasons'].append('Recording is not part of the frozen corpus')
    if result['reasons']:
        return finish()
    known_text, provenance = load_lyrics(lyrics, technical=technical) if lyrics else (None, None)
    result['lyrics_provenance'] = provenance
    result['models'] = models
    audio = str(source)
    duration = probe(source)['duration']
    artifacts, prediction = {}, {'schema': SCHEMA, 'kind': 'prediction', 'track_id': track['id'],
                                 'version': config['version'], 'duration': duration,
                                 'time_base': 'recording-start-seconds', 'words': [], 'melody': [],
                                 'melody_events': [], 'reading': []}
    for stage in stages:
        if stage in {'transcribe', 'align', 'melody'}:
            audio = artifacts.get('vocals', artifacts.get('normalized', str(source))) if config['audio_source'] == 'vocals' else artifacts.get('normalized', str(source))
        job = {'schema': SCHEMA, 'stage': stage, 'audio': audio, 'language': resolved_language,
               'model_root': str(Path(model_root or LAB / config['model_root']).resolve()), 'config': config}
        if stage == 'align':
            if 'transcription' not in artifacts:
                raise ValueError('Alignment requires automatic transcription')
            job.update(transcription=artifacts['transcription'], known_text=known_text)
        if stage == 'reading':
            if 'alignment' not in artifacts:
                raise ValueError('Reading requires alignment')
            job['alignment'] = artifacts['alignment']
        python = config.get('python', {}).get(stage, sys.executable)
        try:
            runtime = runtime_identity(python)
            if frozen and frozen.get('runtimes', {}).get(platform.system(), {}).get(stage) != runtime:
                raise ValueError('Runtime differs from frozen environment')
            identity = {'input_sha256': digest(Path(audio)), 'source_sha256': track['sha256'],
                        'config': config, 'models': models, 'code_sha256': code_hash,
                        'job': job, 'runtime': runtime, 'lyrics': provenance,
                        'ffmpeg': subprocess.check_output(['ffmpeg', '-version'], text=True).splitlines()[0]}
            job_path = root / 'jobs' / (fingerprint(job) + '.json')
            write_json(job_path, job)
            environment = dict(os.environ, PYTHONPATH=str(LAB), CUDA_VISIBLE_DEVICES='-1',
                               NUMBA_CACHE_DIR=str(root / '.numba-cache'))
            def validator(directory):
                output = read_json(directory / 'result.json')
                if output.get('schema') != SCHEMA or output.get('stage') != stage:
                    raise ValueError('Invalid worker artifact contract')
                if 'melody_events' in output:
                    from .melody import validate_events
                    validate_events(output['melody_events'], duration)
                for name in {'normalize': ['normalized.wav'], 'separate': ['vocals.wav', 'instrumental.wav']}.get(stage, []):
                    if abs(probe(directory / name)['duration'] - duration) > .15:
                        raise ValueError('Artifact timeline differs from original')
                    decode(directory / name)
                validate_prediction(output, duration)
            execution = run_stage(root, stage, [python, str(LAB / 'lab.py'), '_worker', str(job_path)],
                                  identity, cancel=root / 'CANCEL', env=environment,
                                  timeout=config['timeout_seconds'], observed=observed, reuse=reuse, validator=validator)
        except Exception as error:
            result['reasons'].append(str(error))
            result['decision'] = 'failed'
            return finish()
        result['stages'].append(execution)
        if execution['status'] != 'completed':
            result['decision'] = execution['status']
            result['reasons'].append(f"{stage}: {execution.get('reason') or 'worker exited with an error; see stderr.log'}")
            return finish()
        directory = root / execution['directory']
        data = read_json(directory / 'result.json')
        result['metrics'].update(data.get('metrics', {}))
        for field in ('words', 'melody', 'melody_events', 'melody_contract',
                      'melody_detectors', 'melody_policy_version', 'reading', 'lyrics_text'):
            if field in data:
                prediction[field] = data[field]
        if stage == 'normalize':
            audio = artifacts['normalized'] = str(directory / 'normalized.wav')
        if stage == 'separate':
            artifacts.update(vocals=str(directory / 'vocals.wav'), instrumental=str(directory / 'instrumental.wav'))
        if stage == 'transcribe':
            artifacts['transcription'] = str(directory / 'result.json')
        if stage == 'align':
            artifacts['alignment'] = str(directory / 'result.json')
    validate_prediction(prediction, duration)
    if prediction['words'] and prediction['melody']:
        import bisect
        times = [frame['t'] for frame in prediction['melody']]
        unvoiced = 0
        for word in prediction['words']:
            frames = prediction['melody'][bisect.bisect_left(times, word['start']):bisect.bisect_left(times, word['end'])]
            unvoiced += not any(f['f0'] is not None for f in frames)
        result['metrics']['words_without_voiced_reference_ratio'] = unvoiced / len(prediction['words'])
    decision = gate(result['metrics'], config['filters']) if stages == STAGES else {
        'decision': 'inconclusive', 'reasons': ['Only a subset of preparation stages was executed']}
    result.update(decision)
    if technical:
        result['quality_filter_decision'] = result['decision']
        result['decision'] = 'inconclusive'
        result['reasons'].append('Technical experiment only; not a reviewed musical or legal approval')
    prediction['decision'] = result['decision']
    prediction_path = result_path.with_name(result_path.stem + '.prediction.json')
    write_json(prediction_path, prediction)
    result['prediction'] = str(prediction_path)
    result['artifacts'] = artifacts
    return finish()
