import type { TimedVoiceFrame } from './solo-voice';
import { maxCaptureGap, type SoloScoreView } from './solo-score';

export function inputLevel(samples: Float32Array) {
  let power = 0,
    peak = 0;
  for (const sample of samples) {
    power += sample * sample;
    peak = Math.max(peak, Math.abs(sample));
  }
  const db = Math.round(10 * Math.log10(Math.max(power / samples.length, 1e-8)));
  return { db, state: peak >= 0.99 ? 'peak' : db < -55 ? 'quiet' : 'signal' } as const;
}

export const categories = { l: 'Letra', n: 'Notas', m: 'Microfone', p: 'Pontuação' };
export interface BetaMark {
  seconds: number;
  issue: string;
  capture: string;
  score: SoloScoreView;
}

// Session-only aggregates. No PCM, frequency trace, profile or device identifiers.
export class BetaSession {
  constructor(readonly scoringVersion?: string) {}
  private frames = 0;
  private pitched = 0;
  private gaps = 0;
  private losses = 0;
  private last?: number;
  calibrationMs: number | null = null;
  readonly marks: BetaMark[] = [];

  frame(frame: TimedVoiceFrame) {
    if (this.last != null && frame.capturedAt - this.last > maxCaptureGap) this.gaps++;
    this.last = frame.capturedAt;
    this.frames++;
    if (frame.f0 != null) this.pitched++;
  }

  end(reason: 'interrupted' | 'lost') {
    this.last = undefined;
    if (reason === 'lost') this.losses++;
  }

  summary() {
    return { frames: this.frames, pitched: this.pitched, gaps: this.gaps, losses: this.losses };
  }
}
