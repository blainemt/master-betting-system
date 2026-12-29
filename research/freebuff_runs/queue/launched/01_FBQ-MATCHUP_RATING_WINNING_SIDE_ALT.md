# FBQ-MATCHUP_RATING_WINNING_SIDE_ALT: Pregame Matchup Rating for Winning-Side Safe Alt Lines

## Goal
Blaine lost multiple slips by taking the losing side of a matchup (e.g., underdog alt cushion / wrong side of a blowout) instead of rating which team controls the matchup and taking a **safe alt line on the winning/dominant side** (e.g., dominant-side ML, conservative alt spread, or dominant-side safe alt total/floor).

Build and walk-forward test a **pregame Matchup Rating** across NBA, NFL, and NHL (core sports) that:
1. Scores each game's **dominance & blowout asymmetry** before tip/kick/puck drop using strictly pregame features:
   - Sharp/consensus moneyline & spread (and open-to-pregame line movement where available in `data/odds_hist.db`, opened strictly read-only via `uri=True` `?mode=ro` + `PRAGMA query_only = ON`)
   - Rolling pregame team strength gap (net rating / scoring margin / xG or goal diff / EPA or point diff, home/away split, rest & back-to-back differential, recent form)
   - Injury/goalie/availability gap where present in pregame logs
2. Tests the exact side-selection question on **real historical Kalshi pregame quotes** (`ask >= 0.80`, strictly pregame, `max_date <= 2026-12-26`):
   - **Arm A (Dominant-side safe alt):** Taking the higher-rated/favored side on a safe alt line (e.g. favorite ML, favorite conservative alt spread like -1.5 / -2.5 / +1.5, or dominant-side alt floor)
   - **Arm B (Losing/underdog-side alt cushion):** Taking the lower-rated/underdog side on a big alt cushion (e.g. underdog +12.5 / +2.5 goals) at the **same Kalshi ask band** (80–85¢, 85–90¢, 90–95¢, 95¢+)
   - **Arm C (Blowout-risk veto):** Filtering out underdog alt cushions and opposing-side ceiling/spread legs when Matchup Rating indicates high blowout tail risk
3. Evaluate strictly out-of-sample (walk-forward by date, cluster-robust t-stats by game and date, Brier/log-loss, realized hit rate vs Kalshi ask after real fees, and simulated 3/5/8/12-leg pregame combo impact after empirical RFQ haircut).

## Strict Guardrails
- **NEVER** touch `master.db`, `pm.db`, `snapshots.db`, `-wal`/`-shm`, `:8787`, or live production models.
- **ONLY** open `data/odds_hist.db` read-only (`?mode=ro`, `PRAGMA query_only = ON`) plus existing research/parquet/JSONL files and public Kalshi historical API if needed.
- **Hard date cutoff:** `max_date <= 2026-12-26`. Never open or score Dec 27, 2026+ or the Dec 28–Feb 25 final holdout.
- Log all tested variants in the multiple-testing ledger (`experiment_log.jsonl` / `multiple_testing_ledger.csv`). Promotion bar: forward cluster-robust `t >= 3.0`, positive EV vs real Kalshi ask after fees.
- Save report to `/workspace/master-betting/research/freebuff_runs/outputs/matchup_rating_winning_side_alt.md` and summary JSON alongside it.
