# FBQ-403 — Residual-Anchored NB2/ZINB + Halftime/Q3 Blowout-Pull Survival Mixture on NBA Alt-Line Tails vs FBQ-361 M0

**Verdict: NO EDGE** — EDGE=False, DEPLOYABLE_FIX=False ([]). Primary family 192 tests (BH sig 145).

## 1. Step-1 GMM bimodality (Q1 observable; Q3-margin diagnostic; HT minutes per player absent)

M_rem_after_Q1 = full_minutes-q1_minutes (player_q1.pkl has only Q1 and full minutes; per-player minutes through HT are NOT in any verified source). Q3 diagnostic stratifies the same M_rem by team margin_q3 (pbp_team.pkl, future-diagnostic only, never a pregame predictor). HT/Q3 timing additionally read off the fitted discrete-hazard quarter intercepts (Q2=rem 0-12, Q3=rem 12-24).

| Slice | n | mean | sd | skew | ex.kurt | P(<16) | P(<12) | dBIC 2-1 | 2-comp means |
|---|---|---|---|---|---|---|---|---|---|
| q1_all | 54321 | 20.05 | 6.60 | -0.323 | -0.170 | 0.272 | 0.120 | -1608.0 | 16.5, 24.6 |
| q1_starters | 35581 | 22.18 | 5.94 | -0.590 | +0.629 | 0.150 | 0.055 | -2022.6 | 19.6, 24.9 |
| q1_starters_margin_ge12 | 6896 | 21.22 | 6.08 | -0.384 | +0.326 | 0.193 | 0.065 | -118.0 | 18.7, 23.6 |
| q1_margin_ge12 | 10526 | 19.35 | 6.51 | -0.208 | -0.108 | 0.305 | 0.129 | -66.5 | 16.2, 23.2 |
| q1_starters_margin_ge18 | 1536 | 20.40 | 6.39 | -0.391 | +0.162 | 0.240 | 0.084 | -3.1 | 17.9, 24.0 |
| q1_margin_ge18 | 2363 | 18.77 | 6.49 | -0.124 | -0.190 | 0.342 | 0.146 | +11.6 | 16.0, 23.8 |
| q1_starters_margin_ge24 | 154 | 20.61 | 6.00 | -0.821 | +2.136 | 0.136 | 0.058 | -18.9 | 1.8, 21.4 |
| q1_margin_ge24 | 225 | 19.30 | 6.18 | -0.438 | +0.548 | 0.249 | 0.116 | +8.2 | 15.3, 20.8 |
| q1_starters_margin_le6 | 19015 | 22.50 | 5.92 | -0.648 | +0.817 | 0.137 | 0.055 | -1364.2 | 19.9, 24.9 |
| q3margin_starters_ge12 | 15327 | 20.62 | 5.65 | -0.366 | +0.312 | 0.202 | 0.066 | -240.2 | 18.3, 22.8 |
| q3margin_starters_ge18 | 8209 | 19.28 | 5.26 | -0.214 | +0.312 | 0.256 | 0.078 | -23.1 | 18.1, 20.3 |
| q3margin_starters_ge24 | 3605 | 17.88 | 4.70 | -0.090 | +0.532 | 0.331 | 0.098 | -5.4 | 17.9, 17.9 |
| q3margin_starters_le6 | 12703 | 23.56 | 6.00 | -0.870 | +1.471 | 0.110 | 0.046 | -1613.2 | 20.3, 25.6 |
| q1ge12_q3le6_starters | 1354 | 23.50 | 6.57 | -1.220 | +1.827 | 0.128 | 0.061 | -321.6 | 15.9, 26.0 |
| q1le6_q3ge18_starters | 2896 | 19.71 | 5.55 | -0.266 | +0.200 | 0.241 | 0.084 | +1.8 | 17.9, 21.6 |

Reading: compare Q1-margin strata (12/18/24) vs Q3-margin strata. Jumps in P(M_rem<16) and dBIC by Q3 margin (conditioning on future blowout persistence) locate the pull cliff after Q1; fitted hazard quarter intercepts in §3 give the pregame-usable Q2/Q3 timing. Per-player minutes through halftime are in no verified source (player_q1 has Q1 + full only), so no HT-minute GMM is fabricated.

## 2. Data audit & guardrails

- Panel fs_nba_base+player_q1: merged 73943 open rows 54321 (closed excluded 1752); Nov28-29 excluded 615; seasons ['2023-24', '2024-25', '2025-26']; games 1284; dates 472.
- odds_hist.db (?mode=ro audit only): {'nba_prop_lines': 480392, 'range_utc': ['2023-10-24T23:30:00Z', '2026-04-12T22:10:00Z']}. Not used for ROI (consensus po/pu in fs_nba_base = consensus_main asks are the real-vig panel).
- Guardrail 1: translated_main_fair (fair==ask, zero-vig) NEVER used for any ROI/EDGE. Taker ROI asks = po/pu consensus with ceil(0.07·p(1-p)·100)/100 fee; primary liquidity filter vig=po+pu−1 ≤ 0.05 (n tiny — see §6); vig≤0.08 shown only as sensitivity.
- Guardrail 2: ET slate_date. Panel date_et is ET; Dec-2026 tickers encode ET dates; no UTC [:10] slicing. F3 coverage in §7.
- Guardrail 3: maker ROI (§6) is raw counterfactual unless adverse-adjusted by the shadow_quotes.db fill-conditional sim (§5). No maker EDGE claimed from unconditional fills.

## 3. Anchored models & fold diagnostics (train-fold only; mu locked to M0 count mean)

mu_M0 = FBQ-361 M_TWO count mean (mu5 NB2-GLM on blowout12 rows, EB-rate·Rhat otherwise; Rhat = MIN_FEATS ridge). M0 = verbatim FBQ-361 M_HYB (logistic recalibration of M_TWO) via ref.nba_models. Anchored NB2/ZINB keep mu=mu_M0, rate=mu_M0/Rhat, and learn only (a) per-stat alpha MLE at fixed mu + EB player alpha, (b) HT/Q3 discrete survival hazard pmf over remaining minutes (Q2/Q3/Q4/OT intercepts; features: Q1 margin, spread, pace, foul/min fragility, Skellam/Normal blowout prob, train-only coach pull rate), (c) ZINB pi(x) at fixed mu (ZINB only). ANCHOR_GAUSS = same anchored NB2 with M0-style Gaussian Rhat minutes (hazard ablation).

| Fold | sigma_R | tau cold/std | alpha per-stat (pts/reb/ast) | EB alpha mean | hazard Q2/Q3/Q4/OT intercepts | surv test mean min (blow12) | pi test mean |
|---|---|---|---|---|---|---|---|
| F1 | 5.46 | 400/200 | 0.364/0.120/0.164 | 0.195 | -4.92, -2.57, -0.78, +0.25 | 19.54 (18.892123638538425) | 0.031 |
| F2 | 5.42 | 1000/1000 | 0.349/0.114/0.142 | 0.192 | -4.89, -2.56, -0.74, +0.44 | 19.27 (18.678918083362593) | 0.029 |

## 4. Main-line OOS metrics vs M0 (tails by M0 prob; alt tails in §5)

| Fold | Group | Model | n | Event | Mean p | Brier | LogLoss | ECE |
|---|---|---|---|---|---|---|---|---|
| F1 | pooled | M0 | 18518 | 0.4662 | 0.4556 | 0.2161 | 0.6228 | 0.0187 |
| F1 | pooled | NB2_BASE | 18518 | 0.4662 | 0.4611 | 0.2319 | 0.6634 | 0.0699 |
| F1 | pooled | ANCHOR_NB2 | 18518 | 0.4662 | 0.4355 | 0.2223 | 0.6370 | 0.0326 |
| F1 | pooled | ANCHOR_ZINB | 18518 | 0.4662 | 0.4232 | 0.2221 | 0.6367 | 0.0430 |
| F1 | pooled | ANCHOR_GAUSS | 18518 | 0.4662 | 0.4590 | 0.2221 | 0.6371 | 0.0327 |
| F1 | tail_m0_ge80 | M0 | 716 | 0.8897 | 0.8562 | 0.0978 | 0.3444 | 0.0338 |
| F1 | tail_m0_ge80 | NB2_BASE | 716 | 0.8897 | 0.8303 | 0.1053 | 0.3664 | 0.0663 |
| F1 | tail_m0_ge80 | ANCHOR_NB2 | 716 | 0.8897 | 0.8248 | 0.1052 | 0.3619 | 0.0649 |
| F1 | tail_m0_ge80 | ANCHOR_ZINB | 716 | 0.8897 | 0.8162 | 0.1057 | 0.3627 | 0.0735 |
| F1 | tail_m0_ge80 | ANCHOR_GAUSS | 716 | 0.8897 | 0.8667 | 0.1011 | 0.3505 | 0.0413 |
| F1 | tail_m0_ge90 | M0 | 123 | 0.9268 | 0.9279 | 0.0672 | 0.2557 | 0.0011 |
| F1 | tail_m0_ge90 | NB2_BASE | 123 | 0.9268 | 0.9033 | 0.0777 | 0.3090 | 0.0955 |
| F1 | tail_m0_ge90 | ANCHOR_NB2 | 123 | 0.9268 | 0.9017 | 0.0762 | 0.2912 | 0.0706 |
| F1 | tail_m0_ge90 | ANCHOR_ZINB | 123 | 0.9268 | 0.8948 | 0.0753 | 0.2848 | 0.0347 |
| F1 | tail_m0_ge90 | ANCHOR_GAUSS | 123 | 0.9268 | 0.9346 | 0.0738 | 0.2923 | 0.0792 |
| F1 | tail_m0_le20 | M0 | 1251 | 0.2462 | 0.1525 | 0.1951 | 0.5960 | 0.0937 |
| F1 | tail_m0_le20 | NB2_BASE | 1251 | 0.2462 | 0.1629 | 0.2098 | 0.6512 | 0.1411 |
| F1 | tail_m0_le20 | ANCHOR_NB2 | 1251 | 0.2462 | 0.1753 | 0.1932 | 0.5919 | 0.0751 |
| F1 | tail_m0_le20 | ANCHOR_ZINB | 1251 | 0.2462 | 0.1685 | 0.1942 | 0.5965 | 0.0850 |
| F1 | tail_m0_le20 | ANCHOR_GAUSS | 1251 | 0.2462 | 0.1771 | 0.1944 | 0.5973 | 0.0774 |
| F1 | blowout12 | M0 | 3885 | 0.4505 | 0.4370 | 0.2179 | 0.6283 | 0.0268 |
| F1 | blowout12 | NB2_BASE | 3885 | 0.4505 | 0.4616 | 0.2315 | 0.6619 | 0.0751 |
| F1 | blowout12 | ANCHOR_NB2 | 3885 | 0.4505 | 0.4361 | 0.2306 | 0.6583 | 0.0729 |
| F1 | blowout12 | ANCHOR_ZINB | 3885 | 0.4505 | 0.4194 | 0.2287 | 0.6543 | 0.0679 |
| F1 | blowout12 | ANCHOR_GAUSS | 3885 | 0.4505 | 0.4538 | 0.2328 | 0.6650 | 0.0839 |
| F1 | alt_wing | M0 | 1342 | 0.4709 | 0.4532 | 0.2254 | 0.6452 | 0.0641 |
| F1 | alt_wing | NB2_BASE | 1342 | 0.4709 | 0.4102 | 0.2416 | 0.6952 | 0.1094 |
| F1 | alt_wing | ANCHOR_NB2 | 1342 | 0.4709 | 0.4034 | 0.2422 | 0.6862 | 0.0912 |
| F1 | alt_wing | ANCHOR_ZINB | 1342 | 0.4709 | 0.3903 | 0.2427 | 0.6884 | 0.0974 |
| F1 | alt_wing | ANCHOR_GAUSS | 1342 | 0.4709 | 0.4188 | 0.2441 | 0.6939 | 0.1001 |
| F2 | pooled | M0 | 17532 | 0.4669 | 0.4695 | 0.2127 | 0.6145 | 0.0238 |
| F2 | pooled | NB2_BASE | 17532 | 0.4669 | 0.4637 | 0.2280 | 0.6529 | 0.0539 |
| F2 | pooled | ANCHOR_NB2 | 17532 | 0.4669 | 0.4414 | 0.2204 | 0.6314 | 0.0281 |
| F2 | pooled | ANCHOR_ZINB | 17532 | 0.4669 | 0.4296 | 0.2203 | 0.6314 | 0.0373 |
| F2 | pooled | ANCHOR_GAUSS | 17532 | 0.4669 | 0.4661 | 0.2200 | 0.6308 | 0.0254 |
| F2 | tail_m0_ge80 | M0 | 768 | 0.8984 | 0.8578 | 0.0913 | 0.3277 | 0.0406 |
| F2 | tail_m0_ge80 | NB2_BASE | 768 | 0.8984 | 0.8379 | 0.0956 | 0.3375 | 0.0605 |
| F2 | tail_m0_ge80 | ANCHOR_NB2 | 768 | 0.8984 | 0.8318 | 0.0958 | 0.3369 | 0.0666 |
| F2 | tail_m0_ge80 | ANCHOR_ZINB | 768 | 0.8984 | 0.8222 | 0.0968 | 0.3403 | 0.0762 |
| F2 | tail_m0_ge80 | ANCHOR_GAUSS | 768 | 0.8984 | 0.8757 | 0.0914 | 0.3212 | 0.0228 |
| F2 | tail_m0_ge90 | M0 | 134 | 0.9627 | 0.9297 | 0.0379 | 0.1776 | 0.0329 |
| F2 | tail_m0_ge90 | NB2_BASE | 134 | 0.9627 | 0.9158 | 0.0412 | 0.1900 | 0.0469 |
| F2 | tail_m0_ge90 | ANCHOR_NB2 | 134 | 0.9627 | 0.9131 | 0.0406 | 0.1911 | 0.0583 |
| F2 | tail_m0_ge90 | ANCHOR_ZINB | 134 | 0.9627 | 0.9063 | 0.0411 | 0.1929 | 0.0620 |
| F2 | tail_m0_ge90 | ANCHOR_GAUSS | 134 | 0.9627 | 0.9482 | 0.0378 | 0.1818 | 0.0145 |
| F2 | tail_m0_le20 | M0 | 829 | 0.2256 | 0.1585 | 0.1797 | 0.5525 | 0.0670 |
| F2 | tail_m0_le20 | NB2_BASE | 829 | 0.2256 | 0.1591 | 0.1994 | 0.6179 | 0.1291 |
| F2 | tail_m0_le20 | ANCHOR_NB2 | 829 | 0.2256 | 0.1851 | 0.1784 | 0.5500 | 0.0555 |
| F2 | tail_m0_le20 | ANCHOR_ZINB | 829 | 0.2256 | 0.1775 | 0.1790 | 0.5531 | 0.0615 |
| F2 | tail_m0_le20 | ANCHOR_GAUSS | 829 | 0.2256 | 0.1880 | 0.1791 | 0.5528 | 0.0669 |
| F2 | blowout12 | M0 | 2883 | 0.4603 | 0.4515 | 0.2130 | 0.6160 | 0.0229 |
| F2 | blowout12 | NB2_BASE | 2883 | 0.4603 | 0.4636 | 0.2274 | 0.6510 | 0.0635 |
| F2 | blowout12 | ANCHOR_NB2 | 2883 | 0.4603 | 0.4404 | 0.2275 | 0.6492 | 0.0559 |
| F2 | blowout12 | ANCHOR_ZINB | 2883 | 0.4603 | 0.4254 | 0.2266 | 0.6480 | 0.0537 |
| F2 | blowout12 | ANCHOR_GAUSS | 2883 | 0.4603 | 0.4599 | 0.2289 | 0.6535 | 0.0690 |
| F2 | alt_wing | M0 | 1229 | 0.4858 | 0.4722 | 0.2110 | 0.6104 | 0.0284 |
| F2 | alt_wing | NB2_BASE | 1229 | 0.4858 | 0.4296 | 0.2322 | 0.6673 | 0.0858 |
| F2 | alt_wing | ANCHOR_NB2 | 1229 | 0.4858 | 0.4272 | 0.2382 | 0.6732 | 0.0957 |
| F2 | alt_wing | ANCHOR_ZINB | 1229 | 0.4858 | 0.4129 | 0.2380 | 0.6730 | 0.0950 |
| F2 | alt_wing | ANCHOR_GAUSS | 1229 | 0.4858 | 0.4474 | 0.2391 | 0.6775 | 0.1045 |

### Primary gate tests (improvement = M0 loss − anchored loss; >0 better)

| Fold | Group | Model | Metric | Cluster | Impr. | 95% CI | p | BH q |
|---|---|---|---|---|---|---|---|---|
| F1 | pooled | ANCHOR_NB2 | brier | game | -0.00622 | [-0.00769, -0.00477] | 0.0020 | 0.0029 |
| F1 | pooled | ANCHOR_NB2 | brier | date | -0.00622 | [-0.00774, -0.00479] | 0.0020 | 0.0029 |
| F1 | pooled | ANCHOR_NB2 | log_loss | game | -0.01416 | [-0.01775, -0.01074] | 0.0020 | 0.0029 |
| F1 | pooled | ANCHOR_NB2 | log_loss | date | -0.01416 | [-0.01796, -0.01076] | 0.0020 | 0.0029 |
| F1 | pooled | ANCHOR_ZINB | brier | game | -0.00598 | [-0.00745, -0.00454] | 0.0020 | 0.0029 |
| F1 | pooled | ANCHOR_ZINB | brier | date | -0.00598 | [-0.00751, -0.00460] | 0.0020 | 0.0029 |
| F1 | pooled | ANCHOR_ZINB | log_loss | game | -0.01389 | [-0.01751, -0.01051] | 0.0020 | 0.0029 |
| F1 | pooled | ANCHOR_ZINB | log_loss | date | -0.01389 | [-0.01766, -0.01049] | 0.0020 | 0.0029 |
| F1 | pooled | ANCHOR_GAUSS | brier | game | -0.00596 | [-0.00751, -0.00452] | 0.0020 | 0.0029 |
| F1 | pooled | ANCHOR_GAUSS | brier | date | -0.00596 | [-0.00760, -0.00444] | 0.0020 | 0.0029 |
| F1 | pooled | ANCHOR_GAUSS | log_loss | game | -0.01425 | [-0.01837, -0.01065] | 0.0020 | 0.0029 |
| F1 | pooled | ANCHOR_GAUSS | log_loss | date | -0.01425 | [-0.01836, -0.01028] | 0.0020 | 0.0029 |
| F1 | tail_m0_ge80 | ANCHOR_NB2 | brier | game | -0.00747 | [-0.01188, -0.00303] | 0.0060 | 0.0086 |
| F1 | tail_m0_ge80 | ANCHOR_NB2 | brier | date | -0.00747 | [-0.01185, -0.00312] | 0.0020 | 0.0029 |
| F1 | tail_m0_ge80 | ANCHOR_NB2 | log_loss | game | -0.01752 | [-0.03083, -0.00326] | 0.0200 | 0.0270 |
| F1 | tail_m0_ge80 | ANCHOR_NB2 | log_loss | date | -0.01752 | [-0.03111, -0.00424] | 0.0140 | 0.0192 |
| F1 | tail_m0_ge80 | ANCHOR_ZINB | brier | game | -0.00788 | [-0.01238, -0.00336] | 0.0020 | 0.0029 |
| F1 | tail_m0_ge80 | ANCHOR_ZINB | brier | date | -0.00788 | [-0.01246, -0.00325] | 0.0020 | 0.0029 |
| F1 | tail_m0_ge80 | ANCHOR_ZINB | log_loss | game | -0.01825 | [-0.03150, -0.00455] | 0.0160 | 0.0218 |
| F1 | tail_m0_ge80 | ANCHOR_ZINB | log_loss | date | -0.01825 | [-0.03104, -0.00436] | 0.0140 | 0.0192 |
| F1 | tail_m0_ge80 | ANCHOR_GAUSS | brier | game | -0.00327 | [-0.00707, +0.00068] | 0.1159 | 0.1454 |
| F1 | tail_m0_ge80 | ANCHOR_GAUSS | brier | date | -0.00327 | [-0.00720, +0.00050] | 0.1019 | 0.1313 |
| F1 | tail_m0_ge80 | ANCHOR_GAUSS | log_loss | game | -0.00611 | [-0.02144, +0.00945] | 0.5455 | 0.6386 |
| F1 | tail_m0_ge80 | ANCHOR_GAUSS | log_loss | date | -0.00611 | [-0.02101, +0.00864] | 0.4476 | 0.5272 |
| F1 | tail_m0_ge90 | ANCHOR_NB2 | brier | game | -0.00902 | [-0.01355, -0.00472] | 0.0020 | 0.0029 |
| F1 | tail_m0_ge90 | ANCHOR_NB2 | brier | date | -0.00902 | [-0.01346, -0.00489] | 0.0020 | 0.0029 |
| F1 | tail_m0_ge90 | ANCHOR_NB2 | log_loss | game | -0.03558 | [-0.05438, -0.01660] | 0.0020 | 0.0029 |
| F1 | tail_m0_ge90 | ANCHOR_NB2 | log_loss | date | -0.03558 | [-0.05425, -0.01716] | 0.0020 | 0.0029 |
| F1 | tail_m0_ge90 | ANCHOR_ZINB | brier | game | -0.00814 | [-0.01325, -0.00367] | 0.0020 | 0.0029 |
| F1 | tail_m0_ge90 | ANCHOR_ZINB | brier | date | -0.00814 | [-0.01264, -0.00390] | 0.0020 | 0.0029 |
| F1 | tail_m0_ge90 | ANCHOR_ZINB | log_loss | game | -0.02912 | [-0.04905, -0.00874] | 0.0060 | 0.0086 |
| F1 | tail_m0_ge90 | ANCHOR_ZINB | log_loss | date | -0.02912 | [-0.04806, -0.01099] | 0.0020 | 0.0029 |
| F1 | tail_m0_ge90 | ANCHOR_GAUSS | brier | game | -0.00666 | [-0.01088, -0.00299] | 0.0020 | 0.0029 |
| F1 | tail_m0_ge90 | ANCHOR_GAUSS | brier | date | -0.00666 | [-0.01088, -0.00284] | 0.0020 | 0.0029 |
| F1 | tail_m0_ge90 | ANCHOR_GAUSS | log_loss | game | -0.03659 | [-0.07224, -0.00763] | 0.0120 | 0.0168 |
| F1 | tail_m0_ge90 | ANCHOR_GAUSS | log_loss | date | -0.03659 | [-0.07110, -0.00616] | 0.0080 | 0.0113 |
| F1 | tail_m0_le20 | ANCHOR_NB2 | brier | game | +0.00191 | [-0.00195, +0.00600] | 0.3696 | 0.4408 |
| F1 | tail_m0_le20 | ANCHOR_NB2 | brier | date | +0.00191 | [-0.00190, +0.00610] | 0.4016 | 0.4760 |
| F1 | tail_m0_le20 | ANCHOR_NB2 | log_loss | game | +0.00402 | [-0.00985, +0.01926] | 0.6533 | 0.7467 |
| F1 | tail_m0_le20 | ANCHOR_NB2 | log_loss | date | +0.00402 | [-0.01054, +0.01842] | 0.6274 | 0.7236 |
| F1 | tail_m0_le20 | ANCHOR_ZINB | brier | game | +0.00092 | [-0.00288, +0.00498] | 0.6953 | 0.7899 |
| F1 | tail_m0_le20 | ANCHOR_ZINB | brier | date | +0.00092 | [-0.00275, +0.00496] | 0.7013 | 0.7921 |
| F1 | tail_m0_le20 | ANCHOR_ZINB | log_loss | game | -0.00056 | [-0.01470, +0.01486] | 0.9171 | 0.9386 |
| F1 | tail_m0_le20 | ANCHOR_ZINB | log_loss | date | -0.00056 | [-0.01564, +0.01386] | 0.8951 | 0.9281 |
| F1 | tail_m0_le20 | ANCHOR_GAUSS | brier | game | +0.00076 | [-0.00361, +0.00529] | 0.7792 | 0.8620 |
| F1 | tail_m0_le20 | ANCHOR_GAUSS | brier | date | +0.00076 | [-0.00338, +0.00533] | 0.7792 | 0.8620 |
| F1 | tail_m0_le20 | ANCHOR_GAUSS | log_loss | game | -0.00136 | [-0.01670, +0.01506] | 0.8531 | 0.9050 |
| F1 | tail_m0_le20 | ANCHOR_GAUSS | log_loss | date | -0.00136 | [-0.01664, +0.01489] | 0.8052 | 0.8799 |
| F1 | blowout12 | ANCHOR_NB2 | brier | game | -0.01273 | [-0.01614, -0.00926] | 0.0020 | 0.0029 |
| F1 | blowout12 | ANCHOR_NB2 | brier | date | -0.01273 | [-0.01638, -0.00915] | 0.0020 | 0.0029 |
| F1 | blowout12 | ANCHOR_NB2 | log_loss | game | -0.02995 | [-0.03841, -0.02145] | 0.0020 | 0.0029 |
| F1 | blowout12 | ANCHOR_NB2 | log_loss | date | -0.02995 | [-0.03907, -0.02091] | 0.0020 | 0.0029 |
| F1 | blowout12 | ANCHOR_ZINB | brier | game | -0.01078 | [-0.01409, -0.00746] | 0.0020 | 0.0029 |
| F1 | blowout12 | ANCHOR_ZINB | brier | date | -0.01078 | [-0.01436, -0.00742] | 0.0020 | 0.0029 |
| F1 | blowout12 | ANCHOR_ZINB | log_loss | game | -0.02602 | [-0.03440, -0.01771] | 0.0020 | 0.0029 |
| F1 | blowout12 | ANCHOR_ZINB | log_loss | date | -0.02602 | [-0.03488, -0.01770] | 0.0020 | 0.0029 |
| F1 | blowout12 | ANCHOR_GAUSS | brier | game | -0.01491 | [-0.01860, -0.01133] | 0.0020 | 0.0029 |
| F1 | blowout12 | ANCHOR_GAUSS | brier | date | -0.01491 | [-0.01870, -0.01105] | 0.0020 | 0.0029 |
| F1 | blowout12 | ANCHOR_GAUSS | log_loss | game | -0.03670 | [-0.04598, -0.02788] | 0.0020 | 0.0029 |
| F1 | blowout12 | ANCHOR_GAUSS | log_loss | date | -0.03670 | [-0.04622, -0.02766] | 0.0020 | 0.0029 |
| F1 | alt_wing | ANCHOR_NB2 | brier | game | -0.01680 | [-0.02346, -0.00961] | 0.0020 | 0.0029 |
| F1 | alt_wing | ANCHOR_NB2 | brier | date | -0.01680 | [-0.02529, -0.00837] | 0.0020 | 0.0029 |
| F1 | alt_wing | ANCHOR_NB2 | log_loss | game | -0.04094 | [-0.05816, -0.02289] | 0.0020 | 0.0029 |
| F1 | alt_wing | ANCHOR_NB2 | log_loss | date | -0.04094 | [-0.06146, -0.01957] | 0.0020 | 0.0029 |
| F1 | alt_wing | ANCHOR_ZINB | brier | game | -0.01726 | [-0.02383, -0.01001] | 0.0020 | 0.0029 |
| F1 | alt_wing | ANCHOR_ZINB | brier | date | -0.01726 | [-0.02569, -0.00852] | 0.0020 | 0.0029 |
| F1 | alt_wing | ANCHOR_ZINB | log_loss | game | -0.04322 | [-0.06077, -0.02485] | 0.0020 | 0.0029 |
| F1 | alt_wing | ANCHOR_ZINB | log_loss | date | -0.04322 | [-0.06403, -0.02116] | 0.0020 | 0.0029 |
| F1 | alt_wing | ANCHOR_GAUSS | brier | game | -0.01871 | [-0.02598, -0.01130] | 0.0020 | 0.0029 |
| F1 | alt_wing | ANCHOR_GAUSS | brier | date | -0.01871 | [-0.02762, -0.01008] | 0.0020 | 0.0029 |
| F1 | alt_wing | ANCHOR_GAUSS | log_loss | game | -0.04863 | [-0.06606, -0.02969] | 0.0020 | 0.0029 |
| F1 | alt_wing | ANCHOR_GAUSS | log_loss | date | -0.04863 | [-0.07077, -0.02616] | 0.0020 | 0.0029 |
| F2 | pooled | ANCHOR_NB2 | brier | game | -0.00766 | [-0.00908, -0.00619] | 0.0020 | 0.0029 |
| F2 | pooled | ANCHOR_NB2 | brier | date | -0.00766 | [-0.00906, -0.00627] | 0.0020 | 0.0029 |
| F2 | pooled | ANCHOR_NB2 | log_loss | game | -0.01690 | [-0.02020, -0.01348] | 0.0020 | 0.0029 |
| F2 | pooled | ANCHOR_NB2 | log_loss | date | -0.01690 | [-0.02016, -0.01367] | 0.0020 | 0.0029 |
| F2 | pooled | ANCHOR_ZINB | brier | game | -0.00756 | [-0.00897, -0.00615] | 0.0020 | 0.0029 |
| F2 | pooled | ANCHOR_ZINB | brier | date | -0.00756 | [-0.00898, -0.00613] | 0.0020 | 0.0029 |
| F2 | pooled | ANCHOR_ZINB | log_loss | game | -0.01695 | [-0.02034, -0.01349] | 0.0020 | 0.0029 |
| F2 | pooled | ANCHOR_ZINB | log_loss | date | -0.01695 | [-0.02030, -0.01351] | 0.0020 | 0.0029 |
| F2 | pooled | ANCHOR_GAUSS | brier | game | -0.00724 | [-0.00868, -0.00581] | 0.0020 | 0.0029 |
| F2 | pooled | ANCHOR_GAUSS | brier | date | -0.00724 | [-0.00867, -0.00583] | 0.0020 | 0.0029 |
| F2 | pooled | ANCHOR_GAUSS | log_loss | game | -0.01630 | [-0.01994, -0.01284] | 0.0020 | 0.0029 |
| F2 | pooled | ANCHOR_GAUSS | log_loss | date | -0.01630 | [-0.01988, -0.01280] | 0.0020 | 0.0029 |
| F2 | tail_m0_ge80 | ANCHOR_NB2 | brier | game | -0.00447 | [-0.00859, -0.00063] | 0.0300 | 0.0397 |
| F2 | tail_m0_ge80 | ANCHOR_NB2 | brier | date | -0.00447 | [-0.00841, -0.00085] | 0.0260 | 0.0349 |
| F2 | tail_m0_ge80 | ANCHOR_NB2 | log_loss | game | -0.00918 | [-0.02104, +0.00225] | 0.1299 | 0.1609 |
| F2 | tail_m0_ge80 | ANCHOR_NB2 | log_loss | date | -0.00918 | [-0.02061, +0.00161] | 0.1159 | 0.1454 |
| F2 | tail_m0_ge80 | ANCHOR_ZINB | brier | game | -0.00550 | [-0.00964, -0.00129] | 0.0140 | 0.0192 |
| F2 | tail_m0_ge80 | ANCHOR_ZINB | brier | date | -0.00550 | [-0.00963, -0.00164] | 0.0080 | 0.0113 |
| F2 | tail_m0_ge80 | ANCHOR_ZINB | log_loss | game | -0.01255 | [-0.02484, -0.00020] | 0.0480 | 0.0631 |
| F2 | tail_m0_ge80 | ANCHOR_ZINB | log_loss | date | -0.01255 | [-0.02459, -0.00128] | 0.0300 | 0.0397 |
| F2 | tail_m0_ge80 | ANCHOR_GAUSS | brier | game | -0.00006 | [-0.00332, +0.00294] | 0.9810 | 0.9810 |
| F2 | tail_m0_ge80 | ANCHOR_GAUSS | brier | date | -0.00006 | [-0.00320, +0.00298] | 0.9451 | 0.9550 |
| F2 | tail_m0_ge80 | ANCHOR_GAUSS | log_loss | game | +0.00652 | [-0.00543, +0.01843] | 0.3237 | 0.3884 |
| F2 | tail_m0_ge80 | ANCHOR_GAUSS | log_loss | date | +0.00652 | [-0.00508, +0.01677] | 0.2577 | 0.3112 |
| F2 | tail_m0_ge90 | ANCHOR_NB2 | brier | game | -0.00275 | [-0.00561, +0.00100] | 0.1518 | 0.1845 |
| F2 | tail_m0_ge90 | ANCHOR_NB2 | brier | date | -0.00275 | [-0.00571, +0.00123] | 0.1399 | 0.1721 |
| F2 | tail_m0_ge90 | ANCHOR_NB2 | log_loss | game | -0.01356 | [-0.02747, +0.00414] | 0.1419 | 0.1735 |
| F2 | tail_m0_ge90 | ANCHOR_NB2 | log_loss | date | -0.01356 | [-0.02792, +0.00451] | 0.1219 | 0.1520 |
| F2 | tail_m0_ge90 | ANCHOR_ZINB | brier | game | -0.00323 | [-0.00607, +0.00068] | 0.1039 | 0.1330 |
| F2 | tail_m0_ge90 | ANCHOR_ZINB | brier | date | -0.00323 | [-0.00617, +0.00067] | 0.1099 | 0.1397 |
| F2 | tail_m0_ge90 | ANCHOR_ZINB | log_loss | game | -0.01537 | [-0.02837, +0.00239] | 0.0799 | 0.1044 |
| F2 | tail_m0_ge90 | ANCHOR_ZINB | log_loss | date | -0.01537 | [-0.02912, +0.00175] | 0.0899 | 0.1166 |
| F2 | tail_m0_ge90 | ANCHOR_GAUSS | brier | game | +0.00007 | [-0.00301, +0.00294] | 0.9191 | 0.9386 |
| F2 | tail_m0_ge90 | ANCHOR_GAUSS | brier | date | +0.00007 | [-0.00263, +0.00295] | 0.9650 | 0.9701 |
| F2 | tail_m0_ge90 | ANCHOR_GAUSS | log_loss | game | -0.00421 | [-0.03792, +0.02209] | 0.8092 | 0.8799 |
| F2 | tail_m0_ge90 | ANCHOR_GAUSS | log_loss | date | -0.00421 | [-0.03336, +0.02163] | 0.8172 | 0.8815 |
| F2 | tail_m0_le20 | ANCHOR_NB2 | brier | game | +0.00126 | [-0.00341, +0.00541] | 0.6294 | 0.7236 |
| F2 | tail_m0_le20 | ANCHOR_NB2 | brier | date | +0.00126 | [-0.00285, +0.00555] | 0.5854 | 0.6812 |
| F2 | tail_m0_le20 | ANCHOR_NB2 | log_loss | game | +0.00252 | [-0.01380, +0.01685] | 0.8112 | 0.8799 |
| F2 | tail_m0_le20 | ANCHOR_NB2 | log_loss | date | +0.00252 | [-0.01142, +0.01737] | 0.7732 | 0.8620 |
| F2 | tail_m0_le20 | ANCHOR_ZINB | brier | game | +0.00066 | [-0.00403, +0.00478] | 0.8392 | 0.8951 |
| F2 | tail_m0_le20 | ANCHOR_ZINB | brier | date | +0.00066 | [-0.00319, +0.00472] | 0.7812 | 0.8620 |
| F2 | tail_m0_le20 | ANCHOR_ZINB | log_loss | game | -0.00065 | [-0.01662, +0.01304] | 0.8711 | 0.9190 |
| F2 | tail_m0_le20 | ANCHOR_ZINB | log_loss | date | -0.00065 | [-0.01469, +0.01359] | 0.8971 | 0.9281 |
| F2 | tail_m0_le20 | ANCHOR_GAUSS | brier | game | +0.00054 | [-0.00461, +0.00508] | 0.8871 | 0.9281 |
| F2 | tail_m0_le20 | ANCHOR_GAUSS | brier | date | +0.00054 | [-0.00385, +0.00515] | 0.8292 | 0.8894 |
| F2 | tail_m0_le20 | ANCHOR_GAUSS | log_loss | game | -0.00034 | [-0.01789, +0.01536] | 0.8991 | 0.9281 |
| F2 | tail_m0_le20 | ANCHOR_GAUSS | log_loss | date | -0.00034 | [-0.01572, +0.01525] | 0.9271 | 0.9418 |
| F2 | blowout12 | ANCHOR_NB2 | brier | game | -0.01449 | [-0.01800, -0.01108] | 0.0020 | 0.0029 |
| F2 | blowout12 | ANCHOR_NB2 | brier | date | -0.01449 | [-0.01778, -0.01085] | 0.0020 | 0.0029 |
| F2 | blowout12 | ANCHOR_NB2 | log_loss | game | -0.03324 | [-0.04114, -0.02508] | 0.0020 | 0.0029 |
| F2 | blowout12 | ANCHOR_NB2 | log_loss | date | -0.03324 | [-0.04094, -0.02464] | 0.0020 | 0.0029 |
| F2 | blowout12 | ANCHOR_ZINB | brier | game | -0.01364 | [-0.01714, -0.01029] | 0.0020 | 0.0029 |
| F2 | blowout12 | ANCHOR_ZINB | brier | date | -0.01364 | [-0.01687, -0.01000] | 0.0020 | 0.0029 |
| F2 | blowout12 | ANCHOR_ZINB | log_loss | game | -0.03203 | [-0.04034, -0.02428] | 0.0020 | 0.0029 |
| F2 | blowout12 | ANCHOR_ZINB | log_loss | date | -0.03203 | [-0.03975, -0.02345] | 0.0020 | 0.0029 |
| F2 | blowout12 | ANCHOR_GAUSS | brier | game | -0.01585 | [-0.01931, -0.01226] | 0.0020 | 0.0029 |
| F2 | blowout12 | ANCHOR_GAUSS | brier | date | -0.01585 | [-0.01918, -0.01233] | 0.0020 | 0.0029 |
| F2 | blowout12 | ANCHOR_GAUSS | log_loss | game | -0.03751 | [-0.04563, -0.02876] | 0.0020 | 0.0029 |
| F2 | blowout12 | ANCHOR_GAUSS | log_loss | date | -0.03751 | [-0.04549, -0.02900] | 0.0020 | 0.0029 |
| F2 | alt_wing | ANCHOR_NB2 | brier | game | -0.02716 | [-0.03618, -0.01890] | 0.0020 | 0.0029 |
| F2 | alt_wing | ANCHOR_NB2 | brier | date | -0.02716 | [-0.03586, -0.01823] | 0.0020 | 0.0029 |
| F2 | alt_wing | ANCHOR_NB2 | log_loss | game | -0.06284 | [-0.08614, -0.04299] | 0.0020 | 0.0029 |
| F2 | alt_wing | ANCHOR_NB2 | log_loss | date | -0.06284 | [-0.08474, -0.04100] | 0.0020 | 0.0029 |
| F2 | alt_wing | ANCHOR_ZINB | brier | game | -0.02699 | [-0.03605, -0.01848] | 0.0020 | 0.0029 |
| F2 | alt_wing | ANCHOR_ZINB | brier | date | -0.02699 | [-0.03570, -0.01821] | 0.0020 | 0.0029 |
| F2 | alt_wing | ANCHOR_ZINB | log_loss | game | -0.06262 | [-0.08550, -0.04237] | 0.0020 | 0.0029 |
| F2 | alt_wing | ANCHOR_ZINB | log_loss | date | -0.06262 | [-0.08487, -0.04080] | 0.0020 | 0.0029 |
| F2 | alt_wing | ANCHOR_GAUSS | brier | game | -0.02802 | [-0.03685, -0.01941] | 0.0020 | 0.0029 |
| F2 | alt_wing | ANCHOR_GAUSS | brier | date | -0.02802 | [-0.03631, -0.01903] | 0.0020 | 0.0029 |
| F2 | alt_wing | ANCHOR_GAUSS | log_loss | game | -0.06715 | [-0.09126, -0.04549] | 0.0020 | 0.0029 |
| F2 | alt_wing | ANCHOR_GAUSS | log_loss | date | -0.06715 | [-0.08867, -0.04323] | 0.0020 | 0.0029 |

## 5. Alt-line tails (fs_nba_base alt_yes/no rungs; M0_COUNT_ALT = anchored mu/alpha with Gaussian minutes — M0 count component proxy for alt needs)

| Fold | Group | Model | n | Event | Mean p | Brier | LogLoss |
|---|---|---|---|---|---|---|---|
| F1 | alt_pooled ({'NO': 148144, 'YES': 62539}) | ANCHOR_NB2 | 210683 | 0.8224 | 0.7944 | 0.1198 | 0.3728 |
| F1 | alt_pooled ({'NO': 148144, 'YES': 62539}) | ANCHOR_ZINB | 210683 | 0.8224 | 0.7919 | 0.1203 | 0.3740 |
| F1 | alt_pooled ({'NO': 148144, 'YES': 62539}) | M0_COUNT_ALT | 210683 | 0.8224 | 0.8004 | 0.1191 | 0.3717 |
| F1 | alt_ge80 ({'NO': 148144, 'YES': 62539}) | ANCHOR_NB2 | 123150 | 0.9230 | 0.8974 | 0.0648 | 0.2260 |
| F1 | alt_ge80 ({'NO': 148144, 'YES': 62539}) | ANCHOR_ZINB | 123150 | 0.9230 | 0.8959 | 0.0650 | 0.2265 |
| F1 | alt_ge80 ({'NO': 148144, 'YES': 62539}) | M0_COUNT_ALT | 123150 | 0.9230 | 0.9021 | 0.0644 | 0.2251 |
| F1 | alt_ge90 ({'NO': 148144, 'YES': 62539}) | ANCHOR_NB2 | 84133 | 0.9633 | 0.9433 | 0.0337 | 0.1340 |
| F1 | alt_ge90 ({'NO': 148144, 'YES': 62539}) | ANCHOR_ZINB | 84133 | 0.9633 | 0.9432 | 0.0337 | 0.1340 |
| F1 | alt_ge90 ({'NO': 148144, 'YES': 62539}) | M0_COUNT_ALT | 84133 | 0.9633 | 0.9461 | 0.0334 | 0.1331 |
| F2 | alt_pooled ({'NO': 140256, 'YES': 60190}) | ANCHOR_NB2 | 200446 | 0.8200 | 0.7921 | 0.1198 | 0.3730 |
| F2 | alt_pooled ({'NO': 140256, 'YES': 60190}) | ANCHOR_ZINB | 200446 | 0.8200 | 0.7895 | 0.1202 | 0.3740 |
| F2 | alt_pooled ({'NO': 140256, 'YES': 60190}) | M0_COUNT_ALT | 200446 | 0.8200 | 0.7983 | 0.1190 | 0.3716 |
| F2 | alt_ge80 ({'NO': 140256, 'YES': 60190}) | ANCHOR_NB2 | 115247 | 0.9225 | 0.8971 | 0.0647 | 0.2260 |
| F2 | alt_ge80 ({'NO': 140256, 'YES': 60190}) | ANCHOR_ZINB | 115247 | 0.9225 | 0.8955 | 0.0651 | 0.2268 |
| F2 | alt_ge80 ({'NO': 140256, 'YES': 60190}) | M0_COUNT_ALT | 115247 | 0.9225 | 0.9019 | 0.0644 | 0.2251 |
| F2 | alt_ge90 ({'NO': 140256, 'YES': 60190}) | ANCHOR_NB2 | 77992 | 0.9618 | 0.9436 | 0.0348 | 0.1369 |
| F2 | alt_ge90 ({'NO': 140256, 'YES': 60190}) | ANCHOR_ZINB | 77992 | 0.9618 | 0.9434 | 0.0350 | 0.1372 |
| F2 | alt_ge90 ({'NO': 140256, 'YES': 60190}) | M0_COUNT_ALT | 77992 | 0.9618 | 0.9466 | 0.0346 | 0.1361 |

Alt primary tests (anchored vs M0_COUNT_ALT):

| Fold | Group | Model | Metric | Cluster | Impr. | 95% CI | p | BH q |
|---|---|---|---|---|---|---|---|---|
| F1 | alt_pooled | ANCHOR_NB2 | brier | game | -0.00068 | [-0.00090, -0.00045] | 0.0020 | 0.0029 |
| F1 | alt_pooled | ANCHOR_NB2 | brier | date | -0.00068 | [-0.00090, -0.00045] | 0.0020 | 0.0029 |
| F1 | alt_pooled | ANCHOR_NB2 | log_loss | game | -0.00117 | [-0.00181, -0.00049] | 0.0020 | 0.0029 |
| F1 | alt_pooled | ANCHOR_NB2 | log_loss | date | -0.00117 | [-0.00181, -0.00048] | 0.0040 | 0.0058 |
| F1 | alt_pooled | ANCHOR_ZINB | brier | game | -0.00116 | [-0.00143, -0.00090] | 0.0020 | 0.0029 |
| F1 | alt_pooled | ANCHOR_ZINB | brier | date | -0.00116 | [-0.00141, -0.00090] | 0.0020 | 0.0029 |
| F1 | alt_pooled | ANCHOR_ZINB | log_loss | game | -0.00230 | [-0.00308, -0.00153] | 0.0020 | 0.0029 |
| F1 | alt_pooled | ANCHOR_ZINB | log_loss | date | -0.00230 | [-0.00306, -0.00154] | 0.0020 | 0.0029 |
| F1 | alt_ge80 | ANCHOR_NB2 | brier | game | -0.00037 | [-0.00048, -0.00025] | 0.0020 | 0.0029 |
| F1 | alt_ge80 | ANCHOR_NB2 | brier | date | -0.00037 | [-0.00049, -0.00026] | 0.0020 | 0.0029 |
| F1 | alt_ge80 | ANCHOR_NB2 | log_loss | game | -0.00084 | [-0.00124, -0.00039] | 0.0020 | 0.0029 |
| F1 | alt_ge80 | ANCHOR_NB2 | log_loss | date | -0.00084 | [-0.00132, -0.00036] | 0.0020 | 0.0029 |
| F1 | alt_ge80 | ANCHOR_ZINB | brier | game | -0.00062 | [-0.00077, -0.00046] | 0.0020 | 0.0029 |
| F1 | alt_ge80 | ANCHOR_ZINB | brier | date | -0.00062 | [-0.00079, -0.00047] | 0.0020 | 0.0029 |
| F1 | alt_ge80 | ANCHOR_ZINB | log_loss | game | -0.00134 | [-0.00186, -0.00078] | 0.0020 | 0.0029 |
| F1 | alt_ge80 | ANCHOR_ZINB | log_loss | date | -0.00134 | [-0.00190, -0.00079] | 0.0020 | 0.0029 |
| F1 | alt_ge90 | ANCHOR_NB2 | brier | game | -0.00023 | [-0.00031, -0.00015] | 0.0020 | 0.0029 |
| F1 | alt_ge90 | ANCHOR_NB2 | brier | date | -0.00023 | [-0.00030, -0.00016] | 0.0020 | 0.0029 |
| F1 | alt_ge90 | ANCHOR_NB2 | log_loss | game | -0.00089 | [-0.00126, -0.00053] | 0.0020 | 0.0029 |
| F1 | alt_ge90 | ANCHOR_NB2 | log_loss | date | -0.00089 | [-0.00121, -0.00054] | 0.0020 | 0.0029 |
| F1 | alt_ge90 | ANCHOR_ZINB | brier | game | -0.00028 | [-0.00037, -0.00017] | 0.0020 | 0.0029 |
| F1 | alt_ge90 | ANCHOR_ZINB | brier | date | -0.00028 | [-0.00037, -0.00018] | 0.0020 | 0.0029 |
| F1 | alt_ge90 | ANCHOR_ZINB | log_loss | game | -0.00093 | [-0.00135, -0.00051] | 0.0020 | 0.0029 |
| F1 | alt_ge90 | ANCHOR_ZINB | log_loss | date | -0.00093 | [-0.00132, -0.00049] | 0.0020 | 0.0029 |
| F2 | alt_pooled | ANCHOR_NB2 | brier | game | -0.00074 | [-0.00099, -0.00048] | 0.0020 | 0.0029 |
| F2 | alt_pooled | ANCHOR_NB2 | brier | date | -0.00074 | [-0.00100, -0.00050] | 0.0020 | 0.0029 |
| F2 | alt_pooled | ANCHOR_NB2 | log_loss | game | -0.00136 | [-0.00206, -0.00067] | 0.0020 | 0.0029 |
| F2 | alt_pooled | ANCHOR_NB2 | log_loss | date | -0.00136 | [-0.00207, -0.00067] | 0.0020 | 0.0029 |
| F2 | alt_pooled | ANCHOR_ZINB | brier | game | -0.00119 | [-0.00148, -0.00089] | 0.0020 | 0.0029 |
| F2 | alt_pooled | ANCHOR_ZINB | brier | date | -0.00119 | [-0.00153, -0.00088] | 0.0020 | 0.0029 |
| F2 | alt_pooled | ANCHOR_ZINB | log_loss | game | -0.00235 | [-0.00320, -0.00146] | 0.0020 | 0.0029 |
| F2 | alt_pooled | ANCHOR_ZINB | log_loss | date | -0.00235 | [-0.00328, -0.00149] | 0.0020 | 0.0029 |
| F2 | alt_ge80 | ANCHOR_NB2 | brier | game | -0.00038 | [-0.00049, -0.00025] | 0.0020 | 0.0029 |
| F2 | alt_ge80 | ANCHOR_NB2 | brier | date | -0.00038 | [-0.00049, -0.00027] | 0.0020 | 0.0029 |
| F2 | alt_ge80 | ANCHOR_NB2 | log_loss | game | -0.00093 | [-0.00140, -0.00045] | 0.0020 | 0.0029 |
| F2 | alt_ge80 | ANCHOR_NB2 | log_loss | date | -0.00093 | [-0.00141, -0.00046] | 0.0020 | 0.0029 |
| F2 | alt_ge80 | ANCHOR_ZINB | brier | game | -0.00076 | [-0.00093, -0.00058] | 0.0020 | 0.0029 |
| F2 | alt_ge80 | ANCHOR_ZINB | brier | date | -0.00076 | [-0.00093, -0.00058] | 0.0020 | 0.0029 |
| F2 | alt_ge80 | ANCHOR_ZINB | log_loss | game | -0.00174 | [-0.00233, -0.00110] | 0.0020 | 0.0029 |
| F2 | alt_ge80 | ANCHOR_ZINB | log_loss | date | -0.00174 | [-0.00232, -0.00111] | 0.0020 | 0.0029 |
| F2 | alt_ge90 | ANCHOR_NB2 | brier | game | -0.00022 | [-0.00029, -0.00014] | 0.0020 | 0.0029 |
| F2 | alt_ge90 | ANCHOR_NB2 | brier | date | -0.00022 | [-0.00029, -0.00014] | 0.0020 | 0.0029 |
| F2 | alt_ge90 | ANCHOR_NB2 | log_loss | game | -0.00083 | [-0.00121, -0.00041] | 0.0020 | 0.0029 |
| F2 | alt_ge90 | ANCHOR_NB2 | log_loss | date | -0.00083 | [-0.00119, -0.00044] | 0.0020 | 0.0029 |
| F2 | alt_ge90 | ANCHOR_ZINB | brier | game | -0.00036 | [-0.00047, -0.00025] | 0.0020 | 0.0029 |
| F2 | alt_ge90 | ANCHOR_ZINB | brier | date | -0.00036 | [-0.00047, -0.00026] | 0.0020 | 0.0029 |
| F2 | alt_ge90 | ANCHOR_ZINB | log_loss | game | -0.00114 | [-0.00159, -0.00065] | 0.0020 | 0.0029 |
| F2 | alt_ge90 | ANCHOR_ZINB | log_loss | date | -0.00114 | [-0.00156, -0.00066] | 0.0020 | 0.0029 |

### Shadow maker adverse-selection sim (shadow_quotes.db ?mode=ro, NBA prop)

- Matched settled tids: 2881 of 6203 NBA prop tids (Dec-2026). Fill = min(yes_ask pretip, after first quote) ≤ L=first yes_bid (strict); +1c variant ≤ L+0.01.
- Overall @L: P(fill)=0.398 (n=2881, fills=1147), E[y]=0.5627, E[y|fill]=0.5422842197035745, adverse (fill−uncond)=-0.02036763729052471 pp, fill−nofill=-0.033840347770473844 pp. @L+1c: P(fill)=0.832, adverse=0.015394887580191252 pp.
- L bucket L<=0.20: n=726, P(fill)=0.322, E[y|fill]=0.1282051282051282, adverse=0.02352193261284169 pp.
- L bucket 0.20<L<=0.50: n=432, P(fill)=0.593, E[y|fill]=0.296875, adverse=-0.017939814814814825 pp.
- L bucket 0.50<L<=0.80: n=821, P(fill)=0.430, E[y|fill]=0.71671388101983, adverse=-0.036026679272496365 pp.
- L bucket 0.80<L<=0.90: n=705, P(fill)=0.359, E[y|fill]=0.849802371541502, adverse=-0.0182827348414768 pp.
- L bucket L>0.90: n=197, P(fill)=0.259, E[y|fill]=0.9411764705882353, adverse=0.03254702896386985 pp.

## 6. Real-vig ROI (consensus po/pu asks, ceil fees) & maker-adjusted

Selection: best side edge ≥ delta (0.03/0.06), taker cost = ask + ceil fee(0.07). Primary filter vig≤0.05; vig≤0.08 is sensitivity only and cannot certify EDGE. Maker raw uses bid proxy (1−other ask) + ceil fee(0.0175); maker_adj subtracts the §5 overall adverse pp from every payoff (conservative haircut) — maker EDGE would require maker_adj CI>0 in both folds (it is not claimed from raw fills).

| Fold | Model | Kind | delta | Filter | Cluster | n_sel | Hit | ROI | 95% CI | p | BH q(fam) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | M0 | taker | 0.03 | vig_le08_sens | game | 14439 | 0.692 | +0.2473 | [+0.2345, +0.2609] | 0.0020 | 0.0020 |
| F1 | M0 | maker_raw | 0.03 | vig_le08_sens | game | 18493 | 0.657 | +0.3784 | [+0.3645, +0.3930] | 0.0020 | 0.0020 |
| F1 | M0 | taker | 0.06 | vig_le08_sens | game | 12507 | 0.706 | +0.2732 | [+0.2589, +0.2871] | 0.0020 | 0.0020 |
| F1 | M0 | maker_raw | 0.06 | vig_le08_sens | game | 16847 | 0.670 | +0.4069 | [+0.3919, +0.4219] | 0.0020 | 0.0020 |
| F1 | ANCHOR_NB2 | taker | 0.03 | vig_le08_sens | game | 14941 | 0.668 | +0.2058 | [+0.1928, +0.2205] | 0.0020 | 0.0020 |
| F1 | ANCHOR_NB2 | maker_raw | 0.03 | vig_le08_sens | game | 18492 | 0.640 | +0.3449 | [+0.3310, +0.3598] | 0.0020 | 0.0020 |
| F1 | ANCHOR_NB2 | taker | 0.06 | vig_le08_sens | game | 13177 | 0.680 | +0.2278 | [+0.2128, +0.2415] | 0.0020 | 0.0020 |
| F1 | ANCHOR_NB2 | maker_raw | 0.06 | vig_le08_sens | game | 17096 | 0.651 | +0.3678 | [+0.3533, +0.3828] | 0.0020 | 0.0020 |
| F1 | ANCHOR_ZINB | taker | 0.03 | vig_le08_sens | game | 15084 | 0.668 | +0.2069 | [+0.1934, +0.2205] | 0.0020 | 0.0020 |
| F1 | ANCHOR_ZINB | maker_raw | 0.03 | vig_le08_sens | game | 18494 | 0.641 | +0.3487 | [+0.3345, +0.3631] | 0.0020 | 0.0020 |
| F1 | ANCHOR_ZINB | taker | 0.06 | vig_le08_sens | game | 13325 | 0.680 | +0.2289 | [+0.2147, +0.2434] | 0.0020 | 0.0020 |
| F1 | ANCHOR_ZINB | maker_raw | 0.06 | vig_le08_sens | game | 17106 | 0.653 | +0.3719 | [+0.3575, +0.3873] | 0.0020 | 0.0020 |
| F2 | M0 | taker | 0.03 | vig_le08_sens | game | 13374 | 0.702 | +0.2658 | [+0.2514, +0.2806] | 0.0020 | 0.0020 |
| F2 | M0 | maker_raw | 0.03 | vig_le08_sens | game | 17361 | 0.665 | +0.3962 | [+0.3802, +0.4104] | 0.0020 | 0.0020 |
| F2 | M0 | taker | 0.06 | vig_le08_sens | game | 11709 | 0.719 | +0.2955 | [+0.2812, +0.3113] | 0.0020 | 0.0020 |
| F2 | M0 | maker_raw | 0.06 | vig_le08_sens | game | 15698 | 0.679 | +0.4258 | [+0.4088, +0.4432] | 0.0020 | 0.0020 |
| F2 | ANCHOR_NB2 | taker | 0.03 | vig_le08_sens | game | 13849 | 0.673 | +0.2154 | [+0.2013, +0.2300] | 0.0020 | 0.0020 |
| F2 | ANCHOR_NB2 | maker_raw | 0.03 | vig_le08_sens | game | 17361 | 0.643 | +0.3515 | [+0.3355, +0.3672] | 0.0020 | 0.0020 |
| F2 | ANCHOR_NB2 | taker | 0.06 | vig_le08_sens | game | 12164 | 0.685 | +0.2389 | [+0.2229, +0.2531] | 0.0020 | 0.0020 |
| F2 | ANCHOR_NB2 | maker_raw | 0.06 | vig_le08_sens | game | 15961 | 0.654 | +0.3740 | [+0.3580, +0.3888] | 0.0020 | 0.0020 |
| F2 | ANCHOR_ZINB | taker | 0.03 | vig_le08_sens | game | 13947 | 0.673 | +0.2157 | [+0.2011, +0.2290] | 0.0020 | 0.0020 |
| F2 | ANCHOR_ZINB | maker_raw | 0.03 | vig_le08_sens | game | 17361 | 0.644 | +0.3544 | [+0.3394, +0.3705] | 0.0020 | 0.0020 |
| F2 | ANCHOR_ZINB | taker | 0.06 | vig_le08_sens | game | 12334 | 0.686 | +0.2394 | [+0.2241, +0.2546] | 0.0020 | 0.0020 |
| F2 | ANCHOR_ZINB | maker_raw | 0.06 | vig_le08_sens | game | 15979 | 0.656 | +0.3790 | [+0.3635, +0.3947] | 0.0020 | 0.0020 |

Maker adverse-adjusted (game cluster):

| Fold | Model | delta | Filter | n_sel | ROI_adj | 95% CI | p |
|---|---|---|---|---|---|---|---|
| F1 | M0 | 0.03 | vig_le08_sens | 18493 | +0.3356 | [+0.3214, +0.3497] | 0.0020 |
| F1 | M0 | 0.06 | vig_le08_sens | 16847 | +0.3642 | [+0.3488, +0.3797] | 0.0020 |
| F1 | ANCHOR_NB2 | 0.03 | vig_le08_sens | 18492 | +0.3021 | [+0.2879, +0.3167] | 0.0020 |
| F1 | ANCHOR_NB2 | 0.06 | vig_le08_sens | 17096 | +0.3250 | [+0.3100, +0.3398] | 0.0020 |
| F1 | ANCHOR_ZINB | 0.03 | vig_le08_sens | 18494 | +0.3059 | [+0.2928, +0.3204] | 0.0020 |
| F1 | ANCHOR_ZINB | 0.06 | vig_le08_sens | 17106 | +0.3291 | [+0.3137, +0.3447] | 0.0020 |
| F2 | M0 | 0.03 | vig_le08_sens | 17361 | +0.3534 | [+0.3379, +0.3687] | 0.0020 |
| F2 | M0 | 0.06 | vig_le08_sens | 15698 | +0.3830 | [+0.3678, +0.3986] | 0.0020 |
| F2 | ANCHOR_NB2 | 0.03 | vig_le08_sens | 17361 | +0.3087 | [+0.2928, +0.3239] | 0.0020 |
| F2 | ANCHOR_NB2 | 0.06 | vig_le08_sens | 15961 | +0.3312 | [+0.3157, +0.3456] | 0.0020 |
| F2 | ANCHOR_ZINB | 0.03 | vig_le08_sens | 17361 | +0.3115 | [+0.2975, +0.3260] | 0.0020 |
| F2 | ANCHOR_ZINB | 0.06 | vig_le08_sens | 15979 | +0.3362 | [+0.3209, +0.3515] | 0.0020 |

Break-even vs consensus (mean best-side edge − taker fee): {"F1": {"M0": {"mean_be": 0.10076226011567489, "frac_gt0": 0.8166108651042229, "frac_gt_2c": 0.7453288692083379}, "ANCHOR_NB2": {"mean_be": 0.11573682918732438, "frac_gt0": 0.8393995031860892, "frac_gt_2c": 0.7771897613133167}, "ANCHOR_ZINB": {"mean_be": 0.1180691398409838, "frac_gt0": 0.8437736256615185, "frac_gt_2c": 0.7848039745112864}}, "F2": {"M0": {"mean_be": 0.09640050281985593, "frac_gt0": 0.8053844398813598, "frac_gt_2c": 0.7380789413643624}, "ANCHOR_NB2": {"mean_be": 0.10902175321038197, "frac_gt0": 0.829397672826831, "frac_gt_2c": 0.7656856034679443}, "ANCHOR_ZINB": {"mean_be": 0.11157283451549561, "frac_gt0": 0.835500798539813, "frac_gt_2c": 0.7731576545744924}}}

**Primary-filter verdict on ROI:** the vig≤0.05 liquidity filter produced **zero** taker/maker cells with n_sel≥30 in either fold (panel rate of vig=po+pu−1≤0.05 is ≈0.07%), so the pre-registered EDGE ROI gate is *not estimable* under its own filter and fails by construction. The vig≤0.08 rows above are sensitivity only against the book-consensus snapshot (not Kalshi executable asks) and are **not** certifiable EDGE; M0 itself shows larger sensitivity ROIs than either anchored model in both folds, so anchoring does not improve even the sensitivity ROI.

## 6b. Mechanism reading (why anchoring failed)

- Step-1: Q1-margin≥18/24 starter slices favour 1 component (dBIC −3.1/+11.6 at ≥18 all/starters mix; ≥24 n=154 starters unreliable), while Q3-margin≥18/24 starter slices raise P(M_rem<16) to 0.256/0.331 (vs 0.110 at Q3 ≤6) with weak 2-comp preference (dBIC −23.1/−5.4). Cross-slice: Q1≥12 but Q3≤6 starters P(<16)=0.128 vs Q1≤6 but Q3≥18 P(<16)=0.241 — pull follows *persistent* (Q3) blowouts, not Q1 blowouts alone, consistent with the hazard intercepts rising Q2→Q3→Q4 (−4.9/−2.6/−0.8). Per-player HT minutes are absent from all verified sources, so no HT-minute GMM is fabricated.
- Anchored NB2/ZINB pooled Brier is worse than M0 in both folds (F1 0.2223/0.2221 vs 0.2161; F2 0.2204/0.2203 vs 0.2127) and worse on ≥80/≥90 M0 tails; only ≤20 tail Brier is marginally better (−0.002/−0.001) with no log-loss gain. ANCHOR_GAUSS ≈ ANCHOR_NB2 (Δ≤0.0004), so the HT/Q3 hazard minutes pmf contributes nothing measurable — the gap to M0 is the lost FBQ-361 logistic recalibration: mu_anchor here is the M_TWO count mean, and ANCHOR_GAUSS Brier ≈ M_TWO (0.2218), not M_HYB/M0 (0.2161). Count-mean anchoring therefore does **not** import M0's probability calibration; a future anchor would need probability-inversion (solve mu from p_M0) rather than M_TWO-mean anchoring.
- The fitted hazard also over-predicts short remaining minutes (test P(rem<16)≈0.335 vs observed ≈0.25, same failure as FBQ-389), so its truncation shifts tails the wrong way on alt rungs: alt pooled/tail Brier for ANCHOR_NB2/ZINB is slightly worse than M0_COUNT_ALT in both folds (e.g. F1 alt≥90 0.0337/0.0337 vs 0.0334).
- Shadow maker sim: strict fill@L P=0.398 with E[y|fill]−E[y] = −2.04pp adverse (L+1c: P=0.832, +1.54pp — the +1c band is not adversely selected in Dec-2026 shadow data). Maker-adj ROIs remain positive only in the non-certifiable vig≤0.08 sensitivity vs the consensus bid proxy; under the primary vig≤0.05 filter there are no maker cells at all.

## 7. Gates, F3, multiplicity

- DEPLOYABLE FIX detail: {"ANCHOR_NB2": {"tail_m0_ge80": {"by_fold": {"F1": {"brier": false, "logloss": false, "both": false}, "F2": {"brier": false, "logloss": false, "both": false}}, "both_folds_brier": false, "both_folds_both": false}, "tail_m0_ge90": {"by_fold": {"F1": {"brier": false, "logloss": false, "both": false}, "F2": {"brier": false, "logloss": false, "both": false}}, "both_folds_brier": false, "both_folds_both": false}, "alt_ge80": {"by_fold": {"F1": {"brier": false, "logloss": false, "both": false}, "F2": {"brier": false, "logloss": false, "both": false}}, "both_folds_brier": false, "both_folds_both": false}, "alt_ge90": {"by_fold": {"F1": {"brier": false, "logloss": false, "both": false}, "F2": {"brier": false, "logloss": false, "both": false}}, "both_folds_brier": false, "both_folds_both": false}, "pooled": {"by_fold": {"F1": {"brier": false, "logloss": false, "both": false}, "F2": {"brier": false, "logloss": false, "both": false}}, "both_folds_brier": false, "both_folds_both": false}}, "ANCHOR_ZINB": {"tail_m0_ge80": {"by_fold": {"F1": {"brier": false, "logloss": false, "both": false}, "F2": {"brier": false, "logloss": false, "both": false}}, "both_folds_brier": false, "both_folds_both": false}, "tail_m0_ge90": {"by_fold": {"F1": {"brier": false, "logloss": false, "both": false}, "F2": {"brier": false, "logloss": false, "both": false}}, "both_folds_brier": false, "both_folds_both": false}, "alt_ge80": {"by_fold": {"F1": {"brier": false, "logloss": false, "both": false}, "F2": {"brier": false, "logloss": false, "both": false}}, "both_folds_brier": false, "both_folds_both": false}, "alt_ge90": {"by_fold": {"F1": {"brier": false, "logloss": false, "both": false}, "F2": {"brier": false, "logloss": false, "both": false}}, "both_folds_brier": false, "both_folds_both": false}, "pooled": {"by_fold": {"F1": {"brier": false, "logloss": false, "both": false}, "F2": {"brier": false, "logloss": false, "both": false}}, "both_folds_brier": false, "both_folds_both": false}}}
- EDGE detail (requires taker vig≤0.05 ROI>0 both folds, BH≤0.05, game+date CI>0): {"ANCHOR_NB2": {"model_tail_pass": false, "taker_roi_vigle05_d06_pass": false, "roi_cells": {"F1": [null, null], "F2": [null, null]}, "edge": false}, "ANCHOR_ZINB": {"model_tail_pass": false, "taker_roi_vigle05_d06_pass": false, "roi_cells": {"F1": [null, null], "F2": [null, null]}, "edge": false}}
- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False []).
- F3 Dec-2026 zero-refit: status=not_estimable_no_dec2026_q1_panel_for_anchored_model — fs_nba_base ends 2025-26 (2026-04-12); player_q1.pkl max date 2026-10-30 with no Dec-2026 Q1 states; anchored model requires Q1 margin/minutes + consensus main line joined at ET slate, unavailable Dec-2026. Coverage counted (not modelled): results.jsonl Dec-2026 ET ticker dates and shadow Dec quotes below. results.jsonl Dec ET dates=21 ['2026-12-02', '2026-12-03', '2026-12-04', '2026-12-05', '2026-12-06', '2026-12-07', '2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-14', '2026-12-15', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-19', '2026-12-21', '2026-12-22', '2026-12-23']; shadow settled matched=2881. No 1-date F3 judgement made.
- Multiplicity: primary 192 tests, BH≤0.05: 145; ROI family 48 cells; maker_adj 24. All CIs game- and date-clustered B=1000.
- Script: research/freebuff_runs/fbq403_residual_anchored_nb2_zinb_halftime_q3_blowout_survival_alt_tails.py · JSON: research/freebuff_runs/fbq403_residual_anchored_nb2_zinb_halftime_q3_blowout_survival_alt_tails.json · Report: research/freebuff_runs/fbq403_residual_anchored_nb2_zinb_halftime_q3_blowout_survival_alt_tails.md
- Read-only inputs; SQLite only ?mode=ro (odds_hist audit, shadow sim); no bets/APIs/secrets/live processes; no git push.
