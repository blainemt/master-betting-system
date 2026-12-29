# CAND-HS-20261227-jonjonz7-clv-timing - Hidden Sharp Backtest Hypothesis

- **Created:** 2026-12-27 23:28 PST (crawler cycle 3)
- **Assigned:** Devon (Alpha & Simulation backtest) + Marcus (Sandbox League paper lane)
- **Status:** PENDING AUDIT - not backtested; do NOT treat as EDGE
- **Source candidate:** JonJonz7 (github) - hidden_sharp_score 6.00
- **Sport niche:** NFL
- **Primary structural method:** `clv_timing`
- **All inferred method tags:** clv_timing, verification_quant
- **Evidence note:** Source candidate: JonJonz7 (github; hidden_sharp_score 6.00). Inferred from public text only - NOT verified P&L.

## Evidence from public feed
- Best title: JonJonz7/sports-betting-analytics
- Best URL: https://github.com/JonJonz7/sports-betting-analytics
- Quote: > NFL win-probability model vs the betting market: Parquet + DuckDB warehouse, Elo + walk-forward model, backtest with bootstrap CIs. Result: no edge. | README: # EdgeIQ: an NFL model vs the betting market A self-directed data engineering and analytics project. It ingests **every NFL game since 1999 with real closing betting lines** ([nflve
- Other: [JonJonz7/sports-betting-analytics](https://github.com/JonJonz7/sports-betting-analytics) - github.com

## Hypothesis
Test a pre-lock CLV timing filter for NFL: do legs selected in the inferred early/closing window earn positive CLV versus closing no-vig consensus and survive real-vig asks/fees?

## Test plan
1. Rebuild pregame line snapshots and ET slate dates from derived research parquets; never open protected DBs.
2. Split by timing window (open -> pre-tip) and evaluate beat-the-close rate, calibration, then net ROI vs real-vig consensus and real Kalshi asks.
3. Walk-forward folds; report date-clustered bootstrap CIs and BH correction across variants.

## Data & guardrails
- Use derived public research parquets/JSONs only (ET slate-date joins, full multi-date F3 coverage); never open master.db / odds_hist.db / pm.db / snapshots.db.
- Real-vig consensus or real Kalshi asks only; never claim taker/maker ROI from zero-vig translated_main_fair rows.
- Maker-priced ROI must include maker_fill_simulator.py fill-conditional adverse selection.
- No Dec 27+ holdout data; no bets or trading APIs; read-only research.
