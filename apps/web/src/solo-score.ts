import { alignOnsets } from './onsets';
import { assess, type Award } from './techniques';
import { octaveCents, SCORE_CONFIG } from '../../../experiments/stage-1/web/src/scoring';
import type { MelodyEvent, Prediction } from './domain';
import { eligibleEvent, previewCapabilities } from './preview-data';
import { maxSoloResultSegments, type SoloResultMetrics } from './solo-results';
import type { TimedVoiceFrame } from './solo-voice';

type ScoreStatus = 'idle' | 'waiting' | 'scored' | 'no-reference' | 'silence' | 'capture-lost';
export interface SoloScoreView {
  techniques?: Award[];
  status: ScoreStatus;
  pitch: number | null;
  rhythm: number | null;
}

const empty = (status: ScoreStatus): SoloScoreView => ({ status, pitch: null, rhythm: null });
export const initialScoreView = empty('idle');

const { pitchToleranceCents, rhythmToleranceSeconds } = SCORE_CONFIG;
export const maxCaptureGap = 0.15;
const attackRefractory = 0.12;
const pitchChangeCents = 80;
const displayInterval = 0.5;

interface Segment {
  frames: TimedVoiceFrame[];
  start: number;
  last?: TimedVoiceFrame;
  noteIndex: number;
  activeNotes: MelodyEvent[];
  attacks: number[];
  referenceAttacks: number[];
  previousNote?: MelodyEvent;
  previousTarget?: number | null;
  comparable: number;
  voiced: number;
  pitchSum: number;
  lastDisplay: number;
}

function newSegment(position: number): Segment {
  return {
    frames: [],
    start: position,
    noteIndex: 0,
    activeNotes: [],
    attacks: [],
    referenceAttacks: [],
    comparable: 0,
    voiced: 0,
    pitchSum: 0,
    lastDisplay: -Infinity,
  };
}

function closeness(error: number, tolerance: number) {
  return Math.max(0, 1 - Math.abs(error) / tolerance);
}

function observeAttack(
  attacks: number[],
  previous: number | null | undefined,
  current: number | null,
  time: number,
) {
  if (previous === undefined || current === null) return;
  if (previous !== null && Math.abs(octaveCents(current, previous)) <= pitchChangeCents) return;
  const last = attacks.at(-1);
  if (last === undefined || time - last > attackRefractory) attacks.push(time);
}

function rhythmScore(notes: readonly MelodyEvent[], segment: Segment, until: number, studio: boolean, hybrid: boolean) {
  // Wait for the full late window. An onset before the first captured frame is unobservable.
  const expected = studio
    ? segment.referenceAttacks.filter((t) => t + rhythmToleranceSeconds <= until)
    : notes
        .filter((note, i) => {
          // A short tracking break inside a syllable is not another vocal onset.
          if (note.method === 'contour-consensus' && i && note.start - notes[i - 1].end < attackRefractory)
            return false;
          return note.start >= segment.start && note.start + rhythmToleranceSeconds <= until;
        })
        .map((note) => note.start);
  if (!expected.length) return null;

  const { attacks } = segment;
  const { sum, used, comparable } = hybrid
    ? alignOnsets(expected, attacks, rhythmToleranceSeconds)
    : legacyMatches(expected, attacks);
  if (hybrid) {
    // A measured rearticulation inside a sustained bar is optional. It can
    // excuse one extra onset, never earn points or replace a mandatory one.
    let i = 0;
    for (const note of notes) {
      if (!note.reattack || !note.continuation || note.start < segment.start || note.start > until) continue;
      while (i < attacks.length && (attacks[i] < note.start - .08 || used.has(i))) i++;
      if (i < attacks.length && attacks[i] <= note.start + .08) comparable.delete(i++);
    }
  }
  // A correct onset in the unfinished tail is not an extra attack.
  if (studio) {
    const pending = segment.referenceAttacks.slice(expected.length);
    for (const index of comparable) {
      if (!used.has(index) && pending.some((t) => Math.abs(t - attacks[index]) < attackRefractory))
        comparable.delete(index);
    }
  }
  return (100 * sum) / Math.max(expected.length, comparable.size);
}

function legacyMatches(expected: number[], attacks: number[]) {
  const used = new Set<number>();
  const comparable = new Set<number>();
  let first = 0;
  let sum = 0;
  for (const start of expected) {
    while (first < attacks.length && attacks[first] < start - rhythmToleranceSeconds) first++;
    let best = -1;
    let distance = Infinity;
    for (
      let index = first;
      index < attacks.length && attacks[index] <= start + rhythmToleranceSeconds;
      index++
    ) {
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
  return { sum, used, comparable };
}

// The display and evaluator follow the same measured bend inside a note.
// A distant frame or a reference without a contour retains the note median.
export function validTarget(note: MelodyEvent, midi?: number, bend = false): midi is number {
  const measured =
    bend &&
    (note.method === 'game-1.0.3' ||
      note.method === 'game-all-vocals' ||
      note.method === 'swift-periodicity');
  const limit = note.method === 'contour-consensus' ? 6 : measured ? 5 : 1.5;
  return midi != null && Math.abs(midi - note.pitch_midi_float) <= limit;
}

export function targetMidi(note: MelodyEvent, position: number) {
  if (note.midi != null) return note.pitch_midi_float;
  let distance = 0.025;
  let midi = note.pitch_midi_float;
  for (const point of note.curve ?? []) {
    const d = Math.abs(point.t - position);
    if (d < distance && validTarget(note, point.target_midi, point.bend)) {
      distance = d;
      midi = point.target_midi;
    }
  }
  return midi;
}

export function targetPitch(note: MelodyEvent, position: number) {
  const midi = targetMidi(note, position);
  return midi === note.pitch_midi_float ? note.pitch_hz_median : 440 * 2 ** ((midi - 69) / 12);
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

  view() {
    return this.state;
  }

  setPrediction(prediction: Prediction & { duration?: number }) {
    if (this.prediction === prediction) return;
    this.prediction = prediction;
    this.notes =
      prediction.practice || previewCapabilities(prediction).notes
        ? (prediction.melody_events ?? []).filter(eligibleEvent).sort((a, b) => a.start - b.start)
        : [];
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

    const hybrid = this.prediction?.version === 'studio-2.17' || this.prediction?.version === 'studio-3.0';
    const phrase = hybrid || this.prediction?.version === 'studio-2.16';
    const discrete = phrase || this.prediction?.version === 'studio-2.15';
    if (discrete) segment.frames.push(frame);
    const previous = segment.last;
    const energyAttack =
      discrete &&
      previous?.rms != null &&
      frame.rms != null &&
      frame.rms > 0.009 &&
      frame.rms > 2.2 * previous.rms;

    segment.last = frame;

    segment.activeNotes = segment.activeNotes.filter((note) => note.end > frame.position);
    while (segment.noteIndex < this.notes.length && this.notes[segment.noteIndex].start <= frame.position) {
      const note = this.notes[segment.noteIndex++];
      if (note.end > frame.position) segment.activeNotes.push(note);
    }
    const expected = segment.activeNotes.at(-1);
    // The first captured frame after an unscored tracking gap is a continuation.
    const resume = phrase && expected?.continuation && segment.previousTarget === null;
    const insideBar = hybrid && expected?.bar_id && expected.bar_id === segment.previousNote?.bar_id;
    const next = this.notes[segment.noteIndex];
    const internalGap = hybrid && !expected && next?.continuation && next.start - frame.position <= .120001;
    // A consonant or an optional pitch movement within the same bar is
    // not another rhythm target. Preserve genuine late first entries.
    const internalMotion = insideBar && (expected !== segment.previousNote || expected.original_midi != null);
    if (!resume && !internalGap && !internalMotion)
      observeAttack(segment.attacks, energyAttack ? null : previous?.f0, frame.f0, frame.position);
    // Project the chart onto the same capture clock, even on silent input.
    // A bar boundary alone does not imply an audible onset.
    const target = expected ? targetPitch(expected, frame.position) : null;
    if (this.prediction?.version?.startsWith('studio-')) {
      const restart =
        discrete && previous && expected?.attack && expected !== segment.previousNote && frame.rms != null;
      observeAttack(
        segment.referenceAttacks,
        resume ? target : restart ? null : segment.previousTarget,
        target,
        frame.position,
      );
      segment.previousNote = expected;
      segment.previousTarget = target;
    }
    if (target !== null) {
      segment.comparable++;
      if (frame.f0 !== null) {
        segment.voiced++;
        let error = Math.abs(octaveCents(frame.f0, target));
        const original = expected?.original_midi;
        if (hybrid && original != null && expected?.midi != null && Math.abs(original - expected.midi) === 1) {
          const hz = 440 * 2 ** ((original - 69) / 12);
          error = Math.min(error, Math.abs(octaveCents(frame.f0, hz)));
        }
        segment.pitchSum += closeness(error, pitchToleranceCents);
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
      if (
        view.pitch !== null &&
        this.prediction?.quality?.schema === 'krk.quality/v1' &&
        typeof duration === 'number' &&
        Number.isFinite(duration) &&
        segment.start >= 0 &&
        end > segment.start &&
        end <= duration &&
        this.notes.some(
          (note) =>
            note.schema === 'krk.melody/v1' &&
            note.start >= 0 &&
            note.end <= duration &&
            note.start < end &&
            note.end > segment.start,
        )
      ) {
        // Keep at most one extra entry to detect overflow and reject the entire result.
        if (this.segments.length <= maxSoloResultSegments) {
          this.segments.push({
            start_seconds: segment.start,
            end_seconds: end,
            pitch: view.pitch,
            rhythm: view.rhythm,
            ...(view.techniques ? { techniques: view.techniques } : {}),
          });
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
    const view: SoloScoreView = !segment.comparable
      ? empty('no-reference')
      : !segment.voiced
        ? empty('silence')
        : {
            status: 'scored',
            pitch: (100 * segment.pitchSum) / segment.comparable,
            rhythm: rhythmScore(
              this.notes,
              segment,
              until,
              !!this.prediction?.version?.startsWith('studio-'),
              this.prediction?.version === 'studio-2.17' || this.prediction?.version === 'studio-3.0',
            ),
          };
    if (view.pitch != null && segment.frames.length) {
      const { awards, correction } = assess(this.notes, segment.frames, until);
      view.techniques = awards;
      view.pitch = Math.min(100, (100 * (segment.pitchSum + correction)) / segment.comparable);
    }
    this.update(view);
    return view;
  }

  private update(view: SoloScoreView) {
    if (
      !view.techniques &&
      view.status === this.state.status &&
      view.pitch === this.state.pitch &&
      view.rhythm === this.state.rhythm
    )
      return;
    this.state = view;
    this.changed(view);
  }
}
