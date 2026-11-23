"""Informal Brazilian Portuguese perturbation operators.

Surface operators change only the written form:
    O1 orthography   lowercase, no accents, little punctuation
    O2 abbreviations você->vc, porque->pq, para->pra ...
    O3 markers       discourse markers such as "tipo", "kkk", "pfv"
    O4 typos         keyboard-neighbour substitutions, drops, doubles, swaps

Inference operators keep the meaning but make the agent resolve or confirm it:
    O5 amounts       R$ 1.500 -> "1,5k" / "mil e quinhentos" / "1500"
    O6 dates         2024-05-17 -> "nessa sexta" (relative to a fixed reference date)
    O7 identifiers   one character changed in the first identifier of the
                     conversation; later mentions are left intact, so a
                     careful agent can recover by asking

Surface operators never touch protected spans: stop tokens, identifiers,
e-mails, URLs, anything with a digit, all-caps codes, and the outputs of the
inference operators.
"""

from __future__ import annotations

import hashlib
import random
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date
from typing import Iterable, Optional

from .dates import find_dates, relative_phrase
from .numbers import k_form, number_to_words, parse_amount

SURFACE = ("O1", "O2", "O3", "O4")
INFERENCE = ("O5", "O6", "O7")
# Sanity control, not a register operator: deletes words, so meaning is NOT preserved.
CONTROL = ("D1",)
CONDITIONS = {
    "standard": (),
    "surface": SURFACE,
    "inference": INFERENCE,
    "full": SURFACE + INFERENCE,
    # Positive control: same surface operators at maximum intensity (rates below).
    "surface_heavy": SURFACE,
    # Destructive sanity control: a condition that should hurt any agent.
    "dropout": CONTROL,
    # No perturbation, run with fresh seeds: measures run-to-run noise of standard.
    "standard_rerun": (),
    **{op: (op,) for op in SURFACE + INFERENCE},
}

# Placeholders use private-use characters only (no digits, not matched by \w),
# so the protection regex can never match inside a placeholder.
_PH_OPEN, _PH_CLOSE = "\ue000", "\ue001"
_PH_BASE = 0xE100
_PH_RE = re.compile(_PH_OPEN + "([\ue100-\ue8ff])" + _PH_CLOSE)
_STOP_RE = re.compile(r"###[A-Z\-]+###")

_PROTECT_RE = re.compile(
    r"###[A-Z\-]+###"                      # tau2 stop / transfer tokens
    r"|https?://\S+"                       # URLs
    r"|[\w.+\-]+@[\w\-]+\.[\w.\-]+"        # e-mails
    r"|#?\w*\d\w*"                         # anything with a digit (IDs, numbers)
    r"|\b\w+_\w+\b"                        # snake_case identifiers
    r"|\b[A-Z]{2,}\b"                      # all-caps codes (airports, cabins)
)

# Identifier shapes used by O7 (airline reservations / flights, retail orders,
# user ids, e-mails). Checked in this order.
_ID_RES = [
    re.compile(r"#W\d{7}"),
    re.compile(r"\b(?=[A-Z0-9]*[A-Z])(?=[A-Z0-9]*\d|[A-Z]{6}\b)[A-Z0-9]{6}\b"),
    re.compile(r"\b[a-z]+(?:_[a-z]+)+_\d{3,5}\b"),
    re.compile(r"[\w.+\-]+@[\w\-]+\.[\w.\-]+"),
]

_AMOUNT_RE = re.compile(
    r"(?P<cur>R\$|US\$|\$)\s?(?P<num>\d[\d.,]*\d|\d)"
    r"|(?P<num2>\d[\d.,]*\d|\d)\s?(?P<word>reais|real|dólares|dolares|dólar|dolar)\b",
    re.IGNORECASE,
)

ABBREVIATIONS: dict[str, list[str]] = {
    "você": ["vc"], "vocês": ["vcs"], "também": ["tb", "tbm"], "porque": ["pq"],
    "por que": ["pq"], "por quê": ["pq"], "que": ["q"], "não": ["n", "nao"],
    "está": ["ta", "tá"], "estou": ["to", "tô"], "estava": ["tava"], "para": ["pra"],
    "para o": ["pro"], "para a": ["pra"], "beleza": ["blz"], "obrigado": ["obg", "vlw"],
    "obrigada": ["obg", "brigada"], "quando": ["qdo", "qnd"], "mensagem": ["msg"],
    "hoje": ["hj"], "mesmo": ["msm"], "tudo": ["td"], "comigo": ["cmg"],
    "qualquer": ["qlqr"], "quanto": ["qto"], "verdade": ["vdd"], "depois": ["dps"],
    "por favor": ["pfv", "pf"], "certeza": ["ctz"], "nada": ["nd"], "beijos": ["bjs"],
    "tranquilo": ["suave"],
}
_ABBR_RE = re.compile(
    r"\b(" + "|".join(sorted((re.escape(k) for k in ABBREVIATIONS), key=len, reverse=True)) + r")\b",
    re.IGNORECASE,
)

PREFIX_MARKERS = ["mano ", "tipo ", "entao ", "ah ", "olha "]
SUFFIX_MARKERS = [" kkk", " blz?", " pfv", " rs", " ne"]

_ROWS = ["qwertyuiop", "asdfghjklç", "zxcvbnm"]
_NEIGHBOURS: dict[str, str] = {}
for r, row in enumerate(_ROWS):
    for c, ch in enumerate(row):
        near = []
        for dr in (-1, 0, 1):
            rr = r + dr
            if 0 <= rr < len(_ROWS):
                for dc in (-1, 0, 1):
                    cc = c + dc
                    if (dr, dc) != (0, 0) and 0 <= cc < len(_ROWS[rr]):
                        near.append(_ROWS[rr][cc])
        _NEIGHBOURS[ch] = "".join(near)


@dataclass
class Edit:
    op: str
    before: str
    after: str


@dataclass
class Rates:
    lowercase: float = 0.9
    strip_accents: float = 0.8
    strip_punct: float = 0.7
    abbreviation: float = 0.8
    prefix_marker: float = 0.35
    suffix_marker: float = 0.35
    typo_per_word: float = 0.05
    amount: float = 1.0
    date: float = 1.0


# Rates used by conditions that differ from the defaults.
CONDITION_RATES = {
    "surface_heavy": Rates(
        lowercase=1.0, strip_accents=1.0, strip_punct=1.0, abbreviation=1.0,
        prefix_marker=0.9, suffix_marker=0.9, typo_per_word=0.15,
    ),
}


@dataclass
class ConversationState:
    """Per-conversation memory for the inference operators.

    Inference operators act only on the FIRST mention of a value. Later mentions
    (e.g. the customer's answer to a clarifying question) stay explicit, so an
    agent that asks can always recover the intended value.
    """
    corrupted: int = 0
    seen_ids: set = field(default_factory=set)
    seen_amounts: set = field(default_factory=set)
    seen_dates: set = field(default_factory=set)


class Perturber:
    def __init__(
        self,
        ops: Iterable[str],
        seed: int = 0,
        ref_date: Optional[date] = None,
        rates: Optional[Rates] = None,
        max_id_corruptions: int = 1,
    ):
        self.ops = tuple(ops)
        unknown = set(self.ops) - set(SURFACE + INFERENCE + CONTROL)
        if unknown:
            raise ValueError(f"unknown operators: {sorted(unknown)}")
        self.seed = seed
        self.ref_date = ref_date
        self.rates = rates or Rates()
        self.max_id_corruptions = max_id_corruptions

    @classmethod
    def for_condition(cls, condition: str, **kwargs) -> "Perturber":
        if condition not in CONDITIONS:
            raise ValueError(f"unknown condition: {condition}")
        if "rates" not in kwargs and condition in CONDITION_RATES:
            kwargs["rates"] = CONDITION_RATES[condition]
        return cls(CONDITIONS[condition], **kwargs)

    def rng_for(self, text: str, turn: int) -> random.Random:
        digest = hashlib.sha256(f"{self.seed}|{turn}|{text}".encode("utf-8")).hexdigest()
        return random.Random(int(digest[:16], 16))

    # ------------------------------------------------------------------ main
    def perturb(
        self, text: str, turn: int = 0, state: Optional[ConversationState] = None
    ) -> tuple[str, list[Edit]]:
        if not text or not self.ops:
            return text, []
        rng = self.rng_for(text, turn)
        state = state or ConversationState()
        edits: list[Edit] = []

        protected: list[str] = []

        def protect(s: str) -> str:
            protected.append(s)
            return _PH_OPEN + chr(_PH_BASE + len(protected) - 1) + _PH_CLOSE

        out = text
        # Inference operators first, on the raw text.
        if "O7" in self.ops:
            out = self._o7_identifiers(out, rng, state, edits, protect)
        else:
            self._remember_ids(out, state)
        if "O5" in self.ops:
            out = self._o5_amounts(out, rng, state, edits, protect)
        if "O6" in self.ops and self.ref_date is not None:
            out = self._o6_dates(out, rng, state, edits, protect)

        # Protect identifiers and other fragile spans from surface operators.
        out = _PROTECT_RE.sub(lambda m: protect(m.group(0)), out)

        if "O2" in self.ops:
            out = self._o2_abbreviations(out, rng, edits)
        if "O3" in self.ops:
            out = self._o3_markers(out, rng, edits, protected)
        if "O1" in self.ops:
            out = self._o1_orthography(out, rng, edits)
        if "O4" in self.ops:
            out = self._o4_typos(out, rng, edits)
        if "D1" in self.ops:
            out = self._d1_dropout(out, rng, edits)

        # Restore protected spans (nested placeholders resolve in order).
        out = _PH_RE.sub(lambda m: protected[ord(m.group(1)) - _PH_BASE], out)
        out = re.sub(r"[ \t]{2,}", " ", out).strip()
        return out, edits

    # ------------------------------------------------------------- control
    DROPOUT_RATE = 0.3

    def _d1_dropout(self, s: str, rng: random.Random, edits: list[Edit]) -> str:
        """Delete ~30% of unprotected words. Identifiers, numbers and control
        tokens are masked as placeholders before this runs, so they survive."""
        def repl(m: re.Match) -> str:
            word = m.group(0)
            if rng.random() < self.DROPOUT_RATE:
                edits.append(Edit("D1", word, ""))
                return ""
            return word

        return re.sub(r"(?<![\w" + _PH_OPEN + r"])[^\W\d_]+(?![\w" + _PH_CLOSE + r"])", repl, s)

    # ------------------------------------------------------------- surface
    def _o1_orthography(self, s: str, rng: random.Random, edits: list[Edit]) -> str:
        before = s
        if rng.random() < self.rates.lowercase:
            s = s.lower()
        if rng.random() < self.rates.strip_accents:
            s = "".join(
                ch for ch in unicodedata.normalize("NFD", s) if unicodedata.category(ch) != "Mn"
            )
            s = unicodedata.normalize("NFC", s)
        if rng.random() < self.rates.strip_punct:
            s = re.sub(r"[.,;:!]+(?=\s|$|" + _PH_OPEN + r")", "", s)
            s = re.sub(r"\?{2,}", "?", s)
        if s != before:
            edits.append(Edit("O1", before, s))
        return s

    def _o2_abbreviations(self, s: str, rng: random.Random, edits: list[Edit]) -> str:
        def repl(m: re.Match) -> str:
            word = m.group(0)
            if rng.random() >= self.rates.abbreviation:
                return word
            options = ABBREVIATIONS[word.lower()]
            new = rng.choice(options)
            if word[0].isupper():
                new = new[0].upper() + new[1:]
            if new != word:
                edits.append(Edit("O2", word, new))
            return new

        return _ABBR_RE.sub(repl, s)

    def _o3_markers(self, s: str, rng: random.Random, edits: list[Edit], protected: list[str]) -> str:
        if rng.random() < self.rates.prefix_marker:
            marker = rng.choice(PREFIX_MARKERS)
            edits.append(Edit("O3", "", marker.strip()))
            s = marker + s
        if rng.random() < self.rates.suffix_marker:
            marker = rng.choice(SUFFIX_MARKERS)
            edits.append(Edit("O3", "", marker.strip()))
            m = re.search(r"\s*" + _PH_OPEN + "([\ue100-\ue8ff])" + _PH_CLOSE + r"\s*$", s)
            # Keep a trailing stop/transfer token at the very end of the message.
            if m and _STOP_RE.fullmatch(protected[ord(m.group(1)) - _PH_BASE]):
                s = s[: m.start()] + marker + s[m.start():]
            else:
                s = s + marker
        return s

    def _o4_typos(self, s: str, rng: random.Random, edits: list[Edit]) -> str:
        def repl(m: re.Match) -> str:
            word = m.group(0)
            if rng.random() >= self.rates.typo_per_word:
                return word
            i = rng.randrange(1, len(word))  # keep the first letter
            kind = rng.choice(["sub", "drop", "double", "swap"])
            ch = word[i].lower()
            if kind == "sub" and ch in _NEIGHBOURS:
                new = word[:i] + rng.choice(_NEIGHBOURS[ch]) + word[i + 1:]
            elif kind == "drop":
                new = word[:i] + word[i + 1:]
            elif kind == "double":
                new = word[:i] + word[i] + word[i:]
            elif kind == "swap" and i < len(word) - 1:
                new = word[:i] + word[i + 1] + word[i] + word[i + 2:]
            else:
                new = word[:i] + word[i] + word[i:]
            edits.append(Edit("O4", word, new))
            return new

        return re.sub(r"(?<![\w" + _PH_OPEN + r"])[^\W\d_]{4,}(?![\w" + _PH_CLOSE + r"])", repl, s)

    # ----------------------------------------------------------- inference
    def _o5_amounts(self, s: str, rng: random.Random, state, edits: list[Edit], protect) -> str:
        def repl(m: re.Match) -> str:
            raw_num = m.group("num") or m.group("num2")
            value = parse_amount(raw_num)
            if value is None or value in state.seen_amounts:
                return m.group(0)
            state.seen_amounts.add(value)
            if rng.random() >= self.rates.amount:
                return m.group(0)
            is_reais = bool(
                (m.group("cur") and m.group("cur").upper() == "R$")
                or (m.group("word") and m.group("word").lower().startswith("rea"))
            )
            cents = round(value * 100) % 100
            if cents:
                options = [f"{int(value)},{cents:02d}"]
            else:
                v = int(round(value))
                options = [str(v)]
                if k_form(v):
                    options.append(k_form(v))
                if v < 10_000:
                    options.append(number_to_words(v))
                if is_reais:
                    options.append(f"{v} conto")
            new = rng.choice(options)
            edits.append(Edit("O5", m.group(0), new))
            return protect(new)

        return _AMOUNT_RE.sub(repl, s)

    def _o6_dates(self, s: str, rng: random.Random, state, edits: list[Edit], protect) -> str:
        spans = find_dates(s, self.ref_date)
        first_mentions = []
        for start, end, d in spans:  # left to right, so "first" means first in text
            if d not in state.seen_dates:
                state.seen_dates.add(d)
                first_mentions.append((start, end, d))
        for start, end, d in reversed(first_mentions):
            if rng.random() >= self.rates.date:
                continue
            new = relative_phrase(d, self.ref_date)
            edits.append(Edit("O6", s[start:end], new))
            s = s[:start] + protect(new) + s[end:]
        return s

    def _remember_ids(self, s: str, state: ConversationState) -> None:
        for rx in _ID_RES:
            for m in rx.finditer(s):
                state.seen_ids.add(m.group(0))

    def _o7_identifiers(self, s, rng, state, edits, protect) -> str:
        if state.corrupted < self.max_id_corruptions:
            matches = sorted(
                (m for rx in _ID_RES for m in rx.finditer(s)), key=lambda m: m.start()
            )
            for m in matches:
                ident = m.group(0)
                if ident in state.seen_ids:
                    continue
                new = corrupt_identifier(ident, rng)
                if new == ident:
                    continue
                state.corrupted += 1
                edits.append(Edit("O7", ident, new))
                self._remember_ids(s, state)
                return s[: m.start()] + protect(new) + s[m.end():]
        self._remember_ids(s, state)
        return s


def corrupt_identifier(ident: str, rng: random.Random) -> str:
    """Change one character while keeping the identifier's shape."""
    if "@" in ident:
        local = ident.partition("@")[0]
        positions = [i for i, ch in enumerate(local) if ch.isalpha()]
        target = local
    else:
        start = 2 if ident.startswith("#W") else 0
        positions = [i for i, ch in enumerate(ident) if i >= start and ch.isalnum()]
        target = ident
    if not positions:
        return ident
    i = rng.choice(positions)
    ch = target[i]
    if ch.isdigit():
        new_ch = str((int(ch) + rng.choice([1, -1])) % 10)
    else:
        near = _NEIGHBOURS.get(ch.lower(), "") or "abcdefghijklmnopqrstuvwxyz"
        near = "".join(c for c in near if c.isascii() and c.isalpha()) or "x"
        new_ch = rng.choice(near)
        new_ch = new_ch.upper() if ch.isupper() else new_ch
    changed = target[:i] + new_ch + target[i + 1:]
    if "@" in ident:
        return changed + "@" + ident.partition("@")[2]
    return changed
