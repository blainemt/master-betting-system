# CAND-20261228-value-graph-based-encoding-nba-salary - The Value of Graph-based Encoding in NBA Salary Prediction

- **Discovered:** 2026-12-28 07:28 PST (cycle 3)
- **Source:** arxiv - https://arxiv.org/abs/2603.05671v1
- **Sniper score:** 6.89 / 10 (novelty 0.55, testability 1.00, parlay/1Q-1H relevance 0.50)
- **Authors / owner:** Junhao Su, David Grimsman, Christopher Archibald
- **Published:** 2026-03-05T20:46:10Z
- **Status:** PENDING AUDIT - not backtested; do not treat as EDGE

## Signal
> Market valuations for professional athletes is a difficult problem, given the amount of variability in performance and location from year to year. In the National Basketball Association (NBA), a straightforward way to address this problem is to build a tabular data set and use supervised machine learning to predict a player's salary based on the player's performance in the previous year. For younger players, whose contracts are mostly built on draft position, this approach works well, however it can fail for veterans or those whose salaries are on the high tail of the distribution. In this paper, we show that building a knowledge graph with on and off court data, embedding that graph in a ve

## Why it was promoted
- Matched concepts: n/a
- Relevance hits: prediction market
- Testability hits: distribution
- Repo novelty: 0.55 (low token overlap with existing reports/candidates)

## Hypothesis stub
Test whether the signal in "The Value of Graph-based Encoding in NBA Salary Prediction" (this concept) adds out-of-sample information beyond the closing no-vig consensus in the core-6 sports, with chronological folds and a proper scoring rule.

## Test plan (for Claude / Freebuff audit)
1. Read the full paper; confirm the dataset, formula, and out-of-sample protocol before any backtest.
2. Rebuild the signal from public play-by-play/box-score/odds derived panels (core-6 sports); never open protected DBs (master.db/pm.db/snapshots.db).
3. Use America/New_York (ET) slate-date joins on UTC game timestamps; require full multi-date F3 coverage.
4. Evaluate walk-forward out-of-sample: calibration/log loss first, then net ROI vs real-vig consensus and real Kalshi ask; never claim ROI from zero-vig translated_main_fair rows.
5. Report date-clustered bootstrap CIs and BH correction across variants; mark NO EDGE if the effect does not survive.

## Data needed
Public core-6 play-by-play, box scores, injury/lineup, and odds/Kalshi snapshots already in derived research parquets; no new paid feeds required for a first pass.

