import {LyricChoices} from './LyricChoices';
import { useEffect, useRef, useState } from 'react';
import { artifactUrl, get } from './api';
import { Stage } from './Stage';
import { duration, type Prediction, type Track } from './domain';
import {
  demoCandidateEvent,
  eligibleEvent,
  lyricLineWindow,
  lyricWindow,
  qualityNotices,
  previewCapabilities,
} from './preview-data';
import { OfficialLyrics, useOfficialLyrics } from './OfficialLyrics';
import { createMediaVisualClock } from './media-visual-clock';
import type { VoiceView } from './solo-voice';

export function SynchronizedLyrics({
  prediction,
  language,
  time,
  seek,
  demo,
}: {
  prediction: Prediction;
  language: string;
  time: number;
  seek: (value: number) => void;
  demo?: boolean;
}) {
  const available = previewCapabilities(prediction);
  const showReading = language === 'ja' && available.reading;
  const words = lyricWindow(
    language === 'ja' && prediction.reading.length ? prediction.reading : prediction.words,
    time,
  );
  const lyricLines = prediction.lyrics_lines ? lyricLineWindow(prediction.lyrics_lines, time) : [];
  if (demo) {
    const active =
      prediction.lyrics_lines?.filter(
        (line) =>
          line.status === 'aligned' &&
          Number.isFinite(line.start) &&
          line.start! >= 0 &&
          line.start! <= time &&
          time < line.end! &&
          Number.isFinite(line.end),
      ) ?? [];
    return (
      <section className="lyric-preview sync-lyrics" lang={language} aria-label="Letra da demonstração">
        <span className="eyebrow">Sincronização candidata · {duration(time)}</span>
        {active.length ? (
          active.map((line) => (
            <button key={line.id} className="lyric-line active" onClick={() => seek(line.start!)}>
              {line.delivery === 'spoken' && <small>Fala · </small>}
              {line.surface}
            </button>
          ))
        ) : (
          <p className="muted">Sem legenda temporizada neste trecho.</p>
        )}
        {prediction.lyrics_text && (
          <details className="full-lyrics">
            <summary>Ver texto de referência</summary>
            <p className="reference-lyrics-text">{prediction.lyrics_text}</p>
          </details>
        )}
      </section>
    );
  }
  return !available.lyrics ? (
    <p role="status" className="notice">
      Sincronização bloqueada: os tempos desta preparação não foram validados. Reprocesse a música ou adicione uma
      referência compatível.
    </p>
  ) : lyricLines.length ? (
    <div className="lyric-preview sync-lyrics" lang={language}>
      <span className="eyebrow">Sincronização validada · {duration(time)}</span>
      {lyricLines.map((line) => (
        <button
          key={line.id}
          className={line.start! <= time && line.end! > time ? 'lyric-line active' : 'lyric-line'}
          onClick={() => seek(line.start!)}
        >
          {line.tokens.length
            ? line.tokens.map((token, index) =>
                showReading && token.reading ? (
                  <ruby key={index}>
                    {token.surface}
                    <rt>{token.reading}</rt>
                  </ruby>
                ) : (
                  token.surface
                ),
              )
            : line.surface}
        </button>
      ))}
    </div>
  ) : prediction.lyrics_text ? (
    <details className="lyric-preview sync-lyrics" lang={language}>
      <summary>Ver sincronização automática · {duration(time)}</summary>
      {words.length ? (
        <p>
          {words.map((word, index) => (
            <button
              key={`${word.start}-${index}`}
              className={word.start <= time && word.end > time ? 'word active' : 'word'}
              onClick={() => seek(word.start)}
            >
              {showReading && 'reading' in word && word.reading ? (
                <ruby>
                  {word.text}
                  <rt>{String(word.reading)}</rt>
                </ruby>
              ) : (
                word.text
              )}
              {language !== 'ja' ? ' ' : ''}
            </button>
          ))}
        </p>
      ) : (
        <p className="muted">Sem palavras alinhadas neste trecho.</p>
      )}
    </details>
  ) : (
    <div className="lyric-preview" lang={language}>
      <span className="eyebrow">Sincronização experimental · {duration(time)}</span>
      {words.length ? (
        <p>
          {words.map((word, index) => (
            <button
              key={`${word.start}-${index}`}
              className={word.start <= time && word.end > time ? 'word active' : 'word'}
              onClick={() => seek(word.start)}
            >
              {word.text}
            </button>
          ))}
        </p>
      ) : (
        <p className="muted">Sem palavras alinhadas neste trecho.</p>
      )}
    </div>
  );
}

export function SynchronizedNotes({
  prediction,
  time,
  demo,
  voice,
}: {
  prediction: Prediction;
  time: number;
  demo?: boolean;
  voice?: VoiceView;
}) {
  if (!demo && !previewCapabilities(prediction).notes) {
    return (
      <p role="status" className="notice">
        Referência de notas bloqueada: a melodia principal ainda não tem precisão comprovada.
      </p>
    );
  }
  const start = Math.max(0, time - 3);
  const spoken = demo
    ? prediction.lyrics_lines?.filter(
        (line) =>
          line.delivery === 'spoken' &&
          line.status === 'aligned' &&
          line.start != null &&
          line.end != null &&
          line.start < line.end,
      )
    : undefined;
  const notes =
    prediction.melody_events?.filter(
      (event) =>
        (demo ? demoCandidateEvent(event) : eligibleEvent(event)) &&
        event.end >= start &&
        event.start < start + 12 &&
        !spoken?.some((line) => line.start! < event.end && event.start < line.end!),
    ) ?? [];
  const live =
    demo && voice?.status === 'voiced' && voice.position >= start && voice.position < start + 12
      ? { x: (voice.position - start) * 60, y: 150 - (69 + 12 * Math.log2(voice.f0 / 440) - 36) * 2.3 }
      : undefined;
  return (
    <div className="pitch-preview">
      <div className="pitch-heading">
        <span className="eyebrow">{demo ? 'Guia candidato de notas' : 'Referência de notas'}</span>
        <span>{demo ? 'Barras: notas candidatas · ponto: sua voz' : 'Notas elegíveis da voz principal'}</span>
      </div>
      {demo && !notes.some((event) => event.start <= time && time < event.end) && (
        <p className="muted">Sem nota candidata neste instante.</p>
      )}
      <svg
        viewBox="0 0 720 160"
        role="img"
        aria-label={
          demo
            ? 'Guia candidato, posição da reprodução e altura da sua voz'
            : 'Referência de notas e posição da reprodução'
        }
      >
        {[36, 48, 60, 72, 84, 96].map((note) => (
          <g key={note}>
            <line
              x1="0"
              x2="720"
              y1={150 - (note - 36) * 2.3}
              y2={150 - (note - 36) * 2.3}
              className="pitch-grid"
            />
            <text x="4" y={147 - (note - 36) * 2.3}>
              C{note / 12 - 1}
            </text>
          </g>
        ))}
        {notes.map((event) => (
          <rect
            key={event.id}
            x={(event.start - start) * 60}
            y={150 - (event.pitch_midi_float - 36) * 2.3}
            width={Math.max(2, (event.end - event.start) * 60)}
            height="4"
            rx="2"
            className={demo ? 'pitch-note candidate' : 'pitch-note eligible'}
          />
        ))}
        {live && live.y >= 0 && live.y < 160 && <circle cx={live.x} cy={live.y} r="4" className="pitch-voice" />}
        <line x1={(time - start) * 60} x2={(time - start) * 60} y1="0" y2="160" className="playhead" />
      </svg>
      <div className="pitch-axis">
        <span>{duration(start)}</span>
        <span>{duration(start + 12)}</span>
      </div>
    </div>
  );
}

const acousticLabels: Record<string, string> = {
  'measured-attack': 'Início da nota',
  'measured-contour': 'Contorno vocal medido',
  'continuous-period': 'Continuação da nota',
  'octave-period': 'Oitava corrigida',
  'lead-period': 'Voz principal',
  'alternate-period': 'Comparação das vozes',
  'harmonic-recovery': 'Série harmônica',
};

export function MelodyReview({ prediction, play }: { prediction: Prediction; play: (start: number) => void }) {
  const diagnostics = prediction.chart_diagnostics;
  const unpitched = diagnostics?.unpitched_breaks ?? [];
  const transitions = diagnostics?.transitions ?? [];
  const gaps = (diagnostics?.lead_gaps ?? []).filter(
    ([a, b]) => ![...unpitched, ...transitions].some(r => r.start === a && r.end === b),
  );
  const cuts = diagnostics?.voice_review ?? [];
  const pending = (prediction.melody_events ?? []).filter(n => n.eligibility === 'preview-only');
  const notes = diagnostics?.acoustic_review ?? [];
  const rejected = notes.filter(n => n.reason === 'unsupported-fragment');
  const recovered = [...notes, ...(diagnostics?.break_review ?? [])]
    .filter(n => n.scored.length).sort((a, b) => a.start - b.start);
  if (![gaps, transitions, unpitched, pending, rejected, recovered, cuts].some(rows => rows.length)) return null;

  function review(start: number, end: number, label: string) {
    const ms = Math.round(start * 1000);
    return (
      <button key={start} onClick={() => play(start)}>
        <b>{duration(ms / 1000)},{String(ms % 1000).padStart(3, '0')}</b> · {Math.round((end - start) * 1000)} ms
        <span>{label}</span>
      </button>
    );
  }
  return (
    <details className="review-gaps">
      <summary>Conferir lacunas e notas em revisão</summary>
      <p>Escolha uma pista acima e clique para ouvir a partir de um segundo antes do trecho.
        Lacunas e notas em revisão ficam fora do placar.</p>
      {gaps.length > 0 && <>
        <h3>Lacunas em investigação · 250 ms ou mais</h3>
        <div>{gaps.map(([a, b]) => {
          const aperiodic = diagnostics?.break_review?.some(r =>
            r.reason === 'aperiodic' && r.start <= a && r.end >= b);
          const reason = aperiodic ? 'no-stable-pitch' :
            diagnostics?.gap_evidence?.find(r => r.start === a && r.end === b)?.reason;
          return review(a, b, reason === 'no-stable-pitch' ? 'Sem altura estável'
            : reason === 'insufficient-agreement' ? 'Detectores divergem' : 'Sem alvo confirmado');
        })}</div>
      </>}
      {transitions.length > 0 && <>
        <h3>Transições vocais estimadas</h3>
        <p>O áudio não confirmou uma nota sustentada. Estes trechos ficam fora da pontuação.</p>
        <div>{transitions.map(n => review(n.start, n.end, {
          'brief-tone': 'Som tonal breve · confira a interpretação',
          pickup: 'Entrada com variação de altura',
          release: 'Final da nota anterior',
          articulation: 'Articulação entre sílabas',
        }[n.reason]))}</div>
      </>}
      {unpitched.length > 0 && <>
        <h3>Trechos sem altura estável</h3>
        <p>Há som, mas nenhuma das pistas vocais indica uma nota sustentada. A afinação fica livre.</p>
        <div>{unpitched.map(n => review(n.start, n.end, 'Sem altura estável · fora da pontuação'))}</div>
      </>}
      {pending.length > 0 && <>
        <h3>Notas em revisão</h3>
        <div>{pending.map(n => review(n.start, n.end,
          n.reason === 'weak-pitch-evidence' ? 'Sinal insuficiente' : 'Altura em dúvida'))}</div>
      </>}
      {rejected.length > 0 && <>
        <h3>Fragmentos sem apoio na voz</h3>
        <div>{rejected.map(n => review(n.start, n.end, 'Proposta descartada · sem pontos'))}</div>
      </>}
      {recovered.length > 0 && <>
        <h3>Trechos recuperados</h3>
        <p>A duração ao lado do horário inclui o trecho inteiro. Só a parte indicada abaixo conta no placar.</p>
        <div>{recovered.map(n => {
          const ms = Math.round(n.scored.reduce((sum, [a, b]) => sum + (b - a), 0) * 1000);
          return review(n.start, n.end, `${acousticLabels[n.reason] ?? 'Voz'} · ${ms} ms pontuáveis`);
        })}</div>
      </>}
      {cuts.length > 0 && <details className="voice-cuts">
        <summary>Ouvir intervalos retirados da pontuação ({cuts.length})</summary>
        <p>O detector encontrou pouco apoio para o canto nestes intervalos. Clique para conferir o áudio.</p>
        <div>{cuts.map(n => review(n.start, n.end,
          n.reason === 'no-vocal-context' ? 'Sem voz confirmada' : 'Interrupção da nota'))}</div>
      </details>}
    </details>
  );
}

export function Preview({ track }: { track: Track }) {
  const official = useOfficialLyrics(track.id);
  const [kind, setKind] = useState('original');
  const [time, setTime] = useState(0);
  const [prediction, setPrediction] = useState<Prediction>();
  const [error, setError] = useState('');
  const audio = useRef<HTMLAudioElement>(null);
  const pendingPosition = useRef<number | undefined>(undefined);
  const visualClock = useRef<ReturnType<typeof createMediaVisualClock>>(null);
  useEffect(() => {
    const element = audio.current;
    if (!element) return;
    const clock = createMediaVisualClock(() => setTime(element.currentTime));
    visualClock.current = clock;
    return () => clock.stop();
  }, []);
  const predictionId = track.publication?.artifacts.prediction;
  useEffect(() => {
    const abort = new AbortController();
    setPrediction(undefined);
    setError('');
    if (predictionId)
      void get<Prediction>(artifactUrl(predictionId), abort.signal)
        .then((value) => {
          if (!abort.signal.aborted) setPrediction(value);
        })
        .catch((error) => {
          if (!abort.signal.aborted)
            setError('Letra e notas indisponíveis. Reprocesse a música para recuperar os artefatos.');
        });
    return () => abort.abort();
  }, [predictionId]);
  const id = kind === 'original' ? track.original_artifact_id : track.publication?.artifacts[kind];
  function seek(value: number) {
    setTime(value);
    if (pendingPosition.current !== undefined) pendingPosition.current = value;
    else if (audio.current) audio.current.currentTime = value;
  }
  return (
    <section className="preview">
      <div className="section-heading">
        <span className="eyebrow">Ouvir e conferir</span>
        <h2>Prévia da gravação</h2>
      </div>
      <div className="tabs" aria-label="Faixa de áudio">
        {[
          ['original', 'Original'],
          ['instrumental', 'Instrumental'],
          ['vocals', 'Voz principal'],
          ['backing', 'Apoio estimado'],
          ['all_vocals', 'Todas as vozes'],
        ].map(([value, label]) => (
          <button
            key={value}
            aria-pressed={kind === value}
            disabled={value !== 'original' && !track.publication?.artifacts[value]}
            onClick={() => {
              if (kind === value) return;
              visualClock.current?.stop();
              pendingPosition.current ??= audio.current?.currentTime ?? time;
              setKind(value);
            }}
          >
            {label}
          </button>
        ))}
      </div>
      <audio
        ref={audio}
        aria-label={`Prévia de ${kind === 'original' ? 'áudio original' : kind === 'vocals' ? 'vocal separado' : 'instrumental'}`}
        controls
        preload="metadata"
        src={id ? artifactUrl(id) : undefined}
        onLoadedMetadata={(event) => {
          const element = event.currentTarget;
          if (pendingPosition.current !== undefined) {
            const next = Math.min(pendingPosition.current, element.duration);
            pendingPosition.current = undefined;
            element.currentTime = next;
          }
          setTime(element.currentTime);
        }}
        onTimeUpdate={(event) => {
          if (pendingPosition.current === undefined) setTime(event.currentTarget.currentTime);
        }}
        onPlaying={() => visualClock.current?.start()}
        onPause={() => visualClock.current?.stop()}
        onWaiting={() => visualClock.current?.stop()}
        onSeeking={(event) => {
          visualClock.current?.stop();
          if (pendingPosition.current === undefined) setTime(event.currentTarget.currentTime);
        }}
        onSeeked={(event) => {
          const element = event.currentTarget;
          if (!element.paused && element.readyState >= HTMLMediaElement.HAVE_FUTURE_DATA)
            visualClock.current?.start();
        }}
        onEnded={() => visualClock.current?.stop()}
        onError={() => {
          visualClock.current?.stop();
          setError('Áudio indisponível ou alterado. Tente reprocessar a música.');
        }}
      />
      {error ? (
        <p role="alert" className="notice error">
          {error}
        </p>
      ) : null}
      {track.publication?.decision !== 'approved' ? (
        <p className="experimental-label">
          Prévia experimental · Letra, leitura e notas podem conter erros. Não equivale a uma faixa pronta.
        </p>
      ) : null}
      {official && <OfficialLyrics lyrics={official} language={track.language} time={time} />}
      {prediction?.practice && (
        <>
          <Stage prediction={prediction} language={track.language} time={time} official={official} />
          <MelodyReview prediction={prediction} play={(start) => {
            seek(Math.max(0, start - 1));
            void audio.current?.play().catch(() => setError('Use o controle de áudio para ouvir.'));
          }} />
        </>
      )}
      {prediction ? (
        <>
          <details>
            <summary>Qualidade e limitações</summary>
            <ul aria-label="Limitações dos resultados">
              {qualityNotices(prediction.quality).map((reason) => (
                <li key={reason}>{reason}</li>
              ))}
            </ul>
          </details>
          {prediction.lyrics_provenance && <LyricChoices key={predictionId} trackId={track.id} source={prediction.lyrics_provenance}/>}
          {!official && prediction.lyrics_text ? (
            <details className="reference-lyrics" lang={track.language}>
              <summary>Texto e origem da letra</summary>
              <span className="eyebrow">Letra de referência</span>
              <p className="muted">
                A sincronização desta gravação é experimental.
              </p>
              <p className="muted">
                Fonte ·{' '}
                {prediction.lyrics_provenance?.manifest?.provider ??
                  prediction.lyrics_provenance?.provider ??
                  'não informada'}{' '}
                · autorização e precisão pendentes.
              </p>
              <p className="reference-lyrics-text">{prediction.lyrics_text}</p>
            </details>
          ) : null}
          {!official && !prediction.practice && (
            <SynchronizedLyrics
              prediction={prediction}
              language={track.language}
              time={time}
              seek={seek}
              demo={prediction.practice}
            />
          )}
          {!prediction.practice && <SynchronizedNotes prediction={prediction} time={time} />}
          {!official && !prediction.lyrics_text && (
            <details className="full-lyrics">
              <summary>Ver toda a letra disponível</summary>
              <p lang={track.language}>
                {prediction.lyrics_text ??
                  prediction.words.map((word) => word.text).join(track.language === 'ja' ? '' : ' ')}
              </p>
            </details>
          )}
        </>
      ) : (
        <p className="muted">
          {official
            ? 'As notas aparecerão após a preparação.'
            : 'A letra e as notas aparecerão após a preparação.'}
        </p>
      )}
      {track.publication?.reasons.length ? (
        <ul>
          {track.publication.reasons.map((reason) => (
            <li key={reason}>
              {reason === 'Quality limits have not been calibrated and reviewed'
                ? 'Os limites de qualidade ainda precisam de calibração e revisão.'
                : reason}
            </li>
          ))}
        </ul>
      ) : null}
      {track.video_artifact_id ? (
        <details className="full-lyrics">
          <summary>Vídeo da gravação</summary>
          <video controls preload="none" src={artifactUrl(track.video_artifact_id)} />
        </details>
      ) : null}
    </section>
  );
}
