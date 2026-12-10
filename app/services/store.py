from __future__ import annotations
import csv, os, shutil, sqlite3
from datetime import datetime
from pathlib import Path

from app.database.db import DB
from app.core.paths import backups_dir, data_dir
from app.security.crypto import now_iso


class StoreService:
    def __init__(self, db: DB):
        self.db = db
        self._seed_demo_if_empty()

    def _seed_demo_if_empty(self):
        # Only seed on completely fresh DB (no products at all) for usability.
        if self.db.scalar("SELECT COUNT(*) FROM products"):
            return
        demo = [
            ('DEMO-001','750000000001','Agua natural 1 L','Bebidas',8,14,30,5,'Pza'),
            ('DEMO-002','750000000002','Refresco 600 ml','Bebidas',11,18,24,5,'Pza'),
            ('DEMO-003','750000000003','Galletas surtidas','Abarrotes',9,16,20,4,'Pza'),
            ('DEMO-004','750000000004','Detergente 850 g','Limpieza',25,39,12,3,'Pza'),
        ]
        with self.db.connect() as c:
            for sku, barcode, name, cat, cost, price, stock, min_stock, unit in demo:
                c.execute("""INSERT INTO products(sku,barcode,name,category,cost,price,stock,min_stock,unit,active,created_at)
                             VALUES(?,?,?,?,?,?,?,?,?,1,?)""", (sku, barcode, name, cat, cost, price, stock, min_stock, unit, now_iso()))
                pid = c.execute("SELECT id FROM products WHERE sku=?", (sku,)).fetchone()[0]
                c.execute("""INSERT INTO stock_movements(created_at,product_id,movement_type,quantity,reference,notes,user_id)
                             VALUES(?,?,?,?,?,?,NULL)""", (now_iso(), pid, 'Inicial', stock, 'Alta', 'Existencia inicial'))

    # --- audit ---
    def audit(self, action: str, detail: str = '', user=None):
        self.db.execute(
            "INSERT INTO audit_log(created_at,user_id,username,action,detail) VALUES(?,?,?,?,?)",
            (now_iso(), getattr(user, 'id', None), getattr(user, 'username', None), action, detail),
        )

    # --- products ---
    def list_products(self, term: str = '', include_inactive=False):
        q = """SELECT * FROM products WHERE (lower(name) LIKE ? OR lower(sku) LIKE ? OR lower(COALESCE(barcode,'')) LIKE ?)"""
        args = [f"%{term.lower()}%", f"%{term.lower()}%", f"%{term.lower()}%"]
        if not include_inactive:
            q += " AND active=1"
        q += " ORDER BY name LIMIT 500"
        return self.db.rows(q, tuple(args))

    def get_product(self, pid: int):
        return self.db.one("SELECT * FROM products WHERE id=?", (pid,))

    def save_product(self, d: dict, pid: int | None = None, user=None):
        required = ['sku', 'name', 'price']
        if not d.get('sku') or not d.get('name'):
            raise ValueError('SKU y nombre son obligatorios.')
        price = float(d.get('price') or 0)
        if price < 0:
            raise ValueError('El precio no puede ser negativo.')
        fields = dict(
            sku=str(d.get('sku','')).strip(),
            barcode=(str(d.get('barcode','')).strip() or None),
            name=str(d.get('name','')).strip(),
            description=str(d.get('description','') or '').strip(),
            category=str(d.get('category','General') or 'General').strip(),
            cost=float(d.get('cost') or 0),
            price=price,
            stock=float(d.get('stock') or 0),
            min_stock=float(d.get('min_stock') or 0),
            unit=str(d.get('unit','Pza') or 'Pza').strip(),
            image_path=str(d.get('image_path','') or ''),
            active=1 if d.get('active', True) else 0,
        )
        with self.db.connect() as c:
            if pid:
                old = c.execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone()
                if not old:
                    raise ValueError('Producto no encontrado.')
                c.execute("""UPDATE products SET sku=?,barcode=?,name=?,description=?,category=?,cost=?,price=?,stock=?,min_stock=?,unit=?,image_path=?,active=?,updated_at=?
                             WHERE id=?""",
                          (fields['sku'], fields['barcode'], fields['name'], fields['description'], fields['category'], fields['cost'], fields['price'], fields['stock'], fields['min_stock'], fields['unit'], fields['image_path'], fields['active'], now_iso(), pid))
                diff = fields['stock'] - float(old['stock'])
                if abs(diff) > 1e-9:
                    c.execute("""INSERT INTO stock_movements(created_at,product_id,movement_type,quantity,reference,notes,user_id)
                                 VALUES(?,?,?,?,?,?,?)""", (now_iso(), pid, 'Ajuste', diff, 'Edición', 'Cambio desde ficha', getattr(user,'id',None)))
            else:
                cur = c.execute("""INSERT INTO products(sku,barcode,name,description,category,cost,price,stock,min_stock,unit,image_path,active,created_at)
                                   VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                                (fields['sku'], fields['barcode'], fields['name'], fields['description'], fields['category'], fields['cost'], fields['price'], fields['stock'], fields['min_stock'], fields['unit'], fields['image_path'], fields['active'], now_iso()))
                new_id = cur.lastrowid
                if abs(fields['stock']) > 1e-9:
                    c.execute("""INSERT INTO stock_movements(created_at,product_id,movement_type,quantity,reference,notes,user_id)
                                 VALUES(?,?,?,?,?,?,?)""", (now_iso(), new_id, 'Inicial', fields['stock'], 'Alta', 'Existencia inicial', getattr(user,'id',None)))
        self.audit('Producto guardado', fields['name'], user)

    def delete_product(self, pid: int, user=None):
        p = self.get_product(pid)
        if not p:
            raise ValueError('Producto no encontrado.')
        # Soft-delete if referenced by sales/purchases.
        refs = self.db.scalar("SELECT COUNT(*) FROM sale_items WHERE product_id=?", (pid,))
        refs2 = self.db.scalar("SELECT COUNT(*) FROM purchase_items WHERE product_id=?", (pid,))
        if refs or refs2:
            self.db.execute("UPDATE products SET active=0, updated_at=? WHERE id=?", (now_iso(), pid))
            self.audit('Producto desactivado', p['name'], user)
        else:
            self.db.execute("DELETE FROM products WHERE id=?", (pid,))
            self.audit('Producto eliminado', p['name'], user)

    # --- contacts ---
    def list_contacts(self, table: str):
        if table not in ('customers','suppliers'):
            raise ValueError('Tabla inválida')
        return self.db.rows(f"SELECT * FROM {table} WHERE active=1 ORDER BY name")

    def save_contact(self, table: str, d: dict, cid: int | None = None, user=None):
        if table not in ('customers','suppliers'):
            raise ValueError('Tabla inválida')
        name = str(d.get('name','')).strip()
        if not name:
            raise ValueError('El nombre es obligatorio.')
        vals = (name, d.get('phone',''), d.get('email',''), d.get('address',''), d.get('notes',''))
        with self.db.connect() as c:
            if cid:
                c.execute(f"UPDATE {table} SET name=?,phone=?,email=?,address=?,notes=? WHERE id=?", (*vals, cid))
            else:
                c.execute(f"INSERT INTO {table}(name,phone,email,address,notes,created_at,active) VALUES(?,?,?,?,?,?,1)", (*vals, now_iso()))
        self.audit(f'{table[:-1]} guardado', name, user)

    def delete_contact(self, table: str, cid: int, user=None):
        if table not in ('customers','suppliers'):
            raise ValueError('Tabla inválida')
        row = self.db.one(f"SELECT name FROM {table} WHERE id=?", (cid,))
        if not row:
            raise ValueError('Registro no encontrado.')
        self.db.execute(f"UPDATE {table} SET active=0 WHERE id=?", (cid,))
        self.audit(f'{table[:-1]} desactivado', row['name'], user)

    # --- sales ---
    def checkout(self, cart: list[dict], payment: str, received: float, customer=None, discount: float = 0, tax_rate: float = 0, tax_included=True, user=None, notes=''):
        if not cart:
            raise ValueError('El carrito está vacío.')
        with self.db.connect() as c:
            subtotal = sum(float(x['price']) * float(x['quantity']) for x in cart)
            if discount < 0 or discount > subtotal:
                raise ValueError('Descuento inválido.')
            taxable = max(0.0, subtotal - float(discount))
            tax = 0.0
            if tax_rate and tax_rate > 0:
                if tax_included:
                    tax = round(taxable - (taxable / (1 + tax_rate)), 2)
                    total = round(taxable, 2)
                else:
                    tax = round(taxable * tax_rate, 2)
                    total = round(taxable + tax, 2)
            else:
                total = round(taxable, 2)
            for x in cart:
                p = c.execute("SELECT * FROM products WHERE id=? AND active=1", (x['id'],)).fetchone()
                if not p:
                    raise ValueError('Producto no disponible: ' + str(x.get('name')))
                if float(p['stock']) < float(x['quantity']):
                    raise ValueError('Existencia insuficiente: ' + x['name'])
            if payment == 'Efectivo' and float(received) < total:
                raise ValueError('El efectivo recibido no cubre el total.')
            change = max(0.0, float(received) - total) if payment == 'Efectivo' else 0.0
            ticket = 'P8-' + datetime.now().strftime('%Y%m%d-%H%M%S-%f')
            sid = c.execute("""INSERT INTO sales(ticket,created_at,customer_id,user_id,subtotal,discount,tax,total,payment_method,received,change_due,status,notes)
                                VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                             (ticket, now_iso(), customer, getattr(user,'id',None), subtotal, float(discount), tax, total, payment, float(received), change, 'Completada', notes)).lastrowid
            for x in cart:
                p = c.execute("SELECT * FROM products WHERE id=?", (x['id'],)).fetchone()
                line = float(x['price']) * float(x['quantity'])
                c.execute("""INSERT INTO sale_items(sale_id,product_id,sku,name,quantity,unit_price,cost,line_total)
                             VALUES(?,?,?,?,?,?,?,?)""", (sid, p['id'], p['sku'], p['name'], float(x['quantity']), float(x['price']), float(p['cost']), line))
                c.execute("UPDATE products SET stock=stock-? WHERE id=?", (float(x['quantity']), p['id']))
                c.execute("""INSERT INTO stock_movements(created_at,product_id,movement_type,quantity,reference,notes,user_id)
                             VALUES(?,?,?,?,?,?,?)""", (now_iso(), p['id'], 'Venta', -float(x['quantity']), ticket, 'Salida por venta', getattr(user,'id',None)))
            cash = c.execute("SELECT id FROM cash_sessions WHERE status='Abierta' ORDER BY id DESC LIMIT 1").fetchone()
            if cash and payment == 'Efectivo':
                c.execute("""INSERT INTO cash_movements(session_id,created_at,movement_type,amount,description,user_id)
                             VALUES(?,?,?,?,?,?)""", (cash['id'], now_iso(), 'Venta', total, ticket, getattr(user,'id',None)))
            sale = dict(c.execute("SELECT * FROM sales WHERE id=?", (sid,)).fetchone())
            items = [dict(r) for r in c.execute("SELECT * FROM sale_items WHERE sale_id=?", (sid,)).fetchall()]
        self.audit('Venta', ticket, user)
        return {'ticket': ticket, 'total': total, 'change': change, 'tax': tax, 'sale': sale, 'items': items}

    def list_sales(self, limit=200):
        return self.db.rows("SELECT s.*, c.name as customer_name, u.username as cashier FROM sales s LEFT JOIN customers c ON c.id=s.customer_id LEFT JOIN users u ON u.id=s.user_id ORDER BY s.id DESC LIMIT ?", (limit,))

    def sale_detail(self, sale_id: int):
        sale = self.db.one("SELECT s.*, c.name as customer_name FROM sales s LEFT JOIN customers c ON c.id=s.customer_id WHERE s.id=?", (sale_id,))
        items = self.db.rows("SELECT * FROM sale_items WHERE sale_id=?", (sale_id,))
        return sale, items

    def cancel_sale(self, sale_id: int, reason: str, user=None):
        reason = (reason or '').strip()
        if not reason:
            raise ValueError('Debes indicar el motivo de cancelación.')
        with self.db.connect() as c:
            sale = c.execute("SELECT * FROM sales WHERE id=?", (sale_id,)).fetchone()
            if not sale:
                raise ValueError('Venta no encontrada.')
            if sale['status'] == 'Cancelada':
                raise ValueError('La venta ya está cancelada.')
            items = c.execute("SELECT * FROM sale_items WHERE sale_id=?", (sale_id,)).fetchall()
            for it in items:
                c.execute("UPDATE products SET stock=stock+? WHERE id=?", (float(it['quantity']), it['product_id']))
                c.execute("""INSERT INTO stock_movements(created_at,product_id,movement_type,quantity,reference,notes,user_id)
                             VALUES(?,?,?,?,?,?,?)""", (now_iso(), it['product_id'], 'Cancelación', float(it['quantity']), sale['ticket'], reason, getattr(user,'id',None)))
            c.execute("UPDATE sales SET status='Cancelada', cancel_reason=? WHERE id=?", (reason, sale_id))
        self.audit('Venta cancelada', f"{sale['ticket']} - {reason}", user)

    # --- inventory / purchases ---
    def stock_move(self, pid: int, qty: float, kind: str, notes: str = '', user=None):
        with self.db.connect() as c:
            p = c.execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone()
            if not p:
                raise ValueError('Producto no encontrado.')
            new_stock = float(p['stock']) + float(qty)
            if new_stock < -1e-9:
                raise ValueError('La existencia no puede quedar negativa.')
            c.execute("UPDATE products SET stock=? WHERE id=?", (new_stock, pid))
            c.execute("""INSERT INTO stock_movements(created_at,product_id,movement_type,quantity,reference,notes,user_id)
                         VALUES(?,?,?,?,?,?,?)""", (now_iso(), pid, kind, float(qty), 'Manual', notes, getattr(user,'id',None)))
        self.audit('Movimiento inventario', f'{kind} {qty} producto {pid}', user)

    def list_movements(self, limit=500):
        return self.db.rows("""SELECT m.created_at,p.sku,p.name,m.movement_type,m.quantity,m.reference,m.notes,u.username
                               FROM stock_movements m JOIN products p ON p.id=m.product_id
                               LEFT JOIN users u ON u.id=m.user_id ORDER BY m.id DESC LIMIT ?""", (limit,))

    def purchase(self, supplier, ref, pid, qty, cost, user=None):
        with self.db.connect() as c:
            p = c.execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone()
            if not p:
                raise ValueError('Producto no encontrado.')
            total = float(qty) * float(cost)
            oid = c.execute("""INSERT INTO purchases(supplier_id,created_at,reference,total,status,notes,user_id)
                               VALUES(?,?,?,?, 'Recibida','',?)""", (supplier, now_iso(), ref, total, getattr(user,'id',None))).lastrowid
            c.execute("""INSERT INTO purchase_items(purchase_id,product_id,quantity,unit_cost,line_total)
                         VALUES(?,?,?,?,?)""", (oid, pid, float(qty), float(cost), total))
            c.execute("UPDATE products SET stock=stock+?, cost=? WHERE id=?", (float(qty), float(cost), pid))
            c.execute("""INSERT INTO stock_movements(created_at,product_id,movement_type,quantity,reference,notes,user_id)
                         VALUES(?,?,?,?,?,?,?)""", (now_iso(), pid, 'Compra', float(qty), ref, 'Recepción de compra', getattr(user,'id',None)))
        self.audit('Compra registrada', ref or str(pid), user)

    def list_purchases(self, limit=300):
        return self.db.rows("""SELECT p.id,p.created_at,p.reference,COALESCE(s.name,'Sin proveedor') supplier,p.total,p.status
                               FROM purchases p LEFT JOIN suppliers s ON s.id=p.supplier_id ORDER BY p.id DESC LIMIT ?""", (limit,))

    # --- cash ---
    def open_cash(self, amount: float, user=None):
        if self.db.scalar("SELECT COUNT(*) FROM cash_sessions WHERE status='Abierta'"):
            raise ValueError('Ya hay una caja abierta.')
        self.db.execute("INSERT INTO cash_sessions(opened_at,opening_amount,status,opened_by) VALUES(?,?, 'Abierta',?)",
                        (now_iso(), float(amount), getattr(user,'id',None)))
        self.audit('Caja abierta', f'Fondo {amount}', user)

    def cash_move(self, kind: str, amount: float, desc: str, user=None):
        s = self.db.one("SELECT id FROM cash_sessions WHERE status='Abierta' ORDER BY id DESC LIMIT 1")
        if not s:
            raise ValueError('Primero abre caja.')
        if amount <= 0:
            raise ValueError('El importe debe ser mayor a cero.')
        self.db.execute("""INSERT INTO cash_movements(session_id,created_at,movement_type,amount,description,user_id)
                           VALUES(?,?,?,?,?,?)""", (s['id'], now_iso(), kind, float(amount), desc or '', getattr(user,'id',None)))
        self.audit('Movimiento caja', f'{kind} {amount}', user)

    def cash_summary(self):
        s = self.db.one("SELECT * FROM cash_sessions WHERE status='Abierta' ORDER BY id DESC LIMIT 1")
        if not s:
            return None
        moves = self.db.rows("SELECT movement_type,amount FROM cash_movements WHERE session_id=?", (s['id'],))
        expected = float(s['opening_amount']) + sum(float(m['amount']) if m['movement_type'] in ('Venta','Entrada') else -float(m['amount']) for m in moves)
        sales_cash = sum(float(m['amount']) for m in moves if m['movement_type']=='Venta')
        entradas = sum(float(m['amount']) for m in moves if m['movement_type']=='Entrada')
        retiros = sum(float(m['amount']) for m in moves if m['movement_type'] in ('Retiro','Salida'))
        return {**s, 'expected': expected, 'sales_cash': sales_cash, 'entradas': entradas, 'retiros': retiros}

    def close_cash(self, counted: float, user=None):
        with self.db.connect() as c:
            s = c.execute("SELECT * FROM cash_sessions WHERE status='Abierta' ORDER BY id DESC LIMIT 1").fetchone()
            if not s:
                raise ValueError('No hay caja abierta.')
            ms = c.execute("SELECT movement_type,amount FROM cash_movements WHERE session_id=?", (s['id'],)).fetchall()
            expected = float(s['opening_amount']) + sum(float(m['amount']) if m['movement_type'] in ('Venta','Entrada') else -float(m['amount']) for m in ms)
            diff = float(counted) - expected
            c.execute("""UPDATE cash_sessions SET closed_at=?,closing_amount=?,expected_amount=?,difference=?,status='Cerrada',closed_by=? WHERE id=?""",
                      (now_iso(), float(counted), expected, diff, getattr(user,'id',None), s['id']))
        self.audit('Caja cerrada', f'Contado {counted} diff {diff}', user)
        return expected, diff

    def list_cash_movements(self, session_id):
        return self.db.rows("SELECT created_at,movement_type,amount,description FROM cash_movements WHERE session_id=? ORDER BY id DESC", (session_id,))

    # --- dashboard / reports ---
    def dashboard_metrics(self):
        return {
            'sales_today': float(self.db.scalar("SELECT COALESCE(SUM(total),0) FROM sales WHERE date(created_at)=date('now','localtime') AND status='Completada'") or 0),
            'tickets_today': int(self.db.scalar("SELECT COUNT(*) FROM sales WHERE date(created_at)=date('now','localtime') AND status='Completada'") or 0),
            'products': int(self.db.scalar("SELECT COUNT(*) FROM products WHERE active=1") or 0),
            'inventory_value': float(self.db.scalar("SELECT COALESCE(SUM(stock*cost),0) FROM products WHERE active=1") or 0),
            'low_stock': int(self.db.scalar("SELECT COUNT(*) FROM products WHERE active=1 AND stock<=min_stock") or 0),
        }

    def top_products(self, limit=10):
        return self.db.rows("""SELECT name, SUM(quantity) as qty, SUM(line_total) as total
                               FROM sale_items si JOIN sales s ON s.id=si.sale_id
                               WHERE s.status='Completada'
                               GROUP BY name ORDER BY qty DESC LIMIT ?""", (limit,))

    def sales_by_day(self, limit=30):
        return self.db.rows("""SELECT date(created_at) as day, COUNT(*) tickets, SUM(total) total
                               FROM sales WHERE status='Completada' GROUP BY date(created_at) ORDER BY day DESC LIMIT ?""", (limit,))

    # --- backup / reset ---
    def backup(self, suffix='manual'):
        src = self.db.path
        name = f"Punto8_respaldo_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{suffix}.db"
        dest = backups_dir() / name
        with self.db.connect() as c:
            out = sqlite3.connect(dest)
            c.backup(out)
            out.close()
        self.audit('Respaldo creado', str(dest), None)
        return dest

    def export_sales_csv(self, path: str):
        rows = self.db.rows("SELECT ticket,created_at,subtotal,discount,tax,total,payment_method,status,cancel_reason FROM sales ORDER BY id DESC")
        with open(path, 'w', newline='', encoding='utf-8-sig') as f:
            wr = csv.DictWriter(f, fieldnames=list(rows[0].keys()) if rows else ['ticket'])
            wr.writeheader(); wr.writerows(rows)
        return path

    def reset_business_data(self, keep_users=True, keep_developer=True, user=None):
        # Safety: caller must authorize. Backup first.
        backup = self.backup('antes_de_reset')
        with self.db.connect() as c:
            # delete operational data
            for table in ['sale_items','sales','purchase_items','purchases','stock_movements','cash_movements','cash_sessions','products','customers','suppliers','audit_log']:
                c.execute(f"DELETE FROM {table}")
            # reset sqlite sequences (table may not exist yet if no AUTOINCREMENT used)
            try:
                c.execute("DELETE FROM sqlite_sequence WHERE name IN ('sale_items','sales','purchase_items','purchases','stock_movements','cash_movements','cash_sessions','products','customers','suppliers','audit_log')")
            except Exception:
                pass
            # settings keep business name? reset to defaults except maybe none
            c.execute("DELETE FROM settings")
            c.execute("INSERT INTO settings(key,value) VALUES('business_name','Punto8')")
            # user handling: keep_developer=True means remove client users but keep developer accounts
            if keep_developer:
                from app.security.crypto import hash_password as _hp
                c.execute("DELETE FROM users WHERE is_system=0")
                c.execute(
                    "UPDATE users SET password_hash=?, role='developer', display_name='Administrador', active=1, is_system=1, must_change_password=0, updated_at=? WHERE lower(username)=lower('nato')",
                    (_hp("1208"), now_iso()),
                )
            elif not keep_users:
                c.execute("DELETE FROM users")
            # if keep_users and not keep_developer: keep all (not used)
        self.audit('Reset de datos', f'Backup previo: {backup}', user)
        return backup
