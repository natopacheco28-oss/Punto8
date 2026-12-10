from __future__ import annotations
import sys
from pathlib import Path

from PySide6.QtCore import Qt, QRectF, QMarginsF
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPixmap, QPageLayout
from PySide6.QtPrintSupport import QPrinter, QPrinterInfo

from app.core.dates import format_datetime_es
from app.core.settings import load_settings


def list_printers() -> list[str]:
    """Lista impresoras instaladas en Windows (USB, red, PDF, etc.)."""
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
    return f"<pre style='font-family:Consolas,monospace;font-size:16px;line-height:1.35;white-space:pre-wrap;'>{escaped}</pre>"


def _clean_escpos_text(txt: str) -> bytes:
    replacements = {'•': '-', '·': '-', '—': '-', '–': '-', '“': '"', '”': '"', '‘': "'", '’': "'"}
    for k, v in replacements.items():
        txt = txt.replace(k, v)
    return txt.encode('cp850', errors='replace')


def build_escpos_bytes(text: str, settings: dict | None = None) -> bytes:
    """Construye flujo ESC/POS estándar compatible con impresoras térmicas instaladas en Windows (USB/red) 58mm y 80mm."""
    s = settings or load_settings()
    pr = s.get('printer', {}) or {}
    buf = bytearray()
    buf += b'\x1b@'        # Inicializar impresora
    buf += b'\x1bt\x02'    # Tabla de caracteres PC850 (acentos y ñ en español)
    buf += b'\x1bM\x00'    # Fuente A normal
    # Tamaño de letra (Configuración > Impresora): 14 chica, 16 normal,
    # 18 grande. Se reescala el ancho útil para no pasarse del papel.
    try:
        _fs = int((pr or {}).get('font_size') or 0)
    except Exception:
        _fs = 0
    _wmm = paper_width_mm(s)
    if _fs >= 18:
        buf += b'\x1d!\x11'  # Doble alto y doble ancho (ancho útil 24/16)
        _trim = 24 if _wmm <= 58 else 32
    elif _fs == 17:
        buf += b'\x1d!\x01'  # Doble ancho
        _trim = 24 if _wmm <= 58 else 32
    elif _fs == 16:
        buf += b'\x1d!\x10'  # Doble alto (ancho útil 32/48)
        _trim = 32 if _wmm <= 58 else 48
    else:
        _trim = 32 if _wmm <= 58 else 48
    lines = text.splitlines()
    for idx, ln in enumerate(lines):
        stripped = ln.strip()
        # Con letra grande el ancho útil se reduce; se recorta la línea
        # para que no se pase del papel (evita que salga cortada).
        ln = ln[:_trim] if _trim else ln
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

        # Tamaño de letra del ticket (Configuración > Impresora).
        # 0 = auto (llenar el ancho). Escala el ancho útil para usar
        # menos columnas y así la letra sale más grande, no más chica.
        try:
            _fs = int((pr_cfg or {}).get('font_size') or 0)
        except Exception:
            _fs = 0
        if _fs > 0:
            _scale = {14: 0.72, 16: 0.82, 18: 0.92, 20: 1.0, 22: 1.1, 24: 1.2}.get(_fs, 1.0)
            chars_per_line = max(20, int(chars_per_line * _scale))
        try:
            _min_px = int((pr_cfg or {}).get('min_font_px') or 14)
        except Exception:
            _min_px = 14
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

        # Letra mínima legible: si el ajuste llega a un tamaño menor,
        # saldrá diminuta. Se limita para que nunca baje de ese piso.
        best_px = max(best_px, _min_px)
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

    if mode == 'escpos':
        data = build_escpos_bytes(text, s)
        return send_escpos_win32(pr.get('name') or '', data)

    return _print_gdi_qpainter(text=text, settings=s, logo_path=logo_path)
