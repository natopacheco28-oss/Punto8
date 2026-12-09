from __future__ import annotations
import csv, os, shutil
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QRectF, QSize, QEvent
from PySide6.QtGui import QPixmap, QKeySequence, QShortcut, QAction, QPainter, QColor, QPen, QFont
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QLabel, QPushButton, QFrame,
    QStackedWidget, QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView,
    QLineEdit, QComboBox, QDoubleSpinBox, QSpinBox, QMessageBox, QDialog, QFormLayout,
    QTextEdit, QFileDialog, QInputDialog, QGridLayout, QScrollArea, QSizePolicy,
    QCheckBox, QDialogButtonBox, QTabWidget, QSplitter, QListWidget, QListWidgetItem
)

from app.core.paths import logo_path, user_logo_path, data_dir
from app.core.dates import format_clock_es, format_datetime_es
from app.ui.icons import make_icon
from app.core.settings import load_settings, save_settings, update_settings
from app.services.store import StoreService
from app.auth.service import AuthService
from app.printers.ticket import (
    list_printers, list_bluetooth_com_ports, build_ticket_text, render_ticket_preview, print_ticket
)
from app.security.crypto import hash_master_key, verify_master_key, RateLimiter, now_iso
from app.hardware.hwid import compute_hwid


def money(v):
    return f"$ {float(v or 0):,.2f}"


# ---------- Gráficas (motor gráfico propio, sin dependencias extra) ----------
class BarChartWidget(QWidget):
    """Gráfica de barras responsive: se adapta al ancho real del recuadro."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self._data = []  # list of (label, value, color_hex)
        self.setMinimumHeight(200)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def set_data(self, data):
        self._data = list(data or [])
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        if not self._data:
            p.setPen(QColor('#94A3B8'))
            p.setFont(QFont('Segoe UI', 11, QFont.Bold))
            p.drawText(QRectF(0, 0, w, h), Qt.AlignCenter, 'Sin datos todavía')
            p.end()
            return
        maxv = max(float(v) for _, v, _ in self._data) or 1.0
        top_pad, bottom_pad, side_pad = 36, 34, 18
        chart_h = max(70, h - top_pad - bottom_pad)
        n = len(self._data)
        slot = (w - side_pad * 2) / max(1, n)
        bar_w = min(78, max(24, slot * 0.52))
        # líneas de referencia
        p.setPen(QColor('#E2E8F0'))
        for frac in (0.25, 0.5, 0.75, 1.0):
            y = top_pad + chart_h - chart_h * frac
            p.drawLine(side_pad, int(y), w - side_pad, int(y))
        # línea base
        p.setPen(QColor('#CBD5E1'))
        p.drawLine(side_pad, int(top_pad + chart_h), w - side_pad, int(top_pad + chart_h))
        for i, (label, value, color) in enumerate(self._data):
            value = float(value or 0)
            bh = max(6, chart_h * (value / maxv)) if value > 0 else 6
            x = side_pad + slot * i + (slot - bar_w) / 2
            y = top_pad + chart_h - bh
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(color))
            p.drawRoundedRect(QRectF(x, y, bar_w, bh), 8, 8)
            p.setPen(QColor('#0F1E33'))
            p.setFont(QFont('Segoe UI', 10, QFont.Bold))
            txt = f"${value:,.0f}" if value >= 1000 else f"${value:,.2f}"
            p.drawText(QRectF(x - 36, y - 24, bar_w + 72, 20), Qt.AlignCenter, txt)
            p.setPen(QColor('#475569'))
            p.setFont(QFont('Segoe UI', 9, QFont.Bold))
            p.drawText(QRectF(x - 36, top_pad + chart_h + 7, bar_w + 72, 22), Qt.AlignCenter, str(label))
        p.end()


class DonutChartWidget(QWidget):
    """Gráfica de dona: proporción con total al centro."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self._parts = []  # list of (label, value, color_hex)
        self._center_top = ''
        self._center_bottom = ''
        self.setMinimumHeight(200)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def set_data(self, parts, center_top='', center_bottom=''):
        self._parts = list(parts or [])
        self._center_top = center_top
        self._center_bottom = center_bottom
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        total = sum(float(v) for _, v, _ in self._parts)
        if total <= 0 or not self._parts:
            size = max(80, min(w, h) - 36)
            cx, cy = w / 2, h / 2
            p.setPen(QPen(QColor('#E2E8F0'), 14))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(QRectF(cx - size / 2, cy - size / 2, size, size))
            p.setPen(QColor('#94A3B8'))
            p.setFont(QFont('Segoe UI', 10, QFont.Bold))
            p.drawText(QRectF(0, 0, w, h), Qt.AlignCenter, 'Sin movimientos\ntodavía')
            p.end()
            return
        size = max(90, min(w, h) - 24)
        cx, cy = w / 2, h / 2
        rect = QRectF(cx - size / 2, cy - size / 2, size, size)
        start = -90.0
        for label, value, color in self._parts:
            value = float(value or 0)
            if value <= 0:
                continue
            span = 360.0 * (value / total)
            p.setPen(QPen(QColor('#FFFFFF'), 3))
            p.setBrush(QColor(color))
            p.drawPie(rect, int(start * 16), int(span * 16))
            start += span
        inner = size * 0.60
        p.setPen(Qt.NoPen)
        p.setBrush(QColor('#FFFFFF'))
        p.drawEllipse(QRectF(cx - inner / 2, cy - inner / 2, inner, inner))
        p.setPen(QColor('#0F1E33'))
        p.setFont(QFont('Segoe UI', 13, QFont.Bold))
        p.drawText(QRectF(cx - inner / 2, cy - 22, inner, 24), Qt.AlignCenter, self._center_top)
        p.setPen(QColor('#64748B'))
        p.setFont(QFont('Segoe UI', 8, QFont.Bold))
        p.drawText(QRectF(cx - inner / 2, cy + 4, inner, 18), Qt.AlignCenter, self._center_bottom)
        p.end()


def _category_color(category: str) -> str:
    palette = ['#F97316', '#2563EB', '#059669', '#7C3AED', '#DB2777', '#0891B2', '#D97706', '#65A30D']
    cat = (category or 'General').strip().lower()
    return palette[sum(ord(c) for c in cat) % len(palette)]


class MainWindow(QMainWindow):
    def __init__(self, store: StoreService, auth: AuthService):
        super().__init__()
        self.store = store
        self.auth = auth
        self.settings = load_settings()
        self.cart = []
        self.total = 0.0
        self.edit_mode = False
        self._pos_category = 'Todos'
        self._pos_cols = 3
        self._master_limiter = RateLimiter()
        self.setWindowTitle('Punto8 | Sistema POS')
        self.setMinimumSize(960, 580)
        screen = QApplication.primaryScreen()
        if screen:
            avail = screen.availableGeometry()
            w = min(1540, max(1140, int(avail.width() * 0.94)))
            h = min(920, max(690, int(avail.height() * 0.92)))
            self.resize(w, h)
        else:
            self.resize(1380, 820)
        self._build_ui()
        self._setup_shortcuts()
        self.refresh_all()

    # ---------- UI scaffold ----------
    def _build_ui(self):
        root = QWidget(); root.setObjectName('AppRoot')
        self.setCentralWidget(root)
        h = QHBoxLayout(root); h.setContentsMargins(0,0,0,0); h.setSpacing(0)

        self.sidebar = QFrame(); self.sidebar.setObjectName('Sidebar'); self.sidebar.setFixedWidth(244)
        sv = QVBoxLayout(self.sidebar); sv.setContentsMargins(16,20,16,16); sv.setSpacing(6)

        self.logo_label = QLabel(); self.logo_label.setAlignment(Qt.AlignCenter)
        self._load_brand_logo()
        sv.addWidget(self.logo_label)
        brand = QLabel('PUNTO8'); brand.setObjectName('BrandTitle'); brand.setAlignment(Qt.AlignCenter)
        sub = QLabel('SISTEMA PUNTO DE VENTA'); sub.setObjectName('BrandSub'); sub.setAlignment(Qt.AlignCenter)
        sv.addWidget(brand); sv.addWidget(sub)
        sv.addSpacing(14)

        self.nav_buttons = {}
        # Sin pestaña de clientes: en abarrotes son ventas rápidas, sin registro.
        nav_items = [
            ('dashboard','Resumen'),
            ('pos','Punto de venta'),
            ('products','Productos'),
            ('inventory','Inventario'),
            ('purchases','Compras'),
            ('suppliers','Proveedores'),
            ('cash','Caja'),
            ('reports','Reportes'),
            ('settings','Configuración'),
        ]
        for key, label in nav_items:
            b = QPushButton(label); b.setObjectName('NavButton'); b.setCheckable(True)
            b.setIcon(make_icon(key, '#CBD5E1', 18))
            b.setIconSize(QSize(18, 18))
            b.setMinimumHeight(44)
            b.clicked.connect(lambda checked=False, k=key: self.go(k))
            sv.addWidget(b); self.nav_buttons[key]=b
        sv.addStretch(1)
        self.user_label = QLabel(''); self.user_label.setObjectName('UserChip')
        self.user_label.setWordWrap(True)
        self.user_label.setAlignment(Qt.AlignCenter)
        sv.addWidget(self.user_label)
        sv.addSpacing(6)
        logout = QPushButton('Cerrar sesión'); logout.setObjectName('NavButton')
        logout.setIcon(make_icon('logout', '#CBD5E1', 18))
        logout.setIconSize(QSize(18, 18))
        logout.setMinimumHeight(42)
        logout.clicked.connect(self.logout)
        sv.addWidget(logout)

        h.addWidget(self.sidebar)

        main = QWidget(); mainv = QVBoxLayout(main); mainv.setContentsMargins(0,0,0,0); mainv.setSpacing(0)
        self.topbar = QFrame(); self.topbar.setObjectName('Topbar'); self.topbar.setStyleSheet('QFrame#Topbar{background:#FFFFFF; border-bottom:1px solid #DCE5F0;}')
        tb = QHBoxLayout(self.topbar); tb.setContentsMargins(26,12,26,12); tb.setSpacing(12)
        self.page_title = QLabel('Resumen'); self.page_title.setObjectName('PageTitle')
        self.page_sub = QLabel(''); self.page_sub.setObjectName('PageSub')
        tl = QVBoxLayout(); tl.setSpacing(1); tl.addWidget(self.page_title); tl.addWidget(self.page_sub)
        tb.addLayout(tl); tb.addStretch(1)
        self.clock_label = QLabel(''); self.clock_label.setObjectName('Badge')
        self.clock_label.setAlignment(Qt.AlignCenter)
        tb.addWidget(self.clock_label)
        self.edit_badge = QLabel('Modo edición activo'); self.edit_badge.setVisible(False)
        self.edit_badge.setStyleSheet('background:#FFF7DB;color:#9A6700;border:1px solid #F2D78A;border-radius:10px;padding:8px 12px;font-weight:800;')
        tb.addWidget(self.edit_badge)
        mainv.addWidget(self.topbar)
        self._clock_timer = QTimer(self)
        self._clock_timer.timeout.connect(self._update_clock)
        self._clock_timer.start(1000)
        self._update_clock()

        self.stack = QStackedWidget(); mainv.addWidget(self.stack,1)
        h.addWidget(main,1)

        self.pages = {}
        self._build_pages()
        self.go('dashboard')
        self._refresh_user_label()
        self.statusBar().showMessage('Listo')

    def _load_brand_logo(self):
        p = QPixmap(str(logo_path()))
        cfg_logo = (self.settings.get('business',{}) or {}).get('logo_path') or ''
        if cfg_logo and Path(cfg_logo).exists():
            p2 = QPixmap(cfg_logo)
            if not p2.isNull(): p = p2
        elif user_logo_path().exists():
            p2 = QPixmap(str(user_logo_path()))
            if not p2.isNull(): p = p2
        if not p.isNull():
            self.logo_label.setPixmap(p.scaled(160, 108, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        else:
            self.logo_label.setText('P8'); self.logo_label.setStyleSheet('color:white;font-size:32px;font-weight:800;')

    def _update_clock(self):
        self.clock_label.setText(format_clock_es())

    def _refresh_user_label(self):
        u = self.auth.current_user
        if u:
            role = {'developer': 'Administrador', 'admin': 'Administrador', 'cashier': 'Cajero'}.get(u.role, u.role)
            self.user_label.setText(f"{u.display_name or u.username}\n{role}")

    def _setup_shortcuts(self):
        QShortcut(QKeySequence('F10'), self, activated=self.checkout)
        QShortcut(QKeySequence('Ctrl+M'), self, activated=self.open_user_admin)
        QShortcut(QKeySequence('Ctrl+P'), self, activated=self.open_secret_panel)
        QShortcut(QKeySequence('F5'), self, activated=self.refresh_all)

    def go(self, key):
        for k,b in self.nav_buttons.items():
            active = (k == key)
            b.setChecked(active)
            b.setProperty('active', 'true' if active else 'false')
            b.setIcon(make_icon(k, '#FFFFFF' if active else '#CBD5E1', 18))
            b.style().unpolish(b); b.style().polish(b)
        titles = {
            'dashboard':('Resumen','Indicadores comerciales y alertas de operación'),
            'pos':('Punto de venta','Busca productos, arma la venta actual y cobra con rapidez'),
            'products':('Productos','Catálogo, precios, costos e imágenes'),
            'inventory':('Inventario','Entradas, salidas, ajustes y trazabilidad'),
            'purchases':('Compras','Recepción de mercancía y actualización de existencias'),
            'suppliers':('Proveedores','Directorio de proveedores'),
            'cash':('Caja','Control de ingresos, salidas y cortes'),
            'reports':('Reportes','Historial, indicadores y exportación'),
            'settings':('Configuración','Ajustes por pestaña: negocio, ticket, impresora, impuestos y respaldos'),
        }
        t,s = titles.get(key, ('Punto8',''))
        self.page_title.setText(t); self.page_sub.setText(s)
        self.stack.setCurrentWidget(self.pages[key])
        if key == 'dashboard': self.refresh_dashboard()
        if key == 'pos': self.refresh_pos()
        if key == 'products': self.refresh_products()
        if key == 'inventory': self.refresh_inventory()
        if key == 'purchases': self.refresh_purchases()
        if key == 'suppliers': self.refresh_contacts('suppliers')
        if key == 'cash': self.refresh_cash()
        if key == 'reports': self.refresh_reports()
        if key == 'settings': self.refresh_settings()

    def _page(self):
        w = QWidget(); w.setObjectName('PageRoot')
        v = QVBoxLayout(w); v.setContentsMargins(22,18,22,20); v.setSpacing(14)
        return w, v

    def _scrollable_page(self):
        scroll = QScrollArea(); scroll.setWidgetResizable(True); scroll.setFrameShape(QFrame.NoFrame)
        scroll.setObjectName('PageRoot')
        inner = QWidget(); inner.setObjectName('PageRoot')
        v = QVBoxLayout(inner); v.setContentsMargins(22,18,22,22); v.setSpacing(16)
        scroll.setWidget(inner)
        return scroll, v

    def _card(self):
        f = QFrame(); f.setObjectName('Card')
        return f

    def _kpi_card(self, label, accent='#2563EB', icon_name='dashboard'):
        card = self._card()
        cv = QVBoxLayout(card); cv.setContentsMargins(16,12,16,14); cv.setSpacing(6)
        bar = QFrame(); bar.setFixedHeight(4); bar.setStyleSheet(f'background:{accent}; border:none; border-radius:2px;')
        cv.addWidget(bar)
        top = QHBoxLayout()
        name = QLabel(label.upper()); name.setObjectName('MetricName'); name.setWordWrap(True)
        ico = QLabel()
        ico.setPixmap(make_icon(icon_name, accent, 20).pixmap(20, 20))
        top.addWidget(name, 1); top.addWidget(ico)
        cv.addLayout(top)
        val = QLabel('-'); val.setObjectName('MetricValue'); val.setStyleSheet(f'color:{accent};')
        cv.addWidget(val)
        return card, val

    def _table(self, headers, fixed_widths=None):
        t = QTableWidget(0, len(headers))
        t.setHorizontalHeaderLabels(headers)
        hdr = t.horizontalHeader()
        hdr.setSectionResizeMode(QHeaderView.Stretch)
        if fixed_widths:
            for col, w in fixed_widths.items():
                hdr.setSectionResizeMode(col, QHeaderView.Fixed)
                t.setColumnWidth(col, w)
        hdr.setMinimumHeight(40)
        t.verticalHeader().setVisible(False)
        t.setSelectionBehavior(QAbstractItemView.SelectRows)
        t.setEditTriggers(QAbstractItemView.NoEditTriggers)
        t.setAlternatingRowColors(True)
        t.setShowGrid(False)
        t.setWordWrap(False)
        t.verticalHeader().setDefaultSectionSize(42)
        return t

    def _fill(self, table, rows, keys):
        table.setRowCount(len(rows))
        for i,r in enumerate(rows):
            for j,k in enumerate(keys):
                val = r.get(k,'')
                if isinstance(val,float):
                    if k in ('stock','min_stock','quantity'):
                        txt = f"{val:g}"
                    else:
                        txt = f"{val:,.2f}"
                elif k in ('created_at','opened_at','closed_at') and val:
                    txt = format_datetime_es(val, with_seconds=False)
                else:
                    txt = '' if val is None else str(val)
                item = QTableWidgetItem(txt)
                if isinstance(val,(int,float)):
                    item.setTextAlignment(Qt.AlignRight|Qt.AlignVCenter)
                table.setItem(i,j,item)

    def _selected_id(self, table):
        r = table.currentRow()
        if r < 0: return None
        it = table.item(r,0)
        return int(it.text()) if it and it.text().isdigit() else None

    # ---------- pages ----------
    def _build_pages(self):
        for key, fn in [
            ('dashboard', self._build_dashboard),
            ('pos', self._build_pos),
            ('products', self._build_products),
            ('inventory', self._build_inventory),
            ('purchases', self._build_purchases),
            ('suppliers', lambda: self._build_contacts('suppliers')),
            ('cash', self._build_cash),
            ('reports', self._build_reports),
            ('settings', self._build_settings),
        ]:
            w = fn(); self.pages[key]=w; self.stack.addWidget(w)

    # dashboard
    def _build_dashboard(self):
        scroll, v = self._scrollable_page()
        grid = QGridLayout(); grid.setSpacing(14)
        self.metric_cards = {}
        defs = [
            ('sales_today','Ventas de hoy','#059669','cash'),
            ('tickets_today','Tickets de hoy','#2563EB','pos'),
            ('products','Productos activos','#7C3AED','products'),
            ('inventory_value','Valor inventario','#F97316','inventory'),
            ('low_stock','Alertas de stock','#DC2626','reports'),
        ]
        for i,(k,label,accent,ico) in enumerate(defs):
            card, val = self._kpi_card(label, accent, ico)
            grid.addWidget(card, 0, i)
            self.metric_cards[k]=val
        v.addLayout(grid)

        charts = QHBoxLayout(); charts.setSpacing(14)
        chart_card = self._card(); chart_card.setMinimumHeight(255)
        cv = QVBoxLayout(chart_card); cv.setContentsMargins(18,14,18,14); cv.setSpacing(6)
        cv.addWidget(self._section('Ventas de los últimos 7 días'))
        self.sales_chart = BarChartWidget()
        cv.addWidget(self.sales_chart, 1)
        charts.addWidget(chart_card, 3)

        pay_card = self._card(); pay_card.setMinimumHeight(255)
        pv = QVBoxLayout(pay_card); pv.setContentsMargins(18,14,18,14); pv.setSpacing(6)
        pv.addWidget(self._section('Métodos de pago'))
        self.pay_donut = DonutChartWidget()
        pv.addWidget(self.pay_donut, 1)
        self.pay_legend = QLabel(''); self.pay_legend.setWordWrap(True)
        self.pay_legend.setStyleSheet('font-size:12px;font-weight:700;color:#475569;')
        pv.addWidget(self.pay_legend)
        charts.addWidget(pay_card, 2)
        v.addLayout(charts)

        row = QHBoxLayout(); row.setSpacing(14)
        left = self._card(); left.setMinimumHeight(240)
        lv = QVBoxLayout(left); lv.setContentsMargins(18,14,18,14); lv.setSpacing(8)
        lv.addWidget(self._section('Alertas de stock mínimo'))
        self.low_table = self._table(['SKU','Producto','Existencia','Mínimo'], {0: 88, 2: 86, 3: 76})
        lv.addWidget(self.low_table, 1)
        right = self._card(); right.setMinimumHeight(240)
        rv = QVBoxLayout(right); rv.setContentsMargins(18,14,18,14); rv.setSpacing(8)
        rv.addWidget(self._section('Ventas recientes'))
        self.recent_table = self._table(['Ticket','Fecha','Total','Pago','Estado'])
        rv.addWidget(self.recent_table, 1)
        row.addWidget(left,1); row.addWidget(right,1)
        v.addLayout(row, 1)
        return scroll

    def _section(self, text):
        l = QLabel(text); l.setObjectName('SectionTitle'); return l

    def refresh_dashboard(self):
        m = self.store.dashboard_metrics()
        self.metric_cards['sales_today'].setText(money(m['sales_today']))
        self.metric_cards['tickets_today'].setText(str(m['tickets_today']))
        self.metric_cards['products'].setText(str(m['products']))
        self.metric_cards['inventory_value'].setText(money(m['inventory_value']))
        self.metric_cards['low_stock'].setText(str(m['low_stock']))
        try:
            from datetime import datetime, timedelta
            rows = {r['day']: float(r['total'] or 0) for r in self.store.sales_by_day(30)}
            data = []
            for i in range(6, -1, -1):
                d = (datetime.now() - timedelta(days=i)).strftime('%Y-%m-%d')
                label = (datetime.now() - timedelta(days=i)).strftime('%a')
                data.append((label, rows.get(d, 0.0), '#F97316' if i == 0 else '#2563EB'))
            self.sales_chart.set_data(data)
            prows = self.store.db.rows(
                "SELECT payment_method, COALESCE(SUM(total),0) tot FROM sales WHERE status='Completada' GROUP BY payment_method"
            )
            cmap = {'Efectivo': '#059669', 'Tarjeta': '#2563EB', 'Transferencia': '#F97316'}
            parts = [(r['payment_method'], float(r['tot'] or 0), cmap.get(r['payment_method'], '#7C3AED')) for r in prows if float(r['tot'] or 0) > 0]
            tot_pay = sum(x[1] for x in parts)
            self.pay_donut.set_data(parts, center_top=money(tot_pay), center_bottom='TOTAL VENDIDO')
            if parts:
                self.pay_legend.setText('   ·   '.join(f"{lbl}: {money(val)}" for lbl, val, _ in parts))
            else:
                self.pay_legend.setText('Aún no hay ventas completadas.')
        except Exception:
            pass
        low = self.store.db.rows("SELECT sku,name,stock,min_stock FROM products WHERE active=1 AND stock<=min_stock ORDER BY stock,name LIMIT 50")
        self._fill(self.low_table, low, ['sku','name','stock','min_stock'])
        recent = self.store.db.rows("SELECT ticket,created_at,total,payment_method,status FROM sales ORDER BY id DESC LIMIT 10")
        self._fill(self.recent_table, recent, ['ticket','created_at','total','payment_method','status'])

    # POS
    def _build_pos(self):
        # Venta rápida sin registro de cliente (sin selector de cliente).
        w,v = self._page()
        top = QHBoxLayout(); top.setSpacing(10)
        self.pos_search = QLineEdit(); self.pos_search.setPlaceholderText('Buscar producto por nombre, SKU o código de barras... (Enter = agregar)')
        self.pos_search.setMinimumHeight(42)
        self.pos_search.textChanged.connect(self.refresh_catalog)
        self.pos_search.returnPressed.connect(self._barcode_enter)
        top.addWidget(self.pos_search, 1)
        self.pos_count_label = QLabel('0 productos'); self.pos_count_label.setObjectName('Badge')
        self.pos_count_label.setAlignment(Qt.AlignCenter)
        top.addWidget(self.pos_count_label)
        v.addLayout(top)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setChildrenCollapsible(False)
        splitter.setHandleWidth(10)

        # --- Catálogo (izquierda) ---
        cat_card = self._card(); cat_card.setMinimumWidth(380)
        catv = QVBoxLayout(cat_card); catv.setContentsMargins(14,12,14,12); catv.setSpacing(8)
        cat_head = QHBoxLayout()
        cat_head.addWidget(self._section('Catálogo de productos'))
        cat_head.addStretch(1)
        hint = QLabel('Toca Agregar o presiona Enter con código'); hint.setObjectName('Hint')
        cat_head.addWidget(hint)
        catv.addLayout(cat_head)

        cat_scroll = QScrollArea(); cat_scroll.setWidgetResizable(True); cat_scroll.setFrameShape(QFrame.NoFrame)
        cat_scroll.setFixedHeight(40); cat_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.cat_bar_wrap = QWidget()
        self.cat_bar = QHBoxLayout(self.cat_bar_wrap); self.cat_bar.setContentsMargins(0,0,0,0); self.cat_bar.setSpacing(8)
        self.cat_bar.addStretch(1)
        cat_scroll.setWidget(self.cat_bar_wrap)
        catv.addWidget(cat_scroll)

        self.catalog_scroll = QScrollArea(); self.catalog_scroll.setWidgetResizable(True); self.catalog_scroll.setFrameShape(QFrame.NoFrame)
        self.catalog_scroll.viewport().installEventFilter(self)
        self.catalog_wrap = QWidget(); self.catalog_grid = QGridLayout(self.catalog_wrap)
        self.catalog_grid.setSpacing(10); self.catalog_grid.setAlignment(Qt.AlignTop|Qt.AlignLeft)
        self.catalog_scroll.setWidget(self.catalog_wrap)
        catv.addWidget(self.catalog_scroll, 1)
        splitter.addWidget(cat_card)

        # --- Venta actual (derecha: tabla amplia y despejada, pie compacto) ---
        cart_card = self._card(); cart_card.setMinimumWidth(430)
        cartv = QVBoxLayout(cart_card); cartv.setContentsMargins(16,12,16,12); cartv.setSpacing(8)

        head = QHBoxLayout(); head.setSpacing(8)
        head.addWidget(self._section('Venta actual'))
        head.addStretch(1)
        self.cart_count_label = QLabel('0 artículos'); self.cart_count_label.setObjectName('Badge')
        head.addWidget(self.cart_count_label)
        clear_top = QPushButton('Vaciar'); clear_top.setProperty('variant','secondary'); clear_top.setProperty('size','sm')
        clear_top.setIcon(make_icon('close', '#334155', 13)); clear_top.clicked.connect(self.clear_cart)
        head.addWidget(clear_top)
        cartv.addLayout(head)

        self.cart_table = self._table(['Producto','Cant.','Precio','Importe'], {1: 58, 2: 84, 3: 94})
        self.cart_table.doubleClicked.connect(self._remove_selected_cart)
        self.cart_table.verticalHeader().setDefaultSectionSize(40)
        self.cart_table.setMinimumHeight(200)
        self.cart_table.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        cartv.addWidget(self.cart_table, 1)

        # Tira compacta de cantidad + acciones sobre fila seleccionada
        qty_row = QHBoxLayout(); qty_row.setSpacing(8)
        btn_dec = QPushButton('-1'); btn_dec.setProperty('variant','secondary'); btn_dec.setProperty('size','sm')
        btn_dec.setIcon(make_icon('minus', '#334155', 14)); btn_dec.clicked.connect(self._decrement_selected_cart)
        btn_inc = QPushButton('+1'); btn_inc.setProperty('variant','primary'); btn_inc.setProperty('size','sm')
        btn_inc.setIcon(make_icon('plus', '#FFFFFF', 14)); btn_inc.clicked.connect(self._increment_selected_cart)
        btn_rm = QPushButton('Quitar seleccionado'); btn_rm.setProperty('variant','danger'); btn_rm.setProperty('size','sm')
        btn_rm.setIcon(make_icon('trash', '#B91C1C', 14)); btn_rm.clicked.connect(self._remove_selected_cart)
        qty_row.addWidget(btn_dec); qty_row.addWidget(btn_inc); qty_row.addStretch(1); qty_row.addWidget(btn_rm)
        cartv.addLayout(qty_row)

        # Pago en 3 columnas compactas
        pay_grid = QGridLayout(); pay_grid.setHorizontalSpacing(8); pay_grid.setVerticalSpacing(2)
        def _pay_cell(title, widget, col):
            lab = QLabel(title.upper()); lab.setObjectName('MetricName')
            pay_grid.addWidget(lab, 0, col)
            pay_grid.addWidget(widget, 1, col)
        self.payment_combo = QComboBox(); self.payment_combo.addItems(['Efectivo','Tarjeta','Transferencia']); self.payment_combo.setMinimumHeight(36)
        self.payment_combo.currentTextChanged.connect(self._payment_changed)
        self.received_spin = QDoubleSpinBox(); self.received_spin.setPrefix('$ '); self.received_spin.setMaximum(99999999); self.received_spin.setMinimumHeight(36); self.received_spin.valueChanged.connect(self._update_change)
        self.discount_spin = QDoubleSpinBox(); self.discount_spin.setPrefix('$ '); self.discount_spin.setMaximum(999999); self.discount_spin.setMinimumHeight(36); self.discount_spin.valueChanged.connect(self._update_total)
        _pay_cell('Pago', self.payment_combo, 0)
        _pay_cell('Recibido', self.received_spin, 1)
        _pay_cell('Descuento', self.discount_spin, 2)
        cartv.addLayout(pay_grid)

        totals_box = QFrame(); totals_box.setObjectName('TotalsBox'); totals_box.setStyleSheet('QFrame#TotalsBox{background:#F8FAFC;border:1px solid #E2E8F0;border-radius:10px;}')
        tlay = QHBoxLayout(totals_box); tlay.setContentsMargins(12,6,12,6); tlay.setSpacing(10)
        self.subtotal_label = QLabel('Subtotal: $ 0.00'); self.subtotal_label.setStyleSheet('font-size:12px;font-weight:700;color:#475569;border:none;background:transparent;')
        self.tax_label = QLabel('Impuesto: $ 0.00'); self.tax_label.setStyleSheet('font-size:12px;font-weight:700;color:#475569;border:none;background:transparent;')
        self.change_label = QLabel('Cambio: $ 0.00'); self.change_label.setStyleSheet('font-size:13px;font-weight:900;color:#059669;border:none;background:transparent;')
        tlay.addWidget(self.subtotal_label); tlay.addStretch(1); tlay.addWidget(self.tax_label); tlay.addStretch(1); tlay.addWidget(self.change_label)
        cartv.addWidget(totals_box)

        # Total + Botón COBRAR lado a lado (mucha mayor altura libre para productos seleccionados)
        pay_bar = QHBoxLayout(); pay_bar.setSpacing(10)
        banner = QFrame(); banner.setObjectName('TotalBanner')
        blay = QVBoxLayout(banner); blay.setContentsMargins(14,6,14,6); blay.setSpacing(0)
        bsub = QLabel('TOTAL A COBRAR'); bsub.setObjectName('TotalBannerSub'); bsub.setAlignment(Qt.AlignCenter)
        blay.addWidget(bsub)
        self.total_label = QLabel('$ 0.00 MXN'); self.total_label.setObjectName('TotalBannerText'); self.total_label.setAlignment(Qt.AlignCenter)
        blay.addWidget(self.total_label)
        charge = QPushButton('COBRAR  (F10)'); charge.setProperty('variant','success'); charge.setProperty('size','lg')
        charge.setIcon(make_icon('check', '#FFFFFF', 18)); charge.setMinimumHeight(54); charge.clicked.connect(self.checkout)
        pay_bar.addWidget(banner, 5)
        pay_bar.addWidget(charge, 4)
        cartv.addLayout(pay_bar)

        splitter.addWidget(cart_card)
        splitter.setStretchFactor(0, 5)
        splitter.setStretchFactor(1, 5)
        splitter.setSizes([580, 540])
        v.addWidget(splitter, 1)
        return w

    def eventFilter(self, obj, event):
        if hasattr(self, 'catalog_scroll') and obj is self.catalog_scroll.viewport() and event.type() == QEvent.Resize:
            cols = max(2, min(4, max(360, self.catalog_scroll.viewport().width()) // 185))
            if cols != self._pos_cols:
                self._pos_cols = cols
                self.refresh_catalog()
        return super().eventFilter(obj, event)

    def _set_pos_category(self, cat):
        self._pos_category = cat
        self.refresh_catalog()

    def _refresh_category_bar(self, all_products):
        while self.cat_bar.count():
            it = self.cat_bar.takeAt(0)
            if it.widget(): it.widget().deleteLater()
        cats = ['Todos'] + sorted({(p.get('category') or 'General').strip() for p in all_products if (p.get('category') or '').strip()})
        if self._pos_category not in cats:
            self._pos_category = 'Todos'
        for cat in cats:
            b = QPushButton(cat); b.setObjectName('CatChip')
            active = (cat == self._pos_category)
            b.setProperty('active', 'true' if active else 'false')
            b.clicked.connect(lambda checked=False, c=cat: self._set_pos_category(c))
            self.cat_bar.addWidget(b)
        self.cat_bar.addStretch(1)

    def refresh_pos(self):
        self.refresh_catalog()

    def refresh_catalog(self):
        while self.catalog_grid.count():
            it = self.catalog_grid.takeAt(0)
            if it.widget(): it.widget().deleteLater()
        term = self.pos_search.text().strip()
        all_products = self.store.list_products(term)
        self._refresh_category_bar(self.store.list_products(''))
        if self._pos_category and self._pos_category != 'Todos':
            products = [p for p in all_products if (p.get('category') or 'General').strip() == self._pos_category]
        else:
            products = all_products
        if hasattr(self, 'pos_count_label'):
            self.pos_count_label.setText(f"{len(products)} productos")
        if hasattr(self, 'catalog_scroll'):
            vw = max(420, self.catalog_scroll.viewport().width())
            cols = max(2, min(4, vw // 185))
        else:
            cols = 3
        self._pos_cols = cols
        for i,p in enumerate(products):
            accent = _category_color(p.get('category') or 'General')
            card = QFrame(); card.setObjectName('ProductTile'); card.setMinimumSize(160, 158)
            cv = QVBoxLayout(card); cv.setContentsMargins(12,10,12,12); cv.setSpacing(5)
            bar = QFrame(); bar.setFixedHeight(4); bar.setStyleSheet(f'background:{accent}; border:none; border-radius:2px;')
            cv.addWidget(bar)
            cat_row = QHBoxLayout()
            cat = QLabel((p.get('category') or 'General').upper())
            cat.setStyleSheet(f'color:{accent}; font-size:10px; font-weight:900; letter-spacing:0.8px; background:transparent;')
            cat_row.addWidget(cat); cat_row.addStretch(1)
            cv.addLayout(cat_row)
            name = QLabel(p['name']); name.setWordWrap(True)
            name.setStyleSheet('font-weight:800; font-size:13px; color:#0F1E33; background:transparent;')
            cv.addWidget(name)
            price = QLabel(money(p['price']))
            price.setStyleSheet(f'color:{accent}; font-size:19px; font-weight:900; background:transparent;')
            cv.addWidget(price)
            stock_txt = f"{p['sku']}  ·  Stock: {float(p['stock']):g} {p.get('unit') or ''}"
            stock = QLabel(stock_txt)
            stock.setStyleSheet('font-weight:700; font-size:11px; color:#059669; background:transparent;' if float(p['stock']) > 0 else 'font-weight:700; font-size:11px; color:#DC2626; background:transparent;')
            cv.addWidget(stock)
            cv.addStretch(1)
            b = QPushButton('Agregar'); b.setProperty('variant','primary'); b.setProperty('size','sm')
            b.setIcon(make_icon('plus', '#FFFFFF', 14))
            b.setMinimumHeight(38)
            b.setEnabled(float(p['stock']) > 0)
            b.clicked.connect(lambda checked=False, prod=p: self.add_to_cart(prod))
            cv.addWidget(b)
            self.catalog_grid.addWidget(card, i // cols, i % cols)

    def _increment_selected_cart(self):
        r = self.cart_table.currentRow()
        if r < 0 or r >= len(self.cart): return
        x = self.cart[r]
        if x['quantity'] + 1 > x['stock']:
            QMessageBox.warning(self, 'Inventario', 'No hay existencia suficiente.'); return
        x['quantity'] += 1
        self._refresh_cart()
        self.cart_table.selectRow(r)

    def _decrement_selected_cart(self):
        r = self.cart_table.currentRow()
        if r < 0 or r >= len(self.cart): return
        x = self.cart[r]
        if x['quantity'] > 1:
            x['quantity'] -= 1
            self._refresh_cart()
            self.cart_table.selectRow(r)
        else:
            del self.cart[r]
            self._refresh_cart()

    def _barcode_enter(self):
        term = self.pos_search.text().strip()
        if not term: return
        rows = self.store.list_products(term)
        exact = [p for p in rows if (p.get('barcode') or '').lower()==term.lower() or p.get('sku','').lower()==term.lower()]
        pick = exact[0] if exact else (rows[0] if len(rows)==1 else None)
        if pick:
            self.add_to_cart(pick)
            self.pos_search.clear()

    def add_to_cart(self, p):
        item = next((x for x in self.cart if x['id']==p['id']), None)
        if item:
            if item['quantity'] + 1 > float(p['stock']):
                QMessageBox.warning(self,'Inventario','No hay existencia suficiente.'); return
            item['quantity'] += 1
        else:
            if float(p['stock']) <= 0:
                QMessageBox.warning(self,'Inventario','Producto sin existencia.'); return
            self.cart.append({'id':p['id'],'name':p['name'],'price':float(p['price']),'quantity':1,'stock':float(p['stock'])})
        self._refresh_cart()

    def _refresh_cart(self):
        self.cart_table.setRowCount(len(self.cart))
        for i,x in enumerate(self.cart):
            vals = [x['name'], f"{x['quantity']:g}", money(x['price']), money(x['price']*x['quantity'])]
            for j,v in enumerate(vals):
                item = QTableWidgetItem(v)
                f = item.font()
                if j in (0, 3):
                    f.setBold(True)
                    item.setFont(f)
                item.setForeground(QColor('#0F172A'))
                if j>0: item.setTextAlignment(Qt.AlignRight|Qt.AlignVCenter)
                self.cart_table.setItem(i,j,item)
        if self.cart:
            self.cart_table.scrollToBottom()
        if hasattr(self, 'cart_count_label'):
            n = sum(float(x['quantity']) for x in self.cart)
            self.cart_count_label.setText(f"{n:g} artículos · {len(self.cart)} productos")
        self._update_total()

    def _remove_selected_cart(self):
        r = self.cart_table.currentRow()
        if r>=0 and r < len(self.cart):
            del self.cart[r]
            self._refresh_cart()

    def _payment_changed(self, text):
        is_cash = text == 'Efectivo'
        self.received_spin.setEnabled(is_cash)
        if not is_cash:
            self.received_spin.setValue(self.total)
        self._update_change()

    def _update_total(self):
        subtotal = sum(x['price']*x['quantity'] for x in self.cart)
        discount = float(self.discount_spin.value() or 0)
        discount = min(max(discount,0), subtotal)
        tax_rate = float((self.settings.get('tax',{}) or {}).get('rate') or 0) / 100.0
        tax_enabled = bool((self.settings.get('tax',{}) or {}).get('enabled'))
        included = bool((self.settings.get('tax',{}) or {}).get('included_in_price', True))
        taxable = max(0, subtotal-discount)
        tax = 0.0
        if tax_enabled and tax_rate > 0:
            if included:
                tax = taxable - (taxable/(1+tax_rate))
                total = taxable
            else:
                tax = taxable*tax_rate
                total = taxable+tax
        else:
            total = taxable
        self.total = round(total,2)
        self._current_tax = round(tax,2)
        self.subtotal_label.setText(f"Subtotal: {money(subtotal)}")
        self.tax_label.setText(f"Impuesto: {money(tax)}")
        self.total_label.setText(f"{money(total)} MXN")
        if self.payment_combo.currentText() != 'Efectivo':
            self.received_spin.setValue(self.total)
        self._update_change()

    def _update_change(self):
        recv = float(self.received_spin.value() or 0)
        change = max(0, recv - self.total) if self.payment_combo.currentText()=='Efectivo' else 0
        self.change_label.setText(f"Cambio: {money(change)}")

    def clear_cart(self):
        self.cart = []; self.discount_spin.setValue(0); self.received_spin.setValue(0); self._refresh_cart()

    def checkout(self):
        if not self.cart:
            QMessageBox.information(self,'Venta','Agrega productos al carrito.'); return
        payment = self.payment_combo.currentText()
        received = float(self.received_spin.value() or 0)
        if payment == 'Efectivo' and received < self.total:
            val, ok = QInputDialog.getDouble(self,'Efectivo recibido','Importe recibido:', max(self.total, received), 0, 99999999, 2)
            if not ok: return
            received = val
        if payment == 'Efectivo' and received < self.total:
            QMessageBox.warning(self,'Pago','El efectivo recibido no cubre el total.'); return
        try:
            tax_rate = float((self.settings.get('tax',{}) or {}).get('rate') or 0) / 100.0
            tax_enabled = bool((self.settings.get('tax',{}) or {}).get('enabled'))
            included = bool((self.settings.get('tax',{}) or {}).get('included_in_price', True))
            result = self.store.checkout(self.cart, payment, received, customer=None, discount=float(self.discount_spin.value() or 0),
                                         tax_rate=(tax_rate if tax_enabled else 0), tax_included=included,
                                         user=self.auth.current_user)
        except Exception as e:
            QMessageBox.critical(self,'No se pudo cobrar', str(e)); return
        sale = result['sale']; items = result['items']
        business = self.settings.get('business',{})
        ticket_text = build_ticket_text(business=business, sale=sale, items=items, cashier=self.auth.current_user.display_name, customer='')
        self.clear_cart(); self.refresh_all()
        dlg = TicketDialog(ticket_text, sale, items, self.settings, parent=self)
        dlg.exec()

    # ---------- Products ----------
    def _build_products(self):
        w,v = self._page()
        bar = QHBoxLayout()
        self.prod_search = QLineEdit(); self.prod_search.setPlaceholderText('Buscar producto...'); self.prod_search.setMinimumHeight(48)
        self.prod_search.textChanged.connect(self.refresh_products)
        bar.addWidget(self.prod_search,1)
        add = QPushButton('Nuevo producto'); add.setProperty('variant','primary'); add.setIcon(make_icon('plus', '#FFFFFF', 16)); add.setMinimumHeight(44); add.clicked.connect(lambda: self.product_dialog())
        edit = QPushButton('Editar'); edit.setProperty('variant','secondary'); edit.setIcon(make_icon('edit', '#334155', 16)); edit.setMinimumHeight(44); edit.clicked.connect(self.edit_selected_product)
        delete = QPushButton('Eliminar / desactivar'); delete.setProperty('variant','danger'); delete.setIcon(make_icon('trash', '#B91C1C', 16)); delete.setMinimumHeight(44); delete.clicked.connect(self.delete_selected_product)
        bar.addWidget(add); bar.addWidget(edit); bar.addWidget(delete)
        v.addLayout(bar)
        self.products_table = self._table(['ID','SKU','Código','Nombre','Categoría','Costo','Precio','Stock','Mínimo','Unidad'], {0: 54, 5: 82, 6: 82, 7: 72, 8: 72, 9: 68})
        self.products_table.doubleClicked.connect(self.edit_selected_product)
        v.addWidget(self.products_table,1)
        return w

    def refresh_products(self):
        term = self.prod_search.text().strip() if hasattr(self,'prod_search') else ''
        rows = self.store.list_products(term, include_inactive=False)
        self._products_rows = rows
        self._fill(self.products_table, rows, ['id','sku','barcode','name','category','cost','price','stock','min_stock','unit'])

    def edit_selected_product(self):
        pid = self._selected_id(self.products_table)
        if not pid: return
        row = self.store.get_product(pid)
        if row: self.product_dialog(row)

    def delete_selected_product(self):
        pid = self._selected_id(self.products_table)
        if not pid: return
        row = self.store.get_product(pid)
        if not row: return
        if not self._require_admin('eliminar o desactivar productos'): return
        if QMessageBox.question(self,'Confirmar', f"¿Eliminar/desactivar '{row['name']}'?") != QMessageBox.Yes:
            return
        try:
            self.store.delete_product(pid, user=self.auth.current_user)
            self.refresh_all()
        except Exception as e:
            QMessageBox.critical(self,'Producto', str(e))

    def product_dialog(self, row=None):
        if not self.require_edit_mode('administrar productos'):
            return
        d = QDialog(self); d.setWindowTitle('Producto'); d.setMinimumWidth(520)
        form = QFormLayout(d)
        vals = row or {}
        sku = QLineEdit(str(vals.get('sku','')))
        barcode = QLineEdit(str(vals.get('barcode') or ''))
        name = QLineEdit(str(vals.get('name','')))
        desc = QTextEdit(); desc.setMaximumHeight(70); desc.setPlainText(str(vals.get('description') or ''))
        category = QLineEdit(str(vals.get('category') or 'General'))
        cost = QDoubleSpinBox(); cost.setMaximum(9999999); cost.setDecimals(2); cost.setValue(float(vals.get('cost') or 0))
        price = QDoubleSpinBox(); price.setMaximum(9999999); price.setDecimals(2); price.setValue(float(vals.get('price') or 0))
        stock = QDoubleSpinBox(); stock.setMaximum(9999999); stock.setDecimals(3); stock.setValue(float(vals.get('stock') or 0))
        min_stock = QDoubleSpinBox(); min_stock.setMaximum(9999999); min_stock.setDecimals(3); min_stock.setValue(float(vals.get('min_stock') or 0))
        unit = QLineEdit(str(vals.get('unit') or 'Pza'))
        image_path = QLineEdit(str(vals.get('image_path') or ''))
        pick = QPushButton('Seleccionar imagen...')
        def pick_img():
            path, _ = QFileDialog.getOpenFileName(self,'Imagen de producto','','Imágenes (*.png *.jpg *.jpeg *.webp)')
            if path: image_path.setText(path)
        pick.clicked.connect(pick_img)
        img_row = QHBoxLayout(); img_row.addWidget(image_path,1); img_row.addWidget(pick)
        form.addRow('SKU *', sku)
        form.addRow('Código de barras', barcode)
        form.addRow('Nombre *', name)
        form.addRow('Descripción', desc)
        form.addRow('Categoría', category)
        form.addRow('Costo', cost)
        form.addRow('Precio *', price)
        form.addRow('Existencia', stock)
        form.addRow('Stock mínimo', min_stock)
        form.addRow('Unidad', unit)
        form.addRow('Imagen', img_row)
        btns = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        btns.accepted.connect(d.accept); btns.rejected.connect(d.reject)
        form.addRow(btns)
        if d.exec() != QDialog.Accepted: return
        data = dict(sku=sku.text().strip(), barcode=barcode.text().strip() or None, name=name.text().strip(),
                    description=desc.toPlainText().strip(), category=category.text().strip() or 'General',
                    cost=cost.value(), price=price.value(), stock=stock.value(), min_stock=min_stock.value(),
                    unit=unit.text().strip() or 'Pza', image_path=image_path.text().strip(), active=1)
        if not data['sku'] or not data['name']:
            QMessageBox.warning(self,'Producto','SKU y nombre son obligatorios.'); return
        try:
            self.store.save_product(data, row['id'] if row else None, user=self.auth.current_user)
            self.refresh_all()
        except Exception as e:
            QMessageBox.critical(self,'Producto', str(e))

    # ---------- Inventory ----------
    def _build_inventory(self):
        w,v = self._page()
        bar = QHBoxLayout()
        add = QPushButton('Registrar movimiento'); add.setProperty('variant','primary'); add.setIcon(make_icon('plus', '#FFFFFF', 16)); add.setMinimumHeight(44); add.clicked.connect(self.stock_dialog)
        bar.addWidget(add); bar.addStretch(1)
        v.addLayout(bar)
        self.inv_table = self._table(['Fecha','SKU','Producto','Tipo','Cantidad','Referencia','Notas','Usuario'])
        v.addWidget(self.inv_table,1)
        return w

    def refresh_inventory(self):
        rows = self.store.list_movements(500)
        self._fill(self.inv_table, rows, ['created_at','sku','name','movement_type','quantity','reference','notes','username'])

    def stock_dialog(self):
        self._require_admin('registrar movimientos de inventario')
        prods = self.store.list_products('')
        if not prods: QMessageBox.warning(self,'Inventario','No hay productos.'); return
        d = QDialog(self); d.setWindowTitle('Movimiento de inventario'); f = QFormLayout(d)
        prod = QComboBox()
        for p in prods: prod.addItem(f"{p['name']} (stock {float(p['stock']):g})", p['id'])
        kind = QComboBox(); kind.addItems(['Entrada','Salida','Ajuste'])
        qty = QDoubleSpinBox(); qty.setRange(0.001,999999); qty.setDecimals(3); qty.setValue(1)
        note = QLineEdit()
        for lbl,wid in [('Producto',prod),('Tipo',kind),('Cantidad',qty),('Motivo',note)]: f.addRow(lbl,wid)
        btns = QDialogButtonBox(QDialogButtonBox.Save|QDialogButtonBox.Cancel); btns.accepted.connect(d.accept); btns.rejected.connect(d.reject); f.addRow(btns)
        if d.exec()!=QDialog.Accepted: return
        q = float(qty.value())
        if kind.currentText()=='Salida': q = -q
        try:
            self.store.stock_move(prod.currentData(), q, kind.currentText(), note.text().strip(), user=self.auth.current_user)
            self.refresh_all()
        except Exception as e:
            QMessageBox.warning(self,'Inventario', str(e))

    # ---------- Purchases ----------
    def _build_purchases(self):
        w,v = self._page()
        bar = QHBoxLayout()
        add = QPushButton('Registrar compra'); add.setProperty('variant','primary'); add.setIcon(make_icon('plus', '#FFFFFF', 16)); add.setMinimumHeight(44); add.clicked.connect(self.purchase_dialog)
        bar.addWidget(add); bar.addStretch(1)
        v.addLayout(bar)
        self.purchases_table = self._table(['ID','Fecha','Referencia','Proveedor','Total','Estado'], {0: 54})
        v.addWidget(self.purchases_table,1)
        return w

    def refresh_purchases(self):
        self._fill(self.purchases_table, self.store.list_purchases(), ['id','created_at','reference','supplier','total','status'])

    def purchase_dialog(self):
        self._require_admin('registrar compras')
        prods = self.store.list_products('')
        sups = self.store.list_contacts('suppliers')
        if not prods: QMessageBox.warning(self,'Compra','Registra productos primero.'); return
        d=QDialog(self); d.setWindowTitle('Compra / recepción'); f=QFormLayout(d)
        supplier = QComboBox(); supplier.addItem('Sin proveedor', None)
        for s in sups: supplier.addItem(s['name'], s['id'])
        product = QComboBox()
        for p in prods: product.addItem(p['name'], p['id'])
        ref = QLineEdit('COMPRA')
        qty = QDoubleSpinBox(); qty.setRange(0.001,999999); qty.setDecimals(3); qty.setValue(1)
        cost = QDoubleSpinBox(); cost.setRange(0,9999999); cost.setDecimals(2); cost.setValue(float(prods[0].get('cost') or 0))
        def on_prod(i):
            p = prods[i] if 0<=i<len(prods) else None
            if p: cost.setValue(float(p.get('cost') or 0))
        product.currentIndexChanged.connect(on_prod)
        for lbl,wid in [('Proveedor',supplier),('Referencia',ref),('Producto',product),('Cantidad',qty),('Costo unitario',cost)]: f.addRow(lbl,wid)
        btns = QDialogButtonBox(QDialogButtonBox.Save|QDialogButtonBox.Cancel); btns.accepted.connect(d.accept); btns.rejected.connect(d.reject); f.addRow(btns)
        if d.exec()!=QDialog.Accepted: return
        try:
            self.store.purchase(supplier.currentData(), ref.text().strip() or 'COMPRA', product.currentData(), qty.value(), cost.value(), user=self.auth.current_user)
            self.refresh_all()
        except Exception as e:
            QMessageBox.critical(self,'Compra', str(e))

    # ---------- Contacts ----------
    def _build_contacts(self, table):
        w,v = self._page()
        bar = QHBoxLayout()
        add = QPushButton('Agregar'); add.setProperty('variant','primary'); add.setIcon(make_icon('plus', '#FFFFFF', 16)); add.setMinimumHeight(44); add.clicked.connect(lambda: self.contact_dialog(table))
        edit = QPushButton('Editar'); edit.setProperty('variant','secondary'); edit.setIcon(make_icon('edit', '#334155', 16)); edit.setMinimumHeight(44); edit.clicked.connect(lambda: self.edit_contact(table))
        delete = QPushButton('Desactivar'); delete.setProperty('variant','danger'); delete.setIcon(make_icon('trash', '#B91C1C', 16)); delete.setMinimumHeight(44); delete.clicked.connect(lambda: self.delete_contact(table))
        bar.addWidget(add); bar.addWidget(edit); bar.addWidget(delete); bar.addStretch(1)
        v.addLayout(bar)
        t = self._table(['ID','Nombre','Teléfono','Correo','Dirección'], {0: 54})
        v.addWidget(t,1)
        setattr(self, f'table_{table}', t)
        return w

    def refresh_contacts(self, table):
        t = getattr(self, f'table_{table}')
        rows = self.store.list_contacts(table)
        self._fill(t, rows, ['id','name','phone','email','address'])

    def contact_dialog(self, table, row=None):
        self._require_admin('administrar contactos')
        d=QDialog(self); d.setWindowTitle('Contacto'); f=QFormLayout(d)
        fields = {}
        for k,label in [('name','Nombre *'),('phone','Teléfono'),('email','Correo'),('address','Dirección'),('notes','Notas')]:
            w = QLineEdit(str((row or {}).get(k) or ''))
            fields[k]=w; f.addRow(label,w)
        btns = QDialogButtonBox(QDialogButtonBox.Save|QDialogButtonBox.Cancel); btns.accepted.connect(d.accept); btns.rejected.connect(d.reject); f.addRow(btns)
        if d.exec()!=QDialog.Accepted: return
        data = {k:v.text().strip() for k,v in fields.items()}
        if not data['name']: QMessageBox.warning(self,'Contacto','El nombre es obligatorio.'); return
        try:
            self.store.save_contact(table, data, cid=(row['id'] if row else None), user=self.auth.current_user)
            self.refresh_contacts(table)
            pass
        except Exception as e:
            QMessageBox.critical(self,'Contacto', str(e))

    def edit_contact(self, table):
        t = getattr(self,f'table_{table}'); cid = self._selected_id(t)
        if not cid: return
        row = self.store.db.one(f"SELECT * FROM {table} WHERE id=?", (cid,))
        if row: self.contact_dialog(table, row)

    def delete_contact(self, table):
        t = getattr(self,f'table_{table}'); cid = self._selected_id(t)
        if not cid: return
        row = self.store.db.one(f"SELECT name FROM {table} WHERE id=?", (cid,))
        if not row: return
        self._require_admin('desactivar contactos')
        if QMessageBox.question(self,'Confirmar', f"¿Desactivar '{row['name']}'?" ) != QMessageBox.Yes: return
        self.store.delete_contact(table, cid, user=self.auth.current_user)
        self.refresh_contacts(table)


    # ---------- Cash ----------
    def _build_cash(self):
        scroll, v = self._scrollable_page()
        # Acciones principales: botones grandes y vibrantes con iconos vectoriales
        top = QHBoxLayout(); top.setSpacing(12)
        actions = [
            ('Abrir caja', self.cash_open, 'primary', 'unlock', '#FFFFFF'),
            ('Registrar ingreso', lambda: self.cash_move_kind('Entrada'), 'success', 'arrow_down', '#FFFFFF'),
            ('Registrar salida', lambda: self.cash_move_kind('Retiro'), 'danger', 'arrow_up', '#B91C1C'),
            ('Cerrar caja', self.cash_close, 'gold', 'lock', '#451A03'),
        ]
        for text, fn, variant, ico, ico_color in actions:
            b = QPushButton(text); b.setProperty('variant', variant); b.setProperty('size', 'lg')
            b.setIcon(make_icon(ico, ico_color, 18)); b.setIconSize(QSize(18, 18))
            b.setMinimumHeight(48); b.clicked.connect(fn); top.addWidget(b, 1)
        v.addLayout(top)

        # Recuadros KPI con acento de color (estilo Restaurant Pro)
        cards = QGridLayout(); cards.setSpacing(14)
        self.cash_metric_labels = {}
        defs = [
            ('state','Estado de caja','#2563EB','cash'),
            ('opening','Fondo inicial','#475569','inventory'),
            ('sales','Ventas en efectivo','#059669','pos'),
            ('incomes','Ingresos (Entradas)','#2563EB','arrow_down'),
            ('expenses','Salidas (Retiros)','#DC2626','arrow_up'),
            ('expected','Total en caja (Esperado)','#F97316','reports'),
        ]
        for i,(k,label,accent,ico) in enumerate(defs):
            card, val = self._kpi_card(label, accent, ico)
            val.setWordWrap(True)
            cards.addWidget(card, i//3, i%3)
            self.cash_metric_labels[k]=val
        v.addLayout(cards)

        # Gráficas en recuadros + detalle del turno
        mid = QHBoxLayout(); mid.setSpacing(14)
        graph = self._card(); graph.setMinimumHeight(270)
        gv = QVBoxLayout(graph); gv.setContentsMargins(18,14,18,14); gv.setSpacing(6)
        gv.addWidget(self._section('Ingresos y salidas del turno'))
        sub1 = QLabel('Comparativo entre fondo inicial, ventas, entradas y salidas'); sub1.setObjectName('Hint')
        gv.addWidget(sub1)
        self.cash_bar_chart = BarChartWidget()
        gv.addWidget(self.cash_bar_chart, 1)
        self.cash_graph_note = QLabel('Abre una caja para comenzar a registrar movimientos.')
        self.cash_graph_note.setObjectName('Hint'); self.cash_graph_note.setWordWrap(True)
        gv.addWidget(self.cash_graph_note)
        mid.addWidget(graph, 3)

        donut_card = self._card(); donut_card.setMinimumHeight(270)
        dv = QVBoxLayout(donut_card); dv.setContentsMargins(18,14,18,14); dv.setSpacing(6)
        dv.addWidget(self._section('Balance ingresos vs salidas'))
        sub2 = QLabel('Proporción de flujo de efectivo en caja'); sub2.setObjectName('Hint')
        dv.addWidget(sub2)
        self.cash_donut = DonutChartWidget()
        dv.addWidget(self.cash_donut, 1)
        self.cash_legend = QLabel('')
        self.cash_legend.setWordWrap(True); self.cash_legend.setStyleSheet('font-size:12px;font-weight:700;color:#334155;')
        dv.addWidget(self.cash_legend)
        mid.addWidget(donut_card, 2)

        side = self._card(); side.setMinimumHeight(270)
        sv = QVBoxLayout(side); sv.setContentsMargins(18,14,18,14); sv.setSpacing(8)
        sv.addWidget(self._section('Resumen del turno'))
        self.cash_status_badge = QLabel('Sin sesión abierta'); self.cash_status_badge.setObjectName('Badge')
        sv.addWidget(self.cash_status_badge)
        self.cash_detail_rows = {}
        detail_defs = [
            ('opened', 'Apertura', '#475569'),
            ('opening', 'Fondo inicial', '#0F1E33'),
            ('sales', 'Ventas efectivo', '#059669'),
            ('incomes', 'Otros ingresos', '#2563EB'),
            ('expenses', 'Salidas / retiros', '#DC2626'),
            ('expected', 'Esperado en caja', '#F97316'),
        ]
        for dk, dlabel, dcolor in detail_defs:
            row_f = QFrame(); row_f.setObjectName('DetailRow'); row_f.setStyleSheet('QFrame#DetailRow{background:#F8FAFC;border:1px solid #E2E8F0;border-radius:8px;}')
            rl = QHBoxLayout(row_f); rl.setContentsMargins(10,6,10,6)
            kl = QLabel(dlabel); kl.setStyleSheet('font-size:12px;font-weight:700;color:#475569;border:none;background:transparent;')
            vl = QLabel('-'); vl.setStyleSheet(f'font-size:13px;font-weight:900;color:{dcolor};border:none;background:transparent;')
            vl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            rl.addWidget(kl); rl.addStretch(1); rl.addWidget(vl)
            sv.addWidget(row_f)
            self.cash_detail_rows[dk] = vl
        sv.addStretch(1)
        mid.addWidget(side, 2)
        v.addLayout(mid)

        table_card = self._card(); table_card.setMinimumHeight(235)
        tv = QVBoxLayout(table_card); tv.setContentsMargins(18,14,18,14); tv.setSpacing(8)
        tv.addWidget(self._section('Movimientos de caja'))
        self.cash_table = self._table(['Fecha','Tipo','Importe','Descripción'], {0: 170, 1: 110, 2: 120})
        tv.addWidget(self.cash_table, 1)
        v.addWidget(table_card, 1)
        return scroll

    def refresh_cash(self):
        s = self.store.cash_summary()
        if s:
            sales = float(s.get('sales_cash', 0) or 0)
            incomes = float(s.get('entradas', 0) or 0)
            expenses = float(s.get('retiros', 0) or 0)
            expected = float(s.get('expected', 0) or 0)
            opening = float(s['opening_amount'] or 0)
            self.cash_metric_labels['state'].setText('ABIERTA')
            self.cash_metric_labels['state'].setStyleSheet('font-size:24px;font-weight:900;color:#059669;')
            self.cash_metric_labels['opening'].setText(money(opening))
            self.cash_metric_labels['sales'].setText(money(sales))
            self.cash_metric_labels['incomes'].setText(money(incomes))
            self.cash_metric_labels['expenses'].setText(money(expenses))
            self.cash_metric_labels['expected'].setText(money(expected))
            self.cash_status_badge.setText('SESIÓN DE CAJA ACTIVA')
            self.cash_detail_rows['opened'].setText(format_datetime_es(s.get('opened_at',''), with_seconds=False))
            self.cash_detail_rows['opening'].setText(money(opening))
            self.cash_detail_rows['sales'].setText(money(sales))
            self.cash_detail_rows['incomes'].setText(money(incomes))
            self.cash_detail_rows['expenses'].setText(money(expenses))
            self.cash_detail_rows['expected'].setText(money(expected))
            moves = self.store.list_cash_movements(s['id'])
            self._fill(self.cash_table, moves, ['created_at','movement_type','amount','description'])
            for row_idx, mv in enumerate(moves):
                kind = mv.get('movement_type', '')
                col = QColor('#DC2626') if kind in ('Retiro', 'Salida') else QColor('#059669')
                for c_idx in (1, 2):
                    it = self.cash_table.item(row_idx, c_idx)
                    if it:
                        it.setForeground(col)
            self.cash_bar_chart.set_data([
                ('Fondo', opening, '#475569'),
                ('Ventas', sales, '#059669'),
                ('Entradas', incomes, '#2563EB'),
                ('Salidas', expenses, '#DC2626'),
            ])
            ingresos = sales + incomes
            self.cash_donut.set_data([
                ('Ingresos', ingresos, '#059669'),
                ('Salidas', expenses, '#DC2626'),
            ], center_top=money(expected), center_bottom='EN CAJA')
            total_mov = ingresos + expenses
            if total_mov > 0:
                self.cash_legend.setText(
                    f"Ingresos: {money(ingresos)} ({ingresos/total_mov*100:.0f}%)   ·   "
                    f"Salidas: {money(expenses)} ({expenses/total_mov*100:.0f}%)"
                )
            else:
                self.cash_legend.setText('Sin movimientos registrados en esta sesión.')
            self.cash_graph_note.setText('Comparativo actualizado de la sesión de caja en curso.')
        else:
            for k in self.cash_metric_labels:
                self.cash_metric_labels[k].setText('-' if k != 'state' else 'CERRADA')
            self.cash_metric_labels['state'].setStyleSheet('font-size:24px;font-weight:900;color:#64748B;')
            for k in ('opening','sales','incomes','expenses','expected'):
                self.cash_metric_labels[k].setText(money(0))
            self.cash_status_badge.setText('CAJA CERRADA')
            for dk in self.cash_detail_rows:
                self.cash_detail_rows[dk].setText('-' if dk == 'opened' else money(0))
            self._fill(self.cash_table, [], ['created_at','movement_type','amount','description'])
            self.cash_bar_chart.set_data([('Fondo', 0, '#475569'), ('Ventas', 0, '#059669'), ('Entradas', 0, '#2563EB'), ('Salidas', 0, '#DC2626')])
            self.cash_donut.set_data([], center_top='', center_bottom='')
            self.cash_legend.setText('Abre caja para visualizar la gráfica de balance.')
            self.cash_graph_note.setText('Abre una caja para comenzar a registrar ingresos y salidas.')

    def cash_open(self):
        amt, ok = QInputDialog.getDouble(self,'Abrir caja','Fondo inicial:',0,0,99999999,2)
        if not ok: return
        try: self.store.open_cash(amt, user=self.auth.current_user); self.refresh_cash()
        except Exception as e: QMessageBox.warning(self,'Caja', str(e))

    def cash_move_kind(self, kind):
        title = 'Registrar entrada' if kind == 'Entrada' else 'Registrar retiro'
        amt, ok = QInputDialog.getDouble(self, title, 'Importe:', 0, 0.01, 99999999, 2)
        if not ok: return
        desc, ok = QInputDialog.getText(self, title, 'Descripción:')
        if not ok: return
        try:
            self.store.cash_move(kind, amt, desc, user=self.auth.current_user)
            self.refresh_cash(); self.refresh_dashboard()
        except Exception as e:
            QMessageBox.warning(self,'Caja', str(e))

    def cash_close(self):
        amt, ok = QInputDialog.getDouble(self,'Cerrar caja','Efectivo contado:',0,0,99999999,2)
        if not ok: return
        try:
            expected, diff = self.store.close_cash(amt, user=self.auth.current_user)
            QMessageBox.information(self,'Corte de caja', f'Esperado: {money(expected)}\nContado: {money(amt)}\nDiferencia: {money(diff)}')
            self.refresh_cash(); self.refresh_dashboard()
        except Exception as e:
            QMessageBox.warning(self,'Caja', str(e))

    # ---------- Reports ----------
    def _build_reports(self):
        w,v = self._page()
        bar = QHBoxLayout()
        export = QPushButton('Exportar ventas CSV'); export.setProperty('variant','primary'); export.setIcon(make_icon('download', '#FFFFFF', 16)); export.setMinimumHeight(44); export.clicked.connect(self.export_csv)
        cancel = QPushButton('Cancelar venta seleccionada'); cancel.setProperty('variant','danger'); cancel.setIcon(make_icon('close', '#B91C1C', 16)); cancel.setMinimumHeight(44); cancel.clicked.connect(self.cancel_selected_sale)
        bar.addWidget(export); bar.addWidget(cancel); bar.addStretch(1)
        v.addLayout(bar)
        self.reports_table = self._table(['ID','Ticket','Fecha','Subtotal','Descuento','Impuesto','Total','Pago','Estado'], {0: 54})
        v.addWidget(self.reports_table,1)
        return w

    def refresh_reports(self):
        rows = self.store.list_sales(300)
        self._fill(self.reports_table, rows, ['id','ticket','created_at','subtotal','discount','tax','total','payment_method','status'])

    def export_csv(self):
        path, _ = QFileDialog.getSaveFileName(self,'Exportar ventas','Punto8_ventas.csv','CSV (*.csv)')
        if not path: return
        try:
            self.store.export_sales_csv(path)
            QMessageBox.information(self,'Exportación','Archivo CSV exportado correctamente.')
        except Exception as e:
            QMessageBox.critical(self,'Exportación', str(e))

    def cancel_selected_sale(self):
        sid = self._selected_id(self.reports_table)
        if not sid: return
        self._require_admin('cancelar ventas')
        reason, ok = QInputDialog.getText(self,'Cancelar venta','Motivo de cancelación:')
        if not ok or not reason.strip(): return
        try:
            self.store.cancel_sale(sid, reason.strip(), user=self.auth.current_user)
            self.refresh_all()
            QMessageBox.information(self,'Venta','Venta cancelada y existencias restauradas.')
        except Exception as e:
            QMessageBox.critical(self,'Venta', str(e))



    # ---------- Settings ----------
    def _build_settings(self):
        w,v = self._page()
        self.settings_tabs = QTabWidget()
        self.settings_tabs.setDocumentMode(True)

        # --- Negocio ---
        biz = QWidget(); bl = QFormLayout(biz); bl.setContentsMargins(22,20,22,20); bl.setSpacing(12)
        bl.addRow(self._section('Datos del negocio'))
        b_hint = QLabel('Modifica aquí el nombre comercial, dirección y datos fiscales que aparecen en el sistema y tickets.')
        b_hint.setObjectName('Hint'); b_hint.setWordWrap(True); bl.addRow(b_hint)
        self.cfg_name = QLineEdit(); self.cfg_slogan = QLineEdit(); self.cfg_address = QLineEdit()
        self.cfg_phone = QLineEdit(); self.cfg_whatsapp = QLineEdit(); self.cfg_email = QLineEdit()
        self.cfg_rfc = QLineEdit(); self.cfg_regime = QLineEdit(); self.cfg_currency = QLineEdit()
        for label,wid in [('Nombre del negocio',self.cfg_name),('Eslogan',self.cfg_slogan),('Dirección',self.cfg_address),('Teléfono',self.cfg_phone),('WhatsApp',self.cfg_whatsapp),('Correo',self.cfg_email),('RFC',self.cfg_rfc),('Régimen fiscal',self.cfg_regime),('Moneda',self.cfg_currency)]:
            wid.setMinimumHeight(40)
            bl.addRow(label,wid)
        bl.addRow('', self._tab_save_button('business', 'Guardar datos del negocio'))
        self.settings_tabs.addTab(self._wrap_tab(biz), 'Negocio')

        # --- Ticket ---
        ticket = QWidget(); tl = QFormLayout(ticket); tl.setContentsMargins(22,20,22,20); tl.setSpacing(12)
        tl.addRow(self._section('Ticket y marca'))
        t_hint = QLabel('Personaliza los mensajes del comprobante de venta y el logotipo comercial.')
        t_hint.setObjectName('Hint'); t_hint.setWordWrap(True); tl.addRow(t_hint)
        self.cfg_thanks = QLineEdit(); self.cfg_footer = QLineEdit()
        self.cfg_thanks.setMinimumHeight(40); self.cfg_footer.setMinimumHeight(40)
        tl.addRow('Mensaje de agradecimiento', self.cfg_thanks)
        tl.addRow('Pie de ticket extra', self.cfg_footer)
        logo_row = QHBoxLayout(); logo_row.setSpacing(8)
        self.cfg_logo_path = QLineEdit(); self.cfg_logo_path.setPlaceholderText('Ruta del logotipo (PNG/JPG/WEBP)'); self.cfg_logo_path.setMinimumHeight(40)
        pick = QPushButton('Cargar logo...'); pick.setProperty('variant','secondary'); pick.setMinimumHeight(40); pick.clicked.connect(self.pick_logo)
        logo_row.addWidget(self.cfg_logo_path,1); logo_row.addWidget(pick)
        tl.addRow('Logotipo', logo_row)
        self.logo_preview = QLabel('Sin vista previa'); self.logo_preview.setFixedHeight(110); self.logo_preview.setAlignment(Qt.AlignLeft|Qt.AlignVCenter)
        self.logo_preview.setStyleSheet('background:#F8FAFC;border:1px dashed #CBD5E1;border-radius:10px;padding:8px;')
        tl.addRow('Vista previa', self.logo_preview)
        t_btns = QHBoxLayout(); t_btns.setSpacing(10)
        t_btns.addWidget(self._tab_save_button('ticket', 'Guardar diseño de ticket'))
        tp_btn = QPushButton('Vista previa de ticket'); tp_btn.setProperty('variant','primary'); tp_btn.setProperty('size','lg')
        tp_btn.setMinimumHeight(46); tp_btn.clicked.connect(self.preview_ticket)
        t_btns.addWidget(tp_btn); t_btns.addStretch(1)
        tl.addRow('', t_btns)
        self.settings_tabs.addTab(self._wrap_tab(ticket), 'Ticket')

        # --- Impresora ---
        pr = QWidget(); pl = QFormLayout(pr); pl.setContentsMargins(22,20,22,20); pl.setSpacing(12)
        pl.addRow(self._section('Impresora de tickets y Bluetooth'))
        p_hint = QLabel(
            'Elige el modo de impresión y selecciona tu impresora de la lista (USB, Wi-Fi o Bluetooth). '
            'Si usas impresora térmica portátil por Bluetooth sin driver de Windows, elige "Bluetooth / Puerto Serial (COM)".'
        )
        p_hint.setObjectName('Hint'); p_hint.setWordWrap(True); pl.addRow(p_hint)

        self.cfg_printer_mode = QComboBox(); self.cfg_printer_mode.setMinimumHeight(40)
        self.cfg_printer_mode.addItem('Impresora de Windows — Gráfico compatible (USB / Red / Bluetooth)', 'gdi')
        self.cfg_printer_mode.addItem('Impresora Térmica ESC/POS — Directo RAW (USB / Bluetooth Windows)', 'escpos')
        self.cfg_printer_mode.addItem('Impresora Bluetooth / Puerto Serial (COM directo)', 'bluetooth_com')
        self.cfg_printer_mode.currentIndexChanged.connect(self._on_printer_mode_changed)

        self.cfg_printer = QComboBox(); self.cfg_printer.setEditable(False); self.cfg_printer.setMinimumHeight(40)
        self.cfg_com_port = QComboBox(); self.cfg_com_port.setEditable(True); self.cfg_com_port.setMinimumHeight(40)
        self.cfg_baudrate = QComboBox(); self.cfg_baudrate.setMinimumHeight(40)
        for b_rate in (9600, 19200, 38400, 57600, 115200):
            self.cfg_baudrate.addItem(f'{b_rate} bps', b_rate)

        self.cfg_paper = QComboBox(); self.cfg_paper.addItem('58 mm (32 columnas)', 58); self.cfg_paper.addItem('80 mm (48 columnas)', 80); self.cfg_paper.setMinimumHeight(40)
        self.cfg_margin = QDoubleSpinBox(); self.cfg_margin.setRange(0,20); self.cfg_margin.setSuffix(' mm'); self.cfg_margin.setMinimumHeight(40)
        self.cfg_auto_print = QCheckBox('Imprimir ticket automáticamente al cobrar')
        self.cfg_print_logo = QCheckBox('Incluir logotipo en ticket (modo gráfico Windows)')
        self.cfg_open_drawer = QCheckBox('Abrir cajón de dinero (en modo térmico ESC/POS / Bluetooth)')

        pl.addRow('Modo de impresión', self.cfg_printer_mode)
        pl.addRow('Impresora Windows', self.cfg_printer)

        bt_row = QHBoxLayout(); bt_row.setSpacing(8)
        bt_row.addWidget(self.cfg_com_port, 2)
        bt_row.addWidget(self.cfg_baudrate, 1)
        pl.addRow('Puerto Bluetooth (COM)', bt_row)

        self.printer_list = QListWidget()
        self.printer_list.setMinimumHeight(115)
        self.printer_list.setMaximumHeight(165)
        self.printer_list.itemClicked.connect(self._on_printer_list_clicked)
        pl.addRow('Detectadas', self.printer_list)

        pl.addRow('Ancho de papel', self.cfg_paper)
        pl.addRow('Margen', self.cfg_margin)
        pl.addRow('', self.cfg_auto_print); pl.addRow('', self.cfg_print_logo); pl.addRow('', self.cfg_open_drawer)

        test_row = QHBoxLayout(); test_row.setSpacing(8)
        refresh_btn = QPushButton('Buscar impresoras y Bluetooth'); refresh_btn.setProperty('variant','orange'); refresh_btn.clicked.connect(self.load_printers)
        test_btn = QPushButton('Probar impresora'); test_btn.setProperty('variant','primary'); test_btn.setIcon(make_icon('printer', '#FFFFFF', 16)); test_btn.clicked.connect(self.test_printer)
        preview_btn = QPushButton('Vista previa ticket'); preview_btn.setProperty('variant','secondary'); preview_btn.clicked.connect(self.preview_ticket)
        for b in (refresh_btn, test_btn, preview_btn):
            b.setMinimumHeight(42); test_row.addWidget(b)
        test_row.addStretch(1)
        pl.addRow('Acciones', test_row)
        pl.addRow('', self._tab_save_button('printer', 'Guardar configuración de impresora'))
        self.settings_tabs.addTab(self._wrap_tab(pr), 'Impresora')

        # --- Impuestos ---
        tax = QWidget(); fl = QFormLayout(tax); fl.setContentsMargins(22,20,22,20); fl.setSpacing(12)
        fl.addRow(self._section('Impuestos'))
        tx_hint = QLabel('Activa o ajusta el porcentaje de impuesto según el régimen de tu negocio.')
        tx_hint.setObjectName('Hint'); tx_hint.setWordWrap(True); fl.addRow(tx_hint)
        self.cfg_tax_enabled = QCheckBox('Habilitar impuesto')
        self.cfg_tax_rate = QDoubleSpinBox(); self.cfg_tax_rate.setRange(0,100); self.cfg_tax_rate.setSuffix(' %'); self.cfg_tax_rate.setDecimals(2); self.cfg_tax_rate.setMinimumHeight(40)
        self.cfg_tax_included = QCheckBox('El precio ya incluye impuesto')
        fl.addRow('', self.cfg_tax_enabled)
        fl.addRow('Tasa', self.cfg_tax_rate)
        fl.addRow('', self.cfg_tax_included)
        hint = QLabel('Para abarrotes con precios netos al público puedes dejarlo desactivado o incluido en el precio.')
        hint.setObjectName('Hint'); hint.setWordWrap(True); fl.addRow('', hint)
        fl.addRow('', self._tab_save_button('tax', 'Guardar configuración de impuestos'))
        self.settings_tabs.addTab(self._wrap_tab(tax), 'Impuestos')

        # --- Respaldos ---
        bk = QWidget(); bkl = QVBoxLayout(bk); bkl.setContentsMargins(22,20,22,20); bkl.setSpacing(14)
        bkl.addWidget(self._section('Datos y respaldos'))
        bk_hint = QLabel('Genera copias de seguridad de tus productos, ventas y caja, o restaura un respaldo previo.')
        bk_hint.setObjectName('Hint'); bk_hint.setWordWrap(True); bkl.addWidget(bk_hint)
        info_box = QFrame(); info_box.setObjectName('InfoBox'); info_box.setStyleSheet('QFrame#InfoBox{background:#F8FAFC;border:1px solid #E2E8F0;border-radius:10px;}')
        il = QVBoxLayout(info_box); il.setContentsMargins(14,10,14,10)
        info = QLabel(f"Base de datos local: {self.store.db.path}"); info.setObjectName('Hint'); info.setTextInteractionFlags(Qt.TextSelectableByMouse); info.setWordWrap(True)
        il.addWidget(info); bkl.addWidget(info_box)
        brow = QHBoxLayout(); brow.setSpacing(10)
        b1 = QPushButton('Crear respaldo ahora'); b1.setProperty('variant','primary'); b1.setProperty('size','lg'); b1.setIcon(make_icon('save', '#FFFFFF', 16)); b1.clicked.connect(self.do_backup)
        b2 = QPushButton('Abrir carpeta de datos'); b2.setProperty('variant','secondary'); b2.setProperty('size','lg'); b2.clicked.connect(self.open_data_folder)
        b3 = QPushButton('Restaurar respaldo...'); b3.setProperty('variant','orange'); b3.setProperty('size','lg'); b3.clicked.connect(self.restore_backup)
        for b in (b1,b2,b3):
            b.setMinimumHeight(46); brow.addWidget(b)
        brow.addStretch(1)
        bkl.addLayout(brow)
        note = QLabel('Los respaldos guardan toda tu información local. La restauración crea una copia previa automática antes de reemplazar la base.')
        note.setObjectName('Hint'); note.setWordWrap(True); bkl.addWidget(note); bkl.addStretch(1)
        self.settings_tabs.addTab(self._wrap_tab(bk), 'Respaldos')

        v.addWidget(self.settings_tabs,1)
        return w

    def _tab_save_button(self, section, label='Guardar cambios de esta pestaña'):
        b = QPushButton(label); b.setProperty('variant','success'); b.setProperty('size','lg')
        b.setIcon(make_icon('save', '#FFFFFF', 16))
        b.setMinimumHeight(46)
        b.clicked.connect(lambda: self.save_settings_section(section))
        return b

    def _wrap_tab(self, inner):
        scroll = QScrollArea(); scroll.setWidgetResizable(True); scroll.setFrameShape(QFrame.NoFrame)
        card = self._card(); lay = QVBoxLayout(card); lay.setContentsMargins(0,0,0,0)
        lay.addWidget(inner)
        wrap = QWidget(); wl = QVBoxLayout(wrap); wl.setContentsMargins(0,8,0,0); wl.addWidget(card); wl.addStretch(1)
        scroll.setWidget(wrap)
        return scroll

    def _on_printer_mode_changed(self):
        mode = self.cfg_printer_mode.currentData() or 'gdi'
        is_bt = (mode == 'bluetooth_com')
        self.cfg_printer.setEnabled(not is_bt)
        self.cfg_com_port.setEnabled(is_bt)
        self.cfg_baudrate.setEnabled(is_bt)
        self.cfg_print_logo.setEnabled(mode == 'gdi')

    def _on_printer_list_clicked(self, item):
        kind = item.data(Qt.UserRole)
        val = item.data(Qt.UserRole + 1)
        if kind == 'com':
            idx_m = self.cfg_printer_mode.findData('bluetooth_com')
            if idx_m >= 0:
                self.cfg_printer_mode.setCurrentIndex(idx_m)
            idx_c = self.cfg_com_port.findData(val)
            if idx_c >= 0:
                self.cfg_com_port.setCurrentIndex(idx_c)
            else:
                self.cfg_com_port.setEditText(str(val))
        elif kind == 'win':
            if (self.cfg_printer_mode.currentData() or 'gdi') == 'bluetooth_com':
                idx_m = self.cfg_printer_mode.findData('gdi')
                if idx_m >= 0:
                    self.cfg_printer_mode.setCurrentIndex(idx_m)
            idx_p = self.cfg_printer.findData(val)
            if idx_p >= 0:
                self.cfg_printer.setCurrentIndex(idx_p)

    def load_printers(self):
        printers = list_printers()
        com_ports = list_bluetooth_com_ports()
        cur_pr = self.cfg_printer.currentData() if self.cfg_printer.currentIndex() >= 0 else ''
        cur_com = (self.cfg_com_port.currentData() or self.cfg_com_port.currentText()).strip()

        self.cfg_printer.clear()
        self.cfg_printer.addItem('(Impresora predeterminada de Windows)', '')
        for p in printers:
            self.cfg_printer.addItem(p, p)
        if cur_pr:
            idx = self.cfg_printer.findData(cur_pr)
            if idx >= 0:
                self.cfg_printer.setCurrentIndex(idx)
            else:
                self.cfg_printer.addItem(cur_pr, cur_pr)
                self.cfg_printer.setCurrentIndex(self.cfg_printer.count() - 1)

        self.cfg_com_port.clear()
        if not com_ports:
            self.cfg_com_port.addItem('(Sin puertos COM detectados - puedes escribir ej. COM4)', '')
        for cp in com_ports:
            self.cfg_com_port.addItem(cp['label'], cp['port'])
        if cur_com:
            idx = self.cfg_com_port.findData(cur_com.upper())
            if idx >= 0:
                self.cfg_com_port.setCurrentIndex(idx)
            else:
                self.cfg_com_port.setEditText(cur_com)

        if hasattr(self, 'printer_list'):
            self.printer_list.clear()
            for p in printers:
                it = QListWidgetItem(f"[Windows]  {p}")
                it.setData(Qt.UserRole, 'win')
                it.setData(Qt.UserRole + 1, p)
                self.printer_list.addItem(it)
            for cp in com_ports:
                it = QListWidgetItem(f"[Bluetooth / Serial]  {cp['label']}")
                it.setData(Qt.UserRole, 'com')
                it.setData(Qt.UserRole + 1, cp['port'])
                self.printer_list.addItem(it)
            if self.printer_list.count() == 0:
                empty_it = QListWidgetItem('No se detectaron impresoras todavía. Haz clic en "Buscar impresoras y Bluetooth".')
                empty_it.setFlags(Qt.NoItemFlags)
                self.printer_list.addItem(empty_it)

    def refresh_settings(self):
        self.settings = load_settings()
        b = self.settings.get('business',{})
        self.cfg_name.setText(b.get('name','Punto8'))
        self.cfg_slogan.setText(b.get('slogan',''))
        self.cfg_address.setText(b.get('address',''))
        self.cfg_phone.setText(b.get('phone',''))
        self.cfg_whatsapp.setText(b.get('whatsapp',''))
        self.cfg_email.setText(b.get('email',''))
        self.cfg_rfc.setText(b.get('rfc',''))
        self.cfg_regime.setText(b.get('tax_regime',''))
        self.cfg_currency.setText(b.get('currency','MXN'))
        self.cfg_thanks.setText(b.get('thank_you','¡Gracias por su compra!'))
        self.cfg_footer.setText(b.get('ticket_footer',''))
        self.cfg_logo_path.setText(b.get('logo_path',''))
        self._update_logo_preview(b.get('logo_path',''))
        pr = self.settings.get('printer',{})
        self.load_printers()
        idx_m = self.cfg_printer_mode.findData(pr.get('mode', 'gdi'))
        if idx_m >= 0:
            self.cfg_printer_mode.setCurrentIndex(idx_m)
        pname = (pr.get('name') or '').strip()
        if pname:
            idx = self.cfg_printer.findData(pname)
            if idx >= 0:
                self.cfg_printer.setCurrentIndex(idx)
            else:
                self.cfg_printer.addItem(pname, pname)
                self.cfg_printer.setCurrentIndex(self.cfg_printer.count() - 1)
        else:
            self.cfg_printer.setCurrentIndex(0)
        com_p = (pr.get('com_port') or '').strip().upper()
        if com_p:
            idx_c = self.cfg_com_port.findData(com_p)
            if idx_c >= 0:
                self.cfg_com_port.setCurrentIndex(idx_c)
            else:
                self.cfg_com_port.setEditText(com_p)
        idx_b = self.cfg_baudrate.findData(int(pr.get('baudrate', 9600)))
        if idx_b >= 0:
            self.cfg_baudrate.setCurrentIndex(idx_b)
        i = self.cfg_paper.findData(int(pr.get('paper_width_mm',80)))
        if i>=0: self.cfg_paper.setCurrentIndex(i)
        self.cfg_margin.setValue(float(pr.get('margin_mm',2)))
        self.cfg_auto_print.setChecked(bool(pr.get('auto_print', True)))
        self.cfg_print_logo.setChecked(bool(pr.get('print_logo', True)))
        self.cfg_open_drawer.setChecked(bool(pr.get('open_cash_drawer', False)))
        self._on_printer_mode_changed()
        tax = self.settings.get('tax',{})
        self.cfg_tax_enabled.setChecked(bool(tax.get('enabled', False)))
        self.cfg_tax_rate.setValue(float(tax.get('rate',0)))
        self.cfg_tax_included.setChecked(bool(tax.get('included_in_price', True)))

    def _update_logo_preview(self, path):
        p = QPixmap(path) if path and Path(path).exists() else QPixmap()
        if p.isNull() and user_logo_path().exists():
            p = QPixmap(str(user_logo_path()))
        if not p.isNull():
            self.logo_preview.setPixmap(p.scaled(260, 84, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            self.logo_preview.setText('')
        else:
            self.logo_preview.setPixmap(QPixmap()); self.logo_preview.setText('Sin logotipo seleccionado')

    def pick_logo(self):
        path, _ = QFileDialog.getOpenFileName(self,'Seleccionar logotipo','','Imágenes (*.png *.jpg *.jpeg *.webp *.bmp)')
        if not path: return
        # copy to data dir for persistence
        dest = data_dir() / ('business_logo' + Path(path).suffix.lower())
        try:
            shutil.copy2(path, dest)
            self.cfg_logo_path.setText(str(dest))
            self._update_logo_preview(str(dest))
        except Exception as e:
            QMessageBox.warning(self,'Logotipo', f'No se pudo copiar el logotipo: {e}')

    def save_settings_section(self, section):
        """Guarda SOLO la pestaña indicada (cada pestaña guarda sus cambios)."""
        data = load_settings()
        if section == 'business':
            data['business'] = {
                'name': self.cfg_name.text().strip() or 'Punto8',
                'slogan': self.cfg_slogan.text().strip(),
                'address': self.cfg_address.text().strip(),
                'phone': self.cfg_phone.text().strip(),
                'whatsapp': self.cfg_whatsapp.text().strip(),
                'email': self.cfg_email.text().strip(),
                'rfc': self.cfg_rfc.text().strip(),
                'tax_regime': self.cfg_regime.text().strip(),
                'currency': self.cfg_currency.text().strip() or 'MXN',
                'thank_you': data.get('business', {}).get('thank_you', '¡Gracias por su compra!'),
                'ticket_footer': data.get('business', {}).get('ticket_footer', ''),
                'logo_path': data.get('business', {}).get('logo_path', ''),
            }
            msg = 'Datos del negocio guardados.'
        elif section == 'ticket':
            b = dict(data.get('business', {}))
            b['thank_you'] = self.cfg_thanks.text().strip() or '¡Gracias por su compra!'
            b['ticket_footer'] = self.cfg_footer.text().strip()
            b['logo_path'] = self.cfg_logo_path.text().strip()
            data['business'] = b
            msg = 'Ticket y logotipo guardados.'
        elif section == 'printer':
            data['printer'] = self._collect_printer_settings()
            msg = 'Configuración de impresora guardada.'
        elif section == 'tax':
            data['tax'] = {
                'enabled': self.cfg_tax_enabled.isChecked(),
                'rate': float(self.cfg_tax_rate.value()),
                'included_in_price': self.cfg_tax_included.isChecked(),
            }
            msg = 'Impuestos guardados.'
        else:
            return
        save_settings(data)
        self.settings = data
        self._load_brand_logo()
        self.store.audit('Configuración guardada', msg, self.auth.current_user)
        QMessageBox.information(self, 'Configuración', msg)

    def save_settings_ui(self):
        # Compatibilidad: guarda todas las pestañas (ya no se usa el botón global).
        for sec in ('business', 'ticket', 'printer', 'tax'):
            data = load_settings()
            if sec == 'business':
                data['business'] = {
                    'name': self.cfg_name.text().strip() or 'Punto8',
                    'slogan': self.cfg_slogan.text().strip(),
                    'address': self.cfg_address.text().strip(),
                    'phone': self.cfg_phone.text().strip(),
                    'whatsapp': self.cfg_whatsapp.text().strip(),
                    'email': self.cfg_email.text().strip(),
                    'rfc': self.cfg_rfc.text().strip(),
                    'tax_regime': self.cfg_regime.text().strip(),
                    'currency': self.cfg_currency.text().strip() or 'MXN',
                    'thank_you': self.cfg_thanks.text().strip() or '¡Gracias por su compra!',
                    'ticket_footer': self.cfg_footer.text().strip(),
                    'logo_path': self.cfg_logo_path.text().strip(),
                }
            elif sec == 'printer':
                data['printer'] = self._collect_printer_settings()
            elif sec == 'tax':
                data['tax'] = {
                    'enabled': self.cfg_tax_enabled.isChecked(),
                    'rate': float(self.cfg_tax_rate.value()),
                    'included_in_price': self.cfg_tax_included.isChecked(),
                }
            save_settings(data)
        self.settings = load_settings()
        self._load_brand_logo()
        QMessageBox.information(self, 'Configuración', 'Configuración guardada correctamente.')

    def do_backup(self):
        try:
            p = self.store.backup('manual')
            self.store.audit('Respaldo manual', str(p), self.auth.current_user)
            QMessageBox.information(self,'Respaldo', f'Respaldo creado:\n{p}')
        except Exception as e:
            QMessageBox.critical(self,'Respaldo', str(e))

    def open_data_folder(self):
        path = str(data_dir())
        try:
            if os.name == 'nt': os.startfile(path)
            else: QMessageBox.information(self,'Datos', path)
        except Exception as e:
            QMessageBox.warning(self,'Datos', str(e))

    def restore_backup(self):
        if not self._require_admin('restaurar respaldos'): return
        path, _ = QFileDialog.getOpenFileName(self,'Seleccionar respaldo', str(data_dir() / 'backups'), 'Base de datos (*.db)')
        if not path: return
        if QMessageBox.question(self,'Restaurar respaldo','Esto reemplazará la base de datos actual por el respaldo seleccionado. Se creará una copia de seguridad previa. ¿Continuar?') != QMessageBox.Yes:
            return
        try:
            pre = self.store.backup('antes_de_restaurar')
            shutil.copy2(path, self.store.db.path)
            QMessageBox.information(self,'Restaurar', f'Respaldo restaurado.\nCopia previa: {pre}\n\nLa aplicación se cerrará para aplicar cambios.')
            self.store.audit('Respaldo restaurado', f'Desde: {path}', self.auth.current_user)
            from PySide6.QtWidgets import QApplication
            QApplication.quit()
        except Exception as e:
            QMessageBox.critical(self,'Restaurar', str(e))

    def _sample_ticket(self):
        s = load_settings()
        if hasattr(self, 'cfg_paper'):
            s.setdefault('printer', {})['paper_width_mm'] = int(self.cfg_paper.currentData() or 80)
        business = s.get('business', {})
        sale = {'ticket':'P8-DEMO-0001','created_at':now_iso(),'subtotal':100.0,'discount':0.0,'tax':0.0,'total':100.0,'payment_method':'Efectivo','received':100.0,'change_due':0.0}
        items = [{'name':'Producto demo','quantity':1,'unit_price':100.0,'line_total':100.0}]
        return build_ticket_text(business=business, sale=sale, items=items, cashier=self.auth.current_user.display_name, customer='', settings=s)

    def preview_ticket(self):
        text = self._sample_ticket()
        dlg = QDialog(self); dlg.setWindowTitle('Vista previa de ticket'); dlg.resize(460,620)
        v = QVBoxLayout(dlg)
        t = QTextEdit(); t.setReadOnly(True); t.setPlainText(text); t.setStyleSheet("font-family: Consolas, monospace; font-size: 12px;")
        v.addWidget(t)
        close = QPushButton('Cerrar'); close.clicked.connect(dlg.accept); v.addWidget(close)
        dlg.exec()

    def _collect_printer_settings(self):
        pr_name = self.cfg_printer.currentData()
        if pr_name is None:
            pr_name = ''
        com_val = self.cfg_com_port.currentData()
        if not com_val:
            txt = self.cfg_com_port.currentText().strip()
            com_val = '' if txt.startswith('(') else txt
        return {
            'name': str(pr_name).strip(),
            'mode': str(self.cfg_printer_mode.currentData() or 'gdi'),
            'com_port': str(com_val).strip().upper(),
            'baudrate': int(self.cfg_baudrate.currentData() or 9600),
            'paper_width_mm': int(self.cfg_paper.currentData() or 80),
            'margin_mm': float(self.cfg_margin.value()),
            'print_logo': self.cfg_print_logo.isChecked(),
            'auto_print': self.cfg_auto_print.isChecked(),
            'open_cash_drawer': self.cfg_open_drawer.isChecked(),
        }

    def test_printer(self):
        s = load_settings()
        s['printer'] = self._collect_printer_settings()
        save_settings(s); self.settings = s
        logo = self.settings.get('business',{}).get('logo_path') or str(user_logo_path())
        ok, msg = print_ticket(text=self._sample_ticket(), settings=s, logo_path=logo, parent=self)
        if ok:
            QMessageBox.information(self,'Impresora', msg)
        else:
            QMessageBox.critical(self,'Impresora', f'No se pudo imprimir:\n{msg}')

    # ---------- permissions / admin ----------
    def _require_admin(self, action='realizar esta acción'):
        u = self.auth.current_user
        if not u or u.role not in ('developer','admin'):
            QMessageBox.warning(self,'Permisos', f'No tienes permisos para {action}.')
            return False
        return True

    def require_edit_mode(self, action='realizar esta acción'):
        # Admins can manage normal catalog; developer mode unlocks protected admin actions.
        u = self.auth.current_user
        if u and u.role in ('developer','admin'):
            return True
        QMessageBox.warning(self,'Permisos', f'No tienes permisos para {action}.')
        return False

    def logout(self):
        if QMessageBox.question(self,'Cerrar sesión','¿Deseas cerrar sesión?') != QMessageBox.Yes:
            return
        self.auth.logout()
        self._logout_requested = True
        self.close()
        from PySide6.QtWidgets import QApplication
        QApplication.instance().quit()

    def refresh_all(self):
        self.settings = load_settings()
        self._load_brand_logo()
        self.refresh_dashboard()
        # don't force heavy refresh of hidden pages except basics
        if hasattr(self,'pos_search'):
            self.refresh_catalog()
            self._refresh_cart()

    # ---------- secret panel / user admin ----------
    def _ask_master_key(self, title='Clave maestra', prompt='Ingresa la clave maestra:'):
        key, ok = QInputDialog.getText(self, title, prompt, QLineEdit.Password)
        if not ok: return None
        return key

    def open_secret_panel(self):
        # Secret panel: developer only.
        u = self.auth.current_user
        if not u or u.role != 'developer':
            QMessageBox.warning(self,'Acceso restringido','Esta función no está disponible.')
            return
        s = load_settings()
        sec = s.get('security',{})
        if not sec.get('master_key_initialized'):
            self._init_master_key()
            s = load_settings(); sec = s.get('security',{})
            if not sec.get('master_key_initialized'):
                return
        # ask key
        key = self._ask_master_key('Panel interno', 'Ingresa la clave maestra:')
        if key is None: return
        if not verify_master_key(key, sec.get('master_key_hash','')):
            QMessageBox.critical(self,'Clave maestra','Clave maestra incorrecta.')
            self.store.audit('Panel secreto - clave incorrecta','Intento fallido', self.auth.current_user)
            return
        self.store.audit('Panel secreto abierto','Acceso autorizado', self.auth.current_user)
        dlg = SecretPanelDialog(self)
        dlg.exec()

    def _init_master_key(self):
        dlg = QDialog(self); dlg.setWindowTitle('Configurar clave maestra'); dlg.setMinimumWidth(420)
        f = QFormLayout(dlg)
        info = QLabel('Crea la clave maestra. Se pedirá para acceder al panel interno y activar modo de edición.')
        info.setWordWrap(True); info.setObjectName('Hint')
        f.addRow(info)
        p1 = QLineEdit(); p1.setEchoMode(QLineEdit.Password)
        p2 = QLineEdit(); p2.setEchoMode(QLineEdit.Password)
        f.addRow('Nueva clave maestra', p1)
        f.addRow('Confirmar clave', p2)
        btns = QDialogButtonBox(QDialogButtonBox.Save|QDialogButtonBox.Cancel)
        btns.accepted.connect(dlg.accept); btns.rejected.connect(dlg.reject)
        f.addRow(btns)
        if dlg.exec() != QDialog.Accepted: return
        if not p1.text() or len(p1.text()) < 4:
            QMessageBox.warning(self,'Clave maestra','La clave debe tener al menos 4 caracteres.'); return
        if p1.text() != p2.text():
            QMessageBox.warning(self,'Clave maestra','Las claves no coinciden.'); return
        s = load_settings()
        s.setdefault('security',{})['master_key_hash'] = hash_master_key(p1.text())
        s['security']['master_key_initialized'] = True
        save_settings(s)
        self.store.audit('Clave maestra configurada','Inicialización', self.auth.current_user)
        QMessageBox.information(self,'Clave maestra','Clave maestra configurada correctamente.')

    def change_master_key(self):
        s = load_settings(); sec = s.get('security',{})
        if not sec.get('master_key_initialized'):
            self._init_master_key(); return
        dlg = QDialog(self); dlg.setWindowTitle('Cambiar clave maestra'); dlg.setMinimumWidth(420)
        f = QFormLayout(dlg)
        current = QLineEdit(); current.setEchoMode(QLineEdit.Password)
        p1 = QLineEdit(); p1.setEchoMode(QLineEdit.Password)
        p2 = QLineEdit(); p2.setEchoMode(QLineEdit.Password)
        f.addRow('Clave actual', current)
        f.addRow('Nueva clave', p1)
        f.addRow('Confirmar nueva clave', p2)
        btns = QDialogButtonBox(QDialogButtonBox.Save|QDialogButtonBox.Cancel); btns.accepted.connect(dlg.accept); btns.rejected.connect(dlg.reject); f.addRow(btns)
        if dlg.exec()!=QDialog.Accepted: return
        if not verify_master_key(current.text(), sec.get('master_key_hash','')):
            QMessageBox.critical(self,'Clave maestra','La clave actual es incorrecta.'); return
        if len(p1.text()) < 4 or p1.text()!=p2.text():
            QMessageBox.warning(self,'Clave maestra','Verifica la nueva clave (mínimo 4 caracteres y confirmación igual).'); return
        sec['master_key_hash'] = hash_master_key(p1.text()); sec['master_key_initialized']=True
        s['security']=sec; save_settings(s)
        self.store.audit('Clave maestra cambiada','Cambio autorizado', self.auth.current_user)
        QMessageBox.information(self,'Clave maestra','Clave maestra actualizada.')

    def toggle_edit_mode(self):
        self.edit_mode = not self.edit_mode
        self.edit_badge.setVisible(self.edit_mode)
        self.statusBar().showMessage('Modo edición activado' if self.edit_mode else 'Modo edición desactivado', 5000)
        self.store.audit('Modo edición', 'Activado' if self.edit_mode else 'Desactivado', self.auth.current_user)

    def reset_business_data_ui(self):
        # require typed confirmation
        if QMessageBox.warning(self,'Restablecer software','Esta acción eliminará los datos comerciales del negocio (productos, ventas, compras, proveedores, caja, inventario y usuarios). Se conservará la cuenta de administrador y el esquema. ¿Continuar?', QMessageBox.Yes|QMessageBox.No) != QMessageBox.Yes:
            return
        text, ok = QInputDialog.getText(self,'Confirmación final','Escribe RESTABLECER para confirmar:')
        if not ok or text.strip().upper() != 'RESTABLECER':
            return
        try:
            backup = self.store.reset_business_data(keep_users=True, keep_developer=True, user=self.auth.current_user)
            QMessageBox.information(self,'Restablecimiento', f'Datos comerciales eliminados.\nRespaldo previo: {backup}\n\nSe conservaron las cuentas de administrador.')
            self.refresh_all()
        except Exception as e:
            QMessageBox.critical(self,'Restablecimiento', str(e))

    def open_user_admin(self):
        u = self.auth.current_user
        if not u or u.role != 'developer':
            QMessageBox.warning(self,'Acceso restringido','Esta función no está disponible.')
            return
        dlg = UserAdminDialog(self.auth, parent=self)
        dlg.exec()
        self._refresh_user_label()


class TicketDialog(QDialog):
    def __init__(self, text, sale, items, settings, parent=None):
        super().__init__(parent)
        self.text=text; self.sale=sale; self.items=items; self.settings=settings
        self.setWindowTitle(f"Venta completada - {sale.get('ticket','')}")
        self.setMinimumSize(420, 480)
        self.resize(480, 620)
        v = QVBoxLayout(self)
        title = QLabel('Venta completada'); title.setObjectName('PageTitle'); v.addWidget(title)
        dt_es = format_datetime_es(sale.get('created_at', ''), with_seconds=False)
        info = QLabel(f"Ticket: {sale.get('ticket','')}    ·    {dt_es}\nTotal: {money(sale.get('total',0))}    ·    Cambio: {money(sale.get('change_due',0))}    ·    Pago: {sale.get('payment_method','')}")
        info.setObjectName('Hint'); v.addWidget(info)
        self.preview = QTextEdit(); self.preview.setReadOnly(True); self.preview.setPlainText(text)
        self.preview.setStyleSheet('font-family: Consolas, monospace; font-size: 12px; background:white;')
        v.addWidget(self.preview,1)
        row = QHBoxLayout()
        print_btn = QPushButton('Imprimir ticket'); print_btn.setProperty('variant','primary'); print_btn.setIcon(make_icon('printer', '#FFFFFF', 16)); print_btn.setMinimumHeight(44); print_btn.clicked.connect(self.do_print)
        close = QPushButton('Cerrar'); close.setProperty('variant','secondary'); close.setMinimumHeight(44); close.clicked.connect(self.accept)
        row.addWidget(print_btn); row.addWidget(close); row.addStretch(1)
        v.addLayout(row)
        # auto print
        pr_cfg = settings.get('printer', {}) or {}
        if pr_cfg.get('auto_print', True) and (pr_cfg.get('name') or pr_cfg.get('mode') == 'bluetooth_com'):
            QTimer.singleShot(200, self.do_print)

    def do_print(self):
        logo = (self.settings.get('business',{}) or {}).get('logo_path') or str(user_logo_path())
        ok, msg = print_ticket(text=self.text, settings=self.settings, logo_path=logo, parent=self)
        if ok:
            QMessageBox.information(self,'Impresión', msg)
        else:
            QMessageBox.warning(self,'Impresión', f'No se pudo imprimir automáticamente.\n{msg}\n\nPuedes revisar la configuración de impresora.')


class SecretPanelDialog(QDialog):
    def __init__(self, main: MainWindow):
        super().__init__(main)
        self.main = main
        self.setWindowTitle('Panel interno')
        self.setMinimumWidth(560)
        v = QVBoxLayout(self)
        v.setSpacing(12)
        t = QLabel('Herramientas internas'); t.setObjectName('PageTitle'); v.addWidget(t)
        s = QLabel('Acciones protegidas por clave maestra.'); s.setObjectName('Hint'); v.addWidget(s)

        card = QFrame(); card.setObjectName('Card'); form = QVBoxLayout(card); form.setContentsMargins(20,20,20,20); form.setSpacing(12)

        self.mode_btn = QPushButton('Activar / desactivar modo de edición')
        self.mode_btn.setProperty('variant','primary'); self.mode_btn.setMinimumHeight(44)
        self.mode_btn.clicked.connect(self.toggle_mode)
        form.addWidget(self.mode_btn)

        b2 = QPushButton('Cambiar clave maestra'); b2.setMinimumHeight(42)
        b2.clicked.connect(self.change_key)
        form.addWidget(b2)

        b4 = QPushButton('Administrar usuarios (Ctrl+M)'); b4.setMinimumHeight(42)
        b4.clicked.connect(self.users)
        form.addWidget(b4)

        b3 = QPushButton('Restablecer datos comerciales (dejar limpio para entrega)')
        b3.setProperty('variant','danger'); b3.setMinimumHeight(42)
        b3.clicked.connect(self.reset)
        form.addWidget(b3)

        # info
        info = QLabel(self._info_text())
        info.setObjectName('Hint'); info.setWordWrap(True); info.setTextInteractionFlags(Qt.TextSelectableByMouse)
        form.addWidget(info)

        v.addWidget(card)
        close = QPushButton('Cerrar'); close.setProperty('variant','secondary'); close.setMinimumHeight(44); close.clicked.connect(self.accept); v.addWidget(close, 0, Qt.AlignRight)

    def _info_text(self):
        s = load_settings()
        hw = s.get('security',{}).get('hwid','')
        return (f"Versión: 1.0.0\n"
                f"Base de datos: {self.main.store.db.path}\n"
                f"HWID registrado: {'Sí' if hw else 'No'}\n"
                f"Clave maestra configurada: {'Sí' if s.get('security',{}).get('master_key_initialized') else 'No'}\n"
                f"Modo edición activo: {'Sí' if self.main.edit_mode else 'No'}")

    def toggle_mode(self):
        self.main.toggle_edit_mode(); self.accept()

    def change_key(self):
        self.main.change_master_key(); self.accept()

    def reset(self):
        self.main.reset_business_data_ui(); self.accept()

    def users(self):
        self.accept(); self.main.open_user_admin()


class UserAdminDialog(QDialog):
    def __init__(self, auth: AuthService, parent=None):
        super().__init__(parent)
        self.auth = auth
        self.setWindowTitle('Administración de usuarios')
        self.resize(860, 520)
        v = QVBoxLayout(self)
        title = QLabel('Administración de usuarios'); title.setObjectName('PageTitle'); v.addWidget(title)
        sub = QLabel('Crea y administra cuentas del sistema. Esta ventana es solo para administradores.'); sub.setObjectName('Hint'); v.addWidget(sub)

        bar = QHBoxLayout()
        add = QPushButton('Nuevo usuario'); add.setProperty('variant','primary'); add.clicked.connect(self.add_user)
        edit = QPushButton('Editar'); edit.clicked.connect(self.edit_user)
        pw = QPushButton('Cambiar contraseña'); pw.clicked.connect(self.change_password)
        delete = QPushButton('Eliminar'); delete.setProperty('variant','danger'); delete.clicked.connect(self.delete_user)
        for b in (add,edit,pw,delete): bar.addWidget(b)
        bar.addStretch(1); v.addLayout(bar)

        self.table = QTableWidget(0,6)
        self.table.setHorizontalHeaderLabels(['ID','Usuario','Nombre','Rol','Activo','Sistema'])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        v.addWidget(self.table,1)
        close = QPushButton('Cerrar'); close.setProperty('variant','secondary'); close.setMinimumHeight(44); close.clicked.connect(self.accept); v.addWidget(close,0,Qt.AlignRight)
        self.refresh()

    def refresh(self):
        rows = self.auth.list_users()
        self.table.setRowCount(len(rows))
        for i,r in enumerate(rows):
            vals = [r['id'], r['username'], r['display_name'] or '', {'developer':'Administrador','admin':'Administrador','cashier':'Cajero'}.get(r['role'],r['role']), 'Sí' if r['active'] else 'No', 'Sí' if r['is_system'] else 'No']
            for j,val in enumerate(vals):
                self.table.setItem(i,j,QTableWidgetItem(str(val)))

    def _selected_id(self):
        r = self.table.currentRow()
        if r < 0: return None
        it = self.table.item(r,0)
        return int(it.text()) if it else None

    def add_user(self):
        dlg = QDialog(self); dlg.setWindowTitle('Nuevo usuario'); f = QFormLayout(dlg)
        username = QLineEdit(); name = QLineEdit(); role = QComboBox(); role.addItems(['Administrador del negocio','Cajero'])
        pw1 = QLineEdit(); pw1.setEchoMode(QLineEdit.Password); pw2 = QLineEdit(); pw2.setEchoMode(QLineEdit.Password)
        f.addRow('Usuario', username); f.addRow('Nombre visible', name); f.addRow('Rol', role)
        f.addRow('Contraseña', pw1); f.addRow('Confirmar contraseña', pw2)
        btns = QDialogButtonBox(QDialogButtonBox.Save|QDialogButtonBox.Cancel); btns.accepted.connect(dlg.accept); btns.rejected.connect(dlg.reject); f.addRow(btns)
        if dlg.exec()!=QDialog.Accepted: return
        if pw1.text() != pw2.text(): QMessageBox.warning(self,'Usuario','Las contraseñas no coinciden.'); return
        role_map = {'Administrador del negocio':'admin','Cajero':'cashier'}
        try:
            self.auth.create_user(username=username.text().strip(), password=pw1.text(), role=role_map[role.currentText()], display_name=name.text().strip(), actor=self.auth.current_user)
            self.refresh()
        except Exception as e:
            QMessageBox.critical(self,'Usuario', str(e))

    def edit_user(self):
        uid = self._selected_id()
        if not uid: return
        row = self.auth.db.one('SELECT * FROM users WHERE id=?', (uid,))
        if not row: return
        dlg = QDialog(self); dlg.setWindowTitle('Editar usuario'); f = QFormLayout(dlg)
        name = QLineEdit(row['display_name'] or row['username'])
        role = QComboBox(); role.addItems(['Administrador del negocio','Cajero'])
        rev = {'developer':'Administrador del negocio','admin':'Administrador del negocio','cashier':'Cajero'}
        role.setCurrentText(rev.get(row['role'],'Cajero'))
        active = QCheckBox('Usuario activo'); active.setChecked(bool(row['active']))
        if row['is_system']:
            role.setEnabled(False); active.setEnabled(False)
        f.addRow('Usuario', QLabel(row['username']))
        f.addRow('Nombre visible', name); f.addRow('Rol', role); f.addRow('', active)
        btns = QDialogButtonBox(QDialogButtonBox.Save|QDialogButtonBox.Cancel); btns.accepted.connect(dlg.accept); btns.rejected.connect(dlg.reject); f.addRow(btns)
        if dlg.exec()!=QDialog.Accepted: return
        role_map = {'Administrador del negocio':'admin','Cajero':'cashier'}
        # La cuenta de sistema conserva su rol interno aunque se muestre como Administrador.
        new_role = row['role'] if row['is_system'] else role_map[role.currentText()]
        try:
            self.auth.update_user(uid, display_name=name.text().strip(), role=new_role, active=active.isChecked(), actor=self.auth.current_user)
            self.refresh()
        except Exception as e:
            QMessageBox.critical(self,'Usuario', str(e))

    def change_password(self):
        uid = self._selected_id()
        if not uid: return
        row = self.auth.db.one('SELECT username FROM users WHERE id=?', (uid,))
        if not row: return
        p1, ok = QInputDialog.getText(self,'Cambiar contraseña', f"Nueva contraseña para {row['username']}:", QLineEdit.Password)
        if not ok: return
        p2, ok = QInputDialog.getText(self,'Cambiar contraseña', 'Confirmar contraseña:', QLineEdit.Password)
        if not ok: return
        if p1 != p2:
            QMessageBox.warning(self,'Contraseña','Las contraseñas no coinciden.'); return
        try:
            self.auth.set_password(uid, p1, actor=self.auth.current_user)
            QMessageBox.information(self,'Contraseña','Contraseña actualizada.')
        except Exception as e:
            QMessageBox.critical(self,'Contraseña', str(e))

    def delete_user(self):
        uid = self._selected_id()
        if not uid: return
        row = self.auth.db.one('SELECT username,is_system FROM users WHERE id=?', (uid,))
        if not row: return
        if row['is_system']:
            QMessageBox.warning(self,'Usuario','La cuenta de administrador no se puede eliminar.'); return
        if QMessageBox.question(self,'Eliminar usuario', f"¿Eliminar a {row['username']}?") != QMessageBox.Yes: return
        try:
            self.auth.delete_user(uid, actor=self.auth.current_user)
            self.refresh()
        except Exception as e:
            QMessageBox.critical(self,'Usuario', str(e))
