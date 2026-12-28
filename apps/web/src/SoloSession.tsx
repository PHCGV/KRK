import { useLayoutEffect, useRef, useState } from 'react';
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
import { SoloVoiceReadout } from './SoloVoiceReadout';
import { initialScoreView, SoloScore } from './solo-score';
import { SoloResultDetails } from './SoloHistory';
import { SoloScoreReadout } from './SoloScoreReadout';
import { MirrorDemoController, type MirrorDemo } from './mirror-demo';
import type { LocalProfile } from './solo-profiles';
import { SoloSessionController, type SoloSessionSnapshot, type SoloTransport, type SoloView } from './solo-session';

const transport: SoloTransport = {
  open: (id, trackId, profileId) => soloRequest(id, 'PUT', { trackId, profileId }),
  inspect: (id, signal) => soloRequest(id, 'GET', { signal }),
  renew: (id, signal) => soloRequest(id, 'POST', { signal }),
  end: async id => { await soloRequest<SoloSessionSnapshot>(id, 'DELETE'); },
  prediction: (id, signal) => get(artifactUrl(id), signal),
};

export function createSoloMedia(events: {
  changed(time: number, seeked?: boolean): void;
  backgroundPlayback?(playing: boolean): void;
  voiceClock?(clock: VoiceClock | undefined): void;
  ended(): void;
  failed(): void;
}, demo?: MirrorDemo) {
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

  let graph: { context: AudioContext; source: MediaElementAudioSourceNode; gain: GainNode; clock: VoiceClock } | undefined;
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
    return { context, sample() {
      if (!audible || !mediaRunning || audio.paused || audio.seeking || context.state !== 'running') return;
      const before = context.currentTime;
      const position = audio.currentTime;
      const after = context.currentTime;
      return { contextTime: (before + after) / 2, position, duration: audio.duration, rate: audio.playbackRate };
    } };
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
    load(id: string) { audio.src = demo?.artifacts.instrumental ?? artifactUrl(id); },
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

export function SoloTimeline({ prediction, language, time, seek, official, demo, voice }: {
  prediction: Prediction; language: string; time: number; seek: (position: number) => void;
  official?: OfficialLyricsReference | null; demo?: boolean; voice?: VoiceView;
}) {
  return <>
    {official && !demo ? <OfficialLyrics lyrics={official} language={language} time={time} />
      : <SynchronizedLyrics prediction={prediction} language={language} time={time} seek={seek} demo={demo} />}
    <SynchronizedNotes prediction={prediction} time={time} demo={demo} voice={voice} />
  </>;
}

type SoloSessionProps = { onExit(): void } & (
  { track: Track; profile?: LocalProfile; onProfileNotFound?(message: string): void; demo?: never } |
  { demo: MirrorDemo; track?: never; profile?: never; onProfileNotFound?: never }
);

export function SoloSession({ track, demo, profile, onExit, onProfileNotFound }: SoloSessionProps) {
  const recording = track ?? { id: demo.track_id, title: demo.title, artist: 'Ado', language: 'ja', duration: demo.duration };
  const official = useOfficialLyrics(track?.id);
  const [view, setView] = useState<SoloView>({
    phase: 'opening', message: demo ? 'Carregando demonstração local…' : 'Solicitando sessão solo…', playing: false,
  });
  const [{ time, seekRevision }, setClock] = useState({ time: 0, seekRevision: 0 });
  const [backgroundPlaying, setBackgroundPlaying] = useState(false);
  const [microphoneView, setMicrophoneView] = useState(initialMicrophoneView);
  const [calibrationView, setCalibrationView] = useState(initialCalibrationView);
  const [voiceView, setVoiceView] = useState(initialVoiceView);
  const [scoreView, setScoreView] = useState(initialScoreView);
  const controls = useRef<{
    session: SoloSessionController | MirrorDemoController; media: ReturnType<typeof createSoloMedia>; microphone: SoloMicrophoneCapture;
    calibration: SoloCalibration;
  } | null>(null);

  useLayoutEffect(() => {
    let mounted = true;
    let completed = false;
    let scoringInput: ActiveMicrophone | undefined;
    const score = new SoloScore(next => {
      if (mounted) setScoreView(next);
    });
    const voice = new SoloVoice(attachSoloVoice, next => {
      if (mounted) setVoiceView(next);
    }, demo ? undefined : {
      start: () => score.startSegment(),
      frame: frame => score.add(frame),
      end: reason => reason === 'lost' ? score.loseCapture() : score.endSegment(),
    });
    const calibration = new SoloCalibration(measureSoloLatency, next => {
      if (next.status === 'running') score.clear();
      voice.setBlocked(next.status === 'running');
      if (mounted) setCalibrationView(next);
    });
    const microphone = new SoloMicrophoneCapture(navigator.mediaDevices, next => {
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
    const media = createSoloMedia({
      changed: (position, seeked) => {
        if (!demo && seeked) score.clear();
        setClock(previous => !seeked && previous.time === position ? previous
          : { time: position, seekRevision: previous.seekRevision + Number(!!seeked) });
      },
      backgroundPlayback: setBackgroundPlaying,
      voiceClock: clock => voice.setClock(clock),
      ended: () => {
        if (session instanceof MirrorDemoController) {
          session.close();
          return;
        }
        completed = true;
        const input = microphone.activeInput();
        const segments = input?.stream.getAudioTracks().some(track => track.readyState === 'live')
          ? score.finalSegments() : undefined;
        void session.mediaEnded(segments, saveSoloResult);
      },
      failed: () => session.mediaFailed(),
    }, demo);
    const initiallyVisible = document.visibilityState === 'visible';
    const onChange = (next: SoloView) => {
      if (!demo && next.phase === 'ready' && next.prediction) score.setPrediction(next.prediction);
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
        id: crypto.randomUUID(), trackId: recording.id, profileId: profile?.id, transport, media,
        now: () => performance.now(), wallNow: Date.now, initiallyVisible, onChange,
        onProfileNotFound: message => { if (mounted) onProfileNotFound?.(message); },
      });
    controls.current = { session, media, microphone, calibration };
    const visibility = () => session.visibility(document.visibilityState === 'visible');
    const leave = () => session.close();
    document.addEventListener('visibilitychange', visibility);
    document.addEventListener('freeze', leave);
    window.addEventListener('pagehide', leave);
    void session.open();
    return () => {
      mounted = false;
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

  const timeline = view.phase === 'ready' && view.prediction && <>
    <SoloTimeline prediction={view.prediction} language={recording.language} time={time} official={official}
      demo={!!demo} voice={microphoneView.status === 'active' ? voiceView : undefined}
      seek={position => controls.current?.media.seek(position)} />
    <SoloVoiceReadout voice={voiceView} microphone={microphoneView.status} prediction={view.prediction}
      time={time} demo={!!demo} />
  </>;

  return (
    <section aria-labelledby="solo-title">
      <div className="page-heading">
        <div><h1 id="solo-title">{recording.title}</h1><p>{recording.artist || 'Sessão solo'}</p>
          {profile && <p>Perfil da sessão <strong>{profile.name}</strong></p>}
        </div>
        <button onClick={() => { controls.current?.session.close(); onExit(); }}>
          {demo ? 'Sair da demonstração' : view.phase === 'closed' ? 'Voltar à gravação' : 'Sair da sessão'}
        </button>
      </div>
      {demo && <p className="notice">Demonstração interna. Letra sem autorização de distribuição.
        Tempos e notas candidatos, sem validação. Esta sessão não gera pontuação nem gravação.</p>}
      <p role="status" className="notice">{view.message}</p>
      {(view.phase === 'ready' || view.phase === 'paused') && (
        <div className="preview">
          {view.phase === 'ready' && <>
            <button className="primary" disabled={calibrationView.status === 'running'} onClick={toggleInstrumental}>
              {view.playing ? 'Pausar' : time > 0 ? 'Retomar' : 'Tocar instrumental'}
            </button>
            <p>{duration(time)} / {duration(recording.duration)}</p>
            {demo && <label>Posição do instrumental
              <input type="range" min="0" max={recording.duration} step="0.1" value={time}
                onChange={event => controls.current?.media.seek(event.target.valueAsNumber)} />
            </label>}
            <SoloMicrophone view={microphoneView} select={id => controls.current?.microphone.select(id)}
              start={() => void controls.current?.microphone.start()} stop={() => controls.current?.microphone.stop()}
              calibration={demo ? undefined : { view: calibrationView, start: calibrate,
                cancel: () => controls.current?.calibration.cancel() }} />
          </>}
          {demo ? timeline : <>
            <SoloBackground time={time} playing={view.phase === 'ready' && view.playing && backgroundPlaying}
              seekRevision={seekRevision} importedVideoId={view.importedVideoId}>
              {timeline}
            </SoloBackground>
            <SoloScoreReadout view={scoreView} />
          </>}
        </div>
      )}
      {!demo && view.phase === 'closed' && (view.result
        ? <SoloResultDetails result={view.result} title={recording.title} />
        : <SoloScoreReadout view={scoreView} />)}
    </section>
  );
}
