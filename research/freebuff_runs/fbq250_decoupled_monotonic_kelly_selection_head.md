# FBQ-250 — Decoupled Calibration + Monotonic-Constrained Differentiable Kelly Selection/Sizing Head

Generated: 2026-12-22T23:50:42. Study: FBQ-250. **Verdict: NO EDGE**.

## 1. Hypothesis and design

FBQ-226 showed that training a raw asymmetric tail-miss loss (`w_neg=4, gamma=2`) distorted predicted probabilities below the >=90% lock band after isotonic calibration, while FBQ-220 produced a deployable proper-scoring-rule stack. Hypothesis: keep Stage-1 probabilities strictly proper-scoring-rule calibrated (FBQ-220 stack, frozen before Stage-2), then train a Stage-2 sizing head `f(p_cal, ask, fee, edge, sigma_ens, spread, dispersion)` directly on fee-adjusted fractional-Kelly log-wealth with monotonicity `df/d(p_cal-ask-fee)>=0`, `df/d(sigma_ens)<=0`.

- Stage-1: FBQ-220 multi-family prior-fit stack (XGB + LGBM + CatBoost + residual-MLP), simplex Brier weights learned on nested date-blocked K=%d OOF predictions inside each training fold; frozen before Stage-2. `sigma_ens = std(p_xgb,p_lgbm,p_cat,p_mlp)`.
- Stage-2: `f` clipped to `[0, 0.25]`; exact Kalshi taker fee `ceil(0.07*p*(1-p)*100)/100`; `cost = ask + fee`; `r_net = (hit-cost)/cost`; objective `sum log(1+f*r_net) - 0.01*sum f^2`.
- Heads: (a) monotonic-constrained LightGBM custom objective with exact gradient and Hessian; (b) L2-regularized PyTorch MLP (`L2=1e-04`). Baselines: (c) flat stake `f=0.02` when `edge>0`; (d) analytical `clip(0.25*(p_cal-ask-fee)/(1-ask), 0, 0.25)`.
- `spread = |f_abs_spread|` (game spread magnitude), `dispersion = f_sd` (player stat dispersion). Both are median-filled on the forward F3 panel where absent (documented caveat).

## 2. Data and fixed chronological split

- Read-only derived parquets: `fs_parlay_legs.parquet` (NBA/NHL/NFL 80-99% prior slice, exact FBQ-220 builder/scored p_prior), `fs_parlay_forward_legs.parquet` (F3 real Kalshi asks, NBA/NHL). `fs_nba_base.parquet` and `fs_nhl_dataset.parquet` are inventoried in the FBQ-220 builder (their pregame fields are carried in the `f_*` columns). No SQLite was opened.
- Nov 28-29 excluded in every year; zero `gid` overlap and strict chronology asserted.

| Fold | Train seasons | Test season | n_train | n_test | Test by sport | Train window | Test window |
|---|---|---|---|---|---|---|---|
| F1 | 2023-24 | 2024-25 | 99641 | 112327 | NBA=110641, NFL=1610, NHL=76 | 2023-09-07 to 2024-04-16 | 2024-09-05 to 2025-04-13 |
| F2 | 2023-24,2024-25 | 2025-26 | 211968 | 107661 | NBA=105992, NFL=1598, NHL=71 | 2023-09-07 to 2025-04-13 | 2025-09-04 to 2026-04-12 |

## 3. Stage-1 calibration (frozen before Stage-2)

| Fold | Stack Brier weights (xgb/lgbm/cat/mlp) | Train OOF Brier | Train OOF ECE | Test Brier | Test Log-loss | Test ECE | FBQ-220 headline Brier | Calibration pass |
|---|---|---|---|---|---|---|---|---|
| F1 | 0.501 / 0.000 / 0.335 / 0.163 | 0.1064 | 0.0064 | 0.1026 | 0.3442 | 0.0050 | 0.1026 | True |
| F2 | 0.296 / 0.029 / 0.410 / 0.264 | 0.1042 | 0.0026 | 0.1005 | 0.3389 | 0.0009 | 0.1005 | True |

Stage-1 p_cal is not modified by Stage-2, so the FBQ-226 distortion mechanism is structurally removed; the table verifies calibration stays at the FBQ-220 level.

## 4. OOS F1/F2 results by policy (taker fees)

| Fold | Policy | n_bets | Mean f | Mean daily log-growth | Median daily log-growth | Sharpe (daily ann.) | Max drawdown | Bankroll from <redacted> | Ruin | Fee-adj ROI | ROI maker |
|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | mono_lgbm | 112327 | 0.0275 | +0.338030 | +0.246093 | 6.9603 | 0.9709 | 20212108534208124612379672576.0000 | False | 0.0275 | 0.0318 |
| F1 | torch_mlp | 112327 | 0.0131 | -0.124515 | -0.101688 | -8.3323 | 1.0000 | 0.0000 | True | -0.0148 | -0.0113 |
| F1 | flat_threshold | 27194 | 0.0048 | +0.065792 | +0.055728 | 6.0086 | 0.5981 | 2063467.6556 | False | 0.0246 | 0.0312 |
| F1 | analytic_kelly | 27194 | 0.0089 | +0.243311 | +0.224501 | 9.9132 | 0.8477 | 451174864467007504384.0000 | False | 0.0493 | 0.0550 |
| F2 | mono_lgbm | 107661 | 0.0367 | +0.524828 | +0.436237 | 7.9513 | 0.9516 | 5142549644845669684289228415335968557498368.0000 | False | 0.0340 | 0.0383 |
| F2 | torch_mlp | 107661 | 0.0110 | -0.026954 | -0.002821 | -2.3136 | 0.9963 | 0.0721 | False | -0.0032 | 0.0006 |
| F2 | flat_threshold | 27983 | 0.0052 | +0.076647 | +0.073203 | 7.3772 | 0.5131 | 12346693.7000 | False | 0.0269 | 0.0328 |
| F2 | analytic_kelly | 27983 | 0.0113 | +0.286738 | +0.245859 | 11.4066 | 0.6389 | 614883068579011413147648.0000 | False | 0.0473 | 0.0523 |

Daily log-growth = sum of `log(1 + f*r_net)` across test legs on each date; Sharpe annualizes the per-date series by sqrt(252). Ruin flag = bankroll from <redacted> touches below $0.01 or terminal below $0.01. Median log-growth per bet is in the JSON.

## 5. Paired head-vs-baseline tests (date- and gid-clustered bootstrap, B=1000)

| Head | Fold | Metric | Baseline | Est delta | Date 95% CI | Date p(<=0) | Gid 95% CI | BH q | Holm q |
|---|---|---|---|---|---|---|---|---|---|
| mono_lgbm | F1 | lw | flat_threshold | +0.272238 | [+0.220731, +0.324406] | 0.0010 | [+0.000374, +0.000531] | 0.0060 | 0.0480 |
| mono_lgbm | F1 | sharpe | flat_threshold | +0.951788 | [-0.253686, +2.249600] | 0.0759 | [-0.347883, +1.369668] | 0.4049 | 1.0000 |
| mono_lgbm | F1 | lw | analytic_kelly | +0.094719 | [+0.052092, +0.132622] | 0.0010 | [+0.000089, +0.000226] | 0.0060 | 0.0480 |
| mono_lgbm | F1 | sharpe | analytic_kelly | -2.952830 | [-4.648383, -1.537970] | 1.0000 | [-2.882420, -1.056122] | 1.0000 | 1.0000 |
| torch_mlp | F1 | lw | flat_threshold | -0.190307 | [-0.205706, -0.175430] | 1.0000 | [-0.000337, -0.000293] | 1.0000 | 1.0000 |
| torch_mlp | F1 | sharpe | flat_threshold | -14.340897 | [-16.982546, -11.973660] | 1.0000 | [-9.239420, -7.191172] | 1.0000 | 1.0000 |
| torch_mlp | F1 | lw | analytic_kelly | -0.367826 | [-0.396869, -0.336694] | 1.0000 | [-0.000648, -0.000570] | 1.0000 | 1.0000 |
| torch_mlp | F1 | sharpe | analytic_kelly | -18.245515 | [-21.695683, -15.200987] | 1.0000 | [-11.962907, -9.434912] | 1.0000 | 1.0000 |
| mono_lgbm | F2 | lw | flat_threshold | +0.448182 | [+0.370003, +0.521955] | 0.0010 | [+0.000639, +0.000882] | 0.0060 | 0.0480 |
| mono_lgbm | F2 | sharpe | flat_threshold | +0.574141 | [-1.153920, +2.426034] | 0.2687 | [-0.238883, +1.411882] | 1.0000 | 1.0000 |
| mono_lgbm | F2 | lw | analytic_kelly | +0.238090 | [+0.178280, +0.294551] | 0.0010 | [+0.000307, +0.000499] | 0.0060 | 0.0480 |
| mono_lgbm | F2 | sharpe | analytic_kelly | -3.455308 | [-4.709431, -2.468452] | 1.0000 | [-2.290869, -1.026114] | 1.0000 | 1.0000 |
| torch_mlp | F2 | lw | flat_threshold | -0.103600 | [-0.114207, -0.092631] | 1.0000 | [-0.000192, -0.000161] | 1.0000 | 1.0000 |
| torch_mlp | F2 | sharpe | flat_threshold | -9.690780 | [-11.935530, -7.916942] | 1.0000 | [-5.594063, -4.009438] | 1.0000 | 1.0000 |
| torch_mlp | F2 | lw | analytic_kelly | -0.313692 | [-0.341734, -0.286806] | 1.0000 | [-0.000573, -0.000494] | 1.0000 | 1.0000 |
| torch_mlp | F2 | sharpe | analytic_kelly | -13.720229 | [-16.470190, -11.815295] | 1.0000 | [-8.028839, -5.937114] | 1.0000 | 1.0000 |
| mono_lgbm | F3 | lw | flat_threshold | -0.095926 | [-0.179603, -0.005063] | 0.9810 | [-0.000685, -0.000131] | 1.0000 | 1.0000 |
| mono_lgbm | F3 | sharpe | flat_threshold | -0.559872 | [-3.367995, +3.637413] | 0.5564 | [-1.936768, +1.276841] | 1.0000 | 1.0000 |
| mono_lgbm | F3 | lw | analytic_kelly | -0.085200 | [-0.154700, -0.011248] | 0.9910 | [-0.000586, -0.000139] | 1.0000 | 1.0000 |
| mono_lgbm | F3 | sharpe | analytic_kelly | -1.126377 | [-3.561043, -0.030265] | 0.9790 | [-1.054949, -0.005645] | 1.0000 | 1.0000 |
| torch_mlp | F3 | lw | flat_threshold | -0.040598 | [-0.066846, -0.015671] | 1.0000 | [-0.000228, -0.000106] | 1.0000 | 1.0000 |
| torch_mlp | F3 | sharpe | flat_threshold | -2.173106 | [-5.253146, +0.462130] | 0.9461 | [-3.400323, -0.264263] | 1.0000 | 1.0000 |
| torch_mlp | F3 | lw | analytic_kelly | -0.029872 | [-0.051457, -0.007928] | 0.9990 | [-0.000177, -0.000064] | 1.0000 | 1.0000 |
| torch_mlp | F3 | sharpe | analytic_kelly | -2.739611 | [-8.881660, +0.708241] | 0.9351 | [-3.551998, -0.573885] | 1.0000 | 1.0000 |

- Tests logged: 48; min p=0.0010; min BH q=0.0060; min Holm q=0.0480; BH q<=0.05: 8; Holm q<=0.05: 8.
- Positive est delta = sizing head better than baseline. BH + Holm applied across ALL logged tests (F1/F2/F3, both cluster types, both metrics, both baselines).

## 6. F3 zero-refit Dec 2026 real-ask secondary check

F3 rows: 5055 (NBA=4567, NHL=488); p_cal Brier 0.1086, ECE 0.0151. Stage-1 was refit on 2023-24..2025-26 with frozen F2 stack weights; Stage-2 was refit on all historical OOF/test rows through 2025-26 and applied zero-refit to Dec 2026 real asks.

| Policy | n_bets | Mean daily log-growth | Sharpe (daily ann.) | Max drawdown | Bankroll from <redacted> | Ruin | Fee-adj ROI | ROI maker |
|---|---|---|---|---|---|---|---|---|
| mono_lgbm | 5055 | -0.108781 | -4.5341 | 0.9548 | 1.0184 | False | -0.0166 | -0.0155 |
| torch_mlp | 5055 | -0.053453 | -6.1473 | 0.7226 | 3.2546 | False | -0.0221 | -0.0208 |
| flat_threshold | 571 | -0.012854 | -3.9742 | 0.3018 | 7.6343 | False | -0.0220 | -0.0203 |
| analytic_kelly | 571 | -0.023581 | -3.4077 | 0.5546 | 6.0945 | False | -0.0212 | -0.0200 |

## 7. Pass/Fail gate

- **DEPLOYABLE FIX**: decoupled Kelly head beats BOTH flat-stake threshold and analytical 0.25x Kelly on OOS mean daily log-wealth AND Sharpe in BOTH F1 and F2, date-clustered 95% CI > 0, BH q<=0.05, without distorting Stage-1 calibration.
- **EDGE**: DEPLOYABLE FIX plus positive post-fee ROI and log-wealth on F3 real asks.
- **NO EDGE**: analytical fractional Kelly or flat threshold dominates the learned sizing head OOS.

- `mono_lgbm`: deployable_fix=False, edge=False, calibration_ok=True.
  - F1 pass=False (lw_vs_flat_threshold est=+0.272238 CI=[+0.220731, +0.324406] q=0.0060; sharpe_vs_flat_threshold est=+0.951788 CI=[-0.253686, +2.249600] q=0.4049; lw_vs_analytic_kelly est=+0.094719 CI=[+0.052092, +0.132622] q=0.0060; sharpe_vs_analytic_kelly est=-2.952830 CI=[-4.648383, -1.537970] q=1.0000) | F2 pass=False (lw_vs_flat_threshold est=+0.448182 CI=[+0.370003, +0.521955] q=0.0060; sharpe_vs_flat_threshold est=+0.574141 CI=[-1.153920, +2.426034] q=1.0000; lw_vs_analytic_kelly est=+0.238090 CI=[+0.178280, +0.294551] q=0.0060; sharpe_vs_analytic_kelly est=-3.455308 CI=[-4.709431, -2.468452] q=1.0000)
- `torch_mlp`: deployable_fix=False, edge=False, calibration_ok=True.
  - F1 pass=False (lw_vs_flat_threshold est=-0.190307 CI=[-0.205706, -0.175430] q=1.0000; sharpe_vs_flat_threshold est=-14.340897 CI=[-16.982546, -11.973660] q=1.0000; lw_vs_analytic_kelly est=-0.367826 CI=[-0.396869, -0.336694] q=1.0000; sharpe_vs_analytic_kelly est=-18.245515 CI=[-21.695683, -15.200987] q=1.0000) | F2 pass=False (lw_vs_flat_threshold est=-0.103600 CI=[-0.114207, -0.092631] q=1.0000; sharpe_vs_flat_threshold est=-9.690780 CI=[-11.935530, -7.916942] q=1.0000; lw_vs_analytic_kelly est=-0.313692 CI=[-0.341734, -0.286806] q=1.0000; sharpe_vs_analytic_kelly est=-13.720229 CI=[-16.470190, -11.815295] q=1.0000)
- **Verdict: NO EDGE**.

## 8. Mechanism and caveats

- Stage-2 directly optimizes the utility (log-wealth) that the trading policy actually realizes, while Stage-1 remains a strictly proper-scoring-rule probability estimator; this separates calibration from stake sizing, unlike FBQ-226's single-loss design.
- Monotonic LightGBM uses exact analytic gradient/Hessian of `-log(1+f*r_net) + lambda*f^2` through the sigmoid capacity transform; the test-grid monotonicity diagnostics are in the JSON.
- Historical F1/F2 asks are sportsbook/consensus proxies, so ROI is proxy-executable. F3 real-ask legs are NBA/NHL only (NCAAB has no historical feature panel for zero-refit); F3 `spread`/`dispersion` are median-filled because `fs_parlay_forward_legs` lacks those fields.
- Legs are treated as sequential unit-bankroll wagers with cap `f_max`; simultaneous same-day leg correlation is not modeled in the wealth path. Both policies share the same test rows and date grid.

## 9. Artifacts

- `fbq250_decoupled_monotonic_kelly_selection_head.py`, `.json`, `.md`
- `fbq250_work/` (empty or compact diagnostics only); no raw prediction dumps retained.
