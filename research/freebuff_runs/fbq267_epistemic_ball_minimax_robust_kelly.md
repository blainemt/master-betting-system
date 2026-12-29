# FBQ-267 - Epistemic-Ball Minimax Robust Kelly Sizing vs Analytic Fractional Kelly

Generated: 2026-12-23T01:21:36. Study: FBQ-267. **Verdict: NO EDGE**.

## 1. Hypothesis and design

FBQ-249 found cross-family ensemble disagreement `sigma_ens` did not improve 90-99% tail ECE because Stage-1 probabilities were already calibrated on average; FBQ-250 found sizing is where epistemic uncertainty matters most. Hypothesis: maximizing worst-case log-wealth over the epistemic ball `p in [p_hat - k*sigma_ens, p_hat + k*sigma_ens]` yields the closed-form shrinkage stake `f_rob(k) = max(0, ((p_hat - k*sigma_ens) - c)/(1 - c))`, and its differentiable L-BFGS multi-bet joint-slate counterpart, which should beat fixed fractional Kelly (0.1x/0.25x/0.5x) OOS on Sharpe, max drawdown, and F3 real-ask transfer.

- Stage-1 (frozen before Stage-2): 4 families -- LightGBM, CatBoost, Logistic/Spline (`SplineTransformer` on core price/prior logits + L2 logistic), Tabular MLP -- nested K=3 date-blocked OOF on train folds, full-train fit on test folds; simplex Brier stack; `sigma_ens = std(p_lgbm, p_cat, p_logit_spline, p_mlp)`.
- Stage-2: exact Kalshi taker fee `ceil(0.07*p*(1-p)*100)/100`; `c = ask + fee`; `r_net = (hit - c)/c`; per-bet cap `f in [0, 0.25]`.
- `robust_closed(k)`: `clip(max(0, ((p_hat - k*sigma_ens) - c)/(1 - c)), 0, FMAX)`.
- `robust_lbfgs(k)`: per-date L-BFGS-B joint allocation with worst-case `p_low = p_hat - k*sigma_ens`, per-slate stake budget 0.25 and box bounds.
- Baselines: fixed fractional Kelly `frac * clip((p_hat - c)/(1-c), 0, FMAX)` for `frac in {0.1, 0.25, 0.5}` (equivalent to analytic fractional Kelly).
- `k in [0.0, 0.25, 0.5, 1.0, 1.5, 2.0]` tuned ONLY on nested train-OOF dates by realized fee-adjusted log-wealth.

## 2. Data and fixed chronological split

- Read-only derived parquets: `fs_parlay_legs.parquet` (NBA/NFL/NHL, FBQ-220 builder features and `p_prior`), `fs_parlay_forward_legs.parquet` (F3 Dec 2026 real Kalshi asks, NBA/NHL); `fs_nba_base.parquet` prior features enter through the FBQ-220 builder. No SQLite opened.
- Nov 28-29 excluded in every season; zero `gid` overlap and strict chronology asserted.

| Fold | Train seasons | Test season | n_train | n_test | Test by sport | Train window | Test window |
|---|---|---|---|---|---|---|---|
| F1 | 2023-24 | 2024-25 | 99641 | 112327 | NBA=110641, NFL=1610, NHL=76 | 2023-09-07 to 2024-04-16 | 2024-09-05 to 2025-04-13 |
| F2 | 2023-24,2024-25 | 2025-26 | 211968 | 107661 | NBA=105992, NFL=1598, NHL=71 | 2023-09-07 to 2025-04-13 | 2025-09-04 to 2026-04-12 |

## 3. Stage-1 calibration (frozen before Stage-2)

| Fold | Stack Brier weights (lgbm/cat/logit_spline/mlp) | Train OOF Brier | Train OOF ECE | Test Brier | Test Log-loss | Test ECE | Mean sigma_ens |
|---|---|---|---|---|---|---|---|
| F1 | 0.033 / 0.513 / 0.365 / 0.089 | 0.1063 | 0.0080 | 0.1026 | 0.3444 | 0.0067 | 0.0151 |
| F2 | 0.132 / 0.218 / 0.528 / 0.122 | 0.1041 | 0.0030 | 0.1006 | 0.3394 | 0.0029 | 0.0134 |

## 4. Tuned k on nested train-OOF dates

| Fold | Variant | k* | Train OOF log-wealth by k |
|---|---|---|---|
| F1 | robust_closed | 1.5 | 0.0:-2.69, 0.25:7.62, 0.5:13.87, 1.0:21.81, 1.5:25.94, 2.0:23.80 |
| F1 | robust_lbfgs | 2 | 0.0:-1.24, 0.25:0.21, 0.5:-0.72, 1.0:0.59, 1.5:1.02, 2.0:1.39 |
| F2 | robust_closed | 0.25 | 0.0:162.56, 0.25:170.66, 0.5:168.83, 1.0:152.61, 1.5:129.68, 2.0:103.71 |
| F2 | robust_lbfgs | 1.5 | 0.0:4.71, 0.25:4.93, 0.5:5.58, 1.0:6.65, 1.5:6.89, 2.0:6.42 |

## 5. OOS F1/F2 policy results (taker fees)

| Fold | Policy | n_bets | Mean f | Mean daily log-growth | Sharpe (daily ann.) | Max drawdown | Bankroll from <redacted> | Ruin | Fee-adj ROI | ROI maker |
|---|---|---|---|---|---|---|---|---|---|---|
| F1 | fixed_frac_0.1 | 27276 | 0.0037 | +0.108995 | 10.1526 | 0.3733 | 6375606722.8552 | False | 0.0506 | 0.0568 |
| F1 | fixed_frac_0.25 | 27276 | 0.0093 | +0.256498 | 9.5755 | 0.6994 | 5242763029194188259328.0000 | False | 0.0506 | 0.0568 |
| F1 | fixed_frac_0.5 | 27276 | 0.0185 | +0.452301 | 8.4884 | 0.9197 | 34378128534719670422792202003138215936.0000 | False | 0.0502 | 0.0565 |
| F1 | robust_closed_k0 | 27276 | 0.0325 | +0.539859 | 5.9456 | 0.9954 | 406576531048146455977573686522008426191519744.0000 | False | 0.0447 | 0.0510 |
| F1 | robust_closed_k0.25 | 23915 | 0.0276 | +0.558065 | 6.8161 | 0.9899 | 12017025207475122072651922369618569151792545792.0000 | False | 0.0497 | 0.0560 |
| F1 | robust_closed_k0.5 | 20918 | 0.0233 | +0.557474 | 7.6446 | 0.9806 | 10766765047523593298622036719175354349531430912.0000 | False | 0.0548 | 0.0611 |
| F1 | robust_closed_k1 | 15825 | 0.0166 | +0.504265 | 8.7444 | 0.9625 | 541882061852075768042084703930694043172864.0000 | False | 0.0640 | 0.0702 |
| F1 | robust_closed_k1.5 | 11935 | 0.0120 | +0.421254 | 9.1242 | 0.9309 | 106757151319328079774831540900462592.0000 | False | 0.0711 | 0.0773 |
| F1 | robust_closed_k2 | 9023 | 0.0087 | +0.338761 | 9.1714 | 0.8800 | 23159355980236687262401691648.0000 | False | 0.0765 | 0.0827 |
| F1 | robust_lbfgs_k2 | 3633 | 0.0004 | +0.025545 | 5.9926 | 0.3745 | 1157.4869 | False | 0.1208 | 0.1311 |
| F2 | fixed_frac_0.1 | 26227 | 0.0042 | +0.110477 | 9.8822 | 0.3982 | 6029601154.4310 | False | 0.0472 | 0.0531 |
| F2 | fixed_frac_0.25 | 26227 | 0.0104 | +0.257664 | 9.1723 | 0.7342 | 3006540544303486205952.0000 | False | 0.0472 | 0.0531 |
| F2 | fixed_frac_0.5 | 26227 | 0.0207 | +0.445818 | 7.9298 | 0.9426 | 2702643252524091491452232238375108608.0000 | False | 0.0469 | 0.0529 |
| F2 | robust_closed_k0 | 26227 | 0.0350 | +0.512876 | 5.6928 | 0.9929 | 577107924142696036209199141197725183246336.0000 | False | 0.0421 | 0.0482 |
| F2 | robust_closed_k0.25 | 23519 | 0.0306 | +0.513500 | 6.1495 | 0.9904 | 646929515100935226535558492791191967367168.0000 | False | 0.0450 | 0.0510 |
| F2 | robust_closed_k0.5 | 21054 | 0.0266 | +0.494233 | 6.4053 | 0.9883 | 19036304966585162813494905842358768631808.0000 | False | 0.0474 | 0.0534 |
| F2 | robust_closed_k1 | 16754 | 0.0200 | +0.432851 | 6.6129 | 0.9746 | 251876628773099653878770270310760448.0000 | False | 0.0519 | 0.0580 |
| F2 | robust_closed_k1.5 | 13189 | 0.0148 | +0.366070 | 6.5501 | 0.9563 | 1241011270908234678262512484352.0000 | False | 0.0568 | 0.0631 |
| F2 | robust_closed_k2 | 10244 | 0.0109 | +0.291054 | 6.1220 | 0.9629 | 1354457306084711501660160.0000 | False | 0.0601 | 0.0667 |
| F2 | robust_lbfgs_k1.5 | 5144 | 0.0004 | +0.013674 | 3.0287 | 0.5397 | 122.1091 | False | 0.0663 | 0.0770 |

## 6. Paired robust-vs-fixed-fraction tests (date- and gid-clustered bootstrap, B=1000)

| Policy | Fold | Metric | Baseline | Est delta | Date 95% CI | Date p(<=0) | Gid 95% CI | BH q | Holm q |
|---|---|---|---|---|---|---|---|---|---|
| robust_closed_k1.5 | F1 | lw | fixed_frac_0.1 | +0.312259 | [+0.265242, +0.362473] | 0.0010 | [+0.000441, +0.000589] | 0.0072 | 0.0719 |
| robust_closed_k1.5 | F1 | sharpe | fixed_frac_0.1 | -1.028391 | [-2.444664, +0.408141] | 0.9301 | [-1.362148, +0.129437] | 1.0000 | 1.0000 |
| robust_closed_k1.5 | F1 | lw | fixed_frac_0.25 | +0.164757 | [+0.129940, +0.199883] | 0.0010 | [+0.000215, +0.000326] | 0.0072 | 0.0719 |
| robust_closed_k1.5 | F1 | sharpe | fixed_frac_0.25 | -0.451321 | [-1.811093, +0.956317] | 0.7473 | [-0.995112, +0.496892] | 1.0000 | 1.0000 |
| robust_closed_k1.5 | F1 | lw | fixed_frac_0.5 | -0.031046 | [-0.066034, +0.006041] | 0.9550 | [-0.000109, +0.000006] | 1.0000 | 1.0000 |
| robust_closed_k1.5 | F1 | sharpe | fixed_frac_0.5 | +0.635782 | [-0.677612, +2.049169] | 0.1708 | [-0.339455, +1.148432] | 0.8786 | 1.0000 |
| robust_lbfgs_k2 | F1 | lw | fixed_frac_0.1 | -0.083450 | [-0.096627, -0.071043] | 1.0000 | [-0.000159, -0.000118] | 1.0000 | 1.0000 |
| robust_lbfgs_k2 | F1 | sharpe | fixed_frac_0.1 | -4.159943 | [-6.945918, -0.879558] | 0.9910 | [-4.199792, -1.200535] | 1.0000 | 1.0000 |
| robust_lbfgs_k2 | F1 | lw | fixed_frac_0.25 | -0.230952 | [-0.265481, -0.198078] | 1.0000 | [-0.000433, -0.000331] | 1.0000 | 1.0000 |
| robust_lbfgs_k2 | F1 | sharpe | fixed_frac_0.25 | -3.582874 | [-6.352144, -0.273841] | 0.9830 | [-3.849004, -0.837282] | 1.0000 | 1.0000 |
| robust_lbfgs_k2 | F1 | lw | fixed_frac_0.5 | -0.426755 | [-0.495761, -0.362239] | 1.0000 | [-0.000809, -0.000600] | 1.0000 | 1.0000 |
| robust_lbfgs_k2 | F1 | sharpe | fixed_frac_0.5 | -2.495770 | [-5.301452, +0.845161] | 0.9301 | [-3.215954, -0.169369] | 1.0000 | 1.0000 |
| robust_closed_k0.25 | F2 | lw | fixed_frac_0.1 | +0.403022 | [+0.302514, +0.499336] | 0.0010 | [+0.000530, +0.000843] | 0.0072 | 0.0719 |
| robust_closed_k0.25 | F2 | sharpe | fixed_frac_0.1 | -3.732742 | [-4.399936, -3.131116] | 1.0000 | [-2.368160, -1.807868] | 1.0000 | 1.0000 |
| robust_closed_k0.25 | F2 | lw | fixed_frac_0.25 | +0.255836 | [+0.177466, +0.330149] | 0.0010 | [+0.000315, +0.000556] | 0.0072 | 0.0719 |
| robust_closed_k0.25 | F2 | sharpe | fixed_frac_0.25 | -3.022838 | [-3.622226, -2.492776] | 1.0000 | [-1.958600, -1.424333] | 1.0000 | 1.0000 |
| robust_closed_k0.25 | F2 | lw | fixed_frac_0.5 | +0.067682 | [+0.025911, +0.106408] | 0.0010 | [+0.000050, +0.000181] | 0.0072 | 0.0719 |
| robust_closed_k0.25 | F2 | sharpe | fixed_frac_0.5 | -1.780247 | [-2.286971, -1.354766] | 1.0000 | [-1.218310, -0.754153] | 1.0000 | 1.0000 |
| robust_lbfgs_k1.5 | F2 | lw | fixed_frac_0.1 | -0.096803 | [-0.109356, -0.084470] | 1.0000 | [-0.000182, -0.000146] | 1.0000 | 1.0000 |
| robust_lbfgs_k1.5 | F2 | sharpe | fixed_frac_0.1 | -6.853596 | [-9.084729, -4.183010] | 1.0000 | [-4.957606, -2.656932] | 1.0000 | 1.0000 |
| robust_lbfgs_k1.5 | F2 | lw | fixed_frac_0.25 | -0.243990 | [-0.278718, -0.210062] | 1.0000 | [-0.000467, -0.000365] | 1.0000 | 1.0000 |
| robust_lbfgs_k1.5 | F2 | sharpe | fixed_frac_0.25 | -6.143692 | [-8.419546, -3.526046] | 1.0000 | [-4.561747, -2.265163] | 1.0000 | 1.0000 |
| robust_lbfgs_k1.5 | F2 | lw | fixed_frac_0.5 | -0.432144 | [-0.503909, -0.361526] | 1.0000 | [-0.000846, -0.000626] | 1.0000 | 1.0000 |
| robust_lbfgs_k1.5 | F2 | sharpe | fixed_frac_0.5 | -4.901101 | [-7.134316, -2.327055] | 1.0000 | [-3.884405, -1.544559] | 1.0000 | 1.0000 |
| robust_closed_k0.25 | F3 | lw | fixed_frac_0.1 | -0.065280 | [-0.147495, +0.018742] | 0.9341 | [-0.000559, +0.000003] | 1.0000 | 1.0000 |
| robust_closed_k0.25 | F3 | sharpe | fixed_frac_0.1 | -0.994852 | [-1.956597, +0.497285] | 0.9231 | [-0.987303, +0.082943] | 1.0000 | 1.0000 |
| robust_closed_k0.25 | F3 | lw | fixed_frac_0.25 | -0.056265 | [-0.123893, +0.012297] | 0.9451 | [-0.000468, -0.000007] | 1.0000 | 1.0000 |
| robust_closed_k0.25 | F3 | sharpe | fixed_frac_0.25 | -0.773895 | [-1.687202, +0.618653] | 0.8741 | [-0.876372, +0.190534] | 1.0000 | 1.0000 |
| robust_closed_k0.25 | F3 | lw | fixed_frac_0.5 | -0.036997 | [-0.079925, +0.006078] | 0.9530 | [-0.000306, -0.000012] | 1.0000 | 1.0000 |
| robust_closed_k0.25 | F3 | sharpe | fixed_frac_0.5 | -0.413527 | [-1.239929, +0.912331] | 0.7233 | [-0.682447, +0.366190] | 1.0000 | 1.0000 |
| robust_lbfgs_k1.5 | F3 | lw | fixed_frac_0.1 | -0.003440 | [-0.014079, +0.006676] | 0.7133 | [-0.000052, +0.000023] | 1.0000 | 1.0000 |
| robust_lbfgs_k1.5 | F3 | sharpe | fixed_frac_0.1 | -0.059775 | [-4.284220, +7.295676] | 0.4625 | [-1.406063, +2.847245] | 1.0000 | 1.0000 |
| robust_lbfgs_k1.5 | F3 | lw | fixed_frac_0.25 | +0.005574 | [-0.010676, +0.022056] | 0.2927 | [-0.000029, +0.000083] | 1.0000 | 1.0000 |
| robust_lbfgs_k1.5 | F3 | sharpe | fixed_frac_0.25 | +0.161183 | [-4.058656, +7.667974] | 0.4286 | [-1.292836, +2.948898] | 1.0000 | 1.0000 |
| robust_lbfgs_k1.5 | F3 | lw | fixed_frac_0.5 | +0.024843 | [-0.015588, +0.064463] | 0.1269 | [-0.000031, +0.000240] | 0.7612 | 1.0000 |
| robust_lbfgs_k1.5 | F3 | sharpe | fixed_frac_0.5 | +0.521550 | [-3.617804, +8.218338] | 0.3636 | [-1.145003, +3.118901] | 1.0000 | 1.0000 |

- Tests logged: 72; min p=0.0010; min BH q=0.0072; min Holm q=0.0719; BH q<=0.05: 10; Holm q<=0.05: 0.
- Positive est delta = robust variant better than baseline.

## 7. F3 zero-refit Dec 2026 real-ask secondary check

F3 rows: 5055 (NBA=4567, NHL=488); p_hat Brier 0.1096, ECE 0.0214. Stage-1 refit on 2023-24..2025-26 with frozen F2 stack weights; k frozen from F2 training tune.

| Policy | n_bets | Mean daily log-growth | Sharpe (daily ann.) | Max drawdown | Bankroll from <redacted> | Ruin | Fee-adj ROI | ROI maker |
|---|---|---|---|---|---|---|---|---|
| fixed_frac_0.1 | 671 | -0.005004 | -2.2644 | 0.1934 | 9.0025 | False | -0.0139 | -0.0126 |
| fixed_frac_0.25 | 671 | -0.014018 | -2.4853 | 0.4289 | 7.4500 | False | -0.0139 | -0.0126 |
| fixed_frac_0.5 | 671 | -0.033287 | -2.8457 | 0.6987 | 4.9707 | False | -0.0139 | -0.0126 |
| robust_closed_k0 | 671 | -0.089659 | -3.5368 | 0.9361 | 1.5216 | False | -0.0139 | -0.0127 |
| robust_closed_k0.25 | 485 | -0.070283 | -3.2592 | 0.8958 | 2.2856 | False | -0.0150 | -0.0137 |
| robust_closed_k0.5 | 342 | -0.059596 | -3.0419 | 0.8727 | 2.8607 | False | -0.0162 | -0.0148 |
| robust_closed_k1 | 262 | -0.037804 | -2.1935 | 0.7905 | 4.5209 | False | -0.0118 | -0.0102 |
| robust_closed_k1.5 | 217 | -0.026307 | -1.6319 | 0.7438 | 5.7554 | False | -0.0090 | -0.0073 |
| robust_closed_k2 | 190 | -0.025857 | -1.7454 | 0.7107 | 5.8100 | False | -0.0138 | -0.0121 |
| robust_lbfgs_k1.5 | 150 | -0.008444 | -2.3241 | 0.2155 | 8.3752 | False | -0.0639 | -0.0622 |

## 8. Pass/Fail gate

- **DEPLOYABLE FIX**: tuned Minimax Robust Kelly beats the best fixed-fraction baseline on BOTH OOS Sharpe and max drawdown in both F1 and F2 (or has log-growth 95% CI > 0 with BH q<=0.05) AND stays non-negative (ROI and log-growth >= 0) on F3 real asks.
- **NO EDGE**: fixed fractional Kelly matches or beats the sigma_ens-based minimax shrinkage.

- `robust_closed`: deployable_fix=False, f1_f2_pass=True, f3_nonnegative=False.
  - F1: policy=robust_closed_k1.5 k=1.5 Sharpe=9.1242 vs best baseline fixed_frac_0.1 Sharpe=10.1526 maxDD=0.9309 vs 0.3733; sharpe_better=False dd_better=False lw_sig=True pass=True.
  - F2: policy=robust_closed_k0.25 k=0.25 Sharpe=6.1495 vs best baseline fixed_frac_0.1 Sharpe=9.8822 maxDD=0.9904 vs 0.3982; sharpe_better=False dd_better=False lw_sig=True pass=True.
  - F3: policy=robust_closed_k0.25 ROI=-0.0150 mean daily LW=-0.070283 maxDD=0.8958 roi_nonneg=False lw_nonneg=False.
- `robust_lbfgs`: deployable_fix=False, f1_f2_pass=False, f3_nonnegative=False.
  - F1: policy=robust_lbfgs_k2 k=2 Sharpe=5.9926 vs best baseline fixed_frac_0.1 Sharpe=10.1526 maxDD=0.3745 vs 0.3733; sharpe_better=False dd_better=False lw_sig=False pass=False.
  - F2: policy=robust_lbfgs_k1.5 k=1.5 Sharpe=3.0287 vs best baseline fixed_frac_0.1 Sharpe=9.8822 maxDD=0.5397 vs 0.3982; sharpe_better=False dd_better=False lw_sig=False pass=False.
  - F3: policy=robust_lbfgs_k1.5 ROI=-0.0639 mean daily LW=-0.008444 maxDD=0.2155 roi_nonneg=False lw_nonneg=False.
- **Verdict: NO EDGE**.

## 9. Limitations
- F1/F2 asks are stored market-implied book/translated price proxies, not executable Kalshi asks; F3 is the only real-ask panel and is a zero-refit sanity check.
- `sigma_ens` measures cross-family ensemble disagreement, not true parameter estimation uncertainty; the epistemic ball is a proxy.
- The L-BFGS joint-slate variant adds a per-date stake budget (0.25); the closed-form is unconstrained except the per-bet cap (0.25).
- Log-wealth and drawdown use sequential per-row compounding in chronological order; Sharpe annualizes the per-date log-growth series by sqrt(252).
- No raw prediction dumps are retained.
