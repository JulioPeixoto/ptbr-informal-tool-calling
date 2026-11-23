import re
import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ptbr_informal.dates import relative_phrase  # noqa: E402
from ptbr_informal.numbers import number_to_words, parse_amount  # noqa: E402
from ptbr_informal.operators import (  # noqa: E402
    ConversationState,
    Perturber,
    Rates,
    corrupt_identifier,
)

REF = date(2024, 5, 15)  # airline policy "current time" (a Wednesday)

SAMPLE = (
    "Oi, tudo bem? Eu queria cancelar a minha reserva EHGLP3, por favor. "
    "Meu user id é ema_quim_9957 e meu e-mail é ema.quim@example.com. "
    "Você pode verificar o voo HAT156 também? Obrigada. ###TRANSFER###"
)
PROTECTED = ["EHGLP3", "ema_quim_9957", "ema.quim@example.com", "HAT156", "###TRANSFER###"]


# ------------------------------------------------------------------ numbers
@pytest.mark.parametrize(
    "n,words",
    [(21, "vinte e um"), (100, "cem"), (101, "cento e um"), (1500, "mil e quinhentos"),
     (1234, "mil duzentos e trinta e quatro"), (2000, "dois mil"), (2300, "dois mil e trezentos")],
)
def test_number_to_words(n, words):
    assert number_to_words(n) == words


@pytest.mark.parametrize(
    "raw,value",
    [("1.234,56", 1234.56), ("1,234.56", 1234.56), ("1500", 1500.0), ("99,90", 99.9),
     ("1.500", 1500.0), ("12.5", 12.5)],
)
def test_parse_amount(raw, value):
    assert parse_amount(raw) == pytest.approx(value)


# -------------------------------------------------------------------- dates
@pytest.mark.parametrize(
    "d,phrase",
    [(date(2024, 5, 15), "hoje"), (date(2024, 5, 16), "amanhã"),
     (date(2024, 5, 17), "depois de amanhã"), (date(2024, 5, 18), "nesse sábado"),
     (date(2024, 5, 20), "segunda da semana que vem"), (date(2024, 5, 30), "dia 30"),
     (date(2024, 6, 3), "dia 3 do mês que vem"), (date(2024, 5, 8), "quarta da semana passada"),
     # Sundays outside the current week: avoid "domingo da semana que vem" (ambiguous in pt-BR)
     (date(2024, 5, 26), "dia 26"), (date(2024, 5, 12), "dia 12"), (date(2024, 5, 19), "nesse domingo")],
)
def test_relative_phrase(d, phrase):
    assert relative_phrase(d, REF) == phrase


# ---------------------------------------------------------------- operators
def test_standard_is_identity():
    p = Perturber.for_condition("standard", ref_date=REF)
    assert p.perturb(SAMPLE)[0] == SAMPLE


@pytest.mark.parametrize("seed", range(300))
def test_surface_keeps_protected_spans(seed):
    p = Perturber.for_condition("surface", seed=seed, ref_date=REF)
    out, _ = p.perturb(SAMPLE)
    for token in PROTECTED:
        assert token in out
    assert out.endswith("###TRANSFER###")


def test_surface_changes_form():
    p = Perturber.for_condition("surface", seed=1, rates=Rates(abbreviation=1.0, lowercase=1.0, strip_accents=1.0))
    out, edits = p.perturb(SAMPLE)
    assert "vc" in out.lower() and "você" not in out.lower()
    assert {e.op for e in edits} >= {"O1", "O2"}


def test_surface_heavy_uses_max_rates_and_keeps_protected_spans():
    from ptbr_informal.operators import CONDITION_RATES
    p = Perturber.for_condition("surface_heavy", seed=5, ref_date=REF)
    assert p.rates is CONDITION_RATES["surface_heavy"]
    assert p.ops == ("O1", "O2", "O3", "O4")
    out, edits = p.perturb(SAMPLE)
    for token in PROTECTED:
        assert token in out
    assert out.endswith("###TRANSFER###")
    # abbreviation rate 1.0: every dictionary form is replaced
    assert "você" not in out.lower() and "por favor" not in out.lower()


def test_heavy_has_more_typos_than_default():
    text = " ".join(["confirmar reserva cancelamento passageiro bagagem"] * 40)
    def typos(cond):
        n = 0
        for seed in range(20):
            _, edits = Perturber.for_condition(cond, seed=seed).perturb(text)
            n += sum(e.op == "O4" for e in edits)
        return n
    assert typos("surface_heavy") > 2 * typos("surface")


@pytest.mark.parametrize("seed", range(100))
def test_dropout_keeps_protected_spans_and_drops_words(seed):
    p = Perturber.for_condition("dropout", seed=seed, ref_date=REF)
    out, edits = p.perturb(SAMPLE)
    for token in PROTECTED:
        assert token in out
    assert out.endswith("###TRANSFER###")
    assert all(e.op == "D1" and e.after == "" for e in edits)


def test_dropout_rate_is_about_thirty_percent():
    text = " ".join(["confirmar reserva cancelamento passageiro bagagem"] * 40)  # 200 words
    dropped = sum(
        len(Perturber.for_condition("dropout", seed=s).perturb(text)[1]) for s in range(20)
    )
    assert 0.25 < dropped / (200 * 20) < 0.35


def test_existing_conditions_unchanged_by_dropout_code():
    # The control must not change outputs of the conditions already run.
    for cond in ("surface", "inference", "surface_heavy"):
        p = Perturber.for_condition(cond, seed=7, ref_date=REF)
        out, edits = p.perturb(SAMPLE, turn=2)
        assert all(e.op != "D1" for e in edits)


def test_standard_rerun_is_identity():
    p = Perturber.for_condition("standard_rerun", ref_date=REF)
    assert p.perturb(SAMPLE) == (SAMPLE, [])


def test_deterministic():
    p = Perturber.for_condition("full", seed=7, ref_date=REF)
    assert p.perturb(SAMPLE, turn=3)[0] == p.perturb(SAMPLE, turn=3)[0]


def test_o5_amounts():
    p = Perturber(["O5"], seed=0)
    seen = set()
    for turn in range(60):
        out, edits = p.perturb("Quero um reembolso de R$ 1.500, pode ser?", turn=turn)
        seen.add(out)
        assert edits and edits[0].op == "O5"
    allowed = {f"Quero um reembolso de {x}, pode ser?" for x in
               ["1500", "1,5k", "mil e quinhentos", "1500 conto"]}
    assert seen <= allowed and len(seen) >= 3


def test_o5_dollar_has_no_reais_slang():
    p = Perturber(["O5"], seed=0)
    for turn in range(40):
        out, _ = p.perturb("O voo custou $200.", turn=turn)
        assert "conto" not in out


def test_o6_dates_and_distant_dates_untouched():
    p = Perturber(["O6"], ref_date=REF)
    out, _ = p.perturb("Quero mudar o voo de 2024-05-17 para 21/05. Nasci em 19/07/1991.")
    assert out == "Quero mudar o voo de depois de amanhã para terça da semana que vem. Nasci em 19/07/1991."


def test_o6_only_first_mention_so_clarification_recovers():
    # Regression: the agent asked for the exact date and the customer's answer
    # was rewritten again, so asking could never help.
    p = Perturber(["O6"], ref_date=REF)
    state = ConversationState()
    first, _ = p.perturb("Quero o mesmo voo de 10 de maio.", turn=0, state=state)
    assert first == "Quero o mesmo voo de sexta da semana passada."
    answer, edits = p.perturb("A data foi 10 de maio.", turn=1, state=state)
    assert answer == "A data foi 10 de maio." and edits == []


def test_o5_only_first_mention():
    p = Perturber(["O5"], seed=0)
    state = ConversationState()
    _, e1 = p.perturb("Posso pagar até R$500.", turn=0, state=state)
    again, e2 = p.perturb("Isso, até R$500.", turn=1, state=state)
    assert len(e1) == 1 and e2 == [] and again == "Isso, até R$500."


def test_o7_corrupts_once_per_conversation():
    p = Perturber(["O7"], seed=3)
    state = ConversationState()
    first, edits = p.perturb("Minha reserva é EHGLP3.", turn=0, state=state)
    assert "EHGLP3" not in first and len(edits) == 1
    wrong = edits[0].after
    assert len(wrong) == 6 and re.fullmatch(r"[A-Z0-9]{6}", wrong)
    second, edits2 = p.perturb("Desculpa, é EHGLP3 mesmo.", turn=1, state=state)
    assert second == "Desculpa, é EHGLP3 mesmo." and edits2 == []


def test_o7_first_identifier_by_position():
    p = Perturber(["O7"], seed=0)
    _, edits = p.perturb("Sou ema_quim_9957 e a reserva é EHGLP3.", state=ConversationState())
    assert edits[0].before == "ema_quim_9957"


@pytest.mark.parametrize("ident", ["EHGLP3", "#W1234567", "ema_quim_9957", "ema.quim@example.com"])
def test_corrupt_identifier_keeps_shape(ident):
    import random
    for s in range(50):
        new = corrupt_identifier(ident, random.Random(s))
        assert new != ident and len(new) == len(ident)
        if ident.startswith("#W"):
            assert new.startswith("#W")
        if "@" in ident:
            assert new.endswith("@example.com")
