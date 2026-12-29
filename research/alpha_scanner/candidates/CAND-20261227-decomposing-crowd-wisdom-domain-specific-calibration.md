# CAND-20261227-decomposing-crowd-wisdom-domain-specific-calibration - Decomposing Crowd Wisdom: Domain-Specific Calibration Dynamics in Prediction Markets

- **Discovered:** 2026-12-27 22:20 PST (cycle 1)
- **Source:** arxiv - https://arxiv.org/abs/2602.19520v2
- **Sniper score:** 8.30 / 10 (novelty 0.43, testability 1.00, parlay/1Q-1H relevance 1.00)
- **Authors / owner:** Nam Anh Le
- **Published:** 2026-02-23T05:20:54Z
- **Status:** PENDING AUDIT - not backtested; do not treat as EDGE

## Signal
> Prediction market prices are often read as probabilities, but this reading requires calibration. Using 353 million trades across 429,000 binary contracts on Kalshi and Polymarket, this paper measures how calibration varies with event domain, time-to-resolution and trade size. A descriptive decomposition of cell-level logistic recalibration slopes explains 87.3\% of in-sample variance on Kalshi (71.5\% out-of-sample). The most robust pattern is persistent underconfidence in political markets, where prices compress toward 50\%; it replicates on Polymarket. Large political trades on Kalshi are associated with further compression, with a calibration-slope gap of roughly one-half that survives ma

## Why it was promoted
- Matched concepts: calibration
- Relevance hits: kalshi, polymarket, prediction market, calibration
- Testability hits: out-of-sample, logistic
- Repo novelty: 0.43 (low token overlap with existing reports/candidates)

## Hypothesis stub
Test whether the "Decomposing Crowd Wisdom: Domain-Specific Calibration Dynamics in Prediction Markets" microstructure signal predicts closing-line movement or executable edge on Kalshi/Polymarket and sportsbook consensus prices, using real-vig asks only.

## Test plan (for Claude / Freebuff audit)
1. Read the full paper; confirm the dataset, formula, and out-of-sample protocol before any backtest.
2. Rebuild calibration from public play-by-play/box-score/odds derived panels (core-6 sports); never open protected DBs (master.db/pm.db/snapshots.db).
3. Use America/New_York (ET) slate-date joins on UTC game timestamps; require full multi-date F3 coverage.
4. Evaluate walk-forward out-of-sample: calibration/log loss first, then net ROI vs real-vig consensus and real Kalshi ask; never claim ROI from zero-vig translated_main_fair rows.
5. Report date-clustered bootstrap CIs and BH correction across variants; mark NO EDGE if the effect does not survive.

## Data needed
Public core-6 play-by-play, box scores, injury/lineup, and odds/Kalshi snapshots already in derived research parquets; no new paid feeds required for a first pass.

