export interface SoloResultMetrics {
  start_seconds: number;
  end_seconds: number;
  pitch: number;
  rhythm: number | null;
}

export const maxSoloResultSegments = 32;
export const maxSoloResultBytes = 8192;
export const soloScoringVersion = 'solo-experimental-1';

export interface SoloResultInput {
  prediction_artifact_id: string;
  scoring_version: typeof soloScoringVersion;
  segments: SoloResultMetrics[];
}

export interface SoloResult {
  session_id: string;
  profile_id: string;
  track_id: string;
  publication_id: string;
  prediction_artifact_id: string;
  reference_version: string;
  scoring_version: string;
  metrics: SoloResultMetrics;
  segments?: SoloResultMetrics[];
  created_at: number;
}

export function sameSoloMetrics(expected: SoloResultMetrics, received?: SoloResultMetrics) {
  return received != null && expected.start_seconds === received.start_seconds &&
    expected.end_seconds === received.end_seconds && expected.pitch === received.pitch && expected.rhythm === received.rhythm;
}
