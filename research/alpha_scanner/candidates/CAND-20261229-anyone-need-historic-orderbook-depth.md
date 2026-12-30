# CAND-20261229-anyone-need-historic-orderbook-depth - Does anyone need historic orderbook depth?

- **Discovered:** 2026-12-29 08:05 PST (cycle 36)
- **Source:** reddit - https://www.reddit.com/r/Polymarket/comments/1wniact/does_anyone_need_historic_orderbook_depth/
- **Sniper score:** 7.41 / 10 (novelty 0.14, testability 1.00, parlay/1Q-1H relevance 1.00)
- **Authors / owner:** No-Chemistry327
- **Published:** 1790103097.0
- **Status:** PENDING AUDIT - not backtested; do not treat as EDGE

## Signal
> Hey all, We recently got a data distribution license from Polymarket meaning we can distribute and sell data such as processing websocket information, creating our own Data API's and Websockets, and historic orderbook depthI wanted to reach out to see if this would be useful for anybody. Some products we are interested in creating: * **Historical Order Book API** * Full L2 depth * Tick-by-tick updates * BBO, spreads, depth, imbalance * Reconstruct the book at any timestamp * **Backtesting & Execution API** * Backtest strategies * Simulate fills * Slippage * Market impact * Market-making / arbitrage testing * **Historical Replay WebSocket** * Replay past markets as if they were live * Same no

## Why it was promoted
- Matched concepts: order book, arbitrage
- Relevance hits: order book, orderbook, polymarket, arbitrage
- Testability hits: simulate, backtest, distribution
- Repo novelty: 0.14 (low token overlap with existing reports/candidates)

## Hypothesis stub
Test whether the "Does anyone need historic orderbook depth?" microstructure signal predicts closing-line movement or executable edge on Kalshi/Polymarket and sportsbook consensus prices, using real-vig asks only.

## Test plan (for Claude / Freebuff audit)
1. Rebuild order book from public play-by-play/box-score/odds derived panels (core-6 sports); never open protected DBs (master.db/pm.db/snapshots.db).
2. Use America/New_York (ET) slate-date joins on UTC game timestamps; require full multi-date F3 coverage.
3. Evaluate walk-forward out-of-sample: calibration/log loss first, then net ROI vs real-vig consensus and real Kalshi ask; never claim ROI from zero-vig translated_main_fair rows.
4. Report date-clustered bootstrap CIs and BH correction across variants; mark NO EDGE if the effect does not survive.

## Data needed
Public core-6 play-by-play, box scores, injury/lineup, and odds/Kalshi snapshots already in derived research parquets; no new paid feeds required for a first pass.

