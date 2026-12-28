import { describe, expect, it } from 'vitest';
import { yin } from './yin.js';
import { evaluate, type PitchFrame, type Reference } from './scoring';
import { pulseOnset } from './calibration.js';

const reference: Reference = {
  schema: 'krk.stage1/v1', kind: 'prediction', version: 'test', track_id: 'synthetic', duration: 3,
  melody: Array.from({ length: 300 }, (_, i) => ({ t: i / 100, f0: i >= 50 && i < 250 ? 440 : null, confidence: 1 })),
};
function performance(cents = 0, delay = 0): PitchFrame[] {
  return Array.from({ length: 300 }, (_, i) => ({ t: i / 100, f0: i / 100 >= .5 + delay && i / 100 < 2.5 + delay ? 440 * 2 ** (cents / 1200) : null, capture: 'ok', rms: .2 }));
}

describe('YIN on controlled signals', () => {
  it.each([-100, -50, -25, 0, 25, 50, 100, -1200, 1200])('detects a %s-cent shift', cents => {
    const hz = 440 * 2 ** (cents / 1200);
    const samples = Float32Array.from({ length: 1024 }, (_, i) => .4 * Math.sin(2 * Math.PI * hz * i / 12000));
    const result = yin(samples, 12000);
    expect(result.f0).not.toBeNull();
    expect(Math.abs(1200 * Math.log2(result.f0! / hz))).toBeLessThan(12);
  });
  it('reports silence rather than a fabricated note', () => {
    expect(yin(new Float32Array(1024), 12000).f0).toBeNull();
  });
});

describe('experimental performance scoring', () => {
  it('accepts both octave shifts but penalizes detuning', () => {
    expect(evaluate(reference, performance(1200)).pitch).toBe(100);
    expect(evaluate(reference, performance(-1200)).pitch).toBe(100);
    expect(evaluate(reference, performance(50)).pitch).toBeCloseTo(50);
    expect(evaluate(reference, performance(100)).pitch).toBeCloseTo(0);
  });
  it.each([.05, .1, .2, .4])('preserves a %s second onset delay', delay => {
    const result = evaluate(reference, performance(0, delay));
    expect(result.onsetMedianMs).toBeCloseTo(delay * 1000, 2);
    expect(result.rhythm).toBeLessThan(100);
  });
  it('distinguishes silence, no reference and capture failure', () => {
    expect(evaluate(reference, performance().map(f => ({ ...f, f0: null }))).state).toBe('silence');
    expect(evaluate({ ...reference, melody: [] }, performance()).state).toBe('no-reference');
    const failure = evaluate(reference, performance().map(f => ({ ...f, capture: 'lost' })));
    expect(failure.state).toBe('capture-failure');
    expect(failure.aggregate).toBeNull();
  });
  it('does not award perfect rhythm when most note entries are missed', () => {
    const ref = { ...reference, melody: reference.melody.map(f => ({ ...f, f0: (f.t >= .5 && f.t < 1) || (f.t >= 1.5 && f.t < 2) ? 440 : null })) };
    const frames = performance().map(f => ({ ...f, f0: f.t >= .5 && f.t < 1 ? 440 : null }));
    expect(evaluate(ref, frames).rhythm).toBeLessThanOrEqual(50);
  });
  it('does not penalize missing notes in unreliable reference regions', () => {
    const ref = { ...reference, melody: reference.melody.map(f => ({ ...f,
      f0: (f.t >= .5 && f.t < 1) || (f.t >= 1.5 && f.t < 2) ? 440 : null,
      confidence: f.t >= 1.5 && f.t < 2 ? .1 : 1 })) };
    const frames = performance().map(f => ({ ...f, f0: f.t >= .5 && f.t < 1 ? 440 : null }));
    expect(evaluate(ref, frames).rhythm).toBe(100);
  });
});

describe('calibration timestamp', () => {
  it.each([0, .02, .04, .1])('measures a %s second pulse delay without the pitch-window offset', latency => {
    const samples = Float32Array.from({ length: 24000 }, (_, i) => {
      const t = i / 48000 - .1 - latency;
      return t >= 0 && t < .04 ? .2 * Math.sin(2 * Math.PI * 1000 * t) : 0;
    });
    const detected = pulseOnset(samples, 48000, 0, -1);
    expect(detected).not.toBeNull();
    expect(Math.abs(detected! - .1 - latency)).toBeLessThan(.001);
  });
});
