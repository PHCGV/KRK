/** Monophonic YIN, cumulative mean-normalized difference, parabolic interpolation. */
export function yin(samples, sampleRate, threshold = 0.15) {
  let energy = 0;
  for (const sample of samples) energy += sample * sample;
  const rms = Math.sqrt(energy / samples.length);
  if (rms < 0.008) return { f0: null, confidence: 0, rms };
  const min = Math.max(2, Math.floor(sampleRate / 1400));
  const max = Math.min(Math.floor(sampleRate / 65), Math.floor(samples.length / 2) - 1);
  const length = samples.length - max;
  const difference = new Float32Array(max + 1);
  let sum = 0;
  difference[0] = 1;
  for (let tau = 1; tau <= max; tau++) {
    let value = 0;
    for (let i = 0; i < length; i++) value += (samples[i] - samples[i + tau]) ** 2;
    sum += value;
    difference[tau] = sum ? value * tau / sum : 1;
  }
  let tau = min;
  while (tau < max) {
    if (difference[tau] < threshold) {
      while (tau + 1 <= max && difference[tau + 1] < difference[tau]) tau++;
      const left = difference[tau - 1], middle = difference[tau], right = difference[tau + 1] ?? middle;
      const denominator = 2 * (2 * middle - right - left);
      const refined = tau + (denominator ? (right - left) / denominator : 0);
      return { f0: sampleRate / refined, confidence: 1 - middle, rms };
    }
    tau++;
  }
  return { f0: null, confidence: 0, rms };
}

// Preserve the low-frequency estimate. At transitions the shorter window can
// isolate a periodic syllable without shifting the timestamp of the frame.
export function studioPitch(samples, sampleRate) {
  const full = yin(samples, sampleRate);
  if (full.f0 !== null || full.rms < 0.008 / Math.SQRT2) return full;
  const center = yin(samples.subarray(256, 768), sampleRate);
  return center.f0 === null ? full : center;
}
