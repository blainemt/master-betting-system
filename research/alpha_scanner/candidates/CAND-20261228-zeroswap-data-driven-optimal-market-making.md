# CAND-20261228-zeroswap-data-driven-optimal-market-making - ZeroSwap: Data-driven Optimal Market Making in DeFi

- **Discovered:** 2026-12-28 09:41 PST (cycle 7)
- **Source:** arxiv - https://arxiv.org/abs/2310.09413v3
- **Sniper score:** 8.82 / 10 (novelty 0.61, testability 1.00, parlay/1Q-1H relevance 1.00)
- **Authors / owner:** Viraj Nadkarni, Jiachen Hu, Ranvir Rana, Chi Jin, Sanjeev Kulkarni, Pramod Viswanath
- **Published:** 2023-10-13T21:28:19Z
- **Status:** PENDING AUDIT - not backtested; do not treat as EDGE

## Signal
> Automated Market Makers (AMMs) are major centers of matching liquidity supply and demand in Decentralized Finance. Their functioning relies primarily on the presence of liquidity providers (LPs) incentivized to invest their assets into a liquidity pool. However, the prices at which a pooled asset is traded is often more stale than the prices on centralized and more liquid exchanges. This leads to the LPs suffering losses to arbitrage. This problem is addressed by adapting market prices to trader behavior, captured via the classical market microstructure model of Glosten and Milgrom. In this paper, we propose the first optimal Bayesian and the first model-free data-driven algorithm to optimal

## Why it was promoted
- Matched concepts: market microstructure, bayesian updating, market making, arbitrage
- Relevance hits: market microstructure, microstructure, arbitrage
- Testability hits: model, algorithm, bayesian
- Repo novelty: 0.61 (low token overlap with existing reports/candidates)

## Hypothesis stub
Translate the "ZeroSwap: Data-driven Optimal Market Making in DeFi" idea into a player-prop distribution (minutes/opportunity x per-minute rate -> count distribution) and test calibration and net ROI against real-vig closing prices.

## Test plan (for Claude / Freebuff audit)
1. Read the full paper; confirm the dataset, formula, and out-of-sample protocol before any backtest.
2. Rebuild market microstructure from public play-by-play/box-score/odds derived panels (core-6 sports); never open protected DBs (master.db/pm.db/snapshots.db).
3. Use America/New_York (ET) slate-date joins on UTC game timestamps; require full multi-date F3 coverage.
4. Evaluate walk-forward out-of-sample: calibration/log loss first, then net ROI vs real-vig consensus and real Kalshi ask; never claim ROI from zero-vig translated_main_fair rows.
5. Report date-clustered bootstrap CIs and BH correction across variants; mark NO EDGE if the effect does not survive.

## Data needed
Public core-6 play-by-play, box scores, injury/lineup, and odds/Kalshi snapshots already in derived research parquets; no new paid feeds required for a first pass.

