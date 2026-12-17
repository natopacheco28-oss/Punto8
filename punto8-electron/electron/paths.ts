import os from 'os';
import path from 'path';
import fs from 'fs';

export const APP_NAME = 'Punto8';

export function isPortable(): boolean {
  return !!process.env.PORTABLE_EXECUTABLE_DIR;
}

export function dataDir(): string {
  let root: string;
  if (process.env.PORTABLE_EXECUTABLE_DIR) {
    root = process.env.PORTABLE_EXECUTABLE_DIR;
  } else {
    root = process.env.LOCALAPPDATA || path.join(os.homedir(), '.local', 'share');
    root = path.join(root, APP_NAME);
  }
  fs.mkdirSync(root, { recursive: true });
  return root;
}

export function dbPath(): string { return path.join(dataDir(), 'punto8.db'); }
export function configPath(): string { return path.join(dataDir(), 'config.json'); }
export function backupsDir(): string {
  const dir = path.join(dataDir(), 'backups');
  fs.mkdirSync(dir, { recursive: true });
  return dir;
}
export function userLogoPath(): string { return path.join(dataDir(), 'business_logo.png'); }
