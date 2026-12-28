import { expect, it } from 'vitest';
import { alignOnsets } from './onsets';

it('scores a consistently late phrase against its own attacks, not the next syllables', () => {
  const times = [0,.17,.45,.81,1.04,1.22,1.73,1.91,2.19,2.52,2.7,3.05];
  for (const delay of [.3,-.3,.2,0]) {
    const {sum} = alignOnsets(times,times.map(t=>t+delay),.4);
    expect(sum / times.length).toBeCloseTo(1-Math.abs(delay)/.4);
  }
});

it('does not infer a delay from an omitted onset in evenly spaced singing', () => {
  const times = Array.from({length:18},(_,i)=>i*.25);
  expect(alignOnsets(times,times.slice(1),.4).sum).toBeCloseTo(17);
});

it('cannot reuse one sung onset or one reference', () => {
  expect(alignOnsets([1,1.2],[1.1],.4).sum).toBeCloseTo(.75);
  expect(alignOnsets([1],[.9,1.1],.4).sum).toBeCloseTo(.75);
});

it('preserves timing across different phrase densities and missing onsets', () => {
  for (const spacing of [.135, .18, .25, .4, .65]) {
    const targets = Array.from({length: 40}, (_, i) => i * spacing + .01 * Math.sin(i));
    const kept = targets.filter((_, i) => i % 4 !== 0);
    expect(alignOnsets(targets, kept, .4).sum).toBeCloseTo(kept.length);
    const jittered = targets.map((t, i) => t + (i % 2 ? -.002 : .002));
    expect(alignOnsets(targets, jittered, .4).sum / targets.length).toBeCloseTo(.995);
  }
});
