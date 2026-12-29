# CAND-20261228-impacts-increasingly-complex-matchup-models-baseball - The Impacts of Increasingly Complex Matchup Models on Baseball Win Probability

- **Discovered:** 2026-12-28 08:00 PST (cycle 4)
- **Source:** arxiv - https://arxiv.org/abs/2511.17733v1
- **Sniper score:** 7.87 / 10 (novelty 0.53, testability 0.79, parlay/1Q-1H relevance 1.00)
- **Authors / owner:** Tristan Mott, Caleb Bradshaw, David Grimsman, Christopher Archibald
- **Published:** 2025-11-21T19:36:29Z
- **Status:** PENDING AUDIT - not backtested; do not treat as EDGE

## Signal
> Baseball is a game of strategic decisions including bullpen usage, pinch-hitting and intentional walks. Managers must adjust their strategies based on the changing state of the game in order to give their team the best chance of winning. In this thesis, we investigate how matchup models -- tools that predict the probabilities of plate appearance outcomes -- impact in-game strategy and ultimately affect win probability. We develop four progressively complex, hierarchical Bayesian models that predict plate appearance outcomes by combining information from both pitchers and batters, their handedness, and recent data, along with base running probabilities calibrated to a player's base-stealing t

## Why it was promoted
- Matched concepts: bayesian updating, usage, win probability
- Relevance hits: n/a
- Testability hits: bayesian
- Repo novelty: 0.53 (low token overlap with existing reports/candidates)

## Hypothesis stub
Test whether the signal in "The Impacts of Increasingly Complex Matchup Models on Baseball Win Probability" (bayesian updating) adds out-of-sample information beyond the closing no-vig consensus in the core-6 sports, with chronological folds and a proper scoring rule.

## Test plan (for Claude / Freebuff audit)
1. Read the full paper; confirm the dataset, formula, and out-of-sample protocol before any backtest.
2. Rebuild bayesian updating from public play-by-play/box-score/odds derived panels (core-6 sports); never open protected DBs (master.db/pm.db/snapshots.db).
3. Use America/New_York (ET) slate-date joins on UTC game timestamps; require full multi-date F3 coverage.
4. Evaluate walk-forward out-of-sample: calibration/log loss first, then net ROI vs real-vig consensus and real Kalshi ask; never claim ROI from zero-vig translated_main_fair rows.
5. Report date-clustered bootstrap CIs and BH correction across variants; mark NO EDGE if the effect does not survive.

## Data needed
Public core-6 play-by-play, box scores, injury/lineup, and odds/Kalshi snapshots already in derived research parquets; no new paid feeds required for a first pass.

