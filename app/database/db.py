from __future__ import annotations
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from app.core.paths import db_path


SCHEMA = r"""
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL, -- developer, admin, cashier
    display_name TEXT,
    active INTEGER NOT NULL DEFAULT 1,
    is_system INTEGER NOT NULL DEFAULT 0,
    must_change_password INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT
);

CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY,
    sku TEXT UNIQUE NOT NULL,
    barcode TEXT UNIQUE,
    name TEXT NOT NULL,
    description TEXT DEFAULT '',
    category TEXT DEFAULT 'General',
    cost REAL DEFAULT 0,
    price REAL NOT NULL,
    stock REAL DEFAULT 0,
    min_stock REAL DEFAULT 0,
    unit TEXT DEFAULT 'Pza',
    image_path TEXT DEFAULT '',
    active INTEGER DEFAULT 1,
    created_at TEXT,
    updated_at TEXT
);

CREATE TABLE IF NOT EXISTS customers (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    phone TEXT,
    email TEXT,
    address TEXT,
    notes TEXT,
    credit_limit REAL DEFAULT 0,
    balance REAL DEFAULT 0,
    active INTEGER DEFAULT 1,
    created_at TEXT
);

CREATE TABLE IF NOT EXISTS suppliers (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    phone TEXT,
    email TEXT,
    address TEXT,
    notes TEXT,
    active INTEGER DEFAULT 1,
    created_at TEXT
);

CREATE TABLE IF NOT EXISTS sales (
    id INTEGER PRIMARY KEY,
    ticket TEXT UNIQUE,
    created_at TEXT,
    customer_id INTEGER REFERENCES customers(id),
    user_id INTEGER REFERENCES users(id),
    subtotal REAL,
    discount REAL,
    tax REAL,
    total REAL,
    payment_method TEXT,
    received REAL,
    change_due REAL,
    status TEXT DEFAULT 'Completada',
    notes TEXT DEFAULT '',
    cancel_reason TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS sale_items (
    id INTEGER PRIMARY KEY,
    sale_id INTEGER REFERENCES sales(id),
    product_id INTEGER REFERENCES products(id),
    sku TEXT,
    name TEXT,
    quantity REAL,
    unit_price REAL,
    cost REAL,
    line_total REAL
);

CREATE TABLE IF NOT EXISTS stock_movements (
    id INTEGER PRIMARY KEY,
    created_at TEXT,
    product_id INTEGER REFERENCES products(id),
    movement_type TEXT,
    quantity REAL,
    reference TEXT,
    notes TEXT,
    user_id INTEGER REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS purchases (
    id INTEGER PRIMARY KEY,
    supplier_id INTEGER REFERENCES suppliers(id),
    created_at TEXT,
    reference TEXT,
    total REAL,
    status TEXT DEFAULT 'Recibida',
    notes TEXT DEFAULT '',
    user_id INTEGER REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS purchase_items (
    id INTEGER PRIMARY KEY,
    purchase_id INTEGER REFERENCES purchases(id),
    product_id INTEGER REFERENCES products(id),
    quantity REAL,
    unit_cost REAL,
    line_total REAL
);

CREATE TABLE IF NOT EXISTS cash_sessions (
    id INTEGER PRIMARY KEY,
    opened_at TEXT,
    closed_at TEXT,
    opening_amount REAL,
    closing_amount REAL,
    expected_amount REAL,
    difference REAL,
    status TEXT DEFAULT 'Abierta',
    opened_by INTEGER REFERENCES users(id),
    closed_by INTEGER REFERENCES users(id),
    notes TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS cash_movements (
    id INTEGER PRIMARY KEY,
    session_id INTEGER REFERENCES cash_sessions(id),
    created_at TEXT,
    movement_type TEXT,
    amount REAL,
    description TEXT,
    user_id INTEGER REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY,
    created_at TEXT,
    user_id INTEGER,
    username TEXT,
    action TEXT,
    detail TEXT
);

CREATE TABLE IF NOT EXISTS app_state (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""


def cols_set(c: sqlite3.Connection, table: str) -> set:
    return {r[1] for r in c.execute(f"PRAGMA table_info({table})").fetchall()}


def _legacy_candidates(row: dict, password: str):
    """Yield hex digests for common legacy constructions of pass_hash."""
    import hashlib

    pw = password.encode("utf-8")
    salt_hex = row.get("pass_salt") or ""
    try:
        salt_bytes = bytes.fromhex(salt_hex)
    except Exception:
        salt_bytes = b""
    algos = ["sha256", "sha512", "sha1"]
    for algo in algos:
        for parts in ((pw, salt_bytes), (salt_bytes, pw), (pw, salt_hex.encode()), (salt_hex.encode(), pw)):
            try:
                yield hashlib.new(algo, b"".join(parts)).hexdigest()
            except Exception:
                pass
        for iters in (100000, 200000, 600000, 50000, 10000, 1000):
            for salt in (salt_bytes, salt_hex.encode()):
                if salt:
                    try:
                        yield hashlib.pbkdf2_hmac(algo, pw, salt, iters).hex()
                    except Exception:
                        pass
    try:
        yield hashlib.scrypt(pw, salt=salt_bytes, n=16384, r=8, p=1).hex()
    except Exception:
        pass


class DB:
    def __init__(self, path: str | Path | None = None):
        self.path = Path(path) if path else db_path()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.init_db()

    @contextmanager
    def connect(self):
        c = sqlite3.connect(self.path, timeout=20)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA foreign_keys=ON")
        c.execute("PRAGMA journal_mode=WAL")
        try:
            yield c
            c.commit()
        except Exception:
            c.rollback()
            raise
        finally:
            c.close()

    def init_db(self):
        with self.connect() as c:
            c.executescript(SCHEMA)
            self._ensure_columns(c)
            c.execute("INSERT OR IGNORE INTO settings(key,value) VALUES('business_name','Punto8')")
            c.execute("INSERT OR IGNORE INTO app_state(key,value) VALUES('schema_version','2')")

    def _ensure_columns(self, c: sqlite3.Connection):
        # Lightweight migration for existing installs.
        def cols(table):
            return {r[1] for r in c.execute(f"PRAGMA table_info({table})").fetchall()}
        # Pre-02afbde users table: id, username, name, role, pass_hash,
        # pass_salt, active, created_at. It has no password_hash column, so
        # every login crashed with KeyError('password_hash') (shown raw in
        # the login dialog). Migrate it in place, keeping business data.
        ucols = cols('users')
        if ucols and 'password_hash' not in ucols:
            self._migrate_legacy_users(c, ucols)
            ucols = cols('users')
        # Bases ya migradas conservan columnas viejas (name/pass_hash/pass_salt).
        # Son NOT NULL en el esquema viejo, por eso al crear un usuario nuevo
        # SQLite lo rechazaba. Se rellenan con datos neutros en la migración;
        # create_user() también los incluye cuando esas columnas existen.
        try:
            if 'name' in ucols:
                c.execute("UPDATE users SET name=COALESCE(display_name, username) WHERE name IS NULL OR name=''")
            if 'pass_hash' in ucols:
                c.execute("UPDATE users SET pass_hash='' WHERE pass_hash IS NULL OR pass_hash=''")
        except Exception:
            pass
        # audit_log (older versions had only id,created_at,action,detail)
        try:
            acols = cols('audit_log')
            if 'user_id' not in acols:
                c.execute("ALTER TABLE audit_log ADD COLUMN user_id INTEGER")
            if 'username' not in acols:
                c.execute("ALTER TABLE audit_log ADD COLUMN username TEXT")
        except Exception:
            pass
        # products
        pcols = cols("products")
        for name, ddl in {
            "description": "ALTER TABLE products ADD COLUMN description TEXT DEFAULT ''",
            "image_path": "ALTER TABLE products ADD COLUMN image_path TEXT DEFAULT ''",
            "updated_at": "ALTER TABLE products ADD COLUMN updated_at TEXT",
        }.items():
            if name not in pcols:
                c.execute(ddl)
        # sales
        scols = cols("sales")
        for name, ddl in {
            "user_id": "ALTER TABLE sales ADD COLUMN user_id INTEGER",
            "notes": "ALTER TABLE sales ADD COLUMN notes TEXT DEFAULT ''",
            "cancel_reason": "ALTER TABLE sales ADD COLUMN cancel_reason TEXT DEFAULT ''",
        }.items():
            if name not in scols:
                c.execute(ddl)
        # stock_movements
        mcols = cols("stock_movements")
        if "user_id" not in mcols:
            c.execute("ALTER TABLE stock_movements ADD COLUMN user_id INTEGER")
        # purchases
        pccols = cols("purchases")
        for name, ddl in {
            "notes": "ALTER TABLE purchases ADD COLUMN notes TEXT DEFAULT ''",
            "user_id": "ALTER TABLE purchases ADD COLUMN user_id INTEGER",
        }.items():
            if name not in pccols:
                c.execute(ddl)
        # cash
        ccols = cols("cash_sessions")
        for name, ddl in {
            "opened_by": "ALTER TABLE cash_sessions ADD COLUMN opened_by INTEGER",
            "closed_by": "ALTER TABLE cash_sessions ADD COLUMN closed_by INTEGER",
            "notes": "ALTER TABLE cash_sessions ADD COLUMN notes TEXT DEFAULT ''",
        }.items():
            if name not in ccols:
                c.execute(ddl)
        cmcols = cols("cash_movements")
        if "user_id" not in cmcols:
            c.execute("ALTER TABLE cash_movements ADD COLUMN user_id INTEGER")
        # customers/suppliers
        for table in ("customers", "suppliers"):
            tcols = cols(table)
            if "active" not in tcols:
                c.execute(f"ALTER TABLE {table} ADD COLUMN active INTEGER DEFAULT 1")
        ccols2 = cols("customers")
        for name, ddl in {
            "credit_limit": "ALTER TABLE customers ADD COLUMN credit_limit REAL DEFAULT 0",
            "balance": "ALTER TABLE customers ADD COLUMN balance REAL DEFAULT 0",
        }.items():
            if name not in ccols2:
                c.execute(ddl)

    def _migrate_legacy_users(self, c: sqlite3.Connection, ucols: set):
        # Legacy password: pass_hash is a 64-hex SHA-256 digest with a
        # separate 16-byte hex salt (pass_salt). Try the common legacy
        # constructions against the known bootstrap password; on a match,
        # re-hash with bcrypt. If no supported scheme matches (or the
        # password is unknown), reset only the bootstrap user's password
        # to the default so the owner is not locked out. Business data
        # (products, sales, ...) is untouched.
        import hashlib

        from app.security.crypto import hash_password, now_iso

        # Add the new columns first; the legacy pass_hash/pass_salt columns
        # stay in place so a failed migration can be retried.
        for name, ddl in {
            "password_hash": "ALTER TABLE users ADD COLUMN password_hash TEXT",
            "display_name": "ALTER TABLE users ADD COLUMN display_name TEXT",
            "is_system": "ALTER TABLE users ADD COLUMN is_system INTEGER NOT NULL DEFAULT 0",
            "must_change_password": "ALTER TABLE users ADD COLUMN must_change_password INTEGER NOT NULL DEFAULT 0",
            "updated_at": "ALTER TABLE users ADD COLUMN updated_at TEXT",
        }.items():
            if name not in ucols:
                c.execute(ddl)

        rows = c.execute("SELECT * FROM users").fetchall()
        rows = [dict(r) for r in rows]
        for r in rows:
            is_bootstrap = (r.get("username") or "").strip().lower() == "nato"
            new_hash = None
            for cand in _legacy_candidates(r, "1208"):
                if cand == r.get("pass_hash"):
                    new_hash = hash_password("1208")
                    break
            if new_hash is None and is_bootstrap:
                new_hash = hash_password("1208")
            elif new_hash is None:
                # Unknown legacy user: deactivate instead of inventing a password.
                c.execute("UPDATE users SET active=0 WHERE id=?", (r["id"],))
                continue
            display = r.get("display_name") or r.get("name") or r.get("username")
            if is_bootstrap:
                display = "Administrador"
            c.execute(
                "UPDATE users SET password_hash=?, display_name=?, role=COALESCE(?, role), is_system=?, must_change_password=0, updated_at=? WHERE id=?",
                (
                    new_hash,
                    display,
                    "developer" if is_bootstrap else None,
                    1 if is_bootstrap else 0,
                    now_iso(),
                    r["id"],
                ),
            )
        try:
            c.execute(
                "INSERT INTO audit_log(created_at,user_id,username,action,detail) VALUES(?,?,?,?,?)",
                (now_iso(), None, "system", "users_migrated", "Tabla de usuarios migrada al formato actual"),
            )
        except Exception:
            pass

    def rows(self, q: str, args: tuple[Any, ...] = ()) -> list[dict]:
        with self.connect() as c:
            return [dict(r) for r in c.execute(q, args).fetchall()]

    def one(self, q: str, args: tuple[Any, ...] = ()) -> dict | None:
        with self.connect() as c:
            r = c.execute(q, args).fetchone()
            return dict(r) if r else None

    def scalar(self, q: str, args: tuple[Any, ...] = ()):
        with self.connect() as c:
            row = c.execute(q, args).fetchone()
            return row[0] if row else None

    def execute(self, q: str, args: tuple[Any, ...] = ()):
        with self.connect() as c:
            cur = c.execute(q, args)
            return cur.lastrowid

    def executemany(self, q: str, seq):
        with self.connect() as c:
            c.executemany(q, seq)
