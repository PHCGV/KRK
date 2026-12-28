export type State = 'importing' | 'awaiting-confirmation' | 'queued' | 'processing' | 'ready' | 'blocked' | 'failed' | 'cancelled' | 'completed';
const labels: Record<State, string> = {
  importing: 'Importando', 'awaiting-confirmation': 'Aguardando confirmação',
  queued: 'Na fila', processing: 'Processando', ready: 'Pronta', blocked: 'Bloqueada',
  failed: 'Falha', cancelled: 'Cancelada', completed: 'Importada',
};
export const stateLabel = (state: State) => labels[state] ?? state;
export const activeJob = (job: { state: State }) => ['importing', 'awaiting-confirmation', 'queued', 'processing'].includes(job.state);
export const duration = (seconds?: number) => seconds == null ? '—' : `${Math.floor(seconds / 60)}:${String(Math.floor(seconds % 60)).padStart(2, '0')}`;
export const languages: Record<string, string> = { auto: 'Detectar automaticamente', pt: 'Português', en: 'Inglês', ja: 'Japonês' };
export const stages: Record<string, string> = { inspect: 'Validando áudio', identify: 'Buscando gravações', download: 'Baixando gravação', normalize: 'Normalizando áudio', separate: 'Separando vocal', transcribe: 'Transcrevendo letra', align: 'Alinhando palavras', melody: 'Extraindo notas', reading: 'Preparando leitura', publish: 'Validando resultados' };
export interface Candidate { url: string; title: string; artist?: string; channel?: string; duration?: number; version?: string }
export interface Job {
  practice?: boolean;
  id: string; track_id?: string; state: State; kind: string; next?: string; title?: string;
  filename?: string; url?: string; artist?: string; youtube_url?: string; message?: string; error_code?: string; candidates?: Candidate[];
  created_at: number; duplicate?: boolean; cancel_requested?: boolean;
}
export interface Publication {
  practice?: boolean;
  id: string; decision: string; reasons: string[]; artifacts: Record<string, string>;
  metrics: Record<string, number>; quality?: Quality; created_at: number;
}
export interface Source { kind: string; requested_url?: string; filename?: string; confirmed?: Candidate; imported_at: number }
export interface Track {
  id: string; title: string; artist: string; language: string; duration: number; state: State;
  original_artifact_id: string; video_artifact_id?: string; sources: Source[]; sha256: string;
  publication?: Publication; experimental_publication?: Publication; last_error?: string;
}
interface AcousticReview {
  start: number; end: number; reason: string; scored: [number, number][];
  observations?: number; periodicity_peak?: number; rejected_midi?: number;
}
export interface Prediction {
  practice?: boolean; version?: string; duration?: number;
  chart_diagnostics?: {
    lead_gaps: [number, number][];
    acoustic_review?: AcousticReview[];
    break_review?: AcousticReview[];
    transitions?: { start: number; end: number; reason: 'brief-tone' | 'pickup' | 'release' | 'articulation' }[];
    unpitched_breaks?: {
      start: number; end: number; reason: string; observations: number; periodicity_peak: number; speech_p90: number;
    }[];
    voice_review?: { start: number; end: number; reason: string }[];
    gap_evidence?: { start: number; end: number; reason: string; swift_frames: number; rmvpe_frames: number }[];
    source: string;
  };
  schema?: string;
  quality?: Quality;
  lyrics_text?: string;
  lyrics_provenance?: LyricsProvenance;
  words: { text: string; start: number; end: number }[];
  lyrics_lines?: LyricLine[];
  alignment?: TimelineManifest;
  reading: { text: string; reading: string | null; start: number; end: number; unknown?: boolean }[];
  melody: PitchFrame[];
  melody_events?: MelodyEvent[];
}
export interface LyricToken {
  surface: string; reading?: string | null; start: number | null; end: number | null;
  timing_status: 'observed' | 'unmatched' | 'ambiguous' | 'not-timed'; unknown?: boolean; reading_source?: string | null;
}
export interface LyricLine {
  id: string; ordinal: number; surface: string; start: number | null; end: number | null;
  status: 'aligned' | 'unmatched' | 'ambiguous'; tokens: LyricToken[];
  delivery?: 'spoken' | 'sung' | 'mixed';
  method?: string | null; confidence?: number | null; reason?: string | null; evidence_ids?: string[];
}
export interface TimelineManifest {
  schema: 'krk.timeline/v2'; source: 'observed-asr' | 'observed-asr-and-ctc' | 'timed-reference' | 'automatic-transcription' | 'forced-ctc';
  reference_text_sha256?: string; algorithm_version: string; synthetic_timing: false;
}
export interface LyricsProvenance {
  candidates?:import("./LyricChoices").Choice[];
  status?: string;
  provider?: string;
  authorization_status?: string;
  matching_error?: number | null;
  manifest?: { source?: string; provider?: string; authorized?: boolean; conditions?: string };
}
export interface Quality {
  schema: 'krk.quality/v1';
  text?: QualityDimension; alignment?: QualityDimension; reading?: QualityDimension; melody?: QualityDimension;
}
interface QualityDimension { status: 'passed' | 'failed' | 'unverified' | 'not-applicable'; reasons: string[] }
export interface PitchFrame { t: number; f0: number | null; confidence?: number; contract?: string; native_confidence?: number | null; eligible?: boolean; voiced?: boolean }
export interface MelodyEvent {
  midi?:number; tuning?:number; attack?:boolean; reattack?:boolean; continuation?:boolean; bar_id?:string; original_midi?:number; techniques?:import('./techniques').Cue[];
  method?: string;
  schema: 'krk.melody/v1'; id: string; start: number; end: number;
  pitch_hz_median: number; pitch_midi_float: number;
  curve: { t: number; f0_hz: number; target_midi?: number; bend?: boolean }[]; voiced_ratio: number;
  confidence: { swift_agreement?: number; rmvpe_salience?: number; pyin?: number | null; torchcrepe?: number | null };
  source: 'lead-vocal-candidate'; lead_status: 'probable' | 'ambiguous' | 'excluded';
  eligibility: 'eligible' | 'preview-only' | 'excluded'; reason?: string;
}
