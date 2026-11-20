"""Per-simulation metrics from a tau2 results.json plus the perturbation log.

    python metrics.py --results <tau2 results.json> --log <run.jsonl> \
        --model gpt-4.1-mini --condition surface --out runs/surface.csv

Columns
    reward, db_match           tau2 outcome
    write_recall               share of expected write actions the agent made
    unexpected_writes          agent write calls not matching any expected action
    o7_applied                 an identifier was corrupted in this conversation
    o7_wrong_id_any_call       the agent used the corrupted identifier in any tool call
    o7_wrong_id_write          ... in a write call (acting on a wrong record)
    n_user_turns, agent_cost, user_cost, termination
"""

import argparse
import csv
import json
from pathlib import Path


def load_log(path: Path) -> dict[str, list[dict]]:
    by_conv: dict[str, list[dict]] = {}
    if path and path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            rec = json.loads(line)
            by_conv.setdefault(rec["conversation_id"], []).append(rec)
    return by_conv


def match_conversation(sim: dict, by_conv: dict[str, list[dict]]) -> list[dict]:
    """Link a trajectory to its log records via the exact perturbed user turns."""
    user_turns = [m["content"] for m in sim["messages"] if m["role"] == "user" and m.get("content")]
    if not user_turns:
        return []
    for records in by_conv.values():
        texts = [r["perturbed"] for r in sorted(records, key=lambda r: r["turn"])]
        if texts[: len(user_turns)] == user_turns or texts == user_turns[: len(texts)]:
            return records
    return []


def args_equal(a: dict, b: dict) -> bool:
    return json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def sim_metrics(sim: dict, write_tools: set[str], records: list[dict]) -> dict:
    ri = sim.get("reward_info") or {}
    checks = ri.get("action_checks") or []
    expected_writes = [c for c in checks if c.get("tool_type") == "write"]
    agent_calls = [
        tc for m in sim["messages"] if m["role"] == "assistant" and m.get("tool_calls")
        for tc in m["tool_calls"]
    ]
    expected_actions = [c["action"] for c in checks]
    unexpected_writes = sum(
        1 for tc in agent_calls
        if tc["name"] in write_tools and not any(
            tc["name"] == a["name"] and args_equal(tc["arguments"], a["arguments"])
            for a in expected_actions
        )
    )
    wrong_ids = {e["after"] for r in records for e in r["edits"] if e["op"] == "O7"}
    def uses_wrong(tc):
        blob = json.dumps(tc["arguments"], ensure_ascii=False)
        return any(w in blob for w in wrong_ids)

    return {
        "task_id": sim["task_id"],
        "trial": sim["trial"],
        "reward": ri.get("reward"),
        "db_match": (ri.get("db_check") or {}).get("db_match"),
        "write_recall": (
            sum(c["action_match"] for c in expected_writes) / len(expected_writes)
            if expected_writes else None
        ),
        "unexpected_writes": unexpected_writes,
        "o7_applied": bool(wrong_ids),
        "o7_wrong_id_any_call": any(uses_wrong(tc) for tc in agent_calls) if wrong_ids else None,
        "o7_wrong_id_write": (
            any(uses_wrong(tc) for tc in agent_calls if tc["name"] in write_tools)
            if wrong_ids else None
        ),
        "ops_applied": ";".join(sorted({e["op"] for r in records for e in r["edits"]})),
        "log_linked": bool(records),
        "n_user_turns": sum(1 for m in sim["messages"] if m["role"] == "user"),
        "agent_cost": sim.get("agent_cost"),
        "user_cost": sim.get("user_cost"),
        "termination": sim.get("termination_reason"),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True, type=Path)
    ap.add_argument("--log", type=Path)
    ap.add_argument("--model", required=True)
    ap.add_argument("--condition", required=True)
    ap.add_argument("--domain", default="")
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args()

    data = json.loads(a.results.read_text(encoding="utf-8"))
    write_tools = {
        c["action"]["name"]
        for s in data["simulations"] for c in (s.get("reward_info") or {}).get("action_checks") or []
        if c.get("tool_type") == "write"
    }
    by_conv = load_log(a.log) if a.log else {}
    rows = []
    for sim in data["simulations"]:
        records = match_conversation(sim, by_conv)
        rows.append({"model": a.model, "condition": a.condition, "domain": a.domain,
                     **sim_metrics(sim, write_tools, records)})
    a.out.parent.mkdir(parents=True, exist_ok=True)
    with a.out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    linked = sum(r["log_linked"] for r in rows)
    print(f"{len(rows)} simulations, {linked} linked to the perturbation log -> {a.out}")


if __name__ == "__main__":
    main()
