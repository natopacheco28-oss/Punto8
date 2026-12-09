from __future__ import annotations
import hashlib, os, platform, subprocess, uuid


def _run(cmd: list[str]) -> str:
    try:
        kwargs: dict = {
            "stderr": subprocess.DEVNULL,
            "text": True,
            "encoding": "utf-8",
            "errors": "ignore",
            "timeout": 5,
        }
        if os.name == "nt":
            # Evita que aparezca una ventana de consola/PowerShell al ejecutar desde el .exe.
            kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            startup = subprocess.STARTUPINFO()
            startup.dwFlags |= getattr(subprocess, "STARTF_USESHOWWINDOW", 0)
            startup.wShowWindow = 0  # SW_HIDE
            kwargs["startupinfo"] = startup
        out = subprocess.check_output(cmd, **kwargs)
        return out.strip()
    except Exception:
        return ""


def _windows_machine_guid() -> str:
    # Stable per Windows installation.
    ps = r"(Get-ItemProperty -Path 'HKLM:\SOFTWARE\Microsoft\Cryptography' -Name MachineGuid -ErrorAction SilentlyContinue).MachineGuid"
    return _run(["powershell", "-NoProfile", "-Command", ps]).strip()


def _windows_uuid() -> str:
    # wmic está deprecado en algunos Windows, pero se usa como fallback.
    out = _run(["wmic", "csproduct", "get", "UUID"])
    for line in out.splitlines():
        line = line.strip()
        if line and line.lower() != "uuid":
            return line
    # Fallback sin wmic
    ps = "(Get-CimInstance -Class Win32_ComputerSystemProduct -ErrorAction SilentlyContinue).UUID"
    return _run(["powershell", "-NoProfile", "-Command", ps]).strip()


def collect_hwid_parts() -> dict:
    parts = {
        "platform": platform.platform(),
        "machine": platform.machine(),
        "node": uuid.getnode(),
        "machine_guid": _windows_machine_guid() if os_name() == "Windows" else "",
        "product_uuid": _windows_uuid() if os_name() == "Windows" else "",
    }
    return parts


def os_name() -> str:
    return platform.system()


def compute_hwid() -> str:
    parts = collect_hwid_parts()
    # Keep only reasonably stable parts; node/MAC can be randomized but combined with GUID it's acceptable.
    stable = "|".join([
        str(parts.get("machine_guid") or ""),
        str(parts.get("product_uuid") or ""),
        str(parts.get("machine") or ""),
        str(parts.get("platform") or ""),
    ])
    if stable.strip("|") == "":
        stable = str(parts.get("node") or "unknown")
    return hashlib.sha256(stable.encode("utf-8")).hexdigest()


def hwid_matches(stored: str, current: str | None = None) -> bool:
    if not stored:
        return False
    return stored == (current or compute_hwid())
