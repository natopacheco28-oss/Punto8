import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Plus, Pencil, Trash2, Search, ScanBarcode } from 'lucide-react';
import { invoke } from '../api';
import { money, num } from '../lib';
import { Btn, Card, Field, Modal, inputCls } from '../components/ui';

function ProductForm({ initial, onClose, onSaved, canEdit }: any) {
  const [f, setF] = useState({
    sku: initial?.sku || initial?.barcode || '', barcode: initial?.barcode || initial?.sku || '', name: initial?.name || '',
    description: initial?.description || '', category: initial?.category || 'General',
    cost: String(initial?.cost ?? 0), price: String(initial?.price ?? 0),
    stock: String(initial?.stock ?? 0), min_stock: String(initial?.min_stock ?? 0),
    unit: initial?.unit || 'Pza', image_path: initial?.image_path || '',
  });
  const [err, setErr] = useState('');
  const set = (k: string, v: string) => setF(prev => ({ ...prev, [k]: v }));

  async function save() {
    const code = (f.barcode || f.sku || '').trim();
    if (!code || !f.name.trim()) { setErr('Código y nombre son obligatorios.'); return; }
    try {
      await invoke('store:saveProduct', {
        sku: code, barcode: code, name: f.name.trim(),
        description: f.description.trim(), category: f.category.trim() || 'General',
        cost: parseFloat(f.cost) || 0, price: parseFloat(f.price) || 0,
        stock: parseFloat(f.stock) || 0, min_stock: parseFloat(f.min_stock) || 0,
        unit: f.unit.trim() || 'Pza', image_path: f.image_path.trim(), active: 1,
      }, initial?.id ?? null);
      onSaved();
    } catch (e: any) { setErr(String(e?.message || e)); }
  }

  if (!canEdit) {
    return (
      <Modal title="Permisos" onClose={onClose}>
        <p className="font-semibold text-[#475569]">No tienes permisos para administrar productos.</p>
        <div className="mt-4 flex justify-end"><Btn variant="secondary" onClick={onClose}>Cerrar</Btn></div>
      </Modal>
    );
  }

  return (
    <Modal title={initial ? 'Editar producto' : 'Nuevo producto'} onClose={onClose}>
      <div className="grid grid-cols-2 gap-3">
        <Field label="Código *"><input className={inputCls} value={f.barcode} onChange={e => set('barcode', e.target.value)} /></Field>
        <Field label="Unidad"><input className={inputCls} value={f.unit} onChange={e => set('unit', e.target.value)} /></Field>
        <div className="col-span-2"><Field label="Nombre *"><input className={inputCls} value={f.name} onChange={e => set('name', e.target.value)} /></Field></div>
        <div className="col-span-2"><Field label="Descripción"><textarea className={inputCls + ' h-auto py-2'} rows={2} value={f.description} onChange={e => set('description', e.target.value)} /></Field></div>
        <Field label="Categoría"><input className={inputCls} value={f.category} onChange={e => set('category', e.target.value)} /></Field>
        <Field label="Costo (lo que le cuesta a la tienda)"><input type="number" min="0" step="0.01" className={inputCls} value={f.cost} onChange={e => set('cost', e.target.value)} /></Field>
        <Field label="Precio final (lo que paga el cliente)"><input type="number" min="0" step="0.01" className={inputCls} value={f.price} onChange={e => set('price', e.target.value)} /></Field>
        {initial ? (
          <Field label="Existencia" hint="La existencia se cambia solo con «+ Stock» o «Stock por código».">
            <input className={inputCls + ' bg-[#F1F5F9] text-[#64748B]'} value={`${num(f.stock)} ${f.unit || 'Pza'}`} readOnly />
          </Field>
        ) : (
          <Field label="Existencia inicial"><input type="number" min="0" step="0.001" className={inputCls} value={f.stock} onChange={e => set('stock', e.target.value)} /></Field>
        )}
        <Field label="Stock mínimo"><input type="number" min="0" step="0.001" className={inputCls} value={f.min_stock} onChange={e => set('min_stock', e.target.value)} /></Field>
        <div className="col-span-2">
          <Field label="Imagen">
            <div className="flex gap-2">
              <input className={inputCls} value={f.image_path} onChange={e => set('image_path', e.target.value)} placeholder="Ruta de imagen (opcional)" />
              <Btn variant="secondary" onClick={async () => { const p = await invoke('dialog:image').catch(() => null); if (p) set('image_path', p); }}>Seleccionar...</Btn>
            </div>
          </Field>
        </div>
      </div>
      {err && <div className="mt-3 rounded-lg bg-[#FEF2F2] px-3 py-2 text-[13px] font-bold text-[#B91C1C]">{err}</div>}
      <div className="mt-5 flex justify-end gap-2">
        <Btn variant="secondary" onClick={onClose}>Cancelar</Btn>
        <Btn variant="success" onClick={save}>Guardar</Btn>
      </div>
    </Modal>
  );
}

// Ventana para sumar existencia. Acepta código de barras o SKU, con pistola o teclado.
function AddStockModal({ product, onClose, onSaved }: any) {
  const [prod, setProd] = useState<any>(product || null);
  const [code, setCode] = useState('');
  const [qty, setQty] = useState('1');
  const [expiry, setExpiry] = useState('');
  const [note, setNote] = useState('');
  const [err, setErr] = useState('');
  const [busy, setBusy] = useState(false);
  const codeRef = useRef<HTMLInputElement>(null);
  const qtyRef = useRef<HTMLInputElement>(null);

  useEffect(() => { (prod ? qtyRef : codeRef).current?.focus(); }, []); // eslint-disable-line

  const current = Number(prod?.stock || 0);
  const q = parseFloat(qty) || 0;
  const next = current + q;

  async function findCode() {
    const term = code.trim();
    if (!term) return;
    setErr('');
    const rows: any[] = await invoke('store:listProducts', term).catch(() => []);
    const hit = (rows || []).find(p =>
      String(p.barcode || '').toLowerCase() === term.toLowerCase() ||
      String(p.sku || '').toLowerCase() === term.toLowerCase());
    if (!hit) { setErr(`No hay producto con el código ${term}.`); setCode(''); return; }
    setProd(hit); setCode(''); setQty('1'); setExpiry(''); setNote('');
  }

  async function save() {
    if (!prod) { setErr('Escanea o escribe el código del producto.'); return; }
    if (!(q > 0)) { setErr('Escribe una cantidad mayor que cero.'); return; }
    setBusy(true);
    try {
      await invoke('store:addStock', prod.id, q, expiry || '', note.trim());
      onSaved();
    } catch (e: any) { setErr(String(e?.message || e)); }
    finally { setBusy(false); }
  }

  return (
    <Modal title="Agregar stock" onClose={onClose}>
      <div className="mb-3">
        <Field label="Código de barras o SKU" hint="Pasa la pistola aquí. El lector escribe el código y manda Enter.">
          <div className="flex gap-2">
            <input ref={codeRef} className={inputCls} value={code} placeholder="Escanea o escribe el código"
              onChange={e => setCode(e.target.value)}
              onKeyDown={e => { if (e.key === 'Enter') { e.preventDefault(); findCode(); } }} />
            <Btn variant="secondary" onClick={findCode}>Buscar</Btn>
          </div>
        </Field>
      </div>
      {prod ? (
        <div className="mb-3 rounded-xl border border-[#D7E2EF] bg-[#F8FAFC] px-3 py-2">
          <div className="text-[13px] font-black text-[#0F1E33]">{prod.name}</div>
          <div className="text-xs font-bold text-[#64748B]">Código {prod.barcode || prod.sku} · Existencia actual: {num(current)} {prod.unit || 'Pza'}</div>
          <button className="mt-1 text-xs font-bold text-[#2563EB] cursor-pointer hover:underline"
            onClick={() => { setProd(null); setCode(''); setTimeout(() => codeRef.current?.focus(), 0); }}>Cambiar producto</button>
        </div>
      ) : (
        <div className="mb-3 rounded-xl bg-[#FFF7ED] px-3 py-2 text-xs font-bold text-[#C2410C]">
          Primero escanea el código del producto que llega.
        </div>
      )}
      <div className="grid gap-3">
        <Field label="Cantidad a agregar *">
          <input ref={qtyRef} type="number" min="0.001" step="0.001" className={inputCls} value={qty}
            onChange={e => setQty(e.target.value)} onKeyDown={e => { if (e.key === 'Enter') save(); }} />
        </Field>
        <Field label="Caducidad de lo nuevo (opcional)" hint="Solo se guarda en el lote que entra ahora. Si no la sabes, déjala vacía.">
          <input type="date" className={inputCls} value={expiry} onChange={e => setExpiry(e.target.value)} />
        </Field>
        <Field label="Nota (opcional)">
          <input className={inputCls} value={note} onChange={e => setNote(e.target.value)} placeholder="Ej. compra a proveedor" />
        </Field>
        {prod && (
          <div className="rounded-xl bg-[#EFF6FF] px-3 py-2 text-[13px] font-bold text-[#1D4ED8]">
            Nueva existencia: {num(next)} {prod.unit || 'Pza'}
          </div>
        )}
      </div>
      {err && <div className="mt-3 rounded-lg bg-[#FEF2F2] px-3 py-2 text-[13px] font-bold text-[#B91C1C]">{err}</div>}
      <div className="mt-5 flex justify-end gap-2">
        <Btn variant="secondary" onClick={onClose}>Cancelar</Btn>
        <Btn variant="success" disabled={busy} onClick={save}>{busy ? 'Guardando...' : 'Agregar'}</Btn>
      </div>
    </Modal>
  );
}

export default function ProductsPage({ user, refreshToken }: any) {
  const [term, setTerm] = useState('');
  const [rows, setRows] = useState<any[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [form, setForm] = useState<any>(undefined); // undefined=cerrado, null=nuevo, objeto=editar
  const [stockFor, setStockFor] = useState<any>(null);
  const [stockOpen, setStockOpen] = useState(false);
  const [nonce, setNonce] = useState(0);
  const isAdmin = user && (user.role === 'developer' || user.role === 'admin' || user.is_system);

  const load = useCallback(async () => {
    const r = await invoke('store:listProducts', term.trim()).catch(() => []);
    setRows(r || []);
  }, [term]);

  useEffect(() => { load(); }, [load, refreshToken, nonce]);

  const selected = rows.find(r => r.id === selectedId) || null;

  function openStock(p: any, byCode = false) {
    if (!isAdmin) { window.alert('No tienes permisos para esta acción.'); return; }
    if (!p && !byCode) { window.alert('Primero elige un producto de la lista.'); return; }
    setStockFor(p);
    setStockOpen(true);
  }

  async function remove() {
    if (!selected) return;
    if (!isAdmin) { window.alert('No tienes permisos para esta acción.'); return; }
    if (!window.confirm(`¿Eliminar / desactivar '${selected.name}'?`)) return;
    try { await invoke('store:deleteProduct', selected.id); setNonce(n => n + 1); }
    catch (e: any) { window.alert(String(e?.message || e)); }
  }

  return (
    <div className="flex h-full min-h-0 flex-col gap-2 overflow-hidden p-3">
      <div className="flex flex-wrap items-center gap-2">
        <div className="relative min-w-[240px] flex-1">
          <Search size={16} className="pointer-events-none absolute top-1/2 left-3 -translate-y-1/2 text-[#94A3B8]" />
          <input value={term} onChange={e => setTerm(e.target.value)} placeholder="Buscar producto..."
            className="h-12 w-full rounded-xl border border-[#CBD5E1] bg-white pr-3 pl-9 text-sm focus:border-[#2563EB] focus:ring-2 focus:ring-[#2563EB]/20" />
        </div>
        <Btn icon={<Plus size={16} />} onClick={() => setForm(null)}>Nuevo producto</Btn>
        <Btn variant="secondary" icon={<ScanBarcode size={16} />} onClick={() => openStock(null, true)}>Stock por código</Btn>
        <Btn variant="secondary" icon={<Pencil size={16} />} onClick={() => selected && setForm(selected)}>Editar</Btn>
        <Btn variant="danger" icon={<Trash2 size={16} />} onClick={remove}>Eliminar / desactivar</Btn>
      </div>
      <Card className="min-h-0 flex-1 p-3">
        <div className="h-full overflow-auto">
          <table className="w-full border-collapse text-left text-[13px]">
            <thead className="sticky top-0"><tr className="bg-[#0F1E33]">{['ID', 'Código', 'Nombre', 'Categoría', 'Costo', 'Precio', 'Stock', 'Unidad', ''].map((h, i) => <th key={i} className="px-2 py-2.5 text-[11px] font-extrabold tracking-wider text-white uppercase">{h}</th>)}</tr></thead>
            <tbody>
              {rows.length === 0 && <tr><td colSpan={9} className="px-3 py-8 text-center text-[#64748B]">Sin productos.</td></tr>}
              {rows.map(r => (
                <tr key={r.id} onClick={() => setSelectedId(r.id)} onDoubleClick={() => setForm(r)}
                  className={`cursor-pointer border-b border-[#EDF2F7] ${r.id === selectedId ? 'bg-[#FFEDD5]' : 'bg-white hover:bg-[#F8FAFC]'}`}>
                  <td className="px-2 py-2">{r.id}</td><td className="px-2 py-2">{r.barcode || r.sku || ''}</td>
                  <td className="max-w-[260px] truncate px-2 py-2 font-bold" title={r.name}>{r.name}</td>
                  <td className="px-2 py-2">{r.category || 'General'}</td>
                  <td className="px-2 py-2 text-right">{money(r.cost)}</td>
                  <td className="px-2 py-2 text-right font-bold">{money(r.price)}</td>
                  <td className="px-2 py-2 text-right">{num(r.stock)}</td>
                  <td className="px-2 py-2">{r.unit || 'Pza'}</td>
                  <td className="px-2 py-2 text-right">
                    <Btn size="sm" variant="success" onClick={(e: any) => { e.stopPropagation(); openStock(r); }}>+ Stock</Btn>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
      {form !== undefined && (
        <ProductForm initial={form} canEdit={!!isAdmin} onClose={() => setForm(undefined)}
          onSaved={() => { setForm(undefined); setNonce(n => n + 1); }} />
      )}
      {stockOpen && (
        <AddStockModal product={stockFor} onClose={() => setStockOpen(false)}
          onSaved={() => { setStockOpen(false); setNonce(n => n + 1); }} />
      )}
    </div>
  );
}
