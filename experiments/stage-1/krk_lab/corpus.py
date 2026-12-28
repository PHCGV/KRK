from pathlib import Path

from . import SCHEMA
from .evaluation import validate_corpus, validate_reference
from .pipeline import LAB, STAGES, config_identity, model_inventory, runtime_record, validate_config
from .storage import contained, digest, fingerprint, read_json, write_json


def scaffold_references(corpus, output):
    """Drafts are explicitly unreviewed. Never overwrite annotation work."""
    output = Path(output)
    created = []
    for track in corpus['tracks']:
        path = output / (track['sha256'][:16] + '.json')
        if path.exists():
            continue
        duration = track.get('media', {}).get('duration', 0)
        spans = []
        for kind, fraction in [('representative', .15), ('difficult', .5), ('transition', .8)]:
            start = round(max(0, duration * fraction - 15), 2)
            spans.append({'kind': kind, 'start': start, 'end': min(duration, start + 30),
                          'reviewed': False, 'note': 'Adjust by listening; suggested location only'})
        draft = {'schema': SCHEMA, 'kind': 'reference', 'track_id': track['id'], 'duration': duration,
                 'version': 'draft-1', 'reviewed': False, 'reviewer': None, 'text_file': None,
                 'excerpts': spans, 'words': [], 'melody': [], 'reading': [], 'uncertainties': [],
                 'negative_candidates': [], 'listening_notes': None}
        write_json(path, draft)
        created.append(str(path))
    return created


def freeze(corpus, config, references, model_root, reviewer, runtime_records=()):
    validate_config(config)
    reasons = validate_corpus(corpus)
    for key in ('filters', 'evaluation_filters'):
        filters = config[key]
        if not filters.get('reviewed') or not filters.get('reviewer') or not filters.get('limits') or any(not value for value in filters['limits'].values()):
            reasons.append(f'{key}: numerical limits require review before freezing')
    artifacts = []
    auxiliary = []
    negatives = set()
    reference_ids = set()
    languages = {t['id']: t.get('language') for t in corpus['tracks']}
    for path in sorted(Path(references).glob('*.json')):
        data = read_json(path)
        validate_reference(data)
        reference_ids.add(data['track_id'])
        if {s['kind'] for s in data['excerpts']} != {'representative', 'difficult', 'transition'} or not all(s.get('reviewed') for s in data['excerpts']):
            reasons.append(f'{path.name}: three reviewed excerpts required')
        if not data.get('text_file') or not contained(path.parent, data['text_file']).is_file():
            reasons.append(f'{path.name}: complete reviewed lyrics missing')
        else:
            auxiliary.append({'path': data['text_file'], 'sha256': digest(contained(path.parent, data['text_file']))})
        if not data.get('words') or not data.get('melody'):
            reasons.append(f'{path.name}: word times and melody are missing')
        if languages.get(data['track_id']) == 'ja' and (not data.get('reading') or not all(r.get('reviewed') and r.get('reading') for r in data['reading'])):
            reasons.append(f'{path.name}: Japanese sung readings require independent review')
        for negative in data.get('negative_candidates', []):
            if negative.get('reviewed') and contained(path.parent, negative['path']).is_file():
                negatives.add(negative['type'])
                auxiliary.append({'path': negative['path'], 'sha256': digest(contained(path.parent, negative['path']))})
        artifacts.append({'path': path.name, 'sha256': digest(path)})
    if reference_ids != {t['id'] for t in corpus['tracks']}:
        reasons.append('Reviewed references must match every recording in the frozen corpus')
    if not {'wrong-version', 'translation', 'romanization', 'incompatible'} <= negatives:
        reasons.append('Reviewed negative candidates are incomplete')
    models = model_inventory(model_root)
    license_path = Path(model_root) / 'licenses.json'
    if not models or not license_path.is_file():
        reasons.append('Model hashes and licenses.json are required')
    if reasons:
        raise ValueError('\n'.join(reasons))
    if not reviewer.strip():
        raise ValueError('A reviewer is required to freeze the experiment')
    native = runtime_record(config)
    runtimes = {native['system']: native['stages']}
    for record in runtime_records:
        if record.get('schema') != SCHEMA or record.get('kind') != 'runtime-record' or set(record.get('stages', {})) != set(STAGES):
            raise ValueError('Invalid native runtime record')
        runtimes[record['system']] = record['stages']
    if not {'Windows', 'Linux'} <= runtimes.keys():
        raise ValueError('Collect native runtime records for both Windows and Linux before freezing')
    return {'schema': SCHEMA, 'kind': 'frozen-experiment', 'reviewer': reviewer,
            'tracks': corpus['tracks'], 'corpus_sha256': fingerprint(corpus),
            'config_sha256': fingerprint(config_identity(config)), 'models_sha256': fingerprint(models),
            'code_sha256': fingerprint({p.name: digest(p) for p in sorted((LAB / 'krk_lab').glob('*.py'))}),
            'reference_files': artifacts,
            'reference_assets': auxiliary,
            'runtimes': runtimes}
