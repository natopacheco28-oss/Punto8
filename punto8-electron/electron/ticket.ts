import iconv from 'iconv-lite';
import { nativeImage } from 'electron';
import fs from 'fs';
import os from 'os';
import path from 'path';
import { execFileSync } from 'child_process';
import { loadSettings } from './settings';
import { formatDatetimeEs } from './dates';

export function paperWidthMm(settings: any = null): number {
  const s = settings || loadSettings();
  const w = Number(s?.printer?.paper_width_mm ?? 80);
  return w <= 58 ? 58 : 80;
}

function g(v: number): string {
  return Number.isInteger(v) ? String(v) : String(v);
}

export function buildTicketText(opts: { business: any; sale: any; items: any[]; cashier?: string; customer?: string; settings?: any }): string {
  const { business, sale, items, cashier = '', customer = '', settings } = opts;
  const width = paperWidthMm(settings) <= 58 ? 32 : 48;
  const line = (ch = '-') => ch.repeat(width);
  const center = (txt: any) => {
    const t = String(txt);
    const clipped = t.slice(0, width);
    const left = Math.floor((width - clipped.length) / 2);
    return ' '.repeat(left) + clipped + ' '.repeat(Math.max(0, width - clipped.length - left));
  };
  const row = (left: any, right: any) => {
    const l = String(left);
    const r = String(right);
    const space = width - r.length;
    if (space <= 0) return r.slice(0, width);
    let ll = l;
    if (ll.length > space - 1) ll = ll.slice(0, Math.max(0, space - 4)) + '...';
    return ll + ' '.repeat(width - ll.length - r.length) + r;
  };
  const fmt = (n: number) => `$${n.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
  const out: string[] = [];
  const name = business?.name || 'Punto8';
  out.push(center(String(name).toUpperCase()));
  if (business?.slogan) out.push(center(business.slogan));
  if (business?.address) out.push(center(business.address));
  if (business?.phone) out.push(center('Tel: ' + business.phone));
  if (business?.rfc) out.push(center('RFC: ' + business.rfc));
  out.push(line('='));
  out.push(row('Ticket:', sale?.ticket || ''));
  out.push(row('Fecha:', formatDatetimeEs(sale?.created_at || '', false)));
  if (cashier) out.push(row('Cajero:', cashier));
  if (customer) out.push(row('Cliente:', customer));
  out.push(line('-'));
  for (const it of items || []) {
    const qty = Number(it.quantity || 0);
    const itemName = String(it.name || '');
    const lineTotal = Number(it.line_total ?? qty * Number(it.unit_price || 0));
    const up = Number(it.unit_price || 0);
    out.push(row(`${g(qty)} x ${itemName}`, fmt(lineTotal)));
    out.push(`   @ ${fmt(up)}`);
  }
  out.push(line('-'));
  out.push(row('Subtotal:', fmt(Number(sale?.subtotal || 0))));
  const disc = Number(sale?.discount || 0);
  if (disc > 0) out.push(row('Descuento:', `-${fmt(disc)}`));
  const tax = Number(sale?.tax || 0);
  if (tax > 0) out.push(row('Impuesto:', fmt(tax)));
  out.push(row('TOTAL:', fmt(Number(sale?.total || 0))));
  out.push(row('Pago:', String(sale?.payment_method || '')));
  if (String(sale?.payment_method || '') === 'Efectivo') {
    out.push(row('Recibido:', fmt(Number(sale?.received || 0))));
    out.push(row('Cambio:', fmt(Number(sale?.change_due || 0))));
  }
  out.push(line('='));
  out.push(center(business?.thank_you || '¡Gracias por su compra!'));
  if (business?.ticket_footer) out.push(center(business.ticket_footer));
  return out.join('\n');
}

export function buildTicketHtml(text: string, widthMm: number, fontSize = 14, marginMm = 2, logoDataUrl = ''): string {
  const w = widthMm <= 58 ? 58 : 80;
  const margin = Math.max(0, Number(marginMm) || 0);
  const usablePx = ((w - margin * 2) / 25.4) * 96;
  const lines = String(text || '').split('\n');
  const maxLen = Math.max(1, ...lines.map(l => l.length));
  // Consolas mide ~0.55 em por carácter: así el ticket nunca se corta ni se envuelve.
  const fit = Math.floor(usablePx / (maxLen * 0.55));
  const fs = Math.max(9, Math.min(fit, Math.min(28, Number(fontSize) || 16)));
  const lineH = Math.round(fs * 1.3);
  const logoPx = logoDataUrl ? 70 : 0;
  const feedPx = Math.round((10 / 25.4) * 96); // 1 cm despues del texto final
  const heightMm = Math.ceil(((lines.length * lineH) + logoPx + feedPx) / 96 * 25.4) + margin * 2;
  const esc = (s: string) => s.replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;');
  const body = lines.map((ln, i) => {
    const bold = (i === 0 && !!ln.trim()) || ln.trim().startsWith('TOTAL:');
    return bold ? `<b>${esc(ln)}</b>` : esc(ln);
  }).join('\n');
  const logoTag = logoDataUrl ? `<div style="text-align:center;margin:0 0 4px 0;"><img src="${logoDataUrl}" alt="" style="max-width:100%;height:auto;max-height:60px;object-fit:contain;" /></div>` : '';
  return `<!doctype html><html><head><meta charset="utf-8"><title>Ticket Punto8</title><style>
@page { size: ${w}mm ${heightMm}mm; margin: 0; }
html, body { margin: 0; padding: 0; background: #fff; }
pre { margin: 0; padding: ${margin}mm; font-family: Consolas, 'Courier New', monospace; font-size: ${fs}px; line-height: ${lineH}px; white-space: pre; color: #000; }
.logo { text-align: center; padding: ${margin}mm ${margin}mm 0 ${margin}mm; }
</style></head><body>${logoTag}<pre>${body}</pre></body></html>`;
}

function cleanEscposText(txt: string): Buffer {
  const replacements: Record<string, string> = { '•': '-', '·': '-', '—': '-', '–': '-', '“': '"', '”': '"', '‘': "'", '’': "'" };
  let s = txt;
  for (const [k, v] of Object.entries(replacements)) s = s.split(k).join(v);
  return iconv.encode(s, 'cp850');
}

// Pulso para abrir el cajón de dinero conectado a la impresora.
export function openDrawerBytes(): Buffer {
  return Buffer.from([0x1b, 0x70, 0x00, 0x19, 0xfa]);
}

function escposRasterFromImage(logoPath: string, widthMm: number): Buffer | null {
  try {
    const img = nativeImage.createFromPath(logoPath);
    if (img.isEmpty()) return null;
    const dotsPerMm = 203 / 25.4;
    const targetW = Math.floor((widthMm <= 58 ? 58 : 80) * dotsPerMm);
    const maxH = 200;
    const size = img.getSize();
    const scale = Math.min(targetW / size.width, maxH / size.height);
    const newW = Math.max(8, Math.round(size.width * scale));
    const newH = Math.max(1, Math.round(size.height * scale));
    const paddedW = Math.ceil(newW / 8) * 8;
    const resized = img.resize({ width: paddedW, height: newH });
    const bmp = resized.toBitmap();
    // toBitmap returns BGRA (4 bytes per pixel).
    const bytesPerRow = paddedW / 8;
    const data = Buffer.alloc(bytesPerRow * newH);
    for (let y = 0; y < newH; y++) {
      for (let x = 0; x < paddedW; x++) {
        const i = (y * paddedW + x) * 4;
        const b = bmp[i];
        const g = bmp[i + 1];
        const r = bmp[i + 2];
        const lum = 0.299 * r + 0.587 * g + 0.114 * b;
        if (lum < 128) {
          data[y * bytesPerRow + Math.floor(x / 8)] |= (0x80 >> (x % 8));
        }
      }
    }
    const xL = bytesPerRow & 0xff;
    const xH = (bytesPerRow >> 8) & 0xff;
    const yL = newH & 0xff;
    const yH = (newH >> 8) & 0xff;
    return Buffer.concat([
      Buffer.from([0x1d, 0x76, 0x30, 0x00, xL, xH, yL, yH]),
      data,
      Buffer.from([0x0a]),
    ]);
  } catch {
    return null;
  }
}

export function buildEscposBytes(text: string, settings: any = null, logoPath: string = ''): Buffer {
  const s = settings || loadSettings();
  const pr = s?.printer || {};
  const chunks: Buffer[] = [];
  chunks.push(Buffer.from([0x1b, 0x40]));
  chunks.push(Buffer.from([0x1b, 0x74, 0x02]));
  chunks.push(Buffer.from([0x1b, 0x4d, 0x00]));
  const wmm = paperWidthMm(s);
  const trim = wmm <= 58 ? 32 : 48;
  const lp = String(logoPath || s?.business?.logo_path || s?.ticket?.logo_path || '').trim();
  if (lp) {
    const raster = escposRasterFromImage(lp, wmm);
    if (raster) chunks.push(raster);
  }
  const lines = text.split('\n');
  lines.forEach((raw, idx) => {
    const stripped = raw.trim();
    const ln = trim ? raw.slice(0, trim) : raw;
    if ((idx === 0 && stripped) || stripped.startsWith('TOTAL:')) {
      chunks.push(Buffer.from([0x1b, 0x45, 0x01]));
      chunks.push(cleanEscposText(ln));
      chunks.push(Buffer.from([0x0a]));
      chunks.push(Buffer.from([0x1b, 0x45, 0x00]));
    } else {
      chunks.push(cleanEscposText(ln));
      chunks.push(Buffer.from([0x0a]));
    }
  });
  chunks.push(Buffer.from([0x0a, 0x0a, 0x0a, 0x0a]));
  chunks.push(Buffer.from([0x1d, 0x56, 0x42, 0x00]));
  if (pr?.open_cash_drawer) chunks.push(openDrawerBytes());
  return Buffer.concat(chunks);
}

const RAW_PS = [
  "param([string]$PrinterName, [string]$FilePath)",
  "$ErrorActionPreference = 'Stop'",
  "if (-not $PrinterName) {",
  "  Add-Type -AssemblyName System.Drawing",
  "  $PrinterName = (New-Object System.Drawing.Printing.PrintDocument).PrinterSettings.PrinterName",
  "}",
  "if (-not $PrinterName) { throw 'No hay impresora predeterminada.' }",
  "$bytes = [System.IO.File]::ReadAllBytes($FilePath)",
  "$code = @'",
  "using System;",
  "using System.Runtime.InteropServices;",
  "public class RawPrint {",
  "  [DllImport(\"winspool.Drv\", EntryPoint=\"OpenPrinterA\", SetLastError=true)]",
  "  public static extern bool OpenPrinter(string p, out IntPtr h, IntPtr d);",
  "  [DllImport(\"winspool.Drv\", EntryPoint=\"ClosePrinter\", SetLastError=true)]",
  "  public static extern bool ClosePrinter(IntPtr h);",
  "  [DllImport(\"winspool.Drv\", EntryPoint=\"StartDocPrinterA\", SetLastError=true)]",
  "  public static extern bool StartDocPrinter(IntPtr h, int lvl, byte[] info);",
  "  [DllImport(\"winspool.Drv\", EntryPoint=\"StartPagePrinter\", SetLastError=true)]",
  "  public static extern bool StartPagePrinter(IntPtr h);",
  "  [DllImport(\"winspool.Drv\", EntryPoint=\"WritePrinter\", SetLastError=true)]",
  "  public static extern bool WritePrinter(IntPtr h, byte[] data, int count, out int written);",
  "  [DllImport(\"winspool.Drv\", EntryPoint=\"EndPagePrinter\", SetLastError=true)]",
  "  public static extern bool EndPagePrinter(IntPtr h);",
  "  [DllImport(\"winspool.Drv\", EntryPoint=\"EndDocPrinter\", SetLastError=true)]",
  "  public static extern bool EndDocPrinter(IntPtr h);",
  "}",
  "'@",
  "Add-Type -TypeDefinition $code",
  "$h = [IntPtr]::Zero",
  "if (-not [RawPrint]::OpenPrinter($PrinterName, [ref]$h, [IntPtr]::Zero)) { throw 'OpenPrinter fallo' }",
  "try {",
  "  $buf = [System.Runtime.InteropServices.Marshal]::AllocHGlobal(3 * [IntPtr]::Size)",
  "  [System.Runtime.InteropServices.Marshal]::WriteIntPtr($buf, 0, [System.Runtime.InteropServices.Marshal]::StringToHGlobalAnsi('Ticket Punto8'))",
  "  [System.Runtime.InteropServices.Marshal]::WriteIntPtr($buf, [IntPtr]::Size, [IntPtr]::Zero)",
  "  [System.Runtime.InteropServices.Marshal]::WriteIntPtr($buf, 2 * [IntPtr]::Size, [System.Runtime.InteropServices.Marshal]::StringToHGlobalAnsi('RAW'))",
  "  $hdr = New-Object byte[] (3 * [IntPtr]::Size)",
  "  [System.Runtime.InteropServices.Marshal]::Copy($buf, $hdr, 0, $hdr.Length)",
  "  if (-not [RawPrint]::StartDocPrinter($h, 1, $hdr)) { throw 'StartDocPrinter fallo' }",
  "  [RawPrint]::StartPagePrinter($h) | Out-Null",
  "  $written = 0",
  "  [RawPrint]::WritePrinter($h, $bytes, $bytes.Length, [ref]$written) | Out-Null",
  "  [RawPrint]::EndPagePrinter($h) | Out-Null",
  "  [RawPrint]::EndDocPrinter($h) | Out-Null",
  "} finally { [RawPrint]::ClosePrinter($h) | Out-Null }",
  "Write-Output $PrinterName",
].join('\n');

const GDI_PS = [
  "param([string]$PayloadPath)",
  "$ErrorActionPreference = 'Stop'",
  "$payload = Get-Content -Raw -Encoding UTF8 -Path $PayloadPath | ConvertFrom-Json",
  "$printerName = [string]$payload.printerName",
  "$text = [string]$payload.text",
  "$widthMm = [double]$payload.widthMm",
  "$fontSize = [int]$payload.fontSize",
  "$marginMm = [double]$payload.marginMm",
  "$logoPath = [string]$payload.logoPath",
  "Add-Type -AssemblyName System.Drawing",
  "$fontPoints = [Math]::Max(8, [int]($fontSize * 0.75))",
  "$font = New-Object System.Drawing.Font('Consolas', [float]$fontPoints, [System.Drawing.FontStyle]::Regular)",
  "$brush = [System.Drawing.Brushes]::Black",
  "$doc = New-Object System.Drawing.Printing.PrintDocument",
  "if ($printerName -and $printerName.Trim() -ne '') { $doc.PrinterSettings.PrinterName = $printerName }",
  "$doc.DefaultPageSettings.Margins = New-Object System.Drawing.Printing.Margins(0,0,0,0)",
  "$lines = $text -split \"`n\"",
  "$logoHeightPx = 0",
  "$logoStatus = 'NO_PATH'",
  "$script:drawStatus = 'NOT_RUN'",
  "if ($logoPath -and (Test-Path -LiteralPath $logoPath)) {",
  "  try {",
  "    $img = [System.Drawing.Image]::FromFile($logoPath)",
  "    $usableWidthPx = [int]($widthMm / 25.4 * 96) - [int]($marginMm / 25.4 * 96 * 2)",
  "    $maxLogoH = 60",
  "    $scale = [Math]::Min($usableWidthPx / [double]$img.Width, $maxLogoH / [double]$img.Height)",
  "    if ($scale -gt 1) { $scale = 1 }",
  "    $logoHeightPx = [int]($img.Height * $scale)",
  "    $img.Dispose()",
  "    $logoStatus = \"LOGO_OK h=$logoHeightPx\"",
  "  } catch { $logoHeightPx = 0; $logoStatus = \"LOGO_FAIL: $($_.Exception.Message)\" }",
  "} elseif ($logoPath) {",
  "  $logoStatus = \"FILE_NOT_FOUND: $logoPath\"",
  "}",
  "$lineHeightPx = [int]$font.Height",
  "$feedPx = [int]((10.0 / 25.4) * 96)",
  "$totalHeightPx = $logoHeightPx + ($lines.Count * $lineHeightPx) + $feedPx + [int]($marginMm / 25.4 * 96 * 2)",
  "$widthHu = [int]([Math]::Round($widthMm / 25.4 * 100))",
  "$heightHu = [int]([Math]::Round($totalHeightPx * 100.0 / 96.0))",
  "$paperSize = New-Object System.Drawing.Printing.PaperSize('Ticket', $widthHu, $heightHu)",
  "$doc.DefaultPageSettings.PaperSize = $paperSize",
  "$printPage = {",
  "  param($sender, $e)",
  "  $g = $e.Graphics",
  "  $dpiX = $g.DpiX",
  "  $dpiY = $g.DpiY",
  "  $marginX = [int]($marginMm / 25.4 * $dpiX)",
  "  $marginY = [int]($marginMm / 25.4 * $dpiY)",
  "  $pageWidthPx = $e.PageBounds.Width",
  "  $usableWidth = $pageWidthPx - 2 * $marginX",
  "  $y = $marginY",
  "  if ($logoPath -and (Test-Path -LiteralPath $logoPath)) {",
  "    try {",
  "      $img = [System.Drawing.Image]::FromFile($logoPath)",
  "      $scale = [Math]::Min($usableWidth / [double]$img.Width, (60.0 * $dpiY / 96.0) / [double]$img.Height)",
  "      if ($scale -gt 1) { $scale = 1 }",
  "      $drawW = [int]($img.Width * $scale)",
  "      $drawH = [int]($img.Height * $scale)",
  "      $x = [int](($pageWidthPx - $drawW) / 2)",
  "      $g.DrawImage($img, $x, $y, $drawW, $drawH)",
  "      $y += $drawH + [int](4 * $dpiY / 96.0)",
  "      $img.Dispose()",
  "      $script:drawStatus = \"DRAW_OK w=$drawW h=$drawH\"",
  "    } catch { $script:drawStatus = \"DRAW_FAIL: $($_.Exception.Message)\" }",
  "  } else {",
  "    $script:drawStatus = 'NO_LOGO_PATH_OR_FILE'",
  "  }",
  "  $lineH = [int]$font.GetHeight($g)",
  "  foreach ($ln in $lines) {",
  "    $g.DrawString($ln, $font, $brush, [float]$marginX, [float]$y)",
  "    $y += $lineH",
  "  }",
  "  $y += [int]((10.0 / 25.4) * $dpiY)",
  "  $e.HasMorePages = $false",
  "}",
  "$doc.add_PrintPage($printPage)",
  "try { $doc.Print(); Write-Output 'PRINT_OK'; Write-Output \"DRAW:$script:drawStatus\"; Write-Output \"LOGO:$logoStatus\" }",
  "catch { Write-Error $_.Exception.Message; exit 1 }",
  "finally { $font.Dispose(); $doc.Dispose() }",
].join('\n');

export function printTicketGdiWin32(printerName: string, text: string, widthMm: number, fontSize: number, marginMm: number, logoPath: string): { ok: boolean; msg: string } {
  const target = String(printerName || '').trim();
  const used = target || 'impresora predeterminada';
  const tmpJson = path.join(os.tmpdir(), `punto8-ticket-${Date.now()}.json`);
  const tmpPs1 = path.join(os.tmpdir(), `punto8-gdi-${Date.now()}.ps1`);
  try {
    const payload = { text, logoPath: String(logoPath || '').trim(), printerName: target, widthMm, fontSize, marginMm };
    fs.writeFileSync(tmpJson, '\ufeff' + JSON.stringify(payload), 'utf-8');
    fs.writeFileSync(tmpPs1, GDI_PS, 'utf-8');
    const out = execFileSync(
      'powershell.exe',
      ['-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', tmpPs1, tmpJson],
      { encoding: 'utf-8', timeout: 30000, windowsHide: true },
    );
    const status = String(out || '').trim().replace(/\r\n/g, ' | ').replace(/\n/g, ' | ');
    return { ok: true, msg: `Ticket enviado a "${used}". ${status}`.trim() };
  } catch (e: any) {
    const detail = String(e?.stderr || e?.message || e).trim();
    return { ok: false, msg: `Error al imprimir en "${used}": ${detail}` };
  } finally {
    try { fs.unlinkSync(tmpJson); } catch { /* noop */ }
    try { fs.unlinkSync(tmpPs1); } catch { /* noop */ }
  }
}

export function sendEscposWin32(printerName: string, data: Buffer): { ok: boolean; msg: string } {
  const target = String(printerName || '').trim();
  const tmpBin = path.join(os.tmpdir(), `punto8-ticket-${Date.now()}.bin`);
  const tmpPs1 = path.join(os.tmpdir(), `punto8-raw-${Date.now()}.ps1`);
  try {
    fs.writeFileSync(tmpBin, data);
    fs.writeFileSync(tmpPs1, RAW_PS, 'utf-8');
    const out = execFileSync(
      'powershell.exe',
      ['-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', tmpPs1, target, tmpBin],
      { encoding: 'utf-8', timeout: 20000, windowsHide: true },
    );
    const used = String(out || '').trim().split(/\r?\n/).filter(Boolean).pop() || target || 'impresora predeterminada';
    return { ok: true, msg: `Ticket enviado por ESC/POS a "${used}".` };
  } catch (e: any) {
    return { ok: false, msg: `Error al enviar a "${target || 'impresora predeterminada'}": ${e?.message || e}` };
  } finally {
    try { fs.unlinkSync(tmpBin); } catch { /* noop */ }
    try { fs.unlinkSync(tmpPs1); } catch { /* noop */ }
  }
}
