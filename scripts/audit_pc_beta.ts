/** Replay the local vocal stem through the stage detector and scorer. No profile or microphone. */
import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import assert from 'node:assert/strict';
import type { Prediction } from '../apps/web/src/domain';
import { eligibleEvent } from '../apps/web/src/preview-data';
import { SoloScore, targetPitch } from '../apps/web/src/solo-score';
import { studioPitch } from '../experiments/stage-1/web/src/yin.js';

const [map, vocal, instrumental] = process.argv.slice(2);
const song: Prediction & { duration: number } = JSON.parse(readFileSync(map, 'utf8'));
assert(song.schema === 'krk.prediction/v2' && (song.practice || song.quality?.melody?.status === 'passed'));
const bars = (song.melody_events ?? []).filter(eligibleEvent);
assert(bars.length);
const lines = (song.lyrics_lines ?? []).filter((line) => line.start != null && line.end != null);
assert(lines.length);
for (const [i, bar] of bars.entries()) {
  assert(bar.start >= (bars[i - 1]?.end ?? 0) - 1e-8 && bar.end <= song.duration + 0.02);
}
for (const line of lines)
  assert(line.start! >= 0 && line.start! < line.end! && line.end! <= song.duration + 0.02);
for (const path of [instrumental, vocal]) {
  const seconds = Number(
    execFileSync('ffprobe', ['-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', path]),
  );
  assert(Math.abs(seconds - song.duration) < 0.1, 'Pista e mapa com durações diferentes');
}

// Same four-sample box filter, hop and window center as pitch-worklet.js at 48 kHz.
const buf = execFileSync(
  'ffmpeg',
  ['-nostdin', '-v', 'error', '-i', vocal, '-ar', '48000', '-ac', '1', '-f', 'f32le', '-'],
  { maxBuffer: Math.ceil(song.duration + 2) * 192000 },
);
const raw = new Float32Array(buf.buffer, buf.byteOffset, buf.byteLength / 4);
const samples = new Float32Array(Math.floor(raw.length / 4));
for (let i = 0; i < samples.length; i++) {
  const p = 4 * i;
  samples[i] = (raw[p] + raw[p + 1] + raw[p + 2] + raw[p + 3]) / 4;
}
const times: number[] = [],
  detected: (number | null)[] = [],
  ideal: (number | null)[] = [];
const levels: number[] = [];
const interpreted: (number | null)[] = [];
let index = 0;
for (let end = 1024; end <= samples.length; end += 256) {
  const t = (end - 512) / 12000 - 1 / 48000;
  while (bars[index]?.end <= t) index++;
  const bar = bars[index];
  times.push(t);
  ideal.push(bar && bar.start <= t ? targetPitch(bar, t) : null);
  interpreted.push(bar && bar.start <= t && bar.original_midi != null
    ? 440 * 2 ** ((bar.original_midi - 69) / 12) : ideal.at(-1)!);
  const measured = studioPitch(samples.subarray(end - 1024, end), 12000);
  detected.push(measured.f0);
  levels.push(measured.rms);
}

function replay(values: (number | null)[], factor = 1, delay = 0) {
  const score = new SoloScore(() => {});
  score.setPrediction(song);
  score.startSegment();
  times.forEach((position, i) => {
    const f = values[i - delay];
    score.add({ position, capturedAt: position, rms:values===detected ? levels[i-delay] : undefined, f0: f == null ? null : f * factor });
  });
  score.endSegment();
  const { pitch, rhythm, status } = score.view();
  const round = (v: number | null) => (v == null ? null : Math.round(v * 10) / 10);
  return { pitch: round(pitch), rhythm: round(rhythm), status };
}
const exact = replay(ideal),
  octave = replay(ideal, 0.5),
  originalContour = replay(interpreted),
  wrong = replay(ideal, 2 ** (1 / 12)),
  silent = replay(times.map(() => null));
assert.equal(exact.pitch, 100);
assert.equal(octave.pitch, 100);
assert.equal(originalContour.pitch, 100);
assert.equal(originalContour.rhythm, exact.rhythm);
const acceptedSharp = interpreted.filter((f,i) => f != null && ideal[i] != null && f > ideal[i]!).length;
assert.equal(wrong.pitch, Math.round(1000 * acceptedSharp / ideal.filter(f => f != null).length) / 10);
assert.equal(silent.pitch, null);
const overlap = (a: number, b: number, c: number, d: number) => Math.max(0, Math.min(b, d) - Math.max(a, c));
let best = 0,
  start = 0;
for (let s = 0; s + 20 <= song.duration; s++) {
  const shared = bars.reduce((sum, bar) => {
    if (bar.start >= s + 20 || bar.end <= s) return sum;
    return (
      sum +
      Math.max(
        0,
        ...lines.map((line) =>
          overlap(Math.max(s, bar.start), Math.min(s + 20, bar.end), line.start!, line.end!),
        ),
      )
    );
  }, 0);
  if (shared > best) {
    best = shared;
    start = s;
  }
}
const frames = ideal.filter((x) => x != null).length;
console.log(
  JSON.stringify({
    reference: song.version,
    bars: new Set(bars.map(b => b.bar_id ?? b.id)).size,
    timedLines: lines.length,
    suggested: { start, end: start + 20, sharedSeconds: Math.round(best * 10) / 10 },
    controls: { exact, originalContour, octave, wrong, silent, late: replay(ideal, 1, 14) },
    stem: replay(detected),
    stemLate: replay(detected, 1, 14),
    detectedOnTarget:
      Math.round((1000 * ideal.filter((v, i) => v != null && detected[i] != null).length) / frames) / 10,
  }),
);
