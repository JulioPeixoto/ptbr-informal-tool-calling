"""Paired comparisons of each condition against `standard`, per model.

    python analysis.py runs/*.csv --out runs/summary.csv

For every (model, condition != standard):
  - tasks present in both conditions are paired;
  - per-task success = mean reward over trials; pass^k = all trials succeed;
  - difference (condition - standard) with a paired bootstrap 95% CI over tasks
    (10,000 resamples, same task indices for both conditions);
  - two-sided bootstrap p-value, Holm-corrected across all comparisons.
Optional --eligible-op restricts the comparison to tasks where that operator
fired at least once (e.g. O7), because inference operators only apply to some tasks.
"""

import argparse
import csv
import random
from collections import defaultdict
from pathlib import Path
from statistics import mean


def read_rows(paths):
    rows = []
    for p in paths:
        with open(p, encoding="utf-8") as f:
            rows.extend(csv.DictReader(f))
    return rows


def per_task(rows, eligible_op=None):
    """(model, condition) -> task_id -> list of rewards."""
    out = defaultdict(lambda: defaultdict(list))
    eligible = defaultdict(set)
    for r in rows:
        if eligible_op and eligible_op in (r.get("ops_applied") or "").split(";"):
            eligible[r["model"]].add(r["task_id"])
    for r in rows:
        if r["reward"] in ("", None):
            continue
        out[(r["model"], r["condition"])][r["task_id"]].append(float(r["reward"]))
    return out, eligible


def bootstrap_diff(a, b, n_boot=10_000, seed=0):
    """a, b: per-task scores (same order). Returns diff, lo, hi, p."""
    rng = random.Random(seed)
    n = len(a)
    diffs = [x - y for x, y in zip(a, b)]
    point = mean(diffs)
    boots = []
    for _ in range(n_boot):
        idx = [rng.randrange(n) for _ in range(n)]
        boots.append(mean(diffs[i] for i in idx))
    boots.sort()
    lo, hi = boots[int(0.025 * n_boot)], boots[int(0.975 * n_boot) - 1]
    centered = [x - point for x in boots]  # null-centred for the p-value
    p = mean(1.0 if abs(c) >= abs(point) else 0.0 for c in centered)
    return point, lo, hi, max(p, 1 / n_boot)


def holm(pvals):
    order = sorted(range(len(pvals)), key=lambda i: pvals[i])
    adj = [0.0] * len(pvals)
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (len(pvals) - rank) * pvals[i]))
        adj[i] = running
    return adj


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csvs", nargs="+")
    ap.add_argument("--out", required=True)
    ap.add_argument("--eligible-op", default=None)
    ap.add_argument("--n-boot", type=int, default=10_000)
    a = ap.parse_args()

    table, eligible = per_task(read_rows(a.csvs), a.eligible_op)
    results = []
    for (model, cond), tasks in sorted(table.items()):
        if cond == "standard" or (model, "standard") not in table:
            continue
        base = table[(model, "standard")]
        common = sorted(set(tasks) & set(base))
        if a.eligible_op:
            common = [t for t in common if t in eligible[model]]
        if len(common) < 2:
            continue
        x = [mean(tasks[t]) for t in common]
        y = [mean(base[t]) for t in common]
        xk = [float(all(v >= 1.0 for v in tasks[t])) for t in common]
        yk = [float(all(v >= 1.0 for v in base[t])) for t in common]
        d, lo, hi, p = bootstrap_diff(x, y, a.n_boot)
        dk, lok, hik, pk = bootstrap_diff(xk, yk, a.n_boot, seed=1)
        results.append({
            "model": model, "condition": cond, "eligible_op": a.eligible_op or "",
            "n_tasks": len(common),
            "success_standard": round(mean(y), 4), "success_condition": round(mean(x), 4),
            "diff": round(d, 4), "ci_low": round(lo, 4), "ci_high": round(hi, 4), "p": p,
            "passk_standard": round(mean(yk), 4), "passk_condition": round(mean(xk), 4),
            "passk_diff": round(dk, 4), "passk_ci_low": round(lok, 4), "passk_ci_high": round(hik, 4),
            "passk_p": pk,
        })
    for key in ("p", "passk_p"):
        for r, adj in zip(results, holm([r[key] for r in results])):
            r[key + "_holm"] = round(adj, 4)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        if results:
            w = csv.DictWriter(f, fieldnames=list(results[0]))
            w.writeheader()
            w.writerows(results)
    for r in results:
        print(f"{r['model']:28s} {r['condition']:10s} n={r['n_tasks']:3d} "
              f"diff={r['diff']:+.3f} [{r['ci_low']:+.3f}, {r['ci_high']:+.3f}] p_holm={r['p_holm']}")


if __name__ == "__main__":
    main()
