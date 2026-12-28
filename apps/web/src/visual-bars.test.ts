import { expect, it } from 'vitest';
import { phraseScales, visualBars, windowSeconds } from './visual-bars';
import type { MelodyEvent } from './domain';
import { SoloScore } from './solo-score';
import { scoringFor } from './solo-results';

function part(start: number, end: number, k = 'a'): MelodyEvent {
  return {
    id: String(start), schema: 'krk.melody/v1', bar_id: k, start, end, midi: 69,
    pitch_hz_median: 440, pitch_midi_float: 69, eligibility: 'eligible', lead_status: 'probable',
    source: 'lead-vocal-candidate', voiced_ratio: 1, confidence: {}, curve: [],
  };
}
const parts = [
  { ...part(.5,.7), attack:true },
  { ...part(.74,.84), original_midi:68, continuation:true },
  { ...part(.88,1.1), continuation:true },
];

it('draws one sustained bar without filling the scoring gaps', () => {
  const merged = visualBars(parts);
  expect(merged).toHaveLength(1);
  expect(merged[0].end).toBe(1.1);
  expect(parts[0].end).toBe(.7);
  expect(scoringFor('studio-2.17')).toBe('solo-v6');
});

it('keeps the time scale fixed during singing and interpolates only at rest', () => {
  const groups = phraseScales([part(0,.45),part(1,1.1,'b'),part(1.2,1.5,'c')]);
  expect(windowSeconds(groups,.4)).toBe(8);
  expect(windowSeconds(groups,.7)).toBeGreaterThan(5);
  expect(windowSeconds(groups,.7)).toBeLessThan(8);
  expect(windowSeconds(groups,1.4)).toBe(5);
  expect(windowSeconds(groups,1)).toBe(5);
  expect(windowSeconds(phraseScales([{...part(0,.05),bar_id:undefined}]),0)).toBe(8);
});

function sing(ornament:boolean, outside=false) {
  const score = new SoloScore(()=>{});
  score.setPrediction({version:'studio-2.17',practice:true, duration:2, melody_events:parts,
    words:[],reading:[],melody:[],quality:{schema:'krk.quality/v1'}});
  score.startSegment();
  for(let i=0;i<100;i++){
    const t=i/50;
    const note=parts.find(n=>n.start<=t && t<n.end);
    const f0=note ? (ornament && (note.original_midi || outside) ? 440*2**(-1/12) : 440) : null;
    score.add({position:t,capturedAt:t,f0,rms:f0 ? .2 : 0});
  }
  score.endSegment();
  return score.view();
}

it('accepts both readings only inside the absorbed interval', () => {
  expect(sing(false)).toMatchObject({pitch:100,rhythm:100});
  expect(sing(true)).toMatchObject({pitch:100,rhythm:100});
  expect(sing(true,true).pitch).toBeLessThan(30);
});

function rhythmFor(notes: MelodyEvent[], starts: number[]) {
  const score = new SoloScore(()=>{});
  score.setPrediction({version:'studio-2.17',practice:true, duration:3, melody_events:notes,
    words:[],reading:[],melody:[],quality:{schema:'krk.quality/v1'}});
  score.startSegment();
  for(let i=0;i<140;i++) {
    const t=i/50;
    const voiced=starts.some(a=>t>=a && t<a+.12);
    score.add({position:t,capturedAt:t,f0:voiced ? 440 : null,rms:voiced ? .1 : 0});
  }
  score.endSegment();
  return score.view().rhythm;
}

it('reserves the only sung onset for the second target when the first is missed',()=>{
  expect(rhythmFor([part(.5,.64),part(.8,.98,'b')],[.8])).toBeCloseTo(50);
});

it('allows a measured rearticulation slightly after a join, at most once',()=>{
  const notes=[part(.5,.8),{...part(.84,1.5),continuation:true, reattack:true}];
  expect(rhythmFor(notes,[.5,.9])).toBeCloseTo(100);
  expect(rhythmFor(notes,[.5,.9,.7])).toBeLessThan(100);
  expect(rhythmFor(notes,[.5])).toBeCloseTo(100);
});
