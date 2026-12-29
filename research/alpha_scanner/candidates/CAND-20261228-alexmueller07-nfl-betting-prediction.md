# CAND-20261228-alexmueller07-nfl-betting-prediction - alexmueller07/nfl-betting-prediction

- **Discovered:** 2026-12-28 13:11 PST (cycle 12)
- **Source:** github - https://github.com/alexmueller07/nfl-betting-prediction
- **Sniper score:** 6.19 / 10 (novelty 0.41, testability 1.00, parlay/1Q-1H relevance 0.42)
- **Authors / owner:** alexmueller07
- **Published:** 2026-06-13T03:25:14Z
- **Status:** PENDING AUDIT - not backtested; do not treat as EDGE

## Signal
> NFL Machine Learning Prediction Bot | A comprehensive ML system that predicts NFL game outcomes using historical data and real-time APIs. Features dual models for win/loss classification and score regression, integrating TheSportsDB, The Odds API, and OpenWeatherMap for enriched predictions.

## Why it was promoted
- Matched concepts: n/a
- Relevance hits: n/a
- Testability hits: regression
- Repo novelty: 0.41 (low token overlap with existing reports/candidates)

## Hypothesis stub
Test whether the signal in "alexmueller07/nfl-betting-prediction" (this concept) adds out-of-sample information beyond the closing no-vig consensus in the core-6 sports, with chronological folds and a proper scoring rule.

## Test plan (for Claude / Freebuff audit)
1. Audit the linked repo (README, license, data inputs) and reproduce its core result on our historical panels before trusting it.
2. Rebuild the signal from public play-by-play/box-score/odds derived panels (core-6 sports); never open protected DBs (master.db/pm.db/snapshots.db).
3. Use America/New_York (ET) slate-date joins on UTC game timestamps; require full multi-date F3 coverage.
4. Evaluate walk-forward out-of-sample: calibration/log loss first, then net ROI vs real-vig consensus and real Kalshi ask; never claim ROI from zero-vig translated_main_fair rows.
5. Report date-clustered bootstrap CIs and BH correction across variants; mark NO EDGE if the effect does not survive.

## Data needed
Public core-6 play-by-play, box scores, injury/lineup, and odds/Kalshi snapshots already in derived research parquets; no new paid feeds required for a first pass.

