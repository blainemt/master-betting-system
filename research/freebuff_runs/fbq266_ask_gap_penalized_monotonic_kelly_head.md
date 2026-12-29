# FBQ-266 — Ask-Gap-Penalized Monotonic LightGBM + CatBoost Kelly Sizing Head

Generated: 2026-12-23T01:37:13. Study: FBQ-266. **Verdict: NO EDGE**.

## 1. Hypothesis and design

FBQ-250's Stage-2 monotonic LightGBM Kelly head beat flat-threshold and analytic 0.25x Kelly on F1/F2 log-growth, but its Stage-2 training used frictionless closing-proxy asks and the head failed the F3 real-ask check. Hypothesis: adding empirical FBQ-215 ask-gap noise injection during Stage-2 training (`ask_sim = book_fair + gap_draw`) and enforcing monotonic constraints `df/d(edge)>=0`, `df/d(ask_gap)<=0`, `df/d(sigma_ens)<=0` teaches the head to penalize Kalshi's real ask-gap without losing the F1/F2 edge.

- Stage-1: frozen FBQ-220 proper-scoring-rule stack (XGB + LGBM + CatBoost + residual-MLP; simplex Brier weights on nested date-blocked K=3 OOF inside each train fold), unchanged before Stage-2 and identical to FBQ-250.
- Stage-2 features: `p_cal, ask, fee, edge, ask_gap, sigma_ens, spread, dispersion`; `edge = p_cal - ask - fee`, `ask_gap = ask - book_fair` (historical) or `ask - f_p_model` (forward F3). Exact taker fee `ceil(0.07*p*(1-p)*100)/100`; `cost = ask + fee`; `r_net = (hit-cost)/cost`; objective `sum log(1+f*r_net) - 0.01*sum f^2`, `f in [0, 0.25]`.
- Gap injection: K=5 empirical draws per training row from a monotone piecewise-linear quantile sampler fit to FBQ-215 `gap_by_price_decile` (p25/p50/p75/p90 anchors). Training set = original clean row + K=5 augmented rows (`ask_sim = clip(book_fair + gap_draw, 0.01, 0.99)`).
- Heads: `gap_lgbm` (monotonic LightGBM custom Kelly objective) and `gap_cat` (monotonic CatBoost custom Kelly objective). Baselines: `flat_threshold` (`f=0.02` when `edge>0`), `analytic_kelly` (`clip(0.25*edge/(1-ask), 0, 0.25)`), and `fbq250_head` (unaugmented 7-feature FBQ-250 monotonic LightGBM retrained in this script).
- Gap-stressed F1/F2 evaluation: K=5 MC gap draws per test row; logs and stakes averaged per row before date- and gid-clustered bootstrap.

## 2. Data and fixed chronological split

- Read-only derived parquets: `fs_parlay_legs.parquet` (NBA/NHL/NFL 80-99% prior slice) and `fs_parlay_forward_legs.parquet` (F3 real Kalshi asks, NBA/NHL). Nov 28-29 excluded in every year; zero `gid` overlap and strict chronology asserted.
- Source note: the prompt names `fbq215_real_ask_gap_tax.json`, which is not present. The existing FBQ-215 artifact `fbq215_real_ask_calibration_bridge.json` contains the empirical ask-gap distribution by price decile, sport, stat and cell; its `gap_by_price_decile` table is used for injection.

| Fold | Train seasons | Test season | n_train | n_test | Test by sport | Train window | Test window |
|---|---|---|---|---|---|---|---|
| F1 | 2023-24 | 2024-25 | 99641 | 112327 | NBA=110641, NFL=1610, NHL=76 | 2023-09-07 to 2024-04-16 | 2024-09-05 to 2025-04-13 |
| F2 | 2023-24,2024-25 | 2025-26 | 211968 | 107661 | NBA=105992, NFL=1598, NHL=71 | 2023-09-07 to 2025-04-13 | 2025-09-04 to 2026-04-12 |

## 3. Stage-1 calibration (frozen before Stage-2)

| Fold | Train OOF Brier | Train OOF ECE | Test Brier | Test Log-loss | Test ECE | FBQ-220 headline Brier | Calibration pass |
|---|---|---|---|---|---|---|---|
| F1 | 0.1064 | 0.0064 | 0.1026 | 0.3442 | 0.0050 | 0.1026 | True |
| F2 | 0.1042 | 0.0026 | 0.1005 | 0.3389 | 0.0009 | 0.1005 | True |

## 4. OOS F1/F2 results by policy (clean and gap-stressed)

### F1_clean

| Policy | n_bets | Mean f | Mean daily log-growth | Median daily log-growth | Sharpe (daily ann.) | Max drawdown | Fee-adj ROI |
|---|---|---|---|---|---|---|---|
| gap_lgbm | 112327 | 0.0226 | +0.285339 | +0.198597 | 7.5051 | 0.9583 | 0.0258 |
| gap_cat | 112327 | 0.0188 | -0.168220 | +0.010289 | -2.4690 | 1.0000 | -0.0009 |
| flat_threshold | 27194 | 0.0048 | +0.065792 | +0.055728 | 6.0086 | 0.5981 | 0.0246 |
| analytic_kelly | 27194 | 0.0089 | +0.243311 | +0.224501 | 9.9132 | 0.8477 | 0.0493 |
| fbq250_head | 112327 | 0.0276 | +0.339693 | +0.269861 | 6.7746 | 0.9771 | 0.0278 |

### F1_stress

| Policy | n_bets | Mean f | Mean daily log-growth | Median daily log-growth | Sharpe (daily ann.) | Max drawdown | Fee-adj ROI |
|---|---|---|---|---|---|---|---|
| gap_lgbm | 112327 | 0.0415 | +1.241579 | +1.084014 | 15.1466 | 0.9716 | 0.0722 |
| gap_cat | 112327 | 0.0223 | +0.560448 | +0.565585 | 6.5767 | 0.9995 | 0.0760 |
| flat_threshold | 32261 | 0.0057 | +0.188730 | +0.158385 | 16.6704 | 0.4359 | 0.0568 |
| analytic_kelly | 32261 | 0.0152 | +0.699736 | +0.606025 | 18.5601 | 0.7881 | 0.0851 |
| fbq250_head | 112327 | 0.0366 | +0.707407 | +0.680670 | 14.5472 | 0.8972 | 0.0399 |

### F2_clean

| Policy | n_bets | Mean f | Mean daily log-growth | Median daily log-growth | Sharpe (daily ann.) | Max drawdown | Fee-adj ROI |
|---|---|---|---|---|---|---|---|
| gap_lgbm | 107661 | 0.0342 | +0.500058 | +0.361588 | 8.0759 | 0.9395 | 0.0342 |
| gap_cat | 107661 | 0.0261 | +0.107288 | +0.117981 | 1.9046 | 0.9961 | 0.0170 |
| flat_threshold | 27983 | 0.0052 | +0.076647 | +0.073203 | 7.3772 | 0.5131 | 0.0269 |
| analytic_kelly | 27983 | 0.0113 | +0.286738 | +0.245859 | 11.4066 | 0.6389 | 0.0473 |
| fbq250_head | 107661 | 0.0365 | +0.529437 | +0.432975 | 8.0786 | 0.9518 | 0.0343 |

### F2_stress

| Policy | n_bets | Mean f | Mean daily log-growth | Median daily log-growth | Sharpe (daily ann.) | Max drawdown | Fee-adj ROI |
|---|---|---|---|---|---|---|---|
| gap_lgbm | 107661 | 0.0485 | +1.447672 | +1.406448 | 16.8832 | 0.9011 | 0.0718 |
| gap_cat | 107661 | 0.0301 | +0.931348 | +0.884445 | 12.0124 | 0.9728 | 0.0798 |
| flat_threshold | 32946 | 0.0061 | +0.196987 | +0.185252 | 17.9036 | 0.2725 | 0.0570 |
| analytic_kelly | 32946 | 0.0178 | +0.761565 | +0.735694 | 21.0052 | 0.5582 | 0.0811 |
| fbq250_head | 107661 | 0.0477 | +1.054519 | +0.903686 | 16.1198 | 0.8557 | 0.0487 |

## 5. Paired head-vs-baseline tests (date- and gid-clustered bootstrap, B=1000)

| Head | Mode | Metric | Baseline | Est delta | Date 95% CI | Date p(<=0) | Gid 95% CI | BH q | Holm q |
|---|---|---|---|---|---|---|---|---|---|
| gap_lgbm | F1_clean | lw | flat_threshold | +0.219547 | [+0.179734, +0.258576] | 0.0010 | [+0.000304, +0.000424] | 0.0046 | 0.1199 |
| gap_lgbm | F1_clean | sharpe | flat_threshold | +1.496502 | [+0.458719, +2.693039] | 0.0030 | [+0.332632, +1.752739] | 0.0128 | 0.2817 |
| gap_lgbm | F1_clean | lw | analytic_kelly | +0.042029 | [+0.014532, +0.070236] | 0.0030 | [+0.000024, +0.000115] | 0.0128 | 0.2817 |
| gap_lgbm | F1_clean | sharpe | analytic_kelly | -2.408116 | [-3.822537, -0.918730] | 1.0000 | [-2.264013, -0.701550] | 1.0000 | 1.0000 |
| gap_lgbm | F1_clean | lw | fbq250_head | -0.054353 | [-0.077230, -0.030960] | 1.0000 | [-0.000133, -0.000048] | 1.0000 | 1.0000 |
| gap_lgbm | F1_clean | sharpe | fbq250_head | +0.730447 | [-0.134189, +1.614292] | 0.0599 | [+0.039634, +1.049507] | 0.2398 | 1.0000 |
| gap_cat | F1_clean | lw | flat_threshold | -0.234012 | [-0.310596, -0.145866] | 1.0000 | [-0.000502, -0.000277] | 1.0000 | 1.0000 |
| gap_cat | F1_clean | sharpe | flat_threshold | -8.477564 | [-10.492963, -6.436011] | 1.0000 | [-5.863686, -3.827214] | 1.0000 | 1.0000 |
| gap_cat | F1_clean | lw | analytic_kelly | -0.411531 | [-0.483690, -0.327892] | 1.0000 | [-0.000779, -0.000582] | 1.0000 | 1.0000 |
| gap_cat | F1_clean | sharpe | analytic_kelly | -12.382182 | [-14.953224, -9.913918] | 1.0000 | [-8.503691, -6.214902] | 1.0000 | 1.0000 |
| gap_cat | F1_clean | lw | fbq250_head | -0.507912 | [-0.587331, -0.422801] | 1.0000 | [-0.000946, -0.000733] | 1.0000 | 1.0000 |
| gap_cat | F1_clean | sharpe | fbq250_head | -9.243619 | [-11.526354, -7.106374] | 1.0000 | [-6.456144, -4.176923] | 1.0000 | 1.0000 |
| gap_lgbm | F1_stress | lw | flat_threshold | +1.052849 | [+0.964408, +1.140921] | 0.0010 | [+0.001612, +0.001873] | 0.0046 | 0.1199 |
| gap_lgbm | F1_stress | sharpe | flat_threshold | -1.523771 | [-2.349968, -0.733946] | 1.0000 | [-1.728356, -0.861898] | 1.0000 | 1.0000 |
| gap_lgbm | F1_stress | lw | analytic_kelly | +0.541843 | [+0.482452, +0.606109] | 0.0010 | [+0.000797, +0.000997] | 0.0046 | 0.1199 |
| gap_lgbm | F1_stress | sharpe | analytic_kelly | -3.413471 | [-4.746596, -2.231166] | 1.0000 | [-3.434203, -2.174770] | 1.0000 | 1.0000 |
| gap_lgbm | F1_stress | lw | fbq250_head | +0.534173 | [+0.475136, +0.593851] | 0.0010 | [+0.000789, +0.000978] | 0.0046 | 0.1199 |
| gap_lgbm | F1_stress | sharpe | fbq250_head | +0.599482 | [-1.027307, +2.342147] | 0.2208 | [-0.539543, +1.126978] | 0.7160 | 1.0000 |
| gap_cat | F1_stress | lw | flat_threshold | +0.371718 | [+0.277236, +0.473133] | 0.0010 | [+0.000466, +0.000760] | 0.0046 | 0.1199 |
| gap_cat | F1_stress | sharpe | flat_threshold | -10.093695 | [-12.587489, -7.674123] | 1.0000 | [-7.152206, -5.406187] | 1.0000 | 1.0000 |
| gap_cat | F1_stress | lw | analytic_kelly | -0.139288 | [-0.217550, -0.055739] | 1.0000 | [-0.000351, -0.000114] | 1.0000 | 1.0000 |
| gap_cat | F1_stress | sharpe | analytic_kelly | -11.983395 | [-14.714535, -9.371942] | 1.0000 | [-8.760614, -6.812528] | 1.0000 | 1.0000 |
| gap_cat | F1_stress | lw | fbq250_head | -0.146959 | [-0.231821, -0.053596] | 0.9990 | [-0.000368, -0.000110] | 1.0000 | 1.0000 |
| gap_cat | F1_stress | sharpe | fbq250_head | -7.970441 | [-10.695260, -4.975853] | 1.0000 | [-5.871688, -3.453806] | 1.0000 | 1.0000 |
| gap_lgbm | F2_clean | lw | flat_threshold | +0.423412 | [+0.347163, +0.493081] | 0.0010 | [+0.000597, +0.000837] | 0.0046 | 0.1199 |
| gap_lgbm | F2_clean | sharpe | flat_threshold | +0.698729 | [-0.753232, +2.060757] | 0.1628 | [-0.207131, +1.162079] | 0.5888 | 1.0000 |
| gap_lgbm | F2_clean | lw | analytic_kelly | +0.213320 | [+0.159419, +0.262954] | 0.0010 | [+0.000274, +0.000447] | 0.0046 | 0.1199 |
| gap_lgbm | F2_clean | sharpe | analytic_kelly | -3.330720 | [-4.152601, -2.661946] | 1.0000 | [-2.114799, -1.350134] | 1.0000 | 1.0000 |
| gap_lgbm | F2_clean | lw | fbq250_head | -0.029379 | [-0.048628, -0.007416] | 0.9980 | [-0.000090, -0.000011] | 1.0000 | 1.0000 |
| gap_lgbm | F2_clean | sharpe | fbq250_head | -0.002666 | [-0.642659, +0.625137] | 0.5025 | [-0.530626, +0.212805] | 1.0000 | 1.0000 |
| gap_cat | F2_clean | lw | flat_threshold | +0.030642 | [-0.036409, +0.096669] | 0.1848 | [-0.000060, +0.000160] | 0.6337 | 1.0000 |
| gap_cat | F2_clean | sharpe | flat_threshold | -5.472526 | [-7.273462, -3.964541] | 1.0000 | [-3.404442, -2.000420] | 1.0000 | 1.0000 |
| gap_cat | F2_clean | lw | analytic_kelly | -0.179450 | [-0.236740, -0.124552] | 1.0000 | [-0.000393, -0.000219] | 1.0000 | 1.0000 |
| gap_cat | F2_clean | sharpe | analytic_kelly | -9.501974 | [-11.269176, -7.950785] | 1.0000 | [-5.647435, -4.177042] | 1.0000 | 1.0000 |
| gap_cat | F2_clean | lw | fbq250_head | -0.422149 | [-0.481699, -0.358285] | 1.0000 | [-0.000808, -0.000632] | 1.0000 | 1.0000 |
| gap_cat | F2_clean | sharpe | fbq250_head | -6.173920 | [-7.936463, -4.519384] | 1.0000 | [-4.132330, -2.509379] | 1.0000 | 1.0000 |
| gap_lgbm | F2_stress | lw | flat_threshold | +1.250685 | [+1.151151, +1.351522] | 0.0010 | [+0.001969, +0.002277] | 0.0046 | 0.1199 |
| gap_lgbm | F2_stress | sharpe | flat_threshold | -1.020343 | [-1.755439, -0.302491] | 0.9980 | [-1.143460, -0.533822] | 1.0000 | 1.0000 |
| gap_lgbm | F2_stress | lw | analytic_kelly | +0.686107 | [+0.618441, +0.755725] | 0.0010 | [+0.001048, +0.001273] | 0.0046 | 0.1199 |
| gap_lgbm | F2_stress | sharpe | analytic_kelly | -4.121907 | [-5.221652, -3.148746] | 1.0000 | [-3.013919, -2.241925] | 1.0000 | 1.0000 |
| gap_lgbm | F2_stress | lw | fbq250_head | +0.393153 | [+0.330039, +0.456623] | 0.0010 | [+0.000575, +0.000759] | 0.0046 | 0.1199 |
| gap_lgbm | F2_stress | sharpe | fbq250_head | +0.763443 | [-0.615203, +2.344168] | 0.1439 | [-0.359226, +1.003962] | 0.5395 | 1.0000 |
| gap_cat | F2_stress | lw | flat_threshold | +0.734361 | [+0.641045, +0.830610] | 0.0010 | [+0.001100, +0.001395] | 0.0046 | 0.1199 |
| gap_cat | F2_stress | sharpe | flat_threshold | -5.891213 | [-7.153912, -4.864772] | 1.0000 | [-3.991079, -3.062420] | 1.0000 | 1.0000 |
| gap_cat | F2_stress | lw | analytic_kelly | +0.169783 | [+0.103951, +0.239514] | 0.0010 | [+0.000175, +0.000392] | 0.0046 | 0.1199 |
| gap_cat | F2_stress | sharpe | analytic_kelly | -8.992777 | [-10.990409, -7.424882] | 1.0000 | [-5.956980, -4.743154] | 1.0000 | 1.0000 |
| gap_cat | F2_stress | lw | fbq250_head | -0.123171 | [-0.191989, -0.042439] | 0.9990 | [-0.000325, -0.000095] | 1.0000 | 1.0000 |
| gap_cat | F2_stress | sharpe | fbq250_head | -4.107428 | [-5.942443, -2.268176] | 1.0000 | [-3.264723, -1.506434] | 1.0000 | 1.0000 |
| gap_lgbm | F3 | lw | flat_threshold | -0.071866 | [-0.140946, -0.006194] | 0.9870 | [-0.000519, -0.000088] | 1.0000 | 1.0000 |
| gap_lgbm | F3 | sharpe | flat_threshold | -0.376639 | [-2.785970, +3.444223] | 0.4805 | [-1.840528, +1.277831] | 1.0000 | 1.0000 |
| gap_lgbm | F3 | lw | analytic_kelly | -0.061140 | [-0.114315, -0.008347] | 0.9920 | [-0.000421, -0.000095] | 1.0000 | 1.0000 |
| gap_lgbm | F3 | sharpe | analytic_kelly | -0.943144 | [-4.150003, +0.805278] | 0.8581 | [-1.303959, +0.225940] | 1.0000 | 1.0000 |
| gap_lgbm | F3 | lw | fbq250_head | +0.003284 | [-0.008827, +0.015295] | 0.2987 | [-0.000041, +0.000066] | 0.9191 | 1.0000 |
| gap_lgbm | F3 | sharpe | fbq250_head | -0.128840 | [-1.209837, +0.772863] | 0.6513 | [-0.461924, +0.235472] | 1.0000 | 1.0000 |
| gap_cat | F3 | lw | flat_threshold | -0.090369 | [-0.144684, -0.036563] | 0.9990 | [-0.000498, -0.000251] | 1.0000 | 1.0000 |
| gap_cat | F3 | sharpe | flat_threshold | -2.349028 | [-5.115433, +0.220374] | 0.9570 | [-3.696749, -0.327717] | 1.0000 | 1.0000 |
| gap_cat | F3 | lw | analytic_kelly | -0.079643 | [-0.126943, -0.033295] | 0.9990 | [-0.000438, -0.000226] | 1.0000 | 1.0000 |
| gap_cat | F3 | sharpe | analytic_kelly | -2.915533 | [-8.749268, +0.289543] | 0.9610 | [-3.962479, -0.606498] | 1.0000 | 1.0000 |
| gap_cat | F3 | lw | fbq250_head | -0.015219 | [-0.058959, +0.028573] | 0.7772 | [-0.000249, +0.000123] | 1.0000 | 1.0000 |
| gap_cat | F3 | sharpe | fbq250_head | -2.101229 | [-6.738938, +0.648143] | 0.9481 | [-3.567243, -0.236076] | 1.0000 | 1.0000 |

- Tests logged: 120; min p=0.0010; min BH q=0.0046; min Holm q=0.1199; BH q<=0.05: 28; Holm q<=0.05: 0.
- Positive est delta = sizing head better than baseline. BH + Holm applied across ALL logged tests (all modes, both metrics, both cluster types, all baselines).

## 6. F3 zero-refit Dec 2026 real-ask secondary check

F3 rows: 5055 (NBA=4567, NHL=488); p_cal Brier 0.1086, ECE 0.0151. Stage-1 refit on 2023-24..2025-26 with frozen F2 stack weights; Stage-2 trained on unique historical seasons 2023-24..2025-26 with K=5 gap injection and applied zero-refit to real Kalshi asks.

| Policy | n_bets | Mean f | Mean daily log-growth | Total log-growth | Sharpe (daily ann.) | Max drawdown | Fee-adj ROI |
|---|---|---|---|---|---|---|---|
| gap_lgbm | 5055 | 0.0150 | -0.084721 | -1.779132 | -4.3509 | 0.9250 | -0.0151 |
| gap_cat | 5055 | 0.0167 | -0.103224 | -2.167696 | -6.3232 | 0.9095 | -0.0228 |
| flat_threshold | 571 | 0.0023 | -0.012854 | -0.269940 | -3.9742 | 0.3018 | -0.0220 |
| analytic_kelly | 571 | 0.0039 | -0.023581 | -0.495194 | -3.4077 | 0.5546 | -0.0212 |
| fbq250_head | 5055 | 0.0157 | -0.088004 | -1.848092 | -4.2220 | 0.9335 | -0.0136 |

## 7. Pass/Fail gate

- **DEPLOYABLE FIX**: ask-gap-penalized head beats BOTH analytic 0.25x Kelly and unaugmented FBQ-250 on F1/F2 gap-stressed log-growth (date-clustered 95% CI > 0, BH q<=0.05) AND achieves non-negative/superior log-growth on F3 real asks zero-refit, without distorting Stage-1 calibration.
- **NO EDGE**: ask-gap injection fails to transfer to F3 real asks or degrades F1/F2 below analytic Kelly / unaugmented FBQ-250.

- `gap_lgbm`: deployable_fix=False (F1/F2+calibration pass=True, F3 non-negative/superior gate=False), calibration_ok=True, f3_gate_nonneg_superior=False.
  - F1 stress pass=True (lw_vs_analytic_kelly est=+0.541843 CI=[+0.482452, +0.606109] q=0.0046; lw_vs_fbq250_head est=+0.534173 CI=[+0.475136, +0.593851] q=0.0046) | F2 stress pass=True (lw_vs_analytic_kelly est=+0.686107 CI=[+0.618441, +0.755725] q=0.0046; lw_vs_fbq250_head est=+0.393153 CI=[+0.330039, +0.456623] q=0.0046)
  - F3: n_bets=5055, mean daily log-growth=-0.084721, total=-1.779132, ROI=-0.0151, nonnegative=False, superior_to_baselines=False.
- `gap_cat`: deployable_fix=False (F1/F2+calibration pass=False, F3 non-negative/superior gate=False), calibration_ok=True, f3_gate_nonneg_superior=False.
  - F1 stress pass=False (lw_vs_analytic_kelly est=-0.139288 CI=[-0.217550, -0.055739] q=1.0000; lw_vs_fbq250_head est=-0.146959 CI=[-0.231821, -0.053596] q=1.0000) | F2 stress pass=False (lw_vs_analytic_kelly est=+0.169783 CI=[+0.103951, +0.239514] q=0.0046; lw_vs_fbq250_head est=-0.123171 CI=[-0.191989, -0.042439] q=1.0000)
  - F3: n_bets=5055, mean daily log-growth=-0.103224, total=-2.167696, ROI=-0.0228, nonnegative=False, superior_to_baselines=False.
- **Verdict: NO EDGE**.

## 8. Mechanism and caveats

- Ask-gap injection exposes Stage-2 to real Kalshi ask realizations during training, so the monotone `-1` constraint on `ask_gap` can shrink stakes on high-gap quotes instead of only relying on proxy edge.
- Historical F1/F2 asks are sportsbook/consensus proxies, not executable Kalshi asks; gap-stressed results are model-based stress tests using the FBQ-215 empirical gap distribution.
- The FBQ-215 decile table is an external reference artifact built from Nov-Dec 2026 forward rows; it is used as a parametric reference gap distribution for F1/F2 stress and training augmentation. F3 real-ask rows are evaluated zero-refit with observed real asks.
- F3 `spread`/`dispersion` are median-filled because `fs_parlay_forward_legs` lacks those fields; leg correlation is not modeled in the unit-bankroll wealth path.

## 9. Artifacts

- `fbq266_ask_gap_penalized_monotonic_kelly_head.py`, `.json`, `.md`
- No raw prediction dumps retained.
