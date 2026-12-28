import { useEffect, useState } from 'react';
import { listProfileResults } from './api';
import type { LocalProfile } from './solo-profiles';
import type { SoloResult } from './solo-results';

const seconds = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 3 });
const score = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 });
const savedAt = new Intl.DateTimeFormat('pt-BR', {
  dateStyle: 'short', timeStyle: 'short', timeZone: 'America/Bahia',
});

export function SoloResultDetails({ result, title }: { result: SoloResult; title?: string }) {
  const segments = result.segments ?? [result.metrics];
  return <>
    <h3>{title || result.track_id}</h3>
    <ol aria-label="Trechos na ordem em que foram cantados">
      {segments.map((metrics, index) => <li key={index}>
        <p>Trecho experimental de {seconds.format(metrics.start_seconds)} s a {seconds.format(metrics.end_seconds)} s</p>
        <dl>
          <dt>Afinação</dt><dd>{score.format(metrics.pitch)}%</dd>
          <dt>Ritmo</dt><dd>{metrics.rhythm === null ? 'Sem medida' : `${score.format(metrics.rhythm)}%`}</dd>
        </dl>
      </li>)}
    </ol>
    <dl>
      <dt>Publicação</dt><dd>{result.publication_id}</dd>
      <dt>Versão da avaliação</dt><dd>{result.scoring_version}</dd>
      <dt>Versão da referência (SHA-256)</dt><dd><code style={{ overflowWrap: 'anywhere' }}>{result.reference_version}</code></dd>
      <dt>Salvo em</dt><dd>{savedAt.format(result.created_at)}</dd>
    </dl>
  </>;
}

type HistoryState = { results: SoloResult[] } | { error: string };

export function SoloHistory({ profile, trackTitle }: {
  profile: LocalProfile; trackTitle: (id: string) => string | undefined;
}) {
  const [state, setState] = useState<HistoryState>();
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const request = new AbortController();
    void listProfileResults(profile.id, request.signal).then(results => {
      if (!request.signal.aborted) setState({ results });
    }).catch(error => {
      if (!request.signal.aborted) setState({ error: error instanceof Error ? error.message :
        'Não foi possível carregar o histórico.' });
    });
    return () => request.abort();
  }, [profile.id, attempt]);

  return <section aria-label="Histórico experimental">
    <h2>Histórico experimental de {profile.name}</h2>
    {!state ? <p role="status">Carregando histórico…</p> : 'error' in state ? <>
      <p role="alert">{state.error}</p>
      <button onClick={() => { setState(undefined); setAttempt(previous => previous + 1); }}>Recarregar histórico</button>
    </> : state.results.length === 0 ? <p>Este perfil ainda não tem resultados.</p> :
      <ul>{state.results.map(result => <li key={result.session_id}>
        <SoloResultDetails result={result} title={trackTitle(result.track_id)} />
      </li>)}</ul>}
  </section>;
}
