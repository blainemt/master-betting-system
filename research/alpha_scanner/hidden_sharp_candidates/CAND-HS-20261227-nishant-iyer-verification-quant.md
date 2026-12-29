# CAND-HS-20261227-nishant-iyer-verification-quant - Hidden Sharp Backtest Hypothesis

- **Created:** 2026-12-27 23:28 PST (crawler cycle 3)
- **Assigned:** Devon (Alpha & Simulation backtest) + Marcus (Sandbox League paper lane)
- **Status:** PENDING AUDIT - not backtested; do NOT treat as EDGE
- **Source candidate:** Nishant-Iyer (github) - hidden_sharp_score 6.32
- **Sport niche:** NFL
- **Primary structural method:** `verification_quant`
- **All inferred method tags:** verification_quant
- **Evidence note:** Source candidate: Nishant-Iyer (github; hidden_sharp_score 6.32). Inferred from public text only - NOT verified P&L.

## Evidence from public feed
- Best title: Nishant-Iyer/NFL-Gambling-Market-Analysis
- Best URL: https://github.com/Nishant-Iyer/NFL-Gambling-Market-Analysis
- Quote: > Can a model beat NFL Over/Under lines? Elo, rest, travel and weather features, walk-forward backtesting over 5,460 games, and Kelly betting simulation with an in-browser demo. | topics: data-science, machine-learning, python, random-forest, sports-analytics, xgboost | README: # NFL Betting Market Analysis Can a model beat the bookmakers' 
- Other: [Nishant-Iyer/NFL-Gambling-Market-Analysis](https://github.com/Nishant-Iyer/NFL-Gambling-Market-Analysis) - github.com

## Hypothesis
Reproduce the public calibration/backtest method from Nishant-Iyer for NFL and test whether it adds out-of-sample information beyond closing no-vig consensus.

## Test plan
1. Read the public post/code and rebuild features from derived core-6 panels; no protected DBs.
2. Score calibration/Brier/log loss walk-forward, then net ROI vs real-vig asks; no synthetic-ask ROI.
3. Report clustered CIs + BH correction; mark NO EDGE if it does not survive.

## Data & guardrails
- Use derived public research parquets/JSONs only (ET slate-date joins, full multi-date F3 coverage); never open master.db / odds_hist.db / pm.db / snapshots.db.
- Real-vig consensus or real Kalshi asks only; never claim taker/maker ROI from zero-vig translated_main_fair rows.
- Maker-priced ROI must include maker_fill_simulator.py fill-conditional adverse selection.
- No Dec 27+ holdout data; no bets or trading APIs; read-only research.
