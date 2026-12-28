import { useEffect, useRef, useState, type FormEvent } from 'react';
import { HttpError, post } from './api';
import { activeJob, duration, languages, stateLabel, stages, type Job, type State, type Track } from './domain';
import { useCatalog } from './useCatalog';
import { Preview } from './Preview';
import { SoloSession } from './SoloSession';
import { getMirrorDemo, type MirrorDemo } from './mirror-demo';
import { SoloProfilePicker } from './SoloProfilePicker';
import type { LocalProfile } from './solo-profiles';
import { References, History, Settings } from './LibraryTools';
import './style.css';
import './studio.css';
import './social.css';
import {Lobby,Avatar} from './Lobby';

function Badge({ state }: { state: State }) {
  return (
    <span className={`badge ${state}`}>
      <span aria-hidden="true" />
      {stateLabel(state)}
    </span>
  );
}
function SourcePicker() {
  return <label>Origem da letra
    <select name="lyrics_provider" defaultValue="auto">
      <option value="auto">Automático · comparar as fontes</option>
      <option value="lrclib">LRCLIB</option>
      <option value="lyrics.ovh">lyrics.ovh · informe o artista</option>
      <option value="local">Transcrição local</option>
    </select>
  </label>
}

function ImportForm({ done }: { done: () => void }) {
  const [kind, setKind] = useState<'file' | 'link'>('file');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError('');
    const form = event.currentTarget;
    const data = new FormData(form);
    try {
      await post(
        kind === 'file' ? '/api/imports/file' : '/api/imports/link',
        kind === 'file' ? data : Object.fromEntries(data),
      );
      form.reset();
      done();
    } catch (error) {
      setError(error instanceof Error ? error.message : 'Não foi possível importar.');
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className="import-sheet">
      <div className="section-heading">
        <span className="eyebrow">Adicionar ao seu catálogo</span>
        <h2>Qual é a próxima música?</h2>
        <p>O original será preservado. A preparação acontece em segundo plano, uma música por vez.</p>
      </div>
      <div className="tabs" aria-label="Tipo de importação">
        <button aria-pressed={kind === 'file'} onClick={() => setKind('file')}>
          Arquivo do computador
        </button>
        <button aria-pressed={kind === 'link'} onClick={() => setKind('link')}>
          Link de uma música
        </button>
      </div>
      <form onSubmit={submit}>
        {kind === 'file' ? (
          <label className="file-field">
            <span className="file-symbol" aria-hidden="true">
              ↥
            </span>
            <strong>Escolha o arquivo de áudio</strong>
            <span>MP3, WAV, FLAC, OGG, M4A, AAC ou MP4 · até 1 GB</span>
            <input
              aria-label="Arquivo de áudio"
              name="file"
              type="file"
              accept=".mp3,.wav,.flac,.ogg,.m4a,.aac,.mp4"
              required
            />
          </label>
        ) : (
          <label>
            Link da faixa
            <input name="url" type="url" placeholder="YouTube, Spotify ou Apple Music" required />
            <small>Você confirma a gravação do YouTube antes de qualquer download.</small>
          </label>
        )}
        {kind === 'file' && <SourcePicker />}
        <div className="form-grid">
          <label>
            Título <span className="muted">(opcional)</span>
            <input name="title" maxLength={300} placeholder="Nome da música" />
          </label>
          <label>
            Artista <span className="muted">(opcional)</span>
            <input name="artist" maxLength={300} placeholder="Quem canta?" />
          </label>
        </div>
        <label>
          Idioma
          <select name="language" defaultValue="auto">
            {Object.entries(languages).map(([code, label]) => (
              <option key={code} value={code}>
                {label}
              </option>
            ))}
          </select>
        </label>
        {error ? (
          <p role="alert" className="notice error">
            {error}
          </p>
        ) : null}
        <div className="form-footer">
          <span>Seus arquivos ficam neste computador.</span>
          <button className="primary" disabled={busy}>
            {busy ? 'Enviando…' : kind === 'file' ? 'Importar música' : 'Buscar gravações'}{' '}
            <span aria-hidden="true">↗</span>
          </button>
        </div>
      </form>
    </section>
  );
}
function Candidates({ job, act }: { job: Job; act: (path: string, data?: object) => Promise<void> }) {
  const [provider,setProvider]=useState("auto");
  const [video, setVideo] = useState(false);
  return (
    <div className="candidates">
        <span onChange={e=>setProvider((e.target as HTMLSelectElement).value)}><SourcePicker /></span>
      <label className="checkbox">
        <input type="checkbox" checked={video} onChange={(event) => setVideo(event.target.checked)} />
        Incluir vídeo da gravação (usa mais espaço)
      </label>
      {job.candidates?.length ? (
        job.candidates.map((candidate) => (
          <div className="candidate" key={candidate.url}>
            <div>
              <strong>{candidate.title}</strong>
              <p>
                {candidate.channel || candidate.artist || 'Intérprete não informado'} ·{' '}
                {duration(candidate.duration)} · {candidate.version || 'Versão não identificada'}
              </p>
              <a href={candidate.url} target="_blank" rel="noreferrer">
                Conferir no YouTube ↗
              </a>
            </div>
            <button onClick={() => void act(`/api/jobs/${job.id}/confirm`, { url: candidate.url, video, lyrics_provider:provider })}>
              Usar esta gravação
            </button>
          </div>
        ))
      ) : (
        <p className="notice">
          Não há candidato suficiente. Complete a identificação abaixo ou indique o link do YouTube correspondente.
        </p>
      )}
    </div>
  );
}
function Refine({ job, act }: { job: Job; act: (path: string, data?: object) => Promise<void> }) {
  return (
    <details className="refine">
      <summary>Procurar outra versão ou completar identificação</summary>
      <form
        onSubmit={(event) => {
          event.preventDefault();
          void act(`/api/jobs/${job.id}/refine`, Object.fromEntries(new FormData(event.currentTarget)));
        }}
      >
        <div className="form-grid">
          <label>
            Título da música
            <input name="title" defaultValue={job.title} maxLength={300} />
          </label>
          <label>
            Artista da música
            <input name="artist" defaultValue={job.artist} maxLength={300} />
          </label>
        </div>
        <label>
          YouTube correspondente <span className="muted">(opcional)</span>
          <input
            name="youtube_url"
            type="url"
            defaultValue={job.youtube_url}
            placeholder="https://www.youtube.com/watch?v=…"
          />
        </label>
        <small>O link inicialmente solicitado continua registrado. A busca não baixa áudio.</small>
        <button>Buscar novamente</button>
      </form>
    </details>
  );
}
function JobList({
  jobs,
  act,
  select,
}: {
  jobs: Job[];
  act: (path: string, data?: object) => Promise<void>;
  select: (id: string) => void;
}) {
  return (
    <div className="job-list">
      {jobs.length ? (
        jobs.map((job) => (
          <article className="job" key={job.id}>
            <div className="job-heading">
              <div>
                <span className="eyebrow">{job.kind === 'retry' ? 'Nova tentativa' : 'Importação'}</span>
                <h3>{job.title || job.filename || job.url || 'Preparando música'}</h3>
              </div>
              {job.practice ? <span className="practice-tag">Ensaio</span> : <Badge state={job.state} />}
            </div>
            <p>
              {job.practice ? 'Disponível para ensaio. Há trechos em revisão.' : job.message ||
                (activeJob(job) && job.next
                  ? stages[job.next]
                  : job.duplicate
                    ? 'Origem adicionada à música existente.'
                    : stateLabel(job.state))}
            </p>
            {job.state === 'awaiting-confirmation' ? <Candidates job={job} act={act} /> : null}
            {job.kind === 'link' &&
            !job.track_id &&
            ['awaiting-confirmation', 'failed', 'cancelled'].includes(job.state) ? (
              <Refine job={job} act={act} />
            ) : null}
            <div className="job-actions">
              {job.track_id ? <button onClick={() => select(job.track_id!)}>Ver música</button> : null}
              {activeJob(job) ? (
                <button
                  className="quiet"
                  disabled={job.cancel_requested}
                  onClick={() => void act(`/api/jobs/${job.id}/cancel`)}
                >
                  {job.cancel_requested ? 'Cancelando…' : 'Cancelar trabalho'}
                </button>
              ) : null}
              {!job.track_id && ['failed', 'cancelled'].includes(job.state) ? (
                <button onClick={() => void act(`/api/jobs/${job.id}/retry`)}>Tentar importação novamente</button>
              ) : null}
            </div>
          </article>
        ))
      ) : (
        <div className="empty">
          <span aria-hidden="true">✓</span>
          <h2>Nenhum trabalho por aqui</h2>
          <p>As importações e tentativas de preparação aparecerão aqui.</p>
        </div>
      )}
    </div>
  );
}
function Details({
  track,
  jobs,
  act,
  back,
  sing,
  enqueue,
  refresh,
}: {
  track: Track;
  jobs: Job[];
  act: (path: string) => Promise<void>;
  back: () => void;
  sing: () => void;
  enqueue: () => void;
  refresh: () => void;
}) {
  const active = jobs.find((job) => job.track_id === track.id && activeJob(job));
  const metrics = track.publication?.metrics;
  const pendingNotes = metrics ? metrics.notes - metrics.supported_notes - (metrics.excluded_notes ?? 0) : 0;
  const gaps = metrics?.unresolved_gaps ?? metrics?.lead_gaps ?? 0;
  const details = useRef<HTMLElement>(null);
  function startSolo() {
    details.current?.querySelectorAll<HTMLMediaElement>('audio, video').forEach((media) => media.pause());
    sing();
  }
  return (
    <section ref={details} className="details">
      <button className="back" onClick={back}>
        ← Voltar à biblioteca
      </button>
      <div className="track-heading">
        <div className="record large" aria-hidden="true">
          <span>KRK</span>
        </div>
        <div>
          <span className="eyebrow">Sua gravação</span>
          <h1>{track.title}</h1>
          <p>
            {track.artist || 'Artista não informado'} · {languages[track.language] || track.language} ·{' '}
            {duration(track.duration)}
          </p>
          {track.publication?.practice ? (
            <span className="practice-tag">Ensaio</span>
          ) : (
            <Badge state={track.state} />
          )}
        </div>
      </div>
      {active ? (
        <div className="notice">
          {stages[active.next ?? ''] || stateLabel(active.state)}. Você pode continuar ouvindo os resultados
          disponíveis.
          <button onClick={() => void act(`/api/jobs/${active.id}/cancel`)}>Cancelar preparação</button>
        </div>
      ) : (
        <button onClick={() => void act(`/api/tracks/${track.id}/retry`)}>Reprocessar música</button>
      )}
      {track.last_error ? (
        <p role="alert" className="notice error">
          {track.last_error}
        </p>
      ) : null}
      {(track.state === 'ready' || track.publication?.practice) && (
        <>
          <button className="primary" onClick={startSolo}>
            {track.publication?.practice ? 'Ensaiar' : 'Cantar'}
          </button>
          <button onClick={enqueue}>Adicionar à fila</button>
        </>
      )}
      {track.publication?.practice && (
        <div className="quality-bar">
          <span>Ensaio · referência em revisão</span>
          <span>
            {track.publication.metrics.aligned_lines} de {track.publication.metrics.total_lines} linhas com tempo
          </span>
          <span>{track.publication.metrics.supported_notes} notas corroboradas</span>
          {pendingNotes > 0 && <span>{pendingNotes} em revisão</span>}
          <span>{gaps === 1 ? '1 lacuna' : `${gaps} lacunas`} em investigação (≥ 250 ms)</span>
          {metrics && metrics.transitions > 0 && <span>
            {metrics.transitions === 1 ? '1 transição vocal estimada' : `${metrics.transitions} transições vocais estimadas`} fora do placar
          </span>}
          {metrics && metrics.unpitched_breaks > 0 && <span>
            {metrics.unpitched_breaks === 1 ? '1 trecho' : `${metrics.unpitched_breaks} trechos`} sem altura estável
          </span>}
          {metrics && metrics.excluded_notes > 0 && <span>
            {metrics.excluded_notes === 1 ? '1 barra excluída' : `${metrics.excluded_notes} barras excluídas`} por falta de voz confirmada
          </span>}
          {track.publication.metrics.rejected_fragments > 0 && <span>
            {track.publication.metrics.rejected_fragments === 1 ? '1 fragmento descartado' :
              `${track.publication.metrics.rejected_fragments} fragmentos descartados`}
          </span>}
        </div>
      )}
      <References key={"refs-" + track.id} track={track} refresh={refresh} />
      <Preview key={track.id} track={track} />
      <div className="provenance">
        <h2>Origem e identificação</h2>
        {track.sources.map((source, index) => (
          <div key={index}>
            <strong>{source.kind === 'file' ? 'Arquivo local' : 'Áudio obtido do YouTube'}</strong>
            <p>{source.filename || source.confirmed?.title}</p>
            {source.requested_url ? <p>Link solicitado: {source.requested_url}</p> : null}
            {source.confirmed ? <p>Fonte efetiva: {source.confirmed.url}</p> : null}
          </div>
        ))}
        <details>
          <summary>Identificador de integridade (SHA-256)</summary>
          <code>{track.sha256}</code>
        </details>
      </div>
    </section>
  );
}
type SoloEntry = { track: Track } & (
  | { phase: 'profiles'; selectedId?: string; admissionError?: string }
  | { phase: 'session'; profile?: LocalProfile }
);

type AppMode = 'catalog' | 'error' | MirrorDemo;

function MirrorDemoApp({ demo }: { demo: MirrorDemo }) {
  const [open, setOpen] = useState(true);
  return (
    <main>
      <header className="topbar">
        <span>KRK / Demonstração</span>
        <span className="local-label">LOCAL</span>
      </header>
      <div className="workspace">
        {open ? (
          <SoloSession demo={demo} onExit={() => setOpen(false)} />
        ) : (
          <section>
            <h1>{demo.title}</h1>
            <button className="primary" onClick={() => setOpen(true)}>
              Abrir demonstração
            </button>
          </section>
        )}
      </div>
    </main>
  );
}

export default function App() {
  const [mode, setMode] = useState<AppMode>();
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    const request = new AbortController();
    void getMirrorDemo(request.signal)
      .then((demo) => {
        if (!request.signal.aborted) setMode(demo ?? 'error');
      })
      .catch((error) => {
        if (!request.signal.aborted)
          setMode(error instanceof HttpError && error.status === 404 ? 'catalog' : 'error');
      });
    return () => request.abort();
  }, [attempt]);

  if (mode === 'catalog') return <CatalogApp />;
  if (mode === 'error')
    return (
      <main className="workspace">
        <p role="alert">Não foi possível abrir o KRK.</p>
        <button
          onClick={() => {
            setMode(undefined);
            setAttempt((previous) => previous + 1);
          }}
        >
          Tentar novamente
        </button>
      </main>
    );
  if (mode) return <MirrorDemoApp demo={mode} />;
  return (
    <main className="workspace">
      <p role="status">Abrindo KRK…</p>
    </main>
  );
}

function CatalogApp() {
  const catalog = useCatalog();
  const [page, setPage] = useState<'home' | 'room' | 'library' | 'import' | 'jobs' | 'queue' | 'history' | 'settings'>('home');
  const [selected, setSelected] = useState('');
  const [solo, setSolo] = useState<SoloEntry>();
  const [query, setQuery] = useState('');
  const [language, setLanguage] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [queuedIndex, setQueuedIndex] = useState<number>();
  const [queue, setQueue] = useState<string[]>(() => {
    try {
      const value = JSON.parse(localStorage.getItem('krk-queue') || '[]');
      return Array.isArray(value) ? value : [];
    } catch {
      return [];
    }
  });
  useEffect(() => localStorage.setItem('krk-queue', JSON.stringify(queue)), [queue]);
  const pending = catalog.jobs.filter(activeJob).length;
  const track = catalog.tracks.find((item) => item.id === selected);
  const visible = catalog.tracks.filter(
    (item) =>
      `${item.title} ${item.artist}`.toLocaleLowerCase().includes(query.toLocaleLowerCase()) &&
      (!language || item.language === language),
  );
  function navigate(next: typeof page) {
    setQueuedIndex(undefined);
    setPage(next);
    setSelected('');
    setSolo(undefined);
    setError('');
  }
  async function act(path: string, data = {}) {
    if (busy) return;
    setBusy(true);
    setError('');
    try {
      await post(path, data);
      await catalog.refresh();
    } catch (error) {
      setError(error instanceof Error ? error.message : 'Não foi possível concluir.');
    } finally {
      setBusy(false);
    }
  }
  if(page==='room')return <main className="workspace"><Lobby tracks={catalog.tracks} exit={()=>navigate('home')}/></main>;
  return (
    <div className="app-shell">
      <aside className="sidebar">
        <a
          className="brand"
          href="#"
          onClick={(event) => {
            event.preventDefault();
            navigate('library');
          }}
        >
          <span className="brand-icon" aria-hidden="true">
            ♫
          </span>
          krk<span className="brand-dot">.</span>
        </a>
        <p className="sidebar-caption">ALPHA 03</p>
        <nav aria-label="Principal">
          <button className={page==='home'?'selected':''} onClick={()=>navigate('home')}><span>⌂</span> Início</button>
          <button onClick={()=>navigate('room')}><span>◉</span> Jogar em grupo</button>
          <button className={page === 'library' ? 'selected' : ''} onClick={() => navigate('library')}>
            <span aria-hidden="true">▤</span> Biblioteca
          </button>
          <button className={page === 'import' ? 'selected' : ''} onClick={() => navigate('import')}>
            <span aria-hidden="true">＋</span> Importar música
          </button>
          <button className={page === 'jobs' ? 'selected' : ''} onClick={() => navigate('jobs')}>
            <span aria-hidden="true">◷</span> Processamento{' '}
            {pending ? <span className="count">{pending}</span> : null}
          </button>
          <button className={page === 'queue' ? 'selected' : ''} onClick={() => navigate('queue')}>
            <span>≡</span> Fila de canto {queue.length || ''}
          </button>
          <button className={page === 'history' ? 'selected' : ''} onClick={() => navigate('history')}>
            <span>↺</span> Histórico
          </button>
          <button className={page === 'settings' ? 'selected' : ''} onClick={() => navigate('settings')}>
            <span>⚙</span> Preferências
          </button>
        </nav>
        <div className="sidebar-bottom">
          <span className={`connection ${catalog.connected ? 'online' : ''}`}>
            {catalog.connected ? 'Neste computador' : 'Reconectando'}
          </span>
          <p>KRK · 3.0 α1</p>
        </div>
      </aside>
      <main>
        <header className="topbar">
          <span>
            KRK /{' '}
            {solo
              ? 'Canto'
              : track
                ? 'Gravação'
                : page === 'home' ? 'Início' : page === 'library'
                  ? 'Biblioteca'
                  : page === 'import'
                    ? 'Importação'
                    : page === 'jobs'
                      ? 'Processamento'
                      : page === 'history'
                        ? 'Histórico'
                        : page === 'queue'
                          ? 'Fila de canto'
                          : 'Preferências'}
          </span>
          <span className="local-label">
            LOCAL <span aria-hidden="true">●</span>
          </span>
        </header>
        <div className="workspace">
          {catalog.error || error ? (
            <p role="alert" className="notice error">
              {error || catalog.error}
            </p>
          ) : null}
          {!solo && (catalog.health?.paused || catalog.health?.processing_enabled === false) ? (
            <p className="notice">
              Preparação pausada. A biblioteca e os áudios disponíveis continuam acessíveis.
            </p>
          ) : null}
          {solo?.phase === 'profiles' ? (
            <SoloProfilePicker
              title={solo.track.title}
              selectedId={solo.selectedId}
              admissionError={solo.admissionError}
              trackTitle={(id) => catalog.tracks.find((item) => item.id === id)?.title}
              back={() => {
                setQueuedIndex(undefined);
                setSolo(undefined);
              }}
              choose={(profile) => {
                if (queuedIndex != null) setQueue((q) => q.filter((_, index) => index !== queuedIndex));
                setQueuedIndex(undefined);
                setSolo({ phase: 'session', track: solo.track, profile });
              }}
            />
          ) : solo?.phase === 'session' ? (
            <SoloSession
              track={solo.track}
              profile={solo.profile}
              onExit={() => {
                setSolo(undefined);
                void catalog.refresh();
              }}
              onProfileNotFound={(message) =>
                setSolo({
                  phase: 'profiles',
                  track: solo.track,
                  selectedId: solo.profile?.id,
                  admissionError: message,
                })
              }
            />
          ) : track ? (
            <Details
              track={track}
              jobs={catalog.jobs}
              act={act}
              back={() => setSelected('')}
              refresh={() => void catalog.refresh()}
              enqueue={() => {
                setQueue((q) => [...q, track.id]);
                navigate('queue');
              }}
              sing={() => setSolo({ phase: 'profiles', track })}
            />
          ) : page === 'home' ? (
             <section className="social">
             <div className="row3"><h1>Hora de cantar</h1><span className="member"><Avatar i={Number(localStorage.getItem('krk-avatar'))||0}/>{localStorage.getItem('krk-alias')||'Convidado'}</span></div>
             <div className="hero3">
               <div className="disc3" aria-hidden="true">♫</div>
               <small>KRK  /  MULTIPLAYER EM LAN</small>
               <h2>Seu grupo.<br/>Seu palco.</h2>
               <p>Reúna até 8 pessoas para cantar por turnos.</p>
               <button className="mint" onClick={()=>navigate('room')}>Criar ou entrar em sala ↗</button>
               <button onClick={()=>navigate('library')}>Cantar sozinho</button>
             </div>
             <div className="row3"><h2>Na sua biblioteca</h2><button onClick={()=>navigate('import')}>＋ Adicionar música</button></div>
             <div className="grid3">{catalog.tracks.slice(0,6).map((t,i)=><button className="album3" key={t.id} onClick={()=>{setPage('library');setSelected(t.id)}}>
               <span className={'art3 art'+i} aria-hidden="true">♫</span><span><b>{t.title}</b><br/>{t.artist} · {duration(t.duration)}</span></button>)}</div>
             </section>
          ) : page === 'import' ? (
            <ImportForm
              done={() => {
                navigate('jobs');
                void catalog.refresh();
              }}
            />
          ) : page === 'settings' ? (
            <Settings health={catalog.health} />
          ) : page === 'history' ? (
            <History tracks={catalog.tracks} />
          ) : page === 'queue' ? (
            <>
              <div className="page-heading">
                <h1>Fila de canto</h1>
                <button onClick={() => navigate('library')}>Escolher músicas</button>
              </div>
              {!queue.length && <p>Abra uma música da biblioteca e adicione à fila para começar.</p>}
              {queue.map((id, i) => {
                const t = catalog.tracks.find((item) => item.id === id);
                return (
                  <article className="queue-row" key={i}>
                    <span>{i + 1}</span>
                    <strong>{t?.title || 'Faixa indisponível'}</strong>
                    <button
                      disabled={!i}
                      onClick={() => {
                        const q = queue.slice();
                        q.splice(i, 1);
                        q.splice(i - 1, 0, id);
                        setQueue(q);
                      }}
                    >
                      Subir
                    </button>
                    <button onClick={() => setQueue((q) => q.filter((_, idx) => idx !== i))}>Remover</button>
                    <button
                      className="primary"
                      disabled={!t || !(t.state === 'ready' || t.publication?.practice)}
                      onClick={() => {
                        if (t) {
                          setQueuedIndex(i);
                          setSolo({ phase: 'profiles', track: t });
                        }
                      }}
                    >
                      Cantar
                    </button>
                  </article>
                );
              })}
            </>
          ) : page === 'jobs' ? (
            <>
              <div className="page-heading">
                <div>
                  <span className="eyebrow">Do arquivo à prévia</span>
                  <h1>Processamento</h1>
                  <p>Cada etapa fica registrada. Você pode cancelar e tentar de novo.</p>
                </div>
              </div>
              <JobList jobs={catalog.jobs} act={act} select={setSelected} />
            </>
          ) : (
            <>
              <div className="page-heading collection">
                <div>
                  <span className="eyebrow">Seu repertório</span>
                  <h1>
                    Biblioteca<span className="total">{catalog.tracks.length}</span>
                  </h1>
                  <p>Escolha uma faixa para cantar ou montar a fila.</p>
                </div>
                <button className="primary" onClick={() => navigate('import')}>
                  ＋ Importar música
                </button>
              </div>
              <div className="catalog-toolbar">
                <label className="search">
                  <span aria-hidden="true">⌕</span>
                  <input
                    aria-label="Buscar título ou artista"
                    placeholder="Buscar título ou artista"
                    value={query}
                    onChange={(event) => setQuery(event.target.value)}
                  />
                </label>
                <select
                  aria-label="Filtrar idioma"
                  value={language}
                  onChange={(event) => setLanguage(event.target.value)}
                >
                  <option value="">Todos os idiomas</option>
                  {Object.entries(languages)
                    .filter(([code]) => code !== 'auto')
                    .map(([code, label]) => (
                      <option key={code} value={code}>
                        {label}
                      </option>
                    ))}
                </select>
              </div>
              {!catalog.loaded ? (
                <p role="status">Abrindo biblioteca…</p>
              ) : !visible.length ? (
                <div className="empty">
                  <div className="record" aria-hidden="true">
                    <span>♫</span>
                  </div>
                  <h2>
                    {catalog.tracks.length ? 'Nenhuma música encontrada' : 'Seu repertório começa com uma música'}
                  </h2>
                  <p>
                    {catalog.tracks.length
                      ? 'Tente outro título, artista ou idioma.'
                      : 'Importe um arquivo ou confirme uma gravação a partir de um link.'}
                  </p>
                  {!catalog.tracks.length ? (
                    <button onClick={() => navigate('import')}>Adicionar primeira música ↗</button>
                  ) : null}
                </div>
              ) : (
                <div className="track-list">
                  <div className="list-labels">
                    <span>Gravação</span>
                    <span>Idioma</span>
                    <span>Preparação</span>
                    <span>Duração</span>
                  </div>
                  {visible.map((item) => (
                    <button className="track-row" key={item.id} onClick={() => setSelected(item.id)}>
                      <span className="track-name">
                        <span className="record small" aria-hidden="true">
                          <span>♪</span>
                        </span>
                        <span>
                          <strong>{item.title}</strong>
                          <small>{item.artist || 'Artista não informado'}</small>
                        </span>
                      </span>
                      <span className="track-language">{languages[item.language] || 'Detectando'}</span>
                      {item.publication?.practice ? (
                        <span className="practice-tag">Ensaio</span>
                      ) : (
                        <Badge state={item.state} />
                      )}
                      <span className="track-duration">
                        {duration(item.duration)} <span aria-hidden="true">↗</span>
                      </span>
                    </button>
                  ))}
                </div>
              )}
              <footer className="catalog-footnote">
                O modo Ensaio usa referências em revisão. Só as notas corroboradas entram na avaliação.
              </footer>
            </>
          )}
        </div>
      </main>
    </div>
  );
}
