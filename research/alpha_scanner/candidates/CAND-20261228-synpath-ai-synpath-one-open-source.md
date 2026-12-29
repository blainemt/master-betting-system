# CAND-20261228-synpath-ai-synpath-one-open-source - Synpath-ai/synpath: One open-source API for prediction markets. Trade Kalshi, Polymarket, Polymarket US and Opinion with one Python SDK: unified market data, smart order routing across venues, and advanced order types. Plus tick-level Kalshi order book

- **Discovered:** 2026-12-28 11:47 PST (cycle 10)
- **Source:** gnews - https://news.google.com/rss/articles/CBMiTkFVX3lxTFBiRnJTeElETFlnc2tMQ0p4Ti1mTzFRZ1pBN1dpb1BCQTJ0ZU44OWxVbFhLbU1Kdy0weXFfTm13SDVTYTlyN29fYjZNQ0dIQQ?oc=5
- **Sniper score:** 7.67 / 10 (novelty 0.40, testability 1.00, parlay/1Q-1H relevance 0.85)
- **Authors / owner:** n/a
- **Published:** Tue, 29 Sep 2026 11:45:08 GMT
- **Status:** PENDING AUDIT - not backtested; do not treat as EDGE

## Signal
> Synpath-ai/synpath: One open-source API for prediction markets. Trade Kalshi, Polymarket, Polymarket US and Opinion with one Python SDK: unified market data, smart order routing across venues, and advanced order types. Plus tick-level Kalshi order book GitHub

## Why it was promoted
- Matched concepts: order book
- Relevance hits: order book, kalshi, polymarket
- Testability hits: github, open-source
- Repo novelty: 0.40 (low token overlap with existing reports/candidates)

## Hypothesis stub
Test whether the "Synpath-ai/synpath: One open-source API for prediction markets. Trade Kalshi, Polymarket, Polymarket US and Opinion with one Python SDK: unified market data, sm" microstructure signal predicts closing-line movement or executable edge on Kalshi/Polymarket and sportsbook consensus prices, using real-vig asks only.

## Test plan (for Claude / Freebuff audit)
1. Rebuild order book from public play-by-play/box-score/odds derived panels (core-6 sports); never open protected DBs (master.db/pm.db/snapshots.db).
2. Use America/New_York (ET) slate-date joins on UTC game timestamps; require full multi-date F3 coverage.
3. Evaluate walk-forward out-of-sample: calibration/log loss first, then net ROI vs real-vig consensus and real Kalshi ask; never claim ROI from zero-vig translated_main_fair rows.
4. Report date-clustered bootstrap CIs and BH correction across variants; mark NO EDGE if the effect does not survive.

## Data needed
Public core-6 play-by-play, box scores, injury/lineup, and odds/Kalshi snapshots already in derived research parquets; no new paid feeds required for a first pass.

