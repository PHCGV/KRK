import { expect, it } from 'vitest';
import { eligible, eligibleEvent, lyricLineWindow, lyricWindow, qualityNotices, previewCapabilities } from './preview-data';
import type { Prediction } from './domain';

it('blocks legacy, failed and unverified synchronized results independently', () => {
  const value = { schema: 'krk.prediction/v2', words: [], reading: [], melody: [],
    quality: { schema: 'krk.quality/v1', text: { status: 'passed', reasons: [] },
      alignment: { status: 'passed', reasons: [] }, melody: { status: 'unverified', reasons: [] } }
  } satisfies Prediction;
  expect(previewCapabilities(value)).toEqual({ lyrics: true, notes: false, reading: false });
  expect(previewCapabilities({ ...value, schema: 'krk.stage1/v1' })).toEqual({ lyrics: false, notes: false, reading: false });
  expect(previewCapabilities({ ...value, quality: undefined }).lyrics).toBe(false);
  expect(previewCapabilities({ ...value, quality: { ...value.quality, text: { status: 'failed', reasons: [] } } }).lyrics).toBe(false);
});

it('uses prepared eligibility and retains compatibility with older melody frames', () => {
  expect(eligible({ t: 0, f0: 440, confidence: .1, eligible: true, voiced: true, contract: 'krk.pitch-frame/v2', native_confidence: .1 })).toBe(true);
  expect(eligible({ t: 0, f0: 440, confidence: .9, eligible: false, contract: 'krk.pitch-frame/v2' })).toBe(false);
  expect(eligible({ t: 0, f0: 440, confidence: .1 })).toBe(false);
  expect(eligible({ t: 0, f0: null, confidence: .9 })).toBe(false);
});

it('accepts only probable lead-vocal events for the note reference', () => {
  const base = { schema: 'krk.melody/v1' as const, id: 'note-1', start: 1, end: 2,
    pitch_hz_median: 440, pitch_midi_float: 69, curve: [], voiced_ratio: .9,
    confidence: { pyin: .8, torchcrepe: .75 }, source: 'lead-vocal-candidate' as const,
    lead_status: 'probable' as const, eligibility: 'eligible' as const };
  expect(eligibleEvent(base)).toBe(true);
  expect(eligibleEvent({ ...base, lead_status: 'ambiguous', eligibility: 'preview-only', reason: 'overlapping-voices' })).toBe(false);
  expect(eligibleEvent({ ...base, end: 1 })).toBe(false);
});

it('shows only the current lyric line and its immediate neighbours', () => {
  const lines = [
    { id: 'a', ordinal: 0, surface: 'Before', start: 1, end: 2, status: 'aligned' as const, tokens: [] },
    { id: 'b', ordinal: 1, surface: 'Current', start: 4, end: 6, status: 'aligned' as const, tokens: [] },
    { id: 'c', ordinal: 2, surface: 'After', start: 8, end: 9, status: 'aligned' as const, tokens: [] },
    { id: 'd', ordinal: 3, surface: 'Later', start: 12, end: 13, status: 'aligned' as const, tokens: [] },
  ];
  expect(lyricLineWindow(lines, 5).map(line => line.id)).toEqual(['a', 'b', 'c']);
  expect(lyricLineWindow(lines, 10).map(line => line.id)).toEqual(['b', 'c', 'd']);
});
it('does not present legacy or unverified automatic lyrics as checked text', () => {
  expect(qualityNotices(undefined)).toContain('Letra automática sem verificação independente; pode omitir ou inventar palavras.');
  expect(qualityNotices({ schema: 'krk.quality/v1', text: { status: 'unverified', reasons: ['Texto não verificado.'] } })).toContain('Texto não verificado.');
  expect(qualityNotices({ schema: 'krk.quality/v1', text: { status: 'passed', reasons: [] } })).not.toContain('Texto não verificado.');
});
it('shows nearby timed words without inventing words inside instrumental gaps', () => {
  const words = [{ text: 'voz', start: 30, end: 31 }, { text: 'outra', start: 70, end: 71 }];
  expect(lyricWindow(words, 28)).toEqual([words[0]]);
  expect(lyricWindow(words, 45)).toEqual([]);
});
