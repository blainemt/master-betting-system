# CAND-20261228-daily-kalshi-market-microstructure-btc-hourly - Daily Kalshi Market Microstructure for BTC Hourly

- **Discovered:** 2026-12-28 20:22 PST (cycle 25)
- **Source:** reddit - https://www.reddit.com/r/Kalshi/comments/1peklrv/daily_kalshi_market_microstructure_for_btc_hourly/
- **Sniper score:** 7.27 / 10 (novelty 0.34, testability 0.79, parlay/1Q-1H relevance 1.00)
- **Authors / owner:** OdinEyeData
- **Published:** 1764905378
- **Status:** PENDING AUDIT - not backtested; do not treat as EDGE

## Signal
> Hello people of Reddit **Some findings from today’s data (Dec 4):** **Total markets scanned:** 35,520 rows **Possible outcomes labeled:** \~90% **Distribution today:** * YES: 45.4% * NO: 44.4% * UNKNOWN (unsettled during collection): \~10% **Calibration (p\_model\_raw):** * 0.3–0.4 bucket: \~55% YES * 0.4–0.5 bucket: \~61% YES * 0.5–0.6 bucket: \~72% YES * 0.6–0.7 bucket: \~87% YES * 0.7–0.8 bucket: \~93% YES These buckets are the most interesting part — **the model tends to under-predict in the mid bands (0.5–0.7)** and over-predict overnight, suggesting intraday microstructure differences (big moves cluster early/mid-day).

## Why it was promoted
- Matched concepts: market microstructure, calibration
- Relevance hits: market microstructure, microstructure, kalshi, calibration
- Testability hits: model, distribution
- Repo novelty: 0.34 (low token overlap with existing reports/candidates)

## Hypothesis stub
Test whether the "Daily Kalshi Market Microstructure for BTC Hourly" microstructure signal predicts closing-line movement or executable edge on Kalshi/Polymarket and sportsbook consensus prices, using real-vig asks only.

## Test plan (for Claude / Freebuff audit)
1. Rebuild market microstructure from public play-by-play/box-score/odds derived panels (core-6 sports); never open protected DBs (master.db/pm.db/snapshots.db).
2. Use America/New_York (ET) slate-date joins on UTC game timestamps; require full multi-date F3 coverage.
3. Evaluate walk-forward out-of-sample: calibration/log loss first, then net ROI vs real-vig consensus and real Kalshi ask; never claim ROI from zero-vig translated_main_fair rows.
4. Report date-clustered bootstrap CIs and BH correction across variants; mark NO EDGE if the effect does not survive.

## Data needed
Public core-6 play-by-play, box scores, injury/lineup, and odds/Kalshi snapshots already in derived research parquets; no new paid feeds required for a first pass.

