# Same Request, Different Register

Robustness of tool-calling agents to informal Brazilian Portuguese, measured on τ²-bench.

**Status:** method implemented and tested; main runs not started (budget pending). Private until the arXiv submission.

## Idea in one paragraph

A perturbation layer sits between τ²-bench's simulated customer and the agent. The simulator writes each turn and remembers it unchanged; the agent receives a copy rewritten in informal Brazilian Portuguese. Tasks, policies, tools, databases and success checks are identical across conditions, so any difference comes from form. Operators are split into **surface** (meaning preserved: orthography, abbreviations, markers, typos) and **inference** (meaning recoverable but must be resolved or confirmed: colloquial amounts, relative dates, a mistyped identifier on first mention).

## Layout

| Path | What it is |
|---|---|
| `src/ptbr_informal/operators.py` | Operators O1–O7, protection of identifiers and control tokens, seeding, edit log |
| `src/ptbr_informal/tau2_user.py` | τ² user simulator wrapper (simulator keeps original, agent sees perturbed) |
| `experiments/run.py` | Runs one condition through the stock `tau2 run` CLI |
| `experiments/metrics.py` | Per-simulation metrics: reward, wrong-identifier actions, unexpected writes |
| `experiments/analysis.py` | Paired bootstrap vs. `standard`, pass^k, Holm correction |
| `tests/` | 341 tests (operators, τ² integration offline, statistics) |
| `docs/plan.md` | End-to-end plan, budget, timeline, decisions log |
| `docs/writing-guide.md` | Academic writing guide used for the paper |
| `paper/` | ACL-format draft (also on Overleaf) |
| `experiments/legacy/` | Deprecated pilot 1 (flawed design, kept as a record) |

## Running

From a τ²-bench checkout with its virtualenv and `OPENROUTER_API_KEY` set:

```bash
python <repo>/experiments/run.py --condition surface --seed 0 --log runs/surface.jsonl -- \
  --domain airline --language pt \
  --agent-llm openrouter/openai/gpt-4.1-mini --user-llm openrouter/openai/gpt-4.1-mini \
  --num-trials 4 --save-to surface-gpt41mini
python <repo>/experiments/metrics.py --results <tau2>/data/simulations/surface-gpt41mini/results.json \
  --log runs/surface.jsonl --model gpt-4.1-mini --condition surface --out runs/surface.csv
python <repo>/experiments/analysis.py runs/*.csv --out runs/summary.csv
```

Conditions: `standard`, `surface`, `inference`, `full`, or a single operator `O1`…`O7`.

## Tests

```bash
<tau2>/.venv/Scripts/python.exe -m pytest tests -q -p no:anyio
```
