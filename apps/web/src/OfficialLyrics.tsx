import { useEffect, useState } from 'react';
import { get } from './api';

export interface OfficialLyricsReference {
  source: string;
  text: string;
  cues: { text: string; start: number; end: number; end_inferred: boolean }[];
}

export function useOfficialLyrics(trackId: string | undefined) {
  const [state, setState] = useState<{ trackId: string; lyrics: OfficialLyricsReference | null }>();
  useEffect(() => {
    if (!trackId) return;
    const abort = new AbortController();
    void get<{ lyrics: OfficialLyricsReference | null }>(
      `/api/tracks/${encodeURIComponent(trackId)}/official-lyrics`, abort.signal,
    ).then(({ lyrics }) => {
      if (!abort.signal.aborted) setState({ trackId, lyrics: lyrics ?? null });
    }).catch(() => {
      if (!abort.signal.aborted) setState({ trackId, lyrics: null });
    });
    return () => abort.abort();
  }, [trackId]);
  return state && state.trackId === trackId ? state.lyrics : null;
}

function sourceLink(value: string) {
  try {
    const url = new URL(value);
    return url.protocol === 'https:' && !url.username && !url.password ? url.href : undefined;
  } catch {
    return undefined;
  }
}

export function OfficialLyrics({ lyrics, language, time }: {
  lyrics: OfficialLyricsReference; language: string; time: number;
}) {
  const source = sourceLink(lyrics.source);
  const active = lyrics.cues.filter(cue => cue.start <= time && time < cue.end);
  return <section lang={language} className="lyric-preview" aria-label="Letra oficial importada">
    <span className="eyebrow">Letra oficial importada</span>
    {source && <p><a href={source} target="_blank" rel="noreferrer">Fonte da letra</a></p>}
    {lyrics.cues.length > 0 && (active.length > 0
      ? active.map(cue => <p key={cue.start} className="lyric-line active reference-lyrics-text">{cue.text}</p>)
      : <p className="muted">Sem legenda neste trecho.</p>)}
    <details className="full-lyrics" open={lyrics.cues.length === 0 ? true : undefined}>
      <summary>{lyrics.cues.length > 0 ? 'Ver letra completa' : 'Letra sem marcações de tempo'}</summary>
      <p className="reference-lyrics-text">{lyrics.text}</p>
    </details>
  </section>;
}
