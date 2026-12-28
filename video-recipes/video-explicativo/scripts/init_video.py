"""Copy the editable approved example into a new directory without overwriting work."""
import argparse
import json
from pathlib import Path
import shutil


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--topic', required=True)
    args = parser.parse_args()
    target = args.destination.resolve()
    skill = Path(__file__).resolve().parent.parent
    source = skill / 'assets/approved'
    target.mkdir(parents=True, exist_ok=False)
    shutil.copytree(source / 'work', target / 'work')
    for name in ['composition.html', 'brag.jpg', 'captions-en.srt', 'captions-ja.srt', 'captions-pt.srt']:
        shutil.copy2(source / name, target / name)
    # Archived checks describe the golden example, not the newly requested topic.
    evidence = target / 'reference-checks'
    evidence.mkdir()
    for path in (target / 'work').glob('*check.json'):
        shutil.move(str(path), evidence / path.name)
    shutil.move(str(target / 'work/verification.json'), evidence / 'verification.json')
    shutil.copy2(skill / 'scripts/export_captions.py', target / 'work/export_captions.py')
    brief = {
        'topic': args.topic, 'status': 'example copied; content requires adaptation',
        'question': '', 'audience': '', 'source_material': [], 'narration_blocks': [],
        'scenes_and_calculations': [], 'closing': '',
        'duration_seconds': 64, 'fps': 30, 'width': 1080, 'height': 1920,
        'narration_language': 'en', 'simultaneous_caption_languages': ['ja', 'pt'],
        'voice_profile': 'B', 'music_bpm': 120, 'speech_over_music_db': 11,
    }
    (target / 'brief.json').write_text(json.dumps(brief, ensure_ascii=False, indent=2) + '\n')
    print(f'Editable example: {target}\nAdapt content before presenting it as the new topic.')


if __name__ == '__main__':
    main()
