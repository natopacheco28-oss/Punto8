import { contextBridge, ipcRenderer } from 'electron';

const api = {
  invoke: (channel: string, ...args: any[]) => ipcRenderer.invoke(channel, ...args),
  dbPath: () => ipcRenderer.invoke('app:dbPath'),
  dataDir: () => ipcRenderer.invoke('app:dataDir'),
  pickImage: () => ipcRenderer.invoke('dialog:image'),
  pickBackup: () => ipcRenderer.invoke('dialog:backup'),
  saveCsv: () => ipcRenderer.invoke('dialog:saveCsv'),
  openFolder: (p: string) => ipcRenderer.invoke('app:openFolder', p),
  loadPrinters: () => ipcRenderer.invoke('printer:list'),
  printTicket: (payload: any) => ipcRenderer.invoke('printer:print', payload),
};

contextBridge.exposeInMainWorld('punto8', api);
export type Punto8Api = typeof api;
