# News-Latency Live Trigger — Empirical Findings & Architecture Proposal (GB-209 Round 4)

**Date:** Dec 30, 2026 (PT) | **Status:** Proposal + Dry-Run Verified (NO live orders placed)

## 1. Empirical Repricing Latency (Strictly Pre-Holdout: Nov 14 – Dec 27, 2026)
Measured across **502 pre-tip matched NBA OUT/Doubtful/Scratch injury shocks** (`data/edge_watch/news_watch.db`) against **316,440 sub-minute Kalshi `KXNBASPREAD` ticks** and **OddsAPI NBA spread snapshots**:

| Venue | Events Matched | Moves ≥ Threshold | Median Time to 50% Repricing | Median Time to 90% Repricing | Mean Post-News CLV | Blind Fade Injured-Team Hit Rate |
|---|---:|---:|---:|---:|---:|---:|
| **Kalshi (`KXNBASPREAD`)** | 233 | 46 (≥ 1.5¢) | **43.7 min** | **61.4 min** | +0.02¢ | 35.2% vs 41.6% implied (19.6% on big moves) |
| **Sportsbooks (OddsAPI NBA spreads)** | 114 | 33 (≥ 0.5 pts) | **33.7 min** | — | +0.23 pts | 42.1% ATS (37.5% on rotation ≥20m) |

### Key Findings & Guardrail
1. **Kalshi lags sportsbooks by ~10 minutes** on repricing after injury news (`43.7 min` vs `33.7 min` median t50).
2. **CRITICAL GUARDRAIL — Never blindly fade the injured team on spreads:** ESPN's injury feed (`news_watch.db`) lags official NBA 1:30/5:30 PM ET reports and beat-writer tweets; by the time ESPN updates, late retail flow overreacts to headlines and blind spread fades hit only **35.2%–42.1%**.
3. **Where the real latency edge lives:** Teammate player-prop vacated-usage legs (`KXNBAPTS`, `KXNBAREB`, `KXNBAAST`) and model-confirmed ML/total legs where our live promoted model (`nba_props_b22_cal_v1.pkl` with `vacated_adj` + `p_sharp_minus_soft`) re-scores BEFORE Kalshi finishes repricing.

## 2. Proposed Live Trigger Architecture (`research/live_snipe/news_latency_trigger.py`)
1. **Ingest (fast pre-ESPN priority):**
   - Primary: `data/lake/layer=bronze/source=kalshi_listener/` (live streams: `lifecycle`, `market_positions`, `ticker`, `trades`) + `research/availability/` (Injury & Lineup Watcher) + official NBA injury report PDFs.
   - Secondary: `data/edge_watch/news_watch.db` (deduped OUT/Doubtful/Scratch shocks).
2. **Filter & Re-Score:**
   - Exclude props on the injured player; **hard-block blind `KXNBASPREAD` fades**.
   - Route impacted teammate props and game legs through `research/live_snipe/mandatory_model_gate.py::check_leg(leg, floor=0.87)` (which calls `promoted_mainline_models.py` with `MB_PROMOTED_MAINLINE_GATE=1`).
3. **Hard Execution Gates (never bypassed):**
   - `model_p >= 0.87`, `0.87 <= ask <= 0.95`, `model_p >= ask`, and **side-first gate** (`model_lean == leg_side`).
   - Output ranked candidate alerts to Live Parlay Sniper (`research/live_snipe/fast_parlay_placer.py`) only when explicitly enabled; default mode is `--dry-run`.
