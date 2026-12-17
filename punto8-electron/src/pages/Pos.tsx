import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { ShoppingCart, Plus, Minus, Trash2, X, Printer, Banknote } from 'lucide-react';
import { invoke } from '../api';
import { money, num, categoryColor } from '../lib';
import { Card, SectionTitle, Btn, Modal } from '../components/ui';

interface CartItem { id: number; name: string; price: number; quantity: number; stock: number; }

export default function PosPage({ user, settings, refreshToken, onSaleDone, checkoutSignal }: any) {
  const [search, setSearch] = useState('');
  const [allProducts, setAllProducts] = useState<any[]>([]);
  const [products, setProducts] = useState<any[]>([]);
  const [category, setCategory] = useState('Todos');
  const [cart, setCart] = useState<CartItem[]>([]);
  const [selected, setSelected] = useState(0);
  const [payment, setPayment] = useState('Efectivo');
  const [received, setReceived] = useState('');
  const [discount, setDiscount] = useState('');
  const [msg, setMsg] = useState('');
  const [ticket, setTicket] = useState<any>(null);
  const [printing, setPrinting] = useState(false);
  const [busy, setBusy] = useState(false);
  const searchRef = useRef<HTMLInputElement>(null);
  const receivedRef = useRef<HTMLInputElement>(null);
  const busyRef = useRef(false);
  const cartRef = useRef<CartItem[]>([]);
  cartRef.current = cart;

  const taxCfg = settings?.tax || {};
  const subtotal = cart.reduce((s, x) => s + x.price * x.quantity, 0);
  const discNum = Math.min(Math.max(0, parseFloat(discount || '0') || 0), subtotal);
  const taxable = Math.max(0, subtotal - discNum);
  const taxRate = taxCfg.enabled ? Number(taxCfg.rate || 0) / 100 : 0;
  let tax = 0;
  let total = taxable;
  if (taxCfg.enabled && taxRate > 0) {
    if (taxCfg.included_in_price !== false) { tax = taxable - taxable / (1 + taxRate); total = taxable; }
    else { tax = taxable * taxRate; total = taxable + tax; }
  }
  total = Math.round(total * 100) / 100;
  tax = Math.round(tax * 100) / 100;
  const recvNum = parseFloat(received || '0') || 0;
  const change = payment === 'Efectivo' ? Math.max(0, recvNum - total) : 0;

  const loadCatalog = useCallback(async () => {
    const [all, termList] = await Promise.all([
      invoke('store:listProducts', ''),
      invoke('store:listProducts', search.trim()),
    ]);
    setAllProducts(all || []);
    setProducts(termList || []);
  }, [search]);

  useEffect(() => { loadCatalog().catch(() => {}); }, [search, refreshToken, loadCatalog]);

  useEffect(() => { searchRef.current?.focus(); }, []);

  const categories = useMemo(() => {
    const set = new Set<string>();
    for (const p of allProducts) { const c = String(p.category || 'General').trim(); if (c) set.add(c); }
    return ['Todos', ...[...set].sort()];
  }, [allProducts]);

  useEffect(() => {
    if (!categories.includes(category)) setCategory('Todos');
  }, [categories, category]);

  const visible = useMemo(() => {
    if (category === 'Todos') return products;
    return products.filter(p => String(p.category || 'General').trim() === category);
  }, [products, category]);

  function addToCart(p: any) {
    setMsg('');
    setCart(prev => {
      const found = prev.find(x => x.id === p.id);
      if (found) {
        if (found.quantity + 1 > Number(p.stock)) { setMsg('No hay existencia suficiente.'); return prev; }
        return prev.map(x => x.id === p.id ? { ...x, quantity: x.quantity + 1 } : x);
      }
      if (Number(p.stock) <= 0) { setMsg('Producto sin existencia.'); return prev; }
      return [...prev, { id: p.id, name: p.name, price: Number(p.price), quantity: 1, stock: Number(p.stock) }];
    });
  }

  function barcodeEnter() {
    const term = search.trim();
    if (!term) return;
    const exact = products.find(p => String(p.barcode || '').toLowerCase() === term.toLowerCase() || String(p.sku || '').toLowerCase() === term.toLowerCase());
    const pick = exact || (products.length === 1 ? products[0] : null);
    if (pick) { addToCart(pick); setSearch(''); }
  }

  function incSelected() {
    const x = cart[selected];
    if (!x) return;
    if (x.quantity + 1 > x.stock) { setMsg('No hay existencia suficiente.'); return; }
    setCart(cart.map((c, i) => i === selected ? { ...c, quantity: c.quantity + 1 } : c));
  }
  function decSelected() {
    const x = cart[selected];
    if (!x) return;
    if (x.quantity > 1) setCart(cart.map((c, i) => i === selected ? { ...c, quantity: c.quantity - 1 } : c));
    else setCart(cart.filter((_, i) => i !== selected));
  }
  function removeSelected() {
    if (selected < 0 || selected >= cart.length) return;
    setCart(cart.filter((_, i) => i !== selected));
    setSelected(0);
  }
  function clearCart() { setCart([]); setDiscount(''); setReceived(''); setSelected(0); }

  const doCheckout = useCallback(async () => {
    if (busyRef.current) return;
    if (!cartRef.current.length) { setMsg('Agrega productos al carrito.'); return; }
    const recv = payment === 'Efectivo' ? (parseFloat(received || '0') || 0) : total;
    if (payment === 'Efectivo' && recv < total) {
      setMsg(`Escribe el efectivo recibido. Debe cubrir el total de ${money(total)}.`);
      receivedRef.current?.focus();
      return;
    }
    busyRef.current = true;
    setBusy(true);
    try {
      const taxRateVal = taxCfg.enabled ? Number(taxCfg.rate || 0) / 100 : 0;
      const res = await invoke('store:checkout', cartRef.current, {
        payment, received: recv, customer: null, discount: discNum,
        taxRate: taxRateVal, taxIncluded: taxCfg.included_in_price !== false, notes: '',
      });
      const freshSettings = await invoke('settings:get').catch(() => settings);
      const text = res.sale ? await invoke('ticket:build', {
        business: freshSettings?.business || settings?.business || {}, sale: res.sale, items: res.items || [],
        cashier: user?.display_name || user?.username || '', customer: '', settings: freshSettings || settings,
      }) : '';
      setTicket({ ...res, text });
      clearCart();
      onSaleDone?.();
      // Abrir el cajón en efectivo si está activado en Configuración.
      if (res.sale?.payment_method === 'Efectivo' && settings?.printer?.open_cash_drawer) {
        await invoke('printer:openDrawer').catch(() => null);
      }
      // Auto-imprimir si está configurado y hay impresora.
      const printSettingsRaw = freshSettings || settings;
      const logoPath = String(printSettingsRaw?.business?.logo_path || '').trim();
      const printSettings = { ...printSettingsRaw, printer: { ...(printSettingsRaw?.printer || {}), print_logo: logoPath ? true : printSettingsRaw?.printer?.print_logo } };
      const pr = printSettings?.printer || {};
      if (pr.auto_print && text) {
        busyRef.current = false;
        setBusy(false);
        setPrinting(true);
        try {
          const r = await invoke('printer:print', { text, settings: printSettings });
          if (r && !r.ok) setMsg(String(r.msg || 'La venta se guardó, pero el ticket no se pudo imprimir.'));
        } catch (e: any) {
          setMsg(`La venta se guardó, pero el ticket no se pudo imprimir: ${e?.message || e}`);
        }
        finally { setPrinting(false); }
      }
    } catch (e: any) {
      setMsg(String(e?.message || e));
    } finally {
      busyRef.current = false;
      setBusy(false);
    }
  }, [payment, received, total, discNum, taxCfg, settings, user, onSaleDone]);

  useEffect(() => {
    if (checkoutSignal && checkoutSignal > 0) doCheckout();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [checkoutSignal]);

  async function openDrawer() {
    setMsg('');
    try {
      const r = await invoke('printer:openDrawer');
      if (r && !r.ok) setMsg(String(r.msg || 'No se pudo abrir el cajón.'));
    } catch (e: any) { setMsg(`No se pudo abrir el cajón: ${e?.message || e}`); }
  }

  async function printCurrentTicket() {
    if (!ticket?.text) return;
    setPrinting(true);
    const printSettingsRaw = await invoke('settings:get').catch(() => settings);
    const logoPath2 = String(printSettingsRaw?.business?.logo_path || '').trim();
    const printSettings = { ...(printSettingsRaw || settings), printer: { ...((printSettingsRaw || settings)?.printer || {}), print_logo: logoPath2 ? true : (printSettingsRaw || settings)?.printer?.print_logo } };
    try {
      const r = await invoke('printer:print', { text: ticket.text, settings: printSettings });
      if (r && !r.ok) window.alert(r.msg || 'No se pudo imprimir el ticket.');
    } catch (e: any) { window.alert(String(e?.message || e)); }
    finally { setPrinting(false); }
  }

  const countArticles = cart.reduce((s, x) => s + x.quantity, 0);

  return (
    <div className="flex h-full min-h-0 flex-col gap-2 overflow-hidden p-3">
      <div className="flex items-center gap-3">
        <input ref={searchRef} value={search} onChange={e => setSearch(e.target.value)}
          onKeyDown={e => { if (e.key === 'Enter') barcodeEnter(); }}
          placeholder="Buscar producto por nombre, SKU o código de barras... (Enter = agregar)"
          className="h-[42px] min-w-0 flex-1 rounded-xl border border-[#CBD5E1] bg-white px-3 text-sm focus:border-[#2563EB] focus:ring-2 focus:ring-[#2563EB]/20" />
        <span className="shrink-0 rounded-full bg-[#0F1E33] px-3 py-1.5 text-xs font-extrabold text-white">{visible.length} productos</span>
      </div>

      <div className="flex gap-2 overflow-x-auto pb-1">
        {categories.map(c => (
          <button key={c} onClick={() => setCategory(c)}
            className={`btn-press shrink-0 rounded-full border px-3.5 py-1.5 text-[13px] font-extrabold cursor-pointer ${c === category ? 'border-[#EA580C] bg-gradient-to-r from-[#F97316] to-[#EA580C] text-white' : 'border-[#DCE5F0] bg-white text-[#334155] hover:bg-[#F8FAFC]'}`}>
            {c}
          </button>
        ))}
      </div>

      <div className="grid min-h-0 flex-1 grid-cols-[1fr_460px] gap-3 max-[1200px]:grid-cols-1">
        {/* Catálogo */}
        <Card className="flex min-h-0 flex-col p-3">
          <div className="mb-2 flex items-center justify-between">
            <SectionTitle>Catálogo de productos</SectionTitle>
            <span className="text-xs font-semibold text-[#64748B]">Toca Agregar o presiona Enter con código</span>
          </div>
          <div className="grid flex-1 content-start gap-2.5 overflow-auto pr-1" style={{ gridTemplateColumns: 'repeat(auto-fill, minmax(165px, 1fr))' }}>
            {visible.length === 0 && <div className="col-span-full py-10 text-center text-sm font-semibold text-[#64748B]">Sin productos para mostrar.</div>}
            {visible.map(p => {
              const accent = categoryColor(p.category || 'General');
              const stock = Number(p.stock || 0);
              return (
                <div key={p.id} className="flex min-h-[158px] flex-col rounded-2xl border border-[#D8E2EE] bg-white p-3 hover:border-[#FB923C] hover:bg-[#FFFDF9]">
                  <div className="mb-2 h-1 rounded" style={{ background: accent }} />
                  <div className="text-[10px] font-black tracking-wider uppercase" style={{ color: accent }}>{String(p.category || 'General').toUpperCase()}</div>
                  <div className="mt-1 line-clamp-2 min-h-[36px] text-[13px] leading-snug font-extrabold text-[#0F1E33]" title={p.name}>{p.name}</div>
                  <div className="text-[19px] font-black" style={{ color: accent }}>{money(p.price)}</div>
                  <div className={`text-[11px] font-bold ${stock > 0 ? 'text-[#059669]' : 'text-[#DC2626]'}`}>{p.barcode || p.sku} · Stock: {num(stock)} {p.unit || ''}</div>
                  <div className="flex-1" />
                  <button disabled={stock <= 0} onClick={() => addToCart(p)}
                    className="btn-press mt-2 inline-flex h-9 items-center justify-center gap-1.5 rounded-lg bg-[#2563EB] text-[13px] font-extrabold text-white cursor-pointer hover:bg-[#1D4ED8] disabled:opacity-40">
                    <Plus size={14} /> Agregar
                  </button>
                </div>
              );
            })}
          </div>
        </Card>

        {/* Venta actual */}
        <Card className="flex min-h-0 flex-col p-4">
          <div className="mb-2 flex items-center justify-between gap-2">
            <SectionTitle>Venta actual</SectionTitle>
            <div className="flex items-center gap-2">
              <span className="rounded-full bg-[#EFF6FF] px-2.5 py-1 text-xs font-extrabold text-[#2563EB]">{num(countArticles)} artículos · {cart.length} productos</span>
              <Btn variant="secondary" size="sm" icon={<X size={13} />} onClick={clearCart}>Vaciar</Btn>
            </div>
          </div>

          <div className="min-h-[140px] flex-1 overflow-auto rounded-xl border border-[#D7E2EF]">
            <table className="w-full border-collapse text-left text-[13px]">
              <thead><tr className="bg-[#0F1E33]">{['Producto', 'Cant.', 'Precio', 'Importe'].map(h => <th key={h} className="px-2 py-2 text-[11px] font-extrabold tracking-wider text-white uppercase">{h}</th>)}</tr></thead>
              <tbody>
                {cart.length === 0 && <tr><td colSpan={4} className="px-3 py-8 text-center text-[#64748B]">Agrega productos desde el catálogo.</td></tr>}
                {cart.map((x, i) => (
                  <tr key={x.id} onClick={() => setSelected(i)} onDoubleClick={() => { setSelected(i); setTimeout(removeSelected, 0); }}
                    className={`cursor-pointer border-b border-[#EDF2F7] ${i === selected ? 'bg-[#FFEDD5]' : i % 2 ? 'bg-[#F8FAFC]' : 'bg-white'}`}>
                    <td className="max-w-[200px] truncate px-2 py-2 font-bold text-[#0F172A]" title={x.name}>{x.name}</td>
                    <td className="px-2 py-2 text-right font-bold">{num(x.quantity)}</td>
                    <td className="px-2 py-2 text-right">{money(x.price)}</td>
                    <td className="px-2 py-2 text-right font-extrabold">{money(x.price * x.quantity)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="mt-2 flex flex-wrap items-center gap-2">
            <Btn variant="secondary" size="sm" icon={<Minus size={14} />} onClick={decSelected}>-1</Btn>
            <Btn size="sm" icon={<Plus size={14} />} onClick={incSelected}>+1</Btn>
            <span className="flex-1" />
            <Btn variant="secondary" size="sm" icon={<Banknote size={14} />} onClick={openDrawer}>Abrir cajón</Btn>
            <Btn variant="danger" size="sm" icon={<Trash2 size={14} />} onClick={removeSelected}>Quitar seleccionado</Btn>
          </div>

          <div className="mt-3 grid grid-cols-3 gap-2">
            <label className="block">
              <span className="mb-1 block text-[11px] font-black tracking-wide text-[#64748B] uppercase">Pago</span>
              <select value={payment} onChange={e => { setPayment(e.target.value); if (e.target.value !== 'Efectivo') setReceived(String(total)); }}
                className="h-9 w-full rounded-lg border border-[#CBD5E1] bg-white px-2 text-sm">
                <option>Efectivo</option><option>Tarjeta</option><option>Transferencia</option>
              </select>
            </label>
            <label className="block">
              <span className="mb-1 block text-[11px] font-black tracking-wide text-[#64748B] uppercase">Recibido</span>
              <input ref={receivedRef} type="number" min="0" step="0.01" value={received} onChange={e => setReceived(e.target.value)} placeholder="$ 0.00" disabled={payment !== 'Efectivo'}
                className="h-9 w-full rounded-lg border border-[#CBD5E1] bg-white px-2 text-sm disabled:bg-[#F1F5F9]" />
            </label>
            <label className="block">
              <span className="mb-1 block text-[11px] font-black tracking-wide text-[#64748B] uppercase">Descuento</span>
              <input type="number" min="0" step="0.01" value={discount} onChange={e => setDiscount(e.target.value)} placeholder="$ 0.00"
                className="h-9 w-full rounded-lg border border-[#CBD5E1] bg-white px-2 text-sm" />
            </label>
          </div>

          <div className="mt-2 flex items-center justify-between rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] px-3 py-2 text-[13px]">
            <span className="font-bold text-[#475569]">Subtotal: <b className="text-[#0F172A]">{money(subtotal)}</b></span>
            <span className="font-bold text-[#475569]">Impuesto: <b className="text-[#0F172A]">{money(tax)}</b></span>
            <span className="font-black text-[#059669]">Cambio: {money(change)}</span>
          </div>

          {msg && <div className="mt-2 rounded-lg bg-[#FEF2F2] px-3 py-2 text-[13px] font-bold text-[#B91C1C]">{msg}</div>}

          <div className="mt-3 flex items-stretch gap-3">
            <div className="flex flex-1 flex-col justify-center rounded-xl bg-gradient-to-r from-[#0F1E33] to-[#1B3357] px-4 py-2 text-white">
              <span className="text-[10px] font-black tracking-widest text-[#FDBA74]">TOTAL A COBRAR</span>
              <span className="text-[26px] leading-tight font-black">{money(total)} <span className="text-sm text-[#CBD5E1]">{settings?.business?.currency || 'MXN'}</span></span>
            </div>
            <Btn variant="success" className="min-w-[170px] text-base" icon={<ShoppingCart size={18} />} onClick={doCheckout} disabled={busy}>{busy ? 'Guardando...' : 'COBRAR (F10)'}</Btn>
          </div>
        </Card>
      </div>

      {ticket && (
        <Modal title={`Venta completada - ${ticket.sale?.ticket || ticket.ticket || ''}`} onClose={() => setTicket(null)}>
          <div className="mb-3 text-sm font-semibold text-[#475569]">
            Ticket: <b>{ticket.sale?.ticket || ticket.ticket}</b> · Total: <b>{money(ticket.total ?? ticket.sale?.total)}</b> · Cambio: <b>{money(ticket.change ?? ticket.sale?.change_due)}</b> · Pago: <b>{ticket.sale?.payment_method || payment}</b>
          </div>
          <pre className="max-h-[46vh] overflow-auto rounded-xl border border-[#DCE5F0] bg-white p-4 font-mono text-[16px] leading-snug whitespace-pre">{ticket.text}</pre>
          <div className="mt-4 flex gap-2">
            <Btn icon={<Printer size={16} />} className="min-h-[44px] flex-1" onClick={printCurrentTicket} disabled={printing}>{printing ? 'Imprimiendo...' : 'Imprimir ticket'}</Btn>
            <Btn variant="secondary" className="min-h-[44px]" icon={<Banknote size={16} />} onClick={openDrawer}>Abrir cajón</Btn>
            <Btn variant="secondary" className="min-h-[44px]" onClick={() => setTicket(null)}>Cerrar</Btn>
          </div>
        </Modal>
      )}
    </div>
  );
}
