import { useEffect, useState, type FormEvent } from 'react';
import { get, post } from './api';
import type { Track } from './domain';
import { listProfiles, profileOptions, type LocalProfile } from './solo-profiles';
import { SoloHistory } from './SoloHistory';
import { Recordings } from './Recordings';

type Reference = { id: string; kind: string; source: string; removed?: boolean };
export function References({ track, refresh }: { track: Track; refresh: () => void }) {
  const path = '/api/tracks/' + track.id + '/references';
  const [items, setItems] = useState<Reference[]>([]);
  const [message, setMessage] = useState('');
  const [busy, setBusy] = useState(false);
  const load = () =>
    get<{ references: Reference[] }>(path).then((r) => setItems(r.references.filter((i) => !i.removed)));
  useEffect(() => {
    void load().catch(() => setMessage('Não foi possível ler as referências.'));
  }, [path]);
  async function update(form?: FormData, id?: string) {
    setBusy(true);
    setMessage('');
    try {
      if (form) await post(path, form);
      else {
        const response = await fetch(path + '/' + id, { method: 'DELETE', headers: { 'X-KRK-Client': 'web' } });
        if (!response.ok) throw new Error((await response.json()).error.message);
      }
      await load();
      await post('/api/tracks/' + track.id + '/retry');
      setMessage('Referências atualizadas. Acompanhe a validação em Processamento.');
      refresh();
    } catch (error) {
      setMessage(error instanceof Error ? error.message : 'Falha na atualização.');
    } finally {
      setBusy(false);
    }
  }
  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    if ((form.get('file') as File).size > 2097152) {
      setMessage('O arquivo ultrapassa 2 MiB.');
      return;
    }
    void update(form);
  }
  return (
    <details className="refs">
      <summary>Letra ou partitura de referência · {items.length}</summary>
      {items.map((r) => (
        <div className="job-heading" key={r.id}>
          {r.kind === 'melody' ? 'Melodia' : 'Letra'} · {r.source}
          <button disabled={busy} onClick={() => void update(undefined, r.id)}>
            Desassociar
          </button>
        </div>
      ))}
      <form onSubmit={submit}>
        <p>A referência mais recente de cada tipo tem prioridade. Use a mesma gravação e o mesmo andamento.</p>
        <label>
          Letra, legenda ou melodia até 2 MiB
          <input type="file" name="file" accept=".lrc,.elrc,.txt,.ttml,.srt,.vtt,.mid,.midi,.ass,.ssa" required />
        </label>
        <label>
          <input type="checkbox" name="chart" /> O TXT é uma partitura UltraStar v1
        </label>
        <div className="form-grid">
          <label>
            Origem
            <input name="source" required maxLength={1024} />
          </label>
          <label>
            Condições de uso
            <input name="conditions" required maxLength={1024} />
          </label>
        </div>
        <div className="form-grid">
          <label>
            Pista MIDI
            <input name="midi_track" type="number" min="0" placeholder="Automática" />
          </label>
          <label>
            Atraso da referência em segundos
            <input type="number" step=".001" min="0" name="offset" defaultValue={0} />
          </label>
        </div>
        <label>
          Voz UltraStar em dueto
          <select name="ultrastar_voice">
            <option value="">Automática</option>
            <option value="1">P1</option>
            <option value="2">P2</option>
          </select>
        </label>
        <label>
          <input name="confirmed" type="checkbox" value="true" required /> Confirmei a versão e tenho autorização
          para usar o arquivo.
        </label>
        <button disabled={busy}>Adicionar e reprocessar</button>
      </form>
      <p role="status">{message}</p>
    </details>
  );
}

export function History({ tracks }: { tracks: Track[] }) {
  const [profiles, setProfiles] = useState<LocalProfile[]>([]);
  const [selected, setSelected] = useState('');
  const [error, setError] = useState('');
  useEffect(() => {
    void listProfiles()
      .then(setProfiles)
      .catch(() => setError('Não foi possível carregar os perfis.'));
  }, []);
  const profile = profiles.find((item) => item.id === selected) ?? profiles[0];
  return (
    <section className="history">
      <h1>Histórico</h1>
      {profile ? (
        <>
          <select aria-label="Perfil" value={profile.id} onChange={(e) => setSelected(e.target.value)}>
            {profileOptions(profiles).map((o) => (
              <option key={o.id} value={o.id}>
                {o.label}
              </option>
            ))}
          </select>
          <SoloHistory
            key={profile.id}
            profile={profile}
            trackTitle={(id) => tracks.find((t) => t.id === id)?.title}
          />
        </>
      ) : (
        <p>{error || 'Crie um perfil ao começar a cantar para guardar os resultados.'}</p>
      )}
      <Recordings />
    </section>
  );
}

export function Settings({
  health,
}: {
  health?: { version?: string; engine?: string; processing_enabled: boolean; paused: boolean };
}) {
  const [size, setSize] = useState(localStorage.getItem('krk-size') || '1');
  const [ruby, setRuby] = useState(localStorage.getItem('krk-ruby') !== 'off');
  return (
    <section className="settings">
      <h1>Preferências</h1>
      <section>
        <h2>Tela de canto</h2>
        <label>Indicações de canto
          <select defaultValue={localStorage.getItem('krk-guide')??'guided'} onChange={e=>localStorage.setItem('krk-guide',e.target.value)}>
            <option value="guided">Guiado · símbolos e instruções</option>
            <option value="normal">Normal · símbolos</option>
            <option value="minimal">Minimalista · barras e voz</option>
          </select>
        </label>
        <label>
          Tamanho da letra
          <select
            value={size}
            onChange={(e) => {
              setSize(e.target.value);
              localStorage.setItem('krk-size', e.target.value);
            }}
          >
            <option value=".82">Compacto</option>
            <option value="1">Normal</option>
            <option value="1.2">Grande</option>
          </select>
        </label>
        <label>
          <input
            type="checkbox"
            checked={ruby}
            onChange={(e) => {
              setRuby(e.target.checked);
              localStorage.setItem('krk-ruby', e.target.checked ? 'on' : 'off');
            }}
          />{' '}
          Mostrar furigana quando disponível
        </label>
        <p>
          O placar combina 70% de afinação e 30% de ritmo. Técnicas nos mapas a partir da 2.15 valem até 5 pontos extras. Cantar em outra oitava é permitido. Notas em revisão ficam fora do palco e da avaliação.
        </p>
        <p>Selecione e calibre o microfone em Áudio e fundo antes de cantar. A barra de espaço pausa ou retoma.</p>
      </section>
      <section>
        <h2>Diagnóstico local</h2>
        <dl>
          <dt>Serviço</dt>
          <dd>KRK {health?.version || 'indisponível'}</dd>
          <dt>Melodia</dt>
          <dd>{health?.engine || '—'}</dd>
          <dt>Preparação</dt>
          <dd>{!health ? 'Indisponível' : health.paused || !health.processing_enabled ? 'Pausada' : 'Ativa'}</dd>
          <dt>Gravação da voz</dt>
          <dd>Desligada por padrão</dd>
        </dl>
      </section>
    </section>
  );
}
