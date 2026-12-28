import { expect, it } from 'vitest';
import { SoloScore, targetMidi } from './solo-score';
import { summarizeSegments } from './solo-results';
import { points } from './techniques';
import type { MelodyEvent } from './domain';

const n: MelodyEvent = {
  id: 'x',
  schema: 'krk.melody/v1',
  start: 0.5,
  end: 1.5,
  midi: 69,
  pitch_hz_median: 440,
  pitch_midi_float: 69,
  eligibility: 'eligible',
  lead_status: 'probable',
  source: 'lead-vocal-candidate',
  voiced_ratio: 1,
  confidence: {},
  curve: [{ t: 1, target_midi: 70, f0_hz: 466 }],
  techniques: [{ id: 0, kind: 'vibrato', start: 0.5, end: 1.5 }],
};
function sing(depth: number, version = 'studio-2.15') {
  const score = new SoloScore(() => {});
  score.setPrediction({
    duration: 2,
    version,
    practice: true,
    words: [],
    reading: [],
    melody: [],
    melody_events: [n],
    quality: { schema: 'krk.quality/v1' },
  });
  for (let repeat = 0; repeat < 2; repeat++) {
    score.startSegment();
    for (let i = 0; i < 100; i++) {
      const t = i / 50;
      score.add({
        position: t,
        capturedAt: t,
        f0: t >= 0.5 && t < 1.5 ? 440 * 2 ** ((depth * Math.sin(t * Math.PI * 10)) / 12) : null,
      });
    }
    score.endSegment();
  }
  return summarizeSegments(score.finalSegments()!)!;
}
it('keeps a straight bar and awards a reproduced oscillation once', () => {
  expect(targetMidi(n, 1)).toBe(69);
  const summary = sing(0.45);
  expect(summary.techniques).toHaveLength(1);
  expect(points(summary).total).toBe(105);
  expect(points(sing(0)).total).toBe(100);
  expect(points(sing(2)).bonus).toBe(0);
});

it('excludes incomplete opportunities and never scores a dropped input as a gesture', () => {
  const score = new SoloScore(() => {});
  score.setPrediction({
    version: 'studio-2.15',
    practice: true,
    words: [],
    reading: [],
    melody: [],
    melody_events: [n],
  });
  score.startSegment();
  for (let i = 0; i < 100; i++) {
    if (i > 45 && i < 60) continue;
    score.add({ position: i / 50, capturedAt: i / 50, f0: 440 });
  }
  score.endSegment();
  expect(score.view().techniques).toEqual([]);
  score.loseCapture();
  expect(score.finalSegments()).toBeUndefined();
});
it('never adds points to an incomplete or legacy result', () => {
  expect(points({ pitch: 100, rhythm: null, techniques: [[0, 'hold', 1]] })).toEqual({
    base: null,
    bonus: 0,
    total: null,
  });
  expect(points({ pitch: 100, rhythm: 100 })).toEqual({ base: 100, bonus: 0, total: 100 });
});

it('scores an energy reattack on the same pitch only with a second entrance', () => {
  const rhythm = (again: boolean) => {
    const score = new SoloScore(() => {});
    const notes = [
      { ...n, end: 1, attack: true, techniques: [] },
      { ...n, id: 'y', start: 1, attack: true, techniques: [] },
    ];
    score.setPrediction({
      version: 'studio-2.15',
      practice: true,
      words: [],
      reading: [],
      melody: [],
      melody_events: notes,
    });
    score.startSegment();
    for (let i = 0; i < 100; i++)
      score.add({
        position: i / 50,
        capturedAt: i / 50,
        f0: i >= 25 && i < 75 ? 440 : null,
        rms: again && i === 49 ? 0.01 : 0.1,
      });
    score.endSegment();
    return score.view().rhythm;
  };
  expect(rhythm(true)).toEqual(100);
  expect(rhythm(false)).toEqual(50);
});

it('scores a phrase map against its displayed note and keeps the 105 cap', () => {
  expect(points(sing(0.45, 'studio-2.16')).total).toBe(105);
  expect(points(sing(0, 'studio-2.16')).total).toBe(100);
});
