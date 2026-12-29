# CAND-HS-20261227-u-antique-skirt6824-verification-quant - Hidden Sharp Backtest Hypothesis

- **Created:** 2026-12-27 23:44 PST (crawler cycle 7)
- **Assigned:** Devon (Alpha & Simulation backtest) + Marcus (Sandbox League paper lane)
- **Status:** PENDING AUDIT - not backtested; do NOT treat as EDGE
- **Source candidate:** u/Antique_Skirt6824 (reddit) - hidden_sharp_score 5.28
- **Sport niche:** NFL
- **Primary structural method:** `verification_quant`
- **All inferred method tags:** verification_quant
- **Evidence note:** Source candidate: u/Antique_Skirt6824 (reddit; hidden_sharp_score 5.28). Inferred from public text only - NOT verified P&L.

## Evidence from public feed
- Best title: Built a walk-forward NFL Elo model and backtested it against 25 years of closing lines. Market won. Sharing the honest numbers.
- Best URL: https://www.reddit.com/r/algobetting/comments/1we9mcf/built_a_walkforward_nfl_elo_model_and_backtested/
- Quote: > I spent a while building an Elo-based NFL win-probability model from scratch — walk-forward only, no lookahead — and backtested it against real historical Vegas closing lines (nflverse's public `games.csv`, 2002–2025, first 3 seasons burned in as a rating warm-up). Setup: standard Elo, HOME_ADV=60, K=20, margin-of-victory multiplier. De-v
- Other: [Built a walk-forward NFL Elo model and backtested it against 25 years of closing lines. Ma](https://www.reddit.com/r/algobetting/comments/1we9mcf/built_a_walkforward_nfl_elo_model_and_backtested/) - reddit.com/r/algobetting

## Hypothesis
Reproduce the public calibration/backtest method from u/Antique_Skirt6824 for NFL and test whether it adds out-of-sample information beyond closing no-vig consensus.

## Test plan
1. Read the public post/code and rebuild features from derived core-6 panels; no protected DBs.
2. Score calibration/Brier/log loss walk-forward, then net ROI vs real-vig asks; no synthetic-ask ROI.
3. Report clustered CIs + BH correction; mark NO EDGE if it does not survive.

## Data & guardrails
- Use derived public research parquets/JSONs only (ET slate-date joins, full multi-date F3 coverage); never open master.db / odds_hist.db / pm.db / snapshots.db.
- Real-vig consensus or real Kalshi asks only; never claim taker/maker ROI from zero-vig translated_main_fair rows.
- Maker-priced ROI must include maker_fill_simulator.py fill-conditional adverse selection.
- No Dec 27+ holdout data; no bets or trading APIs; read-only research.
