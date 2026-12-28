/** Timestamp a pulse in raw samples, independently of the YIN analysis window. */
export function pulseOnset(samples, sampleRate, startTime, lastPulse) {
  for (let i = 0; i < samples.length; i++) {
    const t = startTime + i / sampleRate;
    if (t - lastPulse > .3 && Math.abs(samples[i]) > .02) return t;
  }
  return null;
}
