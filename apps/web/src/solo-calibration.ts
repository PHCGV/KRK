import type { ActiveMicrophone } from './solo-microphone';

export type CalibrationOutcome =
  | { status: 'success'; seconds: number; spreadMs: number }
  | { status: 'unstable' }
  | { status: 'missing-pulses' };

export type CalibrationView =
  | { status: 'success'; seconds: number; spreadMs: number; deviceId: string }
  | { status: 'idle' | 'running' | 'cancelled' | 'failed' | 'unstable' | 'missing-pulses' };

export const initialCalibrationView: CalibrationView = { status: 'idle' };

export function classifyPulses(expected: readonly number[], detected: readonly number[]): CalibrationOutcome {
  const lags = expected.flatMap(pulse => {
    const onset = detected.find(time => time >= pulse - .04 && time < pulse + .4);
    return onset === undefined ? [] : [onset - pulse];
  }).sort((a, b) => a - b);
  if (lags.length < 4) return { status: 'missing-pulses' };
  const seconds = lags[Math.floor(lags.length / 2)];
  const spreadMs = (lags[lags.length - 1] - lags[0]) * 1000;
  if (seconds < 0 || spreadMs > 60) return { status: 'unstable' };
  return { status: 'success', seconds, spreadMs };
}

export class SoloCalibration {
  private input?: ActiveMicrophone;
  private run?: AbortController;
  private state = initialCalibrationView;

  constructor(
    private readonly measure: (stream: MediaStream, signal: AbortSignal) => Promise<CalibrationOutcome>,
    private readonly changed: (view: CalibrationView) => void,
  ) {}

  view() { return this.state; }

  setInput(input: ActiveMicrophone | undefined) {
    if (this.input === input) return;
    this.input = input;
    this.release();
    this.update(initialCalibrationView);
  }

  async start(pauseInstrumental: () => void) {
    const input = this.input;
    if (!input || this.run) return;
    const run = new AbortController();
    this.run = run;
    try {
      pauseInstrumental();
      if (this.run !== run) return;
      this.update({ status: 'running' });
      const outcome = await this.measure(input.stream, run.signal);
      if (this.run === run) {
        this.update(outcome.status === 'success' ? { ...outcome, deviceId: input.deviceId } : outcome);
      }
    } catch {
      if (this.run === run) this.update({ status: 'failed' });
    } finally {
      if (this.run === run) this.run = undefined;
    }
  }

  cancel() {
    if (!this.run) return;
    this.release();
    this.update({ status: 'cancelled' });
  }

  private release() {
    const run = this.run;
    this.run = undefined;
    run?.abort();
  }

  private update(view: CalibrationView) {
    this.state = view;
    this.changed(view);
  }
}
