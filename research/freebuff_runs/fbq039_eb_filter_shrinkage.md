# FBQ-039 — Empirical-Bayes / random-effects shrinkage of filter-cell edges with date and game random intercepts (de-noising the filter zoo)

Pillar: ml_methods_equations · Parent studies: FBQ-024, FBQ-021, FBQ-011 · Runtime budget: 60 min
All numbers below are produced by `fbq039_eb_filter_shrinkage.py` and stored in `fbq039_eb_filter_shrinkage.json`.

## Hypothesis

Many studies report cell-level edges that vanish OOS (FBQ-024: selected +5.90 pp -> held-out -0.75 pp;
FBQ-021: 93 BH-significant ROI tests, all negative; FBQ-011: depth-1 selected edge +3.06 pp but lift q=0.297).
If a hierarchical model

    hit ~ Bernoulli( sigmoid( logit(price) + beta_cell + u_date + v_game ) )

with partial pooling of `beta_cell` (normal-normal EB shrinkage across cells) is fitted, it should
predict next-season cell edges far better than raw cell means, and the shrunk ranking should be the
right gate for promoting filters.

## Data

- `research/freebuff_runs/fs_parlay_legs.parquet` — 949,971 scored legs, seasons 2023-24 (282,345),
  2024-25 (338,106), 2025-26 (329,520); sports NBA/NFL/NCAAB/NHL; `fair` = market fair probability,
  `ask` = executable (proxy) price, `hit` = realised outcome. Historical asks are **proxy prices**
  (`translated_main_fair` 631,421 / `consensus_main` 147,886 / `book_contract` 102,378 /
  `book_game_contract` 68,286 rows).
- `research/freebuff_runs/fs_parlay_forward_legs.parquet` — Dec 1-16 2026 real Kalshi asks
  (`price_source = kalshi_ask`, 99.1% ask == fair), 23,049 usable rows after dropping 916 rows with
  fair <= 0 or >= 1 and restricting to the Dec 1-16 window; 652 games, 224 marginal cells.
- `research/freebuff_runs/ncaab_legs.parquet` and `fbq029_oos_predictions.parquet` were inspected but
  not used: ncaab_legs FWD (16,537 rows, Dec 1-16) duplicates the NCAAB portion of the forward panel
  (16,294 rows in the same window), and fbq029 has no shared row key with fs_parlay_legs.
- Nov 28-29 2026 rows excluded from fitting: fs_parlay_legs has 0 rows on those dates and ncaab_legs NOV
  ends 2026-11-27, so nothing was excluded (rule applied anyway).

## Frozen grid and folds

Grid (frozen before any test season was examined; 526 cells in the union, ~470-490 per season):

    sport (4) x market (12) x side (YES/NO) x alt_dist bucket {0, 1, 2, 3-4, 5+}
    x price band on fair {<0.40, 0.40-0.55, 0.55-0.70, 0.70-0.85, >=0.85}
    x prior-miss bucket {nan, <0.10, 0.10-0.20, 0.20-0.30, >=0.30}

Strict chronological walk-forward folds (zero `gid` overlap, train max date < test min date):

- F1: train 2023-24 -> test 2024-25 (n_test 338,106)
- F2: train 2023-24 + 2024-25 -> test 2025-26 (n_test 329,520)
- Forward (secondary, zero refit): train 2023-24..2025-26 -> Dec 1-16 2026 real-ask panel.
  2026-27 YTD only exists as this Dec forward panel; there is no other 2026-27 data to make a third
  primary fold from.

Methods (all fitted inside the training fold only, no test-season tuning):

- **A (raw):** cell edge mean `mean(hit - fair)`; fallback global training edge.
- **B (EB):** normal-normal shrinkage toward the global edge, DerSimonian-Laird MoM `tau^2` with
  game-clustered SEs (posterior SE `sqrt(tau^2 s^2/(tau^2+s^2))`).
- **C (RE):** penalised logistic with offset `logit(fair)`, cell effects with `N(mu, tau^2)` prior,
  date and game random intercepts, fitted by backfitting IRLS (Laplace) with EM variance components.

Metrics per test season: n-weighted MSE of predicted vs realised cell edges (cells with n_test >= 10),
Spearman rank correlation, and fee-adjusted one-contract ROI
(`fee = ceil(7*a*(1-a))/100`, `ROI = sum(y-a-fee)/sum(a+fee)`) of the top-k cells (k = 5/10/20) chosen
by each method. 95% CIs: multiplier (Bayesian) bootstrap, 1,000 draws, game-clustered and
date-clustered. Paired MSE-difference p-values use the game-clustered draws (one-sided, H1: shrinkage
better); the pre-registered ROI test is k=10.

## Results per season and pooled

MSE of cell-edge predictions (lower is better), Spearman, paired MSE difference vs raw, and top-10 ROI
(one-contract, fee-adjusted, proxy asks):

| Fold (test) | Method | MSE | 95% CI game | 95% CI date | Spearman | 95% CI game | MSE diff vs A [95% CI] p | top-10 ROI |
|---|---|---|---|---|---|---|---|---|
| F1 (2024-25) | A | 0.000518 | [0.000417, 0.000628] | [0.000411, 0.000661] | 0.405 | [0.327, 0.480] | ref | +0.0508 |
| F1 (2024-25) | B | 0.000480 | [0.000383, 0.000588] | [0.000371, 0.000622] | 0.409 | [0.332, 0.483] | -0.000038 [-0.000058, -0.000022] p=0.0010 | +0.0121 |
| F1 (2024-25) | C | 0.000435 | [0.000343, 0.000539] | [0.000334, 0.000566] | 0.381 | [0.312, 0.453] | -0.000083 [-0.000123, -0.000044] p=0.0010 | +0.0009 |
| F2 (2025-26) | A | 0.000412 | [0.000305, 0.000548] | [0.000307, 0.000551] | 0.355 | [0.275, 0.433] | ref | +0.0555 |
| F2 (2025-26) | B | 0.000396 | [0.000290, 0.000529] | [0.000294, 0.000535] | 0.362 | [0.284, 0.441] | -0.000015 [-0.000020, -0.000010] p=0.0010 | +0.0618 |
| F2 (2025-26) | C | 0.000367 | [0.000265, 0.000501] | [0.000264, 0.000500] | 0.367 | [0.292, 0.442] | -0.000045 [-0.000079, -0.000011] p=0.0090 | +0.0501 |

Pooled OOS (both folds, each fold predicted by its own training fit):

| Method | Pooled MSE | Spearman (mean of folds) | top-10 ROI | 95% CI game | 95% CI date | p |
|---|---|---|---|---|---|---|
| A | 0.000465 | 0.380 | +0.0534 | [0.0040, 0.1007] | [0.0031, 0.0979] | 0.020 |
| B | 0.000439 | 0.386 | +0.0377 | [-0.0119, 0.0827] | [-0.0040, 0.0813] | 0.079 |
| C | 0.000401 | 0.374 | +0.0191 | [0.0058, 0.0319] | [0.0063, 0.0323] | 0.004 |

Pooled top-k ROI for all k:

| Method | k | ROI | n | 95% CI game | 95% CI date |
|---|---|---|---|---|---|
| A | 5 | +0.0759 | 181 | [-0.0183, 0.1702] | [-0.0147, 0.1638] |
| A | 10 | +0.0534 | 556 | [0.0040, 0.1007] | [0.0031, 0.0979] |
| A | 20 | +0.0285 | 2115 | [0.0027, 0.0549] | [0.0007, 0.0537] |
| B | 5 | +0.0681 | 211 | [-0.0010, 0.1343] | [-0.0124, 0.1387] |
| B | 10 | +0.0377 | 602 | [-0.0119, 0.0827] | [-0.0040, 0.0813] |
| B | 20 | +0.0385 | 2480 | [0.0158, 0.0607] | [0.0152, 0.0597] |
| C | 5 | -0.0049 | 4008 | [-0.0238, 0.0147] | [-0.0234, 0.0144] |
| C | 10 | +0.0191 | 8485 | [0.0058, 0.0319] | [0.0063, 0.0323] |
| C | 20 | +0.0089 | 12071 | [-0.0035, 0.0206] | [-0.0033, 0.0197] |

Fitted variance components: EB `tau^2` = 0.0440 (F1) / 0.0262 (F2), mean shrinkage 0.875 / 0.856;
RE `tau^2` = 0.0540 / 0.0478, date sd = 0.043 / 0.033, game sd = 0.089 / 0.188 (logit scale),
RE intercept mu = -0.0498 / -0.0208.

Reading: EB and RE both beat raw cell means on next-season MSE in both folds (all four paired
differences have CIs excluding 0 under both game and date clustering; the relative MSE reduction vs
raw is 7.3% / 16.0% in F1 and 3.9% / 10.9% in F2 for B / C). Rank correlation is essentially unchanged
(B slightly better, C slightly worse in F1, both slightly better in F2). Top-10 ROI does **not**
consistently improve: raw is +5.1% / +5.6% in F1/F2, EB +1.2% / +6.2%, RE +0.1% / +5.0%. Raw's
selected slices are tiny (n = 257 / 299 rows) and its F1 ROI is not distinguishable from zero
([-0.0269, 0.1211] game-clustered), so the raw "winners" are the classic high-variance picks the
hypothesis predicts; but the shrunk selectors also fail to beat raw in both folds.

## Dec 2026 forward sanity check (zero refit, real Kalshi asks)

Fit on all three seasons, predicted on the Dec 1-16 2026 panel (23,049 rows, 652 games, 224 marginal
cells; the prior-miss dimension is marginalised with training weights because it is missing forward):

| Method | MSE | 95% CI game | 95% CI date | Spearman | 95% CI game | top-10 ROI | n | 95% CI game | 95% CI date | p |
|---|---|---|---|---|---|---|---|---|---|---|
| A | 0.006954 | [0.005562, 0.008455] | [0.005314, 0.009661] | -0.004 | [-0.100, 0.089] | -0.0509 | 505 | [-0.0937, -0.0076] | [-0.0822, -0.0180] | 0.9890 |
| B | 0.001710 | [0.001038, 0.002523] | [0.000888, 0.003066] | -0.012 | [-0.112, 0.078] | -0.0264 | 450 | [-0.0802, 0.0203] | [-0.0750, 0.0135] | 0.8442 |
| C | 0.001638 | [0.000952, 0.002426] | [0.000820, 0.003000] | -0.018 | [-0.130, 0.092] | -0.0196 | 630 | [-0.0524, 0.0098] | [-0.0527, 0.0153] | 0.8951 |

Shrinkage removes almost all of raw's forward MSE (raw 0.006954 vs 0.001710 / 0.001638; paired
differences -0.005244 [-0.006375, -0.004116] and -0.005317 [-0.006483, -0.004161], p=0.0010) because
raw cell means put extreme edges on tiny cells. But the forward rank correlation is ~0 for every
method, and top-10 ROI is negative for every method on real asks (raw significantly so,
[-0.0937, -0.0076]). No shrinkage variant produces a positive forward edge; the best is C at
-1.96% [-5.24%, +0.98%]. So the de-noising is real but does not convert to executable ROI.

## Multiplicity

Ten pre-registered tests (MSE diff vs raw and top-10 ROI for B and C in each fold, plus top-10
forward ROI for B and C), BH and Holm:

| Test | Stat | 95% CI game | p | q BH | q Holm |
|---|---|---|---|---|---|
| mse_diff_F1_B | -0.000038 | [-0.000058, -0.000022] | 0.0010 | 0.0025 | 0.0100 |
| roi10_F1_B | +0.012071 | [-0.067548, +0.086572] | 0.3676 | 0.5252 | 1.0000 |
| mse_diff_F1_C | -0.000083 | [-0.000123, -0.000044] | 0.0010 | 0.0025 | 0.0100 |
| roi10_F1_C | +0.000868 | [-0.016283, +0.018776] | 0.4406 | 0.5507 | 1.0000 |
| mse_diff_F2_B | -0.000015 | [-0.000020, -0.000010] | 0.0010 | 0.0025 | 0.0100 |
| roi10_F2_B | +0.061761 | [-0.001818, +0.117501] | 0.0330 | 0.0549 | 0.1648 |
| mse_diff_F2_C | -0.000045 | [-0.000079, -0.000011] | 0.0090 | 0.0180 | 0.0539 |
| roi10_F2_C | +0.050089 | [+0.027261, +0.071569] | 0.0010 | 0.0025 | 0.0100 |
| roi10_fwd_B | -0.026367 | [-0.080165, +0.020289] | 0.8442 | 0.8951 | 1.0000 |
| roi10_fwd_C | -0.019589 | [-0.052419, +0.009752] | 0.8951 | 0.8951 | 1.0000 |

The four MSE improvements survive BH (q = 0.0025, 0.0025, 0.0025, 0.0180) and three survive Holm
(0.0100, 0.0100, 0.0100; F2 C at 0.0539 just misses). Among ROI tests only F2 C survives BH and Holm
(q = 0.0025, Holm 0.0100); F1 C, F1 B, F2 B are null and both forward ROI tests are null/negative.

The frozen evaluator's own append-only ledger (`experiment_log.jsonl`, 10 variants including the
headline slice) gives a Bonferroni threshold of 0.005: the headline top-10 C slice has
p = 0.0060, q BH = 0.0600, so it is not significant after correction. The full-OOS variant Brier
scores are 0.17497 / 0.17491 / 0.17491 (F1 A/B/C), 0.17602 / 0.17599 / 0.17606 (F2 A/B/C),
0.15516 / 0.15000 / 0.14994 (forward A/B/C); full-OOS one-contract ROI is -4.105% (F1),
-4.024% (F2), -2.936% (forward) for every method because ROI on all rows does not depend on p_model.

`blind_recompute.py` on the headline slice (top-10 C rows pooled across folds, n = 8,485):
**PROMOTE_OK**, `roi_post_fee` claimed 0.019073 vs recomputed 0.019073 (diff +0.000000).

## Verdict

**NO EDGE** (promotion gate not met).

- The MSE half of the pre-registered success metric is strongly satisfied: EB and RE beat raw cell
  means in both walk-forward folds with game- and date-clustered CIs excluding 0, surviving BH.
- The top-k ROI half is not: shrinkage does not beat raw in both folds (F1: raw +5.1%, EB +1.2%,
  RE +0.1%; F2: raw +5.6%, EB +6.2%, RE +5.0%), and on the Dec 2026 real-ask forward panel every
  method has negative top-10 ROI (raw significantly negative). EB/RE is therefore a better
  edge *estimator* but not a better *promotion gate*, and it is not a standalone edge.
- Historical ROI is on proxy asks anyway; only the forward panel has executable prices, and it is
  negative, so no EDGE label is possible.
- Partial positive worth keeping: shrinkage removes the raw selector's extreme sparse-cell picks
  (forward top-10 ROI raw -5.09% vs RE -1.96%) and has significantly lower edge-prediction MSE.
  That is a calibration diagnostic, not a deployable betting fix by the pre-registered gate.

## Limitations

- Historical asks are proxy/translated/book prices; only the Dec 2026 forward panel is real Kalshi
  asks, and it is a 16-day, 652-game window.
- The forward panel lacks the prior-miss feature, so the prior-miss dimension is marginalised with
  training weights; forward cells are therefore coarser than training cells.
- 2026-27 YTD exists only as the Dec forward panel; there is no third full-season fold.
- fbq029 calibrated-p columns were not merged (no shared row key with fs_parlay_legs); price bands
  use `fair`.
- Cell grid is fixed at 526 cells; a different bucketisation could change the heterogeneity estimate
  (`tau^2`), though the MSE ordering (RE < EB < raw) is consistent across both folds.
- The RE model uses a Laplace/backfitting approximation, not MCMC; variance components are EM point
  estimates without their own CIs.
- Top-k ROI selections differ in size across methods (raw picks tiny cells, n = 257/299; RE picks
  broad cells, n = 5,496/2,989), so the ROI point estimates have very different variance.
- MSE CIs are bias-corrected percentile intervals; the realised cell edge is itself noisy, so the
  MSE level (not just the ranking) is only meaningful relative to the paired differences.

## 5-line summary

1. OOS metric: next-season cell-edge MSE pooled over two strict walk-forward folds: raw 0.000465,
   EB 0.000439, RE 0.000401; paired MSE diff vs raw -0.000038 (EB) and -0.000083 (RE) in F1, -0.000015
   and -0.000045 in F2.
2. 95% CI: game-clustered [-0.000058, -0.000022] and [-0.000123, -0.000044] (F1), [-0.000020,
   -0.000010] and [-0.000079, -0.000011] (F2); date-clustered nearly identical; BH q = 0.0025/0.0025/
   0.0025/0.0180. Top-10 ROI does not improve (F1 raw +5.08% vs EB +1.21% vs RE +0.09%; F2 +5.55% /
   +6.18% / +5.01%).
3. Mechanism: partial pooling collapses sparse-cell winner's-curse edges; game-level shocks
   (sd 0.089-0.188 logit) dominate date shocks (0.033-0.043), and Dec 2026 forward rank correlation is
   ~0 for every method with real-ask top-10 ROI -5.09% (raw, CI [-9.37%, -0.76%]) / -2.64% (EB) /
   -1.96% (RE).
4. Verdict: NO EDGE - EB/RE is a better edge estimator but not a better promotion gate; the
   pre-registered gate (MSE and top-k ROI improved in both folds) is not met.
5. Artifacts: `fbq039_eb_filter_shrinkage.md`, `fbq039_eb_filter_shrinkage.json`,
   `fbq039_eb_filter_shrinkage.py`, `fbq039_eb_filter_shrinkage_preds.csv` (headline, blind
   recompute PROMOTE_OK), per-variant preds/eval JSONs, `fbq039_eb_filter_shrinkage_headline_claims.json`.
