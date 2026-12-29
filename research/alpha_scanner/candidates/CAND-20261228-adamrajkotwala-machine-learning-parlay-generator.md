# CAND-20261228-adamrajkotwala-machine-learning-parlay-generator - adamrajkotwala/machine-learning-parlay-generator

- **Discovered:** 2026-12-28 08:35 PST (cycle 5)
- **Source:** github - https://github.com/adamrajkotwala/machine-learning-parlay-generator
- **Sniper score:** 7.45 / 10 (novelty 0.47, testability 0.72, parlay/1Q-1H relevance 1.00)
- **Authors / owner:** adamrajkotwala
- **Published:** 2025-12-30T04:54:56Z
- **Status:** PENDING AUDIT - not backtested; do not treat as EDGE

## Signal
> Scraping and cleaning NBA data, then training a model to accurately predict NBA props, while taking into consideration a variety of potential correlations that may affect a player's performance. These results will be used to asses risk in common sports betting platform odds, crafting low risk parlays that follow a technique I employ manually.

## Why it was promoted
- Matched concepts: n/a
- Relevance hits: parlay
- Testability hits: model
- Repo novelty: 0.47 (low token overlap with existing reports/candidates)

## Hypothesis stub
Translate the "adamrajkotwala/machine-learning-parlay-generator" idea into a player-prop distribution (minutes/opportunity x per-minute rate -> count distribution) and test calibration and net ROI against real-vig closing prices.

## Test plan (for Claude / Freebuff audit)
1. Audit the linked repo (README, license, data inputs) and reproduce its core result on our historical panels before trusting it.
2. Rebuild the signal from public play-by-play/box-score/odds derived panels (core-6 sports); never open protected DBs (master.db/pm.db/snapshots.db).
3. Use America/New_York (ET) slate-date joins on UTC game timestamps; require full multi-date F3 coverage.
4. Evaluate walk-forward out-of-sample: calibration/log loss first, then net ROI vs real-vig consensus and real Kalshi ask; never claim ROI from zero-vig translated_main_fair rows.
5. Report date-clustered bootstrap CIs and BH correction across variants; mark NO EDGE if the effect does not survive.

## Data needed
Public core-6 play-by-play, box scores, injury/lineup, and odds/Kalshi snapshots already in derived research parquets; no new paid feeds required for a first pass.

