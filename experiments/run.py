"""Run one tau2 condition with the perturbed user simulator.

Run from the tau2-bench checkout with its virtualenv:

    python <repo>/experiments/run.py --condition surface --seed 0 \
        --log runs/surface.jsonl -- \
        --domain airline --language pt \
        --agent-llm openrouter/openai/gpt-4.1-mini \
        --user-llm openrouter/openai/gpt-4.1-mini \
        --num-trials 4 --save-to surface-gpt41mini

Everything after `--` is passed to `tau2 run` unchanged.
"""

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ptbr_informal.operators import CONDITIONS  # noqa: E402
from ptbr_informal.tau2_user import register  # noqa: E402

# "Today" in each tau2 domain policy; used by O6 (relative dates).
REF_DATES = {"airline": "2024-05-15", "retail": "", "telecom": "2025-02-25"}

COMMUNICATE_JUDGE = (
    '{"model": "openrouter/openai/gpt-5-mini", "model_args": {"reasoning_effort": "low"}}'
)


def main() -> None:
    if "--" not in sys.argv:
        raise SystemExit("usage: run.py --condition C [--seed S] [--log F] -- <tau2 run args>")
    split = sys.argv.index("--")
    ours, tau2_args = sys.argv[1:split], sys.argv[split + 1:]

    parser = argparse.ArgumentParser()
    parser.add_argument("--condition", required=True, choices=sorted(CONDITIONS))
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--log", required=True)
    args = parser.parse_args(ours)

    domain = tau2_args[tau2_args.index("--domain") + 1] if "--domain" in tau2_args else "airline"
    os.environ["PTBR_CONDITION"] = args.condition
    os.environ["PTBR_SEED"] = str(args.seed)
    os.environ["PTBR_REF_DATE"] = REF_DATES.get(domain, "")
    os.environ["PTBR_LOG"] = str(Path(args.log).resolve())
    Path(args.log).parent.mkdir(parents=True, exist_ok=True)

    user_name = register()
    from tau2.cli import main as tau2_main

    # litellm's default request timeout is 6000 s; a hung connection stalled a
    # whole chunk for over an hour. Fail fast and let tau2's retries take over.
    import litellm

    litellm.request_timeout = 120

    # The communicate-info judge defaults to gpt-5.5 on the OpenAI API. Pin it to
    # one OpenRouter model for every condition unless the caller overrides it.
    if "--communicate-judge" not in tau2_args and "--communicate-scorer" not in tau2_args:
        tau2_args += ["--communicate-judge", COMMUNICATE_JUDGE]

    sys.argv = ["tau2", "run", "--user", user_name, *tau2_args]
    tau2_main()


if __name__ == "__main__":
    main()
