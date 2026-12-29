# CAND-20261228-jon-becker-prediction-market-analysis - Jon-Becker/prediction-market-analysis

- **Discovered:** 2026-12-28 09:41 PST (cycle 7)
- **Source:** github - https://github.com/Jon-Becker/prediction-market-analysis
- **Sniper score:** 7.65 / 10 (novelty 0.39, testability 1.00, parlay/1Q-1H relevance 0.85)
- **Authors / owner:** Jon-Becker
- **Published:** 2026-12-26T20:15:17Z
- **Status:** PENDING AUDIT - not backtested; do not treat as EDGE

## Signal
> A framework for collecting and analyzing prediction market data, including the largest publicly available dataset of Polymarket and Kalshi market and trade data. | topics: data, data-science, datasets, kalshi, polymarket, prediction-markets, statistics

## Why it was promoted
- Matched concepts: n/a
- Relevance hits: kalshi, polymarket, prediction market
- Testability hits: dataset
- Repo novelty: 0.39 (low token overlap with existing reports/candidates)

## Hypothesis stub
Test whether the signal in "Jon-Becker/prediction-market-analysis" (this concept) adds out-of-sample information beyond the closing no-vig consensus in the core-6 sports, with chronological folds and a proper scoring rule.

## Test plan (for Claude / Freebuff audit)
1. Audit the linked repo (README, license, data inputs) and reproduce its core result on our historical panels before trusting it.
2. Rebuild the signal from public play-by-play/box-score/odds derived panels (core-6 sports); never open protected DBs (master.db/pm.db/snapshots.db).
3. Use America/New_York (ET) slate-date joins on UTC game timestamps; require full multi-date F3 coverage.
4. Evaluate walk-forward out-of-sample: calibration/log loss first, then net ROI vs real-vig consensus and real Kalshi ask; never claim ROI from zero-vig translated_main_fair rows.
5. Report date-clustered bootstrap CIs and BH correction across variants; mark NO EDGE if the effect does not survive.

## Data needed
Public core-6 play-by-play, box scores, injury/lineup, and odds/Kalshi snapshots already in derived research parquets; no new paid feeds required for a first pass.

