const DAYS_ES = ['Lun', 'Mar', 'Mié', 'Jue', 'Vie', 'Sáb', 'Dom'];
const MONTHS_ES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'];

export function parseDt(value: any): Date | null {
  if (value instanceof Date) return value;
  const s = String(value || '').trim();
  if (!s) return null;
  const d = new Date(s);
  if (!isNaN(d.getTime())) return d;
  return null;
}

function fmt12h(d: Date, withSeconds = false): string {
  const suffix = d.getHours() < 12 ? 'a. m.' : 'p. m.';
  let h = d.getHours() % 12;
  if (h === 0) h = 12;
  const hh = String(h).padStart(2, '0');
  const mm = String(d.getMinutes()).padStart(2, '0');
  if (withSeconds) return `${hh}:${mm}:${String(d.getSeconds()).padStart(2, '0')} ${suffix}`;
  return `${hh}:${mm} ${suffix}`;
}

export function formatClockEs(input?: Date): string {
  const d = input || new Date();
  const idx = (d.getDay() + 6) % 7; // Lun=0
  return `${DAYS_ES[idx]} ${String(d.getDate()).padStart(2, '0')} ${MONTHS_ES[d.getMonth()]} ${d.getFullYear()} · ${fmt12h(d, true)}`;
}

export function formatDatetimeEs(value: any, withSeconds = false): string {
  const d = parseDt(value);
  if (!d) return String(value || '');
  return `${String(d.getDate()).padStart(2, '0')}/${MONTHS_ES[d.getMonth()]}/${d.getFullYear()} ${fmt12h(d, withSeconds)}`;
}
