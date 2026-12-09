from __future__ import annotations
import ctypes
import re
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import Qt, QRectF, QMarginsF
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPixmap, QPageLayout
from PySide6.QtPrintSupport import QPrinter, QPrinterInfo

from app.core.dates import format_datetime_es
from app.core.settings import load_settings


def list_printers() -> list[str]:
    """Lista todas las impresoras de Windows (USB, red, PDF y Bluetooth instaladas)."""
    seen: dict[str, str] = {}
    default_name = ''

    if sys.platform == 'win32':
        try:
            import win32print
            try:
                default_name = win32print.GetDefaultPrinter() or ''
            except Exception:
                default_name = ''
            flags = win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS
            for _flags, _desc, name, _comment in win32print.EnumPrinters(flags):
                if name and name.lower() not in seen:
                    seen[name.lower()] = name
        except Exception:
            pass

    try:
        if not default_name:
            default_name = QPrinterInfo.defaultPrinterName() or ''
        for info in QPrinterInfo.availablePrinters():
            name = info.printerName()
            if name and name.lower() not in seen:
                seen[name.lower()] = name
    except Exception:
        pass

    printers = list(seen.values())
    if default_name and default_name.lower() in seen:
        canon = seen[default_name.lower()]
        printers = [canon] + [p for p in printers if p != canon]
    return printers


def list_bluetooth_com_ports() -> list[dict[str, str]]:
    """Detecta puertos COM disponibles en Windows (incluyendo impresoras Bluetooth SPP)."""
    if sys.platform != 'win32':
        return []

    ports: dict[str, str] = {}
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r'HARDWARE\DEVICEMAP\SERIALCOMM') as key:
            i = 0
            while True:
                try:
                    _val_name, port_name, _ptype = winreg.EnumValue(key, i)
                    port_name = str(port_name).strip()
                    if port_name:
                        ports[port_name.upper()] = port_name.upper()
                    i += 1
                except OSError:
                    break
    except Exception:
        pass

    # Enriquecer con nombres amigables de Bluetooth / Serial PnP
    try:
        ps = (
            "Get-CimInstance Win32_PnPEntity -ErrorAction SilentlyContinue | "
            "Where-Object { $_.Name -match '\\(COM\\d+\\)' } | "
            "Select-Object -ExpandProperty Name"
        )
        out = subprocess.check_output(
            ['powershell', '-NoProfile', '-Command', ps],
            stderr=subprocess.DEVNULL,
            text=True,
            encoding='utf-8',
            errors='ignore',
            timeout=4,
            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
        )
        for line in out.splitlines():
            line = line.strip()
            m = re.search(r'\((COM\d+)\)', line, re.IGNORECASE)
            if m:
                com = m.group(1).upper()
                ports[com] = line
    except Exception:
        pass

    def _sort_key(item):
        m = re.search(r'(\d+)', item[0])
        return (int(m.group(1)) if m else 9999, item[0])

    result = []
    for com, desc in sorted(ports.items(), key=_sort_key):
        label = desc if desc != com else f"{com} (Puerto Serial / Bluetooth)"
        result.append({'port': com, 'label': label})
    return result


def paper_width_mm(settings: dict | None = None) -> int:
    s = settings or load_settings()
    w = int(s.get('printer', {}).get('paper_width_mm', 80))
    return 58 if w <= 58 else 80


def build_ticket_text(*, business: dict, sale: dict, items: list[dict], cashier: str = '', customer: str = '', settings: dict | None = None) -> str:
    width = 32 if paper_width_mm(settings) <= 58 else 48

    def line(ch='-'):
        return ch * width

    def center(txt):
        txt = str(txt)
        return txt[:width].center(width)

    def row(left, right):
        left = str(left)
        right = str(right)
        space = width - len(right)
        if space <= 0:
            return right[:width]
        if len(left) > space - 1:
            left = left[:max(0, space - 4)] + '...'
        return left + (' ' * (width - len(left) - len(right))) + right

    out = []
    name = business.get('name') or 'Punto8'
    out.append(center(name.upper()))
    if business.get('slogan'):
        out.append(center(business['slogan']))
    if business.get('address'):
        out.append(center(business['address']))
    if business.get('phone'):
        out.append(center('Tel: ' + str(business['phone'])))
    if business.get('rfc'):
        out.append(center('RFC: ' + str(business['rfc'])))
    out.append(line('='))
    out.append(row('Ticket:', sale.get('ticket', '')))
    dt = format_datetime_es(sale.get('created_at', ''), with_seconds=False)
    out.append(row('Fecha:', dt))
    if cashier:
        out.append(row('Cajero:', cashier))
    if customer:
        out.append(row('Cliente:', customer))
    out.append(line('-'))
    for it in items:
        qty = float(it.get('quantity', 0))
        item_name = str(it.get('name', ''))
        line_total = float(it.get('line_total', qty * float(it.get('unit_price', 0))))
        up = float(it.get('unit_price', 0))
        out.append(row(f"{qty:g} x {item_name}", f"${line_total:,.2f}"))
        out.append(f"   @ ${up:,.2f}")
    out.append(line('-'))
    subtotal = float(sale.get('subtotal', 0) or 0)
    out.append(row('Subtotal:', f"${subtotal:,.2f}"))
    disc = float(sale.get('discount', 0) or 0)
    if disc > 0:
        out.append(row('Descuento:', f"-${disc:,.2f}"))
    tax = float(sale.get('tax', 0) or 0)
    if tax > 0:
        out.append(row('Impuesto:', f"${tax:,.2f}"))
    total_amt = float(sale.get('total', 0) or 0)
    out.append(row('TOTAL:', f"${total_amt:,.2f}"))
    out.append(row('Pago:', str(sale.get('payment_method', ''))))
    if str(sale.get('payment_method', '')) == 'Efectivo':
        recv = float(sale.get('received', 0) or 0)
        chg = float(sale.get('change_due', 0) or 0)
        out.append(row('Recibido:', f"${recv:,.2f}"))
        out.append(row('Cambio:', f"${chg:,.2f}"))
    out.append(line('='))
    footer = business.get('thank_you') or '¡Gracias por su compra!'
    out.append(center(footer))
    if business.get('ticket_footer'):
        out.append(center(business['ticket_footer']))
    out.append('')
    out.append('')
    return '\n'.join(out)


def render_ticket_preview(text: str, width_mm: int = 80) -> str:
    escaped = text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
    return f"<pre style='font-family:Consolas,monospace;font-size:12px;white-space:pre-wrap;'>{escaped}</pre>"


def _clean_escpos_text(txt: str) -> bytes:
    replacements = {'•': '-', '·': '-', '—': '-', '–': '-', '“': '"', '”': '"', '‘': "'", '’': "'"}
    for k, v in replacements.items():
        txt = txt.replace(k, v)
    return txt.encode('cp850', errors='replace')


def build_escpos_bytes(text: str, settings: dict | None = None) -> bytes:
    """Construye flujo ESC/POS estándar compatible con impresoras térmicas USB/Bluetooth 58mm y 80mm."""
    s = settings or load_settings()
    pr = s.get('printer', {}) or {}
    buf = bytearray()
    buf += b'\x1b@'        # Inicializar impresora
    buf += b'\x1bt\x02'    # Tabla de caracteres PC850 (acentos y ñ en español)
    buf += b'\x1bM\x00'    # Fuente A normal
    lines = text.splitlines()
    for idx, ln in enumerate(lines):
        stripped = ln.strip()
        if idx == 0 and stripped:
            buf += b'\x1bE\x01'  # Negrita para nombre del negocio
            buf += _clean_escpos_text(ln) + b'\n'
            buf += b'\x1bE\x00'
        elif stripped.startswith('TOTAL:'):
            buf += b'\x1bE\x01'
            buf += _clean_escpos_text(ln) + b'\n'
            buf += b'\x1bE\x00'
        else:
            buf += _clean_escpos_text(ln) + b'\n'
    buf += b'\n\n\n\n'
    buf += b'\x1dVB\x00'   # Corte parcial (ignorado si la impresora portátil no tiene cortador)
    if pr.get('open_cash_drawer', False):
        buf += b'\x1bp\x00\x19\xfa'  # Pulso cajón de dinero
    return bytes(buf)


def send_escpos_win32(printer_name: str, data: bytes) -> tuple[bool, str]:
    if sys.platform != 'win32':
        return False, 'La impresión RAW ESC/POS por spooler solo está disponible en Windows.'
    try:
        import win32print
    except ImportError:
        return False, 'Falta el módulo pywin32 para envío RAW.'
    target = (printer_name or '').strip()
    if not target:
        try:
            target = win32print.GetDefaultPrinter()
        except Exception:
            target = ''
    if not target:
        return False, 'No hay una impresora seleccionada ni predeterminada en Windows.'
    handle = None
    try:
        handle = win32print.OpenPrinter(target)
        win32print.StartDocPrinter(handle, 1, ('Ticket Punto8', None, 'RAW'))
        try:
            win32print.StartPagePrinter(handle)
            win32print.WritePrinter(handle, data)
            win32print.EndPagePrinter(handle)
        finally:
            win32print.EndDocPrinter(handle)
        return True, f'Ticket enviado por ESC/POS a "{target}".'
    except Exception as e:
        return False, f'Error al enviar a "{target}": {e}'
    finally:
        if handle is not None:
            try:
                win32print.ClosePrinter(handle)
            except Exception:
                pass


def send_escpos_bluetooth_com(port: str, data: bytes, baudrate: int = 9600) -> tuple[bool, str]:
    """Envía bytes ESC/POS directamente a un puerto COM Bluetooth (SPP) sin drivers extra."""
    if sys.platform != 'win32':
        return False, 'Los puertos COM de Windows solo están disponibles en Windows.'
    port_clean = (port or '').strip().upper()
    if not port_clean:
        return False, 'Selecciona un puerto COM Bluetooth (por ejemplo COM4 o COM5).'
    device_path = port_clean if port_clean.startswith('\\\\.\\') else f'\\\\.\\{port_clean}'

    GENERIC_READ_WRITE = 0xC0000000
    OPEN_EXISTING = 3
    INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value

    class DCB(ctypes.Structure):
        _fields_ = [
            ('DCBlength', ctypes.c_uint32),
            ('BaudRate', ctypes.c_uint32),
            ('Flags', ctypes.c_uint32),
            ('wReserved', ctypes.c_uint16),
            ('XonLim', ctypes.c_uint16),
            ('XoffLim', ctypes.c_uint16),
            ('ByteSize', ctypes.c_uint8),
            ('Parity', ctypes.c_uint8),
            ('StopBits', ctypes.c_uint8),
            ('XonChar', ctypes.c_char),
            ('XoffChar', ctypes.c_char),
            ('ErrorChar', ctypes.c_char),
            ('EofChar', ctypes.c_char),
            ('EvtChar', ctypes.c_char),
            ('wReserved1', ctypes.c_uint16),
        ]

    class COMMTIMEOUTS(ctypes.Structure):
        _fields_ = [
            ('ReadIntervalTimeout', ctypes.c_uint32),
            ('ReadTotalTimeoutMultiplier', ctypes.c_uint32),
            ('ReadTotalTimeoutConstant', ctypes.c_uint32),
            ('WriteTotalTimeoutMultiplier', ctypes.c_uint32),
            ('WriteTotalTimeoutConstant', ctypes.c_uint32),
        ]

    k32 = ctypes.WinDLL('kernel32', use_last_error=True)
    k32.CreateFileW.argtypes = [
        ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32,
        ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p,
    ]
    k32.CreateFileW.restype = ctypes.c_void_p
    k32.CloseHandle.argtypes = [ctypes.c_void_p]
    k32.CloseHandle.restype = ctypes.c_int
    k32.GetCommState.argtypes = [ctypes.c_void_p, ctypes.POINTER(DCB)]
    k32.GetCommState.restype = ctypes.c_int
    k32.SetCommState.argtypes = [ctypes.c_void_p, ctypes.POINTER(DCB)]
    k32.SetCommState.restype = ctypes.c_int
    k32.SetCommTimeouts.argtypes = [ctypes.c_void_p, ctypes.POINTER(COMMTIMEOUTS)]
    k32.SetCommTimeouts.restype = ctypes.c_int
    k32.WriteFile.argtypes = [
        ctypes.c_void_p, ctypes.c_void_p,
        ctypes.c_uint32, ctypes.POINTER(ctypes.c_uint32), ctypes.c_void_p,
    ]
    k32.WriteFile.restype = ctypes.c_int
    k32.FlushFileBuffers.argtypes = [ctypes.c_void_p]
    k32.FlushFileBuffers.restype = ctypes.c_int

    handle = k32.CreateFileW(device_path, GENERIC_READ_WRITE, 0, None, OPEN_EXISTING, 0, None)
    if handle == INVALID_HANDLE_VALUE or not handle:
        err = ctypes.get_last_error()
        return False, (
            f'No se pudo abrir el puerto {port_clean} (código {err}). '
            'Verifica que la impresora Bluetooth esté encendida, emparejada y no esté ocupada por otro programa.'
        )
    try:
        dcb = DCB()
        dcb.DCBlength = ctypes.sizeof(DCB)
        if k32.GetCommState(handle, ctypes.byref(dcb)):
            dcb.BaudRate = int(baudrate or 9600)
            dcb.ByteSize = 8
            dcb.Parity = 0
            dcb.StopBits = 0
            k32.SetCommState(handle, ctypes.byref(dcb))

        timeouts = COMMTIMEOUTS(50, 50, 1000, 10, 5000)
        k32.SetCommTimeouts(handle, ctypes.byref(timeouts))

        buf = ctypes.create_string_buffer(data, len(data))
        written = ctypes.c_uint32(0)
        ok = k32.WriteFile(handle, buf, len(data), ctypes.byref(written), None)
        if not ok or written.value == 0:
            err = ctypes.get_last_error()
            return False, f'Error al escribir en {port_clean} (código {err}).'
        k32.FlushFileBuffers(handle)
        return True, f'Ticket enviado por Bluetooth ({port_clean}).'
    finally:
        k32.CloseHandle(handle)


def _print_gdi_qpainter(*, text: str, settings: dict, logo_path: str | None = None) -> tuple[bool, str]:
    """Renderiza el ticket directamente con QPainter en coordenadas DevicePixel (evita manchas/desescalado)."""
    pr_cfg = settings.get('printer', {}) or {}
    printer_name = (pr_cfg.get('name') or '').strip()
    width_mm = paper_width_mm(settings)
    chars_per_line = 32 if width_mm <= 58 else 48
    margin_mm = max(0.0, float(pr_cfg.get('margin_mm', 2)))

    printer = QPrinter(QPrinter.HighResolution)
    if printer_name:
        info = QPrinterInfo.printerInfo(printer_name)
        if not info.isNull():
            printer.setPrinterName(printer_name)

    printer.setPageMargins(QMarginsF(margin_mm, margin_mm, margin_mm, margin_mm), QPageLayout.Millimeter)

    painter = QPainter()
    if not painter.begin(printer):
        return False, 'No se pudo iniciar el trabajo de impresión en la impresora seleccionada.'

    try:
        page_rect = printer.pageRect(QPrinter.DevicePixel)
        page_rect_mm = printer.pageRect(QPrinter.Millimeter)
        dpi_x = max(72.0, float(printer.logicalDpiX() or 203.0))

        # En impresoras de papel grande (Carta/A4/PDF) acotamos el ancho al ancho de ticket (58/80 mm)
        if page_rect_mm.width() > 110:
            target_w = min(float(page_rect.width()), (width_mm / 25.4) * dpi_x)
        else:
            target_w = float(page_rect.width())
        if target_w < 120.0:
            target_w = (width_mm / 25.4) * dpi_x

        # Calcular pixelSize exacto para que chars_per_line quepan nítidamente en target_w
        sample_line = 'M' * chars_per_line
        font = QFont('Consolas')
        if not font.exactMatch():
            font = QFont('Courier New')
        font.setStyleHint(QFont.TypeWriter)
        font.setWeight(QFont.DemiBold)

        best_px = 12
        lo, hi = 10, 360
        while lo <= hi:
            mid = (lo + hi) // 2
            font.setPixelSize(mid)
            fm = QFontMetricsF(font, printer)
            if fm.horizontalAdvance(sample_line) <= target_w * 0.96:
                best_px = mid
                lo = mid + 1
            else:
                hi = mid - 1

        font.setPixelSize(best_px)
        painter.setFont(font)
        painter.setPen(QColor(0, 0, 0))

        fm = QFontMetricsF(font, printer)
        line_h = fm.height() * 1.18
        y = 0.0
        max_y = float(page_rect.height())

        # Logotipo opcional arriba
        if logo_path and Path(logo_path).exists() and pr_cfg.get('print_logo', True):
            pm = QPixmap(logo_path)
            if not pm.isNull():
                max_logo_w = int(target_w * 0.52)
                max_logo_h = int(max_logo_w * 0.65)
                scaled = pm.scaled(max_logo_w, max_logo_h, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                lx = (target_w - scaled.width()) / 2.0
                painter.drawPixmap(int(lx), int(y), scaled)
                y += scaled.height() + line_h * 0.5

        for line in text.splitlines():
            if y + line_h > max_y and max_y > line_h * 4:
                printer.newPage()
                y = 0.0
            is_bold = line.strip().startswith('TOTAL:')
            if is_bold:
                f_bold = QFont(font)
                f_bold.setBold(True)
                painter.setFont(f_bold)
            painter.drawText(QRectF(0.0, y, target_w, line_h + 2), Qt.AlignLeft | Qt.AlignVCenter, line)
            if is_bold:
                painter.setFont(font)
            y += line_h

        return True, f'Ticket enviado a "{printer.printerName() or "impresora predeterminada"}".'
    except Exception as e:
        return False, str(e)
    finally:
        painter.end()


def print_ticket(*, text: str, settings: dict | None = None, logo_path: str | None = None, parent=None) -> tuple[bool, str]:
    s = settings or load_settings()
    pr = s.get('printer', {}) or {}
    mode = (pr.get('mode') or 'gdi').strip().lower()

    if mode == 'bluetooth_com':
        port = (pr.get('com_port') or '').strip()
        baud = int(pr.get('baudrate') or 9600)
        data = build_escpos_bytes(text, s)
        return send_escpos_bluetooth_com(port, data, baudrate=baud)

    if mode == 'escpos':
        data = build_escpos_bytes(text, s)
        return send_escpos_win32(pr.get('name') or '', data)

    return _print_gdi_qpainter(text=text, settings=s, logo_path=logo_path)
