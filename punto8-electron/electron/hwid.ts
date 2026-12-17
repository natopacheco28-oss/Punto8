import crypto from 'crypto';
import os from 'os';
import { execFileSync } from 'child_process';

function run(args: string[]): string {
  try {
    const out = execFileSync('powershell', args, {
      encoding: 'utf-8', timeout: 8000, windowsHide: true,
    });
    return String(out || '').trim();
  } catch { return ''; }
}

function windowsMachineGuid(): string {
  const ps = "(Get-ItemProperty -Path 'HKLM:\\SOFTWARE\\Microsoft\\Cryptography' -Name MachineGuid -ErrorAction SilentlyContinue).MachineGuid";
  return run(['-NoProfile', '-Command', ps]);
}

function windowsUuid(): string {
  const ps = '(Get-CimInstance -Class Win32_ComputerSystemProduct -ErrorAction SilentlyContinue).UUID';
  return run(['-NoProfile', '-Command', ps]);
}

// Formato estable del identificador de plataforma en Windows 10/11:
// devuelve "Windows-10-<release>-SP0".
function platformId(): string {
  if (process.platform !== 'win32') return `${process.platform}-${os.release()}`;
  return `Windows-10-${os.release()}-SP0`;
}

function machineId(): string {
  const arch = os.arch();
  const map: Record<string, string> = { x64: 'AMD64', arm64: 'ARM64', ia32: 'x86' };
  return map[arch] || arch;
}

export function computeHwid(): string {
  const isWin = process.platform === 'win32';
  const machineGuid = isWin ? windowsMachineGuid() : '';
  const productUuid = isWin ? windowsUuid() : '';
  const machine = machineId();
  const platform = platformId();
  let stable = [machineGuid, productUuid, machine, platform].map(v => String(v || '')).join('|');
  if (!stable.replaceAll('|', '')) stable = 'unknown';
  return crypto.createHash('sha256').update(stable, 'utf-8').digest('hex');
}

export function hwidMatches(stored: string, current: string | null = null): boolean {
  if (!stored) return false;
  return stored === (current || computeHwid());
}
