import { renderToStaticMarkup } from 'react-dom/server';
import { expect, it } from 'vitest';
import type { LyricLine, Prediction, Quality } from './domain';
import { SynchronizedLyrics } from './Preview';

const word = { text: '歌', start: 1, end: 2 };
const reading = 'うた';
const line: LyricLine = {
  id: 'line-1', ordinal: 0, surface: word.text, start: word.start, end: word.end, status: 'aligned',
  tokens: [{ surface: word.text, reading, start: word.start, end: word.end, timing_status: 'observed' }],
};
const passed: NonNullable<Quality['reading']> = { status: 'passed', reasons: [] };

it.each([
  { path: 'lines', lines: [line], button: 'lyric-line' },
  { path: 'words', lines: [], button: 'word' },
])('renders Japanese furigana in $path only after reading passes', ({ lines, button }) => {
  function render(status?: NonNullable<Quality['reading']>['status'], time = 1.5) {
    const prediction: Prediction = {
      schema: 'krk.prediction/v2', lyrics_text: word.text, lyrics_lines: lines,
      words: [word], reading: [{ ...word, reading }], melody: [],
      quality: { schema: 'krk.quality/v1', text: passed, alignment: passed, reading: status && { status, reasons: [] } },
    };
    return renderToStaticMarkup(<SynchronizedLyrics prediction={prediction} language="ja" time={time} seek={() => {}} />);
  }

  for (const status of ['unverified', 'failed', undefined] as const) {
    const html = render(status);
    expect(html).toContain(`<button class="${button} active">歌</button>`);
    expect(html).not.toContain('<rt>');
  }
  expect(render('passed')).toContain(`<button class="${button} active"><ruby>歌<rt>うた</rt></ruby></button>`);
  expect(render('passed', 2)).toContain(`<button class="${button}"><ruby>歌<rt>うた</rt></ruby></button>`);
});
