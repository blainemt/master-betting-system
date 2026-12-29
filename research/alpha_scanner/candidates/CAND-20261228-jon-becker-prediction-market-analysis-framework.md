# CAND-20261228-jon-becker-prediction-market-analysis-framework - Jon-Becker/prediction-market-analysis: A framework for collecting and analyzing prediction market data, including the largest publicly available dataset of Polymarket and Kalshi market and trade data.

- **Discovered:** 2026-12-28 10:24 PST (cycle 8)
- **Source:** gnews - https://news.google.com/rss/articles/CBMiZ0FVX3lxTE9qWFBWOGZnZ2VYVkNCLTVhX0gtTV9fQXIzYVJObnF0TjM4M3p6WURqLTJnRnNZU2kwSUFzdWNMUEdPTExMWTc4UlJLNnNHMmg1N0F0NG50N3pxeXprZERNWmlwUXI2M28?oc=5
- **Sniper score:** 7.45 / 10 (novelty 0.32, testability 1.00, parlay/1Q-1H relevance 0.85)
- **Authors / owner:** n/a
- **Published:** Sun, 18 Jan 2026 22:04:03 GMT
- **Status:** PENDING AUDIT - not backtested; do not treat as EDGE

## Signal
> Jon-Becker/prediction-market-analysis: A framework for collecting and analyzing prediction market data, including the largest publicly available dataset of Polymarket and Kalshi market and trade data. GitHub

## Why it was promoted
- Matched concepts: n/a
- Relevance hits: kalshi, polymarket, prediction market
- Testability hits: dataset, github
- Repo novelty: 0.32 (low token overlap with existing reports/candidates)

## Hypothesis stub
Test whether the signal in "Jon-Becker/prediction-market-analysis: A framework for collecting and analyzing prediction market data, including the largest publicly available dataset of Poly" (this concept) adds out-of-sample information beyond the closing no-vig consensus in the core-6 sports, with chronological folds and a proper scoring rule.

## Test plan (for Claude / Freebuff audit)
1. Rebuild the signal from public play-by-play/box-score/odds derived panels (core-6 sports); never open protected DBs (master.db/pm.db/snapshots.db).
2. Use America/New_York (ET) slate-date joins on UTC game timestamps; require full multi-date F3 coverage.
3. Evaluate walk-forward out-of-sample: calibration/log loss first, then net ROI vs real-vig consensus and real Kalshi ask; never claim ROI from zero-vig translated_main_fair rows.
4. Report date-clustered bootstrap CIs and BH correction across variants; mark NO EDGE if the effect does not survive.

## Data needed
Public core-6 play-by-play, box scores, injury/lineup, and odds/Kalshi snapshots already in derived research parquets; no new paid feeds required for a first pass.

