# Ado — “MIRROR” Japanese lyrics provenance

Research date: 2026-09-10

## Finding

The most usable Japanese lyric reference found is the Uta-Net page for the
exact Ado recording: [Ado — MIRROR (歌ネット)](https://www.uta-net.com/song/355040/).
It identifies the artist as Ado, credits lyrics and composition to なとり, and
lists the release date as 2024-05-31. The page displays the Japanese lyric
text, but no lyric text is reproduced in this repository.

Uta-Net is a licensed lyrics display service, not an open data source. Its
[terms of use](https://www.uta-net.com/info/kiyaku.html) say that lyrics are
streamed under permissions from JASRAC and NexTone (and other copyright
management organizations), prohibit unauthorized copying, editing, uploading,
display, transmission, distribution, sale, and scraping, and state that lyric
copyright belongs to record companies, artists, and other rights holders. The
[Uta-Net content guide](https://www.uta-net.com/info/contents_info.html) also
says its lyrics are streamed and cannot be downloaded. The
page footer shows JASRAC authorization `6728036001Y38026` and NexTone
`ID000000277`; the terms page prints NexTone `ID000002277`, so the two displayed
NexTone identifiers should not be treated as interchangeable without asking
Uta-Net to clarify.

**Use decision:** Uta-Net is suitable as a provenance link or for a user to
view interactively. It is not permission to scrape, copy, cache, re-host, or
ship the full lyrics in KRK. A production lyrics provider needs a written/API
agreement covering local storage and display, or an authorized text supplied
by the rights holder. Keep `authorized` false until that permission exists.

## Official identity/version sources

- [Universal Music Japan — MIRROR digital release](https://www.universal-music.co.jp/ado/products/uv1as-01474/): official catalog entry for Ado’s digital single; label Virgin Music (JPN), released 2024-05-31.
- [Universal Music Japan — release announcement](https://www.universal-music.co.jp/ado/news/2024-05-17/): confirms that “MIRROR” was written/provided by なとり, announced the 2024-05-31 release, and says it was also included on the album *残夢*. It does not publish the full lyrics.
- [Ado official YouTube MV](https://www.youtube.com/watch?v=zsBBWBEZkFQ): official artist-channel audiovisual reference. The search metadata credits “Lyric, Music & Arrangement” to なとり; treat it as the recording/version check, not as a text-licensing grant.

## Genius check

No Genius result appeared for exact-domain searches for `Ado MIRROR` on the
research date. Direct fetch attempts were blocked by the browsing environment
(non-retryable open errors) for the following candidate/search/API URLs:

- `https://genius.com/search?q=Ado%20MIRROR`
- `https://genius.com/Ado-mirror-lyrics` (candidate slug; existence not confirmed)
- `https://genius.com/api/search/multi?q=Ado%20MIRROR`
- `https://api.genius.com/search?q=Ado%20MIRROR`

The [official Genius API documentation](https://docs.genius.com/) and
[Genius terms](https://genius.com/static/terms) were also not fetchable from
this environment. Therefore there is no verified Genius page ID, metadata
payload, or API response to use as provenance. Do not claim that the candidate
slug exists or fall back to HTML scraping until Genius access and applicable
terms are independently confirmed.

## Consequence for KRK

For this track, store the Universal release URL as the authoritative
recording identity and the Uta-Net URL as a licensed, user-viewable lyric
reference. Do not automatically ingest Uta-Net text under its current terms;
use an authorized local lyric file or local transcription path if no provider
agreement is available. If a future Genius response is obtained through an
authorized client, still verify the exact recording and rights to store/display
the text before marking the lyric as authorized.

## Local experimental run (2026-09-10)

The product-side provider fetched the user-supplied Genius URL successfully and
stored a hash-keyed text manifest for the exact MIRROR original. The manifest
records provider `genius`, the recording SHA-256, `authorized: false`, and the
personal-use/rights-pending condition; the full text is kept only in the ignored
local data directory and is not included in this report. The first preparation
attempt rejected the text because ASR disagreement was treated as incompatibility.
That policy was corrected: an exact recording hash now allows experimental
alignment while exposing `candidate-mismatch` and keeping publication
inconclusive. This is an implementation result, not a rights or accuracy claim.
