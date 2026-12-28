import { useEffect, useRef, useState } from 'react';
import { createRoom, change, complete, ranking, type Room, type Command, type Person } from './room';
import { Peer } from './room-peer';
import { exercise, loadChart, PerformanceAudio, type Chart } from './room-audio';
import { SoloScore, initialScoreView } from './solo-score';
import { ScoreStrip } from './Stage';
import { SoloTimeline } from './SoloSession';
import type { TimedVoiceFrame } from './solo-voice';
import type { Track } from './domain';

const signalHost = import.meta.env.VITE_KRK_SIGNAL || '';
const online =
  /^wss:\/\/krk-signal\.[a-z0-9-]+\.workers\.dev$/.test(signalHost) || signalHost === 'ws://127.0.0.1:8789';
const icons = ['✦', '☾', '◆', '✿', '☀', '♠', '▲', '⚡'];
export function Avatar({ i }: { i: number }) {
  return (
    <span className="avatar" style={{ background: 'hsl(' + ((165 + i * 51) % 360) + ' 80% 74%)' }}>
      {icons[i]}
    </span>
  );
}
type Event =
  | { kind: 'hello'; person: Person }
  | { kind: 'state'; room: Room; you: string }
  | { kind: 'cmd'; command: Command }
  | { kind: 'frame'; turn: string; frame: TimedVoiceFrame }
  | { kind: 'end' | 'fail'; turn: string };
export function Lobby({ tracks, exit }: { tracks: Track[]; exit: () => void }) {
  const [name, setName] = useState(localStorage.getItem('krk-alias') || '');
  const [avatar, setAvatar] = useState(Number(localStorage.getItem('krk-avatar')) || 0);
  const [room, setRoom] = useState<Room>();
  const [me, setMe] = useState('');
  const [key, setKey] = useState('');
  const [code, setCode] = useState('');
  const [offer, setOffer] = useState('');
  const [input, setInput] = useState('');
  const [err, setErr] = useState('');
  const [busy, setBusy] = useState(false);
  const [chart, setChart] = useState<Chart>();
  const [frame, setFrame] = useState<TimedVoiceFrame>();
  const [score, setScore] = useState(initialScoreView);
  const [singing, setSinging] = useState(false);
  const ref = useRef<{
    host: boolean;
    signal?: WebSocket;
    room?: Room;
    peers: Map<string, Peer>;
    pending?: Peer;
    audio?: PerformanceAudio;
    score?: SoloScore;
    chart?: Chart;
    last?: number;
    closed?: boolean;
  }>({ host: false, peers: new Map() });
  const s = ref.current;
  const active = room?.active;
  const host = s.host;
  const player = (id: string) => room?.people.find((p) => p.id === id);
  function identity(id: string) {
    if (!name.trim()) throw Error('Informe seu apelido.');
    localStorage.setItem('krk-alias', name.trim());
    localStorage.setItem('krk-avatar', String(avatar));
    return { id, name: name.trim(), avatar, consent: false };
  }
  function broadcast(event: Event) {
    for (const peer of s.peers.values()) peer.send(event);
  }
  function stop() {
    s.audio?.stop();
    s.audio = undefined;
    s.score = undefined;
    s.chart = undefined;
    s.last = undefined;
    for (const p of s.peers.values()) {
      void p.channel.sender.replaceTrack(null).catch(() => {});
      p.audio.muted = true;
    }
    setSinging(false);
    setChart(undefined);
    setFrame(undefined);
    setScore(initialScoreView);
  }
  function update(r: Room) {
    const next = r.active;
    if (s.room?.active?.id !== next?.id) {
      stop();
      setErr('');
      if (next)
        void loadChart(next.song.id, tracks)
          .then((c) => {
            if (s.closed || s.room?.active?.id !== next.id) return;
            s.chart = c;
            setChart(c);
            s.score = new SoloScore(setScore);
            s.score.setPrediction(c.map);
            s.score.startSegment();
          })
          .catch((e) => setErr(String(e)));
    }
    s.room = r;
    setRoom(r);
    for (const peer of s.peers.values()) {
      peer.audio.muted = !next || (s.host && peer.id !== next.owner);
      if (s.host) {
        peer.send({ kind: 'state', room: r, you: peer.id });
        if (next && next.owner !== peer.id && next.owner !== r.people[0].id)
          void peer.channel.sender
            .replaceTrack(s.peers.get(next.owner)?.channel.receiver.track ?? null)
            .catch(() => {});
      }
    }
  }
  function command(command: Command) {
    if (s.host && s.room) update(change(s.room, s.room.people[0].id, command));
    else broadcast({ kind: 'cmd', command });
  }
  function consume(msg: Event, peer?: Peer) {
    const r = s.room;
    if (msg.kind === 'state' && !s.host && peer) {
      if (!Array.isArray(msg.room.people) || msg.room.people.length > 8) return;
      setMe(msg.you);
      setOffer('');
      setInput('');
      update(msg.room);
      return;
    }
    if (!r) return;
    if (msg.kind === 'hello' && s.host && peer && s.pending === peer && !r.active && r.people.length < 8) {
      const v = msg.person;
      if (
        typeof v.name !== 'string' ||
        !v.name.trim() ||
        v.name.length > 24 ||
        !Number.isInteger(v.avatar) ||
        !icons[v.avatar]
      )
        return;
      s.pending = undefined;
      setCode('');
      s.peers.set(peer.id, peer);
      setOffer('');
      setInput('');
      update({
        ...r,
        revision: r.revision + 1,
        people: [...r.people, { name: v.name, avatar: v.avatar, id: peer.id, consent: false }],
      });
      return;
    }
    if (msg.kind === 'cmd' && s.host && peer) {
      update(change(r, peer.id, msg.command));
      return;
    }
    if (!('turn' in msg) || msg.turn !== r.active?.id || !r.active) return;
    if (s.host && (peer?.id ?? r.people[0].id) !== r.active.owner) return;
    if (msg.kind === 'frame') {
      const f = msg.frame;
      if (
        !Number.isFinite(f.position) ||
        f.position < 0 ||
        f.position > (s.chart?.map.duration ?? 3600) ||
        !Number.isFinite(f.capturedAt) ||
        f.position <= (s.last ?? -1) ||
        !(f.f0 === null || (Number.isFinite(f.f0) && f.f0 > 0 && f.f0 < 4000)) ||
        !Number.isFinite(f.rms)
      )
        return;
      s.last = f.position;
      s.score?.add(f);
      setFrame(f);
      if (s.host) {
        for (const p of s.peers.values()) if (p !== peer) p.send(msg);
      } else if (!peer) broadcast(msg);
    } else if (!s.host && !peer) broadcast(msg);
    else if (s.host) {
      if (
        msg.kind === 'end' &&
        s.score &&
        s.chart &&
        s.last != null &&
        s.last >= (s.chart.map.duration ?? Infinity) - 0.5
      ) {
        s.score.endSegment();
        update(complete(r, msg.turn, s.score.view()));
      } else command({ action: 'abort' });
    }
  }
  function makePeer(ice: RTCIceServer[] = []) {
    const p: Peer = new Peer(
      crypto.randomUUID(),
      (data) => consume(data as Event, p),
      () => {
        if (!s.host) {
          s.peers.set(p.id, p);
          p.send({ kind: 'hello', person: identity(p.id) });
        }
      },
      () => {
        s.peers.delete(p.id);
        p.close();
        if (!s.host) {
          stop();
          setRoom(undefined);
          s.room = undefined;
          setErr('O anfitrião desconectou.');
          return;
        }
        if (s.room) {
          const r = s.room;
          update({
            ...r,
            revision: r.revision + 1,
            active: r.active?.owner === p.id ? undefined : r.active,
            people: r.people.filter((x) => x.id !== p.id),
            queue: r.queue.filter((x) => x.owner !== p.id),
          });
        }
      },
      ice,
    );
    return p;
  }
  async function run(fn: () => Promise<void>) {
    setErr('');
    setBusy(true);
    try {
      await fn();
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Falha na operação.');
    } finally {
      setBusy(false);
    }
  }
  function create(competitive: boolean) {
    void run(async () => {
      const person = identity(crypto.randomUUID());
      s.host = true;
      setMe(person.id);
      const songs = [{ id: exercise, title: 'Aquecimento · sustente um Lá', practice: false }];
      for (const t of tracks)
        if (t.publication && t.state === 'ready' && t.publication.decision === 'approved')
          songs.push({ id: t.sha256, title: t.title, practice: !!t.publication.practice });
      update(createRoom(person, competitive, songs));
    });
  }
  function sing() {
    if (!chart || !active || me !== active.owner) return;
    const audio = (s.audio = new PerformanceAudio());
    setSinging(true);
    function finish(ok: boolean) {
      if (s.audio !== audio) return;
      audio.stop();
      s.audio = undefined;
      setSinging(false);
      consume({ kind: ok ? 'end' : 'fail', turn: active!.id });
    }
    void run(async () => {
      try {
        await audio.start(
          chart,
          async (track) => {
            await Promise.all([...s.peers.values()].map((p) => p.channel.sender.replaceTrack(track)));
          },
          (f) => consume({ kind: 'frame', frame: f, turn: active.id }),
          () => finish(true),
          () => finish(false),
        );
      } catch (e) {
        finish(false);
        throw e;
      }
    });
  }
  function connectOnline() {
    void run(async () => {
      if (!s.host) identity('');
      const token = s.host ? crypto.randomUUID() : code.trim();
      if (!/^[0-9a-f-]{36}$/.test(token) || !/^[a-zA-Z0-9_-]{32,100}$/.test(key))
        throw Error('Confira a chave e o código.');
      s.signal?.close();
      s.pending?.close();
      setOffer('');
      const socket = (s.signal = new WebSocket(
        signalHost + '/pair/' + token + '/' + (s.host ? 'host' : 'guest'),
        ['krk-v1', key],
      ));
      const peer = (s.pending = makePeer([{ urls: 'stun:stun.cloudflare.com:3478' }]));
      socket.onopen = () => {
        if (s.host) setCode(token);
      };
      socket.onerror = () => setErr('Falha na sinalização. Confira a chave e a conexão.');
      socket.onmessage = (e) =>
        void run(async () => {
          if (s.signal !== socket) return;
          if (e.data.startsWith('ice:')) {
            const server = JSON.parse(e.data.slice(4));
            peer.pc.setConfiguration({
              iceServers: [...(peer.pc.getConfiguration().iceServers ?? []), server],
            });
            return;
          }
          if (!s.host) socket.send(await peer.offer(e.data));
          else if (e.data === 'ready') socket.send(await peer.offer());
          else await peer.accept(e.data, 'answer');
        });
    });
  }
  const remote = online && (
    <details>
      <summary>Convite pela internet</summary>
      <label>
        Chave da beta
        <input type="password" autoComplete="off" value={key} onChange={(e) => setKey(e.target.value)} />
      </label>
      <label>
        Código privado · 2 minutos
        <input readOnly={host} value={code} onChange={(e) => setCode(e.target.value)} />
      </label>
      <button disabled={busy} onClick={connectOnline}>
        {host ? 'Emitir código' : 'Conectar por código'}
      </button>
    </details>
  );
  useEffect(
    () => () => {
      s.closed = true;
      s.signal?.close();
      s.audio?.stop();
      s.pending?.close();
      s.peers.forEach((p) => p.close());
    },
    [s],
  );
  const invite = (
    <div className="pair">
      {offer && (
        <>
          <label>
            {host ? 'Envie este convite em privado' : 'Envie esta resposta ao anfitrião'}
            <textarea readOnly value={offer} onFocus={(e) => e.target.select()} />
          </label>
          <button onClick={() => void run(() => navigator.clipboard.writeText(offer))}>Copiar</button>
        </>
      )}
      {(!offer || host) && (
        <>
          <label>
            {host ? 'Resposta do convidado' : 'Convite da sala'}
            <textarea value={input} maxLength={32768} onChange={(e) => setInput(e.target.value)} />
          </label>
          <button
            disabled={busy || !input.trim()}
            onClick={() =>
              void run(async () => {
                if (host) await s.pending!.accept(input, 'answer');
                else {
                  identity('');
                  s.pending?.close();
                  s.pending = makePeer();
                  setOffer(await s.pending.offer(input));
                }
              })
            }
          >
            {host ? 'Aprovar entrada' : 'Gerar resposta'}
          </button>
        </>
      )}
    </div>
  );
  return (
    <section className="social">
      <div className="row3">
        <h1>{room ? (room.competitive ? 'Competição' : 'Sala livre') : 'Jogar em grupo'}</h1>
        <button onClick={exit}>{room ? 'Sair da sala' : 'Voltar'}</button>
      </div>
      {err && (
        <p role="alert" className="error">
          {err}
        </p>
      )}
      {!room ? (
        <div className="grid3">
          <article>
            <h2>Seu perfil</h2>
            <label>
              Apelido
              <input value={name} maxLength={24} onChange={(e) => setName(e.target.value)} />
            </label>
            <div className="avatars">
              {icons.map((v, i) => (
                <button
                  key={v}
                  aria-label={'Avatar ' + (i + 1)}
                  aria-pressed={avatar === i}
                  onClick={() => setAvatar(i)}
                >
                  <Avatar i={i} />
                </button>
              ))}
            </div>
          </article>
          <article>
            <h2>Criar sala</h2>
            <p>Até 8 PCs na rede local. Um cantor por vez.</p>
            <button className="mint" onClick={() => create(false)}>
              Sala livre
            </button>{' '}
            <button onClick={() => create(true)}>Competição</button>
          </article>
          <article>
            <h2>Entrar com convite</h2>
            {remote}
            {invite}
          </article>
        </div>
      ) : (
        <>
          {active && (
            <article className="preview">
              <div className="row3">
                <h2>
                  {player(active.owner)?.name} · {active.song.title}
                </h2>
                {host && <button onClick={() => command({ action: 'abort' })}>Cancelar turno</button>}
              </div>
              {chart && (
                <>
                  <ScoreStrip score={score} />
                  <SoloTimeline
                    prediction={chart.map}
                    language={chart.language}
                    time={frame?.position ?? 0}
                    seek={() => {}}
                    voice={
                      frame?.f0 ? { status: 'voiced', position: frame.position, f0: frame.f0 } : undefined
                    }
                  />
                  {active.song.id === exercise && (
                    <p>Ouça o tom, depois sustente um Lá entre 2 e 9 segundos.</p>
                  )}
                </>
              )}
              {me === active.owner ? (
                singing ? (
                  <button
                    onClick={() => {
                      stop();
                      consume({ kind: 'fail', turn: active.id });
                    }}
                  >
                    Parar transmissão
                  </button>
                ) : (
                  <button disabled={!chart || busy} className="mint" onClick={sing}>
                    Ligar microfone e transmitir à sala
                  </button>
                )
              ) : (
                <button
                  onClick={() =>
                    void run(async () => {
                      for (const p of s.peers.values()) await p.audio.play();
                    })
                  }
                >
                  Ouvir apresentação
                </button>
              )}
            </article>
          )}
          <div className="grid3">
            <article>
              <h2>Participantes · {room.people.length}/8</h2>
              {room.people.map((p, i) => (
                <div key={p.id} className="member">
                  <Avatar i={p.avatar} />
                  <b>
                    {p.name}
                    {p.id === me ? ' · você' : ''}
                  </b>
                  {!i && <small>HOST</small>}
                </div>
              ))}
              {host && !active && room.people.length < 8 && (
                <>
                  <button
                    disabled={busy}
                    onClick={() =>
                      void run(async () => {
                        s.pending?.close();
                        s.pending = makePeer();
                        setInput('');
                        setOffer(await s.pending.offer());
                      })
                    }
                  >
                    Gerar convite
                  </button>
                  {remote}
                  {offer && invite}
                </>
              )}
            </article>
            <article>
              <h2>Fila de canto</h2>
              {!room.queue.length && <p>Escolha uma faixa para entrar na fila.</p>}
              {room.queue.map((e) => (
                <section key={e.id}>
                  <p>
                    {player(e.owner)?.name} · {e.song.title}
                  </p>
                  {host && (
                    <>
                      <button
                        disabled={!!active}
                        onClick={() => command({ action: e.approved ? 'start' : 'approve', key: e.id })}
                      >
                        {e.approved ? 'Iniciar turno' : 'Aprovar'}
                      </button>
                      <button onClick={() => command({ action: 'remove', key: e.id })}>Retirar</button>
                    </>
                  )}
                </section>
              ))}
              {!active &&
                room.songs.map((song) => (
                  <button key={song.id} onClick={() => command({ action: 'suggest', key: song.id })}>
                    ＋ {song.title}
                  </button>
                ))}
              <p>
                Somente gravações aprovadas e disponíveis em todos os PCs. Compartilhe apenas conteúdo
                autorizado.
              </p>
            </article>
            <article>
              <h2>{room.competitive ? 'Rodada ' + room.round : 'Resultados'}</h2>
              {ranking(room).map((p) => (
                <p className="row3" key={p.id}>
                  {p.name}
                  <b>{p.count ? p.total.toFixed(1) : '—'}</b>
                </p>
              ))}
              {room.results.some((r) => r.practice) && <p>Classificação provisória</p>}
              {room.competitive && room.songs.some((t) => t.practice) && (
                <button onClick={() => command({ action: 'consent' })}>
                  {player(me)?.consent ? 'Retirar consentimento' : 'Aceitar mapas experimentais'}
                </button>
              )}
              {host && room.competitive && (
                <button
                  disabled={
                    !!active ||
                    room.people.some(
                      (p) => !room.results.some((r) => r.round === room.round && r.owner === p.id),
                    )
                  }
                  onClick={() => command({ action: 'advance' })}
                >
                  Próxima rodada
                </button>
              )}
            </article>
          </div>
        </>
      )}
    </section>
  );
}
