# CAND-HS-20261227-u-aggressive-builder21-clv-timing - Hidden Sharp Backtest Hypothesis

- **Created:** 2026-12-27 23:40 PST (crawler cycle 6)
- **Assigned:** Devon (Alpha & Simulation backtest) + Marcus (Sandbox League paper lane)
- **Status:** PENDING AUDIT - not backtested; do NOT treat as EDGE
- **Source candidate:** u/Aggressive-Builder21 (reddit) - hidden_sharp_score 5.35
- **Sport niche:** MLB
- **Primary structural method:** `clv_timing`
- **All inferred method tags:** clv_timing, market_microstructure, positive_correlation, verification_quant
- **Evidence note:** Source candidate: u/Aggressive-Builder21 (reddit; hidden_sharp_score 5.35). Inferred from public text only - NOT verified P&L.

## Evidence from public feed
- Best title: Update on the model I've been building — 6 years of backtest dev, ~2 months live so far
- Best URL: https://www.reddit.com/r/algobetting/comments/1topaf8/update_on_the_model_ive_been_building_6_years_of/
- Quote: > Spent a long time building a systematic model for sports markets —portfolio of rules-based strategies, each targeting a specific structural inefficiency (correlation mispricing in parlays, over-bias in totals, HFA decay, etc.). Every strategy went thesis-first → 6 years of backtest → walk-forward validation with out-of-sample testing → pr
- Other: [Update on the model I've been building — 6 years of backtest dev, ~2 months live so far](https://www.reddit.com/r/algobetting/comments/1topaf8/update_on_the_model_ive_been_building_6_years_of/) - reddit.com/r/algobetting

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
