# 00_FBQ-AGENT37_247_MILLION_SCALE_ENGINE: Build 24/7 Agent37 Auto-Feeder Daemon + Million-Scale Vectorized Hypothesis Engine

## Priority: IMMEDIATE (Fix Idle Agent37 Bottleneck + 1000x Testing Scale)
Agent37 Tier 2 (200 GB RAM, ~$106 balance, runner at `research/agent37_fleet/agent37_runner.py`, key at `/home/box/.agent37_api_key`) is currently idle (last job 1:15 PM PT). Blaine explicitly directed us to:
1. Keep Agent37 continuously saturated 24/7 with zero Grok token burn (just like `research/daex_cloud/daex_247_daemon.py`).
2. Stop testing 5 hand-picked ideas at a time — scale to **100,000–1,000,000+ vectorized hypothesis combinations** on Agent37's 200 GB RAM with rigorous multiple-testing control.

## Hard Safety Locks
- **ZERO live bets, ZERO edits to live code (`game_model.py`, `picks.py`, live placers).**
- **Protected DBs sealed:** NEVER open `master.db`, `pm.db`, `snapshots.db`, `-wal`/`-shm`, or `:8787`. Strictly read-only `data/odds_hist.db` (`uri=True`, `?mode=ro`, `PRAGMA query_only = ON`) with `max_date <= 2026-12-26` (Dec 27+ and Dec 28–Feb 25 final holdout stay unopened).
- Respect the **$75/cycle spend guardrail** and log Agent37 balance after each batch.

## Deliverables
1. **Standalone 24/7 Agent37 Auto-Feeder Daemon (`research/agent37_fleet/agent37_247_daemon.py`):**
   - Lightweight (< 30 MB RAM on the box) loop that watches Agent37 job status, downloads completed results, and immediately dispatches the next queued heavy job so Agent37 never sits idle.
   - Start it detached right away and verify its first live Agent37 job is running and burning real compute.
2. **Million-Scale Vectorized Combinatorial Sweep (`research/agent37_fleet/jobs/million_scale_sweep_v1.py`):**
   - Vectorized NumPy/Numba/Polars grid engine running on Agent37 Tier 2 (200 GB RAM) that systematically screens **100,000 to 1,000,000+ structured combinations** across:
     - **6 Core Sports:** NBA, NFL, NHL, NCAAB, NCAAF, MLB
     - **Market & Period Axes:** Full-game, 1Q, 1H, alt spreads (key hooks -6.5/-2.5/+3.5/+7.5), extreme tail totals (NHL NO Over 9.5, NBA/NFL/MLB alt totals), `*PROT` star scoring/yardage floors
     - **Structural Regimes:** Blowout-spread bands, pace/total tiers, rest/B2B/travel, favorite vs. underdog trailing scripts, sharp-consensus velocity thresholds, positive-correlation pair structures, leg-count & ladder portfolio mixes
   - **Strict Anti-Overfitting Gate (Maya's Law):**
     - Exact Kalshi fee math (never 100x off).
     - Walk-forward time splits (`train -> val -> OOS`, all `<= 2026-12-26`).
     - **Multiple-testing correction** (Benjamini-Hochberg FDR + Bonferroni / deflated Sharpe ratio counting EVERY combination tested in `research/dreamer/hypothesis_families.jsonl`).
     - Output ONLY the top surviving structural clusters (not single lucky cells) into `research/agent37_fleet/outputs/MILLION_SCALE_SURVIVORS.md` and `research/dreamer/PAPER_TEST_READY.md` for Blaine's sign-off.
