/** Exercise the actual solo scorer with a prepared recording, without saving a performance. */
import { readFileSync } from 'node:fs';
import assert from 'node:assert/strict';
import type { Prediction } from '../apps/web/src/domain';
import { SoloScore, targetMidi } from '../apps/web/src/solo-score';

const prediction: Prediction = JSON.parse(readFileSync(process.argv[2], 'utf8'));
const diagnostics = prediction.chart_diagnostics;
assert(diagnostics?.voice_review, 'Use a Studio prediction with voice diagnostics.');
assert(prediction.practice || prediction.quality?.melody?.status === 'passed', 'No playable prediction.');
const score = new SoloScore(() => {});
score.setPrediction(prediction);
let tested = 0;
let credited = 0;

function verify(start: number, end: number, expected: [number, number][]) {
  for (let ms = Math.ceil(start * 1000); ms / 1000 < end; ms++) {
    const position = ms / 1000;
    const active = expected.some(([a, b]) => a <= position && position < b);
    score.startSegment();
    score.add({ position, capturedAt: position + 1, f0: 330 });
    score.endSegment();
    assert.equal(score.view().pitch !== null, active, `Unexpected target at ${ms} ms`);
    tested++;
    if (active) credited++;
  }
}

for (const cut of diagnostics.voice_review) verify(cut.start, cut.end, []);
for (const [start, end] of diagnostics.lead_gaps) verify(start, end, []);
for (const item of [...(diagnostics.acoustic_review ?? []), ...(diagnostics.break_review ?? [])]) {
  // A discarded fragment can later be re-evaluated as part of a wider break.
  const expected = item.reason === 'unsupported-fragment'
    ? (diagnostics.break_review ?? []).flatMap(b => b.scored) : item.scored;
  verify(item.start, item.end, expected);
}
assert(tested, 'This recording has no intervals to check.');
let bends = 0;
for (const note of prediction.melody_events ?? []) {
  if (note.eligibility !== 'eligible') continue;
  for (const point of note.curve) {
    if (!point.bend) continue;
    const position = point.t;
    assert(position >= note.start && position < note.end);
    assert.equal(targetMidi(note, position), point.target_midi);
    // Feed the measured frequency, independently of the scorer's conversion.
    score.startSegment();
    score.add({ position, capturedAt: position + 1, f0: point.f0_hz });
    score.endSegment();
    assert((score.view().pitch ?? 0) > 99.99, `Measured bend rejected at ${position} s`);
    bends++;
  }
}
console.log(JSON.stringify({
  checks: tested + bends, withTarget: credited + bends, withoutTarget: tested - credited, bends,
}));
