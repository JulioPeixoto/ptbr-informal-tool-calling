# Informal-Register Robustness of Tool-Calling Agents in Brazilian Portuguese

**Status:** planning (draft 0). Private repo until the first arXiv submission.

## Research question

When customers write in informal Brazilian Portuguese (abbreviations, slang, typos, relative dates, numbers written as "1k"), how much does the accuracy of tool-calling agents drop, and does the drop show up in the **action** (wrong tool arguments, wrong database write) more than in the **text reply**?

- RQ1: How much does informal register reduce task success and critical-parameter accuracy (amount, date, CPF/ID) compared with formal Portuguese on the same tasks?
- RQ2: Are errors concentrated in the action layer (tool arguments) rather than the natural-language reply?
- RQ3: Do stronger models reduce the gap, or only hide it in the reply text?

## Planned method

1. Start from the Portuguese (pt) language pack of **tau2-bench / τ-i18n** (Sierra Research): airline, retail and telecom tasks, with a database and an automatic success check.
2. Build a controlled perturbation set on the customer turns only. Each perturbation is a named rule (e.g., `vc` for `você`, `1k` for `R$ 1.000`, relative dates such as "semana que vem", a dropped digit in a CPF, lowercase and no punctuation).
3. Keep the policy, tools and database unchanged. Compare formal vs. informal runs on the same task seeds.
4. Metrics: task success (pass^1 and pass^k), **critical-parameter error rate**, reply-only error rate, and tool-call validity.
5. Human validation: a random sample of perturbed turns checked by two annotators for naturalness and for preserved meaning.

## Known risks

- If the τ-i18n Portuguese tasks are already informal, the gap shrinks. This is checked first (see `docs/checks.md`).
- LLM-simulated customers are cooperative by default. Keep the simulator's behavior fixed across conditions.
- Costs: the experiment needs an API key and a budget decision. Nothing runs until both are approved.

## Layout

- `docs/` — proposal, related work, checks
- `experiments/` — runners and configs (empty until approved)
- `data/` — perturbation rules and the sample of perturbed turns (synthetic only, no customer data)

## Related work (from 2026 searches; verify before citing)

- τ-bench / τ2-bench (Sierra) — customer-service tool-agent benchmark, multilingual packs
- FraudBench (arXiv 2608.18136) — adaptive fraud against banking agents, English, text only
- Catching One in Five (arXiv 2606.10315) — LLM-as-judge misses cross-turn state errors
- Prosa (arXiv 2605.01630) — rubric-based evaluation of real Brazilian Portuguese chats
- P3B3 (arXiv 2606.16753) — pt-BR vs pt-PT variety bias in LLMs

## Target venues (to check)

arXiv preprint first; then ACL Rolling Review, STIL, or a workshop on multilingual agents.
