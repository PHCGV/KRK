const { app, BrowserWindow, dialog, session } = require('electron');
const { spawn } = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const { setTimeout: wait } = require('node:timers/promises');
let child;
const port = 8782;
const origin = 'http://127.0.0.1:' + port;
async function open() {
  const resources = app.isPackaged ? process.resourcesPath : path.resolve(__dirname, '../../.local/beta');
  const root = path.join(app.getPath('userData'), 'participant');
  const profile = path.join(root, 'participant.json');
  fs.mkdirSync(root, { recursive: true, mode: 0o700 });
  fs.writeFileSync(
    profile,
    JSON.stringify({
      version: 'studio-3.0',
      processing_enabled: false,
      lock_root: root,
      authorized_download: false,
    }),
  );
  fs.closeSync(fs.openSync(path.join(root, 'CANCEL'), 'a'));
  const exe = path.join(resources, 'build', process.platform === 'win32' ? 'krk-service.exe' : 'krk-service');
  const args = [
    '--port',
    String(port),
    '--root',
    root,
    '--config',
    profile,
    '--web',
    path.join(resources, 'web'),
  ];
  child = spawn(exe, args, { cwd: root, windowsHide: true, stdio: 'ignore' });
  let error;
  child.on('error', (e) => (error = e));
  for (let i = 0; i < 60; i++) {
    await wait(150);
    if (error || child.exitCode !== null)
      throw error || Error('Serviço local indisponível. Confira a porta 8782.');
    const status = await fetch(origin + '/api/health', { signal: AbortSignal.timeout(600) })
      .then((r) => r.json())
      .catch(() => null);
    if (status?.version === '3.0.0-alpha.1' && status.paused && !status.processing_enabled) break;
    if (i === 59) throw Error('O serviço de participante não iniciou.');
  }
  const win = new BrowserWindow({
    width: 1380,
    height: 900,
    minWidth: 800,
    minHeight: 600,
    backgroundColor: '#0D0F1A',
    autoHideMenuBar: true,
    webPreferences: { sandbox: true, contextIsolation: true, nodeIntegration: false },
  });
  win.webContents.on('will-navigate', (e) => e.preventDefault());
  win.webContents.setWindowOpenHandler(() => ({ action: 'deny' }));
  session.defaultSession.setPermissionRequestHandler((wc, type, cb, info) => {
    if (
      wc !== win.webContents ||
      new URL(wc.getURL()).origin !== origin ||
      type !== 'media' ||
      !info.mediaTypes?.every((x) => x === 'audio')
    )
      return cb(false);
    dialog
      .showMessageBox(win, {
        type: 'question',
        message: 'Permitir o microfone para esta apresentação?',
        buttons: ['Cancelar', 'Permitir'],
        defaultId: 0,
        cancelId: 0,
      })
      .then(
        (r) => cb(r.response === 1),
        () => cb(false),
      );
  });
  await win.loadURL(origin);
  if (process.argv.includes('--smoke')) {
    await wait(1300);
    const ready = await win.webContents.executeJavaScript(
      "document.body.innerText.includes('Hora de cantar')",
    );
    console.log('KRK desktop ready', ready);
    app.exit(ready ? 0 : 1);
  }
}
if (!app.requestSingleInstanceLock()) app.quit();
else
  app
    .whenReady()
    .then(open)
    .catch((err) => {
      console.error(err);
      dialog.showErrorBox('KRK', err.message);
      app.quit();
    });
app.on('window-all-closed', () => app.quit());
app.on('before-quit', () => child?.kill());
process.on('exit', () => child?.kill());
