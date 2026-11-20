"""Absolute-date detection and unambiguous relative phrasing in pt-BR."""

from __future__ import annotations

import re
from datetime import date
from typing import Optional

MONTHS = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho",
          "agosto", "setembro", "outubro", "novembro", "dezembro"]
WEEKDAYS = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"]

ISO_RE = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
SLASH_RE = re.compile(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{4}|\d{2}))?\b")
LONG_RE = re.compile(
    r"\b(\d{1,2}) de (" + "|".join(MONTHS + ["marco"]) + r")(?: de (\d{4}))?\b",
    re.IGNORECASE,
)

# Only dates this close to the reference date are rewritten. Birth dates and
# other distant dates stay as written.
MAX_DISTANCE_DAYS = 60


def _safe_date(y: int, m: int, d: int) -> Optional[date]:
    try:
        return date(y, m, d)
    except ValueError:
        return None


def find_dates(text: str, ref: date) -> list[tuple[int, int, date]]:
    """Return (start, end, date) for absolute dates near `ref`, non-overlapping."""
    found: list[tuple[int, int, date]] = []
    for m in ISO_RE.finditer(text):
        d = _safe_date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        if d:
            found.append((m.start(), m.end(), d))
    for m in SLASH_RE.finditer(text):
        a, b = int(m.group(1)), int(m.group(2))
        y = m.group(3)
        year = ref.year if y is None else (int(y) + 2000 if len(y) == 2 else int(y))
        day, month = (a, b) if b <= 12 else (b, a)  # DD/MM, fall back to MM/DD
        d = _safe_date(year, month, day)
        if d:
            found.append((m.start(), m.end(), d))
    for m in LONG_RE.finditer(text):
        name = m.group(2).lower().replace("marco", "março")
        month = MONTHS.index(name) + 1
        year = int(m.group(3)) if m.group(3) else ref.year
        d = _safe_date(year, month, int(m.group(1)))
        if d:
            found.append((m.start(), m.end(), d))
    found.sort()
    result: list[tuple[int, int, date]] = []
    last_end = -1
    for start, end, d in found:
        if start >= last_end and abs((d - ref).days) <= MAX_DISTANCE_DAYS:
            result.append((start, end, d))
            last_end = end
    return result


def relative_phrase(d: date, ref: date) -> str:
    """An unambiguous colloquial phrase for `d` as seen from `ref`."""
    delta = (d - ref).days
    fixed = {0: "hoje", 1: "amanhã", 2: "depois de amanhã", -1: "ontem", -2: "anteontem"}
    if delta in fixed:
        return fixed[delta]
    week_d = d.isocalendar()[:2]
    week_r = ref.isocalendar()[:2]
    wd = WEEKDAYS[d.weekday()]
    if week_d == week_r:
        return f"nessa {wd}" if d.weekday() < 5 else f"nesse {wd}"
    ref_monday = ref.toordinal() - ref.weekday()
    d_monday = d.toordinal() - d.weekday()
    # Brazilian calendars usually start the week on Sunday, so "domingo da semana
    # que vem" is ambiguous (a pilot agent read it as the coming Sunday). Sundays
    # outside the current week fall through to the "dia N" forms below.
    if d.weekday() != 6:
        if d_monday - ref_monday == 7:
            return f"{wd} da semana que vem"
        if d_monday - ref_monday == -7:
            return f"{wd} da semana passada"
    if (d.year, d.month) == (ref.year, ref.month):
        return f"dia {d.day}"
    next_month = (ref.year + (ref.month // 12), ref.month % 12 + 1)
    prev_month = (ref.year - (1 if ref.month == 1 else 0), 12 if ref.month == 1 else ref.month - 1)
    if (d.year, d.month) == next_month:
        return f"dia {d.day} do mês que vem"
    if (d.year, d.month) == prev_month:
        return f"dia {d.day} do mês passado"
    return f"{d.day}/{d.month}"
