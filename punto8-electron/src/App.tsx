import React, { useCallback, useEffect, useState } from 'react';
import {
  LayoutDashboard, ShoppingCart, Package, Boxes, Truck, HandCoins, BarChart3, Settings, LogOut, Lock,
} from 'lucide-react';
import { invoke } from './api';
import { formatClockEs } from './lib';
import Login from './pages/Login';
import PosPage from './pages/Pos';
import ProductsPage from './pages/Products';
import { DashboardPage, InventoryPage, PurchasesPage, SuppliersPage, CashPage, ReportsPage } from './pages/Others';
import SettingsPage from './pages/SettingsPage';
import { MasterKeyPrompt, SecretPanel, UserAdmin } from './pages/SecretPanels';

type PageKey = 'dashboard' | 'pos' | 'products' | 'inventory' | 'purchases' | 'suppliers' | 'cash' | 'reports' | 'settings';

const NAV: Array<{ key: PageKey; label: string; icon: any; sub: string }> = [
  { key: 'dashboard', label: 'Resumen', icon: LayoutDashboard, sub: 'Indicadores comerciales y alertas de operación' },
  { key: 'pos', label: 'Punto de venta', icon: ShoppingCart, sub: 'Busca productos, arma la venta actual y cobra con rapidez' },
  { key: 'products', label: 'Productos', icon: Package, sub: 'Catálogo de productos del negocio' },
  { key: 'inventory', label: 'Inventario', icon: Boxes, sub: 'Movimientos de entradas y salidas' },
  { key: 'purchases', label: 'Compras', icon: Truck, sub: 'Recepción de mercancía y proveedores' },
  { key: 'suppliers', label: 'Proveedores', icon: HandCoins, sub: 'Contactos de proveedores' },
  { key: 'cash', label: 'Caja', icon: Lock, sub: 'Apertura, movimientos y corte de caja' },
  { key: 'reports', label: 'Reportes', icon: BarChart3, sub: 'Ventas, exportación y cancelaciones' },
  { key: 'settings', label: 'Configuración', icon: Settings, sub: 'Negocio, ticket, impresora, impuestos y respaldos' },
];

function roleLabel(role: string) {
  return ({ developer: 'Administrador', admin: 'Administrador', cashier: 'Cajero' } as any)[role] || role;
}

export default function App() {
  const [user, setUser] = useState<any>(null);
  const [page, setPage] = useState<PageKey>('dashboard');
  const [settings, setSettings] = useState<any>(null);
  const [clock, setClock] = useState(formatClockEs());
  const [editMode, setEditMode] = useState(false);
  const [refreshToken, setRefreshToken] = useState(0);
  const [checkoutSignal, setCheckoutSignal] = useState(0);
  const [masterState, setMasterState] = useState<any>(null); // null=cargando, {mode:'init'|'enter'} o false=cerrado
  const [secretOpen, setSecretOpen] = useState(false);
  const [usersOpen, setUsersOpen] = useState(false);
  const [configLogo, setConfigLogo] = useState('');

  const loadSettings = useCallback(async () => {
    try {
      const s = await invoke('settings:get');
      setSettings(s);
      const lp = s?.business?.logo_path || '';
      setConfigLogo(lp ? `file:///${String(lp).replaceAll('\\', '/')}` : '');
    } catch { /* noop */ }
  }, []);

  useEffect(() => {
    const t = window.setInterval(() => setClock(formatClockEs()), 1000);
    return () => window.clearInterval(t);
  }, []);

  useEffect(() => { if (user) loadSettings(); }, [user, loadSettings]);

  const isSystemUser = !!user && (user.is_system || user.role === 'developer');

  const openUserAdmin = useCallback(() => {
    if (!isSystemUser) { window.alert('Esta función no está disponible.'); return; }
    setUsersOpen(true);
  }, [isSystemUser]);

  const askMaster = useCallback(async () => {
    if (!isSystemUser) { window.alert('Esta función no está disponible.'); return; }
    try {
      const st = await invoke('security:masterState');
      setMasterState({ mode: st?.initialized ? 'enter' : 'init' });
    } catch { setMasterState({ mode: 'enter' }); }
  }, [isSystemUser]);

  useEffect(() => {
    if (!user) return;
    const onKey = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement)?.tagName;
      const typing = tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT';
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'm') { e.preventDefault(); openUserAdmin(); }
      else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'p') { e.preventDefault(); askMaster(); }
      else if (e.key === 'F10' && !typing) { e.preventDefault(); setPage('pos'); setCheckoutSignal(n => n + 1); }
      else if (e.key === 'F5' && !typing) { e.preventDefault(); loadSettings(); setRefreshToken(n => n + 1); }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [user, openUserAdmin, askMaster, loadSettings]);

  async function logout() {
    if (!window.confirm('¿Deseas cerrar sesión?')) return;
    try { await invoke('auth:logout'); } catch { /* noop */ }
    setUser(null);
    setPage('dashboard');
    setEditMode(false);
  }

  if (!user) {
    return <Login onLogin={(u) => setUser(u)} />;
  }

  const current = NAV.find(n => n.key === page)!;

  return (
    <div className="flex h-full">
      {/* Sidebar */}
      <aside className="flex w-[244px] shrink-0 flex-col bg-gradient-to-b from-[#0F1E33] to-[#1B3357] p-4 text-white max-[1100px]:w-[200px]">
        <div className="mb-4 flex flex-col items-center text-center">
          {configLogo ? (
            <img src={configLogo} alt="Punto8" className="mb-2 max-h-[86px] max-w-[160px] rounded-xl object-contain" onError={(e: any) => { e.currentTarget.style.display = 'none'; }} />
          ) : (
            <img src="./assets/punto8-logo.webp" alt="Punto8" className="mb-2 max-h-[86px] max-w-[160px] rounded-xl object-contain"
              onError={(e: any) => { e.currentTarget.outerHTML = '<div style="display:flex;height:64px;width:64px;align-items:center;justify-content:center;border-radius:16px;background:#F97316;color:white;font-weight:900;font-size:22px">P8</div>'; }} />
          )}
          <div className="text-[25px] font-black tracking-[2px]">PUNTO8</div>
          <div className="text-[10px] font-extrabold tracking-[2.5px] text-[#FDBA74]">SISTEMA PUNTO DE VENTA</div>
        </div>

        <nav className="flex flex-col gap-1.5">
          {NAV.map(item => {
            const Icon = item.icon;
            const active = page === item.key;
            return (
              <button key={item.key} onClick={() => setPage(item.key)}
                className={`btn-press flex min-h-[44px] items-center gap-3 rounded-xl px-3.5 py-2.5 text-left text-sm font-bold cursor-pointer ${active ? 'bg-gradient-to-r from-[#F97316] to-[#EA580C] pl-4 text-white shadow-lg' : 'text-[#CBD5E1] hover:bg-[#22365C] hover:text-white'}`}>
                <Icon size={18} className="shrink-0" />
                <span className="truncate">{item.label}</span>
              </button>
            );
          })}
        </nav>

        <div className="flex-1" />

        <div className="mb-2 rounded-xl border border-[#2E4A7A] bg-[#1B3052] px-3 py-2.5 text-center">
          <div className="truncate text-[13px] font-extrabold text-[#F1F5F9]">{user.display_name || user.username}</div>
          <div className="text-xs font-semibold text-[#CBD5E1]">{roleLabel(user.role)}</div>
        </div>
        <button onClick={logout}
          className="btn-press flex min-h-[42px] items-center gap-3 rounded-xl px-3.5 py-2 text-left text-sm font-bold text-[#CBD5E1] cursor-pointer hover:bg-[#22365C] hover:text-white">
          <LogOut size={18} /> Cerrar sesión
        </button>
      </aside>

      {/* Main */}
      <main className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center gap-3 border-b border-[#DCE5F0] bg-white px-4 py-2">
          <div className="min-w-0">
            <h1 className="truncate text-[25px] leading-tight font-black text-[#0F1E33]">{current.label}</h1>
            <p className="truncate text-[13px] font-semibold text-[#64748B]">{current.sub}</p>
          </div>
          <span className="flex-1" />
          {editMode && (
            <span className="rounded-xl border border-[#F2D78A] bg-[#FFF7DB] px-3 py-2 text-[13px] font-extrabold text-[#9A6700]">Modo edición activo</span>
          )}
          <span className="rounded-full border border-[#DCE5F0] bg-[#F8FAFC] px-3.5 py-2 text-[13px] font-extrabold whitespace-nowrap text-[#0F1E33]">{clock}</span>
        </header>

        <section className="min-h-0 flex-1 overflow-hidden">
          {page === 'dashboard' && <DashboardPage refreshToken={refreshToken} settings={settings} />}
          {page === 'pos' && (
            <PosPage user={user} settings={settings} refreshToken={refreshToken}
              checkoutSignal={checkoutSignal}
              onSaleDone={() => { setRefreshToken(n => n + 1); loadSettings(); }} />
          )}
          {page === 'products' && <ProductsPage user={user} refreshToken={refreshToken} />}
          {page === 'inventory' && <InventoryPage user={user} refreshToken={refreshToken} />}
          {page === 'purchases' && <PurchasesPage user={user} refreshToken={refreshToken} />}
          {page === 'suppliers' && <SuppliersPage user={user} refreshToken={refreshToken} />}
          {page === 'cash' && <CashPage refreshToken={refreshToken} />}
          {page === 'reports' && <ReportsPage user={user} refreshToken={refreshToken} onChanged={() => setRefreshToken(n => n + 1)} />}
          {page === 'settings' && <SettingsPage onSettingsChanged={loadSettings} />}
        </section>
      </main>

      {masterState && (
        <MasterKeyPrompt
          mode={masterState.mode}
          onClose={() => setMasterState(null)}
          onOk={() => { setMasterState(null); setSecretOpen(true); }}
        />
      )}
      {secretOpen && (
        <SecretPanel
          user={user}
          editMode={editMode}
          onToggleEdit={() => { setEditMode(v => !v); invoke('store:raw', "INSERT INTO audit_log(created_at,user_id,username,action,detail) VALUES(datetime('now','localtime'),?,?,?,?)", [user.id, user.username, 'Modo edición', editMode ? 'Desactivado' : 'Activado']).catch(() => {}); }}
          onClose={() => setSecretOpen(false)}
          onOpenUsers={() => setUsersOpen(true)}
          onResetDone={() => { setRefreshToken(n => n + 1); loadSettings(); }}
        />
      )}
      {usersOpen && <UserAdmin onClose={() => setUsersOpen(false)} />}
    </div>
  );
}
