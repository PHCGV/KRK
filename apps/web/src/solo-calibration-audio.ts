import workletUrl from './solo-calibration.worklet.js?url&no-inline';
import { classifyPulses, type CalibrationOutcome } from './solo-calibration';

function waitForPulses(signal: AbortSignal) {
  signal.throwIfAborted();
  return new Promise<void>((resolve, reject) => {
    const timer = setTimeout(() => {
      signal.removeEventListener('abort', cancel);
      resolve();
    }, 4400);
    function cancel() {
      clearTimeout(timer);
      reject(signal.reason);
    }
    signal.addEventListener('abort', cancel, { once: true });
  });
}

export async function measureSoloLatency(stream: MediaStream, signal: AbortSignal): Promise<CalibrationOutcome> {
  signal.throwIfAborted();
  const context = new AudioContext({ latencyHint: 'interactive' });
  const oscillators: OscillatorNode[] = [];
  const pulseGains: GainNode[] = [];
  let input: MediaStreamAudioSourceNode | undefined;
  let detector: AudioWorkletNode | undefined;
  let mute: GainNode | undefined;
  let released = false;

  function release() {
    if (released) return;
    released = true;
    if (detector) {
      detector.port.onmessage = null;
      detector.port.close();
      detector.disconnect();
    }
    input?.disconnect();
    mute?.disconnect();
    for (const oscillator of oscillators) {
      try { oscillator.stop(); } catch { /* An oscillator may not have started when setup failed. */ }
      oscillator.disconnect();
    }
    pulseGains.forEach(gain => gain.disconnect());
    void context.close().catch(() => {});
  }

  signal.addEventListener('abort', release, { once: true });
  try {
    await Promise.all([context.resume(), context.audioWorklet.addModule(workletUrl)]);
    signal.throwIfAborted();

    input = context.createMediaStreamSource(stream);
    detector = new AudioWorkletNode(context, 'krk-calibration-pulse');
    mute = context.createGain();
    mute.gain.value = 0;
    input.connect(detector);
    detector.connect(mute);
    mute.connect(context.destination);

    const detected: number[] = [];
    detector.port.onmessage = ({ data }: MessageEvent<unknown>) => {
      if (typeof data === 'number' && Number.isFinite(data)) detected.push(data);
    };

    const start = context.currentTime + .5;
    const expected = Array.from({ length: 5 }, (_, index) => start + index * .7);
    for (const time of expected) {
      const oscillator = context.createOscillator();
      const gain = context.createGain();
      oscillators.push(oscillator);
      pulseGains.push(gain);
      oscillator.frequency.value = 1000;
      gain.gain.setValueAtTime(0, time);
      gain.gain.linearRampToValueAtTime(.2, time + .005);
      gain.gain.exponentialRampToValueAtTime(.001, time + .045);
      oscillator.connect(gain);
      gain.connect(context.destination);
      oscillator.start(time);
      oscillator.stop(time + .05);
    }

    await waitForPulses(signal);
    signal.throwIfAborted();
    return classifyPulses(expected, detected);
  } finally {
    signal.removeEventListener('abort', release);
    release();
  }
}
