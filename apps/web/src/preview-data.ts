import type { LyricLine, MelodyEvent, PitchFrame, Quality, Prediction } from './domain';

export function previewCapabilities(prediction?: Prediction) {
  const quality = prediction?.quality;
  const current = prediction?.schema === 'krk.prediction/v2' && quality?.schema === 'krk.quality/v1';
  const lyrics = !!current && quality?.text?.status === 'passed' && quality?.alignment?.status === 'passed';
  return { lyrics, notes: !!current && quality?.melody?.status === 'passed',
    reading: lyrics && quality?.reading?.status === 'passed' };
}

export function qualityNotices(quality?: Quality): string[] {
  if (!quality || quality.schema !== 'krk.quality/v1') return ['Letra automática sem verificação independente; pode omitir ou inventar palavras.'];
  return [...new Set([quality.text, quality.alignment, quality.reading, quality.melody]
    .flatMap(dimension => dimension?.reasons ?? []))];
}

export function eligible(frame: PitchFrame) {
  if (!frame.f0 || !Number.isFinite(frame.f0)) return false;
  if (frame.contract) return frame.contract === 'krk.pitch-frame/v2' && frame.eligible === true && frame.voiced === true && frame.native_confidence != null && Number.isFinite(frame.native_confidence);
  return (frame.confidence ?? 0) >= .5;
}
function validLeadEvent(event: MelodyEvent) {
  return event.schema === 'krk.melody/v1' && event.lead_status === 'probable' && Number.isFinite(event.start) &&
    Number.isFinite(event.end) && event.start >= 0 && event.end > event.start &&
    Number.isFinite(event.pitch_hz_median) && event.pitch_hz_median > 0 && Number.isFinite(event.pitch_midi_float);
}
export function eligibleEvent(event: MelodyEvent) {
  return event.eligibility === 'eligible' && validLeadEvent(event);
}

export function demoCandidateEvent(event: MelodyEvent) {
  return (event.eligibility === 'eligible' || event.eligibility === 'preview-only') && validLeadEvent(event);
}

export function lyricWindow<T extends { start: number; end: number }>(words: T[], time: number): T[] {
  return words.filter(word => word.end >= time - 4 && word.start <= time + 16);
}
export function lyricLineWindow(lines: LyricLine[], time: number): LyricLine[] {
  const timed = lines.filter((line): line is LyricLine & { start: number; end: number } =>
    line.status === 'aligned' && line.start != null && line.end != null && line.end > line.start)
    .sort((a, b) => a.start - b.start);
  if (!timed.length) return [];
  let index = timed.findIndex(line => line.start <= time && line.end > time);
  if (index < 0) {
    for (let candidate = timed.length - 1; candidate >= 0; candidate -= 1) {
      if (timed[candidate].start <= time) { index = candidate; break; }
    }
    if (index < 0) index = 0;
  }
  return timed.slice(Math.max(0, index - 1), index + 2);
}
