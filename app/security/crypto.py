from __future__ import annotations
import hashlib, hmac, json, os, secrets, time
from datetime import datetime

import bcrypt

PBKDF_ITERATIONS = 200_000


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def hash_password(password: str) -> str:
    if not isinstance(password, str) or not password:
        raise ValueError("La contraseña es obligatoria.")
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("utf-8")


def verify_password(password: str, hashed: str) -> bool:
    if not hashed:
        return False
    try:
        return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))
    except Exception:
        return False


def hash_master_key(key: str, salt: bytes | None = None) -> str:
    if not key:
        raise ValueError("La clave maestra es obligatoria.")
    salt = salt or secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", key.encode("utf-8"), salt, PBKDF_ITERATIONS)
    return "pbkdf2_sha256$%d$%s$%s" % (PBKDF_ITERATIONS, salt.hex(), dk.hex())


def verify_master_key(key: str, stored: str) -> bool:
    try:
        algo, iters_s, salt_hex, hash_hex = stored.split("$", 3)
        if algo != "pbkdf2_sha256":
            return False
        dk = hashlib.pbkdf2_hmac("sha256", key.encode("utf-8"), bytes.fromhex(salt_hex), int(iters_s))
        return hmac.compare_digest(dk.hex(), hash_hex)
    except Exception:
        return False


class RateLimiter:
    def __init__(self):
        self.failures = 0
        self.next_allowed = 0.0

    def check(self):
        remaining = self.next_allowed - time.time()
        if remaining > 0:
            raise ValueError(f"Espera {int(remaining)+1} segundos antes de intentar de nuevo.")

    def fail(self):
        self.failures += 1
        delay = min(60, 2 ** min(self.failures - 1, 6))
        self.next_allowed = time.time() + delay
        return delay

    def reset(self):
        self.failures = 0
        self.next_allowed = 0.0
