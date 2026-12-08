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

## Run 2 — fixed 22/11/2026, before any run-2 data was collected
Motivation: review rounds 1–2 asked for more agents (STIL papers use 2–4 models) and a positive control showing the layer can detect an effect. The paper now frames all agents as low-cost models.

### Design
- **Agents added:** `qwen/qwen3.7-flash` and `openai/gpt-5-nano`, same domain (airline pt, 50 tasks), same simulator (`deepseek/deepseek-v4-flash`), judge, seeds and conditions (standard, surface, inference), k = 3.
- **Positive control:** condition `surface_heavy` (O1–O4 at maximum intensity: orthography, abbreviation and marker steps always on, markers 0.9, typo rate 0.15 per word; commit 84a0c2e) for `z-ai/glm-5.3-flash`, k = 3, compared with that agent's existing standard chunks (same seeds).
- **Smoke test (not analysed for effects):** 2 standard-condition tasks per candidate. `meta-llama/llama-3.1-8b-instruct` solved 0/2 and is excluded because a near-zero baseline leaves no room to measure a drop.

### Hypotheses
- H1–H3 as above, tested separately for each new agent.
- **H4 (sensitivity):** `surface_heavy` reduces GLM 5.3 Flash task success relative to standard (paired difference < 0). If the 95% CI includes 0, we report that the layer did not detect an effect even at maximum surface intensity.

### Analysis
- Same paired bootstrap per agent. Holm correction across all primary comparisons of the paper: 2 per agent × 3 agents + H4 = 7.
- If the budget stops a run early, completed trials are analysed (trial-major order keeps them balanced).

## Run 2 addendum — fixed 22/11/2026, before any dropout data
- **Sanity control `dropout` (operator D1):** deletes each unprotected word with probability 0.3 (identifiers, numbers and control tokens survive). Unlike O1–O7 it does not preserve meaning; its only purpose is to show that the pipeline can register a drop. Run for `z-ai/glm-5.3-flash`, k = 3, against that agent's existing standard chunks, **only if** budget remains after the two new agents (the driver stops below US$0.40).
- **H5 (pipeline sensitivity):** `dropout` reduces GLM 5.3 Flash task success relative to standard. If it does not, the null results above cannot be read as robustness.
- Holm correction now covers H1–H5 primary comparisons that were actually run.
- `openai/gpt-6-luna` was considered; its 2-task smoke test was stopped by the author before completion and not inspected; it is not part of the study.
- Motivation: H4 (`surface_heavy`) showed no drop (0.0 pp), so a condition that should certainly hurt is needed to separate robustness from insensitivity.

## Run 3 — fixed 23/11/2026, before any run-3 data (remaining budget ~US$1)
- **Run-to-run noise:** `qwen/qwen3.7-flash`, condition `standard_rerun` (no perturbation, identical to standard) with fresh seeds (trial index 3: simulator seed 103, perturbation seed 3), k = 1, 50 tasks. Reported as the paired difference from that agent's standard mean over trials 0–2, i.e. how much a fresh standard run moves on its own. With k = 1 it measures noise of mean success only, not of pass^3.
- **H5 (pipeline sensitivity), reduced:** `dropout` for `z-ai/glm-5.3-flash`, k = 1 (trial 0, same seeds as standard trial 0) instead of k = 3, because of budget.
- Order: both run in parallel; the driver stops a model before a chunk if the key has less than US$0.40, so either run may not happen. Whatever does not run is reported as not run.
- Both are secondary to H1–H4 and are not added to the Holm family of primary comparisons.

## Run 4 — fourth agent, fixed 23/11/2026 before any run-4 data
Decided by the author **after the results of the other three agents were known**.
- **Agent:** `nvidia/nemotron-3-ultra-550b-a55b:free` (OpenRouter free tier; NVIDIA family). Zero price for the agent; simulator and judge are paid as before.
- **Design:** identical to Run 2: airline pt, 50 tasks; conditions standard, surface, inference; simulator `deepseek/deepseek-v4-flash`; judge `openai/gpt-5-mini` (low reasoning effort); trial t uses simulator seed 100+t and perturbation seed t; trial-major order.
- **Old chunk excluded:** the 50 standard conversations of this model from Run 1 (stopped, never analysed) stay excluded; all Run-4 conversations are new (tag `nemotron3ultra4`).
- **Smoke test (not analysed for effects):** 3 standard tasks, 3/3 solved, 9.3 agent requests per conversation on average (6–13); 0 rate-limit errors.
- **Staging:** k = 1 first (150 conversations). If k = 1 shows no systematic tool failure (no condition with more than 10% of conversations ending at the step or error limit), extend to k = 3 with the same seeds. Free-tier limits (1,000 requests per day for the account, 20 per minute) are respected by waiting for the daily reset; the driver needs about 520 free requests per 50-conversation chunk.
- **Errors:** infrastructure errors (HTTP 429, timeouts, DNS) are re-run once; step-limit and too-many-errors endings count as failures, as for GPT-5 nano. Every deviation is logged here.
- **Hypotheses and analysis:** H1–H3 for this agent. Holm correction now covers all primary comparisons of the paper: 7 current + 2 for this agent = 9 (H5 and the noise rerun stay secondary). Secondary analyses as for the other agents: pass^3, O5/O6 subsets, O7, echo, unexpected writes (accepted vs rejected).
- **Reporting:** the paper names the exact model ID and the run dates, and states that free endpoints can change or disappear.
- **Deviation (27/11/2026, infrastructure only):** after the surface chunk (24/11), the driver's single long sleep did not count suspended time, so it missed the next quota reset; the PC then restarted (27/11 17:39), ending the process. The wait was changed to poll the wall clock (commit below) and the run resumed from the completed chunks; conditions, seeds and analysis are unchanged.
- **Deviation (03/12/2026, infrastructure only):** from 29/11 (surface, trial 1, at 46 of 50 conversations) to 03/12 the project's Python was blocked by Windows Smart App Control, so the daily relaunch failed. Once Python ran again, the run resumed the unfinished chunk with tau2 auto-resume (same seeds); conditions and analysis are unchanged.
- **Deviation (07/12/2026, infrastructure only):** Windows Smart App Control blocked the project's Python again from 04/12 to 07/12, after 7 of 9 chunks; the author then turned it off and the run resumed (surface, trial 2). Conditions, seeds and analysis are unchanged.
- **Exclusion rule applied (07/12/2026, Brasília time):** 8 Nemotron conversations ended in `infrastructure_error` (1 in inference t1, 7 in surface t2). Following the plan, they were removed from the results and re-run once with tau2 `--auto-resume` and the same seeds; all 8 completed (backups kept as `results.before_infra_rerun.json`), so no conversation is excluded. k = 1 had 0% step- or error-limit endings in every condition, so the run was extended to k = 3 as planned.
