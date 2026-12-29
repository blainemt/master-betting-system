# FBQ-276: Continuous Total- & Spread-Conditioned Copula Linking Game Total to Prop Bundles

**Verdict: NO EDGE** | generated 2026-12-23T02:12:01.408163

## 1. Question and gate
- Does a Gaussian copula with covariate-conditioned correlation `rho = tanh(w.X)` between the game-total outcome (Under for NO props, Over for YES props) and 1-3 same-game player-prop legs beat the independent product on OOS joint log-loss and Brier (DEPLOYABLE FIX), and does the top predicted-correlation decile clear taker fees and the RFQ multiplier (EDGE)?
- DEPLOYABLE FIX rule: copula minus independent < 0 on joint logloss AND Brier, 95% CI upper < 0 (game and date clustered), BH q <= 0.05, in both F1 and F2.
- EDGE rule: top predicted-rho decile ROI > 0 after taker fee and RFQ multiplier, 95% CI lower > 0 (game and date), BH q <= 0.05, in both F1 and F2.
- Result: DEPLOYABLE FIX cells = 0; EDGE cells = 0.

## 2. Data, folds, and coverage
- Prop rows: `fs_parlay_legs.parquet`, one main line per (game, player, market, side) (`alt_dist==0`). NO rows feed the Under family; YES rows feed the Over family. Every prop row joined to a game total (100% join rate on the local panel).
- Game totals: NBA `fbq189_games_clean.csv` (`total`, final scores). NHL `research/nhl_factors/games_analysis.pkl` (`close_tot`, `close_p_over`, `close_d_under/over`, final `total`). Pushes removed.
- NBA game-leg price: no historical NBA game-total price exists in the allowed data, so each side is priced at -110 (0.5238). NBA marginal pA is a train-fold logistic on the total line.
- NBA spread covariate: `|spread_proxy_home|` from `fs_nba_base.parquet` (a model-derived rating proxy). No closing NBA spread is present in `data/odds_hist.db` (tables: events, prop_lines, ledger, runs; no game-line market).
- NHL spread-proxy covariate: `|close_p_ml - 0.5|` (closing moneyline favorite strength).
- Usage covariate: NBA `min_mean/36` (pregame minute share); NHL `toi_prior/60` (pregame).
- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26. Nov 28-29 excluded. Train/test gid overlap verified zero for every cell.
- F3 (2026-27 YTD): **not estimable**. No 2026-27 game-total outcomes exist in the allowed derived sources (fbq189 ends 2025-26; games_analysis 2026 rows end 2026-10-20 with no matching props; forward legs carry no outcomes).
- Panel after filters: NBA 140602 prop rows, NHL 15468 prop rows.
- **Coverage limitation:** prop panel covers ~35% of NBA games (about 430 per season of ~1,215) and ~8% of NHL games (about 95 per season of 1,312). The target of ~1,000+ games/fold is NOT met locally; NHL power is very low.
- K=2 RFQ haircut: one observed K=2 fill (`m2 = 0.99873`); **no K=3 or K=4 RFQ fills exist**, so K=3/K=4 use the K=2 multiplier as a proxy and the break-even multiplier is reported.
- Forward Dec 2026 legs (`fs_parlay_forward_legs.parquet`): {"NBA": {"n": 7280, "n_with_outcome": 7280, "date_min": "2026-12-01", "date_max": "2026-12-16"}, "NCAAB": {"n": 51051, "n_with_outcome": 51051, "date_min": "2026-11-01", "date_max": "2026-12-16"}, "NHL": {"n": 1483, "n_with_outcome": 1483, "date_min": "2026-10-13", "date_max": "2026-12-15"}}. No outcomes are present, so the zero-refit real-ask sanity check is not realized-ROI estimable.
- Fees: taker `ceil(0.07*p*(1-p)*100)/100`; maker stress `ceil(0.0175*p*(1-p)*100)/100`.
- Multiplicity: BH and Holm over all 96 cell x metric tests (date-clustered p, B=1000).

## 3. Model
- Gaussian copula, lower-tail latent normals: `P(A,B_1..B_m) = int_{-8}^{a} phi(x) prod_i Phi((b_i - rho_i x)/sqrt(1-rho_i^2)) dx`, `a=Phi^-1(pA)`, `b_i=Phi^-1(pB_i)`. `rho=0` is the independent product (comparator).
- Bundles: K=2 (m=1), K=3 (m=2), K=4 (m=3). Props are distinct players within a game; props are conditionally independent given the game latent (star copula).
- Features `X_i = [1, z(T), z(|spread|), z(usage_i), stat dummies]`, standardized on train folds. MLE on the joint Bernoulli, L-BFGS-B, ridge 1e-3.
- Constant-rho comparator (intercept only) is reported to test whether covariates add beyond a fixed copula.

## 4. OOS results (test fold)

| Sport | Fam | K | Fold | n bundles | games | rho mean | joint hit | indep pred | dLL (cop-ind) | dBrier | dLL const | lift (top dec) | ROI top dec (K2 mult) | maker stress top | breakeven RFQ mult |
|---|---|---|---|---:|---:|---:|---:|---:|---|---|---:|---|---|---|---:|
| NBA | Under x NO | K2 | F1 | 24831 | 435 | 0.056 | 0.282 | 0.254 | -0.0003 CI_g[-0.0025, +0.0018] CI_d[-0.0023, +0.0016] q=0.893 | -0.0001 CI_g[-0.0009, +0.0007] CI_d[-0.0009, +0.0006] q=0.884 | -0.0014 | +1.0635 CI_g[+0.8370, +1.2905] CI_d[+0.8421, +1.3019] q=0.813 | -7.05% CI_g[-0.2891, +0.1356] CI_d[-0.2662, +0.1263] q=0.778 | -3.89% CI_g[-0.2365, +0.1757] | 0.923 |
| NBA | Under x NO | K2 | F2 | 23379 | 428 | 0.182 | 0.282 | 0.249 | -0.0031 CI_g[-0.0071, +0.0012] CI_d[-0.0075, +0.0011] q=0.585 | -0.0012 CI_g[-0.0027, +0.0005] CI_d[-0.0027, +0.0003] q=0.588 | -0.0028 | +1.1441 CI_g[+0.9049, +1.3685] CI_d[+0.9218, +1.3520] q=0.613 | -5.44% CI_g[-0.2584, +0.1367] CI_d[-0.2406, +0.1327] q=0.816 | -2.21% CI_g[-0.2050, +0.1667] | 0.941 |
| NBA | Under x NO | K3 | F1 | 3139 | 435 | 0.075 | 0.155 | 0.128 | -0.0001 CI_g[-0.0030, +0.0030] CI_d[-0.0031, +0.0025] q=0.933 | -0.0001 CI_g[-0.0008, +0.0007] CI_d[-0.0008, +0.0006] q=0.925 | -0.0027 | +1.0258 CI_g[+0.7056, +1.4007] CI_d[+0.7126, +1.3657] q=0.914 | -15.32% CI_g[-0.4328, +0.1242] CI_d[-0.4060, +0.1403] q=0.618 | -14.03% CI_g[-0.4116, +0.1581] | 0.847 |
| NBA | Under x NO | K3 | F2 | 3027 | 428 | 0.165 | 0.153 | 0.125 | -0.0030 CI_g[-0.0077, +0.0011] CI_d[-0.0069, +0.0011] q=0.588 | -0.0007 CI_g[-0.0018, +0.0004] CI_d[-0.0017, +0.0004] q=0.588 | -0.0033 | +1.3457 CI_g[+0.9645, +1.7350] CI_d[+1.0199, +1.7357] q=0.384 | +3.43% CI_g[-0.2601, +0.3186] CI_d[-0.2351, +0.3144] q=0.893 | +4.95% CI_g[-0.2506, +0.3508] | 1.032 |
| NBA | Under x NO | K4 | F1 | 2025 | 435 | 0.112 | 0.083 | 0.065 | -0.0021 CI_g[-0.0056, +0.0015] CI_d[-0.0054, +0.0012] q=0.593 | -0.0003 CI_g[-0.0008, +0.0002] CI_d[-0.0008, +0.0002] q=0.618 | -0.0025 | +1.6378 CI_g[+0.9110, +2.4098] CI_d[+0.9881, +2.3970] q=0.422 | +15.37% CI_g[-0.3002, +0.7273] CI_d[-0.2847, +0.6731] q=0.815 | +15.37% CI_g[-0.3449, +0.6501] | 1.170 |
| NBA | Under x NO | K4 | F2 | 1950 | 427 | 0.142 | 0.089 | 0.063 | -0.0046 CI_g[-0.0088, -0.0004] CI_d[-0.0087, -0.0000] q=0.401 | -0.0006 CI_g[-0.0012, +0.0001] CI_d[-0.0012, -0.0000] q=0.384 | -0.0048 | +1.3990 CI_g[+0.7871, +2.0468] CI_d[+0.7359, +2.0896] q=0.618 | -4.22% CI_g[-0.4757, +0.4340] CI_d[-0.4839, +0.4429] q=0.893 | -4.22% CI_g[-0.4413, +0.4113] | 0.951 |
| NBA | Over x YES | K2 | F1 | 24831 | 435 | 0.076 | 0.236 | 0.246 | +0.0010 CI_g[-0.0010, +0.0030] CI_d[-0.0009, +0.0030] q=0.618 | +0.0004 CI_g[-0.0004, +0.0012] CI_d[-0.0003, +0.0011] q=0.618 | +0.0008 | +1.0683 CI_g[+0.8130, +1.3144] CI_d[+0.8303, +1.2979] q=0.816 | -9.62% CI_g[-0.2914, +0.1198] CI_d[-0.3038, +0.1019] q=0.618 | -6.49% CI_g[-0.2614, +0.1367] | 0.896 |
| NBA | Over x YES | K2 | F2 | 23379 | 428 | -0.056 | 0.242 | 0.251 | -0.0006 CI_g[-0.0022, +0.0010] CI_d[-0.0021, +0.0008] q=0.768 | -0.0002 CI_g[-0.0007, +0.0003] CI_d[-0.0007, +0.0003] q=0.634 | -0.0002 | +1.0424 CI_g[+0.8251, +1.2765] CI_d[+0.8030, +1.2826] q=0.882 | -10.99% CI_g[-0.3119, +0.0949] CI_d[-0.3072, +0.1254] q=0.632 | -7.90% CI_g[-0.2805, +0.1263] | 0.881 |
| NBA | Over x YES | K3 | F1 | 3139 | 435 | 0.122 | 0.126 | 0.122 | +0.0017 CI_g[-0.0013, +0.0045] CI_d[-0.0010, +0.0042] q=0.598 | +0.0004 CI_g[-0.0002, +0.0011] CI_d[-0.0002, +0.0011] q=0.588 | +0.0009 | +1.0337 CI_g[+0.7283, +1.3675] CI_d[+0.7260, +1.3429] q=0.914 | -17.34% CI_g[-0.4091, +0.0798] CI_d[-0.4064, +0.0850] q=0.588 | -16.38% CI_g[-0.4062, +0.0901] | 0.822 |
| NBA | Over x YES | K3 | F2 | 3027 | 428 | 0.039 | 0.130 | 0.125 | +0.0004 CI_g[-0.0011, +0.0018] CI_d[-0.0010, +0.0018] q=0.813 | +0.0001 CI_g[-0.0003, +0.0004] CI_d[-0.0002, +0.0004] q=0.816 | -0.0001 | +1.1486 CI_g[+0.8261, +1.4621] CI_d[+0.8282, +1.4986] q=0.695 | -9.91% CI_g[-0.3587, +0.1633] CI_d[-0.3682, +0.1882] q=0.778 | -8.92% CI_g[-0.3450, +0.2069] | 0.901 |
| NBA | Over x YES | K4 | F1 | 2025 | 435 | 0.121 | 0.059 | 0.060 | +0.0022 CI_g[-0.0010, +0.0054] CI_d[-0.0010, +0.0051] q=0.588 | +0.0003 CI_g[-0.0001, +0.0007] CI_d[-0.0001, +0.0007] q=0.585 | +0.0024 | +1.0039 CI_g[+0.5052, +1.6239] CI_d[+0.4798, +1.6376] q=0.990 | -32.08% CI_g[-0.6907, +0.0954] CI_d[-0.6627, +0.0992] q=0.585 | -32.08% CI_g[-0.6960, +0.0586] | 0.637 |
| NBA | Over x YES | K4 | F2 | 1950 | 427 | 0.050 | 0.070 | 0.062 | -0.0002 CI_g[-0.0021, +0.0014] CI_d[-0.0020, +0.0015] q=0.901 | -0.0000 CI_g[-0.0003, +0.0002] CI_d[-0.0003, +0.0002] q=0.882 | -0.0005 | +1.0228 CI_g[+0.4235, +1.7259] CI_d[+0.4301, +1.7325] q=0.976 | -29.05% CI_g[-0.7094, +0.2133] CI_d[-0.7005, +0.2787] q=0.618 | -29.05% CI_g[-0.7471, +0.2052] | 0.671 |
| NHL | Under x NO | K2 | F1 | 2722 | 95 | 0.231 | 0.286 | 0.256 | -0.0033 CI_g[-0.0185, +0.0120] CI_d[-0.0181, +0.0117] q=0.845 | -0.0011 CI_g[-0.0071, +0.0050] CI_d[-0.0072, +0.0049] q=0.884 | -0.0025 | +1.1296 CI_g[+0.6700, +1.6364] CI_d[+0.6405, +1.6018] q=0.845 | -4.60% CI_g[-0.4139, +0.3783] CI_d[-0.4310, +0.3730] q=0.902 | -1.50% CI_g[-0.4058, +0.4083] | 0.950 |
| NHL | Under x NO | K2 | F2 | 2730 | 91 | 0.307 | 0.368 | 0.256 | -0.0169 CI_g[-0.0352, +0.0013] CI_d[-0.0342, +0.0008] q=0.422 | -0.0067 CI_g[-0.0138, +0.0009] CI_d[-0.0138, +0.0008] q=0.422 | -0.0161 | +1.1183 CI_g[+0.5356, +1.6396] CI_d[+0.6002, +1.6916] q=0.845 | -5.60% CI_g[-0.5187, +0.4261] CI_d[-0.5128, +0.4096] q=0.893 | -2.58% CI_g[-0.4945, +0.4731] | 0.939 |
| NHL | Under x NO | K3 | F1 | 762 | 95 | 0.359 | 0.184 | 0.136 | -0.0077 CI_g[-0.0313, +0.0160] CI_d[-0.0315, +0.0156] q=0.810 | -0.0011 CI_g[-0.0076, +0.0050] CI_d[-0.0077, +0.0057] q=0.887 | -0.0100 | +1.7087 CI_g[+0.9314, +2.6203] CI_d[+0.9815, +2.7099] q=0.422 | +32.91% CI_g[-0.2329, +1.0110] CI_d[-0.2599, +1.0155] q=0.634 | +35.45% CI_g[-0.2319, +1.0381] | 1.328 |
| NHL | Under x NO | K3 | F2 | 769 | 91 | 0.325 | 0.274 | 0.139 | -0.0424 CI_g[-0.0674, -0.0198] CI_d[-0.0650, -0.0189] q=0.000 | -0.0116 CI_g[-0.0182, -0.0047] CI_d[-0.0184, -0.0051] q=0.038 | -0.0396 | +1.5615 CI_g[+0.7872, +2.3146] CI_d[+0.7960, +2.4184] q=0.588 | +21.32% CI_g[-0.4137, +0.8436] CI_d[-0.4073, +0.9356] q=0.813 | +24.05% CI_g[-0.3527, +0.9145] | 1.215 |
| NHL | Under x NO | K4 | F1 | 493 | 95 | 0.307 | 0.120 | 0.071 | -0.0112 CI_g[-0.0349, +0.0123] CI_d[-0.0360, +0.0113] q=0.634 | -0.0019 CI_g[-0.0063, +0.0025] CI_d[-0.0064, +0.0024] q=0.695 | -0.0134 | +0.9181 CI_g[+0.0000, +1.9169] CI_d[+0.0000, +1.9180] q=0.901 | -35.06% CI_g[-1.0000, +0.3156] CI_d[-1.0000, +0.3634] q=0.632 | -35.06% CI_g[-1.0000, +0.3771] | 0.606 |
| NHL | Under x NO | K4 | F2 | 496 | 91 | 0.310 | 0.181 | 0.073 | -0.0453 CI_g[-0.0743, -0.0194] CI_d[-0.0708, -0.0200] q=0.000 | -0.0080 CI_g[-0.0129, -0.0030] CI_d[-0.0132, -0.0033] q=0.000 | -0.0431 | +1.8770 CI_g[+0.6792, +3.0655] CI_d[+0.8219, +3.2064] q=0.566 | +34.19% CI_g[-0.4441, +1.2329] CI_d[-0.4348, +1.2621] q=0.775 | +34.71% CI_g[-0.4801, +1.2844] | 1.363 |
| NHL | Over x YES | K2 | F1 | 2722 | 95 | 0.101 | 0.285 | 0.244 | -0.0059 CI_g[-0.0165, +0.0047] CI_d[-0.0155, +0.0055] q=0.618 | -0.0022 CI_g[-0.0062, +0.0018] CI_d[-0.0062, +0.0017] q=0.618 | +0.0001 | +1.2958 CI_g[+0.8605, +1.7245] CI_d[+0.8566, +1.7530] q=0.588 | +8.86% CI_g[-0.3141, +0.4707] CI_d[-0.3068, +0.4477] q=0.845 | +12.65% CI_g[-0.2676, +0.5231] | 1.094 |
| NHL | Over x YES | K2 | F2 | 2730 | 91 | 0.113 | 0.204 | 0.244 | +0.0121 CI_g[+0.0035, +0.0207] CI_d[+0.0031, +0.0211] q=0.160 | +0.0048 CI_g[+0.0013, +0.0082] CI_d[+0.0011, +0.0081] q=0.165 | +0.0060 | +0.6718 CI_g[+0.2751, +1.1112] CI_d[+0.2533, +1.1471] q=0.588 | -43.60% CI_g[-0.7866, -0.0444] CI_d[-0.7734, -0.0604] q=0.360 | -41.61% CI_g[-0.7753, -0.0257] | 0.558 |
| NHL | Over x YES | K3 | F1 | 762 | 95 | 0.189 | 0.178 | 0.114 | -0.0044 CI_g[-0.0222, +0.0124] CI_d[-0.0200, +0.0129] q=0.845 | -0.0010 CI_g[-0.0057, +0.0033] CI_d[-0.0057, +0.0031] q=0.882 | -0.0082 | +1.3480 CI_g[+0.6068, +2.0839] CI_d[+0.6671, +2.2044] q=0.634 | +4.83% CI_g[-0.5199, +0.6040] CI_d[-0.5128, +0.6698] q=0.933 | +5.44% CI_g[-0.4702, +0.6752] | 1.050 |
| NHL | Over x YES | K3 | F2 | 769 | 91 | 0.273 | 0.117 | 0.111 | +0.0115 CI_g[-0.0033, +0.0254] CI_d[-0.0021, +0.0260] q=0.508 | +0.0030 CI_g[-0.0006, +0.0065] CI_d[-0.0008, +0.0064] q=0.566 | +0.0048 | +0.8307 CI_g[+0.1878, +1.6469] CI_d[+0.2165, +1.6817] q=0.859 | -35.35% CI_g[-0.8949, +0.2431] CI_d[-0.8763, +0.2844] q=0.618 | -34.81% CI_g[-0.8659, +0.3239] | 0.624 |
| NHL | Over x YES | K4 | F1 | 493 | 95 | 0.026 | 0.101 | 0.055 | +0.0197 CI_g[+0.0043, +0.0356] CI_d[+0.0043, +0.0360] q=0.038 | +0.0015 CI_g[-0.0001, +0.0031] CI_d[-0.0003, +0.0030] q=0.508 | +0.0038 | +0.7454 CI_g[+0.0000, +2.0096] CI_d[+0.0000, +1.9062] q=0.845 | -48.51% CI_g[-1.0000, +0.2381] CI_d[-1.0000, +0.3326] q=0.588 | -48.51% CI_g[-1.0000, +0.3289] | 0.443 |
| NHL | Over x YES | K4 | F2 | 496 | 91 | 0.255 | 0.065 | 0.052 | +0.0041 CI_g[-0.0089, +0.0151] CI_d[-0.0077, +0.0165] q=0.813 | +0.0008 CI_g[-0.0010, +0.0024] CI_d[-0.0009, +0.0024] q=0.634 | -0.0011 | +0.7529 CI_g[+0.0000, +1.9307] CI_d[+0.0000, +1.7884] q=0.845 | -48.02% CI_g[-1.0000, +0.3046] CI_d[-1.0000, +0.2637] q=0.593 | -48.02% CI_g[-1.0000, +0.3097] | 0.447 |

Cell-level 95% CIs are game-clustered (CI_g) and date-clustered (CI_d), B=1000; q is the date-clustered BH q across all tests.

## 5. Gate detail (both folds required)
- NBA Under x NO K2: logloss_ok=False, brier_ok=False, roi_top_ok=False; dLL F1=-0.0003 F2=-0.0031; roi_top F1=-7.05% F2=-5.44%
- NBA Under x NO K3: logloss_ok=False, brier_ok=False, roi_top_ok=False; dLL F1=-0.0001 F2=-0.0030; roi_top F1=-15.32% F2=+3.43%
- NBA Under x NO K4: logloss_ok=False, brier_ok=False, roi_top_ok=False; dLL F1=-0.0021 F2=-0.0046; roi_top F1=+15.37% F2=-4.22%
- NBA Over x YES K2: logloss_ok=False, brier_ok=False, roi_top_ok=False; dLL F1=+0.0010 F2=-0.0006; roi_top F1=-9.62% F2=-10.99%
- NBA Over x YES K3: logloss_ok=False, brier_ok=False, roi_top_ok=False; dLL F1=+0.0017 F2=+0.0004; roi_top F1=-17.34% F2=-9.91%
- NBA Over x YES K4: logloss_ok=False, brier_ok=False, roi_top_ok=False; dLL F1=+0.0022 F2=-0.0002; roi_top F1=-32.08% F2=-29.05%
- NHL Under x NO K2: logloss_ok=False, brier_ok=False, roi_top_ok=False; dLL F1=-0.0033 F2=-0.0169; roi_top F1=-4.60% F2=-5.60%
- NHL Under x NO K3: logloss_ok=False, brier_ok=False, roi_top_ok=False; dLL F1=-0.0077 F2=-0.0424; roi_top F1=+32.91% F2=+21.32%
- NHL Under x NO K4: logloss_ok=False, brier_ok=False, roi_top_ok=False; dLL F1=-0.0112 F2=-0.0453; roi_top F1=-35.06% F2=+34.19%
- NHL Over x YES K2: logloss_ok=False, brier_ok=False, roi_top_ok=False; dLL F1=-0.0059 F2=+0.0121; roi_top F1=+8.86% F2=-43.60%
- NHL Over x YES K3: logloss_ok=False, brier_ok=False, roi_top_ok=False; dLL F1=-0.0044 F2=+0.0115; roi_top F1=+4.83% F2=-35.35%
- NHL Over x YES K4: logloss_ok=False, brier_ok=False, roi_top_ok=False; dLL F1=+0.0197 F2=+0.0041; roi_top F1=-48.51% F2=-48.02%

## 6. Interpretation
- Gate counts over 12 (sport x family x K) groups: logloss-both-folds-pass 0, Brier-both-folds-pass 0, top-decile-ROI-both-folds-pass 0. Verdict: NO EDGE.
- Copula minus independent joint logloss (all 24 test cells): CI_g upper < 0 (copula better) in 3 cells [NBA Under x NO K4 F2, NHL Under x NO K3 F2, NHL Under x NO K4 F2]; CI_g lower > 0 (copula worse) in 2 cells [NHL Over x YES K2 F2, NHL Over x YES K4 F1].
- The covariate-conditioned rho is not consistently better than a constant-rho copula (dLL const column in Section 4); the covariates add little on this panel.
- Top-decile ROI is positive in both folds for 1 group(s): NHL Under x NO K3. None of these pass the game/date CI lower-bound or BH rule.
- Break-even RFQ multipliers for the top decile span 0.443 to 1.363; 7 of 24 cells have break-even above the observed multiplier (~0.999), so top-decile ROI is positive at that multiplier. Those cells are not significant after the CI and BH rules.
- Sharpest copula logloss gain: NHL Under x NO K3 F2, dLL -0.0424, CI_g [-0.0674, -0.0198], CI_d [-0.0650, -0.0189], BH q 0.000, n=769 test bundles / 91 games. F1 counterpart: dLL -0.0077, CI_g [-0.0313, +0.0160] (CI crosses zero). Not a two-fold result.
- Multiplicity-adjusted, no cell passes both folds on the DEPLOYABLE FIX or EDGE gate.
- Under this design, the 'continuous total x spread' copula does not establish a deployable fix or an edge on the local panel.

## 7. Limitations
- Prop coverage is ~35% of NBA games and ~8% of NHL games; the 100% game coverage hypothesis cannot be tested with the allowed local panel.
- No historical NBA game-total prices, so NBA game-leg ROI is conditional on the -110 assumption; NBA spread is a model proxy.
- Prop `ask` values are a mix of price sources (majority `translated_main_fair`), so prop-side ROI is only as good as those asks.
- RFQ haircut uses a single K=2 fill; K=3/K=4 haircut is unobserved.
- NHL close_tot is almost always 5.5 or 6.5, so the total covariate has little variance in NHL.
- F3 2026-27 YTD not estimable; Dec 2026 forward legs have no outcomes.

