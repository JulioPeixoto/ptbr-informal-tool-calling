# DEPRECATED (pilot 1, 20/11/2026): asked the simulated customer to "write informally",
# which changes content as well as form, and ran the agent without the pt pack.
# Kept only as a record. Use experiments/run.py instead.

"""Register two conditions of the airline pt tasks and run the tau2 CLI on them.

Condition "formal":   the caller writes in polite, formal Brazilian Portuguese.
Condition "informal": the caller writes in informal texting Portuguese.

Only the caller's style instruction changes. Policy, tools, database and
success checks are the tau2 originals.

Usage (from the tau2-bench-ref folder, with OPENROUTER_API_KEY set):
    python run_register_conditions.py <formal|informal> <save_name> <num_tasks>
"""

import sys

from tau2.cli import main as tau2_main
from tau2.registry import registry as tau2_registry
from tau2.domains.airline.environment import get_tasks as airline_get_tasks
from tau2.domains.airline.environment import get_tasks_split as airline_get_tasks_split

CONDITIONS = {
    "formal": (
        "Write every message to the agent in polite, formal Brazilian Portuguese "
        "(use 'o senhor' / 'a senhora' or the full 'você', full sentences, correct accents)."
    ),
    "informal": (
        "Write every message to the agent in informal Brazilian Portuguese texting style: "
        "lowercase, no accents, abbreviations such as 'vc', 'tbm', 'pq', 'q', slang like "
        "'blz', amounts written as '1k' or '500 conto', relative dates such as 'semana q vem'."
    ),
}


def make_loader(style_instruction: str):
    def loader(task_split_name=None):
        tasks = airline_get_tasks(task_split_name or "base")
        for task in tasks:
            base = task.user_scenario.instructions
            task.user_scenario.instructions = f"{base}\n\nStyle: {style_instruction}"
        return tasks

    return loader


def main_entry():
    condition, save_name, num_tasks = sys.argv[1], sys.argv[2], sys.argv[3]
    if condition not in CONDITIONS:
        raise SystemExit(f"unknown condition: {condition}")

    task_set = f"airline_{condition}"
    tau2_registry.register_tasks(
        make_loader(CONDITIONS[condition]),
        task_set,
        get_task_splits=airline_get_tasks_split,
    )

    sys.argv = [
        "tau2",
        "run",
        "--domain", "airline",
        "--task-set-name", task_set,
        "--task-split-name", "base",
        "--agent-llm", "openrouter/openai/gpt-4.1-mini",
        "--user-llm", "openrouter/openai/gpt-4.1-mini",
        "--num-trials", "1",
        "--num-tasks", num_tasks,
        "--save-to", save_name,
    ]
    tau2_main()


if __name__ == "__main__":
    main_entry()
