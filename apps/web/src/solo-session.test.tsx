import { afterEach, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import type { MelodyEvent, Prediction, Quality } from './domain';
import { SoloScore } from './solo-score';
import { createSoloMedia, SoloTimeline } from './SoloSession';
import { SoloSessionController, type SoloSessionSnapshot, type SoloResultWriter } from './solo-session';
import type { VoiceClock } from './solo-voice';
import { SoloVoiceReadout } from './SoloVoiceReadout';

afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals(); vi.restoreAllMocks(); });

function audioFixture(changed = vi.fn<(time: number) => void>(), voiceClock?: (clock: VoiceClock | undefined) => void,
  ended = vi.fn<() => void>()) {
  const element = {
    play: vi.fn().mockResolvedValue(undefined), pause: vi.fn(), load: vi.fn(), removeAttribute: vi.fn(),
    currentTime: 0, readyState: 1, ontimeupdate: null as (() => void) | null,
    onseeked: null as (() => void) | null, onpause: null as (() => void) | null,
    onplaying: null as (() => void) | null, onwaiting: null as (() => void) | null,
    onended: null as (() => void) | null, ended: false, paused: false, seeking: false, duration: 60, playbackRate: 1,
  };
  const gain = {
    value: 1, cancelScheduledValues: vi.fn(), setValueAtTime: vi.fn(),
  };
  const gainNode = { gain, connect: vi.fn(), disconnect: vi.fn() };
  const source = { connect: vi.fn(), disconnect: vi.fn() };
  const context = {
    currentTime: 42, baseLatency: 0.01, outputLatency: 0.02,
    state: 'running', destination: {},
    createMediaElementSource: vi.fn(() => source), createGain: vi.fn(() => gainNode),
    resume: vi.fn().mockResolvedValue(undefined), close: vi.fn().mockResolvedValue(undefined),
  };
  vi.useFakeTimers({ toFake: ['setInterval', 'clearInterval'] });
  vi.stubGlobal('Audio', class { constructor() { return element; } });
  vi.stubGlobal('AudioContext', class { constructor() { return context; } });
  vi.stubGlobal('HTMLMediaElement', { HAVE_METADATA: 1, HAVE_FUTURE_DATA: 3 });
  vi.spyOn(performance, 'now').mockReturnValue(100);
  vi.spyOn(Date, 'now').mockReturnValue(1000);
  const media = createSoloMedia({ changed, voiceClock, failed: vi.fn(), ended });
  return { media, element, context, gain };
}

it('schedules native silence before the lease cutoff and cancels the old cutoff on renewal', async () => {
  const { media, element, context, gain } = audioFixture();
  media.arm(1000);
  await media.play();
  expect(gain.value).toBe(0);
  expect(gain.setValueAtTime).toHaveBeenNthCalledWith(1, 1, 42);
  expect(gain.setValueAtTime).toHaveBeenNthCalledWith(2, 0, 42.97);

  context.currentTime = 42.5;
  media.arm(3000);
  expect(gain.cancelScheduledValues).toHaveBeenLastCalledWith(42.5);
  expect(gain.setValueAtTime).toHaveBeenLastCalledWith(0, 45.47);

  media.unload();
  expect(gain.setValueAtTime).toHaveBeenLastCalledWith(0, 42.5);
  expect(element.pause).toHaveBeenCalledOnce();
  expect(element.removeAttribute).toHaveBeenCalledWith('src');
  expect(context.close).toHaveBeenCalledOnce();
});

it('exposes the instrumental clock only while sound is playing and cuts it at a seek or pause', async () => {
  const changed = vi.fn<(clock: VoiceClock | undefined) => void>();
  const { media, element, context } = audioFixture(undefined, changed);
  element.readyState = 3;
  media.arm(30000);
  await media.play();
  expect(changed).toHaveBeenLastCalledWith(undefined);
  element.currentTime = 3;
  element.onplaying?.();
  const clock = changed.mock.lastCall?.[0];
  expect(clock?.context).toBe(context);
  expect(clock?.sample()).toMatchObject({ contextTime: 42, position: 3 });
  media.seek(3);
  expect(clock?.sample()?.position).toBe(3);
  media.seek(12);
  expect(changed).toHaveBeenLastCalledWith(undefined);
  expect(clock?.sample()).toBeUndefined();
  context.currentTime = 43;
  element.onseeked?.();
  expect(changed.mock.lastCall?.[0]?.sample()).toMatchObject({ contextTime: 43, position: 12 });
  element.onwaiting?.();
  expect(changed).toHaveBeenLastCalledWith(undefined);
  element.onplaying?.();
  expect(changed).toHaveBeenLastCalledWith(clock);
  media.pause();
  expect(changed).toHaveBeenLastCalledWith(undefined);
});

const note: MelodyEvent = {
  schema: 'krk.melody/v1', id: 'note-1', start: 1, end: 2,
  pitch_hz_median: 440, pitch_midi_float: 69, curve: [], voiced_ratio: .9,
  confidence: {}, source: 'lead-vocal-candidate', lead_status: 'probable', eligibility: 'eligible',
};
const passed: NonNullable<Quality['melody']> = { status: 'passed', reasons: [] };
const reference: Prediction = {
  schema: 'krk.prediction/v2', words: [], reading: [], melody: [],
  lyrics_lines: [
    { id: 'line-1', ordinal: 0, surface: 'Primeira linha', start: 1, end: 2, status: 'aligned', tokens: [] },
    { id: 'line-2', ordinal: 1, surface: 'Segunda linha', start: 14, end: 15, status: 'aligned', tokens: [] },
  ],
  melody_events: [note, { ...note, id: 'note-2', start: 14, end: 15 }],
  quality: { schema: 'krk.quality/v1', text: passed, alignment: passed, melody: passed },
};

it('distinguishes silence, missing reference and lost capture without showing an old frequency', () => {
  const voiced = renderToStaticMarkup(<SoloVoiceReadout voice={{ status: 'voiced', position: 1.5, f0: 440 }}
    microphone="active" prediction={reference} time={5} />);
  expect(voiced).toContain('440 Hz');
  expect(voiced).not.toContain('Referência melódica indisponível');

  const silent = renderToStaticMarkup(<SoloVoiceReadout voice={{ status: 'silent', position: 5 }}
    microphone="active" prediction={reference} time={1.5} />);
  expect(silent).toContain('Sem voz detectada.');
  expect(silent).toContain('Referência melódica indisponível neste trecho.');
  expect(silent).not.toContain('Hz');

  const disconnected = renderToStaticMarkup(<SoloVoiceReadout voice={{ status: 'voiced', position: 1.5, f0: 440 }}
    microphone="disconnected" prediction={reference} time={1.5} />);
  expect(disconnected).toContain('Captura de voz perdida.');
  expect(disconnected).not.toContain('Hz');
});

it('renders lyrics and the note cursor from the instrumental during playback, seek and pause', async () => {
  const changed = vi.fn<(time: number) => void>();
  const { media, element } = audioFixture(changed);
  function render() {
    const time = changed.mock.lastCall?.[0];
    if (time == null) throw new Error('Instrumental position was not reported');
    return renderToStaticMarkup(<SoloTimeline prediction={reference} language="pt" time={time} seek={media.seek} />);
  }

  media.arm(30000);
  await media.play();
  element.currentTime = 1.5;
  element.ontimeupdate?.();
  const playing = render();
  expect(playing).toContain('<button class="lyric-line active">Primeira linha</button>');
  expect(playing).toMatch(/<rect x="60"[^>]+class="pitch-note eligible"/);
  expect(playing).toMatch(/<line x1="90" x2="90"[^>]+class="playhead"/);

  media.seek(14);
  expect(element.currentTime).toBe(14);
  element.onseeked?.();
  const afterSeek = render();
  expect(afterSeek).toContain('<button class="lyric-line active">Segunda linha</button>');
  expect(afterSeek).toMatch(/<rect x="180"[^>]+class="pitch-note eligible"/);
  expect(afterSeek).toMatch(/<line x1="180" x2="180"[^>]+class="playhead"/);

  media.pause();
  element.currentTime = 14.25;
  element.onpause?.();
  expect(element.pause).toHaveBeenCalledOnce();
  const paused = render();
  expect(paused).toContain('<button class="lyric-line active">Segunda linha</button>');
  expect(paused).toMatch(/<rect x="165"[^>]+class="pitch-note eligible"/);
  expect(paused).toMatch(/<line x1="180" x2="180"[^>]+class="playhead"/);
});

it('updates the caption between media time events and stops visual updates during pause, buffering and unload', () => {
  const changed = vi.fn<(time: number) => void>();
  const { media, element } = audioFixture(changed);
  element.readyState = 3;
  element.currentTime = .98;
  element.onplaying?.();
  element.currentTime = 1.04;
  expect(vi.getTimerCount()).toBe(1);
  vi.advanceTimersByTime(34);
  const time = changed.mock.lastCall?.[0] ?? -1;
  const html = renderToStaticMarkup(<SoloTimeline prediction={reference} language="pt" time={time} seek={media.seek} />);
  expect(html).toContain('<button class="lyric-line active">Primeira linha</button>');

  element.onwaiting?.();
  expect(vi.getTimerCount()).toBe(0);
  element.onplaying?.();
  expect(vi.getTimerCount()).toBe(1);
  media.pause();
  expect(vi.getTimerCount()).toBe(0);
  element.onplaying?.();
  expect(vi.getTimerCount()).toBe(1);
  media.unload();
  expect(vi.getTimerCount()).toBe(0);
});

it('hides uncertain events and keeps lyrics visible when melody is unapproved', () => {
  const melody_events: MelodyEvent[] = [note,
    { ...note, id: 'ambiguous', lead_status: 'ambiguous' },
    { ...note, id: 'preview', eligibility: 'preview-only' },
    { ...note, id: 'rejected', eligibility: 'excluded' },
    { ...note, id: 'invalid-midi', pitch_midi_float: Number.NaN },
  ];
  for (const status of ['passed', 'failed', 'unverified', undefined] as const) {
    const prediction: Prediction = { ...reference, melody_events, quality: {
      schema: 'krk.quality/v1', text: passed, alignment: passed, melody: status && { status, reasons: [] },
    } };
    const html = renderToStaticMarkup(<SoloTimeline prediction={prediction} language="pt" time={1.5} seek={() => {}} />);
    expect(html).toContain('<button class="lyric-line active">Primeira linha</button>');
    expect(html.match(/class="pitch-note eligible"/g) ?? []).toHaveLength(status === 'passed' ? 1 : 0);
    if (status !== 'passed') expect(html).not.toContain('class="pitch-preview"');
  }
});

it('renders the fixed session prediction even when catalog publishes a replacement', async () => {
  const { media } = audioFixture();
  const pinned: SoloSessionSnapshot = {
    id: 'solo', track_id: 'track', publication_id: 'fixed', config_version: 'v1',
    state: 'ready', lease_remaining_ms: 30000, artifacts: { instrumental: 'fixed-audio', prediction: 'fixed-reference' },
  };
  const catalog = { publication: pinned };
  const references = new Map<string, Prediction>([
    ['fixed-reference', reference],
    ['replacement-reference', { ...reference, melody_events: [{ ...note, start: 4, end: 5 }] }],
  ]);
  const prediction = vi.fn(async (id: string) => ({ ...references.get(id), track_id: 'track',
    time_base: 'recording-start-seconds' }));
  const renew = vi.fn(async () => pinned);
  const session = new SoloSessionController({
    id: 'solo', trackId: 'track', media, onChange: vi.fn(), now: () => 0, wallNow: () => 0,
    transport: { open: async () => catalog.publication, renew, inspect: async () => pinned,
      end: async () => {}, prediction },
  });
  vi.useFakeTimers();
  try {
    const opening = session.open();
    catalog.publication = { ...pinned, publication_id: 'replacement',
      artifacts: { instrumental: 'replacement-audio', prediction: 'replacement-reference' } };
    await opening;
    await vi.advanceTimersByTimeAsync(5000);
    expect(renew).toHaveBeenCalledOnce();
    const fixed = session.view().prediction;
    if (!fixed) throw new Error('Fixed prediction was not loaded');
    const html = renderToStaticMarkup(<SoloTimeline prediction={fixed} language="pt" time={1.5} seek={media.seek} />);
    expect(html).toMatch(/<rect x="60"[^>]+class="pitch-note eligible"/);
    expect(html).not.toMatch(/<rect x="240"[^>]+class="pitch-note eligible"/);
    expect(prediction).toHaveBeenCalledExactlyOnceWith('fixed-reference', expect.any(AbortSignal));
  } finally {
    session.close();
    vi.useRealTimers();
  }
});

it('keeps the output muted when playback resolves after the tab has paused it', async () => {
  const { media, element, gain } = audioFixture();
  let start!: () => void;
  element.play.mockReturnValue(new Promise<void>(resolve => { start = resolve; }));
  media.arm(1000);
  const playing = media.play();
  media.pause();
  start();
  await playing;
  expect(gain.setValueAtTime.mock.calls).toEqual([[0, 42]]);
});

it.each(['voiced', 'silent', 'ends silent', 'capture lost', 'no input'] as const)(
  'uses eligible segments at natural end (%s)', async outcome => {
  const score = new SoloScore(vi.fn());
  let resultRequest: Promise<void> | undefined;
  const ended = vi.fn(() => {
    resultRequest = session.mediaEnded(outcome === 'no input' ? undefined : score.finalSegments(), save);
  });
  const { media, element } = audioFixture(undefined, clock => {
    if (!clock) score.endSegment();
  }, ended);
  const snapshot: SoloSessionSnapshot = {
    id: 'solo', track_id: 'track', profile_id: 'profile', publication_id: 'fixed', config_version: 'v1',
    state: 'ready', lease_remaining_ms: 30000, artifacts: { instrumental: 'fixed-audio', prediction: 'fixed-reference' },
  };
  const save = vi.fn<SoloResultWriter>(async (id, input) => {
    expect(element.removeAttribute).toHaveBeenCalledWith('src');
    return { ...input, metrics: input.segments[input.segments.length - 1], session_id: id, profile_id: 'profile', track_id: 'track',
      publication_id: 'fixed', reference_version: 'f'.repeat(64), created_at: 123 };
  });
  const release = vi.fn().mockResolvedValue(undefined);
  const prediction = { ...reference, duration: 2, track_id: 'track', time_base: 'recording-start-seconds' };
  const session = new SoloSessionController({
    id: 'solo', trackId: 'track', profileId: 'profile', media, onChange: vi.fn(), now: () => 0, wallNow: () => 0,
    transport: { open: async () => snapshot, renew: async () => snapshot, inspect: async () => snapshot,
      end: release, prediction: async () => prediction },
  });
  try {
    await session.open();
    await session.play();
    score.setPrediction(prediction);
    score.startSegment();
    const f0 = outcome === 'silent' ? null : 440;
    score.add({ capturedAt: 42, position: 1, f0 });
    score.add({ capturedAt: 42.1, position: 1.1, f0 });
    if (outcome === 'ends silent' || outcome === 'capture lost') {
      score.endSegment();
      score.startSegment();
      score.add({ capturedAt: 43, position: 1.5, f0: null });
      score.add({ capturedAt: 43.1, position: 1.6, f0: null });
    }
    if (outcome === 'capture lost') score.loseCapture();

    element.onended?.();
    expect(ended).not.toHaveBeenCalled();
    element.ended = true;
    element.onpause?.();
    element.onended?.();
    await resultRequest;

    expect(ended).toHaveBeenCalledOnce();
    if (outcome === 'voiced' || outcome === 'ends silent') {
      expect(save).toHaveBeenCalledExactlyOnceWith('solo', {
        prediction_artifact_id: 'fixed-reference', scoring_version: 'solo-experimental-1',
        segments: [{ start_seconds: 1, end_seconds: 1.1, pitch: 100, rhythm: null }],
      }, expect.any(AbortSignal));
      expect(release).not.toHaveBeenCalled();
      expect(session.view().result?.profile_id).toBe('profile');
    } else {
      expect(save).not.toHaveBeenCalled();
      expect(release).toHaveBeenCalledExactlyOnceWith('solo');
    }
  } finally {
    session.close();
  }
});

it('shows experimental lines, candidate bars and live voice only in the demo view', () => {
  const prediction: Prediction = {
    ...reference,
    quality: { schema: 'krk.quality/v1', melody: { status: 'unverified', reasons: [] } },
    melody_events: [{ ...note, eligibility: 'preview-only' }, { ...note, id: 'excluded', start: 6, end: 7,
      eligibility: 'excluded', lead_status: 'excluded' }],
    melody: [{ t: 6, f0: 440, confidence: 1 }],
  };
  const props = { prediction, language: 'ja', seek: vi.fn() };
  const standard = renderToStaticMarkup(<SoloTimeline {...props} time={1.5} />);
  expect(standard).toContain('Sincronização bloqueada');
  expect(standard).toContain('Referência de notas bloqueada');
  const demo = renderToStaticMarkup(<SoloTimeline {...props} time={1.5} demo
    voice={{ status: 'voiced', position: 1.4, f0: 440 }} />);
  expect(demo).toContain('Sincronização candidata');
  expect(demo).toContain('Primeira linha');
  expect(demo).toContain('class="pitch-note candidate"');
  expect(demo).toMatch(/<circle cx="84"[^>]+class="pitch-voice"/);
  const gap = renderToStaticMarkup(<SoloTimeline {...props} time={6.5} demo voice={{ status: 'silent', position: 6.5 }} />);
  expect(gap).toContain('Sem legenda temporizada neste trecho');
  expect(gap).toContain('Sem nota candidata neste instante');
  expect(gap).not.toContain('class="pitch-voice"');
  expect(gap).not.toContain('class="pitch-note candidate"');
});

it('keeps timed speech readable and shows the microphone independently of candidate notes', () => {
  const prediction: Prediction = {
    ...reference,
    lyrics_lines: reference.lyrics_lines!.map(line => ({ ...line, delivery: 'spoken' })),
  };
  const html = renderToStaticMarkup(<SoloTimeline prediction={prediction} language="ja" seek={vi.fn()}
    demo time={1.5} voice={{ status: 'voiced', position: 1.4, f0: 440 }} />);
  expect(html).toContain('Fala · ');
  expect(html).toContain('Primeira linha');
  expect(html).toContain('Sem nota candidata neste instante');
  expect(html).not.toContain('class="pitch-note candidate"');
  expect(html).toContain('class="pitch-voice"');
});
