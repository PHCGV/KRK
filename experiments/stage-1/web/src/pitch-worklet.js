import { yin, studioPitch } from './yin.js';
import { pulseOnset } from './calibration.js';

class PitchProcessor extends AudioWorkletProcessor {
  constructor(options) {
    super();
    this.decimation = Math.max(1, Math.floor(sampleRate / 12000));
    this.buffer = new Float32Array(1024);
    this.ordered = new Float32Array(1024);
    this.index = 0;
    this.total = 0;
    this.counter = 0;
    this.sum = 0;
    this.clipped = false;
    this.detect = options.processorOptions?.studio ? studioPitch : yin;
    this.calibration = options.processorOptions?.calibration ?? false;
    this.lastPulse = -1;
  }
  process(inputs) {
    const channel = inputs[0]?.[0];
    if (!channel) return true;
    if (this.calibration) {
      const t = pulseOnset(channel, sampleRate, currentTime, this.lastPulse);
      if (t !== null) { this.lastPulse = t; this.port.postMessage({ kind: 'pulse', t }); }
      return true;
    }
    for (let i = 0; i < channel.length; i++) {
      this.sum += channel[i];
      this.clipped ||= Math.abs(channel[i]) >= .99;
      if (++this.counter < this.decimation) continue;
      this.buffer[this.index] = this.sum / this.decimation;
      this.sum = 0;
      this.counter = 0;
      this.index = (this.index + 1) % this.buffer.length;
      this.total++;
      if (this.total >= 1024 && this.total % 256 === 0) {
        for (let j = 0; j < 1024; j++) this.ordered[j] = this.buffer[(this.index + j) % 1024];
        const pitch = this.detect(this.ordered, sampleRate / this.decimation);
        // The timestamp is the center of the analysis window, not message arrival time.
        const t = currentTime + i / sampleRate - 512 * this.decimation / sampleRate;
        this.port.postMessage({ ...pitch, t, capture: 'ok', clipped: this.clipped });
        this.clipped = false;
      }
    }
    return true; // Outputs stay zero: no voice monitoring and no PCM leaves this processor.
  }
}
registerProcessor('krk-pitch', PitchProcessor);
