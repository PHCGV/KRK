import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { SoloSessionController, type SoloSessionSnapshot, type SoloTransport, type SoloResultWriter } from './solo-session';
import { HttpError } from './api';
import type { SoloResult } from './solo-results';

const pinned = {
  id: 'session-a', track_id: 'track-a', publication_id: 'publication-a', config_version: 'v1',
  artifacts: { instrumental: 'instrumental-a', prediction: 'prediction-a' },
};
const ready: SoloSessionSnapshot = { ...pinned, state: 'ready', lease_remaining_ms: 30000 };
const draining: SoloSessionSnapshot = { ...ready, state: 'draining', reason: 'worker-exiting' };
const prediction = {
  schema: 'krk.prediction/v2', track_id: 'track-a', time_base: 'recording-start-seconds',
  words: [], reading: [], melody: [],
};

function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>(done => { resolve = done; });
  return { promise, resolve };
}

function fixture(start: SoloSessionSnapshot = ready, profileId?: string) {
  const events: string[] = [];
  const transport = {
    open: vi.fn<SoloTransport['open']>().mockResolvedValue(start),
    inspect: vi.fn<SoloTransport['inspect']>().mockResolvedValue(ready),
    renew: vi.fn<SoloTransport['renew']>().mockResolvedValue(ready),
    end: vi.fn<SoloTransport['end']>().mockImplementation(async id => { events.push(`end:${id}`); }),
    prediction: vi.fn<SoloTransport['prediction']>().mockResolvedValue(prediction),
  };
  const save = vi.fn<SoloResultWriter>().mockImplementation(async (id, input) => {
    events.push('save');
    return { ...input, metrics: input.segments[input.segments.length - 1], session_id: id, profile_id: profileId ?? '', track_id: 'track-a',
      publication_id: 'publication-a', reference_version: 'a'.repeat(64), created_at: 1 };
  });
  const media = {
    load: vi.fn(), play: vi.fn().mockResolvedValue(undefined), pause: vi.fn(),
    unload: vi.fn(() => { events.push('unload'); }), arm: vi.fn(),
  };
  const profileNotFound = vi.fn();
  const session = new SoloSessionController({
    id: 'session-a', trackId: 'track-a', profileId, transport, media, onChange: view => { if (view.message.startsWith('Salvando')) events.push('stop-capture'); }, onProfileNotFound: profileNotFound,
    now: () => Date.now(), wallNow: () => Date.now(),
  });
  return { session, transport, media, events, profileNotFound, save };
}

beforeEach(() => { vi.useFakeTimers(); vi.setSystemTime(0); });
afterEach(() => vi.useRealTimers());

it('binds admission and renewals to the profile chosen for the session', async () => {
  const profileId = '00000000-0000-4000-8000-000000000001';
  const snapshot = { ...ready, profile_id: profileId };
  const { session, transport, media } = fixture(snapshot, profileId);
  transport.renew.mockResolvedValueOnce(snapshot).mockResolvedValueOnce({ ...ready,
    profile_id: '00000000-0000-4000-8000-000000000002' });
  await session.open();
  expect(transport.open).toHaveBeenCalledExactlyOnceWith('session-a', 'track-a', profileId);
  await session.play();
  await vi.advanceTimersByTimeAsync(5000);
  expect(session.view()).toMatchObject({ phase: 'ready', playing: true });
  await vi.advanceTimersByTimeAsync(5000);
  expect(session.view().phase).toBe('closed');
  expect(media.unload).toHaveBeenCalledOnce();
  expect(transport.end).toHaveBeenCalledExactlyOnceWith('session-a');
});

it('rejects a missing profile identity in an admitted snapshot and reports profile-not-found on HTTP rejection', async () => {
  const profileId = '00000000-0000-4000-8000-000000000001';
  const mismatch = fixture(ready, profileId);
  await mismatch.session.open();
  expect(mismatch.session.view().phase).toBe('closed');
  expect(mismatch.media.load).not.toHaveBeenCalled();
  expect(mismatch.transport.end).toHaveBeenCalledExactlyOnceWith('session-a');

  const missing = fixture(ready, profileId);
  missing.transport.open.mockRejectedValueOnce(new HttpError(404, 'profile-not-found', 'Perfil local não encontrado.'));
  await missing.session.open();
  expect(missing.session.view().phase).toBe('closed');
  expect(missing.profileNotFound).toHaveBeenCalledExactlyOnceWith('Perfil local não encontrado.');
  expect(missing.transport.end).not.toHaveBeenCalled();
});

it('waits in draining, renews, and only uses the pinned artifacts after ready', async () => {
  const { session, transport, media } = fixture(draining);
  transport.inspect.mockResolvedValue(draining);
  transport.renew.mockResolvedValue(draining);
  await session.open();
  await session.play();
  await vi.advanceTimersByTimeAsync(5000);
  expect(session.view().importedVideoId).toBeUndefined();
  expect(transport.inspect).toHaveBeenCalled();
  expect(transport.renew).toHaveBeenCalledOnce();
  expect(transport.prediction).not.toHaveBeenCalled();
  expect(media.play).not.toHaveBeenCalled();

  transport.inspect.mockResolvedValue(ready);
  await vi.advanceTimersByTimeAsync(1000);
  expect(transport.prediction).toHaveBeenCalledWith('prediction-a', expect.any(AbortSignal));
  expect(session.view().importedVideoId).toBeUndefined();
  expect(media.load).toHaveBeenCalledExactlyOnceWith('instrumental-a');
  expect(media.play).not.toHaveBeenCalled();
  await session.play();
  expect(media.play).toHaveBeenCalledOnce();
  session.close();
});

it('exposes only the video fixed at opening once the solo session is ready', async () => {
  const withVideo: SoloSessionSnapshot = { ...draining, artifacts: { ...pinned.artifacts, video: 'fixed-video' } };
  const { session, transport, media } = fixture(withVideo);
  transport.inspect.mockResolvedValue({ ...ready, artifacts: { ...pinned.artifacts, video: 'replacement-video' } });
  transport.renew.mockResolvedValueOnce(ready);

  await session.open();
  expect(session.view().phase).toBe('draining');
  expect(session.view().importedVideoId).toBeUndefined();
  await vi.advanceTimersByTimeAsync(1000);
  expect(session.view().importedVideoId).toBe('fixed-video');

  await session.play();
  await vi.advanceTimersByTimeAsync(9000);
  expect(transport.renew).toHaveBeenCalledTimes(2);
  expect(session.view()).toMatchObject({ phase: 'ready', playing: true, importedVideoId: 'fixed-video' });
  expect(media.pause).not.toHaveBeenCalled();
  expect(media.unload).not.toHaveBeenCalled();
  session.close();
});

it('does not offer video introduced after opening a session without one', async () => {
  const { session, transport } = fixture();
  transport.renew.mockResolvedValue({ ...ready, artifacts: { ...pinned.artifacts, video: 'late-video' } });
  await session.open();
  await vi.advanceTimersByTimeAsync(5000);
  expect(session.view().phase).toBe('ready');
  expect(session.view().importedVideoId).toBeUndefined();
  session.close();
});

it('uses the send time for the audio cutoff and closes on loss of renewal', async () => {
  const { session, transport, media, events } = fixture();
  await session.open();
  await session.play();
  expect(media.arm).toHaveBeenLastCalledWith(29000);
  const renewal = deferred<SoloSessionSnapshot>();
  transport.renew.mockReturnValueOnce(renewal.promise);
  await vi.advanceTimersByTimeAsync(6200);
  renewal.resolve(ready);
  await vi.advanceTimersByTimeAsync(0);
  expect(media.arm).toHaveBeenLastCalledWith(27800);

  const late = deferred<SoloSessionSnapshot>();
  transport.renew.mockReturnValueOnce(late.promise);
  await vi.advanceTimersByTimeAsync(6800);
  expect(events).toEqual(['unload', 'end:session-a']);
  late.resolve(ready);
  await vi.advanceTimersByTimeAsync(0);
  await session.play();
  expect(media.play).toHaveBeenCalledOnce();
  expect(media.arm).toHaveBeenCalledTimes(2);
});

it('does not let a ready response from GET extend the original grant', async () => {
  const { session, media, events } = fixture({ ...draining, lease_remaining_ms: 3000 });
  await session.open();
  await vi.advanceTimersByTimeAsync(1000);
  await session.play();
  expect(media.arm).toHaveBeenCalledExactlyOnceWith(1000);
  await vi.advanceTimersByTimeAsync(1000);
  expect(events).toEqual(['unload', 'end:session-a']);
});

it('pauses on hide, renews before resuming, and disposes an opening that returns after exit', async () => {
  const { session, transport, media, events } = fixture();
  await session.open();
  await session.play();
  session.visibility(false);
  expect(media.pause).toHaveBeenCalledOnce();
  await vi.advanceTimersByTimeAsync(5000);
  expect(transport.renew).not.toHaveBeenCalled();
  const returning = deferred<SoloSessionSnapshot>();
  transport.renew.mockReturnValue(returning.promise);
  session.visibility(true);
  await session.play();
  expect(media.play).toHaveBeenCalledOnce();
  returning.resolve(ready);
  await vi.advanceTimersByTimeAsync(0);
  expect(media.play).toHaveBeenCalledOnce();
  await session.play();
  expect(media.play).toHaveBeenCalledTimes(2);
  session.close();
  expect(events).toEqual(['unload', 'end:session-a']);

  const pending = fixture();
  const opening = deferred<SoloSessionSnapshot>();
  pending.transport.open.mockReturnValue(opening.promise);
  const open = pending.session.open();
  pending.session.close();
  opening.resolve(ready);
  await open;
  await pending.session.play();
  expect(pending.events).toEqual(['unload', 'end:session-a']);
  expect(pending.media.load).not.toHaveBeenCalled();
  expect(pending.media.play).not.toHaveBeenCalled();
});

it('resumes polling after returning to a session that is still draining', async () => {
  const { session, transport, media } = fixture(draining);
  transport.renew.mockResolvedValue(draining);
  await session.open();
  session.visibility(false);
  await vi.advanceTimersByTimeAsync(1500);
  expect(transport.inspect).not.toHaveBeenCalled();
  session.visibility(true);
  await vi.advanceTimersByTimeAsync(1000);
  expect(transport.inspect).toHaveBeenCalledOnce();
  expect(media.load).toHaveBeenCalledOnce();
  session.close();
});

it('closes for missing artifacts and reads the reason after a terminal renewal', async () => {
  const missing = fixture();
  missing.transport.prediction.mockRejectedValue(new HttpError(404, 'not-found', 'Artefato ausente.'));
  await missing.session.open();
  await missing.session.play();
  expect(missing.media.play).not.toHaveBeenCalled();
  expect(missing.events).toEqual(['unload', 'end:session-a']);

  const terminal = fixture();
  terminal.transport.renew.mockRejectedValue(new HttpError(410, 'session-ended', 'Sessão encerrada.'));
  terminal.transport.inspect.mockResolvedValue({ ...pinned, state: 'aborted', reason: 'service-restarted' });
  await terminal.session.open();
  await terminal.session.play();
  await vi.advanceTimersByTimeAsync(5000);
  expect(terminal.events).toEqual(['unload']);
  expect(terminal.transport.inspect).toHaveBeenCalledOnce();
  expect(terminal.session.view()).toMatchObject({ phase: 'closed', message: 'O serviço foi reiniciado.' });
  await vi.advanceTimersByTimeAsync(30000);
  expect(terminal.transport.renew).toHaveBeenCalledOnce();
});

const resultProfile = '00000000-0000-4000-8000-000000000005';
const metrics = { start_seconds: 1.25, end_seconds: 2, pitch: 0, rhythm: null };
const segments = [{ ...metrics, start_seconds: 9, end_seconds: 10 }, metrics, metrics];

it('unloads music and capture before submitting the pinned result twice with the same body after network loss', async () => {
  const { session, transport, events, save } = fixture({ ...ready, profile_id: resultProfile }, resultProfile);
  save.mockImplementationOnce(async () => {
    events.push('save');
    throw new TypeError('Network unavailable');
  });
  await session.open();
  await session.play();
  const finishing = session.mediaEnded(segments, save);
  session.close();
  await vi.advanceTimersByTimeAsync(1000);
  await finishing;
  expect(events).toEqual(['unload', 'stop-capture', 'save', 'save']);
  const body = { prediction_artifact_id: 'prediction-a', scoring_version: 'solo-experimental-1', segments };
  expect(save).toHaveBeenNthCalledWith(1, 'session-a', body, expect.any(AbortSignal));
  expect(save).toHaveBeenNthCalledWith(2, 'session-a', body, expect.any(AbortSignal));
  expect(session.view().result).toMatchObject({ ...body, profile_id: resultProfile });
  expect(transport.end).not.toHaveBeenCalled();
});

it('reports a result conflict without retry, confirmation or DELETE', async () => {
  const { session, transport, save } = fixture({ ...ready, profile_id: resultProfile }, resultProfile);
  save.mockRejectedValue(new HttpError(409, 'result-conflict', 'A sessão já tem um resultado diferente.'));
  await session.open();
  await session.play();
  await session.mediaEnded(segments, save);
  expect(save).toHaveBeenCalledOnce();
  expect(transport.end).not.toHaveBeenCalled();
  expect(session.view().result).toBeUndefined();
  expect(session.view().message).toContain('já tem um resultado diferente');
});

it('releases without results for early exit, no profile, silence and expired lease', async () => {
  const withProfile = { ...ready, profile_id: resultProfile };
  for (const [snapshot, profileId, outcome] of [
    [withProfile, resultProfile, 'exit'], [ready, undefined, 'ended'],
    [withProfile, resultProfile, 'no metrics'], [withProfile, resultProfile, 'expired'],
  ] as const) {
    const { session, transport, save } = fixture(snapshot, profileId);
    await session.open();
    await session.play();
    if (outcome === 'exit') session.close();
    if (outcome === 'expired') vi.setSystemTime(Date.now() + 30000);
    await session.mediaEnded(outcome === 'no metrics' ? [] : segments, save);
    expect(save).not.toHaveBeenCalled();
    expect(transport.end).toHaveBeenCalledOnce();
  }
});

it('repeats a request with a lost response at most twice and leaves an unconfirmed result', async () => {
  const { session, transport, save } = fixture({ ...ready, profile_id: resultProfile }, resultProfile);
  save.mockReturnValue(new Promise<SoloResult>(() => {}));
  await session.open();
  await session.play();
  const finishing = session.mediaEnded(segments, save);
  await vi.advanceTimersByTimeAsync(10000);
  await finishing;
  expect(save).toHaveBeenCalledTimes(3);
  expect(transport.end).not.toHaveBeenCalled();
  expect(session.view().result).toBeUndefined();
  expect(session.view().message).toContain('confirmar');
});

it.each([
  { count: 32, prediction: 'prediction-a', error: undefined },
  { count: 33, prediction: 'prediction-a', error: 'limite de 32 trechos' },
  { count: 1, prediction: '音'.repeat(2800), error: '8192 bytes' },
])('enforces the segment and UTF-8 limits before any PUT ($count segments)', async ({ count, prediction, error }) => {
  const snapshot = { ...ready, profile_id: resultProfile, artifacts: { ...ready.artifacts, prediction } };
  const { session, transport, save } = fixture(snapshot, resultProfile);
  await session.open();
  await session.play();
  await session.mediaEnded(Array.from({ length: count }, () => metrics), save);
  if (error) {
    expect(session.view().message).toContain(error);
    expect(save).not.toHaveBeenCalled();
    expect(transport.end).toHaveBeenCalledExactlyOnceWith('session-a');
  } else {
    expect(session.view().result?.segments).toHaveLength(count);
    expect(save).toHaveBeenCalledOnce();
    expect(transport.end).not.toHaveBeenCalled();
  }
});

it('does not confirm when the service responds with the same segments in a different order', async () => {
  const { session, save } = fixture({ ...ready, profile_id: resultProfile }, resultProfile);
  save.mockImplementation(async (id, input) => ({
    ...input, segments: [input.segments[1], input.segments[0], input.segments[2]], metrics,
    session_id: id, profile_id: resultProfile, track_id: 'track-a',
    publication_id: 'publication-a', reference_version: 'a'.repeat(64), created_at: 1,
  }));
  await session.open();
  await session.play();
  await session.mediaEnded(segments, save);
  expect(save).toHaveBeenCalledOnce();
  expect(session.view().result).toBeUndefined();
});
