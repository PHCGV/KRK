interface Pitch { f0: number | null; confidence: number; rms: number }
export function yin(samples: Float32Array, sampleRate: number, threshold?: number): Pitch;
export function studioPitch(samples: Float32Array, sampleRate: number): Pitch;
