import { renderToStaticMarkup } from 'react-dom/server';
import { afterEach, expect, it, vi } from 'vitest';
import { openLocalBackground, SoloBackground, syncBackgroundVideo, type BackgroundAsset } from './SoloBackground';

afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });

it('offers the imported background only with a pinned ID and starts with the neutral background', () => {
  const props = { time: 0, playing: false, seekRevision: 0 };
  const absent = renderToStaticMarkup(<SoloBackground {...props}><p>Letra</p></SoloBackground>);
  const pinned = renderToStaticMarkup(<SoloBackground {...props} importedVideoId="fixed-video"><p>Letra</p></SoloBackground>);
  expect(absent).not.toContain('Vídeo da gravação');
  expect(pinned).toContain('Vídeo da gravação');
  expect(pinned).toContain('aria-pressed="true">Fundo neutro');
  expect(pinned).not.toContain('<video');
});

function videoFixture(duration = 20) {
  return {
    currentTime: 0, duration, readyState: 1, paused: true, muted: false,
    async play() { this.paused = false; },
    pause() { this.paused = true; },
  };
}

it('uses the instrumental position for entry, pause, resume, seek and drift correction', async () => {
  const video = videoFixture();
  await syncBackgroundVideo(video, 4, true, true);
  expect(video).toMatchObject({ muted: true, currentTime: 4, paused: false });

  video.currentTime = 4.12;
  await syncBackgroundVideo(video, 4, true);
  expect(video.currentTime).toBe(4.12);
  await syncBackgroundVideo(video, 4, true, true);
  expect(video.currentTime).toBe(4);

  await syncBackgroundVideo(video, 5, false);
  expect(video).toMatchObject({ currentTime: 5, paused: true });
  await syncBackgroundVideo(video, 8, false, true);
  expect(video).toMatchObject({ currentTime: 8, paused: true });
  await syncBackgroundVideo(video, 8, true);
  expect(video).toMatchObject({ currentTime: 8, paused: false });
  await syncBackgroundVideo(video, 10, true);
  expect(video.currentTime).toBe(10);
});

it('holds the last frame of a shorter video and resumes from a backward seek', async () => {
  const video = videoFixture(3);
  await syncBackgroundVideo(video, 2, true, true);
  await syncBackgroundVideo(video, 12, true);
  expect(video).toMatchObject({ paused: true, currentTime: 3 });
  await syncBackgroundVideo(video, 1, true, true);
  expect(video).toMatchObject({ paused: false, currentTime: 1 });
});

it('revokes each local video URL when its selection is disposed', () => {
  const create = vi.spyOn(URL, 'createObjectURL').mockReturnValueOnce('blob:old').mockReturnValueOnce('blob:new');
  const revoke = vi.spyOn(URL, 'revokeObjectURL').mockImplementation(() => {});
  const ready = vi.fn<(asset: BackgroundAsset) => void>();
  const fail = vi.fn();
  const file = new File(['synthetic'], 'test.webm', { type: 'video/webm' });

  const closeOld = openLocalBackground(file, ready, fail);
  expect(ready).toHaveBeenLastCalledWith({ kind: 'video', src: 'blob:old' });
  closeOld?.();
  const closeNew = openLocalBackground(file, ready, fail);
  expect(ready).toHaveBeenLastCalledWith({ kind: 'video', src: 'blob:new' });
  closeNew?.();
  expect(create).toHaveBeenCalledTimes(2);
  expect(revoke.mock.calls).toEqual([['blob:old'], ['blob:new']]);
  expect(fail).not.toHaveBeenCalled();
});

it('reads images in the browser, aborts a replaced image and rejects unsupported input', () => {
  function reader() {
    return {
      readyState: 1, result: 'data:image/png;base64,c3ludGhldGlj', readAsDataURL: vi.fn(), abort: vi.fn(),
      onload: null as (() => void) | null, onerror: null as (() => void) | null,
    };
  }
  const pending = reader();
  const loaded = reader();
  class Reader {
    static LOADING = 1;
    constructor() { return first ? (first = false, pending) : loaded; }
  }
  let first = true;
  vi.stubGlobal('FileReader', Reader);
  const ready = vi.fn();
  const fail = vi.fn();
  const img = new File(['synthetic'], 'test.png', { type: 'image/png' });
  const closePending = openLocalBackground(img, ready, fail);
  expect(pending.readAsDataURL).toHaveBeenCalledWith(img);
  closePending?.();
  expect(pending.abort).toHaveBeenCalledOnce();
  expect(pending.onload).toBeNull();
  expect(ready).not.toHaveBeenCalled();

  const closeLoaded = openLocalBackground(img, ready, fail);
  loaded.readyState = 2;
  loaded.onload?.();
  expect(ready).toHaveBeenCalledWith({ kind: 'image', src: loaded.result });
  closeLoaded?.();
  expect(loaded.abort).not.toHaveBeenCalled();
  openLocalBackground(new File(['synthetic'], 'test.txt', { type: 'text/plain' }), ready, fail);
  expect(fail).toHaveBeenCalledOnce();
});
