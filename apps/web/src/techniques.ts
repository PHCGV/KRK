import type { MelodyEvent } from './domain';
import type { TimedVoiceFrame } from './solo-voice';

export const actions = {
  vibrato: 'Oscile suavemente a voz',
  scoop: 'Comece mais grave e suba',
  fall: 'Desça no final',
  up: 'Deslize para cima',
  down: 'Deslize para baixo',
  hold: 'Segure a voz',
  accent: 'Comece com firmeza',
  melisma: 'Mude de nota na mesma sílaba',
  breath: 'Respire aqui',
};
export type Kind = keyof typeof actions;
export interface Cue {
  id?: number;
  kind: Kind;
  start: number;
  end: number;
}
export type Award = [number, Kind, number];
type Measures = { pitch: number | null; rhythm: number | null; techniques?: Award[] };
const round = (n: number) => Math.round(n * 10) / 10;
export function points(m: Measures) {
  const base = m.pitch == null || m.rhythm == null ? null : 0.7 * m.pitch + 0.3 * m.rhythm;
  const a = m.techniques;
  const bonus = base != null && a?.length ? round((5 * a.reduce((sum, x) => sum + x[2], 0)) / a.length) : 0;
  const legacy = a === undefined;
  const shown = base == null ? null : legacy ? Math.round(base) : round(base);
  return { base: shown, bonus, total: shown == null ? null : round(shown + bonus) };
}
export function uniqueAwards(awards: Award[]) {
  const seen = new Set<number>();
  return awards.filter(([id]) => !seen.has(id) && seen.add(id));
}
const mean = (v: number[]) => v.reduce((a, b) => a + b, 0) / v.length;
const deviation = (f: number, hz: number) => {
  const midi = 12 * Math.log2(f / hz);
  return midi - 12 * Math.round(midi / 12);
};
function quality(kind: Kind, frames: TimedVoiceFrame[], hz: number) {
  const voiced = frames.filter((f) => f.f0 != null);
  if (voiced.length < 3 || voiced.length < frames.length * 0.75) return 0;
  const y = voiced.map((f) => deviation(f.f0!, hz));
  const center = mean(y);
  const stable = y.filter((v) => Math.abs(v) < 0.5).length / y.length;
  const span = voiced.at(-1)!.position - voiced[0].position;
  if (kind === 'vibrato') {
    const amplitude = Math.sqrt(mean(y.map((v) => (v - center) ** 2)));
    if (span < 0.36 || Math.abs(center) > 0.4 || amplitude < 0.115 || amplitude > 0.68) return 0;
    let best = 0;
    for (let rate = 3.75; rate <= 8; rate += 0.25) {
      let x = 0,
        z = 0;
      voiced.forEach(({ position }, i) => {
        const a = 2 * Math.PI * rate * position;
        x += (y[i] - center) * Math.cos(a);
        z += (y[i] - center) * Math.sin(a);
      });
      best = Math.max(best, (2 * (x * x + z * z)) / (y.length * amplitude) ** 2);
    }
    return best >= 0.72 ? 1 : best >= 0.55 ? 0.5 : 0;
  }
  if (kind === 'hold') return stable >= 0.9 ? 1 : stable >= 0.75 ? 0.5 : 0;
  if (kind === 'accent') {
    const level = voiced.map((f) => f.rms ?? 0);
    return stable > 0.65 &&
      mean(level.slice(0, 2)) > 1.5 * mean(level.slice(-2)) &&
      Math.max(...level) > 0.008
      ? 1
      : 0;
  }
  const first = mean(y.slice(0, 2)),
    last = mean(y.slice(-2));
  const sign = kind === 'fall' || kind === 'down' ? -1 : 1;
  const smooth = y.slice(1).filter((v, i) => (v - y[i]) * sign >= -0.13).length / (y.length - 1);
  return smooth >= 0.7 &&
    Math.abs(kind === 'fall' ? first : last) < 0.55 &&
    (last - first) * sign > 0.65 &&
    Math.abs(last - first) < 5
    ? 1
    : 0;
}

// Only finish an opportunity after its whole interval was observable in this take.
export function assess(notes: MelodyEvent[], frames: TimedVoiceFrame[], until: number) {
  const awards: Award[] = [];
  let correction = 0;
  if (!frames.length) return { awards, correction };
  let index = 0;
  for (let j = 0; j < notes.length; j++) {
    const n = notes[j];
    if (n.start > until) break;
    for (const c of n.techniques ?? []) {
      if (c.id == null || c.start < frames[0].position - 0.025 || c.end > until) continue;
      while (index < frames.length && frames[index].position < n.start) index++;
      const slice: TimedVoiceFrame[] = [];
      for (let i = index; i < frames.length && frames[i].position < c.end; i++)
        if (frames[i].position >= c.start) slice.push(frames[i]);
      if (slice.length < 3) {
        awards.push([c.id, c.kind, 0]);
        continue;
      }
      let q = quality(c.kind, slice, n.pitch_hz_median);
      if (c.kind === 'melisma') {
        const prev = notes[j - 1];
        const before = frames.slice(Math.max(0, index - 4), index);
        q =
          prev &&
          before.length >= 2 &&
          quality('hold', before, prev.pitch_hz_median) > 0 &&
          quality('hold', slice, n.pitch_hz_median) > 0
            ? 1
            : 0;
      }
      awards.push([c.id, c.kind, q]);
      if (q && ['vibrato', 'scoop', 'up', 'down', 'fall'].includes(c.kind)) {
        const sung = slice.filter((f) => f.f0 != null).map((f) => deviation(f.f0!, n.pitch_hz_median));
        const target =
          c.kind === 'vibrato' ? mean(sung) : mean(c.kind === 'fall' ? sung.slice(0, 2) : sung.slice(-2));
        correction += sung.reduce(
          (s, x) => s + Math.max(0, Math.min(1, Math.abs(x)) - Math.abs(target)) * q,
          0,
        );
      }
    }
  }
  return { awards, correction };
}
