"""Offline analyses requested in review round 3 (no API calls except a price lookup).

    python extras.py --sims <tau2>/data/simulations --logs runs/main \
        --db <tau2>/data/tau2/multilingual/pt/regional/airline.json --out results/run2_extras.json

1. Unexpected writes per conversation, split into accepted and rejected (tool error),
   paired bootstrap of condition - standard per agent, plus a post-hoc pooled estimate.
2. pass^3 transitions: tasks solved 3/3 in standard that drop to <=2/3, and the reverse.
3. Failure causes in the standard condition.
4. O7 collisions: does a mistyped identifier ever equal another existing identifier?
5. Cost per conversation at list prices (agent + simulator; judge excluded; caching ignored).
"""

import argparse
import json
import random
import sys
import urllib.request
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from statistics import mean

sys.path.insert(0, str(Path(__file__).resolve().parent))
from analysis import bootstrap_diff  # noqa: E402

AGENTS = {
    "glm53flash": "z-ai/glm-5.3-flash",
    "qwen37flash": "qwen/qwen3.7-flash",
    "gpt5nano": "openai/gpt-5-nano",
    "nemotron3ultra4": "nvidia/nemotron-3-ultra-550b-a55b:free",
}
SIMULATOR = "deepseek/deepseek-v4-flash"
CONDITIONS = ["standard", "surface", "inference"]
TRIALS = range(3)


def load(sims: Path, tag: str, cond: str):
    out = []
    for t in TRIALS:
        p = sims / f"main-{tag}-{cond}-t{t}" / "results.json"
        if p.exists():
            out.extend(json.loads(p.read_text(encoding="utf-8"))["simulations"])
    return out


def args_equal(a, b):
    return json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def write_tools_of(sims_by_key):
    return {
        c["action"]["name"]
        for sims in sims_by_key.values() for s in sims
        for c in (s.get("reward_info") or {}).get("action_checks") or []
        if c.get("tool_type") == "write"
    }


def unexpected_writes(sim, write_tools):
    expected = [c["action"] for c in (sim.get("reward_info") or {}).get("action_checks") or []]
    responses = {m.get("id"): m for m in sim["messages"] if m["role"] == "tool"}
    acc = rej = 0
    for m in sim["messages"]:
        if m["role"] != "assistant":
            continue
        for tc in m.get("tool_calls") or []:
            if tc["name"] not in write_tools:
                continue
            if any(tc["name"] == a["name"] and args_equal(tc["arguments"], a["arguments"]) for a in expected):
                continue
            r = responses.get(tc.get("id")) or {}
            failed = bool(r.get("error")) or (r.get("content") or "").startswith("Error")
            rej += failed
            acc += not failed
    return acc, rej


def per_task(sims, fn):
    by = defaultdict(list)
    for s in sims:
        by[s["task_id"]].append(fn(s))
    return by


def success(s):
    return float((s.get("reward_info") or {}).get("reward") or 0) >= 1.0


def failure_cause(s):
    ri = s.get("reward_info") or {}
    if s.get("termination_reason") not in ("user_stop", "agent_stop"):
        return "step or error limit reached"
    if not (ri.get("db_check") or {}).get("db_match", False):
        return "wrong final database state"
    if any(not c.get("met", True) for c in ri.get("communicate_checks") or []):
        return "required information not communicated"
    return "other"


def prices():
    try:
        data = json.load(urllib.request.urlopen("https://openrouter.ai/api/v1/models", timeout=30))["data"]
    except Exception:
        return {}
    out = {}
    for m in data:
        p = m.get("pricing") or {}
        out[m["id"]] = (float(p.get("prompt", 0)), float(p.get("completion", 0)))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sims", required=True, type=Path)
    ap.add_argument("--logs", required=True, type=Path)
    ap.add_argument("--db", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--n-boot", type=int, default=10_000)
    a = ap.parse_args()

    data = {(t, c): load(a.sims, t, c) for t in AGENTS for c in CONDITIONS}
    wtools = write_tools_of(data)
    res = {"generated": str(date.today()), "write_tools": sorted(wtools)}

    # 1. unexpected writes
    uw = {}
    pooled = defaultdict(lambda: defaultdict(list))  # cond -> kind -> list of per-task diffs over agents
    for tag in AGENTS:
        uw[tag] = {}
        std = per_task(data[(tag, "standard")], lambda s: unexpected_writes(s, wtools))
        for cond in CONDITIONS:
            pt = per_task(data[(tag, cond)], lambda s: unexpected_writes(s, wtools))
            n_conv = len(data[(tag, cond)])
            entry = {"conversations": n_conv}
            for k, idx in (("accepted", 0), ("rejected", 1)):
                entry[f"{k}_per_conv"] = round(sum(v[idx] for vs in pt.values() for v in vs) / max(n_conv, 1), 3)
            if cond != "standard":
                common = sorted(set(pt) & set(std))
                for k, idx in (("accepted", 0), ("rejected", 1)):
                    x = [mean(v[idx] for v in pt[t]) for t in common]
                    y = [mean(v[idx] for v in std[t]) for t in common]
                    d, lo, hi, p = bootstrap_diff(x, y, a.n_boot)
                    entry[f"{k}_diff"] = [round(d, 3), round(lo, 3), round(hi, 3), round(p, 4)]
                    for t, xi, yi in zip(common, x, y):
                        pooled[cond][k].append((t, tag, xi - yi))
            uw[tag][cond] = entry
    res["unexpected_writes"] = uw
    # post-hoc pooled: per task, mean over agents of the per-task difference
    pool = {}
    for cond, kinds in pooled.items():
        pool[cond] = {}
        for k, rows in kinds.items():
            by_task = defaultdict(list)
            for t, _, dlt in rows:
                by_task[t].append(dlt)
            diffs = [mean(v) for v in by_task.values()]
            d, lo, hi, p = bootstrap_diff(diffs, [0.0] * len(diffs), a.n_boot)
            pool[cond][k] = [round(d, 3), round(lo, 3), round(hi, 3), round(p, 4), len(diffs)]
    res["unexpected_writes_pooled_posthoc"] = pool

    # 2. pass^3 transitions
    tr = {}
    for tag in AGENTS:
        std = per_task(data[(tag, "standard")], success)
        tr[tag] = {}
        for cond in ("surface", "inference"):
            pt = per_task(data[(tag, cond)], success)
            common = [t for t in std if t in pt and len(std[t]) == 3 and len(pt[t]) == 3]
            down = sum(1 for t in common if all(std[t]) and not all(pt[t]))
            up = sum(1 for t in common if not all(std[t]) and all(pt[t]))
            tr[tag][cond] = {"tasks": len(common), "3of3_to_le2": down, "le2_to_3of3": up,
                             "net": up - down}
    res["pass3_transitions"] = tr

    # 3. failure causes, standard condition
    fc = {}
    for tag in AGENTS:
        sims = data[(tag, "standard")]
        fails = [s for s in sims if not success(s)]
        fc[tag] = {"conversations": len(sims), "failures": len(fails),
                   "causes": dict(Counter(failure_cause(s) for s in fails)),
                   "terminations_all": dict(Counter(s.get("termination_reason") for s in sims))}
    res["failure_causes_standard"] = fc

    # 4. O7 collisions
    db = json.loads(a.db.read_text(encoding="utf-8"))["database"]
    ids = set(db["users"]) | set(db["reservations"]) | set(db["flights"])
    o7 = []
    for tag in AGENTS:
        for p in sorted(a.logs.glob(f"{tag}/main-{tag}-inference-t*.jsonl")):
            for line in p.read_text(encoding="utf-8").splitlines():
                for e in json.loads(line)["edits"]:
                    if e["op"] == "O7":
                        o7.append((tag, e["before"], e["after"]))
    res["o7_collisions"] = {"edits": len(o7),
                            "after_is_existing_id": sum(1 for _, _, aft in o7 if aft in ids),
                            "db_ids_checked": len(ids)}

    # 5. cost per conversation at list prices
    pr = prices()
    cost = {}
    for tag, model in AGENTS.items():
        sims = [s for c in CONDITIONS for s in data[(tag, c)]]
        ain = aout = uin = uout = 0
        for s in sims:
            for m in s["messages"]:
                u = m.get("usage") or {}
                if m["role"] == "assistant":
                    ain += u.get("prompt_tokens") or 0
                    aout += u.get("completion_tokens") or 0
                elif m["role"] == "user":
                    uin += u.get("prompt_tokens") or 0
                    uout += u.get("completion_tokens") or 0
        n = max(len(sims), 1)
        if model in pr and SIMULATOR in pr:
            ag = (ain * pr[model][0] + aout * pr[model][1]) / n
            us = (uin * pr[SIMULATOR][0] + uout * pr[SIMULATOR][1]) / n
            cost[tag] = {"agent_usd_per_conv": round(ag, 5), "simulator_usd_per_conv": round(us, 5),
                         "agent_price_in_out_per_M": [round(pr[model][0] * 1e6, 3), round(pr[model][1] * 1e6, 3)],
                         "conversations": n}
    res["list_price_cost"] = cost
    res["list_price_note"] = "OpenRouter list prices on the generation date; caching discounts ignored; judge excluded."

    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(res, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    random.seed(0)
    main()
