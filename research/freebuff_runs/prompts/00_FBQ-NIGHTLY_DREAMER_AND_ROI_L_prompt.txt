# 00_FBQ-NIGHTLY_DREAMER_AND_ROI_LEDGER: Build Nightly Dreaming Synthesizer + ROI-per-Hypothesis Ledger

## Goal
Implement the two remaining Spawn-inspired upgrades as standalone, zero-Grok-token scripts under `research/dreamer/` so our non-Grok fleet (Claude, Freebuff, DAEX, Agent37) compounds learning automatically every night.

## 1. Nightly Dreamer (`research/dreamer/nightly_dreamer.py`)
- Runs once nightly (e.g., 2:00 AM PT via lightweight cron/loop, zero Grok burn).
- Reads the last 24–72h of:
  - Completed Freebuff / DAEX / Agent37 / Runpod research outputs & `EXPLORATION_LOG.md`
  - `research/alpha_scanner/ALPHA_DIGEST.md`
  - Settled bet post-mortems in `data/real_kalshi_combos.jsonl` (strictly read-only; NEVER touch `master.db`, `pm.db`, `snapshots.db`, `:8787`, or Dec 27+ holdout data)
- Synthesizes cross-sport blind spots, recurring failure modes, and high-conviction next hypotheses into `research/dreamer/DREAM_JOURNAL.md` and auto-writes 1–2 top-priority next-day test specs into `research/freebuff_runs/queue/` (tagging **Devon** to build and **Maya** to red-team).

## 2. ROI-per-Hypothesis-Family Ledger (`research/dreamer/hypothesis_roi_ledger.py`)
- Tracks every hypothesis family (e.g., `positive_correlation_stacks`, `1q_1h_mispricing`, `goalie_fatigue_alt_totals`, `matchup_dominant_side`, `microstructure_rfq_timing`) in `research/dreamer/hypothesis_families.jsonl`.
- Records: versions tested (multiple-testing count), compute hours/dollars spent, best forward OOS t-stat / EV, dead-end rate, and whether promoted to paper test.
- Automatically flags high-yield families to double down on and low-yield "nothing burger" families to deprioritize.

## Deliverables
1. Working `research/dreamer/nightly_dreamer.py` and `research/dreamer/hypothesis_roi_ledger.py` + dry-run generating initial `DREAM_JOURNAL.md` and `hypothesis_families.jsonl`.
2. Lightweight zero-Grok nightly schedule setup so it runs automatically every night.

## 3. Spawn-Style Architectural Dreaming Protocol (Blaine Deep-Dive Directive — Dec 27, 2026)
Jacob Sansbury's key insight at Spawn: dreaming is NOT a daily summary or to-do list. It is a **15–20 minute step-back pass** specifically designed to cure **task tunnel-vision** and produce **structural / architectural improvements**:
- **Cross-week horizon (7–14 days, not just 24h):** Read the last 7–14 days of killed backtests, fee/leakage bugs, live ticket autopsies (`data/real_kalshi_combos.jsonl`), and pipeline code layout (strictly read-only; protected DBs and Dec 27+ holdout stay sealed).
- **Mandatory Architectural Questions every dream pass must answer:**
  1. *Root-Cause Pattern:* "What single recurring flaw or broken assumption explains 3+ separate dead ends or losing tickets this week?"
  2. *Symptom vs. Architecture:* "Where are we patching symptoms (tweaking thresholds, adding ad-hoc filters) when a cleaner architectural change (e.g., joint game-script simulation, unified calibration layer, pre-trade RFQ microstructure model) would fix the whole class of problems?"
  3. *What Haven't We Built Yet?:* "What totally different subsystem or abstraction would unlock 10x better signal or faster iteration?"
- **Concrete Output (`research/dreamer/ARCHITECTURAL_RFCS.md`):**
  - Every dream pass must produce **1–2 concrete Architectural Improvement RFCs** (problem statement, exact root cause with evidence from past runs, proposed clean architecture, expected impact, and isolated benchmark test — NEVER editing live production code directly).
  - Auto-queue the highest-leverage RFC as a prototype spec for **Devon (Builder)** + **Maya (Red-Team Auditor)** so dreaming directly drives real architectural upgrades, not passive notes.

## 4. Permanent Continuous Contrarian Invention Loop ("Best Model of All Time" Mandate — Dec 27, 2026)
To ensure the system NEVER plateaus or waits for manual prompts:
- **Nightly First-Principles Invention (Sora):** Every nightly dream pass MUST invent **3 non-consensus, out-of-the-box hypotheses** that mainstream sports-betting models ignore — explicitly borrowing mechanisms from adjacent fields:
  - *Financial / Options Math:* Tail-risk / copula pricing, volatility-of-volatility on player minutes, RFQ market-maker inventory/skew exploitation, stale-quote latency arbitrage.
  - *Survival & Stochastic Process Modeling:* Foul-trouble hazard curves, blowout benching survival models, pitcher pitch-count / times-through-order decay curves, goalie workload/rebound fatigue.
  - *Game Theory & Micro-Incentives:* Coach rotation rigidity, contract/milestone incentives, referee/umpire crew bias interactions with pace/fouls, back-to-back altitude/timezone circadian decay, lineup-graph synergy when a specific secondary starter is OUT.
- **Self-Feeding Evolution:** Auto-rank every new contrarian idea in `research/dreamer/CONTRARIAN_BACKLOG.md`, auto-queue the top 1–2 for **Devon** to prototype on Freebuff/Agent37/Runpod/DAEX and **Maya** to red-team, and automatically retire dead families in `hypothesis_families.jsonl` so 100% of compute continuously migrates toward the highest-EV unexplored edges.
