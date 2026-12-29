# CAND-20261228-braedonsaunders-homerun-open-source-prediction-marke - braedonsaunders/homerun: Open-source prediction market trading platform for Polymarket & Kalshi. Write full Python strategies & data sources, backtest them, then paper or live trade. 25+ built-in strategies, copy trading, AI scoring, real-time dashboard. One-c

- **Discovered:** 2026-12-28 10:24 PST (cycle 8)
- **Source:** gnews - https://news.google.com/rss/articles/CBMiVEFVX3lxTFA2QmNvaHdCX3pJVDhUTjZ0QWZQZzlaUDBGVEdFQm1MVVRxN3hEQWRja2ZUTkRMdUlndU05WGR1SlZDTGk2N2NfTjExVFQ3ZGVnVDFScQ?oc=5
- **Sniper score:** 7.35 / 10 (novelty 0.29, testability 1.00, parlay/1Q-1H relevance 0.85)
- **Authors / owner:** n/a
- **Published:** Sun, 15 Feb 2026 06:04:11 GMT
- **Status:** PENDING AUDIT - not backtested; do not treat as EDGE

## Signal
> braedonsaunders/homerun: Open-source prediction market trading platform for Polymarket & Kalshi. Write full Python strategies & data sources, backtest them, then paper or live trade. 25+ built-in strategies, copy trading, AI scoring, real-time dashboard. One-c GitHub

## Why it was promoted
- Matched concepts: n/a
- Relevance hits: kalshi, polymarket, prediction market
- Testability hits: github, open-source, backtest
- Repo novelty: 0.29 (low token overlap with existing reports/candidates)

## Hypothesis stub
Test whether the signal in "braedonsaunders/homerun: Open-source prediction market trading platform for Polymarket & Kalshi. Write full Python strategies & data sources, backtest them, the" (this concept) adds out-of-sample information beyond the closing no-vig consensus in the core-6 sports, with chronological folds and a proper scoring rule.

## Test plan (for Claude / Freebuff audit)
1. Rebuild the signal from public play-by-play/box-score/odds derived panels (core-6 sports); never open protected DBs (master.db/pm.db/snapshots.db).
2. Use America/New_York (ET) slate-date joins on UTC game timestamps; require full multi-date F3 coverage.
3. Evaluate walk-forward out-of-sample: calibration/log loss first, then net ROI vs real-vig consensus and real Kalshi ask; never claim ROI from zero-vig translated_main_fair rows.
4. Report date-clustered bootstrap CIs and BH correction across variants; mark NO EDGE if the effect does not survive.

## Data needed
Public core-6 play-by-play, box scores, injury/lineup, and odds/Kalshi snapshots already in derived research parquets; no new paid feeds required for a first pass.

