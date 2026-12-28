import argparse
import json
import sys
import copy
from pathlib import Path

from . import SCHEMA
from .storage import contained, digest, fingerprint, read_json, write_json


def main(argv=None):
    parser = argparse.ArgumentParser(description='KRK stage 1 laboratory')
    sub = parser.add_subparsers(dest='command', required=True)
    worker = sub.add_parser('_worker', help=argparse.SUPPRESS)
    worker.add_argument('job', type=Path)
    doctor = sub.add_parser('doctor', help='Inspect runtimes, tools and resource measurement')
    doctor.add_argument('--out', type=Path, default=Path('runs/environment.json'))
    scan = sub.add_parser('inventory', help='Hash and fully decode originals without changing them')
    scan.add_argument('media', type=Path)
    scan.add_argument('--out', type=Path, default=Path('runs/corpus.json'))
    refs = sub.add_parser('references', help='Create unreviewed annotation drafts')
    refs.add_argument('corpus', type=Path)
    refs.add_argument('--out', type=Path, default=Path('runs/references'))
    models = sub.add_parser('models', help='Hash local model assets including auxiliary resources')
    models.add_argument('directory', type=Path)
    models.add_argument('--out', type=Path, default=Path('runs/models.json'))
    freeze_cmd = sub.add_parser('freeze', help='Freeze reviewed corpus, filters, models and runtimes')
    freeze_cmd.add_argument('corpus', type=Path)
    freeze_cmd.add_argument('references', type=Path)
    freeze_cmd.add_argument('--config', type=Path, default=Path('config.json'))
    freeze_cmd.add_argument('--models', type=Path, default=Path('models'))
    freeze_cmd.add_argument('--reviewer', required=True)
    freeze_cmd.add_argument('--out', type=Path, default=Path('runs/frozen.json'))
    freeze_cmd.add_argument('--runtime-record', type=Path, action='append', default=[])
    runtimes = sub.add_parser('runtimes', help='Record all native worker environments for freezing')
    runtimes.add_argument('--config', type=Path, default=Path('config.json'))
    runtimes.add_argument('--out', type=Path, default=Path('runs/runtimes.json'))
    for name in ('run', 'benchmark'):
        run = sub.add_parser(name, help='Prepare a recording' if name == 'run' else 'Three full executions, first-load and warm-cache labelled')
        run.add_argument('corpus', type=Path)
        run.add_argument('media', type=Path)
        run.add_argument('track_id')
        run.add_argument('--config', type=Path, default=Path('config.json'))
        run.add_argument('--root', type=Path, default=Path('runs'))
        run.add_argument('--lyrics', type=Path)
        run.add_argument('--frozen', type=Path)
        run.add_argument('--observe-pid', action='append', type=int, default=[])
        run.add_argument('--no-cache', action='store_true')
        run.add_argument('--source', choices=['original', 'vocals'])
        run.add_argument('--technical', action='store_true', help='Calibration experiments with review deferred; never grants final approval')
        run.add_argument('--language', choices=['pt', 'en', 'ja'], help='Explicit candidate language, technical mode only')
        run.add_argument('--stages', nargs='+', choices=['normalize', 'separate', 'transcribe', 'align', 'melody', 'reading'],
                         help='Run a subset for diagnosis, technical mode only')
    compare_cmd = sub.add_parser('compare', help='Evaluate a prediction against reviewed excerpts')
    compare_cmd.add_argument('result', type=Path)
    compare_cmd.add_argument('reference', type=Path)
    compare_cmd.add_argument('--frozen', type=Path)
    report_cmd = sub.add_parser('report', help='Consolidate evidence without claiming unmeasured support')
    report_cmd.add_argument('--root', type=Path, default=Path('runs'))
    report_cmd.add_argument('--corpus', type=Path)
    report_cmd.add_argument('--evidence', type=Path, help='Reviewed capability decisions with hashed evidence files')
    cancel = sub.add_parser('cancel', help='Stop the current stage and inhibit subsequent stages')
    cancel.add_argument('--root', type=Path, default=Path('runs'))
    resume = sub.add_parser('resume', help='Clear cancellation; next run checks cache integrity')
    resume.add_argument('--root', type=Path, default=Path('runs'))
    smoke = sub.add_parser('smoke', help='Run owned synthetic audio through FFmpeg and optional pYIN')
    smoke.add_argument('--root', type=Path, default=Path('runs/smoke'))
    smoke.add_argument('--melody', action='store_true')
    args = parser.parse_args(argv)
    try:
        return dispatch(args)
    except (ValueError, OSError, KeyError) as error:
        print(json.dumps({'schema': SCHEMA, 'error': str(error)}, ensure_ascii=False), file=sys.stderr)
        return 2


def dispatch(args):
    from .media import inventory, synthetic
    from .pipeline import LAB, model_inventory, prepare
    from .reporting import diagnose, report
    from .corpus import freeze, scaffold_references
    if args.command == '_worker':
        from .worker import execute
        execute(read_json(args.job))
        return 0
    if args.command == 'doctor':
        result = diagnose()
        write_json(args.out, result)
    elif args.command == 'inventory':
        if args.out.exists():
            raise ValueError('Inventory output already exists; use a new filename to preserve reviews')
        result = inventory(args.media)
        write_json(args.out, result)
    elif args.command == 'references':
        result = {'drafts': scaffold_references(read_json(args.corpus), args.out)}
    elif args.command == 'models':
        result = {'schema': SCHEMA, 'kind': 'models', 'files': model_inventory(args.directory)}
        write_json(args.out, result)
    elif args.command == 'freeze':
        if args.out.exists():
            raise ValueError('Frozen file exists; use a new versioned filename')
        result = freeze(read_json(args.corpus), read_json(args.config), args.references, args.models, args.reviewer,
                        [read_json(path) for path in args.runtime_record])
        write_json(args.out, result)
    elif args.command == 'runtimes':
        from .pipeline import runtime_record
        result = runtime_record(read_json(args.config))
        write_json(args.out, result)
    elif args.command in {'run', 'benchmark'}:
        if (args.language or args.stages) and not args.technical:
            raise ValueError('--language and --stages require --technical')
        if args.command == 'benchmark' and args.stages:
            raise ValueError('Benchmark requires the complete pipeline')
        corpus = read_json(args.corpus)
        track = next((t for t in corpus['tracks'] if t['id'] == args.track_id), None)
        if track is None:
            raise ValueError('Unknown track_id')
        config = read_json(args.config)
        if args.source:
            config['audio_source'] = args.source
        results = []
        import uuid
        benchmark_id = uuid.uuid4().hex
        for repetition in range(3 if args.command == 'benchmark' else 1):
            item = prepare(contained(args.media, track['path']), track, config, args.root,
                           lyrics=args.lyrics, frozen=read_json(args.frozen) if args.frozen else None,
                           observed=args.observe_pid, reuse=not args.no_cache and args.command != 'benchmark',
                           technical=args.technical, language=args.language, stages=args.stages)
            if args.command == 'benchmark':
                item['benchmark'] = {'id': benchmark_id, 'repetition': repetition + 1, 'cache': 'first-process-load' if repetition == 0 else 'warm-files',
                                     'os_page_cache_flushed': False, 'scope': 'complete-recording'}
                write_json(Path(item['result_file']), item)
            results.append(item)
            if args.command == 'benchmark' and item.get('technical_status') != 'completed':
                break
        result = results[0] if args.command == 'run' else {'repetitions': results}
    elif args.command == 'compare':
        from .evaluation import compare, gate
        result = read_json(args.result)
        reference = read_json(args.reference)
        if reference['track_id'] != result['track_id']:
            raise ValueError('Reference is for a different recording')
        if result['split'] == 'evaluation':
            frozen = read_json(args.frozen) if args.frozen else None
            if not frozen or fingerprint(frozen) != result.get('frozen_sha256') or {'path': args.reference.name, 'sha256': digest(args.reference)} not in frozen['reference_files']:
                raise ValueError('Holdout comparison requires the original frozen reference')
            for asset in frozen.get('reference_assets', []):
                if digest(contained(args.reference.parent, asset['path'])) != asset['sha256']:
                    raise ValueError('Frozen reference asset was modified')
        comparison = compare(reference, read_json(result['prediction']), result['language'])
        decision = gate(comparison, result['config']['evaluation_filters'])
        result.update(comparison=comparison, comparison_decision=decision['decision'],
                      comparison_reasons=decision['reasons'], reference_sha256=digest(args.reference))
        write_json(args.result, result)
    elif args.command == 'report':
        result = report(args.root, read_json(args.corpus) if args.corpus else None,
                        read_json(args.evidence) if args.evidence else None,
                        args.evidence.parent if args.evidence else None)
    elif args.command in {'cancel', 'resume'}:
        path = args.root / 'CANCEL'
        if args.command == 'cancel':
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
        else:
            path.unlink(missing_ok=True)
        result = {'cancel_requested': path.exists()}
    elif args.command == 'smoke':
        import uuid
        root = args.root / uuid.uuid4().hex[:8]
        source = root / 'media' / 'sinal 日本語 (440 Hz) & teste.wav'
        synthetic(source)
        corpus = inventory(source.parent)
        track = corpus['tracks'][0]
        track.update(language='en', split='calibration', reviewed=True)
        track['authorization'] = {'status': 'authorized', 'source': 'synthetic', 'evidence': 'generated-locally'}
        write_json(root / 'corpus.json', corpus)
        stages = ['normalize', 'melody'] if args.melody else ['normalize']
        result = prepare(source, track, read_json(LAB / 'config.json'), root / 'executions', stages=stages)
        if args.melody and result.get('prediction'):
            from .evaluation import cents, percentile
            frames = read_json(result['prediction'])['melody']
            errors = [abs(cents(f['f0'], 440)) for f in frames if f['f0'] and .5 < f['t'] < 2.5]
            result['synthetic_median_cents'] = percentile(errors, .5)
            if not errors or result['synthetic_median_cents'] > 15:
                raise ValueError('Synthetic pYIN frequency check failed')
            write_json(Path(result['result_file']), result)
        if any(s['status'] != 'completed' for s in result['stages']):
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if args.command == 'inventory':
        return 0 if result['complete'] else 2
    if args.command == 'run':
        return 0 if result['decision'] in {'approved', 'inconclusive'} else 2
    if args.command == 'benchmark':
        return 0 if len(result['repetitions']) == 3 and all(
            item.get('technical_status') == 'completed' for item in result['repetitions']) else 2
    return 0
