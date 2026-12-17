import React, { useCallback, useEffect, useState } from 'react';
import { Plus, Pencil, Trash2, Download, X, Search, Lock, Unlock } from 'lucide-react';
import { invoke } from '../api';
import { money, num, formatDatetimeEs, fmtDateEs } from '../lib';
import { Btn, Card, SectionTitle, KpiCard, Field, Modal, inputCls, BarChart, DonutChart } from '../components/ui';

function useLoad(fn: (nonce: number) => Promise<any>, deps: any[] = []) {
  const [data, setData] = useState<any>(null);
  const [nonce, setNonce] = useState(0);
  const reload = useCallback(() => setNonce(n => n + 1), []);
  useEffect(() => { let live = true; fn(nonce).then(d => { if (live) setData(d); }).catch(() => {}); return () => { live = false; }; }, [nonce, ...deps]); // eslint-disable-line
  return [data, reload] as const;
}

// Lista de compra sugerida para rellenar el stock de los productos bajos.
function SuggestionsModal({ onClose, onBuy }: any) {
  const [rows, setRows] = useState<any[] | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    invoke('store:purchaseSuggestions', 200).then(r => setRows(r || [])).catch(() => setRows([]));
  }, []);

  const list = rows || [];
  const total = list.reduce((s: number, r: any) => s + Number(r.est_cost || 0), 0);

  function listText() {
    const line = (s: string) => s.slice(0, 32);
    const out = ['LISTA DE COMPRA SUGERIDA', formatDatetimeEs(new Date().toISOString()).slice(0, 16), ''.padEnd(32, '-'), line('CANT PRODUCTO')];
    for (const r of list) out.push(line(`${num(r.suggested).padStart(4)} ${r.name}`));
    out.push(''.padEnd(32, '-'), line(`TOTAL APROX ${money(total)}`));
    return out.join('\n');
  }

  async function printList() {
    setBusy(true);
    try {
      const r = await invoke('printer:print', { text: listText() });
      if (r && !r.ok) window.alert(`No se pudo imprimir:\n${r.msg}`);
    } catch (e: any) { window.alert(String(e?.message || e)); }
    finally { setBusy(false); }
  }

  async function copyList() {
    const text = listText();
    try { await navigator.clipboard.writeText(text); }
    catch {
      const ta = document.createElement('textarea');
      ta.value = text; document.body.appendChild(ta); ta.select();
      document.execCommand('copy'); ta.remove();
    }
    window.alert('Lista copiada. Ya la puedes pegar en WhatsApp o correo.');
  }

  return (
    <Modal title="Sugerencias de compra" onClose={onClose} wide>
      <p className="mb-3 text-[13px] font-semibold text-[#64748B]">
        Productos con existencia en el mínimo o por debajo. La cantidad sugerida rellena al doble del mínimo.
      </p>
      {rows === null && <div className="py-6 text-center text-[13px] font-bold text-[#64748B]">Cargando...</div>}
      {rows !== null && list.length === 0 && (
        <div className="rounded-xl border border-[#BBF7D0] bg-[#F0FDF4] px-3 py-4 text-center text-[13px] font-bold text-[#15803D]">
          Ningún producto está por debajo del mínimo.
        </div>
      )}
      {list.length > 0 && (
        <div className="max-h-[46vh] overflow-auto rounded-xl border border-[#D7E2EF]">
          <table className="w-full border-collapse text-left text-[13px]">
            <thead className="sticky top-0"><tr className="bg-[#0F1E33]">{['SKU', 'Producto', 'Existencia', 'Mínimo', 'Sugerido', 'Costo aprox.', ''] .map((h, i) => <th key={i} className="px-2 py-2 text-[11px] font-extrabold tracking-wider text-white uppercase">{h}</th>)}</tr></thead>
            <tbody>
              {list.map((r: any) => (
                <tr key={r.id} className="border-b border-[#EDF2F7] bg-white">
                  <td className="px-2 py-2">{r.sku}</td>
                  <td className="max-w-[220px] truncate px-2 py-2 font-bold" title={r.name}>{r.name}</td>
                  <td className="px-2 py-2 text-right">{num(r.stock)}</td>
                  <td className="px-2 py-2 text-right">{num(r.min_stock)}</td>
                  <td className="px-2 py-2 text-right font-black text-[#B45309]">{num(r.suggested)} {r.unit}</td>
                  <td className="px-2 py-2 text-right">{money(r.est_cost)}</td>
                  <td className="px-2 py-2 text-right">{onBuy ? <Btn size="sm" variant="secondary" onClick={() => onBuy(r)}>Comprar</Btn> : null}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {list.length > 0 && (
        <div className="mt-3 flex items-center justify-between gap-2">
          <span className="text-[13px] font-black text-[#0F1E33]">Costo aproximado: {money(total)}</span>
          <span className="flex gap-2">
            <Btn variant="secondary" onClick={copyList}>Copiar lista</Btn>
            <Btn variant="secondary" disabled={busy} onClick={printList}>{busy ? 'Enviando...' : 'Imprimir lista'}</Btn>
          </span>
        </div>
      )}
      <div className="mt-4 flex justify-end"><Btn variant="secondary" onClick={onClose}>Cerrar</Btn></div>
    </Modal>
  );
}

export function DashboardPage({ refreshToken, settings }: any) {
  const lowStockOn = settings?.notifications?.low_stock !== false;
  const expiryOn = settings?.notifications?.expiry !== false;
  const [metrics, setMetrics] = useState<any>(null);
  const [salesDay, setSalesDay] = useState<any[]>([]);
  const [payments, setPayments] = useState<any[]>([]);
  const [low, setLow] = useState<any[]>([]);
  const [recent, setRecent] = useState<any[]>([]);
  const [expiring, setExpiring] = useState<any[]>([]);
  const [sugOpen, setSugOpen] = useState(false);

  const load = useCallback(async () => {
    const [m, byDay, pays, lowRows, rec, expRows] = await Promise.all([
      invoke('store:dashboard').catch(() => null),
      invoke('store:salesByDay', 30).catch(() => []),
      invoke('store:raw', "SELECT payment_method, COALESCE(SUM(total),0) tot FROM sales WHERE status='Completada' GROUP BY payment_method", []).catch(() => []),
      lowStockOn ? invoke('store:raw', 'SELECT sku,name,stock,min_stock FROM products WHERE active=1 AND stock<=min_stock ORDER BY stock,name LIMIT 50', []).catch(() => []) : Promise.resolve([]),
      invoke('store:raw', 'SELECT ticket,created_at,total,payment_method,status FROM sales ORDER BY id DESC LIMIT 10', []).catch(() => []),
      expiryOn ? invoke('store:expiryAlerts', 30).catch(() => []) : Promise.resolve([]),
    ]);
    setMetrics(m); setSalesDay(byDay || []); setPayments(pays || []); setLow(lowRows || []); setRecent(rec || []); setExpiring(expRows || []);
  }, [lowStockOn, expiryOn]);
  useEffect(() => { load(); }, [load, refreshToken]);

  const last7 = Array.from({ length: 7 }, (_, i) => {
    const d = new Date(); d.setDate(d.getDate() - (6 - i));
    const key = d.toISOString().slice(0, 10);
    const row = salesDay.find((r: any) => String(r.day) === key);
    const days = ['dom', 'lun', 'mar', 'mié', 'jue', 'vie', 'sáb'];
    return { label: days[d.getDay()], value: Number(row?.total || 0), color: i === 6 ? '#F97316' : '#2563EB' };
  });
  const cmap: Record<string, string> = { Efectivo: '#059669', Tarjeta: '#2563EB', Transferencia: '#F97316' };
  const parts = payments.filter(p => Number(p.tot || 0) > 0).map(p => ({ label: p.payment_method, value: Number(p.tot), color: cmap[p.payment_method] || '#7C3AED' }));
  const totPay = parts.reduce((s, p) => s + p.value, 0);

  return (
    <div className="flex h-full flex-col gap-2 overflow-hidden p-3">
      <div className="grid grid-cols-2 gap-3.5 lg:grid-cols-5">
        <KpiCard label="Ventas de hoy" value={money(metrics?.sales_today)} accent="#059669" icon={<span className="text-lg font-black">$</span>} />
        <KpiCard label="Tickets de hoy" value={num(metrics?.tickets_today)} accent="#2563EB" icon={<span className="text-lg font-black">#</span>} />
        <KpiCard label="Productos activos" value={num(metrics?.products)} accent="#7C3AED" icon={<span className="text-lg font-black">▦</span>} />
        <KpiCard label="Valor inventario" value={money(metrics?.inventory_value)} accent="#F97316" icon={<span className="text-lg font-black">$</span>} />
        <KpiCard label="Alertas de stock" value={lowStockOn ? num(metrics?.low_stock) : '—'} accent="#DC2626" icon={<span className="text-lg font-black">!</span>} />
      </div>

      <div className="grid gap-3.5 lg:grid-cols-5">
        <Card className="min-h-[255px] p-4 lg:col-span-3">
          <SectionTitle>Ventas de los últimos 7 días</SectionTitle>
          <div className="h-[190px]"><BarChart data={last7} /></div>
        </Card>
        <Card className="min-h-[255px] p-4 lg:col-span-2">
          <SectionTitle>Métodos de pago</SectionTitle>
          <DonutChart parts={parts} centerTop={money(totPay)} centerBottom="TOTAL VENDIDO" />
          <div className="text-center text-xs font-bold text-[#475569]">
            {parts.length ? parts.map(p => `${p.label}: ${money(p.value)}`).join('   ·   ') : 'Aún no hay ventas completadas.'}
          </div>
        </Card>
      </div>

      <div className="grid gap-3.5 lg:grid-cols-2">
        <Card className="min-h-[240px] p-4">
          <div className="flex items-center justify-between gap-2">
            <SectionTitle>Alertas de stock mínimo</SectionTitle>
            {lowStockOn && <Btn size="sm" variant="secondary" onClick={() => setSugOpen(true)}>Lista de compra</Btn>}
          </div>
          <div className="mt-2 overflow-auto">
            {!lowStockOn ? (
              <div className="px-3 py-6 text-center text-[13px] font-semibold text-[#64748B]">Aviso desactivado en Configuración → Notificaciones.</div>
            ) : (
            <table className="w-full border-collapse text-left text-[13px]">
              <thead><tr className="bg-[#0F1E33]">{['SKU', 'Producto', 'Existencia', 'Mínimo'].map(h => <th key={h} className="px-2 py-2 text-[11px] font-extrabold tracking-wider text-white uppercase">{h}</th>)}</tr></thead>
              <tbody>
                {low.length === 0 && <tr><td colSpan={4} className="px-3 py-6 text-center text-[#64748B]">Sin alertas.</td></tr>}
                {low.map((r: any, i: number) => <tr key={i} className="border-b border-[#EDF2F7] bg-white"><td className="px-2 py-2">{r.sku}</td><td className="max-w-[220px] truncate px-2 py-2 font-bold" title={r.name}>{r.name}</td><td className="px-2 py-2 text-right">{num(r.stock)}</td><td className="px-2 py-2 text-right">{num(r.min_stock)}</td></tr>)}
              </tbody>
            </table>
            )}
          </div>
        </Card>
        <Card className="min-h-[240px] p-4">
          <SectionTitle>Ventas recientes</SectionTitle>
          <div className="mt-2 overflow-auto">
            <table className="w-full border-collapse text-left text-[13px]">
              <thead><tr className="bg-[#0F1E33]">{['Ticket', 'Fecha', 'Total', 'Pago', 'Estado'].map(h => <th key={h} className="px-2 py-2 text-[11px] font-extrabold tracking-wider text-white uppercase">{h}</th>)}</tr></thead>
              <tbody>
                {recent.length === 0 && <tr><td colSpan={5} className="px-3 py-6 text-center text-[#64748B]">Sin ventas recientes.</td></tr>}
                {recent.map((r: any, i: number) => <tr key={i} className="border-b border-[#EDF2F7] bg-white"><td className="px-2 py-2 font-bold">{r.ticket}</td><td className="px-2 py-2">{formatDatetimeEs(r.created_at)}</td><td className="px-2 py-2 text-right">{money(r.total)}</td><td className="px-2 py-2">{r.payment_method}</td><td className="px-2 py-2">{r.status}</td></tr>)}
              </tbody>
            </table>
          </div>
        </Card>
      </div>
      <Card className="min-h-[180px] p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <SectionTitle>Próximos a caducar (30 días)</SectionTitle>
          <span className="text-xs font-semibold text-[#64748B]">Toma la fecha de caducidad de los lotes que entraron. Solo productos con existencia.</span>
        </div>
        <div className="mt-2 overflow-auto">
          {!expiryOn ? (
            <div className="px-3 py-6 text-center text-[13px] font-semibold text-[#64748B]">Aviso desactivado en Configuración → Notificaciones.</div>
          ) : (
          <table className="w-full border-collapse text-left text-[13px]">
            <thead><tr className="bg-[#0F1E33]">{['SKU', 'Producto', 'Existencia', 'Caducidad', 'Estado'].map(h => <th key={h} className="px-2 py-2 text-[11px] font-extrabold tracking-wider text-white uppercase">{h}</th>)}</tr></thead>
            <tbody>
              {expiring.length === 0 && <tr><td colSpan={5} className="px-3 py-6 text-center text-[#64748B]">Nada por caducar en los próximos 30 días.</td></tr>}
              {expiring.map((r: any) => {
                const d = Number(r.days_left);
                const vencido = d < 0;
                return (
                  <tr key={r.id} className="border-b border-[#EDF2F7] bg-white">
                    <td className="px-2 py-2">{r.sku}</td>
                    <td className="max-w-[240px] truncate px-2 py-2 font-bold" title={r.name}>{r.name}</td>
                    <td className="px-2 py-2 text-right">{num(r.stock)} {r.unit || ''}</td>
                    <td className="px-2 py-2 whitespace-nowrap">{fmtDateEs(r.expiry_date)}</td>
                    <td className={`px-2 py-2 font-bold ${vencido ? 'text-[#DC2626]' : 'text-[#B45309]'}`}>
                      {vencido ? `Vencido hace ${Math.abs(d)} día(s)` : d === 0 ? 'Caduca hoy' : `Vence en ${d} día(s)`}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
          )}
        </div>
      </Card>
      {sugOpen && <SuggestionsModal onClose={() => setSugOpen(false)} />}
    </div>
  );
}

export function InventoryPage({ user, refreshToken }: any) {
  const [rows, setRows] = useState<any[]>([]);
  const [showForm, setShowForm] = useState(false);
  const [products, setProducts] = useState<any[]>([]);
  const [pid, setPid] = useState('');
  const [kind, setKind] = useState('Salida');
  const [qty, setQty] = useState('1');
  const [note, setNote] = useState('');
  const [err, setErr] = useState('');
  const isAdmin = user && (user.role === 'developer' || user.role === 'admin' || user.is_system);

  const load = useCallback(async () => {
    const [movs, prods] = await Promise.all([invoke('store:listMovements', 500).catch(() => []), invoke('store:listProducts', '').catch(() => [])]);
    setRows(movs || []); setProducts(prods || []);
    if (prods?.[0]) setPid(String(prods[0].id));
  }, []);
  useEffect(() => { load(); }, [load, refreshToken]);

  async function save() {
    if (!isAdmin) { setErr('No tienes permisos para esta acción.'); return; }
    let q = parseFloat(qty) || 0;
    if (kind === 'Salida') q = -q;
    try { await invoke('store:stockMove', Number(pid), q, kind, note.trim()); setShowForm(false); load(); }
    catch (e: any) { setErr(String(e?.message || e)); }
  }

  return (
    <div className="flex h-full min-h-0 flex-col gap-3 overflow-hidden p-4">
      <div className="flex items-center gap-2">
        <Btn icon={<Plus size={16} />} onClick={() => { setErr(''); setKind('Salida'); setQty('1'); setNote(''); setShowForm(true); }}>Registrar movimiento</Btn>
        <span className="flex-1" />
      </div>
      <Card className="min-h-0 flex-1 p-3">
        <div className="h-full overflow-auto">
          <table className="w-full border-collapse text-left text-[13px]">
            <thead className="sticky top-0"><tr className="bg-[#0F1E33]">{['Fecha', 'Código', 'Producto', 'Tipo', 'Cantidad', 'Caducidad', 'Referencia', 'Notas'].map(h => <th key={h} className="px-2 py-2.5 text-[11px] font-extrabold tracking-wider text-white uppercase">{h}</th>)}</tr></thead>
            <tbody>
              {rows.length === 0 && <tr><td colSpan={8} className="px-3 py-8 text-center text-[#64748B]">Sin movimientos.</td></tr>}
              {rows.map((r: any, i: number) => (
                <tr key={i} className="border-b border-[#EDF2F7] bg-white hover:bg-[#F8FAFC]">
                  <td className="px-2 py-2 whitespace-nowrap">{formatDatetimeEs(r.created_at)}</td><td className="px-2 py-2">{r.sku}</td>
                  <td className="max-w-[220px] truncate px-2 py-2 font-bold" title={r.name}>{r.name}</td><td className="px-2 py-2">{r.movement_type}</td>
                  <td className="px-2 py-2 text-right">{num(r.quantity)}</td>
                  <td className="px-2 py-2 whitespace-nowrap">{fmtDateEs(r.expiry_date) || '—'}</td>
                  <td className="px-2 py-2">{r.reference || ''}</td>
                  <td className="max-w-[200px] truncate px-2 py-2" title={r.notes || ''}>{r.notes || ''}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
      {showForm && (
        <Modal title="Movimiento de inventario" onClose={() => setShowForm(false)}>
          <div className="grid gap-3">
            <Field label="Producto">
              <select className={inputCls} value={pid} onChange={e => setPid(e.target.value)}>
                {products.map((p: any) => <option key={p.id} value={p.id}>{p.name} (stock {num(p.stock)})</option>)}
              </select>
            </Field>
            <Field label="Tipo">
              <select className={inputCls} value={kind} onChange={e => setKind(e.target.value)}><option>Salida</option><option>Ajuste</option></select>
            </Field>
            <Field label="Cantidad"><input type="number" step="0.001" min="0.001" className={inputCls} value={qty} onChange={e => setQty(e.target.value)} /></Field>
            <Field label="Motivo"><input className={inputCls} value={note} onChange={e => setNote(e.target.value)} /></Field>
          </div>
          {err && <div className="mt-3 rounded-lg bg-[#FEF2F2] px-3 py-2 text-[13px] font-bold text-[#B91C1C]">{err}</div>}
          <div className="mt-5 flex justify-end gap-2"><Btn variant="secondary" onClick={() => setShowForm(false)}>Cancelar</Btn><Btn variant="success" onClick={save}>Guardar</Btn></div>
        </Modal>
      )}
    </div>
  );
}

export function PurchasesPage({ user, refreshToken }: any) {
  const [rows, setRows] = useState<any[]>([]);
  const [products, setProducts] = useState<any[]>([]);
  const [suppliers, setSuppliers] = useState<any[]>([]);
  const [showForm, setShowForm] = useState(false);
  const [supplier, setSupplier] = useState('');
  const [ref, setRef] = useState('COMPRA');
  const [pid, setPid] = useState('');
  const [qty, setQty] = useState('1');
  const [cost, setCost] = useState('0');
  const [expiry, setExpiry] = useState('');
  const [err, setErr] = useState('');
  const [sugOpen, setSugOpen] = useState(false);
  const isAdmin = user && (user.role === 'developer' || user.role === 'admin' || user.is_system);

  const load = useCallback(async () => {
    const [purs, prods, sups] = await Promise.all([
      invoke('store:listPurchases', 300).catch(() => []),
      invoke('store:listProducts', '').catch(() => []),
      invoke('store:listContacts', 'suppliers').catch(() => []),
    ]);
    setRows(purs || []); setProducts(prods || []); setSuppliers(sups || []);
    if (prods?.[0]) { setPid(String(prods[0].id)); setCost(String(prods[0].cost || 0)); }
  }, []);
  useEffect(() => { load(); }, [load, refreshToken]);

  async function save() {
    if (!isAdmin) { setErr('No tienes permisos para esta acción.'); return; }
    try {
      await invoke('store:purchase', supplier ? Number(supplier) : null, ref.trim() || 'COMPRA', Number(pid), parseFloat(qty) || 0, parseFloat(cost) || 0, expiry || '');
      setShowForm(false); load();
    } catch (e: any) { setErr(String(e?.message || e)); }
  }

  return (
    <div className="flex h-full min-h-0 flex-col gap-3 overflow-hidden p-4">
      <div className="flex flex-wrap items-center gap-2">
        <Btn icon={<Plus size={16} />} onClick={() => { setErr(''); setShowForm(true); }}>Registrar compra</Btn>
        <Btn variant="secondary" onClick={() => setSugOpen(true)}>Sugerencias de compra</Btn>
      </div>
      <Card className="min-h-0 flex-1 p-3">
        <div className="h-full overflow-auto">
          <table className="w-full border-collapse text-left text-[13px]">
            <thead className="sticky top-0"><tr className="bg-[#0F1E33]">{['ID', 'Fecha', 'Referencia', 'Proveedor', 'Total', 'Estado'].map(h => <th key={h} className="px-2 py-2.5 text-[11px] font-extrabold tracking-wider text-white uppercase">{h}</th>)}</tr></thead>
            <tbody>
              {rows.length === 0 && <tr><td colSpan={6} className="px-3 py-8 text-center text-[#64748B]">Sin compras registradas.</td></tr>}
              {rows.map((r: any) => (
                <tr key={r.id} className="border-b border-[#EDF2F7] bg-white hover:bg-[#F8FAFC]">
                  <td className="px-2 py-2">{r.id}</td><td className="px-2 py-2 whitespace-nowrap">{formatDatetimeEs(r.created_at)}</td>
                  <td className="px-2 py-2">{r.reference}</td><td className="max-w-[200px] truncate px-2 py-2 font-bold" title={r.supplier}>{r.supplier}</td>
                  <td className="px-2 py-2 text-right">{money(r.total)}</td><td className="px-2 py-2">{r.status}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
      {showForm && (
        <Modal title="Compra / recepción" onClose={() => setShowForm(false)}>
          <div className="grid gap-3">
            <Field label="Proveedor">
              <select className={inputCls} value={supplier} onChange={e => setSupplier(e.target.value)}>
                <option value="">Sin proveedor</option>
                {suppliers.map((s: any) => <option key={s.id} value={s.id}>{s.name}</option>)}
              </select>
            </Field>
            <Field label="Referencia"><input className={inputCls} value={ref} onChange={e => setRef(e.target.value)} /></Field>
            <Field label="Producto">
              <select className={inputCls} value={pid} onChange={e => { setPid(e.target.value); const p = products.find((x: any) => String(x.id) === e.target.value); if (p) setCost(String(p.cost || 0)); }}>
                {products.map((p: any) => <option key={p.id} value={p.id}>{p.name}</option>)}
              </select>
            </Field>
            <Field label="Cantidad"><input type="number" step="0.001" min="0.001" className={inputCls} value={qty} onChange={e => setQty(e.target.value)} /></Field>
            <Field label="Costo unitario"><input type="number" step="0.01" min="0" className={inputCls} value={cost} onChange={e => setCost(e.target.value)} /></Field>
            <Field label="Caducidad de lo recibido (opcional)" hint="Solo para esta compra. No cambia la caducidad que ya tenía el producto."><input type="date" className={inputCls} value={expiry} onChange={e => setExpiry(e.target.value)} /></Field>
          </div>
          {err && <div className="mt-3 rounded-lg bg-[#FEF2F2] px-3 py-2 text-[13px] font-bold text-[#B91C1C]">{err}</div>}
          <div className="mt-5 flex justify-end gap-2"><Btn variant="secondary" onClick={() => setShowForm(false)}>Cancelar</Btn><Btn variant="success" onClick={save}>Guardar</Btn></div>
        </Modal>
      )}
      {sugOpen && (
        <SuggestionsModal
          onClose={() => setSugOpen(false)}
          onBuy={(r: any) => {
            setPid(String(r.id)); setQty(String(r.suggested)); setCost(String(r.cost || 0));
            setRef('COMPRA'); setErr(''); setSugOpen(false); setShowForm(true);
          }}
        />
      )}
    </div>
  );
}

export function SuppliersPage({ user, refreshToken }: any) {
  const [rows, setRows] = useState<any[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [form, setForm] = useState<any>(undefined);
  const [nonce, setNonce] = useState(0);
  const isAdmin = user && (user.role === 'developer' || user.role === 'admin' || user.is_system);

  const load = useCallback(async () => {
    setRows(await invoke('store:listContacts', 'suppliers').catch(() => []));
  }, []);
  useEffect(() => { load(); }, [load, refreshToken, nonce]);

  const selected = rows.find(r => r.id === selectedId) || null;

  async function remove() {
    if (!selected) return;
    if (!isAdmin) { window.alert('No tienes permisos para esta acción.'); return; }
    if (!window.confirm(`¿Desactivar '${selected.name}'?`)) return;
    await invoke('store:deleteContact', 'suppliers', selected.id).catch((e: any) => window.alert(String(e?.message || e)));
    setNonce(n => n + 1);
  }

  return (
    <div className="flex h-full min-h-0 flex-col gap-3 overflow-hidden p-4">
      <div className="flex flex-wrap items-center gap-2">
        <Btn icon={<Plus size={16} />} onClick={() => setForm(null)}>Agregar</Btn>
        <Btn variant="secondary" icon={<Pencil size={16} />} onClick={() => selected && setForm(selected)}>Editar</Btn>
        <Btn variant="danger" icon={<Trash2 size={16} />} onClick={remove}>Desactivar</Btn>
      </div>
      <Card className="min-h-0 flex-1 p-3">
        <div className="h-full overflow-auto">
          <table className="w-full border-collapse text-left text-[13px]">
            <thead className="sticky top-0"><tr className="bg-[#0F1E33]">{['ID', 'Nombre', 'Teléfono', 'Correo', 'Dirección'].map(h => <th key={h} className="px-2 py-2.5 text-[11px] font-extrabold tracking-wider text-white uppercase">{h}</th>)}</tr></thead>
            <tbody>
              {rows.length === 0 && <tr><td colSpan={5} className="px-3 py-8 text-center text-[#64748B]">Sin proveedores.</td></tr>}
              {rows.map((r: any) => (
                <tr key={r.id} onClick={() => setSelectedId(r.id)} onDoubleClick={() => setForm(r)}
                  className={`cursor-pointer border-b border-[#EDF2F7] ${r.id === selectedId ? 'bg-[#FFEDD5]' : 'bg-white hover:bg-[#F8FAFC]'}`}>
                  <td className="px-2 py-2">{r.id}</td>
                  <td className="max-w-[240px] truncate px-2 py-2 font-bold" title={r.name}>{r.name}</td>
                  <td className="px-2 py-2">{r.phone || ''}</td><td className="max-w-[200px] truncate px-2 py-2" title={r.email || ''}>{r.email || ''}</td>
                  <td className="max-w-[240px] truncate px-2 py-2" title={r.address || ''}>{r.address || ''}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
      {form !== undefined && (
        <ContactForm table="suppliers" initial={form} canEdit={!!isAdmin} onClose={() => setForm(undefined)} onSaved={() => { setForm(undefined); setNonce(n => n + 1); }} />
      )}
    </div>
  );
}

function ContactForm({ table, initial, onClose, onSaved, canEdit }: any) {
  const [f, setF] = useState({ name: initial?.name || '', phone: initial?.phone || '', email: initial?.email || '', address: initial?.address || '', notes: initial?.notes || '' });
  const [err, setErr] = useState('');
  if (!canEdit) {
    return <Modal title="Permisos" onClose={onClose}><p className="font-semibold text-[#475569]">No tienes permisos para administrar contactos.</p><div className="mt-4 flex justify-end"><Btn variant="secondary" onClick={onClose}>Cerrar</Btn></div></Modal>;
  }
  async function save() {
    if (!f.name.trim()) { setErr('El nombre es obligatorio.'); return; }
    try { await invoke('store:saveContact', table, { ...f, name: f.name.trim() }, initial?.id ?? null); onSaved(); }
    catch (e: any) { setErr(String(e?.message || e)); }
  }
  return (
    <Modal title="Contacto" onClose={onClose}>
      <div className="grid gap-3">
        {(['name', 'phone', 'email', 'address', 'notes'] as const).map(k => (
          <Field key={k} label={k === 'name' ? 'Nombre *' : k === 'phone' ? 'Teléfono' : k === 'email' ? 'Correo' : k === 'address' ? 'Dirección' : 'Notas'}>
            <input className={inputCls} value={(f as any)[k]} onChange={e => setF(prev => ({ ...prev, [k]: e.target.value }))} />
          </Field>
        ))}
      </div>
      {err && <div className="mt-3 rounded-lg bg-[#FEF2F2] px-3 py-2 text-[13px] font-bold text-[#B91C1C]">{err}</div>}
      <div className="mt-5 flex justify-end gap-2"><Btn variant="secondary" onClick={onClose}>Cancelar</Btn><Btn variant="success" onClick={save}>Guardar</Btn></div>
    </Modal>
  );
}

export function CashPage({ refreshToken }: any) {
  const [summary, setSummary] = useState<any>(null);
  const [moves, setMoves] = useState<any[]>([]);
  const [form, setForm] = useState<any>(null); // {type:'open'|'move'|'close', kind?}
  const [amount, setAmount] = useState('');
  const [desc, setDesc] = useState('');
  const [err, setErr] = useState('');

  const load = useCallback(async () => {
    const s = await invoke('store:cashSummary').catch(() => null);
    setSummary(s);
    if (s) setMoves(await invoke('store:listCashMovements', s.id).catch(() => []));
    else setMoves([]);
  }, []);
  useEffect(() => { load(); }, [load, refreshToken]);

  const open = !!summary;
  const opening = Number(summary?.opening_amount || 0);
  const sales = Number(summary?.sales_cash || 0);
  const incomes = Number(summary?.entradas || 0);
  const expenses = Number(summary?.retiros || 0);
  const expected = Number(summary?.expected || 0);

  async function openDrawer() {
    try {
      const r = await invoke('printer:openDrawer');
      if (r && !r.ok) window.alert(r.msg || 'No se pudo abrir el cajón.');
    } catch (e: any) { window.alert(String(e?.message || e)); }
  }

  async function submit() {
    setErr('');
    const amt = parseFloat(amount) || 0;
    try {
      if (form.type === 'open') await invoke('store:openCash', amt);
      else if (form.type === 'move') await invoke('store:cashMove', form.kind, amt, desc.trim());
      else if (form.type === 'close') {
        const r = await invoke('store:closeCash', amt);
        window.alert(`Esperado: ${money(r.expected)}\nContado: ${money(amt)}\nDiferencia: ${money(r.diff)}`);
      }
      setForm(null); setAmount(''); setDesc(''); load();
    } catch (e: any) { setErr(String(e?.message || e)); }
  }

  const detail: Array<[string, string]> = open ? [
    ['Apertura', formatDatetimeEs(summary.opened_at)],
    ['Fondo inicial', money(opening)],
    ['Ventas efectivo', money(sales)],
    ['Otros ingresos', money(incomes)],
    ['Salidas / retiros', money(expenses)],
    ['Esperado en caja', money(expected)],
  ] : [
    ['Apertura', '-'], ['Fondo inicial', money(0)], ['Ventas efectivo', money(0)],
    ['Otros ingresos', money(0)], ['Salidas / retiros', money(0)], ['Esperado en caja', money(0)],
  ];

  return (
    <div className="flex h-full flex-col gap-2 overflow-hidden p-3">
      <div className="flex flex-wrap gap-3">
        <Btn size="lg" className="flex-1" icon={<Unlock size={18} />} onClick={() => { setErr(''); setForm({ type: 'open' }); }}>Abrir caja</Btn>
        <Btn variant="success" size="lg" className="flex-1" onClick={() => { setErr(''); setForm({ type: 'move', kind: 'Entrada' }); }}>Registrar ingreso</Btn>
        <Btn variant="danger" size="lg" className="flex-1" onClick={() => { setErr(''); setForm({ type: 'move', kind: 'Retiro' }); }}>Registrar salida</Btn>
        <Btn variant="gold" size="lg" className="flex-1" icon={<Lock size={18} />} onClick={() => { setErr(''); setForm({ type: 'close' }); }}>Cerrar caja</Btn>
        <Btn variant="secondary" size="lg" className="flex-1" onClick={openDrawer}>Abrir cajón</Btn>
      </div>

      <div className="grid grid-cols-2 gap-3.5 lg:grid-cols-3">
        <KpiCard label="Estado de caja" value={open ? 'ABIERTA' : 'CERRADA'} accent={open ? '#059669' : '#64748B'} icon={<span className="font-black">{open ? '●' : '○'}</span>} />
        <KpiCard label="Fondo inicial" value={money(opening)} accent="#475569" icon={<span className="font-black">$</span>} />
        <KpiCard label="Ventas en efectivo" value={money(sales)} accent="#059669" icon={<span className="font-black">$</span>} />
        <KpiCard label="Ingresos (Entradas)" value={money(incomes)} accent="#2563EB" icon={<span className="font-black">↓</span>} />
        <KpiCard label="Salidas (Retiros)" value={money(expenses)} accent="#DC2626" icon={<span className="font-black">↑</span>} />
        <KpiCard label="Total en caja (Esperado)" value={money(expected)} accent="#F97316" icon={<span className="font-black">$</span>} />
      </div>

      <div className="grid gap-3.5 lg:grid-cols-7">
        <Card className="min-h-[270px] p-4 lg:col-span-3">
          <SectionTitle>Ingresos y salidas del turno</SectionTitle>
          <p className="mt-1 text-xs font-semibold text-[#64748B]">Comparativo entre fondo inicial, ventas, entradas y salidas</p>
          <div className="h-[170px]"><BarChart data={[
            { label: 'Fondo', value: opening, color: '#475569' },
            { label: 'Ventas', value: sales, color: '#059669' },
            { label: 'Entradas', value: incomes, color: '#2563EB' },
            { label: 'Salidas', value: expenses, color: '#DC2626' },
          ]} /></div>
          <p className="text-xs font-semibold text-[#64748B]">{open ? 'Comparativo actualizado de la sesión de caja en curso.' : 'Abre una caja para comenzar a registrar movimientos.'}</p>
        </Card>
        <Card className="min-h-[270px] p-4 lg:col-span-2">
          <SectionTitle>Balance ingresos vs salidas</SectionTitle>
          <p className="mt-1 text-xs font-semibold text-[#64748B]">Proporción de flujo de efectivo en caja</p>
          <DonutChart parts={open ? [{ label: 'Ingresos', value: sales + incomes, color: '#059669' }, { label: 'Salidas', value: expenses, color: '#DC2626' }] : []} centerTop={open ? money(expected) : ''} centerBottom={open ? 'EN CAJA' : ''} />
          <div className="text-center text-xs font-bold text-[#334155]">
            {open && (sales + incomes + expenses) > 0
              ? `Ingresos: ${money(sales + incomes)} (${Math.round(((sales + incomes) / (sales + incomes + expenses)) * 100)}%)   ·   Salidas: ${money(expenses)} (${Math.round((expenses / (sales + incomes + expenses)) * 100)}%)`
              : open ? 'Sin movimientos registrados en esta sesión.' : 'Abre caja para visualizar la gráfica de balance.'}
          </div>
        </Card>
        <Card className="min-h-[270px] p-4 lg:col-span-2">
          <SectionTitle>Resumen del turno</SectionTitle>
          <span className={`mt-2 inline-block rounded-full px-3 py-1 text-xs font-black ${open ? 'bg-[#ECFDF5] text-[#047857]' : 'bg-[#F1F5F9] text-[#475569]'}`}>{open ? 'SESIÓN DE CAJA ACTIVA' : 'Sin sesión abierta'}</span>
          <div className="mt-3 grid gap-2">
            {detail.map(([k, v]) => (
              <div key={k} className="flex items-center justify-between rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] px-3 py-1.5">
                <span className="text-xs font-bold text-[#475569]">{k}</span>
                <span className="text-[13px] font-black text-[#0F1E33]">{v}</span>
              </div>
            ))}
          </div>
        </Card>
      </div>

      <Card className="min-h-[235px] p-4">
        <SectionTitle>Movimientos de caja</SectionTitle>
        <div className="mt-2 overflow-auto">
          <table className="w-full border-collapse text-left text-[13px]">
            <thead><tr className="bg-[#0F1E33]">{['Fecha', 'Tipo', 'Importe', 'Descripción'].map(h => <th key={h} className="px-2 py-2.5 text-[11px] font-extrabold tracking-wider text-white uppercase">{h}</th>)}</tr></thead>
            <tbody>
              {moves.length === 0 && <tr><td colSpan={4} className="px-3 py-8 text-center text-[#64748B]">Sin movimientos.</td></tr>}
              {moves.map((m: any, i: number) => {
                const out = ['Retiro', 'Salida'].includes(m.movement_type);
                return (
                  <tr key={i} className="border-b border-[#EDF2F7] bg-white">
                    <td className="px-2 py-2 whitespace-nowrap">{formatDatetimeEs(m.created_at)}</td>
                    <td className={`px-2 py-2 font-bold ${out ? 'text-[#DC2626]' : 'text-[#059669]'}`}>{m.movement_type}</td>
                    <td className={`px-2 py-2 text-right font-bold ${out ? 'text-[#DC2626]' : 'text-[#059669]'}`}>{money(m.amount)}</td>
                    <td className="max-w-[320px] truncate px-2 py-2" title={m.description || ''}>{m.description || ''}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </Card>

      {form && (
        <Modal title={form.type === 'open' ? 'Abrir caja' : form.type === 'close' ? 'Cerrar caja' : form.kind === 'Entrada' ? 'Registrar entrada' : 'Registrar retiro'} onClose={() => setForm(null)}>
          <div className="grid gap-3">
            <Field label={form.type === 'open' ? 'Fondo inicial' : form.type === 'close' ? 'Efectivo contado' : 'Importe'}>
              <input autoFocus type="number" min="0" step="0.01" className={inputCls} value={amount} onChange={e => setAmount(e.target.value)} />
            </Field>
            {form.type === 'move' && <Field label="Descripción"><input className={inputCls} value={desc} onChange={e => setDesc(e.target.value)} /></Field>}
          </div>
          {err && <div className="mt-3 rounded-lg bg-[#FEF2F2] px-3 py-2 text-[13px] font-bold text-[#B91C1C]">{err}</div>}
          <div className="mt-5 flex justify-end gap-2"><Btn variant="secondary" onClick={() => setForm(null)}>Cancelar</Btn><Btn variant="success" onClick={submit}>Guardar</Btn></div>
        </Modal>
      )}
    </div>
  );
}

export function ReportsPage({ user, refreshToken, onChanged }: any) {
  const [rows, setRows] = useState<any[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [cancelOpen, setCancelOpen] = useState(false);
  const [reason, setReason] = useState('');
  const [err, setErr] = useState('');

  const load = useCallback(async () => { setRows(await invoke('store:listSales', 300).catch(() => [])); }, []);
  useEffect(() => { load(); }, [load, refreshToken]);

  async function exportCsv() {
    const p = await invoke('dialog:saveCsv').catch(() => null);
    if (!p) return;
    try { await invoke('store:exportCsv', p); window.alert('Archivo CSV exportado correctamente.'); }
    catch (e: any) { window.alert(String(e?.message || e)); }
  }

  function openCancel() {
    if (!selectedId) return;
    const isAdmin = user && (user.role === 'developer' || user.role === 'admin' || user.is_system);
    if (!isAdmin) { window.alert('No tienes permisos para cancelar ventas.'); return; }
    setReason(''); setErr(''); setCancelOpen(true);
  }

  async function confirmCancel() {
    if (!selectedId) return;
    if (!reason.trim()) { setErr('Escribe el motivo de la cancelación.'); return; }
    try { await invoke('store:cancelSale', selectedId, reason.trim()); load(); onChanged?.(); setCancelOpen(false); window.alert('Venta cancelada y existencias restauradas.'); }
    catch (e: any) { setErr(String(e?.message || e)); }
  }

  return (
    <div className="flex h-full min-h-0 flex-col gap-3 overflow-hidden p-4">
      <div className="flex flex-wrap items-center gap-2">
        <Btn icon={<Download size={16} />} onClick={exportCsv}>Exportar ventas CSV</Btn>
        <Btn variant="danger" icon={<X size={16} />} onClick={openCancel}>Cancelar venta seleccionada</Btn>
      </div>
      <Card className="min-h-0 flex-1 p-3">
        <div className="h-full overflow-auto">
          <table className="w-full border-collapse text-left text-[13px]">
            <thead className="sticky top-0"><tr className="bg-[#0F1E33]">{['ID', 'Ticket', 'Fecha', 'Subtotal', 'Descuento', 'Impuesto', 'Total', 'Pago', 'Estado'].map(h => <th key={h} className="px-2 py-2.5 text-[11px] font-extrabold tracking-wider text-white uppercase">{h}</th>)}</tr></thead>
            <tbody>
              {rows.length === 0 && <tr><td colSpan={9} className="px-3 py-8 text-center text-[#64748B]">Sin ventas.</td></tr>}
              {rows.map((r: any) => (
                <tr key={r.id} onClick={() => setSelectedId(r.id)}
                  className={`cursor-pointer border-b border-[#EDF2F7] ${r.id === selectedId ? 'bg-[#FFEDD5]' : 'bg-white hover:bg-[#F8FAFC]'}`}>
                  <td className="px-2 py-2">{r.id}</td><td className="px-2 py-2 font-bold">{r.ticket}</td>
                  <td className="px-2 py-2 whitespace-nowrap">{formatDatetimeEs(r.created_at)}</td>
                  <td className="px-2 py-2 text-right">{money(r.subtotal)}</td><td className="px-2 py-2 text-right">{money(r.discount)}</td>
                  <td className="px-2 py-2 text-right">{money(r.tax)}</td><td className="px-2 py-2 text-right font-bold">{money(r.total)}</td>
                  <td className="px-2 py-2">{r.payment_method}</td><td className="px-2 py-2">{r.status}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
      {cancelOpen && (
        <Modal title="Cancelar venta" onClose={() => setCancelOpen(false)}>
          <p className="mb-3 text-[13px] font-semibold text-[#475569]">La venta seleccionada se marcará como cancelada y sus productos regresarán al inventario.</p>
          <Field label="Motivo de cancelación">
            <input autoFocus className={inputCls} value={reason} onChange={e => setReason(e.target.value)}
              onKeyDown={e => { if (e.key === 'Enter') confirmCancel(); }} />
          </Field>
          {err && <div className="mt-3 rounded-lg bg-[#FEF2F2] px-3 py-2 text-[13px] font-bold text-[#B91C1C]">{err}</div>}
          <div className="mt-5 flex justify-end gap-2">
            <Btn variant="secondary" onClick={() => setCancelOpen(false)}>Volver</Btn>
            <Btn variant="danger" onClick={confirmCancel}>Cancelar venta</Btn>
          </div>
        </Modal>
      )}
    </div>
  );
}
