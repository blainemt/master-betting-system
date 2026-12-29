# CAND-20261228-dexorynlabs-polymarket-trading-bots-five-production - dexorynlabs/polymarket-trading-bots: Five production-grade Polymarket trading bots in one repo: copy trading bot Polymarket–Kalshi arbitrage, market maker, 1 & 99 cent snipers. Python & Rust. Polymarket arbitrage Bot Polymarket market maker Bot Polymark

- **Discovered:** 2026-12-28 10:24 PST (cycle 8)
- **Source:** gnews - https://news.google.com/rss/articles/CBMiZEFVX3lxTE5xMElxRWwzMVBHbUQzNzEwRE93TkRpZVpIbVBfZmVCMk4xR2tlaUxENEV2UXg2SldNdXNTX2lmZC02Mk5WaTNEd1otZFNLY21XS0xkdVRsTWt3SVIyc3Z4U1llT1o?oc=5
- **Sniper score:** 6.75 / 10 (novelty 0.52, testability 0.52, parlay/1Q-1H relevance 0.97)
- **Authors / owner:** n/a
- **Published:** Sat, 03 Oct 2026 17:42:19 GMT
- **Status:** PENDING AUDIT - not backtested; do not treat as EDGE

## Signal
> dexorynlabs/polymarket-trading-bots: Five production-grade Polymarket trading bots in one repo: copy trading bot Polymarket–Kalshi arbitrage, market maker, 1 & 99 cent snipers. Python & Rust. Polymarket arbitrage Bot Polymarket market maker Bot Polymark GitHub

## Why it was promoted
- Matched concepts: arbitrage
- Relevance hits: kalshi, polymarket, arbitrage
- Testability hits: github
- Repo novelty: 0.52 (low token overlap with existing reports/candidates)

## Hypothesis stub
Test whether the signal in "dexorynlabs/polymarket-trading-bots: Five production-grade Polymarket trading bots in one repo: copy trading bot Polymarket–Kalshi arbitrage, market maker, 1 & " (arbitrage) adds out-of-sample information beyond the closing no-vig consensus in the core-6 sports, with chronological folds and a proper scoring rule.

## Test plan (for Claude / Freebuff audit)
1. Rebuild arbitrage from public play-by-play/box-score/odds derived panels (core-6 sports); never open protected DBs (master.db/pm.db/snapshots.db).
2. Use America/New_York (ET) slate-date joins on UTC game timestamps; require full multi-date F3 coverage.
3. Evaluate walk-forward out-of-sample: calibration/log loss first, then net ROI vs real-vig consensus and real Kalshi ask; never claim ROI from zero-vig translated_main_fair rows.
4. Report date-clustered bootstrap CIs and BH correction across variants; mark NO EDGE if the effect does not survive.

## Data needed
Public core-6 play-by-play, box scores, injury/lineup, and odds/Kalshi snapshots already in derived research parquets; no new paid feeds required for a first pass.

