import { useState } from 'react';
import { post } from './api';
import { duration, type LyricsProvenance } from './domain';

export interface Choice {
  id: number;
  provider?:string;
  source?:string;
  artist: string;
  duration: number;
  score: number;
  coverage: number;
  text: string;
}
export function LyricChoices({ trackId, source }: { trackId: string; source: LyricsProvenance }) {
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');
  async function select(item: Choice) {
    setBusy(true);
    const path = '/api/tracks/' + encodeURIComponent(trackId);
    const form = new FormData();
    form.set('file', new File([item.text], 'lrclib-' + item.id + '.txt', { type: 'text/plain' }));
    form.set('confirmed', 'true');
    form.set('provider', item.provider ?? 'lrclib');
    form.set('source', item.source ?? 'https://lrclib.net/api/get/' + item.id);
    form.set('conditions', 'Escolha para ensaio local. Recalcular tempos pela voz desta gravação.');
    let stored = false;
    try {
      await post(path + '/references', form);
      stored = true;
      await post(path + '/retry');
      setMessage('Letra escolhida. O alinhamento entrou na fila e respeita a pausa do preparo.');
    } catch (e) {
      setMessage(
        stored ? 'Referência salva. Use Reprocessar música quando a fila estiver disponível.' : String(e),
      );
    } finally {
      setBusy(false);
    }
  }
  if (!source.candidates?.length)
    return source.status === 'offline' || source.status === 'unavailable' ? (
      <p>
        Sem letra disponível na consulta online. Transcrição provisória. Reprocesse para consultar novamente.
      </p>
    ) : null;
  const review = source.status === 'review' || source.status === 'unverified';
  return (
    <details className="lyric-choices" open={review}>
      <summary>
        {review ? 'Confira a letra · transcrição provisória' : 'Conferir versões da letra'}
      </summary>
      <p>
        Compare as frases com o vocal. A escolha substitui a referência ativa e recalcula os tempos nesta
        gravação. A correspondência é estimada.
      </p>
      {source.candidates.map((item) => (
        <details key={item.source ?? item.id}>
          <summary>
            {item.provider ?? 'LRCLIB'} · {item.artist} · {duration(item.duration)} · {item.text.split('\n').length} linhas ·{' '}
            {(item.score * 100).toFixed(1)}%
          </summary>
          <p className="reference-lyrics-text">{item.text}</p>
          <button disabled={busy} onClick={() => void select(item)}>
            Usar esta letra e realinhar
          </button>
        </details>
      ))}
      <p role="status">{message}</p>
    </details>
  );
}
