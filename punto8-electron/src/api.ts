declare global {
  interface Window { punto8: any; }
}

export async function invoke<T = any>(channel: string, ...args: any[]): Promise<T> {
  try {
    return await window.punto8.invoke(channel, ...args);
  } catch (e: any) {
    const msg = String(e?.message || e || 'Error');
    // Electron antepone "Error invoking remote method 'x': Error: ..."
    const m = msg.split(': Error: ').pop() || msg;
    throw new Error(m.split('\n').slice(-1)[0] && m.includes('Error:') ? m.replace(/^.*?: Error: /, '') : m);
  }
}

export const api = {
  invoke,
  dbPath: () => window.punto8.dbPath(),
  dataDir: () => window.punto8.dataDir(),
  pickImage: () => window.punto8.pickImage(),
  pickBackup: () => window.punto8.pickBackup(),
  saveCsv: () => window.punto8.saveCsv(),
  openFolder: (p: string) => window.punto8.openFolder(p),
  loadPrinters: () => window.punto8.loadPrinters(),
  printTicket: (payload: any) => window.punto8.printTicket(payload),
};
