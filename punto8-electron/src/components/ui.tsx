import React from 'react';
import { Search, Plus, Pencil, Trash2, Save, X, Printer, Download, Minus } from 'lucide-react';
import { money, num, formatDatetimeEs } from '../lib';

export function Btn({ variant = 'primary', size = 'md', icon, children, className = '', ...rest }: any) {
  const variants: Record<string, string> = {
    primary: 'bg-[#2563EB] text-white hover:bg-[#1D4ED8]',
    success: 'bg-[#059669] text-white hover:bg-[#047857]',
    danger: 'bg-[#FEF2F2] text-[#B91C1C] border border-[#FECACA] hover:bg-[#FEE2E2]',
    secondary: 'bg-white text-[#334155] border border-[#DCE5F0] hover:bg-[#F8FAFC]',
    orange: 'bg-gradient-to-r from-[#F97316] to-[#EA580C] text-white hover:brightness-110',
    gold: 'bg-[#F59E0B] text-[#451A03] hover:bg-[#D97706]',
  };
  const sizes: Record<string, string> = {
    sm: 'h-9 px-3 text-[13px]',
    md: 'h-11 px-4 text-[13px]',
    lg: 'h-12 px-5 text-sm',
  };
  return (
    <button
      {...rest}
      className={`btn-press inline-flex items-center justify-center gap-2 rounded-xl font-extrabold cursor-pointer select-none ${variants[variant] || variants.primary} ${sizes[size] || sizes.md} ${className}`}
    >
      {icon}
      {children}
    </button>
  );
}

export function IconBtn({ icon, label, onClick, danger }: any) {
  return (
    <button
      title={label}
      onClick={onClick}
      className={`btn-press inline-flex h-9 w-9 items-center justify-center rounded-lg border cursor-pointer ${danger ? 'border-[#FECACA] bg-[#FEF2F2] text-[#B91C1C] hover:bg-[#FEE2E2]' : 'border-[#DCE5F0] bg-white text-[#334155] hover:bg-[#F8FAFC]'}`}
    >
      {icon}
    </button>
  );
}

export { Search, Plus, Pencil, Trash2, Save, X, Printer, Download, Minus };

export function Field({ label, children, hint }: any) {
  return (
    <label className="block">
      <span className="mb-1.5 block text-[13px] font-bold text-[#334155]">{label}</span>
      {children}
      {hint ? <span className="mt-1 block text-xs text-[#64748B]">{hint}</span> : null}
    </label>
  );
}

export const inputCls = 'h-11 w-full rounded-xl border border-[#CBD5E1] bg-white px-3 text-sm text-[#0F172A] placeholder:text-[#94A3B8] focus:border-[#2563EB] focus:ring-2 focus:ring-[#2563EB]/20';
export const selectCls = inputCls;

export function Card({ children, className = '', style }: any) {
  return <div style={style} className={`rounded-2xl border border-[#D8E2EE] bg-white shadow-[0_1px_2px_rgba(15,30,51,0.04)] ${className}`}>{children}</div>;
}

export function SectionTitle({ children }: any) {
  return <h3 className="text-base font-black text-[#0F1E33]">{children}</h3>;
}

export function KpiCard({ label, value, accent, icon }: any) {
  return (
    <Card className="relative overflow-hidden p-4">
      <div className="absolute inset-x-0 top-0 h-1" style={{ background: accent }} />
      <div className="flex items-start justify-between gap-2">
        <span className="text-[11px] font-black tracking-wide text-[#64748B] uppercase">{label}</span>
        <span style={{ color: accent }}>{icon}</span>
      </div>
      <div className="mt-2 truncate text-2xl font-black" style={{ color: accent }} title={String(value)}>{value}</div>
    </Card>
  );
}

export function Table({ headers, rows, empty = 'Sin registros.' }: { headers: string[]; rows: any[][]; empty?: string }) {
  return (
    <div className="overflow-auto rounded-xl border border-[#D7E2EF]">
      <table className="w-full border-collapse text-left text-[13px]">
        <thead>
          <tr className="bg-[#0F1E33]">
            {headers.map((h, i) => (
              <th key={i} className="px-2 py-2.5 text-[11px] font-extrabold tracking-wider text-white uppercase">{h}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.length === 0 ? (
            <tr><td colSpan={headers.length} className="px-3 py-8 text-center text-[#64748B]">{empty}</td></tr>
          ) : rows.map((r, i) => (
            <tr key={i} className={`border-b border-[#EDF2F7] ${i % 2 ? 'bg-[#F8FAFC]' : 'bg-white'} hover:bg-[#FFEDD5]`}>
              {r.map((c: any, j: number) => (
                <td key={j} className={`max-w-[320px] truncate px-2 py-2 ${j > 0 && typeof c === 'object' && c?.right ? 'text-right' : ''} ${c && typeof c === 'object' ? c.cls || '' : ''}`}>
                  {c && typeof c === 'object' ? c.node : c}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function cell(v: any, right = false) {
  if (v instanceof Date) return { node: formatDatetimeEs(v), right };
  if (typeof v === 'number') {
    return { node: right ? money(v) : num(v), right };
  }
  return { node: v === null || v === undefined ? '' : String(v), right };
}
export function moneyCell(v: any) { return { node: money(Number(v || 0)), right: true }; }
export function dateCell(v: any) { return { node: v ? formatDatetimeEs(v) : '', right: false }; }

export function BarChart({ data }: { data: Array<{ label: string; value: number; color: string }> }) {
  const max = Math.max(1, ...data.map(d => Math.abs(d.value || 0)));
  const fmt = (v: number) => (Math.abs(v) >= 1000 ? `$${v.toLocaleString('en-US', { maximumFractionDigits: 0 })}` : `$${v.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`);
  if (!data.length || data.every(d => !d.value)) {
    return <div className="flex h-full min-h-[150px] items-center justify-center text-sm font-bold text-[#94A3B8]">Sin datos todavía</div>;
  }
  return (
    <div className="flex h-full min-h-[150px] items-end justify-around gap-3 px-4 pt-6 pb-2">
      {data.map((d, i) => (
        <div key={i} className="flex w-full max-w-[90px] flex-col items-center gap-1.5">
          <div className="text-[11px] font-extrabold whitespace-nowrap text-[#0F1E33]">{fmt(d.value || 0)}</div>
          <div className="w-full rounded-t-lg" style={{ height: `${Math.max(6, ((d.value || 0) / max) * 120)}px`, background: d.color }} />
          <div className="text-[11px] font-bold text-[#475569]">{d.label}</div>
        </div>
      ))}
    </div>
  );
}

export function DonutChart({ parts, centerTop, centerBottom }: { parts: Array<{ label: string; value: number; color: string }>; centerTop?: string; centerBottom?: string }) {
  const total = parts.reduce((s, p) => s + Math.max(0, p.value || 0), 0);
  if (total <= 0) {
    return (
      <div className="flex h-full min-h-[150px] flex-col items-center justify-center gap-2">
        <div className="flex h-28 w-28 items-center justify-center rounded-full border-[14px] border-[#E2E8F0] text-center text-[11px] font-bold text-[#94A3B8]">Sin movimientos todavía</div>
      </div>
    );
  }
  let acc = -90;
  const segs = parts.map(p => {
    const span = (Math.max(0, p.value) / total) * 360;
    const from = acc; acc += span;
    return { ...p, from, span };
  });
  const conic = segs.map(s => `${s.color} ${s.from + 90}deg ${(s.from + 90 + s.span)}deg`).join(', ');
  return (
    <div className="flex h-full min-h-[150px] flex-col items-center justify-center gap-2 py-2">
      <div className="relative flex h-32 w-32 items-center justify-center rounded-full" style={{ background: `conic-gradient(${conic})` }}>
        <div className="flex h-[76px] w-[76px] flex-col items-center justify-center rounded-full bg-white">
          <div className="max-w-[72px] truncate text-[13px] font-black text-[#0F1E33]" title={centerTop}>{centerTop || ''}</div>
          <div className="text-[8px] font-bold tracking-wider text-[#64748B]">{centerBottom || ''}</div>
        </div>
      </div>
    </div>
  );
}

/* Modal ocasional (Emil): entrada 220ms scale+opacity. El cierre es inmediato (sin timeout de animación). */
export function Modal({ title, onClose, children, wide }: any) {
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div className="modal-backdrop absolute inset-0 bg-[#0F1E33]/55" onClick={onClose} />
      <div className={`modal-card relative w-full ${wide ? 'max-w-3xl' : 'max-w-lg'} max-h-[92vh] overflow-auto rounded-2xl bg-[#ECF1F8] shadow-2xl`}>
        <div className="sticky top-0 z-10 flex items-center justify-between rounded-t-2xl bg-white px-5 py-4 border-b border-[#DCE5F0]">
          <h2 className="text-lg font-black text-[#0F1E33]">{title}</h2>
          <button onClick={onClose} aria-label="Cerrar" className="btn-press flex h-9 w-9 items-center justify-center rounded-lg border border-[#DCE5F0] bg-white text-[#334155] cursor-pointer hover:bg-[#F8FAFC]">
            <X size={16} />
          </button>
        </div>
        <div className="p-5">{children}</div>
      </div>
    </div>
  );
}

export function toastConfirm(message: string): boolean {
  return window.confirm(message);
}
export { money, num };
