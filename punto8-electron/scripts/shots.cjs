// Genera capturas de la app en una copia temporal de los datos (no toca los datos reales).
const path = require('path');
const fs = require('fs');
const os = require('os');

const src = process.env.P8_SRC;
const outDir = path.join(__dirname, '..', 'docs', 'capturas');
fs.mkdirSync(outDir, { recursive: true });

const tmpRoot = fs.mkdtempSync(path.join(os.tmpdir(), 'p8shots-'));
if (src) fs.cpSync(src, path.join(tmpRoot, 'Punto8'), { recursive: true });
process.env.LOCALAPPDATA = tmpRoot;

const { app, BrowserWindow } = require('electron');
app.disableHardwareAcceleration();
require(path.join(__dirname, '..', 'dist-main', 'main.js'));

const sleep = (ms) => new Promise(r => setTimeout(r, ms));

let done = false;
async function shots() {
  await sleep(2500);
  const win = BrowserWindow.getAllWindows()[0];
  if (!win) throw new Error('No hay ventana');
  win.setContentSize(1440, 900);
  await sleep(800);

  async function save(name) {
    const img = await win.webContents.capturePage();
    fs.writeFileSync(path.join(outDir, name), img.toPNG());
    console.log('OK', name);
  }
  async function js(code) { return win.webContents.executeJavaScript(code, true); }

  await save('01-login.png');

  // Inicia sesión llenando el formulario como un usuario real.
  await js(`(() => {
    const setVal = (el, v) => {
      const d = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value');
      d.set.call(el, v);
      el.dispatchEvent(new Event('input', { bubbles: true }));
    };
    const inputs = [...document.querySelectorAll('form input')];
    if (inputs[0]) setVal(inputs[0], 'nato');
    if (inputs[1]) setVal(inputs[1], '1208');
    const btn = document.querySelector('form button[type=submit]');
    if (btn) btn.click();
    return !!btn;
  })()`);
  await sleep(3000);

  // Datos de ejemplo solo en la copia temporal.
  await win.webContents.executeJavaScript(`window.punto8.invoke('store:seedDemo').then(r => JSON.stringify(r.after || {})).catch(e => String(e))`, true)
    .then((r) => console.log('DEMO', r));
  await sleep(2500);

  // Caducidades de ejemplo (solo en la copia temporal).
  await js(`(async () => {
    const plan = [['DEMO-001','2026-12-20'],['DEMO-002','2027-01-04'],['DEMO-003','2026-12-05']];
    for (const [sku, exp] of plan) {
      const list = await window.punto8.invoke('store:listProducts', sku);
      const p = (list || []).find(x => x.sku === sku);
      if (p) await window.punto8.invoke('store:addStock', p.id, 1, exp, 'Lote de ejemplo');
    }
    return 'ok';
  })()`);
  await sleep(1500);

  const nav = async (label) => {
    await js(`(() => {
      const b = [...document.querySelectorAll('nav button')].find(x => x.textContent.trim() === ${JSON.stringify(label)});
      if (b) b.click();
      return !!b;
    })()`);
    await sleep(1800);
  };

  await nav('Productos');
  await nav('Resumen');   await save('02-resumen.png');
  await nav('Punto de venta'); await save('03-punto-de-venta.png');
  await nav('Productos'); await save('04-productos.png');

  // Modal de stock por código de barras (función nueva).
  await js(`(() => {
    const b = [...document.querySelectorAll('button')].find(x => x.textContent.trim().includes('Stock por código'));
    if (b) b.click();
    return !!b;
  })()`);
  await sleep(1200);
  await save('05-stock-codigo-barras.png');
  await js(`(() => { const b = [...document.querySelectorAll('button')].find(x => x.textContent.trim() === 'Cancelar'); if (b) b.click(); return true; })()`);
  await sleep(600);

  await nav('Productos');
  await js(`(() => { const r = document.querySelectorAll('tbody tr')[0]; if (r) { r.click(); } return !!r; })()`);
  await sleep(400);
  await js(`(() => { const b = [...document.querySelectorAll('button')].find(x => x.textContent.trim() === 'Editar'); if (b) b.click(); return !!b; })()`);
  await sleep(900);
  await save('11-producto-editar.png');
  await js(`(() => { const b = [...document.querySelectorAll('button')].find(x => x.textContent.trim() === 'Cancelar'); if (b) b.click(); return true; })()`);
  await sleep(500);

  await nav('Inventario');  await save('06-inventario.png');
  await js(`(() => { const b = [...document.querySelectorAll('button')].find(x => x.textContent.trim() === 'Registrar movimiento'); if (b) b.click(); return !!b; })()`);
  await sleep(900);
  await save('12-movimiento-inventario.png');
  await js(`(() => { const b = [...document.querySelectorAll('button')].find(x => x.textContent.trim() === 'Cancelar'); if (b) b.click(); return true; })()`);
  await sleep(500);
  await nav('Compras');     await save('07-compras.png');
  await nav('Caja');        await save('08-caja.png');
  await nav('Reportes');    await save('09-reportes.png');
  await nav('Configuración'); await save('10-configuracion.png');

  console.log('LISTO');
  done = true;
  app.quit();
}

app.whenReady().then(() => {
  shots().catch((e) => { console.error('FALLO', e && e.message ? e.message : e); app.quit(); });
});

setTimeout(() => { if (!done) { console.error('TIEMPO AGOTADO'); app.quit(); } }, 120000);
