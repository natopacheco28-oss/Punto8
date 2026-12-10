from __future__ import annotations
import json
from copy import deepcopy
from pathlib import Path
from .paths import config_path

DEFAULTS = {
    "business": {
        "name": "Punto8",
        "slogan": "",
        "address": "",
        "phone": "",
        "whatsapp": "",
        "email": "",
        "rfc": "",
        "tax_regime": "",
        "currency": "MXN",
        "thank_you": "¡Gracias por su compra!",
        "ticket_footer": "",
        "logo_path": "",
    },
    "printer": {
        "name": "",
        "mode": "gdi",
        "paper_width_mm": 58,
        "margin_mm": 2,
        "font_size": 16,
        "print_logo": True,
        "auto_print": True,
        "open_cash_drawer": False,
    },
    "tax": {
        "enabled": False,
        "rate": 0.0,
        "included_in_price": True,
    },
    "security": {
        "hwid": "",
        "master_key_hash": "",
        "master_key_initialized": False,
        "last_hwid_check": "",
    },
    "app": {
        "db_version": 0,
        "installed_at": "",
    },
    "login": {
        "remember": False,
        "saved_username": "",
        "saved_password": "",
    },
}


def _merge(defaults, data):
    out = deepcopy(defaults)
    for k, v in (data or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


def load_settings() -> dict:
    p = config_path()
    if p.exists():
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            data = {}
    else:
        data = {}
    merged = _merge(DEFAULTS, data)
    if merged != data:
        save_settings(merged)
    return merged


def save_settings(data: dict) -> None:
    p = config_path()
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def update_settings(patch: dict) -> dict:
    data = load_settings()
    data = _merge(data, patch)
    save_settings(data)
    return data
