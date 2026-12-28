// Dedicated 21-second fixture only. Never run this against the personal catalog.
const { chromium } = require('playwright-core');
const assert = require('node:assert/strict');
(async () => {
  const browser = await chromium.launch({
    executablePath: process.env.KRK_CHROMIUM,
    args: ['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream'],
  });
  const page = await browser.newPage({ viewport: { width: 1280, height: 720 } });
  page.setDefaultTimeout(6000);
  const click = (name) => page.getByRole('button', { name, exact: true }).click();
  page.on('pageerror', (e) => console.error(e));
  page.on('response', (r) => {
    if (r.status() >= 400 || r.url().includes('result')) console.log(r.status(), r.url());
  });
  try {
    const url = 'http://127.0.0.1:8771';
    const state = await (await page.request.get(url + '/api/tracks')).json();
    assert.equal(state.tracks.length, 1);
    assert.equal(state.tracks[0].title, 'Ensaio QA');
    assert.equal(state.tracks[0].duration, 21);
    await page.goto(url);
    await page.locator('.track-row').first().click();
    await click('Adicionar à fila');
    await page.reload();
    await page
      .getByText(/Fila de canto/)
      .first()
      .click();
    await page.locator('.queue-row .primary').first().click();
    const name = 'QA ' + Date.now();
    await page.getByLabel('Novo perfil').fill(name);
    await click('Criar perfil');
    await page.locator('option').filter({ hasText: name }).waitFor({ state: 'attached' });
    await page.getByLabel('Perfil do cantor').selectOption({ label: name });
    await click('Cantar com este perfil');
    await page.waitForSelector('.performance');
    // Exercise the controlled range after the clock has moved off a step boundary.
    await click('Cantar');
    await page.waitForTimeout(700);
    await click('Pausar');
    const slider = page.getByLabel('Posição do instrumental');
    for (const target of ['12', '0']) {
      await slider.fill(target);
      await page.waitForTimeout(350);
      assert.equal(await slider.inputValue(), target);
    }
    await click('Ligar microfone');
    await page.waitForTimeout(900);
    await click('Áudio e fundo');
    await page.getByLabel(/Gravar minha voz/).check();
    await page.getByLabel(/Ouvir minha voz/).check();
    await page.getByText(/Retorno de voz ligado/).waitFor();
    await page.getByLabel(/Voz-guia/).fill('0.15');
    await click('Voltar ao palco');
    await click('Cantar');
    await page.waitForTimeout(6500);
    console.log('PLACAR', await page.locator('.score-strip').innerText());
    await page.waitForSelector('.final-score', { timeout: 25000 });
    await page.waitForTimeout(900);
    console.log('RESULTADO', (await page.locator('.final-score').innerText()).slice(0, 185));
    await page.getByText('Versões e registro').first().click();
    assert.match(await page.locator('.final-score').innerText(), /solo-v2/);
    await click('Voltar à biblioteca');
    await page
      .getByText(/Histórico/)
      .first()
      .click();
    await page.locator('option').filter({ hasText: name }).waitFor({ state: 'attached' });
    await page.getByLabel('Perfil', { exact: true }).selectOption({ label: name });
    await page.getByText('Versões e registro').first().click();
    await page.getByText('solo-v2').first().waitFor();
    const audio = page.locator('.takes article audio').first();
    await audio.waitFor();
    await audio.evaluate((a) => a.play());
    await page.waitForTimeout(300);
    assert.ok(await audio.evaluate((a) => a.currentTime > 0));
    page.on('dialog', (d) => d.accept());
    await page.getByText('Excluir gravação').first().click();
    await page.getByText('Nenhuma gravação salva.').waitFor();
    console.log('PASS: queue, profile, guide, score, history, recording playback + delete');
  } catch (e) {
    console.log(String(e), (await page.locator('body').innerText()).slice(0, 360));
    process.exitCode = 1;
  } finally {
    await browser.close();
  }
})();
