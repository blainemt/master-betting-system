# 00_FBQ-UNIFIED_UPTIME_AND_EFFICIENCY_ENGINE: Unified 24/7 Fleet Uptime Watchdog + Shared Parquet Feature Mart

## Owner: Sam (Systems, Uptime & Efficiency Manager)
## Goal
Make the entire non-Grok research & sandbox machine 10x–100x faster, cheaper, and 99.9% self-healing with ZERO Grok token burn.

## Hard Safety Locks
- Read-only on `data/odds_hist.db` (`uri=True`, `?mode=ro`, `PRAGMA query_only = ON`, `max_date <= 2026-12-26`). NEVER touch `master.db`, `pm.db`, `snapshots.db`, `:8787`, live models, or Dec 27+ holdout.

## Deliverables
1. **Unified 24/7 Uptime Watchdog (`research/ops/fleet_uptime_watchdog.py`):**
   - Lightweight (< 15 MB RAM) detached supervisor polling every 5 minutes:
     - Verifies `daex_247_daemon.py`, `agent37_247_daemon.py`, Freebuff nonstop runner, and `tmux` session `claude-rc` are alive; auto-restarts any crashed daemon cleanly and logs to `research/ops/UPTIME_LOG.md`.
     - Automatically resets Freebuff back to its daily allowance at 12:00 AM PT each day before touching wallet hours.
     - Monitors box `MemAvailable` (alerts/throttles heavy local processes if `< 3 GiB` so the control plane never crashes).
2. **Shared Pre-Computed Parquet Feature Mart (`research/ops/build_feature_mart.py`):**
   - Extract clean, read-only historical tables (`<= 2026-12-26`) into compressed Parquet under `research/feature_mart/` so Agent37 Tier 2 jobs load in < 1 second instead of re-querying SQLite on every run.
3. **Hypothesis Hash Deduplicator + Two-Stage Funnel Helper (`research/ops/dedup_and_funnel.py`):**
   - Deterministic hash check against `research/dreamer/hypothesis_families.jsonl` so no worker ever re-runs an already-killed combo, plus a standard Stage-1 fast NumPy filter -> Stage-2 deep simulation interface.

## 4. Free Public Play-by-Play & Stint Ingestion ($0 — Blaine 95% Stat-Precision North Star)
Extend `research/ops/build_feature_mart.py` to pull and cache **free public play-by-play / stint / lineup data** (`<= 2026-12-26`) into `research/feature_mart/pbp/` for $0:
- **NBA:** `nba_api` / public play-by-play & quarter-by-quarter rotation stints (exact minutes, Q1/Q4 splits, foul-trouble subs, usage/FGA/REB/AST per minute).
- **NFL:** `nflverse` (`nfl_data_py` / GitHub Parquet releases) — play-by-play, snap counts, route participation, air yards, PROE, red-zone share.
- **NHL:** Free official NHL play-by-play / shift-chart API — exact EV/PP TOI, shot attempts/SOG, goalie saves, empty-net timestamps.
- **MLB:** `pybaseball` / Statcast — pitch-by-pitch pitch counts, times-through-order decay, K%/BB%/hard-hit%, bullpen usage.
- **North-Star KPI:** Drive opportunity-volume MAE (minutes/snaps/TOI/pitch-count/attempts) and 85–95%+ tail calibration error monotonically toward pinpoint 95%+ precision across every stat and sport.
