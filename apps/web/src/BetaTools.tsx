import { useEffect, useState } from 'react';
import { BetaSession, categories, inputLevel } from './beta-session';
import type { SoloScoreView } from './solo-score';
import { duration } from './domain';
import {points} from './techniques';

export function InputMeter({ stream }: { stream: MediaStream }) {
  const [level, setLevel] = useState<ReturnType<typeof inputLevel>>();
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let context: AudioContext | undefined;
    let timer: number | undefined;
    let active = true;
    setFailed(false);
    setLevel(undefined);
    try {
      context = new AudioContext();
      const meter = context.createAnalyser();
      const samples = new Float32Array(meter.fftSize);
      context.createMediaStreamSource(stream).connect(meter);
      void context
        .resume()
        .then(() => {
          if (!active) return;
          timer = window.setInterval(() => {
            meter.getFloatTimeDomainData(samples);
            setLevel(inputLevel(samples));
          }, 100);
        })
        .catch(() => {
          if (active) setFailed(true);
        });
    } catch {
      setFailed(true);
    }
    return () => {
      active = false;
      window.clearInterval(timer);
      void context?.close().catch(() => {});
    };
  }, [stream]);
  if (failed) return <p>Medidor indisponível. Confira o sinal no palco.</p>;
  return (
    <div className="input-check">
      <meter aria-label="Nível do microfone" min={-80} max={0} value={level?.db ?? -80} />
      <span>{level ? level.db + ' dBFS' : 'Medindo…'}</span>
      <small>
        {level?.state === 'peak'
          ? 'Pico no limite. Reduza o ganho.'
          : level?.state === 'signal'
            ? 'Sinal presente. Faça uma pausa e confira se o nível cai.'
            : 'Fale ou cante. Se a barra não reagir, confira o mute e o dispositivo.'}
      </small>
    </div>
  );
}

export function BetaReport({
  session,
  title,
  reference,
  score,
  final,
  seek,
}: {
  session: BetaSession;
  title: string;
  reference?: string;
  score: SoloScoreView;
  final: boolean;
  seek?: (seconds: number) => void;
}) {
  const { frames, pitched, gaps, losses } = session.summary();
  const download = () => {
    const data = {
      schema: 'krk.beta-pc/v1',
      title,
      reference,
      scoringVersion: session.scoringVersion,
      final,
      calibrationMs: session.calibrationMs,
      capture: session.summary(),
      score: { ...score, ...points(score) },
      marks: session.marks,
    };
    const link = document.createElement('a');
    link.href = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' }));
    link.download = 'krk-ensaio-' + Date.now() + '.json';
    link.click();
    window.setTimeout(() => URL.revokeObjectURL(link.href), 10000);
  };
  return (
    <section className="beta-report" aria-label="Relatório da beta">
      <strong>Teste de canto · {session.marks.length} marcações</strong>
      <p>
        {frames
          ? `Altura detectada em ${pitched} de ${frames} quadros do microfone.`
          : 'Sem quadros do microfone durante a reprodução.'}{' '}
        Intervalos acima de 150 ms · {gaps} · Perdas de captura · {losses}
      </p>
      <p>
        Última calibração · {session.calibrationMs == null ? 'sem medida' : session.calibrationMs + ' ms'}
      </p>
      {session.marks.length > 0 && (
        <ol>
          {session.marks.map((m, i) => (
            <li key={i}>
              {seek ? (
                <button onClick={() => seek(Math.max(0, m.seconds - 3))}>
                  Rever · {duration(m.seconds)} · {m.issue}
                </button>
              ) : (
                duration(m.seconds) + ' · ' + m.issue
              )}
            </li>
          ))}
        </ol>
      )}
      <button onClick={download}>Baixar relatório do ensaio</button>
      <small>Sem áudio ou nome do cantor. As marcações são descartadas ao sair.</small>
    </section>
  );
}

export function MarkBar({
  session,
  mark,
}: {
  session: BetaSession;
  mark: (key: keyof typeof categories) => void;
}) {
  const last = session.marks.at(-1);
  return (
    <div className="beta-mark">
      <span>Marcar problema</span>
      {(Object.keys(categories) as (keyof typeof categories)[]).map((key) => (
        <button key={key} onClick={() => mark(key)}>
          <kbd>{key.toUpperCase()}</kbd> {categories[key]}
        </button>
      ))}
      <span role="status">
        {last
          ? `${session.marks.length} · ${last.issue} em ${duration(last.seconds)}`
          : 'Use as teclas ou clique'}
      </span>
    </div>
  );
}
