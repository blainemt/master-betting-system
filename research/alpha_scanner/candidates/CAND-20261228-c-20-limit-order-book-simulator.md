# CAND-20261228-c-20-limit-order-book-simulator - C++20 limit order book simulator modeling real-time market microstructure. Features multi-threaded matching engine, microsecond latency, and Python bindings for quantitative finance research and trading strategy analysis.

- **Discovered:** 2026-12-28 23:37 PST (cycle 31)
- **Source:** gnews - https://news.google.com/rss/articles/CBMiX0FVX3lxTE9GZWZFWW15QjZYWDduZDRyRGczVF9jU1h0ck5RdzNPbDJoVlRJWHk1eU1WOU1jd2piZnBHUFJkUGtxYUxPT256VkhhSlNQWm12LTRzSXBSVi1MVGVwNzFn?oc=5
- **Sniper score:** 6.21 / 10 (novelty 0.00, testability 0.86, parlay/1Q-1H relevance 0.92)
- **Authors / owner:** n/a
- **Published:** Tue, 20 Jan 2026 23:03:06 GMT
- **Status:** PENDING AUDIT - not backtested; do not treat as EDGE

## Signal
> C++20 limit order book simulator modeling real-time market microstructure. Features multi-threaded matching engine, microsecond latency, and Python bindings for quantitative finance research and trading strategy analysis. GitHub

## Why it was promoted
- Matched concepts: market microstructure, order book
- Relevance hits: market microstructure, microstructure, order book
- Testability hits: github, modeling
- Repo novelty: 0.00 (low token overlap with existing reports/candidates)

## Hypothesis stub
Test whether the "C++20 limit order book simulator modeling real-time market microstructure. Features multi-threaded matching engine, microsecond latency, and Python bindings for" microstructure signal predicts closing-line movement or executable edge on Kalshi/Polymarket and sportsbook consensus prices, using real-vig asks only.

## Test plan (for Claude / Freebuff audit)
1. Rebuild market microstructure from public play-by-play/box-score/odds derived panels (core-6 sports); never open protected DBs (master.db/pm.db/snapshots.db).
2. Use America/New_York (ET) slate-date joins on UTC game timestamps; require full multi-date F3 coverage.
3. Evaluate walk-forward out-of-sample: calibration/log loss first, then net ROI vs real-vig consensus and real Kalshi ask; never claim ROI from zero-vig translated_main_fair rows.
4. Report date-clustered bootstrap CIs and BH correction across variants; mark NO EDGE if the effect does not survive.

## Data needed
Public core-6 play-by-play, box scores, injury/lineup, and odds/Kalshi snapshots already in derived research parquets; no new paid feeds required for a first pass.

