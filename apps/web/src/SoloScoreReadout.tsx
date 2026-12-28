import {TechniqueSummary} from './TechniqueGuide';
import type { SoloScoreView } from './solo-score';

const notices: Partial<Record<SoloScoreView['status'], string>> = {
  waiting: 'Aguardando quadros de voz.',
  silence: 'Sem voz detectada nos trechos com referência.',
  'no-reference': 'Sem referência melódica elegível neste trecho.',
  'capture-lost': 'Captura perdida. Avaliação interrompida.',
};

function score(value: number | null) {
  return value === null ? '—' : `${Math.round(value)} / 100`;
}

export function SoloScoreReadout({ view }: { view: SoloScoreView }) {
  if (view.status === 'idle') return null;
  const notice = view.status === 'scored' && view.rhythm === null
    ? 'Sem ataques avaliáveis até aqui.' : notices[view.status];
  return <section aria-label="Avaliação experimental">
    <h2>Avaliação experimental</h2>
    <dl>
      <div><dt>Afinação</dt><dd>{score(view.pitch)}</dd></div>
      <div><dt>Ritmo</dt><dd>{score(view.rhythm)}</dd></div>
    </dl>
    <TechniqueSummary summary={view}/>
    {notice && <p role="status">{notice}</p>}
  </section>;
}
