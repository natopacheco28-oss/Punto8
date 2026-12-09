import csv, os, subprocess, sys
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap, QKeySequence, QShortcut
from PySide6.QtWidgets import *
from .database import Database

STYLE="""QWidget{background:#F4F6FA;color:#172033;font-family:'Segoe UI';font-size:13px} QFrame#Side{background:#111827;color:white} QFrame#Panel,QFrame#Card{background:white;border:1px solid #E2E8F0;border-radius:11px} QLabel#Title{font-size:25px;font-weight:750} QLabel#Sub{color:#64748B} QPushButton{background:white;border:1px solid #DCE3EC;border-radius:8px;padding:9px 13px;font-weight:600} QPushButton:hover{border-color:#D69E36;background:#FFFAF0} QPushButton#Primary{background:#172033;color:white;border:0;padding:11px 16px} QLineEdit,QComboBox,QDoubleSpinBox{background:white;border:1px solid #CBD5E1;border-radius:7px;padding:8px} QTableWidget{background:white;border:1px solid #E2E8F0;gridline-color:#EEF2F7;selection-background-color:#FDECCB;selection-color:#172033} QHeaderView::section{background:#F8FAFC;border:0;padding:9px;font-weight:700;color:#64748B}"""
class MainWindow(QMainWindow):
 def __init__(self):
  super().__init__();self.db=Database();self.cart=[];self.setWindowTitle('Punto8 | Sistema POS');self.resize(1480,920);self.setMinimumSize(1150,720);self.setStyleSheet(STYLE)
  root=QWidget();h=QHBoxLayout(root);h.setContentsMargins(0,0,0,0);side=QFrame();side.setObjectName('Side');side.setFixedWidth(220);sv=QVBoxLayout(side)
  logo=QLabel();logo.setAlignment(Qt.AlignCenter);base=Path(getattr(sys,'_MEIPASS',Path(__file__).resolve().parent.parent));p=QPixmap(str(base/'assets'/'punto8-logo.webp'))
  if not p.isNull():logo.setPixmap(p.scaled(185,125,Qt.KeepAspectRatio,Qt.SmoothTransformation))
  else:logo.setText('Punto8')
  sv.addWidget(logo);sv.addWidget(QLabel('SISTEMA POS  •  MXN'));self.tabs=QTabWidget();self.pages={}
  self.add('Resumen',self.dashboard());self.add('Punto de venta',self.pos_page());self.add('Productos',self.products_page());self.add('Inventario',self.inventory_page());self.add('Compras',self.purchases_page());self.add('Clientes',self.contacts_page('customers'));self.add('Proveedores',self.contacts_page('suppliers'));self.add('Caja',self.cash_page());self.add('Reportes',self.reports_page());self.add('Configuración',self.settings_page())
  for name,w in self.pages.items():
   b=QPushButton(name);b.setStyleSheet('text-align:left;padding:12px;color:#F8FAFC;background:#1F2937;border:0');b.clicked.connect(lambda checked=False,n=name:self.tabs.setCurrentWidget(self.pages[n]));sv.addWidget(b)
  sv.addStretch();h.addWidget(side);h.addWidget(self.tabs,1);self.setCentralWidget(root);QShortcut(QKeySequence('F10'),self).activated.connect(self.checkout);self.refresh_all()
 def add(self,name,w):self.pages[name]=w;self.tabs.addTab(w,name)
 def shell(self,title,sub):
  w=QWidget();v=QVBoxLayout(w);v.setContentsMargins(24,20,24,24);t=QLabel(title);t.setObjectName('Title');s=QLabel(sub);s.setObjectName('Sub');v.addWidget(t);v.addWidget(s);return w,v
 def panel(self):f=QFrame();f.setObjectName('Panel');return f
 def table(self,headers):
  t=QTableWidget(0,len(headers));t.setHorizontalHeaderLabels(headers);t.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch);t.verticalHeader().setVisible(False);t.setSelectionBehavior(QAbstractItemView.SelectRows);t.setEditTriggers(QAbstractItemView.NoEditTriggers);return t
 def fill(self,t,rows,keys):
  t.setRowCount(len(rows))
  for i,r in enumerate(rows):
   for j,k in enumerate(keys):
    x=r.get(k,'');t.setItem(i,j,QTableWidgetItem(f'{x:,.2f}' if isinstance(x,float) else str(x if x is not None else '')))
 def dashboard(self):
  w,v=self.shell('Resumen','Indicadores comerciales y alertas de operación');g=QGridLayout();v.addLayout(g);self.metrics=[]
  qs=[('Ventas de hoy',"SELECT COALESCE(SUM(total),0) FROM sales WHERE date(created_at)=date('now','localtime')",'$ {:,.2f}'),('Tickets de hoy',"SELECT COUNT(*) FROM sales WHERE date(created_at)=date('now','localtime')",'{}'),('Productos',"SELECT COUNT(*) FROM products WHERE active=1",'{}'),('Valor inventario',"SELECT COALESCE(SUM(stock*cost),0) FROM products",'$ {:,.2f}')]
  for i,(name,q,fmt) in enumerate(qs):
   f=self.panel();x=QVBoxLayout(f);x.addWidget(QLabel(name));lab=QLabel();lab.setStyleSheet('font-size:25px;font-weight:800;color:#B7791F');x.addWidget(lab);g.addWidget(f,0,i);self.metrics.append((lab,q,fmt))
  v.addWidget(QLabel('Alertas de stock mínimo'));self.low=self.table(['SKU','Producto','Existencia','Mínimo']);v.addWidget(self.low)
  v.addWidget(QLabel('Ventas recientes'));self.recent=self.table(['Ticket','Fecha','Total','Pago','Estado']);v.addWidget(self.recent,1);return w
 def refresh_dashboard(self):
  for l,q,f in self.metrics:l.setText(f.format(self.db.scalar(q)))
  self.fill(self.low,self.db.rows('SELECT sku,name,stock,min_stock FROM products WHERE active=1 AND stock<=min_stock ORDER BY stock'),['sku','name','stock','min_stock'])
  self.fill(self.recent,self.db.rows('SELECT ticket,created_at,total,payment_method,status FROM sales ORDER BY id DESC LIMIT 10'),['ticket','created_at','total','payment_method','status'])
 def pos_page(self):
  w,v=self.shell('Punto de venta','Busca o escanea productos, agrega al carrito y cobra');top=QHBoxLayout();self.search=QLineEdit();self.search.setPlaceholderText('Buscar nombre, SKU o código de barras');self.search.textChanged.connect(self.catalog_refresh);top.addWidget(self.search,1);self.customer=QComboBox();top.addWidget(QLabel('Cliente'));top.addWidget(self.customer);v.addLayout(top)
  body=QHBoxLayout();v.addLayout(body,1);cw=QWidget();self.catalog=QGridLayout(cw);scroll=QScrollArea();scroll.setWidgetResizable(True);scroll.setWidget(cw);scroll.setFrameShape(QFrame.NoFrame);body.addWidget(scroll,3)
  panel=self.panel();pv=QVBoxLayout(panel);pv.addWidget(QLabel('VENTA ACTUAL'));self.cart_table=self.table(['Producto','Cant.','Precio','Importe']);pv.addWidget(self.cart_table,1)
  self.discount=QDoubleSpinBox();self.discount.setPrefix('Descuento $ ');self.discount.setMaximum(9999999);self.discount.valueChanged.connect(self.total_update);pv.addWidget(self.discount)
  self.total_label=QLabel('TOTAL $ 0.00 MXN');self.total_label.setStyleSheet('font-size:24px;font-weight:800;color:#B7791F');pv.addWidget(self.total_label)
  self.payment=QComboBox();self.payment.addItems(['Efectivo','Tarjeta','Transferencia','Crédito']);pv.addWidget(self.payment);self.received=QDoubleSpinBox();self.received.setPrefix('Recibido $ ');self.received.setMaximum(99999999);pv.addWidget(self.received)
  b=QPushButton('COBRAR  (F10)');b.setObjectName('Primary');b.clicked.connect(self.checkout);pv.addWidget(b);c=QPushButton('Vaciar venta');c.clicked.connect(self.clear_cart);pv.addWidget(c);body.addWidget(panel,2);return w
 def catalog_refresh(self):
  while self.catalog.count():
   z=self.catalog.takeAt(0)
   if z.widget():z.widget().deleteLater()
  term=self.search.text().lower();rows=self.db.rows("SELECT * FROM products WHERE active=1 AND (lower(name) LIKE ? OR lower(sku) LIKE ? OR lower(COALESCE(barcode,'')) LIKE ?) ORDER BY name LIMIT 150",(f'%{term}%',)*3)
  for i,p in enumerate(rows):
   f=QFrame();f.setObjectName('Card');x=QVBoxLayout(f);n=QLabel(p['name']);n.setWordWrap(True);n.setStyleSheet('font-weight:700');x.addWidget(n);x.addWidget(QLabel(f"{p['sku']}  •  $ {p['price']:,.2f}"));x.addWidget(QLabel(f"Existencia: {p['stock']:g}"));b=QPushButton('Agregar');b.setEnabled(p['stock']>0);b.clicked.connect(lambda checked=False,r=p:self.add_cart(r));x.addWidget(b);self.catalog.addWidget(f,i//3,i%3)
 def add_cart(self,p):
  x=next((a for a in self.cart if a['id']==p['id']),None)
  if x:x['quantity']+=1
  else:self.cart.append({'id':p['id'],'name':p['name'],'price':float(p['price']),'quantity':1})
  if x and x['quantity']>p['stock']:x['quantity']-=1;QMessageBox.warning(self,'Inventario','Stock insuficiente');return
  self.cart_refresh()
 def cart_refresh(self):
  self.cart_table.setRowCount(len(self.cart))
  for i,x in enumerate(self.cart):
   for j,val in enumerate([x['name'],x['quantity'],f"$ {x['price']:.2f}",f"$ {x['price']*x['quantity']:.2f}"]):self.cart_table.setItem(i,j,QTableWidgetItem(str(val)))
  self.total_update()
 def total_update(self):
  total=max(0,sum(x['price']*x['quantity'] for x in self.cart)-(self.discount.value() if hasattr(self,'discount') else 0));self.total=total
  if hasattr(self,'total_label'):self.total_label.setText(f'TOTAL $ {total:,.2f} MXN')
 def clear_cart(self):self.cart=[];self.discount.setValue(0);self.received.setValue(0);self.cart_refresh()
 def checkout(self):
  if not self.cart:QMessageBox.information(self,'Venta','Agrega productos primero');return
  try:
   total=self.total;method=self.payment.currentText();received=self.received.value() if method=='Efectivo' else total
   if method=='Efectivo' and received<total:
    received,ok=QInputDialog.getDouble(self,'Efectivo recibido','Importe recibido:',total,0,99999999,2)
    if not ok:return
   result=self.db.checkout(self.cart,method,received,self.customer.currentData(),self.discount.value());self.clear_cart();self.refresh_all()
   QMessageBox.information(self,'Venta completada',f"Ticket {result['ticket']}\nTotal $ {result['total']:,.2f}\nCambio $ {result['change']:,.2f}")
  except Exception as e:QMessageBox.critical(self,'No se pudo cobrar',str(e))
 def products_page(self):
  w,v=self.shell('Productos','Catálogo, costos, precios y existencias');bar=QHBoxLayout();self.product_filter=QLineEdit();self.product_filter.setPlaceholderText('Filtrar productos');self.product_filter.textChanged.connect(self.products_refresh);bar.addWidget(self.product_filter,1)
  b=QPushButton('＋ Nuevo producto');b.setObjectName('Primary');b.clicked.connect(lambda:self.product_dialog());bar.addWidget(b);e=QPushButton('Editar seleccionado');e.clicked.connect(self.product_edit);bar.addWidget(e);v.addLayout(bar)
  self.pt=self.table(['ID','SKU','Código','Nombre','Categoría','Costo','Precio','Stock','Mínimo','Unidad']);v.addWidget(self.pt,1);return w
 def products_refresh(self):
  term=self.product_filter.text().lower();self.product_rows=self.db.rows('SELECT * FROM products WHERE lower(name) LIKE ? OR lower(sku) LIKE ? ORDER BY name',(f'%{term}%',)*2);self.fill(self.pt,self.product_rows,['id','sku','barcode','name','category','cost','price','stock','min_stock','unit'])
 def selected(self,t):
  r=t.currentRow()
  return int(t.item(r,0).text()) if r>=0 and t.item(r,0) else None
 def product_dialog(self,row=None):
  d=QDialog(self);d.setWindowTitle('Ficha de producto');f=QFormLayout(d);fields={};vals=row or {'sku':'','barcode':'','name':'','category':'General','cost':0,'price':0,'stock':0,'min_stock':0,'unit':'Pza'}
  for k,label in [('sku','SKU'),('barcode','Código de barras'),('name','Nombre'),('category','Categoría'),('cost','Costo'),('price','Precio'),('stock','Existencia'),('min_stock','Stock mínimo'),('unit','Unidad')]:
   x=QDoubleSpinBox() if k in ('cost','price','stock','min_stock') else QLineEdit()
   if isinstance(x,QDoubleSpinBox):x.setRange(0,999999999);x.setDecimals(3 if k in ('stock','min_stock') else 2);x.setValue(float(vals.get(k) or 0))
   else:x.setText(str(vals.get(k) or ''))
   fields[k]=x;f.addRow(label,x)
  b=QPushButton('Guardar');b.setObjectName('Primary');b.clicked.connect(d.accept);f.addRow(b)
  if d.exec()!=QDialog.Accepted:return
  data={k:(x.value() if isinstance(x,QDoubleSpinBox) else x.text().strip()) for k,x in fields.items()}
  if not data['sku'] or not data['name']:QMessageBox.warning(self,'Datos','SKU y nombre son obligatorios');return
  try:self.db.save_product(data,row['id'] if row else None);self.refresh_all()
  except Exception as e:QMessageBox.critical(self,'Producto',str(e))
 def product_edit(self):
  pid=self.selected(self.pt)
  if pid:self.product_dialog(next(x for x in self.product_rows if x['id']==pid))
 def inventory_page(self):
  w,v=self.shell('Inventario','Entradas, salidas, ajustes y trazabilidad');b=QPushButton('Registrar movimiento');b.setObjectName('Primary');b.clicked.connect(self.stock_dialog);v.addWidget(b,0,Qt.AlignLeft);self.it=self.table(['Fecha','SKU','Producto','Tipo','Cantidad','Referencia','Notas']);v.addWidget(self.it,1);return w
 def stock_refresh(self):self.fill(self.it,self.db.rows('SELECT m.created_at,p.sku,p.name,m.movement_type,m.quantity,m.reference,m.notes FROM stock_movements m JOIN products p ON p.id=m.product_id ORDER BY m.id DESC LIMIT 500'),['created_at','sku','name','movement_type','quantity','reference','notes'])
 def stock_dialog(self):
  ps=self.db.rows('SELECT id,name,stock FROM products WHERE active=1 ORDER BY name')
  if not ps:return
  d=QDialog(self);f=QFormLayout(d);p=QComboBox()
  for x in ps:p.addItem(f"{x['name']} (stock {x['stock']:g})",x['id'])
  kind=QComboBox();kind.addItems(['Entrada','Salida','Ajuste']);qty=QDoubleSpinBox();qty.setRange(.001,999999);qty.setDecimals(3);note=QLineEdit()
  for label,x in [('Producto',p),('Tipo',kind),('Cantidad',qty),('Motivo',note)]:f.addRow(label,x)
  b=QPushButton('Aplicar');b.clicked.connect(d.accept);f.addRow(b)
  if d.exec()!=QDialog.Accepted:return
  q=qty.value()*(1 if kind.currentText()!='Salida' else -1)
  try:self.db.stock(p.currentData(),q,kind.currentText(),note.text());self.refresh_all()
  except Exception as e:QMessageBox.warning(self,'Inventario',str(e))
 def purchases_page(self):
  w,v=self.shell('Compras','Recepción de mercancía y actualización de inventario');b=QPushButton('＋ Registrar compra');b.setObjectName('Primary');b.clicked.connect(self.purchase_dialog);v.addWidget(b,0,Qt.AlignLeft);self.buyt=self.table(['Fecha','Referencia','Proveedor','Total','Estado']);v.addWidget(self.buyt,1);return w
 def purchases_refresh(self):self.fill(self.buyt,self.db.rows("SELECT p.created_at,p.reference,COALESCE(s.name,'Sin proveedor') supplier,p.total,p.status FROM purchases p LEFT JOIN suppliers s ON s.id=p.supplier_id ORDER BY p.id DESC"),['created_at','reference','supplier','total','status'])
 def purchase_dialog(self):
  ps=self.db.rows('SELECT id,name,cost FROM products ORDER BY name');ss=self.db.rows('SELECT id,name FROM suppliers ORDER BY name')
  if not ps:QMessageBox.warning(self,'Compra','Registra productos primero');return
  d=QDialog(self);f=QFormLayout(d);s=QComboBox();s.addItem('Sin proveedor',None)
  for x in ss:s.addItem(x['name'],x['id'])
  p=QComboBox()
  for x in ps:p.addItem(x['name'],x['id'])
  ref=QLineEdit('COMPRA');qty=QDoubleSpinBox();qty.setRange(.001,999999);qty.setValue(1);cost=QDoubleSpinBox();cost.setRange(0,999999);cost.setValue(float(ps[0]['cost']))
  for label,x in [('Proveedor',s),('Referencia',ref),('Producto',p),('Cantidad',qty),('Costo unitario',cost)]:f.addRow(label,x)
  b=QPushButton('Guardar y recibir');b.clicked.connect(d.accept);f.addRow(b)
  if d.exec()==QDialog.Accepted:
   try:self.db.purchase(s.currentData(),ref.text(),p.currentData(),qty.value(),cost.value());self.refresh_all()
   except Exception as e:QMessageBox.critical(self,'Compra',str(e))
 def contacts_page(self,table):
  w,v=self.shell('Clientes' if table=='customers' else 'Proveedores','Directorio de contactos');b=QPushButton('＋ Agregar');b.setObjectName('Primary');b.clicked.connect(lambda:self.contact_dialog(table));v.addWidget(b,0,Qt.AlignLeft);t=self.table(['ID','Nombre','Teléfono','Correo','Dirección']);v.addWidget(t,1);setattr(self,'t_'+table,t);return w
 def contact_dialog(self,table):
  d=QDialog(self);f=QFormLayout(d);fields={}
  for k,label in [('name','Nombre'),('phone','Teléfono'),('email','Correo'),('address','Dirección'),('notes','Notas')]:
   x=QLineEdit();fields[k]=x;f.addRow(label,x)
  b=QPushButton('Guardar');b.clicked.connect(d.accept);f.addRow(b)
  if d.exec()!=QDialog.Accepted:return
  data={k:x.text().strip() for k,x in fields.items()}
  if not data['name']:return
  try:self.db.save_contact(table,data);self.contacts_refresh(table)
  except Exception as e:QMessageBox.critical(self,'Contacto',str(e))
 def contacts_refresh(self,table):self.fill(getattr(self,'t_'+table),self.db.rows(f'SELECT id,name,phone,email,address FROM {table} ORDER BY name'),['id','name','phone','email','address'])
 def cash_page(self):
  w,v=self.shell('Caja','Apertura, entradas, retiros y arqueo');row=QHBoxLayout()
  for label,fn in [('Abrir caja',self.cash_open),('Entrada / retiro',self.cash_move),('Cerrar caja',self.cash_close)]:
   b=QPushButton(label);b.setObjectName('Primary');b.clicked.connect(fn);row.addWidget(b)
  v.addLayout(row);self.cash_status=QLabel();self.cash_status.setStyleSheet('font-size:18px;font-weight:700;padding:12px');v.addWidget(self.cash_status);self.ct=self.table(['Fecha','Tipo','Importe','Descripción']);v.addWidget(self.ct,1);return w
 def cash_refresh(self):
  s=self.db.rows("SELECT * FROM cash_sessions ORDER BY id DESC LIMIT 1")
  if s and s[0]['status']=='Abierta':
   x=s[0];self.cash_status.setText(f"Caja ABIERTA desde {x['opened_at']} • Fondo inicial $ {x['opening_amount']:,.2f}");self.fill(self.ct,self.db.rows('SELECT created_at,movement_type,amount,description FROM cash_movements WHERE session_id=? ORDER BY id DESC',(x['id'],)),['created_at','movement_type','amount','description'])
  else:self.cash_status.setText('Caja cerrada. Abre una sesión para controlar efectivo.');self.fill(self.ct,[],['created_at','movement_type','amount','description'])
 def cash_open(self):
  n,ok=QInputDialog.getDouble(self,'Abrir caja','Fondo inicial:',0,0,99999999,2)
  if ok:
   try:self.db.open_cash(n);self.cash_refresh()
   except Exception as e:QMessageBox.warning(self,'Caja',str(e))
 def cash_move(self):
  k,ok=QInputDialog.getItem(self,'Movimiento','Tipo',['Entrada','Retiro'],0,False)
  if not ok:return
  n,ok=QInputDialog.getDouble(self,'Movimiento','Importe:',0,.01,99999999,2)
  if not ok:return
  d,ok=QInputDialog.getText(self,'Movimiento','Descripción:')
  if ok:
   try:self.db.cash_move(k,n,d);self.cash_refresh()
   except Exception as e:QMessageBox.warning(self,'Caja',str(e))
 def cash_close(self):
  n,ok=QInputDialog.getDouble(self,'Cierre','Efectivo contado:',0,0,99999999,2)
  if ok:
   try:
    expected,diff=self.db.close_cash(n);QMessageBox.information(self,'Corte',f'Esperado $ {expected:,.2f}\nDiferencia $ {diff:,.2f}');self.cash_refresh()
   except Exception as e:QMessageBox.warning(self,'Caja',str(e))
 def reports_page(self):
  w,v=self.shell('Reportes','Historial de ventas y exportación CSV');b=QPushButton('Exportar ventas a CSV');b.setObjectName('Primary');b.clicked.connect(self.export_csv);v.addWidget(b,0,Qt.AlignLeft);self.rt=self.table(['Ticket','Fecha','Subtotal','Descuento','Total','Pago','Estado']);v.addWidget(self.rt,1);return w
 def reports_refresh(self):self.fill(self.rt,self.db.rows('SELECT ticket,created_at,subtotal,discount,total,payment_method,status FROM sales ORDER BY id DESC'),['ticket','created_at','subtotal','discount','total','payment_method','status'])
 def export_csv(self):
  path,_=QFileDialog.getSaveFileName(self,'Exportar','Punto8_ventas.csv','CSV (*.csv)')
  if path:
   rows=self.db.rows('SELECT ticket,created_at,subtotal,discount,total,payment_method,status FROM sales')
   with open(path,'w',newline='',encoding='utf-8-sig') as f:
    wr=csv.DictWriter(f,fieldnames=list(rows[0]) if rows else ['ticket']);wr.writeheader();wr.writerows(rows)
   QMessageBox.information(self,'Exportación','Reporte CSV guardado.')
 def settings_page(self):
  w,v=self.shell('Configuración','Nombre comercial y protección de datos');f=QFormLayout();self.business=QLineEdit(self.db.scalar("SELECT value FROM settings WHERE key='business_name'") or 'Punto8');f.addRow('Nombre del negocio',self.business)
  b=QPushButton('Guardar');b.setObjectName('Primary');b.clicked.connect(self.save_settings);f.addRow(b);bk=QPushButton('Crear respaldo');bk.clicked.connect(self.backup);f.addRow(bk);op=QPushButton('Abrir carpeta de datos');op.clicked.connect(lambda:os.startfile(str(self.db.path.parent)) if os.name=='nt' else None);f.addRow(op);box=self.panel();box.setLayout(f);v.addWidget(box,0,Qt.AlignTop);v.addWidget(QLabel('Base local: '+str(self.db.path)));return w
 def save_settings(self):
  with self.db.connect() as c:c.execute("INSERT INTO settings VALUES('business_name',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(self.business.text().strip() or 'Punto8',))
  QMessageBox.information(self,'Configuración','Guardado.')
 def backup(self):QMessageBox.information(self,'Respaldo','Copia creada en:\n'+str(self.db.backup()))
 def refresh_all(self):
  self.refresh_dashboard();self.catalog_refresh();self.products_refresh();self.stock_refresh();self.purchases_refresh();self.contacts_refresh('customers');self.contacts_refresh('suppliers');self.cash_refresh();self.reports_refresh()
  if hasattr(self,'customer'):
   self.customer.clear();self.customer.addItem('Público en general',None)
   for x in self.db.rows('SELECT id,name FROM customers ORDER BY name'):self.customer.addItem(x['name'],x['id'])
