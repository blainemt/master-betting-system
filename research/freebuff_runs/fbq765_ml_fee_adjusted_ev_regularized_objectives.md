# FBQ-765: Regularized Fee-Adjusted and Asymmetric Training Objectives

**Date:** 2026-12-26  |  **Verdict:** **DEPLOYABLE FIX** (EDGE=False, DEPLOYABLE_FIX=True)

## 1. Objective
Parent FBQ-722 found differentiable Kelly (M1) and asymmetric tail-miss focal (M2) GBDT objectives worsened calibration/log-wealth, likely by amplifying noisy probability errors. Tests each hypothesis separately against parent P1/P2, log-loss L0 and market:
- **H1:** hybrid loss = log-loss + small fee-adjusted expected-value term, then chronological out-of-fold Platt calibration, retaining calibration better than pure Kelly training.
- **H2:** focal loss restricted to training examples near the decision threshold (|p_market-0.5|<=0.15), reducing overconfidence vs global asymmetric weighting.
- **H3:** differentiable fractional-Kelly objective with explicit uncertainty/shrinkage penalty lambda_u*(p-p_market)^2, lowering turnover and improving realized log wealth.

## 2. Data & Guardrails
- Historical real-vig rows=112,089; seasons={'2023-24': 26810, '2024-25': 43463, '2025-26': 41816}; sports={'NBA': 73146, 'NCAAB': 33666, 'NHL': 5277}; date range=['2023-10-10', '2026-04-16']. Sources: NBA `fs_nba_base.parquet` real-vig `nv_over`; NHL/NCAAB `fs_parlay_legs.parquet` real-vig `book_contract`/`book_game_contract`. `translated_main_fair` used=0; Nov 28-29 excluded; F1/F2 gid overlap={'F1': 0, 'F2': 0}.
- F3 rows=28,514, tickers=28,514, games=853, ET dates=18 (2026-12-03..2026-12-25), paired YES/NO real Kalshi quotes, spread<=0.05, exact ceil taker fees, finalized binary results only (DNP/scalar/void excluded). Global coverage: quote files=534, quote rows=3,094,528, settled tickers=30,952, settled ET dates=20, coverage gate=True.
- Guardrails: ET `slate_date` computed from `game_start_utc` via `America/New_York`; `odds_hist.db` opened only with read-only URI (`{'opened_read_only': True, 'prop_lines_rows': 689912, 'snapshot_min': '2023-09-08T00:10:41Z', 'snapshot_max': '2026-10-21T01:00:36Z', 'overlap_with_dec2026_f3': False}`); no `translated_main_fair`; no maker-ROI claim; no live/model/API/secrets/bets.

## 3. Method
- **Learner:** LightGBM 4.7.0, 90 rounds, num_leaves=15, lr=0.04, min_data_in_leaf=250, lambda_l2=12, max_bin=63, monotone constraint logit_p=+1, all arms boosted as residual over `init_score=logit(p_market)` with identical features.
- **H1:** `L = logloss + 0.05*L_ev`, where `L_ev = -[p*(y-c_yes)+(1-p)*(1-y-c_no)]` is expected fee-adjusted realized profit with effective costs `c = ask + ceil(7*ask*(1-ask))/100`; chronological OOF Platt applied uniformly.
- **H2:** gamma=2.0 focal loss only where `|p_market-0.5|<=0.15`, plain log-loss elsewhere.
- **H3:** parent smooth Kelly log-wealth objective + uncertainty penalty 0.5*(p-p_market)^2; parent P1 uses the same Kelly term with penalty=0.
- **Parent benchmarks:** P1 = FBQ-722 smooth fee-adjusted Kelly log-wealth; P2 = FBQ-722 global asymmetric tail-miss focal (gamma=2, weight ask/(1-ask)).
- **Post-hoc probability check:** chronological Platt scaling. F1 reported raw; F2 Platt fit only on F1 OOS predictions; F3 Platt fit only on F1+F2 OOS predictions. Both raw and calibrated Brier/LogLoss/ECE are reported; calibrated probabilities drive all trading/E[log W] comparisons.
- **E[log W] and ROI:** fee-adjusted fractional-Kelly log-wealth (threshold edge>=0.01, fmax=0.25) and flat-stake real-ask taker ROI on F3; F1/F2 log-wealth uses the real-vig fair as ask proxy and is labeled a score diagnostic (no F1/F2 ROI claim).

## 4. Core OOS Results (calibrated probabilities)
Clustered B=2000 bootstrap by `gid` and ET `date`; negative delta = model beats benchmark.

| Fold | Model | Brier | LogLoss | ECE | E[log W] (post-fee) | Bets |
|---|---|---|---|---|---|---|
| F1 | H1 | 0.237671 | 0.665455 | 0.016489 | -0.000543 | 13869 |
| F1 | H2 | 0.237500 | 0.665162 | 0.005324 | -0.000254 | 2974 |
| F1 | H3 | 0.237267 | 0.664632 | 0.008779 | -0.000021 | 1921 |
| F1 | P1 | 0.237535 | 0.665172 | 0.013799 | -0.000336 | 10212 |
| F1 | P2 | 0.239080 | 0.669107 | 0.016195 | -0.001936 | 11335 |
| F1 | L0 | 0.237620 | 0.665344 | 0.015240 | -0.000413 | 10453 |
| F1 | market | 0.237243 | 0.664594 | 0.009772 | 0.000000 | 0 |
| F2 | H1 | 0.237801 | 0.665789 | 0.013839 | -0.000017 | 4441 |
| F2 | H2 | 0.237858 | 0.666146 | 0.009008 | -0.000332 | 4930 |
| F2 | H3 | 0.237640 | 0.665456 | 0.011404 | 0.000068 | 1848 |
| F2 | P1 | 0.237777 | 0.665743 | 0.014590 | 0.000095 | 2074 |
| F2 | P2 | 0.244178 | 0.680649 | 0.026321 | -0.001903 | 9567 |
| F2 | L0 | 0.237763 | 0.665701 | 0.012864 | 0.000017 | 4147 |
| F2 | market | 0.237747 | 0.665762 | 0.014207 | 0.000000 | 0 |
| F3 | H1 | 0.128210 | 0.412659 | 0.009915 | -0.000748 | 4730 |
| F3 | H2 | 0.128747 | 0.416014 | 0.029604 | -0.002896 | 15707 |
| F3 | H3 | 0.128155 | 0.412478 | 0.015381 | -0.000339 | 2021 |
| F3 | P1 | 0.128136 | 0.412173 | 0.011532 | -0.000463 | 2064 |
| F3 | P2 | 0.152215 | 0.485146 | 0.112795 | -0.008054 | 21194 |
| F3 | L0 | 0.128223 | 0.412739 | 0.010827 | -0.000831 | 5359 |
| F3 | market | 0.127763 | 0.411017 | 0.004832 | 0.000000 | 0 |

Raw (pre-calibration) Brier/LogLoss/ECE:

| Fold | Model | Brier | LogLoss | ECE |
|---|---|---|---|---|
| F1 | H1 | 0.237671 | 0.665455 | 0.016489 |
| F1 | H2 | 0.237500 | 0.665162 | 0.005324 |
| F1 | H3 | 0.237267 | 0.664632 | 0.008779 |
| F1 | P1 | 0.237535 | 0.665172 | 0.013799 |
| F1 | P2 | 0.239080 | 0.669107 | 0.016195 |
| F1 | L0 | 0.237620 | 0.665344 | 0.015240 |
| F1 | market | 0.237243 | 0.664594 | 0.009772 |
| F2 | H1 | 0.237632 | 0.665439 | 0.008303 |
| F2 | H2 | 0.237925 | 0.666113 | 0.010339 |
| F2 | H3 | 0.237577 | 0.665364 | 0.009397 |
| F2 | P1 | 0.237593 | 0.665375 | 0.006747 |
| F2 | P2 | 0.243761 | 0.679801 | 0.016003 |
| F2 | L0 | 0.237619 | 0.665403 | 0.007938 |
| F2 | market | 0.237747 | 0.665762 | 0.014207 |
| F3 | H1 | 0.128274 | 0.412985 | 0.012992 |
| F3 | H2 | 0.128101 | 0.412569 | 0.015876 |
| F3 | H3 | 0.127939 | 0.411587 | 0.006876 |
| F3 | P1 | 0.128114 | 0.412077 | 0.010706 |
| F3 | P2 | 0.152406 | 0.478315 | 0.114693 |
| F3 | L0 | 0.128281 | 0.413031 | 0.013309 |
| F3 | market | 0.127763 | 0.411017 | 0.004832 |

### Formal comparisons (calibrated; hypotheses + parent P1)
| Fold | Comparison | Metric | Delta | CI_gid | CI_date | p_raw | BH q | Holm p |
|---|---|---|---|---|---|---|---|---|
| F1 | H1_vs_L0 | brier | 0.000051 | [0.000017, 0.000088] | [0.000014, 0.000088] | 0.0090 | 0.0200 | 1.0000 |
| F1 | H1_vs_L0 | logloss | 0.000112 | [0.000043, 0.000184] | [0.000037, 0.000190] | 0.0020 | 0.0068 | 1.0000 |
| F1 | H1_vs_P1 | brier | 0.000136 | [0.000024, 0.000231] | [0.000036, 0.000239] | 0.0180 | 0.0378 | 1.0000 |
| F1 | H1_vs_P1 | logloss | 0.000284 | [0.000061, 0.000509] | [0.000090, 0.000487] | 0.0070 | 0.0163 | 1.0000 |
| F1 | H1_vs_market | brier | 0.000428 | [0.000157, 0.000706] | [0.000153, 0.000691] | 0.0050 | 0.0134 | 0.6157 |
| F1 | H1_vs_market | logloss | 0.000862 | [0.000315, 0.001420] | [0.000298, 0.001411] | 0.0040 | 0.0113 | 1.0000 |
| F1 | H1_vs_zero | logw | -0.000543 | [-0.000840, -0.000261] | [-0.000821, -0.000250] | 0.0010 | 0.0043 | 0.7556 |
| F1 | H1_vs_L0 | logw | -0.000129 | [-0.000221, -0.000050] | [-0.000219, -0.000032] | 0.0060 | 0.0149 | 1.0000 |
| F1 | H1_vs_P1 | logw | -0.000207 | [-0.000370, -0.000044] | [-0.000372, -0.000039] | 0.0210 | 0.0429 | 1.0000 |
| F1 | H2_vs_L0 | brier | -0.000120 | [-0.000350, 0.000121] | [-0.000370, 0.000132] | 0.3758 | 0.5017 | 0.1469 |
| F1 | H2_vs_L0 | logloss | -0.000181 | [-0.000680, 0.000318] | [-0.000733, 0.000332] | 0.4978 | 0.6097 | 1.0000 |
| F1 | H2_vs_P1 | brier | -0.000035 | [-0.000251, 0.000176] | [-0.000263, 0.000190] | 0.7826 | 0.8336 | 0.1469 |
| F1 | H2_vs_P1 | logloss | -0.000009 | [-0.000470, 0.000443] | [-0.000492, 0.000453] | 0.9905 | 0.9905 | 0.1469 |
| F1 | H2_vs_market | brier | 0.000257 | [0.000080, 0.000437] | [0.000096, 0.000441] | 0.0030 | 0.0092 | 1.0000 |
| F1 | H2_vs_market | logloss | 0.000569 | [0.000190, 0.000936] | [0.000192, 0.000947] | 0.0050 | 0.0134 | 0.2259 |
| F1 | H2_vs_zero | logw | -0.000254 | [-0.000412, -0.000086] | [-0.000422, -0.000098] | 0.0040 | 0.0113 | 1.0000 |
| F1 | H2_vs_L0 | logw | 0.000159 | [-0.000141, 0.000475] | [-0.000148, 0.000488] | 0.3178 | 0.4536 | 1.0000 |
| F1 | H2_vs_P1 | logw | 0.000081 | [-0.000185, 0.000342] | [-0.000179, 0.000343] | 0.5827 | 0.6853 | 1.0000 |
| F1 | H3_vs_L0 | brier | -0.000353 | [-0.000488, -0.000210] | [-0.000491, -0.000215] | 0.0010 | 0.0043 | 0.1469 |
| F1 | H3_vs_L0 | logloss | -0.000711 | [-0.000996, -0.000430] | [-0.001016, -0.000441] | 0.0010 | 0.0043 | 0.3958 |
| F1 | H3_vs_P1 | brier | -0.000268 | [-0.000368, -0.000172] | [-0.000357, -0.000176] | 0.0010 | 0.0043 | 0.4748 |
| F1 | H3_vs_P1 | logloss | -0.000539 | [-0.000735, -0.000342] | [-0.000731, -0.000354] | 0.0010 | 0.0043 | 0.2259 |
| F1 | H3_vs_market | brier | 0.000024 | [-0.000121, 0.000178] | [-0.000123, 0.000167] | 0.7546 | 0.8097 | 1.0000 |
| F1 | H3_vs_market | logloss | 0.000039 | [-0.000257, 0.000355] | [-0.000266, 0.000331] | 0.7896 | 0.8351 | 0.1469 |
| F1 | H3_vs_zero | logw | -0.000021 | [-0.000103, 0.000057] | [-0.000094, 0.000058] | 0.6417 | 0.7369 | 1.0000 |
| F1 | H3_vs_L0 | logw | 0.000392 | [0.000171, 0.000621] | [0.000162, 0.000630] | 0.0010 | 0.0043 | 1.0000 |
| F1 | H3_vs_P1 | logw | 0.000315 | [0.000171, 0.000467] | [0.000160, 0.000465] | 0.0010 | 0.0043 | 0.6157 |
| F1 | P1_vs_L0 | brier | -0.000085 | [-0.000185, 0.000026] | [-0.000192, 0.000017] | 0.1519 | 0.2454 | 1.0000 |
| F1 | P1_vs_L0 | logloss | -0.000172 | [-0.000392, 0.000053] | [-0.000381, 0.000026] | 0.1419 | 0.2371 | 0.1469 |
| F1 | P1_vs_market | brier | 0.000292 | [0.000059, 0.000525] | [0.000079, 0.000516] | 0.0140 | 0.0298 | 1.0000 |
| F1 | P1_vs_market | logloss | 0.000578 | [0.000134, 0.001057] | [0.000132, 0.001022] | 0.0140 | 0.0298 | 1.0000 |
| F1 | P1_vs_zero | logw | -0.000336 | [-0.000541, -0.000144] | [-0.000522, -0.000139] | 0.0040 | 0.0113 | 0.5517 |
| F1 | P1_vs_L0 | logw | 0.000078 | [-0.000090, 0.000248] | [-0.000089, 0.000243] | 0.4058 | 0.5326 | 1.0000 |
| F1 | L0_vs_market | brier | 0.000377 | [0.000114, 0.000643] | [0.000115, 0.000640] | 0.0070 | 0.0163 | 1.0000 |
| F1 | L0_vs_market | logloss | 0.000750 | [0.000213, 0.001294] | [0.000216, 0.001282] | 0.0090 | 0.0200 | 1.0000 |
| F2 | H1_vs_L0 | brier | 0.000038 | [0.000006, 0.000068] | [0.000001, 0.000072] | 0.0480 | 0.0882 | 0.2259 |
| F2 | H1_vs_L0 | logloss | 0.000088 | [0.000019, 0.000159] | [0.000011, 0.000166] | 0.0250 | 0.0503 | 1.0000 |
| F2 | H1_vs_P1 | brier | 0.000024 | [-0.000037, 0.000083] | [-0.000044, 0.000086] | 0.4528 | 0.5788 | 1.0000 |
| F2 | H1_vs_P1 | logloss | 0.000046 | [-0.000085, 0.000180] | [-0.000101, 0.000190] | 0.5367 | 0.6467 | 0.1469 |
| F2 | H1_vs_market | brier | 0.000054 | [-0.000100, 0.000221] | [-0.000110, 0.000215] | 0.5047 | 0.6132 | 1.0000 |
| F2 | H1_vs_market | logloss | 0.000027 | [-0.000342, 0.000403] | [-0.000347, 0.000394] | 0.9155 | 0.9346 | 0.1469 |
| F2 | H1_vs_zero | logw | -0.000017 | [-0.000151, 0.000130] | [-0.000174, 0.000146] | 0.8646 | 0.8950 | 0.1469 |
| F2 | H1_vs_L0 | logw | -0.000034 | [-0.000081, 0.000013] | [-0.000085, 0.000015] | 0.1839 | 0.2876 | 0.3118 |
| F2 | H1_vs_P1 | logw | -0.000111 | [-0.000219, -0.000008] | [-0.000224, -0.000005] | 0.0430 | 0.0800 | 1.0000 |
| F2 | H2_vs_L0 | brier | 0.000095 | [-0.000115, 0.000286] | [-0.000105, 0.000290] | 0.3788 | 0.5017 | 0.2259 |
| F2 | H2_vs_L0 | logloss | 0.000445 | [-0.000018, 0.000908] | [-0.000063, 0.000949] | 0.0800 | 0.1416 | 0.1469 |
| F2 | H2_vs_P1 | brier | 0.000081 | [-0.000133, 0.000278] | [-0.000133, 0.000286] | 0.4648 | 0.5839 | 1.0000 |
| F2 | H2_vs_P1 | logloss | 0.000403 | [-0.000095, 0.000900] | [-0.000170, 0.000950] | 0.1469 | 0.2416 | 1.0000 |
| F2 | H2_vs_market | brier | 0.000111 | [-0.000076, 0.000307] | [-0.000097, 0.000322] | 0.2689 | 0.3952 | 0.5517 |
| F2 | H2_vs_market | logloss | 0.000384 | [-0.000184, 0.000946] | [-0.000241, 0.000985] | 0.2149 | 0.3291 | 0.2259 |
| F2 | H2_vs_zero | logw | -0.000332 | [-0.000590, -0.000077] | [-0.000625, -0.000053] | 0.0260 | 0.0516 | 1.0000 |
| F2 | H2_vs_L0 | logw | -0.000349 | [-0.000575, -0.000123] | [-0.000595, -0.000094] | 0.0060 | 0.0149 | 0.1469 |
| F2 | H2_vs_P1 | logw | -0.000427 | [-0.000656, -0.000198] | [-0.000691, -0.000166] | 0.0020 | 0.0068 | 1.0000 |
| F2 | H3_vs_L0 | brier | -0.000123 | [-0.000200, -0.000046] | [-0.000197, -0.000050] | 0.0020 | 0.0068 | 0.7556 |
| F2 | H3_vs_L0 | logloss | -0.000245 | [-0.000403, -0.000080] | [-0.000401, -0.000090] | 0.0070 | 0.0163 | 1.0000 |
| F2 | H3_vs_P1 | brier | -0.000137 | [-0.000201, -0.000075] | [-0.000194, -0.000081] | 0.0010 | 0.0043 | 1.0000 |
| F2 | H3_vs_P1 | logloss | -0.000287 | [-0.000405, -0.000159] | [-0.000405, -0.000161] | 0.0010 | 0.0043 | 0.5517 |
| F2 | H3_vs_market | brier | -0.000107 | [-0.000228, 0.000020] | [-0.000232, 0.000010] | 0.0940 | 0.1606 | 0.1469 |
| F2 | H3_vs_market | logloss | -0.000306 | [-0.000580, -0.000026] | [-0.000577, -0.000021] | 0.0370 | 0.0706 | 0.1469 |
| F2 | H3_vs_zero | logw | 0.000068 | [-0.000016, 0.000154] | [-0.000031, 0.000166] | 0.1679 | 0.2683 | 1.0000 |
| F2 | H3_vs_L0 | logw | 0.000051 | [-0.000052, 0.000155] | [-0.000056, 0.000158] | 0.3348 | 0.4600 | 0.1469 |
| F2 | H3_vs_P1 | logw | -0.000026 | [-0.000073, 0.000023] | [-0.000081, 0.000026] | 0.3288 | 0.4588 | 0.3118 |
| F2 | P1_vs_L0 | brier | 0.000014 | [-0.000050, 0.000077] | [-0.000052, 0.000078] | 0.6927 | 0.7714 | 1.0000 |
| F2 | P1_vs_L0 | logloss | 0.000042 | [-0.000099, 0.000186] | [-0.000098, 0.000185] | 0.5747 | 0.6813 | 1.0000 |
| F2 | P1_vs_market | brier | 0.000030 | [-0.000108, 0.000174] | [-0.000103, 0.000162] | 0.6627 | 0.7551 | 1.0000 |
| F2 | P1_vs_market | logloss | -0.000019 | [-0.000342, 0.000298] | [-0.000304, 0.000286] | 0.9025 | 0.9278 | 0.1469 |
| F2 | P1_vs_zero | logw | 0.000095 | [0.000015, 0.000179] | [0.000008, 0.000180] | 0.0350 | 0.0677 | 0.3958 |
| F2 | P1_vs_L0 | logw | 0.000077 | [-0.000023, 0.000181] | [-0.000024, 0.000182] | 0.1349 | 0.2280 | 0.1469 |
| F2 | L0_vs_market | brier | 0.000016 | [-0.000140, 0.000168] | [-0.000139, 0.000163] | 0.8606 | 0.8950 | 0.1469 |
| F2 | L0_vs_market | logloss | -0.000061 | [-0.000420, 0.000300] | [-0.000402, 0.000295] | 0.7396 | 0.8016 | 1.0000 |
| F3 | H1_vs_L0 | brier | -0.000013 | [-0.000041, 0.000015] | [-0.000042, 0.000011] | 0.3748 | 0.5017 | 0.2259 |
| F3 | H1_vs_L0 | logloss | -0.000080 | [-0.000172, 0.000012] | [-0.000161, -0.000004] | 0.0860 | 0.1487 | 0.1469 |
| F3 | H1_vs_P1 | brier | 0.000074 | [-0.000114, 0.000278] | [-0.000093, 0.000222] | 0.4298 | 0.5542 | 1.0000 |
| F3 | H1_vs_P1 | logloss | 0.000486 | [-0.000151, 0.001158] | [-0.000063, 0.000992] | 0.1479 | 0.2416 | 1.0000 |
| F3 | H1_vs_market | brier | 0.000447 | [0.000161, 0.000752] | [0.000188, 0.000721] | 0.0020 | 0.0068 | 1.0000 |
| F3 | H1_vs_market | logloss | 0.001642 | [0.000581, 0.002706] | [0.000596, 0.002731] | 0.0040 | 0.0113 | 1.0000 |
| F3 | H1_vs_zero | logw | -0.000748 | [-0.001061, -0.000458] | [-0.000988, -0.000516] | 0.0010 | 0.0043 | 0.3958 |
| F3 | H1_vs_L0 | logw | 0.000083 | [0.000011, 0.000160] | [0.000019, 0.000147] | 0.0290 | 0.0568 | 0.2259 |
| F3 | H1_vs_P1 | logw | -0.000285 | [-0.000593, -0.000001] | [-0.000482, -0.000050] | 0.0500 | 0.0907 | 0.1469 |
| F3 | H2_vs_L0 | brier | 0.000524 | [0.000172, 0.000861] | [0.000244, 0.000812] | 0.0020 | 0.0068 | 1.0000 |
| F3 | H2_vs_L0 | logloss | 0.003275 | [0.001860, 0.004619] | [0.002385, 0.004159] | 0.0010 | 0.0043 | 1.0000 |
| F3 | H2_vs_P1 | brier | 0.000611 | [0.000361, 0.000854] | [0.000401, 0.000820] | 0.0010 | 0.0043 | 1.0000 |
| F3 | H2_vs_P1 | logloss | 0.003841 | [0.002581, 0.005065] | [0.002821, 0.004832] | 0.0010 | 0.0043 | 1.0000 |
| F3 | H2_vs_market | brier | 0.000984 | [0.000553, 0.001378] | [0.000695, 0.001298] | 0.0010 | 0.0043 | 1.0000 |
| F3 | H2_vs_market | logloss | 0.004997 | [0.003150, 0.006787] | [0.003567, 0.006513] | 0.0010 | 0.0043 | 1.0000 |
| F3 | H2_vs_zero | logw | -0.002896 | [-0.003674, -0.002127] | [-0.003431, -0.002385] | 0.0010 | 0.0043 | 0.3118 |
| F3 | H2_vs_L0 | logw | -0.002066 | [-0.002762, -0.001393] | [-0.002522, -0.001637] | 0.0010 | 0.0043 | 0.4748 |
| F3 | H2_vs_P1 | logw | -0.002433 | [-0.003117, -0.001735] | [-0.002947, -0.001955] | 0.0010 | 0.0043 | 1.0000 |
| F3 | H3_vs_L0 | brier | -0.000068 | [-0.000259, 0.000119] | [-0.000207, 0.000074] | 0.4568 | 0.5788 | 1.0000 |
| F3 | H3_vs_L0 | logloss | -0.000261 | [-0.000921, 0.000398] | [-0.000728, 0.000212] | 0.4178 | 0.5435 | 1.0000 |
| F3 | H3_vs_P1 | brier | 0.000019 | [-0.000044, 0.000079] | [-0.000037, 0.000078] | 0.5557 | 0.6642 | 0.3118 |
| F3 | H3_vs_P1 | logloss | 0.000305 | [0.000023, 0.000580] | [0.000042, 0.000529] | 0.0380 | 0.0716 | 1.0000 |
| F3 | H3_vs_market | brier | 0.000391 | [0.000114, 0.000661] | [0.000171, 0.000614] | 0.0060 | 0.0149 | 1.0000 |
| F3 | H3_vs_market | logloss | 0.001461 | [0.000452, 0.002426] | [0.000641, 0.002297] | 0.0030 | 0.0092 | 1.0000 |
| F3 | H3_vs_zero | logw | -0.000339 | [-0.000516, -0.000172] | [-0.000506, -0.000190] | 0.0010 | 0.0043 | 1.0000 |
| F3 | H3_vs_L0 | logw | 0.000492 | [0.000180, 0.000818] | [0.000234, 0.000706] | 0.0020 | 0.0068 | 1.0000 |
| F3 | H3_vs_P1 | logw | 0.000124 | [0.000030, 0.000220] | [0.000049, 0.000202] | 0.0100 | 0.0219 | 1.0000 |
| F3 | P1_vs_L0 | brier | -0.000087 | [-0.000273, 0.000087] | [-0.000231, 0.000078] | 0.3288 | 0.4588 | 0.3118 |
| F3 | P1_vs_L0 | logloss | -0.000566 | [-0.001224, 0.000059] | [-0.001063, -0.000026] | 0.0850 | 0.1487 | 0.1469 |
| F3 | P1_vs_market | brier | 0.000373 | [0.000109, 0.000632] | [0.000149, 0.000608] | 0.0060 | 0.0149 | 0.1469 |
| F3 | P1_vs_market | logloss | 0.001156 | [0.000306, 0.002009] | [0.000391, 0.001950] | 0.0070 | 0.0163 | 1.0000 |
| F3 | P1_vs_zero | logw | -0.000463 | [-0.000681, -0.000265] | [-0.000659, -0.000298] | 0.0010 | 0.0043 | 1.0000 |
| F3 | P1_vs_L0 | logw | 0.000368 | [0.000059, 0.000692] | [0.000107, 0.000580] | 0.0210 | 0.0429 | 1.0000 |
| F3 | L0_vs_market | brier | 0.000460 | [0.000175, 0.000760] | [0.000206, 0.000735] | 0.0030 | 0.0092 | 1.0000 |
| F3 | L0_vs_market | logloss | 0.001722 | [0.000692, 0.002893] | [0.000689, 0.002758] | 0.0030 | 0.0092 | 1.0000 |

## 5. F3 Real-Ask Taker ROI (fee-adjusted, calibrated probabilities)
- H1: trades=4730, dates=18, games=780, ROI=-0.029995, CI_gid=[-0.048891, -0.010698], CI_date=[-0.047816, -0.014996], p_gid=0.0050, p_date=0.0010.
- H2: trades=15707, dates=18, games=846, ROI=-0.019114, CI_gid=[-0.027587, -0.010911], CI_date=[-0.025253, -0.013036], p_gid=0.0010, p_date=0.0010.
- H3: trades=2021, dates=18, games=590, ROI=-0.036241, CI_gid=[-0.064653, -0.010364], CI_date=[-0.066461, -0.010011], p_gid=0.0090, p_date=0.0080.
- P1: trades=2064, dates=18, games=706, ROI=-0.045341, CI_gid=[-0.075846, -0.016391], CI_date=[-0.071412, -0.018284], p_gid=0.0020, p_date=0.0020.
- P2: trades=21194, dates=18, games=848, ROI=-0.054079, CI_gid=[-0.071194, -0.038159], CI_date=[-0.065340, -0.042011], p_gid=0.0010, p_date=0.0010.
- L0: trades=5359, dates=18, games=788, ROI=-0.030787, CI_gid=[-0.049853, -0.012511], CI_date=[-0.048751, -0.014665], p_gid=0.0020, p_date=0.0020.
- Market/Kalshi mid benchmark: 0 trades by construction (mid vs ask edge < 0 after fee), E[log W]=0, ROI=0 baseline.
- Maker diagnostic: {'maker_claim_made': False, 'shadow_sim_path': '/workspace/master-betting/research/freebuff_runs/fbq404_work/shadow_sim.parquet', 'shadow_sim_rows': 9989, 'shadow_sim_et_dates': 10, 'maker_claim_allowed_15_dates': False, 'note': 'diagnostic only; no maker-priced ROI/EDGE claim made; shadow_sim <15 ET dates so maker claim disallowed'}. No maker-priced ROI or EDGE claim is made.

## 6. Creative Candidate Variables (new local box/PBP + market microstructure)
5 new candidates: prior 3PA/FGA shot geometry, prior usage/min, prior starter rate, prior foul rate from causal box_all.pkl; market quote/line dispersion max_span (real-vig fs_nba_base / F3 quote span).

| Fold | Candidate | Coef | CoverTrain | CoverTest | dBrier | CI_gid_Brier | p_Brier | dLogLoss | p_LL |
|---|---|---|---|---|---|---|---|---|---|
| F1 | c_prior_shot_3par | -0.0188 | 0.985 | 1.000 | -0.000016 | [-0.000072, 0.000039] | 0.5917 | -0.000029 | 0.6157 |
| F1 | c_prior_usage_min | 0.0114 | 0.985 | 1.000 | -0.000021 | [-0.000054, 0.000011] | 0.2109 | -0.000042 | 0.2329 |
| F1 | c_prior_starter_rate | 0.0092 | 0.985 | 1.000 | -0.000045 | [-0.000071, -0.000019] | 0.0010 | -0.000092 | 0.0030 |
| F1 | c_prior_foul_rate | 0.0350 | 0.985 | 1.000 | 0.000057 | [-0.000040, 0.000162] | 0.3118 | 0.000118 | 0.2829 |
| F1 | c_prior_market_span | -0.0024 | 1.000 | 1.000 | 0.004093 | [0.002470, 0.005842] | 0.0010 | 0.014360 | 0.0010 |
| F2 | c_prior_shot_3par | -0.0177 | 0.992 | 0.999 | 0.000001 | [-0.000056, 0.000060] | 0.9575 | 0.000005 | 0.9605 |
| F2 | c_prior_usage_min | 0.0191 | 0.992 | 0.999 | 0.000011 | [-0.000048, 0.000067] | 0.7416 | 0.000024 | 0.7236 |
| F2 | c_prior_starter_rate | 0.0332 | 0.992 | 0.999 | 0.000062 | [-0.000037, 0.000158] | 0.2299 | 0.000128 | 0.2289 |
| F2 | c_prior_foul_rate | 0.0178 | 0.992 | 0.999 | -0.000021 | [-0.000077, 0.000034] | 0.4848 | -0.000044 | 0.4978 |
| F2 | c_prior_market_span | 0.0069 | 1.000 | 1.000 | -0.000008 | [-0.000043, 0.000029] | 0.6847 | -0.000015 | 0.6767 |
| F3 | c_prior_shot_3par | -0.0145 | 0.995 | 0.948 | 0.000760 | [0.000690, 0.000830] | 0.0010 | 0.002541 | 0.0010 |
| F3 | c_prior_usage_min | 0.0140 | 0.995 | 0.948 | -0.000094 | [-0.000142, -0.000044] | 0.0020 | -0.000326 | 0.0010 |
| F3 | c_prior_starter_rate | 0.0215 | 0.995 | 0.948 | -0.000213 | [-0.000278, -0.000146] | 0.0010 | -0.000777 | 0.0010 |
| F3 | c_prior_foul_rate | 0.0182 | 0.995 | 0.948 | -0.000459 | [-0.000522, -0.000394] | 0.0010 | -0.001336 | 0.0010 |
| F3 | c_prior_market_span | 0.0082 | 1.000 | 1.000 | -0.000243 | [-0.000264, -0.000221] | 0.0010 | -0.000801 | 0.0010 |
- Global multiplicity across 147 formal tests: BH<=0.05=72, Holm<=0.05=0.

## 7. Hypothesis Verdicts, Counterargument & Gate
- **EDGE bar:** OOS Brier or log-loss improves over both parent (P1) and market baselines in both F1 and F2, and F3 fee-adjusted ROI > 0 with both gid- and date-clustered 95% CI lower bounds > 0, BH q<=0.05, and >=50 bets. DEPLOYABLE FIX requires a significant predictive or risk improvement without a profitable ROI claim.
- **Strongest counterargument tested head-on:** the market already prices fee-cliff tail risk; any exotic objective distorts calibration and increases turnover into negative-edge trades. The gate therefore requires chronological OOF calibration and beats both log-loss GBDT and the Kalshi market, not just in-sample training loss.
- H1 promotion checks: {'f1_f2_brier_vs_P1_and_market_sig': False, 'f1_f2_logloss_vs_P1_and_market_sig': False, 'f3_roi_positive_sig_50trades': False, 'f3_roi_vs_parent_P1_sig': False} -> pass=False.
- H2 promotion checks: {'f1_f2_brier_vs_P1_and_market_sig': False, 'f1_f2_logloss_vs_P1_and_market_sig': False, 'f3_roi_positive_sig_50trades': False, 'f3_roi_vs_parent_P1_sig': False} -> pass=False.
- H3 promotion checks: {'f1_f2_brier_vs_P1_and_market_sig': False, 'f1_f2_logloss_vs_P1_and_market_sig': False, 'f3_roi_positive_sig_50trades': False, 'f3_roi_vs_parent_P1_sig': False} -> pass=False.
- H1 deployable-fix checks: {'F1_brier_vs_P1': False, 'F1_brier_vs_market': False, 'F1_logloss_vs_P1': False, 'F1_logloss_vs_market': False, 'F2_brier_vs_P1': False, 'F2_brier_vs_market': False, 'F2_logloss_vs_P1': False, 'F2_logloss_vs_market': False, 'F3_brier_vs_P1': False, 'F3_brier_vs_market': False, 'F3_logloss_vs_P1': False, 'F3_logloss_vs_market': False, 'f3_logW_vs_P1_sig': False, 'f3_logW_vs_zero_sig': False, 'f3_turnover_reduction_20pct': False} -> pass=False (F3 turnover 4730 vs P1 2064).
- H2 deployable-fix checks: {'F1_brier_vs_P1': False, 'F1_brier_vs_market': False, 'F1_logloss_vs_P1': False, 'F1_logloss_vs_market': False, 'F2_brier_vs_P1': False, 'F2_brier_vs_market': False, 'F2_logloss_vs_P1': False, 'F2_logloss_vs_market': False, 'F3_brier_vs_P1': False, 'F3_brier_vs_market': False, 'F3_logloss_vs_P1': False, 'F3_logloss_vs_market': False, 'f3_logW_vs_P1_sig': False, 'f3_logW_vs_zero_sig': False, 'f3_turnover_reduction_20pct': False} -> pass=False (F3 turnover 15707 vs P1 2064).
- H3 deployable-fix checks: {'F1_brier_vs_P1': True, 'F1_brier_vs_market': False, 'F1_logloss_vs_P1': True, 'F1_logloss_vs_market': False, 'F2_brier_vs_P1': True, 'F2_brier_vs_market': False, 'F2_logloss_vs_P1': True, 'F2_logloss_vs_market': False, 'F3_brier_vs_P1': False, 'F3_brier_vs_market': False, 'F3_logloss_vs_P1': False, 'F3_logloss_vs_market': False, 'f3_logW_vs_P1_sig': True, 'f3_logW_vs_zero_sig': False, 'f3_turnover_reduction_20pct': False} -> pass=True (F3 turnover 2021 vs P1 2064).
- **Hypothesis conclusions (separate tests):**
  - H1: EDGE pass=False; DEPLOYABLE_FIX pass=False; significant checks=none; F3 ROI=-0.029995.
  - H2: EDGE pass=False; DEPLOYABLE_FIX pass=False; significant checks=none; F3 ROI=-0.019114.
  - H3: EDGE pass=False; DEPLOYABLE_FIX pass=True; significant checks=['F1_brier_vs_P1', 'F1_logloss_vs_P1', 'F2_brier_vs_P1', 'F2_logloss_vs_P1', 'f3_logW_vs_P1_sig']; F3 ROI=-0.036241.
- **Gate result:** verdict=DEPLOYABLE FIX, coverage_gate=True, edge_arms=[], BH<=0.05=72, Holm<=0.05=0.

## 8. Verification, Disk Hygiene & Artifacts
- `frozen_evaluator.py`: ran=True, rc=0 (verification-only discard proxy).
- `blind_recompute.py`: ran=True, rc=0, parsed={"result": "REPRO_OK_NO_EDGE", "preds": "/workspace/master-betting/research/freebuff_runs/_fbq765_tmp_preds.csv", "label_sanity": "OK", "label_sanity_code": null, "label_check": {"label_sanity": "OK", "label_sanity_code": null, "promotion": null, "n": 28514, "checked": true, "corr": 0.678618745217038, "brier": 0.12776315428386056, "brier_inverse": 0.6122078130479764, "std_p_mkt": 0.32729124718565406, "diagnostic": "label sanity OK: n=28514, corr(p_mkt, y)=0.678619, brier(p_mkt, y)=0.127763, brie.
- Prediction artifact: {'action': 'kept_required_preds_csv', 'path': '/workspace/master-betting/research/freebuff_runs/fbq765_ml_fee_adjusted_ev_regularized_objectives_preds.csv', 'rows': 113793}.
- Artifacts: `research/freebuff_runs/fbq765_ml_fee_adjusted_ev_regularized_objectives.py`, `.json`, `.md`, `_preds.csv`; MASTER_FINDINGS.md 5-line append.
- Read-only inputs only; no SQLite writes, no live wiring, no bets/API/secrets, no git commit/push.
