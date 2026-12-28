import { HttpError } from './api';
import type { Prediction } from './domain';
import { maxSoloResultBytes, maxSoloResultSegments, sameSoloMetrics, scoringFor,
  type SoloResult, type SoloResultInput, type SoloResultMetrics } from './solo-results';

type SoloReason = 'worker-exiting' | 'worker-lock-busy' | 'completed' | 'cancelled' |
  'client-timeout' | 'drain-timeout' | 'service-restarted' | 'media-ended';

export interface SoloSessionSnapshot {
  id: string;
  track_id: string;
  profile_id?: string;
  publication_id: string;
  config_version: string;
  artifacts: { instrumental: string; prediction: string; video?: string };
  state: 'draining' | 'ready' | 'ended' | 'aborted';
  reason?: SoloReason;
  lease_remaining_ms?: number;
}

export interface SoloTransport {
  open(id: string, trackId: string, profileId?: string): Promise<SoloSessionSnapshot>;
  inspect(id: string, signal: AbortSignal): Promise<SoloSessionSnapshot>;
  renew(id: string, signal: AbortSignal): Promise<SoloSessionSnapshot>;
  end(id: string): Promise<void>;
  prediction(id: string, signal: AbortSignal): Promise<unknown>;
}

export type SoloResultWriter = (id: string, input: SoloResultInput, signal: AbortSignal) => Promise<SoloResult>;

export interface SoloMedia {
  load(id: string): void;
  arm(remainingMs: number): void;
  play(): Promise<void>;
  pause(): void;
  unload(): void;
}

export interface SoloView {
  phase: 'opening' | 'draining' | 'loading' | 'ready' | 'paused' | 'closed';
  message: string;
  playing: boolean;
  prediction?: Prediction;
  importedVideoId?: string;
  result?: SoloResult;
}

interface Options {
  id: string;
  trackId: string;
  profileId?: string;
  transport: SoloTransport;
  media: SoloMedia;
  onChange(view: SoloView): void;
  onProfileNotFound?(message: string): void;
  now(): number;
  wallNow(): number;
  initiallyVisible?: boolean;
}

const initialView: SoloView = { phase: 'opening', message: 'Solicitando sessão solo…', playing: false };
const renewalInterval = 5000;
const requestTimeout = 3000;
const cutoffMargin = 1000;
const leaseLost = 'A concessão da sessão expirou. Abra outra sessão para continuar.';
const renewalFailed = 'A renovação da sessão falhou. A reprodução foi encerrada.';
const artifactFailed = 'Os artefatos da sessão estão indisponíveis. A reprodução foi encerrada.';
const reasons: Record<SoloReason, string> = {
  'worker-exiting': 'Aguardando o encerramento da preparação…',
  'worker-lock-busy': 'Aguardando a liberação da trava de preparação…',
  completed: 'Sessão encerrada.',
  'media-ended': 'Sessão concluída.',
  cancelled: 'Sessão cancelada.',
  'client-timeout': 'A concessão da sessão expirou.',
  'drain-timeout': 'A preparação não liberou os recursos a tempo.',
  'service-restarted': 'O serviço foi reiniciado.',
};

function terminal(snapshot: SoloSessionSnapshot) {
  return snapshot.state === 'ended' || snapshot.state === 'aborted';
}

function reason(snapshot: SoloSessionSnapshot) {
  return (snapshot.reason && reasons[snapshot.reason]) || 'Sessão encerrada.';
}

function isPrediction(value: unknown, trackId: string): value is Prediction {
  if (typeof value !== 'object' || value === null) return false;
  const data = value as Record<string, unknown>;
  return data.schema === 'krk.prediction/v2' && data.track_id === trackId &&
    data.time_base === 'recording-start-seconds' && Array.isArray(data.words) &&
    Array.isArray(data.reading) && Array.isArray(data.melody);
}

class RequestTimeout extends Error {}

function bounded<T>(request: Promise<T>, duration = requestTimeout) {
  let timeout: ReturnType<typeof setTimeout>;
  const expiry = new Promise<never>((_, reject) => {
    timeout = setTimeout(() => reject(new RequestTimeout('A solicitação excedeu o prazo.')), duration);
  });
  return Promise.race([request, expiry]).finally(() => clearTimeout(timeout));
}

function retryable(error: unknown) {
  return error instanceof RequestTimeout || error instanceof TypeError || error instanceof SyntaxError ||
    (error instanceof HttpError && (error.status === 408 || error.status === 429 || error.status >= 500));
}

export class SoloSessionController {
  private readonly abort = new AbortController();
  private readonly profileId?: string;
  private state = initialView;
  private pinned?: SoloSessionSnapshot;
  private prediction?: Prediction;
  private importedVideoId?: string;
  private ready = false;
  private visible: boolean;
  private playing = false;
  private opening = false;
  private closed = false;
  private polling = false;
  private renewing = false;
  private fresh = false;
  private visibilityVersion = 0;
  private playbackVersion = 0;
  private endsAt = 0;
  private wallEndsAt = 0;
  private cutoffTimer?: ReturnType<typeof setTimeout>;
  private renewalTimer?: ReturnType<typeof setTimeout>;
  private pollTimer?: ReturnType<typeof setTimeout>;

  constructor(private readonly options: Options) {
    this.profileId = options.profileId;
    this.visible = options.initiallyVisible ?? true;
  }

  view() { return this.state; }

  async open() {
    if (this.opening || this.closed || this.pinned) return;
    this.opening = true;
    const { id, trackId, transport } = this.options;
    const sent = this.stamp();
    const attempt = transport.open(id, trackId, this.profileId).then(snapshot => {
      if (this.closed && snapshot.id === id && snapshot.track_id === trackId && !terminal(snapshot)) {
        this.release();
      }
      return snapshot;
    });
    try {
      const snapshot = await bounded(attempt, 10000);
      if (this.closed) return;
      try {
        this.checkSnapshot(snapshot);
      } catch (error) {
        if (snapshot?.id === id && snapshot.track_id === trackId && !terminal(snapshot)) this.release();
        throw error;
      }
      if (terminal(snapshot)) {
        this.finish(reason(snapshot), false);
        return;
      }
      this.pinned = snapshot;
      // Keep the opening video independent of later lease replies and media errors.
      const video = snapshot.artifacts.video;
      if (typeof video === 'string' && video) this.importedVideoId = video;
      this.fresh = this.visible && this.visibilityVersion === 0;
      this.acceptLease(snapshot, sent);
      await this.acceptState(snapshot);
    } catch (error) {
      if (this.closed) return;
      const message = error instanceof Error ? error.message : 'Não foi possível abrir a sessão.';
      this.finish(message);
      if (error instanceof HttpError && error.code === 'profile-not-found') this.options.onProfileNotFound?.(message);
    } finally {
      this.opening = false;
    }
  }

  visibility(visible: boolean) {
    if (this.closed || visible === this.visible) return;
    this.visible = visible;
    this.visibilityVersion++;
    if (!visible) {
      this.fresh = false;
      this.pause();
      clearTimeout(this.renewalTimer);
      clearTimeout(this.pollTimer);
      this.pollTimer = undefined;
      this.render();
      return;
    }
    if (this.pinned && this.checkDeadline()) void this.renew();
  }

  async play() {
    if (this.closed || !this.visible || !this.fresh || !this.ready || !this.prediction ||
        this.playing || !this.checkDeadline()) return;
    const version = ++this.playbackVersion;
    try {
      this.options.media.arm(this.remaining());
      this.playing = true;
      this.render();
      await this.options.media.play();
    } catch {
      if (version === this.playbackVersion) this.finish('Não foi possível iniciar o áudio da sessão.');
    }
  }

  pause() {
    if (!this.playing) return;
    this.playbackVersion++;
    this.playing = false;
    this.options.media.pause();
    this.render();
  }

  mediaFailed() { this.finish(artifactFailed); }
  close() { this.finish('Sessão encerrada.'); }

  async mediaEnded(segments: readonly SoloResultMetrics[] | undefined, save: SoloResultWriter) {
    const { pinned, profileId } = this;
    if (this.closed) return;
    if (!pinned || !profileId || !segments?.length || this.state.phase !== 'ready' || !this.playing) {
      this.close();
      return;
    }
    if (!this.checkDeadline()) return;
    if (segments.length > maxSoloResultSegments) {
      this.finish(`Resultado não salvo. A sessão ultrapassou o limite de ${maxSoloResultSegments} trechos.`);
      return;
    }
    const input: SoloResultInput = {
      prediction_artifact_id: pinned.artifacts.prediction,
      scoring_version: scoringFor(this.prediction?.version),
      segments: segments.map(metrics => ({ ...metrics })),
    };
    const byteLimit=['solo-v4', 'solo-v5', 'solo-v6','solo-v7'].includes(input.scoring_version)?65536:maxSoloResultBytes;
    if (new TextEncoder().encode(JSON.stringify(input)).byteLength > byteLimit) {
      this.finish(`Resultado não salvo. O tamanho ultrapassou ${byteLimit} bytes.`);
      return;
    }
    // Closing locally stops capture and renewal synchronously. The result PUT owns server finalization.
    this.finish('Salvando resultado experimental…', false);
    const closed = this.state;
    try {
      const result = await this.saveResult(pinned, input, save);
      this.notify({ ...closed, result, message: 'Resultado experimental salvo.' });
    } catch (error) {
      const message = error instanceof HttpError && !retryable(error) ? error.message :
        'Não foi possível confirmar o salvamento. Consulte o histórico do perfil.';
      this.notify({ ...closed, message });
    }
  }

  private async saveResult(pinned: SoloSessionSnapshot, input: SoloResultInput, save: SoloResultWriter) {
    for (const backoff of [250, 500, 0]) {
      const abort = new AbortController();
      try {
        const result = await bounded(save(pinned.id, input, abort.signal));
        if (!result || result.session_id !== pinned.id || result.profile_id !== this.profileId ||
            result.track_id !== pinned.track_id || result.publication_id !== pinned.publication_id ||
            result.prediction_artifact_id !== input.prediction_artifact_id ||
            result.scoring_version !== input.scoring_version ||
            !/^[a-f0-9]{64}$/.test(result.reference_version) || !Number.isFinite(result.created_at) ||
            !sameSoloMetrics(input.segments[input.segments.length - 1], result.metrics) ||
            !Array.isArray(result.segments) || result.segments.length !== input.segments.length ||
            !input.segments.every((metrics, index) => sameSoloMetrics(metrics, result.segments?.[index]))) {
          throw new Error('O serviço devolveu um resultado incompatível.');
        }
        return result;
      } catch (error) {
        if (!backoff || !retryable(error)) throw error;
      } finally {
        abort.abort();
      }
      await new Promise(resolve => setTimeout(resolve, backoff));
    }
    throw new Error('Não foi possível confirmar o salvamento.');
  }

  private stamp() { return { mono: this.options.now(), wall: this.options.wallNow() }; }
  private remaining() {
    return Math.min(this.endsAt - this.options.now(), this.wallEndsAt - this.options.wallNow());
  }

  private checkDeadline() {
    if (this.remaining() > 0) return true;
    this.finish(leaseLost);
    return false;
  }

  private acceptLease(snapshot: SoloSessionSnapshot, sent: ReturnType<SoloSessionController['stamp']>) {
    const duration = snapshot.lease_remaining_ms;
    if (typeof duration !== 'number' || !Number.isFinite(duration) || duration <= cutoffMargin) {
      this.finish(leaseLost);
      return;
    }
    this.endsAt = sent.mono + duration - cutoffMargin;
    this.wallEndsAt = sent.wall + duration - cutoffMargin;
    if (!this.checkDeadline()) return;
    clearTimeout(this.cutoffTimer);
    this.cutoffTimer = setTimeout(() => this.finish(leaseLost), this.remaining());
    if (this.playing) this.options.media.arm(this.remaining());
    this.scheduleRenewal(sent.mono);
  }

  private scheduleRenewal(sent: number) {
    clearTimeout(this.renewalTimer);
    if (!this.visible || this.closed) return;
    this.renewalTimer = setTimeout(() => void this.renew(),
      Math.max(0, sent + renewalInterval - this.options.now()));
  }

  private async renew() {
    if (this.closed || !this.visible || this.renewing || !this.checkDeadline()) return;
    const { transport, id } = this.options;
    const version = this.visibilityVersion;
    const sent = this.stamp();
    this.renewing = true;
    try {
      const snapshot = await bounded(transport.renew(id, this.abort.signal));
      if (this.closed || version !== this.visibilityVersion || !this.checkDeadline()) return;
      this.checkSnapshot(snapshot);
      if (terminal(snapshot)) {
        this.finish(reason(snapshot), false);
        return;
      }
      this.fresh = true;
      this.acceptLease(snapshot, sent);
      void this.acceptState(snapshot);
    } catch (error) {
      if (this.closed || version !== this.visibilityVersion) return;
      if (error instanceof HttpError && error.status === 410) {
        this.finish('A sessão solo já terminou.', false);
        void this.readTerminalReason();
      } else {
        this.finish(renewalFailed, !(error instanceof HttpError && error.status === 404));
      }
    } finally {
      this.renewing = false;
      if (!this.closed && this.visible && version !== this.visibilityVersion) void this.renew();
    }
  }

  private async readTerminalReason() {
    try {
      const snapshot = await bounded(this.options.transport.inspect(this.options.id, AbortSignal.timeout(requestTimeout)));
      this.checkSnapshot(snapshot);
      if (terminal(snapshot)) this.notify({ ...this.state, message: reason(snapshot) });
    } catch { /* The terminal notice already explains why playback stopped. */ }
  }

  private schedulePoll() {
    if (this.pollTimer !== undefined || this.polling || this.closed || !this.visible || this.ready) return;
    this.pollTimer = setTimeout(() => {
      this.pollTimer = undefined;
      void this.poll();
    }, 1000);
  }

  private async poll() {
    const version = this.visibilityVersion;
    this.polling = true;
    try {
      const snapshot = await bounded(this.options.transport.inspect(this.options.id, this.abort.signal));
      if (!this.closed && version === this.visibilityVersion && this.checkDeadline()) {
        this.checkSnapshot(snapshot);
        await this.acceptState(snapshot);
      }
    } catch (error) {
      if (!this.closed && version === this.visibilityVersion) {
        this.finish('Não foi possível consultar a sessão solo.', !(error instanceof HttpError && error.status === 404));
      }
    } finally {
      this.polling = false;
      this.schedulePoll();
    }
  }

  private checkSnapshot(snapshot: SoloSessionSnapshot) {
    const pinned = this.pinned;
    if (snapshot.id !== this.options.id || snapshot.track_id !== this.options.trackId || snapshot.profile_id !== this.profileId ||
        !snapshot.publication_id || !snapshot.artifacts?.instrumental || !snapshot.artifacts.prediction ||
        !['draining', 'ready', 'ended', 'aborted'].includes(snapshot.state) ||
        (pinned && (snapshot.publication_id !== pinned.publication_id ||
          snapshot.config_version !== pinned.config_version ||
          snapshot.artifacts.instrumental !== pinned.artifacts.instrumental ||
          snapshot.artifacts.prediction !== pinned.artifacts.prediction))) {
      throw new Error('O serviço devolveu dados incompatíveis com a sessão.');
    }
  }

  private async acceptState(snapshot: SoloSessionSnapshot) {
    if (this.closed) return;
    if (terminal(snapshot)) {
      this.finish(reason(snapshot), false);
    } else if (snapshot.state === 'ready' && !this.ready) {
      this.ready = true;
      this.render();
      try {
        const value = await bounded(this.options.transport.prediction(snapshot.artifacts.prediction, this.abort.signal),
          10000);
        if (this.closed || !this.checkDeadline()) return;
        if (!isPrediction(value, this.options.trackId)) throw new Error(artifactFailed);
        this.prediction = value;
        this.options.media.load(snapshot.artifacts.instrumental);
        this.render();
      } catch {
        this.mediaFailed();
      }
    } else {
      this.render(snapshot.reason && reasons[snapshot.reason]);
      this.schedulePoll();
    }
  }

  private release() {
    void this.options.transport.end(this.options.id).catch(() => { /* The service expires the lease. */ });
  }

  private finish(message: string, release = true) {
    if (this.closed) return;
    this.closed = true;
    this.playbackVersion++;
    this.options.media.unload();
    this.abort.abort();
    clearTimeout(this.cutoffTimer);
    clearTimeout(this.renewalTimer);
    clearTimeout(this.pollTimer);
    this.notify({ phase: 'closed', message, playing: false });
    if (release && this.pinned) this.release();
  }

  private render(drainingMessage?: string) {
    if (this.closed) return;
    if (!this.visible || (this.pinned && !this.fresh)) {
      this.notify({ phase: 'paused', message: 'Aguardando confirmação da sessão em primeiro plano…', playing: false });
    } else if (this.prediction) {
      this.notify({ phase: 'ready', message: 'A preparação está suspensa durante a sessão.', playing: this.playing,
        prediction: this.prediction, importedVideoId: this.importedVideoId });
    } else if (this.ready) {
      this.notify({ phase: 'loading', message: 'Carregando os artefatos da sessão…', playing: false });
    } else if (this.pinned) {
      this.notify({ phase: 'draining', message: drainingMessage ?? 'Aguardando a preparação liberar os recursos…',
        playing: false });
    } else {
      this.notify(initialView);
    }
  }

  private notify(view: SoloView) {
    this.state = view;
    this.options.onChange(view);
  }
}
