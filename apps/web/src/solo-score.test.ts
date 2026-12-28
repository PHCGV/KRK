import { afterEach, expect, it, vi } from 'vitest';
import type { MelodyEvent, Prediction, Quality } from './domain';
import { SoloScore } from './solo-score';
import { SoloVoice, type VoiceClock, type VoiceObserver } from './solo-voice';

afterEach(() => vi.useRealTimers());

const passed: NonNullable<Quality['melody']> = { status: 'passed', reasons: [] };
const note: MelodyEvent = {
  schema: 'krk.melody/v1', id: 'note', start: 1, end: 1.6, pitch_hz_median: 440, pitch_midi_float: 69,
  curve: [], voiced_ratio: .9, confidence: {}, source: 'lead-vocal-candidate', lead_status: 'probable', eligibility: 'eligible',
};

function fixture(melody_events: MelodyEvent[] = [note], melody = passed) {
  const prediction: Prediction = { schema: 'krk.prediction/v2', words: [], reading: [], melody: [], melody_events,
    quality: { schema: 'krk.quality/v1', melody } };
  const score = new SoloScore(vi.fn());
  score.setPrediction(prediction);
  function feed(start: number, end: number, frequency: (time: number) => number | null) {
    for (let sample = Math.round(start * 50); sample <= Math.round(end * 50); sample++) {
      const time = sample / 50;
      score.add({ capturedAt: time + 5, position: time, f0: frequency(time) });
    }
  }
  return { score, feed };
}

it.each([220, 440, 880])('gives %d Hz the same pitch score and keeps rhythm independent', hz => {
  const { score, feed } = fixture();
  score.startSegment();
  feed(.5, 2, time => time >= 1 && time < 1.6 ? hz : null);
  score.endSegment();
  expect(score.view()).toMatchObject({ status: 'scored', pitch: 100, rhythm: 100 });
});

it('penalizes a 50-cent error while preserving an on-time attack', () => {
  const { score, feed } = fixture();
  score.startSegment();
  feed(.5, 2, time => time >= 1 && time < 1.6 ? 440 * 2 ** (50 / 1200) : null);
  score.endSegment();
  expect(score.view().pitch).toBeCloseTo(50, 6);
  expect(score.view().rhythm).toBe(100);
});

it('reduces rhythm for a 200 ms attack delay with no acoustic correction', () => {
  const { score, feed } = fixture();
  score.startSegment();
  feed(.5, 2, time => time >= 1.2 && time < 1.6 ? 440 : null);
  score.endSegment();
  expect(score.view().rhythm).toBeCloseTo(50, 6);
});

it('matches one attack to at most one expected event', () => {
  const { score, feed } = fixture([{ ...note, end: 1.24 }, { ...note, id: 'two', start: 1.3, end: 1.65 }]);
  score.startSegment();
  feed(.5, 2, time => time >= 1.16 && time < 1.66 ? 440 : null);
  score.endSegment();
  expect(score.view().rhythm).toBeCloseTo(30, 6);
});

it('keeps silence, an empty or ineligible reference, and capture loss distinct', () => {
  const { score, feed } = fixture();
  score.startSegment();
  feed(.5, 2, () => null);
  score.endSegment();
  expect(score.view()).toMatchObject({ status: 'silence', pitch: null, rhythm: null });
  score.loseCapture();
  expect(score.view()).toMatchObject({ status: 'capture-lost', pitch: null, rhythm: null });

  for (const [events, quality] of [
    [[{ ...note, eligibility: 'preview-only' }], passed],
    [[note], { status: 'failed', reasons: [] }],
    [[], passed],
  ] satisfies [MelodyEvent[], NonNullable<Quality['melody']>][]) {
    const missing = fixture(events, quality);
    missing.score.startSegment();
    missing.feed(.5, 2, () => 440);
    missing.score.endSegment();
    expect(missing.score.view()).toMatchObject({ status: 'no-reference', pitch: null, rhythm: null });
  }
});

it('does not charge silence in a gap between eligible notes or fabricate a score in a gap alone', () => {
  const { score, feed } = fixture([note, { ...note, id: 'later', start: 2.5, end: 3 }]);
  score.startSegment();
  feed(.5, 3.3, time => (time >= 1 && time < 1.6) || (time >= 2.5 && time < 3) ? 440 : null);
  score.endSegment();
  expect(score.view()).toMatchObject({ status: 'scored', pitch: 100, rhythm: 100 });

  score.startSegment();
  feed(1.7, 2.22, () => 660);
  score.endSegment();
  expect(score.view()).toMatchObject({ status: 'no-reference', pitch: null, rhythm: null });
});

it('does not combine scores across a seek, a timestamp gap or an interruption', () => {
  const { score, feed } = fixture([note, { ...note, id: 'later', start: 2.5, end: 3 }]);
  score.startSegment();
  feed(.5, 1.8, time => time >= 1 && time < 1.6 ? 490 : null);
  score.endSegment();
  expect(score.view().pitch).toBe(0);

  score.clear();
  expect(score.view()).toMatchObject({ status: 'idle', pitch: null, rhythm: null });
  score.startSegment();
  feed(2.2, 3.2, time => time >= 2.5 ? 440 : null);
  score.endSegment();
  expect(score.view()).toMatchObject({ status: 'scored', pitch: 100, rhythm: 100 });

  score.startSegment();
  feed(.5, 1.4, time => time >= 1 ? 490 : null);
  feed(2.15, 3.2, time => time >= 2.5 ? 440 : null);
  score.endSegment();
  expect(score.view()).toMatchObject({ status: 'scored', pitch: 100, rhythm: 100 });
});

it('scores only the current voice episode after the instrumental jumps', () => {
  vi.useFakeTimers();
  const { score } = fixture([note, { ...note, id: 'later', start: 2.5, end: 3 }]);
  const observe = vi.fn<VoiceObserver>().mockResolvedValue(undefined);
  const sample = { contextTime: 10, position: .5, duration: 30, rate: 1 };
  const clock: VoiceClock = { context: {} as AudioContext, sample: () => sample };
  const voice = new SoloVoice(observe, vi.fn(), {
    start: () => score.startSegment(), frame: frame => score.add(frame),
    end: reason => reason === 'lost' ? score.loseCapture() : score.endSegment(),
  });
  function play(start: number, end: number, contextStart: number, afterAttack: number, frequency: number) {
    const accept = observe.mock.lastCall![3];
    for (let index = start * 50; index <= end * 50; index++) {
      const position = index / 50;
      const t = contextStart + position - start;
      sample.contextTime = t + .02;
      sample.position = position + .02;
      accept({ t, f0: position < afterAttack ? null : frequency });
    }
  }

  voice.setInput({ stream: {} as MediaStream, deviceId: 'simulated' });
  voice.setClock(clock);
  play(.5, 1.8, 10, 1, 490);
  voice.setClock(undefined);
  expect(score.view().pitch).toBe(0);

  score.clear();
  sample.contextTime = 12;
  sample.position = 2.2;
  voice.setClock(clock);
  const oldObserver = observe.mock.calls[0][3];
  oldObserver({ t: 12.02, f0: 490 });
  play(2.2, 3.2, 12, 2.48, 440);
  voice.setClock(undefined);
  expect(score.view().pitch).toBeCloseTo(100, 6);
  voice.close();
});

it('keeps distinct segments across pauses, capture loss and a silent finish', () => {
  const { score, feed } = fixture([note, { ...note, id: 'last', start: 3, end: 3.8 }]);
  const prediction = { schema: 'krk.prediction/v2', duration: 4, words: [], reading: [], melody: [],
    melody_events: [note, { ...note, id: 'last', start: 3, end: 3.8 }],
    quality: { schema: 'krk.quality/v1' as const, melody: passed } };
  score.setPrediction(prediction);
  score.startSegment();
  feed(.8, 1.8, () => 490);
  score.endSegment();
  score.startSegment();
  feed(2.8, 4.1, time => time >= 3 && time < 3.8 ? 440 : null);
  score.endSegment();
  score.endSegment();
  score.startSegment();
  feed(2.8, 4.1, time => time >= 3 && time < 3.8 ? 440 : null);
  score.clear();
  score.startSegment();
  feed(1, 1.2, () => 440);
  score.loseCapture();
  expect(score.finalSegments()).toBeUndefined();
  score.startSegment();
  expect(score.finalSegments()).toBeUndefined();
  score.startSegment();
  feed(3.2, 3.8, () => null);
  const repeated = { start_seconds: 2.8, end_seconds: 4, pitch: 100, rhythm: 100 };
  expect(score.finalSegments()).toEqual([
    { start_seconds: .8, end_seconds: 1.8, pitch: 0, rhythm: 0 },
    repeated, repeated,
  ]);
});

it('closes before the first new frame after a capture timestamp gap', () => {
  const score = new SoloScore(vi.fn());
  score.setPrediction({ schema: 'krk.prediction/v2', duration: 4, words: [], reading: [], melody: [],
    melody_events: [note], quality: { schema: 'krk.quality/v1', melody: passed } });
  score.startSegment();
  score.add({ position: 1, capturedAt: 1, f0: 440 });
  score.add({ position: 1.1, capturedAt: 1.1, f0: 440 });
  score.add({ position: 1.3, capturedAt: 1.3, f0: 440 });
  score.add({ position: 1.4, capturedAt: 1.4, f0: 440 });
  expect(score.finalSegments()).toEqual([
    { start_seconds: 1, end_seconds: 1.1, pitch: 100, rhythm: null },
    { start_seconds: 1.3, end_seconds: 1.4, pitch: 100, rhythm: null },
  ]);
});

it('does not require a fresh attack when a consensus contour continues a note', () => {
  const { score, feed } = fixture([
    { ...note, end: 1.35 },
    { ...note, id: 'tail', start: 1.36, method: 'contour-consensus' },
  ]);
  score.startSegment();
  feed(.5, 2, time => time >= 1 && time < 1.6 ? 440 : null);
  score.endSegment();
  expect(score.view()).toMatchObject({ pitch: 100, rhythm: 100 });
});

it('uses the same attack detector on a Studio reference as on a continuous voice', () => {
  const score = new SoloScore(vi.fn());
  score.setPrediction({version:'studio-2.14', practice:true, words:[], reading:[], melody:[],
    melody_events: [
      {...note, end:1.3}, {...note, id:'same', start:1.3, end:1.7},
      {...note, id:'change', start:1.7, end:2.3, pitch_hz_median:523.25, pitch_midi_float:72},
    ]});
  score.startSegment();
  for(let i=0;i<150;i++) {
    const t=i/50;
    score.add({position:t,capturedAt:t,f0:t<1||t>=2.3?null:t<1.7?440:523.25});
  }
  score.endSegment();
  expect(score.view()).toMatchObject({pitch:100,rhythm:100});
});
