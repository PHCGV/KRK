"""Metadata-only search. Timings from a cover are never copied into the recording."""

import json
import re
import unicodedata
from difflib import SequenceMatcher
from http.client import HTTPException
from urllib.parse import quote, urlencode
from urllib.request import Request, build_opener

from lyrics import _NoRedirect


def query_title(title):
    name = unicodedata.normalize("NFKC", title)
    cleaned = re.sub(
        r"【[^】]+】|[\[(](?:[^\])]*?(?:cover|official|feat\.|歌ってみた|MV))[^\])]*[\])]|歌ってみた|歌いました|\s+feat\..*$",
        "",
        name,
        flags=re.IGNORECASE,
    )
    return (cleaned.strip() or name)[:180]


def search(title):
    url = "https://lrclib.net/api/search?" + urlencode(
        {"track_name": query_title(title)}
    )
    req = Request(
        url, headers={"User-Agent": "KRK-Studio/3.0", "Accept": "application/json"}
    )
    with build_opener(_NoRedirect()).open(req, timeout=6) as reply:
        data = reply.read(2_000_001)
    if len(data) > 2_000_000:
        raise ValueError("Resposta muito grande")
    hits = json.loads(data)
    if not isinstance(hits, list):
        raise ValueError("Resposta inválida")
    return hits


def secondary(title, artist):
    if not artist.strip():
        return []
    song = query_title(title)
    parts = [artist.strip(), song]
    if any(x in ("", ".", "..") for x in parts):
        return []
    url = "https://api.lyrics.ovh/v1/" + "/".join(quote(x, safe="") for x in parts)
    req = Request(
        url, headers={"User-Agent": "KRK-Studio/3.0", "Accept": "application/json"}
    )
    with build_opener(_NoRedirect()).open(req, timeout=6) as response:
        data = response.read(2_000_001)
    if len(data) > 2_000_000:
        raise ValueError("Resposta muito grande")
    value = json.loads(data)
    if not isinstance(value, dict) or not isinstance(value.get("lyrics"), str):
        return []
    return [
        {
            "id": 1,
            "trackName": song,
            "artistName": artist,
            "plainLyrics": value["lyrics"],
            "_ovh": url,
        }
    ]


def normalized(text, language):
    text = unicodedata.normalize("NFKC", text).casefold()
    if language == "ja":
        import pykakasi

        text = "".join(p["hira"] for p in pykakasi.kakasi().convert(text))
    return "".join(c for c in text if c.isalnum())


def similarity(a, b):
    return SequenceMatcher(None, a, b, autojunk=False).ratio()


def candidates(entries, title, duration, language):
    name = normalized(query_title(title), language)
    out = []
    for hit in entries[:40]:
        if (
            not isinstance(hit, dict)
            or hit.get("instrumental")
            or type(hit.get("id")) is not int
            or hit["id"] <= 0
        ):
            continue
        text = hit.get("plainLyrics")
        if not text and isinstance(hit.get("syncedLyrics"), str):
            text = re.sub(r"\[[^\]\n]*\]", "", hit["syncedLyrics"])
        if (
            not isinstance(text, str)
            or not 8 <= len(text) <= 6000
            or not isinstance(hit.get("trackName"), str)
        ):
            continue
        lines = [l.strip() for l in text.splitlines() if l.strip()]
        if not lines or len(lines) > 400 or max(map(len, lines)) > 320:
            continue
        track = query_title(hit["trackName"].split("／")[0])
        match = similarity(name, normalized(track, language))
        if match < 0.65:
            continue
        seconds = hit.get("duration")
        if type(seconds) not in (int, float) or not 0 < seconds < 86400:
            seconds = 0
        out.append(
            {
                "id": hit["id"],
                "provider": "lyrics.ovh" if "_ovh" in hit else "lrclib",
                "source": hit.get("_ovh", f"https://lrclib.net/api/get/{hit['id']}"),
                "artist": str(hit.get("artistName") or "")[:120],
                "text": "\n".join(lines),
                "duration": seconds,
                "titleMatch": match,
                "timing": max(0, 1 - abs(seconds - duration) / max(duration * 0.15, 1)),
            }
        )
    unique = []
    for row in sorted(out, key=lambda a: -(a["titleMatch"] + 0.1 * a["timing"])):
        row["key"] = normalized(row["text"], language)
        if len(row["key"]) < 6 or any(row["key"] == r["key"] for r in unique):
            continue
        unique.append(row)
        if len(unique) >= 6:
            break
    return unique


def choose(ranked):
    if not ranked:
        return "unavailable"
    if ranked[0]["score"] < 0.60:
        return "unverified"
    if ranked[0]["score"] >= 0.90 and (
        len(ranked) == 1 or ranked[0]["score"] - ranked[1]["score"] >= 0.10 - 1e-9
    ):
        return "matched"
    return "review"


def resolve(job, asr, infer):
    from singing_ctc import align

    title, lang, duration = job["title"], job["language"], job["duration"]
    choice = job.get("lyrics_provider", "auto")
    if choice == "local":
        return {}, {"provider": "local-asr", "status": "local"}
    entries = []
    errors = []
    for name, fetch in [
        ("lrclib", lambda: search(title)),
        ("lyrics.ovh", lambda: secondary(title, job.get("artist") or "")),
    ]:
        if choice not in ("auto", name):
            continue
        try:
            found = fetch()
            if name == "lrclib":
                found = [
                    {k: v for k, v in h.items() if k != "_ovh"}
                    for h in found
                    if isinstance(h, dict)
                ]
            entries = found[:1] + entries if name == "lyrics.ovh" else found[:39]
        except (ValueError, OSError, HTTPException, RecursionError):
            errors.append(name)
    if not entries and errors:
        return {}, {"provider": "local-asr", "status": "offline"}
    hits = candidates(entries, title, duration, lang)
    ranked = []
    if hits:
        evidence = infer()
        heard = normalized("".join(s["text"] for s in asr["segments"])[:6000], lang)
        for candidate in hits:
            lines = candidate["text"].splitlines()
            if len(candidate["key"]) > duration * 18:
                continue
            try:
                rows = align(*evidence, lines, lang, duration)
            except (RuntimeError, ValueError):
                continue
            timed = [r for r in rows if r["start"] is not None]
            coverage = len(timed) / len(rows)
            strength = sum(min(1, r["confidence"] / 0.5) for r in timed) / len(rows)
            order = similarity(heard, candidate.pop("key"))
            candidate["coverage"] = round(coverage, 4)
            candidate["score"] = round(
                0.45 * coverage
                + 0.30 * strength
                + 0.15 * order
                + 0.07 * candidate.pop("titleMatch")
                + 0.03 * candidate.pop("timing"),
                4,
            )
            ranked.append(candidate)
    ranked.sort(key=lambda h: -h["score"])
    state = choose(ranked)
    info = {"provider": "local-asr", "status": state, "candidates": ranked}
    if state != "matched":
        return {}, info
    best = ranked[0]
    info.update(
        provider=best["provider"],
        manifest={
            "provider": best["provider"],
            "source": best["source"],
            "authorized": False,
            "source_sha256": job["source_sha256"],
        },
    )
    return {"text": best["text"]}, info
