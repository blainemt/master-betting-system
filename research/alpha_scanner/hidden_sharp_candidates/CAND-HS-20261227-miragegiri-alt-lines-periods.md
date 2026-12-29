# CAND-HS-20261227-miragegiri-alt-lines-periods - Hidden Sharp Backtest Hypothesis

- **Created:** 2026-12-27 23:40 PST (crawler cycle 6)
- **Assigned:** Devon (Alpha & Simulation backtest) + Marcus (Sandbox League paper lane)
- **Status:** PENDING AUDIT - not backtested; do NOT treat as EDGE
- **Source candidate:** MirageGiri (github) - hidden_sharp_score 5.32
- **Sport niche:** NFL
- **Primary structural method:** `alt_lines_periods`
- **All inferred method tags:** alt_lines_periods, verification_quant
- **Evidence note:** Source candidate: MirageGiri (github; hidden_sharp_score 5.32). Inferred from public text only - NOT verified P&L.

## Evidence from public feed
- Best title: MirageGiri/SportsProps
- Best URL: https://github.com/MirageGiri/SportsProps
- Quote: > Calibrated NFL prediction engine. Possession-level Monte Carlo simulation, player prop distributions, walk-forward validation across 2018 to 2025, and a tool-calling chat layer.
- Other: [MirageGiri/SportsProps](https://github.com/MirageGiri/SportsProps) - github.com

## Hypothesis
Test alt-line ladder and 1Q/1H/period mispricing for NFL: is calibration error larger on alternate lines and period markets than on full-game main lines?

## Test plan
1. Build period/alt-line outcome panels from public play-by-play/box-score derived files.
2. Fit a period-aware model; compare fair probability vs real-vig consensus / real Kalshi ask; never use zero-vig translated_main_fair for ROI.
3. Report calibration first, then net ROI with chronological folds and clustered CIs.

## Data & guardrails
- Use derived public research parquets/JSONs only (ET slate-date joins, full multi-date F3 coverage); never open master.db / odds_hist.db / pm.db / snapshots.db.
- Real-vig consensus or real Kalshi asks only; never claim taker/maker ROI from zero-vig translated_main_fair rows.
- Maker-priced ROI must include maker_fill_simulator.py fill-conditional adverse selection.
- No Dec 27+ holdout data; no bets or trading APIs; read-only research.
