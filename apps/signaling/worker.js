import { relay } from './turn.js';
// Signaling only. An opaque one-use invite names one host/guest exchange.
export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    if (url.pathname === '/health') return Response.json({ protocol: 'krk.room/v1' });
    const match = url.pathname.match(/^\/pair\/([0-9a-f-]{36})\/(host|guest)$/);
    if (!match || req.headers.get('Upgrade') !== 'websocket') return new Response(null, { status: 404 });
    const [, token] = (req.headers.get('Sec-WebSocket-Protocol') || '').split(/,\s*/);
    if (!token || !/^[a-zA-Z0-9_-]{32,100}$/.test(token) || !env.BETA_KEYS?.split(',').includes(token))
      return new Response(null, { status: 403 });
    const id = env.PAIRS.idFromName(match[1]);
    return env.PAIRS.get(id).fetch(req);
  },
};
export class Pair {
  constructor(ctx, env) {
    this.env = env;
    this.ctx = ctx;
  }
  async fetch(req) {
    const role = new URL(req.url).pathname.split('/').pop();
    const ctx = this.ctx;
    return ctx.blockConcurrencyWhile(async () => {
      if (
        (await ctx.storage.get('closed')) ||
        ctx.getWebSockets(role).length ||
        (role === 'guest' && !ctx.getWebSockets('host').length)
      )
        return new Response(null, { status: 409 });
      const ice = await relay(this.env);
      const pair = new WebSocketPair();
      ctx.acceptWebSocket(pair[1], [role]);
      pair[1].serializeAttachment({ role, sent: false });
      if (ice) pair[1].send('ice:' + JSON.stringify(ice));
      if (role === 'host') await ctx.storage.setAlarm(Date.now() + 120000);
      else ctx.getWebSockets('host')[0].send('ready');
      return new Response(null, {
        status: 101,
        webSocket: pair[0],
        headers: { 'Sec-WebSocket-Protocol': 'krk-v1' },
      });
    });
  }
  async webSocketMessage(ws, data) {
    const { role, sent } = ws.deserializeAttachment();
    const other = this.ctx.getWebSockets(role === 'host' ? 'guest' : 'host')[0];
    if (
      sent ||
      !other ||
      typeof data !== 'string' ||
      data.length > 32768 ||
      !/^[-a-zA-Z0-9+/=]+$/.test(data)
    ) {
      ws.close(1008, 'Invalid exchange');
      return;
    }
    ws.serializeAttachment({ role, sent: true });
    other.send(data);
    if (role === 'guest') {
      await this.ctx.storage.put('closed', true);
      for (const socket of this.ctx.getWebSockets()) socket.close(1000);
    }
  }
  webSocketClose(ws, code) {
    ws.close(1000);
    for (const peer of this.ctx.getWebSockets()) if (peer !== ws) peer.close(1000);
  }
  async alarm() {
    for (const ws of this.ctx.getWebSockets()) ws.close(1000);
    await this.ctx.storage.deleteAll();
  }
}
