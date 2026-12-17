import React, { useCallback, useEffect, useState } from 'react';
import { Plus, Pencil, KeyRound, Trash2, ShieldAlert, Users, RotateCcw, Wrench, FlaskConical, Eraser } from 'lucide-react';
import { invoke } from '../api';
import { Btn, Card, SectionTitle, Field, Modal, inputCls } from '../components/ui';

function PromptModal({ title, label, onClose, onSubmit, danger }: any) {
  const [value, setValue] = useState('');
  const [err, setErr] = useState('');
  async function submit() {
    try { const r = await onSubmit(value); if (r === false) return; onClose(); }
    catch (e: any) { setErr(String(e?.message || e)); }
  }
  return (
    <Modal title={title} onClose={onClose}>
      <Field label={label}>
        <input autoFocus type="password" className={inputCls} value={value} onChange={e => setValue(e.target.value)}
          onKeyDown={e => { if (e.key === 'Enter') submit(); }} />
      </Field>
      {err && <div className="mt-3 rounded-lg bg-[#FEF2F2] px-3 py-2 text-[13px] font-bold break-words whitespace-pre-line text-[#B91C1C]">{err}</div>}
      <div className="mt-5 flex justify-end gap-2">
        <Btn variant="secondary" onClick={onClose}>Cancelar</Btn>
        <Btn variant={danger ? 'danger' : 'success'} onClick={submit}>Continuar</Btn>
      </div>
    </Modal>
  );
}

export function MasterKeyPrompt({ mode, onClose, onOk }: { mode: 'init' | 'enter'; onClose: () => void; onOk: () => void }) {
  const [p1, setP1] = useState('');
  const [p2, setP2] = useState('');
  const [err, setErr] = useState('');
  const [busy, setBusy] = useState(false);

  async function submitInit() {
    setErr('');
    if (!p1 || p1.length < 4) { setErr('La clave debe tener al menos 4 caracteres.'); return; }
    if (p1 !== p2) { setErr('Las claves no coinciden.'); return; }
    setBusy(true);
    try { await invoke('security:initMaster', p1); onOk(); }
    catch (e: any) { setErr(String(e?.message || e)); }
    finally { setBusy(false); }
  }
  async function submitEnter() {
    setErr(''); setBusy(true);
    try { await invoke('security:verifyMaster', p1); onOk(); }
    catch (e: any) { setErr(String(e?.message || e)); }
    finally { setBusy(false); }
  }

  if (mode === 'init') {
    return (
      <Modal title="Configurar clave maestra" onClose={onClose}>
        <p className="mb-3 text-[13px] font-semibold text-[#64748B]">Crea la clave maestra. Se pedirá para acceder al panel interno y activar modo de edición.</p>
        <div className="grid gap-3">
          <Field label="Nueva clave maestra"><input autoFocus type="password" className={inputCls} value={p1} onChange={e => setP1(e.target.value)} /></Field>
          <Field label="Confirmar clave"><input type="password" className={inputCls} value={p2} onChange={e => setP2(e.target.value)} onKeyDown={e => { if (e.key === 'Enter') submitInit(); }} /></Field>
        </div>
        {err && <div className="mt-3 rounded-lg bg-[#FEF2F2] px-3 py-2 text-[13px] font-bold text-[#B91C1C]">{err}</div>}
        <div className="mt-5 flex justify-end gap-2"><Btn variant="secondary" onClick={onClose}>Cancelar</Btn><Btn variant="success" disabled={busy} onClick={submitInit}>{busy ? 'Guardando...' : 'Guardar'}</Btn></div>
      </Modal>
    );
  }
  return (
    <Modal title="Panel interno" onClose={onClose}>
      <div className="grid gap-3">
        <Field label="Ingresa la clave maestra:"><input autoFocus type="password" className={inputCls} value={p1} onChange={e => setP1(e.target.value)} onKeyDown={e => { if (e.key === 'Enter') submitEnter(); }} /></Field>
      </div>
      {err && <div className="mt-3 rounded-lg bg-[#FEF2F2] px-3 py-2 text-[13px] font-bold whitespace-pre-line text-[#B91C1C]">{err}</div>}
      <div className="mt-5 flex justify-end gap-2"><Btn variant="secondary" onClick={onClose}>Cancelar</Btn><Btn variant="success" disabled={busy} onClick={submitEnter}>{busy ? 'Verificando...' : 'Entrar'}</Btn></div>
    </Modal>
  );
}

export function SecretPanel({ user, editMode, onToggleEdit, onClose, onOpenUsers, onResetDone }: any) {
  const [changeOpen, setChangeOpen] = useState(false);
  const [cur, setCur] = useState('');
  const [next, setNext] = useState('');
  const [next2, setNext2] = useState('');
  const [err, setErr] = useState('');
  const [info, setInfo] = useState('Cargando...');
  const [hwState, setHwState] = useState<any>(null);
  const [demo, setDemo] = useState<any>(null);
  const [demoBusy, setDemoBusy] = useState(false);
  const [resetOpen, setResetOpen] = useState(false);
  const [resetText, setResetText] = useState('');
  const [resetErr, setResetErr] = useState('');

  useEffect(() => {
    (async () => {
      try {
        const [s, st] = await Promise.all([
          invoke('settings:get').catch(() => null),
          invoke('security:masterState').catch(() => null),
        ]);
        const dbp = await invoke('app:dbPath').catch(() => '');
        setHwState(st);
        setInfo(
          `Versión: 1.0.0\nBase de datos: ${dbp}\nHWID registrado: ${s?.security?.hwid ? 'Sí' : 'No'}\nClave maestra configurada: ${s?.security?.master_key_initialized ? 'Sí' : 'No'}\nModo edición activo: ${editMode ? 'Sí' : 'No'}`,
        );
        try { setDemo(await invoke('store:demoCounts')); } catch { /* noop */ }
      } catch { setInfo('Sin información.'); }
    })();
  }, [editMode]);

  async function submitChange() {
    setErr('');
    if (next.length < 4 || next !== next2) { setErr('Verifica la nueva clave (mínimo 4 caracteres y confirmación igual).'); return; }
    try { await invoke('security:changeMaster', cur, next); window.alert('Clave maestra actualizada.'); setChangeOpen(false); }
    catch (e: any) { setErr(String(e?.message || e)); }
  }

  async function doSeedDemo() {
    if (!window.confirm('Esto agregara productos, clientes, proveedores, compras, ventas y caja de PRUEBA (marcados DEMO). No borra nada tuyo. ¿Continuar?')) return;
    setDemoBusy(true);
    try {
      const r = await invoke('store:seedDemo');
      setDemo(r.after);
      window.alert('Datos de prueba listos.\nProductos demo: ' + r.after.products + '\nVentas demo: ' + r.after.sales + '\nCompras demo: ' + r.after.purchases + '\nClientes demo: ' + r.after.customers + '\nProveedores demo: ' + r.after.suppliers + (r.created.cash_opened ? '\n\nSe abrio una caja de prueba con fondo $500.' : ''));
      onResetDone?.();
    } catch (e: any) { window.alert(String(e?.message || e)); }
    finally { setDemoBusy(false); }
  }

  async function doClearDemo() {
    if (!window.confirm('Esto borrara SOLO los datos de prueba (DEMO). Tus productos y ventas reales quedan intactos. Se crea respaldo previo. ¿Continuar?')) return;
    setDemoBusy(true);
    try {
      const r = await invoke('store:clearDemo');
      setDemo({ products: 0, sales: 0, customers: 0, suppliers: 0, purchases: 0 });
      window.alert('Datos de prueba borrados.\nRespaldo previo: ' + r.backupPath + '\nTus datos reales quedaron intactos.');
      onResetDone?.();
    } catch (e: any) { window.alert(String(e?.message || e)); }
    finally { setDemoBusy(false); }
  }

  function doReset() {
    if (!window.confirm('Esta acción eliminará los datos comerciales del negocio (productos, ventas, compras, proveedores, caja, inventario y usuarios). Se conservará la cuenta de administrador y el esquema. ¿Continuar?')) return;
    setResetText(''); setResetErr(''); setResetOpen(true);
  }

  async function confirmReset() {
    if (resetText.trim().toUpperCase() !== 'RESTABLECER') { setResetErr('Escribe RESTABLECER para confirmar.'); return; }
    try {
      const backup = await invoke('store:resetBusiness');
      setResetOpen(false);
      window.alert(`Datos comerciales eliminados.\nRespaldo previo: ${backup}\n\nSe conservaron las cuentas de administrador.`);
      onResetDone?.();
      onClose();
    } catch (e: any) { setResetErr(String(e?.message || e)); }
  }

  return (
    <Modal title="Panel interno" onClose={onClose} wide>
      <div className="mb-4">
        <h3 className="text-xl font-black text-[#0F1E33]">Herramientas internas</h3>
        <p className="text-[13px] font-semibold text-[#64748B]">Acciones protegidas por clave maestra.</p>
      </div>
      <Card className="p-5">
        <div className="grid gap-3">
          <Btn size="lg" icon={<Wrench size={16} />} onClick={() => { onToggleEdit(); onClose(); }}>{editMode ? 'Desactivar modo de edición' : 'Activar / desactivar modo de edición'}</Btn>
          <Btn variant="secondary" size="lg" icon={<KeyRound size={16} />} onClick={() => setChangeOpen(true)}>Cambiar clave maestra</Btn>
          <Btn variant="secondary" size="lg" icon={<Users size={16} />} onClick={() => { onClose(); onOpenUsers?.(); }}>Administrar usuarios (Ctrl+M)</Btn>
          <Btn size="lg" icon={<FlaskConical size={16} />} disabled={demoBusy} onClick={doSeedDemo}>Cargar datos de prueba (demo)</Btn>
          <Btn variant="secondary" size="lg" icon={<Eraser size={16} />} disabled={demoBusy} onClick={doClearDemo}>Borrar solo datos de prueba</Btn>
          <Btn variant="danger" size="lg" icon={<RotateCcw size={16} />} onClick={doReset}>Restablecer datos comerciales (dejar limpio para entrega)</Btn>
          {demo && (demo.products > 0 || demo.sales > 0) && (
            <div className="rounded-xl border border-[#F2D78A] bg-[#FFF7DB] px-3 py-2 text-[13px] font-bold text-[#9A6700]">Datos de prueba activos: {demo.products} productos, {demo.sales} ventas, {demo.purchases} compras. Usa «Borrar solo datos de prueba» para quitarlos.</div>
          )}
          <div>
            <span className="mb-1 block text-[13px] font-bold text-[#334155]">Información</span>
            <pre className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-3 font-mono text-xs whitespace-pre-wrap text-[#334155]">{info}{hwState ? '' : ''}</pre>
          </div>
        </div>
      </Card>
      {changeOpen && (
        <Modal title="Cambiar clave maestra" onClose={() => setChangeOpen(false)}>
          <div className="grid gap-3">
            <Field label="Clave actual"><input type="password" className={inputCls} value={cur} onChange={e => setCur(e.target.value)} /></Field>
            <Field label="Nueva clave"><input type="password" className={inputCls} value={next} onChange={e => setNext(e.target.value)} /></Field>
            <Field label="Confirmar nueva clave"><input type="password" className={inputCls} value={next2} onChange={e => setNext2(e.target.value)} /></Field>
          </div>
          {err && <div className="mt-3 rounded-lg bg-[#FEF2F2] px-3 py-2 text-[13px] font-bold text-[#B91C1C]">{err}</div>}
          <div className="mt-5 flex justify-end gap-2"><Btn variant="secondary" onClick={() => setChangeOpen(false)}>Cancelar</Btn><Btn variant="success" onClick={submitChange}>Guardar</Btn></div>
        </Modal>
      )}
      {resetOpen && (
        <Modal title="Confirmar restablecimiento" onClose={() => setResetOpen(false)}>
          <p className="mb-3 text-[13px] font-semibold text-[#475569]">Se borrarán los datos comerciales y se conservará la cuenta de administrador. Se crea un respaldo antes de borrar.</p>
          <Field label="Escribe RESTABLECER para confirmar">
            <input autoFocus className={inputCls} value={resetText} onChange={e => setResetText(e.target.value)}
              onKeyDown={e => { if (e.key === 'Enter') confirmReset(); }} />
          </Field>
          {resetErr && <div className="mt-3 rounded-lg bg-[#FEF2F2] px-3 py-2 text-[13px] font-bold text-[#B91C1C]">{resetErr}</div>}
          <div className="mt-5 flex justify-end gap-2">
            <Btn variant="secondary" onClick={() => setResetOpen(false)}>Cancelar</Btn>
            <Btn variant="danger" onClick={confirmReset}>Restablecer</Btn>
          </div>
        </Modal>
      )}
    </Modal>
  );
}

export function UserAdmin({ onClose }: any) {
  const [rows, setRows] = useState<any[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [form, setForm] = useState<any>(undefined); // undefined cerrado, null nuevo, row editar
  const [pwOpen, setPwOpen] = useState(false);
  const [nonce, setNonce] = useState(0);

  const load = useCallback(async () => {
    setRows(await invoke('users:list').catch(() => []));
  }, []);
  useEffect(() => { load(); }, [load, nonce]);

  const selected = rows.find(r => r.id === selectedId) || null;
  const roleLabel = (r: string) => ({ developer: 'Administrador', admin: 'Administrador', cashier: 'Cajero' } as any)[r] || r;

  async function remove() {
    if (!selected) return;
    if (selected.is_system) { window.alert('La cuenta de administrador no se puede eliminar.'); return; }
    if (!window.confirm(`¿Eliminar a ${selected.username}?`)) return;
    try { await invoke('users:delete', selected.id); setNonce(n => n + 1); }
    catch (e: any) { window.alert(String(e?.message || e)); }
  }

  return (
    <Modal title="Administración de usuarios" onClose={onClose} wide>
      <p className="mb-3 text-[13px] font-semibold text-[#64748B]">Crea y administra cuentas del sistema. Esta ventana es solo para administradores.</p>
      <div className="mb-3 flex flex-wrap gap-2">
        <Btn icon={<Plus size={16} />} onClick={() => setForm(null)}>Nuevo usuario</Btn>
        <Btn variant="secondary" icon={<Pencil size={16} />} onClick={() => selected && setForm(selected)}>Editar</Btn>
        <Btn variant="secondary" icon={<KeyRound size={16} />} onClick={() => selected && setPwOpen(true)}>Cambiar contraseña</Btn>
        <Btn variant="danger" icon={<Trash2 size={16} />} onClick={remove}>Eliminar</Btn>
      </div>
      <Card className="p-3">
        <div className="max-h-[46vh] overflow-auto">
          <table className="w-full border-collapse text-left text-[13px]">
            <thead><tr className="bg-[#0F1E33]">{['ID', 'Usuario', 'Nombre', 'Rol', 'Activo', 'Sistema'].map(h => <th key={h} className="px-2 py-2.5 text-[11px] font-extrabold tracking-wider text-white uppercase">{h}</th>)}</tr></thead>
            <tbody>
              {rows.length === 0 && <tr><td colSpan={6} className="px-3 py-8 text-center text-[#64748B]">Sin usuarios.</td></tr>}
              {rows.map(r => (
                <tr key={r.id} onClick={() => setSelectedId(r.id)} onDoubleClick={() => setForm(r)}
                  className={`cursor-pointer border-b border-[#EDF2F7] ${r.id === selectedId ? 'bg-[#FFEDD5]' : 'bg-white hover:bg-[#F8FAFC]'}`}>
                  <td className="px-2 py-2">{r.id}</td><td className="px-2 py-2 font-bold">{r.username}</td>
                  <td className="max-w-[200px] truncate px-2 py-2" title={r.display_name || ''}>{r.display_name || ''}</td>
                  <td className="px-2 py-2">{roleLabel(r.role)}</td>
                  <td className="px-2 py-2">{r.active ? 'Sí' : 'No'}</td>
                  <td className="px-2 py-2">{r.is_system ? 'Sí' : 'No'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
      <div className="mt-4 flex justify-end"><Btn variant="secondary" onClick={onClose}>Cerrar</Btn></div>

      {form !== undefined && (
        <UserForm initial={form} onClose={() => setForm(undefined)} onSaved={() => { setForm(undefined); setNonce(n => n + 1); }} />
      )}
      {pwOpen && selected && (
        <PasswordForm user={selected} onClose={() => setPwOpen(false)} />
      )}
    </Modal>
  );
}

function UserForm({ initial, onClose, onSaved }: any) {
  const isNew = !initial;
  const [username, setUsername] = useState(initial?.username || '');
  const [name, setName] = useState(initial?.display_name || initial?.username || '');
  const [role, setRole] = useState(initial ? (initial.role === 'cashier' ? 'cashier' : 'admin') : 'admin');
  const [active, setActive] = useState(initial ? !!initial.active : true);
  const [pw1, setPw1] = useState('');
  const [pw2, setPw2] = useState('');
  const [err, setErr] = useState('');
  const isSystem = !!initial?.is_system;

  async function save() {
    setErr('');
    try {
      if (isNew) {
        if (pw1 !== pw2) { setErr('Las contraseñas no coinciden.'); return; }
        await invoke('users:create', { username: username.trim(), password: pw1, role, display_name: name.trim() });
      } else {
        const newRole = isSystem ? initial.role : role;
        await invoke('users:update', initial.id, { display_name: name.trim(), role: newRole, active: isSystem ? true : active });
      }
      onSaved();
    } catch (e: any) { setErr(String(e?.message || e)); }
  }

  return (
    <Modal title={isNew ? 'Nuevo usuario' : 'Editar usuario'} onClose={onClose}>
      <div className="grid gap-3">
        <Field label="Usuario">
          {isNew ? <input className={inputCls} value={username} onChange={e => setUsername(e.target.value)} /> : <span className="font-bold text-[#0F1E33]">{initial.username}</span>}
        </Field>
        <Field label="Nombre visible"><input className={inputCls} value={name} onChange={e => setName(e.target.value)} /></Field>
        <Field label="Rol">
          <select className={inputCls} disabled={isSystem} value={role} onChange={e => setRole(e.target.value)}>
            <option value="admin">Administrador del negocio</option>
            <option value="cashier">Cajero</option>
          </select>
        </Field>
        {!isNew && (
          <label className="flex cursor-pointer items-center gap-2 text-[13px] font-bold text-[#334155]">
            <input type="checkbox" disabled={isSystem} checked={active} onChange={e => setActive(e.target.checked)} className="h-4 w-4 accent-[#2563EB]" />
            Usuario activo
          </label>
        )}
        {isNew && (
          <>
            <Field label="Contraseña"><input type="password" className={inputCls} value={pw1} onChange={e => setPw1(e.target.value)} /></Field>
            <Field label="Confirmar contraseña"><input type="password" className={inputCls} value={pw2} onChange={e => setPw2(e.target.value)} /></Field>
          </>
        )}
      </div>
      {isSystem && <p className="mt-2 flex items-center gap-1.5 text-xs font-bold text-[#92400E]"><ShieldAlert size={14} /> La cuenta de sistema conserva su rol y no se puede desactivar.</p>}
      {err && <div className="mt-3 rounded-lg bg-[#FEF2F2] px-3 py-2 text-[13px] font-bold text-[#B91C1C]">{err}</div>}
      <div className="mt-5 flex justify-end gap-2"><Btn variant="secondary" onClick={onClose}>Cancelar</Btn><Btn variant="success" onClick={save}>Guardar</Btn></div>
    </Modal>
  );
}

function PasswordForm({ user, onClose }: any) {
  const [p1, setP1] = useState('');
  const [p2, setP2] = useState('');
  const [err, setErr] = useState('');
  async function saveStep() {
    if (p1 !== p2) { setErr('Las contraseñas no coinciden.'); return; }
    try { await invoke('users:setPassword', user.id, p1); window.alert('Contraseña actualizada.'); onClose(); }
    catch (e: any) { setErr(String(e?.message || e)); }
  }
  return (
    <Modal title="Cambiar contraseña" onClose={onClose}>
      <div className="grid gap-3">
        <Field label={`Nueva contraseña para ${user.username}`}><input type="password" className={inputCls} value={p1} onChange={e => setP1(e.target.value)} /></Field>
        <Field label="Confirmar contraseña"><input type="password" className={inputCls} value={p2} onChange={e => setP2(e.target.value)} onKeyDown={e => { if (e.key === 'Enter') saveStep(); }} /></Field>
      </div>
      {err && <div className="mt-3 rounded-lg bg-[#FEF2F2] px-3 py-2 text-[13px] font-bold text-[#B91C1C]">{err}</div>}
      <div className="mt-5 flex justify-end gap-2"><Btn variant="secondary" onClick={onClose}>Cancelar</Btn><Btn variant="success" onClick={saveStep}>Guardar</Btn></div>
    </Modal>
  );
}
