"""Validate simultaneous JA/PT cues and export JA/PT/EN SRT files."""
import json
import math
from pathlib import Path


def stamp(seconds):
    n = round(seconds * 1000)
    return f'{n//3600000:02}:{n//60000%60:02}:{n//1000%60:02},{n%1000:03}'


def validate(cues, duration):
    end = 0
    for a, b, lines in cues:
        if not (math.isfinite(a) and math.isfinite(b) and end <= a < b <= duration):
            raise ValueError('Invalid caption timing or overlapping cues')
        if not (1 <= len(lines) <= 2 and all(isinstance(line, str) and line.strip() for line in lines)):
            raise ValueError('Each cue needs one or two nonempty text lines')
        end = b


def main():
    root = Path(__file__).resolve().parent.parent
    assets = json.loads((root / 'work/assets.json').read_text())
    brief = json.loads((root / 'brief.json').read_text())
    ja, pt = assets['captions'], assets['captionsPt']
    if len(ja) != len(pt) or any(a[:2] != b[:2] for a, b in zip(ja, pt)):
        raise ValueError('JA and PT cues must have identical timestamps')
    schedule = json.loads((root / 'work/narration-schedule.json').read_text())
    languages = {'ja': ja, 'pt': pt, 'en': [[row['start'], row['end'], [row['text']]] for row in schedule]}
    for cues in languages.values():
        validate(cues, brief['duration_seconds'])
    for language, cues in languages.items():
        text = '\n\n'.join(f'{i}\n{stamp(a)} --> {stamp(b)}\n' + '\n'.join(lines)
                           for i, (a, b, lines) in enumerate(cues, 1)) + '\n'
        (root / f'captions-{language}.srt').write_text(text)
    print(f'Exported {len(ja)} matching JA/PT cues and {len(schedule)} EN narration cues.')


if __name__ == '__main__':
    main()
