// Same threshold and refractory interval as the Stage 1 calibration detector.
class CalibrationPulseProcessor extends AudioWorkletProcessor {
  lastPulse = -1;

  process(inputs) {
    const channel = inputs[0]?.[0];
    if (!channel) return true;
    for (let index = 0; index < channel.length; index++) {
      const time = currentTime + index / sampleRate;
      if (time - this.lastPulse > .3 && Math.abs(channel[index]) > .02) {
        this.lastPulse = time;
        this.port.postMessage(time);
        break;
      }
    }
    return true;
  }
}

registerProcessor('krk-calibration-pulse', CalibrationPulseProcessor);
