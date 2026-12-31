# ARXIV-1 — RFQ fill-payout (posted-vs-filled cut) model and ladder-tier planner

- Spec (hash-locked before fitting): `research/strategy_lab/arxiv1_fill_payout_spec.md`, SHA-256 `772b2323c330723a48f8933a981d39abc42e2cb743716a4900cf448c5e445b8d`
- Script: `research/strategy_lab/arxiv1_fill_payout.py`; results: `research/strategy_lab/arxiv1_fill_payout.json`
- Paper only. Read-only inputs. No bets, RFQs, orders, live endpoints or live DBs. Holdout (fills placed on/after 2026-12-28 ET) excluded: 100 candidate rows.
- Formal cells: N_cells = 8. Bootstrap B = 2000, seed 20261230, date-clustered and ticket-clustered (combo ticker).

## Verdict: SHADOW (confidence: moderate)

The preregistered primary cell failed. The paper-style ridge model with leg count and family mix (M1) predicts log filled payout **worse** out of sample than the H29 `log_posted`-only baseline: MAE 0.5861 vs 0.4838, difference −0.1023, date-clustered 95% CI [−0.2797, +0.0106]. What did work is a monotone (isotonic) curve of filled payout on posted multiple alone (M3): MAE 0.3558, a 26.5% reduction vs H29, date CI of the improvement [+0.0746, +0.2054], BH q = 0.0040, Holm p = 0.0040. So the useful tool is a posted→filled calibration curve, not a family-feature model. It stays SHADOW because the deployable rule required C1 to pass, the 80% prediction intervals are wide, and the curve says an expected filled 1000x is not reachable at any realistic posted multiple.

## Strongest counterargument (first)

1. **The gain is not the paper's model.** arXiv 2607.14430 / the review proposed a ridge on leg count, sport mix, same-game structure, etc. That model (M1) lost to the one-variable H29 line. The improvement comes from letting the posted→filled relation be nonlinear, which SLQ-084 had already seen (isotonic(log posted) beat OLS there on the ratio). So this is a confirmation and extension of SLQ-084, not a new family-mix signal.
2. **Isotonic is a step function.** It is flat over wide posted ranges (e.g. predicted filled 743x for posted 2,683x–91,135x), so "required posted" for a target is jumpy and its interval is not meaningful at the top tiers.
3. **Accepted fills only.** The panel is tickets that were accepted, so it describes the cut on fills we chose, not on quotes we declined.
4. **Regime drift.** Quote behaviour changed over the sample (requote rules, PROT-heavy tickets, live tickets), and early walk-forward folds train on few dates.

## Sample

| set | n | n_days | date_min (ET placement) | date_max | tickets |
|---|---:|---:|---|---|---:|
| panel (pre-holdout RFQ fills) | 382 | 32 | 2026-10-21 | 2026-12-27 | 377 |
| walk-forward OOS (after 7 training dates) | 347 | 25 | 2026-11-22 | 2026-12-27 | 342 |

Coverage: 2,867 rows; 516 candidate fill rows; excluded 100 holdout, 20 `mve_taker_limit_buy` (not RFQ, no leg asks), 14 with no posted multiple; 0 duplicate order ids; 3 rows had legs recovered from their receipt file. n_days ≥ 14, so not TOO SHORT.

Field checks: filled all-in multiple = contracts / all-in dollars (matches `filled_allin_mult` wherever present). Posted = product of chosen-side leg asks (371 rows), else stored `posted_mult` (11 rows). Stored posted differs from the ask product by >5% on 5 of 323 rows that have both. Median cut P/F = 1.656 (median F/P = 0.604); 19/382 cuts < 1. Median legs 35.5, median posted 258.8x, median filled 146.1x. Full-sample H29 slope of log F on log P = 0.697 (cut slope 0.303, close to H29's 0.314 on log cut).

## OOS results (walk-forward, expanding by ET placement date)

| model | MAE log F | RMSE | MedAE | bias | OOS R² vs flat | 80% PI coverage |
|---|---:|---:|---:|---:|---:|---:|
| B0 flat haircut | 0.5515 | 0.9443 | 0.3475 | +0.2149 | 0.000 | 0.807 |
| B1 H29 logP-only | 0.4838 | 0.6710 | 0.3816 | −0.1005 | 0.495 | 0.813 |
| ridge logP + log n_legs | 0.4983 | 0.6841 | 0.3716 | −0.1325 | 0.475 | 0.784 |
| M1 ridge + family mix | 0.5861 | 0.8155 | 0.4403 | −0.0185 | 0.254 | 0.686 |
| M2 ridge + family + logP² | 0.4616 | 0.6541 | 0.3261 | +0.0017 | 0.520 | 0.677 |
| M3 isotonic(logP) | 0.3558 | 0.4774 | 0.2770 | −0.0347 | 0.744 | 0.709 |

### Formal cells (improvement = MAE_baseline − MAE_challenger)

| cell | comparison | improvement | rel. | date 95% CI | ticket 95% CI | p | BH q | Holm p | pass |
|---|---|---:|---:|---|---|---:|---:|---:|---|
| C1 primary | M1 vs H29 | −0.1023 | −21.1% | [−0.2797, +0.0106] | [−0.1514, −0.0588] | 0.956 | 0.983 | 1.000 | no |
| C2 | M2 vs H29 | +0.0222 | +4.6% | [−0.1211, +0.1304] | [−0.0259, +0.0679] | 0.337 | 0.674 | 1.000 | no |
| C3 | M3 isotonic vs H29 | +0.1280 | +26.5% | [+0.0746, +0.2054] | [+0.0822, +0.1759] | 0.0005 | 0.0040 | 0.0040 | yes |
| C4 | M1 vs flat | −0.0346 | −6.3% | [−0.1676, +0.0847] | [−0.1075, +0.0425] | 0.705 | 0.983 | 1.000 | no |
| C5 | H29 vs flat | +0.0676 | +12.3% | [−0.0413, +0.1741] | [+0.0088, +0.1290] | 0.108 | 0.434 | 0.759 | no |
| C6 | M1 vs ridge(logP, logn) | −0.0877 | −17.6% | [−0.2613, +0.0302] | [−0.1354, −0.0426] | 0.893 | 0.983 | 1.000 | no |
| C7 | ridge(logP, logn) vs H29 | −0.0145 | −3.0% | [−0.0332, −0.0008] | [−0.0257, −0.0036] | 0.983 | 0.983 | 1.000 | no |
| C8 | M1 calibration slope = 1 | slope 0.849 | — | [0.691, 1.086] | [0.779, 0.931] | 0.250 | 0.666 | 1.000 | no |

Leg count does not help beyond posted (C7 negative, CI below 0), matching H29. Family features hurt OOS (C6). M1's worst dates are 2026-12-21 (MAE 1.469 vs H29 0.498) and 2026-11-29 (1.037 vs 0.712); the unpenalized version of M1 is equally bad, so ridge shrinkage is not the cause.

## By posted tier (OOS, decision-relevant grouping)

| posted P | n | days | median P | median realized F | median cut | H29 median pred F | H29 MAE | isotonic median pred F | isotonic MAE |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| <25 | 40 | 16 | 6.7 | 6.3 | 1.04 | 9.4 | 0.397 | 4.7 | 0.182 |
| 25–100 | 59 | 15 | 64.1 | 46.8 | 1.36 | 44.1 | 0.277 | 33.6 | 0.389 |
| 100–250 | 67 | 21 | 156.2 | 99.5 | 1.50 | 81.6 | 0.321 | 93.3 | 0.342 |
| 250–500 | 41 | 19 | 347.4 | 217.4 | 1.49 | 140.9 | 0.501 | 213.7 | 0.380 |
| 500–1000 | 42 | 19 | 677.0 | 359.5 | 1.88 | 215.4 | 0.521 | 366.6 | 0.330 |
| ≥1000 | 98 | 19 | 2240.9 | 645.3 | 3.73 | 445.0 | 0.732 | 635.7 | 0.416 |

Isotonic is worse than H29 in the 25–100 and 100–250 posted bands and clearly better below 25 and above 250. Buckets by realized F are in the JSON (they condition on the outcome, so they are descriptive only).

Isotonic calibration by predicted-F quintile (median predicted → median realized): 13.5 → 13.5; 61.4 → 77.9; 206.5 → 158.3; 450.3 → 445.1; 724.9 → 667.6.

## Ladder planner (M3 isotonic fit on all 382 pre-holdout fills)

| target filled | required posted (median) | required posted 80% PI | expected legs | expected filled if posted = target | 80% PI | historical median posted for that target | historical median realized F | share of those fills ≥ target |
|---:|---:|---|---:|---:|---|---:|---:|---:|
| 50x | 70.0x | 54.3–109.5 | 35 | 26.0x | 15.1–44.4 | 77.1x (n=28) | 56.8x | 0.679 |
| 100x | 157.9x | 79.1–275.6 | 33 | 70.6x | 40.9–120.7 | 153.6x (n=41) | 103.9x | 0.610 |
| 250x | 523.2x | 203.6–848.6 | 46 | 158.8x | 92.1–271.6 | 392.3x (n=43) | 239.7x | 0.442 |
| 500x | 1094.1x | not identified (upper end 525.2, lower end none) | 47 | 216.8x | 125.7–370.8 | 862.3x (n=53) | 424.9x | 0.396 |
| 1000x | none within posted ≤ 50,000x | — | 45 | 459.6x | 266.3–785.9 | 1674.4x (n=47) | 519.3x | 0.170 |

80% intervals use full-sample residual quantiles widened by 1.322 (walk-forward residual spread / in-sample spread): log offsets −0.546 to +0.537.

Post-hoc check (not preregistered): extending the grid past 50,000x, the isotonic prediction first reaches 1000x only at posted ≈ 91,900x, in a jump off the 743x plateau, which rests on a handful of extreme tickets. Empirically, fills with posted 2,700–5,000x had median realized F 814x (n=14, 9 days) and 29% reached 1000x; posted 5,000–20,000x median 668x (n=15); posted ≥ 20,000x median 857x (n=10). So the filled payout saturates well below 1000x for typical high-posted tickets.

Tier order by target_multiple: median realized F rises 56.8 → 103.9 → 239.7 → 424.9 → 519.3 for targets 50/100/250/500/1000 (0 inversions), but the 500 and 1000 targets land close together, and only 17% of 1000-target fills actually paid ≥ 1000x.

## What's new vs prior work
H29 and SLQ-028 fit the cut surface in-sample. SLQ-084 walk-forward tested the ratio and the FBQ-821 inflation rule. This run puts all schemas on one verified all-in filled multiple (382 pre-holdout RFQ fills), tests the family-feature ridge against H29 out of sample (it loses), confirms the isotonic posted→filled curve beats H29 by 26.5% with clustered CIs and BH/Holm, and turns that curve into a tier planner showing the 1000x filled target is not reachable in expectation.

## Limits
Accepted fills only; posted uses leg asks recorded on the receipt, which can differ from the asks at quote time; live flag is heuristic (73/382 live); 4 rows lack leg sides. Holdout Dec 28–Feb 25 untouched and available for a frozen confirmation of the isotonic planner.
