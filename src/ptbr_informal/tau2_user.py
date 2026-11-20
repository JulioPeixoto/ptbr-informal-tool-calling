"""tau2 user simulator that shows the agent a perturbed copy of each user turn.

The simulator keeps the ORIGINAL turn in its own history, so its behaviour is
not steered by the perturbation. The orchestrator receives the PERTURBED turn,
which is what the agent reads and what tau2 stores in the trajectory.

Configuration comes from environment variables, so the stock tau2 CLI can be used:
    PTBR_CONDITION  standard | surface | inference | full | O1..O7
    PTBR_SEED       integer seed (default 0)
    PTBR_REF_DATE   YYYY-MM-DD reference "today" for O6 (empty disables O6)
    PTBR_LOG        JSONL file that receives one record per user turn
"""

from __future__ import annotations

import json
import os
import threading
import uuid
from dataclasses import asdict
from datetime import date

from tau2.user.user_simulator import UserSimulator

from .operators import ConversationState, Perturber

_LOG_LOCK = threading.Lock()


def _perturber_from_env() -> Perturber:
    condition = os.environ.get("PTBR_CONDITION", "standard")
    seed = int(os.environ.get("PTBR_SEED", "0"))
    ref = os.environ.get("PTBR_REF_DATE") or None
    return Perturber.for_condition(
        condition, seed=seed, ref_date=date.fromisoformat(ref) if ref else None
    )


class InformalUserSimulator(UserSimulator):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._perturber = _perturber_from_env()
        self._condition = os.environ.get("PTBR_CONDITION", "standard")
        self._log_path = os.environ.get("PTBR_LOG")
        self._conversation_id = uuid.uuid4().hex
        self._conv_state = ConversationState()
        self._turn = 0

    def generate_next_message(self, message, state):
        original = self._generate_next_message(message, state)
        state.messages.append(original)  # the simulator remembers what it meant

        if original.content is None or original.is_tool_call():
            return original, state

        text, edits = self._perturber.perturb(
            original.content, turn=self._turn, state=self._conv_state
        )
        self._log(original.content, text, edits)
        self._turn += 1
        if text == original.content:
            return original, state
        return original.model_copy(update={"content": text}), state

    def _log(self, original: str, perturbed: str, edits) -> None:
        if not self._log_path:
            return
        record = {
            "conversation_id": self._conversation_id,
            "condition": self._condition,
            "seed": self._perturber.seed,
            "turn": self._turn,
            "original": original,
            "perturbed": perturbed,
            "edits": [asdict(e) for e in edits],
        }
        with _LOG_LOCK, open(self._log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")


def register() -> str:
    """Register the simulator under the name used with `tau2 run --user`."""
    from tau2.registry import registry

    name = "ptbr_informal_user"
    try:
        registry.register_user(InformalUserSimulator, name)
    except Exception as exc:  # already registered in this process
        if "already" not in str(exc).lower():
            raise
    return name
