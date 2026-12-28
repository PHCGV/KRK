import { get } from './api';
import type { Prediction } from './domain';
import type { SoloMedia, SoloView } from './solo-session';

const demoPath = '/api/demo/mirror';

export interface MirrorDemo {
  schema: 'krk.demo-mirror/v1';
  track_id: 'mirror-demo';
  title: string;
  mode: 'experimental';
  source_sha256: string;
  duration: number;
  artifacts: { instrumental: string; prediction: string; guide?: string };
}

export async function getMirrorDemo(signal: AbortSignal) {
  const manifest = await get<MirrorDemo>(demoPath, signal);
  if (manifest?.schema !== 'krk.demo-mirror/v1' || manifest.mode !== 'experimental' ||
      manifest.track_id !== 'mirror-demo' || typeof manifest.title !== 'string' ||
      !/^[a-f0-9]{64}$/.test(manifest.source_sha256) || !Number.isFinite(manifest.duration) || manifest.duration <= 0 ||
      manifest.artifacts?.instrumental !== `${demoPath}/artifacts/instrumental` ||
      manifest.artifacts.prediction !== `${demoPath}/artifacts/prediction`) return;
  return manifest;
}

type DemoPrediction = Prediction & {
  track_id: string;
  time_base: string;
  duration: number;
  demonstration?: { recording_sha256: string };
};

export class MirrorDemoController {
  private readonly request = new AbortController();
  private state: SoloView = { phase: 'opening', playing: false, message: 'Carregando demonstração local…' };
  private prediction?: DemoPrediction;
  private playAttempt = 0;

  constructor(private readonly demo: MirrorDemo, private readonly media: SoloMedia, private visible: boolean,
    private readonly changed: (view: SoloView) => void) {}

  view() { return this.state; }

  async open() {
    try {
      const prediction = await get<DemoPrediction>(this.demo.artifacts.prediction, this.request.signal);
      if (this.request.signal.aborted) return;
      if (prediction?.schema !== 'krk.prediction/v2' || prediction.track_id !== this.demo.track_id ||
          prediction.time_base !== 'recording-start-seconds' ||
          prediction.demonstration?.recording_sha256 !== this.demo.source_sha256 ||
          prediction.lyrics_provenance?.manifest?.authorized !== false ||
          !Number.isFinite(prediction.duration) || Math.abs(prediction.duration - this.demo.duration) > .05 ||
          !Array.isArray(prediction.words) || !Array.isArray(prediction.reading) || !Array.isArray(prediction.melody) ||
          !Array.isArray(prediction.lyrics_lines) || !Array.isArray(prediction.melody_events)) {
        throw new Error();
      }
      this.prediction = prediction;
      this.media.load(this.demo.artifacts.instrumental);
      this.render();
    } catch {
      if (!this.request.signal.aborted) this.close('Os dados da demonstração estão indisponíveis.');
    }
  }

  async play() {
    if (this.state.phase !== 'ready' || this.state.playing) return;
    const attempt = ++this.playAttempt;
    this.render(true);
    try {
      await this.media.play();
    } catch {
      if (attempt === this.playAttempt) this.mediaFailed();
    }
  }

  pause() {
    if (!this.state.playing) return;
    this.playAttempt++;
    this.media.pause();
    this.render();
  }

  visibility(visible: boolean) {
    if (this.request.signal.aborted || visible === this.visible) return;
    this.visible = visible;
    if (!visible && this.state.playing) this.pause();
    else if (this.prediction) this.render();
  }

  mediaFailed() { this.close('Não foi possível tocar o instrumental da demonstração.'); }

  close(message = 'Demonstração encerrada.') {
    if (this.request.signal.aborted) return;
    this.request.abort();
    this.playAttempt++;
    this.media.unload();
    this.notify({ phase: 'closed', message, playing: false });
  }

  private render(playing = false) {
    this.notify({
      phase: this.visible ? 'ready' : 'paused',
      message: this.visible ? 'Instrumental 08 · reprodução local' : 'Demonstração pausada enquanto a aba está oculta.',
      prediction: this.prediction,
      playing,
    });
  }

  private notify(view: SoloView) {
    this.state = view;
    this.changed(view);
  }
}
