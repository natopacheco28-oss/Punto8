from __future__ import annotations
from datetime import datetime

_DAYS_ES = ['Lun', 'Mar', 'Mié', 'Jue', 'Vie', 'Sáb', 'Dom']
_MONTHS_ES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic']


def _parse_dt(value) -> datetime | None:
    if isinstance(value, datetime):
        return value
    s = str(value or '').strip()
    if not s:
        return None
    try:
        return datetime.fromisoformat(s)
    except Exception:
        pass
    for fmt in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M', '%Y-%m-%d'):
        try:
            return datetime.strptime(s, fmt)
        except Exception:
            continue
    return None


def _fmt_12h(dt: datetime, with_seconds: bool = False) -> str:
    h24 = dt.hour
    suffix = 'a. m.' if h24 < 12 else 'p. m.'
    h12 = h24 % 12
    if h12 == 0:
        h12 = 12
    if with_seconds:
        return f"{h12:02d}:{dt.minute:02d}:{dt.second:02d} {suffix}"
    return f"{h12:02d}:{dt.minute:02d} {suffix}"


def format_clock_es(dt: datetime | None = None) -> str:
    """Reloj en español con formato 12 horas: 'Mié 09 dic 2026 · 02:35:12 p. m.'"""
    dt = dt or datetime.now()
    day_name = _DAYS_ES[dt.weekday()]
    month_name = _MONTHS_ES[dt.month - 1]
    return f"{day_name} {dt.day:02d} {month_name} {dt.year} · {_fmt_12h(dt, with_seconds=True)}"


def format_datetime_es(value, with_seconds: bool = False) -> str:
    """Convierte fecha ISO o datetime a formato español 12 horas: '09/dic/2026 02:35 p. m.'"""
    dt = _parse_dt(value)
    if not dt:
        return str(value or '')
    month_name = _MONTHS_ES[dt.month - 1]
    return f"{dt.day:02d}/{month_name}/{dt.year} {_fmt_12h(dt, with_seconds=with_seconds)}"
