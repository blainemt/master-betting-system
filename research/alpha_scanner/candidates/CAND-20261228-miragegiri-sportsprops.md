# CAND-20261228-miragegiri-sportsprops - MirageGiri/SportsProps

- **Discovered:** 2026-12-28 09:41 PST (cycle 7)
- **Source:** github - https://github.com/MirageGiri/SportsProps
- **Sniper score:** 7.36 / 10 (novelty 0.24, testability 1.00, parlay/1Q-1H relevance 0.90)
- **Authors / owner:** MirageGiri
- **Published:** 2026-08-26T17:40:47Z
- **Status:** PENDING AUDIT - not backtested; do not treat as EDGE

## Signal
> Calibrated NFL prediction engine. Possession-level Monte Carlo simulation, player prop distributions, walk-forward validation across 2018 to 2025, and a tool-calling chat layer.

## Why it was promoted
- Matched concepts: player props
- Relevance hits: player prop
- Testability hits: simulation, monte carlo, walk-forward
- Repo novelty: 0.24 (low token overlap with existing reports/candidates)

## Hypothesis stub
Translate the "MirageGiri/SportsProps" idea into a player-prop distribution (minutes/opportunity x per-minute rate -> count distribution) and test calibration and net ROI against real-vig closing prices.

## Test plan (for Claude / Freebuff audit)
1. Audit the linked repo (README, license, data inputs) and reproduce its core result on our historical panels before trusting it.
2. Rebuild player props from public play-by-play/box-score/odds derived panels (core-6 sports); never open protected DBs (master.db/pm.db/snapshots.db).
3. Use America/New_York (ET) slate-date joins on UTC game timestamps; require full multi-date F3 coverage.
4. Evaluate walk-forward out-of-sample: calibration/log loss first, then net ROI vs real-vig consensus and real Kalshi ask; never claim ROI from zero-vig translated_main_fair rows.
5. Report date-clustered bootstrap CIs and BH correction across variants; mark NO EDGE if the effect does not survive.

## Data needed
Public core-6 play-by-play, box scores, injury/lineup, and odds/Kalshi snapshots already in derived research parquets; no new paid feeds required for a first pass.

