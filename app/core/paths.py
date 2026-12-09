from __future__ import annotations
import os, sys
from pathlib import Path

APP_NAME = "Punto8"


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def app_base_dir() -> Path:
    # For portable/read-only resources bundled by PyInstaller.
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))


def data_dir() -> Path:
    # Persistent user data in a proper Windows location.
    root = Path(os.environ.get("LOCALAPPDATA", Path.home() / ".local" / "share")) / APP_NAME
    root.mkdir(parents=True, exist_ok=True)
    return root


def db_path() -> Path:
    return data_dir() / "punto8.db"


def config_path() -> Path:
    return data_dir() / "config.json"


def backups_dir() -> Path:
    p = data_dir() / "backups"
    p.mkdir(parents=True, exist_ok=True)
    return p


def logs_dir() -> Path:
    p = data_dir() / "logs"
    p.mkdir(parents=True, exist_ok=True)
    return p


def assets_dir() -> Path:
    # Bundled assets (works in dev and frozen exe)
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
    return base / "assets"


def logo_path() -> Path:
    return assets_dir() / "punto8-logo.webp"


def user_logo_path() -> Path:
    return data_dir() / "business_logo.png"
