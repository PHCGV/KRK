"""Add RMS-paired listening derivatives to an existing separation review."""
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'experiments/stage-1'))
from krk_lab.storage import digest, read_json, write_json
from scripts.compare_separation import (
    RMS_MATCH_MAX_GAP_DB,
    RMS_MATCH_PEAK_HEADROOM_DB,
    create_rms_matched_clips,
    render_review_with_matching,
)


def match_existing_report(report):
    report = Path(report).resolve()
    comparison_path = report / 'comparison.json'
    if not comparison_path.is_file():
        raise FileNotFoundError(f'No comparison.json in report directory: {report}')
    evidence = read_json(comparison_path)
    if evidence.get('schema') != 'krk.separation-comparison/v1':
        raise ValueError('Unsupported separation comparison schema')
    if evidence.get('level_matched_excerpts'):
        raise ValueError('This report already contains RMS-matched excerpts')
    matched = []
    for region in evidence['review']['regions']:
        clips = [clip for clip in evidence['excerpts'] if clip['region'] == region]
        for clip in clips:
            raw = Path(clip['path']).resolve()
            if not raw.is_relative_to(report):
                raise ValueError(f'Excerpt is outside the report directory: {raw}')
            if digest(raw) != clip['sha256']:
                raise ValueError(f'Excerpt hash changed since the comparison was recorded: {raw}')
        matched.extend(create_rms_matched_clips(clips, report))
    evidence['level_matched_excerpts'] = matched
    evidence['level_matching'] = {
        'method': 'per-region RMS match using constant linear gain only',
        'boost_allowed': False,
        'peak_headroom_db': RMS_MATCH_PEAK_HEADROOM_DB,
        'maximum_rms_difference_db': RMS_MATCH_MAX_GAP_DB,
        'raw_excerpts_modified': False,
        'interpretation': 'Listening aid only; does not quantify vocal leakage or prove separation quality.',
    }
    write_json(comparison_path, evidence)
    render_review_with_matching(report, evidence)
    return evidence


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path, required=True,
                        help='Existing directory containing comparison.json and raw excerpts')
    args = parser.parse_args()
    evidence = match_existing_report(args.report)
    print(f"Updated {args.report.resolve() / 'comparison.json'} with "
          f"{len(evidence['level_matched_excerpts'])} RMS-matched listening previews")


if __name__ == '__main__':
    main()
