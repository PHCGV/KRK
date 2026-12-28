import { it, expect } from 'vitest';
import { createRoom, change, complete, ranking } from './room';
const host = { id: 'h', name: 'H', avatar: 0, consent: true };
it('binds decisions to the peer, checks consent and rejects duplicate turns', () => {
  const r = createRoom(host, true, [{ id: 's', title: 'A', practice: true }]);
  r.people.push({ ...host, id: 'g', consent: false });
  const q = change(r, 'g', { action: 'suggest', key: 's' });
  const key = q.queue[0].id;
  expect(change(q, 'g', { action: 'approve', key })).toBe(q);
  const a = change(q, 'h', { action: 'approve', key });
  expect(change(a, 'h', { action: 'start', key })).toBe(a);
  const started = change(change(a, 'g', { action: 'consent' }), 'h', { action: 'start', key });
  expect(started.active?.owner).toBe('g');
  const s = { status: 'scored', pitch: 100, rhythm: 80 } as const;
  const done = complete(started, key, s);
  expect(ranking(done)[0].total).toBe(94);
  expect(complete(done, key, s)).toBe(done);
  expect(change(done, 'h', { action: 'advance' })).toBe(done);
});
