# Autonomous Quantitative Sports Research, Modeling & Multi-Leg Parlay Platform
## Complete Systems Engineering, Distributed Agent Orchestration & Quantitative ML Specification

> **Target Audience:** Senior systems engineers, distributed-systems architects, machine learning practitioners, and AI-agent builders.  
> **Document Scope:** Exhaustive architectural, algorithmic, operational, and data-engineering specification of an autonomous 24/7 multi-agent quantitative sports research and multi-leg parlay construction platform covering six North American sports (**NBA, NFL, NHL, NCAAB, NCAAF, MLB**).  
> **Abstraction Boundary:** All live execution-venue mechanics and exchange-specific quoting protocols are intentionally abstracted into clean generic interfaces (*live execution layer*, *exchange/sportsbook line feeds*, *protected player-prop markets*, *target payout ladders*) so this specification focuses purely on distributed agent systems, fault-tolerant control-plane design, data engineering, right-tail probability calibration, and statistical rigor.

---

## Executive Abstract

Building an autonomous quantitative research platform powered by AI agents presents two orthogonal failure surfaces that destroy naive implementations:

1. **Systems & Agent-Ops Failure Surface:** Long-running agent fleets silently stall on provider rate limits, enter infinite retry loops that emit healthy heartbeats while producing zero real artifacts ("zombie-alive" daemons), exhaust control-plane RAM via unthrottled local compute, corrupt shared state through concurrent non-atomic file writes, and burn massive LLM token budgets doing deterministic polling that belongs in stdlib Python loops.
2. **Quantitative & Statistical Failure Surface:** When constructing high-multiplier multi-leg parlays (stacking 10–16+ legs targeting multi-tier payout ladders such as 50x–1000x, or 16-leg partial-payout hedge slips), probability errors compound multiplicatively. A 5-percentage-point overconfidence error per leg in the 90% right tail destroys ~50% of true ticket survival probability. Simultaneously, running autonomous agents capable of screening hundreds of thousands of strategy variants per week creates an acute multiple-testing (p-hacking) hazard where lucky noise rapidly masquerades as alpha.

This platform solves both failure surfaces through a strict **two-plane architecture**:
- **An Autonomous 24/7 Research Plane** running on a lightweight **8-vCPU / 15 GiB RAM (0 swap) Linux control plane** that supervises 30+ deterministic zero-token Python daemons, tracks real output velocity rather than PID liveness, cascades LLM workloads across a **4-tier multi-provider failover chain** (Claude CLI -> Freebuff/OpenCode -> DAEX Cloud -> Direct DeepSeek API), and dispatches heavy vectorized sweeps and simulations to remote **200 GB RAM cloud sandboxes (Agent37)** and **GPU pods (Runpod)**. Research workers run with **zero live-execution credentials**, **read-only access to a single historical database**, and a **hard ETL-level chronological holdout seal**.
- **A Human-Gated Live Execution & Tracking Plane** separated by a **6-Gate Anti-False-Positives "Iron Wall"** (mechanism-first hypothesis, cluster/neighborhood stability, real-fee & slippage stress, Benjamini-Hochberg FDR + Deflated Sharpe / forward OOS $t \ge 3.0$ across a full multiple-testing ledger, untouched chronological holdout verification, and single-contract paper-testing + explicit owner sign-off). Live slips are monitored in near-real time via a box-score-verified tracking pipeline publishing to a zero-sign-in mobile-first static frontend.

---

## Table of Contents

1. [Executive Overview, Objective Function & Core Architectural Invariants](#1-executive-overview-objective-function--core-architectural-invariants)
2. [Multi-Agent Topology, Role Specialization & Coordination Protocols](#2-multi-agent-topology-role-specialization--coordination-protocols)
3. [Control Plane, "Always Be Running" (ABR) Supervision & Anti-Zombie Velocity Tracking](#3-control-plane-always-be-running-abr-supervision--anti-zombie-velocity-tracking)
4. [4-Tier Multi-Provider LLM & Distributed Compute Failover State Machine](#4-4-tier-multi-provider-llm--distributed-compute-failover-state-machine)
5. [Data Engineering, Exact Schemas & Multi-Sport Isolation](#5-data-engineering-exact-schemas--multi-sport-isolation)
6. [Mathematical & Algorithmic Specification: Modeling, Calibration & Parlay Survival](#6-mathematical--algorithmic-specification-modeling-calibration--parlay-survival)
7. [The 6-Gate Anti-False-Positives "Iron Wall" & High-Throughput Backtest Funnel](#7-the-6-gate-anti-false-positives-iron-wall--high-throughput-backtest-funnel)
8. [Continuous External Intelligence & Autonomous Discovery Pipelines](#8-continuous-external-intelligence--autonomous-discovery-pipelines)
9. [Live Slip Tracker, Box-Score Post-Check & Automated Disaster Recovery](#9-live-slip-tracker-box-score-post-check--automated-disaster-recovery)
10. [Production Failure Modes & Systems Engineering War Stories](#10-production-failure-modes--systems-engineering-war-stories)

---

## 1. Executive Overview, Objective Function & Core Architectural Invariants

### 1.1 The Joint-Survival Objective Function
Conventional single-leg sports modeling optimizes expected value around the 52.4% break-even threshold (standard -110 vig). Multi-leg parlay construction operates in a completely different mathematical regime: **joint right-tail survival**.

Given a candidate ticket $T = \{L_1, L_2, \dots, L_N\}$ of $N$ binary legs with true marginal win probabilities $p_i = P(L_i = 1)$ and net offered payout multiple $M(T)$ (after venue fees and fill slippage), the ticket's expected value is:

$$\mathbb{E}[\text{ROI}(T)] = P\left(\bigcap_{i=1}^{N} \{L_i = 1\}\right) \cdot M(T) - 1$$

When legs are independent across distinct games, joint survival is $\prod_{i=1}^{N} p_i$. When legs share a game (or league-wide slate factor), joint survival is governed by a copula $C_\theta$ over the marginal survival probabilities:

$$P_{\text{joint}}(T) = C_\theta(p_1, p_2, \dots, p_N)$$

Why right-tail calibration dominates everything else in this system:
- Suppose $N = 12$ independent legs are selected under a nominal floor of $\hat{p}_i = 0.92$, yielding a modeled joint hit probability of $0.92^{12} = 0.3677$.
- If the model suffers from a seemingly modest $-5\%$ right-tail overconfidence bias ($p_i^{\text{true}} = 0.87$), the true joint hit probability collapses to $0.87^{12} = 0.1880$—a **48.9% relative error** that flips a strongly positive-EV parlay deeply negative.
- Conversely, improving true per-leg hit rate in the right tail from $88\%$ to $92\%$ across 12 legs nearly **doubles** ticket survival ($0.88^{12} = 21.6\%$ vs. $0.92^{12} = 36.8\%$).

Therefore, the primary North-Star objective of every research worker, simulator, and calibration pipeline is **maximizing calibrated per-leg hit probability in the 85%–95%+ regime** while accurately modeling cross-leg covariance, blowout benching risk, and pre-tip player availability.

### 1.2 Core Architectural Invariants (Non-Negotiable System Laws)
Every script, daemon, supervisor, and agent prompt enforces six hard invariants:

| # | Invariant | Enforcement Mechanism |
| :--- | :--- | :--- |
| **1** | **Research / Production Air-Gap** | Research daemons and automated LLM workers launch in stripped environments with **zero live-execution API keys**. `FORBIDDEN_CMD` regexes in `fleet_supervisor.py` block order-placement scripts, live model files, and `git push`. |
| **2** | **Production DB Quarantine** | Protected operational SQLite databases (`master.db`, `pm.db`, `snapshots.db`, and all `*-wal`/`*-shm` sidecars) are strictly off-limits to research processes. Only `data/odds_hist.db` is readable, strictly via URI read-only mode (`?mode=ro`) + `PRAGMA query_only = ON`. |
| **3** | **ETL-Level Chronological Holdout Seal** | All historical feature-mart ETL scripts enforce `slate_date_et <= '2026-12-26'`. Games on or after December 27, 2026 are physically absent from research Parquet artifacts, preventing inadvertent lookahead bias. |
| **4** | **Human-in-the-Loop Promotion Gate** | Zero research findings, feature edits, or calibration curves enter live ticket construction or production code without passing Maya's 6-Gate Iron Wall, single-contract paper testing, and explicit human owner approval. Live auto-cash-out remains locked `OFF`. |
| **5** | **Always Be Running (ABR) & Zero Idle Compute** | Deterministic tasks run in zero-token Python loops. LLM queues and cloud compute lanes are continuously monitored and refilled whenever queue depth drops below configured floors; zombie lanes are auto-healed via multi-provider failover. |
| **6** | **Strict Sport Isolation** | Core scope is strictly six sports (NBA, NFL, NHL, NCAAB, NCAAF, MLB; no soccer, tennis, or UFC). Datasets, features, models, calibration curves, and walk-forward splits are strictly isolated per sport. |

### 1.3 System Architecture Topology Diagram

```text
+==========================================================================================+
|                              HUMAN OWNER (Gated Control)                                 |
|  * Explicit approval required for: live model promotions, live ticket placement,          |
|    cash-out toggle changes, external messages, and bank actions                          |
|  * Consumes: 08:00 PT Daily Morning Brief + Mobile-First Live Slip Tracker Static Webapp |
+============================================+=============================================+
                                             |
                   +-------------------------+-------------------------+
                   |                                                   |
                   v                                                   v
+-----------------------------------------+       +----------------------------------------+
|   HUMAN-GATED LIVE EXECUTION PLANE      |       |   24/7 AUTONOMOUS RESEARCH PLANE       |
|   (Isolated Credentials / Audit Locks)  |       |   (Zero Live Keys / Read-Only DB)      |
|                                         |       |                                        |
|  1. Pregame Availability Pipeline       |       |  [Control Plane: 8 vCPU / 15 GiB RAM]  |
|     - NBA Official Injury PDFs (30m ET) |       |  * fleet_supervisor.py (120s tick)     |
|     - ESPN Injuries & Scoreboards       |       |    - 30+ deterministic Python daemons  |
|     - DailyFaceoff NHL Goalie Confirm   |       |    - MemAvailable >= 3.0 GiB guardrail |
|  2. Leg Provenance & Pre-Flight Gates   |       |    - Drop-in manifest registries       |
|     - preflight.py / prebet_audit.py    |       |  * progress_tracker.py (600s tick)     |
|     - Immutable pre-bet JSON snapshots  |       |    - Counts real artifacts, not logs   |
|  3. Parlay Constructor & Exposure Guard |       |    - Detects ZOMBIE_ALIVE (>90m stall) |
|     - 90%+ target / 85%+ fallback floor |       |  * llm_routine_dispatcher.py (60s tick)|
|     - Anti-ceiling-trap player switch   |       |    - Pacific-time scheduled briefs     |
|     - Target payout ladder (50x-1000x)  |       |  * claude_failover.py (4-Tier Cascade) |
|     - 16-leg Hedge slip generator       |       |    - T0: Claude Architect Queue        |
|  4. Live Slip Tracker & Box-Score Check |       |    - T1: Freebuff / OpenCode Dual-Claim|
|     - compute.py -> stat_check.py       |       |    - T2: DAEX Cloud Queue              |
|     - tracker_prepare.py (secret scan)  |       |    - T3: Direct DeepSeek API (capped)  |
|     - Commit-SHA cache-busted Frontend  |       |                                        |
+-----------------------------------------+       |  [Off-Box Heavy Compute Tiers]         |
                     ^                            |  * Agent37 Tier-2 (200 GB RAM, ~3c/run)|
                     |                            |    - Million-scale vectorized sweeps   |
                     |  Promotion ONLY via:       |    - Play-by-Play V2 Simulator         |
                     |  6-Gate Iron Wall ->       |    - 6,000-10,000-agent Sandbox League |
                     |  PAPER_TEST_READY.md ->    |  * Runpod GPU Pods (PyTorch / MC / GNN)|
                     |  Single-Contract Paper ->  |  * DAEX Cloud Parallel VMs             |
                     |  Explicit Owner "YES"      |  * Browser Parallel Lanes (Claude Duet)|
                     +----------------------------+----------------------------------------+
```

---

## 2. Multi-Agent Topology, Role Specialization & Coordination Protocols

### 2.1 Why Federated Adversarial Agents Beat Monolithic Prompts
A single general-purpose agent tasked with generating hypotheses, writing backtests, auditing its own results, and managing infrastructure suffers from three structural pathologies:
1. **Context Window Pollution:** Mixing live slate injury logs, daemon health metrics, and statistical backtest code degrades reasoning quality and increases token cost quadratically.
2. **Self-Confirmation Bias:** An agent that writes a backtest script is strongly biased toward rationalizing its own edge rather than hunting for subtle fee bugs, data leaks, or survivorship bias.
3. **Single-Provider Bottleneck:** Tying every function to one LLM provider causes total system freeze whenever a rolling 5-hour or weekly quota cap is reached.

The platform resolves this with a **hierarchical, role-specialized multi-agent organization** governed by explicit charters (`ORG_CHART_AND_KPIS.md`, `BLAINE_STANDING_ORDERS.md`, `CLAUDE_TWIN_RUNBOOK.md`) and enforced adversarial separation.

### 2.2 Complete Roster of Specialist Agents & Research Teams

#### Layer A: Executive & Operational "Twin" Coordination
| Agent / Role | Execution Surface | Cadence | Primary Inputs | Primary Outputs & Write Scope |
| :--- | :--- | :--- | :--- | :--- |
| **Primary Orchestrator (Co-Head Coach)** | Owner chat interface + box shell | On-demand + 08:00 PT Morning Brief | `BLAINE_STANDING_ORDERS.md`, `DREAM_JOURNAL.md`, `PAPER_TEST_READY.md`, `FLEET_HEALTH.md` | Direct owner briefs, gated live ticket orchestration (only on explicit request), high-level task delegation. |
| **Claude Operational "Twin" (Fleet COO)** | Persistent `tmux` (`claude-rc`) + 8 parallel background workers (`run_claude_parallel.py`) + drain loop (`run_claude_architect.py`) | Continuous 24/7 | `research/claude_architect/queue.json`, `CLAUDE_TWIN_RUNBOOK.md`, `research/feature_mart/` | `research/claude_architect/reports/*.md`, code/experiment specs. **Automated workers are strictly research-only** (no live orders, no live model edits). |
| **Owner-CEO Proxy (`blaine_clone_247.py`)** | Zero-primary-LLM Python loop + failover LLM | Every 210 min (`--interval-min 210`) + nightly reviews | `BLAINE_STANDING_ORDERS.md`, team KPI logs, `PROGRESS_VELOCITY.md` | `research/dreamer/blaine_clone_state.json`, `BLAINE_CLONE_LOG.md`, nightly board meeting chair directives. Audits whether teams are thinking 1000x too small or leaving paid compute idle. |
| **Sora (Roadmap Architect & Nightly Dreamer)** | `nightly_dreamer_loop.sh` | Nightly | Daily grading reports, `hypothesis_families.jsonl`, `ALPHA_DIGEST.md` | `research/dreamer/ROADMAP.md`, `DREAM_JOURNAL.md`, `ARCHITECTURAL_RFCS.md`, `CONTRARIAN_BACKLOG.md` (3 non-consensus cross-domain hypotheses/night). |

#### Layer B: Six Functional Research & Engineering Teams (Hard KPI-Driven)
| Team | Lead Persona | Mission | Hard KPIs | Write Scope |
| :--- | :--- | :--- | :--- | :--- |
| **1. Alpha & Simulation** | **Devon** (Builder) | Million-scale vectorized sweeps, Play-by-Play V2 joint game-script simulators, positive-correlation stacks, 1Q/1H/1P engines on Agent37 & Runpod. | $\ge 100\text{k–}1\text{M}+$ hypotheses screened/week; real-fee OOS $t \ge 3.0$ survivors; Brier/calibration lift in 85–95%+ band. | `research/sim_v2/`, `research/strategy_lab/`, `research/agent37_fleet/` |
| **2. Red-Team, Risk & Audit** | **Maya** (Prosecutor) | Adversarial auditing. Runs the Betting Courtroom (`PROMOTE / FIX / KILL`) and Bug-Bounty Hunter to break Devon's math before paper testing. | 0 fee/leakage/holdout violations; 100% multiple-testing FDR accounting; pre-bet & post-mortem audit accuracy. | `research/dreamer/hypothesis_families.jsonl`, `research/bugs/`, `research/risk_bankroll/` |
| **3. Execution & Payout Optimization** | **Kai** (Trading-Floor Sniper) | Maximizes $\text{True Joint Prob} \times \text{Net Payout Multiple}$, eliminates placement stalls, models pricing drift, paper-tests rollover ladders & shadow live cash-out curves. | Payout capture %, shadow cash-out EV vs. hold baseline, 0 stalled placements. | `research/pricing_monitor/` (pricing drift reports), `research/live_tracker/cashout_monitor/` (shadow-only) |
| **4. Intel, Data & Tool-Scout** | **Nadia** (Bloodhound) | 24/7 open-web sniper scanner (arXiv, GitHub, Reddit, Substacks, podcasts, beat-writer RSS), injury/goalie freshness audits, ranked tool wishlist. | Top-decile discoveries converted to backtests/week; 0 missed OUT/goalie scratches; ROI-per-dollar tool ranking. | `research/alpha_scanner/`, `research/sandbox_league/TOOL_SCOUT.md`, `research/data_guardian/` |
| **5. Sandbox & Evolution** | **Marcus** (Arena Director) | Operates the 6-pod (scaling to 6k–10k agents on Agent37) Pro Bettor Paper-Trading League, Sharp-vs-Book Arena, Time-Machine Replay Dojo, Genetic Mutation Lab. | Top-pod paper Sharpe & growth; genetic offspring OOS lift over parents; strategies promoted to `PAPER_TEST_READY.md`. | `research/sandbox_league/`, `research/shadow_arena/` |
| **6. Systems, Uptime & Efficiency** | **Sam** (SRE) | 99.9% non-primary-LLM daemon uptime, shared Parquet feature mart, hypothesis-hash dedup, two-stage funnel, RAM/disk guardrails, midnight Freebuff reset. | $\ge 99\%$ fleet uptime; 0 duplicate dead-end runs; $\ge 10\text{x}$ Parquet load speedup; `MemAvailable >= 3 GiB`. | `research/ops/`, `research/feature_mart/` |

#### Layer C: Operational Domain Specialists (Daily Slate & Hygiene)
- **Sport Specialists (NBA, NFL, NHL, NCAAB):** Maintain sport-isolated feature definitions, calibration boards (`research/calibration/`), and slate matchup evaluations.
- **Injury & Lineup Watcher (`research/availability/auto_pass.py`, `nba_injury_scheduler.py`, `nhl_goalie_pretip.py`):** Polls official NBA 30-minute injury PDF editions, ESPN injury endpoints, and DailyFaceoff starting goalies.
- **Officials & Context Analyst:** Tracks referee/umpire foul/penalty rates, team pace, back-to-back fatigue, travel, and venue effects.
- **Correlation & Right-Tail Calibration Specialists:** Quantify same-game leg covariance, blowout benching hazard, and right-tail reliability drift (`research/blowout/`, `research/cal89/`, `research/calibration_board.md`).
- **Leg Provenance & Pre-Flight Verifiers (`research/preflight/preflight.py`, `prebet_audit.py`):** Read-only pre-bet gates verifying every leg's data lineage, pricing freshness, availability status, and exposure compliance.
- **Results, Grading & Loss Post-Mortem Agents (`grader_scheduler.py`, `forward_tracker_daily_grading`):** Grade every settled leg against official box scores and run structured loss reviews checking matchup, blowout margin, back-to-back status, usage shifts, and hot/cold streaks.
- **Chief of Staff & Memory/Instruction Auditor (`research/chief_of_staff/`, nightly instruction review):** Sweeps all `research/*/STATUS.md` files 3x daily (07:00, 13:00, 19:00 PT) to detect stalled work, conflicting tasks, or standing-order drift.

### 2.3 Shared-Filesystem Coordination & Concurrency Control
Because dozens of independent Python daemons and parallel LLM CLI workers operate concurrently on one Linux filesystem without a heavyweight message broker (no Kafka/RabbitMQ overhead on a 15 GiB box), the platform enforces **POSIX concurrency primitives** to eliminate race conditions and split-brain state:

1. **Atomic File Replacement (`tmp -> os.replace`):**
   Every state file, health report, manifest, and tracker JSON (`FLEET_HEALTH.json`, `PROGRESS_VELOCITY.json`, `watchdog_state.json`, `latest.json`, `live_tracker.json`) is written to a PID-scoped temporary file (e.g., `latest.json.<pid>.tmp`) and promoted via `os.replace(tmp, target)`. Because `os.replace` maps to an atomic POSIX `rename(2)` syscall on the same filesystem, readers never observe half-written or truncated JSON.
2. **Advisory File Locking (`fcntl.flock`):**
   - `fleet_supervisor.py` acquires an exclusive non-blocking lock (`LOCK_EX | LOCK_NB`) on `research/ops/fleet_runtime/supervisor.lock` so duplicate supervisor instances exit cleanly.
   - `llm_routine_dispatcher.py`, `claude_failover.py`, and the 8 parallel Claude workers coordinate all mutations to `research/claude_architect/queue.json` under a single shared lockfile (`/tmp/claude_architect_claim.lock`).
   - `publish_tracker.sh` acquires `/tmp/betting-streamlit-git.lock` before staging/committing tracker updates so concurrent runs never corrupt git index state.
3. **Atomic Directory-Move Leasing (Lock-Free Queue Claiming):**
   File-based worker queues (`research/freebuff_runs/queue/`, `research/daex_cloud/queue/`) use atomic `rename(2)` from `queue/<job>` into `queue/launched/<job>` (or `dispatched/<job>`). If two workers race on the same prompt file, exactly one `os.rename()` succeeds and the loser receives `FileNotFoundError` and moves to the next file—zero double execution without a database.
4. **Append-Only JSONL Ledgers:**
   Audit logs and multiple-testing registries (`hypothesis_families.jsonl`, `dispatch_ledger.jsonl`, `failover_ledger.jsonl`, `progress_alerts.jsonl`, `combo_ledger.jsonl`) are strictly append-only newline-delimited JSON. Readers tolerate partial trailing lines gracefully, and historical records are immutable.
5. **Scoped Local-Only Git Commits:**
   Automated research agents may only commit their own newly created artifacts locally using `git commit --only -m "<msg>" -- <files>` and are strictly prohibited from running `git push` or modifying tracked production scripts.

### 2.4 Two-Way Operational "Twin" Architecture & Scheduled Routine Dispatch
To keep coordination running 24/7 with zero dependency on the primary interactive agent, `research/ops/llm_routine_dispatcher/llm_routine_dispatcher.py` runs a lightweight 60-second stdlib loop that dispatches scheduled Pacific-Time research and coordination briefs into the non-primary queues:

| Routine Key | Schedule (PT) | Target Lane | Priority | Core Function |
| :--- | :--- | :--- | :--- | :--- |
| `overnight_improvement` | `01:30` | Claude | 2 | Analyzes settled leg failure modes, near-misses, inverse lines; proposes 5–10 falsifiable improvements. |
| `nightly_instruction_review` | `03:00` | Claude | 2 | Audits 24h fleet behavior vs. `BLAINE_STANDING_ORDERS.md`; flags contradictions or stall-inducing rules. |
| `edge_research` | `06:15`, `15:15` | Freebuff | 2 | Converts alpha-scanner/edge-scout leads into leak-free walk-forward leg-hit-rate hypotheses. |
| `chief_of_staff_sweep` | `07:00`, `13:00`, `19:00` | Claude | 2 | Reads all `STATUS.md` files and daemon mtimes; surfaces bottlenecks, duplicates, and owner decisions. |
| `web_research` | `08:30`, `20:30` | Freebuff | 2 | Synthesizes deterministic crawler outputs (Reddit, X, podcasts, hidden sharps) into testable ideas. |
| `top_bets_prep` | `09:00` | Claude | 1 | **Draft-only** shortlist of highest-hit-rate candidate legs across 50x–1000x tiers with caveats. |
| `bet_check_10am` | `10:00` | Claude | 1 | Read-only audit of derived exposure logs, feed freshness, and grading gaps. |
| `strategy_lab` | `11:30` | Freebuff | 2 | Walk-forward comparisons of parlay construction rules (leg count, correlation caps, anchor/booster mix). |
| `dabble16_prep` | `14:45` | Claude | 1 | **Draft-only** 16-leg diversified slate prep, timed after ~2:30 PM PT NHL goalie/injury updates. |

**Dispatcher Guardrails:**
- Checks `MemAvailable >= 3072 MiB` before enqueuing.
- Enforces bounded pending caps (`MAX_PENDING_LLMR_CLAUDE = 4`, `MAX_PENDING_LLMR_FB = 3`) so backlog never piles up during outages.
- Supports a `CATCHUP_HOURS = 14` window: if the host restarts after missing a scheduled slot by $< 14$ hours, the missed routine is still dispatched once.
- Prepends an immutable `GUARD` safety preamble to every brief prohibiting live orders, live code edits, protected DB reads, and post-cutoff (`> 2026-12-26`) backtest contamination.

### 2.5 The Prompt Compiler & `EE²` (5-Axis Recursive Extrapolation) Methodology
To prevent agents from running narrow, low-leverage tests ("5-idea nibbling"), every new research idea or winning mechanism passes through two cognitive amplification protocols defined in `CLAUDE_TWIN_RUNBOOK.md`:

#### A. The `EE²` 5-Axis Recursive Extrapolation Protocol
Whenever a strong edge, bug fix, or structural insight lands, agents automatically expand it across five orthogonal axes before writing backtest specs:
1. **Horizontal Axis:** Generalize across all 6 core sports, all time periods (`1Q`, `1H`, `1P`, `F5`, full game), and all slip structures (multi-tier payout ladders, 16-leg hedge slips, rollover ladders).
2. **Vertical Axis:** Trace the insight through every layer of the stack (`Data Ingestion -> Opportunity-Volume Simulation -> Right-Tail Calibration -> Market Pricing -> Portfolio Optimization -> Live Tracking -> Post-Mortem Audit`).
3. **Mirror / Inverse Axis:** Explicitly test the opposite side of every mechanism. *Example:* If an NBA favorite leading by 18+ points in Q4 causes starter minutes truncation (hurting starter `Over` props), the mirror hypothesis tests whether trailing-team starters or garbage-time bench scorers exhibit mispriced `Over` lines—or whether high-spread games create systematic `Under` value on favorite star ceilings.
4. **Second-Order Market Reaction Axis:** Model *why* sportsbooks/market-makers currently misprice the effect (e.g., static full-game projections ignoring conditional blowout truncation) and predict how pricing models will adapt once exposed.
5. **Self-Compounding Automation Axis:** Convert every validated insight into a zero-LLM-token recurring Python monitor/feedback loop so the platform continuously harvests the signal without manual prompting.

#### B. Automatic Prompt Compiler
Before any spec is dispatched to Freebuff, Claude, Agent37, or DAEX, it is compiled into a dense, falsifiable specification:
1. **Sharpen Target:** Convert vague intent into explicit quantitative KPIs (fee-adjusted OOS $t \ge 3.0$, Brier lift in 85–95%+ bin, opportunity-volume MAE).
2. **Embed `EE²` Axes:** Automatically attach horizontal, vertical, and inverse-side test requirements.
3. **Inject Hard Guardrails:** Automatically embed Maya's 6-Gate Iron Wall, `dedup_and_funnel.py` SHA-256 hash checks, Parquet feature-mart paths, 50k–250k Stage-1 grid caps, protected-DB quarantine, and the `<= 2026-12-26` holdout lock.
4. **Token Compression:** Strip conversational filler to maximize signal-to-token efficiency.

### 2.6 Incentive Structure, Peer Challenge Board & Compute Reallocation
To counteract AI-agent complacency, teams are scored every 24 hours (Daily Micro-Review) and every 72 hours (Team KPI Review) in `research/dreamer/REVIEWS/`:
- **Compute Priority Allocation:** Top-performing teams and Sandbox League pods earn first-in-line priority on Agent37 Tier-2 (200 GB RAM) and Runpod GPU bursts, plus an expanded open-exploration budget (up to 25% vs. standard 15%).
- **Hall of Fame (`HALL_OF_FAME.md`):** Strategies surviving Maya's `t >= 3.0` real-fee audit earn permanent Hall of Fame weighting and 2x paper-bankroll allocation in the Sandbox League.
- **Bottom-Performer Retooling:** Any team or pod finishing at the bottom of two consecutive 72-hour reviews loses compute share and undergoes a mandatory Sora + Maya architectural retooling pass.
- **Trading-Floor Peer Challenge Board (`TRADING_FLOOR_BOARD.md`):** Leads post 1–2 direct, zero-fluff challenges per night calling out weak assumptions or competing on OOS Sharpe/calibration.

---

## 3. Control Plane, "Always Be Running" (ABR) Supervision & Anti-Zombie Velocity Tracking

### 3.1 Control-Plane Hardware Profile & Resource Envelope
The shared persistent Linux box runs a deliberately lean footprint:
- **CPU:** 8 vCPUs (`nproc = 8`)
- **RAM:** 15 GiB physical memory, **0 B swap** (`free -h` confirms zero swap; OOM-killer fires immediately if memory is exhausted)
- **Role:** Pure orchestration, lightweight data capture, ETL, and live slip tracking. Heavy vectorized backtests (200 GB RAM) and GPU training never run locally.

**Hard Memory & Disk Guardrails (`fleet_supervisor.py`):**
- **RAM Floor (`ram_floor_gib = 3.0`):** Every 120 seconds, the supervisor parses `MemAvailable:` from `/proc/meminfo`. If `MemAvailable < 3.0 GiB`, non-critical daemon spawns and non-paid queue feeders are paused automatically while critical capture and live-tracking loops remain protected.
- **Large Stale File Scanner (`large_stale_scan`):** Every 30 minutes (`1800s`), scans `/workspace` (skipping `.git`, `node_modules`, browser profiles, and all `PROTECTED` DB regex matches) for files $> 500\text{ MB}$ older than 24 hours, writing a report-only manifest to `BACKUP_BOT_LARGE_STALE.json`. Nothing is ever auto-deleted by the supervisor.

### 3.2 Complete Inventory of Supervised Daemons (`fleet_manifest.json`)
All deterministic scraping, grading, availability polling, tracking, and queue-driving workloads are offloaded from LLM turns into **29+ core registered daemons** (plus dynamic drop-ins in `fleet_manifest.d/*.json` and auto-discovered shell supervisors):

| # | Daemon Name | Script / Command | Category | Heartbeat / Stall Limit | Critical |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | `capture_game_lines_main` | `scripts/capture_game_lines.py --loop --interval 300` | Market Capture | `data/raw/game_lines_capture` (45m) | Yes |
| 2 | `capture_game_lines_cbb` | `scripts/capture_game_lines.py --db .../cbb_game_lines.sqlite3 --sports CBB --loop --interval 300` | Market Capture | `data/raw/cbb_game_lines_capture` (45m) | Yes |
| 3 | `ncaab_capture_asks_loop` | `research/ncaab/capture/run_loop.sh` | Market Capture | `capture.log`, `loop.out` (90m) | Yes |
| 4 | `ncaab_forecast_loop` | `research/ncaab/capture/forecast_loop.sh` | Forecasting | `forecast_loop.out`, `forecasts/` (300m) | Yes |
| 5 | `cbb_daily_collect_loop` | `research/cbb/daily_collect_loop.sh` | Data ETL | `cbb_daily_collect.log` (600m) | Yes |
| 6 | `cfb_daily_collect_loop` | `research/cfb/daily_collect_loop.sh` | Data ETL | `cfb_daily_collect.log` (600m) | No |
| 7 | `live_game_ingame_capture` | `research/live_game/capture/capture_ingame.py` (20s loop, `nice -n 10`) | Live Capture | Stopfile-gated (`STOP`) | Yes |
| 8 | `market_refresh_loop` | `scripts/market_refresh_loop.sh` (exchange line feed sync) | Market Capture | Continuous loop | Yes |
| 9 | `streamlit_tracker_loop` | `/workspace/betting-streamlit/tracker_loop.sh` | Live Tracking | `tracker_loop.log`, `live_tracker.json` (20m) | Yes |
| 10 | `cbb_shadow_grade_supervisor` | `research/ncaab/pyloop/supervisor.sh` | Shadow Grading | `status.json`, `loop.log` (150m) | Yes |
| 11 | `forward_tracker_daily_grading` | `research/ops/paused_routines_pyloops/daily_grading_supervisor.sh` | Grading | `daily_grading.log` (1560m) | No |
| 12 | `grader_scheduler` | `research/codex_manager/grader_scheduler.py` | Grading | Continuous scheduler | No |
| 13 | `nba_injury_scheduler` | `research/codex_manager/nba_injury_scheduler.py` | Availability | Official NBA PDF 30m editions | No |
| 14 | `nhl_goalie_pretip` | `scripts/nhl_goalie_pretip.py --loop` | Availability | Pre-tip confirmed goalie poll | No |
| 15 | `sharp_wallet_monitor` | `paused_routines_pyloops/sharp_wallet_supervisor.sh` | Intel | `sharp_wallet.log` (35m, `restart_on_stall`) | No |
| 16 | `alpha_scanner_loop` | `research/alpha_scanner/run_alpha_scanner_loop.sh` | Intel | `alpha_scanner.log` (80m, `restart_on_stall`) | No |
| 17 | `hidden_sharp_crawler_loop` | `research/alpha_scanner/run_hidden_sharp_loop.sh` | Intel | `hidden_sharp_crawler.log` (80m, `restart_on_stall`) | No |
| 18 | `llm_routine_dispatcher` | `research/ops/llm_routine_dispatcher/supervisor.sh` | Orchestration | `heartbeat.json` (30m) | No |
| 19 | `freebuff_nonstop_daemon` | `research/freebuff_runs/nonstop_daemon.py` | LLM Worker | `nonstop_daemon.log` (30m) | Yes |
| 20 | `opencode_daemon` | `research/freebuff_runs/opencode_daemon.py` | LLM Worker | `opencode_daemon.log` (30m) | Yes |
| 21 | `claude_architect_drain_loop` | `run_claude_architect.py --once --cooldown-min 1 --max-runs-5h 24` | LLM Worker | `drain_loop.log` (120m) | Yes |
| 22 | `claude_zero_idle_watchdog` | `research/claude_architect/zero_idle_watchdog.py` | Queue Refill | `zero_idle_watchdog.log` (15m) | Yes |
| 23 | `daex_247_daemon` | `research/daex_cloud/daex_247_daemon.py` | Cloud Compute | `daex_247_daemon.log` (30m) | Yes |
| 24 | `agent37_247_daemon` | `research/agent37_fleet/agent37_247_daemon.py` | Cloud Compute | `daemon_state.json` (30m) | Yes |
| 25 | `model_continuous_supervisor` | `research/model_continuous/supervisor.sh` | Research Loop | `supervisor.log` (90m) | No |
| 26 | `nightly_dreamer_loop` | `research/dreamer/nightly_dreamer_loop.sh` | Research Loop | Nightly pass | No |
| 27 | `blaine_clone_247` | `research/ops/blaine_clone_247.py --loop --interval-min 210` | Audit Proxy | `blaine_clone_state.json` (480m) | No |
| 28 | `ops_alert_watchdog` | `research/ops/watchdog.py --loop` | Alerting | Continuous | No |
| 29 | `backup_ensure_running_loop` | `/workspace/backups/run/ensure_running_loop.sh` | Backup | Continuous | No |
| 30+ | Drop-ins (`fleet_manifest.d/*.json`) | e.g., paid-lane refill watchdog (`lane_refill_watchdog.py`) | Cloud Refill | Dynamically merged every 120s | Dynamic |

### 3.3 `fleet_supervisor.py` Control Loop Engineering
`research/ops/fleet_supervisor.py` (pure Python stdlib, ~844 lines, zero LLM tokens) executes a deterministic reconciliation loop every **120 seconds**:

1. **Manifest Merge & Auto-Discovery:**
   Loads `fleet_manifest.json`, merges all `fleet_manifest.d/*.json` drop-ins (allowing subsystems to register new daemons/feeders without editing the master manifest), and scans `/proc` for any unregistered `research/*/supervisor*.sh` shell scripts, adding them in `monitor_only: true` mode so nothing runs invisibly.
2. **Two-Stage `/proc` Liveness Verification:**
   - Primary match: Reads `/proc/<pid>/cmdline` (null-byte separated) for every running PID and matches against `match` / `alt_match`, explicitly ignoring `pgrep`/`grep` transient shells and `fleet_supervisor` itself.
   - Fallback pidfile check: For supervisors invoked with relative paths (e.g., `bash run_watchdog.sh`), reads the pidfile and validates that `/proc/<pid>` exists **and** that either `/proc/<pid>/cmdline` or `os.readlink(/proc/<pid>/cwd)` matches the registered daemon—eliminating false positives from Linux PID recycling.
3. **Exponential Backoff & Crash-Loop Protection:**
   Dead daemons are restarted via `subprocess.Popen(..., start_new_session=True, stdin=DEVNULL)` only after passing `safe_cmd(cmd)` (blocks `FORBIDDEN_CMD`) and `backoff_ok(state, name)`:
   - Rolling 1-hour restart window capped at **`MAX_RESTARTS_PER_HOUR = 5`**.
   - Exponential backoff starting at **`BACKOFF_BASE = 120s`** up to **`BACKOFF_MAX = 1800s`** (30 min).
4. **Descendant-Safe Stall Detection:**
   For heartbeats pointing to directories (such as high-volume capture folders), `newest_mtime()` intentionally checks only the directory's own `mtime` (which updates on entry add/remove/rename) rather than running `os.scandir()` over thousands of files, preventing disk I/O stalls. Daemons opted into `restart_on_stall: true` are only restarted if `heartbeat_age_min > stall_min` **and** `descendants(pid)` shows no active child worker process currently executing.
5. **Queue Floor Enforcement & Cooldowns:**
   Monitors all 6 queues (`freebuff`, `opencode`, `claude_architect`, `daex`, `agent37`, `runpod`). If `depth < floor` or `(busy == 0 and idle_min >= 10)`, triggers the configured refill mechanism (`write_freebuff_md`, `write_opencode_txt`, `cmd`, or `feeder_only`) subject to a **600-second refill cooldown**. Paid lanes (`paid: true`) are strictly `feeder_only`—the supervisor itself never directly spends money or launches remote sandboxes.

### 3.4 Anti-Zombie Velocity Tracking (`progress_tracker.py` -> `PROGRESS_VELOCITY.md`)
**The Core Problem with Heartbeats:** Standard process supervisors equate "PID alive + heartbeat updated" with "healthy." In LLM agent fleets, a daemon can run for 8 hours updating `heartbeat.json` every 60 seconds while hitting HTTP 429 rate limits on every attempt—producing **zero actual research**.

`research/ops/progress_tracker.py` solves this by measuring **artifact throughput**:
- **Strict Real-Artifact Filter:** Walks each lane's output roots (bounded by `maxdepth`) and collects file `mtime`s only for genuine research outputs (`.md`, `.json`, `.csv`, `.jsonl`, `.parquet`, `.txt`), explicitly stripping:
  - `SKIP_DIRS = {"__pycache__", "queue", "launched", "prompts", ".git"}`
  - `SKIP_SUFFIX = (".log", ".out", ".pid", ".lock", ".tmp", ".pyc", ".claim.json")`
  - `SKIP_NAMES = ("heartbeat", "status.json", "state.json", ".lock")`
- **Rolling Velocity Windows:** Computes real artifact counts across `Last 1h`, `Last 6h`, `Last 24h`, and `Since Midnight PT`, alongside `minutes_since_last_artifact`, `process_alive`, and `work_waiting` (queue depth). For `claude_architect`, it additionally parses `completed_pt` timestamps from `queue.json` to track true job completions rather than file churn.
- **5-State Lane Classification:**
  ```python
  zombie = (
      process_alive is True
      and work_waiting > 0
      and (minutes_since_last_artifact is None or minutes_since_last_artifact > 90)
  )
  status = (
      "ZOMBIE_ALIVE" if zombie else
      "DEAD"         if process_alive is False else
      "PRODUCING"    if artifacts_1h > 0 else
      "SLOW"         if minutes_since_last_artifact <= 90 else
      "IDLE_NO_RECENT_OUTPUT"
  )
  ```
- **Closed-Loop Self-Healing (`heal(lanes)`):** Whenever any LLM lane (`claude_architect`, `freebuff_opencode`, `daex_cloud`) enters `ZOMBIE_ALIVE`, `progress_tracker.py` appends a structured alert to `progress_alerts.jsonl` and immediately invokes `claude_failover.run_failover(dry=False)` to reroute stuck briefs down the failover chain.

---

## 4. 4-Tier Multi-Provider LLM & Distributed Compute Failover State Machine

### 4.1 Exact Health Probes & Failover Transitions (`claude_failover.py`)
Running 24/7 autonomous LLM research on flat-rate and metered subscriptions inevitably collides with provider-specific rolling rate limits (e.g., 5-hour caps, weekly token ceilings, or transient backend throttling). `research/ops/llm_routine_dispatcher/claude_failover.py` implements a deterministic, zero-human-intervention **4-tier failover state machine** that ensures research and coordination briefs never stall.

```text
                       [Incoming Brief: LLMR-* or Research Spec]
                                          |
                                          v
    +-------------------------------------------------------------------------+
    | TIER 0: Claude Architect Queue (research/claude_architect/queue.json)   |
    |                                                                         |
    | Health Probe claude_health():                                           |
    |  UNAVAILABLE if ANY condition holds:                                    |
    |   1. !workers_alive (neither run_claude_parallel.py nor drain loop)     |
    |   2. backoff_until_epoch > now  AND  completions_30m == 0               |
    |   3. rate_limit_hits_30m > 0    AND  completions_30m == 0               |
    |   4. len(rate_limited_items) > 0 AND completions_30m == 0               |
    |   5. any LLMR-* queued > 20 min AND  completions_20m == 0               |
    |   6. pending > 0 AND completions_30m == 0 AND last_done > 45 min ago    |
    +------------------------------------+------------------------------------+
                                         | UNAVAILABLE
                                         v
    +-------------------------------------------------------------------------+
    | TIER 1: Freebuff / OpenCode Dual-Claim Queue                            |
    | File: research/freebuff_runs/queue/00_FBQ-LLMR-<id>.txt                 |
    |                                                                         |
    | Dual-Claim Naming Protocol:                                             |
    |  * Freebuff nonstop_daemon claims any *.md / *.txt                      |
    |  * OpenCode daemon claims *.txt with prefix FBQ-/SLQ-/DISC-/GH-/XRES-   |
    |  * Naming "00_FBQ-LLMR-*.txt" makes the brief claimable by BOTH daemons |
    |    and sorts lexicographically ahead of normal backlog jobs!            |
    |  * Bounded spill: MAX_PENDING_FB_LLMR = 6, MAX_SPILL_PER_CYCLE = 4      |
    |                                                                         |
    | Health Probe freebuff_health(): checks nonstop_daemon + opencode_daemon |
    | liveness, backoff_until, *.status.json limit_seen, opencode_usage.json  |
    +------------------------------------+------------------------------------+
                                         | SATURATED / UNAVAILABLE
                                         v
    +-------------------------------------------------------------------------+
    | TIER 2: DAEX Cloud Queue (research/daex_cloud/queue/00_LLMR-<id>.md)    |
    |  * '00_' prefix sorts ahead of 'auto-*' background research jobs        |
    |  * Shared across all DAEX parallel cloud VM lanes                       |
    |  * Bounded spill: MAX_PENDING_DAEX_LLMR = 4                             |
    +------------------------------------+------------------------------------+
                                         | UNAVAILABLE
                                         v
    +-------------------------------------------------------------------------+
    | TIER 3: Direct DeepSeek API Runner (deepseek_fallback_runner.py)        |
    |  * Stages briefs in llm_routine_dispatcher/deepseek_pending/*.md        |
    |  * Attaches safe derived input excerpts (max 6,000 chars/file,          |
    |    40,000 chars total context); FORBIDDEN regex blocks *.db/-wal/-shm   |
    |  * Hard cost guard: DS_MAX_CALLS_PER_DAY = 12 (Pacific day rolling cap) |
    |  * Writes markdown report -> reports/deepseek_<brief>.md                |
    +-------------------------------------------------------------------------+
```

**Subtle Edge-Case Engineering in the Failover Chain:**
- **Secondary Model Fallback Awareness:** Inside Tier 0, if a fast/experimental sub-model hits its rate limit, workers automatically fall back to the primary Opus model; therefore a sub-model limit alone does *not* mark Tier 0 unavailable unless actual completions drop to zero.
- **Anti-Stampede Bounds:** `MAX_SPILL_PER_CYCLE = 4` (for routine briefs) and `MAX_SPEC_SPILL = 2` (for non-routine research specs) prevent a brief transient blip on Tier 0 from draining the entire queue into lower tiers simultaneously.
- **Dry-Run Chaos Testing:** `claude_failover.py --dry-run --force-claude-down` allows operators to simulate a complete Tier-0 outage and inspect the exact spillover decisions without mutating queues.
- **Browser-Driven Parallel Research (Claude Duet):** Independent of CLI token pools, browser-based parallel research lanes provide an auxiliary reasoning channel when CLI quotas are temporarily exhausted.

### 4.2 Distributed Heavy Compute Offloading & Credit Burn-Rate Optimization
The control plane never executes heavy Monte Carlo loops, multi-season vectorized parameter sweeps, or PyTorch training locally. Instead, heavy compute is orchestrated across three remote tiers by dedicated daemons and refill watchdogs (`research/compute_lanes/lane_refill_watchdog.py` — running on a 180-second loop):

#### 1. Agent37 Tier-2 Cloud Sandboxes (Primary Metered Workhorse)
- **Profile:** High-memory cloud containers (up to **200 GB RAM** per sandbox, `type: "performance"`, parallel batch execution, ~pennies per run).
- **Workloads:** Million-scale NumPy/Parquet vectorized parameter sweeps, Play-by-Play V2 game-script simulators, 20,000-bootstrap + 5,000-permutation inverse-line/near-miss statistical sweeps (`inverse_nearmiss_sweep.py`), and 6,000–10,000-agent Pro Bettor Paper-Trading Sandbox Leagues.
- **Refill State Machine (`agent37_cycle`):**
  - Polls `queue/*.json`, `daemon_state/running/*.json`, and `daemon_state.json`.
  - Harvests completed `output/summary_*.json` files and appends every run's `variants_tested`, `variants_scored`, and `candidates_passing_bootstrap_and_bonferroni` once into the append-only multiple-testing ledger (`multiple_testing_ledger.jsonl`).
  - Checks hard budget stops (`status == "budget_guard"`, estimated cycle spend within margin of hard cycle cap, or balance below minimum floor).
  - If idle and within budget, atomically writes the next shifted-grid wave manifest (`manifests/agent37_inverse_nearmiss_wave<N>.json`, covering `NBA`, `NFL`, `NHL`, `NCAAB`, and `ALL` in parallel with `memory: 16`, `parallel: 5`, `timeout: 14400`) into `queue/` via `tmp -> os.replace`.

#### 2. Runpod GPU Pods (Deep Learning & Heavy Simulation Bursts)
- **Profile:** Remote CUDA GPU pods accessed over key-authenticated SSH (`id_ed25519_runpod`).
- **Workloads:** PyTorch/GNN model training, GPU-accelerated copula Monte Carlo simulations, and multi-wave parallel statistical suites.
- **Refill State Machine (`runpod_cycle`):**
  - SSHes to the registered pod, collects finished sport outputs, and appends results to the multiple-testing ledger.
  - If a suite exited cleanly (`exit_code == 0`), launches the next suite (3 new waves).
  - If a suite died unfinished, relaunches only the unfinished waves (capped at **max 3 retries** per wave to prevent infinite crash loops).
  - If the pod is stopped/unreachable, logs `pod_unreachable` rather than retrying blindly (pod restarts remain explicitly gated).

#### 3. DAEX Cloud Parallel VMs (Flat-Rate / Free Tier 24/7 Lanes)
- **Profile:** Three persistent cloud compute VMs driven by `research/daex_cloud/daex_247_daemon.py` over a dedicated non-protected local bridge (`127.0.0.1:8788`, strictly isolated from any protected ports).
- **Workloads:** Continuous independent backtest waves, strategy-lab sweeps, and Tier-2 LLM spillover execution. Self-replenishes whenever queue depth drops below 3.

#### 4. Prepaid Credit & Flat-Rate Burn-Rate Discipline
- **Flat-Rate First:** Flat-rate subscriptions (Freebuff Pro daily allowances resetting at 00:00 PT, Claude Max, DAEX free lanes) are saturated first before metered cloud lanes are invoked.
- **Prepaid Credit Utilization:** Prepaid GPU balances are targeted strictly at GPU-accelerated workloads so credits never expire unused, while high-RAM vectorized sweeps consolidate onto Agent37 Tier-2 for maximum hypotheses-per-dollar throughput.

---

## 5. Data Engineering, Exact Schemas & Multi-Sport Isolation

### 5.1 Storage Architecture & Access Tiering
The data layer enforces a strict separation between **immutable raw/historical archives**, **pre-computed columnar research marts**, and **quarantined operational databases**:

| Storage Layer | Format & Mode | Access Policy for Research Workers | Purpose |
| :--- | :--- | :--- | :--- |
| `data/odds_hist.db` | SQLite (URI `?mode=ro` + `PRAGMA query_only = ON`) | **Approved Read-Only** | Historical odds, prop lines, events, and API fetch ledger. |
| `research/feature_mart/` | Apache Parquet (`zstd` compressed, Hive-partitioned by sport) | **Primary Research Input** | Pre-computed de-vigged fair probs, pregame flags, and public PBP/stint caches sealed at `<= 2026-12-26`. |
| `data/raw/gap_capture/cbb_game_lines.sqlite3` & `research/cbb/closing_lines.parquet` | SQLite / Parquet | **Sport-Isolated Read-Only** | 4-season NCAAB closing-line archive and continuous 5-minute game-line snapshots. |
| `data/combo_ledger.jsonl` (operational ledger) | Append-only JSONL | **Derived Read-Only / Grading** | Ticket receipts, side asks, model floors, target multiples, and settlement outcomes. |
| `master.db`, `pm.db`, `snapshots.db`, `*-wal`, `*-shm` | Protected Operational SQLite | **STRICTLY QUARANTINED (ZERO ACCESS)** | Protected production runtime state; hard-blocked by regexes and standing orders. |

### 5.2 Exact Schemas of Approved Historical & Research Datasets

#### A. `data/odds_hist.db` (Exact SQLite DDL)
```sql
CREATE TABLE events (
    sport         TEXT,
    event_id      TEXT,
    commence_time TEXT,
    home          TEXT,
    away          TEXT,
    PRIMARY KEY (sport, event_id)
);

CREATE TABLE prop_lines (
    sport         TEXT,
    event_id      TEXT,
    commence_time TEXT,
    home          TEXT,
    away          TEXT,
    snapshot_ts   TEXT,
    book          TEXT,
    market        TEXT,
    player        TEXT,
    line          REAL,
    over_price    REAL,
    under_price   REAL,
    PRIMARY KEY (event_id, book, market, player, snapshot_ts)
);

CREATE TABLE runs (
    run_id  TEXT PRIMARY KEY,
    sport   TEXT,
    run_set TEXT
);

CREATE TABLE ledger (
    id         INTEGER PRIMARY KEY,
    run_id     TEXT,
    ts         TEXT,
    endpoint   TEXT,
    cost       INTEGER,
    remaining  INTEGER,
    used       INTEGER,
    used_delta INTEGER,
    status     INTEGER
);
```

#### B. Shared Parquet Feature Mart (`research/feature_mart/`, built by `build_feature_mart.py`)
Pre-computing `odds_hist.db` into zstd-compressed Parquet eliminates SQLite read contention and delivers **>10x faster load times** on both the control plane and Agent37 sandboxes (full core mart builds in **21.0 seconds**):

| Artifact Path | Rows | Compressed Size | Load Time | Columns & Derived Features |
| :--- | ---: | ---: | ---: | :--- |
| `events.parquet` | 7,275 | 183.5 KB | 48.9 ms | `sport`, `event_id`, `commence_time_utc`, `slate_date_et`, `home`, `away` |
| `odds_event_summary.parquet` | 2,248 | 74.6 KB | 2.1 ms | `sport`, `event_id`, `n_quotes`, `n_books`, `n_markets`, `n_players`, `min_snapshot_ts`, `max_snapshot_ts`, `slate_date_et` |
| `prop_lines/sport=basketball_nba/part-0.parquet` | 480,392 | 4.94 MB | 182.2 ms | 20 cols: raw line + `slate_date_et`, `over_implied_prob`, `under_implied_prob`, `over_fair_novig`, `under_fair_novig`, `vig`, `hours_before_commence`, `is_pregame` |
| `prop_lines/sport=americanfootball_nfl/part-0.parquet` | 144,692 | 1.43 MB | 61.9 ms | Same 20-column standardized schema, Hive-partitioned for sport isolation |
| `prop_lines/sport=icehockey_nhl/part-0.parquet` | 64,828 | 698.5 KB | 23.9 ms | Same 20-column standardized schema, Hive-partitioned for sport isolation |
| `ledger.parquet` / `runs.parquet` | 4,120 / 20 | 140 KB / 2.9 KB | 5.0 ms / 1.0 ms | API credit accounting & ingestion provenance |

Every file's SHA-256 hash, row count, byte size, column list, and `cutoff_slate_date_et` are recorded in `research/feature_mart/manifest.json` so remote cloud workers can verify input integrity before launching a sweep.

#### C. Zero-Cost Public Play-by-Play & Stint Caches (`research/feature_mart/pbp/`)
`build_feature_mart.py --pbp` sequentially ingests free public league APIs into compact Parquet tables to compute the North-Star **Opportunity-Volume** baseline (`opportunity_volume.parquet`):
- **NBA (ESPN Scoreboard + Summary API):** Quarter-by-quarter stint intervals, Q1/Q4 minute splits, blowout-margin minute truncation, FGA/REB/AST/usage per minute.
- **NFL (`nflverse` GitHub Parquet Releases):** Full play-by-play (`play_by_play_{season}.parquet`), snap counts (`snap_counts_{season}.parquet`), air yards, `pass_oe`, red-zone shares, target shares.
- **NHL (Official NHL API v1 Gamecenter + Shift Charts):** Even-strength (EV), power-play (PP), and short-handed (SH) time-on-ice (TOI), shot attempts, SOG, goalie saves, and empty-net intervals.
- **MLB (MLB StatsAPI v1.1 Live Feed):** Pitch counts, times-through-order (TTO) decay, K%/BB%/hard-hit%, bullpen leverage usage.

### 5.3 Multi-Sport Historical Coverage & Strict Isolation
| Sport | Historical Coverage | Isolation & Status |
| :--- | :--- | :--- |
| **NFL** | 28 seasons of game lines + ~3.5 seasons of player props + `nflverse` PBP/snaps | Dedicated feature tables, model weights, calibration board, and walk-forward splits. |
| **NBA** | ~3 seasons of player props + multi-season box scores & ESPN quarter-stint PBP | Isolated pipeline; official 30-minute NBA Injury PDF edition tracking. |
| **NHL** | ~3 seasons of player props + multi-season box scores, shift charts & PBP | Isolated pipeline; mandatory pre-tip DailyFaceoff starting goalie confirmation. |
| **NCAAB** | 4 seasons of closing lines + continuous 5-min ask/line capture & shadow grading | Strictly isolated; **excluded from live parlay tickets by default** while research matures. |
| **NCAAF** | Current-season game lines + daily collection loop | Isolated pipeline; bowl/slate context modeling. |
| **MLB** | Historical MLB StatsAPI archives (off-season modeling) | Isolated pipeline; pitch-count & F5/full-game modeling for upcoming season. |

### 5.4 ETL-Level Holdout Seal & Data-Freshness Guardian
- **Holdout Enforcement:** Every SQL query inside `build_feature_mart.py` converts UTC `commence_time` to `America/New_York` (`slate_date_et`) and filters `slate_date_et <= '2026-12-26'`. Games from December 27, 2026 onward (specifically the **Dec 28–Feb 25 sealed holdout window**) are physically excluded from all research Parquet files.
- **Data-Freshness Guardian (`research/data_guardian/freshness_local.jsonl`):** Monitors timestamps across odds captures, injury feeds, goalie confirmations, and scoreboard syncs, logging feed-age anomalies so pre-flight checks reject stale prices rather than silently betting on outdated lines.

---

## 6. Mathematical & Algorithmic Specification: Modeling, Calibration & Parlay Survival

### 6.1 De-Vigging Sharp Sportsbook Lines & Market Anchoring
Raw two-way sportsbook odds $(o_{\text{over}}, o_{\text{under}})$ in American or decimal format encode both true implied probability and bookmaker overround (vig). Let raw implied probabilities be $q_O = 1 / d_O$ and $q_U = 1 / d_U$, with total booksum $S = q_O + q_U > 1$ (overround $v = S - 1$).

The feature mart and modeling stack evaluate three de-vigging transforms depending on market symmetry and tail extremity:

1. **Multiplicative (Proportional) De-Vigging** (fast baseline in `build_feature_mart.py`):
   $$p_O^{\text{mult}} = \frac{q_O}{q_O + q_U}, \qquad p_U^{\text{mult}} = \frac{q_U}{q_O + q_U}$$
2. **Power Method** (corrects favorite-longshot bias in extreme 85%–95%+ alt-lines by solving for exponent $k > 1$ such that):
   $$q_O^k + q_U^k = 1 \implies p_O^{\text{pow}} = q_O^k, \qquad p_U^{\text{pow}} = q_U^k$$
   In extreme right-tail alternate props (e.g., $-900 / +550$), multiplicative de-vigging systematically *understates* the favorite's true probability because bookmakers load disproportionate vig onto the longshot side. The Power and Shin methods correct this distortion.
3. **Shin's Insider-Trading Model** (models a fraction $z \in [0, 1)$ of informed bettors):
   $$p_i^{\text{Shin}} = \frac{\sqrt{z^2 + 4(1 - z) \frac{q_i^2}{S}} - z}{2(1 - z)}$$

Sharp-book consensus no-vig probabilities serve as the **market anchor prior** $p_{\text{mkt}}$. Model features are evaluated strictly on **incremental information gain over $p_{\text{mkt}}$** (log-odds residual $\Delta \eta = \text{logit}(p_{\text{model}}) - \text{logit}(p_{\text{mkt}})$), preventing the model from wasting capacity re-learning basic player averages already priced into the line.

### 6.2 Opportunity-Volume $\times$ Efficiency Decomposition & Prop Distributions
Modeling raw player counting stats directly conflates **playing time variance** (blowouts, foul trouble, overtime, injuries) with **per-minute efficiency variance**. The V2 simulation architecture decomposes every player prop $Y$ hierarchically:

$$Y \mid V \sim \mathcal{D}(\lambda = V \cdot r, \;\phi), \qquad V \sim \mathcal{P}_{\text{vol}}(\mathbf{x}_{\text{script}}, \mathbf{x}_{\text{team}}, \mathbf{x}_{\text{inj}})$$

where:
- $V$ is **Opportunity Volume** (projected NBA minutes / usage-weighted possessions, NFL snaps / targets / carries, NHL EV+PP TOI, MLB batters faced / pitch count), conditioned on the simulated **game script** (point spread, pace, blowout probability, overtime probability, and vacated usage when teammates are ruled `OUT`).
- $r$ is the player's **matchup-adjusted efficiency rate** (stat per opportunity, adjusted for opponent defensive rating, pace, referee foul rate, and home/away/B2B rest splits).
- $\mathcal{D}$ is the sport- and stat-specific conditional count distribution:
  - **Low-count discrete stats (NHL Goals, NHL Assists, NBA Blocks/Steals, NFL TDs):** **Negative Binomial** (or **Zero-Inflated Negative Binomial**) to capture overdispersion $\text{Var}(Y) = \mu + \mu^2 / \kappa$ and zero-inflation when a player sees reduced usage:
    $$P(Y = y) = \pi_0 \mathbb{I}(y=0) + (1 - \pi_0) \frac{\Gamma(y + \kappa)}{y!\,\Gamma(\kappa)} \left(\frac{\kappa}{\kappa + \mu}\right)^{\kappa} \left(\frac{\mu}{\kappa + \mu}\right)^y$$
  - **High-count continuous/quasi-continuous stats (NBA Points, PRA, NFL Passing/Receiving Yards):** Mixture of truncated normal / Gamma / empirical play-by-play bootstrap distributions conditioned on simulated game-margin trajectories.

For a monotone threshold prop $L = \{Y \ge c\}$ (e.g., player scores $c+$ points), the marginal survival probability integrates over the game-script opportunity-volume distribution:

$$p_{\text{YES}}(c) = \int P(Y \ge c \mid V = v, \mathbf{x}) \, f_V(v \mid \mathbf{x}_{\text{script}}) \, dv$$

### 6.3 Correlated Joint Parlay Survival & Blowout/Minutes-Truncation Hazard
Independent multiplication $\prod p_i$ fails whenever two legs share a game (e.g., an NBA favorite's star player `Over` points + the opposing underdog's star `Over` points, or an NHL team win + their 1st-line winger `Over` SOG).

#### A. Copula Joint Survival Formulation
Let $U_i = F_i(Y_i) \in [0, 1]$ be the probability integral transform of leg $i$'s underlying continuous latent score. The joint probability of $N$ legs surviving is modeled via a parametric copula:
- **Gaussian Copula** (symmetric linear correlation matrix $\Sigma$):
  $$C_{\Sigma}^{\text{Gauss}}(u_1, \dots, u_N) = \Phi_{\Sigma}\big(\Phi^{-1}(u_1), \dots, \Phi^{-1}(u_N)\big)$$
- **Student-$t$ Copula** ($\nu$ degrees of freedom, capturing symmetric joint tail crashes such as low-scoring defensive slogs or pace collapses):
  $$C_{\Sigma, \nu}^{t}(u_1, \dots, u_N) = t_{\Sigma, \nu}\big(t_{\nu}^{-1}(u_1), \dots, t_{\nu}^{-1}(u_N)\big)$$
- **Clayton Copula** (asymmetric lower-tail dependence $\lambda_L = 2^{-1/\theta}$, critical for parlay survival because correlated *downside* failures—like an early blowout benching both teams' starters simultaneously—destroy multi-leg tickets far faster than Gaussian correlation predicts):
  $$C_{\theta}^{\text{Clayton}}(u_1, \dots, u_N) = \left(\sum_{i=1}^{N} u_i^{-\theta} - N + 1\right)^{-1/\theta}, \quad \theta > 0$$

#### B. Minutes-Truncation Hazard Model (Q4 Blowout Risk)
In NBA full-game props, starter minutes are right-censored when the 3rd-quarter score margin $|M_{Q3}|$ exceeds a coach-specific mercy threshold $\tau_{\text{coach}} \approx 18\text{–}22$ points. Modeling Q4 benching as a discrete-time survival hazard $h(t \mid |M_t|, \text{spread})$ exposes two actionable effects:
1. Heavy-favorite starters on high-spread slates carry asymmetric downside tail risk on full-game `Over` ceilings.
2. **Early-Period Framing (`1Q` / `1H` / `1P`):** First-quarter and first-half props resolve *before* Q4 garbage-time truncation occurs, yielding dramatically tighter opportunity-volume variance and cleaner model calibration.

### 6.4 Right-Tail Calibration Pipeline & Gated `calibrator_live()`
Because every 1% of uncalibrated optimism in the 90% band compounds exponentially across 10–16 legs, raw model probabilities $\hat{p}_{\text{raw}}$ are passed through a **sport- and market-isolated calibration layer**:

- **Calibration Families Evaluated:**
  - **Platt Scaling (Logistic):** $p_{\text{cal}} = \sigma(a \cdot \text{logit}(\hat{p}_{\text{raw}}) + b)$
  - **Beta Calibration** (handles asymmetric right-tail skew without distorting $[0, 1]$ endpoints):
    $$p_{\text{cal}} = \left(1 + \frac{1}{e^c \cdot \frac{\hat{p}^a}{(1 - \hat{p})^b}}\right)^{-1}, \quad a, b \ge 0$$
  - **Isotonic Regression (PAVA):** Non-parametric monotone mapping fitted strictly on out-of-fold walk-forward predictions to prevent in-sample step overfitting.
- **Audit Metrics (Specifically Binned at $[0.80, 0.85), [0.85, 0.90), [0.90, 0.95), [0.95, 1.00]$):**
  - **Brier Score:** $\text{BS} = \frac{1}{n} \sum_{i=1}^n (p_i - y_i)^2$
  - **Log-Loss (Cross-Entropy):** $\mathcal{L} = -\frac{1}{n} \sum_{i=1}^n \big[y_i \ln p_i + (1 - y_i)\ln(1 - p_i)\big]$
  - **Expected Calibration Error (ECE):** $\text{ECE} = \sum_{b=1}^{B} \frac{n_b}{n} \left|\bar{p}_b - \bar{y}_b\right|$
- **Explicit Gating of `calibrator_live()`:** Live ticket construction explicitly checks whether a leg's probability passed through an audited, in-regime live calibrator. Legs lacking a verified calibration mapping are flagged (`NO_CAL_USE`) and blocked from entering live parlays rather than silently falling back to raw uncalibrated model scores.

### 6.5 Pregame Availability & Context Gating Pipeline
Before any candidate leg reaches the parlay constructor, it must pass deterministic availability hygiene (`research/availability/auto_pass.py` and `research/preflight/preflight.py`):

1. **NBA Official 30-Minute Injury PDFs (`auto_pass.py`):**
   - Tracks the NBA's official Eastern-Time 30-minute PDF edition clock (`EDITION_STAMPS` from `12_00AM` to `11_30PM`, persisted in `nba_edition_state.json`).
   - Resets the edition cursor daily so every newly published official report is parsed.
   - Cross-checks official PDFs against ESPN public injury feeds (`site.api.espn.com/.../injuries`), explicitly handling cases where ESPN lags or contradicts the official NBA report (`ESPN_STATUS_UNRELIABLE` override set).
   - **Hard Exclusion Set:** Any player tagged `Out`, `Doubtful`, `Questionable`, `Day-To-Day`, `GTD`, `Injured Reserve`, or `Suspension` is excluded from player-prop candidate pools.
   - **Teammate Role-Shift Watch (`ROLE_WATCH`):** Flags teams where multiple rotation players are `OUT` or `Questionable` because the resulting vacated-usage spike invalidates pre-injury baseline projections (especially dangerous for `Under` / ceiling legs on remaining active teammates).
2. **NHL Confirmed Starting Goalies (`nhl_goalie_pretip.py` + `preflight.py`):**
   - Scrapes DailyFaceoff's embedded `__NEXT_DATA__` JSON payload (falling back to ESPN probables), normalizing cross-provider team codes (`SJS -> SJ`, `TBL -> TB`, `NJD -> NJ`, `LAK -> LA`).
   - Extracts goalie name, confirmation strength (`Confirmed` vs. `Likely` / `Unconfirmed`), and save percentage.
   - On NHL slates, 16-leg slip finalization and NHL prop selection wait until post-~2:30 PM PT morning-skate confirmations; legs with unconfirmed goalies are dropped or hard-flagged.

### 6.6 Parlay Construction Algorithm, Anti-Ceiling-Trap Rule & Leg Provenance Gates

#### A. Constrained Parlay Constructor
Given the availability-cleared, calibrated candidate pool $\mathcal{P}$ and a target payout ladder (e.g., 50x, 100x, 250x, 500x, 1000x, or a 16-leg diversified Hedge slip):
1. **Per-Leg Probability Floor:** Target **90%+ calibrated hit probability** per leg (with an 85%+ floor fallback when slate volume is thin). Prefer protected player-prop markets (where early-injury void protections apply) for YES player floors, anchored by high-conviction winning-side legs and strictly vetted independent extreme tail-total boosters (e.g., NHL extreme high-total Unders filtered by confirmed elite goalies, low xG, and referee penalty rates).
2. **Near-Miss & Inverse-Line Asymmetry Check:** Every candidate market family is audited for both near-miss frequency and inverse-line symmetry—testing whether the opposite side of a frequently barely-hitting line carries a cleaner, lower-variance structural edge.
3. **Exposure Caps & The Anti-Ceiling-Trap Rule (HARD CONSTRAINT):**
   - Each player and each game carries a strict portfolio exposure cap across the day's slate to prevent one injury or blowout from wiping out every ticket simultaneously.
   - **Anti-Ceiling-Trap Rule:** When a player's safest line (e.g., an Under ceiling or safe floor) reaches its portfolio exposure cap, the constructor is **strictly forbidden** from stepping down to a tighter/riskier rung on the same player. It must **switch players/games instead**.
4. **Leg Provenance & Pre-Flight Audit (`preflight.py` / `prebet_audit.py`):**
   Every staged ticket passes a parallel (`ThreadPoolExecutor(16)`) read-only verification gate producing a verdict hierarchy (`PASS` -> `PASS*` -> `CAUTION` -> `DROP`, plus `UNVERIFIED` when an external feed times out) and rejecting legs with hard provenance failure codes:
   - `NO_MODEL_P` — Leg lacks a verified logged model probability.
   - `NO_CAL_USE` — Probability bypassed the audited live calibrator.
   - `STALE` — Underlying market quote or model snapshot exceeds freshness SLA.
   - `GAME_STARTED_OR_IMMINENT` — Event has tipped off or is inside the pre-tip lockout window.
   - `EXPOSURE_CAP_BREACH` / `CEILING_TRAP_VIOLATION` — Violates anti-concentration rules.
   - Every live ticket writes an immutable pre-bet snapshot JSON (`--skip-audit` is permanently forbidden).

---

## 7. The 6-Gate Anti-False-Positives "Iron Wall" & High-Throughput Backtest Funnel

### 7.1 Deterministic Hypothesis-Hash Deduplication (`dedup_and_funnel.py`)
When an autonomous multi-agent fleet screens 100,000–1,000,000+ strategy variants per week across Agent37, Runpod, DAEX, Claude, and Freebuff, two failure modes immediately emerge: (1) agents repeatedly rediscover and re-test dead ideas, burning compute; and (2) naive researchers cherry-pick the top $0.01\%$ lucky noise cells out of a giant grid.

`research/ops/dedup_and_funnel.py` enforces deterministic deduplication and funneling before any Stage-2 compute runs:

1. **Canonical Normalization & SHA-256 Hashing (`combo_hash`):**
   - Recursively normalizes any spec dictionary/JSON: strips/lowercases keys and strings, collapses whitespace, sorts dictionary keys and sets, and formats floats to 12 significant digits (`f"{value:.12g}"`) so `1`, `1.0`, and `1.000000000000` hash identically.
   - Serializes with compact canonical JSON (`sort_keys=True, separators=(",", ":")`) and computes `hashlib.sha256(...).hexdigest()`.
2. **In-Memory Dead-End Registry (`DedupRegistry.load()`):**
   Loads `research/dreamer/hypothesis_families.jsonl` and `research/freebuff_runs/experiment_log.jsonl`, automatically blocking (CLI exit code `2`):
   - Any family marked `retired: true` or `yield_flag: RETIRED_DEAD_END` (or exceeding `KILLED_DEAD_END_RATE = 0.85` over `>= 50` variants).
   - Any specific `(family, variant_id)`, `(study_id, variant_id)`, `preds_sha256`, or exact combo hash previously logged with a dead status (`discard`, `dead_end`, `killed`, `invalid_fee`, `no_edge`, `retired`) or with post-fee `ROI <= -0.02` over `N >= 100` trials.
3. **Two-Stage Vectorized Compute Funnel:**
   - **Stage 1 (Vectorized NumPy Row Filter):** Converts Parquet/PyArrow tables directly into contiguous NumPy column arrays (`_numpy_columns`) and evaluates 50,000–250,000 theory-backed combinations in pure vectorized C/NumPy operations (zero Python row loops), pruning down to the top **50–100 candidate clusters**.
   - **Stage 2 (Deep Simulation Callback):** Invokes expensive play-by-play, copula, or path-dependent bootstrap simulations (`--boot 20000 --perm 5000`) **strictly** on Stage-1 survivors that pass `DedupRegistry.check()`.

### 7.2 Mathematical Definition of Maya's 6-Gate Promotion Iron Wall
Every strategy seeking promotion from autonomous research to paper-testing—and ultimately to human review—must clear all six gates enforced by the adversarial Red-Team agent (**Maya**):

#### Gate 1: Mechanism-First Hypothesis
No blind grid-fishing. Every experiment specification must declare a falsifiable **sports, coaching, physics, or market-microstructure mechanism** (e.g., *Q4 blowout starter-minute truncation on 12+ point spreads*, *NHL back-to-back backup goalie fatigue*, *NBA vacated usage when a primary ball-handler is ruled OUT*).

#### Gate 2: Cluster / Neighborhood Stability
An isolated profitable parameter cell surrounded by losing neighbors is statistical noise. For a candidate parameter vector $\boldsymbol{\theta}^* = (\theta_1^*, \dots, \theta_d^*)$, let $\mathcal{N}_\epsilon(\boldsymbol{\theta}^*)$ be the set of adjacent grid neighbors. Promotion requires that the **neighborhood mean expectancy** remains positive and stable:

$$\frac{1}{|\mathcal{N}_\epsilon(\boldsymbol{\theta}^*)|} \sum_{\boldsymbol{\theta} \in \mathcal{N}_\epsilon(\boldsymbol{\theta}^*)} \widehat{\text{EV}}_{\text{OOS}}(\boldsymbol{\theta}) > 0 \quad \land \quad \text{Frac}\big(\widehat{\text{EV}}_{\text{OOS}}(\boldsymbol{\theta}) > 0\big) \ge \tau_{\text{cluster}}$$

Isolated spikes are auto-killed on sight.

#### Gate 3: Realistic Fee & Adverse Fill-Slippage Stress
Every strategy must remain EV-positive after applying exact venue fee curves **plus** an additional adverse fill-slippage penalty ($\delta_{\text{slip}} \in [1\text{¢}, 2\text{¢}]$ per leg or equivalent odds degradation):

$$\widehat{\text{EV}}_{\text{stressed}} = \hat{p}_{\text{OOS}} \cdot \text{Payout}_{\text{net}}(\text{fee}, \delta_{\text{slip}}) - 1 > 0$$

Any backtest evaluated on mid-prices or gross zero-fee odds is tagged `invalid_fee` and rejected.

#### Gate 4: Full Multiple-Testing Ledger (Benjamini-Hochberg FDR & Deflated Sharpe)
Every single variant tested across every worker (Claude, Freebuff, DAEX, Agent37, Runpod) is logged in `hypothesis_families.jsonl` / `multiple_testing_ledger.jsonl`, maintaining the true total trial count $M_{\text{total}}$. Candidates are penalized for selection bias across all $M_{\text{total}}$ trials using:

1. **Benjamini-Hochberg False Discovery Rate (BH-FDR):** Sort $p$-values $p_{(1)} \le p_{(2)} \le \dots \le p_{(M)}$ across the ledger; accept up to largest $k$ such that:
   $$p_{(k)} \le \frac{k}{M_{\text{total}}} \alpha_{\text{FDR}}$$
2. **Deflated Sharpe Ratio (DSR)** (Bailey & López de Prado): Adjusts the observed Sharpe ratio $\widehat{\text{SR}}$ for non-normality (skewness $\hat{\gamma}_3$, kurtosis $\hat{\gamma}_4$) and the expected maximum Sharpe under $M_{\text{total}}$ independent null trials:
   $$\text{SR}_0 = \sqrt{\mathbb{V}[\{\widehat{\text{SR}}_m\}]} \left[(1 - \gamma)\Phi^{-1}\!\left(1 - \frac{1}{M_{\text{total}}}\right) + \gamma \Phi^{-1}\!\left(1 - \frac{1}{M_{\text{total}} e}\right)\right]$$
   $$\text{DSR} = \Phi\!\left(\frac{(\widehat{\text{SR}} - \text{SR}_0)\sqrt{T - 1}}{\sqrt{1 - \hat{\gamma}_3 \widehat{\text{SR}} + \frac{\hat{\gamma}_4 - 1}{4}\widehat{\text{SR}}^2}}\right)$$
3. **Hard Forward OOS Significance Bar:** Promotion requires a real-fee forward out-of-sample **$t$-statistic $\ge 3.0$** ($t = \frac{\bar{r}_{\text{OOS}}}{s_{\text{OOS}} / \sqrt{N_{\text{OOS}}}} \ge 3.0$).

#### Gate 5: Multi-Regime Chronological Walk-Forward + Sealed Holdout
Strategies must pass across **multiple distinct chronological walk-forward folds** (e.g., early-season, mid-season, post-trade-deadline / playoff-push regimes) strictly within `slate_date_et <= 2026-12-26`. The final chronological holdout window (**Dec 28–Feb 25**) remains **100% sealed**—unopened by any research worker—until final pre-live verification.

#### Gate 6: Single-Contract Paper Test + Explicit Human Owner Approval
Survivors are staged in `research/dreamer/PAPER_TEST_READY.md` for live **single-leg / single-contract paper-testing** against real pre-tip market quotes. Only after paper performance matches backtest calibration AND the human owner gives explicit sign-off can a change be merged into production ticket-construction or live modeling code.

### 7.3 Sandbox Paper-Trading League & Weekly System/Ideas Meta-Audit
- **Pro Bettor Paper-Trading League (`research/sandbox_league/`):** Operates a competitive multi-pod arena (6 specialist pods locally, scaling to 6,000–10,000 simulated agents on Agent37) alongside a Sharp-vs-Book Arena, Time-Machine Replay Dojo, and Genetic Mutation Lab. Pods compete on real-fee OOS Sharpe and calibration; every 72 hours, compute budgets shift from bottom performers to top OOS earners.
- **Weekly System & Ideas Meta-Audit (`WEEKLY_META_AUDIT.md`):** Every Sunday, Sora, Maya, and Sam execute a full-stack meta-audit reviewing all 30+ daemons, queued/completed research ideas, cloud spend discipline, false-positive rejection rates, and weekly backup verification—pruning dead weight and proposing 1–2 structural upgrades.

---

## 8. Continuous External Intelligence & Autonomous Discovery Pipelines

Alpha in sports modeling decays continuously as sportsbooks refine their prop pricing engines. To maintain a steady inflow of fresh domain hypotheses, the Intel & Tool-Scout team (**Nadia**) operates an always-on external intelligence layer:

```text
  [Open Web / Academic / Code]     [Social / Video / Sharp Syndicates]
  * Exa semantic search            * X (Twitter) sharp & beat-writer search
  * Firecrawl deep scraping        * YouTube podcast/talk transcript mining
  * Perigon news/events            * Reddit quantitative sports threads
  * arXiv, GitHub, Substacks       * On-chain / public sharp-wallet tracker
               |                                    |
               +----------------+-------------------+
                                |
                                v
        +-----------------------------------------------+
        | Deterministic Zero-Token Python Crawlers      |
        | * alpha_scanner_loop (80m stall guard)        |
        | * hidden_sharp_crawler_loop (80m stall guard) |
        | * sharp_wallet_monitor (35m stall guard)      |
        +-----------------------+-----------------------+
                                |
                                v
        +-----------------------------------------------+
        | Structured Intelligence Digests               |
        | * research/alpha_scanner/ALPHA_DIGEST.md      |
        | * HIDDEN_SHARPS_PLAYBOOK.md                   |
        | * AI_FRONTIER_DIGEST.md                       |
        | * research/sandbox_league/TOOL_SCOUT.md       |
        +-----------------------+-----------------------+
                                |
                                v
        +-----------------------------------------------+
        | LLM Synthesis & Contrarian Invention Loops    |
        | * web_research (08:30 & 20:30 PT)             |
        | * edge_research (06:15 & 15:15 PT)            |
        | * 15% Open-Exploration Budget (EXPLORATION_LOG)|
        | * Nightly Contrarian Backlog (3 cross-domain  |
        |   hypotheses/night -> Devon -> Maya)          |
        +-----------------------------------------------+
```

- **Hidden-Sharp Bettor Discovery (`hidden_sharp_crawler_loop`):** Deliberately filters *out* high-follower retail tout accounts and hunts for low-follower quantitative analysts, small-account sharp bettors, and obscure open-source modeling repositories whose methods can be translated into falsifiable leg-hit-rate features.
- **15% Open-Exploration Budget (`EXPLORATION_LOG.md`):** Roughly 1 in every 6–7 non-primary research cycles is intentionally unconstrained—allowing agents to inspect raw data anomalies, read newly published arXiv statistical papers, or study cross-domain math (options tail pricing, survival/hazard models, lineup-network graphs, circadian/travel fatigue physics) without short-term KPI pressure.
- **Permanent Contrarian Invention Loop (`CONTRARIAN_BACKLOG.md`):** Forces Sora to inject 3 non-consensus hypotheses every night so the search space never collapses into incremental parameter tweaking around existing models.

---

## 9. Live Slip Tracker, Box-Score Post-Check & Automated Disaster Recovery

### 9.1 End-to-End Live Slip Tracker Pipeline
Monitoring multi-leg parlays and 16-leg partial-payout Hedge slips during live NBA/NFL/NHL slates requires reconciling real-time exchange/sportsbook line feeds with official live box scores and publishing cleanly to a mobile-first UI with zero sign-in friction.

```text
  [Exchange / Sportsbook Live Feeds] + [ESPN Public JSON] + [Local Slip Ledgers]
                                        |
                                        v
           +---------------------------------------------------------+
           | Stage 1: research/live_tracker/compute.py (~35s run)    |
           | * Exclusive file lock (.compute.lock) prevents overlap  |
           | * Computes live-priced vs pregame-model joint hit prob  |
           | * Poisson-binomial P(k misses) for 16-leg Hedge tiers   |
           | * Exports open_legs[] for shadow cash-out volatility    |
           |   & correlation evaluation (live auto-cash-out OFF)     |
           | * Cleans orphaned latest.json.<pid>.tmp (>10 min old)   |
           | * Atomic rename -> latest.json + history/<ts>.json      |
           +----------------------------+----------------------------+
                                        |
                                        v
           +---------------------------------------------------------+
           | Stage 2: postcheck/stat_check.py (ESPN Box-Score Audit) |
           | * Independently checks every open monotone 'X+' player  |
           |   prop leg directly against live ESPN summary boxscore  |
           | * stat >= X -> YES won / NO lost                        |
           | * game final & stat < X -> YES lost / NO won            |
           | * Immediately flips busted tickets to lost (hit=0,      |
           |   max_reach=0) even when live market quotes lag         |
           | * Never raises a chance; only rewrites latest.json on   |
           |   confirmed state transitions                           |
           +----------------------------+----------------------------+
                                        |
                                        v
           +---------------------------------------------------------+
           | Stage 3: tracker_loop.sh -> tracker_prepare.py -> Push  |
           | * Runs under /tmp/betting-streamlit-git.lock            |
           | * Hard SECRETY regex refuses any secret-looking payload |
           | * Skips no-op commits (<60 min with identical numbers)  |
           | * Atomic write -> live_tracker.json + tracker_body.json |
           | * Scoped commit (git commit --only) + rebase retry push |
           +----------------------------+----------------------------+
                                        |
                                        v
           +---------------------------------------------------------+
           | Stage 4: Mobile-First Static Frontend (docs/index.html) |
           | * Queries GitHub Commits API for latest commit SHA      |
           | * Fetches raw tracker_body.json pinned to exact SHA     |
           |   (immune to CDN stale caching; cache: "no-store")      |
           | * Side-by-side Live-Priced vs Model-Predicted joint %   |
           | * Ranks shakiest open "danger" legs + honest buckets    |
           | * iOS Safari pull-to-refresh (touchend + touchcancel)   |
           +---------------------------------------------------------+
```

### 9.2 Mathematical Details of Live Tracker Valuation
1. **Honest Row Bucketing:** Every ticket is classified into a mutually exclusive bucket so busted slips never inflate "alive" counts or potential payout totals:
   - `alive`: Can still return at least its stake (parlay has zero lost legs; Hedge slip has stake-back probability $\ge 0.05\%$).
   - `busted`: Still technically open in market state, but already has a lost leg (parlay) or can no longer reach a stake-back tier.
   - `won` / `even` / `lost` / `sold`: Settled or closed early; never carries a live win chance.
   - `unknown`: Unverified leg record; legs are never invented and never counted as `alive`.
2. **Poisson-Binomial Multi-Tier Hedge Valuation:**
   For 16-leg Hedge slips that pay tiered multipliers for $k \in \{0, 1, \dots, 6\}$ misses (e.g., standard 16-pick Hedge table: `10000x / 250x / 20x / 8x / 3x / 1x / 0.5x`, and `0x` for $7+$ misses), let each leg $i \in \{1, \dots, 16\}$ have current hit probability $p_i$ (`won = 1.0`, `lost = 0.0`, `open = p_est`). The probability of exactly $k$ misses is computed via dynamic programming over the exact Poisson-binomial distribution:
   $$P(K = k) = \sum_{A \subseteq \{1,\dots,16\},\; |A| = k} \prod_{i \in A} (1 - p_i) \prod_{j \notin A} p_j$$
   From $\{P(K = k)\}_{k=0}^{16}$, the tracker computes exact `full_pct` ($P(K=0)$), `partial_pct` ($\sum_{k=1}^{6} P(K=k)$), `stake_back_pct` ($P(\text{payout} \ge \text{stake})$), `locked` (maximum payout still reachable given misses already accrued), and expected value $\text{EV} = \text{stake} \cdot \sum_{k=0}^{6} P(K=k) \cdot M_k$.
3. **Illiquid / Thin Book Pricing Clamps:**
   - When a leg's bid is empty and its ask is $\le 20\text{¢}$, `compute.py` uses the last trade *only* if $0 < p_{\text{last}} \le p_{\text{ask}}$; otherwise it clamps to $p_{\text{ask}} / 2$ so a stale pregame last trade cannot hallucinate a 77% probability against an 8¢ ask.
   - On thin protected player-prop books (spread $> 0.15$ or one-sided), `compute.py` anchors pricing to the underlying standard market's two-sided midpoint (capped at the standard ask) so wide quotes on protected legs do not artificially collapse 20-leg joint probabilities.

### 9.3 Automated Weekly Disaster Recovery Kit (`build_recovery_kit.sh`)
Because cloud Linux boxes can be replaced during platform maintenance, the entire codebase, research archive, and operational state are backed up every Sunday via `research/ops/weekly_recovery/build_recovery_kit.sh` and synced to off-box cloud storage:

1. **Deterministic File Selection:** Unions `git ls-files` and `git ls-files --others --exclude-standard`, selecting all code (`.py`, `.sh`, `.sql`, `.yaml`, `.toml`, `.js`, `.css`), documentation (`.md`), model configs, and small ledgers ($\le 1\text{ MB}$, hard per-file cap $10\text{ MB}$).
2. **Hard Exclusion Regexes (`EXCL_NAME_RE`):** Physically excludes all SQLite databases (`.db`, `-wal`, `-shm`, `.sqlite*`), Parquet caches, `.env`/`config.env`, `*secret*`, `*credential*`, `*token*`, `*private*key*`, `.pem`, `.key`, `.log`, binaries, pickles, and `.git/`.
3. **Two-Stage Content Secret Scan (`HITS: 0` Hard Gate):**
   - **Pre-archive filter:** Scans every candidate file's text against compiled `SECRET_VALUE_PATTERNS` (OpenAI/provider `sk-...` tokens, `-----BEGIN ... PRIVATE KEY-----` blocks, GitHub `gh[pousr]_` tokens, Slack `xox...` tokens, AWS `AKIA...` keys, Google `AIza...` keys, literal `Bearer ...` headers, and literal secret variable assignments—using negative lookbehinds so code references to env-var names or words like `ask-`/`risk-` do not trigger false positives).
   - **Post-archive verification:** Decompresses the finished `.tar.zst` archive (`zstd -3 -T2`, targeting $< 50\text{ MB}$) and scans every member plus all staged docs into `secret_scan.txt`. Any hit aborts immediately with **exit code `2` (`DO NOT UPLOAD`)**; an oversized archive aborts with **exit code `3`**.
4. **One-Command Cold-Start Bootstrap:** Stages `START_HERE_RECOVERY.md` (rendered with exact git commit SHA, archive SHA-256, and file counts), `MASTER_FINDINGS.md`, `MANIFEST.txt`, `SHA256SUMS.txt`, and `state.json`. Paired with `BULLETPROOF_RECOVERY_BOOTSTRAP.md`, a fresh agent session can unpack the archive, validate checksums, and bring all 30+ supervised daemons back online via `start_all.sh` in minutes.

---

## 10. Production Failure Modes & Systems Engineering War Stories

Real distributed AI-agent systems are defined by the edge cases they survived in production. Below are ten concrete failure modes encountered during live operation and the architectural fixes engineered to permanently eliminate them:

### 1. "Zombie-Alive" Agent Daemons Passing Heartbeat Checks
- **Failure Mode:** LLM worker loops remained alive (`pgrep` returned PIDs) and updated their heartbeat timestamps every minute while silently failing on provider 5-hour rate limits for 4+ hours—producing zero reports while dozens of briefs sat queued.
- **Root Cause:** Liveness monitoring measured *process existence* and *log/heartbeat writes* rather than *useful output production*.
- **Fix:** Engineered `research/ops/progress_tracker.py` to strip all `.log`, `.out`, `.pid`, `.lock`, and `heartbeat*` files and count only genuine research artifacts (`.md`, `.json`, `.csv`, `.jsonl`, `.parquet`). Any alive lane with queued work and $> 90\text{ min}$ since its last real artifact is flagged `ZOMBIE_ALIVE` and automatically triggers `claude_failover.py` to spill briefs to healthy lower tiers.

### 2. Mobile iOS Safari Pull-to-Refresh & CDN Cache Staleness
- **Failure Mode:** On iPhone Safari, pulling down to refresh the static live-tracker webapp frequently failed to trigger, and even when triggered, `location.reload()` served a up-to-10-minute-old cached copy from the static CDN.
- **Root Cause:** (a) iOS Safari rubber-band overscroll frequently terminates top-of-page drags with `touchcancel` rather than `touchend`, and `scrollY` can sit 1–2 px off `0`; (b) fetching a branch-level raw JSON URL hits CDN edge caches.
- **Fix:** Updated `docs/index.html` to listen to **both** `touchend` and `touchcancel`, and replaced branch-URL fetches with a two-step **Commit-SHA Pinning** fetch: query the commits API (`per_page=1&cb=<timestamp>`, `cache: "no-store"`) for the exact latest commit SHA touching `tracker_body.json`, then fetch the immutable raw file at that exact SHA.

### 3. Inverted Team-Code Maps & `made-attempted` String Parsing in Box-Score Post-Check
- **Failure Mode:** Live NBA 3-pointer props and certain team matchups (`SAS`, `GSW`, `NYK`, `NOP`, `UTA`, `WAS`) were silently skipped by the ESPN box-score post-check, leaving already-busted tickets showing as "ALIVE."
- **Root Cause:** (a) ESPN encodes made-attempted stats like NBA 3PT as `"2-5"`, causing `float("2-5")` to raise `ValueError` and silently skip the leg; (b) the team abbreviation map was inverted, and Utah uses `UTAH` in NBA on ESPN but `UTA` in NHL on ESPN; (c) naive game-code slicing failed on 2-letter vs. 3-letter team codes (`NYKCHA` vs. `NY @ CHA`).
- **Fix:** Patched `stat_check.py` to parse `float(str(v).split('-')[0])`, separated sport-specific team maps (`AB_NBA = {'UTA': 'UTAH'}`), and updated the game matcher to test all valid prefix/suffix splits of the game code against both ESPN away and home abbreviations.

### 4. False-Positive Secret Scanner Patterns Blocking Weekly Backups
- **Failure Mode:** Early runs of `build_recovery_kit.sh` aborted weekly recovery backups with false-positive secret hits on normal English words and code identifiers containing substrings like `ask-`, `risk-`, or environment-variable names (`DEEPSEEK_API_KEY`).
- **Root Cause:** Naive substring regexes (`sk-`, `API_KEY`) matched non-secret text and code references.
- **Fix:** Upgraded the scanner to token-bounded negative-lookbehind regexes (`(?<![A-Za-z0-9_-])sk-[A-Za-z0-9_-]{16,}`) and literal-assignment patterns that explicitly ignore `$VAR`, `os.environ`, and placeholders while catching real key material with zero false negatives.

### 5. Early Cash-Out Settlements Misbooked as Full Losses
- **Failure Mode:** When an open parlay was cashed out early (sold before settlement) and the underlying market later settled, the tracker displayed the cashed-out ticket as a full loss, distorting daily P&L.
- **Root Cause:** Early position closes create offsetting opposite-side contracts (`yes_count == no_count`, settlement revenue `$0`). Naive settlement accounting summed both legs' cost against `$0` revenue.
- **Fix:** Updated `compute.py` to detect offsetting two-sided settlement records (`yes_count > 0` and `no_count > 0`), classify them strictly as `sold`, compute net P&L as $\text{revenue} + \min(\text{yes}, \text{no}) - \text{cost}_{\text{yes}} - \text{cost}_{\text{no}} - \text{fees}$, and strip live win chances from all closed/sold rows.

### 6. Orphaned Temp Files Accumulating from Killed Writes
- **Failure Mode:** Over two weeks, 1,661 orphaned `latest.json.<pid>.tmp` files accumulated in the live tracker directory whenever runs were killed mid-write.
- **Root Cause:** Atomic write-then-rename protects readers from partial writes, but a SIGKILL between `open(tmp)` and `os.replace()` leaves the temp file on disk forever.
- **Fix:** Added a bounded cleanup pass inside `compute.py` that sweeps `latest.json.<pid>.tmp` files older than 10 minutes on every clean write, plus an exclusive `.compute.lock` file so overlapping cron/refresh invocations serialize cleanly.

### 7. Stale Last-Trade Price Inflation & Thin Protected-Prop Books
- **Failure Mode:** An illiquid player-prop leg with an empty bid and an 8¢ ask displayed a **77% live win probability** because its last trade had occurred pregame; conversely, wide protected-prop books (e.g., bid 22¢ / ask 99¢) collapsed 20-leg joint probabilities artificially.
- **Root Cause:** Unclamped last-trade fallback and raw midpoint pricing on wide/one-sided books.
- **Fix:** Clamped empty-bid low-ask legs to `last_trade` only when $0 < p_{\text{last}} \le p_{\text{ask}}$ (else $p_{\text{ask}} / 2$), and anchored wide protected-prop books (spread $> 0.15$) to the underlying standard market's two-sided midpoint capped at its ask.

### 8. Exposure-Cap "Ceiling-Trap" Substitution
- **Failure Mode:** When a high-conviction player's safest Under/floor rung hit its daily portfolio exposure cap, an unconstrained greedy parlay constructor stepped down to the next tighter, riskier rung on the *same player* because that player still scored highest on marginal EV—concentrating correlated failure risk on one player at worse odds.
- **Root Cause:** Per-market exposure caps without a per-player rung-tightening prohibition.
- **Fix:** Enforced the hard **Anti-Ceiling-Trap Rule** in both the parlay constructor and `preflight.py`: once a player's safer rung hits cap, the optimizer must **switch to a different player/game** rather than stepping down to a tighter line on the same player.

### 9. Uncalibrated Sport-Level Hit-Rate Divergence
- **Failure Mode:** Pooled multi-sport calibration masks severe sport-specific right-tail bias (e.g., discrete low-count NHL goals/assists and college basketball variance behave completely differently in the 85–95%+ tail than NBA points/rebounds).
- **Root Cause:** Treating nominal model probabilities as interchangeable across sports without per-sport right-tail reliability audits.
- **Fix:** Enforced strict per-sport dataset partitioning, per-sport calibration boards, gated `calibrator_live()` provenance checks (`NO_CAL_USE` hard drop), and default exclusion of NCAAB from live parlay tickets until its dedicated shadow-grading pipeline clears the 6-Gate Iron Wall.

### 10. Overnight Feed Staleness False Alarms & Race-Condition Duplicate Placements
- **Failure Mode:** Naive fixed-window freshness checks fired false staleness alerts at 3:00 AM PT when no games were scheduled, while unserialized placement/publish scripts risked colliding on shared ledgers and git indices.
- **Root Cause:** Missing schedule-aware freshness logic and missing advisory locks on concurrent background scripts.
- **Fix:** Built schedule-aware freshness logging (`research/data_guardian/`), exclusive `fcntl.flock` locks across every critical writer (`supervisor.lock`, `claude_architect_claim.lock`, `.compute.lock`, `betting-streamlit-git.lock`), and immutable pre-bet snapshots + post-fill verification on every live ticket.

---

## Appendix A: Concrete Wire Schemas, State Artifacts & Concurrency Lock Matrix

For engineers implementing or auditing a similar filesystem-coordinated multi-agent architecture, this appendix documents the exact JSON/JSONL schemas and POSIX lock contracts used across the platform's control plane.

### A.1 Shared Concurrency Lock Matrix
Every mutable shared resource on the control plane is governed by an explicit serialization primitive:

| Shared Resource | Lock / Concurrency Primitive | Contending Writers | Failure Behavior on Contention |
| :--- | :--- | :--- | :--- |
| `fleet_supervisor.py` main loop | `fcntl.flock(LOCK_EX \| LOCK_NB)` on `fleet_runtime/supervisor.lock` | Boot scripts, cron, manual restarts | Duplicate instance prints `"already running"` and exits `0` cleanly. |
| `research/claude_architect/queue.json` | `fcntl.flock(LOCK_EX)` on `/tmp/claude_architect_claim.lock` | 8 parallel Claude workers, `llm_routine_dispatcher.py`, `claude_failover.py`, `auto_replenish.py` | Writers serialize briefly (<10 ms); read-modify-write + `os.replace()`. |
| `research/freebuff_runs/queue/*` | Atomic `os.rename(queue/f, queue/launched/f)` | `freebuff_nonstop_daemon`, `opencode_daemon` | Exactly one worker wins the syscall; loser catches `FileNotFoundError` and skips. |
| `research/live_tracker/latest.json` | Exclusive lock `.compute.lock` + atomic `latest.json.<pid>.tmp -> os.replace()` | `tracker_loop.sh`, manual refresh, post-check | Serialized execution; failed upstream API calls leave last good `latest.json` intact. |
| Static tracker git repository | Lockfile `/tmp/betting-streamlit-git.lock` + `git commit --only` | `publish_tracker.sh`, daily data publisher | Serialized commits; rejected pushes run `git pull --rebase --autostash` and retry once (never force-push). |
| Append-only JSONL ledgers | Single-line `json.dumps(...) + "\n"` append (`"a"`) | Refill watchdogs, failover controller, velocity tracker | Readers parse line-by-line and safely ignore malformed trailing lines. |

### A.2 Canonical State & Queue Schemas

#### 1. `research/claude_architect/queue.json` (Tier-0 Work Queue Item)
```json
{
  "id": "LLMR-20261228-0900-top_bets_prep",
  "priority": 1,
  "status": "queued | running | completed | rate_limited | spilled_to_freebuff",
  "added_pt": "2026-12-28T09:00:05-08:00",
  "completed_pt": null,
  "lane": "claude",
  "routine_key": "top_bets_prep",
  "inputs": [
    "research/forward_tracker",
    "research/edge_scout/LEADERBOARD.md",
    "research/alpha_scanner/ALPHA_DIGEST.md"
  ],
  "prompt": "<GUARD preamble + compiled research brief>"
}
```

#### 2. `research/ops/PROGRESS_VELOCITY.json` (Anti-Zombie Telemetry)
```json
{
  "generated_pt": "2026-12-28T16:59:39-08:00",
  "zombie_threshold_min": 90,
  "totals": {
    "artifacts_today": 882,
    "artifacts_1h": 37,
    "zombies": ["claude_architect"]
  },
  "lanes": [
    {
      "lane": "freebuff_opencode",
      "kind": "llm",
      "status": "PRODUCING",
      "artifacts_1h": 13,
      "artifacts_6h": 31,
      "artifacts_24h": 123,
      "artifacts_today": 85,
      "last_artifact_pt": "2026-12-28T16:53-08:00",
      "minutes_since_last_artifact": 6.5,
      "process_alive": true,
      "work_waiting": 11
    }
  ],
  "heal_actions": ["spilled 2 LLMR briefs to Tier-1 dual-claim queue"]
}
```

#### 3. `research/dreamer/hypothesis_families.jsonl` (Multiple-Testing Ledger Entry)
```json
{
  "family": "nba_q4_blowout_minutes_truncation_1h_frame",
  "mechanism": "Favorites on >=11.5 spreads bench starters in Q4; 1H props eliminate Q4 censoring variance.",
  "sport": "NBA",
  "versions_tested": 184,
  "best_variant": "nba_1h_pts_floor_p90_spread11p5",
  "oos_t_stat": 3.42,
  "roi_post_fee_stressed": 0.041,
  "bh_fdr_pass": true,
  "deflated_sharpe_pass": true,
  "dead_end_rate": 0.42,
  "yield_flag": "CANDIDATE_PAPER_TEST",
  "retired": false,
  "promoted_to_paper_test": true,
  "promoted_to_live": false
}
```

#### 4. `research/live_tracker/latest.json` (`page_slot` Payload Contract)
```json
{
  "updated": "2026-12-28 17:00 PT",
  "date": "2026-12-28",
  "n_alive": 4,
  "n_busted": 2,
  "n_settled_won": 1,
  "n_settled_lost": 3,
  "rows": [
    {
      "name": "D28_250X_LADDER",
      "platform": "parlay_ladder",
      "payout_x": 248.5,
      "legs": 12,
      "won": 7,
      "lost": 0,
      "open": 5,
      "unknown": 0,
      "hit": 64.2,
      "pre": 1.18,
      "bucket": "alive",
      "status": "live",
      "danger": [
        {
          "leg": "Player A 15+ PTS YES",
          "state": "live",
          "p": 78.4,
          "detail": "11 pts through Q3 (ESPN box score verified)"
        }
      ]
    }
  ]
}
```

#### 5. `research/availability/nba_edition_state.json` (30-Min Official Injury PDF Cursor)
```json
{
  "date": "2026-12-28",
  "last": "05_00PM",
  "reported_hits": [
    {"edition_et": "04_30PM", "player": "example_player", "status": "Out"}
  ]
}
```

### A.3 End-to-End Lifecycle of a Single Quantitative Idea
To tie every subsystem together, below is the exact lifecycle of a hypothesis from discovery to live eligibility:

1. **Discovery (Hour 0):** `alpha_scanner_loop` or Sora's nightly Dreamer pass spots a structural mechanism (e.g., *NHL extreme high-total Under legs conditioned on confirmed top-decile starting goalies + low referee penalty rates*).
2. **Prompt Compilation & `EE²` Expansion (Hour 1):** The Prompt Compiler sharpens the hypothesis into a falsifiable spec, attaches horizontal/vertical/mirror axes, and injects the `<= 2026-12-26` holdout lock and protected-DB quarantine.
3. **Deduplication & Stage-1 Screening (Hour 2):** `dedup_and_funnel.py` hashes the spec via canonical SHA-256, verifies it is not in `hypothesis_families.jsonl` as a retired family, and dispatches a Stage-1 vectorized NumPy grid sweep (50k–250k combos) to an **Agent37 Tier-2 (200 GB RAM)** sandbox using the pre-computed zstd Parquet feature mart.
4. **Stage-2 Deep Simulation & Red-Team Audit (Hours 3–12):** The top 50–100 cluster-stable survivors run through Stage-2 bootstrap/permutation + copula simulation. Every variant count is appended to `hypothesis_families.jsonl`. **Maya** audits all 6 gates (Mechanism, Cluster Stability, Fee+Slippage Stress, BH-FDR + Deflated Sharpe + OOS $t \ge 3.0$, Multi-Regime Walk-Forward).
5. **Paper-Test Staging (Day 2+):** Surviving candidates enter `PAPER_TEST_READY.md` and the **Pro Bettor Paper-Trading League** for single-contract live-quote verification against real pre-tip availability and line movement.
6. **Sealed Holdout Verification & Human Promotion Gate (Final Step):** Once single-contract paper calibration matches OOS expectations, the sealed chronological holdout window is checked once, and the full audit dossier is presented to the human owner. **Only upon explicit human approval** does the logic enter the live execution plane, protected by `preflight.py`, `calibrator_live()`, exposure caps, and live ESPN box-score post-checking.
