import { expect, it } from 'vitest';
import { studioPitch, yin } from '../../../experiments/stage-1/web/src/yin.js';

it('recovers a short voiced center and preserves confident low pitches', () => {
  for (const rate of [12000, 14700]) {
    const center = Float32Array.from({ length: 1024 }, (_, i) =>
      i >= 256 && i < 768 ? 0.2 * Math.sin((2 * Math.PI * 150 * i) / rate) : 0,
    );
    expect(yin(center, rate).f0).toBeNull();
    expect(Math.abs(studioPitch(center, rate).f0! - 150)).toBeLessThan(1);
    const low = center.map((_, i) => 0.1 * Math.sin((2 * Math.PI * 82 * i) / rate));
    expect(studioPitch(low, rate)).toEqual(yin(low, rate));
  }
});

it('leaves silence, isolated impulses and unpitched noise without pitch', () => {
  const frame = new Float32Array(1024);
  expect(studioPitch(frame, 12000).f0).toBeNull();
  frame[505] = 1;
  expect(studioPitch(frame, 12000).f0).toBeNull();
  let seed = 17;
  for (let i = 0; i < 100; i++) {
    const noise = frame.map(() => ((seed = (Math.imul(seed, 1664525) + 1013904223) | 0) / 2 ** 31) * 0.2);
    expect(studioPitch(noise, 12000).f0).toBeNull();
  }
});
