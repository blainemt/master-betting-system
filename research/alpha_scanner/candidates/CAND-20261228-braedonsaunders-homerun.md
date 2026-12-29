# CAND-20261228-braedonsaunders-homerun - braedonsaunders/homerun

- **Discovered:** 2026-12-28 08:00 PST (cycle 4)
- **Source:** github - https://github.com/braedonsaunders/homerun
- **Sniper score:** 7.83 / 10 (novelty 0.54, testability 1.00, parlay/1Q-1H relevance 1.00)
- **Authors / owner:** braedonsaunders
- **Published:** 2026-10-27T23:21:04Z
- **Status:** PENDING AUDIT - not backtested; do not treat as EDGE

## Signal
> Open-source prediction market trading platform for Polymarket & Kalshi. Write full Python strategies & data sources, backtest them, then paper or live trade. 25+ built-in strategies, copy trading, AI scoring, real-time dashboard. One-click setup. | topics: ai-trading, algorithmic-trading, arbitrage, autonomous-trading, copy-trading, crypto, defi, fastapi, kalshi, open-source, paper-trading, polymarket, prediction-markets, python, quantitative-finance, react, trading-bot, trading-platform, typescript, websocket

## Why it was promoted
- Matched concepts: arbitrage
- Relevance hits: kalshi, polymarket, prediction market, arbitrage
- Testability hits: open-source, backtest
- Repo novelty: 0.54 (low token overlap with existing reports/candidates)

## Hypothesis stub
Test whether the signal in "braedonsaunders/homerun" (arbitrage) adds out-of-sample information beyond the closing no-vig consensus in the core-6 sports, with chronological folds and a proper scoring rule.

## Test plan (for Claude / Freebuff audit)
1. Audit the linked repo (README, license, data inputs) and reproduce its core result on our historical panels before trusting it.
2. Rebuild arbitrage from public play-by-play/box-score/odds derived panels (core-6 sports); never open protected DBs (master.db/pm.db/snapshots.db).
3. Use America/New_York (ET) slate-date joins on UTC game timestamps; require full multi-date F3 coverage.
4. Evaluate walk-forward out-of-sample: calibration/log loss first, then net ROI vs real-vig consensus and real Kalshi ask; never claim ROI from zero-vig translated_main_fair rows.
5. Report date-clustered bootstrap CIs and BH correction across variants; mark NO EDGE if the effect does not survive.

## Data needed
Public core-6 play-by-play, box scores, injury/lineup, and odds/Kalshi snapshots already in derived research parquets; no new paid feeds required for a first pass.

