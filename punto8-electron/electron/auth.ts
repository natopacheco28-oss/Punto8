import { DB } from './db';
import { hashPassword, verifyPassword, nowIso } from './crypto';

export interface User {
  id: number;
  username: string;
  role: string;
  display_name: string;
  active: boolean;
  is_system: boolean;
}

export class AuthService {
  db: DB;
  currentUser: User | null = null;

  constructor(db: DB) {
    this.db = db;
    this.ensureBootstrap();
  }

  ensureBootstrap(): void {
    const row = this.db.one("SELECT id, role, is_system FROM users WHERE lower(username)=lower(?)", ['nato']);
    if (row) {
      if (row.is_system && row.role !== 'developer') {
        this.db.execute("UPDATE users SET role='developer', updated_at=? WHERE id=?", [nowIso(), row.id]);
      }
      return;
    }
    const anyUser = this.db.scalar('SELECT COUNT(*) FROM users');
    if (anyUser) return;
    this.db.execute(
      'INSERT INTO users(username,password_hash,role,display_name,active,is_system,must_change_password,created_at) VALUES(?,?,?,?,1,1,0,?)',
      ['nato', hashPassword('1208'), 'developer', 'Administrador', nowIso()],
    );
    this.audit(null, 'nato', 'bootstrap', 'Cuenta inicial de administrador creada');
  }

  authenticate(username: string, password: string): User {
    const u = String(username || '').trim();
    const row = this.db.one('SELECT * FROM users WHERE lower(username)=lower(?)', [u]);
    if (!row || !row.active) throw new Error('Usuario o contraseña incorrectos.');
    if (!verifyPassword(password || '', row.password_hash)) throw new Error('Usuario o contraseña incorrectos.');
    const user: User = {
      id: row.id, username: row.username, role: row.role,
      display_name: row.display_name || row.username,
      active: !!row.active, is_system: !!row.is_system,
    };
    this.currentUser = user;
    this.audit(user.id, user.username, 'login', 'Inicio de sesión');
    return user;
  }

  logout(): void {
    if (this.currentUser) this.audit(this.currentUser.id, this.currentUser.username, 'logout', 'Cierre de sesión');
    this.currentUser = null;
  }

  listUsers(): any[] {
    return this.db.rows('SELECT id,username,role,display_name,active,is_system,created_at,updated_at FROM users ORDER BY role, username');
  }

  createUser(opts: { username: string; password: string; role: string; display_name?: string; actor?: User | null }): void {
    const username = String(opts.username || '').trim();
    const displayName = String(opts.display_name || '').trim() || username;
    if (username.length < 3) throw new Error('El usuario debe tener al menos 3 caracteres.');
    if ((opts.password || '').length < 4) throw new Error('La contraseña debe tener al menos 4 caracteres.');
    if (!['admin', 'cashier', 'developer'].includes(opts.role)) throw new Error('Rol inválido.');
    const exists = this.db.one('SELECT id FROM users WHERE lower(username)=lower(?)', [username]);
    if (exists) throw new Error('Ese nombre de usuario ya existe.');
    const cols = this.cols();
    const extraCols: string[] = [];
    const extraVals: any[] = [];
    if (cols.has('name')) { extraCols.push('name'); extraVals.push(displayName); }
    if (cols.has('pass_hash')) { extraCols.push('pass_hash'); extraVals.push(''); }
    if (cols.has('pass_salt')) { extraCols.push('pass_salt'); extraVals.push(''); }
    const extraPh = extraCols.length ? ',' + extraCols.map(() => '?').join(',') : '';
    const extraNames = extraCols.length ? ',' + extraCols.join(',') : '';
    this.db.execute(
      `INSERT INTO users(username,password_hash,role,display_name${extraNames},active,is_system,created_at) VALUES(?,?,?,?${extraPh},1,0,?)`,
      [username, hashPassword(opts.password), opts.role, displayName, ...extraVals, nowIso()],
    );
    this.audit(opts.actor?.id ?? null, opts.actor?.username ?? null, 'user_create', `Usuario creado: ${username} (${opts.role})`);
  }

  updateUser(userId: number, opts: { display_name: string; role: string; active: boolean; actor?: User | null }): void {
    const row = this.db.one('SELECT * FROM users WHERE id=?', [userId]);
    if (!row) throw new Error('Usuario no encontrado.');
    if (row.is_system && opts.role !== 'developer') throw new Error('La cuenta de administrador no puede cambiar de rol.');
    if (row.is_system && !opts.active) throw new Error('La cuenta de administrador no puede desactivarse.');
    if (!['admin', 'cashier', 'developer'].includes(opts.role)) throw new Error('Rol inválido.');
    const dn = String(opts.display_name || '').trim() || row.username;
    const cols = this.cols();
    if (cols.has('name')) {
      this.db.execute('UPDATE users SET display_name=?, name=?, role=?, active=?, updated_at=? WHERE id=?',
        [dn, dn, opts.role, opts.active ? 1 : 0, nowIso(), userId]);
    } else {
      this.db.execute('UPDATE users SET display_name=?, role=?, active=?, updated_at=? WHERE id=?',
        [dn, opts.role, opts.active ? 1 : 0, nowIso(), userId]);
    }
    this.audit(opts.actor?.id ?? null, opts.actor?.username ?? null, 'user_update', `Usuario actualizado: ${row.username}`);
  }

  setPassword(userId: number, newPassword: string, actor?: User | null): void {
    const row = this.db.one('SELECT * FROM users WHERE id=?', [userId]);
    if (!row) throw new Error('Usuario no encontrado.');
    if (!newPassword || newPassword.length < 4) throw new Error('La contraseña debe tener al menos 4 caracteres.');
    this.db.execute('UPDATE users SET password_hash=?, updated_at=? WHERE id=?', [hashPassword(newPassword), nowIso(), userId]);
    this.audit(actor?.id ?? null, actor?.username ?? null, 'user_password', `Contraseña actualizada: ${row.username}`);
  }

  deleteUser(userId: number, actor?: User | null): void {
    const row = this.db.one('SELECT * FROM users WHERE id=?', [userId]);
    if (!row) throw new Error('Usuario no encontrado.');
    if (row.is_system) throw new Error('La cuenta de administrador no se puede eliminar.');
    if (actor && actor.id === userId) throw new Error('No puedes eliminar tu propia sesión activa.');
    this.db.execute('DELETE FROM users WHERE id=?', [userId]);
    this.audit(actor?.id ?? null, actor?.username ?? null, 'user_delete', `Usuario eliminado: ${row.username}`);
  }

  invalidateClientCredentials(actorName = 'system'): void {
    const users = this.db.rows('SELECT username FROM users WHERE is_system=0');
    this.db.transaction(() => {
      this.db.execute('DELETE FROM users WHERE is_system=0');
      this.db.execute(
        "UPDATE users SET password_hash=?, role='developer', display_name='Administrador', active=1, is_system=1, must_change_password=0, updated_at=? WHERE lower(username)=lower('nato')",
        [hashPassword('1208'), nowIso()],
      );
      this.db.execute('INSERT INTO audit_log(created_at,user_id,username,action,detail) VALUES(?,?,?,?,?)',
        [nowIso(), null, actorName, 'hwid_reset_users', `Credenciales de cliente invalidadas (${users.length} usuarios); acceso nato restablecido`]);
    });
  }

  audit(userId: number | null, username: string | null, action: string, detail = ''): void {
    this.db.execute('INSERT INTO audit_log(created_at,user_id,username,action,detail) VALUES(?,?,?,?,?)',
      [nowIso(), userId, username, action, detail]);
  }

  private cols(): Set<string> {
    try { return this.db.cols('users'); } catch { return new Set(); }
  }
}
