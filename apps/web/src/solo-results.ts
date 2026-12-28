import { uniqueAwards, type Award } from './techniques';
export interface SoloResultMetrics {
  techniques?: Award[];
  start_seconds: number;
  end_seconds: number;
  pitch: number;
  rhythm: number | null;
}

export const maxSoloResultSegments = 32;
export const maxSoloResultBytes = 8192;
export const soloScoringVersion = 'solo-experimental-1';
export const scoringFor = (version?: string) =>
  version === 'studio-3.0' ? ('solo-v7' as const) : version === 'studio-2.17' ? ('solo-v6' as const) : version === 'studio-2.16' ? ('solo-v5' as const) : version === 'studio-2.15'
    ? ('solo-v4' as const)
    : version?.startsWith('studio-')
      ? ('solo-v3' as const)
      : soloScoringVersion;

export interface SoloResultInput {
  prediction_artifact_id: string;
  scoring_version: typeof soloScoringVersion | 'solo-v2' | 'solo-v3' | 'solo-v4' | 'solo-v5' | 'solo-v6' | 'solo-v7';
  segments: SoloResultMetrics[];
}

export interface SoloResult {
  practice?: boolean;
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
  return (
    received != null &&
    expected.start_seconds === received.start_seconds &&
    expected.end_seconds === received.end_seconds &&
    expected.pitch === received.pitch &&
    expected.rhythm === received.rhythm &&
    JSON.stringify(expected.techniques) === JSON.stringify(received.techniques)
  );
}

// Weight contiguous takes by duration. A missing rhythm measurement never adds
// a zero or changes the weights in a segment with both measurements.
export function summarizeSegments(segments: readonly SoloResultMetrics[]) {
  let pitch = 0,
    rhythm = 0,
    seconds = 0,
    rhythmSeconds = 0;
  for (const segment of segments) {
    const duration = segment.end_seconds - segment.start_seconds;
    if (!(duration > 0)) continue;
    pitch += duration * segment.pitch;
    seconds += duration;
    if (segment.rhythm !== null) {
      rhythm += duration * segment.rhythm;
      rhythmSeconds += duration;
    }
  }
  const techniques = segments.some((s) => s.techniques)
    ? { techniques: uniqueAwards(segments.flatMap((s) => s.techniques ?? [])) }
    : {};
  return seconds
    ? { ...techniques, pitch: pitch / seconds, rhythm: rhythmSeconds ? rhythm / rhythmSeconds : null }
    : undefined;
}
