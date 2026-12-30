# Sharper lean and selective main-line accuracy: progress toward 75% (Dec 29, 2026)

Research only. No bets placed and no live placement changes. Rules were fit on pre-holdout data (before Dec 28) and confirmed once on the Dec 28–29 holdout. Sports are kept separate. The ledger is `research/creative/multiple_testing_ledger_gb202.csv`. No Odds API credits were spent; all book data came from local historical files. Pinnacle is not in those files, so "sharp" means Circa, with BetOnline and LowVig weighted higher.

## 1. Does any sharper lean beat the market favorite on the main-line side?
No lean cleared the bar. I tested 317 lean variants for NBA, NFL and NHL, plus 23 for NCAAB. The variants were:
- book consensus and sharp-weighted close lines
- book open-to-close drift
- Kalshi line movement
- model mean and last-10 baseline
- minutes/role trend
- market-anchored combos
- a walk-forward logistic model

Only two variants beat the favorite with a CI above zero, and neither survives BH:
- NHL walk-forward logistic: +0.012 [+0.003, +0.022], q=0.108, and it disagrees with the favorite on only 15 spots.
- NBA assists, all-signal combo: +0.020 [+0.001, +0.038], q=0.23.

NCAAB book line on totals: +0.080 [+0.010, +0.150], p=0.026, n=138. It does not survive correction across the lean family.

Because no new lean cleared, the side-first alt backtest was not re-run with a new lean.

## 2. Selective main-line accuracy: where the favorite side reaches 75%+
The strongest selector is the market's own confidence: how far the main rung's YES mid sits from 0.50. The fitted logit and GBM confidence models, which add books, movement, model, role, rest and pace, did not beat it.

| Sport / market | Rule (frozen before holdout) | Pre-holdout acc [CI] (n, per slate) | Holdout Dec 28–29 acc [CI] (n) | Status |
|---|---|---|---|---|
| NHL goals | favorite side, all main rungs | 0.865 [0.841, 0.889] (637, 319/slate) | **0.837 [0.812, 0.862] (491)** | **holds 75%+** |
| NHL spreads | favorite side, all | 0.750 [0.631, 0.869] (36) | 0.750 [0.614, 0.886] (28) | at 75%, small n |
| NHL points | favorite, strength ≥ 0.145 (top 35%) | 0.754 [0.686, 0.822] (138, 69/slate) | 0.673 [0.585, 0.760] (110) | did not hold |
| NCAAB spreads | favorite, strength ≥ 0.135 (top 35%) | 0.802 [0.769, 0.835] (551, 29/slate) | no holdout quotes | pre-holdout only |
| NCAAB 1H spreads | favorite, strength ≥ 0.09 (top 50%) | 0.812 [0.761, 0.864] (224, 12/slate) | no holdout quotes | pre-holdout only |
| NFL spreads | favorite side, all | 0.800 [0.672, 0.928] (30) | not graded (no NFL results source loaded) | small n |
| NBA threes | favorite, strength ≥ 0.12 (top 15%) | 0.726 [0.628, 0.825] (84, 21/slate) | 0.429 (35) | not at target |
| NBA assists | favorite, strength ≥ 0.165 (top 15%) | 0.700 [0.612, 0.788] (90) | 0.250 (24) | not at target |
| NBA spreads | favorite, top 50% | 0.692 [0.546, 0.839] (39) | 0.875 (8) | small n |

Accuracy vs coverage, market-favorite confidence, pre-holdout:

| Sport | 100% | 50% | 25% | 10% |
|---|---|---|---|---|
| NBA | 0.573 | 0.625 | 0.652 | 0.668 |
| NFL | 0.595 | 0.616 | 0.676 | 0.737 |
| NHL | 0.779 | 0.891 | 0.945 | 0.963 |
| NCAAB | 0.602 | 0.682 | 0.799 | 0.919 |

Progress toward 75%:
- **NHL is at the target.** All NHL main-line spots hit 77.9%, and NHL goals hit 86.5% pre-holdout and 83.7% on the holdout.
- **NCAAB reaches it selectively.** The top 35% of spread spots hit 80.2%, and 1H spreads hit 81.2%.
- **NFL is close selectively.** The top 10% hit 73.7%, and NFL spreads hit 80% on n=30.
- **NBA is the gap to close.** It is at 57% overall and about 67% in its most selective slice.

Caveat: NHL goal ladders usually have only 1–2 rungs, so the "main" rung often sits far from 50/50 (median distance 0.37). The 75%+ there comes from the favorite side of a skewed rung. NCAAB and NBA spread "main" rungs can also be skewed when the ladder is one-sided.

## 3. NHL points aligned-alt signal on the holdout
Ask 0.85–0.95, model lean from nhl_points_v2:
- Aligned: n=21, hit 0.905 vs price 0.920.
- Opposed: n=20, hit 1.000 vs price 0.897.

That covers 3 games. The pre-holdout advantage did not repeat on the holdout so far. Keep tracking.

## 4. Shadow logging
`research/creative/shadow_logger.py` runs inside `research/creative/shadow_loop.sh`, a self-restarting background loop that logs every 30 minutes. Each run fetches public Kalshi markets (GET only) and appends the side-first picks vs the actual prewarm-pool picks to `research/creative/shadow_log.jsonl`. The flag stays OFF and nothing touches placement. Latest Dec 30 entry: 175 side-first picks, 206 actual pool legs, 68 of 182 actual legs with a lean opposed to it, 30 overlapping.

## 5. NO-high vs YES-low proposal
See `research/creative/2026-12-29_no_high_vs_yes_low_proposal.md`. For low-minute-risk players, prefer NO on a high number over YES on a low number at the same price. Low-role YES-low hit 0.826 vs 0.895; NO-high hit 0.880 vs 0.905. This is a tiebreak proposal for Blaine, not a confirmed edge.

## Not testable
- NCAAF and MLB: no pre-holdout Kalshi ladder history.
- NCAAB holdout: settled quote capture ends Dec 23.
