import { afterEach, expect, it, vi } from 'vitest';
import worklet from './solo-calibration.worklet.js?raw';
import { classifyPulses, SoloCalibration, type CalibrationOutcome } from './solo-calibration';
import { measureSoloLatency } from './solo-calibration-audio';
import { SoloMicrophoneCapture } from './solo-microphone';
import { SoloSessionController, type SoloSessionSnapshot } from './solo-session';

afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals(); });

const expected = [1, 1.7, 2.4, 3.1, 3.8];

it('uses the laboratory pulse windows, minimum count, median and maximum spread', () => {
  const stable = classifyPulses(expected, [1.04, 1.75, 2.445, 3.152, 4.5]);
  expect(stable.status).toBe('success');
  if (stable.status !== 'success') throw new Error('Expected a stable result');
  expect(stable.seconds).toBeCloseTo(.05, 5);
  expect(stable.spreadMs).toBeCloseTo(12, 5);
  expect(classifyPulses(expected, [1.04, 1.745, 2.44, 3.51])).toEqual({ status: 'missing-pulses' });
  expect(classifyPulses(expected, [1.045, 1.77, 2.55, 3.16, 3.854])).toEqual({ status: 'unstable' });
  expect(classifyPulses(expected, expected.map(time => time - .025))).toEqual({ status: 'unstable' });
});

it('samples raw PCM on the audio clock and sends only timestamps, leaving output silent', () => {
  const messages: number[] = [];
  const sent = { postMessage: (time: number) => messages.push(time) };
  class Processor { port = sent; }
  const ctor = new Function('AudioWorkletProcessor', 'sampleRate', 'registerProcessor',
    `let currentTime = 2; ${worklet}\nreturn (time) => { currentTime = time; };`);
  let detector!: { process(inputs: Float32Array[][], outputs: Float32Array[][]): boolean };
  const setTime = ctor(Processor, 48000, (name: string, type: new () => typeof detector) => {
    expect(name).toBe('krk-calibration-pulse');
    detector = new type();
  });
  const samples = new Float32Array(128);
  const output = new Float32Array(128);
  samples[48] = .25;
  detector.process([[samples]], [[output]]);
  setTime(2.1);
  detector.process([[samples]], [[output]]);
  setTime(2.7);
  detector.process([[samples]], [[output]]);
  expect(messages).toEqual([2.001, 2.701]);
  expect(output.every(sample => sample === 0)).toBe(true);
});

const success = { status: 'success', seconds: .05, spreadMs: 12 } satisfies CalibrationOutcome;

function deferred<T>() {
  let resolve!: (value: T) => void;
  const result = new Promise<T>(done => { resolve = done; });
  return { result, resolve };
}

it('starts only for the active input, pauses first, and invalidates on input replacement', async () => {
  const stream = {} as MediaStream;
  const trace: string[] = [];
  const measure = vi.fn(async (input: MediaStream) => {
    expect(input).toBe(stream);
    trace.push('measure');
    return success;
  });
  const calibration = new SoloCalibration(measure, vi.fn());
  const pause = () => trace.push('pause');

  await calibration.start(pause);
  expect(trace).toEqual([]);
  const input = { stream, deviceId: 'mic-a' };
  calibration.setInput(input);
  await calibration.start(pause);
  expect(trace).toEqual(['pause', 'measure']);
  expect(calibration.view()).toEqual({ ...success, deviceId: 'mic-a' });
  calibration.setInput(input);
  expect(calibration.view().status).toBe('success');
  calibration.setInput({ stream, deviceId: 'mic-b' });
  expect(calibration.view().status).toBe('idle');
});

it('aborts pending work on cancellation or input loss and ignores the old result', async () => {
  const stream = {} as MediaStream;
  const old = deferred<CalibrationOutcome>();
  const fresh = deferred<CalibrationOutcome>();
  const measure = vi.fn<(stream: MediaStream, signal: AbortSignal) => Promise<CalibrationOutcome>>()
    .mockReturnValueOnce(old.result).mockReturnValueOnce(fresh.result);
  const calibration = new SoloCalibration(measure, vi.fn());
  const pause = vi.fn();
  calibration.setInput({ stream, deviceId: 'mic-a' });
  const first = calibration.start(pause);
  await calibration.start(pause);
  expect(pause).toHaveBeenCalledOnce();
  calibration.cancel();
  expect(measure.mock.calls[0][1].aborted).toBe(true);
  expect(calibration.view().status).toBe('cancelled');
  const second = calibration.start(pause);
  calibration.setInput(undefined);
  expect(measure.mock.calls[1][1].aborted).toBe(true);
  old.resolve(success);
  fresh.resolve(success);
  await Promise.all([first, second]);
  expect(calibration.view()).toEqual({ status: 'idle' });
});

it('calibrates with the solo capture, leaves the backing paused and aborts on hiding', async () => {
  const track = Object.assign(new EventTarget(), {
    readyState: 'live', getSettings: () => ({ deviceId: 'existing-device' }), stop: vi.fn(),
  });
  const stream = { getAudioTracks: () => [track], getTracks: () => [track] } as unknown as MediaStream;
  const capture = vi.fn().mockResolvedValue(stream);
  const pending = deferred<CalibrationOutcome>();
  const measure = vi.fn<(input: MediaStream, signal: AbortSignal) => Promise<CalibrationOutcome>>()
    .mockResolvedValueOnce(success).mockReturnValueOnce(pending.result);
  const calibration = new SoloCalibration(measure, vi.fn());
  const microphone = new SoloMicrophoneCapture({ getUserMedia: capture,
    enumerateDevices: vi.fn().mockResolvedValue([]), addEventListener: vi.fn(), removeEventListener: vi.fn() },
  () => calibration.setInput(microphone.activeInput()));
  const media = { load: vi.fn(), arm: vi.fn(), pause: vi.fn(), play: vi.fn().mockResolvedValue(undefined), unload: vi.fn() };
  const snapshot: SoloSessionSnapshot = {
    id: 'session', track_id: 'track', publication_id: 'pub', config_version: 'v1', state: 'ready',
    lease_remaining_ms: 30000, artifacts: { instrumental: 'audio', prediction: 'prediction' },
  };
  const session = new SoloSessionController({
    id: 'session', trackId: 'track', media, now: () => 0, wallNow: () => 0,
    transport: { open: async () => snapshot, inspect: async () => snapshot, renew: async () => snapshot,
      end: async () => {}, prediction: async () => ({ schema: 'krk.prediction/v2', track_id: 'track',
        time_base: 'recording-start-seconds', words: [], melody: [], reading: [] }) },
    onChange: view => microphone.setReady(view.phase === 'ready'),
  });
  try {
    await session.open();
    await session.play();
    await microphone.start();
    await calibration.start(() => session.pause());
    expect(capture).toHaveBeenCalledOnce();
    expect(measure.mock.calls[0][0]).toBe(stream);
    expect(session.view()).toMatchObject({ phase: 'ready', playing: false });
    expect(media.pause).toHaveBeenCalledOnce();
    expect(media.play).toHaveBeenCalledOnce();
    expect(track.stop).not.toHaveBeenCalled();

    const second = calibration.start(() => session.pause());
    session.visibility(false);
    expect(measure.mock.calls[1][1].aborted).toBe(true);
    expect(track.stop).toHaveBeenCalledOnce();
    pending.resolve(success);
    await second;
    expect(calibration.view().status).toBe('idle');
    expect(media.play).toHaveBeenCalledOnce();
  } finally {
    session.close();
  }
});

function audioFixture() {
  const source = { connect: vi.fn(), disconnect: vi.fn() };
  const gain = () => ({ connect: vi.fn(), disconnect: vi.fn(), gain: {
    value: 1, setValueAtTime: vi.fn(), linearRampToValueAtTime: vi.fn(), exponentialRampToValueAtTime: vi.fn(),
  } });
  const gains = Array.from({ length: 6 }, gain);
  const oscillators = Array.from({ length: 5 }, () => ({
    frequency: { value: 0 }, connect: vi.fn(), disconnect: vi.fn(), start: vi.fn<(time: number) => void>(), stop: vi.fn(),
  }));
  const detector = {
    connect: vi.fn(), disconnect: vi.fn(),
    port: { onmessage: null as ((event: { data: number }) => void) | null, close: vi.fn() },
  };
  const context = {
    currentTime: .5, destination: {}, state: 'running',
    audioWorklet: { addModule: vi.fn().mockResolvedValue(undefined) },
    createMediaStreamSource: vi.fn(() => source), createGain: vi.fn(), createOscillator: vi.fn(),
    resume: vi.fn().mockResolvedValue(undefined), close: vi.fn().mockResolvedValue(undefined),
  };
  gains.forEach(value => context.createGain.mockReturnValueOnce(value));
  oscillators.forEach(value => context.createOscillator.mockReturnValueOnce(value));
  vi.stubGlobal('AudioContext', class { constructor() { return context; } });
  vi.stubGlobal('AudioWorkletNode', class { constructor() { return detector; } });
  return { context, source, detector, mute: gains[0], oscillators };
}

it('schedules five timed clicks, uses the existing stream, suppresses microphone output, and releases the graph', async () => {
  vi.useFakeTimers();
  const { context, source, detector, mute, oscillators } = audioFixture();
  const stream = {} as MediaStream;
  const result = measureSoloLatency(stream, new AbortController().signal);
  await vi.advanceTimersByTimeAsync(0);
  expect(context.createMediaStreamSource).toHaveBeenCalledExactlyOnceWith(stream);
  expect(source.connect).toHaveBeenCalledExactlyOnceWith(detector);
  expect(detector.connect).toHaveBeenCalledExactlyOnceWith(mute);
  expect(mute.gain.value).toBe(0);
  expect(mute.connect).toHaveBeenCalledExactlyOnceWith(context.destination);
  oscillators.forEach((oscillator, index) => {
    expect(oscillator.frequency.value).toBe(1000);
    expect(oscillator.start).toHaveBeenCalledOnce();
    expect(oscillator.start.mock.calls[0][0]).toBeCloseTo(expected[index], 8);
    detector.port.onmessage?.({ data: expected[index] + .05 });
  });
  await vi.advanceTimersByTimeAsync(4400);
  await expect(result).resolves.toMatchObject({ status: 'success' });
  expect(context.close).toHaveBeenCalledOnce();
  expect(source.disconnect).toHaveBeenCalledOnce();
  expect(detector.port.onmessage).toBeNull();
  expect(oscillators.every(node => node.disconnect.mock.calls.length === 1)).toBe(true);
});

it('cancels a graph during scheduling and does not start clicks from a late setup', async () => {
  vi.useFakeTimers();
  const pending = deferred<void>();
  const first = audioFixture();
  first.context.audioWorklet.addModule.mockReturnValueOnce(pending.result);
  const early = new AbortController();
  const result = expect(measureSoloLatency({} as MediaStream, early.signal)).rejects.toMatchObject({ name: 'AbortError' });
  early.abort();
  expect(first.context.close).toHaveBeenCalledOnce();
  pending.resolve();
  await result;
  expect(first.context.createOscillator).not.toHaveBeenCalled();

  const running = audioFixture();
  const later = new AbortController();
  const playing = expect(measureSoloLatency({} as MediaStream, later.signal)).rejects.toMatchObject({ name: 'AbortError' });
  await vi.advanceTimersByTimeAsync(0);
  later.abort();
  await playing;
  expect(running.context.close).toHaveBeenCalledOnce();
  expect(running.oscillators.every(node => node.stop.mock.calls.length === 2)).toBe(true);
});
