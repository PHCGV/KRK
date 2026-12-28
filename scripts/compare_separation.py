"""Reproducible listening A/B with shared resource exclusion; never publishes tracks."""
import argparse
from array import array
import copy
import html
import math
import os
from pathlib import Path
import re
import shutil
import sys
import uuid
import wave

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / 'experiments/stage-1'
sys.path.insert(0, str(LAB))
from krk_lab.media import command, decode, mix_stems, probe
from krk_lab.runner import run_stage
from krk_lab.storage import digest, read_json, write_json

RMS_MATCH_PEAK_HEADROOM_DB = 1.0
RMS_MATCH_MAX_GAP_DB = 0.15


def _pcm16_summary(path):
    """Read a short PCM16 WAV excerpt and return level, peak, and format metadata."""
    with wave.open(str(path), 'rb') as audio:
        params = audio.getparams()
        if params.comptype != 'NONE' or params.sampwidth != 2:
            raise ValueError(f'Expected uncompressed PCM16 WAV: {path}')
        if params.nchannels < 1 or params.framerate < 1 or params.nframes < 1:
            raise ValueError(f'Empty or invalid PCM WAV: {path}')
        frames = audio.readframes(params.nframes)
    samples = array('h')
    samples.frombytes(frames)
    if sys.byteorder != 'little':
        samples.byteswap()
    if not samples:
        raise ValueError(f'Empty PCM WAV: {path}')
    peak = max(abs(sample) for sample in samples)
    square_mean = sum(sample * sample for sample in samples) / len(samples)
    if peak == 0 or square_mean == 0:
        raise ValueError(f'Silent audio cannot be RMS matched: {path}')
    return {
        'rms_dbfs': 20 * math.log10(math.sqrt(square_mean) / 32768),
        'peak_dbfs': 20 * math.log10(peak / 32768),
        'duration_seconds': params.nframes / params.framerate,
        'channels': params.nchannels,
        'sample_rate': params.framerate,
    }


def create_rms_matched_clips(excerpts, output_dir):
    """Create non-boosted, constant-gain PCM previews at a shared RMS target."""
    if not excerpts:
        raise ValueError('At least one excerpt is required for RMS matching')
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    inspected = []
    for excerpt in excerpts:
        source = Path(excerpt['path']).resolve()
        summary = _pcm16_summary(source)
        inspected.append((excerpt, source, summary))

    # Use the quietest feasible RMS target. A fixed 1 dB sample-peak margin avoids
    # clipping without boosting any candidate; high-crest-factor clips may set it.
    target_dbfs = min(
        summary['rms_dbfs'] + min(0.0, -RMS_MATCH_PEAK_HEADROOM_DB - summary['peak_dbfs'])
        for _, _, summary in inspected
    )
    matched = []
    for index, (excerpt, source, before) in enumerate(inspected, start=1):
        gain_db = target_dbfs - before['rms_dbfs']
        if gain_db > 1e-8:
            raise RuntimeError('RMS matching selected a positive gain unexpectedly')
        region = excerpt['region']
        slug = re.sub(r'[^A-Za-z0-9_-]+', '-', excerpt['candidate']).strip('-') or 'candidate'
        destination = output_dir / (
            f'{index}-{region["start"]:02d}-{region["end"]:02d}-{slug}-rms-matched.wav'
        )
        if destination.exists():
            raise FileExistsError(f'RMS-matched preview already exists: {destination}')
        staging = destination.with_name(destination.stem + '.partial.wav')
        if staging.exists():
            raise FileExistsError(f'Partial RMS-matched preview already exists: {staging}')
        try:
            if abs(gain_db) < 1e-8:
                shutil.copyfile(source, staging)
            else:
                command([
                    'ffmpeg', '-nostdin', '-v', 'error', '-i', str(source),
                    '-af', f'volume={gain_db:.8f}dB', '-c:a', 'pcm_s16le', '-n', str(staging),
                ])
            after = _pcm16_summary(staging)
            if (after['sample_rate'] != before['sample_rate'] or
                    after['channels'] != before['channels'] or
                    abs(after['duration_seconds'] - before['duration_seconds']) > 1 / before['sample_rate']):
                raise RuntimeError(f'RMS matching changed the excerpt format or duration: {destination}')
            if after['peak_dbfs'] > -0.9:
                raise RuntimeError(f'RMS-matched preview exceeded the clipping safety margin: {destination}')
            os.replace(staging, destination)
        except Exception:
            staging.unlink(missing_ok=True)
            raise
        matched.append({
            'candidate': excerpt['candidate'],
            'region': region,
            'raw_path': str(source),
            'raw_sha256': digest(source),
            'path': str(destination),
            'sha256': digest(destination),
            'gain_db': gain_db,
            'target_rms_dbfs': target_dbfs,
            'rms_dbfs_before': before['rms_dbfs'],
            'rms_dbfs_after': after['rms_dbfs'],
            'peak_dbfs_before': before['peak_dbfs'],
            'peak_dbfs_after': after['peak_dbfs'],
            'duration_seconds': after['duration_seconds'],
            'method': 'constant linear gain only; no boost, limiter, compression, or EQ',
        })
    levels = [item['rms_dbfs_after'] for item in matched]
    if max(levels) - min(levels) > RMS_MATCH_MAX_GAP_DB:
        raise RuntimeError(f'RMS matching did not reach the {RMS_MATCH_MAX_GAP_DB} dB tolerance')
    return matched


def candidate_settings(config, model=None):
    if model:
        candidate = copy.deepcopy(config)
        candidate['models']['separation'] = model
        return [('D-new-model', candidate)]
    candidates = []
    for name, denoise in [('B-overlap', False), ('C-overlap-denoise', True)]:
        candidate = copy.deepcopy(config)
        candidate['separation'] = {'overlap': .5, 'denoise': denoise}
        candidates.append((name, candidate))
    return candidates


def bve_candidate_components(first_stage, bve_stage):
    """Keep the BVE target and residual separate without assigning musical roles."""
    if not isinstance(first_stage, dict) or not isinstance(bve_stage, dict):
        raise ValueError('Two-stage BVE outputs must be stem mappings')
    if not {'vocals', 'instrumental'} <= first_stage.keys() or not {'vocals', 'instrumental'} <= bve_stage.keys():
        raise ValueError('Two-stage BVE outputs must contain vocal and instrumental stems')
    return {
        'instrumental': first_stage['instrumental'],
        'vocal_target': bve_stage['vocals'],
        'residual_candidate': bve_stage['instrumental'],
    }


def create_uvr_bve_reduced_mix(accompaniment, vocals, destination, reduction_rate=0.9):
    """Mirror UVR's BVE input conditioning: vocal + (1-rate) * accompaniment."""
    accompaniment = Path(accompaniment).resolve()
    vocals = Path(vocals).resolve()
    destination = Path(destination).resolve()
    if accompaniment == vocals or destination in {accompaniment, vocals}:
        raise ValueError('Conditioning inputs and output must be different files')
    if not math.isfinite(reduction_rate) or not 0 <= reduction_rate <= 1:
        raise ValueError('BVE reduction rate must be between 0 and 1')
    accompaniment_info, vocal_info = probe(accompaniment), probe(vocals)
    if (accompaniment_info['sample_rate'] != vocal_info['sample_rate'] or
            accompaniment_info['channels'] != vocal_info['channels']):
        raise ValueError('BVE conditioning stems must have the same sample rate and channel count')
    if abs(accompaniment_info['duration'] - vocal_info['duration']) > .02:
        raise ValueError('BVE conditioning stems must have aligned timelines')
    decode(accompaniment)
    decode(vocals)
    if destination.exists():
        raise FileExistsError(f'Refusing to overwrite BVE conditioning output: {destination}')
    destination.parent.mkdir(parents=True, exist_ok=True)
    accompaniment_scale = 1 - reduction_rate
    try:
        command([
            'ffmpeg', '-nostdin', '-v', 'error', '-xerror',
            '-i', str(accompaniment), '-i', str(vocals),
            '-filter_complex',
            f'[0:a:0]volume={accompaniment_scale:.8f}[reduced_inst];'
            '[1:a:0][reduced_inst]amix=inputs=2:duration=first:dropout_transition=0:normalize=0[mix]',
            '-map', '[mix]', '-ar', str(vocal_info['sample_rate']),
            '-ac', str(vocal_info['channels']), '-c:a', 'pcm_f32le', '-n', str(destination),
        ])
        mixed = probe(destination)
        decode(destination)
        if (mixed['sample_rate'] != vocal_info['sample_rate'] or
                mixed['channels'] != vocal_info['channels'] or
                abs(mixed['duration'] - vocal_info['duration']) > .02):
            raise ValueError('BVE conditioning changed the stem timeline or format')
        return mixed
    except Exception:
        destination.unlink(missing_ok=True)
        raise


def create_uvr_bve_lead_difference(master_vocal, bve_target, destination):
    """Apply UVR GUI's BVE output-rebalance difference without assigning a role.

    Upstream computes ``bve_target - master_vocal`` for the lead-vocal
    candidate. This helper reproduces only that waveform equation; it does not
    reproduce the UVR GUI model-loading/context or prove the result is lead.
    """
    master_vocal = Path(master_vocal).resolve()
    bve_target = Path(bve_target).resolve()
    destination = Path(destination).resolve()
    if master_vocal == bve_target or destination in {master_vocal, bve_target}:
        raise ValueError('BVE difference inputs and output must be different files')
    master_info, target_info = probe(master_vocal), probe(bve_target)
    if (master_info['sample_rate'] != target_info['sample_rate'] or
            master_info['channels'] != target_info['channels']):
        raise ValueError('BVE difference stems must have the same sample rate and channel count')
    sample_tolerance = 1 / target_info['sample_rate']
    if abs(master_info['duration'] - target_info['duration']) > sample_tolerance:
        raise ValueError('BVE difference stems must have sample-aligned timelines')
    decode(master_vocal)
    decode(bve_target)
    if destination.exists():
        raise FileExistsError(f'Refusing to overwrite BVE difference output: {destination}')
    destination.parent.mkdir(parents=True, exist_ok=True)
    try:
        command([
            'ffmpeg', '-nostdin', '-v', 'error', '-xerror',
            '-i', str(master_vocal), '-i', str(bve_target),
            '-filter_complex',
            '[0:a:0]volume=-1[negative_master];'
            '[1:a:0][negative_master]amix=inputs=2:duration=first:dropout_transition=0:'
            'normalize=0[difference]',
            '-map', '[difference]', '-ar', str(target_info['sample_rate']),
            '-ac', str(target_info['channels']), '-c:a', 'pcm_f32le', '-n', str(destination),
        ])
        result = probe(destination)
        decode(destination)
        if (result['sample_rate'] != target_info['sample_rate'] or
                result['channels'] != target_info['channels'] or
                abs(result['duration'] - target_info['duration']) > sample_tolerance):
            raise ValueError('BVE difference changed the stem timeline or format')
        return result
    except Exception:
        destination.unlink(missing_ok=True)
        raise


def run_separation(audio, label, model, config, report, evidence):
    model_path = Path(config['model_root']) / model
    if not model_path.is_file():
        raise FileNotFoundError(f'Missing local separation model: {model_path}')
    license_registry = Path(config['model_root']) / 'licenses.json'
    license_record = read_json(license_registry).get('resources', {}).get(model, {}) if license_registry.is_file() else {}
    candidate_config = copy.deepcopy(config)
    candidate_config['models']['separation'] = model
    job_path = report / (label + '.json')
    job = {'schema': 'krk.stage1/v1', 'stage': 'separate', 'audio': str(audio.resolve()),
           'model_root': config['model_root'], 'config': candidate_config}
    write_json(job_path, job)
    env = os.environ.copy()
    env['PYTHONPATH'] = str(LAB) + (os.pathsep + env['PYTHONPATH'] if env.get('PYTHONPATH') else '')
    execution = run_stage(LAB / 'runs', 'separation-' + label,
        [config['python']['separate'], str(LAB / 'lab.py'), '_worker', str(job_path)],
        {'source_sha256': digest(audio), 'model_sha256': digest(model_path),
         'config': candidate_config}, env=env, timeout=config.get('timeout_seconds', 7200), reuse=False)
    evidence['runs'].append({'name': label, 'execution': execution,
                             'model': model, 'model_sha256': digest(model_path),
                             'model_license': license_record,
                             'input_sha256': digest(audio), 'settings': candidate_config})
    write_json(report / 'comparison.json', evidence)
    if execution['status'] != 'completed':
        raise RuntimeError(f'{label}: {execution["status"]}: {execution.get("reason") or "worker failed"}')
    directory = LAB / 'runs' / execution['directory']
    outputs = {name: directory / (name + '.wav') for name in ('vocals', 'instrumental')}
    if not all(path.is_file() for path in outputs.values()):
        raise RuntimeError(f'{label}: expected vocal and instrumental stems are missing')
    for path in outputs.values():
        decode(path)
    return outputs


def render_review_with_matching(report, evidence):
    labels = {'A-original': 'A · Instrumental atual', 'B-overlap': 'B · Maior sobreposição',
              'D-new-model': 'D · Modelo alternativo de karaokê',
              'D-conditioned-two-stage': 'D · Vocal separado em dois estágios',
              'E-BVE-two-stage': 'E · BVE: alvo vocal + instrumental (papéis não validados)',
              'F-BVE-reduced-mixture': 'F · BVE com mix reduzida (papéis não validados)',
              'C-overlap-denoise': 'C · Sobreposição + processamento adicional'}
    is_bve = (evidence.get('composition') or {}).get('strategy') in {
        'bve-direct-model-pass', 'bve-reduced-mixture-input', 'bve-backing-extraction'}
    method_note = (
        ('F usa uma passagem direta do audio-separator com BVE v1 sobre vocal + 10% do instrumental; '
         'o pré-condicionamento é inspirado no UVR GUI, mas não inclui seu rebalance de saídas. '
         'Os papéis vocais continuam não classificados. A faixa A permanece intacta.'
         if (evidence.get('composition') or {}).get('strategy') == 'bve-reduced-mixture-input' else
        'E usa uma passagem direta do audio-separator com BVE v1 sobre o stem vocal. Esse caminho não executa '
        'o rebalance BVE do UVR GUI (condicional ao contexto vocal-split, que subtrai o vocal mestre do stem BVE) '
        'e não classifica os papéis de backing e lead; as saídas são apenas '
        'alvo vocal e residual não classificados. A faixa A permanece intacta.')
        if is_bve else
        'D aplica um modelo karaoke ao stem vocal; ele não foi verificado como isolador específico da voz principal. '
        'A versão A permanece no catálogo.'
    )
    sections = []
    for region in evidence['review']['regions']:
        target = 'Preservar as respostas do refrão' if region['intent'] == 'preserve-backing-response' else 'Reduzir vazamento da voz principal'
        start, end = region['start'], region['end']
        groups = [
            ('Saída bruta', [clip for clip in evidence['excerpts'] if clip['region'] == region], ''),
            ('Volume pareado por RMS', [clip for clip in evidence.get('level_matched_excerpts', [])
                                        if clip['region'] == region],
             'Ganho linear constante; sem boost, limiter, compressão ou EQ. Isto reduz viés de volume, mas não mede vazamento vocal.'),
        ]
        rendered_groups = []
        for heading, clips, note in groups:
            if not clips:
                continue
            cards = ''.join(
                f'<label>{html.escape(labels.get(clip["candidate"], clip["candidate"]))}'
                f'<audio controls preload="none" src="{html.escape(Path(clip["path"]).name)}"></audio></label>'
                for clip in clips
            )
            note_markup = f'<p class="detail">{html.escape(note)}</p>' if note else ''
            rendered_groups.append(f'<h3>{heading}</h3>{note_markup}<div class="clips">{cards}</div>')
        sections.append(f'<section><p class="time">{start//60}:{start%60:02d} — {end//60}:{end%60:02d}</p><h2>{target}</h2>{"".join(rendered_groups)}</section>')
    component_path = (evidence.get('composition') or {}).get('lead_difference_candidate_path')
    component_preview = ''
    if component_path:
        safe_component = html.escape(Path(component_path).name)
        component_preview = (
            '<section><p class="time">Componente diagnóstico · gravação recortada</p>'
            '<h2>Diferença BVE − vocal mestre (candidata sem papel validado)</h2>'
            '<p>Fórmula de rebalance encontrada no UVR GUI, aplicada ao passe direto do KRK. '
            'Este áudio não é a saída instrumental e não deve ser tratado como lead isolado homologado.</p>'
            f'<audio controls preload="none" src="{safe_component}"></audio></section>')
    page = '''<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>KRK · Escuta comparativa de MIRROR</title>
<style>body{font:15px/1.6 system-ui,sans-serif;background:#f1f5f7;color:#203440;margin:0;padding:35px}main{max-width:1100px;margin:auto}h1{font-size:34px;letter-spacing:-1px}h2{font-size:20px;margin:5px 0 18px}h3{font-size:15px;margin:22px 0 8px}p{color:#657b89}.time{color:#477f8a;font-family:monospace;margin:0}.detail{font-size:13px;margin:0 0 12px}section{background:white;padding:26px;border:1px solid #dfe7ec;border-radius:12px;margin:22px 0}.clips{display:grid;grid-template-columns:repeat(3,1fr);gap:22px}label{font-size:12px;font-weight:600}audio{display:block;width:100%;margin-top:15px}aside{background:#fff2de;border:1px solid #e4d5b9;padding:18px;border-radius:8px}a{color:#173e51}@media(max-width:800px){body{padding:20px}.clips{grid-template-columns:1fr}}</style>
<main><p>KRK / Revisão musical</p><h1>MIRROR: o que fica, o que sai.</h1><p>As saídas brutas preservam seus níveis originais; compare também o grupo pareado para reduzir o viés de volume. Os candidatos compostos usam limitador de pico a -0,45 dBFS.</p><aside>Experimento, não correção aprovada. ''' + html.escape(method_note) + ''' Uma candidata só é melhor se reduzir a voz principal <strong>e</strong> preservar as respostas do refrão.</aside>
''' + ''.join(sections) + component_preview + '<p>Não há voz principal de referência isolada. A aprovação depende de escuta; os testes técnicos verificam integridade e duração.</p><a href="comparison.json">Configurações, hashes e consumo de recursos</a></main></html>'
    (report / 'index.html').write_text(page, encoding='utf-8')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True)
    parser.add_argument('--review', type=Path, default=LAB / 'reviews/mirror-instrumental.json')
    parser.add_argument('--config', type=Path, default=ROOT / '.local/config.json')
    parser.add_argument('--model', help='Modelo alternativo já instalado; compara A com D, sem repetir B/C')
    parser.add_argument('--conditioned-lead-model',
                        help='Segundo modelo karaoke aplicado somente ao stem vocal; gera candidato experimental em dois estágios')
    parser.add_argument('--backing-vocal-model',
                        help='Checkpoint BVE do UVR; as saídas permanecem sem papéis vocais confirmados')
    parser.add_argument('--bve-input-mode', choices=('vocal', 'uvr-reduced-mixture'), default='vocal',
                        help='Entrada para BVE: stem vocal (padrão) ou vocal + 10%% do instrumental (pré-condicionamento UVR; sem rebalance de saída)')
    args = parser.parse_args()
    if sum(bool(value) for value in (args.model, args.conditioned_lead_model,
                                     args.backing_vocal_model)) > 1:
        parser.error('--model, --conditioned-lead-model and --backing-vocal-model are mutually exclusive')
    if args.bve_input_mode != 'vocal' and not args.backing_vocal_model:
        parser.error('--bve-input-mode requires --backing-vocal-model')
    review, config = read_json(args.review), read_json(args.config)
    if digest(args.source) != review['source_sha256'] or digest(args.baseline) != review['instrumental_sha256']:
        raise ValueError('Review does not identify these exact audio files')
    report = ROOT / '.local/listening' / ('mirror-' + uuid.uuid4().hex[:8])
    report.mkdir(parents=True)
    clip = report / 'input.wav'
    # Continuous context covers all reviewed regions; each excerpt is cut only after separation.
    end = min(probe(args.source)['duration'], max(region['end'] for region in review['regions']) + 6)
    command(['ffmpeg', '-nostdin', '-v', 'error', '-i', str(args.source.resolve()), '-t', str(end),
             '-ac', '2', '-ar', '44100', '-c:a', 'pcm_s16le', '-n', str(clip)])
    candidates = {'A-original': args.baseline.resolve()}
    evidence = {'schema': 'krk.separation-comparison/v1', 'review': review,
                'status': 'exploratory-human-comparison-pending', 'runs': [], 'excerpts': []}
    if args.conditioned_lead_model:
        first_stage = run_separation(clip, 'D-stage1-vocal-instrumental',
                                     config['models']['separation'], config, report, evidence)
        second_stage = run_separation(first_stage['vocals'], 'D-stage2-conditioned-vocal',
                                      args.conditioned_lead_model, config, report, evidence)
        (report / 'stage1-accompaniment.wav').write_bytes(first_stage['instrumental'].read_bytes())
        (report / 'conditioned-vocal-candidate.wav').write_bytes(second_stage['vocals'].read_bytes())
        (report / 'conditioned-residual-candidate.wav').write_bytes(second_stage['instrumental'].read_bytes())
        candidate = report / 'D-conditioned-two-stage-instrumental.wav'
        mix_stems(first_stage['instrumental'], second_stage['instrumental'], candidate)
        candidates['D-conditioned-two-stage'] = candidate
        evidence['composition'] = {
            'method': 'float32 sum of first-stage accompaniment and second-stage residual, then peak-limited at -0.45 dBFS',
            'peak_limit_linear': 0.95,
            'first_stage_vocals_sha256': digest(first_stage['vocals']),
            'first_stage_instrumental_sha256': digest(first_stage['instrumental']),
            'second_stage_vocal_stem_sha256': digest(second_stage['vocals']),
            'second_stage_residual_sha256': digest(second_stage['instrumental']),
            'candidate_sha256': digest(candidate),
            'note': 'The second-stage vocal output is not verified as isolated lead; residual may contain voice or accompaniment. Audition candidate only.'}
        write_json(report / 'comparison.json', evidence)
    elif args.backing_vocal_model:
        first_stage = run_separation(clip, 'E-stage1-vocal-instrumental',
                                     config['models']['separation'], config, report, evidence)
        bve_input = first_stage['vocals']
        bve_run_name = 'E-stage2-bve-direct-model-pass'
        if args.bve_input_mode == 'uvr-reduced-mixture':
            bve_input = report / 'bve-reduced-mixture-input.wav'
            create_uvr_bve_reduced_mix(first_stage['instrumental'], first_stage['vocals'], bve_input)
            bve_run_name = 'F-stage2-bve-reduced-mixture'
        bve_stage = run_separation(bve_input, bve_run_name,
                                   args.backing_vocal_model, config, report, evidence)
        components = bve_candidate_components(first_stage, bve_stage)
        (report / 'stage1-accompaniment.wav').write_bytes(components['instrumental'].read_bytes())
        (report / 'bve-vocal-target-candidate.wav').write_bytes(components['vocal_target'].read_bytes())
        residual_candidate = report / 'bve-residual-candidate.wav'
        residual_candidate.write_bytes(components['residual_candidate'].read_bytes())
        lead_difference = None
        if args.bve_input_mode == 'uvr-reduced-mixture':
            lead_difference = report / 'bve-lead-difference-candidate.wav'
            create_uvr_bve_lead_difference(first_stage['vocals'], components['vocal_target'], lead_difference)
        candidate_name = ('F-BVE-reduced-mixture' if args.bve_input_mode == 'uvr-reduced-mixture'
                          else 'E-BVE-two-stage')
        candidate = report / f'{candidate_name}-instrumental.wav'
        mix_stems(components['instrumental'], components['vocal_target'], candidate)
        candidates[candidate_name] = candidate
        evidence['composition'] = {
            'strategy': ('bve-reduced-mixture-input' if args.bve_input_mode == 'uvr-reduced-mixture'
                         else 'bve-direct-model-pass'),
            'method': 'float32 sum of first-stage accompaniment and BVE vocal target, then peak-limited at -0.45 dBFS',
            'peak_limit_linear': 0.95,
            'target_role': 'unclassified-vocal-target',
            'implementation_path': 'audio-separator-direct-secondary-pass',
            'uvr_gui_bve_rebalance': False,
            'bve_input_mode': args.bve_input_mode,
            'bve_reduction_rate': .9 if args.bve_input_mode == 'uvr-reduced-mixture' else None,
            'bve_input_path': bve_input.name,
            'bve_input_sha256': digest(bve_input),
            'bve_input_recipe': ('vocals + 0.1 * instrumental' if args.bve_input_mode == 'uvr-reduced-mixture'
                                 else 'first-stage vocal stem'),
            'first_stage_vocals_sha256': digest(first_stage['vocals']),
            'first_stage_instrumental_sha256': digest(components['instrumental']),
            'bve_vocal_target_sha256': digest(components['vocal_target']),
            'bve_residual_sha256': digest(components['residual_candidate']),
            'residual_candidate_path': residual_candidate.name,
            'residual_candidate_sha256': digest(residual_candidate),
            'lead_difference_candidate_path': lead_difference.name if lead_difference else None,
            'lead_difference_candidate_sha256': digest(lead_difference) if lead_difference else None,
            'uvr_gui_bve_rebalance_formula': 'bve_vocal_target - stage1_master_vocal' if lead_difference else None,
            'uvr_gui_rebalance_adaptation': (
                'Waveform equation from UVR GUI applied to direct audio-separator output; '
                'model context, VR implementation, and semantic role remain unvalidated.' if lead_difference else None),
            'candidate_sha256': digest(candidate),
            'note': ('This direct audio-separator call does not implement the UVR GUI BVE output rebalance, which is '
                     'conditional on its vocal-split context. The target and residual are therefore unclassified '
                     'candidates, not verified backing/lead stems.'),
        }
        write_json(report / 'comparison.json', evidence)
    else:
        for name, candidate_config in candidate_settings(config, args.model):
            job_path = report / (name + '.json')
            job = {'schema': 'krk.stage1/v1', 'stage': 'separate', 'audio': str(clip),
                   'model_root': config['model_root'], 'config': candidate_config}
            write_json(job_path, job)
            execution = run_stage(LAB / 'runs', 'separation-listening',
                [config['python']['separate'], str(LAB / 'lab.py'), '_worker', str(job_path)],
                {'source_sha256': digest(clip), 'config': candidate_config},
                env=os.environ | {'PYTHONPATH': str(LAB)}, cancel=LAB / 'runs/CANCEL', reuse=False)
            evidence['runs'].append({'name': name, 'execution': execution, 'settings': candidate_config})
            if execution['status'] != 'completed':
                write_json(report / 'comparison.json', evidence)
                raise RuntimeError(f'{name}: {execution["status"]}')
            candidates[name] = LAB / 'runs' / execution['directory'] / 'instrumental.wav'
            decode(candidates[name])
            write_json(report / 'comparison.json', evidence)
    for index, region in enumerate(review['regions']):
        for name, source in candidates.items():
            destination = report / f'{index + 1}-{region["start"]:02d}-{region["end"]:02d}-{name}.wav'
            command(['ffmpeg', '-nostdin', '-v', 'error', '-i', str(source), '-ss', str(region['start']),
                     '-t', str(region['end'] - region['start']), '-c:a', 'pcm_s16le', '-n', str(destination)])
            evidence['excerpts'].append({'region': region, 'candidate': name, 'path': str(destination), 'sha256': digest(destination)})
    method_note = (
        ('O BVE usa vocal + 10% do instrumental como entrada condicionada; o alvo e o residual seguem '
         'não classificados e o rebalance de saída do UVR GUI não é aplicado.'
         if args.bve_input_mode == 'uvr-reduced-mixture' else
         'O estágio dois usa o modelo UVR BVE v1 no stem vocal e preserva separadamente o alvo e o residual.')
        if args.backing_vocal_model else
        'O candidato em dois estágios aplica o modelo de remoção da voz principal ao stem vocal, não à mixagem completa.'
    )
    evidence['note'] = ('Sem voz principal de referência isolada, energia e diferença entre stems não medem vazamento perceptual. '
                        'Compare redução do vazamento e preservação das respostas; nenhum candidato substitui a publicação. ' + method_note)
    evidence['level_matched_excerpts'] = []
    for region in review['regions']:
        excerpts = [clip for clip in evidence['excerpts'] if clip['region'] == region]
        evidence['level_matched_excerpts'].extend(create_rms_matched_clips(excerpts, report))
    evidence['level_matching'] = {
        'method': 'per-region RMS match using constant linear gain only',
        'boost_allowed': False,
        'peak_headroom_db': RMS_MATCH_PEAK_HEADROOM_DB,
        'maximum_rms_difference_db': RMS_MATCH_MAX_GAP_DB,
        'raw_excerpts_modified': False,
        'interpretation': 'Listening aid only; does not quantify vocal leakage or prove separation quality.',
    }
    write_json(report / 'comparison.json', evidence)
    render_review_with_matching(report, evidence)
    print(report / 'comparison.json', flush=True)


if __name__ == '__main__':
    main()
