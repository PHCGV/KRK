import workletUrl from './pitch-worklet.js?worker&url';
import type { PitchFrame, Reference } from './scoring';

export function makeDemo(): Reference {
  return { schema: 'krk.stage1/v1', kind: 'prediction', version: 'synthetic-1', track_id: 'synthetic-three-notes', duration: 12,
    melody: Array.from({ length: 1200 }, (_, i) => {
      const t = i / 100;
      return { t, f0: t >= 1 && t < 3 ? 261.6256 : t >= 4 && t < 6 ? 329.6276 : t >= 7 && t < 9 ? 391.9954 : null, confidence: 1 };
    }) };
}

function demoBuffer(context: AudioContext, reference: Reference, cents = 0, delay = 0): AudioBuffer {
  const buffer = context.createBuffer(1, Math.ceil(reference.duration * context.sampleRate), context.sampleRate);
  const channel = buffer.getChannelData(0);
  let phase = 0;
  for (let i = 0; i < channel.length; i++) {
    const index = Math.floor((i / context.sampleRate - delay) * 100 + 1e-6);
    const hz = reference.melody[index]?.f0;
    if (hz) { phase += 2 * Math.PI * hz * 2 ** (cents / 1200) / context.sampleRate; channel[i] = .12 * Math.sin(phase); }
  }
  return buffer;
}

export class AudioSession {
  private context: AudioContext | null = null;
  private stream: MediaStream | null = null;
  private sources: AudioBufferSourceNode[] = [];
  private timeout: ReturnType<typeof setInterval> | null = null;
  private origin = 0;
  private offset = 0;
  private duration = 0;
  private lastMessage = 0;
  public actualDevice = '';

  get position(): number { return this.context ? Math.max(this.offset, Math.min(this.duration, this.offset + this.context.currentTime - this.origin)) : this.offset; }

  async start(options: { reference: Reference; audio?: ArrayBuffer; device: string; synthetic: boolean; cents: number; delay: number; latency: number; offset: number; onFrame: (frame: PitchFrame) => void; onLost: () => void; onEnd: () => void }) {
    await this.stop();
    const context = new AudioContext({ latencyHint: 'interactive' });
    this.context = context;
    this.offset = options.offset;
    this.duration = options.reference.duration;
    try {
      await context.audioWorklet.addModule(workletUrl);
      await context.resume();
      const analyzer = new AudioWorkletNode(context, 'krk-pitch');
      analyzer.connect(context.destination);
      if (!options.synthetic) {
        this.stream = await navigator.mediaDevices.getUserMedia({ audio: {
          deviceId: options.device ? { exact: options.device } : undefined,
          echoCancellation: false, noiseSuppression: false, autoGainControl: false,
        } });
        const track = this.stream.getAudioTracks()[0];
        this.actualDevice = track.getSettings().deviceId ?? options.device;
        track.onended = options.onLost;
        track.onmute = options.onLost;
        context.createMediaStreamSource(this.stream).connect(analyzer);
      }
      const backing = options.audio ? await context.decodeAudioData(options.audio.slice(0)) : demoBuffer(context, options.reference);
      if (Math.abs(backing.duration - options.reference.duration) > .2) throw new Error('A duração do áudio não corresponde à referência. Selecione a mesma gravação.');
      this.origin = context.currentTime + .2;
      this.lastMessage = context.currentTime;
      const source = context.createBufferSource();
      source.buffer = backing;
      const gain = context.createGain();
      gain.gain.value = options.audio ? .7 : .25;
      source.connect(gain).connect(context.destination);
      source.start(this.origin, this.offset);
      source.onended = options.onEnd;
      this.sources.push(source);
      if (options.synthetic) {
        const test = context.createBufferSource();
        test.buffer = demoBuffer(context, options.reference, options.cents, options.delay);
        test.connect(analyzer);
        test.start(this.origin, this.offset);
        this.sources.push(test);
      }
      analyzer.port.onmessage = (event: MessageEvent<PitchFrame>) => {
        this.lastMessage = context.currentTime;
        const frame = event.data;
        const t = frame.t - this.origin + this.offset - (options.synthetic ? 0 : options.latency);
        if (t >= this.offset && t <= this.duration) options.onFrame({ ...frame, t });
      };
      this.timeout = setInterval(() => {
        if (context.state !== 'running' || context.currentTime - this.lastMessage > 1) options.onLost();
      }, 500);
    } catch (error) {
      await this.stop();
      throw error;
    }
  }

  async stop() {
    this.offset = this.position;
    if (this.timeout) clearInterval(this.timeout);
    this.timeout = null;
    for (const source of this.sources) { source.onended = null; try { source.stop(); } catch { /* already ended */ } source.disconnect(); }
    this.sources = [];
    for (const track of this.stream?.getTracks() ?? []) { track.onended = null; track.onmute = null; track.stop(); }
    this.stream = null;
    const context = this.context;
    this.context = null;
    if (context && context.state !== 'closed') await context.close();
  }
}

/** Round-trip calibration from emitted clicks; does not align a sung performance. */
export async function calibrate(device: string): Promise<{ seconds: number; spreadMs: number; device: string }> {
  const context = new AudioContext({ latencyHint: 'interactive' });
  let stream: MediaStream | undefined;
  try {
    await context.audioWorklet.addModule(workletUrl);
    stream = await navigator.mediaDevices.getUserMedia({ audio: { deviceId: device ? { exact: device } : undefined, echoCancellation: false, noiseSuppression: false, autoGainControl: false } });
    await context.resume();
    const node = new AudioWorkletNode(context, 'krk-pitch', { processorOptions: { calibration: true } });
    context.createMediaStreamSource(stream).connect(node).connect(context.destination);
    const start = context.currentTime + .5;
    const expected = Array.from({ length: 5 }, (_, i) => start + i * .7);
    const detected: number[] = [];
    node.port.onmessage = (event: MessageEvent<{ kind: string; t: number }>) => {
      if (event.data.kind === 'pulse') detected.push(event.data.t);
    };
    for (const t of expected) {
      const oscillator = context.createOscillator(), gain = context.createGain();
      oscillator.frequency.value = 1000;
      gain.gain.setValueAtTime(0, t);
      gain.gain.linearRampToValueAtTime(.2, t + .005);
      gain.gain.exponentialRampToValueAtTime(.001, t + .045);
      oscillator.connect(gain).connect(context.destination);
      oscillator.start(t); oscillator.stop(t + .05);
    }
    await new Promise(resolve => setTimeout(resolve, 4400));
    const lags = expected.map(t => detected.find(d => d >= t - .04 && d < t + .4)).map((d, i) => d === undefined ? null : d - expected[i]).filter((x): x is number => x !== null).sort((a, b) => a - b);
    if (lags.length < 4) throw new Error('Não foi possível medir os pulsos. Use loopback ou aproxime o microfone do alto-falante e tente novamente.');
    const seconds = lags[Math.floor(lags.length / 2)];
    const spreadMs = (lags[lags.length - 1] - lags[0]) * 1000;
    if (seconds < 0 || spreadMs > 60) throw new Error('Calibração instável. Reduza o ruído e tente novamente.');
    return { seconds, spreadMs, device: stream.getAudioTracks()[0].getSettings().deviceId ?? device };
  } finally {
    stream?.getTracks().forEach(track => track.stop());
    await context.close();
  }
}
