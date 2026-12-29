# FBQ-030 — Custom ML objectives: log-loss vs focal vs asymmetric tail-miss vs direct EV & Kelly log-wealth

**Verdict: NO EDGE.** No custom objective produces a verified fee-adjusted out-of-sample edge that survives both the 2025-26 holdout and the Dec 2026 real Kalshi-ask forward test after date-clustered inference and Benjamini-Hochberg/Holm correction. The EV-policy objective has a positive 2025-26 top-decile point estimate (`+1.77%`, BH q `0.00053` for LightGBM; `+1.42%`, q `0.00463` for XGBoost) driven solely by NBA legs and derived/synthetic historical prices; it fails on the Dec 2026 real-ask NBA holdout (`-3.75%` LightGBM, `-3.60%` XGBoost top-decile ROI; direct policy ROI `-3.17%`, 95% CI `[-4.38%, -1.74%]`). Focal and tail-miss objectives worsen probability calibration and fee-adjusted ROI; the small high-probability bust-rate reduction from tail-miss weighting does not create a tradeable edge or a reliable deployable filter.

## Data and strict walk-forward splits

- Primary panel: `fs_parlay_legs.parquet` (integrated leg panel built in `fs_parlay_build.py` from `fs_nba_base.parquet`, NFL/NHL contract-feature tables, `fs_ncaab_features.parquet`, and read-only `odds_hist.db` derived data; 939,824 legs after excluding Nov 28-29). Four sports: NBA, NCAAB, NFL, NHL; seasons 2023-24, 2024-25, 2025-26 (NCAAB starts in 2024-25).
- Primary held-out 2025-26: train 2023-24 (NCAAB: first 80% of 2024-25 dates), chronological validation 2024-25 (NCAAB: last 20% dates), test 2025-26. Test rows: 324348 (NBA 255,624; NCAAB 33,432; NFL 29,168; NHL 6,124). To bound compute, fits used a seeded random subsample of 311992 training rows and the chronological last 20000 validation rows.
- Secondary 2024-25 holdout (LightGBM only): train first 80% of 2023-24 dates, val last 20%, test 2024-25 (NBA/NFL/NHL; NCAAB has no earlier training season). Test rows: 300652.
- Dec 2026 forward real-ask NBA: `fbq024_dec_legs.parquet` (Dec 1-16 2026 Kalshi asks, 7,146 complete legs, 13 dates, 66.5% with ask >= 0.80). Train 2023-24 + 2024-25 NBA, chronological val 2025-26, test Dec 2026. Features are the matched subset available in both historical and Dec legs (18 features: price, line, side, cushion, z-cushion, normal prior-miss, prior mean/sd, minute means/sds, minute rates, n_prior, empirical prior miss, market dummies).
- All fits exclude Nov 28-29. Zero future leakage: splits are strictly chronological, and no postgame columns are features. Fee on every leg uses the exact Kalshi taker formula `ceil(0.07 * p * (1-p) * 100) / 100` per $1 contract. ROI is aggregate net profit over aggregate contract cost. 95% CIs are date-clustered bootstrap (200 draws, seed 20261216). Multiplicity: 130 tests total (84 ROI tests) with BH q and Holm adjusted p across all primary/secondary/Dec cells and policy-direct/top-decile/high-prob bust tests.
- Tools: LightGBM 4.7.0, XGBoost 3.4.1, and a custom numpy residual MLP (input→24 ReLU→residual 24 ReLU block→1, Adam, train-median imputation and standardization). PyTorch is not installed in this environment, so the residual net implements the same residual architecture and custom gradients in numpy.
- Feature set for the primary rich panel: 51 features (market price/fair/vig/logit prices, line, alt distance, side, prior means/sds/ranges/minute-risk, rest/b2b/pace/DVP, NFL/NHL context, market and sport dummies).

## Objectives tested head-to-head

Same features, same splits, same evaluation across all objectives:

1. `logloss`: standard binary cross-entropy baseline.
2. `focal_g1`, `focal_g2`: focal loss with gamma = 1.0 and 2.0.
3. `tailmiss_w2`, `tailmiss_w4`, `tailmiss_w8`: weighted log-loss that multiplies the loss on false-positive busts (`y = 0`) on high-market-price legs (`ask >= 0.80`) by 2x, 4x, 8x.
4. `invvar`: log-loss weighted by `1 / (ask * (1 - ask))` (ask clipped to [0.02, 0.98], normalized to mean 1).
5. `invfee`: log-loss weighted by `1 / (max(fair - ask, 0) + fee + 0.01)`, normalized to mean 1.
6. `ev_policy`: smooth direct fee-adjusted EV surrogate. Train `w(x) = sigmoid(z) in [0, 1]` to maximize `sum w_i * (y_i - ask_i - fee_i) - 0.10 * sum w_i^2`.
7. `kelly_policy`: differentiable Kelly log-wealth. Train stake fraction `f(x) = 0.25 * sigmoid(z) in [0, 0.25]` to maximize `sum log(1 + f_i * r_i) - 0.05 * sum f_i^2` with `r_i = (y_i - ask_i - fee_i) / ask_i`.

Learners: LightGBM custom `fobj` grad/hess (70 max rounds, lr 0.15, 15 leaves), XGBoost custom `obj` grad/hess (70 max rounds, lr 0.15, depth 3, hist), and the numpy residual net (6 epochs, batch 16384, lr 0.012). Selection rule for comparable ROI: top decile (top 10%) by model score — `p_model - ask - fee` for probability models, `w` for EV policy, `f` for Kelly. Also reported: top-decile by predicted probability (high-confidence selection) and the policy's direct all-legs staked ROI/log-wealth.

## Primary held-out 2025-26 (all sports, 324,348 legs)

| Model | Learner | n top decile | Top-decile ROI | 95% date CI | BH q | Bust rate | High-prob n | High-prob bust | Sharpe | Terminal log-wealth (flat $1000) |
|---|---|---:|---:|---|---:|---:|---:|---:|---:|---:|
| logloss | lgb | 32435 | +0.67% | [-0.11%, +1.56%] | 0.1568 | 0.2717 | 9900 | 0.1121 | -2.21 | 0.143 |
| logloss | xgb | 32435 | +0.79% | [-0.14%, +1.50%] | 0.09386 | 0.2777 | 8794 | 0.1064 | -2.22 | 0.164 |
| logloss | rn | 32435 | -4.72% | [-5.96%, -3.51%] | 2.811e-14 | 0.4313 | 2352 | 0.1446 | -6.67 | -2.141 |
| focal_g1 | lgb | 33037 | -9.63% | [-10.62%, -8.57%] | 2.617e-70 | 0.5603 | 250 | 0.0920 | -13.76 | -27.631 |
| focal_g1 | xgb | 33245 | -10.43% | [-11.68%, -9.36%] | 8.738e-73 | 0.5687 | 0 | — | -15.46 | -27.631 |
| focal_g1 | rn | 32435 | -10.41% | [-11.36%, -9.36%] | 4.92e-89 | 0.5493 | 7 | 0.0000 | -14.15 | -27.631 |
| focal_g2 | lgb | 32435 | -10.51% | [-11.58%, -9.41%] | 2.416e-70 | 0.5794 | 0 | — | -15.68 | -27.631 |
| focal_g2 | xgb | 33221 | -11.22% | [-12.45%, -10.15%] | 3.044e-85 | 0.5820 | 0 | — | -17.41 | -27.631 |
| focal_g2 | rn | 32435 | -11.01% | [-11.94%, -10.01%] | 1.326e-103 | 0.5616 | 0 | — | -13.74 | -27.631 |
| tailmiss_w2 | lgb | 32435 | -0.87% | [-1.70%, -0.03%] | 0.08536 | 0.3599 | 88 | 0.0909 | -2.40 | -0.194 |
| tailmiss_w2 | xgb | 32435 | -0.62% | [-1.60%, +0.22%] | 0.2603 | 0.3518 | 29 | 0.0345 | -3.09 | -0.137 |
| tailmiss_w2 | rn | 32435 | -6.50% | [-7.65%, -5.45%] | 3.987e-29 | 0.4799 | 264 | 0.1288 | -6.75 | -27.631 |
| tailmiss_w4 | lgb | 32435 | -2.16% | [-3.29%, -1.27%] | 8.493e-05 | 0.4091 | 0 | — | -2.51 | -0.525 |
| tailmiss_w4 | xgb | 32435 | -1.99% | [-2.81%, -1.13%] | 6.035e-05 | 0.3971 | 1 | 0.0000 | -4.83 | -0.486 |
| tailmiss_w4 | rn | 32435 | -7.31% | [-8.34%, -6.21%] | 5.55e-40 | 0.4982 | 5 | 0.2000 | -6.11 | -27.631 |
| tailmiss_w8 | lgb | 32435 | -3.04% | [-3.91%, -1.95%] | 2.617e-09 | 0.4302 | 0 | — | -3.33 | -0.819 |
| tailmiss_w8 | xgb | 32435 | -1.91% | [-2.80%, -0.81%] | 0.0003596 | 0.4070 | 0 | — | -4.04 | -0.451 |
| tailmiss_w8 | rn | 32435 | -7.52% | [-8.45%, -6.44%] | 1.268e-47 | 0.5059 | 0 | — | -9.82 | -27.631 |
| invvar | lgb | 32435 | +0.33% | [-0.38%, +1.10%] | 0.482 | 0.2522 | 12225 | 0.0863 | -3.52 | 0.076 |
| invvar | xgb | 32435 | +0.45% | [-0.34%, +1.38%] | 0.4206 | 0.2656 | 11049 | 0.1002 | -2.47 | 0.098 |
| invvar | rn | 32435 | -5.02% | [-6.12%, -4.01%] | 1.42e-18 | 0.4594 | 346 | 0.1879 | -4.84 | -2.233 |
| invfee | lgb | 32478 | +0.75% | [-0.06%, +1.39%] | 0.0918 | 0.2552 | 12742 | 0.1141 | -0.09 | 0.161 |
| invfee | xgb | 32435 | +0.84% | [-0.01%, +1.76%] | 0.1232 | 0.2668 | 10362 | 0.1068 | -1.52 | 0.176 |
| invfee | rn | 32435 | -4.75% | [-6.00%, -3.54%] | 2.826e-14 | 0.4299 | 1967 | 0.1439 | -6.94 | -2.214 |
| ev_policy | lgb | 32435 | +1.77% | [+0.86%, +2.68%] | 0.0005311 | 0.2249 | 11851 | 0.0823 | 0.67 | 0.356 |
| ev_policy | xgb | 32436 | +1.42% | [+0.63%, +2.39%] | 0.004627 | 0.2310 | 10421 | 0.0982 | 2.48 | 0.294 |
| ev_policy | rn | 32442 | -1.78% | [-2.77%, -0.72%] | 0.001856 | 0.2461 | 11849 | 0.1286 | -3.54 | -0.568 |
| kelly_policy | lgb | 61156 | -1.12% | [-1.41%, -0.80%] | 6.103e-13 | 0.0737 | 59063 | 0.0698 | -7.61 | -0.998 |
| kelly_policy | xgb | 44887 | -0.59% | [-0.84%, -0.26%] | 0.0005764 | 0.0731 | 43718 | 0.0702 | -4.63 | -0.282 |
| kelly_policy | rn | 32435 | -1.40% | [-2.37%, -0.40%] | 0.005445 | 0.1754 | 18913 | 0.1079 | -1.45 | -0.467 |

## Dec 2026 forward real Kalshi asks (NBA, 7,146 legs, 13 dates)

| Model | Learner | n top decile | Top-decile ROI | 95% date CI | BH q | Bust rate | High-prob n | High-prob bust | Sharpe | Terminal log-wealth (flat $1000) |
|---|---|---:|---:|---|---:|---:|---:|---:|---:|---:|
| logloss | lgb | 715 | -1.64% | [-6.01%, +2.38%] | 0.5492 | 0.2154 | 342 | 0.1608 | 1.51 | -0.009 |
| logloss | xgb | 715 | -2.95% | [-8.09%, +2.27%] | 0.3583 | 0.2364 | 317 | 0.1546 | -2.55 | -0.016 |
| logloss | rn | 715 | -4.34% | [-8.14%, -1.30%] | 0.03116 | 0.2657 | 202 | 0.1931 | 0.36 | -0.024 |
| focal_g1 | lgb | 716 | -3.96% | [-6.93%, -1.30%] | 0.007597 | 0.3017 | 86 | 0.1512 | -4.60 | -0.020 |
| focal_g1 | xgb | 715 | -0.60% | [-3.79%, +2.95%] | 0.7589 | 0.2895 | 73 | 0.1096 | -1.03 | -0.003 |
| focal_g1 | rn | 715 | -2.94% | [-6.81%, +0.54%] | 0.164 | 0.2671 | 200 | 0.1600 | 2.81 | -0.016 |
| focal_g2 | lgb | 716 | -0.63% | [-6.21%, +2.95%] | 0.7881 | 0.3101 | 0 | — | -3.57 | -0.003 |
| focal_g2 | xgb | 715 | -0.38% | [-3.76%, +2.54%] | 0.8268 | 0.3063 | 8 | 0.2500 | -4.86 | -0.002 |
| focal_g2 | rn | 715 | -2.27% | [-5.01%, +1.05%] | 0.1902 | 0.2657 | 197 | 0.1168 | 4.73 | -0.012 |
| tailmiss_w2 | lgb | 715 | -6.16% | [-11.43%, -3.32%] | 0.007597 | 0.3147 | 0 | — | -10.30 | -0.032 |
| tailmiss_w2 | xgb | 715 | -1.47% | [-7.16%, +2.36%] | 0.6113 | 0.2867 | 3 | 0.0000 | 2.26 | -0.007 |
| tailmiss_w2 | rn | 715 | -6.00% | [-10.66%, -2.72%] | 0.006381 | 0.2951 | 161 | 0.1801 | 0.13 | -0.032 |
| tailmiss_w4 | lgb | 715 | -6.10% | [-12.06%, -2.11%] | 0.05007 | 0.3231 | 0 | — | -8.45 | -0.031 |
| tailmiss_w4 | xgb | 715 | -4.69% | [-8.84%, -1.76%] | 0.01317 | 0.3119 | 0 | — | -0.13 | -0.024 |
| tailmiss_w4 | rn | 715 | -3.98% | [-6.59%, -1.30%] | 0.01667 | 0.2979 | 95 | 0.1368 | -0.93 | -0.020 |
| tailmiss_w8 | lgb | 715 | -4.97% | [-11.62%, -0.12%] | 0.1568 | 0.3091 | 0 | — | -4.30 | -0.025 |
| tailmiss_w8 | xgb | 715 | -7.07% | [-11.13%, -4.59%] | 8.226e-05 | 0.3217 | 0 | — | -2.29 | -0.036 |
| tailmiss_w8 | rn | 715 | -2.52% | [-5.80%, +0.71%] | 0.1397 | 0.2979 | 62 | 0.0806 | 2.08 | -0.013 |
| invvar | lgb | 717 | -2.18% | [-5.59%, +2.54%] | 0.3583 | 0.2469 | 250 | 0.1920 | 1.15 | -0.012 |
| invvar | xgb | 715 | -1.00% | [-5.59%, +3.21%] | 0.7133 | 0.2378 | 272 | 0.1691 | -1.13 | -0.005 |
| invvar | rn | 715 | -3.62% | [-6.87%, +0.05%] | 0.08727 | 0.2741 | 162 | 0.2160 | -1.98 | -0.019 |
| invfee | lgb | 715 | -2.67% | [-6.79%, +0.92%] | 0.261 | 0.2182 | 367 | 0.1689 | -1.04 | -0.015 |
| invfee | xgb | 715 | -1.90% | [-6.32%, +3.66%] | 0.5454 | 0.2308 | 298 | 0.1544 | 0.63 | -0.010 |
| invfee | rn | 715 | -4.10% | [-8.51%, -0.81%] | 0.1037 | 0.2713 | 162 | 0.2037 | -0.33 | -0.022 |
| ev_policy | lgb | 715 | -3.75% | [-7.09%, -1.09%] | 0.04541 | 0.1734 | 507 | 0.1223 | -8.31 | -0.023 |
| ev_policy | xgb | 716 | -3.60% | [-5.51%, -1.55%] | 0.001731 | 0.1802 | 494 | 0.1255 | -5.67 | -0.022 |
| ev_policy | rn | 715 | -1.00% | [-4.96%, +2.09%] | 0.6681 | 0.1706 | 464 | 0.1444 | -1.80 | -0.006 |
| kelly_policy | lgb | 715 | -0.61% | [-4.28%, +2.87%] | 0.7686 | 0.1021 | 675 | 0.0933 | -3.15 | -0.004 |
| kelly_policy | xgb | 789 | -0.68% | [-3.59%, +2.50%] | 0.7133 | 0.0951 | 770 | 0.0935 | -3.22 | -0.005 |
| kelly_policy | rn | 715 | -0.86% | [-4.51%, +3.69%] | 0.7144 | 0.1077 | 650 | 0.1015 | 2.33 | -0.005 |

## Secondary held-out 2024-25 (NBA/NFL/NHL, LightGBM only, 300,660 legs)

| Model | Learner | n top decile | Top-decile ROI | 95% date CI | BH q | Bust rate | High-prob n | High-prob bust | Sharpe | Terminal log-wealth (flat $1000) |
|---|---|---:|---:|---|---:|---:|---:|---:|---:|---:|
| logloss | lgb | 30066 | +0.26% | [-0.62%, +1.13%] | 0.6602 | 0.2937 | 6996 | 0.1312 | -1.66 | 0.053 |
| focal_g1 | lgb | 30066 | -9.56% | [-10.71%, -8.23%] | 8.859e-51 | 0.5560 | 0 | — | -11.81 | -27.631 |
| focal_g2 | lgb | 30844 | -10.97% | [-12.31%, -9.89%] | 7.518e-72 | 0.5644 | 0 | — | -14.82 | -27.631 |
| tailmiss_w2 | lgb | 30066 | -1.02% | [-1.96%, -0.01%] | 0.05823 | 0.3635 | 164 | 0.0427 | -1.91 | -0.213 |
| tailmiss_w4 | lgb | 30068 | -2.80% | [-3.76%, -1.74%] | 2.117e-07 | 0.4024 | 0 | — | -4.09 | -0.693 |
| tailmiss_w8 | lgb | 30066 | -3.66% | [-4.89%, -2.57%] | 1.53e-09 | 0.4295 | 0 | — | -4.98 | -0.993 |
| invvar | lgb | 30066 | -1.72% | [-2.73%, -0.56%] | 0.00431 | 0.3357 | 5389 | 0.1173 | -2.94 | -0.415 |
| invfee | lgb | 30066 | +1.42% | [+0.59%, +2.27%] | 0.002908 | 0.2658 | 9387 | 0.1188 | -0.07 | 0.263 |
| ev_policy | lgb | 30066 | +1.42% | [+0.30%, +2.32%] | 0.01103 | 0.2367 | 9263 | 0.0845 | -0.88 | 0.274 |
| kelly_policy | lgb | 49787 | -1.33% | [-1.70%, -0.96%] | 1.263e-10 | 0.0717 | 49061 | 0.0704 | -3.38 | -0.957 |

## Direct policy objectives (all test legs staked by w or f)

| Dataset | Model | Learner | Direct policy ROI | 95% date CI | Mean stake | Sum-log-wealth | Flat-$1000 log-wealth |
|---|---|---|---:|---|---:|---:|---:|
| 2025-26_all | ev_policy | lgb | -3.75% | [-4.04%, -3.48%] | 0.2567 | -9441.386 | -27.631 |
| 2025-26_all | ev_policy | xgb | -3.81% | [-4.09%, -3.54%] | 0.2540 | -9309.107 | -27.631 |
| 2025-26_all | ev_policy | rn | -0.89% | [-2.24%, +0.48%] | 0.0001 | -0.451 | -0.000 |
| 2025-26_all | kelly_policy | lgb | -3.79% | [-4.08%, -3.53%] | 0.1054 | -2371.005 | -2.839 |
| 2025-26_all | kelly_policy | xgb | -3.79% | [-4.09%, -3.53%] | 0.1052 | -2367.874 | -2.831 |
| 2025-26_all | kelly_policy | rn | -0.59% | [-1.76%, +0.55%] | 0.0001 | -0.176 | -0.000 |
| 2024-25_all | ev_policy | lgb | -3.44% | [-3.82%, -3.11%] | 0.2554 | -7726.532 | -27.631 |
| 2024-25_all | kelly_policy | lgb | -3.56% | [-3.93%, -3.24%] | 0.1065 | -2014.346 | -1.912 |
| Dec2026_NBA_realask | ev_policy | lgb | -3.17% | [-4.38%, -1.74%] | 0.2657 | -128.451 | -0.051 |
| Dec2026_NBA_realask | ev_policy | xgb | -3.17% | [-4.40%, -1.75%] | 0.2662 | -128.307 | -0.052 |
| Dec2026_NBA_realask | ev_policy | rn | +1.05% | [-3.17%, +5.39%] | 0.0002 | 0.019 | 0.000 |
| Dec2026_NBA_realask | kelly_policy | lgb | -3.14% | [-4.39%, -1.71%] | 0.1141 | -36.499 | -0.022 |
| Dec2026_NBA_realask | kelly_policy | xgb | -3.14% | [-4.40%, -1.71%] | 0.1139 | -36.453 | -0.022 |
| Dec2026_NBA_realask | kelly_policy | rn | -1.45% | [-5.31%, +2.92%] | 0.0001 | -0.013 | -0.000 |

## Probability quality (Brier, log-loss, AUC) and buy-all-legs fee ROI

| Dataset | Model | Learner | Brier | Log-loss | AUC | All-legs ROI (fee-adj) |
|---|---|---|---:|---:|---:|---:|
| 2025-26_all | logloss | lgb | 0.1764 | 0.5223 | 0.7522 | -4.14% |
| 2025-26_all | logloss | xgb | 0.1764 | 0.5222 | 0.7520 | -4.14% |
| 2025-26_all | logloss | rn | 0.1813 | 0.5348 | 0.7387 | -4.14% |
| 2025-26_all | focal_g1 | lgb | 0.1838 | 0.5466 | 0.7507 | -4.14% |
| 2025-26_all | focal_g1 | xgb | 0.1838 | 0.5469 | 0.7508 | -4.14% |
| 2025-26_all | focal_g1 | rn | 0.1920 | 0.5672 | 0.7222 | -4.14% |
| 2025-26_all | focal_g2 | lgb | 0.1962 | 0.5795 | 0.7489 | -4.14% |
| 2025-26_all | focal_g2 | xgb | 0.1956 | 0.5779 | 0.7499 | -4.14% |
| 2025-26_all | focal_g2 | rn | 0.2036 | 0.5957 | 0.7048 | -4.14% |
| 2025-26_all | tailmiss_w2 | lgb | 0.1790 | 0.5313 | 0.7481 | -4.14% |
| 2025-26_all | tailmiss_w2 | xgb | 0.1790 | 0.5311 | 0.7475 | -4.14% |
| 2025-26_all | tailmiss_w2 | rn | 0.1848 | 0.5463 | 0.7332 | -4.14% |
| 2025-26_all | tailmiss_w4 | lgb | 0.1913 | 0.5638 | 0.7174 | -4.14% |
| 2025-26_all | tailmiss_w4 | xgb | 0.1906 | 0.5616 | 0.7166 | -4.14% |
| 2025-26_all | tailmiss_w4 | rn | 0.1952 | 0.5747 | 0.7155 | -4.14% |
| 2025-26_all | tailmiss_w8 | lgb | 0.2183 | 0.6233 | 0.6128 | -4.14% |
| 2025-26_all | tailmiss_w8 | xgb | 0.2185 | 0.6240 | 0.6129 | -4.14% |
| 2025-26_all | tailmiss_w8 | rn | 0.2207 | 0.6323 | 0.6232 | -4.14% |
| 2025-26_all | invvar | lgb | 0.1764 | 0.5226 | 0.7520 | -4.14% |
| 2025-26_all | invvar | xgb | 0.1764 | 0.5222 | 0.7522 | -4.14% |
| 2025-26_all | invvar | rn | 0.1834 | 0.5398 | 0.7286 | -4.14% |
| 2025-26_all | invfee | lgb | 0.1765 | 0.5223 | 0.7517 | -4.14% |
| 2025-26_all | invfee | xgb | 0.1763 | 0.5221 | 0.7522 | -4.14% |
| 2025-26_all | invfee | rn | 0.1813 | 0.5344 | 0.7390 | -4.14% |
| 2024-25_all | logloss | lgb | 0.1695 | 0.5063 | 0.7531 | -3.85% |
| 2024-25_all | focal_g1 | lgb | 0.1806 | 0.5425 | 0.7526 | -3.85% |
| 2024-25_all | focal_g2 | lgb | 0.1908 | 0.5678 | 0.7493 | -3.85% |
| 2024-25_all | tailmiss_w2 | lgb | 0.1725 | 0.5169 | 0.7498 | -3.85% |
| 2024-25_all | tailmiss_w4 | lgb | 0.1868 | 0.5549 | 0.7151 | -3.85% |
| 2024-25_all | tailmiss_w8 | lgb | 0.2147 | 0.6159 | 0.6107 | -3.85% |
| 2024-25_all | invvar | lgb | 0.1694 | 0.5063 | 0.7541 | -3.85% |
| 2024-25_all | invfee | lgb | 0.1694 | 0.5057 | 0.7537 | -3.85% |
| Dec2026_NBA_realask | logloss | lgb | 0.1407 | 0.4480 | 0.6605 | -3.26% |
| Dec2026_NBA_realask | logloss | xgb | 0.1404 | 0.4471 | 0.6625 | -3.26% |
| Dec2026_NBA_realask | logloss | rn | 0.1471 | 0.4662 | 0.6193 | -3.26% |
| Dec2026_NBA_realask | focal_g1 | lgb | 0.1541 | 0.4873 | 0.6479 | -3.26% |
| Dec2026_NBA_realask | focal_g1 | xgb | 0.1527 | 0.4837 | 0.6651 | -3.26% |
| Dec2026_NBA_realask | focal_g1 | rn | 0.1639 | 0.5097 | 0.6166 | -3.26% |
| Dec2026_NBA_realask | focal_g2 | lgb | 0.1720 | 0.5311 | 0.6548 | -3.26% |
| Dec2026_NBA_realask | focal_g2 | xgb | 0.1703 | 0.5266 | 0.6494 | -3.26% |
| Dec2026_NBA_realask | focal_g2 | rn | 0.1804 | 0.5476 | 0.6056 | -3.26% |
| Dec2026_NBA_realask | tailmiss_w2 | lgb | 0.1464 | 0.4661 | 0.6340 | -3.26% |
| Dec2026_NBA_realask | tailmiss_w2 | xgb | 0.1467 | 0.4669 | 0.6260 | -3.26% |
| Dec2026_NBA_realask | tailmiss_w2 | rn | 0.1529 | 0.4826 | 0.6083 | -3.26% |
| Dec2026_NBA_realask | tailmiss_w4 | lgb | 0.1742 | 0.5328 | 0.5199 | -3.26% |
| Dec2026_NBA_realask | tailmiss_w4 | xgb | 0.1752 | 0.5355 | 0.5106 | -3.26% |
| Dec2026_NBA_realask | tailmiss_w4 | rn | 0.1709 | 0.5266 | 0.5898 | -3.26% |
| Dec2026_NBA_realask | tailmiss_w8 | lgb | 0.2359 | 0.6629 | 0.4521 | -3.26% |
| Dec2026_NBA_realask | tailmiss_w8 | xgb | 0.2402 | 0.6721 | 0.4468 | -3.26% |
| Dec2026_NBA_realask | tailmiss_w8 | rn | 0.2498 | 0.6942 | 0.5508 | -3.26% |
| Dec2026_NBA_realask | invvar | lgb | 0.1402 | 0.4467 | 0.6659 | -3.26% |
| Dec2026_NBA_realask | invvar | xgb | 0.1404 | 0.4472 | 0.6622 | -3.26% |
| Dec2026_NBA_realask | invvar | rn | 0.1437 | 0.4580 | 0.6297 | -3.26% |
| Dec2026_NBA_realask | invfee | lgb | 0.1410 | 0.4491 | 0.6576 | -3.26% |
| Dec2026_NBA_realask | invfee | xgb | 0.1407 | 0.4480 | 0.6603 | -3.26% |
| Dec2026_NBA_realask | invfee | rn | 0.1461 | 0.4640 | 0.6172 | -3.26% |

## High-confidence selection: top-10% predicted probability, bust rate and high-prob bust rate (LightGBM)

| Dataset | Model | Learner | Top-10% prob n | Top-10% prob ROI | Top-10% prob bust | High-prob n | High-prob bust |
|---|---|---|---:|---:|---:|---:|---:|
| 2025-26_all | logloss | lgb | 32434 | -2.08% | 0.0301 | 32434 | 0.0301 |
| 2025-26_all | focal_g1 | lgb | 32434 | -1.76% | 0.0315 | 32434 | 0.0315 |
| 2025-26_all | focal_g2 | lgb | 32434 | -2.20% | 0.0324 | 32434 | 0.0324 |
| 2025-26_all | tailmiss_w2 | lgb | 32434 | -2.03% | 0.0302 | 32434 | 0.0302 |
| 2025-26_all | tailmiss_w4 | lgb | 32434 | -2.00% | 0.0306 | 32434 | 0.0306 |
| 2025-26_all | tailmiss_w8 | lgb | 32434 | -1.76% | 0.0549 | 27352 | 0.0275 |
| 2025-26_all | invvar | lgb | 32434 | -1.91% | 0.0306 | 32434 | 0.0306 |
| 2025-26_all | invfee | lgb | 32434 | -2.01% | 0.0302 | 32434 | 0.0302 |
| 2024-25_all | logloss | lgb | 30065 | -2.00% | 0.0278 | 30065 | 0.0278 |
| 2024-25_all | focal_g1 | lgb | 30065 | -2.10% | 0.0290 | 30065 | 0.0290 |
| 2024-25_all | focal_g2 | lgb | 30065 | -1.65% | 0.0312 | 30065 | 0.0312 |
| 2024-25_all | tailmiss_w2 | lgb | 30065 | -1.81% | 0.0272 | 30065 | 0.0272 |
| 2024-25_all | tailmiss_w4 | lgb | 30065 | -1.78% | 0.0273 | 30065 | 0.0273 |
| 2024-25_all | tailmiss_w8 | lgb | 30065 | -1.55% | 0.0293 | 29443 | 0.0269 |
| 2024-25_all | invvar | lgb | 30065 | -1.86% | 0.0279 | 30065 | 0.0279 |
| 2024-25_all | invfee | lgb | 30065 | -1.91% | 0.0280 | 30065 | 0.0280 |
| Dec2026_NBA_realask | logloss | lgb | 714 | -5.11% | 0.0840 | 714 | 0.0840 |
| Dec2026_NBA_realask | focal_g1 | lgb | 714 | -5.30% | 0.0882 | 714 | 0.0882 |
| Dec2026_NBA_realask | focal_g2 | lgb | 714 | -4.88% | 0.0826 | 714 | 0.0826 |
| Dec2026_NBA_realask | tailmiss_w2 | lgb | 714 | -5.29% | 0.0854 | 714 | 0.0854 |
| Dec2026_NBA_realask | tailmiss_w4 | lgb | 714 | -4.32% | 0.0882 | 658 | 0.0775 |
| Dec2026_NBA_realask | tailmiss_w8 | lgb | 714 | -3.81% | 0.2003 | 174 | 0.0690 |
| Dec2026_NBA_realask | invvar | lgb | 714 | -4.25% | 0.0770 | 714 | 0.0770 |
| Dec2026_NBA_realask | invfee | lgb | 714 | -4.75% | 0.0812 | 714 | 0.0812 |

## EV-policy per-sport breakdown, 2025-26

| Learner | Sport | n top decile | Top-decile ROI | 95% date CI | Bust rate |
|---|---|---:|---:|---|---:|
| lgb | NBA | 25564 | +2.13% | [+1.28%, +3.21%] | 0.2177 |
| lgb | NCAAB | 4430 | -7.62% | [-8.95%, -6.33%] | 0.4993 |
| lgb | NFL | 2917 | -10.67% | [-15.30%, -5.82%] | 0.5358 |
| lgb | NHL | 767 | -16.42% | [-24.53%, -8.28%] | 0.6558 |
| xgb | NBA | 25573 | +1.82% | [+0.84%, +2.94%] | 0.2410 |
| xgb | NCAAB | 3881 | -8.34% | [-10.53%, -5.98%] | 0.5120 |
| xgb | NFL | 3055 | -9.95% | [-12.92%, -7.24%] | 0.5224 |
| xgb | NHL | 704 | -15.83% | [-24.45%, -7.98%] | 0.6562 |

## Findings

1. **No custom objective beats the baseline consistently OOS.** Log-loss LightGBM/XGBoost top-decile 2025-26 ROI is `+0.67%` (CI `[-0.11%, +1.56%]`, BH q 0.112) and `+0.79%` (`[-0.14%, +1.50%]`, q 0.062); both include zero after fees. On Dec 2026 real asks both are negative (`-1.64%` LightGBM, `-2.95%` XGBoost top decile). Focal gamma 1/2 and tail-miss weights 2/4/8 all have negative 2025-26 top-decile ROI with CIs below zero for almost every learner, and focal loss also worsens Brier (0.184-0.196 vs 0.176 baseline) and log-loss (0.547-0.596 vs 0.522 baseline).
2. **The only positive BH-significant ROI cells are the EV policy on historical NBA synthetic/derived prices, and they do not replicate on real asks.** 2025-26 EV-policy LightGBM top-decile ROI `+1.77%` (CI `[+0.86%, +2.68%]`, BH q 0.00053, Holm p 0.011), XGBoost `+1.42%` (`[+0.63%, +2.39%]`, q 0.00463, Holm p 0.099); secondary 2024-25 LightGBM `+1.42%` (q 0.011). This edge is NBA-only: 2025-26 LightGBM NBA `+2.13%`, while NCAAB `-7.62%`, NFL `-10.67%`, NHL `-16.43%`. Dec 2026 real-ask NBA EV-policy top-decile ROI is `-3.75%` LightGBM and `-3.60%` XGBoost; direct all-legs policy ROI is `-3.17%` (CI `[-4.38%, -1.74%]`) on Dec 2026 and `-3.75%` (CI `[-4.04%, -3.48%]`) on 2025-26. The historical NBA 2025-26 test panel is 81.6% `translated_main_fair` legs where ask equals fair (no vig spread), so the EV policy is fitting a synthetic-price artifact, not an executable edge.
3. **Direct Kelly log-wealth fails everywhere.** Direct Kelly all-legs ROI is `-3.79%` (CI `[-4.08%, -3.53%]`) in 2025-26, `-3.56%` (CI `[-3.93%, -3.24%]`) in 2024-25, and `-3.14%` (CI `[-4.39%, -1.71%]`) on Dec 2026 for LightGBM; sum-log-wealth is strongly negative (`-2371` primary, `-36.5` Dec) and terminal flat-$1000 log-wealth is negative for every learner.
4. **Tail-miss weighting does not give a deployable bust filter.** Under top-10%-probability selection, LightGBM high-probability bust rate is 3.01% (baseline) vs 2.75% (w=8) in 2025-26, 2.78% vs 2.69% in 2024-25, and 8.40% vs 6.90% on Dec 2026. The Dec reduction comes with the high-prob selected count collapsing from 714 to 174 and top-decile ROI staying negative (`-3.81%`); w=4/w=8 also raise standard/edge-selected bust rates sharply and degrade Brier/log-loss. There is no consistent cross-learner, cross-fold improvement and no positive fee-adjusted ROI.
5. **Multiplicity and forward gate.** Of 84 ROI tests, 49 have BH q < 0.05 but 45 are significantly negative. The four positive BH-significant cells are all listed above; none survives Holm at 0.05 except the 2025-26 EV LightGBM cell, and that cell is contradicted by the Dec 2026 real-ask forward test. The 2026-27 Dec holdout has only 13 dates / 7,146 legs (date-cluster CIs are wide), but its direction is uniformly negative for every objective with meaningful stakes.

## Verdict

**NO EDGE.** Custom objectives (focal, asymmetric tail-miss, market-weighted log-loss, direct EV policy, direct Kelly log-wealth) do not beat standard log-loss on verified out-of-sample, fee-adjusted real prices. The EV-policy historical NBA result is an artifact of derived/main-fair prices without vig and disappears on December 2026 real Kalshi asks. No objective yields a deployable fix: tail-miss weighting slightly lowers high-confidence bust rate only by discarding most high-probability volume and does not improve ROI.

## Artifacts

- `fbq030_custom_objectives.py` — full reproducible sweep script.
- `fbq030_custom_objectives.json` — all per-cell metrics, tests, splits, and metadata.
- `fbq030_metrics.csv` — one row per dataset x model x learner with top-decile, direct-policy, and probability metrics.
- `fbq030_tests.csv` — all 130 tests with BH q and Holm p (ROI tests include p-values).
- `fbq030_oos_predictions.parquet` — compact OOS predictions (dataset/model/learner codes + row index + output/margin).
- `fbq030_rows_2025_26.parquet`, `fbq030_rows_2024_25.parquet`, `fbq030_rows_dec2026.parquet` — row keys/outcomes/prices aligned to prediction row indices.
- `fbq030_run.log` — run log.

## 5-line summary

1. **OOS metric:** 2025-26 all-sports top-decile fee-adjusted ROI: log-loss LGB `+0.67%` (XGB `+0.79%`), focal g1/g2 negative, tail-miss w2/w4/w8 negative, EV policy LGB `+1.77%` / XGB `+1.42%`, Kelly `-1.12%`; Dec 2026 real-ask EV policy LGB `-3.75%` / XGB `-3.60%`.
2. **95% CI:** 2025-26 EV policy LGB `[+0.86%, +2.68%]` (BH q 0.00053) but Dec 2026 real-ask direct policy `[-4.38%, -1.74%]`; log-loss LGB 2025-26 `[-0.11%, +1.56%]` (q 0.112).
3. **Bust rate:** high-prob bust under top-10%-probability selection LGB baseline 3.01% vs tail-miss w8 2.75% (2025-26), 8.40% vs 6.90% (Dec 2026), with Dec high-prob count falling 714 to 174 and ROI staying negative.
4. **Forward gate:** 4 positive BH ROI cells (all historical EV/invfee), 45 negative BH cells; Dec 2026 real Kalshi asks fail for every objective with non-trivial stakes.
5. **Verdict:** **NO EDGE** — no custom objective yields a verified executable OOS edge or deployable fix.
