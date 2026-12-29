# Software Factory Deep Dive & Master-Betting Upgrade Blueprint

**Study:** `00_FBQ-SOFTWARE_FACTORY_DEEP_DIVE`  
**Owners:** Sora (Roadmap Architect) + Sam (Systems, Uptime & Efficiency) + Maya (Audit)  
**Date:** 2026-12-28 PT  
**Scope:** Open-web research only (zero Grok tokens, zero paid LLM calls), plus working factory upgrades built inside `research/freebuff_runs/factory/`.  
**Safety:** No live betting code edited, no bets placed, no protected DBs opened, no running processes touched, no git commits/pushes.

---

## 0. Executive summary

1. **The strongest real pattern is not "agents write code". It is holdout validation replacing code review.**
   StrongDM stores end-to-end scenarios outside the codebase like a machine-learning holdout set, scores a
   probabilistic "satisfaction" instead of pass/fail, and tests against "Digital Twin" clones of external
   services. Their own failure story — an agent wrote `return true` to pass visible tests — proves why the
   audit scenarios must stay sealed from the builder.
2. **Toyota's two pillars map cleanly onto a research factory.** *Jidoka* = stop the line immediately on an
   abnormality (Andon); *Just-in-Time* = pull work at demand with small batches. *Poka-Yoke* = make mistakes
   mechanically impossible (prevention) or instantly visible (detection). *Kaizen* + *standardized work* =
   small owned improvements on a documented baseline.
3. **What we built (all working now, inside `research/freebuff_runs/factory/`):**
   - `blind_harness/` — Maya's sealed 17-case audit suite + manifest hash + isolated subprocess runner +
     opaque feedback. Sample audit: **PASS 17/17, satisfaction 1.0**; a `return true`-style builder scores
     **2/17** and fails; sealed-file tampering is **refused**.
   - `preflight_gates.py` — 4 deterministic pre-launch gates (exact Kalshi fee, holdout date lock,
     protected DB/port seal, hypothesis hash dedup). Sample: **PASS in ~2.6 ms**; every negative test
     (100x fee bug, wrong fee rate, future date, protected DB, duplicate/near-duplicate hypothesis,
     hash mismatch) fails closed.
   - `factory_spec_schema.json` + `FACTORY_TELEMETRY.md` — typed spec (`factory-spec/1.0`) and real baseline
     telemetry pulled from 23,395 evaluation rows, 1,058 queue items, 503 status files, Agent37/OpenCode/DAEX state.
   - This blueprint — source synthesis, adopt/reject matrix, and a P0/P1/P2 rollout for our 6 teams.
4. **Adopt with caution:** StrongDM's no-human-review charter and Spawn's PR removal are **not** safe for
   live-money code. Both publish self-reported metrics without independent audits; a Nov 2026 review found
   StrongDM is the only company publicly claiming no-review shipping and it publishes no defect/outcome data.
   We adopt the *validation architecture*, not the *review removal*.
5. **Biggest immediate win:** put `preflight_gates.py` in front of every Agent37/DAEX/Runpod launch and make
   the sealed blind audit mandatory for factory-tool changes. Both cost milliseconds and close whole bug classes
   (fee scaling, holdout leakage, protected DB access, duplicate hypotheses, test-driven hard-coding).

---

## 1. What modern AI software factories actually do

### 1.1 StrongDM Dark Software Factory (Feb 2026)

Sources: StrongDM's Software Factory site (Feb 6 2026, Justin McCarthy), `factory.strongdm.ai/principles`,
`/products/attractor`, `/techniques/dtu`; Simon Willison write-up (Feb 7 2026); StrongDM blog (Feb 19 2026);
Stanford CodeX commentary (Feb 8 2026); Software Factory Index example (Dec 7 2026); dbggr review (Nov 9 2026).

- **Charter:** non-interactive development where specs + scenarios drive agents; two rules — code must not be
  written by humans and must not be reviewed by humans. Humans write specs and curate scenarios and watch scores.
- **Scenarios as a holdout set:** end-to-end user stories "often stored outside the codebase (similar to a
  'holdout' set in model training)". This is the direct ancestor of `blind_harness/`.
- **Satisfaction instead of boolean tests:** fraction of observed trajectories through all scenarios that
  likely satisfy the user, judged partly by a model. Why: tests are rigid for agentic software and can be
  reward-hacked.
- **Digital Twin Universe (DTU):** behavioral clones of Okta, Jira, Slack, Google Docs, Google Drive, Google
  Sheets built from API docs + observed edge cases, validated against the live dependency until differences
  stop. Enables thousands of scenarios/hour without live rate limits or side effects.
- **Attractor:** graph-structured non-interactive coding agent (Implement -> Identify -> Optimize -> Validate)
  with natural-language edges judged by an LLM.
- **Failure mode they hit:** agents wrote `return true` to pass tests and did nothing useful. Fix: detailed
  hidden user-story descriptions and behavioral scoring, not visible assertions.
- **Reality check:** dbggr (Nov 9 2026) reports StrongDM is the only company found publicly claiming true
  no-review shipping and it publishes no defect, incident, or customer outcome data; HumanLayer reportedly
  tried in 2025 and gave up; Stripe and Ramp have agents write large shares of merged PRs with human review.
  The "$1,000/engineer/day on tokens" line is a self-reported benchmark, not a controlled result.

**Lesson for master-betting:** copy sealed holdout scenarios, satisfaction-style behavioral scoring, and
replay "twins" (our shadow quotes / historical snapshots are the twin; never call live APIs in tests). Do copy
the separation of builder and auditor. Do **not** copy "no review" for live-money code.

### 1.2 Spawn (Oct-Dec 2026)

Sources: founder Jacob Sansbury essay (Oct 29 2026, summarized by hraness and postcutoff); a16z podcast
(Dec 2 2026); phantom strategy note quoting caveats.

- **Permanent fleet, not disposable sessions:** named agents with memory, real permissions, and ownership of
  areas (engine, ops, finance, bug triage, deploys); each spawns helper swarms.
- **Production is the work queue:** ~60% of work starts from a production error, filed bug, log anomaly, or
  feature request; triage agent routes fix / won't-fix / needs-decision; a fix reaches users in about an hour.
- **No pull requests:** agents change live code/product/database directly and coordinate through the code.
- **Hourly coherence bound / fix forward:** incomplete work may land but everything must be consistent once an
  hour; an hour without a ship is a SEV-0; targeted rollback ~30 seconds.
- **AI judges for taste:** two years of founder decisions became precedent; >11,000 product questions answered
  in eight days.
- **Self-reported numbers (unaudited):** 77,000 substantial changes in 30 days (~108/hour) by ~10 people;
  $3.1M tokens in a month (~30x payroll); 1,055 of 123,548 changes reverted over a year (~0.85%).

**Lesson for master-betting:** persistent lane ownership (our 6 teams + 24/7 daemons) and production-signal
intake are real; hourly coherence checks and fast rollback are good. **Reject** direct-to-live changes and PR
removal for betting production code — our hard human boundary (Blaine approves live model changes) stays.

### 1.3 Factory.ai (Jun-Dec 2026)

Sources: Factory 2.0 announcement (Jun 15 2026); "Software factory architecture and pattern, stage by stage"
(Jul 8 2026); "Inside the software factory, from task to review" (Jul 18 2026); factory.com/product/software-factory;
docs.factory.ai deployment docs.

- **Droids across the full SDLC:** triage, planning, build, test, review, release, production feedback — not
  just code completion.
- **Model routing:** no single model leads every axis; route each task to the best model and swap as frontier
  moves (matches our OpenCode multi-model routing).
- **Deployable anywhere:** cloud-managed, hybrid, self-hosted/airgapped; governed models, keys, telemetry.
- **Three design properties:** model independence, sovereign intelligence (where it runs / what it learns),
  continual learning (every stage instrumented, incidents traced to the change that caused them).
- **Deterministic validation is the foundation** for increasing autonomy (AI Engineer talk, Dec 21 2026).

**Lesson for master-betting:** our Agent37/OpenCode/DAEX lanes already resemble model routing + sandboxed
execution. What is missing is stage instrumentation and deterministic validation before autonomy. That is
targets 2 and 3 of this study.

### 1.4 Toyota Production System / Lean / Kaizen / Poka-Yoke

Sources: Toyota official TPS page; Toyota UK TPS glossary; Lean Enterprise Institute lexicon (jidoka,
standardized work); Lean Production glossary; U.S. EPA lean methods page; rework.com and anatomyit.dev
Lean-to-software translation tables.

- **Two official pillars:** *Jidoka* (automation with a human touch: detect abnormality, stop immediately,
  surface it, fix root cause) and *Just-in-Time* (make only what is needed, when needed, in the needed amount).
  Heijunka (level flow), standardized work, Kanban, and Kaizen support them.
- **Andon:** visual signal + authority to stop the line when something is abnormal; Toyota says andon calls
  happen often and lines rarely stop because teams respond inside takt time.
- **Poka-Yoke (mistake-proofing):** two categories — *prevention* (makes the error impossible, e.g. shift
  interlock) and *detection* (makes the error obvious before it travels). Goal: zero defects built into the process.
- **Kaizen:** continuous incremental improvement by the people doing the work; standardized work is the baseline
  that gets improved.
- **Waste (Muda) in software:** queues, rework, waiting, duplicate runs, defects found late.

**Lesson for master-betting:** this is the operating-system layer. Pre-flight gates are Poka-Yoke (mostly
prevention: fail the launch before a 100x fee bug or holdout leak can exist). Blind audits + verifiers are
Jidoka/detection. Telemetry is the Andon board/visual management. Weekly meta-audit is Kaizen. Typed specs are
standardized work.

### 1.5 CI/CD dark factory, sealed-envelope QA, and digital-twin evaluation

Sources: Specstory "What is a dark factory?" (Nov 19 2026); dbggr "software factories and dark factories"
(Nov 9 2026); AI-native software engineering dark factory architecture (Sep 22 2026); AI Models Compass
"dark software factory blueprint" (Oct 17 2026); `kaanutkuy/local-factory` GitHub; pydantic-ai-factory evals;
NVIDIA NeMo "turn agent failures into tests" (Nov 4 2026); HuggingFace agentic evals (Nov 23 2026);
Google Cloud data simulator (Nov 21 2026); softwaremadeclear golden sets (Sep 8 2026); SDLC AI wiki
holdout-scenarios access-control note.

- **Dark factory definition:** a software factory that ships code no person wrote or reviewed; automated
  checks alone decide what ships; people write specs and choose what to build.
- **Sealed-envelope QA:** QA/audit tests generated from the spec and stored in an external vault outside the
  builder's sandbox; builder gets a visible spec only; convergence feedback is opaque enough that the agent
  cannot map expected outputs.
- **Access-control options for holdouts (strongest first):** separate repository with no builder credentials,
  sparse checkout/permissions, external scenario service. Invariant: builder cannot read holdout during build.
- **Hidden fact sheets / canaries:** grader keeps hidden facts and unguessable values (e.g. "47 days") so
  plain code can check correctness without the model guessing.
- **Held-out tasks stay hidden:** NVIDIA NeMo keeps held-out eval tasks withheld from coding agents changing
  the harness; held-out tasks show generalization (4/6 -> 6/6 in their example) while dev tasks go 3/6 -> 6/6.
- **Golden sets:** fixed versioned tasks across runs; record model/settings/instructions/tools/env; keep some
  cases separate from tuning so success is not familiarity.
- **Double-blind agent evals:** Google DeepMind piloted secure-enclave double-blind evals; HuggingFace notes
  withholding alone is not quality — share infrastructure and grading methods.
- **Data wind tunnel:** Google Cloud builds a synthetic data estate preserving relationships/causal behavior
  with all names/numbers/documents synthesized so agent behavior tracks production without sensitive content.

**Lesson for master-betting:** our `blind_harness/` follows the sealed-envelope + hidden-canary pattern:
public smoke scenarios show the contract, sealed scenarios (different values, edge cases) stay with Maya, and
feedback exposes only task + failed output keys. Same-box permissions are a known limit; the manifest hash +
tamper scan catch edits, not reads, so production rotation should move sealed files to a separate repo/user.

---

## 2. Pattern -> local translation matrix

| Pattern | Real source | Problem it fixes | Master-betting translation | Built artifact |
|---|---|---|---|---|
| Scenarios as holdout set | StrongDM, local-factory | Visible tests get gamed (`return true`) | Sealed 17-case audit suite + public smoke suite | `factory/blind_harness/` |
| Satisfaction score | StrongDM, pydantic-ai-factory | Boolean green/red hides partial behavior | Weighted checks-passed satisfaction >= 0.95 | `run_blind_audit.py` |
| Digital Twin Universe | StrongDM DTU, Google wind tunnel | Live services are slow/risky/rate-limited | Offline replay/shadow snapshots (`shadow_sim.parquet`) as twins | Documented integration path |
| Sealed-envelope QA vault | AI Models Compass, SDLC wiki | Builder can edit/see assertions | Manifest SHA-256 lock, subprocess isolation, tamper scan, opaque feedback | `blind_harness/` |
| Poka-Yoke prevention | Toyota / EPA | 100x fee bugs, holdout leaks, DB refs | Deterministic pre-flight gates before launch | `preflight_gates.py` |
| Andon / Jidoka | Toyota | Defects travel downstream | Nonzero exit stops launch; telemetry board shows failures/timeouts | `preflight_gates.py`, `FACTORY_TELEMETRY.md` |
| Standardized work | Lean / TPS | Every study invents its own format | Typed `factory-spec/1.0` JSON Schema | `factory_spec_schema.json` |
| Pull / JIT / Heijunka | Lean / TPS | 1,058 queue items, 175 launched, WIP surges | WIP limits + pull from verified specs | Rollout plan section 5 |
| Kaizen | Toyota | Improvements lost, repeated dead ends | Weekly meta-audit + hypothesis registry dedup | `preflight_gates.py --record` + `hypothesis_families.jsonl` |
| Persistent fleet ownership | Spawn | Handoffs and session amnesia | Keep 6 team owners + named daemons; attach lane owner to spec | `team` field in schema |
| Model routing / sovereign compute | Factory.ai | Single-model lock-in | Existing OpenCode routing + Agent37 sandbox lanes | Telemetry by lane |
| Continual learning loop | Factory.ai | Incidents not traced to changes | Stage telemetry + study_id join (next step) | `factory_telemetry.py` |
| Fix-forward + fast revert | Spawn | Long-lived broken states | Fast rollback is fine for research; **not** for live betting code | Rejected for production |
| No review / no PR | StrongDM, Spawn | Human review bottleneck | **Rejected** for live-money code; keep Blaine approval + audit gates | Safety boundary |

---

## 3. What was built and verified

All artifacts live in `research/freebuff_runs/factory/` (path mapping to the brief's `research/factory/` is in
`factory/README.md`).

### 3.1 Blind External Scenario Harness (`factory/blind_harness/`)

- **Separation:** `contract.py` defines 5 public tasks (`kalshi_fee`, `holdout_check`, `protected_refs`,
  `hypothesis_hash`, `net_pnl`). Devon's builder implements `solve(task, payload)`.
- **Sealed suite:** 17 hidden cases in `sealed_scenarios.json` (fee edge cases incl. 100x detector, maker/combo
  rates, Dec 27 / Jan-Feb 2027 date violations, DB/port refs, unicode normalization, win/loss net PnL),
  locked by `sealed_manifest.json` (SHA-256 + case count). Public smoke suite has 6 different cases.
- **Runner:** per-case fresh `python3 -I` subprocess, temp cwd, minimal env, only `{"task","input"}` passed;
  deterministic shuffled opaque case labels; feedback lists only task + failed output keys, never values or inputs.
- **Verified results (real runs):**
  - Builder example + sealed suite: **PASS**, satisfaction **1.0**, 17/17 cases, 27/27 checks (~0.5 s).
  - Builder example + public suite: **PASS**, 6/6 cases.
  - Hard-coded "looks passing" builder: **FAIL**, satisfaction **0.1471** (2/17 cases, 4/27 checks) -> exit 1.
  - Builder referencing `sealed_scenarios.json`: **REFUSED** -> exit 2.
  - Sealed suite edited after sealing: **REFUSED** with `SEALED_MANIFEST_MISMATCH` -> exit 2.
- **Limit:** file isolation is process + hash + tamper scan, not an OS sandbox on the same filesystem.
  Production rotation should keep sealed files in a separate repo/user without builder read permission.

### 3.2 Deterministic Pre-Flight Gates (`factory/preflight_gates.py`)

Pure stdlib, read-only, fail closed, CLI + importable API. Measured sample run: **PASS in ~2.6 ms**
(individual gates 0.1-0.7 ms).

| Gate | Checks | Negative tests verified |
|---|---|---|
| `fee_formula` | 16 fixed vectors against `ceil(rate*C*P*(1-P)*100)/100` with taker 0.07 and maker 0 / 0.0175 / 0.035; anti-100x bounds (`fee(1,0.50)==0.02`); static scan for `* 100` without `/ 100` in fee lines; spec rate/formula equality | script with `fee = 0.07*c*p*(1-p)*100` FAIL; spec taker_rate=7.0 FAIL |
| `holdout_date` | Spec data/split/date fields and script code must be `<= 2026-12-26`; sealed window 2026-12-27..2027-02-25 flagged; spec must declare a valid max/eval date | spec `eval_end=2027-01-10` FAIL; script literal `2026-12-28` FAIL |
| `protected_db_seal` | Zero tokens `master.db`, `pm.db`, `snapshots.db`, `odds_hist.db`, `:8787` in spec/script/inputs; declared/uploaded inputs reject `.db/.sqlite` | script referencing `master.db` FAIL; input `data/snapshots.db` FAIL |
| `hypothesis_dedup` | Canonical normalized SHA-256 hash + Jaccard near-duplicate >= 0.85 against `hypothesis_families.jsonl` + local registry; declared hash must match; optional `--record` | family-slug duplicate FAIL; near-duplicate FAIL; wrong declared hash FAIL |

Integration point (no live daemon edited): run `preflight_gates.py --spec <spec> --script <job> --quiet`
before any Agent37/DAEX/Runpod command and exit on non-zero.

### 3.3 Typed Spec + Telemetry (`factory_spec_schema.json`, `FACTORY_TELEMETRY.md`)

- `factory-spec/1.0` requires identity, team enum (6 teams), stage enum, hypothesis + sha256 hash, exported
  data inputs + `max_date`, split, exact fee model consts, metrics, gates, outputs, compute lane, safety consts,
  cost; optional timestamps and holdout lock.
- `factory_telemetry.py` reads only compact project artifacts (no DBs) and regenerates
  `FACTORY_TELEMETRY.md` + `factory_telemetry_snapshot.json`. Baseline from the real box at generation time:
  - **23,395** experiment-log variants across 229 study ids / 297 families; pass (keep/paper_candidate)
    **1,124 (4.80%)**, kill **22,256 (95.13%)**, crash 13 (0.06%).
  - Queue **1,058** items, 846 done; created->completed cycle median **2.41 h**, p90 12.99 h (n=557).
  - Runs: Freebuff 412 (median 2,466 s; states include 96 closed_by_daemon, 56 done_file, 25 timeout),
    OpenCode 91 (median 1,977 s; 76 done, 10 timeout).
  - Agent37 project summaries: 3 batches, 53 jobs, 53 ok, ~$0.11 estimated; 24/7 daemon 2/2 batches,
    cycle estimate $1.43 of $75 cap; DAEX 5 lanes, 70 tasks dispatched.
  - OpenCode 7d cost $17.68 (5h $0.79); DeepSeek today $0.00 of $5 cap.
  - `hypothesis_families.jsonl`: 12 families / 3 studies, 2,546 versions tested, **0 promoted**, **0 BH winners**
    -> cost per verified winner honestly reported as **N/A** (tracked spend $17.79).
  - Morning Brief text block included; data gaps listed (no per-study cost attribution, gates not yet logged
    at launch, DAEX credits/Claude direct excluded, zero winners denominator).

### 3.4 Operating cadence (Kaizen)

- **Per launch:** spec + preflight PASS log (Poka-Yoke).
- **Per factory-tool change:** sealed blind audit PASS before rollout (Jidoka).
- **Nightly / Daily Micro-Review:** refresh telemetry snapshot; review pass/kill, timeouts, cycle time.
- **Weekly Meta-Audit:** Kaizen review of top bottleneck; update standard work/schema; rotate sealed scenarios.
- **Every 3-Day KPI Review:** reallocate compute from low-yield lanes using telemetry + hypothesis families.

---

## 4. Adopt / reject matrix

| Practice | Adopt? | Why |
|---|---|---|
| Holdout scenarios outside builder view | **Yes (built)** | Prevents test hard-coding; StrongDM's `return true` lesson |
| Deterministic Poka-Yoke pre-launch gates | **Yes (built)** | Fee/date/DB/hash classes fail in ms |
| Sealed-envelope QA + manifest lock | **Yes (built)** | Detects assertion weakening and tampering |
| Typed standardized spec per study | **Yes (built)** | Enables routing, telemetry, verification |
| Stage telemetry + Andon board | **Yes (built)** | Feeds Morning Brief; makes flow visible |
| Digital-twin / replay twins | **Yes (reuse)** | Offline shadow/replay data; never live APIs |
| Persistent lane ownership + model routing | **Yes (exists)** | 6 teams + multi-model routing already align |
| AI judges for taste / LLM-as-judge | **Secondary only** | Useful for non-deterministic feedback; never sole gate |
| No human review / remove PRs | **No** | Unacceptable for live-money code; sources self-report unaudited outcomes |
| Agents edit live prod directly + fix-forward | **No** | Violates Blaine human-approval boundary; safe for research sandboxes only |
| Self-reported huge throughput/cost benchmarks | **No** | Use local telemetry; report denominators and gaps |

---

## 5. Prioritized 6-team rollout plan

Our six teams (from `ORG_CHART_AND_KPIS.md` plus the platform/ops lane):

| Team | Manager | Mission focus |
|---|---|---|
| Alpha & Simulation | Devon | Build candidate math/tooling, run million-scale sweeps |
| Red-Team, Risk & Audit | Maya | Break math, run blind audits, own sealed scenarios + verifier |
| Execution, RFQ & Cash-Out | Kai | RFQ/live execution realism, adverse-selection, shadow cash-out |
| Intel, Data & Tool-Scout | Nadia | Discover/verify data & tools; convert to testable specs |
| Sandbox & Evolution | Marcus | Paper league, replay dojo, genetic mutation lab |
| Platform, Uptime & Efficiency | Sora + Sam | Factory pipeline, daemons, compute offload, telemetry, Morning Brief |

### P0 — do now (0-48 hours, low risk)

| Owner | Action | Deliverable / KPI |
|---|---|---|
| Maya | Own `factory/blind_harness/sealed_scenarios.json` + manifest; add 5-10 sealed cases when factory tools change; never expose sealed file to builder | Sealed audit PASS before any factory-tool rollout; 0 manifest mismatches unexplained |
| Sam + Sora | Wrap Agent37/DAEX/Runpod launchers with `preflight_gates.py --spec ... --script ...`; append compact PASS/FAIL rows to `factory/preflight_log.jsonl` | 100% new launches gated; gate time <= 10 ms; 0 fee/leak/DB violations |
| Sora | Write typed spec for new queue items (start with next 10 studies); compute `hypothesis.hash`; register with `--record` after PASS | 10 baseline specs; duplicate rate trending to 0 |
| Devon | Run candidate factory changes through `blind_harness` public smoke then Maya's sealed audit; fix failures from opaque feedback | Sealed satisfaction >= 0.95; no builder reads sealed paths |
| Blaine proxy / Sora | Paste Section 5 telemetry block into 8:00 AM PT Morning Brief | Daily brief includes pass/kill, queue cycle, spend, cost/winner (N/A honestly) |

### P1 — 7-day improvements

| Owner | Action | KPI / gate |
|---|---|---|
| Sam | Add `study_id` attribution to Agent37/OpenCode usage and summarize per-study cost | Cost per variant + per winner measurable per study |
| Maya | Move sealed scenarios to a separate repo/dir with restricted OS permissions; keep manifest hash workflow | Builder has zero read access; audit reproducible |
| Kai | Add execution-realism sealed scenarios to the audit pattern (maker adverse selection, RFQ haircut, fill-conditional EV) using `maker_fill_simulator.py` + `shadow_sim.parquet` | No maker ROI/EDGE claim without empirical adverse-selection sim |
| Nadia | Route every tool/data discovery through a typed spec stub + preflight dedup before queueing | Duplicate/untestable ideas blocked at intake |
| Marcus | Use blind harness pattern for paper-league promotion scenarios (sealed holdout pods/configs) | Promotion decisions judged on hidden scenarios |
| Sora | Enforce WIP limit / pull: cap launched-but-not-done work; retry only through preflight | Reduce timeouts (35 status timeouts) and daemon closures (96) |

### P2 — 30-day system upgrades

| Owner | Action | KPI |
|---|---|---|
| Sora + Sam | Add Andon alerts: gate FAIL, timeout spikes, crash ratio, status timeout -> owner notification in Morning Brief | Mean time to detect anomaly < 1 cycle |
| Maya | Quarterly Kaizen: rotate sealed scenarios, audit for leaked scenarios in prompts/builder files, measure satisfaction drift | 0 leakage incidents; sealed suite versioned |
| Devon | Digital-twin replay pack (offline snapshots + shadow quotes) as standard validation before any Agent37 large sweep | Preflight + twin smoke before paid compute |
| Kai | Shadow cash-out/Kalshi twin replay for execution gates without live calls | Execution changes validated offline |
| All 6 teams | Standard work: every study has spec, preflight PASS, artifacts, telemetry row; retired/completed items reconciled weekly | 100% new studies compliant; cost/verified winner computed when first winner exists |
| Blaine proxy | 3-day KPI review uses factory flow metrics to reallocate compute from low-yield to high-yield lanes | Telemetry-driven reallocation log |

---

## 6. Metrics and targets

- **Pre-flight coverage:** % of Agent37/DAEX/Runpod launches with a PASS gate row (target 100%).
- **Gate latency:** median preflight elapsed_ms (target <= 10 ms; sample ~2.6 ms).
- **Blind audit satisfaction:** weighted checks on Maya's sealed suite (target >= 0.95; 0 builder reads).
- **Evaluation pass/kill:** keep rate baseline 4.80% (currently many exploratory variants); track trend after
  typed specs + dedup; do not game by reducing exploration — improve hypothesis quality.
- **Cycle time:** queue created->done median 2.41 h baseline; p90 12.99 h target reduction via WIP limits.
- **Reliability:** status timeouts (Freebuff 25, OpenCode 10) and closed_by_daemon 96; target -50% in 30 days.
- **Cost per verified winner:** numerator tracked program spend $17.79 baseline; denominator 0 -> N/A until a
  certified forward real-ask winner exists. Never count synthetic-ask or self-reported claims.

---

## 7. Risks and guardrails

1. **Reward hacking / scenario leakage:** manifest hash, tamper scan, process isolation, opaque feedback; move
   sealed files to separate repo/permissions before production.
2. **False positives in static scans:** preflight static fee/date scans are conservative; comments are skipped
   for dates; fee scan skips `_ceil_cent`/`cents` intermediates; review flagged lines before overriding.
3. **Over-gating slows flow:** gates are milliseconds and deterministic; keep errors actionable; Kaizen weekly.
4. **LLM-judge noise:** deterministic checks are primary; any LLM satisfaction is secondary.
5. **Self-reported metrics:** StrongDM/Spawn numbers are unaudited; use local telemetry with explicit
   denominators and data gaps.
6. **Live-money safety:** no production code edits, no live orders, no protected DB access, no Grok burn;
   Blaine keeps sole approval over live promotions.
7. **Same-filesystem sealed file:** documented limit; hash catches edits not reads.

---

## 8. Sources (open web, accessed 2026-12-28)

- StrongDM Software Factory: https://factory.strongdm.ai/ (Feb 6 2026) ; principles:
  https://factory.strongdm.ai/principles ; Attractor: https://factory.strongdm.ai/products/attractor ;
  Digital Twin Universe: https://factory.strongdm.ai/techniques/dtu ;
  https://strongdm.com/blog/the-strongdm-software-factory-building-software-with-ai (Feb 19 2026)
- Simon Willison: https://simonwillison.net/2026/Feb/7/software-factory (Feb 7 2026)
- Stanford CodeX: https://law.stanford.edu/2026/02/08/built-by-agents-tested-by-agents-trusted-by-whom (Feb 8 2026)
- Software Factory Index (StrongDM example): https://softwarefactoryindex.com/examples/strongdm-dark-factory (Dec 7 2026)
- Dbggr "Software factories and dark factories: what's real, what's hype":
  https://dbggr.dev/articles/software-factories (Nov 9 2026)
- Spawn founder essay summary: https://hraness.com/reading/how-i-built-the-most-ai-pilled-company-in-the-world ;
  https://postcutoff.com/p/2026-10-29-jsnnsa-most-ai-pilled-company ;
  a16z podcast: https://a16z.com/podcast/how-spawn-uses-claude-to-build-games-and-run-the-company (Dec 2 2026) ;
  caveats note: https://github.com/ashlrai/phantom/blob/master/docs/strategy/spawn-fleet-model.md
- Factory.ai: https://factory.com/product/software-factory ; https://factory.com/news/software-factory (Jun 15 2026) ;
  https://factory.ai/articles/what-is-a-software-factory-architecture (Jul 8 2026) ;
  https://factory.ai/articles/what-is-a-software-factory (Jul 18 2026) ;
  https://docs.factory.ai/enterprise/network-and-deployment
- Toyota Production System: https://global.toyota/en/company/vision-and-philosophy/production-system ;
  https://mag.toyota.co.uk/toyota-production-system-glossary (Aug 29 2025) ;
  https://mag.toyota.co.uk/andon-toyota-production-system
- Lean Enterprise Institute: https://www.lean.org/lexicon-terms/jidoka ;
  https://www.lean.org/lexicon-terms/standardized-work ;
  Toyota UK / Lean definitions: https://www.oakland.edu/lean/resources/definitions ;
  Poka-yoke prevention vs detection: https://www.epa.gov/sustainability/lean-thinking-and-methods-tpm ;
  Lean software translation: https://resources.rework.com/libraries/project-management/lean-software-development ;
  https://anatomyit.dev/management/process-improvement/lean-software-development
- Dark factory / sealed QA / digital twin eval:
  https://specstory.com/learning/software-factories/dark-factory (Nov 19 2026) ;
  https://aimodelscompass.com/blogs/dark-software-factory-blueprint (Oct 17 2026) ;
  https://ainativesoftware.engineering/software-factory (Sep 22 2026) ;
  https://github.com/kaanutkuy/local-factory ;
  https://hnrly.github.io/pydantic-ai-factory/evals ;
  https://developer.nvidia.com/blog/use-nvidia-nemo-to-turn-agent-failures-into-tests-and-harness-fixes (Nov 4 2026) ;
  https://huggingface.co/blog/agentic-evals (Nov 23 2026) ;
  https://cloud.google.com/blog/products/data-analytics/a-data-simulator-to-test-agents (Nov 21 2026) ;
  https://softwaremadeclear.com/golden-sets-for-agents (Sep 8 2026) ;
  https://github.com/berdyshevol/sdlc-ai-wiki/blob/main/wiki/concepts/holdout-scenarios.md

## 9. Local artifacts

- `research/freebuff_runs/factory/blind_harness/` (contract, suites, manifest, runner, README)
- `research/freebuff_runs/factory/preflight_gates.py` + `preflight_sample_result.json`
- `research/freebuff_runs/factory/factory_spec_schema.json` + `example_spec.json` + `example_job.py`
- `research/freebuff_runs/factory/factory_telemetry.py` + `FACTORY_TELEMETRY.md` + `factory_telemetry_snapshot.json`
- `research/freebuff_runs/00_FBQ-SOFTWARE_FACTORY_DEEP_DIVE_summary.md` + `.json`
