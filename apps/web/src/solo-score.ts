import { octaveCents, SCORE_CONFIG } from '../../../experiments/stage-1/web/src/scoring';
import type { MelodyEvent, Prediction } from './domain';
import { eligibleEvent, previewCapabilities } from './preview-data';
import { maxSoloResultSegments, type SoloResultMetrics } from './solo-results';
import type { TimedVoiceFrame } from './solo-voice';

type ScoreStatus = 'idle' | 'waiting' | 'scored' | 'no-reference' | 'silence' | 'capture-lost';
export interface SoloScoreView { status: ScoreStatus; pitch: number | null; rhythm: number | null }

const empty = (status: ScoreStatus): SoloScoreView => ({ status, pitch: null, rhythm: null });
export const initialScoreView = empty('idle');

const { pitchToleranceCents, rhythmToleranceSeconds } = SCORE_CONFIG;
const maxCaptureGap = .15;
const attackRefractory = .12;
const pitchChangeCents = 80;
const displayInterval = .5;

interface Segment {
  start: number;
  last?: TimedVoiceFrame;
  noteIndex: number;
  activeNotes: MelodyEvent[];
  attacks: number[];
  comparable: number;
  voiced: number;
  pitchSum: number;
  lastDisplay: number;
}

function newSegment(position: number): Segment {
  return { start: position, noteIndex: 0, activeNotes: [], attacks: [], comparable: 0,
    voiced: 0, pitchSum: 0, lastDisplay: -Infinity };
}

function closeness(error: number, tolerance: number) {
  return Math.max(0, 1 - Math.abs(error) / tolerance);
}

function rhythmScore(notes: readonly MelodyEvent[], segment: Segment, until: number) {
  // Wait for the full late window. An onset before the first captured frame is unobservable.
  const expected = notes.filter(note => note.start >= segment.start && note.start + rhythmToleranceSeconds <= until);
  if (!expected.length) return null;

  const { attacks } = segment;
  const used = new Set<number>();
  const comparable = new Set<number>();
  let first = 0;
  let sum = 0;
  for (const { start } of expected) {
    while (first < attacks.length && attacks[first] < start - rhythmToleranceSeconds) first++;
    let best = -1;
    let distance = Infinity;
    for (let index = first; index < attacks.length && attacks[index] <= start + rhythmToleranceSeconds; index++) {
      comparable.add(index);
      const error = Math.abs(attacks[index] - start);
      if (!used.has(index) && error < distance) {
        best = index;
        distance = error;
      }
    }
    if (best >= 0) {
      used.add(best);
      sum += closeness(distance, rhythmToleranceSeconds);
    }
  }
  return 100 * sum / Math.max(expected.length, comparable.size);
}

export class SoloScore {
  private prediction?: Prediction & { duration?: number };
  private readonly segments: SoloResultMetrics[] = [];
  private notes: MelodyEvent[] = [];
  private segment?: Segment;
  private accepting = false;
  private captureLost = false;
  private state = initialScoreView;

  constructor(private readonly changed: (view: SoloScoreView) => void) {}

  view() { return this.state; }

  setPrediction(prediction: Prediction & { duration?: number }) {
    if (this.prediction === prediction) return;
    this.prediction = prediction;
    this.notes = previewCapabilities(prediction).notes
      ? (prediction.melody_events ?? []).filter(eligibleEvent).sort((a, b) => a.start - b.start) : [];
    this.discard();
  }

  startSegment() {
    this.endSegment();
    this.accepting = true;
    this.update(empty(this.notes.length ? 'waiting' : 'no-reference'));
  }

  add(frame: TimedVoiceFrame) {
    if (!this.accepting) return;
    this.captureLost = false;
    if (!this.notes.length) return;
    const duration = this.prediction?.duration;
    if (typeof duration === 'number' && Number.isFinite(duration) && frame.position > duration) return;
    // Use the existing projection unchanged. Capture time only detects breaks in the analysis stream.
    let segment = this.segment;
    const last = segment?.last;
    if (last && (frame.capturedAt <= last.capturedAt || frame.position <= last.position)) return;
    if (!segment || (last && frame.capturedAt - last.capturedAt > maxCaptureGap)) {
      this.closeSegment();
      segment = newSegment(frame.position);
      this.segment = segment;
    }

    const previous = segment.last;
    if (frame.f0 !== null && previous &&
        (previous.f0 === null || Math.abs(octaveCents(frame.f0, previous.f0)) > pitchChangeCents)) {
      const lastAttack = segment.attacks.at(-1);
      if (lastAttack === undefined || frame.position - lastAttack > attackRefractory) segment.attacks.push(frame.position);
    }
    segment.last = frame;

    segment.activeNotes = segment.activeNotes.filter(note => note.end > frame.position);
    while (segment.noteIndex < this.notes.length && this.notes[segment.noteIndex].start <= frame.position) {
      const note = this.notes[segment.noteIndex++];
      if (note.end > frame.position) segment.activeNotes.push(note);
    }
    const expected = segment.activeNotes.at(-1);
    if (expected) {
      segment.comparable++;
      if (frame.f0 !== null) {
        segment.voiced++;
        segment.pitchSum += closeness(octaveCents(frame.f0, expected.pitch_hz_median), pitchToleranceCents);
      }
    }
    if (frame.position - segment.lastDisplay >= displayInterval) {
      segment.lastDisplay = frame.position;
      this.publish(segment, frame.position);
    }
  }

  endSegment() {
    this.accepting = false;
    this.closeSegment();
  }

  private closeSegment() {
    const segment = this.segment;
    this.segment = undefined;
    if (segment?.last) {
      const end = segment.last.position;
      const view = this.publish(segment, end);
      const duration = this.prediction?.duration;
      if (view.pitch !== null && this.prediction?.quality?.schema === 'krk.quality/v1' &&
          typeof duration === 'number' && Number.isFinite(duration) &&
          segment.start >= 0 && end > segment.start && end <= duration &&
          this.notes.some(note => note.schema === 'krk.melody/v1' && note.start >= 0 &&
            note.end <= duration && note.start < end && note.end > segment.start)) {
        // Keep at most one extra entry to detect overflow and reject the entire result.
        if (this.segments.length <= maxSoloResultSegments) {
          this.segments.push({ start_seconds: segment.start, end_seconds: end, pitch: view.pitch, rhythm: view.rhythm });
        }
      }
    }
  }

  finalSegments() {
    this.endSegment();
    if (!this.captureLost) return this.segments.slice();
  }

  loseCapture() {
    this.captureLost = true;
    this.reset('capture-lost');
  }

  clear() {
    this.endSegment();
    this.reset('idle');
  }

  discard() {
    this.captureLost = false;
    this.segments.length = 0;
    this.reset('idle');
  }

  private reset(status: ScoreStatus) {
    this.segment = undefined;
    this.accepting = false;
    this.update(empty(status));
  }

  private publish(segment: Segment, until: number) {
    const view: SoloScoreView = !segment.comparable ? empty('no-reference') : !segment.voiced ? empty('silence') :
      { status: 'scored', pitch: 100 * segment.pitchSum / segment.comparable,
        rhythm: rhythmScore(this.notes, segment, until) };
    this.update(view);
    return view;
  }

  private update(view: SoloScoreView) {
    if (view.status === this.state.status && view.pitch === this.state.pitch && view.rhythm === this.state.rhythm) return;
    this.state = view;
    this.changed(view);
  }
}
