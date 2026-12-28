// Bundle the laboratory worklet with its YIN dependency as a same-origin asset.
import workletUrl from '../../../experiments/stage-1/web/src/pitch-worklet.js?worker&url';
import type { VoiceFrame, VoiceObserver } from './solo-voice';

const modules = new WeakMap<AudioContext, Promise<void>>();

function loadDetector(context: AudioContext) {
  const loaded = modules.get(context);
  if (loaded) return loaded;
  const worklet = context.audioWorklet.addModule(workletUrl).catch((error: unknown) => {
    modules.delete(context);
    throw error;
  });
  modules.set(context, worklet);
  return worklet;
}

function readFrame(value: unknown): VoiceFrame | undefined {
  if (!value || typeof value !== 'object' || !('t' in value) || !('f0' in value)) return;
  const { t, f0 } = value;
  if (typeof t !== 'number' || !Number.isFinite(t)) return;
  if (f0 === null || (typeof f0 === 'number' && Number.isFinite(f0) && f0 > 0)) return { t, f0, rms: 'rms' in value && typeof value.rms==='number' && Number.isFinite(value.rms) ? value.rms : undefined };
}

export const attachSoloVoice: VoiceObserver = async (context, stream, signal, onFrame, onError) => {
  signal.throwIfAborted();
  await loadDetector(context);
  signal.throwIfAborted();

  let input: MediaStreamAudioSourceNode | undefined;
  let detector: AudioWorkletNode | undefined;
  let mute: GainNode | undefined;

  function release() {
    if (detector) {
      detector.port.onmessage = null;
      detector.port.close();
      detector.onprocessorerror = null;
      detector.disconnect();
    }
    input?.disconnect();
    mute?.disconnect();
  }

  signal.addEventListener('abort', release, { once: true });
  try {
    input = context.createMediaStreamSource(stream);
    detector = new AudioWorkletNode(context, 'krk-pitch', { channelCount: 1, channelCountMode: 'explicit', processorOptions: { studio: true } });
    mute = context.createGain();
    mute.gain.value = 0;
    detector.port.onmessage = ({ data }: MessageEvent<unknown>) => {
      const frame = readFrame(data);
      if (frame && !signal.aborted) onFrame(frame);
    };
    detector.onprocessorerror = onError;
    input.connect(detector);
    detector.connect(mute);
    mute.connect(context.destination);
  } catch (error) {
    signal.removeEventListener('abort', release);
    release();
    throw error;
  }
};
