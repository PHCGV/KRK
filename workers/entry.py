"""One product stage per process; the C++ service owns scheduling and SQLite."""
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'experiments/stage-1'))
from krk_lab.storage import digest, read_json, write_json
from krk_lab.media import decode, probe


def execute(job):
    if job.get('schema') != 'krk.worker/v1':
        raise ValueError('Unsupported worker contract')
    output = Path(job['output']).resolve()
    output.mkdir(parents=True, exist_ok=True)
    os.chdir(output)
    stage = job['stage']
    if stage == 'inspect':
        source = Path(job['audio'])
        info = probe(source)
        decode(source)
        data = {'sha256': digest(source), 'bytes': source.stat().st_size, 'media': info}
        write_json(output / 'result.json', data)
    elif stage in {'identify', 'download'}:
        from acquisition import identify, download
        data = (identify if stage == 'identify' else download)(job)
        write_json(output / 'result.json', data)
    elif stage == 'publish':
        from preparation import assemble
        data = assemble(job)
        write_json(output / 'result.json', data)
    else:
        from preparation import prepare_stage
        data = prepare_stage(job)
    artifacts = [{'path': path.relative_to(output).as_posix(), 'sha256': digest(path),
                  'bytes': path.stat().st_size} for path in sorted(output.rglob('*'))
                 if path.is_file() and path.name not in {'manifest.json', 'stdout.log', 'stderr.log', 'resources.jsonl', 'supervision.json'}]
    write_json(output / 'manifest.json', {'schema': 'krk.worker/v1', 'job_id': job['job_id'],
        'attempt_id': job['attempt_id'], 'stage': stage, 'data': data, 'artifacts': artifacts})
    print(json.dumps({'schema': 'krk.worker/v1', 'event': 'complete', 'stage': stage}), flush=True)


if __name__ == '__main__':
    try:
        execute(read_json(Path(sys.argv[1])))
    except Exception as error:
        if len(sys.argv) > 1:
            try:
                job = read_json(Path(sys.argv[1]))
                write_json(Path(job['output']) / 'error.json', {
                    'code': getattr(error, 'code', type(error).__name__), 'message': str(error)[:4000]})
            except (OSError, ValueError, KeyError):
                pass
        print(json.dumps({'schema': 'krk.worker/v1', 'event': 'error',
                          'code': type(error).__name__, 'message': str(error)}, ensure_ascii=False), file=sys.stderr)
        raise SystemExit(1)
