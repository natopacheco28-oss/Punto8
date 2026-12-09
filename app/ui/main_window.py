from __future__ import annotations
import csv, os, shutil
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPixmap, QKeySequence, QShortcut, QAction
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QLabel, QPushButton, QFrame,
    QStackedWidget, QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView,
    QLineEdit, QComboBox, QDoubleSpinBox, QSpinBox, QMessageBox, QDialog, QFormLayout,
    QTextEdit, QFileDialog, QInputDialog, QGridLayout, QScrollArea, QSizePolicy,
    QCheckBox, QDialogButtonBox
)

from app.core.paths import logo_path, user_logo_path, data_dir
from app.core.settings import load_settings, save_settings, update_settings
from app.services.store import StoreService
from app.auth.service import AuthService
from app.printers.ticket import list_printers, build_ticket_text, render_ticket_preview, print_ticket
from app.security.crypto import hash_master_key, verify_master_key, RateLimiter, now_iso
from app.hardware.hwid import compute_hwid


def money(v):
    return f"$ {float(v or 0):,.2f}"

class MainWindow(QMainWindow):
    def __init__(self, store: StoreService, auth: AuthService):
        super().__init__()
        self.store = store
        self.auth = auth
        self.settings = load_settings()
        self.cart = []
        self.total = 0.0
        self.edit_mode = False
        self._master_limiter = RateLimiter()
        self.setWindowTitle('Punto8 | Sistema POS')
        self.resize(1500, 920)
        self.setMinimumSize(1180, 720)
        self._build_ui()
        self._setup_shortcuts()
        self.refresh_all()

    # ---------- UI scaffold ----------
    def _build_ui(self):
        root = QWidget(); root.setObjectName('AppRoot')
        self.setCentralWidget(root)
        h = QHBoxLayout(root); h.setContentsMargins(0,0,0,0); h.setSpacing(0)

        self.sidebar = QFrame(); self.sidebar.setObjectName('Sidebar'); self.sidebar.setFixedWidth(240)
        sv = QVBoxLayout(self.sidebar); sv.setContentsMargins(16,18,16,18); sv.setSpacing(8)

        self.logo_label = QLabel(); self.logo_label.setAlignment(Qt.AlignCenter)
        self._load_brand_logo()
        sv.addWidget(self.logo_label)
        brand = QLabel('PUNTO8'); brand.setObjectName('BrandTitle'); brand.setAlignment(Qt.AlignCenter)
        sub = QLabel('SISTEMA POS PROFESIONAL'); sub.setObjectName('BrandSub'); sub.setAlignment(Qt.AlignCenter)
        sv.addWidget(brand); sv.addWidget(sub)
        sv.addSpacing(10)

        self.nav_buttons = {}
        nav_items = [
            ('dashboard','Resumen'),
            ('pos','Punto de venta'),
            ('products','Productos'),
            ('inventory','Inventario'),
            ('purchases','Compras'),
            ('customers','Clientes'),
            ('suppliers','Proveedores'),
            ('cash','Caja'),
            ('reports','Reportes'),
            ('settings','Configuración'),
        ]
        for key, label in nav_items:
            b = QPushButton(label); b.setObjectName('NavButton'); b.setCheckable(True)
            b.clicked.connect(lambda checked=False, k=key: self.go(k))
            sv.addWidget(b); self.nav_buttons[key]=b
        sv.addStretch(1)
        self.user_label = QLabel(''); self.user_label.setStyleSheet('color:#CBD5E1; font-size:12px;')
        self.user_label.setWordWrap(True)
        sv.addWidget(self.user_label)
        logout = QPushButton('Cerrar sesión'); logout.setObjectName('NavButton')
        logout.clicked.connect(self.logout)
        sv.addWidget(logout)

        h.addWidget(self.sidebar)

        main = QWidget(); mainv = QVBoxLayout(main); mainv.setContentsMargins(0,0,0,0); mainv.setSpacing(0)
        self.topbar = QFrame(); self.topbar.setStyleSheet('background:white; border-bottom:1px solid #E4E9F0;')
        tb = QHBoxLayout(self.topbar); tb.setContentsMargins(24,14,24,14)
        self.page_title = QLabel('Resumen'); self.page_title.setObjectName('PageTitle')
        self.page_sub = QLabel(''); self.page_sub.setObjectName('PageSub')
        tl = QVBoxLayout(); tl.setSpacing(2); tl.addWidget(self.page_title); tl.addWidget(self.page_sub)
        tb.addLayout(tl); tb.addStretch(1)
        self.edit_badge = QLabel('Modo edición'); self.edit_badge.setVisible(False)
        self.edit_badge.setStyleSheet('background:#FDF3D7;color:#975A16;border:1px solid #F6E05E;border-radius:10px;padding:6px 10px;font-weight:700;')
        tb.addWidget(self.edit_badge)
        self.status_chip = QLabel(''); self.status_chip.setObjectName('Hint')
        tb.addWidget(self.status_chip)
        mainv.addWidget(self.topbar)

        self.stack = QStackedWidget(); mainv.addWidget(self.stack,1)
        h.addWidget(main,1)

        self.pages = {}
        self._build_pages()
        self.go('dashboard')
        self._refresh_user_label()
        self.statusBar().showMessage('Listo')

    def _load_brand_logo(self):
        p = QPixmap(str(logo_path()))
        # prefer configured business logo
        cfg_logo = (self.settings.get('business',{}) or {}).get('logo_path') or ''
        if cfg_logo and Path(cfg_logo).exists():
            p2 = QPixmap(cfg_logo)
            if not p2.isNull(): p = p2
        elif user_logo_path().exists():
            p2 = QPixmap(str(user_logo_path()))
            if not p2.isNull(): p = p2
        if not p.isNull():
            self.logo_label.setPixmap(p.scaled(170, 120, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        else:
            self.logo_label.setText('P8'); self.logo_label.setStyleSheet('color:white;font-size:32px;font-weight:800;')

    def _refresh_user_label(self):
        u = self.auth.current_user
        if u:
            role = {'developer':'Desarrollador','admin':'Administrador','cashier':'Cajero'}.get(u.role, u.role)
            self.user_label.setText(f"{u.display_name}\n{role}")

    def _setup_shortcuts(self):
        QShortcut(QKeySequence('F10'), self, activated=self.checkout)
        QShortcut(QKeySequence('Ctrl+M'), self, activated=self.open_user_admin)
        QShortcut(QKeySequence('Ctrl+P'), self, activated=self.open_secret_panel)
        QShortcut(QKeySequence('F5'), self, activated=self.refresh_all)

    def go(self, key):
        for k,b in self.nav_buttons.items():
            b.setChecked(k==key)
            b.setProperty('active', 'true' if k==key else 'false')
            b.style().unpolish(b); b.style().polish(b)
        titles = {
            'dashboard':('Resumen','Indicadores comerciales y alertas de operación'),
            'pos':('Punto de venta','Busca productos, arma el carrito y cobra con rapidez'),
            'products':('Productos','Catálogo, precios, costos e imágenes'),
            'inventory':('Inventario','Entradas, salidas, ajustes y trazabilidad'),
            'purchases':('Compras','Recepción de mercancía y actualización de existencias'),
            'customers':('Clientes','Directorio y seguimiento de clientes'),
            'suppliers':('Proveedores','Directorio de proveedores'),
            'cash':('Caja','Apertura, movimientos y arqueo'),
            'reports':('Reportes','Historial, indicadores y exportación'),
            'settings':('Configuración','Datos del negocio, impresora y respaldos'),
        }
        t,s = titles.get(key, ('Punto8',''))
        self.page_title.setText(t); self.page_sub.setText(s)
        self.stack.setCurrentWidget(self.pages[key])
        if key == 'dashboard': self.refresh_dashboard()
        if key == 'pos': self.refresh_pos()
        if key == 'products': self.refresh_products()
        if key == 'inventory': self.refresh_inventory()
        if key == 'purchases': self.refresh_purchases()
        if key == 'customers': self.refresh_contacts('customers')
        if key == 'suppliers': self.refresh_contacts('suppliers')
        if key == 'cash': self.refresh_cash()
        if key == 'reports': self.refresh_reports()
        if key == 'settings': self.refresh_settings()

    def _page(self):
        w = QWidget(); w.setObjectName('PageRoot')
        v = QVBoxLayout(w); v.setContentsMargins(24,20,24,24); v.setSpacing(14)
        return w, v

    def _card(self):
        f = QFrame(); f.setObjectName('Card')
        return f

    def _table(self, headers):
        t = QTableWidget(0, len(headers))
        t.setHorizontalHeaderLabels(headers)
        t.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        t.verticalHeader().setVisible(False)
        t.setSelectionBehavior(QAbstractItemView.SelectRows)
        t.setEditTriggers(QAbstractItemView.NoEditTriggers)
        t.setAlternatingRowColors(True)
        t.setShowGrid(False)
        return t

    def _fill(self, table, rows, keys):
        table.setRowCount(len(rows))
        for i,r in enumerate(rows):
            for j,k in enumerate(keys):
                val = r.get(k,'')
                if isinstance(val,float):
                    # heuristic
                    if k in ('stock','min_stock','quantity'):
                        txt = f"{val:g}"
                    else:
                        txt = f"{val:,.2f}"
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
            ('customers', lambda: self._build_contacts('customers')),
            ('suppliers', lambda: self._build_contacts('suppliers')),
            ('cash', self._build_cash),
            ('reports', self._build_reports),
            ('settings', self._build_settings),
        ]:
            w = fn(); self.pages[key]=w; self.stack.addWidget(w)

    # dashboard
    def _build_dashboard(self):
        w,v = self._page()
        grid = QGridLayout(); grid.setSpacing(14)
        self.metric_cards = {}
        defs = [('sales_today','Ventas de hoy'),('tickets_today','Tickets de hoy'),('products','Productos activos'),('inventory_value','Valor inventario'),('low_stock','Alertas de stock')]
        for i,(k,label) in enumerate(defs):
            card = self._card(); cv = QVBoxLayout(card); cv.setContentsMargins(18,16,18,16)
            name = QLabel(label); name.setObjectName('MetricName')
            val = QLabel('-'); val.setObjectName('MetricValue')
            cv.addWidget(name); cv.addWidget(val); cv.addStretch(1)
            grid.addWidget(card, 0, i)
            self.metric_cards[k]=val
        v.addLayout(grid)

        row = QHBoxLayout(); row.setSpacing(14)
        left = self._card(); lv = QVBoxLayout(left); lv.setContentsMargins(16,16,16,16)
        lv.addWidget(self._section('Alertas de stock mínimo'))
        self.low_table = self._table(['SKU','Producto','Existencia','Mínimo'])
        lv.addWidget(self.low_table)
        right = self._card(); rv = QVBoxLayout(right); rv.setContentsMargins(16,16,16,16)
        rv.addWidget(self._section('Ventas recientes'))
        self.recent_table = self._table(['Ticket','Fecha','Total','Pago','Estado'])
        rv.addWidget(self.recent_table)
        row.addWidget(left,1); row.addWidget(right,1)
        v.addLayout(row,1)
        return w

    def _section(self, text):
        l = QLabel(text); l.setObjectName('SectionTitle'); return l

    def refresh_dashboard(self):
        m = self.store.dashboard_metrics()
        self.metric_cards['sales_today'].setText(money(m['sales_today']))
        self.metric_cards['tickets_today'].setText(str(m['tickets_today']))
        self.metric_cards['products'].setText(str(m['products']))
        self.metric_cards['inventory_value'].setText(money(m['inventory_value']))
        self.metric_cards['low_stock'].setText(str(m['low_stock']))
        low = self.store.db.rows("SELECT sku,name,stock,min_stock FROM products WHERE active=1 AND stock<=min_stock ORDER BY stock,name LIMIT 50")
        self._fill(self.low_table, low, ['sku','name','stock','min_stock'])
        recent = self.store.db.rows("SELECT ticket,created_at,total,payment_method,status FROM sales ORDER BY id DESC LIMIT 10")
        self._fill(self.recent_table, recent, ['ticket','created_at','total','payment_method','status'])

    # POS
    def _build_pos(self):
        w,v = self._page()
        top = QHBoxLayout(); top.setSpacing(10)
        self.pos_search = QLineEdit(); self.pos_search.setPlaceholderText('Buscar por nombre, SKU o código de barras...')
        self.pos_search.textChanged.connect(self.refresh_catalog)
        self.pos_search.returnPressed.connect(self._barcode_enter)
        top.addWidget(self.pos_search, 2)
        top.addWidget(QLabel('Cliente'))
        self.pos_customer = QComboBox(); self.pos_customer.setMinimumWidth(220)
        top.addWidget(self.pos_customer,1)
        v.addLayout(top)

        body = QHBoxLayout(); body.setSpacing(14)
        cat_card = self._card(); catv = QVBoxLayout(cat_card); catv.setContentsMargins(14,14,14,14)
        catv.addWidget(self._section('Productos'))
        scroll = QScrollArea(); scroll.setWidgetResizable(True); scroll.setFrameShape(QFrame.NoFrame)
        self.catalog_wrap = QWidget(); self.catalog_grid = QGridLayout(self.catalog_wrap)
        self.catalog_grid.setSpacing(12); self.catalog_grid.setAlignment(Qt.AlignTop|Qt.AlignLeft)
        scroll.setWidget(self.catalog_wrap)
        catv.addWidget(scroll,1)
        body.addWidget(cat_card, 3)

        cart_card = self._card(); cartv = QVBoxLayout(cart_card); cartv.setContentsMargins(16,16,16,16); cartv.setSpacing(10)
        cartv.addWidget(self._section('Venta actual'))
        self.cart_table = self._table(['Producto','Cant.','Precio','Importe'])
        self.cart_table.doubleClicked.connect(self._remove_selected_cart)
        cartv.addWidget(self.cart_table,1)

        form = QFormLayout(); form.setLabelAlignment(Qt.AlignLeft)
        self.discount_spin = QDoubleSpinBox(); self.discount_spin.setPrefix('$ '); self.discount_spin.setMaximum(999999); self.discount_spin.valueChanged.connect(self._update_total)
        form.addRow('Descuento', self.discount_spin)
        self.payment_combo = QComboBox(); self.payment_combo.addItems(['Efectivo','Tarjeta','Transferencia'])
        self.payment_combo.currentTextChanged.connect(self._payment_changed)
        form.addRow('Pago', self.payment_combo)
        self.received_spin = QDoubleSpinBox(); self.received_spin.setPrefix('$ '); self.received_spin.setMaximum(99999999); self.received_spin.valueChanged.connect(self._update_change)
        form.addRow('Recibido', self.received_spin)
        cartv.addLayout(form)

        self.subtotal_label = QLabel('Subtotal: $ 0.00'); self.subtotal_label.setObjectName('Hint')
        self.tax_label = QLabel('Impuesto: $ 0.00'); self.tax_label.setObjectName('Hint')
        self.change_label = QLabel('Cambio: $ 0.00'); self.change_label.setObjectName('Hint')
        cartv.addWidget(self.subtotal_label); cartv.addWidget(self.tax_label); cartv.addWidget(self.change_label)
        self.total_label = QLabel('TOTAL $ 0.00 MXN'); self.total_label.setStyleSheet('font-size:30px;font-weight:800;color:#D6A23A;')
        cartv.addWidget(self.total_label)

        btns = QHBoxLayout()
        clear = QPushButton('Vaciar'); clear.clicked.connect(self.clear_cart)
        charge = QPushButton('Cobrar (F10)'); charge.setProperty('variant','primary'); charge.setMinimumHeight(46); charge.clicked.connect(self.checkout)
        btns.addWidget(clear); btns.addWidget(charge,1)
        cartv.addLayout(btns)
        body.addWidget(cart_card, 2)
        v.addLayout(body,1)
        return w

    def refresh_pos(self):
        self._reload_customers_combo()
        self.refresh_catalog()

    def _reload_customers_combo(self):
        current = self.pos_customer.currentData() if hasattr(self,'pos_customer') else None
        self.pos_customer.blockSignals(True)
        self.pos_customer.clear(); self.pos_customer.addItem('Público en general', None)
        for c in self.store.list_contacts('customers'):
            self.pos_customer.addItem(c['name'], c['id'])
        idx = self.pos_customer.findData(current)
        if idx >= 0: self.pos_customer.setCurrentIndex(idx)
        self.pos_customer.blockSignals(False)

    def refresh_catalog(self):
        while self.catalog_grid.count():
            it = self.catalog_grid.takeAt(0)
            if it.widget(): it.widget().deleteLater()
        term = self.pos_search.text().strip()
        products = self.store.list_products(term)
        for i,p in enumerate(products):
            card = QFrame(); card.setObjectName('Card'); card.setMinimumSize(180, 150)
            cv = QVBoxLayout(card); cv.setContentsMargins(12,12,12,12); cv.setSpacing(6)
            name = QLabel(p['name']); name.setWordWrap(True); name.setStyleSheet('font-weight:700; color:#172033;')
            cv.addWidget(name)
            sku = QLabel(f"{p['sku']} · {money(p['price'])}"); sku.setObjectName('Hint'); cv.addWidget(sku)
            stock = QLabel(f"Existencia: {float(p['stock']):g} {p.get('unit') or ''}"); stock.setObjectName('Hint'); cv.addWidget(stock)
            cv.addStretch(1)
            b = QPushButton('Agregar'); b.setProperty('variant','primary')
            b.setEnabled(float(p['stock']) > 0)
            b.clicked.connect(lambda checked=False, prod=p: self.add_to_cart(prod))
            cv.addWidget(b)
            self.catalog_grid.addWidget(card, i//3, i%3)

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
                if j>0: item.setTextAlignment(Qt.AlignRight|Qt.AlignVCenter)
                self.cart_table.setItem(i,j,item)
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
        self.total_label.setText(f"TOTAL {money(total)} MXN")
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
        customer = self.pos_customer.currentData()
        try:
            tax_rate = float((self.settings.get('tax',{}) or {}).get('rate') or 0) / 100.0
            tax_enabled = bool((self.settings.get('tax',{}) or {}).get('enabled'))
            included = bool((self.settings.get('tax',{}) or {}).get('included_in_price', True))
            result = self.store.checkout(self.cart, payment, received, customer=customer, discount=float(self.discount_spin.value() or 0),
                                         tax_rate=(tax_rate if tax_enabled else 0), tax_included=included,
                                         user=self.auth.current_user)
        except Exception as e:
            QMessageBox.critical(self,'No se pudo cobrar', str(e)); return
        sale = result['sale']; items = result['items']
        business = self.settings.get('business',{})
        customer_name = self.pos_customer.currentText() if customer else ''
        ticket_text = build_ticket_text(business=business, sale=sale, items=items, cashier=self.auth.current_user.display_name, customer=customer_name)
        self.clear_cart(); self.refresh_all()
        dlg = TicketDialog(ticket_text, sale, items, self.settings, parent=self)
        dlg.exec()

    # ---------- Products ----------
    def _build_products(self):
        w,v = self._page()
        bar = QHBoxLayout()
        self.prod_search = QLineEdit(); self.prod_search.setPlaceholderText('Buscar producto...')
        self.prod_search.textChanged.connect(self.refresh_products)
        bar.addWidget(self.prod_search,1)
        add = QPushButton('Nuevo producto'); add.setProperty('variant','primary'); add.clicked.connect(lambda: self.product_dialog())
        edit = QPushButton('Editar'); edit.clicked.connect(self.edit_selected_product)
        delete = QPushButton('Eliminar / desactivar'); delete.setProperty('variant','danger'); delete.clicked.connect(self.delete_selected_product)
        bar.addWidget(add); bar.addWidget(edit); bar.addWidget(delete)
        v.addLayout(bar)
        self.products_table = self._table(['ID','SKU','Código','Nombre','Categoría','Costo','Precio','Stock','Mínimo','Unidad'])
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
        add = QPushButton('Registrar movimiento'); add.setProperty('variant','primary'); add.clicked.connect(self.stock_dialog)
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
        add = QPushButton('Registrar compra'); add.setProperty('variant','primary'); add.clicked.connect(self.purchase_dialog)
        bar.addWidget(add); bar.addStretch(1)
        v.addLayout(bar)
        self.purchases_table = self._table(['ID','Fecha','Referencia','Proveedor','Total','Estado'])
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
        add = QPushButton('Agregar'); add.setProperty('variant','primary'); add.clicked.connect(lambda: self.contact_dialog(table))
        edit = QPushButton('Editar'); edit.clicked.connect(lambda: self.edit_contact(table))
        delete = QPushButton('Desactivar'); delete.setProperty('variant','danger'); delete.clicked.connect(lambda: self.delete_contact(table))
        bar.addWidget(add); bar.addWidget(edit); bar.addWidget(delete); bar.addStretch(1)
        v.addLayout(bar)
        t = self._table(['ID','Nombre','Teléfono','Correo','Dirección'])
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
            if table=='customers': self._reload_customers_combo()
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
        if table=='customers': self._reload_customers_combo()

    # ---------- Cash ----------
    def _build_cash(self):
        w,v = self._page()
        bar = QHBoxLayout()
        for text, fn, variant in [('Abrir caja', self.cash_open,'primary'), ('Entrada / retiro', self.cash_move,'secondary'), ('Cerrar caja', self.cash_close,'danger')]:
            b=QPushButton(text); b.setProperty('variant',variant); b.clicked.connect(fn); bar.addWidget(b)
        bar.addStretch(1); v.addLayout(bar)
        self.cash_status = QLabel(''); self.cash_status.setObjectName('SectionTitle'); v.addWidget(self.cash_status)
        self.cash_table = self._table(['Fecha','Tipo','Importe','Descripción'])
        v.addWidget(self.cash_table,1)
        return w

    def refresh_cash(self):
        s = self.store.cash_summary()
        if s:
            self.cash_status.setText(f"Caja ABIERTA desde {s['opened_at']} · Fondo {money(s['opening_amount'])} · Esperado {money(s['expected'])}")
            self._fill(self.cash_table, self.store.list_cash_movements(s['id']), ['created_at','movement_type','amount','description'])
        else:
            self.cash_status.setText('Caja cerrada. Abre una sesión para controlar efectivo.')
            self._fill(self.cash_table, [], ['created_at','movement_type','amount','description'])

    def cash_open(self):
        amt, ok = QInputDialog.getDouble(self,'Abrir caja','Fondo inicial:',0,0,99999999,2)
        if not ok: return
        try: self.store.open_cash(amt, user=self.auth.current_user); self.refresh_cash()
        except Exception as e: QMessageBox.warning(self,'Caja', str(e))

    def cash_move(self):
        kind, ok = QInputDialog.getItem(self,'Movimiento de caja','Tipo:',['Entrada','Retiro'],0,False)
        if not ok: return
        amt, ok = QInputDialog.getDouble(self,'Movimiento de caja','Importe:',0,0.01,99999999,2)
        if not ok: return
        desc, ok = QInputDialog.getText(self,'Movimiento de caja','Descripción:')
        if not ok: return
        try: self.store.cash_move(kind, amt, desc, user=self.auth.current_user); self.refresh_cash()
        except Exception as e: QMessageBox.warning(self,'Caja', str(e))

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
        export = QPushButton('Exportar ventas CSV'); export.setProperty('variant','primary'); export.clicked.connect(self.export_csv)
        cancel = QPushButton('Cancelar venta seleccionada'); cancel.setProperty('variant','danger'); cancel.clicked.connect(self.cancel_selected_sale)
        bar.addWidget(export); bar.addWidget(cancel); bar.addStretch(1)
        v.addLayout(bar)
        self.reports_table = self._table(['ID','Ticket','Fecha','Subtotal','Descuento','Impuesto','Total','Pago','Estado'])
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
        scroll = QScrollArea(); scroll.setWidgetResizable(True); scroll.setFrameShape(QFrame.NoFrame)
        inner = QWidget(); form_wrap = QVBoxLayout(inner); form_wrap.setSpacing(14)

        # business card
        biz_card = self._card(); bl = QFormLayout(biz_card); bl.setContentsMargins(16,16,16,16)
        bl.addRow(self._section('Datos del negocio'))
        self.cfg_name = QLineEdit(); self.cfg_slogan = QLineEdit(); self.cfg_address = QLineEdit()
        self.cfg_phone = QLineEdit(); self.cfg_whatsapp = QLineEdit(); self.cfg_email = QLineEdit()
        self.cfg_rfc = QLineEdit(); self.cfg_regime = QLineEdit(); self.cfg_currency = QLineEdit()
        self.cfg_thanks = QLineEdit(); self.cfg_footer = QLineEdit()
        for label,wid in [('Nombre del negocio',self.cfg_name),('Eslogan',self.cfg_slogan),('Dirección',self.cfg_address),('Teléfono',self.cfg_phone),('WhatsApp',self.cfg_whatsapp),('Correo',self.cfg_email),('RFC',self.cfg_rfc),('Régimen fiscal',self.cfg_regime),('Moneda',self.cfg_currency),('Mensaje de agradecimiento',self.cfg_thanks),('Pie de ticket extra',self.cfg_footer)]:
            bl.addRow(label,wid)
        # logo
        logo_row = QHBoxLayout()
        self.cfg_logo_path = QLineEdit(); self.cfg_logo_path.setPlaceholderText('Ruta del logotipo (PNG/JPG/WEBP)')
        pick = QPushButton('Cargar logo...'); pick.clicked.connect(self.pick_logo)
        logo_row.addWidget(self.cfg_logo_path,1); logo_row.addWidget(pick)
        bl.addRow('Logotipo', logo_row)
        self.logo_preview = QLabel('Sin vista previa'); self.logo_preview.setFixedHeight(90); self.logo_preview.setAlignment(Qt.AlignLeft|Qt.AlignVCenter)
        bl.addRow('Vista previa', self.logo_preview)
        form_wrap.addWidget(biz_card)

        # printer card
        pr_card = self._card(); pl = QFormLayout(pr_card); pl.setContentsMargins(16,16,16,16)
        pl.addRow(self._section('Impresora de tickets'))
        self.cfg_printer = QComboBox(); self.cfg_printer.setEditable(True)
        self.cfg_paper = QComboBox(); self.cfg_paper.addItem('58 mm', 58); self.cfg_paper.addItem('80 mm', 80)
        self.cfg_margin = QDoubleSpinBox(); self.cfg_margin.setRange(0,20); self.cfg_margin.setSuffix(' mm')
        self.cfg_auto_print = QCheckBox('Imprimir ticket automáticamente al cobrar')
        self.cfg_print_logo = QCheckBox('Incluir logotipo en ticket (si está disponible)')
        self.cfg_open_drawer = QCheckBox('Abrir cajón de dinero (si la impresora lo soporta)')
        for label,wid in [('Impresora',self.cfg_printer),('Ancho de papel',self.cfg_paper),('Margen',self.cfg_margin)]:
            pl.addRow(label,wid)
        pl.addRow('', self.cfg_auto_print)
        pl.addRow('', self.cfg_print_logo)
        pl.addRow('', self.cfg_open_drawer)
        test_row = QHBoxLayout()
        test_btn = QPushButton('Probar impresora'); test_btn.clicked.connect(self.test_printer)
        preview_btn = QPushButton('Vista previa ticket'); preview_btn.clicked.connect(self.preview_ticket)
        refresh_btn = QPushButton('Actualizar impresoras'); refresh_btn.clicked.connect(self.load_printers)
        test_row.addWidget(test_btn); test_row.addWidget(preview_btn); test_row.addWidget(refresh_btn); test_row.addStretch(1)
        pl.addRow('Prueba', test_row)
        form_wrap.addWidget(pr_card)

        # tax card
        tax_card = self._card(); tl = QFormLayout(tax_card); tl.setContentsMargins(16,16,16,16)
        tl.addRow(self._section('Impuestos'))
        self.cfg_tax_enabled = QCheckBox('Habilitar impuesto')
        self.cfg_tax_rate = QDoubleSpinBox(); self.cfg_tax_rate.setRange(0,100); self.cfg_tax_rate.setSuffix(' %'); self.cfg_tax_rate.setDecimals(2)
        self.cfg_tax_included = QCheckBox('El precio ya incluye impuesto')
        tl.addRow('', self.cfg_tax_enabled)
        tl.addRow('Tasa', self.cfg_tax_rate)
        tl.addRow('', self.cfg_tax_included)
        form_wrap.addWidget(tax_card)

        # backup card
        bk_card = self._card(); bkl = QVBoxLayout(bk_card); bkl.setContentsMargins(16,16,16,16)
        bkl.addWidget(self._section('Datos y respaldos'))
        info = QLabel(f"Base de datos: {self.store.db.path}"); info.setObjectName('Hint'); info.setTextInteractionFlags(Qt.TextSelectableByMouse)
        bkl.addWidget(info)
        brow = QHBoxLayout()
        b1 = QPushButton('Crear respaldo ahora'); b1.setProperty('variant','primary'); b1.clicked.connect(self.do_backup)
        b2 = QPushButton('Abrir carpeta de datos'); b2.clicked.connect(self.open_data_folder)
        b3 = QPushButton('Restaurar respaldo...'); b3.clicked.connect(self.restore_backup)
        brow.addWidget(b1); brow.addWidget(b2); brow.addWidget(b3); brow.addStretch(1)
        bkl.addLayout(brow)
        form_wrap.addWidget(bk_card)

        # save
        save = QPushButton('Guardar configuración'); save.setProperty('variant','primary'); save.setMinimumHeight(44); save.clicked.connect(self.save_settings_ui)
        form_wrap.addWidget(save, 0, Qt.AlignLeft)
        form_wrap.addStretch(1)

        scroll.setWidget(inner)
        v.addWidget(scroll,1)
        return w

    def load_printers(self):
        printers = list_printers()
        current = self.cfg_printer.currentText()
        self.cfg_printer.clear()
        self.cfg_printer.addItem('') # default
        for p in printers: self.cfg_printer.addItem(p)
        if current:
            idx = self.cfg_printer.findText(current)
            if idx >= 0: self.cfg_printer.setCurrentIndex(idx)
            else: self.cfg_printer.setEditText(current)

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
        idx = self.cfg_printer.findText(pr.get('name',''))
        if idx >= 0: self.cfg_printer.setCurrentIndex(idx)
        else: self.cfg_printer.setEditText(pr.get('name',''))
        i = self.cfg_paper.findData(int(pr.get('paper_width_mm',80)))
        if i>=0: self.cfg_paper.setCurrentIndex(i)
        self.cfg_margin.setValue(float(pr.get('margin_mm',2)))
        self.cfg_auto_print.setChecked(bool(pr.get('auto_print', True)))
        self.cfg_print_logo.setChecked(bool(pr.get('print_logo', True)))
        self.cfg_open_drawer.setChecked(bool(pr.get('open_cash_drawer', False)))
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

    def save_settings_ui(self):
        data = load_settings()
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
        data['printer'] = {
            'name': self.cfg_printer.currentText().strip(),
            'paper_width_mm': int(self.cfg_paper.currentData() or 80),
            'margin_mm': float(self.cfg_margin.value()),
            'print_logo': self.cfg_print_logo.isChecked(),
            'auto_print': self.cfg_auto_print.isChecked(),
            'open_cash_drawer': self.cfg_open_drawer.isChecked(),
        }
        data['tax'] = {
            'enabled': self.cfg_tax_enabled.isChecked(),
            'rate': float(self.cfg_tax_rate.value()),
            'included_in_price': self.cfg_tax_included.isChecked(),
        }
        save_settings(data)
        self.settings = data
        self._load_brand_logo()
        self.store.audit('Configuración guardada', 'Datos de negocio/impresora actualizados', self.auth.current_user)
        QMessageBox.information(self,'Configuración','Configuración guardada correctamente.')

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
        business = load_settings().get('business',{})
        sale = {'ticket':'P8-DEMO-0001','created_at':now_iso(),'subtotal':100.0,'discount':0.0,'tax':0.0,'total':100.0,'payment_method':'Efectivo','received':100.0,'change_due':0.0}
        items = [{'name':'Producto demo','quantity':1,'unit_price':100.0,'line_total':100.0}]
        return build_ticket_text(business=business, sale=sale, items=items, cashier=self.auth.current_user.display_name, customer='Público en general')

    def preview_ticket(self):
        text = self._sample_ticket()
        dlg = QDialog(self); dlg.setWindowTitle('Vista previa de ticket'); dlg.resize(460,620)
        v = QVBoxLayout(dlg)
        t = QTextEdit(); t.setReadOnly(True); t.setPlainText(text); t.setStyleSheet("font-family: Consolas, monospace; font-size: 12px;")
        v.addWidget(t)
        close = QPushButton('Cerrar'); close.clicked.connect(dlg.accept); v.addWidget(close)
        dlg.exec()

    def test_printer(self):
        # save printer selection into temp settings used for print
        s = load_settings()
        s['printer']['name'] = self.cfg_printer.currentText().strip()
        s['printer']['paper_width_mm'] = int(self.cfg_paper.currentData() or 80)
        s['printer']['margin_mm'] = float(self.cfg_margin.value())
        s['printer']['print_logo'] = self.cfg_print_logo.isChecked()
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
        if hasattr(self,'pos_customer'):
            self._reload_customers_combo()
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
        key = self._ask_master_key('Panel del desarrollador', 'Ingresa la clave maestra:')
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
        info = QLabel('Crea la clave maestra del desarrollador. Se pedirá para acceder al panel secreto y activar modo de edición.')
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
        if QMessageBox.warning(self,'Restablecer software','Esta acción eliminará los datos comerciales del negocio (productos, ventas, compras, clientes, proveedores, caja, inventario, usuarios del cliente). Se conservará la cuenta de desarrollador y el esquema. ¿Continuar?', QMessageBox.Yes|QMessageBox.No) != QMessageBox.Yes:
            return
        text, ok = QInputDialog.getText(self,'Confirmación final','Escribe RESTABLECER para confirmar:')
        if not ok or text.strip().upper() != 'RESTABLECER':
            return
        try:
            backup = self.store.reset_business_data(keep_users=True, keep_developer=True, user=self.auth.current_user)
            QMessageBox.information(self,'Restablecimiento', f'Datos comerciales eliminados.\nRespaldo previo: {backup}\n\nSe conservaron cuentas de desarrollador.')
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
        self.resize(520,680)
        v = QVBoxLayout(self)
        title = QLabel('Venta completada'); title.setObjectName('PageTitle'); v.addWidget(title)
        info = QLabel(f"Ticket: {sale.get('ticket','')}\nTotal:     Cambio: ")
        info.setObjectName('Hint'); v.addWidget(info)
        self.preview = QTextEdit(); self.preview.setReadOnly(True); self.preview.setPlainText(text)
        self.preview.setStyleSheet('font-family: Consolas, monospace; font-size: 12px; background:white;')
        v.addWidget(self.preview,1)
        row = QHBoxLayout()
        print_btn = QPushButton('Imprimir ticket'); print_btn.setProperty('variant','primary'); print_btn.clicked.connect(self.do_print)
        close = QPushButton('Cerrar'); close.clicked.connect(self.accept)
        row.addWidget(print_btn); row.addWidget(close); row.addStretch(1)
        v.addLayout(row)
        # auto print
        if (settings.get('printer',{}) or {}).get('auto_print', True) and (settings.get('printer',{}) or {}).get('name'):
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
        self.setWindowTitle('Panel del desarrollador')
        self.setMinimumWidth(520)
        v = QVBoxLayout(self)
        t = QLabel('Panel del desarrollador'); t.setObjectName('PageTitle'); v.addWidget(t)
        s = QLabel('Herramientas internas protegidas por clave maestra.'); s.setObjectName('Hint'); v.addWidget(s)

        card = QFrame(); card.setObjectName('Card'); form = QVBoxLayout(card); form.setContentsMargins(16,16,16,16); form.setSpacing(10)

        self.mode_btn = QPushButton('Activar / desactivar modo de edición')
        self.mode_btn.setProperty('variant','primary')
        self.mode_btn.clicked.connect(self.toggle_mode)
        form.addWidget(self.mode_btn)

        b2 = QPushButton('Cambiar clave maestra')
        b2.clicked.connect(self.change_key)
        form.addWidget(b2)

        b3 = QPushButton('Restablecer datos comerciales (dejar limpio para entrega)')
        b3.setProperty('variant','danger')
        b3.clicked.connect(self.reset)
        form.addWidget(b3)

        b4 = QPushButton('Administrar usuarios (Ctrl+M)')
        b4.clicked.connect(self.users)
        form.addWidget(b4)

        # info
        info = QLabel(self._info_text())
        info.setObjectName('Hint'); info.setWordWrap(True); info.setTextInteractionFlags(Qt.TextSelectableByMouse)
        form.addWidget(info)

        v.addWidget(card)
        close = QPushButton('Cerrar'); close.clicked.connect(self.accept); v.addWidget(close, 0, Qt.AlignRight)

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
        sub = QLabel('Crea y administra cuentas del sistema. Esta ventana es solo para desarrollador.'); sub.setObjectName('Hint'); v.addWidget(sub)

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
        close = QPushButton('Cerrar'); close.clicked.connect(self.accept); v.addWidget(close,0,Qt.AlignRight)
        self.refresh()

    def refresh(self):
        rows = self.auth.list_users()
        self.table.setRowCount(len(rows))
        for i,r in enumerate(rows):
            vals = [r['id'], r['username'], r['display_name'] or '', {'developer':'Desarrollador','admin':'Administrador','cashier':'Cajero'}.get(r['role'],r['role']), 'Sí' if r['active'] else 'No', 'Sí' if r['is_system'] else 'No']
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
        role = QComboBox(); role.addItems(['Desarrollador','Administrador del negocio','Cajero'])
        rev = {'developer':'Desarrollador','admin':'Administrador del negocio','cashier':'Cajero'}
        role.setCurrentText(rev.get(row['role'],'Cajero'))
        active = QCheckBox('Usuario activo'); active.setChecked(bool(row['active']))
        if row['is_system']:
            role.setEnabled(False); active.setEnabled(False)
        f.addRow('Usuario', QLabel(row['username']))
        f.addRow('Nombre visible', name); f.addRow('Rol', role); f.addRow('', active)
        btns = QDialogButtonBox(QDialogButtonBox.Save|QDialogButtonBox.Cancel); btns.accepted.connect(dlg.accept); btns.rejected.connect(dlg.reject); f.addRow(btns)
        if dlg.exec()!=QDialog.Accepted: return
        role_map = {'Desarrollador':'developer','Administrador del negocio':'admin','Cajero':'cashier'}
        try:
            self.auth.update_user(uid, display_name=name.text().strip(), role=role_map[role.currentText()], active=active.isChecked(), actor=self.auth.current_user)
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
            QMessageBox.warning(self,'Usuario','La cuenta del desarrollador no se puede eliminar.'); return
        if QMessageBox.question(self,'Eliminar usuario', f"¿Eliminar a {row['username']}?") != QMessageBox.Yes: return
        try:
            self.auth.delete_user(uid, actor=self.auth.current_user)
            self.refresh()
        except Exception as e:
            QMessageBox.critical(self,'Usuario', str(e))
