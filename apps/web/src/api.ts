import type { SoloResult, SoloResultInput } from './solo-results';

export class HttpError extends Error {
  constructor(readonly status: number, readonly code: string | undefined, message: string) {
    super(message);
  }
}

export async function get<T>(path: string, signal?: AbortSignal): Promise<T> {
  return read(await fetch(path, { signal }));
}
async function read<T>(response: Response): Promise<T> {
  if (response.ok) return response.json();
  const value = await response.json().catch(() => null);
  throw new HttpError(response.status, value?.error?.code,
    value?.error?.message ?? `Falha na solicitação (${response.status}).`);
}
export async function post<T>(path: string, data: FormData | object = {}): Promise<T> {
  return read(await fetch(path, { method: 'POST', headers: data instanceof FormData
    ? { 'X-KRK-Client': 'web' } : { 'X-KRK-Client': 'web', 'Content-Type': 'application/json' },
    body: data instanceof FormData ? data : JSON.stringify(data) }));
}
export const artifactUrl = (id: string) => `/api/artifacts/${encodeURIComponent(id)}`;

export async function soloRequest<T>(id: string, method: 'PUT' | 'GET' | 'POST' | 'DELETE',
  options: { trackId?: string; profileId?: string; signal?: AbortSignal } = {}): Promise<T> {
  const path = `/api/solo-sessions/${encodeURIComponent(id)}${method === 'POST' ? '/renew' : ''}`;
  return read(await fetch(path, {
    method, cache: 'no-store', signal: options.signal, keepalive: method === 'DELETE',
    headers: method === 'PUT'
      ? { 'X-KRK-Client': 'web', 'Content-Type': 'application/json' }
      : method === 'GET' ? undefined : { 'X-KRK-Client': 'web' },
    body: method === 'PUT' ? JSON.stringify({ track_id: options.trackId, profile_id: options.profileId }) : undefined,
  }));
}

export async function saveSoloResult(id: string, input: SoloResultInput, signal: AbortSignal): Promise<SoloResult> {
  return read(await fetch(`/api/solo-sessions/${encodeURIComponent(id)}/result`, {
    method: 'PUT', signal, keepalive: true,
    headers: { 'X-KRK-Client': 'web', 'Content-Type': 'application/json' },
    body: JSON.stringify(input),
  }));
}

export async function listProfileResults(id: string, signal: AbortSignal) {
  const { results } = await read<{ results: SoloResult[] }>(await fetch(
    `/api/profiles/${encodeURIComponent(id)}/results`, { signal, cache: 'no-store' }));
  return results.filter(result => result.profile_id === id);
}
