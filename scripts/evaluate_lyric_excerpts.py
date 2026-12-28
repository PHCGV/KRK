"""Measure transcription against frozen, independently reviewed singing excerpts."""
import argparse
import json
from pathlib import Path
import re
import sys

LAB = Path(__file__).resolve().parents[1] / 'experiments/stage-1'
sys.path.insert(0, str(LAB))
from krk_lab.evaluation import edit_distance, finite, tokens


def compare_excerpts(prediction, reference):
    if not isinstance(prediction, dict) or not isinstance(reference, dict):
        raise ValueError('A transcrição e a referência devem ser objetos JSON.')
    recording = prediction.get('recording_sha256')
    reviewer = reference.get('reviewer')
    if (reference.get('schema') != 'krk.lyric-excerpts/v1' or reference.get('independent') is not True
            or reference.get('reviewed') is not True or not isinstance(reviewer, str) or not reviewer.strip()
            or not isinstance(recording, str) or not re.fullmatch(r'[a-f0-9]{64}', recording)
            or recording != reference.get('recording_sha256')):
        raise ValueError('A referência deve ser independente, revisada e vinculada ao mesmo SHA-256 da gravação.')
    duration = reference.get('duration')
    if not finite(duration) or duration <= 0:
        raise ValueError('Duração da gravação inválida.')
    segments = prediction.get('segments')
    excerpts = reference.get('excerpts')
    if not isinstance(segments, list) or not isinstance(excerpts, list) or not excerpts:
        raise ValueError('Informe segmentos previstos e ao menos um recorte revisado.')

    units = []
    fallback_count = 0
    for segment in segments:
        if not isinstance(segment, dict):
            raise ValueError('Cada segmento previsto deve ser um objeto.')
        words = segment.get('words')
        if words is not None and (not isinstance(words, list) or not all(isinstance(word, dict) for word in words)):
            raise ValueError('As palavras previstas devem ser uma lista de objetos.')
        if not words:
            fallback_count += 1
        for item in words or [segment]:
            start, end, text = item.get('start'), item.get('end'), item.get('text')
            if not finite(start) or not finite(end) or not 0 <= start < end <= duration or not isinstance(text, str):
                raise ValueError('A transcrição contém uma unidade sem texto ou tempo válido.')
            units.append(((start + end) / 2, text))
    units.sort()

    report = {}
    previous = 0
    for excerpt in excerpts:
        if not isinstance(excerpt, dict):
            raise ValueError('Cada recorte de referência deve ser um objeto.')
        start, end, kind = excerpt.get('start'), excerpt.get('end'), excerpt.get('kind')
        if (not finite(start) or not finite(end) or not previous <= start < end <= duration
                or kind not in ('ja', 'en', 'pt', 'mixed', 'instrumental')):
            raise ValueError('Os recortes devem estar em ordem, sem sobreposição e com categoria válida.')
        previous = end
        heard = tokens(' '.join(text for time, text in units if start <= time < end), 'ja')
        row = report.setdefault(kind, {'excerpts': 0, 'reference_characters': 0, 'strict_edits': 0,
                                       'reviewed_variant_edits': 0, 'emitted_characters': 0})
        row['excerpts'] += 1
        row['emitted_characters'] += len(heard)
        base = excerpt.get('text', '')
        alternatives = excerpt.get('alternatives', [])
        if not isinstance(base, str) or not isinstance(alternatives, list) or any(
                not isinstance(item, str) or not tokens(item, 'ja') for item in alternatives):
            raise ValueError('Texto ou lista de grafias alternativas inválida.')
        expected = tokens(base, 'ja')
        if kind == 'instrumental':
            if expected or alternatives:
                raise ValueError('Trechos instrumentais devem ter a referência vazia.')
            continue
        if not expected:
            raise ValueError('Recorte cantado precisa de texto revisado.')
        strict = edit_distance(expected, heard)
        row['reference_characters'] += len(expected)
        row['strict_edits'] += strict
        row['reviewed_variant_edits'] += min([strict] + [edit_distance(tokens(item, 'ja'), heard)
                                                        for item in alternatives])

    for row in report.values():
        size = row['reference_characters']
        row['strict_cer'] = row['strict_edits'] / size if size else None
        row['reviewed_variant_cer'] = row['reviewed_variant_edits'] / size if size else None
    return {'scope': 'reviewed-excerpts-only', 'segment_timestamp_fallbacks': fallback_count, 'categories': report}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('prediction', type=Path)
    parser.add_argument('reference', type=Path)
    args = parser.parse_args()
    result = compare_excerpts(json.loads(args.prediction.read_bytes()), json.loads(args.reference.read_bytes()))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
