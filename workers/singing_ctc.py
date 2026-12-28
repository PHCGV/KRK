"""Offline, evidence-preserving CTC alignment on the recording clock."""

from pathlib import Path
import json
import re
import unicodedata
from functools import lru_cache


@lru_cache(maxsize=1)
def lexicon():
    import cmudict

    return cmudict.dict()


@lru_cache(maxsize=2)
def syllables(lang):
    import pyphen

    return pyphen.Pyphen(lang="en_US" if lang == "en" else "pt_BR")


def phonetics(word):
    forms = lexicon().get(word.lower())
    if not forms:
        return word
    vowels = dict(
        aa="a",
        ae="a",
        ah="a",
        ao="o",
        aw="au",
        ay="ai",
        eh="e",
        er="a",
        ey="ei",
        ih="i",
        iy="i",
        ow="o",
        oy="oi",
        uh="u",
        uw="u",
        th="s",
        dh="z",
        ng="n",
        hh="h",
        l="r",
    )
    return "".join(vowels.get(x, x) for x in (phone.lower().rstrip("012") for phone in forms[0]))


def emissions(audio, folder, threads=2):
    import numpy as np
    import torch
    from transformers import Wav2Vec2ForCTC
    from krk_lab.worker import audio_array

    torch.set_num_threads(threads)
    signal = audio_array(audio)
    model = Wav2Vec2ForCTC.from_pretrained(str(folder), local_files_only=True, weights_only=True).eval()
    # 20 ms steps, 400 sample receptive field. Keep only centers of overlapping chunks.
    pieces = []
    with torch.inference_mode():
        for start in range(0, len(signal) - 399, 16000 * 16):
            left = max(0, start - 32000)
            window = signal[left : start + 16000 * 18]
            normalized = (window - window.mean()) / np.sqrt(window.var() + 1e-7)
            logits = model(torch.from_numpy(normalized)[None]).logits[0]
            skip = (start - left) // 320
            pieces.append(logits[skip : skip + 800].log_softmax(-1).numpy())
    return np.concatenate(pieces), model.config.pad_token_id


def units(surface, language, converter):
    """Retain the exact written form, including untimed punctuation and whitespace."""
    for part in re.findall(r"[ぁ-ヿ一-鿿々]+|[^\W_]+(?:[’\x27][^\W_]+)*|.", surface):
        if language == "ja" and re.search("[ぁ-ヿ一-鿿々]", part):
            words = converter.convert(part)
            if "".join(w["orig"] for w in words) == part:
                for word in words:
                    orig = word["orig"]
                    if re.search("[一-鿿々]", orig):
                        yield orig, word["hira"], word["hepburn"]
                    else:
                        for mora in re.findall(r".[ゃゅょぁぃぅぇぉャュョァィゥェォ]?", orig):
                            yield mora, None, "".join(w["hepburn"] for w in converter.convert(mora))
                continue
        if language == "ja" and part.isascii() and part.isalpha():
            yield part, None, phonetics(part)
        elif language in ("pt", "en") and part.isalpha():
            for unit in syllables(language).inserted(part).split("-"):
                yield unit, None, unit.lower()
        else:
            yield part, None, unicodedata.normalize("NFKC", part).lower()


def align(logp, blank, vocab, surfaces, language, duration):
    import numpy as np
    import torch
    from torchaudio.functional import forced_align, merge_tokens
    import pykakasi

    converter = pykakasi.kakasi() if language == "ja" else None
    labels, rows = [], []
    for n, surface in enumerate(surfaces):
        row = dict(
            id=f"ctc-{n}",
            ordinal=n,
            surface=surface,
            tokens=[],
            status="unmatched",
            start=None,
            end=None,
            method="singing-ctc-v1",
        )
        rows.append(row)
        for text, ruby, pronunciation in units(surface, language, converter):
            token = dict(surface=text, reading=ruby, start=None, end=None, timing_status="not-timed")
            row["tokens"].append(token)
            codes = [vocab.get(c, vocab.get(c.upper())) for c in pronunciation if c.isalpha()]
            codes = [c for c in codes if c is not None and c != blank]
            if not codes:
                continue
            if (
                labels
                and "|" in vocab
                and vocab["|"] != blank
                and (
                    len(row["tokens"]) == 1
                    or (language != "ja" and row["tokens"][-2]["surface"].isspace())
                )
            ):
                labels.append(vocab["|"])
            token["_span"] = (len(labels), len(labels) + len(codes))
            labels.extend(codes)
    if not labels or len(labels) + sum(a == b for a, b in zip(labels, labels[1:])) > len(logp):
        raise ValueError("Texto incompatível com a duração ou o idioma do áudio.")
    # Use only local acoustic evidence. A forced position alone is never a match.
    path, scores = forced_align(
        torch.from_numpy(logp)[None], torch.tensor([labels], dtype=torch.int32), blank=blank
    )
    spans = merge_tokens(path[0], scores[0], blank=blank)
    if len(spans) != len(labels):
        raise ValueError("O alinhador perdeu símbolos da letra.")
    for row in rows:
        hits, total, strengths, peaks = [], 0, [], []
        for token in row["tokens"]:
            if "_span" not in token:
                continue
            a, b = token.pop("_span")
            total += b - a
            # Locate peaks rather than treating blank runs as sung characters.
            found = []
            for span in spans[a:b]:
                p = float(np.exp(logp[span.start : span.end, span.token].max()))
                strengths.append(p)
                if p >= 0.45:
                    peaks.append((span.start * 0.02, min(duration, span.end * 0.02)))
                if p >= 0.16:
                    found.append((span.start * 0.02, min(duration, span.end * 0.02)))
            token["timing_status"] = "unmatched"
            if (
                found
                and len(found) >= (b - a) * 0.35
                and found[-1][1] - found[0][0] < max(2, (b - a) * 0.45)
            ):
                token.update(start=found[0][0], end=found[-1][1], timing_status="observed")
                hits.extend(found)
        row["confidence"] = float(np.mean(strengths)) if strengths else 0
        if hits and len(hits) >= total * 0.4 and hits[-1][1] - hits[0][0] <= max(4, total * 0.48):
            row.update(start=hits[0][0], end=hits[-1][1], status="aligned")
        elif len(peaks) >= 2 and 0.14 <= peaks[-1][1] - peaks[0][0] <= max(2, total * 0.26):
            row.update(start=peaks[0][0], end=peaks[-1][1], status="aligned", method="ctc-partial")
            for token in row["tokens"]:
                token.update(start=None, end=None, timing_status="ambiguous")
        else:
            for token in row["tokens"]:
                token.update(start=None, end=None, timing_status="unmatched")
    return rows


def recover(rows, posterior, blank, vocab, duration, language):
    """Retry consecutive gaps bounded by two observed anchors, with a second model or stem."""
    i = 0
    while i < len(rows):
        if rows[i]["start"] is not None:
            i += 1
            continue
        first = i
        while i < len(rows) and rows[i]["start"] is None:
            i += 1
        lo = round((rows[first - 1]["end"] if first else 0) * 50)
        hi = round((rows[i]["start"] if i < len(rows) else duration) * 50)
        texts = [r["surface"] for r in rows[first:i]]
        if hi - lo < 4 or language == "en" and any(not re.search("[A-Za-z]", s) for s in texts):
            continue
        try:
            found = align(posterior[lo:hi], blank, vocab, texts, language, (hi - lo) / 50)
        except ValueError:
            continue
        for index, candidate in enumerate(found, first):
            if candidate["start"] is None:
                continue
            for obj in [candidate, *candidate["tokens"]]:
                if obj["start"] is not None:
                    obj["start"] += lo / 50
                    obj["end"] = min(duration, obj["end"] + lo / 50)
            candidate.update(
                id=rows[index]["id"],
                ordinal=index,
                method=f"ctc-retry-{language}" + ("-partial" if "partial" in candidate["method"] else ""),
            )
            rows[index] = candidate


def recover_tokens(rows, alternate, duration):
    """Accept a fuller lead-vocal row only if its observed anchors agree."""
    for i, (row, other) in enumerate(zip(rows, alternate, strict=True)):
        if row["start"] is None or other["start"] is None or row["surface"] != other["surface"]:
            continue
        if len(row["tokens"]) != len(other["tokens"]):
            continue
        pairs = list(zip(row["tokens"], other["tokens"]))
        anchors = [(a, b) for a, b in pairs if a["start"] is not None]
        if len(anchors) < 3 or any(a["surface"] != b["surface"] for a, b in pairs):
            continue
        if any(b["start"] is None or abs(a["start"] - b["start"]) > .101 for a, b in anchors):
            continue
        if not any(a["start"] is None and b["start"] is not None for a, b in pairs):
            continue
        lo = next((r["end"] for r in reversed(rows[:i]) if r["end"] is not None), 0)
        hi = next((r["start"] for r in rows[i+1:] if r["start"] is not None), duration)
        if lo <= other["start"] < other["end"] <= hi and other["confidence"] >= .95 * row["confidence"]:
            rows[i] = dict(other, method="ctc-lead-anchors")


def synchronize(audio, surfaces, language, duration, config, second=None, primary=None):
    root = Path(config["model_root"])

    def infer(path, lang):
        directory = (
            Path(config["singing"]["mms"]) if lang == "ja" else root / config["models"]["alignment"][lang]
        )
        return (
            *emissions(path, directory, config["threads"]),
            json.loads((directory / "vocab.json").read_text()),
        )

    rows = align(*(primary or infer(audio, language)), surfaces, language, duration)
    if language == "ja" and any(r["start"] is None and re.search("[a-zA-Z]", r["surface"]) for r in rows):
        recover(rows, *infer(audio, "en"), duration, "en")
    refine = config.get("version") in ("studio-2.15", "studio-2.16", "studio-2.17", "studio-3.0") and any(
        t["timing_status"] == "unmatched" for r in rows for t in r["tokens"]
    )
    if second and (refine or any(r["start"] is None for r in rows)):
        alternate = infer(second, language)
        if refine:
            recover_tokens(rows, align(*alternate, surfaces, language, duration), duration)
        if any(r["start"] is None for r in rows):
            recover(rows, *alternate, duration, language)
    from krk_lab.worker import audio_array

    match_refrains(rows, audio_array(audio), duration)
    return rows


def vocal_spectra(signal, hop):
    """Unit-normalized log spectra of 40 ms vocal windows for repetition checks."""
    import numpy as np

    windows = np.lib.stride_tricks.sliding_window_view(signal, 640)[::hop]
    features = []
    for start in range(0, len(windows), 1500):
        power = np.abs(np.fft.rfft(windows[start : start + 1500] * np.hanning(640)))[:, 2:202]
        features.append(np.log1p(3 * power.reshape(-1, 100, 2).sum(axis=-1)))
    spec = np.concatenate(features)
    spec -= spec.mean(axis=0)
    spec /= np.maximum(1e-7, np.linalg.norm(spec, axis=1, keepdims=True))
    return spec


def match_refrains(rows, signal, duration):
    """Locate weak repetitions by comparing spectra on this recording only.

    Templates come exclusively from earlier alignment passes. Avoid propagation
    of our own matches, overlapping occurrences and searches across the song.
    """
    import numpy as np

    if len(signal) < 640:
        return
    sources = {}
    for r in rows:
        if r["start"] is not None and r["end"] - r["start"] >= 0.42 and r.get("confidence", 0) >= 0.18:
            sources.setdefault(r["surface"], []).append(r)
    if not sources:
        return
    spec = vocal_spectra(signal, 320)
    for i, r in enumerate(rows):
        if r["start"] is not None and r.get("confidence", 0) >= 0.18 and "partial" not in r["method"]:
            continue
        lo = next((l["end"] for l in reversed(rows[:i]) if l["end"] is not None), 0.0)
        hi = next((l["start"] for l in rows[i + 1 :] if l["start"] is not None), duration)
        if hi - lo > 12 or hi - lo < 0.32:
            continue
        matches = []
        for ref in sorted(sources.get(r["surface"], []), key=lambda s: -s["confidence"])[:12]:
            if ref["end"] > lo and ref["start"] < hi:
                continue
            sample = spec[round(ref["start"] * 50) : round(ref["end"] * 50)]
            left = max(0, round(lo * 50) - 6)
            right = min(len(spec), round(hi * 50) + 6) - len(sample)
            if right <= left:
                continue
            search = np.lib.stride_tricks.sliding_window_view(
                spec[left : right + len(sample)], len(sample), axis=0
            )
            scores = np.einsum("xct,tc->x", search, sample) / len(sample)
            best = int(np.argmax(scores))
            at = (left + best) / 50
            diff = float(scores[best] - np.median(scores))
            matches.append((float(scores[best]), at, diff, ref))
        if not matches:
            continue
        score, at, diff, ref = max(matches, key=lambda m: m[0])
        votes = sum(s >= 0.34 and d >= 0.12 and abs(t - at) <= 0.081 for s, t, d, _ in matches)
        if not (
            (score >= 0.55 and diff >= 0.10)
            or score >= 0.70
            or votes >= 2
            or sum(s >= 0.30 and d >= 0.12 and abs(t - at) <= 0.081 for s, t, d, _ in matches) >= 3
        ):
            continue
        a = max(lo, at)
        b = min(hi, at + ref["end"] - ref["start"])
        if b - a < 0.75 * (ref["end"] - ref["start"]):
            continue
        if r["start"] is not None and (a > r["end"] or b < r["start"]):
            continue
        r.update(
            start=a,
            end=b,
            status="aligned",
            method="refrain-spectrum",
            evidence_ids=[ref["id"]],
            spectral_similarity=score,
        )
        # Keep only times observed on this occurrence, never copy word times.
        for token in r["tokens"]:
            if token["start"] is not None and (token["start"] < a or token["end"] > b):
                token.update(start=None, end=None, timing_status="ambiguous")
