"""Compare experimental KRK line starts with a reviewed, independent reference."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

LAB = Path(__file__).resolve().parents[1] / "experiments/stage-1"
sys.path.insert(0, str(LAB))
from krk_lab.evaluation import percentile

MIN_ANCHORS = 20
MIN_COVERAGE = 0.90
MAX_MEDIAN_SECONDS = 0.350
MAX_P95_SECONDS = 0.750


def compare_line_starts(prediction, reference):
    """Calculate errors on paired starts and coverage over all reviewed starts."""
    if not isinstance(prediction, dict) or not isinstance(reference, dict):
        raise ValueError("A previsão e a referência devem ser objetos JSON.")
    if (prediction.get("kind") != "experimental-line-starts" or
            prediction.get("timeline_schema") != "krk.timeline/v2"):
        raise ValueError("Previsão experimental de linhas v2 esperada.")
    reviewer = reference.get("reviewer")
    if (reference.get("schema") != "krk.line-start-reference/v1" or
            reference.get("reviewed") is not True or reference.get("independent") is not True or
            not isinstance(reviewer, str) or not reviewer.strip()):
        raise ValueError("Referência independente e revisada obrigatória.")
    for field, label in (
        ("recording_sha256", "gravação"),
        ("reference_text_sha256", "base textual dos ordinais"),
    ):
        value = prediction.get(field)
        if not isinstance(value, str) or re.fullmatch(r"[0-9a-f]{64}", value) is None or reference.get(field) != value:
            raise ValueError(f"SHA-256 da {label} ausente ou incompatível.")

    duration = prediction.get("recording_duration_seconds")
    if type(duration) not in (int, float) or not 0 < duration < float("inf"):
        raise ValueError("Duração da gravação inválida.")
    lines, anchors = prediction.get("lines"), reference.get("anchors")
    if (not isinstance(lines, list) or not isinstance(anchors, list) or
            not all(isinstance(row, dict) for row in lines + anchors)):
        raise ValueError("Listas de linhas previstas e de âncoras esperadas.")

    def valid_start(value):
        return type(value) in (int, float) and 0 <= value < duration

    starts = {}
    for line in lines:
        ordinal, start = line.get("ordinal"), line.get("start")
        if type(ordinal) is not int or ordinal < 0 or ordinal in starts:
            raise ValueError("Ordinal de previsão inválido ou duplicado.")
        if line.get("status") == "aligned":
            if not valid_start(start):
                raise ValueError("Início inválido para linha alinhada.")
        elif start is not None:
            raise ValueError("Linha sem alinhamento não pode ter início previsto.")
        starts[ordinal] = start

    used_ordinals = set()
    errors = []
    previous_start = -1
    for anchor in anchors:
        if "ordinal" not in anchor:
            raise ValueError("Âncora deve ter ordinal ou null para ocorrência sem correspondência.")
        ordinal, start = anchor["ordinal"], anchor.get("start")
        if not valid_start(start) or start <= previous_start:
            raise ValueError("Inícios revisados devem ser válidos e estritamente crescentes.")
        previous_start = start
        if ordinal is None:
            continue
        if type(ordinal) is not int or ordinal not in starts:
            raise ValueError("Ordinal revisado deve existir na previsão ou ser null.")
        if ordinal in used_ordinals:
            raise ValueError("Ordinal revisado duplicado.")
        used_ordinals.add(ordinal)
        predicted_start = starts[ordinal]
        if predicted_start is not None:
            # Subtracting decimal timestamps can otherwise flip a threshold at equality.
            errors.append(round(abs(predicted_start - start), 9))

    coverage = len(errors) / len(anchors) if anchors else None
    median = percentile(errors, 0.5)
    p95 = percentile(errors, 0.95)
    outcome = "insufficient-reference"
    if len(anchors) >= MIN_ANCHORS:
        passed = (coverage >= MIN_COVERAGE and median is not None and p95 is not None
                  and median <= MAX_MEDIAN_SECONDS and p95 <= MAX_P95_SECONDS)
        outcome = "meets-line-start-targets" if passed else "below-targets"
    return {
        "scope": "reviewed-line-starts-only",
        "outcome": outcome,
        "reference_count": len(anchors),
        "matched_count": len(errors),
        "coverage": coverage,
        "median_error_seconds": median,
        "p95_error_seconds": p95,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prediction", type=Path)
    parser.add_argument("reference", type=Path)
    args = parser.parse_args()
    try:
        prediction = args.prediction.read_bytes()
        reference = args.reference.read_bytes()
        result = compare_line_starts(json.loads(prediction), json.loads(reference))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    result["prediction_sha256"] = sha256(prediction).hexdigest()
    result["reference_sha256"] = sha256(reference).hexdigest()
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
