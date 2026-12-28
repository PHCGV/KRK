import { renderToStaticMarkup } from 'react-dom/server';
import { expect, it } from 'vitest';
import { SoloScoreReadout } from './SoloScoreReadout';
import type { SoloScoreView } from './solo-score';

it('reports independent experimental pitch and rhythm scores without an aggregate', () => {
  const html = renderToStaticMarkup(<SoloScoreReadout view={{ status: 'scored', pitch: 92, rhythm: 50 }} />);
  expect(html).toContain('Avaliação experimental');
  expect(html).toContain('<dt>Afinação</dt><dd>92 / 100');
  expect(html).toContain('<dt>Ritmo</dt><dd>50 / 100');
  expect(html.match(/\/ 100/g)).toHaveLength(2);
});

it.each([
  ['silence', 'Sem voz detectada'],
  ['no-reference', 'Sem referência melódica elegível'],
  ['capture-lost', 'Captura perdida.'],
] satisfies [SoloScoreView['status'], string][])('shows why a score is unavailable for %s', (status, notice) => {
  const html = renderToStaticMarkup(<SoloScoreReadout view={{ status, pitch: null, rhythm: null }} />);
  expect(html).toContain(notice);
  expect(html).not.toContain('/ 100');
});
