# Agent harness scour — multi-agent harnesses, autonomous research loops, verification (2026-12-16, ~10:50 PM PT)

Trigger: Blaine (10:4x PM PT): "we should try to find more of those articles to help us" and "its not just tracking … its scouring to find good information".
Scope: broad scour of X (16 `search_posts_all` queries, ~380 unique posts, filtered client-side by bookmarks/likes, hype/promo threads dropped) plus the web (OpenAI, Anthropic, Stripe, Karpathy, AQuA, Meta-Harness).
Compared against what we already built tonight: `research/freebuff_runs/HARNESS_CONTRACT.md`, `queue_lock.py`, `verify_study_evidence.py`.

## Top finds

### 1. @0xPontiuz — "Harness Engineering: How to Build AI Agent Teams That Actually Work" (X Article)
https://x.com/0xPontiuz/status/2129232013731176610 — 2,152 bookmarks / 541 likes
- Seven named team failures and the missing harness piece for each: overwrites -> one writer per area; wrong slice -> delegation contract (objective, output format, tools/sources, boundaries); parts don't fit -> shared state in files; reviewer approves everything -> **clean-context review** (reviewer sees only the contract, the diff and the test output, never the writer's conversation); "done" that doesn't run -> verifier with evidence; token bill -> effort rules that scale team size to the task; same mistake weekly -> turn each failure into a rule/test/hook committed to the repo.
- Rule: "intelligence runs in parallel, actions stay single-threaded." Add seats only when the previous tier is boring.
- Status for us: single-writer, shared files, and evidence-gated done are already in HARNESS_CONTRACT. **Delegation contracts, clean-context review, and failure->harness logging are not.**

### 2. @Codez_byVidu — "12 Harness multi-agent systems in production" (12 slides, all read)
https://x.com/Codez_byVidu/status/2129413267584131387 — 3,056 bookmarks / 1,981 likes
- Agent split: every split is a handoff that loses context; split only for truly parallel, read-heavy work (cites Berkeley MAST, 14 failure modes, NeurIPS 2025).
- Handoffs: pass a typed handoff (goal, constraints, decisions already made, open questions) and validate required fields before the next agent runs; give agents an "ask" path instead of guessing.
- Shared memory: one owner per key, versioned writes (compare-and-set) or an append-only event log, checkpoint state so a run can be replayed/rolled back.
- Error compounding: 10 steps at 95% each ≈ 60% overall; move deterministic work into plain code, validate between steps, retry only the failed step.
- Infinite loops: hard caps per run (turns/tokens/spend), explicit termination owned by the orchestrator, repeat detection by state hash.
- Evaluation: a right final answer can hide a broken step; evaluate per agent/step and at trace level.
- Security: treat tool output and other agents' messages as untrusted data; least agency per agent.

### 3. OpenAI — "Harness engineering: leveraging Codex in an agent-first world" (Feb 11, 2026)
https://openai.com/index/harness-engineering/
- When an agent failed, the fix was never "try harder": ask "what capability is missing, and how do we make it both legible and enforceable for the agent?"
- A giant single instruction file failed (crowds out context, rots, can't be verified). Instead a ~100-line AGENTS.md acts as a **table of contents** into a structured, indexed docs/ tree ("give a map, not a 1,000-page manual"); plans are first-class checked-in artifacts with progress/decision logs.
- Enforce invariants mechanically with custom linters/structural tests whose **error messages carry remediation instructions** for the agent; a recurring "doc-gardening" agent finds stale docs and opens fixes.
- Agent-to-agent review loops until reviewers are satisfied; make logs/metrics/UI legible to the agent so it can verify its own work.

### 4. Anthropic — "How we built our multi-agent research system" and "Effective harnesses for long-running agents"
https://www.anthropic.com/engineering/built-multi-agent-research-system
https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents
- Lead agent **writes its plan to memory** before delegating (survives context truncation); each subagent gets objective, output format, tools/sources, and boundaries; explicit effort scaling (1 agent for simple lookups … 10+ only for broad research). Multi-agent ≈ 15x chat tokens.
- Let agents improve themselves: a tool-testing agent rewrote tool descriptions after dozens of trials -> 40% faster task completion.
- Subagents write outputs to a filesystem and pass back lightweight references (avoid the "game of telephone").
- Evals: start with ~20 real cases; one LLM-judge call with a rubric (accuracy, citations, completeness, source quality, efficiency) beat multiple judges; **end-state evaluation** for stateful agents; humans caught a bias toward SEO content farms that evals missed.
- Long-running: initializer writes a JSON feature list with `passes: false` per item; agents may only flip `passes` (JSON chosen because models overwrite Markdown more readily); progress file + git commits let the next session resume; agents declared "done" prematurely and marked features complete without end-to-end testing.

### 5. Karpathy — autoresearch (March 2026)
https://github.com/karpathy/autoresearch (program.md)
- Split roles: `prepare.py` (data + **evaluation harness, frozen, agent may not modify**) vs `train.py` (the only file the agent edits) vs `program.md` (human-edited "research org code").
- Fixed 5-minute budget per experiment and one vocab-independent metric, so every experiment is comparable.
- Loop: commit -> run (redirect log, grep the metric) -> log to `results.tsv` with status keep/discard/crash -> keep the commit if improved, else `git reset`. Timeouts count as failures. Simplicity criterion: a tiny gain that adds ugly complexity is not kept.
- "NEVER STOP": no asking the human whether to continue; if out of ideas, combine near-misses or try more radical changes.

### 6. AQuA — "Recursively Self-Improving Quantitative Trading Research Agents" (Princeton/Ant/Stanford, 2026)
https://arxiv.org/abs/2608.12841 (surfaced via https://x.com/RitOnchain/status/2088176264335208530, 279 bookmarks / 148 likes)
- Sealed sandbox: data splits, feature/label definitions and the evaluator are fixed before iteration; the agent can only emit restricted DSL expressions or config diffs and has no operation that can modify or bypass the data path or evaluator.
- Why: in their earlier permissive loop a **separate reviewer agent approved a leaky feature** (an intraday volume ratio normalized by the full day's volume, i.e. look-ahead), because the description read as backward-looking. Structural constraints beat review.
- Every experiment updates a persistent research record that guides later proposals.

### 7. Stripe — "Minions" Parts 1–2 (Feb 2026)
https://stripe.dev/blog/minions-stripes-one-shot-end-to-end-coding-agents
https://stripe.dev/blog/minions-stripes-one-shot-end-to-end-coding-agents-part-2
- **Blueprints**: state machines mixing deterministic code nodes ("run linters", "push") with agent nodes ("implement", "fix CI"); deterministic steps are never left to the LLM, which saves tokens and removes failure chances.
- Isolated, disposable environments per task; shift feedback left (local lint before push); at most 1–2 CI rounds, then hand to a human — diminishing returns from endless fix loops.
- 1,300+ PRs/week merged from unattended agents.

### 8. Meta-Harness (Stanford/MIT/KRAFTON, arXiv 2603.28052) + @Vtrivedy10 on eval harness shape
https://arxiv.org/abs/2603.28052 · https://www.arunbaby.com/ai-agents/0085-meta-harness-llm-optimizer-raw-traces/
https://x.com/Vtrivedy10/status/2015457231152554277 (39 bookmarks) · https://x.com/Vtrivedy10/status/2132524026656628749 (58 bookmarks)
- A proposer agent reads prior candidates' **raw execution traces** from a filesystem. Ablation: scores + summaries of failures +0.3 pts; raw traces +15 pts. Keep raw logs/traces, not just summaries.
- Interface validation gate rejects malformed candidates before they consume evaluation budget; report a Pareto frontier, not one winner.
- Vtrivedy: the harness an eval runs in changes what the eval measures; report and fix the harness when comparing results.

Also seen, lower priority: "Correctness Collapse" / CockpitHAT dependency-graph verification gates and node-level rollback (https://x.com/marfinxx/status/2086225150836421112, 79 bookmarks); Microsoft RD-Agent hypothesis -> code -> fee-aware backtest -> keep/discard loop (https://x.com/qwinsi0x/status/2130304765372276972, 75 bookmarks); Anthropic 20-article agent textbook index (https://x.com/EdgeFillAI/status/2131841774012477949, 1,652 bookmarks); Birgitta Böckeler, "Harness Engineering" on martinfowler.com (guides = feedforward controls, sensors = feedback controls with LLM-readable messages) https://martinfowler.com/articles/harness-engineering.html. Dropped as hype: the many "Google just dropped a 2-hour course" reposts, course-seller lists, and "X just released a prompt that turns Grok Bot into a team" posts.

## What we already have (built tonight)
- `queue_lock.py`: dual-flock, atomic, canonical writes to `queue.json` (single writer discipline for the queue).
- `verify_study_evidence.py`: checks artifacts exist, OOS language, a metric, n ≥ 50, no NaN/Inf.
- `HARNESS_CONTRACT.md`: read-only parallel scouts, single-writer table, handoffs, done = verified evidence, hard limits.

## What we don't have yet → highest-leverage upgrades for our bot team

1. **Sealed evaluator + experiment ledger (autoresearch / AQuA).** `verify_study_evidence.py` is a keyword/structure check: it confirms the report *mentions* OOS metrics, it does not recompute them, and each worker writes its own evaluation code, splits and metric definitions. Nothing stops a worker from choosing the split after seeing results or from a leaky feature passing review (AQuA's reviewer-approved look-ahead case). Build one frozen `eval_harness.py` that owns the walk-forward splits, fee/fill adjustments and metrics, and accepts only a predictions file from the worker; plus an append-only `experiments_ledger.tsv` (study, variant, commit, OOS metric, n, status keep/discard/crash, parent variant) so every variant, including failures, is counted for multiplicity and near-misses can be recombined. → queued as **XRES-004**.
2. **Independent clean-context recomputation before promotion.** Our grader currently reads the worker's own report. Have a separate verifier recompute the headline metric from saved per-leg/per-prediction artifacts (not the report text), blind to the worker's narrative and verdict, and record reported-vs-recomputed deltas; disagreement blocks promotion. → queued as **XRES-005**.
3. **Typed delegation contracts for queue prompts.** Prompts like XRES-001 are good but free-form; there is no required schema, so a worker can return "correct but useless" output. Add a required handoff block to every queue prompt and a pre-launch validator: objective, hypothesis, frozen data/split definition, output schema (report + metrics JSON fields), acceptance check (which verifier/eval command must pass), boundaries/hard limits, open questions. Missing fields -> prompt is not launched.
4. **Failure → harness memory, from raw traces.** Keep raw worker logs/traces per study (Meta-Harness: raw traces beat summaries by ~15 pts) and keep a short `HARNESS_LESSONS.md` where every harness failure (queue collision, false "done", leak, stalled run) becomes one committed rule/check/validator. Also make `BLAINE_STANDING_ORDERS.md` (384 lines) a short map pointing into topic files, per OpenAI's "table of contents, not encyclopedia".
5. **Blueprint-style deterministic pipeline + loop guards.** Grade/verify/commit steps should be plain code nodes, not LLM steps (Stripe blueprints); add per-run caps and repeat detection (same output hash) for OpenCode/Freebuff loops, and a JSON checklist of required study outputs with `passes` flags that workers may only flip (Anthropic long-running harness).

Items 3–5 are proposals only (not queued) so the queue isn't flooded; 1–2 are queued.

## Tracking updates
- `next_queries.json`: added broad harness/orchestration/autoresearch/memory/verification/quant-agent queries (the four harness queries mentioned earlier were not present in the file, so they are included here).
- `tracked_authors.json`: added Codez_byVidu, Vtrivedy10, RitOnchain, EdgeFillAI, i_amanchadha, marfinxx.
- `seen_posts.json`: all posts returned in this scour added.
