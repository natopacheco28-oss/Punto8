import pathlib
import re
import sys
import types

from app.database.db import DB
from app.services.store import StoreService
from app.auth.service import AuthService
from app.ui.styles.theme import THEME, CHART_COLORS, QSS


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


def test_ticket_formatting_includes_all_amounts(monkeypatch):
    # Permite probar build_ticket_text incluso en entornos sin libGL
    for mod in ('PySide6.QtGui', 'PySide6.QtPrintSupport'):
        if mod not in sys.modules:
            try:
                __import__(mod)
            except ImportError:
                stub = types.ModuleType(mod)
                for attr in ('QFont', 'QPainter', 'QPixmap', 'QTextDocument', 'QPageSize', 'QPageLayout', 'QPrinter', 'QPrinterInfo'):
                    setattr(stub, attr, object)
                monkeypatch.setitem(sys.modules, mod, stub)

    from app.printers.ticket import build_ticket_text

    txt = build_ticket_text(
        business={'name': 'Abarrotes Demo', 'phone': '555-0000'},
        sale={
            'ticket': 'P8-0001',
            'created_at': '2026-12-09 10:00:00',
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
    )
    for expected in ('$45.00', '$15.00', '-$5.00', '$40.00', '$50.00', '$10.00'):
        assert expected in txt
    assert 'Cliente:' not in txt


def test_ui_design_and_requirements():
    root = pathlib.Path(__file__).resolve().parents[1]
    mw = (root / 'app' / 'ui' / 'main_window.py').read_text(encoding='utf-8')
    win_legacy = (root / 'app' / 'window.py').read_text(encoding='utf-8')
    icons_src = (root / 'app' / 'ui' / 'icons.py').read_text(encoding='utf-8')
    login_src = (root / 'app' / 'ui' / 'login.py').read_text(encoding='utf-8')

    # Requisitos de usuario: sin "público en general", sin pestaña Clientes, sin "desarrollador" visible
    for src in (mw, win_legacy, login_src):
        assert 'público en general' not in src.lower()
        assert 'publico en general' not in src.lower()
        assert 'desarrollador' not in src.lower()

    # Pestaña Clientes eliminada
    assert "('customers'" not in mw
    assert "self.add('Clientes'" not in win_legacy

    # Gráficas de Caja y pestañas de Configuración presentes
    assert 'BarChartWidget' in mw and 'DonutChartWidget' in mw
    assert 'save_settings_section' in mw

    # Todos los iconos usados existen en icons.py
    implemented_icons = set(re.findall(r"name\s*==\s*'([^']+)'", icons_src))
    used_icons = set(re.findall(r"make_icon\(\s*'([^']+)'", mw))
    assert used_icons <= implemented_icons

    # Paleta y variantes del tema estilo Restaurant Pro
    assert THEME['orange'] == '#F97316'
    assert 'QPushButton[variant="orange"]' in QSS
    assert 'QPushButton#CatChip' in QSS
    assert 'esperado' in CHART_COLORS
