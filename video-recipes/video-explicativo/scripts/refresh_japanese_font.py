"""Embed a Japanese font subset covering the current captions and extra labels."""
import argparse
import base64
import json
from pathlib import Path


def main():
    skill = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('assets', type=Path)
    parser.add_argument('--extra-text', default='元の音源伴奏推定デモ')
    args = parser.parse_args()
    from fontTools.ttLib import TTFont
    from fontTools import subset
    from fontTools.varLib.instancer import instantiateVariableFont
    data = json.loads(args.assets.read_text())
    text = ''.join(line for _, _, lines in data['captions'] for line in lines) + args.extra_text
    font = TTFont(skill / 'assets/fonts/NotoSansCJK-VF.ttc', fontNumber=0)
    instantiateVariableFont(font, {'wght': 500}, inplace=True)
    cmap = font.getBestCmap()
    missing = sorted({c for c in text if not c.isspace() and ord(c) not in cmap})
    if missing:
        raise ValueError(f'Font lacks required characters: {missing}')
    selection = subset.Subsetter()
    selection.populate(text=text)
    selection.subset(font)
    output = args.assets.parent / 'Japanese.woff2'
    font.flavor = 'woff2'
    font.save(output)
    data['jp'] = 'data:font/woff2;base64,' + base64.b64encode(output.read_bytes()).decode()
    args.assets.write_text(json.dumps(data, ensure_ascii=False))
    print(f'Embedded Japanese subset; {len(set(text))} characters covered.')


if __name__ == '__main__':
    main()
