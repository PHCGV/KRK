import type { ActiveMicrophone } from './solo-microphone';

export interface InstrumentalSample {
  contextTime: number;
  position: number;
  duration: number;
  rate: number;
}

export interface VoiceClock {
  context: AudioContext;
  sample(): InstrumentalSample | undefined;
}

export interface VoiceFrame { t: number; f0: number | null; rms?:number }
export interface TimedVoiceFrame { capturedAt: number; position: number; f0: number | null; rms?:number }

interface VoiceObservations {
  start(): void;
  frame(frame: TimedVoiceFrame): void;
  end(reason: 'interrupted' | 'lost'): void;
}
export type VoiceView =
  | { status: 'idle' | 'waiting' | 'unavailable' }
  | { status: 'silent'; position: number }
  | { status: 'voiced'; position: number; f0: number };

export type VoiceObserver = (
  context: AudioContext, stream: MediaStream, signal: AbortSignal,
  onFrame: (frame: VoiceFrame) => void, onError: () => void,
) => Promise<void>;

export const initialVoiceView: VoiceView = { status: 'idle' };
const maxFrameAge = .4;
const displayInterval = .08;

/** Project the center of the YIN window back from a simultaneous instrumental sample.
 * Both timestamps use the instrumental's AudioContext. Subtract only the measured residual acoustic delay.
 */
export function mapVoicePosition(capturedAt: number, sample: InstrumentalSample, residual = 0) {
  const elapsed = sample.contextTime - capturedAt;
  if (!Number.isFinite(elapsed) || elapsed < 0 || elapsed > maxFrameAge) return;
  const position = sample.position - (elapsed + residual) * sample.rate;
  if (Number.isFinite(position) && position >= 0 && position <= sample.duration) return position;
}

export class SoloVoice {
  private input?: ActiveMicrophone;
  private clock?: VoiceClock;
  private observer?: AbortController;
  private expiration?: ReturnType<typeof setTimeout>;
  private delay = 0;
  setDelay(seconds: number) {
    this.delay = Number.isFinite(seconds) && seconds >= 0 ? seconds : 0;
  }
  private blocked = false;
  private closed = false;
  private state = initialVoiceView;

  constructor(private readonly observe: VoiceObserver, private readonly changed: (state: VoiceView) => void,
    private readonly observations?: VoiceObservations) {}

  view() { return this.state; }

  setInput(input: ActiveMicrophone | undefined) {
    if (this.input === input || this.closed) return;
    this.input = input;
    this.refresh();
  }

  setClock(clock: VoiceClock | undefined) {
    if (this.clock === clock || this.closed) return;
    this.clock = clock;
    this.refresh();
  }

  setBlocked(blocked: boolean) {
    if (this.blocked === blocked || this.closed) return;
    this.blocked = blocked;
    this.refresh();
  }

  close() {
    this.closed = true;
    this.stop();
    this.input = undefined;
    this.clock = undefined;
    this.update(initialVoiceView);
  }

  private refresh() {
    this.stop();
    const { clock, input } = this;
    const origin = clock?.sample();
    if (this.blocked || !origin || !clock || !input) {
      this.update(initialVoiceView);
      return;
    }

    const observer = new AbortController();
    this.observer = observer;
    this.update({ status: 'waiting' });
    this.observations?.start();
    let lastFrame = origin.contextTime;
    let displayedAt = -Infinity;
    let receiving = true;
    const failed = () => {
      if (observer.signal.aborted) return;
      this.stop('lost');
      this.update({ status: 'unavailable' });
    };

    void this.observe(clock.context, input.stream, observer.signal, frame => {
      if (observer.signal.aborted || frame.t <= lastFrame) return;
      const sample = clock.sample();
      const position = sample && mapVoicePosition(frame.t, sample, this.delay);
      if (position === undefined) return;

      lastFrame = frame.t;
      clearTimeout(this.expiration);
      this.expiration = setTimeout(() => {
        receiving = false;
        this.observations?.end('lost');
        this.update({ status: 'waiting' });
      }, maxFrameAge * 1000);
      if (!receiving) {
        receiving = true;
        this.observations?.start();
      }
      this.observations?.frame({ capturedAt: frame.t, position, f0: frame.f0, ...(frame.rms==null?{}:{rms:frame.rms}) });
      const status = frame.f0 === null ? 'silent' : 'voiced';
      if (status === this.state.status && frame.t - displayedAt < displayInterval) return;
      displayedAt = frame.t;
      this.update(frame.f0 === null ? { status: 'silent', position } : { status: 'voiced', position, f0: frame.f0 });
    }, failed).catch(failed);
  }

  private stop(reason: 'interrupted' | 'lost' = 'interrupted') {
    const observer = this.observer;
    this.observer = undefined;
    clearTimeout(this.expiration);
    if (observer) {
      observer.abort();
      this.observations?.end(reason);
    }
  }

  private update(state: VoiceView) {
    if (state.status === 'idle' && this.state.status === 'idle') return;
    this.state = state;
    this.changed(state);
  }
}
