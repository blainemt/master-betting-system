# CAND-20261227-modeling-joint-distribution-box-score-statistics - Modeling the Joint Distribution of Box Score Statistics: A Gaussian Copula Approach

- **Discovered:** 2026-12-27 22:20 PST (cycle 1)
- **Source:** arxiv - https://arxiv.org/abs/2611.10152v2
- **Sniper score:** 8.49 / 10 (novelty 0.50, testability 1.00, parlay/1Q-1H relevance 1.00)
- **Authors / owner:** Kenny Watts
- **Published:** 2026-11-06T19:14:22Z
- **Status:** PENDING AUDIT - not backtested; do not treat as EDGE

## Signal
> What is the probability that LeBron James records at least 27 points, 7 rebounds, and 7 assists tonight? While an interesting statistical question by itself, the rise of sports betting and multi-leg parlays has made answering this question increasingly relevant. However, coming up with an estimated likelihood is tricky, since box score statistics aren't independent. We estimate the joint probability that a player reaches a combination of thresholds in points, assists, and rebounds using a Gaussian copula, fit separately for each player using only their previous games. We compare it with two benchmarks: the product of the empirical marginal probabilities (i.e. assuming independence) and the e

## Why it was promoted
- Matched concepts: copula, joint distribution
- Relevance hits: joint distribution, joint probability, copula
- Testability hits: modeling, distribution, statistical
- Repo novelty: 0.50 (low token overlap with existing reports/candidates)

## Hypothesis stub
Test whether the joint/correlation structure described in "Modeling the Joint Distribution of Box Score Statistics: A Gaussian Copula Approach" improves same-game/parlay leg pricing versus the independent-leg baseline on core-6 historical panels, with walk-forward folds and date-clustered confidence intervals.

## Test plan (for Claude / Freebuff audit)
1. Read the full paper; confirm the dataset, formula, and out-of-sample protocol before any backtest.
2. Rebuild copula from public play-by-play/box-score/odds derived panels (core-6 sports); never open protected DBs (master.db/pm.db/snapshots.db).
3. Use America/New_York (ET) slate-date joins on UTC game timestamps; require full multi-date F3 coverage.
4. Evaluate walk-forward out-of-sample: calibration/log loss first, then net ROI vs real-vig consensus and real Kalshi ask; never claim ROI from zero-vig translated_main_fair rows.
5. Report date-clustered bootstrap CIs and BH correction across variants; mark NO EDGE if the effect does not survive.

## Data needed
Public core-6 play-by-play, box scores, injury/lineup, and odds/Kalshi snapshots already in derived research parquets; no new paid feeds required for a first pass.

