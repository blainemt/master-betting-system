# FBQ-FS-20261229-1856-0149 — MLB umpire zone/total tendencies vs pregame totals

**Verdict: NO EDGE / NOT DEPLOYABLE (research only).**
**Date:** 2026-12-29 (queued PT). **Focus sport:** MLB. **Scope:** new prior-only umpire total-residual, platoon-zone and zone-boundary-steepness features tested out-of-sample against real pregame SBR consensus totals (F1 2024, F2 2025), plus outcome-only 2026 validation (F3), near-miss line checks and inverse-side ROI. No bets/orders/trading APIs. No live model edits. No SQLite/DB access. No git commit or push. No existing report overwritten (all outputs are new untracked paths).

## Strongest counterargument first
An umpire with a persistent tendency to push games over or under the market total, or with a systematically wide/narrow/left-right-biased zone, should leave a detectable prior-only signal in future game totals. On the available data that mechanism is not tradeable. The strongest-looking new feature, `ump_total_resid_causal` (prior average total residual vs a causal team/park expectation), has positive outcome-only slopes in all three folds (0.087 / 0.104 / 0.107 runs per train-SD) but no fold survives multiplicity correction, its RMSE gain is tiny/mixed (-0.0003 / +0.0021 / -0.0003 runs), and its market-fold residual slopes are insignificant (p=0.28, 0.38; q>=0.47). `ump_edge_gradient` is also directionally positive in all three outcome folds (0.162 / 0.203 / 0.136) but has a flat/negative F2 market slope (+0.013, p=0.86) and is BH-null (q>=0.35). In the market-covered folds, real-vig SBR consensus probabilities beat every new model on Brier/logloss in 2025 (all 10 feature/score rows harm; p=0.014–0.048) and 2024 differences are indistinguishable from zero. Every non-negative feature-based ROI arm is negligible or negative; all family-BH significant ROI rows are losses (F1 inverse ROI -6.5% to -8.0%). The structural limitation remains: no 2026 MLB total market quotes exist locally (MLB offseason), so the requested Dec-2026 F3 market test cannot be run.

## Data coverage and guardrails
- **Derived read-only parquet inputs only:** `fbq529_work/games_2023..2026.parquet` (umpire assignment `hp_ump_id`, official ET dates, teams/venue/scores), `fbq822_work/takes_2023..2026.parquet` (pitch-level taken pitches: `stand`, `d_in`, `nearest_edge`, `description`, `true_strike`, ET `game_date`), `fbq530_work/games_panel.parquet` (multi-book SBR closing total, real-vig `consensus_p_over`, matched-line book decimal odds, scores).
- **Coverage:** 9,720 scheduled games across 2023–2026; 9,690 have settled totals for features. `games_panel` has 6,455 games with real SBR totals: 2023=2,383; 2024=2,382; 2025=1,690 (consensus totals end 2025-08-16); 2026 MLB totals absent. 216 push rows excluded from over/under win scoring. Actual max data date used = 2026-09-27 (<= 2026-12-26). Takes ET `game_date` vs games ET slate date mismatches = 0 in all four seasons; joins are on `game_pk`, never UTC string slicing.
- **Real prices only / no synthetic ask:** no `fs_parlay_legs.parquet` rows used and no `translated_main_fair`/fair==ask rows used. ROI uses real SBR book decimal over/under odds only from books whose total equals `consensus_total`; matched-line odds available on 1,997/2,299 non-push F1 rows and 1,447/1,627 F2 rows.
- **No maker claim:** `fbq404_work/shadow_sim.parquet` has 0 MLB rows (sports NBA 5,536 / NCAAB 3,889 / NHL 564). No maker-priced ROI/EDGE claim is made, so no maker-fill simulation claim is presented.
- **Compute-plane offload:** all feature construction, walk-forward evaluation and bootstrap loops ran on an Agent37 Tier 2 sandbox (4 CPU, 8 GB, performance type) using staged derived parquet inputs only.
- **No SQLite/DB opened; no network/trading calls; no recorder/live-process/live-model edits; no credential files read.**

## Method: five new causal prior-only features
All features for a game use only **strictly earlier ET slate dates** (earlier seasons + earlier dates in the same season); state updates only **after** all games of a date (no same-date feedback, doubleheaders share the pre-date state).
1. `ump_total_resid_market`: shrunk prior mean of `total_runs - consensus_total` across an umpire's previous market-covered games: `sum / (n + 40)`.
2. `ump_total_resid_recent_diff`: career-vs-recent momentum. Using the last 30 prior market residuals, `(sum_last30 - k * career_shrunk_mean) / (k + 15)`; measures recent deviation from the umpire's own shrunk career residual.
3. `ump_total_resid_causal`: shrunk prior mean of `total_runs - causal_expected_total` over all previous settled games: `sum / (n + 40)`. This is available through 2026 because it does not require a market line.
4. `ump_platoon_cs_bias`: prior close-call difficulty-adjusted called-strike residual (`|d_in| <= 2.0 in`, ball/called_strike only, blocked_ball excluded, bin calibration by `d_in` in 0.5 in steps with 200-bin shrinkage to 0.50) for LHB minus RHB, each shrunk with pseudocount 75.
5. `ump_edge_gradient`: prior mean difficulty-adjusted close-call residual on deep-close takes (`1.0 < |d_in| <= 2.0 in`) minus near-edge takes (`|d_in| <= 1.0 in`), each shrunk with pseudocount 150. Captures zone-boundary steepness rather than overall rate.
- `ctx_close_cs_rate` is descriptive context only (not a formal test).
- **Causal expected-total baseline** for outcome-only tests: prior-date shrunk team offense/defense ratings (m=40 games), prior-date venue park factor (m=100), and prior league average runs.
- **Walk-forward folds:** F1 test 2024 (train 2023), F2 test 2025 through 2025-08-16 (train 2023–2024), F3 test 2026 outcome-only (train 2023–2025). Train max date < test min date in every fold.
- **Model/test:** OLS residual (`total_runs - consensus_total` in F1/F2; `total_runs - causal_expected_total` in F3) on the standardized feature; over probability from Normal CDF with train residual sigma and integer-line push conditioning; primary baseline = real-vig SBR `consensus_p_over`. Date-cluster bootstrap (ET `slate_date`, B=1000) for CIs and two-sided p; BH + Holm per family and global.
- **Near-miss / line strata / inverse side:** non-push games with `0 < |total_runs - consensus_total| <= 1` are signed near-miss (+1 just-over, -1 just-under). Tests: high vs low train-tercile signed near-miss difference; near-miss frequency difference; signed near-miss within low-line (`consensus_total <= 8.0`) and high-line (`> 8.0`) strata. Inverse-side strategy = bet the opposite of the model's lean (`p_model` vs `consensus_p_over`) at real matched-line mean book odds and best book odds.

## Leakage and validity checks
- `train_before_test = True` for all 5 fold checks: F1 market train max 2023-10-01 < test min 2024-03-20; F2 market train max 2024-09-30 < test min 2025-03-18; F1/F2/F3 outcome maintain the same gaps (F3 train max 2025-09-28 < test min 2026-03-25).
- Explicit assertions passed: first-date prior-game max = 0 for market-total, causal-total and zone-geometry state (no same-date/same-season leakage). Test rows with zero prior umpire games: F1=3, F2=5, F3=3.
- Takes ET `game_date` matches games ET slate date in all seasons (0 mismatches); joins are on `game_pk`, not UTC slicing.
- All settled data used are <= 2026-09-27; no post-cutoff rows. State updates after each date only.
- Feature correlations: `ump_total_resid_market` vs `ump_total_resid_causal` r=0.868; recent-diff vs market r=0.569; platoon/gradient are nearly orthogonal to total-residual features (|r|<=0.13) and `ump_edge_gradient` correlates -0.533 with raw prior close CS rate. The new features are not redundant copies of earlier scalar zone rates.

## Results

### 1) Market folds — descriptive
| fold | train n | test n (non-push) | test dates | over rate | market Brier | market LogLoss | market ECE | all-over mean ROI | all-under mean ROI |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| F1 2024 | 2,383 | 2,382 (2,299) | 185 | 0.4998 | 0.24999 | 0.69313 | 0.0067 | -5.68% | -3.72% |
| F2 2025 | 4,765 | 1,690 (1,627) | 141 | 0.4714 | 0.24966 | 0.69246 | 0.0287 | -10.70% | +1.04% |

Best-odds buy-all baselines: F1 over -3.88% / under -1.91%; F2 over -8.98% / under +2.98% (the F2 under baseline is not feature-driven; over rate 47.1% in the partial season).

### 2) Calibration
- Market `p_over` ECE: 0.0067 (F1) / 0.0287 (F2).
- Model `p_over` ECE: F1 0.0265–0.0297; F2 0.0542–0.0581. Mean predicted P(over)=0.5257–0.5295 vs market mean 0.5005/0.5002 and observed 0.4998 (F1) / 0.4714 (F2). The Normal residual model systematically overpredicts over probability; its Brier/logloss is below the market in F2 and slightly below in F1.

### 3) Market residual slopes (OOS, runs per train-SD)
| feature | F1 slope [95% CI] | F1 p / q_BH | F2 slope [95% CI] | F2 p / q_BH |
|---|---:|---:|---:|---:|
| ump_total_resid_market | +0.0807 [-0.0476, +0.2175] | 0.234 / 0.470 | +0.1243 [-0.0614, +0.3182] | 0.212 / 0.470 |
| ump_total_resid_recent_diff | +0.1680 [-0.0163, +0.3453] | 0.078 / 0.470 | +0.0173 [-0.1997, +0.2197] | 0.859 / 0.863 |
| ump_total_resid_causal | +0.0775 [-0.0612, +0.2202] | 0.282 / 0.470 | +0.0833 [-0.1081, +0.2711] | 0.380 / 0.542 |
| ump_platoon_cs_bias | -0.0617 [-0.2391, +0.1154] | 0.513 / 0.642 | -0.1279 [-0.3660, +0.1038] | 0.276 / 0.470 |
| ump_edge_gradient | +0.1468 [-0.0446, +0.3414] | 0.140 / 0.470 | +0.0126 [-0.1985, +0.2462] | 0.863 / 0.863 |

No market residual-slope test survives multiplicity correction (0/10; min q_BH=0.470). Only `ump_total_resid_causal` keeps the same positive sign in both market folds; all five are small relative to residual run noise.

### 4) Market score gains vs real-vig consensus and vs no-feature baseline
- **Vs real-vig market:** F1 all five features slightly negative on Brier/logloss (Brier gain -0.00021 to -0.00042; p>=0.62, q_BH>=0.63). F2 all five features **harm** on both Brier and LogLoss (Brier gain -0.00191 to -0.00243, LogLoss gain -0.00383 to -0.00488; p=0.014–0.048, family-BH q=0.065–0.096 — all 10 rows negative but just shy of BH<=0.05 after 20-test family correction).
- **Vs intercept-only baseline model:** no gain survives BH (0/20). F1 `ump_edge_gradient` Brier +0.000153 (p=0.310, q=0.849) and `ump_total_resid_recent_diff` +0.000063 (p=0.110, q=0.559) are nominally positive but null after correction. F2 `ump_total_resid_causal` Brier +0.000472 (p=0.038, q=0.380) is the only nominal positive; the rest are near zero or negative.

### 5) Outcome-only folds against causal team/park expected-total baseline
| feature | F1 2024 slope / RMSE gain | F2 2025 slope / RMSE gain | F3 2026 slope / RMSE gain |
|---|---:|---:|---:|
| ump_total_resid_market | +0.090 / -0.0040 | +0.101 / +0.0022 | +0.071 / -0.0005 |
| ump_total_resid_recent_diff | +0.183 / -0.0015 | -0.007 / -0.0008 | +0.072 / -0.0012 |
| ump_total_resid_causal | +0.087 / -0.0003 | +0.104 / +0.0021 | +0.107 / -0.0003 |
| ump_platoon_cs_bias | -0.052 / -0.0049 | -0.160 / +0.0027 | +0.144 / -0.0039 |
| ump_edge_gradient | +0.162 / -0.0002 | +0.203 / +0.0041 | +0.136 / +0.0003 |

No `outcome_baseline_slope` test survives BH (0/15; min q_BH=0.351). `ump_total_resid_causal` is positive in all three folds (0.087–0.107 runs per SD) but F1/F3 RMSE gain is slightly negative and every fold is BH-null. `ump_edge_gradient` is positive in all three folds (0.136–0.203) but F2/F3 RMSE gains are only +0.0041/+0.0003 and F1 is -0.0002; `ump_total_resid_recent_diff` flips sign in F2 and `ump_platoon_cs_bias` flips sign in F3. Effects are small: 1 SD of `ump_total_resid_causal` (0.363 runs) maps to roughly 0.03–0.04 runs in F3.

### 6) Near-miss lines and inverse side
- Overall non-push near-miss (±1 run of line): F1 218 just-over vs 253 just-under (signed balance -1.52% per game; near-any rate 20.49%; 83 pushes); F2 125 vs 155 (signed balance -1.84%; near-any rate 17.21%; 63 pushes).
- High-minus-low tercile signed near-miss difference: 0/10 survive BH. Nominal F1 `ump_platoon_cs_bias` -0.0431 (95% CI [-0.0794, -0.0044], p=0.028, q_BH=0.280) flips to +0.0117 in F2 (p=0.681). F1 high-line platoon stratum -0.0592 (p=0.044, q_BH=0.589) flips to -0.0168 in F2. No other signed near-miss test has p<0.10.
- Near-miss frequency high-minus-low: 0/10 survive BH (min q=0.503); no feature shifts games into/out of the ±1-run band.
- Line-strata signed near-miss: 0/20 survive BH; all effects are small and inconsistent across folds (e.g., F2 `ump_total_resid_market__lowline` -0.0698, p=0.112, q=0.589; F2 `ump_edge_gradient__highline` +0.0492, p=0.160, q=0.589).
- Signal/inverse ROI at real matched-line mean odds: F1 signal ROI -1.36% to -2.89% (all ns, p>=0.166); F1 inverse ROI -6.51% to -8.04% (all five nominal p<=0.006; four survive family Holm <=0.05, all five family-BH <=0.05). F2 signal ROI -3.53% to -5.76% (`ump_platoon_cs_bias` -5.76%, p=0.016, q_BH=0.053; `ump_total_resid_market` -4.55%, p=0.044, q=0.088); F2 inverse ROI -3.90% to -6.12% (`ump_total_resid_recent_diff` -6.12%, p=0.020, q=0.057; `ump_total_resid_market` -5.10%, p=0.038, q=0.084). Best-odds arms: F1 signal -1.04% to +0.53% (ns), F1 inverse -4.75% to -6.32% (4 family-BH losses); F2 signal -1.62% to -3.89% (ns), F2 inverse -2.11% to -4.38% (ns). Fading the model does not produce a positive real-vig edge.

### 7) Multiple-testing ledger
**145 formal tests** in 9 pre-defined families: `score_gain_market` 20, `score_gain_vs_basemodel` 20, `strategy_roi_real_vig` 20, `strategy_roi_real_vig_best` 20, `near_miss_zone_strata` 20, `outcome_baseline_slope` 15, `residual_slope_market` 10, `near_miss_zone` 10, `near_miss_rate` 10. All 145 rows are in `multiple_testing_ledger.csv` with effect, date-cluster CI, p, family BH q, family Holm, global BH; no skipped rows.
- Family BH<=0.05: 9 rows — all negative/harm (5 F1 inverse mean-odds ROI losses + 4 F1 inverse best-odds ROI losses).
- Family Holm<=0.05: 4 rows (F1 inverse mean-odds ROI losses for market/recent/causal/platoon). Global BH<=0.05: 0 rows. Global Holm<=0.05: 0 rows.
- No positive test and no market residual-slope or outcome-slope test survives multiplicity correction.
- Prior related studies (FBQ-FS-20261228-0809-0005, 1841-0029, 2026-12-29-1353-0077) counted 114+114+116 tests over earlier scalar/geometry features; combined cumulative formal tests across the four related runs = 489.

## Verdict and gates
- **EDGE = False.** No multi-fold OOS improvement vs real-vig SBR consensus totals; no positive real-vig ROI or inverse ROI (mean or best odds); market score worsens in F2; 2026 outcome slopes small and BH-null.
- **DEPLOYABLE_FIX = False.** No calibration or predictive gain at BH<=0.05 that is stable across folds; near-miss, line-strata and inverse-side variants do not persist.
- **F3 market coverage = False.** MLB is in offseason; no 2026 MLB total market quotes exist locally (`games_panel` consensus totals end 2025-08-16; `shadow_sim` MLB rows=0). Therefore no taker/maker ROI, EDGE or deployable claim can be made for the requested Dec-2026 F3 market panel.
- **Final:** **NO EDGE / NOT DEPLOYABLE** on available real market data; overall market-tradable hypothesis is **INCONCLUSIVE for Dec-2026 F3 only because the required 2026 MLB market panel does not exist**, with clear negative evidence in F1/F2 and small, BH-null F3 outcome-only evidence. No ROI/EDGE/maker claim is made.

## Limitations
- Umpire total-residual features are prior-only and heavily shrunk early (m=40; recent m=15 over last 30 games); 3/5/3 test games had zero prior market/causal games and use zero feature values.
- Total-residual features use prior-game closing consensus totals/outcomes, available only after those prior games; no current-game total or future data is used. 2026 market-residual features are frozen after 2025-08-16 because no 2026 MLB market totals exist locally.
- SBR panel has 2025 only through 2025-08-16; 2026 has no local SBR/Kalshi MLB totals. 2026 Statcast calls include the ABS challenge era; no pre-challenge ABS calls are available locally.
- Normal approximation to integer run totals has mean-vs-median skew; it overpredicts over probability (documented ECE). This weakens model calibration but not the feature-slope/ROI conclusion.
- Book odds differ from consensus line on ~20% of books; ROI restricted to books whose total equals the consensus line (coverage reported per n).
- Zone-geometry features use public pregame umpire assignments from schedule `hp_ump_id`; no catcher/pitcher interaction or ABS-challenge modeling was tested.

## Artifacts
- Report (standard): `research/freebuff_runs/FBQ-FS-20261229-1856-0149_umpire_zone_and_totals.md`
- Report (claim path): `research/freebuff_runs/fbqfs2026122918560149_umpire_zone_and_totals_report.md`
- Script: `research/freebuff_runs/fbq_fs_20261229_1856_0149_umpire_zone_and_totals.py`
- Results JSON: `research/freebuff_runs/fbq_fs_20261229_1856_0149_work/results.json`
- Multiple-testing ledger: `research/freebuff_runs/fbq_fs_20261229_1856_0149_work/multiple_testing_ledger.csv`
- No raw per-game prediction CSV/parquet dumps were written or retained; only compact JSON, CSV ledger, Markdown report and script remain (staged input copies and sandbox dirs removed).
