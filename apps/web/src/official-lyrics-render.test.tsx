import { renderToStaticMarkup } from 'react-dom/server';
import { expect, it } from 'vitest';
import { OfficialLyrics } from './OfficialLyrics';
import { SoloTimeline } from './SoloSession';

const lyrics = { source: 'https://artist.example/song.vtt', text: 'Unidade A\nUnidade B', cues: [
  { text: 'Unidade A', start: 1, end: 2, end_inferred: false },
  { text: 'Unidade B', start: 3, end: 4, end_inferred: false },
] };

it('shows a cue on the source clock and keeps uncued gaps empty', () => {
  const render = (time: number) => renderToStaticMarkup(<OfficialLyrics lyrics={lyrics} language="pt" time={time} />);
  expect(render(1)).toContain('active reference-lyrics-text">Unidade A');
  expect(render(2)).toContain('Sem legenda neste trecho.');
  expect(render(3.5)).toContain('active reference-lyrics-text">Unidade B');
  expect(render(3.5)).toContain('href="https://artist.example/song.vtt"');
});

it('gives the authorized lyric priority in solo and never assigns times to plain text', () => {
  const html = renderToStaticMarkup(<SoloTimeline
    prediction={{ words: [{ text: 'Palavras geradas', start: 0, end: 4 }], reading: [], melody: [] }}
    official={{ ...lyrics, source: 'javascript:alert(1)', cues: [] }} language="pt" time={1} seek={() => {}} />);
  expect(html).toContain('Letra sem marcações de tempo');
  expect(html).not.toContain('Palavras geradas');
  expect(html).not.toContain('javascript:');
  expect(html).not.toContain('active reference-lyrics-text');
});
