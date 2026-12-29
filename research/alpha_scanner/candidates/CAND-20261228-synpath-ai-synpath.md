# CAND-20261228-synpath-ai-synpath - Synpath-ai/synpath

- **Discovered:** 2026-12-28 08:00 PST (cycle 4)
- **Source:** github - https://github.com/Synpath-ai/synpath
- **Sniper score:** 8.02 / 10 (novelty 0.53, testability 0.99, parlay/1Q-1H relevance 0.85)
- **Authors / owner:** Synpath-ai
- **Published:** 2026-11-30T12:27:54Z
- **Status:** PENDING AUDIT - not backtested; do not treat as EDGE

## Signal
> One open-source API for prediction markets. Trade Kalshi, Polymarket, Polymarket US and Opinion with one Python SDK: unified market data, smart order routing across venues, and advanced order types. Plus tick-level Kalshi order book history. | topics: algorithmic-trading, ccxt, kalshi, market-data, order-book, polymarket, prediction-markets, python-sdk, smart-order-routing, trading-api, unified-api

## Why it was promoted
- Matched concepts: order book
- Relevance hits: order book, kalshi, polymarket
- Testability hits: open-source
- Repo novelty: 0.53 (low token overlap with existing reports/candidates)

## Hypothesis stub
Test whether the "Synpath-ai/synpath" microstructure signal predicts closing-line movement or executable edge on Kalshi/Polymarket and sportsbook consensus prices, using real-vig asks only.

## Test plan (for Claude / Freebuff audit)
1. Audit the linked repo (README, license, data inputs) and reproduce its core result on our historical panels before trusting it.
2. Rebuild order book from public play-by-play/box-score/odds derived panels (core-6 sports); never open protected DBs (master.db/pm.db/snapshots.db).
3. Use America/New_York (ET) slate-date joins on UTC game timestamps; require full multi-date F3 coverage.
4. Evaluate walk-forward out-of-sample: calibration/log loss first, then net ROI vs real-vig consensus and real Kalshi ask; never claim ROI from zero-vig translated_main_fair rows.
5. Report date-clustered bootstrap CIs and BH correction across variants; mark NO EDGE if the effect does not survive.

## Data needed
Public core-6 play-by-play, box scores, injury/lineup, and odds/Kalshi snapshots already in derived research parquets; no new paid feeds required for a first pass.

