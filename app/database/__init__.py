from app.database.db import DB
from app.services.store import StoreService
from app.core.paths import db_path as _db_path

DB_PATH = _db_path()

class Database(StoreService):
    def __init__(self, path=None):
        db = DB(path)
        super().__init__(db)
        self.db = db
        self.path = db.path

    def connect(self):
        return self.db.connect()

    def scalar(self, q, args=()):
        return self.db.scalar(q, args)

    def rows(self, q, args=()):
        return self.db.rows(q, args)

    def one(self, q, args=()):
        return self.db.one(q, args)

    # old API
    def save_product(self, d, pid=None):
        return super().save_product(d, pid, user=None)

    def save_contact(self, table, d):
        return super().save_contact(table, d, cid=None, user=None)

    def stock(self, pid, qty, kind, notes=''):
        return super().stock_move(pid, qty, kind, notes, user=None)

    def purchase(self, supplier, ref, pid, qty, cost):
        return super().purchase(supplier, ref, pid, qty, cost, user=None)

    def open_cash(self, amount):
        return super().open_cash(amount, user=None)

    def cash_move(self, kind, amount, desc):
        return super().cash_move(kind, amount, desc, user=None)

    def close_cash(self, counted):
        return super().close_cash(counted, user=None)

    def backup(self):
        return super().backup('manual')
