import { app, BrowserWindow, ipcMain, dialog, shell, nativeImage } from 'electron';
import path from 'path';
import fs from 'fs';
import os from 'os';
import { DB } from './db';
import { AuthService } from './auth';
import { StoreService } from './store';
import { loadSettings, saveSettings } from './settings';
import { computeHwid } from './hwid';
import { nowIso, hashMasterKey, verifyMasterKey, RateLimiter } from './crypto';
import { dbPath, dataDir, backupsDir } from './paths';
import { buildTicketText, buildEscposBytes, sendEscposWin32, paperWidthMm, openDrawerBytes, printTicketGdiWin32 } from './ticket';

let win: BrowserWindow | null = null;
let db: DB;
let auth: AuthService;
let store: StoreService;
const masterLimiter = new RateLimiter();
const loginLimiter = new RateLimiter();
let hwidReset = false;

function checkHwid(): void {
  const current = computeHwid();
  const settings = loadSettings();
  const sec = settings.security || {};
  const stored = sec.hwid as string | undefined;
  if (!stored) {
    sec.hwid = current;
    sec.last_hwid_check = nowIso();
    settings.security = sec;
    saveSettings(settings);
    auth.audit(null, 'system', 'hwid_registered', 'HWID inicial registrado');
    return;
  }
  if (stored !== current) {
    auth.invalidateClientCredentials('system');
    sec.hwid = current;
    sec.last_hwid_check = nowIso();
    sec.hwid_reset_at = nowIso();
    settings.security = sec;
    settings.login = { remember: false, saved_username: '', saved_password: '' };
    saveSettings(settings);
    auth.audit(null, 'system', 'hwid_mismatch', 'HWID diferente detectado: credenciales de cliente restablecidas');
    hwidReset = true;
  } else {
    sec.last_hwid_check = nowIso();
    settings.security = sec;
    saveSettings(settings);
  }
}

function createWindow(): void {
  win = new BrowserWindow({
    width: 1440,
    height: 900,
    minWidth: 1100,
    minHeight: 720,
    title: 'Punto8',
    backgroundColor: '#ECF1F8',
    autoHideMenuBar: true,
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: false,
    },
  });

  const devUrl = process.env.VITE_DEV_SERVER_URL;
  if (devUrl) {
    win.loadURL(devUrl);
  } else {
    win.loadFile(path.join(__dirname, '..', 'dist', 'index.html'));
  }

  win.webContents.on('did-finish-load', () => {
    if (hwidReset) {
      dialog.showMessageBox(win!, {
        type: 'warning',
        title: 'Verificación de equipo',
        message: 'Se detectó que Punto8 se está ejecutando en un equipo diferente al autorizado.\n\nPor seguridad, las credenciales locales del cliente fueron restablecidas.\nLos datos comerciales NO fueron borrados.\n\nInicia sesión con la cuenta de administrador para configurar nuevamente el acceso.',
      });
    }
  });
}

function printHtmlSilently(html: string, deviceName: string): Promise<{ ok: boolean; msg: string }> {
  return new Promise((resolve) => {
    const target = String(deviceName || '').trim();
    const used = target || 'impresora predeterminada';
    const w = new BrowserWindow({
      show: false,
      width: 420,
      height: 900,
      webPreferences: { sandbox: false, contextIsolation: true, nodeIntegration: false },
    });
    let done = false;
    let timer: NodeJS.Timeout | undefined;
    const finish = (ok: boolean, msg: string) => {
      if (done) return;
      done = true;
      if (timer) clearTimeout(timer);
      setTimeout(() => { try { if (!w.isDestroyed()) w.destroy(); } catch { /* noop */ } }, 1500);
      resolve({ ok, msg });
    };
    timer = setTimeout(() => finish(false, 'La impresora no respondió a tiempo.'), 30000);
    // Se escribe el HTML a un archivo temporal para evitar límites del data URL y problemas de codificación.
    const tmpHtml = path.join(os.tmpdir(), `punto8-ticket-${Date.now()}.html`);
    try { fs.writeFileSync(tmpHtml, html, 'utf-8'); } catch (e: any) { finish(false, `No se pudo preparar el ticket: ${e?.message || e}`); return; }
    const cleanup = () => { try { fs.unlinkSync(tmpHtml); } catch { /* noop */ } };
    w.webContents.once('did-finish-load', () => {
      // Dar tiempo a que se rendericen las imágenes (logotipo) antes de imprimir.
      setTimeout(async () => {
        try {
          // Esperar a que todas las imágenes (logotipo) terminen de cargar.
          await w.webContents.executeJavaScript(`(async () => { const imgs = Array.from(document.images || []); await Promise.all(imgs.map(i => i.complete ? Promise.resolve() : new Promise(r => { i.onload = i.onerror = r; }))); await new Promise(r => setTimeout(r, 400)); })()`).catch(() => {});
          const m = html.match(/@page\s*\{\s*size:\s*(\d+)mm\s+(\d+)mm/);
          const pageW = m ? Number(m[1]) : 58;
          const pageH = m ? Number(m[2]) : 120;
          // Verificar que el contenido se cargó.
          const len = await w.webContents.executeJavaScript('document.body ? document.body.innerHTML.length : 0').catch(() => 0);
          if (!len || Number(len) < 10) { finish(false, 'El ticket no se pudo renderizar.'); cleanup(); return; }
          w.webContents.print(
            { silent: true, printBackground: true, color: true, deviceName: target || undefined, pageSize: { width: pageW * 1000, height: pageH * 1000 }, margins: { marginType: 'none' } },
            (success, failureReason) => { cleanup(); finish(success, success ? `Ticket enviado a "${used}".` : `No se pudo imprimir en "${used}": ${failureReason || 'sin detalle'}`); },
          );
        } catch (e: any) { cleanup(); finish(false, `No se pudo imprimir en "${used}": ${e?.message || e}`); }
      }, 1000);
    });
    w.webContents.on('did-fail-load', (_e, code, desc) => { cleanup(); finish(false, `No se pudo cargar el ticket: ${desc || code}`); });
    w.loadFile(tmpHtml).catch((e: any) => { cleanup(); finish(false, String(e?.message || e)); });
  });
}

function listPrinters(): string[] {
  const { execFileSync } = require('child_process');
  try {
    const out = execFileSync(
      'powershell',
      ['-NoProfile', '-Command', "Get-Printer | Select-Object -ExpandProperty Name"],
      { encoding: 'utf-8', timeout: 15000, windowsHide: true },
    );
    const names = String(out || '').split(/\r?\n/).map(s => s.trim()).filter(Boolean);
    return [...new Set(names)];
  } catch {
    return [];
  }
}

function userOrThrow(): any {
  if (!auth.currentUser) throw new Error('Sesión no iniciada.');
  return auth.currentUser;
}
function wrap<T>(fn: () => T): T {
  try { return fn(); } catch (e: any) { throw new Error(e?.message || String(e)); }
}

function registerIpc(): void {
    ipcMain.handle('app:dbPath', () => db.path);
  ipcMain.handle('app:dataDir', () => dataDir());
  ipcMain.handle('app:version', () => app.getVersion());
  ipcMain.handle('app:openFolder', (_e, p: string) => { shell.openPath(p || dataDir()); return true; });
  ipcMain.handle('app:hwidReset', () => hwidReset);

  ipcMain.handle('dialog:image', async () => {
    const r = await dialog.showOpenDialog(win!, { properties: ['openFile'], filters: [{ name: 'Imágenes', extensions: ['png', 'jpg', 'jpeg', 'webp', 'bmp'] }] });
    return r.canceled || !r.filePaths[0] ? null : r.filePaths[0];
  });
  ipcMain.handle('dialog:backup', async () => {
    const r = await dialog.showOpenDialog(win!, { defaultPath: backupsDir(), filters: [{ name: 'Base de datos', extensions: ['db'] }] });
    return r.canceled || !r.filePaths[0] ? null : r.filePaths[0];
  });
  ipcMain.handle('dialog:saveCsv', async () => {
    const r = await dialog.showSaveDialog(win!, { defaultPath: 'Punto8_ventas.csv', filters: [{ name: 'CSV', extensions: ['csv'] }] });
    return r.canceled || !r.filePath ? null : r.filePath;
  });

  ipcMain.handle('settings:get', () => wrap(() => loadSettings()));
  ipcMain.handle('settings:saveSection', (_e, section: string, data: any) => wrap(() => {
    const s = loadSettings();
    if (section === 'business') s.business = data;
    else if (section === 'ticket') s.business = { ...s.business, ...data };
    else if (section === 'printer') s.printer = data;
    else if (section === 'tax') s.tax = data;
    else if (section === 'notifications') s.notifications = { ...(s.notifications || {}), ...(data || {}) };
    else throw new Error('Sección inválida.');
    saveSettings(s);
    store.audit('Configuración guardada', section, userOrThrow());
    return s;
  }));

  ipcMain.handle('auth:login', (_e, username: string, password: string, remember: boolean) => {
    loginLimiter.check();
    let u: any;
    try {
      u = auth.authenticate(username, password);
    } catch (e: any) {
      const d = loginLimiter.fail();
      throw new Error(`${e?.message || e}\n\nEspera ${d} segundo(s) antes de intentar de nuevo.`);
    }
    loginLimiter.reset();
    const s = loadSettings();
    // Formato guardado: base64url( XOR(utf8, "Punto8-local-login") ).
    const key = Buffer.from('Punto8-local-login');
    const xored = Buffer.from([...Buffer.from(password, 'utf-8')].map((b, i) => b ^ key[i % key.length]));
    const encoded = xored.toString('base64').replaceAll('+', '-').replaceAll('/', '_');
    s.login = remember
      ? { remember: true, saved_username: username, saved_password: encoded }
      : { remember: false, saved_username: '', saved_password: '' };
    saveSettings(s);
    return u;
  });
  ipcMain.handle('auth:logout', () => wrap(() => { auth.logout(); return true; }));
  ipcMain.handle('auth:me', () => auth.currentUser);
  ipcMain.handle('auth:savedLogin', () => {
    const s = loadSettings();
    const login = s.login || {};
    let pw = '';
    if (login.saved_password) {
      try {
        const key = Buffer.from('Punto8-local-login');
        const b64 = String(login.saved_password).replaceAll('-', '+').replaceAll('_', '/');
        const padded = b64 + '='.repeat((4 - (b64.length % 4)) % 4);
        const raw = Buffer.from(padded, 'base64');
        pw = Buffer.from([...raw].map((b, i) => b ^ key[i % key.length])).toString('utf-8');
      } catch { pw = ''; }
    }
    return { remember: !!login.remember, username: login.saved_username || '', password: pw };
  });

  ipcMain.handle('store:listProducts', (_e, term: string) => wrap(() => store.listProducts(term || '')));
  ipcMain.handle('store:listProductsAll', () => wrap(() => store.listProducts('', true)));
  ipcMain.handle('store:getProduct', (_e, id: number) => wrap(() => store.getProduct(id)));
  ipcMain.handle('store:saveProduct', (_e, data: any, id: number | null) => wrap(() => { store.saveProduct(data, id, userOrThrow()); return true; }));
  ipcMain.handle('store:deleteProduct', (_e, id: number) => wrap(() => { store.deleteProduct(id, userOrThrow()); return true; }));

  ipcMain.handle('store:listContacts', (_e, table: string) => wrap(() => store.listContacts(table)));
  ipcMain.handle('store:saveContact', (_e, table: string, data: any, id: number | null) => wrap(() => { store.saveContact(table, data, id, userOrThrow()); return true; }));
  ipcMain.handle('store:deleteContact', (_e, table: string, id: number) => wrap(() => { store.deleteContact(table, id, userOrThrow()); return true; }));

  ipcMain.handle('store:checkout', (_e, cart: any[], opts: any) => wrap(() => store.checkout(cart, { ...opts, user: userOrThrow() })));
  ipcMain.handle('store:listSales', (_e, limit: number) => wrap(() => store.listSales(limit || 200)));
  ipcMain.handle('store:saleDetail', (_e, id: number) => wrap(() => store.saleDetail(id)));
  ipcMain.handle('store:cancelSale', (_e, id: number, reason: string) => wrap(() => { store.cancelSale(id, reason, userOrThrow()); return true; }));
  ipcMain.handle('store:stockMove', (_e, pid: number, qty: number, kind: string, notes: string) => wrap(() => { store.stockMove(pid, qty, kind, notes, userOrThrow()); return true; }));
  ipcMain.handle('store:addStock', (_e, pid: number, qty: number, expiry: string, notes: string) => wrap(() => store.addStock(pid, qty, expiry, notes, userOrThrow())));
  ipcMain.handle('store:expiryAlerts', (_e, days: number) => wrap(() => store.expiryAlerts(days || 30)));
  ipcMain.handle('store:listMovements', (_e, limit: number) => wrap(() => store.listMovements(limit || 500)));
  ipcMain.handle('store:purchase', (_e, supplier: any, ref: string, pid: number, qty: number, cost: number, expiry: string) => wrap(() => { store.purchase(supplier, ref, pid, qty, cost, userOrThrow(), expiry); return true; }));
  ipcMain.handle('store:listPurchases', (_e, limit: number) => wrap(() => store.listPurchases(limit || 300)));
  ipcMain.handle('store:purchaseSuggestions', (_e, limit: number) => wrap(() => store.purchaseSuggestions(limit || 200)));

  ipcMain.handle('store:openCash', (_e, amount: number) => wrap(() => store.openCash(amount, userOrThrow())));
  ipcMain.handle('store:cashMove', (_e, kind: string, amount: number, desc: string) => wrap(() => { store.cashMove(kind, amount, desc, userOrThrow()); return true; }));
  ipcMain.handle('store:cashSummary', () => wrap(() => store.cashSummary()));
  ipcMain.handle('store:closeCash', (_e, counted: number) => wrap(() => store.closeCash(counted, userOrThrow())));
  ipcMain.handle('store:listCashMovements', (_e, sessionId: number) => wrap(() => store.listCashMovements(sessionId)));

  ipcMain.handle('store:dashboard', () => wrap(() => store.dashboardMetrics()));
  ipcMain.handle('store:salesByDay', (_e, limit: number) => wrap(() => store.salesByDay(limit || 30)));
  ipcMain.handle('store:raw', (_e, q: string, args: any[]) => wrap(() => store.rawRows(q, args || [])));
  ipcMain.handle('store:backup', (_e, suffix: string) => wrap(() => { const p = store.backup(suffix || 'manual'); store.audit('Respaldo manual', p, userOrThrow()); return p; }));
  ipcMain.handle('store:exportCsv', (_e, filePath: string) => wrap(() => store.exportSalesCsv(filePath)));
  ipcMain.handle('store:restoreBackup', (_e, srcPath: string) => wrap(() => {
    if (!srcPath || !fs.existsSync(srcPath)) throw new Error('No se encontró el archivo de respaldo.');
    userOrThrow();
    const pre = store.backup('antes_de_restaurar');
    auth.logout();
    // Se cierra la base antes de reemplazar el archivo para no dañarlo.
    db.close();
    fs.copyFileSync(srcPath, dbPath());
    db = new DB(dbPath());
    auth = new AuthService(db);
    store = new StoreService(db);
    return pre;
  }));
  ipcMain.handle('store:demoCounts', () => wrap(() => store.demoCounts()));
  ipcMain.handle('store:seedDemo', () => wrap(() => store.seedDemoData(userOrThrow())));
  ipcMain.handle('store:clearDemo', () => wrap(() => store.clearDemoData(userOrThrow())));
  ipcMain.handle('store:resetBusiness', () => wrap(() => store.resetBusinessData(userOrThrow())));

  ipcMain.handle('users:list', () => wrap(() => auth.listUsers()));
  ipcMain.handle('users:create', (_e, data: any) => wrap(() => { auth.createUser({ ...data, actor: userOrThrow() }); return true; }));
  ipcMain.handle('users:update', (_e, id: number, data: any) => wrap(() => { auth.updateUser(id, { ...data, actor: userOrThrow() }); return true; }));
  ipcMain.handle('users:setPassword', (_e, id: number, pw: string) => wrap(() => { auth.setPassword(id, pw, userOrThrow()); return true; }));
  ipcMain.handle('users:delete', (_e, id: number) => wrap(() => { auth.deleteUser(id, userOrThrow()); return true; }));

  ipcMain.handle('security:masterState', () => {
    const s = loadSettings();
    return { initialized: !!s.security?.master_key_initialized, hash: s.security?.master_key_hash || '' };
  });
  ipcMain.handle('security:initMaster', (_e, key: string) => wrap(() => {
    if (!key || key.length < 4) throw new Error('La clave debe tener al menos 4 caracteres.');
    const s = loadSettings();
    s.security = { ...s.security, master_key_hash: hashMasterKey(key), master_key_initialized: true };
    saveSettings(s);
    store.audit('Clave maestra configurada', 'Inicialización', userOrThrow());
    return true;
  }));
  ipcMain.handle('security:verifyMaster', (_e, key: string) => {
    masterLimiter.check();
    const s = loadSettings();
    const ok = verifyMasterKey(key, s.security?.master_key_hash || '');
    if (!ok) {
      const d = masterLimiter.fail();
      store.audit('Panel secreto - clave incorrecta', 'Intento fallido', auth.currentUser);
      throw new Error(`Clave maestra incorrecta.\n\nEspera ${d} segundo(s) antes de intentarlo otra vez.`);
    }
    masterLimiter.reset();
    store.audit('Panel secreto abierto', 'Acceso autorizado', auth.currentUser);
    return true;
  });
  ipcMain.handle('security:changeMaster', (_e, current: string, next: string) => wrap(() => {
    const s = loadSettings();
    if (!verifyMasterKey(current, s.security?.master_key_hash || '')) throw new Error('La clave actual es incorrecta.');
    if (!next || next.length < 4) throw new Error('Verifica la nueva clave (mínimo 4 caracteres).');
    s.security = { ...s.security, master_key_hash: hashMasterKey(next), master_key_initialized: true };
    saveSettings(s);
    store.audit('Clave maestra cambiada', 'Cambio autorizado', userOrThrow());
    return true;
  }));

  ipcMain.handle('printer:list', () => wrap(() => listPrinters()));
  ipcMain.handle('printer:openDrawer', () => wrap(() => {
    const pr = loadSettings().printer || {};
    const r = sendEscposWin32(String(pr.name || ''), openDrawerBytes());
    return r.ok ? { ok: true, msg: 'Cajón abierto.' } : { ok: false, msg: r.msg };
  }));
  ipcMain.handle('printer:print', async (_e, payload: { text: string; settings?: any }) => {
    const s = payload.settings || loadSettings();
    const pr = s.printer || {};
        const mode = String(pr.mode || 'gdi').toLowerCase();
    const logoPathRaw = String(s?.business?.logo_path || s?.ticket?.logo_path || '').trim();
    const hasLogo = !!logoPathRaw && fs.existsSync(logoPathRaw);
    // Si hay logotipo, se usa ESC/POS con imagen raster (más fiable en impresoras térmicas).
    if (hasLogo) {
      const data = buildEscposBytes(payload.text, s, logoPathRaw);
      const r = sendEscposWin32(pr.name || '', data);
      if (r.ok) return r;
    }
    if (mode === 'escpos') {
      const data = buildEscposBytes(payload.text, s, logoPathRaw);
      return sendEscposWin32(pr.name || '', data);
    }
        // GDI: se imprime sin diálogo en la impresora elegida, con hoja del ancho del ticket.
    const printLogo = pr.print_logo !== false || !!logoPathRaw;
    let logoPath = printLogo ? logoPathRaw : '';
    // Convertir el logotipo a PNG para que GDI+ lo pueda dibujar (webp/otros formatos no son soportados por System.Drawing).
    if (logoPath && fs.existsSync(logoPath)) {
      try {
        const img = nativeImage.createFromPath(logoPath);
        if (!img.isEmpty()) {
          const pngPath = path.join(os.tmpdir(), `punto8-logo-${Date.now()}.png`);
          fs.writeFileSync(pngPath, img.toPNG());
          logoPath = pngPath;
        }
      } catch { /* se intenta con la ruta original */ }
    }
    const res = printTicketGdiWin32(String(pr.name || ''), payload.text, paperWidthMm(s), Number(pr.font_size || 14), Number(pr.margin_mm ?? 2), logoPath);
    if (logoPath && !fs.existsSync(logoPath)) {
      return { ok: res.ok, msg: `${res.msg} (Logo no incluido: archivo no encontrado)` };
    }
    return res;
  });
  ipcMain.handle('ticket:build', (_e, payload: any) => wrap(() => buildTicketText(payload)));
}

// Modo portable: todos los datos (incluyendo los internos de Electron) se guardan en la carpeta del ejecutable.
if (process.env.PORTABLE_EXECUTABLE_DIR) {
  const portableData = dataDir();
  app.setPath('userData', portableData);
  app.setPath('sessionData', portableData);
  app.setPath('logs', portableData);
}

app.whenReady().then(() => {
  db = new DB(dbPath());
  auth = new AuthService(db);
  store = new StoreService(db);
  checkHwid();
  registerIpc();
  createWindow();
  app.on('activate', () => { if (BrowserWindow.getAllWindows().length === 0) createWindow(); });
});

app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') app.quit();
});
