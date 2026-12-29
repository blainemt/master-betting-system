# CAND-20261228-parlaymarket-automated-market-making-parlay-style - ParlayMarket: Automated Market Making for Parlay-style Joint Contracts

- **Discovered:** 2026-12-28 07:28 PST (cycle 3)
- **Source:** arxiv - https://arxiv.org/abs/2603.22596v3
- **Sniper score:** 6.89 / 10 (novelty 0.47, testability 0.56, parlay/1Q-1H relevance 1.00)
- **Authors / owner:** Ranvir Rana, Viraj Nadkarni, Niusha Moshrefi, Pramod Viswanath
- **Published:** 2026-03-23T21:45:38Z
- **Status:** PENDING AUDIT - not backtested; do not treat as EDGE

## Signal
> Prediction markets are powerful mechanisms for information aggregation, but existing designs are optimized for single-event contracts. Traders frequently express beliefs about joint outcomes - sports parlays, conditional forecasts, multi-scenario financial bets. Current platforms either prohibit such trades or rely on ad hoc mechanisms that ignore correlation structure, resulting in inefficient prices and fragmented liquidity. We introduce \textbf{\textit{ParlayMarket}}, an automated market-maker for parlay-style joint contracts. The mechanism maintains a shared pairwise exponential-family belief state, so all base and parlay prices are marginals of one coherent distribution. This compresses

## Why it was promoted
- Matched concepts: correlation, market making
- Relevance hits: parlay, correlation
- Testability hits: distribution
- Repo novelty: 0.47 (low token overlap with existing reports/candidates)

## Hypothesis stub
Test whether the joint/correlation structure described in "ParlayMarket: Automated Market Making for Parlay-style Joint Contracts" improves same-game/parlay leg pricing versus the independent-leg baseline on core-6 historical panels, with walk-forward folds and date-clustered confidence intervals.

## Test plan (for Claude / Freebuff audit)
1. Read the full paper; confirm the dataset, formula, and out-of-sample protocol before any backtest.
2. Rebuild correlation from public play-by-play/box-score/odds derived panels (core-6 sports); never open protected DBs (master.db/pm.db/snapshots.db).
3. Use America/New_York (ET) slate-date joins on UTC game timestamps; require full multi-date F3 coverage.
4. Evaluate walk-forward out-of-sample: calibration/log loss first, then net ROI vs real-vig consensus and real Kalshi ask; never claim ROI from zero-vig translated_main_fair rows.
5. Report date-clustered bootstrap CIs and BH correction across variants; mark NO EDGE if the effect does not survive.

## Data needed
Public core-6 play-by-play, box scores, injury/lineup, and odds/Kalshi snapshots already in derived research parquets; no new paid feeds required for a first pass.

