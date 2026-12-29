# CAND-20261228-danieltomaro13-sportsdata-agents - DanielTomaro13/sportsdata-agents

- **Discovered:** 2026-12-28 16:05 PST (cycle 17)
- **Source:** github - https://github.com/DanielTomaro13/sportsdata-agents
- **Sniper score:** 7.54 / 10 (novelty 0.37, testability 1.00, parlay/1Q-1H relevance 0.83)
- **Authors / owner:** DanielTomaro13
- **Published:** 2026-11-01T09:47:28Z
- **Status:** PENDING AUDIT - not backtested; do not treat as EDGE

## Signal
> Free, open-source agentic sports-data workbench — 32 specialist agents over live odds + stats from 64 providers: value & arbitrage detection, backtesting with CLV, live monitors, racing, fantasy. Can place bets under a policy you set; defaults to paper, stakes nothing. Runs locally, BYO model key. | topics: ai-agents, mcp, python, sports-betting, sports-data

## Why it was promoted
- Matched concepts: closing line value, arbitrage
- Relevance hits: clv, arbitrage
- Testability hits: open-source, model
- Repo novelty: 0.37 (low token overlap with existing reports/candidates)

## Hypothesis stub
Test whether the "DanielTomaro13/sportsdata-agents" microstructure signal predicts closing-line movement or executable edge on Kalshi/Polymarket and sportsbook consensus prices, using real-vig asks only.

## Test plan (for Claude / Freebuff audit)
1. Audit the linked repo (README, license, data inputs) and reproduce its core result on our historical panels before trusting it.
2. Rebuild closing line value from public play-by-play/box-score/odds derived panels (core-6 sports); never open protected DBs (master.db/pm.db/snapshots.db).
3. Use America/New_York (ET) slate-date joins on UTC game timestamps; require full multi-date F3 coverage.
4. Evaluate walk-forward out-of-sample: calibration/log loss first, then net ROI vs real-vig consensus and real Kalshi ask; never claim ROI from zero-vig translated_main_fair rows.
5. Report date-clustered bootstrap CIs and BH correction across variants; mark NO EDGE if the effect does not survive.

## Data needed
Public core-6 play-by-play, box scores, injury/lineup, and odds/Kalshi snapshots already in derived research parquets; no new paid feeds required for a first pass.

