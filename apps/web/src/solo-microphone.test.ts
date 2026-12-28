import { afterEach, expect, it, vi } from 'vitest';
import { SoloMicrophoneCapture, type MicrophoneDevices } from './solo-microphone';
import { HttpError } from './api';
import { SoloSessionController, type SoloSessionSnapshot } from './solo-session';

function microphoneStream(deviceId = 'mic-a', initial: MediaStreamTrackState = 'live') {
  let state = initial;
  class Track extends EventTarget {
    get readyState() { return state; }
    getSettings() { return { deviceId }; }
    stop = vi.fn(() => { state = 'ended'; });
  }
  const track = new Track();
  const trackList = [track] as unknown as MediaStreamTrack[];
  const stream = { getTracks: () => trackList, getAudioTracks: () => trackList } as MediaStream;
  return { track, stream };
}

const input = (deviceId: string) => ({
  deviceId, label: deviceId === 'mic-a' ? 'Microfone A' : '', kind: 'audioinput', groupId: '',
} as MediaDeviceInfo);
const all = () => [input('default'), input('mic-a'), input('mic-b'),
  { ...input('output'), kind: 'audiooutput' } as MediaDeviceInfo];
const request = () => {
  let resolve!: (stream: MediaStream) => void;
  const promise = new Promise<MediaStream>(done => { resolve = done; });
  return { promise, resolve };
};

function fixture() {
  const events = new EventTarget();
  const devices = {
    getUserMedia: vi.fn<MicrophoneDevices['getUserMedia']>(),
    enumerateDevices: vi.fn<MicrophoneDevices['enumerateDevices']>().mockResolvedValue(all()),
    addEventListener: events.addEventListener.bind(events),
    removeEventListener: events.removeEventListener.bind(events),
  } satisfies MicrophoneDevices;
  const changed = vi.fn();
  const microphone = new SoloMicrophoneCapture(devices, changed);
  return { microphone, devices, events, changed };
}

afterEach(() => vi.useRealTimers());

it('lists audio inputs, requests no stream until explicit start in ready and distinguishes active capture', async () => {
  const { microphone, devices } = fixture();
  await microphone.start();
  expect(devices.getUserMedia).not.toHaveBeenCalled();

  microphone.setReady(true);
  await Promise.resolve();
  expect(microphone.view().devices).toEqual([{ id: 'mic-a', label: 'Microfone A' }, { id: 'mic-b', label: 'Microfone 2' }]);
  expect(devices.getUserMedia).not.toHaveBeenCalled();

  microphone.select('mic-b');
  const current = microphoneStream('mic-b');
  devices.getUserMedia.mockResolvedValueOnce(current.stream);
  await microphone.start();
  expect(devices.getUserMedia).toHaveBeenCalledExactlyOnceWith({
    video: false, audio: { deviceId: { exact: 'mic-b' } },
  });
  expect(microphone.view().status).toBe('active');
  current.track.dispatchEvent(new Event('ended'));
  expect(current.track.stop).toHaveBeenCalledOnce();
  expect(microphone.view().status).toBe('disconnected');
  microphone.setReady(false);
});

it('distinguishes denied access, a missing input and a stream that arrives already ended', async () => {
  const { microphone, devices } = fixture();
  microphone.setReady(true);
  devices.getUserMedia.mockRejectedValueOnce(new DOMException('', 'NotAllowedError'))
    .mockRejectedValueOnce(new DOMException('', 'NotFoundError'))
    .mockResolvedValueOnce(microphoneStream('mic-a', 'ended').stream);
  await microphone.start();
  expect(microphone.view().status).toBe('denied');
  await microphone.start();
  expect(microphone.view().status).toBe('unavailable');
  await microphone.start();
  expect(microphone.view().status).toBe('disconnected');
  microphone.setReady(false);
});

it('stops a selected device that disappears without an ended event', async () => {
  const { microphone, devices, events } = fixture();
  microphone.setReady(true);
  const current = microphoneStream();
  devices.getUserMedia.mockResolvedValueOnce(current.stream);
  await microphone.start();
  expect(microphone.view().status).toBe('active');

  devices.enumerateDevices.mockResolvedValueOnce([input('mic-b')]);
  events.dispatchEvent(new Event('devicechange'));
  await Promise.resolve();
  expect(current.track.stop).toHaveBeenCalledOnce();
  expect(microphone.view().status).toBe('disconnected');
  expect(microphone.view().devices).toEqual([{ id: 'mic-b', label: 'Microfone 1' }]);
  microphone.setReady(false);
});

it('stops previous tracks on a device change and discards a superseded permission response', async () => {
  const { microphone, devices } = fixture();
  microphone.setReady(true);
  const first = microphoneStream();
  devices.getUserMedia.mockResolvedValueOnce(first.stream);
  await microphone.start();
  microphone.select('mic-b');
  expect(first.track.stop).toHaveBeenCalledOnce();
  expect(microphone.view().status).toBe('idle');

  const pending = request();
  devices.getUserMedia.mockReturnValueOnce(pending.promise);
  const starting = microphone.start();
  expect(microphone.view().status).toBe('requesting');
  microphone.select('mic-a');
  const newest = microphoneStream();
  devices.getUserMedia.mockResolvedValueOnce(newest.stream);
  await microphone.start();
  const stale = microphoneStream('mic-b');
  pending.resolve(stale.stream);
  await starting;
  expect(stale.track.stop).toHaveBeenCalledOnce();
  expect(newest.track.stop).not.toHaveBeenCalled();
  expect(microphone.view()).toMatchObject({ status: 'active', selectedId: 'mic-a' });
  microphone.setReady(false);
  expect(newest.track.stop).toHaveBeenCalledOnce();
});

const ready: SoloSessionSnapshot = {
  id: 'solo', track_id: 'track', publication_id: 'pub', config_version: 'v1',
  state: 'ready', lease_remaining_ms: 30000, artifacts: { instrumental: 'audio', prediction: 'prediction' },
};

function sessionFixture(microphone: SoloMicrophoneCapture) {
  const media = { load: vi.fn(), arm: vi.fn(), play: vi.fn().mockResolvedValue(undefined), pause: vi.fn(), unload: vi.fn() };
  const transport = {
    open: vi.fn().mockResolvedValue(ready), inspect: vi.fn().mockResolvedValue(ready),
    renew: vi.fn().mockResolvedValue(ready), end: vi.fn().mockResolvedValue(undefined),
    prediction: vi.fn().mockResolvedValue({ schema: 'krk.prediction/v2', track_id: 'track',
      time_base: 'recording-start-seconds', words: [], reading: [], melody: [] }),
  };
  const session = new SoloSessionController({
    id: 'solo', trackId: 'track', media, transport, now: Date.now, wallNow: Date.now,
    onChange: view => microphone.setReady(view.phase === 'ready'),
  });
  return { session, media, transport };
}

it('leaves the instrumental and lease running after a capture failure', async () => {
  vi.useFakeTimers();
  const { microphone, devices } = fixture();
  const { session, media, transport } = sessionFixture(microphone);
  await session.open();
  await session.play();
  devices.getUserMedia.mockRejectedValueOnce(new DOMException('', 'NotAllowedError'));
  await microphone.start();
  await vi.advanceTimersByTimeAsync(5000);
  expect(microphone.view().status).toBe('denied');
  expect(session.view()).toMatchObject({ phase: 'ready', playing: true });
  expect(transport.renew).toHaveBeenCalledOnce();
  expect(media.pause).not.toHaveBeenCalled();
  expect(media.unload).not.toHaveBeenCalled();
  session.close();
});

it('releases capture on hide, does not restart it on return, and stops late tracks after session exit', async () => {
  const { microphone, devices } = fixture();
  const { session } = sessionFixture(microphone);
  await session.open();
  const current = microphoneStream();
  devices.getUserMedia.mockResolvedValueOnce(current.stream);
  await microphone.start();
  session.visibility(false);
  expect(current.track.stop).toHaveBeenCalledOnce();
  session.visibility(true);
  await vi.waitFor(() => expect(session.view().phase).toBe('ready'));
  expect(devices.getUserMedia).toHaveBeenCalledOnce();

  const pending = request();
  devices.getUserMedia.mockReturnValueOnce(pending.promise);
  const starting = microphone.start();
  session.close();
  const late = microphoneStream();
  pending.resolve(late.stream);
  await starting;
  expect(late.track.stop).toHaveBeenCalledOnce();
  expect(microphone.view().status).toBe('idle');
});

it('stops all active microphone tracks when renewal fails', async () => {
  vi.useFakeTimers();
  const { microphone, devices } = fixture();
  const { session, transport } = sessionFixture(microphone);
  await session.open();
  const current = microphoneStream();
  const second = microphoneStream();
  const tracks = [...current.stream.getTracks(), ...second.stream.getTracks()];
  devices.getUserMedia.mockResolvedValueOnce({ getAudioTracks: () => tracks, getTracks: () => tracks } as MediaStream);
  await microphone.start();
  transport.renew.mockRejectedValueOnce(new HttpError(410, 'session-ended', 'A sessão terminou.'));
  await vi.advanceTimersByTimeAsync(5000);
  expect(session.view().phase).toBe('closed');
  expect(current.track.stop).toHaveBeenCalledOnce();
  expect(second.track.stop).toHaveBeenCalledOnce();
});
