import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Save, Printer, FolderOpen, Database, RefreshCw, Eye, Info } from 'lucide-react';
import { invoke } from '../api';
import { Btn, Card, SectionTitle, Field, inputCls, Modal } from '../components/ui';

const TABS = ['Negocio', 'Ticket', 'Impresora', 'Extras', 'Respaldos', 'Acerca de'] as const;

export default function SettingsPage({ onSettingsChanged }: any) {
  const [tab, setTab] = useState<string>('Negocio');
  const [settings, setSettings] = useState<any>(null);
  const [printers, setPrinters] = useState<string[]>([]);
  const [dbPathState, setDbPathState] = useState('');
  const [dataDirState, setDataDirState] = useState('');
    const [preview, setPreview] = useState<string | null>(null);
  const [msg, setMsg] = useState('');
  const [appVersion, setAppVersion] = useState('');

  // Formularios por pestaña (cada pestaña guarda solo lo suyo).
  const [biz, setBiz] = useState<any>({});
  const [ticketForm, setTicketForm] = useState<any>({});
  const [printerForm, setPrinterForm] = useState<any>({});
  const [taxForm, setTaxForm] = useState<any>({});
  const [notifForm, setNotifForm] = useState<any>({});

  const load = useCallback(async () => {
    const s = await invoke('settings:get').catch(() => null);
    if (!s) return;
    setSettings(s);
    setBiz({
      name: s.business?.name || 'Punto8', slogan: s.business?.slogan || '', address: s.business?.address || '',
      phone: s.business?.phone || '', whatsapp: s.business?.whatsapp || '', email: s.business?.email || '',
      rfc: s.business?.rfc || '', tax_regime: s.business?.tax_regime || '', currency: s.business?.currency || 'MXN',
      logo_path: s.business?.logo_path || '',
    });
    setTicketForm({
      thank_you: s.business?.thank_you || '¡Gracias por su compra!', ticket_footer: s.business?.ticket_footer || '',
      logo_path: s.business?.logo_path || '',
    });
    setPrinterForm({
      name: s.printer?.name || '', mode: s.printer?.mode || 'gdi',
      paper_width_mm: s.printer?.paper_width_mm || 58, font_size: 14,
      margin_mm: s.printer?.margin_mm ?? 2, print_logo: s.printer?.print_logo !== false,
      auto_print: s.printer?.auto_print !== false, open_cash_drawer: !!s.printer?.open_cash_drawer,
    });
    setTaxForm({
      enabled: !!s.tax?.enabled, rate: String(s.tax?.rate ?? 0),
      included_in_price: s.tax?.included_in_price !== false,
    });
    setNotifForm({
      low_stock: s.notifications?.low_stock !== false,
      expiry: s.notifications?.expiry !== false,
    });
    const [p, d] = await Promise.all([
      invoke('printer:list').catch(() => []),
      invoke('app:dbPath').catch(() => ''),
    ]);
        setPrinters(Array.isArray(p) ? p : []);
    setDbPathState(String(d || ''));
    const v = await invoke('app:version').catch(() => '');
    setAppVersion(String(v || ''));
    const dir = await invoke('app:dataDir').catch(() => '');
    setDataDirState(String(dir || ''));
  }, []);

  useEffect(() => { load(); }, [load]);

  function flash(t: string) {
    setMsg(t);
    window.setTimeout(() => setMsg(''), 2600);
  }

  async function saveSection(section: string, data: any) {
    try {
      await invoke('settings:saveSection', section, data);
      await load();
      flash('Guardado correctamente.');
      onSettingsChanged?.();
    } catch (e: any) { flash(String(e?.message || e)); }
  }

  async function saveBusiness() {
    await saveSection('business', {
      ...biz, name: biz.name?.trim() || 'Punto8', currency: biz.currency?.trim() || 'MXN',
      thank_you: settings?.business?.thank_you || '¡Gracias por su compra!',
      ticket_footer: settings?.business?.ticket_footer || '',
      logo_path: biz.logo_path?.trim() || settings?.business?.logo_path || '',
    });
  }
  async function saveTicket() {
    await saveSection('ticket', {
      thank_you: ticketForm.thank_you?.trim() || '¡Gracias por su compra!',
      ticket_footer: ticketForm.ticket_footer?.trim() || '',
      logo_path: ticketForm.logo_path?.trim() || settings?.business?.logo_path || '',
    });
  }
  async function savePrinter() {
    const data = { ...printerForm, paper_width_mm: Number(printerForm.paper_width_mm || 58), font_size: 14, margin_mm: Number(printerForm.margin_mm ?? 2) };
    await saveSection('printer', data);
    setPrinterForm(data);
  }
  async function saveTax() {
    await saveSection('tax', { enabled: !!taxForm.enabled, rate: parseFloat(taxForm.rate) || 0, included_in_price: !!taxForm.included_in_price });
  }
  async function saveNotifications() {
    await saveSection('notifications', { low_stock: !!notifForm.low_stock, expiry: !!notifForm.expiry });
  }

  function sampleTicket(overrides?: any): Promise<string> {
    const s = {
      business: { ...(settings?.business || {}), ...ticketForm },
      printer: { ...(settings?.printer || {}), ...printerForm, paper_width_mm: Number(printerForm.paper_width_mm || 58), font_size: 14 },
      tax: settings?.tax || {},
    };
    return invoke('ticket:build', {
      business: s.business,
      sale: { ticket: 'P8-DEMO-0001', created_at: new Date().toISOString(), subtotal: 100, discount: 0, tax: 0, total: 100, payment_method: 'Efectivo', received: 100, change_due: 0 },
      items: [{ name: 'Producto demo', quantity: 1, unit_price: 100, line_total: 100 }],
      cashier: 'Administrador', customer: '', settings: s, ...(overrides || {}),
    });
  }

  async function showPreview() {
    setPreview(await sampleTicket());
  }

  async function testPrinter() {
    const text = await sampleTicket();
    const logoPath = String(ticketForm.logo_path || biz.logo_path || settings?.business?.logo_path || '').trim();
    const business = { ...(settings?.business || {}), ...ticketForm, logo_path: logoPath };
    const s = { business, printer: { ...printerForm, paper_width_mm: Number(printerForm.paper_width_mm || 58), font_size: 14, margin_mm: Number(printerForm.margin_mm ?? 2), print_logo: logoPath ? true : printerForm.print_logo }, tax: settings?.tax || {} };
    await invoke('settings:saveSection', 'printer', s.printer).catch(() => {});
    await invoke('settings:saveSection', 'business', { ...(settings?.business || {}), logo_path: logoPath }).catch(() => {});
    onSettingsChanged?.();
    try {
      const r = await invoke('printer:print', { text, settings: s });
      if (r && !r.ok) window.alert(`No se pudo imprimir:\n${r.msg}`);
      else window.alert(r?.msg || 'Ticket enviado.');
    } catch (e: any) { window.alert(String(e?.message || e)); }
  }

  async function doBackup() {
    try { const p = await invoke('store:backup', 'manual'); window.alert(`Respaldo creado:\n${p}`); }
    catch (e: any) { window.alert(String(e?.message || e)); }
  }
  async function restoreBackup() {
    const pathSel = await invoke('dialog:backup').catch(() => null);
    if (!pathSel) return;
    if (!window.confirm('Esto reemplazará la base de datos actual por el respaldo seleccionado. Se creará una copia de seguridad previa. ¿Continuar?')) return;
    try {
      const pre = await invoke('store:restoreBackup', pathSel);
      window.alert(`Respaldo restaurado.\nCopia previa: ${pre}\n\nVuelve a iniciar sesión para continuar.`);
      window.location.reload();
    } catch (e: any) { window.alert(String(e?.message || e)); }
  }
  async function refreshPrinters() {
    const list = await invoke('printer:list').catch(() => []);
    setPrinters(Array.isArray(list) ? list : []);
  }

  const printerOptions = ['', ...printers];
  if (printerForm.name && !printerOptions.includes(printerForm.name)) printerOptions.push(printerForm.name);

  return (
    <div className="flex h-full flex-col p-3">
      <div className="mb-3 flex flex-wrap gap-1.5">
        {TABS.map(t => (
          <button key={t} onClick={() => setTab(t)}
            className={`btn-press rounded-t-xl border px-5 py-2.5 text-[13px] font-extrabold cursor-pointer ${tab === t ? 'border-[#EA580C] bg-gradient-to-r from-[#F97316] to-[#EA580C] text-white' : 'border-[#CBD5E1] bg-[#E2E8F0] text-[#475569] hover:bg-[#F1F5F9]'}`}>
            {t}
          </button>
        ))}
        <span className="flex-1" />
        {msg && <span className="self-center rounded-full bg-[#ECFDF5] px-3 py-1.5 text-xs font-extrabold text-[#047857]">{msg}</span>}
      </div>

      <Card className="min-h-0 flex-1 overflow-auto p-5">
        {tab === 'Negocio' && (
          <div className="max-w-[720px]">
            <SectionTitle>Datos del negocio</SectionTitle>
            <p className="mt-1 mb-4 text-[13px] font-semibold text-[#64748B]">Modifica aquí el nombre comercial, dirección y datos fiscales que aparecen en el sistema y tickets.</p>
            <div className="grid gap-3">
              {([
                ['name', 'Nombre del negocio'], ['slogan', 'Eslogan'], ['address', 'Dirección'], ['phone', 'Teléfono'],
                ['whatsapp', 'WhatsApp'], ['email', 'Correo'], ['rfc', 'RFC'], ['tax_regime', 'Régimen fiscal'], ['currency', 'Moneda'],
              ] as const).map(([k, label]) => (
                <Field key={k} label={label}>
                  <input className={inputCls} value={biz[k] || ''} onChange={e => setBiz((prev: any) => ({ ...prev, [k]: e.target.value }))} />
                </Field>
              ))}
            </div>
            <div className="mt-3">
              <Field label="Logotipo del negocio (PNG/JPG/WEBP)">
                <div className="flex gap-2">
                  <input className={inputCls} value={biz.logo_path || ''} onChange={e => { const v = e.target.value; setBiz((p: any) => ({ ...p, logo_path: v })); setTicketForm((p: any) => ({ ...p, logo_path: v })); }} placeholder="Ruta del logotipo" />
                  <Btn variant="secondary" onClick={async () => { const p = await invoke('dialog:image').catch(() => null); if (p) { setBiz((prev: any) => ({ ...prev, logo_path: p })); setTicketForm((prev: any) => ({ ...prev, logo_path: p })); } }}>Cargar logo...</Btn>
                </div>
              </Field>
              <div className="mt-2 flex h-[70px] items-center rounded-xl border border-dashed border-[#CBD5E1] bg-[#F8FAFC] p-2">
                {biz.logo_path
                  ? <img src={`file:///${String(biz.logo_path).replaceAll('\\', '/')}`} alt="Logotipo" className="max-h-[60px] max-w-[220px] object-contain" onError={(e: any) => { e.currentTarget.style.display = 'none'; }} />
                  : <span className="text-[13px] font-semibold text-[#64748B]">Sin logotipo seleccionado</span>}
              </div>
            </div>
            <div className="mt-5"><Btn variant="success" size="lg" icon={<Save size={16} />} onClick={saveBusiness}>Guardar datos del negocio</Btn></div>
          </div>
        )}

        {tab === 'Ticket' && (
          <div className="max-w-[720px]">
            <SectionTitle>Ticket y marca</SectionTitle>
            <p className="mt-1 mb-4 text-[13px] font-semibold text-[#64748B]">Personaliza los mensajes del comprobante de venta y el logotipo comercial.</p>
            <div className="grid gap-3">
              <Field label="Mensaje de agradecimiento"><input className={inputCls} value={ticketForm.thank_you || ''} onChange={e => setTicketForm((p: any) => ({ ...p, thank_you: e.target.value }))} /></Field>
              <Field label="Pie de ticket extra"><input className={inputCls} value={ticketForm.ticket_footer || ''} onChange={e => setTicketForm((p: any) => ({ ...p, ticket_footer: e.target.value }))} /></Field>
              <Field label="Logotipo (PNG/JPG/WEBP)">
                <div className="flex gap-2">
                  <input className={inputCls} value={ticketForm.logo_path || ''} onChange={e => { const v = e.target.value; setTicketForm((p: any) => ({ ...p, logo_path: v })); setBiz((p: any) => ({ ...p, logo_path: v })); }} placeholder="Ruta del logotipo" />
                  <Btn variant="secondary" onClick={async () => { const p = await invoke('dialog:image').catch(() => null); if (p) { setTicketForm((prev: any) => ({ ...prev, logo_path: p })); setBiz((prev: any) => ({ ...prev, logo_path: p })); } }}>Cargar logo...</Btn>
                </div>
              </Field>
              <div>
                <span className="mb-1.5 block text-[13px] font-bold text-[#334155]">Vista previa</span>
                <div className="flex h-[110px] items-center rounded-xl border border-dashed border-[#CBD5E1] bg-[#F8FAFC] p-2">
                  {ticketForm.logo_path
                    ? <img src={`file:///${String(ticketForm.logo_path).replaceAll('\\', '/')}`} alt="Logotipo" className="max-h-[84px] max-w-[260px] object-contain" onError={(e: any) => { e.currentTarget.style.display = 'none'; }} />
                    : <span className="text-[13px] font-semibold text-[#64748B]">Sin logotipo seleccionado</span>}
                </div>
              </div>
            </div>
            <div className="mt-5 flex flex-wrap gap-2">
              <Btn variant="success" size="lg" icon={<Save size={16} />} onClick={saveTicket}>Guardar diseño de ticket</Btn>
              <Btn size="lg" icon={<Eye size={16} />} onClick={showPreview}>Vista previa de ticket</Btn>
            </div>
          </div>
        )}

        {tab === 'Impresora' && (
          <div className="max-w-[720px]">
            <SectionTitle>Impresora de tickets</SectionTitle>
            <p className="mt-1 mb-4 text-[13px] font-semibold text-[#64748B]">Selecciona una impresora instalada en Windows (USB o red). Punto8 detecta solo impresoras instaladas en Windows.</p>
            <div className="grid gap-3">
              <Field label="Modo de impresión">
                <select className={inputCls} value={printerForm.mode || 'gdi'} onChange={e => setPrinterForm((p: any) => ({ ...p, mode: e.target.value }))}>
                  <option value="gdi">Impresora de Windows - Gráfico compatible (USB / Red)</option>
                  <option value="escpos">Impresora térmica ESC/POS - Directo RAW (impresora instalada en Windows)</option>
                </select>
              </Field>
              <Field label="Impresora instalada en Windows">
                <select className={inputCls} value={printerForm.name || ''} onChange={e => setPrinterForm((p: any) => ({ ...p, name: e.target.value }))}>
                  <option value="">(Impresora predeterminada de Windows)</option>
                  {printerOptions.filter(Boolean).map((n: string) => <option key={n} value={n}>{n}</option>)}
                </select>
              </Field>
              <div>
                <span className="mb-1.5 block text-[13px] font-bold text-[#334155]">Detectadas</span>
                <div className="max-h-[140px] overflow-auto rounded-xl border border-[#DCE5F0]">
                  {printers.length === 0 ? (
                    <div className="px-3 py-3 text-[13px] font-semibold text-[#64748B]">No se detectaron impresoras instaladas en Windows. Conecta una USB y haz clic en "Buscar impresoras".</div>
                  ) : printers.map((n: string) => (
                    <button key={n} onClick={() => setPrinterForm((p: any) => ({ ...p, name: n }))}
                      className={`block w-full px-3 py-2 text-left text-[13px] font-bold cursor-pointer hover:bg-[#FFEDD5] ${printerForm.name === n ? 'bg-[#FFEDD5]' : 'bg-white'}`}>
                      [Windows] {n}
                    </button>
                  ))}
                </div>
              </div>
              <Field label="Ancho de papel">
                <select className={inputCls} value={String(printerForm.paper_width_mm || 58)} onChange={e => setPrinterForm((p: any) => ({ ...p, paper_width_mm: Number(e.target.value) }))}>
                  <option value="58">58 mm (32 columnas)</option>
                  <option value="80">80 mm (48 columnas)</option>
                </select>
              </Field>
              <Field label="Margen (mm)">
                <input type="number" min="0" max="20" step="0.5" className={inputCls} value={printerForm.margin_mm ?? 2} onChange={e => setPrinterForm((p: any) => ({ ...p, margin_mm: e.target.value }))} />
              </Field>
              <label className="flex cursor-pointer items-center gap-2 text-[13px] font-bold text-[#334155]">
                <input type="checkbox" checked={!!printerForm.auto_print} onChange={e => setPrinterForm((p: any) => ({ ...p, auto_print: e.target.checked }))} className="h-4 w-4 accent-[#2563EB]" />
                Imprimir ticket automáticamente al cobrar
              </label>
              <label className="flex cursor-pointer items-center gap-2 text-[13px] font-bold text-[#334155]">
                <input type="checkbox" disabled={printerForm.mode !== 'gdi'} checked={!!printerForm.print_logo} onChange={e => setPrinterForm((p: any) => ({ ...p, print_logo: e.target.checked }))} className="h-4 w-4 accent-[#2563EB]" />
                Incluir logotipo en ticket (modo gráfico Windows)
              </label>
              <label className="flex cursor-pointer items-center gap-2 text-[13px] font-bold text-[#334155]">
                <input type="checkbox" checked={!!printerForm.open_cash_drawer} onChange={e => setPrinterForm((p: any) => ({ ...p, open_cash_drawer: e.target.checked }))} className="h-4 w-4 accent-[#2563EB]" />
                Abrir cajón de dinero al cobrar en efectivo
              </label>
            </div>
            <div className="mt-4 flex flex-wrap gap-2">
              <Btn variant="orange" icon={<RefreshCw size={16} />} onClick={refreshPrinters}>Buscar impresoras</Btn>
              <Btn icon={<Printer size={16} />} onClick={testPrinter}>Probar impresora</Btn>
              <Btn variant="secondary" icon={<Eye size={16} />} onClick={showPreview}>Vista previa ticket</Btn>
            </div>
            <div className="mt-4"><Btn variant="success" size="lg" icon={<Save size={16} />} onClick={savePrinter}>Guardar configuración de impresora</Btn></div>
          </div>
        )}

        {tab === 'Extras' && (
          <div className="max-w-[720px]">
            <SectionTitle>Impuestos</SectionTitle>
            <p className="mt-1 mb-3 text-[13px] font-semibold text-[#64748B]">Activa o ajusta el porcentaje de impuesto según el régimen de tu negocio.</p>
            <div className="grid gap-3">
              <label className="flex cursor-pointer items-center gap-2 text-[13px] font-bold text-[#334155]">
                <input type="checkbox" checked={!!taxForm.enabled} onChange={e => setTaxForm((p: any) => ({ ...p, enabled: e.target.checked }))} className="h-4 w-4 accent-[#2563EB]" />
                Habilitar impuesto
              </label>
              <Field label="Tasa (%)">
                <input type="number" min="0" max="100" step="0.01" className={inputCls} value={taxForm.rate ?? 0} onChange={e => setTaxForm((p: any) => ({ ...p, rate: e.target.value }))} />
              </Field>
              <label className="flex cursor-pointer items-center gap-2 text-[13px] font-bold text-[#334155]">
                <input type="checkbox" checked={!!taxForm.included_in_price} onChange={e => setTaxForm((p: any) => ({ ...p, included_in_price: e.target.checked }))} className="h-4 w-4 accent-[#2563EB]" />
                El precio ya incluye impuesto
              </label>
            </div>
            <div className="mt-4"><Btn variant="success" size="lg" icon={<Save size={16} />} onClick={saveTax}>Guardar configuración de impuestos</Btn></div>

            <div className="mt-6 border-t border-[#DCE5F0] pt-4">
              <SectionTitle>Notificaciones</SectionTitle>
              <p className="mt-1 mb-3 text-[13px] font-semibold text-[#64748B]">Elige qué avisos quieres ver en la pantalla Resumen. Si desactivas un aviso, su lista deja de mostrarse.</p>
              <div className="grid gap-3">
                <label className="flex cursor-pointer items-center gap-2 text-[13px] font-bold text-[#334155]">
                  <input type="checkbox" checked={!!notifForm.low_stock} onChange={e => setNotifForm((p: any) => ({ ...p, low_stock: e.target.checked }))} className="h-4 w-4 accent-[#2563EB]" />
                  Avisar productos con existencia en el stock mínimo
                </label>
                <label className="flex cursor-pointer items-center gap-2 text-[13px] font-bold text-[#334155]">
                  <input type="checkbox" checked={!!notifForm.expiry} onChange={e => setNotifForm((p: any) => ({ ...p, expiry: e.target.checked }))} className="h-4 w-4 accent-[#2563EB]" />
                  Avisar productos próximos a caducar o vencidos
                </label>
              </div>
              <div className="mt-4"><Btn variant="success" size="lg" icon={<Save size={16} />} disabled={!settings} onClick={saveNotifications}>Guardar notificaciones</Btn></div>
            </div>
          </div>
        )}

        {tab === 'Acerca de' && (
          <div className="max-w-[720px]">
            <SectionTitle>Acerca de Punto8</SectionTitle>
            <p className="mt-1 mb-4 text-[13px] font-semibold text-[#64748B]">Información del software y contacto.</p>
            <div className="grid gap-3">
              <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-4 text-[13px] font-semibold text-[#475569]">
                <div>Punto8 — Sistema punto de venta</div>
                <div className="mt-1">Versión: {appVersion || '1.0.6'}</div>
              </div>
              <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-4 text-[13px] font-semibold text-[#475569]">
                <div>Software desarrollado por Nathanael Pacheco</div>
                <div className="mt-1">Para contactarnos, comunícate al WhatsApp: 986 110 7921</div>
              </div>
            </div>
          </div>
        )}

        {tab === 'Respaldos' && (
          <div className="max-w-[720px]">
            <SectionTitle>Datos y respaldos</SectionTitle>
            <p className="mt-1 mb-4 text-[13px] font-semibold text-[#64748B]">Genera copias de seguridad de tus productos, ventas y caja, o restaura un respaldo previo.</p>
            <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-3 text-[13px] font-semibold break-all text-[#475569]">
              Base de datos local: {dbPathState || '...'}
            </div>
            <div className="mt-4 flex flex-wrap gap-2">
              <Btn size="lg" icon={<Save size={16} />} onClick={doBackup}>Crear respaldo ahora</Btn>
              <Btn variant="secondary" size="lg" icon={<FolderOpen size={16} />} onClick={() => invoke('app:openFolder', dataDirState).catch(() => {})}>Abrir carpeta de datos</Btn>
              <Btn variant="orange" size="lg" icon={<Database size={16} />} onClick={restoreBackup}>Restaurar respaldo...</Btn>
            </div>
            <p className="mt-3 text-[13px] font-semibold text-[#64748B]">Los respaldos guardan toda tu información local. La restauración crea una copia previa automática antes de reemplazar la base.</p>
          </div>
        )}
      </Card>

      {preview !== null && (
        <Modal title="Vista previa de ticket" onClose={() => setPreview(null)}>
          <pre className="max-h-[58vh] overflow-auto rounded-xl border border-[#DCE5F0] bg-white p-4 font-mono text-[16px] leading-snug whitespace-pre">{preview}</pre>
          <div className="mt-4 flex justify-end"><Btn variant="secondary" onClick={() => setPreview(null)}>Cerrar</Btn></div>
        </Modal>
      )}
    </div>
  );
}
