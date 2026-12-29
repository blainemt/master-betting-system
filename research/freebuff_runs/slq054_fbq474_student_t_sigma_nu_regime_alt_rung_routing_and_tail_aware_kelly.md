# SLQ-054: FBQ-474 Student-t (mu, sigma, nu_df) regime routing and tail-aware Kelly vs flat staking

**Status:** research only. No bets, no orders, no git operations, no secrets. All numbers below come from `slq054_work/stage2_results.json`. Generated 2026-12-24.

## Verdict

**NO DEPLOYABLE EDGE. Regime routing and tail-discounted Kelly do not produce a positive, multiplicity-surviving edge. Compounding gains on real asks (B0>=$100) are concentrated in one date and do not survive BH/Holm correction (uncorrected paired p=0.018 at B0=$250).**

Confidence: high that no multiplicity-surviving edge exists here (0 of 82 tests pass BH or Holm at 0.05). Moderate that FBQ-474's NBA main-line head is worse than B1. Low on the size of any compounding gain.

## Counterargument tested first

Claim: better F1/F2 Brier (FBQ-474 DEPLOYABLE FIX) does not imply net-of-fee ROI on real Kalshi asks, and OOS sigma/nu may be too unstable for 2D routing to beat market-anchored baselines.

**Result: supported.**

- Historical NBA main-line head vs B1 (8 fold-stat cells): model Brier is worse in point estimate in all 8; 5 are significantly worse by game-clustered 95% CI and 0 are significantly better.
- F3 Brier vs Kalshi mid: model minus mid = -0.0000003 (CI -0.000430, +0.000374), i.e. no information beyond the mid.
- Model vs YES ask: -0.000142 (CI -0.000615, +0.000290). Non-significant. The YES ask includes vig, so it is not the right benchmark.
- F3 flat ROI, all 6105 positive-EV real-ask legs: **-2.17%** (game CI -3.79%, -0.69%; p(ROI<=0)=0.996).
- Historical NBA YES-side real-vig flat ROI: F1 -13.88% (n=1304), F2 -13.30% (n=947).

## Scope, deviations, and what was reproduced

- **Reproduction:** FBQ-474 `DistGBDT` three-head (mu, log sigma, nu) and its F3 and historical builders were imported read-only. The F3 pipeline reproduces published frozen n=24,985 exactly on the original training pool (Brier 0.12710512). Historical NBA sigma and df medians match FBQ-474 to 4 decimals.
- **Amended pool (hard rule):** Nov 28-29 rows were removed from every training pool and scoring set. That excluded 797 NBA rows across all seasons and 364 NCAAB training games. F3 Brier then moved to 0.12710431.
- **Not done:** 2-leg H29 combo arm; blind_recompute; historical rung-grid gate. See limitations in the JSON.

## 2D (sigma, nu_df) regime x architecture matrix, F3 real Kalshi asks

Cells use training-period terciles per stat group. `sigL/H` = low/high sigma; `dfL/H` = low/high nu (fat tail = dfL). Thin-tail-low-sigma = `sigL_dfH`. Fat-tail-high-sigma = `sigH_dfL`. Taker fee exact ceil(0.07). Game-clustered CI, B=2000.

| arm | n | games | dates | ROI | game CI 95% | p(ROI<=0) | gate |
|---|---|---|---|---|---|---|---|
| F3 / cell=sigH_dfH / ALL | 204 | 67 | 15 | -2.16% | [-14.67%, +10.05%] | 0.645 | ok |
| F3 / cell=sigH_dfH / YES | 49 | 29 | 12 | -2.03% | [-23.76%, +15.86%] | 0.538 | TOO SHORT |
| F3 / cell=sigH_dfH / NO | 155 | 54 | 15 | -2.20% | [-17.81%, +13.07%] | 0.600 | ok |
| F3 / cell=sigH_dfL / ALL | 2175 | 256 | 17 | -2.62% | [-5.15%, -0.17%] | 0.980 | ok |
| F3 / cell=sigH_dfL / YES | 932 | 169 | 17 | -0.92% | [-4.42%, +3.00%] | 0.662 | ok |
| F3 / cell=sigH_dfL / NO | 1243 | 232 | 17 | -3.80% | [-7.40%, -0.07%] | 0.978 | ok |
| F3 / cell=sigH_dfM / ALL | 489 | 200 | 17 | -0.06% | [-7.03%, +6.49%] | 0.504 | ok |
| F3 / cell=sigH_dfM / YES | 165 | 91 | 17 | +0.63% | [-12.92%, +13.59%] | 0.449 | ok |
| F3 / cell=sigH_dfM / NO | 324 | 156 | 17 | -0.33% | [-8.24%, +7.70%] | 0.530 | ok |
| F3 / cell=sigL_dfH / ALL | 987 | 198 | 17 | +1.05% | [-2.38%, +4.32%] | 0.265 | ok |
| F3 / cell=sigL_dfH / YES | 298 | 123 | 17 | +2.17% | [-6.61%, +11.19%] | 0.335 | ok |
| F3 / cell=sigL_dfH / NO | 689 | 179 | 17 | +0.74% | [-2.72%, +4.42%] | 0.344 | ok |
| F3 / cell=sigL_dfL / ALL | 90 | 52 | 17 | +4.55% | [-8.19%, +15.53%] | 0.227 | ok |
| F3 / cell=sigL_dfL / YES | 25 | 22 | 13 | +12.04% | [-17.85%, +42.97%] | 0.228 | TOO SHORT |
| F3 / cell=sigL_dfL / NO | 65 | 36 | 14 | +2.35% | [-10.34%, +13.51%] | 0.330 | ok |
| F3 / cell=sigL_dfM / ALL | 280 | 113 | 17 | -8.50% | [-15.77%, -1.91%] | 0.994 | ok |
| F3 / cell=sigL_dfM / YES | 76 | 56 | 16 | -16.45% | [-34.80%, +1.50%] | 0.965 | ok |
| F3 / cell=sigL_dfM / NO | 204 | 96 | 16 | -6.36% | [-14.37%, +1.45%] | 0.945 | ok |
| F3 / cell=sigM_dfH / ALL | 444 | 170 | 17 | -4.48% | [-9.94%, +0.42%] | 0.961 | ok |
| F3 / cell=sigM_dfH / YES | 169 | 102 | 17 | -8.37% | [-20.03%, +3.69%] | 0.916 | ok |
| F3 / cell=sigM_dfH / NO | 275 | 134 | 17 | -2.52% | [-8.22%, +2.99%] | 0.803 | ok |
| F3 / cell=sigM_dfL / ALL | 306 | 127 | 17 | -4.71% | [-12.79%, +3.69%] | 0.868 | ok |
| F3 / cell=sigM_dfL / YES | 107 | 66 | 17 | -3.34% | [-20.12%, +12.34%] | 0.650 | ok |
| F3 / cell=sigM_dfL / NO | 199 | 107 | 16 | -5.20% | [-14.99%, +4.38%] | 0.850 | ok |
| F3 / cell=sigM_dfM / ALL | 1130 | 188 | 17 | -2.21% | [-5.92%, +1.28%] | 0.883 | ok |
| F3 / cell=sigM_dfM / YES | 537 | 127 | 17 | -0.11% | [-7.51%, +6.80%] | 0.518 | ok |
| F3 / cell=sigM_dfM / NO | 593 | 170 | 17 | -3.35% | [-7.66%, +0.70%] | 0.946 | ok |
| F3 / UNCONDITIONED_flat_all_pos_ev | 6105 | 664 | 17 | -2.17% | [-3.79%, -0.69%] | 0.996 | ok |
| F3 / sport=NBA / ALL | 4194 | 104 | 16 | -2.14% | [-3.78%, -0.53%] | 0.999 | ok |
| F3 / sport=NCAAB / ALL | 1911 | 560 | 17 | -2.25% | [-6.24%, +1.88%] | 0.857 | ok |
| F3 / ROUTE_thin_lowsig_p>=0.70 | 769 | 176 | 17 | +0.66% | [-2.42%, +3.78%] | 0.333 | ok |
| F3 / ROUTE_fat_highsig_YES_ask[0.10,0.35] | 115 | 86 | 17 | -23.76% | [-52.92%, +6.34%] | 0.939 | ok |
| F3 / ROUTE_fat_highsig_NO (veto test) | 1243 | 232 | 17 | -3.80% | [-7.30%, -0.13%] | 0.979 | ok |
| F3 / ROUTE_fat_highsig_ALL (no veto) | 2175 | 256 | 17 | -2.62% | [-5.23%, -0.02%] | 0.977 | ok |

## Historical NBA F1/F2 (real-vig consensus YES asks, main line)

| arm | n | games | dates | ROI | game CI 95% | p(ROI<=0) | gate |
|---|---|---|---|---|---|---|---|
| HIST_F1 / cell=sigH_dfL / YES | 42 | 39 | 34 | -30.25% | [-57.94%, -2.14%] | 0.983 | ok |
| HIST_F1 / cell=sigL_dfH / YES | 718 | 343 | 149 | -11.93% | [-17.81%, -6.21%] | 1.000 | ok |
| HIST_F1 / cell=sigL_dfL / YES | 214 | 168 | 108 | -12.53% | [-23.52%, -0.92%] | 0.982 | ok |
| HIST_F1 / cell=sigL_dfM / YES | 265 | 191 | 122 | -18.94% | [-28.35%, -9.14%] | 1.000 | ok |
| HIST_F1 / cell=sigM_dfM / YES | 36 | 36 | 33 | -11.70% | [-37.99%, +14.44%] | 0.806 | ok |
| HIST_F1 / UNCONDITIONED_flat_YES_pos_ev | 1304 | 412 | 157 | -13.88% | [-18.41%, -9.02%] | 1.000 | ok |
| HIST_F2 / cell=sigL_dfH / YES | 532 | 284 | 136 | -10.94% | [-17.29%, -4.65%] | 1.000 | ok |
| HIST_F2 / cell=sigL_dfL / YES | 159 | 133 | 95 | -24.39% | [-38.96%, -10.22%] | 1.000 | ok |
| HIST_F2 / cell=sigL_dfM / YES | 254 | 188 | 123 | -13.64% | [-24.81%, -2.25%] | 0.990 | ok |
| HIST_F2 / UNCONDITIONED_flat_YES_pos_ev | 947 | 360 | 153 | -13.30% | [-18.15%, -8.23%] | 1.000 | ok |

Historical NBA head vs B1 (Brier, model minus B1; positive = model worse):

| fold | stat | n | dBrier model-B1 | CI game | dBrier model-fair |
|---|---|---|---|---|---|
| F1 | ast | 6241 | +0.00115 | [+0.00038, +0.00192] | +0.00115 |
| F1 | pts | 6499 | +0.00045 | [-0.00003, +0.00093] | +0.00045 |
| F1 | reb | 6405 | +0.00021 | [-0.00040, +0.00081] | +0.00021 |
| F1 | tpm | 5871 | +0.00213 | [+0.00122, +0.00303] | +0.00213 |
| F2 | ast | 5638 | +0.00141 | [+0.00059, +0.00228] | +0.00141 |
| F2 | pts | 6286 | +0.00067 | [+0.00025, +0.00106] | +0.00067 |
| F2 | reb | 6140 | +0.00009 | [-0.00048, +0.00060] | +0.00009 |
| F2 | tpm | 5484 | +0.00301 | [+0.00210, +0.00402] | +0.00301 |

Calibration by probability bucket on F3 candidates (taker, real asks). Low-p bets lose heavily:

| p_model bucket | n | dates | mean p | hit rate | mean cost | ROI |
|---|---|---|---|---|---|---|
| [0.0,0.5) | 1263 | 17 | 0.201 | 0.150 | 0.191 | -21.39% |
| [0.5,0.8) | 1337 | 17 | 0.726 | 0.708 | 0.711 | -0.48% |
| [0.8,0.95) | 3031 | 17 | 0.881 | 0.854 | 0.867 | -1.50% |
| [0.95,0.99) | 441 | 17 | 0.967 | 0.946 | 0.946 | -0.01% |
| [0.99,1.0) | 33 | 13 | 0.994 | 0.970 | 0.871 | +11.30% |

## Shootout: discrete $1-unit compounding, paired circular block bootstrap (B=2000, block 5 ET dates)

S0 = flat $1 on FBQ-474 positive-EV legs (top-EV first, count capped at floor(0.25 B)). S1 = 0.25x fractional Kelly. S2 = S1 x tail discount clip((df-2)/df, 0.1, 1). S3 = S2 x scale discount clip(sig_ref/sig, 0.5, 1) with fat-tail NO veto. Whole-dollar stakes; daily exposure cap 0.25 of start-of-day bankroll. Median and 95% bootstrap interval of terminal bankroll. `dlog` = paired mean log-wealth difference vs S0 (CI).

### REAL_ASK_edge0

| B0 | S0 median [CI] | S1 median [CI] | S2 median [CI] | S3 median [CI] |
|---|---|---|---|---|
| B0=10 | 18.5 [3.6, 97.2] | 10.0 [10.0, 10.0] (bets 0) | 10.0 [10.0, 10.0] (bets 0) | 10.0 [10.0, 10.0] (bets 0) |
| B0=25 | 42.9 [15.0, 135.3] | 25.0 [25.0, 25.0] (bets 0) | 25.0 [25.0, 25.0] (bets 0) | 25.1 [25.0, 25.2] (bets 1) |
| B0=50 | 67.6 [28.1, 165.5] | 48.5 [45.1, 50.3] (bets 9) | 48.5 [45.1, 50.4] (bets 9) | 50.0 [46.4, 52.3] (bets 27) |
| B0=100 | 101.1 [50.4, 220.4] | 133.7 [91.7, 217.4] (bets 115) | 133.6 [91.7, 217.4] (bets 115) | 107.3 [88.3, 138.2] (bets 130) |
| B0=250 | 228.0 [129.4, 380.1] | 317.0 [231.3, 516.8] (bets 608) | 317.1 [231.3, 516.5] (bets 608) | 264.2 [227.8, 344.0] (bets 611) |

| B0 | S1 dlog vs S0 [CI] | S2 dlog vs S0 [CI] | S3 dlog vs S0 [CI] | P(S1 not better) | P(S3 not better) |
|---|---|---|---|---|---|
| B0=10 | -0.540 [-2.274, +1.013] | -0.540 [-2.274, +1.013] | -0.540 [-2.274, +1.013] | 0.699 | 0.699 |
| B0=25 | -0.485 [-1.689, +0.512] | -0.485 [-1.689, +0.512] | -0.482 [-1.689, +0.515] | 0.691 | 0.690 |
| B0=50 | -0.248 [-1.207, +0.537] | -0.247 [-1.207, +0.537] | -0.218 [-1.188, +0.570] | 0.680 | 0.680 |
| B0=100 | +0.288 [-0.055, +0.619] | +0.287 [-0.055, +0.618] | +0.093 [-0.486, +0.625] | 0.051 | 0.408 |
| B0=250 | +0.331 [+0.041, +0.616] | +0.331 [+0.041, +0.616] | +0.174 [-0.201, +0.586] | 0.018 | 0.199 |

### SYNTHETIC_+3pp_edge_stress

| B0 | S0 median [CI] | S1 median [CI] | S2 median [CI] | S3 median [CI] |
|---|---|---|---|---|
| B0=10 | 104.8 [30.1, 237.9] | 10.0 [10.0, 10.0] (bets 0) | 10.0 [10.0, 10.0] (bets 0) | 10.0 [10.0, 10.0] (bets 0) |
| B0=25 | 156.4 [51.7, 305.8] | 25.0 [25.0, 25.0] (bets 0) | 25.0 [25.0, 25.0] (bets 0) | 25.1 [25.0, 25.2] (bets 1) |
| B0=50 | 198.7 [79.6, 345.4] | 50.7 [50.1, 51.6] (bets 9) | 50.7 [50.1, 51.6] (bets 9) | 51.0 [49.6, 52.3] (bets 28) |
| B0=100 | 284.1 [179.7, 419.6] | 159.5 [105.1, 247.3] (bets 140) | 159.6 [105.1, 247.2] (bets 141) | 132.2 [111.4, 166.0] (bets 162) |
| B0=250 | 481.5 [335.7, 652.6] | 414.9 [300.5, 703.0] (bets 739) | 415.3 [300.2, 703.5] (bets 739) | 369.6 [301.6, 476.9] (bets 713) |

| B0 | S1 dlog vs S0 [CI] | S2 dlog vs S0 [CI] | S3 dlog vs S0 [CI] | P(S1 not better) | P(S3 not better) |
|---|---|---|---|---|---|
| B0=10 | -2.280 [-3.169, -1.101] | -2.280 [-3.169, -1.101] | -2.280 [-3.169, -1.101] | 1.000 | 1.000 |
| B0=25 | -1.771 [-2.504, -0.727] | -1.771 [-2.504, -0.727] | -1.768 [-2.504, -0.717] | 1.000 | 1.000 |
| B0=50 | -1.335 [-1.928, -0.435] | -1.335 [-1.928, -0.435] | -1.329 [-1.917, -0.463] | 1.000 | 1.000 |
| B0=100 | -0.589 [-0.951, -0.268] | -0.588 [-0.951, -0.267] | -0.751 [-1.078, -0.409] | 1.000 | 1.000 |
| B0=250 | -0.118 [-0.455, +0.201] | -0.118 [-0.455, +0.201] | -0.253 [-0.539, +0.001] | 0.764 | 0.974 |

**Concentration check.** S1 at B0=$100 on the realized identity date order ends at $134.74. Net PnL is $+34.74. Date 2026-12-22 alone contributes $+40.17, from a few cheap longshot hits on bets with model p of 0.98 to 1.00. Those bets form the p>=0.99 bucket (n=33, 13 dates, ROI +11.30%). S0 at B0<=$25 trades only the top-2 EV candidates per date (n=34, ROI +11.61%), so its positive median is a small-subset result.

**Inert arms:** at B0 <= $25 the Kelly strategies place ~0 bets (whole-dollar rounding of fractional stakes). Their flat median equals B0 by construction; these are not zero-return strategies.

## Matched drawdown (daily exposure budget), +-0.02 target

| world | B0 | S0 median maxDD | S1 cap* / DD gap / g per day | S3 cap* / DD gap / g per day | matched? |
|---|---|---|---|---|---|
| REAL_ASK_edge0 | B0=10 | 0.297 | 0.01 / 0.297 / +0.0000 | 0.01 / 0.297 / +0.0000 | no |
| REAL_ASK_edge0 | B0=25 | 0.257 | 0.5 / 0.188 / -0.0037 | 0.5 / 0.204 / -0.0002 | no |
| REAL_ASK_edge0 | B0=50 | 0.306 | 0.5 / 0.230 / +0.0272 | 0.5 / 0.208 / +0.0084 | no |
| REAL_ASK_edge0 | B0=100 | 0.310 | 0.5 / 0.237 / +0.0199 | 0.5 / 0.211 / +0.0096 | no |
| REAL_ASK_edge0 | B0=250 | 0.240 | 0.5 / 0.115 / +0.0180 | 0.5 / 0.113 / +0.0070 | no |
| SYNTHETIC_+3pp_edge_stress | B0=10 | 0.084 | 0.01 / 0.084 / +0.0000 | 0.01 / 0.084 / +0.0000 | no |
| SYNTHETIC_+3pp_edge_stress | B0=25 | 0.051 | 0.01 / 0.051 / +0.0000 | 0.5 / 0.039 / +0.0028 | no |
| SYNTHETIC_+3pp_edge_stress | B0=50 | 0.031 | 0.35 / 0.031 / +0.0282 | 0.25 / 0.022 / +0.0012 | no |
| SYNTHETIC_+3pp_edge_stress | B0=100 | 0.027 | 0.15 / 0.022 / +0.0005 | 0.2 / 0.022 / +0.0141 | no |
| SYNTHETIC_+3pp_edge_stress | B0=250 | 0.039 | 0.1 / 0.037 / +0.0111 | 0.075 / 0.037 / +0.0058 | no |

Drawdown-matched comparison was not achieved within tolerance in any cell (real-ask Kelly cannot reach S0's 24-31% median drawdown even at a 50% exposure budget).

## Multiplicity and XRES-033 noise floor

- Full grid: 82 tests (ROI, historical Brier, growth). Exact BH and Holm: **0 pass BH<=0.05, 0 pass Holm**.
- Smallest raw p-values:
  - GROWTH / REAL_ASK_edge0 / B0=250 / S1_fracKelly_vs_S0: p=0.0180, q_BH=0.738, Holm=1.000
  - GROWTH / REAL_ASK_edge0 / B0=250 / S2_tailDisc_vs_S0: p=0.0180, q_BH=0.738, Holm=1.000
  - GROWTH / REAL_ASK_edge0 / B0=100 / S2_tailDisc_vs_S0: p=0.0505, q_BH=1.000, Holm=1.000
  - GROWTH / REAL_ASK_edge0 / B0=100 / S1_fracKelly_vs_S0: p=0.0510, q_BH=1.000, Holm=1.000
  - GROWTH / REAL_ASK_edge0 / B0=250 / S3_tail+scale+fatNOveto_vs_S0: p=0.1985, q_BH=1.000, Holm=1.000
- XRES-033: 0 of 30 variant-vs-control comparisons pass (variant - control > 2 x Delta_control). The noise floor is wide. Delta_control is the half-width of the control's 95% CI on log terminal wealth.

## Maker sensitivity (fill-conditional, FBQ-400 simulator)

No maker ROI or EDGE claim is made. These are adverse-selection diagnostics on 10 ET dates of shadow data.

| subset | policy | n | fill rate | adverse_vs_all (pp) | fill-ROI (ceil) | game CI |
|---|---|---|---|---|---|---|
| ALL_MATCHED | bid | 8818 | 0.122 | +4.19 | +0.75% | [-4.99%, +6.24%] |
| ALL_MATCHED | bid_plus_1c | 8818 | 0.251 | +1.42 | -1.16% | [-4.64%, +2.37%] |

Sign note: the simulator's field is y_fill - y_all. The directive range (-0.81 to -2.19 pp) uses the opposite reading. This is unresolved here.

## Frozen evaluator (F3 primary diagnostic)

n=24985, brier_model=0.12710431, brier_market(YES ask)=0.12724592, log_loss=0.409666, roi_post_fee(all rows, no selection)=-11.05%. This is a diagnostic on every F3 row, not the bet-selected ROI.

## Limitations

- Historical NBA F1/F2 uses YES-side real-vig consensus asks only; NO-side historical asks do not exist in fs_parlay_legs, so the NO-veto cannot be tested historically.
- Historical scoring is main-line only (delta=0). FBQ-474's 24 matched specs use a rung grid; this study does not reproduce its rung-grid gate.
- Regime cutoffs: historical folds use training-fold in-sample predictions (F1 from 2023-24 fit; F2 from 2023-25 fit). F3 cutoffs use the in-sample predictions of the 2023-26 final fit. In-sample predictions are narrower than out-of-sample, so the terciles are approximate.
- 2-leg combo arm (H29 RFQ cut, data/real_kalshi_combos.jsonl) was NOT tested in this run. Thin-tail combo claims are unsupported here.
- FBQ-474 blind_recompute was not re-run for this study (frozen_evaluator only).
- Discrete $1-unit ledger: whole-dollar stakes dropped below $1. At B0 <= $25 the Kelly arms place ~0 bets (inert), so their zero growth is not a strategy result.
- Per-date exposure cap (25% of start-of-day bankroll) binds for S0 and dominates Kelly sizing; matched-drawdown matching is not achieved within +-0.02 in any cell.
- Synthetic +3pp stress redraws outcomes Bernoulli(clip(p+0.03)); it is a sizing-geometry test, not evidence of edge.
- F3 date range covers 17 ET dates (>=15 gate met), 24,985 scored legs, 6,105 positive-EV candidates.

## Artifacts

- `slq054_work/slq054_stage1_repro.py`: FBQ-474 reproduction (read-only import of helper functions)
- `slq054_work/slq054_stage2_analysis.py`: regime matrix, ROI, shootout, multiplicity, maker, frozen
- `slq054_work/slq054_write_deliverables.py`: writer for this report and its JSON
- `slq054_work/stage1_summary.json`, `stage2_results.json`: full results (all 82 tests)
- Work-file sizes total about 6 MB, all under research/freebuff_runs/slq054_work/.
