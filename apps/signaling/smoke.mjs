import assert from 'node:assert/strict';
import { once } from 'node:events';
const url = 'ws://127.0.0.1:8789/pair/' + crypto.randomUUID();
const protocols = ['krk-v1', process.env.BETA_KEYS];
const host = new WebSocket(url + '/host', protocols);
await once(host, 'open');
const ready = once(host, 'message');
const guest = new WebSocket(url + '/guest', protocols);
await once(guest, 'open');
assert.equal((await ready)[0].data, 'ready');
const offer = once(guest, 'message');
host.send('offer');
assert.equal((await offer)[0].data, 'offer');
const answer = once(host, 'message');
guest.send('answer');
assert.equal((await answer)[0].data, 'answer');
console.log('Signaling OK');
async function refuse(role,token) {
  const attempt = new WebSocket(url+'/'+role,['krk-v1',token]);
  await new Promise((resolve,reject)=>{attempt.onerror=resolve;attempt.onopen=()=>reject(Error('unexpected access'));});
}
await refuse('host',process.env.BETA_KEYS);
await refuse('guest','x'.repeat(48));
console.log('Replay and invalid key rejected');
