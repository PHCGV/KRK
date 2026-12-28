import { BetaSession, categories } from './beta-session';
import { BetaReport, InputMeter, MarkBar } from './BetaTools';
import { scoringFor, summarizeSegments, type SoloResultMetrics } from './solo-results';
import { Stage, ScoreStrip } from './Stage';
import { recordVoice } from './Recordings';
import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { artifactUrl, get, saveSoloResult, soloRequest } from './api';
import { duration, type Prediction, type Track } from './domain';
import { createMediaVisualClock } from './media-visual-clock';
import { SynchronizedLyrics, SynchronizedNotes } from './Preview';
import { OfficialLyrics, useOfficialLyrics, type OfficialLyricsReference } from './OfficialLyrics';
import { SoloBackground } from './SoloBackground';
import { SoloMicrophone } from './SoloMicrophone';
import { initialMicrophoneView, SoloMicrophoneCapture, type ActiveMicrophone } from './solo-microphone';
import { initialCalibrationView, SoloCalibration } from './solo-calibration';
import { measureSoloLatency } from './solo-calibration-audio';
import { initialVoiceView, SoloVoice, type VoiceClock, type VoiceView } from './solo-voice';
import { attachSoloVoice } from './solo-voice-audio';
import { initialScoreView, SoloScore } from './solo-score';
import { SoloResultDetails } from './SoloHistory';
import { SoloScoreReadout } from './SoloScoreReadout';
import { MirrorDemoController, type MirrorDemo } from './mirror-demo';
import type { LocalProfile } from './solo-profiles';
import {
  SoloSessionController,
  type SoloSessionSnapshot,
  type SoloTransport,
  type SoloView,
} from './solo-session';

const transport: SoloTransport = {
  open: (id, trackId, profileId) => soloRequest(id, 'PUT', { trackId, profileId }),
  inspect: (id, signal) => soloRequest(id, 'GET', { signal }),
  renew: (id, signal) => soloRequest(id, 'POST', { signal }),
  end: async (id) => {
    await soloRequest<SoloSessionSnapshot>(id, 'DELETE');
  },
  prediction: (id, signal) => get(artifactUrl(id), signal),
};

export function createSoloMedia(
  events: {
    changed(time: number, seeked?: boolean): void;
    backgroundPlayback?(playing: boolean): void;
    voiceClock?(clock: VoiceClock | undefined): void;
    ended(): void;
    failed(): void;
  },
  demo?: MirrorDemo,
) {
  const audio = new Audio();
  audio.preload = 'metadata';
  const reportTime = () => events.changed(audio.currentTime);
  const visualClock = createMediaVisualClock(reportTime);
  audio.onended = () => {
    visualClock.stop();
    if (audio.ended && !audio.seeking && audible) events.ended();
  };
  audio.onerror = () => {
    visualClock.stop();
    events.failed();
  };
  audio.ontimeupdate = reportTime;
  audio.onplaying = () => reportPlayback(true);
  audio.onwaiting = () => reportPlayback(false);
  audio.onseeking = () => {
    reportPlayback(false);
    events.changed(audio.currentTime, true);
  };
  audio.onseeked = () => {
    events.changed(audio.currentTime, true);
    reportPlayback(!audio.paused && audio.readyState >= HTMLMediaElement.HAVE_FUTURE_DATA);
  };
  audio.onpause = () => {
    reportPlayback(false);
    reportTime();
  };

  let graph:
    { context: AudioContext; source: MediaElementAudioSourceNode; gain: GainNode; clock: VoiceClock } | undefined;
  let cutoff = 0;
  let wallCutoff = 0;
  let audible = false;
  let mediaRunning = false;
  let attempt = 0;

  function reportVoiceClock() {
    events.voiceClock?.(audible && mediaRunning ? graph?.clock : undefined);
  }

  function reportPlayback(playing: boolean) {
    mediaRunning = playing;
    if (playing) visualClock.start();
    else visualClock.stop();
    events.backgroundPlayback?.(playing);
    reportVoiceClock();
  }

  function referenceClock(context: AudioContext): VoiceClock {
    return {
      context,
      sample() {
        if (!audible || !mediaRunning || audio.paused || audio.seeking || context.state !== 'running') return;
        const before = context.currentTime;
        const position = audio.currentTime;
        const after = context.currentTime;
        return { contextTime: (before + after) / 2, position, duration: audio.duration, rate: audio.playbackRate };
      },
    };
  }

  function arm(remainingMs: number) {
    cutoff = performance.now() + remainingMs;
    wallCutoff = Date.now() + remainingMs;
    if (audible) scheduleCutoff();
  }

  function scheduleCutoff() {
    if (!graph) return;
    const { context, gain } = graph;
    const now = context.currentTime;
    if (demo) {
      gain.gain.setValueAtTime(1, now);
      return;
    }
    const latency = (context.baseLatency ?? 0) + (context.outputLatency ?? 0);
    const remaining = Math.min(cutoff - performance.now(), wallCutoff - Date.now());
    const seconds = remaining / 1000 - latency;
    if (seconds <= 0) throw new Error('Concessão expirada.');
    // The audio renderer silences buffered media even when the page's timers do not run.
    gain.gain.cancelScheduledValues(now);
    gain.gain.setValueAtTime(1, now);
    gain.gain.setValueAtTime(0, now + seconds);
  }

  function pause() {
    visualClock.stop();
    attempt++;
    audible = false;
    mediaRunning = false;
    reportVoiceClock();
    audio.pause();
    if (!graph) return;
    const now = graph.context.currentTime;
    graph.gain.gain.cancelScheduledValues(now);
    graph.gain.gain.setValueAtTime(0, now);
  }

  return {
    arm,
    load(id: string) {
      audio.src = demo?.artifacts.instrumental ?? artifactUrl(id);
    },
    async play() {
      if (!graph) {
        const context = new AudioContext();
        try {
          const source = context.createMediaElementSource(audio);
          const gain = context.createGain();
          gain.gain.value = 0;
          source.connect(gain);
          gain.connect(context.destination);
          graph = { context, source, gain, clock: referenceClock(context) };
        } catch (error) {
          void context.close().catch(() => {});
          throw error;
        }
        context.onstatechange = () => {
          if (context.state !== 'running' && audible) events.failed();
        };
      }
      const version = ++attempt;
      await Promise.all([graph.context.resume(), audio.play()]);
      if (version !== attempt) return;
      scheduleCutoff();
      audible = true;
      reportVoiceClock();
    },
    pause,
    seek(time: number) {
      if (audio.readyState >= HTMLMediaElement.HAVE_METADATA && time !== audio.currentTime) {
        visualClock.stop();
        mediaRunning = false;
        reportVoiceClock();
        audio.currentTime = time;
        // A controlled range must adopt the new value during the input event.
        // Otherwise the subsequent change event can seek back to its old value.
        events.changed(audio.currentTime);
      }
    },
    unload() {
      audio.onerror = null;
      audio.onended = null;
      audio.ontimeupdate = null;
      audio.onplaying = null;
      audio.onwaiting = null;
      audio.onseeking = null;
      audio.onseeked = null;
      audio.onpause = null;
      pause();
      audio.removeAttribute('src');
      audio.load();
      if (graph) {
        graph.context.onstatechange = null;
        graph.source.disconnect();
        graph.gain.disconnect();
        void graph.context.close().catch(() => {});
        graph = undefined;
      }
    },
  };
}

export function SoloTimeline({
  prediction,
  language,
  time,
  seek,
  official,
  demo,
  voice,
}: {
  prediction: Prediction;
  language: string;
  time: number;
  seek: (position: number) => void;
  official?: OfficialLyricsReference | null;
  demo?: boolean;
  voice?: VoiceView;
}) {
  return (
    <>
      {official && !demo ? (
        <OfficialLyrics lyrics={official} language={language} time={time} />
      ) : (
        <SynchronizedLyrics prediction={prediction} language={language} time={time} seek={seek} demo={demo} />
      )}
      <SynchronizedNotes prediction={prediction} time={time} demo={demo} voice={voice} />
    </>
  );
}

type SoloSessionProps = { onExit(): void } & (
  | { track: Track; profile?: LocalProfile; onProfileNotFound?(message: string): void; demo?: never }
  | { demo: MirrorDemo; track?: never; profile?: never; onProfileNotFound?: never }
);

export function SoloSession({ track, demo, profile, onExit, onProfileNotFound }: SoloSessionProps) {
  const recording = track ?? {
    id: demo.track_id,
    title: demo.title,
    artist: 'Ado',
    language: 'ja',
    duration: demo.duration,
  };
  const official = useOfficialLyrics(track?.id);
  const [view, setView] = useState<SoloView>({
    phase: 'opening',
    message: demo ? 'Carregando demonstração local…' : 'Solicitando sessão solo…',
    playing: false,
  });
  const [{ time, seekRevision }, setClock] = useState({ time: 0, seekRevision: 0 });
  const [backgroundPlaying, setBackgroundPlaying] = useState(false);
  const [microphoneView, setMicrophoneView] = useState(initialMicrophoneView);
  const [calibrationView, setCalibrationView] = useState(initialCalibrationView);
  const [voiceView, setVoiceView] = useState(initialVoiceView);
  const beta = useRef<BetaSession | null>(null);
  const [, refreshBeta] = useState(0);
  const [record, setRecord] = useState(false);
  const [recordError, setRecordError] = useState('');
  const [settings, setSettings] = useState(false);
  const [finalSegments, setFinalSegments] = useState<SoloResultMetrics[]>([]);
  const [monitor, setMonitor] = useState(false);
  const [guideLevel, setGuideLevel] = useState(0);
  const [guideError, setGuideError] = useState(false);
  const guideId = track?.publication?.artifacts.vocals;
  const guide = useRef<HTMLAudioElement>(null);
  const shell = useRef<HTMLElement>(null);
  const [scoreView, setScoreView] = useState(initialScoreView);
  const controls = useRef<{
    session: SoloSessionController | MirrorDemoController;
    media: ReturnType<typeof createSoloMedia>;
    microphone: SoloMicrophoneCapture;
    calibration: SoloCalibration;
  } | null>(null);

  useLayoutEffect(() => {
    let mounted = true;
    let completed = false;
    let scoringInput: ActiveMicrophone | undefined;
    const score = new SoloScore((next) => {
      if (mounted) setScoreView(next);
    });
    const voice = new SoloVoice(
      attachSoloVoice,
      (next) => {
        if (mounted) setVoiceView(next);
      },
      {
        start: () => score.startSegment(),
        frame: (frame) => {
          beta.current?.frame(frame);
          score.add(frame);
        },
        end: (reason) => {
          beta.current?.end(reason);
          if (reason === 'lost') score.loseCapture();
          else score.endSegment();
        },
      },
    );
    const calibration = new SoloCalibration(measureSoloLatency, (next) => {
      if (next.status === 'running') score.clear();
      if (beta.current && !completed) {
        beta.current.calibrationMs = next.status === 'success' ? Math.round(next.seconds * 1000) : null;
      }
      voice.setDelay(next.status === 'success' ? next.seconds : 0);
      voice.setBlocked(next.status === 'running');
      if (mounted) setCalibrationView(next);
    });
    const microphone = new SoloMicrophoneCapture(navigator.mediaDevices, (next) => {
      const input = microphone.activeInput();
      if (!demo && !completed) {
        if (next.status === 'disconnected') score.loseCapture();
        else if (input !== scoringInput) score.clear();
      }
      scoringInput = input;
      calibration.setInput(input);
      voice.setInput(input);
      if (mounted) setMicrophoneView(next);
    });
    const media = createSoloMedia(
      {
        changed: (position, seeked) => {
          if (seeked) score.clear();
          setClock((previous) =>
            !seeked && previous.time === position
              ? previous
              : { time: position, seekRevision: previous.seekRevision + Number(!!seeked) },
          );
        },
        backgroundPlayback: setBackgroundPlaying,
        voiceClock: (clock) => voice.setClock(clock),
        ended: () => {
          if (session instanceof MirrorDemoController) {
            session.close();
            return;
          }
          completed = true;
          const input = microphone.activeInput();
          const segments = input?.stream.getAudioTracks().some((track) => track.readyState === 'live')
            ? score.finalSegments()
            : undefined;
          if (segments?.length) setFinalSegments(segments);
          void session.mediaEnded(segments, saveSoloResult);
        },
        failed: () => session.mediaFailed(),
      },
      demo,
    );
    const initiallyVisible = document.visibilityState === 'visible';
    const onChange = (next: SoloView) => {
      if (next.phase === 'ready' && next.prediction) score.setPrediction(next.prediction);
      if (next.phase === 'closed') {
        voice.close();
        if (!demo && !completed) score.discard();
      }
      microphone.setReady(next.phase === 'ready');
      if (mounted) setView(next);
    };
    const session = demo
      ? new MirrorDemoController(demo, media, initiallyVisible, onChange)
      : new SoloSessionController({
          id: crypto.randomUUID(),
          trackId: recording.id,
          profileId: profile?.id,
          transport,
          media,
          now: () => performance.now(),
          wallNow: Date.now,
          initiallyVisible,
          onChange,
          onProfileNotFound: (message) => {
            if (mounted) onProfileNotFound?.(message);
          },
        });
    controls.current = { session, media, microphone, calibration };
    const resetCalibration = () => {
      calibration.setInput(undefined);
      calibration.setInput(microphone.activeInput());
    };
    navigator.mediaDevices?.addEventListener('devicechange', resetCalibration);
    const visibility = () => session.visibility(document.visibilityState === 'visible');
    const leave = () => session.close();
    document.addEventListener('visibilitychange', visibility);
    document.addEventListener('freeze', leave);
    window.addEventListener('pagehide', leave);
    void session.open();
    return () => {
      mounted = false;
      navigator.mediaDevices?.removeEventListener('devicechange', resetCalibration);
      voice.close();
      calibration.setInput(undefined);
      microphone.setReady(false);
      document.removeEventListener('visibilitychange', visibility);
      document.removeEventListener('freeze', leave);
      window.removeEventListener('pagehide', leave);
      session.close();
      controls.current = null;
    };
  }, [recording.id, demo, profile?.id]);

  useLayoutEffect(() => {
    const element = guide.current;
    if (!element) return;
    element.volume = guideLevel;
    if (guideLevel === 0 || !view.playing || !backgroundPlaying || view.phase !== 'ready') {
      element.pause();
      return;
    }
    if (element.paused || Math.abs(element.currentTime - time) > 0.075) element.currentTime = time;
    if (element.paused)
      void element.play().catch((error) => {
        if (error.name !== 'AbortError') {
          setGuideLevel(0);
          setGuideError(true);
        }
      });
  }, [guideLevel, view.playing, backgroundPlaying, view.phase, time, seekRevision]);
  useEffect(() => {
    const element = guide.current;
    return () => element?.pause();
  }, [guideId, view.phase]);

  // Release monitoring on a device change, calibration or hidden tab.
  useEffect(() => {
    if (!monitor) return;
    const input = controls.current?.microphone.activeInput();
    if (!input || view.phase !== 'ready' || calibrationView.status === 'running') {
      setMonitor(false);
      return;
    }
    const context = new AudioContext({ latencyHint: 'interactive' });
    const source = context.createMediaStreamSource(input.stream);
    const gain = context.createGain();
    gain.gain.value = 0.2;
    source.connect(gain).connect(context.destination);
    void context.resume().catch(() => {
      setMonitor(false);
      setRecordError('Retorno de voz indisponível.');
    });
    return () => {
      source.disconnect();
      gain.disconnect();
      void context.close();
    };
  }, [monitor, microphoneView.status, microphoneView.selectedId, view.phase, calibrationView.status]);

  function calibrate() {
    const current = controls.current;
    if (current?.session.view().phase === 'ready' && document.visibilityState === 'visible') {
      void current.calibration.start(() => current.session.pause());
    }
  }

  function toggleInstrumental() {
    const current = controls.current;
    if (!current || current.calibration.view().status === 'running') return;
    if (view.playing) current.session.pause();
    else void current.session.play();
  }

  useEffect(() => {
    const active = controls.current?.microphone.activeInput();
    if (!record || !active || !backgroundPlaying || !view.playing || view.phase !== 'ready') return;
    try {
      const take = recordVoice(active.stream, recording.title, profile?.name);
      return () => {
        if (take.state !== 'inactive') take.stop();
      };
    } catch {
      setRecord(false);
      setRecordError('O navegador não conseguiu gravar o microfone.');
    }
  }, [record, backgroundPlaying, view.playing, view.phase, microphoneView.status, profile?.name, recording.title]);
  function mark(key: keyof typeof categories) {
    if (!beta.current || settings || view.phase !== 'ready') return;
    beta.current.marks.push({
      seconds: Math.round(time * 1000) / 1000,
      issue: categories[key],
      score: { ...scoreView },
      capture: microphoneView.status,
    });
    refreshBeta(n => n + 1);
  }
  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      if (beta.current && !settings && view.phase === 'ready' && !e.altKey && !e.metaKey &&
          !e.ctrlKey && !e.repeat && !e.isComposing && !(e.target instanceof HTMLElement &&
          e.target.closest('textarea,select,[contenteditable],input:not([type=range])'))) {
        const key = e.key.toLowerCase();
        if (key === 'l' || key === 'n' || key === 'm' || key === 'p') mark(key);
      }
      if (e.target instanceof HTMLElement && e.target.closest('input,button,select,summary,textarea')) return;
      if (e.code === 'Space' && view.phase === 'ready') {
        e.preventDefault();
        toggleInstrumental();
      }
      if (e.key === 'Escape') setSettings(false);
    };
    window.addEventListener('keydown', key);
    return () => window.removeEventListener('keydown', key);
  });
  const practice = view.prediction?.practice || track?.publication?.practice;
  const summary = summarizeSegments(finalSegments);
  const displayScore = summary ? { ...summary, status: 'scored' as const } : scoreView;
  const input = microphoneView.status === 'active' ? controls.current?.microphone.activeInput() : undefined;
  const report = beta.current && <BetaReport session={beta.current} title={recording.title}
    score={view.phase === 'closed' ? displayScore : scoreView}
    reference={track?.publication?.artifacts.prediction} final={view.phase === 'closed' && !!summary}
    seek={view.phase === 'ready' ? seconds => {
      controls.current?.session.pause();
      controls.current?.media.seek(seconds);
      setSettings(false);
    } : undefined} />;
  return (
    <section className="sing" ref={shell} aria-label="Canto solo">
      <header className="sing-head">
        <div>
          <small>
            {practice ? 'ENSAIO LOCAL' : demo ? 'DEMONSTRAÇÃO' : 'CANTO SOLO'} · {profile?.name || 'Convidado'}
          </small>
          <h1>{recording.title}</h1>
          <p>{recording.artist}</p>
        </div>
        {!demo && <ScoreStrip score={displayScore} />}
        <div className="sing-actions">
          <button onClick={() => setSettings(!settings)} aria-expanded={settings}>
            Áudio e fundo
          </button>
          <button
            onClick={() =>
              void (
                document.fullscreenElement ? document.exitFullscreen() : shell.current?.requestFullscreen()
              )?.catch(() => setRecordError('Tela cheia indisponível.'))
            }
          >
            Tela cheia
          </button>
          <button
            onClick={() => {
              controls.current?.session.close();
              onExit();
            }}
          >
            Sair
          </button>
        </div>
      </header>
      {view.phase !== 'ready' && <p role="status">{view.message}</p>}
      {view.phase === 'ready' && view.prediction && (
        <>
          {guideId && <audio ref={guide} src={artifactUrl(guideId)} preload="metadata" />}
          <div className={'sing-body' + (settings ? ' editing' : '')}>
            <div className="sound-settings" hidden={!settings}>
              <SoloMicrophone
                monitor={monitor}
                view={microphoneView}
                select={(id) => controls.current?.microphone.select(id)}
                start={() => void controls.current?.microphone.start()}
                stop={() => controls.current?.microphone.stop()}
                calibration={
                  demo
                    ? undefined
                    : {
                        view: calibrationView,
                        start: calibrate,
                        cancel: () => controls.current?.calibration.cancel(),
                      }
                }
              />
              {!demo && microphoneView.status === 'active' && (
                <label>
                  <input
                    type="checkbox"
                    checked={monitor}
                    disabled={calibrationView.status === 'running'}
                    onChange={(e) => setMonitor(e.target.checked)}
                  />
                  Ouvir minha voz · use fones para evitar microfonia
                </label>
              )}
              {guideId && (
                <label>
                  Voz-guia · {Math.round(100 * guideLevel)}% · use fones para evitar interferência
                  <input
                    type="range"
                    min="0"
                    max="1"
                    step=".05"
                    value={guideLevel}
                    onChange={(e) => setGuideLevel(e.target.valueAsNumber)}
                  />
                </label>
              )}
              {guideError && <p role="alert">Não foi possível reproduzir a voz-guia.</p>}
              {!demo && (
                <label>
                  <input type="checkbox" checked={record} onChange={(e) => setRecord(e.target.checked)} /> Gravar
                  minha voz neste navegador · uma gravação por trecho
                </label>
              )}
              {settings && input && calibrationView.status !== 'running' && <InputMeter stream={input.stream} />}
              {!demo && !beta.current && <button onClick={() => {
                beta.current = new BetaSession(scoringFor(view.prediction?.version));
                if (calibrationView.status === 'success')
                  beta.current.calibrationMs = Math.round(calibrationView.seconds * 1000);
                refreshBeta(n => n + 1);
              }}>Ativar teste de canto</button>}
              {settings && report}
              <button onClick={() => setSettings(false)}>Voltar ao palco</button>
            </div>
            <SoloBackground
              time={time}
              playing={view.playing && backgroundPlaying}
              seekRevision={seekRevision}
              importedVideoId={view.importedVideoId}
            >
              {demo ? (
                <SoloTimeline
                  prediction={view.prediction}
                  language={recording.language}
                  time={time}
                  official={official}
                  demo
                  voice={voiceView}
                  seek={(position) => controls.current?.media.seek(position)}
                />
              ) : (
                <Stage
                  official={official}
                  prediction={view.prediction}
                  language={recording.language}
                  time={time}
                  voice={voiceView}
                />
              )}
            </SoloBackground>
          </div>
          {beta.current && !settings && <MarkBar session={beta.current} mark={mark} />}
          <div className="transport">
            <button
              className="primary"
              disabled={calibrationView.status === 'running'}
              onClick={toggleInstrumental}
            >
              {view.playing ? 'Pausar' : time > 0 ? 'Retomar' : 'Cantar'}
            </button>
            <time>{duration(time)}</time>
            <input
              type="range"
              aria-label="Posição do instrumental"
              min="0"
              max={recording.duration}
              step=".05"
              value={time}
              onChange={(event) => controls.current?.media.seek(event.target.valueAsNumber)}
            />
            <time>{duration(recording.duration)}</time>
            <button
              onClick={() =>
                microphoneView.status === 'active'
                  ? controls.current?.microphone.stop()
                  : void controls.current?.microphone.start()
              }
            >
              {microphoneView.status === 'active' ? '● Microfone ligado' : 'Ligar microfone'}
            </button>
          </div>
          <footer className="sing-status">
            <span>
              {record && view.playing && microphoneView.status === 'active' ? '● Gravando voz · ' : ''}
              {demo
                ? 'Demonstração antiga sem pontuação'
                : practice
                  ? view.prediction.melody_events?.some(note => note.eligibility === 'preview-only')
                    ? 'Ensaio · notas em revisão ficam fora do palco e do placar'
                    : 'Ensaio · a afinação só conta nos trechos com alvo'
                  : view.message}
            </span>
            <span>
              {microphoneView.status === 'active'
                ? calibrationView.status === 'success'
                  ? 'Calibrado'
                  : 'Calibre em Áudio e fundo'
                : microphoneView.status === 'idle'
                  ? 'Ligue o microfone para pontuar'
                  : 'Confira o microfone em Áudio e fundo'}
            </span>
            {microphoneView.status === 'active' && view.playing && scoreView.status === 'no-reference' && (
              <span>Sem alvo pontuável</span>
            )}
            {microphoneView.status === 'active' && view.playing && scoreView.status === 'silence' && (
              <span>Sem voz detectada</span>
            )}
            {scoreView.status === 'capture-lost' && <strong>Captura interrompida</strong>}
          </footer>
        </>
      )}
      {recordError && <p role="alert">{recordError}</p>}
      {!demo && view.phase === 'closed' && (
        <div className="final-score">
          <h2>Resultado do canto</h2>
          {view.result ? (
            <SoloResultDetails result={view.result} title={recording.title} />
          ) : displayScore.status === 'idle' ? (
            <p>Nenhum trecho avaliado. Verifique o microfone e a referência musical.</p>
          ) : (
            <SoloScoreReadout view={displayScore} />
          )}
          {!profile && (
            <p>
              Você cantou como convidado. Para guardar pontos no histórico, escolha um perfil antes de começar.
            </p>
          )}
          {report}
          <button onClick={onExit}>Voltar à biblioteca</button>
        </div>
      )}
    </section>
  );
}
