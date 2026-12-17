import React, { useEffect, useState } from 'react';
import { Eye, EyeOff, Lock } from 'lucide-react';
import { invoke } from '../api';

export default function Login({ onLogin }: { onLogin: (u: any) => void }) {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [show, setShow] = useState(false);
  const [remember, setRemember] = useState(false);
  const [msg, setMsg] = useState(' ');
  const [busy, setBusy] = useState(false);
  const [fails, setFails] = useState(0);
  const [nextAllowed, setNextAllowed] = useState(0);

  useEffect(() => {
    (async () => {
      try {
        const saved = await invoke('auth:savedLogin');
        if (saved) {
          setRemember(!!saved.remember);
          if (saved.remember) {
            if (saved.username) setUsername(saved.username);
            if (saved.password) setPassword(saved.password);
          }
        } else {
          const s = await invoke('settings:get').catch(() => null);
          const login = s?.login || {};
          setRemember(!!login.remember);
          if (login.remember && login.saved_username) setUsername(login.saved_username);
        }
      } catch { /* noop */ }
    })();
  }, []);

  async function submit(e?: React.FormEvent) {
    e?.preventDefault();
    setMsg(' ');
    if (Date.now() < nextAllowed) {
      setMsg('Espera unos segundos antes de intentar de nuevo.');
      return;
    }
    if (!username.trim() || !password) { setMsg('Ingresa usuario y contraseña.'); return; }
    setBusy(true);
    try {
      const u = await invoke('auth:login', username.trim(), password, remember);
      setFails(0);
      onLogin(u);
    } catch (err: any) {
      const nf = fails + 1;
      const delay = Math.min(60, 2 ** Math.min(nf - 1, 6));
      setFails(nf);
      setNextAllowed(Date.now() + delay * 1000);
      setMsg(String(err?.message || err));
    } finally { setBusy(false); }
  }

  return (
    <div className="flex h-full items-center justify-center bg-[#ECF1F8] p-4">
      <form onSubmit={submit} className="w-full max-w-[420px] rounded-2xl border border-[#D8E2EE] bg-white p-8 shadow-xl">
        <div className="mb-1 flex flex-col items-center text-center">
          <div className="mb-3 flex h-16 w-16 items-center justify-center rounded-2xl bg-gradient-to-br from-[#0F1E33] to-[#1B3357] text-white">
            <Lock size={28} />
          </div>
          <h1 className="text-[28px] leading-tight font-black tracking-tight text-[#0F1E33]">Punto8</h1>
          <p className="text-[13px] font-semibold text-[#64748B]">Sistema punto de venta</p>
        </div>

        <label className="mt-5 block">
          <span className="mb-1.5 block text-[13px] font-bold text-[#334155]">Usuario</span>
          <input value={username} onChange={e => setUsername(e.target.value)} placeholder="Usuario" autoComplete="username"
            className="h-[42px] w-full rounded-xl border border-[#CBD5E1] bg-white px-3 text-sm focus:border-[#2563EB] focus:ring-2 focus:ring-[#2563EB]/20" />
        </label>

        <label className="mt-3 block">
          <span className="mb-1.5 block text-[13px] font-bold text-[#334155]">Contraseña</span>
          <div className="flex gap-2">
            <input value={password} onChange={e => setPassword(e.target.value)} placeholder="Contraseña" type={show ? 'text' : 'password'} autoComplete="current-password"
              className="h-[42px] min-w-0 flex-1 rounded-xl border border-[#CBD5E1] bg-white px-3 text-sm focus:border-[#2563EB] focus:ring-2 focus:ring-[#2563EB]/20" />
            <button type="button" onClick={() => setShow(!show)}
              className="btn-press inline-flex h-[42px] w-[96px] shrink-0 items-center justify-center gap-1.5 rounded-xl border border-[#DCE5F0] bg-white text-[13px] font-bold text-[#334155] cursor-pointer hover:bg-[#F8FAFC]">
              {show ? <EyeOff size={15} /> : <Eye size={15} />}
              {show ? 'Ocultar' : 'Mostrar'}
            </button>
          </div>
        </label>

        <label className="mt-3 flex cursor-pointer items-center gap-2 text-[13px] font-semibold text-[#334155]">
          <input type="checkbox" checked={remember} onChange={e => setRemember(e.target.checked)} className="h-4 w-4 accent-[#2563EB]" />
          Recordar usuario en este equipo
        </label>

        <div className="mt-2 min-h-[20px] text-[13px] font-semibold text-[#DC2626]">{msg}</div>

        <button type="submit" disabled={busy}
          className="btn-press mt-2 h-12 w-full rounded-xl bg-gradient-to-r from-[#F97316] to-[#EA580C] text-sm font-black text-white cursor-pointer hover:brightness-110 disabled:opacity-60">
          {busy ? 'Verificando...' : 'Iniciar sesión'}
        </button>
      </form>
    </div>
  );
}
