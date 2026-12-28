import { afterEach, expect, it, vi } from 'vitest';
import { mapVoicePosition, SoloVoice, type VoiceClock, type VoiceFrame, type VoiceObserver } from './solo-voice';
import { attachSoloVoice } from './solo-voice-audio';

afterEach(() => vi.useRealTimers());

it('maps the capture window center to the instrumental, rather than using message arrival as the position', () => {
  const clock = { contextTime: 22.2, position: 7.2, duration: 50, rate: 1 };
  expect(mapVoicePosition(22.1, clock)).toBeCloseTo(7.1, 8);
  expect(mapVoicePosition(22.1, { ...clock, rate: 2 })).toBeCloseTo(7, 8);
  expect(mapVoicePosition(21, clock)).toBeUndefined();
  expect(mapVoicePosition(22.201, clock)).toBeUndefined();
});

function fixture(observations?: ConstructorParameters<typeof SoloVoice>[2]) {
  const sample = { contextTime: 10, position: 3, duration: 60, rate: 1 };
  const clock: VoiceClock = { context: {} as AudioContext, sample: () => sample };
  const stream = {} as MediaStream;
  const observe = vi.fn<VoiceObserver>().mockResolvedValue(undefined);
  const voice = new SoloVoice(observe, vi.fn(), observations);
  return { clock, sample, stream, observe, voice };
}

const frame = (t: number, f0: number | null = 440): VoiceFrame => ({ t, f0 });

it('clears estimates on pause, seek, calibration, microphone replacement and session exit', () => {
  vi.useFakeTimers();
  const { clock, sample, stream, observe, voice } = fixture();
  voice.setInput({ stream, deviceId: 'first' });
  expect(observe).not.toHaveBeenCalled();
  voice.setClock(clock);
  const first = observe.mock.calls[0];
  sample.contextTime = 10.12;
  sample.position = 3.12;
  first[3](frame(10.08));
  expect(voice.view()).toMatchObject({ status: 'voiced', f0: 440 });
  expect(voice.view()).toHaveProperty('position', expect.closeTo(3.08));

  voice.setClock(undefined);
  expect(first[2].aborted).toBe(true);
  first[3](frame(10.1));
  expect(voice.view().status).toBe('idle');

  sample.position = 20;
  voice.setClock(clock);
  const afterSeek = observe.mock.calls[1];
  afterSeek[3](frame(10.11));
  expect(voice.view().status).toBe('waiting');
  sample.contextTime = 10.25;
  sample.position = 20.13;
  afterSeek[3](frame(10.2));
  expect(voice.view()).toHaveProperty('position', expect.closeTo(20.08));

  voice.setBlocked(true);
  expect(afterSeek[2].aborted).toBe(true);
  afterSeek[3](frame(10.22));
  expect(voice.view().status).toBe('idle');
  voice.setBlocked(false);

  const previousInput = observe.mock.calls[2];
  const replacement = {} as MediaStream;
  voice.setInput({ stream: replacement, deviceId: 'second' });
  expect(previousInput[2].aborted).toBe(true);
  const current = observe.mock.calls[3];
  expect(current[1]).toBe(replacement);
  sample.contextTime = 10.45;
  sample.position = 20.33;
  previousInput[3](frame(10.39));
  expect(voice.view().status).toBe('waiting');
  current[3](frame(10.4, null));
  expect(voice.view().status).toBe('silent');

  voice.close();
  expect(current[2].aborted).toBe(true);
  current[3](frame(10.42));
  expect(voice.view().status).toBe('idle');
});

it('emits all valid timed frames for evaluation even when the display still shows an older sample', () => {
  vi.useFakeTimers();
  const observations = { start: vi.fn(), frame: vi.fn(), end: vi.fn() };
  const { clock, sample, stream, observe, voice } = fixture(observations);
  voice.setInput({ stream, deviceId: 'test' });
  voice.setClock(clock);
  const accept = observe.mock.calls[0][3];
  sample.contextTime = 10.12;
  sample.position = 3.12;
  accept(frame(10.04, 440));
  accept(frame(10.06, 450));
  accept(frame(10.08, 460));
  expect(voice.view()).toMatchObject({ f0: 440 });
  expect(observations.frame.mock.calls.map(([value]) => value.f0)).toEqual([440, 450, 460]);
  expect(observations.frame.mock.calls[2][0]).toMatchObject({ capturedAt: 10.08, position: expect.closeTo(3.08) });
  voice.setClock(undefined);
  accept(frame(10.1));
  expect(observations.frame).toHaveBeenCalledTimes(3);
  expect(observations.end).toHaveBeenCalledWith('interrupted');
});

it('rejects out-of-order frames and expires a stale display', async () => {
  vi.useFakeTimers();
  const { clock, sample, stream, observe, voice } = fixture();
  voice.setInput({ stream, deviceId: 'test' });
  voice.setClock(clock);
  const accept = observe.mock.calls[0][3];
  sample.contextTime = 10.2;
  accept(frame(10.16));
  accept(frame(10.14, null));
  expect(voice.view().status).toBe('voiced');
  await vi.advanceTimersByTimeAsync(450);
  expect(voice.view().status).toBe('waiting');
  voice.close();
});

it('drops a late detector setup failure from a superseded input', async () => {
  const { clock, stream, observe, voice } = fixture();
  let reject!: (error: Error) => void;
  observe.mockReturnValueOnce(new Promise((_, failure) => { reject = failure; }));
  voice.setInput({ stream, deviceId: 'first' });
  voice.setClock(clock);
  voice.setInput({ stream: {} as MediaStream, deviceId: 'second' });
  reject(new Error('Cancelled detector'));
  await Promise.resolve();
  expect(voice.view().status).toBe('waiting');
  voice.close();
});

it('uses the original stream and disconnects the zero-gain graph when the episode is cancelled', async () => {
  const source = { connect: vi.fn(), disconnect: vi.fn() };
  const mute = { gain: { value: 1 }, connect: vi.fn(), disconnect: vi.fn() };
  const detector = {
    port: { close: vi.fn(), onmessage: null as null | ((event: { data: unknown }) => void) },
    connect: vi.fn(), disconnect: vi.fn(), onprocessorerror: null,
  };
  const context = {
    audioWorklet: { addModule: vi.fn().mockResolvedValue(undefined) },
    createGain: vi.fn(() => mute), createMediaStreamSource: vi.fn(() => source), destination: {},
  };
  vi.stubGlobal('AudioWorkletNode', class { constructor() { return detector; } });
  const stream = {} as MediaStream;
  const abort = new AbortController();
  const accepted = vi.fn();
  try {
    await attachSoloVoice(context as unknown as AudioContext, stream, abort.signal, accepted, vi.fn());
    expect(context.createMediaStreamSource).toHaveBeenCalledExactlyOnceWith(stream);
    expect(source.connect).toHaveBeenCalledExactlyOnceWith(detector);
    expect(detector.connect).toHaveBeenCalledExactlyOnceWith(mute);
    expect(mute.gain.value).toBe(0);
    detector.port.onmessage?.({ data: { t: 1, f0: 440, confidence: .99, capture: 'ok' } });
    detector.port.onmessage?.({ data: { t: 2, f0: null, capture: 'ok' } });
    detector.port.onmessage?.({ data: { t: 3, f0: -1 } });
    expect(accepted.mock.calls).toEqual([[frame(1)], [frame(2, null)]]);
    abort.abort();
    expect(detector.port.onmessage).toBeNull();
    expect(detector.port.close).toHaveBeenCalledOnce();
    expect(source.disconnect).toHaveBeenCalledOnce();
  } finally {
    abort.abort();
    vi.unstubAllGlobals();
  }
});
