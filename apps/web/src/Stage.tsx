import { visualBars, phraseScales, windowSeconds } from './visual-bars';
import { actions, points } from './techniques';
import { Glyph } from './TechniqueGuide';
import { useEffect, useMemo, useState } from 'react';
import type { LyricLine, MelodyEvent, Prediction } from './domain';
import { eligibleEvent, previewCapabilities } from './preview-data';
import type { VoiceView } from './solo-voice';
import type { OfficialLyricsReference } from './OfficialLyrics';
import { targetMidi, validTarget, type SoloScoreView } from './solo-score';

export function totalScore(pitch: number | null, rhythm: number | null) {
  return pitch === null || rhythm === null ? null : Math.round(0.7 * pitch + 0.3 * rhythm);
}

export function ScoreStrip({ score }: { score: SoloScoreView }) {
  const { total, bonus } = points(score);
  const won = score.techniques?.filter((a) => a[2] > 0).at(-1);
  const [success, setSuccess] = useState('');
  useEffect(() => {
    if (!won) {
      setSuccess('');
      return;
    }
    setSuccess(actions[won[1]]);
    const timer = window.setTimeout(() => setSuccess(''), 1400);
    return () => window.clearTimeout(timer);
  }, [won?.[0]]);
  const show = (value: number | null) => (value === null ? '—' : Math.round(value));
  return (
    <div className="score-strip" aria-label="Placar">
      {success && localStorage.getItem('krk-guide') !== 'minimal' && (
        <span className="technique-win" role="status">
          ✓ {success}
        </span>
      )}
      <div>
        Afinação<b>{show(score.pitch)}</b>
      </div>
      <div>
        Ritmo<b>{show(score.rhythm)}</b>
      </div>
      <div>
        Pontos {score.techniques?.length ? <small>· +{bonus}</small> : null}
        <b>
          {total ?? '—'}
          <small> / {score.techniques?.length ? 105 : 100}</small>
        </b>
      </div>
    </div>
  );
}

type Point = { position: number; midi: number };
const names = ['Dó', 'Dó♯', 'Ré', 'Ré♯', 'Mi', 'Fá', 'Fá♯', 'Sol', 'Sol♯', 'Lá', 'Lá♯', 'Si'];
export const noteName = (midi: number) =>
  names[Math.round(midi) % 12] + (Math.floor(Math.round(midi) / 12) - 1);

export function pages(notes: MelodyEvent[]) {
  const result = [{ start: 0, center: 60 }];
  for (const note of notes) {
    const page = result.at(-1)!;
    if (note.start - page.start > 7) result.push({ start: note.start - 0.55, center: 60 });
  }
  let cursor = 0;
  for (const [index, page] of result.entries()) {
    const end = result[index + 1]?.start ?? Infinity;
    const visible = [];
    while (cursor < notes.length && notes[cursor].start < end) visible.push(notes[cursor++].pitch_midi_float);
    if (visible.length) page.center = Math.round((Math.min(...visible) + Math.max(...visible)) / 2);
  }
  return result;
}

function Guide({ notes, time, voice }: { notes: MelodyEvent[]; time: number; voice?: VoiceView }) {
  const [trace, setTrace] = useState<Point[]>([]);
  useEffect(() => {
    if (voice?.status !== 'voiced') {
      if (voice?.status !== 'silent') setTrace((old) => (old.length ? [] : old));
      return;
    }
    setTrace((old) => [
      ...old.filter((p) => p.position < voice.position && voice.position - p.position < 2),
      { position: voice.position, midi: 69 + 12 * Math.log2(voice.f0 / 440) },
    ]);
  }, [voice]);
  const layout = useMemo(() => pages(notes), [notes]);
  const center = layout.filter((p) => p.start <= time).at(-1)?.center ?? 60;
  const groups = useMemo(() => phraseScales(notes), [notes]);
  const seconds = windowSeconds(groups, time);
  const start = time - seconds * .2125;
  const units = 1000 / seconds;
  const visible = notes.filter((n) => n.end > start && n.start < start + seconds);
  const pitch = visible.flatMap((n) => [
    n.pitch_midi_float,
    ...(n.midi != null ? [] : (n.curve ?? [])).flatMap((p) =>
      validTarget(n, p.target_midi, p.bend) ? [p.target_midi] : [],
    ),
  ]);
  const scale = Math.min(12, 96 / Math.max(1, ...pitch.map((m) => Math.abs(m - center))));
  const x = (s: number) => (s - start) * units;
  const y = (m: number) => 120 - (m - center) * scale;
  const mode =
    typeof localStorage === 'undefined' ? 'guided' : (localStorage.getItem('krk-guide') ?? 'guided');
  const cues =
    mode === 'minimal'
      ? []
      : notes
          .filter((n) => n.end > start && n.start < start + seconds + .5)
          .flatMap((n) => (n.techniques ?? []).map((c) => ({ ...c, n })))
          .sort((a, b) => a.start - b.start);
  const hint = cues.find((c) => c.end > time && c.start <= time + 1.5);
  const upcoming = notes.find((n) => n.start > time);
  const current = visible.find((n) => n.start <= time && time < n.end);
  const path = trace
    .map((p, i) => {
      const target = notes.find((n) => n.start <= p.position && p.position < n.end);
      const octave = target
        ? Math.round((targetMidi(target, p.position) - p.midi) / 12)
        : Math.round((center - p.midi) / 12);
      return (
        (i && p.position - trace[i - 1].position < 0.17 ? 'L' : 'M') +
        x(p.position) +
        ',' +
        y(p.midi + 12 * octave)
      );
    })
    .join(' ');
  return (
    <div className="staff">
      <div className="guide-key">
        <span>━ Melodia</span>
        <span>∿ Sua voz</span>
        {mode === 'guided' && hint && (
          <span className="gesture-hint" data-now={hint.start <= time}>
            <svg viewBox="0 0 28 20" width="28" height="20">
              <Glyph kind={hint.kind} active={hint.start <= time} />
            </svg>
            {actions[hint.kind]}
          </span>
        )}
        {!visible.length && (
          <span>
            {upcoming ? 'Próxima nota em ' + Math.ceil(upcoming.start - time) + ' s' : 'Sem notas adiante'}
          </span>
        )}
        <strong>{current ? noteName(targetMidi(current, time)) : '·'}</strong>
      </div>
      <svg
        data-window={seconds}
        viewBox="0 0 1000 240"
        preserveAspectRatio="none"
        role="img"
        aria-label="Altura das próximas notas e da sua voz"
      >
        {Array.from({ length: 11 }, (_, i) => (
          <line
            key={i}
            x1="0"
            x2="1000"
            y1={y(center + (i - 5) * 2)}
            y2={y(center + (i - 5) * 2)}
            stroke="#d8dafa24"
          />
        ))}
        {visible.map((n, index) => {
          const previous = visible[index - 1];
          const color =
            n.eligibility !== 'eligible'
              ? '#917fab'
              : n === current
                ? '#fff'
                : n.end <= time
                  ? '#676b91'
                  : '#57ecd1';
          // Sample the same target as scoring, including the nominal pitch
          // wherever the measurements in a bent bar are sparse.
          const bent =
            n.eligibility === 'eligible' &&
            n.midi == null &&
            n.curve?.some((p) => p.bend && validTarget(n, p.target_midi, p.bend));
          const left = Math.max(start, n.start);
          const right = Math.min(start + seconds, n.end);
          const steps = Math.max(1, Math.ceil((right - left) * 100));
          const curve =
            n.midi != null || n.eligibility !== 'eligible'
              ? ''
              : bent
                ? Array.from({ length: steps + 1 }, (_, i) => {
                    const t = left + ((right - left) * i) / steps;
                    return (i ? 'L' : 'M') + x(t) + ',' + y(targetMidi(n, t));
                  }).join(' ')
                : (n.curve ?? [])
                    .map((point, i, points) => {
                      if (!validTarget(n, point.target_midi, point.bend)) return '';
                      const joined =
                        i &&
                        validTarget(n, points[i - 1].target_midi, points[i - 1].bend) &&
                        point.t - points[i - 1].t < 0.04;
                      return (joined ? 'L' : 'M') + x(point.t) + ',' + y(point.target_midi);
                    })
                    .join(' ');
          const followsCurve = bent || (n.method === 'contour-consensus' && curve.includes('L'));
          return (
            <g key={n.id} data-bar={n.bar_id}>
              {n.continuation && previous && previous.midi === n.midi && (
                <line x1={x(previous.end)} x2={x(n.start)}
                  y1={y(n.pitch_midi_float)} y2={y(n.pitch_midi_float)}
                  stroke={color} opacity=".55" strokeWidth="2" strokeDasharray="2 2" />
              )}
              {followsCurve ? (
                <path
                  d={curve}
                  fill="none"
                  stroke={color}
                  strokeWidth="9"
                  strokeLinejoin="round"
                  strokeLinecap="round"
                />
              ) : (
                <rect
                  x={x(n.start)}
                  y={y(n.pitch_midi_float) - 5}
                  width={Math.max(0, (n.end - n.start) * units - (n.attack ? 1 : 0))}
                  height="10"
                  rx={n.end - n.start < 0.12 ? 1 : 3}
                  fill={color}
                />
              )}
              {curve && <path fill="none" stroke="#27606c" strokeWidth="1.35" d={curve} />}
              {cues
                .filter((c) => c.n === n)
                .map((c, i) => (
                  <g
                    key={i}
                    transform={`translate(${x(c.start)} ${y(n.pitch_midi_float) + (i % 2 ? 9 : -29)})`}
                  >
                    <Glyph kind={c.kind} active={time >= c.start && time < c.end} />
                  </g>
                ))}
            </g>
          );
        })}
        <line x1={x(time)} x2={x(time)} y1="0" y2="240" stroke="#fff" opacity=".75" strokeWidth="1.5" />
        <path d={path} fill="none" stroke="#ffb34a" strokeWidth="5" strokeLinecap="round" />
        {voice?.status === 'voiced' && trace.length > 0 && (
          <circle
            r="5"
            fill="#ffb34a"
            cx={x(voice.position)}
            cy={y(
              trace.at(-1)!.midi +
                12 * Math.round(((current ? targetMidi(current, time) : center) - trace.at(-1)!.midi) / 12),
            )}
          />
        )}
      </svg>
    </div>
  );
}

function Phrase({ line, time, ruby }: { line: LyricLine; time: number; ruby: boolean }) {
  if (!line.tokens?.length) return <>{line.surface}</>;
  return (
    <>
      {line.tokens.map((unit, index) => {
        const active = unit.start != null && unit.end != null && time >= unit.start && time < unit.end;
        return (
          <span
            key={index}
            className={active ? 'sung-now' : unit.end != null && time >= unit.end ? 'sung' : ''}
          >
            {ruby && unit.reading ? (
              <ruby>
                {unit.surface}
                <rt>{unit.reading}</rt>
              </ruby>
            ) : (
              unit.surface
            )}
          </span>
        );
      })}
    </>
  );
}

export function Stage({
  prediction,
  time,
  voice,
  language,
  official,
}: {
  official?: OfficialLyricsReference | null;
  prediction: Prediction;
  time: number;
  voice?: VoiceView;
  language: string;
}) {
  const quality = previewCapabilities(prediction);
  const notes = useMemo(
    () =>
      (prediction.melody_events ?? []).filter(
        (n) =>
          ((quality.notes || prediction.practice) && eligibleEvent(n)),
      ),
    [prediction, quality.notes],
  );
  const bars = useMemo(() => visualBars(notes), [notes]);
  const override = official?.cues.length && prediction.lyrics_provenance?.provider !== 'file';
  const rows: LyricLine[] = override
    ? official!.cues.map((cue, i) => ({
        surface: cue.text,
        start: cue.start,
        end: cue.end,
        id: String(i),
        ordinal: i,
        status: 'aligned',
        tokens: [],
      }))
    : (prediction.lyrics_lines ?? []);
  const index = rows.findIndex((l) => l.start != null && l.end != null && l.end > time);
  const row = rows[index];
  const wait = (row?.start ?? time) - time;
  const next = rows[index + 1];
  const missing: LyricLine[] = [];
  if (!row || wait > 0) {
    for (let before = (row ? index : rows.length) - 1; before >= 0 && rows[before].start == null; before--)
      missing.unshift(rows[before]);
  }
  const showRuby = typeof localStorage === 'undefined' || localStorage.getItem('krk-ruby') !== 'off';
  const size = typeof localStorage === 'undefined' ? 1 : Number(localStorage.getItem('krk-size')) || 1;
  const shown = override || quality.lyrics || prediction.practice;
  return (
    <div className="performance">
      <Guide notes={bars} time={time} voice={voice} />
      <div
        className="verse"
        lang={language}
        style={{ fontSize: `clamp(20px, ${size * 3.2}vw, ${size * 88}px)` }}
      >
        {shown && missing.length ? (
          <>
            <div className="count-in">Trecho sem marcação de tempo</div>
            <div className="current-line">{missing.map((m) => m.surface).join(' · ')}</div>
            <div className="next-line">{row?.surface}</div>
          </>
        ) : shown && row ? (
          <>
            <div className="count-in">
              {wait > 0
                ? 'Entrada em ' + Math.ceil(wait) + ' s'
                : row.method?.includes('partial') || row.method === 'refrain-spectrum'
                  ? 'Tempo aproximado'
                  : ''}
            </div>
            <div className={'current-line' + (wait > 0 ? ' upcoming' : '')}>
              <Phrase line={row} time={time} ruby={showRuby && (quality.reading || !!prediction.practice)} />
            </div>
            <div className="next-line">{next?.surface}</div>
          </>
        ) : (
          <div className="next-line">{shown ? 'Instrumental' : 'Letra sem sincronização disponível'}</div>
        )}
      </div>
    </div>
  );
}
