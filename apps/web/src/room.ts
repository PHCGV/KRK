import { points } from './techniques';
import type { SoloScoreView } from './solo-score';

export type Song = { id: string; title: string; practice: boolean };
export type Person = { id: string; name: string; avatar: number; consent: boolean };
type Entry = { id: string; owner: string; song: Song; approved: boolean };
type Result = {
  round: number;
  owner: string;
  title: string;
  pitch: number;
  rhythm: number;
  total: number;
  practice: boolean;
};
export type Room = {
  id: string;
  revision: number;
  round: number;
  competitive: boolean;
  people: Person[];
  songs: Song[];
  queue: Entry[];
  results: Result[];
  active?: Entry;
};
export function createRoom(owner: Person, competitive: boolean, songs: Song[]): Room {
  return {
    id: crypto.randomUUID(),
    revision: 0,
    round: 1,
    competitive,
    people: [owner],
    songs,
    queue: [],
    results: [],
  };
}
export function ranking(room: Room) {
  return room.people
    .map((p) => {
      const rows = room.results.filter((r) => r.owner === p.id);
      const avg = (key: 'total' | 'pitch' | 'rhythm') =>
        rows.reduce((v, r) => v + r[key], 0) / (rows.length || 1);
      return { ...p, count: rows.length, total: avg('total'), pitch: avg('pitch'), rhythm: avg('rhythm') };
    })
    .sort((a, b) => b.total - a.total || b.pitch - a.pitch || b.rhythm - a.rhythm);
}
export type Command = {
  action: 'suggest' | 'consent' | 'approve' | 'remove' | 'start' | 'abort' | 'advance';
  key?: string;
};
export function change(room: Room, sender: string, msg: Command): Room {
  const me = room.people.find((p) => p.id === sender);
  if (!me) return room;
  const admin = me === room.people[0];
  const r = structuredClone(room);
  r.revision++;
  if (msg.action === 'suggest') {
    const song = r.songs.find((s) => s.id === msg.key);
    if (!song || r.queue.some((e) => e.owner === sender) || r.active?.owner === sender) return room;
    r.queue.push({ id: crypto.randomUUID(), song, owner: sender, approved: admin });
  } else if (msg.action === 'consent' && !room.active) {
    const person = r.people.find((p) => p.id === sender)!;
    person.consent = !person.consent;
  } else if (admin) {
    const e = r.queue.find((x) => x.id === msg.key);
    if (msg.action === 'approve' && e) e.approved = true;
    else if (msg.action === 'remove' && e) r.queue = r.queue.filter((x) => x !== e);
    else if (msg.action === 'start' && e?.approved && !room.active) {
      if (
        r.competitive &&
        (r.results.some((x) => x.round === r.round && x.owner === e.owner) ||
          (e.song.practice && !r.people.every((p) => p.consent)))
      )
        return room;
      r.active = e;
      r.queue = r.queue.filter((x) => x !== e);
    } else if (msg.action === 'abort' && r.active) delete r.active;
    else if (
      msg.action === 'advance' &&
      r.competitive &&
      !r.active &&
      r.people.every((p) => r.results.some((x) => x.owner === p.id && x.round === r.round))
    ) {
      r.round++;
      r.people.forEach((p) => (p.consent = false));
    } else return room;
  } else return room;
  return r;
}
export function complete(room: Room, turn: string, score: SoloScoreView) {
  if (!room.active || turn !== room.active.id) return room;
  const r = structuredClone(room);
  const { pitch, rhythm } = score;
  const total = points(score).total;
  if (
    total != null &&
    pitch != null &&
    rhythm != null &&
    Number.isFinite(total) &&
    total >= 0 &&
    total <= 105
  ) {
    r.results.push({
      round: r.round,
      owner: room.active.owner,
      title: room.active.song.title,
      pitch,
      rhythm,
      total: 0.7 * pitch + 0.3 * rhythm + points(score).bonus,
      practice: room.active.song.practice,
    });
  }
  delete r.active;
  r.revision++;
  return r;
}
