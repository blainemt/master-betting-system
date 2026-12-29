# CAND-HS-20261227-jacobiusmakes-clv-timing - Hidden Sharp Backtest Hypothesis

- **Created:** 2026-12-27 23:40 PST (crawler cycle 6)
- **Assigned:** Devon (Alpha & Simulation backtest) + Marcus (Sandbox League paper lane)
- **Status:** PENDING AUDIT - not backtested; do NOT treat as EDGE
- **Source candidate:** JacobiusMakes (github) - hidden_sharp_score 5.77
- **Sport niche:** NBA
- **Primary structural method:** `clv_timing`
- **All inferred method tags:** clv_timing, market_microstructure, positive_correlation
- **Evidence note:** Source candidate: JacobiusMakes (github; hidden_sharp_score 5.77). Inferred from public text only - NOT verified P&L.

## Evidence from public feed
- Best title: JacobiusMakes/betting-model-starter
- Best URL: https://github.com/JacobiusMakes/betting-model-starter
- Quote: > Sports betting model in Python: NBA spread model on 360 fictional games. Notebooks on closing line value, line shopping, no-vig odds. No API key. | topics: backtesting, closing-line-value, jupyter, nba-analytics, odds-api, parlay-api, python, scikit-learn, sports-analytics, sports-betting, sports-betting-model, sports-odds, template | REA
- Other: [JacobiusMakes/betting-model-starter](https://github.com/JacobiusMakes/betting-model-starter) - github.com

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
