"""Secondary metrics of the main run: O7 identifier handling, customer turns, echo.

    python secondary.py --runs runs/main/glm53flash --tag glm53flash --out runs/main/secondary.json

O7 (pre-registered): share of O7 conversations where the agent used the wrong
identifier in any call / in a write call; mean customer turns per condition, and
a paired comparison of customer turns (O7 conversation vs. the standard
conversation of the same task and trial), bootstrap over tasks.

Echo (pre-registered as "share of later simulator turns that repeat a perturbed
form"; operationalisation fixed here, after data collection):
  for every conversation, the forms an operator wrote into turn i (edit "after")
  are searched (case-insensitive, whole word) in the simulator's *original*
  (unperturbed) text of turns j > i. A later turn echoes if it contains at least
  one such form that was not already in the original text of the turn where it
  was introduced. Reported per operator. O1 (whole-sentence rewrite) is skipped.
  For O2/O3, whose forms also occur in natural informal Portuguese, the same
  forms are counted in standard-condition simulator turns as a baseline.
"""

import argparse
import csv
import json
import random
import re
from collections import defaultdict
from pathlib import Path
from statistics import mean

CONDS = ["standard", "surface", "inference"]


def has_word(form: str, text: str) -> bool:
    return re.search(r"(?<!\w)" + re.escape(form.lower()) + r"(?!\w)", text.lower()) is not None


def load_log(path: Path) -> dict[str, list[dict]]:
    out = defaultdict(list)
    for line in path.read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        out[r["conversation_id"]].append(r)
    return {k: sorted(v, key=lambda r: r["turn"]) for k, v in out.items()}


def echo_stats(convs: dict[str, list[dict]]):
    """op -> [later turns at risk, later turns echoing]."""
    stats = defaultdict(lambda: [0, 0])
    for recs in convs.values():
        intro = defaultdict(list)  # op -> [(turn_idx, form)]
        for i, r in enumerate(recs):
            for e in r["edits"]:
                form = (e.get("after") or "").strip(" ?.,!")
                if e["op"] == "O1" or len(form) < 2 or has_word(form, r["original"]):
                    continue
                intro[e["op"]].append((i, form))
        for op, items in intro.items():
            first = min(i for i, _ in items)
            for j in range(first + 1, len(recs)):
                forms = {f for i, f in items if i < j}
                stats[op][0] += 1
                if any(has_word(f, recs[j]["original"]) for f in forms):
                    stats[op][1] += 1
    return stats


def baseline_rate(convs: dict[str, list[dict]], forms: set[str]) -> float:
    turns = [r for recs in convs.values() for r in recs[1:]]
    return mean(1.0 if any(has_word(f, r["original"]) for f in forms) else 0.0 for r in turns)


def bootstrap(diffs, n_boot=10_000, seed=0):
    rng = random.Random(seed)
    n = len(diffs)
    boots = sorted(mean(diffs[rng.randrange(n)] for _ in range(n)) for _ in range(n_boot))
    return mean(diffs), boots[int(0.025 * n_boot)], boots[int(0.975 * n_boot) - 1]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", required=True, type=Path)
    ap.add_argument("--tag", required=True)
    ap.add_argument("--sims", required=True, type=Path, help="tau2 data/simulations dir")
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args()

    rows = []
    for f in sorted(a.runs.glob("*-t*.csv")):
        with f.open(encoding="utf-8") as fh:
            rows.extend(csv.DictReader(fh))
    res: dict = {}

    res["mean_customer_turns"] = {
        c: mean(int(r["n_user_turns"]) for r in rows if r["condition"] == c) for c in CONDS
    }
    o7 = [r for r in rows if r["condition"] == "inference" and r["o7_applied"] == "True"]
    res["o7_conversations"] = len(o7)
    res["o7_tasks"] = len({r["task_id"] for r in o7})
    res["o7_wrong_id_any_call"] = mean(r["o7_wrong_id_any_call"] == "True" for r in o7)
    res["o7_wrong_id_write"] = mean(r["o7_wrong_id_write"] == "True" for r in o7)
    res["o7_wrong_id_write_n"] = sum(r["o7_wrong_id_write"] == "True" for r in o7)
    res["o7_success"] = mean(float(r["reward"]) for r in o7)

    std = {(r["task_id"], r["trial"]): r for r in rows if r["condition"] == "standard"}
    per_task = defaultdict(list)
    succ_task = defaultdict(list)
    for r in o7:
        s = std.get((r["task_id"], r["trial"]))
        if s:
            per_task[r["task_id"]].append(int(r["n_user_turns"]) - int(s["n_user_turns"]))
            succ_task[r["task_id"]].append(float(r["reward"]) - float(s["reward"]))
    d, lo, hi = bootstrap([mean(v) for v in per_task.values()])
    res["o7_customer_turns_diff_vs_standard"] = {"diff": d, "ci_low": lo, "ci_high": hi,
                                                 "n_tasks": len(per_task)}
    d, lo, hi = bootstrap([mean(v) for v in succ_task.values()])
    res["o7_success_diff_vs_standard"] = {"diff": d, "ci_low": lo, "ci_high": hi,
                                          "n_tasks": len(succ_task)}

    # Only conversations linked to a saved simulation (drops abandoned attempts).
    from metrics import match_conversation

    logs = {c: {} for c in CONDS}
    for c in CONDS:
        for f in sorted(a.runs.glob(f"main-{a.tag}-{c}-t[0-9].jsonl")):
            by_conv = load_log(f)
            sims = json.loads((a.sims / f.stem / "results.json").read_text(encoding="utf-8"))
            for sim in sims["simulations"]:
                recs = match_conversation(sim, by_conv)
                if recs:
                    logs[c][recs[0]["conversation_id"]] = sorted(recs, key=lambda r: r["turn"])
    res["echo_conversations"] = {c: len(v) for c, v in logs.items()}
    echo = {}
    for c in ["surface", "inference"]:
        for op, (n, k) in sorted(echo_stats(logs[c]).items()):
            echo[f"{c}:{op}"] = {"later_turns": n, "echo_turns": k, "rate": k / n if n else None}
    for op in ["O2", "O3"]:
        forms = {(e.get("after") or "").strip(" ?.,!") for recs in logs["surface"].values()
                 for r in recs for e in r["edits"] if e["op"] == op}
        forms = {f for f in forms if len(f) >= 2}
        echo[f"standard_baseline:{op}"] = {"rate": baseline_rate(logs["standard"], forms),
                                           "n_forms": len(forms)}
    res["echo"] = echo

    a.out.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(res, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
