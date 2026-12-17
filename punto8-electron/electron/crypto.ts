import crypto from 'crypto';
import bcrypt from 'bcryptjs';

export const PBKDF_ITERATIONS = 200_000;

export function nowIso(): string {
  const d = new Date();
  const pad = (n: number) => String(n).padStart(2, '0');
  const tzMin = -d.getTimezoneOffset();
  const sign = tzMin >= 0 ? '+' : '-';
  const abs = Math.abs(tzMin);
  const off = `${sign}${pad(Math.floor(abs / 60))}:${pad(abs % 60)}`;
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}${off}`;
}

export function hashPassword(password: string): string {
  if (!password) throw new Error('La contraseña es obligatoria.');
  return bcrypt.hashSync(password, 12);
}

export function verifyPassword(password: string, hashed: string): boolean {
  if (!hashed) return false;
  try { return bcrypt.compareSync(password || '', hashed); } catch { return false; }
}

export function hashMasterKey(key: string): string {
  if (!key) throw new Error('La clave maestra es obligatoria.');
  const salt = crypto.randomBytes(16);
  const dk = crypto.pbkdf2Sync(key, salt, PBKDF_ITERATIONS, 32, 'sha256');
  return `pbkdf2_sha256$${PBKDF_ITERATIONS}$${salt.toString('hex')}$${dk.toString('hex')}`;
}

export function verifyMasterKey(key: string, stored: string): boolean {
  try {
    const [algo, itersStr, saltHex, hashHex] = String(stored || '').split('$');
    if (algo !== 'pbkdf2_sha256') return false;
    const dk = crypto.pbkdf2Sync(key || '', Buffer.from(saltHex, 'hex'), parseInt(itersStr, 10), 32, 'sha256');
    const a = Buffer.from(dk.toString('hex'));
    const b = Buffer.from(hashHex);
    return a.length === b.length && crypto.timingSafeEqual(a, b);
  } catch { return false; }
}

export class RateLimiter {
  failures = 0;
  nextAllowed = 0;
  check(): void {
    const remaining = this.nextAllowed - Date.now() / 1000;
    if (remaining > 0) throw new Error(`Espera ${Math.floor(remaining) + 1} segundos antes de intentar de nuevo.`);
  }
  fail(): number {
    this.failures += 1;
    const delay = Math.min(60, 2 ** Math.min(this.failures - 1, 6));
    this.nextAllowed = Date.now() / 1000 + delay;
    return delay;
  }
  reset(): void { this.failures = 0; this.nextAllowed = 0; }
}
