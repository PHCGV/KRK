import type { MelodyEvent } from './domain';

// Presentation only. Scoring retains the original half-open time intervals.
export function visualBars(notes: MelodyEvent[]) {
  const result: MelodyEvent[] = [];
  for (const n of notes) {
    const prev = result.at(-1);
    if (n.bar_id && prev?.bar_id === n.bar_id && prev.midi === n.midi && n.start - prev.end <= .120001) {
      prev.end = n.end;
      prev.techniques = [...(prev.techniques ?? []), ...(n.techniques ?? [])];
    } else {
      result.push(n.bar_id ? { ...n, continuation: false } : n);
    }
  }
  return result;
}

interface PhraseScale {
  start: number;
  end: number;
  seconds: number;
}

export function phraseScales(bars: MelodyEvent[]): PhraseScale[] {
  if (!bars.some(n => n.bar_id)) return [];
  const groups: PhraseScale[] = [];
  let count = 0;
  for (const n of bars) {
    let group = groups.at(-1);
    if (!group || n.start - group.end >= .35) {
      group = { start: n.start, end: n.end, seconds: 8 };
      groups.push(group);
      count = 0;
    }
    group.end = n.end;
    count++;
    const ms = Math.round(1000 * (n.end - n.start));
    group.seconds = Math.min(group.seconds, ms < 120 ? 5 : ms < 160 ? 6 : 8);
    if (count >= 4 && count / (group.end - group.start) >= 4) group.seconds = Math.min(group.seconds, 6);
  }
  return groups;
}

// Use the song clock so seeking and replay choose the same scale. Blend
// only between groups, keeping the playhead fixed at 21.25% of the staff.
export function windowSeconds(groups: PhraseScale[], time: number) {
  let last: PhraseScale | undefined;
  for (const group of groups) {
    if (time < group.start) {
      if (!last) return group.seconds;
      const progress = Math.min(1, (time - last.end) / Math.min(1, group.start - last.end));
      return last.seconds + (group.seconds - last.seconds) * progress ** 2 * (3 - 2 * progress);
    }
    if (time <= group.end) return group.seconds;
    last = group;
  }
  return last?.seconds ?? 8;
}
