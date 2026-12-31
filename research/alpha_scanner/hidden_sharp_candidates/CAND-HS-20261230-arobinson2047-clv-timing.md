# CAND-HS-20261230-arobinson2047-clv-timing - Hidden Sharp Backtest Hypothesis

- **Created:** 2026-12-30 22:56 PST (crawler cycle 112)
- **Assigned:** Devon (Alpha & Simulation backtest) + Marcus (Sandbox League paper lane)
- **Status:** PENDING AUDIT - not backtested; do NOT treat as EDGE
- **Source candidate:** arobinson2047 (github) - hidden_sharp_score 4.92
- **Sport niche:** NBA
- **Primary structural method:** `clv_timing`
- **All inferred method tags:** clv_timing, mechanics_injury_goalie
- **Evidence note:** Source candidate: arobinson2047 (github; hidden_sharp_score 4.92). Inferred from public text only - NOT verified P&L.

## Evidence from public feed
- Best title: arobinson2047/sports-betting-pipeline
- Best URL: https://github.com/arobinson2047/sports-betting-pipeline
- Quote: > End-to-end automated sports betting data warehouse (Python, dbt, DuckDB, Streamlit, Docker, GitHub Actions) featuring multi-book +EV scanning, de-vigged Closing Line Value (CLV), injury-adjusted NBA Elo modeling, and Discord webhook alerts. | README: # Multi-Sport +EV, Closing Line Value (CLV) & NBA Elo Data Warehouse [ ]( [ ]( An end-to-
- Other: [arobinson2047/sports-betting-pipeline](https://github.com/arobinson2047/sports-betting-pipeline) - github.com

## Hypothesis
Test a pre-lock CLV timing filter for NBA: do legs selected in the inferred early/closing window earn positive CLV versus closing no-vig consensus and survive real-vig asks/fees?

## Test plan
1. Rebuild pregame line snapshots and ET slate dates from derived research parquets; never open protected DBs.
2. Split by timing window (open -> pre-tip) and evaluate beat-the-close rate, calibration, then net ROI vs real-vig consensus and real Kalshi asks.
3. Walk-forward folds; report date-clustered bootstrap CIs and BH correction across variants.

## Data & guardrails
- Use derived public research parquets/JSONs only (ET slate-date joins, full multi-date F3 coverage); never open master.db / odds_hist.db / pm.db / snapshots.db.
- Real-vig consensus or real Kalshi asks only; never claim taker/maker ROI from zero-vig translated_main_fair rows.
- Maker-priced ROI must include maker_fill_simulator.py fill-conditional adverse selection.
- No Dec 27+ holdout data; no bets or trading APIs; read-only research.
