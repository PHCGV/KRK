import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { Stage, noteName, totalScore } from './Stage';
import { mapVoicePosition } from './solo-voice';
import { SoloScore, targetPitch } from './solo-score';
import type { MelodyEvent, Prediction } from './domain';

const event: MelodyEvent = {
  schema: 'krk.melody/v1',
  id: 'a',
  start: 0.1,
  end: 0.8,
  eligibility: 'eligible',
  lead_status: 'probable',
  source: 'lead-vocal-candidate',
  voiced_ratio: 1,
  confidence: {},
  pitch_hz_median: 440,
  pitch_midi_float: 69,
  curve: [{ t: 0.4, f0_hz: 466, target_midi: 70 }],
};
const prediction: Prediction = {
  practice: true,
  words: [],
  melody: [],
  reading: [],
  melody_events: [event],
  lyrics_lines: [
    { id: 'a', ordinal: 0, surface: '前', tokens: [], start: null, end: null, status: 'unmatched' },
    {
      id: 'b',
      ordinal: 1,
      surface: '歌',
      tokens: [{ surface: '歌', reading: 'うた', start: 0.4, end: 0.8, timing_status: 'observed' }],
      start: 0.4,
      end: 0.8,
      status: 'aligned',
    },
  ],
};

describe('Studio', () => {
  it('uses a single acoustic offset and 70/30 points', () => {
    expect(mapVoicePosition(4.95, { position: 2, contextTime: 5, rate: 1, duration: 12 }, 0.12)).toBeCloseTo(1.83);
    expect(totalScore(100, 50)).toBe(85);
    expect(totalScore(100, null)).toBeNull();
    expect(noteName(69)).toBe('Lá4');
  });
  it('tracks local bends without extending the last observed pitch', () => {
    expect(targetPitch(event, 0.4)).toBeCloseTo(466.16, 1);
    expect(targetPitch(event, 0.6)).toBe(440);
  });
  it('keeps unsynchronized text visible and highlights only observed units', () => {
    const stage = (time: number) =>
      renderToStaticMarkup(<Stage language="ja" time={time} prediction={prediction} />);
    expect(stage(0.1)).toContain('Trecho sem marcação');
    expect(stage(0.1)).toContain('前');
    expect(stage(0.5)).toContain('<rt>うた</rt>');
    expect(stage(0.5)).toContain('sung-now');
    expect(stage(2)).toContain('Instrumental');
  });
  it('does not score conflicting candidates during practice', () => {
    const score = new SoloScore(() => {});
    score.setPrediction({ ...prediction, melody_events: [{ ...event, eligibility: 'preview-only' }] });
    score.startSegment();
    score.add({ f0: 440, position: 0.2, capturedAt: 1 });
    expect(score.view().status).toBe('no-reference');
  });
});

import { summarizeSegments } from './solo-results';

it('aggregates retained takes without turning missing rhythm into zero', () => {
  expect(summarizeSegments([])).toBeUndefined();
  expect(
    summarizeSegments([
      { start_seconds: 0, end_seconds: 3, pitch: 40, rhythm: 80 },
      { start_seconds: 5, end_seconds: 6, pitch: 100, rhythm: null },
    ]),
  ).toEqual({ pitch: 55, rhythm: 80 });
});

it('follows a measured descent in the score and on the stage', () => {
  const descent = {
    ...event, method: 'contour-consensus',
    curve: [{ t: .4, f0_hz: 349.23, target_midi: 65 }, { t: .41, f0_hz: 349.23, target_midi: 65 }],
  };
  expect(targetPitch(descent, .4)).toBeCloseTo(349.23, 1);
  expect(targetPitch({ ...descent, method: 'imported' }, .4)).toBe(440);
  expect(targetPitch(descent, .5)).toBe(440);
  const stage = renderToStaticMarkup(
    <Stage language="ja" time={.4} prediction={{ ...prediction, melody_events: [descent] }} />
  );
  expect(stage).toContain(noteName(65));
});

import { MelodyReview } from './Preview';

it('keeps the review accessible for uncertain notes alone and distinguishes unpitched gaps', () => {
  const render = (p: Prediction) => renderToStaticMarkup(<MelodyReview prediction={p} play={() => {}} />);
  expect(render(prediction)).toBe('');
  const unresolved = { ...prediction, melody_events: [{ ...event, eligibility: 'preview-only' as const }] };
  expect(render(unresolved)).toContain('0:00,100');
  const both = render({ ...unresolved, chart_diagnostics: {
    source: 'test', lead_gaps: [[1, 1.31]],
    gap_evidence: [{ start: 1, end: 1.31, reason: 'no-stable-pitch', swift_frames: 0, rmvpe_frames: 0 }],
  } });
  expect(both).toContain('Sem altura estável');
  expect(both).toContain('Altura em dúvida');
});

it('separates discarded fragments from measured portions without repeating open gaps', () => {
  const chart = { ...prediction, chart_diagnostics: {
    source: 'test', lead_gaps: [[2, 2.31] as [number, number]],
    acoustic_review: [{ start: 3, end: 3.07, scored: [], reason: 'unsupported-fragment' }],
    break_review: [
      { start: 2, end: 2.31, scored: [], reason: 'aperiodic' },
      { start: 4, end: 4.36, scored: [[4, 4.03], [4.1, 4.14]] as [number, number][], reason: 'harmonic-recovery' },
    ],
  } };
  const view = renderToStaticMarkup(<MelodyReview prediction={chart} play={() => {}} />);
  expect(view.match(/<button/g)).toHaveLength(3);
  expect(view).toContain('Sem altura estável');
  expect(view).toContain('Proposta descartada');
  expect(view).toContain('70 ms pontuáveis');
});

it('keeps unpitched time audible, separates unresolved gaps and explains voice exclusions', () => {
  const view = renderToStaticMarkup(<MelodyReview prediction={{ ...prediction, chart_diagnostics: {
    source: 'test', lead_gaps: [[1, 1.34], [3, 3.5]],
    unpitched_breaks: [{ start: 1, end: 1.34, reason: 'unpitched', observations: 34, periodicity_peak: .48, speech_p90: .04 }],
    voice_review: [{ start: 4, end: 4.11, reason: 'unvoiced' }, { start: 6, end: 6.2, reason: 'no-vocal-context' }],
  } }} play={() => {}} />);
  expect(view.match(/<button/g)).toHaveLength(4);
  expect(view).toContain('Trechos sem altura estável');
  expect(view).toContain('Lacunas em investigação');
  expect(view).toContain('Sem voz confirmada');
  expect(view).toContain('Interrupção da nota');
});

it('uses a corroborated bend locally without widening the whole bar', () => {
  const bend = {
    ...event, method: 'game-1.0.3',
    curve: [{ t: .4, f0_hz: 349.23, target_midi: 65, bend: true },
      { t: .41, f0_hz: 349.23, target_midi: 65, bend: true },
      { t: .55, f0_hz: 349.23, target_midi: 65 }],
  };
  expect(targetPitch(bend, .4)).toBeCloseTo(349.23, 1);
  expect(targetPitch(bend, .55)).toBe(440);
  expect(targetPitch({ ...bend, method: 'imported' }, .4)).toBe(440);
  const repaired = { ...bend, method: 'swift-periodicity' };
  expect(targetPitch(repaired, .4)).toBeCloseTo(349.23, 1);
  expect(targetPitch(repaired, .55)).toBe(440);
  const stage = renderToStaticMarkup(
    <Stage language="ja" time={.4} prediction={{ ...prediction, melody_events: [bend] }} />
  );
  expect(stage).toContain(noteName(65));
});

it('keeps reviewed transitions audible and separate from unresolved gaps', () => {
  const view = renderToStaticMarkup(<MelodyReview prediction={{ ...prediction, chart_diagnostics: {
    source: 'test', lead_gaps: [[1, 1.3]],
    transitions: [{ start: 1, end: 1.3, reason: 'brief-tone' }],
  } }} play={() => {}} />);
  expect(view).toContain('Som tonal breve');
  expect(view).not.toContain('Lacunas em investigação');
  expect(view.match(/<button/g)).toHaveLength(1);
});
