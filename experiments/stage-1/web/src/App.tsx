import { useEffect, useRef, useState } from 'react';
import { AudioSession, calibrate, makeDemo } from './audio';
import { evaluate, octaveCents, parseReference, referenceAt, SCORE_CONFIG, type PitchFrame, type Reference, type Score } from './scoring';
import './style.css';

const stateLabels = { scored: 'Avaliando', silence: 'Silêncio vocal', 'no-reference': 'Trecho sem referência', 'capture-failure': 'Captura indisponível' };
const formatScore = (value: number | null) => value === null ? '—' : Math.round(value).toString();
const time = (value: number) => `${Math.floor(value / 60)}:${Math.floor(value % 60).toString().padStart(2, '0')}`;
const note = (hz: number | null | undefined) => hz ? `${['Dó', 'Dó♯', 'Ré', 'Ré♯', 'Mi', 'Fá', 'Fá♯', 'Sol', 'Sol♯', 'Lá', 'Lá♯', 'Si'][((Math.round(69 + 12 * Math.log2(hz / 440)) % 12) + 12) % 12]} · ${hz.toFixed(1)} Hz` : '—';

async function sessionLease(action: 'start' | 'stop') {
  const response = await fetch(`/lab/session/${action}`, { method: 'POST', signal: AbortSignal.timeout(7000) });
  if (!response.ok) throw new Error('O processamento ainda está ativo. Aguarde a liberação do laboratório e tente novamente.');
}

function PitchPlot({ reference, frames, position }: { reference: Reference | null; frames: PitchFrame[]; position: number }) {
  const duration = reference?.duration ?? 12;
  const left = Math.max(0, Math.min(position - 5, duration - 12));
  const width = Math.min(12, duration);
  const points = (items: PitchFrame[]) => {
    const paths: string[] = [];
    let current = '';
    for (const frame of items) {
      if (frame.t < left || frame.t > left + width) continue;
      if (!frame.f0) { if (current) paths.push(current); current = ''; continue; }
      const midi = 69 + 12 * Math.log2(frame.f0 / 440);
      const x = 48 + (frame.t - left) / width * 876, y = 218 - (midi - 48) / 36 * 180;
      current += `${current ? ' L' : 'M'}${x.toFixed(1)},${y.toFixed(1)}`;
    }
    if (current) paths.push(current);
    return paths;
  };
  return <svg className="pitch-plot" viewBox="0 0 960 270" role="img" aria-label="Referência melódica em violeta e voz detectada em azul-petróleo, na mesma linha temporal">
    {[48, 60, 72, 84].map((midi, i) => <g key={midi}><line x1="48" x2="924" y1={218 - i * 60} y2={218 - i * 60} className="grid" /><text x="4" y={222 - i * 60}>Dó{midi / 12 - 1}</text></g>)}
    {Array.from({ length: 7 }, (_, i) => <g key={i}><line x1={48 + i * 146} x2={48 + i * 146} y1="25" y2="225" className="grid vertical" /><text x={40 + i * 146} y="251">{time(left + width * i / 6)}</text></g>)}
    {reference && points(reference.melody).map((d, i) => <path key={i} d={d} className="reference-path" />)}
    {points(frames).map((d, i) => <path key={i} d={d} className="voice-path" />)}
    <line x1={48 + (position - left) / width * 876} x2={48 + (position - left) / width * 876} y1="18" y2="228" className="playhead" />
    {!reference && <text x="480" y="130" textAnchor="middle" className="empty-plot">Carregue uma referência ou experimente o sinal controlado</text>}
  </svg>;
}

export default function App() {
  const engine = useRef(new AudioSession());
  const captured = useRef<PitchFrame[]>([]);
  const lease = useRef(false);
  const leaseTimer = useRef<ReturnType<typeof setInterval> | null>(null);
  const [reference, setReference] = useState<Reference | null>(null);
  const [audio, setAudio] = useState<ArrayBuffer>();
  const [audioName, setAudioName] = useState('Nenhum áudio selecionado');
  const [synthetic, setSynthetic] = useState(true);
  const [devices, setDevices] = useState<MediaDeviceInfo[]>([]);
  const [device, setDevice] = useState('');
  const [latency, setLatency] = useState<{ seconds: number; device: string; spreadMs: number } | null>(null);
  const [active, setActive] = useState(false);
  const [busy, setBusy] = useState(false);
  const [position, setPosition] = useState(0);
  const [frames, setFrames] = useState<PitchFrame[]>([]);
  const [message, setMessage] = useState('Comece pela demonstração ou selecione os arquivos do experimento.');
  const [shift, setShift] = useState(0);
  const [delay, setDelay] = useState(0);
  const [weight, setWeight] = useState(70);
  const scoreConfig = { ...SCORE_CONFIG, pitchWeight: weight / 100, rhythmWeight: 1 - weight / 100 };
  const [saved, setSaved] = useState<Score | null>(null);
  const score = reference ? evaluate(reference, frames, scoreConfig) : null;
  const latest = frames[frames.length - 1];
  const expected = reference ? referenceAt(reference, position) : undefined;
  const deviation = latest?.f0 && expected?.f0 ? octaveCents(latest.f0, expected.f0) : null;

  async function stop() {
    const cursor = engine.current.position;
    await engine.current.stop();
    setPosition(cursor); setActive(false);
    setFrames([...captured.current]);
    await releaseLease();
  }
  async function releaseLease() {
    if (leaseTimer.current) clearInterval(leaseTimer.current);
    leaseTimer.current = null;
    if (lease.current) { lease.current = false; await sessionLease('stop').catch(() => {}); }
  }
  async function acquireLease() {
    await sessionLease('start');
    lease.current = true;
    // Renew while the permission dialog or decoder is still pending, too.
    leaseTimer.current = setInterval(() => {
      void fetch('/lab/session/heartbeat', { method: 'POST', signal: AbortSignal.timeout(3000) })
        .then(async response => { if (!response.ok || !(await response.json()).ok) lost(); }).catch(lost);
    }, 5000);
  }
  function lost() {
    captured.current.push({ t: engine.current.position, f0: null, capture: 'lost' });
    setMessage('A captura foi interrompida. Confira o dispositivo e reinicie o ensaio.');
    void stop();
  }
  function reset() { captured.current = []; setFrames([]); setPosition(0); setSaved(null); }

  useEffect(() => {
    const refresh = () => navigator.mediaDevices?.enumerateDevices().then(all => setDevices(all.filter(d => d.kind === 'audioinput'))).catch(() => {});
    const change = () => { void refresh(); setLatency(null); setMessage('Dispositivos alterados. Calibre novamente antes de avaliar o microfone.'); if (engine.current.position > 0) lost(); };
    void refresh();
    navigator.mediaDevices?.addEventListener('devicechange', change);
    return () => { navigator.mediaDevices?.removeEventListener('devicechange', change); void engine.current.stop(); void releaseLease(); };
  }, []);
  useEffect(() => {
    if (!active) return;
    const timer = setInterval(() => { setPosition(engine.current.position); setFrames(captured.current.slice()); }, 100);
    return () => clearInterval(timer);
  }, [active]);

  async function start() {
    if (!reference) return;
    setBusy(true); setMessage('Preparando o áudio…');
    try {
      if (!synthetic) {
        if (!latency) throw new Error('Calibre o microfone antes de iniciar.');
        try { await acquireLease(); } catch { throw new Error('Inicie o serviço local na porta 8765. Se havia processamento ativo, aguarde seu encerramento e tente novamente.'); }
      }
      const offset = position >= reference.duration - .1 ? 0 : position;
      if (!offset) { captured.current = []; setFrames([]); }
      await engine.current.start({ reference, audio, device, synthetic, cents: shift, delay, latency: latency?.seconds ?? 0, offset,
        onFrame: frame => { if (captured.current.length < 200_000) captured.current.push(frame); },
        onLost: lost, onEnd: () => { setMessage('Ensaio concluído. As métricas podem ser salvas.'); void stop(); } });
      if (!synthetic && latency?.device !== engine.current.actualDevice) { setLatency(null); throw new Error('O dispositivo mudou. Calibre novamente.'); }
      setActive(true); setMessage(synthetic ? 'Sinal controlado passando pelo detector ao vivo.' : 'Capturando o microfone. O retorno de voz está desligado.');
    } catch (error) { await stop(); setMessage(error instanceof Error ? error.message : 'Não foi possível iniciar o áudio.'); }
    finally { setBusy(false); }
  }

  async function runCalibration() {
    setBusy(true); setMessage('O microfone precisa ouvir os cinco pulsos. Use volume moderado ou loopback.');
    try {
      await acquireLease();
      const measured = await calibrate(device);
      setLatency(measured);
      setMessage(`Latência medida: ${(measured.seconds * 1000).toFixed(0)} ms. Dispersão: ${measured.spreadMs.toFixed(0)} ms.`);
      setDevices((await navigator.mediaDevices.enumerateDevices()).filter(d => d.kind === 'audioinput'));
    } catch (error) { setLatency(null); setMessage(error instanceof Error ? error.message : 'Calibração indisponível.'); }
    finally { await releaseLease(); setBusy(false); }
  }

  async function loadReference(file?: File) {
    if (!file) return;
    try {
      if (file.size > 30_000_000) throw new Error('A referência excede 30 MB.');
      const parsed = parseReference(JSON.parse(await file.text()));
      reset(); setReference(parsed); setSynthetic(false); setAudio(undefined); setAudioName('Selecione o áudio correspondente');
      setMessage(parsed.decision === 'approved' ? 'Referência carregada.' : 'Referência experimental carregada. A qualidade ainda precisa de validação.');
    } catch (error) { setMessage(error instanceof Error ? error.message : 'Referência inválida.'); }
  }
  async function loadAudio(file?: File) {
    if (!file) return;
    if (file.size > 150_000_000) { setMessage('Use um arquivo de até 150 MB para este laboratório.'); return; }
    setAudio(await file.arrayBuffer()); setAudioName(file.name); reset();
  }
  function save() {
    if (!reference || !score) return;
    const result = { schema: 'krk.stage1/v1', kind: 'live-metrics', reference: { track_id: reference.track_id, version: reference.version },
      date: new Date().toISOString(), scoring: scoreConfig, score, calibration: latency,
      input: synthetic ? 'controlled-signal' : 'microphone', browser: navigator.userAgent,
      scenario: synthetic ? { cents: shift, delaySeconds: delay } : null, microphoneAudioPersisted: false,
      frameCount: frames.length, durationSeconds: position,
      segments: Array.from({ length: Math.ceil(position / 30) }, (_, i) => ({ start: i * 30, end: Math.min(position, (i + 1) * 30),
        score: evaluate({ ...reference, melody: reference.melody.filter(f => f.t >= i * 30 && f.t < (i + 1) * 30) }, frames.filter(f => f.t >= i * 30 && f.t < (i + 1) * 30), scoreConfig) })) };
    try {
      const history = JSON.parse(localStorage.getItem('krk-stage1-metrics') ?? '[]');
      localStorage.setItem('krk-stage1-metrics', JSON.stringify([result, ...(Array.isArray(history) ? history : [])].slice(0, 20)));
      setSaved(score);
    } catch { setMessage('Armazenamento do navegador indisponível. As métricas serão baixadas em JSON.'); }
    const url = URL.createObjectURL(new Blob([JSON.stringify(result, null, 2)], { type: 'application/json' }));
    const link = document.createElement('a'); link.href = url; link.download = `krk-metricas-${Date.now()}.json`; link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  return <main>
    <header><a className="brand" href="/" aria-label="KRK início">krk<span> / laboratório</span></a><span className="stage-label">ETAPA 01 · EXPERIMENTAL</span></header>
    <section className="intro"><div><p className="eyebrow">Preparação musical & avaliação vocal</p><h1>Ouvir. Medir.<br /><span>Encontrar a nota.</span></h1></div><p>Um espaço para testar a voz e a referência na mesma linha temporal. Afinação e ritmo permanecem visíveis, cada um com sua medida.</p></section>
    <div className="workspace">
      <aside className="controls"><h2>Preparar o ensaio</h2>
        <button className="demo-button" disabled={active || busy} onClick={() => { reset(); setReference(makeDemo()); setAudio(undefined); setAudioName('Três notas · sinal de 12 segundos'); setSynthetic(true); setMessage('Demonstração pronta. Escolha um desvio ou atraso e inicie.'); }}>Experimentar sinal controlado <span>↗</span></button>
        <div className="file-controls"><label>Referência melódica<input type="file" accept=".json,application/json" disabled={active || busy} onChange={e => void loadReference(e.target.files?.[0])} /></label><label>Áudio correspondente<input type="file" accept="audio/*" disabled={active || busy} onChange={e => void loadAudio(e.target.files?.[0])} /></label></div>
        <p className="file-name">{audioName}</p>
        <label>Entrada<select disabled={active || busy} value={synthetic ? 'signal' : 'mic'} onChange={e => { setSynthetic(e.target.value === 'signal'); reset(); }}><option value="signal" disabled={reference?.track_id !== 'synthetic-three-notes'}>Sinal controlado</option><option value="mic">Microfone</option></select></label>
        {synthetic ? <div className="scenario"><label>Desvio de afinação<select disabled={active || busy} value={shift} onChange={e => { setShift(Number(e.target.value)); reset(); }}>{[-1200, -100, -50, -25, 0, 25, 50, 100, 1200].map(value => <option key={value} value={value}>{value > 0 ? '+' : ''}{value} cents{Math.abs(value) === 1200 ? ' · uma oitava' : ''}</option>)}</select></label><label>Atraso da entrada<select disabled={active || busy} value={delay} onChange={e => { setDelay(Number(e.target.value)); reset(); }}>{[0, .05, .1, .2, .4].map(value => <option key={value} value={value}>{value * 1000} ms</option>)}</select></label></div> : <div className="scenario"><label>Dispositivo<select disabled={active || busy} value={device} onChange={e => { setDevice(e.target.value); setLatency(null); reset(); }}><option value="">Padrão do sistema</option>{devices.map((item, i) => <option key={item.deviceId || i} value={item.deviceId}>{item.label || `Microfone ${i + 1}`}</option>)}</select></label><button disabled={active || busy} onClick={() => void runCalibration()}>Calibrar com pulsos</button><small>{latency ? `${Math.round(latency.seconds * 1000)} ms · calibrado` : 'Calibração necessária. Serviço local na porta 8765.'}</small></div>}
        <label className="weight-label">Peso da afinação <output>{weight}%</output><input aria-label="Peso da afinação" type="range" min="0" max="100" step="5" value={weight} disabled={active || busy || frames.length > 0} onChange={e => setWeight(Number(e.target.value))} /></label><small>Ritmo: {100 - weight}%. Configuração registrada em cada ensaio.</small>
      </aside>
      <section className="monitor"><div className="monitor-heading"><div><p className="eyebrow">Linha temporal compartilhada</p><h2>A voz em perspectiva</h2></div><div className="legend"><span className="ref-dot">Referência</span><span className="voice-dot">Sua voz</span></div></div>
        <PitchPlot reference={reference} frames={frames} position={position} />
        <div className="transport"><div className="transport-actions"><button className="primary" disabled={busy || !reference || (!synthetic && !audio && reference.track_id !== 'synthetic-three-notes')} onClick={() => active ? void stop() : void start()}>{busy ? 'Preparando…' : active ? 'Pausar' : position > 0 && position < (reference?.duration ?? 0) ? 'Retomar' : 'Iniciar ensaio'}</button><button disabled={active || busy || !frames.length} onClick={reset}>Reiniciar</button></div><span className="clock">{time(position)} <span>/ {time(reference?.duration ?? 0)}</span></span></div>
        <p className="status" role="status" aria-live="polite"><span className={active ? 'status-dot active' : 'status-dot'} />{message}</p>
        <div className="live-readout"><div><span>Referência agora</span><strong>{note(expected?.f0)}</strong></div><div><span>Altura detectada</span><strong>{note(latest?.f0)}</strong></div><div><span>Desvio · oitava livre</span><strong>{deviation === null ? '—' : `${deviation > 0 ? '+' : ''}${deviation.toFixed(0)} cents`}</strong></div></div>
        <div className="scores"><div><span>Afinação</span><strong>{formatScore(score?.pitch ?? null)}<small>/100</small></strong><p>Distância da nota em cents</p></div><div><span>Ritmo</span><strong>{formatScore(score?.rhythm ?? null)}<small>/100</small></strong><p>{score?.onsetMedianMs === null || !score ? 'Entrada na linha temporal' : `Desvio mediano: ${Math.round(score.onsetMedianMs)} ms`}</p></div><div className="aggregate"><span>Agregado experimental</span><strong>{formatScore(score?.aggregate ?? null)}<small>/100</small></strong><p>{frames.length && score ? stateLabels[score.state] : 'Aguardando o primeiro ensaio'}</p></div></div>
        <div className="results-footer"><p>{score?.clippedFrames ? `${score.clippedFrames} quadros com clipping. Reduza o ganho. ` : ''}Áudio do microfone somente em memória. As métricas ficam neste navegador e podem ser exportadas.</p><button disabled={active || busy || !frames.length} onClick={save}>{saved ? 'Exportar novamente' : 'Salvar métricas'}</button></div>
      </section>
    </div>
    <footer><span>KRK · Ensaio local</span><span>Resultados experimentais. Validação do corpus ainda pendente.</span></footer>
  </main>;
}
