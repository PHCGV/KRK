"""Desktop preparation. Each stage is executed by the existing isolated supervisor."""

import os
import shutil
from pathlib import Path

from krk_lab.storage import contained, digest, read_json


def reference(job, kind):
    from reference_files import parse_caption_text, parse_reference

    for ref in reversed(job.get("references") or []):
        if ref["kind"] != kind or ref.get("removed"):
            continue
        path = contained(Path(job["reference_root"]), ref["file"])
        if ref["source_sha256"] != job["source_sha256"] or digest(path) != ref["sha256"]:
            raise ValueError("A referência foi alterada ou pertence a outra gravação.")
        if kind == "lyrics" and path.suffix == ".txt":
            return {"text": path.read_text(encoding="utf-8-sig")}, ref
        if path.suffix == ".vtt":
            offset = float(ref.get("offset") or 0)
            data = parse_caption_text(
                path.read_text(encoding="utf-8-sig"), ".vtt", job["duration"] - offset
            )
            for row in data["lines"]:
                for cue in (row, *row.get("tokens", [])):
                    if cue.get("start") is not None:
                        cue["start"] += offset
                        cue["end"] += offset
            return data, ref
        return parse_reference(
            path,
            job["duration"],
            offset=float(ref.get("offset") or 0),
            midi_track=int(ref["midi_track"]) if ref.get("midi_track") else None,
            ultrastar_voice=int(ref["ultrastar_voice"]) if ref.get("ultrastar_voice") else None,
        ), ref
    return {}, {}


def lyrics(job):
    from preparation import local_lyrics

    data, ref = reference(job, "lyrics")
    if ref:
        return data, {"provider": "file", "manifest": ref, "status": "confirmed-input"}
    official = Path(job["lyrics_root"]) / (job["source_sha256"] + ".official.json")
    if official.exists():
        record = read_json(official)
        if record["source_sha256"] != job["source_sha256"] or not record["authorization"]:
            raise ValueError("Legenda oficial incompatível.")
        return {
            "text": record["text"],
            "lines": [
                {"surface": l["text"], "start": l["start"], "end": l["end"]} for l in record["cues"]
            ],
        }, {"provider": "official", "status": "confirmed-input", "source": record["source"]}
    text, source = local_lyrics(job)
    manifest = source.get("manifest", {})
    if (
        text
        and manifest.get("source_sha256") == job["source_sha256"]
        and (
            manifest.get("authorized")
            or job["source_sha256"] in job["config"]["singing"].get("experimental_text", [])
            or (job["config"].get("online_lyrics") and manifest.get("provider") == "genius")
        )
    ):
        return {"text": text}, source
    return {}, {"provider": "local-asr"}


def align_stage(job):
    from singing_ctc import synchronize

    data, source = lyrics(job)
    asr = read_json(Path(job["transcription"]))
    lang = job["language"]
    duration = job["duration"]
    primary = None
    if not data and job["config"].get("online_lyrics") and job.get("title"):
        import json
        from online_text import resolve
        from singing_ctc import emissions
        def infer():
            nonlocal primary
            config = job["config"]
            model = Path(config["singing"]["mms"]) if lang == "ja" else Path(config["model_root"]) / config["models"]["alignment"][lang]
            other = Path(job["separation"]).parent / "all_vocals.wav"
            primary = (*emissions(other if other.exists() else job["audio"], model, config["threads"]),
                       json.loads((model / "vocab.json").read_text()))
            return primary
        data, source = resolve(job, asr, infer)
    if data.get("lines"):
        rows = data["lines"]
        for n, r in enumerate(rows):
            for token in r.get("tokens", []):
                token.setdefault(
                    "timing_status", "observed" if token.get("start") is not None else "not-timed"
                )
            if not 0 <= r["start"] < r["end"] <= duration + 0.02:
                raise ValueError("Tempo de legenda fora do áudio.")
            r.update(id=f"cue-{n}", ordinal=n, status="aligned", method="confirmed-file")
            r.setdefault("tokens", [])
        origin = "timed-reference"
    else:
        text = data.get("text") or "\n".join(seg["text"].strip() for seg in asr["segments"])
        lines = [s for s in text.splitlines() if s.strip()]
        if not lines or len(text) > 100000:
            raise ValueError("Sem letra utilizável. Adicione uma referência da gravação.")
        other = Path(job["separation"]).parent / "all_vocals.wav"
        rows = synchronize(
            other if other.exists() else job["audio"],
            lines,
            lang,
            duration,
            job["config"],
            job["audio"] if other.exists() else None,
            **({"primary":primary} if primary else {}),
        )
        origin = "observed-asr-and-ctc" if not data else "forced-ctc"
    matched = [row for row in rows if row["start"] is not None]
    return {
        "lyrics_lines": rows,
        "lyrics_text": "\n".join(r["surface"] for r in rows),
        "lyrics_provenance": source,
        "words": [{"text": r["surface"], "start": r["start"], "end": r["end"]} for r in matched],
        "alignment": {
            "schema": "krk.timeline/v2",
            "source": origin,
            "algorithm_version": "studio-ctc-2",
            "synthetic_timing": False,
        },
        "metrics": {
            "aligned_lines": len(matched),
            "total_lines": len(rows),
            "alignment_coverage": len(matched) / len(rows),
            "partial_lines": sum("partial" in r["method"] for r in matched),
        },
    }


def melody_stage(job):
    from krk_lab.melody import validate_events
    from singing_notes import Transcriber, make_chart

    config = job["config"]
    duration = job["duration"]
    separation = read_json(Path(job["separation"]))
    roles = [
        {
            "start": r["start_sample"] / 44100,
            "end": r["end_sample"] / 44100,
            "role": "probable-lead" if r["decision"] in ("replace-lead", "keep-clean") else r["decision"],
        }
        for r in separation.get("vocal_phrases", {}).get("phrases", [])
    ]
    if not roles:
        # Empty role evidence cannot authorize scoring of instrumental harmonics.
        roles = [{"start": 0, "end": duration, "role": "unknown"}]
    model = Transcriber(config["singing"]["game"], config["threads"], config["singing"].get("seed", 2026))
    notes, frames = model.transcribe(job["audio"], job["language"], duration)
    chart, ref = reference(job, "melody")
    events, issues = make_chart(notes, frames, duration, roles, chart.get("note_events"))
    other = Path(job["separation"]).parent / "all_vocals.wav"
    alternate = []
    alternate_support = []
    if not chart and other.exists():
        candidates, alternate = model.transcribe(other, job["language"], duration)
        additional, _ = make_chart(candidates, alternate, duration, roles)
        # Secondary estimates may repair uncertain notes but never displace supported ones.
        for candidate in additional:
            if candidate["eligibility"] != "eligible":
                continue
            alternate_support.append(
                (candidate["start"], candidate["end"], candidate["pitch_midi_float"])
            )
            overlap = [
                e for e in events if e["start"] < candidate["end"] and e["end"] > candidate["start"]
            ]
            if any(e["eligibility"] == "eligible" for e in overlap):
                continue
            for old in overlap:
                events.remove(old)
            candidate["id"] = "retry-" + candidate["id"]
            candidate["method"] = "game-all-vocals"
            events.append(candidate)
        events.sort(key=lambda e: e["start"])
    witness = []
    repetitions = []
    review = []
    breaks = []
    cuts = []
    recoveries = []
    unpitched = []
    source = ref.get("source", "GAME + SwiftF0 + periodicidade")
    if not chart:
        from krk_lab.worker import audio_array
        from singing_notes import repair_contours

        signal = audio_array(job["audio"])
        repair_contours(events, frames, roles, signal, duration)
        if directory := config["singing"].get("rmvpe"):
            from consensus import describe_gaps, reconcile, repeat_support
            from krk_lab.rmvpe import PitchDetector

            witness = PitchDetector(directory, config["threads"]).detect(signal)
            repetitions = repeat_support(events, frames, witness, signal)
            proposals = [(r["start"], r["end"], r["midi"]) for r in repetitions]
            events = reconcile(
                events, notes + alternate_support + proposals, frames, duration, roles, witness
            )
            from acoustic_review import review_breaks, review_chart

            events, review = review_chart(events, frames, witness, signal, roles, duration, alternate)
            backing = other.with_name("instrumental.wav")
            from voicing import (
                classify_breaks,
                filter_targets,
                scored_reviews,
                vocal_activity,
            )

            accompaniment = audio_array(backing) if backing.is_file() else None
            if accompaniment is not None:
                events, breaks = review_breaks(events, signal, accompaniment, roles, duration, alternate)
            activity = vocal_activity(signal, witness)
            events, cuts = filter_targets(
                events, frames, witness, signal, activity, duration, accompaniment, roles, review + breaks, recoveries=recoveries
            )
            review = scored_reviews(review, events)
            breaks = scored_reviews(breaks, events)
            source += " + RMVPE + análise acústica + Silero VAD + presença vocal independente"
    phrase_review = []
    hybrid_review = {}
    if not chart and config.get("version") in ("studio-2.16", "studio-2.17", "studio-3.0"):
        from phrase import reconstruct, recover, gaps_for

        rows = read_json(Path(job["alignment"]))["lyrics_lines"]
        regions = [(r["start"], r["end"]) for r in roles if r["role"] == "probable-lead"]
        events, phrase_review = recover(events, gaps_for(events, regions), rows, frames, witness)
        if config["version"] in ("studio-2.17", "studio-3.0"):
            from singable import build_bars
            events, hybrid_review = build_bars(events, signal, rows, frames, witness)
            source += " + reconstrução híbrida v3"
        else:
            events = reconstruct(events, signal, rows)
            source += " + reconstrução por frase v2"
    if not chart and config.get("version") == "studio-2.15":
        from discrete import reconstruct
        events = reconstruct(events, signal, read_json(Path(job["alignment"]))["lyrics_lines"])
        source += " + semitons e técnicas v1"
    validate_events(events, duration)
    accepted = [e for e in events if e["eligibility"] == "eligible"]
    seconds = sum(e["end"] - e["start"] for e in accepted)
    lead = [r for r in roles if r["role"] == "probable-lead"]
    total = sum(r["end"] - r["start"] for r in lead)
    gaps = []
    for r in lead:
        pos = r["start"]
        for note in accepted:
            if note["end"] <= pos or note["start"] >= r["end"]:
                continue
            if note["start"] - pos >= 0.25:
                gaps.append([pos, note["start"]])
            pos = max(pos, note["end"])
        if r["end"] - pos >= 0.25:
            gaps.append([pos, r["end"]])
    if witness and breaks:
        unpitched = classify_breaks(gaps, breaks, frames, witness, alternate, activity)
    rows = read_json(Path(job["alignment"]))["lyrics_lines"]
    transitions = []
    if not chart and config.get("version") in ("studio-2.17", "studio-3.0") and gaps and witness and other.exists():
        from transitions import review_transitions

        transitions = review_transitions(
            gaps, events, rows, frames, witness, signal, audio_array(other), unpitched
        )
    for e in events:
        e["line_ids"] = [
            r["id"]
            for r in rows
            if r["start"] is not None and r["end"] > e["start"] and r["start"] < e["end"]
        ]
    return {
        "melody": frames,
        "melody_events": events,
        "chart_diagnostics": {
            "schema": "krk.chart/v2",
            "source": source,
            "repeat_evidence": repetitions,
            "acoustic_review": review,
            "break_review": breaks,
            "voice_review": cuts,
            "recovered_intervals": recoveries,
            "unpitched_breaks": unpitched,
            "transitions": transitions,
            "gap_evidence": describe_gaps(gaps, frames, witness) if witness else [],
            "primary_conflicts": issues,
            "lead_gaps": gaps,
            "phrase_review": phrase_review,
            "hybrid_review": hybrid_review,
        },
        "metrics": {
            "notes": len(events),
            "supported_notes": len(accepted),
            "rejected_fragments": sum(r["reason"] == "unsupported-fragment" for r in review),
            "supported_seconds": seconds,
            "lead_seconds": total,
            "lead_coverage": seconds / total if total else 0,
            "lead_gaps": len(gaps),
            "unpitched_breaks": len(unpitched),
            "transitions": len(transitions),
            "unresolved_gaps": len(gaps) - len(unpitched) - len(transitions),
            "excluded_notes": sum(e["eligibility"] == "excluded" for e in events),
            "unvoiced_seconds": sum(r["end"] - r["start"] for r in cuts if r["reason"] == "unvoiced"),
        },
    }


def prepare(job):
    os.environ.update(
        HF_HUB_OFFLINE="1",
        TRANSFORMERS_OFFLINE="1",
        HF_HUB_DISABLE_TELEMETRY="1",
        OMP_NUM_THREADS=str(job["config"]["threads"]),
    )
    stage = job["stage"]
    config = job["config"]["singing"]
    if stage == "separate":
        saved = config.get("stems", {}).get(job["source_sha256"])
        if not saved:
            return None
        for name, source in saved["files"].items():
            path = Path(source["path"])
            if digest(path) != source["sha256"]:
                raise ValueError("A pista de áudio preservada mudou.")
            shutil.copyfile(path, name + ".wav")
        write_backing()
        return {"vocal_phrases": saved["vocal_phrases"], "method": "preserved-separation"}
    if stage == "transcribe" and job.get("language") and lyrics(job)[0]:
        return {"segments": [], "text": "", "detected_language": job["language"], "method": "known-text"}
    if stage == "align":
        return align_stage(job)
    if stage == "melody":
        return melody_stage(job)
    if stage == "reading":
        import pykakasi
        from singing_ctc import units

        rows = read_json(Path(job["alignment"]))["lyrics_lines"]
        reading = []
        if job["language"] == "ja":
            converter = pykakasi.kakasi()
            for row in rows:
                if not row.get("tokens"):
                    row["tokens"] = [
                        {
                            "surface": s,
                            "reading": r,
                            "start": None,
                            "end": None,
                            "timing_status": "not-timed",
                        }
                        for s, r, _ in units(row["surface"], "ja", converter)
                    ]
                for t in row["tokens"]:
                    if t.get("reading") and t.get("start") is not None:
                        reading.append(
                            {
                                "text": t["surface"],
                                "reading": t["reading"],
                                "start": t["start"],
                                "end": t["end"],
                            }
                        )
        return {"reading": reading, "lyrics_lines": rows}
    return None


def write_backing():
    import numpy as np
    import soundfile as sf

    with sf.SoundFile("all_vocals.wav") as source, sf.SoundFile("vocals.wav") as lead:
        if (len(source), source.samplerate, source.channels) != (
            len(lead),
            lead.samplerate,
            lead.channels,
        ):
            raise ValueError("Duração ou formato das pistas incompatível.")
        with sf.SoundFile(
            "backing.wav", "w", source.samplerate, source.channels, subtype="PCM_24"
        ) as out:
            for block in source.blocks(44100, dtype="float32"):
                out.write(np.clip(block - lead.read(len(block), dtype="float32"), -1, 1))
