# CAND-HS-20261227-hrishikeshkochale-clv-timing - Hidden Sharp Backtest Hypothesis

- **Created:** 2026-12-27 23:15 PST (crawler cycle 2)
- **Assigned:** Devon (Alpha & Simulation backtest) + Marcus (Sandbox League paper lane)
- **Status:** PENDING AUDIT - not backtested; do NOT treat as EDGE
- **Source candidate:** hrishikeshkochale (github) - hidden_sharp_score 6.00
- **Sport niche:** MLB
- **Primary structural method:** `clv_timing`
- **All inferred method tags:** clv_timing, verification_quant
- **Evidence note:** Source candidate: hrishikeshkochale (github; hidden_sharp_score 6.00). Inferred from public text only - NOT verified P&L.

## Evidence from public feed
- Best title: hrishikeshkochale/Dynamic-MLB-Betting-Model-Probabilistic-Sports-Forecasting-using-Market-Machine-Learning-Features
- Best URL: https://github.com/hrishikeshkochale/Dynamic-MLB-Betting-Model-Probabilistic-Sports-Forecasting-using-Market-Machine-Learning-Features
- Quote: > Leakage-free MLB moneyline model on 3.3M Retrosheet plate appearances and 32,870 games of closing odds. Walk-forward validation, calibration and an EV/Kelly backtest. Beats Elo; does not beat the closing line. | README: # Dynamic MLB Betting Model (v4.1) [ ]( **Can a leakage-free machine learning model beat the MLB moneyline market?** Thi
- Other: [hrishikeshkochale/Dynamic-MLB-Betting-Model-Probabilistic-Sports-Forecasting-using-Market-](https://github.com/hrishikeshkochale/Dynamic-MLB-Betting-Model-Probabilistic-Sports-Forecasting-using-Market-Machine-Learning-Features) - github.com

## Hypothesis
Test a pre-lock CLV timing filter for MLB: do legs selected in the inferred early/closing window earn positive CLV versus closing no-vig consensus and survive real-vig asks/fees?

## Test plan
1. Rebuild pregame line snapshots and ET slate dates from derived research parquets; never open protected DBs.
2. Split by timing window (open -> pre-tip) and evaluate beat-the-close rate, calibration, then net ROI vs real-vig consensus and real Kalshi asks.
3. Walk-forward folds; report date-clustered bootstrap CIs and BH correction across variants.

## Data & guardrails
- Use derived public research parquets/JSONs only (ET slate-date joins, full multi-date F3 coverage); never open master.db / odds_hist.db / pm.db / snapshots.db.
- Real-vig consensus or real Kalshi asks only; never claim taker/maker ROI from zero-vig translated_main_fair rows.
- Maker-priced ROI must include maker_fill_simulator.py fill-conditional adverse selection.
- No Dec 27+ holdout data; no bets or trading APIs; read-only research.
