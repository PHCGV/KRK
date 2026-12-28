import importlib.metadata
import platform
import shutil
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

from . import SCHEMA
from .runner import sample_resources
from .storage import read_json, write_json
from .storage import contained, digest, fingerprint
from .evaluation import validate_corpus
from .pipeline import STAGES

CAPABILITIES = ('corpus', 'separation', 'text', 'alignment', 'reading', 'melody',
                'live-capture', 'resources-linux-8gb', 'resources-windows-8gb', 'offline')


def reviewed_capabilities(evidence, evidence_root):
    decisions = {}
    for name in CAPABILITIES:
        item = (evidence or {}).get('capabilities', {}).get(name, {})
        decision = item.get('decision', 'inconclusive')
        valid = item.get('reviewer') and item.get('files') and decision in {'approved', 'rejected', 'inconclusive'}
        if valid:
            try:
                valid = all(digest(contained(evidence_root, f['path'])) == f['sha256'] for f in item['files'])
            except (ValueError, KeyError, OSError):
                valid = False
        decisions[name] = {'decision': decision if valid else 'inconclusive',
                           'reason': item.get('reason') if valid else 'Reviewed, hash-bound evidence is missing'}
    return decisions


def diagnose():
    tools = {}
    for name in ('ffmpeg', 'ffprobe', 'cmake'):
        path = shutil.which(name)
        tools[name] = {'path': path}
        if path:
            tools[name]['version'] = subprocess.check_output([path, '-version' if name != 'cmake' else '--version'], text=True).splitlines()[0]
    return {'schema': SCHEMA, 'kind': 'environment', 'os': platform.system(), 'platform': platform.platform(),
            'machine': platform.machine(), 'cpu': platform.processor(), 'python': sys.version,
            'python_3_11': sys.version_info[:2] == (3, 11), 'tools': tools,
            'packages': {d.metadata['Name']: d.version for d in importlib.metadata.distributions()},
            'resources': sample_resources(__import__('os').getpid()),
            'browser': None, 'input_device': None, 'output_device': None,
            'native_8gb_validation': False}


def report(root: Path, corpus=None, evidence=None, evidence_root=None):
    results = []
    for path in sorted((root / 'results').glob('*.json')):
        data = read_json(path)
        if data.get('kind') == 'result':
            results.append(data)
    grouped = defaultdict(list)
    for item in results:
        platform_name = item['stages'][0].get('environment', {}).get('platform', 'unmeasured') if item['stages'] else 'unmeasured'
        key = (item.get('language'), item.get('synthetic_voice'), platform_name, item.get('path'), item.get('split'),
               item.get('purpose', 'final-validation'))
        grouped[key].append(item)
    groups = []
    for key, items in grouped.items():
        approved = sum(r['decision'] == 'approved' for r in items)
        comparisons = [r for r in items if r.get('comparison_decision') in {'approved', 'rejected'} and r['decision'] == 'approved']
        false_approvals = [r for r in comparisons if r['decision'] == 'approved' and r['comparison_decision'] == 'rejected']
        groups.append({'language': key[0], 'synthetic_voice': key[1], 'system': key[2], 'path': key[3], 'split': key[4],
                       'purpose': key[5], 'executions': len(items), 'approved': approved,
                       'block_rate': None if key[5] == 'technical-validation' else 1 - approved / len(items),
                       'false_approval_rate': len(false_approvals) / len(comparisons) if comparisons else None})
    capabilities = reviewed_capabilities(evidence, evidence_root or root)
    blockers = [f'{name}: {item["reason"] or item["decision"]}' for name, item in capabilities.items() if item['decision'] != 'approved']
    blockers.extend(validate_corpus(corpus or {'tracks': []}))
    # A human capability review alone cannot replace holdout comparisons.
    for language in ('pt', 'en', 'ja'):
        for path in ('known-lyrics', 'transcription'):
            for system in ('Linux', 'Windows'):
                final_runs = [r for r in results if r.get('purpose') != 'technical-validation']
                eligible = [r for r in final_runs if r.get('language') == language and r.get('path') == path and
                            r.get('split') == 'evaluation' and r.get('frozen_sha256') and
                            any(s.get('environment', {}).get('platform', '').startswith(system) for s in r['stages'])]
                compared = {r['track_id'] for r in eligible if r.get('comparison_decision') in {'approved', 'rejected'}}
                if len(compared) < 4:
                    blockers.append(f'{language}/{path}/{system}: fewer than four frozen holdout comparisons')
                batches = defaultdict(set)
                for run in final_runs:
                    benchmark = run.get('benchmark', {})
                    if (run.get('language') != language or run.get('path') != path or
                        benchmark.get('scope') != 'complete-recording' or
                        not benchmark.get('id') or
                        [s.get('stage') for s in run['stages']] != STAGES or
                        not all(s['status'] == 'completed' and s.get('cached') is False and
                                s.get('environment', {}).get('platform', '').startswith(system)
                                for s in run['stages'])):
                        continue
                    key = (benchmark.get('id'), run['track_id'], fingerprint(run.get('config', {})), run.get('frozen_sha256'))
                    batches[key].add(benchmark.get('repetition'))
                if not any({1, 2, 3} <= repetitions for repetitions in batches.values()):
                    blockers.append(f'{language}/{path}/{system}: three full performance repetitions missing')
    decision = 'rejected' if any(item['decision'] == 'rejected' for item in capabilities.values()) else 'inconclusive' if blockers else 'approved'
    technical = [r for r in results if r.get('purpose') == 'technical-validation']
    result = {'schema': SCHEMA, 'kind': 'report', 'groups': groups, 'executions': len(results),
              'technical': {'executions': len(technical), **{status: sum(r.get('technical_status') == status for r in technical)
                            for status in ('completed', 'partial', 'failed', 'cancelled', 'not-run')}},
              'stage2_release': not blockers, 'decision': decision, 'blockers': blockers, 'capabilities': capabilities,
              'environment': diagnose()}
    write_json(root / 'report.json', result)
    lines = ['# Relatório da etapa 1', '', f'Execuções registradas: {len(results)}.',
             f'Decisão: **{decision}**. Etapa 2: {"liberada" if not blockers else "não liberada"}.', '',
             f"Ensaios técnicos: {len(technical)}; pipeline completo: {result['technical']['completed']}.",
             'Ensaios técnicos não representam aprovação musical ou jurídica.', '',
             '| Idioma | Voz sintetizada | Caminho | Grupo | Finalidade | Execuções | Taxa de bloqueio |',
             '| --- | --- | --- | --- | --- | ---: | ---: |']
    for group in groups:
        rate = 'não aplicável' if group['block_rate'] is None else f"{group['block_rate']:.1%}"
        lines.append(f"| {group['language']} | {group['synthetic_voice']} | {group['path']} | {group['split']} | {group['purpose']} | {group['executions']} | {rate} |")
    lines += ['', '## Pendências', '', *['- ' + reason for reason in blockers], '',
              'Precisão: apenas trechos revisados. Desempenho: gravações completas.',
              'Picos amostrados a cada 100 ms podem não capturar picos mais curtos.',
              'A memória do sistema inclui processos alheios ao laboratório; RSS observado não é USS.', '']
    # Generated artifact, written as a complete replacement just like JSON results.
    (root / 'report.md').write_text('\n'.join(lines), encoding='utf-8')
    return result
