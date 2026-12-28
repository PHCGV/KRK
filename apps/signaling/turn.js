// coturn REST credentials. The shared key never leaves the signaling worker.
export async function relay(env) {
  if (!env.TURN_HOST && !env.TURN_SECRET) return null;
  if (!/^[a-z0-9.-]{1,253}$/i.test(env.TURN_HOST || '') || !(env.TURN_SECRET?.length >= 32))
    throw Error('Incomplete TURN configuration');
  const encode = (value) => new TextEncoder().encode(value);
  const username = Math.floor(Date.now() / 1000 + 7200) + ':' + crypto.randomUUID();
  const key = await crypto.subtle.importKey(
    'raw',
    encode(env.TURN_SECRET),
    { name: 'HMAC', hash: 'SHA-1' },
    false,
    ['sign'],
  );
  const signature = await crypto.subtle.sign('HMAC', key, encode(username));
  return {
    urls: ['udp', 'tcp'].map((t) => 'turn:' + env.TURN_HOST + ':3478?transport=' + t),
    username,
    credential: btoa(String.fromCharCode(...new Uint8Array(signature))),
  };
}
