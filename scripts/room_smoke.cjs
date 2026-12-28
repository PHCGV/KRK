const { chromium } = require('playwright-core'),
  assert = require('node:assert/strict');
(async () => {
  const browser = await chromium.launch({
    executablePath: process.env.KRK_CHROMIUM,
    args: [
      ...(process.env.KRK_MIC ? ['--use-file-for-fake-audio-capture=' + process.env.KRK_MIC] : []),
      '--use-fake-device-for-media-stream',
      '--use-fake-ui-for-media-stream',
      '--mute-audio',
    ],
  });
  const errors = [];
  const click = (p, name) => p.getByRole('button', { name }).first().click();
  async function join(name) {
    const p = await browser.newPage({ viewport: { width: 1280, height: 820 } });
    await p.addInitScript(() => {
      window.peers = [];
      window.RTCPeerConnection = class extends RTCPeerConnection {
        constructor(...args) {
          super(...args);
          window.peers.push(this);
        }
      };
    });
    p.setDefaultTimeout(25000);
    p.on('pageerror', (e) => errors.push(e.message));
    await p.goto(process.env.KRK_ORIGIN || 'http://127.0.0.1:8780');
    await p.getByText('Hora de cantar').waitFor();
    if (name === 'Ana') await p.screenshot({ path: '.local/beta/home.png' });
    await click(p, /Jogar em grupo/);
    await p.getByLabel('Apelido').fill(name);
    return p;
  }
  try {
    const h = await join('Ana'),
      g = await join('Bia');
    await click(h, 'Competição');
    const guests = [g];
    for (let i = 2; i < Number(process.env.KRK_PLAYERS || 2); i++) guests.push(await join('Voz ' + i));
    for (const [index, g] of guests.entries()) {
      if (process.env.BETA_KEYS) {
        for (const page of [h, g]) {
          if (!(await page.getByLabel('Chave da beta').isVisible()))
            await page.getByText('Convite pela internet').click();
          await page.getByLabel('Chave da beta').fill(process.env.BETA_KEYS);
        }
        await click(h, 'Emitir código');
        await h.waitForFunction(() => document.querySelector('input[readonly]').value.length === 36);
        await g.getByLabel(/Código privado/).fill(await h.getByLabel(/Código privado/).inputValue());
        await click(g, 'Conectar por código');
      } else {
        await click(h, 'Gerar convite');
        const out = 'textarea[readonly]',
          input = 'textarea:not([readonly])';
        await g.locator(input).fill(await h.locator(out).inputValue());
        await click(g, 'Gerar resposta');
        await h.locator(input).fill(await g.locator(out).inputValue());
        await click(h, 'Aprovar entrada');
      }
      await g.getByText('Participantes · ' + (index + 2) + '/8').waitFor();
    }
    await click(g, /Aquecimento/);
    await click(h, 'Aprovar');
    await h.screenshot({ path: '.local/beta/lobby' + guests.length + '.png' });
    await click(h, 'Iniciar turno');
    for (const viewer of [h, ...guests.slice(1)]) await click(viewer, /Ouvir apresentação/);
    await click(g, /Ligar microfone/);
    await h.waitForTimeout(3800);
    for (const viewer of [h, ...guests.slice(1)]) {
      const energy = await viewer.evaluate(async () => {
        let sum = 0;
        for (const peer of window.peers)
          for (const r of (await peer.getStats()).values())
            if (r.type === 'inbound-rtp' && r.kind === 'audio') sum += r.totalAudioEnergy || 0;
        return sum;
      });
      console.log('RTP', energy);
      if (!energy)
        console.log(
          await viewer.evaluate(async () =>
            Promise.all(
              window.peers.map(async (p) => [
                p.getTransceivers()[0].currentDirection,
                ...Array.from((await p.getStats()).values())
                  .filter((r) => r.type === 'inbound-rtp')
                  .map((r) => [r.bytesReceived, r.totalAudioEnergy, r.totalSamplesReceived]),
              ]),
            ),
          ),
        );
      assert.ok(energy > 0);
    }
    await h.screenshot({ path: '.local/beta/watch.png' });
    assert.match(await h.locator('.score-strip').innerText(), /Ritmo\s+\d+/);
    console.log('live', await h.locator('.score-strip').innerText());
    await h.locator('.score-strip').waitFor({ state: 'hidden', timeout: 15000 });
    const result = (await h.locator('.grid3 article').last().innerText()).replace(/\s*Próxima rodada$/, '');
    for (const p of guests) {
      await p.locator('.score-strip').waitFor({ state: 'hidden' });
      assert.equal(await p.locator('.grid3 article').last().innerText(), result);
    }
    console.log(result, errors);
    assert.match(result, /\d+\.\d/);
    assert.deepEqual(errors, []);
  } finally {
    await browser.close();
  }
})();
