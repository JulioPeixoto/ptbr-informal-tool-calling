# Pre-registration — main run v1 (20/11/2026)

Fixed in a git commit **before** any main-run data was collected. Anything not listed here is exploratory and will be labelled so in the paper.

## Design
- Domain: τ²-bench airline, Brazilian Portuguese pack, all 50 tasks.
- Agents: `z-ai/glm-5.3-flash` and `nvidia/nemotron-3-ultra-550b-a55b:free` (OpenRouter).
- User simulator (fixed): `deepseek/deepseek-v4-flash`. Communicate judge (fixed): `openai/gpt-5-mini`, reasoning effort low.
- Conditions: `standard`, `surface` (O1–O4), `inference` (O5–O7).
- Trials: k = 3 per task, condition and model (trial t uses tau2 `--seed 100+t` and perturbation seed t). If the budget or the free-model quota stops a model early, the analysis uses the completed trials, which are balanced across conditions by construction (trial-major order).
- Code version: the commit that contains this file. Operators, rates and protection rules are frozen.

## Hypotheses
These were informed by pilot 2 (one model, k=1), which is reported separately as a pilot.
- **H1 (surface):** for each agent, the paired difference in mean task success, surface − standard, is small: the 95% CI lies within ±10 pp.
- **H2 (inference):** inference − standard is negative for each agent.
- **H3 (identifier):** under O7, agents rarely act on the mistyped identifier: a write call with the wrong identifier occurs in < 5% of conversations; the number of customer turns increases relative to standard.

## Primary analysis
- Unit: task. Per task, success = mean reward over completed trials.
- Paired bootstrap over tasks (10,000 resamples), 95% percentile CI of the difference vs. standard.
- Two comparisons per agent (surface, inference) → 4 tests; Holm correction.

## Secondary analysis
- pass^k (all trials succeed) with the same paired bootstrap.
- O5 and O6: restricted to tasks where the operator fired at least once; reported with CIs, no correction, labelled low power.
- O7: share of conversations with the wrong identifier in any call / in a write call; mean customer turns per condition.
- Echo: share of later simulator turns that repeat a perturbed form.

## Exclusions
- Simulations that end in an infrastructure error (API failure after retries) are re-run once; if they fail again they are excluded and counted in the paper.

## Deviations (recorded after the pre-registration commit)
- **20/11/2026, ~20:00:** the Nemotron 3 Ultra (free) run was stopped by the author's decision after one chunk (standard, trial 0, 50 conversations). The free daily quota allowed only one chunk per day (~13 requests per conversation), so k=3 would have taken about 9 days. No Nemotron results were inspected. Consequence: the main analysis covers one agent (GLM 5.3 Flash); the 4 planned primary comparisons become 2, and Holm correction applies to those 2. The partial Nemotron chunk is kept on disk but excluded, since it has no paired conditions.
- **20/11/2026, ~22:00 (infrastructure only):** a chunk (inference, trial 1) stalled for ~80 min on API calls that never returned (litellm's default timeout is 6000 s). A 120 s per-request timeout was added to `run.py` (commit `61a185b`) and the driver resumed the chunk; conditions, models, seeds and analysis are unchanged.
- **21/11/2026 (exclusion rule applied, not a deviation):** 8 conversations of inference, trial 2 ended in `infrastructure_error` (DNS failure, ~13:18). They were re-run once with tau2 `--auto-resume` (same seeds) and all 8 completed, so no simulation is excluded.
- **21/11/2026 (operationalisation after data collection):** the echo measure was not specified beyond one sentence; `experiments/secondary.py` fixes it (forms written by O2–O7 searched as whole words in the simulator's unperturbed text of later turns of the same conversation). It is reported as defined after data collection.
