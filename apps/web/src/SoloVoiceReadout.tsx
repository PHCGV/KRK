import type { Prediction } from './domain';
import { eligibleEvent, previewCapabilities } from './preview-data';
import type { MicrophoneView } from './solo-microphone';
import type { VoiceView } from './solo-voice';

export function SoloVoiceReadout({ voice, microphone, prediction, time, demo }: {
  voice: VoiceView; microphone: MicrophoneView['status']; prediction: Prediction; time: number; demo?: boolean;
}) {
  if (microphone === 'disconnected') {
    return <p role="status">Captura de voz perdida.</p>;
  }
  if (microphone !== 'active' || voice.status === 'idle') return null;

  const position = 'position' in voice ? voice.position : time;
  const reference = !demo && previewCapabilities(prediction).notes && prediction.melody_events?.some(event =>
    eligibleEvent(event) && event.start <= position && position < event.end);

  return <section aria-label="Altura da voz">
    {voice.status === 'voiced' ? <p>Altura da voz: <strong>{Math.round(voice.f0)} Hz</strong></p>
      : voice.status === 'silent' ? <p>Sem voz detectada.</p>
      : voice.status === 'unavailable' ? <p>Detecção vocal indisponível.</p>
      : <p>Aguardando a detecção vocal…</p>}
    {!demo && !reference && <p>Referência melódica indisponível neste trecho.</p>}
  </section>;
}
