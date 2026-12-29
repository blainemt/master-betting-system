# FBQ-386 — Decoupled Calibration + Ask-Gap-Aware Conformal Decision Layer on FBQ-356 ResNet+LGBM Ensemble

- **Verdict:** **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)
- **Timestamp:** 2026-12-24T00:41:51.679260+00:00 | Seed: 3862026 | Bootstrap B=1000
- **Multiplicity:** 146 registered tests; BH q<=0.05: 0; Holm p<=0.05: 0; min BH q=0.1823; min Holm p=0.2917
- **Inputs:** read-only derived parquets only (`fs_parlay_legs.parquet`, `fs_parlay_forward_legs.parquet`, `fs_nba_base.parquet`, `fs_nfl_contracts_features.parquet`, `fs_nhl_contracts_features.parquet`, frozen FBQ-315 beta maps); no SQLite opened; Nov 28-29 excluded; no raw prediction dumps.

## 1. Data audit

- Historical rows: 872489 ({'NBA': 770825, 'NFL': 81562, 'NHL': 20102}); seasons {'2023-24': 280923, '2024-25': 300650, '2025-26': 290916}; dates 2023-09-07..2026-04-16.
- Features: 65 full (54 valid pregame f_* + 11 market/price common); 11 common features for F3.
- F3 forward rows: 7671 ({'NBA': 7230, 'NHL': 441}), dates {'min': '2026-12-01', 'max': '2026-12-16', 'n_unique': 13}, gids=114; ask==fair frac=1.000.
- Zero-markup frac by sport: {'NBA': 0.8102176239743132, 'NFL': 0.0, 'NHL': 0.0}; nbooks coverage: {'NBA': 0.5854376804073558, 'NFL': 1.0, 'NHL': 1.0}; forward nbooks coverage=0.000.

Empirical real-ask gap model `gap_hat(sport, nbooks, fair)` (fit on train-season real rows):

| Sport | n real | mean c | q25 c | q50 c | q75 c | q90 c | median nbooks |
|---|---:|---:|---:|---:|---:|---:|---:|
| NBA | 146289 | 3.43 | 3.14 | 3.40 | 3.68 | 4.01 | 7.0 |
| NFL | 81562 | 3.33 | 2.99 | 3.31 | 3.53 | 3.94 | 2.0 |
| NHL | 20102 | 3.33 | 2.78 | 3.40 | 3.81 | 4.17 | 4.0 |

- Stress levels used for evaluation: q50=+3.4c, q75=+3.8c, q90=+4.0c (per FBQ-360 prompt); F3 also evaluated on actual Dec-2026 ask column (ask==fair for all forward rows).

## 2. Method

- **Clean base probability head:** FBQ-356 residual-over-market-logit 50/50 ensemble `logit(p)=logit(fair)+alpha*f(x)` of Tabular ResNet (2 residual blocks, width 64, LayerNorm/SiLU/dropout 0.1, AdamW cosine) and residual LightGBM (init_score=logit(fair), depth 3, leaves 7, lr 0.025, L2 in {10,100}), BOTH trained with **unweighted BCE** (no spread weighting), pooled across NBA/NFL/NHL.
- **No probability-model spread weighting:** all real-ask-gap information is moved into post-hoc calibration/decision layers; base model test features are fixed to raw ask (FBQ-356 convention).
- **H1:** train-only Temperature calibration + fixed edge threshold tau in {0.01,0.02,0.03}.
- **H2:** train-only Beta calibration + split-conformal lower confidence bound `p_LCB(alpha)=clip(p_beta - q_alpha,0,1)` for alpha in {0.10,0.20} minus empirical `gap_hat(sport,nbooks,fair)`.
- **H3:** inductive Venn-Abers lower bound `p_low` (isotonic lower convex hull) minus `gap_hat(sport,nbooks,fair)`.
- **H4:** 2-parameter post-hoc `(alpha_res, T)` on `p=sigmoid((logit(fair)+alpha_res*(logit(p_base)-logit(fair)))/T)` fine-tuned on the chronological val split (70-85% of train dates) with differentiable fee- and gap-adjusted fractional Kelly log-wealth (frac=0.5, cap=0.25, taker fee on fair+gap_hat).
- **Decision gate for H1-H4:** `p_head - (fair+gap_hat) - fee(fair+gap_hat) >= tau`.
- **Baselines:** (a) `raw_bce`: FBQ-360 unweighted-BCE monotone residual-over-market-logit LightGBM on raw ask features (`bce_raw_unsanitized`), trade if `p > ask_scen+fee`; (b) `fbq360_spread`: FBQ-360 residual-over-market-logit LightGBM trained on sanitized training ask with spread-weighted BCE `1+2*I(|p_ref-ask_san|>=fee+gap)` and monotone constraints, trade if `p_spread > ask_scen+fee` with scenario ask as feature.
- **Fees:** exact Kalshi taker `ceil(0.07*p*(1-p)*100)/100`, maker `ceil(0.0175*p*(1-p)*100)/100`.
- **Validation:** F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 zero-refit Dec-2026 forward (NBA/NHL, common features). Strict chronological; zero gid/date overlap asserted; Nov 28-29 excluded.
- **Bootstrap/multiplicity:** B=1000 paired date- and gid-clustered percentile bootstrap; pre-registered full-family BH and Holm over all registered ROI-absolute and paired ROI-difference tests (ALL slice, both fees, both clusters).

## 3. Out-of-sample post-fee ROI

### F1 (train ['2023-24'] -> test 2024-25; n_test=300650, fit=20000, val=6000, cal=12000, gid_overlap=0, date_overlap=0)

**F1 | gap_q50 | taker**

| strategy | n_traded | ROI | date CI95 | gid CI95 | BH q date/gid | Holm p date/gid |
|---|---:|---:|---|---|---|---|
| H1_tau0.01 | 0 | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.02 | 0 | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.03 | 0 | NA | NA | NA | NA/NA | NA/NA |
| H2_a0.10 | 0 | NA | NA | NA | NA/NA | NA/NA |
| H2_a0.20 | 0 | NA | NA | NA | NA/NA | NA/NA |
| H3_venn | 9463 | -7.23% | [-0.0858, -0.0601] | [-0.0868, -0.0577] | 1/1 | 1/1 |
| H4_utility | 1122 | -0.20% | [-0.0626, +0.0688] | [-0.0642, +0.0557] | 1/1 | 1/1 |
| raw_bce | 6908 | -1.36% | [-0.0295, +0.0006] | [-0.0302, +0.0019] | 1/1 | 1/1 |
| fbq360_spread | 2582 | -5.74% | [-0.0937, -0.0220] | [-0.0945, -0.0204] | 1/1 | 1/1 |

| head | baseline | dROI | date CI95 | gid CI95 | BH q date/gid | Holm p date/gid |
|---|---|---:|---|---|---|---|
| H1_tau0.01 | raw_bce | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.01 | fbq360_spread | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.02 | raw_bce | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.02 | fbq360_spread | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.03 | raw_bce | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.03 | fbq360_spread | NA | NA | NA | NA/NA | NA/NA |
| H2_a0.10 | raw_bce | NA | NA | NA | NA/NA | NA/NA |
| H2_a0.10 | fbq360_spread | NA | NA | NA | NA/NA | NA/NA |
| H2_a0.20 | raw_bce | NA | NA | NA | NA/NA | NA/NA |
| H2_a0.20 | fbq360_spread | NA | NA | NA | NA/NA | NA/NA |
| H3_venn | raw_bce | -5.87% | [-0.0769, -0.0402] | [-0.0805, -0.0368] | 1/1 | 1/1 |
| H3_venn | fbq360_spread | -1.49% | [-0.0536, +0.0233] | [-0.0544, +0.0251] | 1/1 | 1/1 |
| H4_utility | raw_bce | +1.16% | [-0.0535, +0.0841] | [-0.0520, +0.0702] | 1/1 | 1/1 |
| H4_utility | fbq360_spread | +5.54% | [-0.0176, +0.1361] | [-0.0165, +0.1258] | 0.6029/0.6029 | 1/1 |

**F1 | gap_q50 | maker**

| strategy | n_traded | ROI | date CI95 | gid CI95 | BH q date/gid | Holm p date/gid |
|---|---:|---:|---|---|---|---|
| H1_tau0.01 | 0 | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.02 | 0 | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.03 | 0 | NA | NA | NA | NA/NA | NA/NA |
| H2_a0.10 | 0 | NA | NA | NA | NA/NA | NA/NA |
| H2_a0.20 | 0 | NA | NA | NA | NA/NA | NA/NA |
| H3_venn | 14779 | -5.69% | [-0.0675, -0.0464] | [-0.0687, -0.0451] | 1/1 | 1/1 |
| H4_utility | 4719 | -0.12% | [-0.0328, +0.0302] | [-0.0345, +0.0317] | 1/1 | 1/1 |
| raw_bce | 14422 | -2.25% | [-0.0358, -0.0096] | [-0.0354, -0.0092] | 1/1 | 1/1 |
| fbq360_spread | 3720 | -4.75% | [-0.0766, -0.0218] | [-0.0760, -0.0187] | 1/1 | 1/1 |

| head | baseline | dROI | date CI95 | gid CI95 | BH q date/gid | Holm p date/gid |
|---|---|---:|---|---|---|---|
| H1_tau0.01 | raw_bce | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.01 | fbq360_spread | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.02 | raw_bce | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.02 | fbq360_spread | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.03 | raw_bce | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.03 | fbq360_spread | NA | NA | NA | NA/NA | NA/NA |
| H2_a0.10 | raw_bce | NA | NA | NA | NA/NA | NA/NA |
| H2_a0.10 | fbq360_spread | NA | NA | NA | NA/NA | NA/NA |
| H2_a0.20 | raw_bce | NA | NA | NA | NA/NA | NA/NA |
| H2_a0.20 | fbq360_spread | NA | NA | NA | NA/NA | NA/NA |
| H3_venn | raw_bce | -3.45% | [-0.0497, -0.0188] | [-0.0508, -0.0186] | 1/1 | 1/1 |
| H3_venn | fbq360_spread | -0.94% | [-0.0365, +0.0217] | [-0.0401, +0.0220] | 1/1 | 1/1 |
| H4_utility | raw_bce | +2.12% | [-0.0113, +0.0558] | [-0.0097, +0.0527] | 0.8346/0.8346 | 1/1 |
| H4_utility | fbq360_spread | +4.63% | [+0.0044, +0.0897] | [+0.0022, +0.0908] | 0.4011/0.4011 | 1/1 |

All-scenario taker summary (point ROI):

| scenario | strategy | n_traded | ROI | date CI95 | gid CI95 |
|---|---|---:|---:|---|---|
| gap_q50 | H1_tau0.01 | 0 | NA | NA | NA |
| gap_q50 | H1_tau0.02 | 0 | NA | NA | NA |
| gap_q50 | H1_tau0.03 | 0 | NA | NA | NA |
| gap_q50 | H2_a0.10 | 0 | NA | NA | NA |
| gap_q50 | H2_a0.20 | 0 | NA | NA | NA |
| gap_q50 | H3_venn | 9463 | -7.23% | [-0.0858, -0.0601] | [-0.0868, -0.0577] |
| gap_q50 | H4_utility | 1122 | -0.20% | [-0.0626, +0.0688] | [-0.0642, +0.0557] |
| gap_q50 | raw_bce | 6908 | -1.36% | [-0.0295, +0.0006] | [-0.0302, +0.0019] |
| gap_q50 | fbq360_spread | 2582 | -5.74% | [-0.0937, -0.0220] | [-0.0945, -0.0204] |
| gap_q75 | H1_tau0.01 | 0 | NA | NA | NA |
| gap_q75 | H1_tau0.02 | 0 | NA | NA | NA |
| gap_q75 | H1_tau0.03 | 0 | NA | NA | NA |
| gap_q75 | H2_a0.10 | 0 | NA | NA | NA |
| gap_q75 | H2_a0.20 | 0 | NA | NA | NA |
| gap_q75 | H3_venn | 9463 | -7.84% | [-0.0918, -0.0663] | [-0.0928, -0.0639] |
| gap_q75 | H4_utility | 1122 | -0.76% | [-0.0679, +0.0627] | [-0.0694, +0.0497] |
| gap_q75 | raw_bce | 5632 | -1.67% | [-0.0350, +0.0000] | [-0.0339, +0.0017] |
| gap_q75 | fbq360_spread | 4479 | -10.28% | [-0.1335, -0.0728] | [-0.1352, -0.0716] |
| gap_q90 | H1_tau0.01 | 0 | NA | NA | NA |
| gap_q90 | H1_tau0.02 | 0 | NA | NA | NA |
| gap_q90 | H1_tau0.03 | 0 | NA | NA | NA |
| gap_q90 | H2_a0.10 | 0 | NA | NA | NA |
| gap_q90 | H2_a0.20 | 0 | NA | NA | NA |
| gap_q90 | H3_venn | 9463 | -8.14% | [-0.0948, -0.0693] | [-0.0958, -0.0670] |
| gap_q90 | H4_utility | 1122 | -1.04% | [-0.0705, +0.0597] | [-0.0720, +0.0467] |
| gap_q90 | raw_bce | 4987 | -1.48% | [-0.0339, +0.0030] | [-0.0331, +0.0048] |
| gap_q90 | fbq360_spread | 4080 | -12.03% | [-0.1533, -0.0875] | [-0.1557, -0.0871] |

Per-sport descriptive point ROI (gap_q50, taker):

| slice | strategy | n_traded | ROI |
|---|---|---:|---:|
| ALL | H1_tau0.01 | 0 | NA |
| ALL | H1_tau0.02 | 0 | NA |
| ALL | H1_tau0.03 | 0 | NA |
| ALL | H2_a0.10 | 0 | NA |
| ALL | H2_a0.20 | 0 | NA |
| ALL | H3_venn | 9463 | -7.23% |
| ALL | H4_utility | 1122 | -0.20% |
| ALL | raw_bce | 6908 | -1.36% |
| ALL | fbq360_spread | 2582 | -5.74% |
| NBA | H1_tau0.01 | 0 | NA |
| NBA | H1_tau0.02 | 0 | NA |
| NBA | H1_tau0.03 | 0 | NA |
| NBA | H2_a0.10 | 0 | NA |
| NBA | H2_a0.20 | 0 | NA |
| NBA | H3_venn | 8959 | -7.06% |
| NBA | H4_utility | 1122 | -0.20% |
| NBA | raw_bce | 6712 | -1.30% |
| NBA | fbq360_spread | 932 | +2.37% |
| NFL | H1_tau0.01 | 0 | NA |
| NFL | H1_tau0.02 | 0 | NA |
| NFL | H1_tau0.03 | 0 | NA |
| NFL | H2_a0.10 | 0 | NA |
| NFL | H2_a0.20 | 0 | NA |
| NFL | H3_venn | 260 | -8.54% |
| NFL | H4_utility | 0 | NA |
| NFL | raw_bce | 190 | -6.22% |
| NFL | fbq360_spread | 1630 | -15.56% |
| NHL | H1_tau0.01 | 0 | NA |
| NHL | H1_tau0.02 | 0 | NA |
| NHL | H1_tau0.03 | 0 | NA |
| NHL | H2_a0.10 | 0 | NA |
| NHL | H2_a0.20 | 0 | NA |
| NHL | H3_venn | 244 | -12.04% |
| NHL | H4_utility | 0 | NA |
| NHL | raw_bce | 6 | -18.70% |
| NHL | fbq360_spread | 20 | -32.18% |

### F2 (train ['2023-24', '2024-25'] -> test 2025-26; n_test=290916, fit=20000, val=6000, cal=12000, gid_overlap=0, date_overlap=0)

**F2 | gap_q50 | taker**

| strategy | n_traded | ROI | date CI95 | gid CI95 | BH q date/gid | Holm p date/gid |
|---|---:|---:|---|---|---|---|
| H1_tau0.01 | 0 | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.02 | 0 | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.03 | 0 | NA | NA | NA | NA/NA | NA/NA |
| H2_a0.10 | 0 | NA | NA | NA | NA/NA | NA/NA |
| H2_a0.20 | 0 | NA | NA | NA | NA/NA | NA/NA |
| H3_venn | 37 | -47.70% | NA | NA | NA/NA | NA/NA |
| H4_utility | 0 | NA | NA | NA | NA/NA | NA/NA |
| raw_bce | 6090 | +0.13% | [-0.0150, +0.0176] | [-0.0142, +0.0154] | 1/1 | 1/1 |
| fbq360_spread | 1948 | -4.82% | [-0.0839, -0.0147] | [-0.0879, -0.0093] | 1/1 | 1/1 |

| head | baseline | dROI | date CI95 | gid CI95 | BH q date/gid | Holm p date/gid |
|---|---|---:|---|---|---|---|
| H1_tau0.01 | raw_bce | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.01 | fbq360_spread | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.02 | raw_bce | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.02 | fbq360_spread | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.03 | raw_bce | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.03 | fbq360_spread | NA | NA | NA | NA/NA | NA/NA |
| H2_a0.10 | raw_bce | NA | NA | NA | NA/NA | NA/NA |
| H2_a0.10 | fbq360_spread | NA | NA | NA | NA/NA | NA/NA |
| H2_a0.20 | raw_bce | NA | NA | NA | NA/NA | NA/NA |
| H2_a0.20 | fbq360_spread | NA | NA | NA | NA/NA | NA/NA |
| H3_venn | raw_bce | NA | NA | NA | NA/NA | NA/NA |
| H3_venn | fbq360_spread | NA | NA | NA | NA/NA | NA/NA |
| H4_utility | raw_bce | NA | NA | NA | NA/NA | NA/NA |
| H4_utility | fbq360_spread | NA | NA | NA | NA/NA | NA/NA |

**F2 | gap_q50 | maker**

| strategy | n_traded | ROI | date CI95 | gid CI95 | BH q date/gid | Holm p date/gid |
|---|---:|---:|---|---|---|---|
| H1_tau0.01 | 0 | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.02 | 0 | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.03 | 0 | NA | NA | NA | NA/NA | NA/NA |
| H2_a0.10 | 0 | NA | NA | NA | NA/NA | NA/NA |
| H2_a0.20 | 0 | NA | NA | NA | NA/NA | NA/NA |
| H3_venn | 770 | -11.56% | [-0.1854, -0.0467] | [-0.1820, -0.0441] | 1/1 | 1/1 |
| H4_utility | 0 | NA | NA | NA | NA/NA | NA/NA |
| raw_bce | 10684 | -0.41% | [-0.0168, +0.0090] | [-0.0173, +0.0086] | 1/1 | 1/1 |
| fbq360_spread | 3155 | -5.34% | [-0.0846, -0.0235] | [-0.0863, -0.0222] | 1/1 | 1/1 |

| head | baseline | dROI | date CI95 | gid CI95 | BH q date/gid | Holm p date/gid |
|---|---|---:|---|---|---|---|
| H1_tau0.01 | raw_bce | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.01 | fbq360_spread | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.02 | raw_bce | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.02 | fbq360_spread | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.03 | raw_bce | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.03 | fbq360_spread | NA | NA | NA | NA/NA | NA/NA |
| H2_a0.10 | raw_bce | NA | NA | NA | NA/NA | NA/NA |
| H2_a0.10 | fbq360_spread | NA | NA | NA | NA/NA | NA/NA |
| H2_a0.20 | raw_bce | NA | NA | NA | NA/NA | NA/NA |
| H2_a0.20 | fbq360_spread | NA | NA | NA | NA/NA | NA/NA |
| H3_venn | raw_bce | -11.15% | [-0.1835, -0.0422] | [-0.1777, -0.0405] | 1/1 | 1/1 |
| H3_venn | fbq360_spread | -6.22% | [-0.1355, +0.0164] | [-0.1360, +0.0128] | 1/1 | 1/1 |
| H4_utility | raw_bce | NA | NA | NA | NA/NA | NA/NA |
| H4_utility | fbq360_spread | NA | NA | NA | NA/NA | NA/NA |

All-scenario taker summary (point ROI):

| scenario | strategy | n_traded | ROI | date CI95 | gid CI95 |
|---|---|---:|---:|---|---|
| gap_q50 | H1_tau0.01 | 0 | NA | NA | NA |
| gap_q50 | H1_tau0.02 | 0 | NA | NA | NA |
| gap_q50 | H1_tau0.03 | 0 | NA | NA | NA |
| gap_q50 | H2_a0.10 | 0 | NA | NA | NA |
| gap_q50 | H2_a0.20 | 0 | NA | NA | NA |
| gap_q50 | H3_venn | 37 | -47.70% | NA | NA |
| gap_q50 | H4_utility | 0 | NA | NA | NA |
| gap_q50 | raw_bce | 6090 | +0.13% | [-0.0150, +0.0176] | [-0.0142, +0.0154] |
| gap_q50 | fbq360_spread | 1948 | -4.82% | [-0.0839, -0.0147] | [-0.0879, -0.0093] |
| gap_q75 | H1_tau0.01 | 0 | NA | NA | NA |
| gap_q75 | H1_tau0.02 | 0 | NA | NA | NA |
| gap_q75 | H1_tau0.03 | 0 | NA | NA | NA |
| gap_q75 | H2_a0.10 | 0 | NA | NA | NA |
| gap_q75 | H2_a0.20 | 0 | NA | NA | NA |
| gap_q75 | H3_venn | 37 | -48.10% | NA | NA |
| gap_q75 | H4_utility | 0 | NA | NA | NA |
| gap_q75 | raw_bce | 4558 | +0.32% | [-0.0183, +0.0230] | [-0.0150, +0.0211] |
| gap_q75 | fbq360_spread | 5264 | -9.41% | [-0.1205, -0.0713] | [-0.1187, -0.0689] |
| gap_q90 | H1_tau0.01 | 0 | NA | NA | NA |
| gap_q90 | H1_tau0.02 | 0 | NA | NA | NA |
| gap_q90 | H1_tau0.03 | 0 | NA | NA | NA |
| gap_q90 | H2_a0.10 | 0 | NA | NA | NA |
| gap_q90 | H2_a0.20 | 0 | NA | NA | NA |
| gap_q90 | H3_venn | 37 | -48.30% | NA | NA |
| gap_q90 | H4_utility | 0 | NA | NA | NA |
| gap_q90 | raw_bce | 4033 | +1.17% | [-0.0112, +0.0317] | [-0.0081, +0.0306] |
| gap_q90 | fbq360_spread | 12927 | -12.13% | [-0.1374, -0.1063] | [-0.1371, -0.1062] |

Per-sport descriptive point ROI (gap_q50, taker):

| slice | strategy | n_traded | ROI |
|---|---|---:|---:|
| ALL | H1_tau0.01 | 0 | NA |
| ALL | H1_tau0.02 | 0 | NA |
| ALL | H1_tau0.03 | 0 | NA |
| ALL | H2_a0.10 | 0 | NA |
| ALL | H2_a0.20 | 0 | NA |
| ALL | H3_venn | 37 | -47.70% |
| ALL | H4_utility | 0 | NA |
| ALL | raw_bce | 6090 | +0.13% |
| ALL | fbq360_spread | 1948 | -4.82% |
| NBA | H1_tau0.01 | 0 | NA |
| NBA | H1_tau0.02 | 0 | NA |
| NBA | H1_tau0.03 | 0 | NA |
| NBA | H2_a0.10 | 0 | NA |
| NBA | H2_a0.20 | 0 | NA |
| NBA | H3_venn | 35 | -44.88% |
| NBA | H4_utility | 0 | NA |
| NBA | raw_bce | 5220 | +0.16% |
| NBA | fbq360_spread | 1680 | -3.79% |
| NFL | H1_tau0.01 | 0 | NA |
| NFL | H1_tau0.02 | 0 | NA |
| NFL | H1_tau0.03 | 0 | NA |
| NFL | H2_a0.10 | 0 | NA |
| NFL | H2_a0.20 | 0 | NA |
| NFL | H3_venn | 2 | -100.00% |
| NFL | H4_utility | 0 | NA |
| NFL | raw_bce | 133 | +30.96% |
| NFL | fbq360_spread | 28 | -23.11% |
| NHL | H1_tau0.01 | 0 | NA |
| NHL | H1_tau0.02 | 0 | NA |
| NHL | H1_tau0.03 | 0 | NA |
| NHL | H2_a0.10 | 0 | NA |
| NHL | H2_a0.20 | 0 | NA |
| NHL | H3_venn | 0 | NA |
| NHL | H4_utility | 0 | NA |
| NHL | raw_bce | 737 | -5.58% |
| NHL | fbq360_spread | 240 | -11.54% |

### F3 (train ['2023-24', '2024-25', '2025-26'] -> test 2026-27-Dec; n_test=7671, fit=20000, val=6000, cal=12000, gid_overlap=0, date_overlap=0)

**F3 | f3_actual | taker**

| strategy | n_traded | ROI | date CI95 | gid CI95 | BH q date/gid | Holm p date/gid |
|---|---:|---:|---|---|---|---|
| H1_tau0.01 | 0 | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.02 | 0 | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.03 | 0 | NA | NA | NA | NA/NA | NA/NA |
| H2_a0.10 | 0 | NA | NA | NA | NA/NA | NA/NA |
| H2_a0.20 | 0 | NA | NA | NA | NA/NA | NA/NA |
| H3_venn | 0 | NA | NA | NA | NA/NA | NA/NA |
| H4_utility | 0 | NA | NA | NA | NA/NA | NA/NA |
| raw_bce | 837 | -1.83% | [-0.0503, +0.0239] | [-0.0567, +0.0151] | 1/1 | 1/1 |
| fbq360_spread | 161 | -2.60% | [-0.0817, +0.0107] | [-0.1026, +0.0415] | 1/1 | 1/1 |

| head | baseline | dROI | date CI95 | gid CI95 | BH q date/gid | Holm p date/gid |
|---|---|---:|---|---|---|---|
| H1_tau0.01 | raw_bce | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.01 | fbq360_spread | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.02 | raw_bce | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.02 | fbq360_spread | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.03 | raw_bce | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.03 | fbq360_spread | NA | NA | NA | NA/NA | NA/NA |
| H2_a0.10 | raw_bce | NA | NA | NA | NA/NA | NA/NA |
| H2_a0.10 | fbq360_spread | NA | NA | NA | NA/NA | NA/NA |
| H2_a0.20 | raw_bce | NA | NA | NA | NA/NA | NA/NA |
| H2_a0.20 | fbq360_spread | NA | NA | NA | NA/NA | NA/NA |
| H3_venn | raw_bce | NA | NA | NA | NA/NA | NA/NA |
| H3_venn | fbq360_spread | NA | NA | NA | NA/NA | NA/NA |
| H4_utility | raw_bce | NA | NA | NA | NA/NA | NA/NA |
| H4_utility | fbq360_spread | NA | NA | NA | NA/NA | NA/NA |

**F3 | f3_actual | maker**

| strategy | n_traded | ROI | date CI95 | gid CI95 | BH q date/gid | Holm p date/gid |
|---|---:|---:|---|---|---|---|
| H1_tau0.01 | 0 | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.02 | 0 | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.03 | 0 | NA | NA | NA | NA/NA | NA/NA |
| H2_a0.10 | 0 | NA | NA | NA | NA/NA | NA/NA |
| H2_a0.20 | 0 | NA | NA | NA | NA/NA | NA/NA |
| H3_venn | 0 | NA | NA | NA | NA/NA | NA/NA |
| H4_utility | 0 | NA | NA | NA | NA/NA | NA/NA |
| raw_bce | 1244 | -1.24% | [-0.0347, +0.0172] | [-0.0398, +0.0128] | 1/1 | 1/1 |
| fbq360_spread | 210 | +0.13% | [-0.0516, +0.0408] | [-0.0630, +0.0580] | 1/1 | 1/1 |

| head | baseline | dROI | date CI95 | gid CI95 | BH q date/gid | Holm p date/gid |
|---|---|---:|---|---|---|---|
| H1_tau0.01 | raw_bce | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.01 | fbq360_spread | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.02 | raw_bce | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.02 | fbq360_spread | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.03 | raw_bce | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.03 | fbq360_spread | NA | NA | NA | NA/NA | NA/NA |
| H2_a0.10 | raw_bce | NA | NA | NA | NA/NA | NA/NA |
| H2_a0.10 | fbq360_spread | NA | NA | NA | NA/NA | NA/NA |
| H2_a0.20 | raw_bce | NA | NA | NA | NA/NA | NA/NA |
| H2_a0.20 | fbq360_spread | NA | NA | NA | NA/NA | NA/NA |
| H3_venn | raw_bce | NA | NA | NA | NA/NA | NA/NA |
| H3_venn | fbq360_spread | NA | NA | NA | NA/NA | NA/NA |
| H4_utility | raw_bce | NA | NA | NA | NA/NA | NA/NA |
| H4_utility | fbq360_spread | NA | NA | NA | NA/NA | NA/NA |

**F3 | gap_q50 | taker**

| strategy | n_traded | ROI | date CI95 | gid CI95 | BH q date/gid | Holm p date/gid |
|---|---:|---:|---|---|---|---|
| H1_tau0.01 | 0 | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.02 | 0 | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.03 | 0 | NA | NA | NA | NA/NA | NA/NA |
| H2_a0.10 | 0 | NA | NA | NA | NA/NA | NA/NA |
| H2_a0.20 | 0 | NA | NA | NA | NA/NA | NA/NA |
| H3_venn | 0 | NA | NA | NA | NA/NA | NA/NA |
| H4_utility | 0 | NA | NA | NA | NA/NA | NA/NA |
| raw_bce | 0 | NA | NA | NA | NA/NA | NA/NA |
| fbq360_spread | 0 | NA | NA | NA | NA/NA | NA/NA |

| head | baseline | dROI | date CI95 | gid CI95 | BH q date/gid | Holm p date/gid |
|---|---|---:|---|---|---|---|
| H1_tau0.01 | raw_bce | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.01 | fbq360_spread | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.02 | raw_bce | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.02 | fbq360_spread | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.03 | raw_bce | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.03 | fbq360_spread | NA | NA | NA | NA/NA | NA/NA |
| H2_a0.10 | raw_bce | NA | NA | NA | NA/NA | NA/NA |
| H2_a0.10 | fbq360_spread | NA | NA | NA | NA/NA | NA/NA |
| H2_a0.20 | raw_bce | NA | NA | NA | NA/NA | NA/NA |
| H2_a0.20 | fbq360_spread | NA | NA | NA | NA/NA | NA/NA |
| H3_venn | raw_bce | NA | NA | NA | NA/NA | NA/NA |
| H3_venn | fbq360_spread | NA | NA | NA | NA/NA | NA/NA |
| H4_utility | raw_bce | NA | NA | NA | NA/NA | NA/NA |
| H4_utility | fbq360_spread | NA | NA | NA | NA/NA | NA/NA |

**F3 | gap_q50 | maker**

| strategy | n_traded | ROI | date CI95 | gid CI95 | BH q date/gid | Holm p date/gid |
|---|---:|---:|---|---|---|---|
| H1_tau0.01 | 0 | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.02 | 0 | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.03 | 0 | NA | NA | NA | NA/NA | NA/NA |
| H2_a0.10 | 0 | NA | NA | NA | NA/NA | NA/NA |
| H2_a0.20 | 0 | NA | NA | NA | NA/NA | NA/NA |
| H3_venn | 0 | NA | NA | NA | NA/NA | NA/NA |
| H4_utility | 0 | NA | NA | NA | NA/NA | NA/NA |
| raw_bce | 1 | +21.36% | NA | NA | NA/NA | NA/NA |
| fbq360_spread | 0 | NA | NA | NA | NA/NA | NA/NA |

| head | baseline | dROI | date CI95 | gid CI95 | BH q date/gid | Holm p date/gid |
|---|---|---:|---|---|---|---|
| H1_tau0.01 | raw_bce | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.01 | fbq360_spread | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.02 | raw_bce | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.02 | fbq360_spread | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.03 | raw_bce | NA | NA | NA | NA/NA | NA/NA |
| H1_tau0.03 | fbq360_spread | NA | NA | NA | NA/NA | NA/NA |
| H2_a0.10 | raw_bce | NA | NA | NA | NA/NA | NA/NA |
| H2_a0.10 | fbq360_spread | NA | NA | NA | NA/NA | NA/NA |
| H2_a0.20 | raw_bce | NA | NA | NA | NA/NA | NA/NA |
| H2_a0.20 | fbq360_spread | NA | NA | NA | NA/NA | NA/NA |
| H3_venn | raw_bce | NA | NA | NA | NA/NA | NA/NA |
| H3_venn | fbq360_spread | NA | NA | NA | NA/NA | NA/NA |
| H4_utility | raw_bce | NA | NA | NA | NA/NA | NA/NA |
| H4_utility | fbq360_spread | NA | NA | NA | NA/NA | NA/NA |

All-scenario taker summary (point ROI):

| scenario | strategy | n_traded | ROI | date CI95 | gid CI95 |
|---|---|---:|---:|---|---|
| f3_actual | H1_tau0.01 | 0 | NA | NA | NA |
| f3_actual | H1_tau0.02 | 0 | NA | NA | NA |
| f3_actual | H1_tau0.03 | 0 | NA | NA | NA |
| f3_actual | H2_a0.10 | 0 | NA | NA | NA |
| f3_actual | H2_a0.20 | 0 | NA | NA | NA |
| f3_actual | H3_venn | 0 | NA | NA | NA |
| f3_actual | H4_utility | 0 | NA | NA | NA |
| f3_actual | raw_bce | 837 | -1.83% | [-0.0503, +0.0239] | [-0.0567, +0.0151] |
| f3_actual | fbq360_spread | 161 | -2.60% | [-0.0817, +0.0107] | [-0.1026, +0.0415] |
| gap_q50 | H1_tau0.01 | 0 | NA | NA | NA |
| gap_q50 | H1_tau0.02 | 0 | NA | NA | NA |
| gap_q50 | H1_tau0.03 | 0 | NA | NA | NA |
| gap_q50 | H2_a0.10 | 0 | NA | NA | NA |
| gap_q50 | H2_a0.20 | 0 | NA | NA | NA |
| gap_q50 | H3_venn | 0 | NA | NA | NA |
| gap_q50 | H4_utility | 0 | NA | NA | NA |
| gap_q50 | raw_bce | 0 | NA | NA | NA |
| gap_q50 | fbq360_spread | 0 | NA | NA | NA |
| gap_q75 | H1_tau0.01 | 0 | NA | NA | NA |
| gap_q75 | H1_tau0.02 | 0 | NA | NA | NA |
| gap_q75 | H1_tau0.03 | 0 | NA | NA | NA |
| gap_q75 | H2_a0.10 | 0 | NA | NA | NA |
| gap_q75 | H2_a0.20 | 0 | NA | NA | NA |
| gap_q75 | H3_venn | 0 | NA | NA | NA |
| gap_q75 | H4_utility | 0 | NA | NA | NA |
| gap_q75 | raw_bce | 0 | NA | NA | NA |
| gap_q75 | fbq360_spread | 0 | NA | NA | NA |
| gap_q90 | H1_tau0.01 | 0 | NA | NA | NA |
| gap_q90 | H1_tau0.02 | 0 | NA | NA | NA |
| gap_q90 | H1_tau0.03 | 0 | NA | NA | NA |
| gap_q90 | H2_a0.10 | 0 | NA | NA | NA |
| gap_q90 | H2_a0.20 | 0 | NA | NA | NA |
| gap_q90 | H3_venn | 0 | NA | NA | NA |
| gap_q90 | H4_utility | 0 | NA | NA | NA |
| gap_q90 | raw_bce | 0 | NA | NA | NA |
| gap_q90 | fbq360_spread | 0 | NA | NA | NA |

Per-sport descriptive point ROI (f3_actual, taker):

| slice | strategy | n_traded | ROI |
|---|---|---:|---:|
| ALL | H1_tau0.01 | 0 | NA |
| ALL | H1_tau0.02 | 0 | NA |
| ALL | H1_tau0.03 | 0 | NA |
| ALL | H2_a0.10 | 0 | NA |
| ALL | H2_a0.20 | 0 | NA |
| ALL | H3_venn | 0 | NA |
| ALL | H4_utility | 0 | NA |
| ALL | raw_bce | 837 | -1.83% |
| ALL | fbq360_spread | 161 | -2.60% |
| NBA | H1_tau0.01 | 0 | NA |
| NBA | H1_tau0.02 | 0 | NA |
| NBA | H1_tau0.03 | 0 | NA |
| NBA | H2_a0.10 | 0 | NA |
| NBA | H2_a0.20 | 0 | NA |
| NBA | H3_venn | 0 | NA |
| NBA | H4_utility | 0 | NA |
| NBA | raw_bce | 825 | -1.76% |
| NBA | fbq360_spread | 161 | -2.60% |
| NFL | H1_tau0.01 | 0 | NA |
| NFL | H1_tau0.02 | 0 | NA |
| NFL | H1_tau0.03 | 0 | NA |
| NFL | H2_a0.10 | 0 | NA |
| NFL | H2_a0.20 | 0 | NA |
| NFL | H3_venn | 0 | NA |
| NFL | H4_utility | 0 | NA |
| NFL | raw_bce | 0 | NA |
| NFL | fbq360_spread | 0 | NA |
| NHL | H1_tau0.01 | 0 | NA |
| NHL | H1_tau0.02 | 0 | NA |
| NHL | H1_tau0.03 | 0 | NA |
| NHL | H2_a0.10 | 0 | NA |
| NHL | H2_a0.20 | 0 | NA |
| NHL | H3_venn | 0 | NA |
| NHL | H4_utility | 0 | NA |
| NHL | raw_bce | 12 | -6.76% |
| NHL | fbq360_spread | 0 | NA |

## 4. Multiplicity and gates

- Full-family tests=146; BH q<=0.05=0; Holm p<=0.05=0; min BH q=0.1823; min Holm p=0.2917; min raw p=0.001998.
- **DEPLOYABLE FIX gate:** False (cells=0)
- **EDGE gate:** False (cells=0)

## 5. Limitations and hygiene

- Historical fs_parlay_legs.parquet asks are proxy/book asks; NBA translated_main_fair rows have zero markup (~81%), so historical q50/q75/q90 ROI is evaluated under explicit +3.4c/+3.8c/+4.0c ask-gap stress, not observed asks.
- F3 Dec-2026 forward parquet has ask == fair (zero markup) for all rows and price_source=kalshi_ask, so F3 'actual ask' ROI is optimistic; q50/q75/q90 stress rows are reported alongside.
- F3 covers NBA and NHL only (no NFL forward rows); forward nbooks join coverage is 0.0, so gap_hat uses the sport-median nbooks imputation.
- Models are trained pooled across NBA/NFL/NHL with sport/market codes; per-sport ROI slices are descriptive only (point estimates, not in the gated multiplicity family).
- Base probability head uses raw proxy ask features fixed at prediction time; all ask-gap awareness is placed in the post-hoc calibrator/gate layer as hypothesized.
- Training caps are chronological even subsamples for speed; calibration/conformal calibrators use the last 15% of train dates split chronologically 50/50.
- BH and Holm are applied over the full registered family of all head/baseline absolute and paired ROI tests on the ALL slice, both fees, both clusters.
- The binary-outcome split-conformal lower confidence bound p_LCB = clip(p_beta - q_{1-alpha}(y-p_beta),0,1) subtracts a full residual quantile driven by Bernoulli noise and is therefore very conservative; H2 trades very few or zero rows.
