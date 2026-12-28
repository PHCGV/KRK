import { artifactUrl, get } from './api';
import type { Prediction, Track, MelodyEvent } from './domain';
import { attachSoloVoice } from './solo-voice-audio';
import type { TimedVoiceFrame } from './solo-voice';

export const exercise = 'warmup';
export async function loadChart(id: string, tracks: Track[]) {
  if (id !== exercise) {
    const track = tracks.find((t) => t.sha256 === id);
    if (!track?.publication) throw Error('Esta gravação precisa estar preparada neste PC.');
    const map = await get<Prediction>(artifactUrl(track.publication.artifacts.prediction));
    if (map.lyrics_provenance?.manifest?.authorized === false)
      throw Error('Referência restrita ao ensaio local.');
    return { map, url: artifactUrl(track.publication.artifacts.instrumental), language: track.language };
  }
  const note: MelodyEvent = {
    schema: 'krk.melody/v1',
    id: 'hold',
    start: 2,
    end: 9,
    midi: 57,
    pitch_hz_median: 220,
    pitch_midi_float: 57,
    curve: [],
    voiced_ratio: 1,
    confidence: {},
    source: 'lead-vocal-candidate',
    lead_status: 'probable',
    eligibility: 'eligible',
    attack: true,
    bar_id: 'hold',
  };
  const map: Prediction = {
    schema: 'krk.prediction/v2',
    version: 'studio-3.0',
    duration: 11,
    practice: true,
    quality: {
      schema: 'krk.quality/v1',
      melody: { status: 'passed', reasons: [] },
      text: { status: 'passed', reasons: [] },
      alignment: { status: 'passed', reasons: [] },
    },
    words: [],
    reading: [],
    melody: [],
    melody_events: [note],
  };
  return { map, language: 'pt', url: '' };
}
export type Chart = Awaited<ReturnType<typeof loadChart>>;
export class PerformanceAudio {
  context = new AudioContext();
  stopToken = new AbortController();
  stream?: MediaStream;
  media?: HTMLAudioElement;
  stop() {
    this.stopToken.abort();
    this.stream?.getTracks().forEach((t) => t.stop());
    if (this.media) {
      this.media.pause();
      this.media.removeAttribute('src');
      this.media.load();
    }
    if (this.context.state !== 'closed') void this.context.close();
  }
  async start(
    chart: Chart,
    connect: (track: MediaStreamTrack) => Promise<void>,
    send: (f: TimedVoiceFrame) => void,
    end: () => void,
    fail: () => void,
  ) {
    const c = this.context;
    await c.resume();
    const mic = (this.stream = await navigator.mediaDevices.getUserMedia({ audio: true }));
    const signal = this.stopToken.signal;
    if (signal.aborted) {
      this.stop();
      return;
    }
    const mix = c.createMediaStreamDestination();
    const voice = c.createMediaStreamSource(mic);
    voice.connect(mix);
    mic.getAudioTracks()[0].onended = fail;
    const gain = c.createGain();
    gain.gain.value = 0.55;
    gain.connect(c.destination);
    gain.connect(mix);
    let start = Infinity;
    await attachSoloVoice(
      c,
      mic,
      signal,
      (f) => {
        const position = this.media ? this.media.currentTime - (c.currentTime - f.t) : f.t - start;
        if (signal.aborted || position < 0 || !Number.isFinite(position) || this.media?.paused) return;
        send({ position, capturedAt: f.t, f0: f.f0, rms: f.rms });
      },
      fail,
    );
    await connect(mix.stream.getAudioTracks()[0]);
    signal.throwIfAborted();
    const finish = () => {
      if (!signal.aborted) end();
    };
    if (chart.url) {
      const audio = (this.media = new Audio(chart.url));
      c.createMediaElementSource(audio).connect(gain);
      audio.onended = finish;
      audio.onerror = () => {
        if (!signal.aborted) fail();
      };
      await audio.play();
    } else {
      start = c.currentTime;
      const osc = c.createOscillator();
      osc.frequency.value = 220;
      const env = c.createGain();
      env.gain.value = 0.2;
      env.gain.linearRampToValueAtTime(0, start + 1.7);
      osc.connect(env);
      env.connect(gain);
      osc.onended = finish;
      osc.start();
      osc.stop(start + 11);
    }
  }
}
