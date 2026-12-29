# 00_FBQ-ALL_TIME_IDEAS_MASTER_AUDIT_AND_TEST: Master Audit & Systematic Testing of All Captured Ideas

## Goal
Collect every betting, modeling, correlation, simulation, and market-microstructure idea ever captured across `/workspace/master-betting` (research notes, completed Freebuff/DAEX/Agent37/Runpod reports, `BLAINE_STANDING_ORDERS.md`, `ALPHA_DIGEST.md`, `EXPLORATION_LOG.md`, `DREAM_JOURNAL.md`, and archived specs), deduplicate them, rank them by expected EV on 85–95%+ parlay legs / positive-correlation stacks / 1Q-1H markets, and systematically test every untested high-leverage idea with ZERO Grok token burn.

## Hard Safety Locks
- **NEVER** modify live production code (`game_model.py`, `picks.py`, live placers) or place live bets.
- **NEVER** open or copy `master.db`, `pm.db`, `snapshots.db`, `-wal`/`-shm`, or `:8787`.
- **ONLY** `data/odds_hist.db` is approved strictly read-only (`sqlite3` `uri=True` with `?mode=ro` and `PRAGMA query_only = ON`), with strict holdout lock `max_date <= 2026-12-26` (Dec 27+ and Dec 28–Feb 25 final holdout stay unopened).
- Winning ideas go to a **paper test on single contracts** first, tracked in the multiple-testing ledger (`research/dreamer/hypothesis_families.jsonl`), and wait for Blaine's explicit approval before live promotion.

## Execution Plan (Devon + Maya + Sora)
1. **Inventory (Sora):** Scan all markdown/JSON/text research files in `/workspace/master-betting/research/` and repo docs to build `research/dreamer/ALL_TIME_IDEAS_INVENTORY.md`. Tag every idea as:
   - `TESTED_WINNER` (forward OOS t-stat >= 3.0 & real-fee positive EV -> ready for paper-test queue)
   - `TESTED_DEAD_END` (failed OOS or fee-negative -> archived so we never re-run it)
   - `UNTESTED_HIGH_LEVERAGE` (ranked top-to-bottom by expected edge on core 6 sports: NBA, NFL, NHL, NCAAB, NCAAF, MLB)
2. **Build & Test (Devon):** Auto-generate clean, isolated backtest scripts/specs for the top `UNTESTED_HIGH_LEVERAGE` ideas and execute them on Freebuff / Agent37 Tier 2 (200 GB RAM) / Runpod GPU / DAEX Cloud.
3. **Red-Team Audit (Maya):** Audit every candidate winner for leakage, exact Kalshi fee math (never 100x off), realistic bid/ask fills, sample size, and multiple-testing penalty before marking it `PAPER_TEST_READY`.
4. **Summary for Blaine:** Write a crisp top-10 ranked summary in `research/dreamer/PAPER_TEST_READY.md` so Blaine can approve winners cleanly.
