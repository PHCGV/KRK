import { afterEach, expect, it, vi } from 'vitest';
import { getMirrorDemo, MirrorDemoController, type MirrorDemo } from './mirror-demo';

const manifest: MirrorDemo = {
  schema: 'krk.demo-mirror/v1', track_id: 'mirror-demo', title: 'MIRROR', mode: 'experimental',
  source_sha256: 'a'.repeat(64), duration: 180,
  artifacts: { instrumental: '/api/demo/mirror/artifacts/instrumental', prediction: '/api/demo/mirror/artifacts/prediction' },
};
const prediction = {
  schema: 'krk.prediction/v2', track_id: 'mirror-demo', time_base: 'recording-start-seconds',
  duration: 180, lyrics_provenance: { manifest: { authorized: false } },
  demonstration: { recording_sha256: manifest.source_sha256 },
  lyrics_lines: [], melody_events: [], words: [], reading: [], melody: [],
};

function fixture() {
  const media = { load: vi.fn(), arm: vi.fn(), play: vi.fn().mockResolvedValue(undefined), pause: vi.fn(), unload: vi.fn() };
  const controller = new MirrorDemoController(manifest, media, true, vi.fn());
  const fetch = vi.fn();
  vi.stubGlobal('fetch', fetch);
  return { controller, media, fetch };
}

afterEach(() => vi.unstubAllGlobals());

it('discovers the explicit demo only on the configured instance and rejects foreign artifact URLs', async () => {
  const { fetch } = fixture();
  fetch.mockResolvedValueOnce(Response.json(manifest))
    .mockResolvedValueOnce(Response.json({ ...manifest, artifacts: { ...manifest.artifacts,
      instrumental: 'https://outside.invalid/demo.wav' } }))
    .mockResolvedValueOnce(new Response(null, { status: 404 }));
  const { signal } = new AbortController();
  await expect(getMirrorDemo(signal)).resolves.toEqual(manifest);
  await expect(getMirrorDemo(signal)).resolves.toBeUndefined();
  await expect(getMirrorDemo(signal)).rejects.toMatchObject({ status: 404 });
  expect(fetch).toHaveBeenNthCalledWith(1, '/api/demo/mirror', { signal });
});

it('loads the fixed demo media and plays only on explicit action, with no session mutations', async () => {
  const { controller, media, fetch } = fixture();
  fetch.mockResolvedValue(Response.json(prediction));
  await controller.play();
  expect(media.play).not.toHaveBeenCalled();
  await controller.open();
  expect(controller.view().phase).toBe('ready');
  expect(media.load).toHaveBeenCalledExactlyOnceWith(manifest.artifacts.instrumental);
  expect(media.play).not.toHaveBeenCalled();
  await controller.play();
  expect(media.play).toHaveBeenCalledOnce();
  controller.visibility(false);
  expect(media.pause).toHaveBeenCalledOnce();
  expect(controller.view().phase).toBe('paused');
  await controller.play();
  controller.visibility(true);
  expect(controller.view()).toMatchObject({ phase: 'ready', playing: false });
  expect(media.play).toHaveBeenCalledOnce();
  controller.close();
  controller.close();
  expect(media.unload).toHaveBeenCalledOnce();
  expect(media.arm).not.toHaveBeenCalled();
  expect(fetch).toHaveBeenCalledExactlyOnceWith(manifest.artifacts.prediction, { signal: expect.any(AbortSignal) });
});

it('ignores a prediction that arrives after closing', async () => {
  const { controller, media, fetch } = fixture();
  let reply!: (response: Response) => void;
  fetch.mockImplementation(() => new Promise<Response>(resolve => { reply = resolve; }));
  const opening = controller.open();
  controller.close();
  reply(Response.json(prediction));
  await opening;
  expect(media.load).not.toHaveBeenCalled();
  expect(controller.view().phase).toBe('closed');
});

it('refuses a prediction that belongs to a different recording', async () => {
  const { controller, media, fetch } = fixture();
  fetch.mockResolvedValue(Response.json({
    ...prediction, demonstration: { recording_sha256: 'b'.repeat(64) },
  }));
  await controller.open();
  expect(media.load).not.toHaveBeenCalled();
  expect(controller.view().phase).toBe('closed');
});
