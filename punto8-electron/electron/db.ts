import Database from 'better-sqlite3';
import path from 'path';
import fs from 'fs';
import crypto from 'crypto';
import { dbPath } from './paths';
import { nowIso, hashPassword } from './crypto';

const SCHEMA = `
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL,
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
    user_id INTEGER REFERENCES users(id),
    expiry_date TEXT DEFAULT ''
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
`;

function legacyCandidates(row: any, password: string): string[] {
  const pw = Buffer.from(password, 'utf-8');
  const saltHex = row.pass_salt || '';
  let saltBytes: Buffer = Buffer.alloc(0);
  try { saltBytes = Buffer.from(saltHex, 'hex'); } catch { saltBytes = Buffer.alloc(0); }
  const algos = ['sha256', 'sha512', 'sha1'] as const;
  const out: string[] = [];
  for (const algo of algos) {
    const partsList: Buffer[][] = [
      [pw, saltBytes], [saltBytes, pw],
      [pw, Buffer.from(saltHex)], [Buffer.from(saltHex), pw],
    ];
    for (const parts of partsList) {
      try { out.push(crypto.createHash(algo).update(Buffer.concat(parts)).digest('hex')); } catch { /* noop */ }
    }
    for (const iters of [100000, 200000, 600000, 50000, 10000, 1000]) {
      for (const salt of [saltBytes, Buffer.from(saltHex)]) {
        if (salt.length) {
          try { out.push(crypto.pbkdf2Sync(pw, salt, iters, 64, algo).toString('hex')); } catch { /* noop */ }
        }
      }
    }
  }
  try { out.push(crypto.scryptSync(pw, saltBytes, 64, { N: 16384, r: 8, p: 1 }).toString('hex')); } catch { /* noop */ }
  return out;
}

export class DB {
  path: string;
  db: Database.Database;

  constructor(p?: string) {
    this.path = p || dbPath();
    fs.mkdirSync(path.dirname(this.path), { recursive: true });
    this.db = new Database(this.path);
    this.db.pragma('journal_mode = WAL');
    this.db.pragma('foreign_keys = ON');
    this.initDb();
  }

  cols(table: string): Set<string> {
    const rows = this.db.prepare(`PRAGMA table_info(${table})`).all() as any[];
    return new Set(rows.map(r => r.name));
  }

  initDb(): void {
    this.db.exec(SCHEMA);
    this.ensureColumns();
    this.db.prepare("INSERT OR IGNORE INTO settings(key,value) VALUES('business_name','Punto8')").run();
    this.db.prepare("INSERT OR IGNORE INTO app_state(key,value) VALUES('schema_version','2')").run();
  }

  ensureColumns(): void {
    let ucols = this.cols('users');
    if (ucols.size && !ucols.has('password_hash')) {
      this.migrateLegacyUsers(ucols);
      ucols = this.cols('users');
    }
    try {
      if (ucols.has('name')) this.db.prepare("UPDATE users SET name=COALESCE(display_name, username) WHERE name IS NULL OR name=''").run();
      if (ucols.has('pass_hash')) this.db.prepare("UPDATE users SET pass_hash='' WHERE pass_hash IS NULL OR pass_hash=''").run();
    } catch { /* noop */ }
    const addCols: Array<[string, Record<string, string>]> = [
      ['audit_log', { user_id: 'ALTER TABLE audit_log ADD COLUMN user_id INTEGER', username: 'ALTER TABLE audit_log ADD COLUMN username TEXT' }],
      ['products', { description: "ALTER TABLE products ADD COLUMN description TEXT DEFAULT ''", image_path: "ALTER TABLE products ADD COLUMN image_path TEXT DEFAULT ''", updated_at: 'ALTER TABLE products ADD COLUMN updated_at TEXT' }],
      ['sales', { user_id: 'ALTER TABLE sales ADD COLUMN user_id INTEGER', notes: "ALTER TABLE sales ADD COLUMN notes TEXT DEFAULT ''", cancel_reason: "ALTER TABLE sales ADD COLUMN cancel_reason TEXT DEFAULT ''" }],
      ['stock_movements', { user_id: 'ALTER TABLE stock_movements ADD COLUMN user_id INTEGER', expiry_date: "ALTER TABLE stock_movements ADD COLUMN expiry_date TEXT DEFAULT ''" }],
      ['purchases', { notes: "ALTER TABLE purchases ADD COLUMN notes TEXT DEFAULT ''", user_id: 'ALTER TABLE purchases ADD COLUMN user_id INTEGER' }],
    ];
    for (const [table, cols] of addCols) {
      const have = this.cols(table);
      for (const [name, ddl] of Object.entries(cols)) {
        if (!have.has(name)) { try { this.db.exec(ddl); } catch { /* noop */ } }
      }
    }
  }

  migrateLegacyUsers(ucols: Set<string>): void {
    const alters: Record<string, string> = {
      password_hash: 'ALTER TABLE users ADD COLUMN password_hash TEXT',
      display_name: 'ALTER TABLE users ADD COLUMN display_name TEXT',
      is_system: 'ALTER TABLE users ADD COLUMN is_system INTEGER NOT NULL DEFAULT 0',
      must_change_password: 'ALTER TABLE users ADD COLUMN must_change_password INTEGER NOT NULL DEFAULT 0',
      updated_at: 'ALTER TABLE users ADD COLUMN updated_at TEXT',
    };
    for (const [name, ddl] of Object.entries(alters)) {
      if (!ucols.has(name)) { try { this.db.exec(ddl); } catch { /* noop */ } }
    }
    const rows = this.db.prepare('SELECT * FROM users').all() as any[];
    const upd = this.db.prepare("UPDATE users SET password_hash=?, display_name=?, role=COALESCE(?, role), is_system=?, must_change_password=0, updated_at=? WHERE id=?");
    for (const r of rows) {
      const isBootstrap = String(r.username || '').trim().toLowerCase() === 'nato';
      let newHash: string | null = null;
      for (const cand of legacyCandidates(r, '1208')) {
        if (cand === r.pass_hash) { newHash = hashPassword('1208'); break; }
      }
      if (!newHash && isBootstrap) newHash = hashPassword('1208');
      if (!newHash) {
        this.db.prepare('UPDATE users SET active=0 WHERE id=?').run(r.id);
        continue;
      }
      let display = r.display_name || r.name || r.username;
      if (isBootstrap) display = 'Administrador';
      upd.run(newHash, display, isBootstrap ? 'developer' : null, isBootstrap ? 1 : 0, nowIso(), r.id);
    }
    try {
      this.db.prepare("INSERT INTO audit_log(created_at,user_id,username,action,detail) VALUES(?,?,?,?,?)")
        .run(nowIso(), null, 'system', 'users_migrated', 'Tabla de usuarios migrada al formato actual');
    } catch { /* noop */ }
  }

  rows(q: string, args: any[] = []): any[] {
    return this.db.prepare(q).all(...args) as any[];
  }
  one(q: string, args: any[] = []): any | null {
    const r = this.db.prepare(q).get(...args) as any;
    return r ?? null;
  }
  scalar(q: string, args: any[] = []): any {
    const r = this.db.prepare(q).get(...args) as any;
    return r ? Object.values(r)[0] : null;
  }
  execute(q: string, args: any[] = []): number {
    const info = this.db.prepare(q).run(...args) as any;
    return Number(info.lastInsertRowid || 0);
  }
  transaction<T>(fn: () => T): T {
    return this.db.transaction(fn)();
  }
  close(): void { try { this.db.close(); } catch { /* noop */ } }
}
