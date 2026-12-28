import { afterEach, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { HttpError, listProfileResults, saveSoloResult } from './api';
import { SoloResultDetails } from './SoloHistory';
import type { SoloResult } from './solo-results';

const result: SoloResult = {
  session_id: 'session', track_id: 'track', profile_id: 'selected', publication_id: 'fixed',
  prediction_artifact_id: 'prediction', scoring_version: 'solo-experimental-1',
  reference_version: 'a'.repeat(64), created_at: 1,
  metrics: { start_seconds: 1.125, end_seconds: 2.25, pitch: 0, rhythm: null },
};

afterEach(() => vi.unstubAllGlobals());

it('lists only results for the selected profile in the order returned by the service', async () => {
  const older = { ...result, session_id: 'older', created_at: 0 };
  const fetch = vi.fn().mockResolvedValue(Response.json({ results: [
    result, { ...result, profile_id: 'another' }, older,
  ] }));
  vi.stubGlobal('fetch', fetch);
  const { signal } = new AbortController();
  await expect(listProfileResults('selected', signal)).resolves.toEqual([result, older]);
  expect(fetch).toHaveBeenCalledExactlyOnceWith('/api/profiles/selected/results', { signal, cache: 'no-store' });
});

it('submits only the result schema aggregates and reports a conflict', async () => {
  const fetch = vi.fn().mockResolvedValue(Response.json({ error: { code: 'result-conflict',
    message: 'A sessão já tem um resultado diferente.' } }, { status: 409 }));
  vi.stubGlobal('fetch', fetch);
  const input = { prediction_artifact_id: 'prediction', scoring_version: 'solo-experimental-1' as const,
    segments: [result.metrics] };
  const { signal } = new AbortController();
  await expect(saveSoloResult('session', input, signal)).rejects.toMatchObject({
    status: 409, code: 'result-conflict',
  } satisfies Partial<HttpError>);
  expect(fetch).toHaveBeenCalledExactlyOnceWith('/api/solo-sessions/session/result', {
    method: 'PUT', keepalive: true, signal, body: JSON.stringify(input),
    headers: { 'X-KRK-Client': 'web', 'Content-Type': 'application/json' },
  });
});

it('shows the track, experimental interval, publication and both versions, preserving zero and missing rhythm', () => {
  const html = renderToStaticMarkup(<SoloResultDetails result={result} title="Gravação 美空" />);
  for (const value of ['Gravação 美空', 'Trecho experimental de 1,125 s a 2,25 s', '0%', 'Sem medida',
    'fixed', result.scoring_version, result.reference_version]) expect(html).toContain(value);
});

it('renders every occurrence in performance order and uses legacy metrics only for old records', () => {
  const repeated = { ...result.metrics, start_seconds: 2, end_seconds: 3, pitch: 20, rhythm: 40 };
  const first = { ...repeated, start_seconds: 12, end_seconds: 13, pitch: 80 };
  const saved = { ...result, metrics: repeated, segments: [first, repeated, repeated] };
  const html = renderToStaticMarkup(<SoloResultDetails result={saved} />);
  expect(html.match(/Trecho experimental de [^<]+/g)).toEqual([
    'Trecho experimental de 12 s a 13 s', 'Trecho experimental de 2 s a 3 s', 'Trecho experimental de 2 s a 3 s',
  ]);
  expect(html.match(/<dt>Afinação<\/dt><dd>[^<]+/g)).toEqual([
    '<dt>Afinação</dt><dd>80%', '<dt>Afinação</dt><dd>20%', '<dt>Afinação</dt><dd>20%',
  ]);
  const legacy = renderToStaticMarkup(<SoloResultDetails result={result} />);
  expect(legacy.match(/Trecho experimental de [^<]+/g)).toEqual(['Trecho experimental de 1,125 s a 2,25 s']);
});
