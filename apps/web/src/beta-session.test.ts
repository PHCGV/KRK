import { expect, it } from 'vitest';
import { BetaSession, inputLevel } from './beta-session';

it('counts capture gaps separately from pauses and never exports voice samples', () => {
  const session = new BetaSession();
  session.frame({ position: 1, capturedAt: 2, f0: 440 });
  session.frame({ position: 1.2, capturedAt: 2.2, f0: null });
  session.end('interrupted');
  session.frame({ position: 3, capturedAt: 4, f0: 220 });
  session.end('lost');
  expect(session.summary()).toEqual({ frames: 3, pitched: 2, gaps: 1, losses: 1 });
  expect(JSON.stringify(session.summary())).not.toContain('440');
});

it('identifies a quiet input and a clipped peak independently of mean level', () => {
  const samples = new Float32Array(2048);
  expect(inputLevel(samples).state).toEqual('quiet');
  samples.fill(0.07);
  expect(inputLevel(samples).state).toEqual('signal');
  samples[200] = 1;
  expect(inputLevel(samples).state).toEqual('peak');
});
