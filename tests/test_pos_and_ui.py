import pathlib
import re
import sys
import types
from datetime import datetime

from app.core.dates import format_clock_es, format_datetime_es
from app.core.settings import DEFAULTS
from app.database.db import DB
from app.services.store import StoreService
from app.auth.service import AuthService
from app.ui.styles.theme import THEME, CHART_COLORS, QSS


def _stub_qt_print(monkeypatch):
    for mod in ('PySide6.QtGui', 'PySide6.QtPrintSupport'):
        if mod not in sys.modules:
            try:
                __import__(mod)
            except ImportError:
                stub = types.ModuleType(mod)
                for attr in ('QColor', 'QFont', 'QFontMetricsF', 'QPainter', 'QPixmap', 'QPageLayout', 'QPrinter', 'QPrinterInfo'):
                    setattr(stub, attr, object)
                monkeypatch.setitem(sys.modules, mod, stub)


def test_spanish_date_and_12h_clock():
    # Miércoles 09 dic 2026 14:35:08 -> 02:35:08 p. m.
    dt_pm = datetime(2026, 12, 9, 14, 35, 8)
    clk = format_clock_es(dt_pm)
    assert clk == 'Mié 09 dic 2026 · 02:35:08 p. m.'
    assert format_datetime_es('2026-12-09T14:35:08-06:00') == '09/dic/2026 02:35 p. m.'

    # Medianoche 00:05 -> 12:05 a. m. y mediodía 12:15 -> 12:15 p. m.
    assert format_datetime_es('2026-01-05T00:05:00') == '05/ene/2026 12:05 a. m.'
    assert format_datetime_es('2026-08-15T12:15:00') == '15/ago/2026 12:15 p. m.'


def test_quick_sale_without_customer_and_cash_summary(tmp_path):
    db = DB(tmp_path / 't.db')
    auth = AuthService(db)
    store = StoreService(db)
    user = auth.authenticate('nato', '1208')

    prods = store.list_products('')
    assert len(prods) >= 2
    store.open_cash(1000.0, user=user)
    store.cash_move('Entrada', 250.0, 'Fondo adicional', user=user)
    store.cash_move('Retiro', 120.0, 'Compra de bolsas', user=user)

    p0 = prods[0]
    res = store.checkout(
        [{'id': p0['id'], 'name': p0['name'], 'price': float(p0['price']), 'quantity': 2}],
        payment='Efectivo',
        received=100.0,
        customer=None,
        user=user,
    )
    assert res['sale']['customer_id'] is None
    expected_cash_sale = round(float(p0['price']) * 2, 2)
    assert res['total'] == expected_cash_sale

    # Venta con tarjeta no debe sumarse al efectivo esperado en caja
    p1 = prods[1]
    store.checkout(
        [{'id': p1['id'], 'name': p1['name'], 'price': float(p1['price']), 'quantity': 1}],
        payment='Tarjeta',
        received=float(p1['price']),
        customer=None,
        user=user,
    )

    summary = store.cash_summary()
    assert summary is not None
    assert summary['sales_cash'] == expected_cash_sale
    assert summary['entradas'] == 250.0
    assert summary['retiros'] == 120.0
    assert summary['expected'] == round(1000.0 + expected_cash_sale + 250.0 - 120.0, 2)


def test_ticket_formatting_and_escpos(monkeypatch):
    _stub_qt_print(monkeypatch)
    from app.printers.ticket import build_ticket_text, build_escpos_bytes

    txt = build_ticket_text(
        business={'name': 'Abarrotes Demo', 'phone': '555-0000'},
        sale={
            'ticket': 'P8-0001',
            'created_at': '2026-12-09T14:35:00-06:00',
            'subtotal': 45.0,
            'discount': 5.0,
            'tax': 0.0,
            'total': 40.0,
            'payment_method': 'Efectivo',
            'received': 50.0,
            'change_due': 10.0,
        },
        items=[{'name': 'Agua 1L', 'quantity': 3, 'unit_price': 15.0, 'line_total': 45.0}],
        cashier='Cajero 1',
        customer='',
        settings={'printer': {'paper_width_mm': 58}},
    )
    assert '09/dic/2026 02:35 p. m.' in txt
    for expected in ('$45.00', '$15.00', '-$5.00', '$40.00', '$50.00', '$10.00'):
        assert expected in txt
    assert 'Cliente:' not in txt
    # Ancho 58mm -> <= 32 caracteres por línea
    assert all(len(ln) <= 32 for ln in txt.splitlines())

    raw = build_escpos_bytes(txt, {'printer': {'open_cash_drawer': True}})
    assert raw.startswith(b'\x1b@\x1bt\x02')
    assert b'\x1dVB\x00' in raw
    assert b'\x1bp\x00\x19\xfa' in raw


def test_ui_design_and_requirements():
    root = pathlib.Path(__file__).resolve().parents[1]
    mw = (root / 'app' / 'ui' / 'main_window.py').read_text(encoding='utf-8')
    win_legacy = (root / 'app' / 'window.py').read_text(encoding='utf-8')
    icons_src = (root / 'app' / 'ui' / 'icons.py').read_text(encoding='utf-8')
    login_src = (root / 'app' / 'ui' / 'login.py').read_text(encoding='utf-8')
    ticket_src = (root / 'app' / 'printers' / 'ticket.py').read_text(encoding='utf-8')

    # Requisitos de usuario: sin "público en general", sin pestaña Clientes, sin "desarrollador" visible
    for src in (mw, win_legacy, login_src):
        assert 'público en general' not in src.lower()
        assert 'publico en general' not in src.lower()
        assert 'desarrollador' not in src.lower()

    # Pestaña Clientes eliminada
    assert "('customers'" not in mw
    assert "self.add('Clientes'" not in win_legacy

    # Topbar usa selector #Topbar para no sombrear ni subrayar page_sub
    assert 'QFrame#Topbar{' in mw
    assert 'border: none;' in QSS

    # Venta actual con QSplitter para no saturarse y ver productos seleccionados
    assert 'QSplitter(Qt.Horizontal)' in mw
    assert 'scrollToBottom()' in mw

    # Soporte impresoras Windows instaladas (USB/red) + QPainter sin página de 2000mm
    assert 'bluetooth' not in mw.lower()
    assert 'com_port' not in mw.lower()
    assert 'printer_list' in mw and 'cfg_printer_mode' in mw
    assert '2000' not in ticket_src
    assert 'send_escpos_win32' in ticket_src
    assert 'bluetooth' not in ticket_src.lower()
    assert 'mode' in DEFAULTS['printer'] and 'com_port' not in DEFAULTS['printer']
    assert 'login' in DEFAULTS and 'remember' in DEFAULTS['login']
    assert "Recordar usuario y contrase" in login_src
    # Gráficas de Caja y pestañas de Configuración presentes
    assert 'BarChartWidget' in mw and 'DonutChartWidget' in mw
    assert 'save_settings_section' in mw

    # Todos los iconos usados existen en icons.py
    implemented_icons = set(re.findall(r"name\s*==\s*'([^']+)'", icons_src))
    used_icons = set(re.findall(r"make_icon\(\s*'([^']+)'", mw))
    assert used_icons <= implemented_icons

    # Paleta y variantes del tema estilo Restaurant Pro y dropdown visible
    assert THEME['orange'] == '#F97316'
    assert 'QPushButton[variant="orange"]' in QSS
    assert 'QPushButton#CatChip' in QSS
    assert 'QComboBox::drop-down' not in QSS
    assert 'esperado' in CHART_COLORS
