import fs from 'fs';
import { configPath } from './paths';

export type Settings = any;

export const DEFAULTS: any = {
  business: {
    name: 'Punto8', slogan: '', address: '', phone: '', whatsapp: '', email: '',
    rfc: '', tax_regime: '', currency: 'MXN', thank_you: '¡Gracias por su compra!',
    ticket_footer: '', logo_path: '',
  },
  printer: {
    name: '', mode: 'gdi', paper_width_mm: 58, margin_mm: 2, font_size: 14,
    print_logo: true, auto_print: true, open_cash_drawer: false,
  },
  tax: { enabled: false, rate: 0, included_in_price: true },
  notifications: { low_stock: true, expiry: true },
  security: { hwid: '', master_key_hash: '', master_key_initialized: false, last_hwid_check: '' },
  app: { db_version: 0, installed_at: '' },
  login: { remember: false, saved_username: '', saved_password: '' },
};

function merge(defaults: any, data: any): any {
  const out: any = JSON.parse(JSON.stringify(defaults));
  for (const [k, v] of Object.entries(data || {})) {
    if (v && typeof v === 'object' && !Array.isArray(v) && out[k] && typeof out[k] === 'object') {
      out[k] = merge(out[k], v);
    } else {
      out[k] = v;
    }
  }
  return out;
}

export function loadSettings(): Settings {
  const p = configPath();
  let data: any = {};
  if (fs.existsSync(p)) {
    try { data = JSON.parse(fs.readFileSync(p, 'utf-8')); } catch { data = {}; }
  }
  const merged = merge(DEFAULTS, data);
  if (JSON.stringify(merged) !== JSON.stringify(data)) saveSettings(merged);
  return merged;
}

export function saveSettings(data: Settings): void {
  fs.writeFileSync(configPath(), JSON.stringify(data, null, 2), 'utf-8');
}

export function updateSettings(patch: any): Settings {
  const data = merge(loadSettings(), patch);
  saveSettings(data);
  return data;
}
