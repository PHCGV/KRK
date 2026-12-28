import { expect, it } from 'vitest';
import { parseReference, referenceAt } from './scoring';

it('uses published eligibility instead of applying the legacy .5 threshold to pYIN', () => {
  const frame = { t: 0, f0: 440, confidence: .12, contract: 'krk.pitch-frame/v2',
    native_confidence: .12, voiced: true, eligible: true, detector: 'pyin', policy_version: 'test' };
  const reference = parseReference({ schema: 'krk.stage1/v1', kind: 'prediction', track_id: 'fixture',
    version: 'test', duration: 1, melody: [frame] });
  expect(referenceAt(reference, 0)?.f0).toBe(440);
  expect(referenceAt({ ...reference, melody: [{ ...frame, eligible: false, confidence: .99 }] }, 0)).toBeUndefined();
});

it('rejects contradictory eligibility from a reference file', () => {
  expect(() => parseReference({ schema: 'krk.stage1/v1', kind: 'prediction', track_id: 'fixture',
    version: 'test', duration: 1, melody: [{ t: 0, f0: null, contract: 'krk.pitch-frame/v2',
      native_confidence: .99, voiced: false, eligible: true, detector: 'pyin', policy_version: 'test' }] })).toThrow();
});
