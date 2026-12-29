# CAND-20261228-predictionmarketbench-swe-bench-style-framework-back - PredictionMarketBench: A SWE-bench-Style Framework for Backtesting Trading Agents on Prediction Markets

- **Discovered:** 2026-12-28 17:10 PST (cycle 19)
- **Source:** arxiv - https://arxiv.org/abs/2602.00133v1
- **Sniper score:** 6.68 / 10 (novelty 0.41, testability 1.00, parlay/1Q-1H relevance 0.90)
- **Authors / owner:** Avi Arora, Ritesh Malpani
- **Published:** 2026-01-28T06:41:12Z
- **Status:** PENDING AUDIT - not backtested; do not treat as EDGE

## Signal
> Prediction markets offer a natural testbed for trading agents: contracts have binary payoffs, prices can be interpreted as probabilities, and realized performance depends critically on market microstructure, fees, and settlement risk. We introduce PredictionMarketBench, a SWE-bench-style benchmark for evaluating algorithmic and LLM-based trading agents on prediction markets via deterministic, event-driven replay of historical limit-order-book and trade data. PredictionMarketBench standardizes (i) episode construction from raw exchange streams (orderbooks, trades, lifecycle, settlement), (ii) an execution-realistic simulator with maker/taker semantics and fee modeling, and (iii) a tool-based 

## Why it was promoted
- Matched concepts: market microstructure
- Relevance hits: market microstructure, microstructure
- Testability hits: modeling
- Repo novelty: 0.41 (low token overlap with existing reports/candidates)

## Hypothesis stub
Test whether the "PredictionMarketBench: A SWE-bench-Style Framework for Backtesting Trading Agents on Prediction Markets" microstructure signal predicts closing-line movement or executable edge on Kalshi/Polymarket and sportsbook consensus prices, using real-vig asks only.

## Test plan (for Claude / Freebuff audit)
1. Read the full paper; confirm the dataset, formula, and out-of-sample protocol before any backtest.
2. Rebuild market microstructure from public play-by-play/box-score/odds derived panels (core-6 sports); never open protected DBs (master.db/pm.db/snapshots.db).
3. Use America/New_York (ET) slate-date joins on UTC game timestamps; require full multi-date F3 coverage.
4. Evaluate walk-forward out-of-sample: calibration/log loss first, then net ROI vs real-vig consensus and real Kalshi ask; never claim ROI from zero-vig translated_main_fair rows.
5. Report date-clustered bootstrap CIs and BH correction across variants; mark NO EDGE if the effect does not survive.

## Data needed
Public core-6 play-by-play, box scores, injury/lineup, and odds/Kalshi snapshots already in derived research parquets; no new paid feeds required for a first pass.

