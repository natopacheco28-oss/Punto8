from __future__ import annotations
from dataclasses import dataclass
from typing import Optional

from app.database.db import DB
from app.security.crypto import hash_password, verify_password, now_iso


@dataclass
class User:
    id: int
    username: str
    role: str
    display_name: str
    active: bool
    is_system: bool

    @property
    def is_developer(self) -> bool:
        return self.role == "developer"

    @property
    def is_admin(self) -> bool:
        return self.role in ("developer", "admin")


class AuthService:
    def __init__(self, db: DB):
        self.db = db
        self.current_user: Optional[User] = None
        self.ensure_bootstrap()

    def ensure_bootstrap(self):
        # Create internal developer account only if no users exist at all.
        row = self.db.one("SELECT id FROM users WHERE username=?", ("nato",))
        if row:
            return
        any_user = self.db.scalar("SELECT COUNT(*) FROM users")
        if any_user:
            return
        self.db.execute(
            """INSERT INTO users(username,password_hash,role,display_name,active,is_system,must_change_password,created_at)
                 VALUES(?,?,?,?,1,1,0,?)""",
            ("nato", hash_password("1208"), "developer", "Desarrollador", now_iso()),
        )
        self.audit(None, "nato", "bootstrap", "Cuenta inicial de desarrollador creada")

    def authenticate(self, username: str, password: str) -> User:
        username = (username or "").strip()
        row = self.db.one("SELECT * FROM users WHERE lower(username)=lower(?)", (username,))
        if not row or not row["active"]:
            raise ValueError("Usuario o contraseña incorrectos.")
        if not verify_password(password or "", row["password_hash"]):
            raise ValueError("Usuario o contraseña incorrectos.")
        user = User(id=row["id"], username=row["username"], role=row["role"], display_name=row["display_name"] or row["username"], active=bool(row["active"]), is_system=bool(row["is_system"]))
        self.current_user = user
        self.audit(user.id, user.username, "login", "Inicio de sesión")
        return user

    def logout(self):
        if self.current_user:
            self.audit(self.current_user.id, self.current_user.username, "logout", "Cierre de sesión")
        self.current_user = None

    def list_users(self):
        return self.db.rows("SELECT id,username,role,display_name,active,is_system,created_at,updated_at FROM users ORDER BY role, username")

    def create_user(self, *, username: str, password: str, role: str, display_name: str = "", actor: User | None = None):
        username = (username or "").strip()
        display_name = (display_name or "").strip() or username
        if len(username) < 3:
            raise ValueError("El usuario debe tener al menos 3 caracteres.")
        if len(password or "") < 4:
            raise ValueError("La contraseña debe tener al menos 4 caracteres.")
        if role not in ("admin", "cashier", "developer"):
            raise ValueError("Rol inválido.")
        # Only developer can create developer/admin as appropriate; but caller enforces.
        exists = self.db.one("SELECT id FROM users WHERE lower(username)=lower(?)", (username,))
        if exists:
            raise ValueError("Ese nombre de usuario ya existe.")
        self.db.execute(
            """INSERT INTO users(username,password_hash,role,display_name,active,is_system,created_at)
                 VALUES(?,?,?,?,1,0,?)""",
            (username, hash_password(password), role, display_name, now_iso()),
        )
        self.audit(actor.id if actor else None, actor.username if actor else None, "user_create", f"Usuario creado: {username} ({role})")

    def update_user(self, user_id: int, *, display_name: str, role: str, active: bool, actor: User | None = None):
        row = self.db.one("SELECT * FROM users WHERE id=?", (user_id,))
        if not row:
            raise ValueError("Usuario no encontrado.")
        if row["is_system"] and role != "developer":
            raise ValueError("La cuenta del desarrollador no puede cambiar de rol.")
        if row["is_system"] and not active:
            raise ValueError("La cuenta del desarrollador no puede desactivarse.")
        if role not in ("admin", "cashier", "developer"):
            raise ValueError("Rol inválido.")
        self.db.execute("UPDATE users SET display_name=?, role=?, active=?, updated_at=? WHERE id=?",
                        (display_name.strip() or row["username"], role, 1 if active else 0, now_iso(), user_id))
        self.audit(actor.id if actor else None, actor.username if actor else None, "user_update", f"Usuario actualizado: {row['username']}")

    def set_password(self, user_id: int, new_password: str, actor: User | None = None):
        row = self.db.one("SELECT * FROM users WHERE id=?", (user_id,))
        if not row:
            raise ValueError("Usuario no encontrado.")
        if len(new_password or "") < 4:
            raise ValueError("La contraseña debe tener al menos 4 caracteres.")
        self.db.execute("UPDATE users SET password_hash=?, updated_at=? WHERE id=?", (hash_password(new_password), now_iso(), user_id))
        self.audit(actor.id if actor else None, actor.username if actor else None, "user_password", f"Contraseña actualizada: {row['username']}")

    def delete_user(self, user_id: int, actor: User | None = None):
        row = self.db.one("SELECT * FROM users WHERE id=?", (user_id,))
        if not row:
            raise ValueError("Usuario no encontrado.")
        if row["is_system"]:
            raise ValueError("La cuenta del desarrollador no se puede eliminar.")
        if actor and actor.id == user_id:
            raise ValueError("No puedes eliminar tu propia sesión activa.")
        self.db.execute("DELETE FROM users WHERE id=?", (user_id,))
        self.audit(actor.id if actor else None, actor.username if actor else None, "user_delete", f"Usuario eliminado: {row['username']}")

    def invalidate_client_credentials(self, actor_name: str = "system"):
        # Deactivate/delete non-system users so only developer can log in after HWID change.
        users = self.db.rows("SELECT username FROM users WHERE is_system=0")
        with self.db.connect() as c:
            c.execute("DELETE FROM users WHERE is_system=0")
            c.execute("INSERT INTO audit_log(created_at,user_id,username,action,detail) VALUES(?,?,?,?,?)",
                      (now_iso(), None, actor_name, "hwid_reset_users", f"Credenciales de cliente invalidadas ({len(users)} usuarios)"))

    def audit(self, user_id, username, action, detail=""):
        self.db.execute("INSERT INTO audit_log(created_at,user_id,username,action,detail) VALUES(?,?,?,?,?)",
                        (now_iso(), user_id, username, action, detail))

    def require_role(self, *roles):
        if not self.current_user or self.current_user.role not in roles:
            raise PermissionError("No tienes permisos para esta acción.")
        return self.current_user
