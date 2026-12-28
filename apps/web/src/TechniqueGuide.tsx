import { actions, points, type Kind, type Award } from './techniques';

const shapes: Record<Kind, [string, string]> = {
  vibrato: ['#d8acff', 'M2 10Q5 0 8 10T14 10T20 10T26 10'],
  hold: ['#82edbb', 'M3 5V15M3 10H25M25 5V15'],
  up: ['#91d8ff', 'M3 16L24 4H16M24 4V11'],
  down: ['#ffb183', 'M3 4L24 16H16M24 16V9'],
  scoop: ['#91d8ff', 'M2 16Q8 16 10 10T24 5M19 2L25 5 20 10'],
  fall: ['#ffb183', 'M2 4Q16 3 18 15L12 12M18 15L22 10'],
  accent: ['#ffe083', 'M4 3L12 10 4 17M14 10H25'],
  melisma: ['#d8acff', 'M2 14H10V5H18V10H26'],
  breath: ['#e9f2ff', 'M2 15Q14 -5 26 15M14 10V17M11 14L14 17 17 14'],
};
export function Glyph({ kind, active = false }: { kind: Kind; active?: boolean }) {
  const [stroke, d] = shapes[kind];
  return (
    <g className={active ? 'gesture active-gesture' : 'gesture'}>
      <title>{actions[kind]}</title>
      <rect width="28" height="20" rx="5" fill="#171529" />
      <path
        d={d}
        fill="none"
        strokeWidth="2.2"
        strokeLinecap="round"
        strokeLinejoin="round"
        stroke={stroke}
      />
    </g>
  );
}
export function TechniqueSummary({
  summary,
}: {
  summary: { pitch: number | null; rhythm: number | null; techniques?: Award[] };
}) {
  const { base, total, bonus } = points(summary);
  const awards = summary.techniques;
  if (!awards) return null;
  return (
    <section className="gesture-summary">
      {total != null && (
        <strong>
          Base {base} / 100 · Técnicas +{bonus} · Total {total} / {awards.length ? 105 : 100}
        </strong>
      )}
      {!awards.length ? (
        <p>Sem oportunidades de técnica avaliáveis.</p>
      ) : (
        <ul>
          {[...new Set(awards.map((a) => a[1]))].map((kind) => {
            const group = awards.filter((a) => a[1] === kind);
            return (
              <li key={kind}>
                {actions[kind]} · {group.filter((a) => a[2] > 0).length} de {group.length}
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
