"""Offline checks of the tau2 integration (no API calls). Needs the tau2 venv."""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

tau2 = pytest.importorskip("tau2")
from tau2.data_model.message import AssistantMessage, UserMessage  # noqa: E402
from tau2.user.user_simulator import UserSimulator  # noqa: E402

from ptbr_informal.tau2_user import InformalUserSimulator, register  # noqa: E402

SCRIPT = [
    "Oi, você pode cancelar a minha reserva EHGLP3, por favor?",
    "Desculpa, a reserva é EHGLP3 mesmo. Obrigada.",
    "Era só isso, obrigada! ###STOP###",
]


def make_user(monkeypatch, tmp_path, condition):
    monkeypatch.setenv("PTBR_CONDITION", condition)
    monkeypatch.setenv("PTBR_SEED", "3")
    monkeypatch.setenv("PTBR_REF_DATE", "2024-05-15")
    log = tmp_path / "log.jsonl"
    monkeypatch.setenv("PTBR_LOG", str(log))
    user = InformalUserSimulator(instructions="test", llm="dummy-model")
    replies = iter(SCRIPT)
    monkeypatch.setattr(
        user, "_generate_next_message",
        lambda message, state: UserMessage(role="user", content=next(replies)),
    )
    return user, log


def run_script(user):
    state = user.get_init_state()
    seen_by_agent = []
    for _ in SCRIPT:
        msg, state = user.generate_next_message(AssistantMessage(role="assistant", content="ok"), state)
        seen_by_agent.append(msg)
    return state, seen_by_agent


def test_simulator_keeps_original_agent_sees_perturbed(monkeypatch, tmp_path):
    user, log = make_user(monkeypatch, tmp_path, "full")
    state, seen = run_script(user)
    remembered = [m.content for m in state.messages if m.role == "user"]
    assert remembered == SCRIPT
    assert seen[0].content != SCRIPT[0]
    assert "EHGLP3" not in seen[0].content        # O7 hit the first mention
    assert "EHGLP3" in seen[1].content            # later mention left intact
    assert UserSimulator.is_stop(seen[2])         # stop token survives
    records = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
    assert [r["turn"] for r in records] == [0, 1, 2]
    assert records[0]["original"] == SCRIPT[0] and records[0]["perturbed"] == seen[0].content


def test_standard_condition_is_passthrough(monkeypatch, tmp_path):
    user, _ = make_user(monkeypatch, tmp_path, "standard")
    _, seen = run_script(user)
    assert [m.content for m in seen] == SCRIPT


def test_register_is_idempotent():
    assert register() == register() == "ptbr_informal_user"
