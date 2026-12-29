# FBQ-358 — Out-of-Sample Residual Covariance Matrix & Multivariate Kelly Governance

**Verdict:** **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False); seed=3582026, B=1000, N_paths=2000, generated=2026-12-23T12:08:04.

## 0. Data audit & protocol
- Read-only inputs: deduped `fs_parlay_legs.parquet` (train covariance), `fs_parlay_forward_legs.parquet` (F3), parent stream artifacts; SQLite read-only `data/odds_hist.db?mode=ro` only inside FBQ-336 S1 rebuild; SQLite writes: False.
- Nov 28-29 excluded everywhere; leg rows after dedupe: 748514 ({'NBA': 697682, 'NHL': 10051, 'NFL': 40781}); excluded rows: 9193.
- Dedupe rule: one row per (gid, player_key, market, line); prefer side=YES when a mirrored YES/NO pair exists.
- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; F3 Dec-2026 zero-refit descriptive.
  - F1: gid overlap=0, date overlap=0, train legs=239732, test tickets=35900, test dates=189 (2024-09-05..2025-04-17), Nov28-29 test rows=0.
  - F2: gid overlap=0, date overlap=0, train legs=498792, test tickets=52543, test dates=186 (2025-09-05..2026-04-16), Nov28-29 test rows=0.

## 1. Verified multi-sport edge streams (reconstructed, parent configs)

| Fold | Stream | n | dates | gids | mean price | mean p | hit | ROI taker [gid CI] | p gid | ROI maker |
|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|
| F1 | S1 | 751 | 47 | 168 | 0.5701 | 0.6148 | 0.6458 | +0.0944 [+0.0109, +0.1735] | 0.028 | +0.1133 |
| F1 | S2 | 16852 | 161 | 434 | 0.7133 | 0.7437 | 0.7520 | +0.0284 [+0.0128, +0.0458] | 0.001 | +0.0397 |
| F1 | S3 | 18107 | 160 | 434 | 0.1882 | 0.2552 | 0.2476 | +0.2206 [+0.1739, +0.2694] | 0.001 | +0.2493 |
| F1 | S4 | 190 | 95 | 95 | 0.1582 | 0.1863 | 0.2053 | +0.1965 [-0.0929, +0.5231] | 0.2 | +0.2201 |
| F2 | S1 | 689 | 41 | 153 | 0.5503 | 0.6212 | 0.6618 | +0.1605 [+0.0565, +0.2610] | 0.002 | +0.1812 |
| F2 | S2 | 35542 | 162 | 432 | 0.7524 | 0.7779 | 0.7860 | +0.0220 [+0.0133, +0.0314] | 0.001 | +0.0310 |
| F2 | S3 | 16130 | 159 | 427 | 0.1864 | 0.2500 | 0.2511 | +0.2495 [+0.1973, +0.2991] | 0.001 | +0.2786 |
| F2 | S4 | 182 | 91 | 91 | 0.1658 | 0.2057 | 0.2637 | +0.4691 [+0.1236, +0.8277] | 0.002 | +0.4999 |

- S1 = FBQ-311/313 NFL <1h conformal stream (gap_q90_replace_3.95c); S2 = FBQ-316 M2 monotonic-LGBM + Temperature NBA/NHL (markup=0.00); S3 = FBQ-308 shooting-coupled same-player NO clusters (H=0.7705); S4 = FBQ-320 line0.5_K3_all NHL same-team Points-NO stacks (H=0.9660).

## 2. OOS residual covariance blocks (e = hit - fair), fit strictly on train folds

ANOVA pair correlations: same-game (within gid), same-sport cross-game (same date/sport, different gid), cross-sport (same date, different sport), and within-sport combined (same date/sport, including same-game; reproduces FBQ-333 per-sport within-sport values). Shrinkage = empirical-Bayes / Ledoit-Wolf-style toward zero using train date-clustered bootstrap SE: lambda = se^2/(rho^2+se^2), rho_shrunk = (1-lambda)*rho. 95% CIs: B=1000 date-clustered and gid-clustered bootstrap.

| Fold | Block | Point | Date 95% CI | Gid 95% CI | LW lambda (date) | Shrunk (date) | p_date | p_gid |
|---|---|---:|---|---|---:|---:|---:|---:|
| F1 | same_game | +0.00332 | [+0.0033, +0.0055] | [+0.0034, +0.0054] | 0.027 | +0.00323 | 0.001 | 0.001 |
| F1 | same_sport | +0.00077 | [-0.0000, +0.0018] | [-0.0001, +0.0016] | 0.269 | +0.00056 | 0.062 | 0.08 |
| F1 | same_sport_NBA | +0.00077 | [+0.0000, +0.0017] | [-0.0001, +0.0016] | 0.247 | +0.00058 | 0.046 | 0.08 |
| F1 | same_sport_NHL | -0.01319 | [-0.0282, +0.0028] | [-0.0283, +0.0028] | 0.466 | -0.00705 | 0.5469 | 0.6928 |
| F1 | same_sport_NFL | +0.00152 | [-0.0050, +0.0154] | [-0.0056, +0.0107] | 0.921 | +0.00012 | 0.974 | 0.766 |
| F1 | within_sport | +0.00157 | [+0.0012, +0.0029] | [+0.0018, +0.0032] | 0.066 | +0.00147 | 0.001 | 0.001 |
| F1 | within_sport_NBA | +0.00150 | [+0.0011, +0.0027] | [+0.0016, +0.0031] | 0.068 | +0.00140 | 0.001 | 0.001 |
| F1 | within_sport_NHL | +0.02356 | [+0.0174, +0.0603] | [+0.0181, +0.0590] | 0.174 | +0.01947 | 0.001 | 0.001 |
| F1 | within_sport_NFL | +0.00567 | [+0.0008, +0.0204] | [+0.0044, +0.0199] | 0.429 | +0.00323 | 0.002 | 0.001 |
| F1 | cross_sport | +0.00096 | [-0.0029, +0.0045] | [-0.0022, +0.0047] | 0.802 | +0.00019 | 0.636 | 0.558 |
| F1 | same_sport_minus_cross | -0.00019 | [-0.0037, +0.0037] | [-0.0039, +0.0032] | NA | NA | 0.892 | 0.918 |
| F1 | within_sport_minus_cross | +0.00061 | [-0.0026, +0.0048] | [-0.0021, +0.0048] | NA | NA | 0.59 | 0.384 |
| F2 | same_game | +0.00346 | [+0.0037, +0.0051] | [+0.0037, +0.0051] | 0.012 | +0.00342 | 0.001 | 0.001 |
| F2 | same_sport | +0.00068 | [+0.0001, +0.0014] | [+0.0001, +0.0013] | 0.183 | +0.00055 | 0.008 | 0.016 |
| F2 | same_sport_NBA | +0.00061 | [+0.0000, +0.0013] | [+0.0000, +0.0012] | 0.216 | +0.00048 | 0.03 | 0.04 |
| F2 | same_sport_NHL | -0.01271 | [-0.0271, +0.0026] | [-0.0272, +0.0027] | 0.471 | -0.00672 | 0.5496 | 0.7336 |
| F2 | same_sport_NFL | +0.00335 | [-0.0023, +0.0128] | [-0.0019, +0.0100] | 0.573 | +0.00143 | 0.42 | 0.286 |
| F2 | within_sport | +0.00155 | [+0.0013, +0.0025] | [+0.0020, +0.0030] | 0.032 | +0.00150 | 0.001 | 0.001 |
| F2 | within_sport_NBA | +0.00144 | [+0.0012, +0.0023] | [+0.0018, +0.0028] | 0.035 | +0.00139 | 0.001 | 0.001 |
| F2 | within_sport_NHL | +0.02408 | [+0.0230, +0.0539] | [+0.0244, +0.0561] | 0.094 | +0.02181 | 0.001 | 0.001 |
| F2 | within_sport_NFL | +0.00740 | [+0.0029, +0.0179] | [+0.0071, +0.0188] | 0.212 | +0.00584 | 0.001 | 0.001 |
| F2 | cross_sport | +0.00120 | [-0.0010, +0.0037] | [-0.0010, +0.0033] | 0.497 | +0.00060 | 0.274 | 0.31 |
| F2 | same_sport_minus_cross | -0.00052 | [-0.0029, +0.0019] | [-0.0027, +0.0017] | NA | NA | 0.614 | 0.666 |
| F2 | within_sport_minus_cross | +0.00036 | [-0.0017, +0.0030] | [-0.0009, +0.0035] | NA | NA | 0.568 | 0.258 |

F3 Dec-2026 zero-refit forward sanity: status=ok.
- n_rows=7982, dates=27, sports={'NBA': 7168, 'NHL': 814}, range=['2026-10-28', '2026-12-16']; F3 uses Dec-2026 forward legs (NBA/NHL only; no NFL); descriptive residual-correlation sanity, no model refit.
  - same_game: +0.00005, date 95% CI [+0.0009, +0.0107], p_date=0.014
  - same_sport: +0.00136, date 95% CI [-0.0016, +0.0059], p_date=0.446
  - cross_sport: -0.00006, date 95% CI [-0.0025, +0.0054], p_date=0.7467

## 3. Sizing methods and paired date-block path results

Methods: A naive independent fractional Kelly (diagonal Sigma); B sport-cap heuristic Kelly (per-sport cap 0.05, total cap 0.15); C correlation-adjusted Multivariate Kelly f*=0.25*Sigma^-1*mu with long-only projection and $1 integer contract rounding. N=2000 paired date-block paths (block=5), horizon=full test-season active-date distribution, B0=[10.0, 50.0, 100.0, 500.0], taker fee primary, maker stress secondary.

### F1 (D=189 active dates, sizing fraction means: A=0.0616, B=0.0529, C=0.0614)

| B0 | Fee | Method | mean log-growth/day | maxDD p95 | P(ruin) | mean Sharpe | median terminal $ |
|---:|---|---|---:|---:|---:|---:|---:|
| 10.0 | taker | A | +0.00274 | 0.9883 | 0.0610 | +1.152 | 22.82 |
| 10.0 | taker | B | +0.00148 | 0.9916 | 0.0620 | +0.884 | 17.75 |
| 10.0 | taker | C | +0.00274 | 0.9883 | 0.0610 | +1.153 | 22.86 |
| 50.0 | taker | A | +0.00468 | 0.5902 | 0.0000 | +1.387 | 120.66 |
| 50.0 | taker | B | +0.00295 | 0.5509 | 0.0000 | +1.045 | 85.73 |
| 50.0 | taker | C | +0.00467 | 0.5889 | 0.0000 | +1.386 | 120.73 |
| 100.0 | taker | A | +0.00482 | 0.6078 | 0.0000 | +1.387 | 250.19 |
| 100.0 | taker | B | +0.00312 | 0.5692 | 0.0000 | +1.064 | 177.86 |
| 100.0 | taker | C | +0.00481 | 0.6076 | 0.0000 | +1.386 | 249.42 |
| 500.0 | taker | A | +0.00490 | 0.6224 | 0.0000 | +1.380 | 1277.76 |
| 500.0 | taker | B | +0.00321 | 0.5837 | 0.0000 | +1.065 | 914.18 |
| 500.0 | taker | C | +0.00489 | 0.6225 | 0.0000 | +1.379 | 1273.80 |
| 10.0 | maker | A | +0.00547 | 0.7886 | 0.0290 | +1.657 | 32.49 |
| 10.0 | maker | B | +0.00359 | 0.7886 | 0.0295 | +1.360 | 22.56 |
| 10.0 | maker | C | +0.00547 | 0.7886 | 0.0290 | +1.659 | 32.49 |
| 50.0 | maker | A | +0.00642 | 0.5892 | 0.0000 | +1.723 | 168.21 |
| 50.0 | maker | B | +0.00398 | 0.5095 | 0.0000 | +1.420 | 103.44 |
| 50.0 | maker | C | +0.00641 | 0.5917 | 0.0000 | +1.721 | 168.56 |
| 100.0 | maker | A | +0.00657 | 0.6044 | 0.0000 | +1.721 | 346.48 |
| 100.0 | maker | B | +0.00419 | 0.5301 | 0.0000 | +1.438 | 217.89 |
| 100.0 | maker | C | +0.00656 | 0.6043 | 0.0000 | +1.720 | 345.92 |
| 500.0 | maker | A | +0.00668 | 0.6177 | 0.0000 | +1.717 | 1775.28 |
| 500.0 | maker | B | +0.00433 | 0.5464 | 0.0000 | +1.444 | 1128.84 |
| 500.0 | maker | C | +0.00667 | 0.6171 | 0.0000 | +1.716 | 1771.90 |

Paired differences (taker primary; negative maxDD/ruin diff = improvement):

| B0 | Comparison | Metric | Diff | 95% CI | p |
|---:|---|---|---:|---|---:|
| 10.0 | C_minus_A | growth_rate | -0.00000 | [-0.0000, +0.0000] | 0.962 |
| 10.0 | C_minus_A | sharpe | +0.00100 | [-0.0001, +0.0021] | 0.074 |
| 10.0 | C_minus_A | max_drawdown | -0.00009 | [-0.0003, +0.0001] | 0.266 |
| 10.0 | C_minus_A | ruin | +0.00000 | [+0.0000, +0.0000] | 1 |
| 10.0 | C_minus_B | growth_rate | +0.00126 | [+0.0012, +0.0014] | 0.001 |
| 10.0 | C_minus_B | sharpe | +0.26867 | [+0.2541, +0.2830] | 0.001 |
| 10.0 | C_minus_B | max_drawdown | -0.00203 | [-0.0039, -0.0003] | 0.036 |
| 10.0 | C_minus_B | ruin | -0.00100 | [-0.0040, +0.0015] | 0.568 |
| 50.0 | C_minus_A | growth_rate | -0.00001 | [-0.0000, +0.0000] | 0.052 |
| 50.0 | C_minus_A | sharpe | -0.00046 | [-0.0022, +0.0013] | 0.65 |
| 50.0 | C_minus_A | max_drawdown | -0.00018 | [-0.0004, +0.0001] | 0.214 |
| 50.0 | C_minus_A | ruin | +0.00000 | [+0.0000, +0.0000] | 1 |
| 50.0 | C_minus_B | growth_rate | +0.00173 | [+0.0017, +0.0018] | 0.001 |
| 50.0 | C_minus_B | sharpe | +0.34129 | [+0.3316, +0.3507] | 0.001 |
| 50.0 | C_minus_B | max_drawdown | +0.03206 | [+0.0306, +0.0334] | 0.001 |
| 50.0 | C_minus_B | ruin | +0.00000 | [+0.0000, +0.0000] | 1 |
| 100.0 | C_minus_A | growth_rate | -0.00001 | [-0.0000, -0.0000] | 0.001 |
| 100.0 | C_minus_A | sharpe | -0.00160 | [-0.0025, -0.0006] | 0.001 |
| 100.0 | C_minus_A | max_drawdown | -0.00000 | [-0.0002, +0.0002] | 0.962 |
| 100.0 | C_minus_A | ruin | +0.00000 | [+0.0000, +0.0000] | 1 |
| 100.0 | C_minus_B | growth_rate | +0.00169 | [+0.0017, +0.0017] | 0.001 |
| 100.0 | C_minus_B | sharpe | +0.32186 | [+0.3133, +0.3310] | 0.001 |
| 100.0 | C_minus_B | max_drawdown | +0.03103 | [+0.0298, +0.0324] | 0.001 |
| 100.0 | C_minus_B | ruin | +0.00000 | [+0.0000, +0.0000] | 1 |
| 500.0 | C_minus_A | growth_rate | -0.00001 | [-0.0000, -0.0000] | 0.001 |
| 500.0 | C_minus_A | sharpe | -0.00107 | [-0.0014, -0.0007] | 0.001 |
| 500.0 | C_minus_A | max_drawdown | -0.00006 | [-0.0001, -0.0000] | 0.02 |
| 500.0 | C_minus_A | ruin | +0.00000 | [+0.0000, +0.0000] | 1 |
| 500.0 | C_minus_B | growth_rate | +0.00168 | [+0.0016, +0.0017] | 0.001 |
| 500.0 | C_minus_B | sharpe | +0.31448 | [+0.3063, +0.3224] | 0.001 |
| 500.0 | C_minus_B | max_drawdown | +0.02898 | [+0.0277, +0.0302] | 0.001 |
| 500.0 | C_minus_B | ruin | +0.00000 | [+0.0000, +0.0000] | 1 |

### F2 (D=186 active dates, sizing fraction means: A=0.1166, B=0.0553, C=0.0830)

| B0 | Fee | Method | mean log-growth/day | maxDD p95 | P(ruin) | mean Sharpe | median terminal $ |
|---:|---|---|---:|---:|---:|---:|---:|
| 10.0 | taker | A | +0.02641 | 0.3502 | 0.0000 | +6.116 | 1309.43 |
| 10.0 | taker | B | +0.01456 | 0.3235 | 0.0000 | +5.447 | 148.87 |
| 10.0 | taker | C | +0.02639 | 0.3503 | 0.0000 | +6.113 | 1297.60 |
| 50.0 | taker | A | +0.02696 | 0.3645 | 0.0000 | +6.094 | 7323.58 |
| 50.0 | taker | B | +0.01469 | 0.3286 | 0.0000 | +5.401 | 758.29 |
| 50.0 | taker | C | +0.02693 | 0.3650 | 0.0000 | +6.091 | 7260.44 |
| 100.0 | taker | A | +0.02723 | 0.3685 | 0.0000 | +6.117 | 15427.84 |
| 100.0 | taker | B | +0.01518 | 0.3297 | 0.0000 | +5.465 | 1665.35 |
| 100.0 | taker | C | +0.02720 | 0.3673 | 0.0000 | +6.113 | 15352.49 |
| 500.0 | taker | A | +0.02744 | 0.3722 | 0.0000 | +6.132 | 80085.42 |
| 500.0 | taker | B | +0.01553 | 0.3351 | 0.0000 | +5.504 | 8888.14 |
| 500.0 | taker | C | +0.02741 | 0.3721 | 0.0000 | +6.128 | 79554.30 |
| 10.0 | maker | A | +0.03027 | 0.3557 | 0.0000 | +6.540 | 2704.34 |
| 10.0 | maker | B | +0.01581 | 0.2962 | 0.0000 | +5.958 | 188.40 |
| 10.0 | maker | C | +0.03024 | 0.3561 | 0.0000 | +6.537 | 2670.68 |
| 50.0 | maker | A | +0.03103 | 0.3635 | 0.0000 | +6.532 | 15611.10 |
| 50.0 | maker | B | +0.01610 | 0.2947 | 0.0000 | +5.920 | 986.09 |
| 50.0 | maker | C | +0.03099 | 0.3631 | 0.0000 | +6.527 | 15470.38 |
| 100.0 | maker | A | +0.03127 | 0.3657 | 0.0000 | +6.547 | 32330.21 |
| 100.0 | maker | B | +0.01658 | 0.2990 | 0.0000 | +5.969 | 2157.76 |
| 100.0 | maker | C | +0.03123 | 0.3661 | 0.0000 | +6.544 | 32016.79 |
| 500.0 | maker | A | +0.03146 | 0.3680 | 0.0000 | +6.557 | 167300.70 |
| 500.0 | maker | B | +0.01691 | 0.3025 | 0.0000 | +5.993 | 11469.80 |
| 500.0 | maker | C | +0.03142 | 0.3680 | 0.0000 | +6.554 | 166150.07 |

Paired differences (taker primary; negative maxDD/ruin diff = improvement):

| B0 | Comparison | Metric | Diff | 95% CI | p |
|---:|---|---|---:|---|---:|
| 10.0 | C_minus_A | growth_rate | -0.00003 | [-0.0000, -0.0000] | 0.001 |
| 10.0 | C_minus_A | sharpe | -0.00276 | [-0.0037, -0.0019] | 0.001 |
| 10.0 | C_minus_A | max_drawdown | -0.00007 | [-0.0002, +0.0000] | 0.186 |
| 10.0 | C_minus_A | ruin | +0.00000 | [+0.0000, +0.0000] | 1 |
| 10.0 | C_minus_B | growth_rate | +0.01183 | [+0.0117, +0.0120] | 0.001 |
| 10.0 | C_minus_B | sharpe | +0.66671 | [+0.6457, +0.6889] | 0.001 |
| 10.0 | C_minus_B | max_drawdown | +0.02730 | [+0.0257, +0.0292] | 0.001 |
| 10.0 | C_minus_B | ruin | +0.00000 | [+0.0000, +0.0000] | 1 |
| 50.0 | C_minus_A | growth_rate | -0.00003 | [-0.0000, -0.0000] | 0.001 |
| 50.0 | C_minus_A | sharpe | -0.00305 | [-0.0036, -0.0025] | 0.001 |
| 50.0 | C_minus_A | max_drawdown | -0.00010 | [-0.0002, -0.0000] | 0.014 |
| 50.0 | C_minus_A | ruin | +0.00000 | [+0.0000, +0.0000] | 1 |
| 50.0 | C_minus_B | growth_rate | +0.01224 | [+0.0121, +0.0124] | 0.001 |
| 50.0 | C_minus_B | sharpe | +0.68955 | [+0.6692, +0.7089] | 0.001 |
| 50.0 | C_minus_B | max_drawdown | +0.02922 | [+0.0279, +0.0306] | 0.001 |
| 50.0 | C_minus_B | ruin | +0.00000 | [+0.0000, +0.0000] | 1 |
| 100.0 | C_minus_A | growth_rate | -0.00003 | [-0.0000, -0.0000] | 0.001 |
| 100.0 | C_minus_A | sharpe | -0.00377 | [-0.0042, -0.0034] | 0.001 |
| 100.0 | C_minus_A | max_drawdown | -0.00004 | [-0.0001, +0.0000] | 0.194 |
| 100.0 | C_minus_A | ruin | +0.00000 | [+0.0000, +0.0000] | 1 |
| 100.0 | C_minus_B | growth_rate | +0.01202 | [+0.0119, +0.0122] | 0.001 |
| 100.0 | C_minus_B | sharpe | +0.64814 | [+0.6273, +0.6686] | 0.001 |
| 100.0 | C_minus_B | max_drawdown | +0.02806 | [+0.0268, +0.0292] | 0.001 |
| 100.0 | C_minus_B | ruin | +0.00000 | [+0.0000, +0.0000] | 1 |
| 500.0 | C_minus_A | growth_rate | -0.00004 | [-0.0000, -0.0000] | 0.001 |
| 500.0 | C_minus_A | sharpe | -0.00403 | [-0.0042, -0.0039] | 0.001 |
| 500.0 | C_minus_A | max_drawdown | -0.00003 | [-0.0001, -0.0000] | 0.04 |
| 500.0 | C_minus_A | ruin | +0.00000 | [+0.0000, +0.0000] | 1 |
| 500.0 | C_minus_B | growth_rate | +0.01187 | [+0.0117, +0.0120] | 0.001 |
| 500.0 | C_minus_B | sharpe | +0.62474 | [+0.6062, +0.6441] | 0.001 |
| 500.0 | C_minus_B | max_drawdown | +0.02694 | [+0.0257, +0.0281] | 0.001 |
| 500.0 | C_minus_B | ruin | +0.00000 | [+0.0000, +0.0000] | 1 |

## 4. Multiplicity and gates
- Full-family tests=160, BH q<=0.05=97, Holm p<=0.05=0, min BH q=0.00186, min Holm p=0.16.
- Residual structure gate (within-sport > cross-sport, both clusters BH q<=0.05, both folds): False (folds={'F1': False, 'F2': False}).
- Kelly improvement gate (C beats A on growth or Sharpe, paired CI>0, BH q<=0.05, both folds at some B0): False.
- **EDGE=False** — Residual structure: within-sport residual correlation > cross-sport with positive date+gid CI and BH q<=0.05 in F1 and F2 (decomposition into same-game, same-sport cross-game, cross-sport reported); AND correlation-adjusted Multivariate Kelly (C) beats independent fractional Kelly (A) on OOS log-wealth growth or Sharpe (paired CI>0, BH q<=0.05) in both folds at some B0.
- **DEPLOYABLE_FIX=False** — At some common B0, C beats both A and B on risk (lower max drawdown p95 / lower ruin, or higher Sharpe) with paired CI excluding 0, BH q<=0.05 and non-negative growth delta, in both F1 and F2. (B0 detail={'10': False, '50': False, '100': False, '500': False}).

## 5. Limitations & safety
- Streams S1-S4 are reconstructed with the exact verified parent configurations (S1 gap_q90_replace_3.95c; S2 markup=0.00; S3 H=0.7705; S4 FBQ-320 line0.5_K3_all H=0.9660).
- Residual covariance blocks are estimated from deduped leg residuals (e=hit-fair) on train seasons, not from test outcomes; per-date asset covariance uses model-probability Bernoulli residual std.
- Path simulation uses circular date-block bootstrap (block=5) over each test-season active-date distribution; N=2000 paired paths shared across sizing methods and B0 (paired comparison).
- Historical asks are proxy/consensus prices; maker stress uses the maker fee formula on the same asset universe as a fee sensitivity.
- F3 Dec-2026 forward legs contain NBA and NHL only (no NFL), so F3 is a descriptive residual-correlation sanity check with zero refit.
- Read-only inputs only; no SQLite opened, no bets/APIs/secrets/live processes touched; no raw prediction dumps written; no git push.

Artifacts: `fbq358_multisport_residual_covariance_multivariate_kelly_governance.py`, `.json`, `.md`.
