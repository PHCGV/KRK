export type PitchFrame = { t: number; f0: number | null; rms?: number; confidence?: number; capture?: 'ok' | 'lost'; clipped?: boolean; contract?: string; native_confidence?: number | null; voiced?: boolean; eligible?: boolean; detector?: string; policy_version?: string };
export type Reference = { schema: string; kind: string; track_id: string; version: string; duration: number; melody: PitchFrame[]; decision?: string };
export type ScoreConfig = { version: string; pitchWeight: number; rhythmWeight: number; pitchToleranceCents: number; rhythmToleranceSeconds: number };
export const SCORE_CONFIG: ScoreConfig = { version: 'experimental-1', pitchWeight: .7, rhythmWeight: .3, pitchToleranceCents: 100, rhythmToleranceSeconds: .4 };
export type Score = { state: 'scored' | 'silence' | 'no-reference' | 'capture-failure'; pitch: number | null; rhythm: number | null; aggregate: number | null; onsetMedianMs: number | null; coverage: number; clippedFrames: number; version: string };

export function octaveCents(actual: number, expected: number): number {
  const cents = 1200 * Math.log2(actual / expected);
  return ((cents + 600) % 1200 + 1200) % 1200 - 600;
}

export function frameEligible(frame: PitchFrame): boolean {
  if (!frame.f0 || !Number.isFinite(frame.f0)) return false;
  if (frame.contract !== undefined) return frame.contract === 'krk.pitch-frame/v2' && frame.eligible === true && frame.voiced === true && frame.native_confidence != null && Number.isFinite(frame.native_confidence) && frame.native_confidence >= 0 && frame.native_confidence <= 1 && Boolean(frame.policy_version);
  return Number.isFinite(frame.confidence ?? 1) && (frame.confidence ?? 1) >= .5;
}

export function referenceAt(reference: Reference, t: number): PitchFrame | undefined {
  let lo = 0, hi = reference.melody.length;
  while (lo < hi) { const mid = (lo + hi) >> 1; if (reference.melody[mid].t <= t) lo = mid + 1; else hi = mid; }
  const frame = reference.melody[Math.max(0, lo - 1)];
  return frame && Math.abs(frame.t - t) <= .06 && frameEligible(frame) ? frame : undefined;
}

function onsets(frames: PitchFrame[]): number[] {
  const result: number[] = [];
  let last: PitchFrame | undefined;
  for (const frame of frames) {
    if (frame.f0 && (!last?.f0 || frame.t - last.t > .15 || Math.abs(octaveCents(frame.f0, last.f0)) > 80)) {
      if (!result.length || frame.t - result[result.length - 1] > .12) result.push(frame.t);
    }
    last = frame;
  }
  return result;
}

export function evaluate(reference: Reference, frames: PitchFrame[], config = SCORE_CONFIG): Score {
  if (!Number.isFinite(config.pitchWeight) || !Number.isFinite(config.rhythmWeight) || config.pitchWeight < 0 || config.rhythmWeight < 0 || Math.abs(config.pitchWeight + config.rhythmWeight - 1) > .0001 || config.pitchToleranceCents <= 0 || config.rhythmToleranceSeconds <= 0) throw new Error('Pesos ou tolerâncias inválidos');
  const base: Score = { state: 'no-reference', pitch: null, rhythm: null, aggregate: null, onsetMedianMs: null, coverage: 0, clippedFrames: frames.filter(f => f.clipped).length, version: config.version };
  const validReference = reference.melody.filter(frameEligible);
  if (!validReference.length) return base;
  if (!frames.length || frames.some(f => f.capture === 'lost')) return { ...base, state: 'capture-failure' };
  let count = 0, voiced = 0, pitchSum = 0;
  for (const frame of frames) {
    const expected = referenceAt(reference, frame.t);
    if (!expected?.f0) continue;
    count++;
    if (!frame.f0) continue;
    voiced++;
    pitchSum += Math.max(0, 1 - Math.abs(octaveCents(frame.f0, expected.f0)) / config.pitchToleranceCents);
  }
  if (!count) return base;
  const until = frames[frames.length - 1].t;
  const expectedOnsets = onsets(reference.melody.filter(f => f.t <= until)).filter(t => referenceAt(reference, t)?.f0);
  const actualOnsets = onsets(frames).filter(t => referenceAt(reference, t) !== undefined);
  const unused = new Set(actualOnsets.map((_, i) => i));
  const delays: number[] = [];
  let rhythmSum = 0;
  for (const onset of expectedOnsets) {
    let best = -1, distance = .6;
    for (const i of unused) if (Math.abs(actualOnsets[i] - onset) < distance) { best = i; distance = Math.abs(actualOnsets[i] - onset); }
    if (best >= 0) {
      unused.delete(best);
      delays.push(actualOnsets[best] - onset);
      rhythmSum += Math.max(0, 1 - distance / config.rhythmToleranceSeconds);
    }
  }
  delays.sort((a, b) => a - b);
  const pitch = 100 * pitchSum / count;
  const rhythm = expectedOnsets.length ? 100 * rhythmSum / Math.max(expectedOnsets.length, actualOnsets.length) : null;
  const middle = delays.length / 2;
  const median = delays.length ? (delays[Math.floor(middle)] + delays[Math.ceil(middle) - 1]) / 2 : null;
  return { ...base, state: voiced ? 'scored' : 'silence', pitch, rhythm,
    aggregate: rhythm === null ? null : pitch * config.pitchWeight + rhythm * config.rhythmWeight,
    coverage: voiced / count, onsetMedianMs: median === null ? null : median * 1000 };
}

export function parseReference(value: unknown): Reference {
  if (!value || typeof value !== 'object') throw new Error('Referência JSON inválida');
  const data = value as Partial<Reference>;
  if (data.schema !== 'krk.stage1/v1' || !['prediction', 'reference'].includes(data.kind ?? '') || !data.track_id || !data.version || !Number.isFinite(data.duration) || data.duration! <= 0 || !Array.isArray(data.melody) || data.melody.length > 1_000_000) throw new Error('Contrato de referência incompatível');
  let last = -1;
  for (const frame of data.melody) {
    if (frame.contract !== undefined && (frame.contract !== 'krk.pitch-frame/v2' || typeof frame.eligible !== 'boolean' || typeof frame.voiced !== 'boolean' || !frame.policy_version || !['pyin', 'torchcrepe'].includes(frame.detector ?? '') || (frame.native_confidence != null && (!Number.isFinite(frame.native_confidence) || frame.native_confidence < 0 || frame.native_confidence > 1)) || (frame.eligible && !frameEligible(frame)))) throw new Error('Elegibilidade melódica inválida');
    if (!Number.isFinite(frame.t) || frame.t <= last || frame.t < 0 || frame.t > data.duration! || (frame.f0 !== null && (!Number.isFinite(frame.f0) || frame.f0 < 20 || frame.f0 > 5000)) || (frame.confidence !== undefined && (!Number.isFinite(frame.confidence) || frame.confidence < 0 || frame.confidence > 1))) throw new Error('Tempos, frequências ou confiança inválidos');
    last = frame.t;
  }
  return data as Reference;
}
