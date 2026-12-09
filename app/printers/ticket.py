from __future__ import annotations
from datetime import datetime
from pathlib import Path
from typing import Iterable

from PySide6.QtCore import Qt, QRectF, QSizeF, QMarginsF
from PySide6.QtGui import QFont, QPainter, QPixmap, QTextDocument, QPageSize, QPageLayout
from PySide6.QtPrintSupport import QPrinter, QPrinterInfo

from app.core.settings import load_settings


def list_printers() -> list[str]:
    return [p.printerName() for p in QPrinterInfo.availablePrinters()]


def paper_width_mm(settings: dict | None = None) -> int:
    s = settings or load_settings()
    w = int(s.get('printer', {}).get('paper_width_mm', 80))
    return 58 if w <= 58 else 80


def build_ticket_text(*, business: dict, sale: dict, items: list[dict], cashier: str = '', customer: str = '') -> str:
    width = 32 if int(load_settings().get('printer',{}).get('paper_width_mm',80)) <= 58 else 48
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
            left = left[:max(0, space-4)] + '...'
        return left + (' ' * (width - len(left) - len(right))) + right

    out = []
    name = business.get('name') or 'Punto8'
    out.append(center(name.upper()))
    if business.get('slogan'): out.append(center(business['slogan']))
    if business.get('address'): out.append(center(business['address']))
    if business.get('phone'): out.append(center('Tel: ' + str(business['phone'])))
    if business.get('rfc'): out.append(center('RFC: ' + str(business['rfc'])))
    out.append(line('='))
    out.append(row('Ticket:', sale.get('ticket','')))
    dt = sale.get('created_at','')
    out.append(row('Fecha:', dt))
    if cashier: out.append(row('Cajero:', cashier))
    if customer: out.append(row('Cliente:', customer))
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
    # simple HTML preview
    escaped = (text.replace('&','&amp;').replace('<','&lt;').replace('>','&gt;'))
    return f"<pre style='font-family:Consolas,monospace;font-size:12px;white-space:pre-wrap;'>{escaped}</pre>"


def print_ticket(*, text: str, settings: dict | None = None, logo_path: str | None = None, parent=None) -> tuple[bool, str]:
    s = settings or load_settings()
    printer_name = (s.get('printer',{}) or {}).get('name') or ''
    width_mm = int((s.get('printer',{}) or {}).get('paper_width_mm', 80))
    width_mm = 58 if width_mm <= 58 else 80

    printer = QPrinter(QPrinter.HighResolution)
    if printer_name:
        info = QPrinterInfo.printerInfo(printer_name)
        if not info.isNull():
            printer.setPrinterName(printer_name)
        else:
            # fall back to default
            pass
    # Configure page size for thermal roll
    # Use custom size in mm; height is generous (roll)
    page_size = QPageSize(QSizeF(width_mm, 2000), QPageSize.Millimeter, f"Roll{width_mm}mm")
    printer.setPageSize(page_size)
    margin = float((s.get('printer',{}) or {}).get('margin_mm', 2))
    printer.setPageMargins(QMarginsF(margin, margin, margin, margin), QPageLayout.Millimeter)

    doc = QTextDocument()
    font = QFont('Consolas')
    font.setPointSize(9 if width_mm == 80 else 8)
    doc.setDefaultFont(font)
    # include logo as text? easier use HTML
    html = "<html><body style='margin:0;'>"
    if logo_path and Path(logo_path).exists() and (s.get('printer',{}) or {}).get('print_logo', True):
        # embed as file url
        url = Path(logo_path).resolve().as_uri()
        html += f"<div style='text-align:center;'><img src='{url}' width='{140 if width_mm==80 else 100}'></div>"
    escaped = text.replace('&','&amp;').replace('<','&lt;').replace('>','&gt;').replace('\n','<br>')
    html += f"<pre style='font-family:Consolas,monospace;font-size:{'10pt' if width_mm==80 else '9pt'}; margin:0;'>{escaped}</pre></body></html>"
    doc.setHtml(html)
    doc.setPageSize(QSizeF(printer.pageRect(QPrinter.Point).width(), 100000))
    try:
        doc.print_(printer)
        return True, 'Ticket enviado a la impresora.'
    except Exception as e:
        return False, str(e)
