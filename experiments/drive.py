"""Drive the main run in resumable chunks (one tau2 run = one model x condition x trial).

    python drive.py --model openrouter/z-ai/glm-5.3-flash --tag glm53flash --free no
    python drive.py --model openrouter/nvidia/nemotron-3-ultra-550b-a55b:free --tag nemotron3ultra --free yes

Run from the tau2-bench checkout with its virtualenv and OPENROUTER_API_KEY set.
Order is trial-major (t0: standard, surface, inference; t1: ...), so a partial run
stays balanced across conditions. A chunk is skipped when its results already
hold all tasks. The driver stops when the key's remaining budget falls below
--min-budget, and for free models waits for the daily quota to reset when fewer
than --free-reserve requests remain.
"""

import argparse
import datetime as dt
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
CONDITIONS = ["standard", "surface", "inference"]
SIMULATOR = "openrouter/deepseek/deepseek-v4-flash"
N_TASKS = 50


def key_info() -> dict:
    req = urllib.request.Request(
        "https://openrouter.ai/api/v1/key",
        headers={"Authorization": "Bearer " + os.environ["OPENROUTER_API_KEY"]},
    )
    return json.load(urllib.request.urlopen(req, timeout=30))["data"]


def log(msg: str, path: Path) -> None:
    line = f"{dt.datetime.now().isoformat(timespec='seconds')} {msg}"
    print(line, flush=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def done(save: str) -> bool:
    res = Path("data/simulations") / save / "results.json"
    if not res.exists():
        return False
    try:
        sims = json.loads(res.read_text(encoding="utf-8"))["simulations"]
    except Exception:
        return False
    return len(sims) >= N_TASKS


def wait_for_quota(reserve: int, logf: Path, exit_when_low: bool = False) -> bool:
    """Return True when enough free quota is available; False if the caller should exit."""
    while True:
        q = key_info().get("free_model_daily_requests") or {}
        remaining = q.get("remaining", 0)
        if remaining >= reserve:
            return True
        if exit_when_low:
            log(f"free quota low ({remaining} left); exiting until the next scheduled launch", logf)
            return False
        now = dt.datetime.now(dt.timezone.utc)
        reset = (now + dt.timedelta(days=1)).replace(hour=0, minute=10, second=0, microsecond=0)
        secs = (reset - now).total_seconds()
        log(f"free quota low ({remaining} left); waiting about {secs/3600:.1f} h until {reset.isoformat()}", logf)
        # Poll by wall clock in short steps: a single long sleep does not count time the PC
        # spends suspended on Windows, which made the driver miss a quota reset.
        while dt.datetime.now(dt.timezone.utc) < reset:
            time.sleep(300)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--tag", required=True)
    ap.add_argument("--free", choices=["yes", "no"], required=True)
    ap.add_argument("--trials", type=int, default=3)
    ap.add_argument("--trial-offset", type=int, default=0,
                    help="first trial index; seeds follow the index, so an offset gives fresh seeds")
    ap.add_argument("--conditions", nargs="+", default=CONDITIONS,
                    help="conditions to run, in this order within each trial")
    ap.add_argument("--concurrency", type=int, default=4)
    ap.add_argument("--min-budget", type=float, default=0.40)
    ap.add_argument("--free-reserve", type=int, default=450)  # ~50 conversations x ~9 requests
    ap.add_argument("--exit-when-quota-low", action="store_true",
                    help="exit instead of waiting for the daily reset (relaunch on a schedule)")
    a = ap.parse_args()

    runs = REPO / "runs" / "main" / a.tag
    runs.mkdir(parents=True, exist_ok=True)
    logf = runs / "driver.log"
    log(f"start model={a.model} trials={a.trials}", logf)

    for t in range(a.trial_offset, a.trial_offset + a.trials):
        for cond in a.conditions:
            save = f"main-{a.tag}-{cond}-t{t}"
            if done(save):
                log(f"skip {save} (complete)", logf)
                continue
            info = key_info()
            if info["limit_remaining"] is not None and info["limit_remaining"] < a.min_budget:
                log(f"STOP budget {info['limit_remaining']:.2f} < {a.min_budget}", logf)
                return
            if a.free == "yes" and not wait_for_quota(a.free_reserve, logf, a.exit_when_quota_low):
                return
            out = runs / f"{save}.out.txt"
            cmd = [
                sys.executable, str(REPO / "experiments" / "run.py"),
                "--condition", cond, "--seed", str(t),
                "--log", str(runs / f"{save}.jsonl"), "--",
                "--domain", "airline", "--language", "pt",
                "--agent-llm", a.model, "--user-llm", SIMULATOR,
                "--num-trials", "1", "--seed", str(100 + t),
                "--max-concurrency", str(a.concurrency),
                "--save-to", save, "--auto-resume",
            ]
            log(f"run {save}", logf)
            with out.open("w", encoding="utf-8") as f:
                rc = subprocess.call(cmd, stdout=f, stderr=subprocess.STDOUT)
            log(f"end {save} rc={rc} complete={done(save)} spent={key_info()['usage']:.3f}", logf)
    log("ALL DONE", logf)


if __name__ == "__main__":
    main()
