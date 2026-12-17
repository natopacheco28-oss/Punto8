export function money(v: any): string {
  const n = Number(v || 0);
  return `$ ${n.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}
export function num(v: any): string {
  const n = Number(v || 0);
  return Number.isInteger(n) ? String(n) : String(n);
}
// Caducidad guardada como AAAA-MM-DD; se muestra como DD/MM/AAAA. Vacío si no es fecha.
export function fmtDateEs(v: any): string {
  const s = String(v || '').trim();
  return /^\d{4}-\d{2}-\d{2}$/.test(s) ? s.split('-').reverse().join('/') : '';
}

const DAYS_ES = ['Lun', 'Mar', 'Mié', 'Jue', 'Vie', 'Sáb', 'Dom'];
const MONTHS_ES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'];

export function parseDt(value: any): Date | null {
  if (value instanceof Date) return value;
  const s = String(value || '').trim();
  if (!s) return null;
  const d = new Date(s);
  return isNaN(d.getTime()) ? null : d;
}
function fmt12h(d: Date, withSeconds = false): string {
  const suffix = d.getHours() < 12 ? 'a. m.' : 'p. m.';
  let h = d.getHours() % 12;
  if (h === 0) h = 12;
  const hh = String(h).padStart(2, '0');
  const mm = String(d.getMinutes()).padStart(2, '0');
  return withSeconds ? `${hh}:${mm}:${String(d.getSeconds()).padStart(2, '0')} ${suffix}` : `${hh}:${mm} ${suffix}`;
}
export function formatClockEs(input?: Date): string {
  const d = input || new Date();
  const idx = (d.getDay() + 6) % 7;
  return `${DAYS_ES[idx]} ${String(d.getDate()).padStart(2, '0')} ${MONTHS_ES[d.getMonth()]} ${d.getFullYear()} · ${fmt12h(d, true)}`;
}
export function formatDatetimeEs(value: any, withSeconds = false): string {
  const d = parseDt(value);
  if (!d) return String(value || '');
  return `${String(d.getDate()).padStart(2, '0')}/${MONTHS_ES[d.getMonth()]}/${d.getFullYear()} ${fmt12h(d, withSeconds)}`;
}

const PALETTE = ['#F97316', '#2563EB', '#059669', '#7C3AED', '#DB2777', '#0891B2', '#D97706', '#65A30D'] as const;
export function categoryColor(cat: string): string {
  const c = (cat || 'General').trim();
  let h = 0;
  for (let i = 0; i < c.length; i++) h = (h * 31 + c.charCodeAt(i)) >>> 0;
  return PALETTE[h % PALETTE.length];
}
