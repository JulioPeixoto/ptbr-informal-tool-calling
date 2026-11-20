"""Brazilian Portuguese number words and amount parsing."""

from __future__ import annotations

import re
from typing import Optional

_UNITS = [
    "zero", "um", "dois", "três", "quatro", "cinco", "seis", "sete", "oito", "nove",
    "dez", "onze", "doze", "treze", "quatorze", "quinze", "dezesseis", "dezessete",
    "dezoito", "dezenove",
]
_TENS = ["", "", "vinte", "trinta", "quarenta", "cinquenta", "sessenta", "setenta",
         "oitenta", "noventa"]
_HUNDREDS = ["", "cento", "duzentos", "trezentos", "quatrocentos", "quinhentos",
             "seiscentos", "setecentos", "oitocentos", "novecentos"]


def number_to_words(n: int) -> str:
    """Write 0 <= n < 1,000,000 in Brazilian Portuguese words."""
    if n < 0 or n >= 1_000_000:
        raise ValueError(f"out of range: {n}")
    if n < 20:
        return _UNITS[n]
    if n < 100:
        t, u = divmod(n, 10)
        return _TENS[t] + ("" if u == 0 else " e " + _UNITS[u])
    if n == 100:
        return "cem"
    if n < 1000:
        h, r = divmod(n, 100)
        return _HUNDREDS[h] + ("" if r == 0 else " e " + number_to_words(r))
    th, r = divmod(n, 1000)
    head = "mil" if th == 1 else number_to_words(th) + " mil"
    if r == 0:
        return head
    sep = " e " if (r < 100 or r % 100 == 0) else " "
    return head + sep + number_to_words(r)


def parse_amount(raw: str) -> Optional[float]:
    """Parse '1.234,56', '1,234.56', '1500', '99,90' into a float."""
    s = raw.strip()
    if not s or not re.fullmatch(r"[\d.,]+", s):
        return None
    if "." in s and "," in s:
        if s.rfind(",") > s.rfind("."):  # pt-BR: 1.234,56
            s = s.replace(".", "").replace(",", ".")
        else:  # en: 1,234.56
            s = s.replace(",", "")
    elif "," in s:
        head, _, tail = s.rpartition(",")
        s = s.replace(",", ".") if len(tail) == 2 and "," not in head else s.replace(",", "")
    elif "." in s:
        head, _, tail = s.rpartition(".")
        if len(tail) == 3 or "." in head:
            s = s.replace(".", "")
    try:
        return float(s)
    except ValueError:
        return None


def k_form(value: int) -> Optional[str]:
    """1000 -> '1k', 1500 -> '1,5k'. Only for multiples of 100 from 1000."""
    if value < 1000 or value % 100 != 0:
        return None
    k = value / 1000
    text = f"{k:g}".replace(".", ",")
    return f"{text}k"
