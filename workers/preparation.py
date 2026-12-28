"""Shared adapters plus product publication; no corpus review flags or database."""

from pathlib import Path

from krk_lab import SCHEMA
from krk_lab.evaluation import error_rate, gate, validate_prediction
from krk_lab.storage import digest, read_json, write_json

PREDICTION_SCHEMA = "krk.prediction/v2"


def local_lyrics(job):
    root = Path(job.get("lyrics_root", "lyrics"))
    manifest = root / (job["source_sha256"] + ".json")
    if not manifest.is_file():
        return None, {"status": "not-found"}
    try:
        from krk_lab.pipeline import load_lyrics

        # Stage 2 may use a user-requested public lyric source experimentally;
        # this does not assert that the source is licensed or reviewed.
        text, provenance = load_lyrics(manifest, technical=True)
        return text, {
            "status": "available",
            "provider": "local-recording-hash",
            **provenance,
            "authorization_status": "experimental-user-permission",
        }
    except (ValueError, OSError, KeyError) as error:
        return None, {"status": "unavailable", "reason": str(error)}


def reference_text_decision(text, provenance, job, matching_error, maximum):
    """Select an exact-recording text even when ASR disagrees, with a warning.

    A hash-keyed reference is a stronger identity signal than a noisy singing
    transcript. A reference without that binding is accepted only when the ASR
    match is below the configured exploratory threshold.
    """
    manifest = provenance.get("manifest", {}) if isinstance(provenance, dict) else {}
    exact = manifest.get("source_sha256") == job.get("source_sha256")
    if text is not None and exact:
        status = (
            "matched-candidate"
            if matching_error is not None and matching_error <= maximum
            else "candidate-mismatch"
        )
        return text, {
            **provenance,
            "matching_error": matching_error,
            "status": status,
            "threshold_version": job.get("config", {})
            .get("lyrics_match", {})
            .get("version", "experimental-1"),
        }
    accepted = text is not None and matching_error is not None and matching_error <= maximum
    return (text if accepted else None), {
        **provenance,
        "matching_error": matching_error,
        "status": "matched-candidate" if accepted else "incompatible",
        "threshold_version": job.get("config", {})
        .get("lyrics_match", {})
        .get("version", "experimental-1"),
    }


def acoustic_reference_allowed(job, provenance):
    manifest = provenance.get("manifest", {})
    return (
        bool(job.get("source_sha256"))
        and manifest.get("source_sha256") == job["source_sha256"]
        and manifest.get("authorized") is True
    )


def prepare_stage(job):
    from krk_lab.worker import execute

    if job["config"].get("singing"):
        from studio import prepare

        data = prepare(job)
        if data is not None:
            data.update(
                schema=SCHEMA, kind="artifact", stage=job["stage"], time_base="recording-start-seconds"
            )
            write_json(Path("result.json"), data)
            return data
    adapted = dict(
        job,
        schema=SCHEMA,
        model_root=job["config"]["model_root"],
        audio_source=job.get("audio_source", job["config"].get("audio_source", "vocals")),
    )
    if job["stage"] == "transcribe":
        adapted["recover_lyrics"] = True
    if job["stage"] == "align":
        adapted["timeline_version"] = PREDICTION_SCHEMA
        text, provenance = local_lyrics(job)
        asr = read_json(Path(job["transcription"]))
        # Independent ASR must agree before a supplied text enters alignment.
        limits = job["config"].get("lyrics_match", {})
        metric = error_rate(text, asr["text"], job["language"]) if text else None
        maximum = limits.get("max_error", 0.35)
        adapted["known_text"], adapted["lyrics_provenance"] = reference_text_decision(
            text, provenance, job, metric, maximum
        )
        adapted["acoustic_lyrics"] = acoustic_reference_allowed(job, provenance)
    execute(adapted)
    if job["stage"] == "separate" and job["config"].get("singing") and Path("all_vocals.wav").exists():
        from studio import write_backing

        write_backing()
    data = read_json(Path("result.json"))
    if job["stage"] == "transcribe" and job.get("source_sha256"):
        data["recording_sha256"] = job["source_sha256"]
        write_json(Path("result.json"), data)
    if "lyrics_provenance" in adapted:
        data["lyrics_provenance"] = adapted["lyrics_provenance"]
        write_json(Path("result.json"), data)
    return data


def assemble(job):
    from krk_lab.pipeline import STAGES

    metrics = {}
    prediction = {
        "schema": PREDICTION_SCHEMA,
        "kind": "prediction",
        "track_id": job["track_id"],
        "version": job["config"]["version"],
        "duration": job["duration"],
        "time_base": "recording-start-seconds",
        "words": [],
        "lyrics_lines": [],
        "alignment": None,
        "melody": [],
        "melody_events": [],
        "reading": [],
    }
    for stage in STAGES:
        record = job["stage_results"][stage]
        path = Path(record["path"])
        if digest(path) != record["sha256"]:
            raise ValueError("An artifact changed before publication")
        data = read_json(path)
        validate_prediction(data, job["duration"])
        metrics.update(data.get("metrics", {}))
        for field in (
            "words",
            "lyrics_lines",
            "alignment",
            "melody",
            "melody_events",
            "reading",
            "lyrics_text",
            "chart_diagnostics",
        ):
            if field in data:
                prediction[field] = data[field]
        if "lyrics_provenance" in data:
            prediction["lyrics_provenance"] = data["lyrics_provenance"]
    validate_prediction(prediction, job["duration"])
    decision = gate(metrics, job["config"]["filters"])
    # Structural coverage and model confidence do not prove musical accuracy.
    quality = {"schema": "krk.quality/v1"}
    required = {
        "text": ("cer", "Texto sem medição independente de precisão."),
        "alignment": ("timing_p95_seconds", "Tempos sem medição independente de erro."),
        "reading": ("reading_cer", "Leitura sem medição independente de precisão."),
        "melody": ("melody_median_cents", "Melodia sem medição independente de erro."),
    }
    filters = job["config"]["filters"]
    for dimension, (metric, reason) in required.items():
        if dimension == "reading" and job.get("language") != "ja":
            quality[dimension] = {"status": "not-applicable", "reasons": []}
            continue
        bounds = filters.get("limits", {}).get(metric)
        check = gate(metrics, {**filters, "limits": {metric: bounds} if bounds else {}})
        status = {"approved": "passed", "rejected": "failed", "inconclusive": "unverified"}[
            check["decision"]
        ]
        quality[dimension] = {
            "status": status,
            "reasons": check["reasons"]
            if status == "failed"
            else [reason]
            if status == "unverified"
            else [],
        }
    if decision["decision"] == "approved" and any(
        quality[name]["status"] == "unverified" for name in required
    ):
        decision = {
            **decision,
            "decision": "inconclusive",
            "reasons": [reason for name in required for reason in quality[name]["reasons"]],
        }
    if not prediction["words"] or not any(f["f0"] is not None for f in prediction["melody"]):
        decision = {"decision": "rejected", "reasons": ["Texto ou referência melódica ausente."]}
    if job["config"].get("singing"):
        reasons = []
        if metrics.get("aligned_lines", 0) < metrics.get("total_lines", 1) or metrics.get(
            "partial_lines"
        ):
            reasons.append("A letra tem trechos sem alinhamento completo.")
        if (
            metrics.get("unresolved_gaps", metrics.get("lead_gaps", 1))
            or metrics.get("rejected_fragments", 0)
            or metrics.get("lead_coverage", 0) < 0.8
            or metrics.get("notes") != metrics.get("supported_notes")
        ):
            reasons.append("A melodia contém lacunas, fragmentos sem confirmação ou notas em revisão.")
        if prediction.get("lyrics_provenance", {}).get("manifest", {}).get("authorized") is False:
            reasons.append("Letra experimental restrita ao ensaio local.")
        if reasons and decision["decision"] != "rejected":
            decision = {"decision": "inconclusive", "reasons": reasons}
        practice = bool(
            metrics.get("supported_notes")
            and prediction["words"]
            and decision["decision"] == "inconclusive"
        )
        prediction["practice"] = practice
        decision["practice"] = practice
    prediction.update(decision=decision["decision"], metrics=metrics, quality=quality)
    write_json(Path("prediction.json"), prediction)
    return {**decision, "metrics": metrics, "quality": quality, "prediction": "prediction.json"}
