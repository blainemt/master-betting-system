# FBQ-108 — ZINB-vs-translated-fair gap on NBA 80-98% alt rungs by expected-blowout regime

**Study:** FBQ-108 | **Pillar:** environments_regimes | **Parent studies:** FBQ-088, FBQ-093, FBQ-071 | **Date:** 2026-12-17

**Verdict:** NO EDGE

## 1. Hypothesis

Translating a main line to alt rungs assumes a fixed shape; blowout risk fattens starters' left tails. Hypothesis: translated fair over-prices high YES rungs (and under-prices NO ceilings) in high-blowout deciles, and the ZINB-vs-fair Brier gap is largest there. FBQ-088 found no blowout effect on main lines; alt rungs are where shape matters, and FBQ-093 showed shape (dispersion) is where models differ from the translation.

## 2. Data and leakage

- `research/freebuff_runs/fs_nba_base.parquet`: 73,943 NBA main-line props, seasons {'2024-25': 25256, '2023-24': 24712, '2025-26': 23975}; every main line is a half-point.
- `research/freebuff_runs/fs_parlay_legs.parquet`: NBA translated-fair alt rungs (`alt_dist>0`, `price_source=translated_main_fair`, ask==fair vig-free proxy): 631,421 rows {'2024-25': 219532, '2025-26': 212272, '2023-24': 199617}.
- `research/freebuff_runs/fs_parlay_forward_legs.parquet`: NBA Dec 1-16 2026 Kalshi real asks (`kalshi_ask`), 5,373 alt rungs (3,820 in the 80-98% slice; 68 games, 12 dates). Zero-refit secondary check only.
- Excluded dates 2026-11-28 and 2026-11-29: 0 base rows, 0 alt rows (rule applied).
- **Translated-fair provenance (verified in `fs_nba_build.py`):** `p_implied_yes_k` / `p_implied_no_k` are not a fitted market shape. For `tpm` they invert a Poisson lambda from `nv_over` at `k=ceil(main line)` and evaluate Poisson survival at `ceil(alt_line)` (YES) or `1-sf(floor(alt_line))` (NO). For `pts`/`reb`/`ast` they use a Normal with mean `line + 0.5 + norm.ppf(nv_over)*sd_stat` and sd = player prior `sd_stat`, evaluated at `alt_line + 0.5`. Thus translated fair is a normal/Poisson translation anchored to the main-line vig-free over probability, using player prior SD, not an NB2 fit.
- **Leakage controls:** ZINB GLM features are pregame base features only (NBA `f_*` clean in FBQ-077). `actual`/`hit` are targets; same-game actuals (`min`, `pts`, `reb`, `ast`, `tpm`, `over`, `pf_actual`, `min_actual`, `margin_actual`, `t_blowout_game`, `t_garbage_game`, `hit_yes_k`, `hit_no_k`) and `f_p_model`/`f_p_market` are never features. Zero `gid` overlap between train and test seasons was asserted for every fold.
- **Role / deciles:** starter = prior `pct_min24 >= 0.5`; bench = prior `pct_min24 < 0.5`; missing `pct_min24` dropped. Deciles use train-season unique-game quantile cutpoints (10 equal-frequency bins) applied to test rows.
- **ZINB GLM:** same baseline as FBQ-071/FBQ-093: NB2 mean anchored to the market-implied mean at the main line (`k=ceil(line)`, `P(Y>=k)=nv_over`), feature shifts on `mean_stat`, `sd_stat`, `min_mean`, `min_sd`, `cv`, `n_prior`, `rest_days`, `b2b`, `pace_game`, `t_pace`, `dvp_stat`, `p_pf36`, `spread_proxy_home`, `blowout_proxy`, `starter_pf`, position/stat dummies; dispersion and zero-inflation on `cv`, `min_sd`, stat dummies. Every rung is priced with the NB2 survival `P(Y >= ceil(line))` (YES) or its complement (NO).

## 3. Folds (strict chronological walk-forward)

| Fold | Test season | Train seasons | Train base rows | Test alt rungs | Train max date | Test min date | Test max date | gid overlap | Dropped missing pct_min24 |
|---|---:|---|---:|---:|---|---|---|---:|---:|
| F1_2024-25 | 2024-25 | 2023-24 | 24,712 | 219,473 | 2024-04-14 | 2024-10-22 | 2025-04-13 | 0 | 59 |
| F2_2025-26 | 2025-26 | 2023-24, 2024-25 | 49,968 | 212,177 | 2025-04-13 | 2025-10-21 | 2026-04-12 | 0 | 95 |

2026-27 full-season NBA main-line/alt-rung data are not in these panels; Dec 1-16 2026 real asks are a secondary, zero-refit check only. No test-season rows used in fitting, alpha estimation, or tuning.

## 4. Results (walk-forward OOS, 80-98% alt rungs)

All historical alt-rung prices are vig-free translated-fair proxies (`ask == fair`). `dBrier = Brier(ZINB GLM) - Brier(translated fair)`; positive means ZINB is worse than translated fair (the gap is larger). CIs use 1,000 game- and date-clustered bootstrap draws. 80-98% slice = rungs with fair probability in [0.80, 0.98].

### 4.1 Overall 80-98% slice

| Window | n | games | dates | Brier ZINB | Brier fair | dBrier ZINB - fair |
|---|---:|---:|---:|---:|---:|---:|
| F1 (2024-25) | 99,861 | 439 | 162 | 0.096699 | 0.097525 | -0.000827 |
| F2 (2025-26) | 95,505 | 435 | 161 | 0.095401 | 0.096012 | -0.000611 |
| Pooled OOS | 195,366 | 874 | 323 | 0.096064 | 0.096785 | -0.000721 |

### 4.2 dBrier by blowout_rate_prior decile x role (pooled OOS)

| Decile | Role | n | Brier ZINB | Brier fair | dBrier | game 95% CI | date 95% CI | BH q (game) |
|---:|---|---:|---:|---:|---:|---|---|---:|
| 0 | starter | 6,233 | 0.087197 | 0.087878 | -0.000680 | [-0.001646, 0.000205] | [-0.001625, 0.000245] | 0.3209 |
| 0 | bench | 2,930 | 0.103589 | 0.104110 | -0.000520 | [-0.002345, 0.001315] | [-0.002482, 0.001269] | 0.7925 |
| 1 | starter | 8,034 | 0.094041 | 0.095044 | -0.001004 | [-0.001819, -0.000228] | [-0.001796, -0.000220] | 0.0567 |
| 1 | bench | 3,591 | 0.105207 | 0.105168 | +0.000039 | [-0.001662, 0.001754] | [-0.001514, 0.001681] | 0.9865 |
| 2 | starter | 16,730 | 0.095371 | 0.096170 | -0.000799 | [-0.001310, -0.000335] | [-0.001312, -0.000295] | 0.0240 |
| 2 | bench | 7,949 | 0.102857 | 0.103371 | -0.000514 | [-0.001706, 0.000682] | [-0.001551, 0.000368] | 0.5806 |
| 3 | starter | 4,268 | 0.091287 | 0.091501 | -0.000214 | [-0.001219, 0.000885] | [-0.001352, 0.000909] | 0.8548 |
| 3 | bench | 2,194 | 0.105742 | 0.108104 | -0.002362 | [-0.004469, -0.000553] | [-0.004333, -0.000423] | 0.0567 |
| 4 | starter | 21,013 | 0.092673 | 0.093399 | -0.000725 | [-0.001216, -0.000234] | [-0.001216, -0.000201] | 0.0195 |
| 4 | bench | 9,388 | 0.104986 | 0.106251 | -0.001264 | [-0.002377, -0.000229] | [-0.002148, -0.000248] | 0.0567 |
| 6 | starter | 22,781 | 0.095614 | 0.096285 | -0.000671 | [-0.001191, -0.000175] | [-0.001159, -0.000173] | 0.0240 |
| 6 | bench | 9,799 | 0.104536 | 0.104876 | -0.000339 | [-0.001545, 0.000780] | [-0.001420, 0.000724] | 0.7787 |
| 7 | starter | 13,466 | 0.090752 | 0.091216 | -0.000464 | [-0.001017, 0.000091] | [-0.000967, 0.000116] | 0.2486 |
| 7 | bench | 5,059 | 0.103789 | 0.104602 | -0.000813 | [-0.002333, 0.000682] | [-0.002299, 0.000622] | 0.4870 |
| 8 | starter | 15,251 | 0.091502 | 0.091566 | -0.000063 | [-0.000628, 0.000482] | [-0.000594, 0.000480] | 0.9094 |
| 8 | bench | 6,135 | 0.094832 | 0.095125 | -0.000294 | [-0.001428, 0.000758] | [-0.001376, 0.000802] | 0.8087 |
| 9 | starter | 28,583 | 0.095385 | 0.096505 | -0.001120 | [-0.001572, -0.000669] | [-0.001540, -0.000662] | 0.0195 |
| 9 | bench | 11,962 | 0.097496 | 0.098565 | -0.001069 | [-0.001835, -0.000239] | [-0.001851, -0.000307] | 0.0357 |

### 4.3 dBrier by |spread_proxy_home| decile x role (pooled OOS)

| Decile | Role | n | Brier ZINB | Brier fair | dBrier | game 95% CI | date 95% CI | BH q (game) |
|---:|---|---:|---:|---:|---:|---|---|---:|
| 0 | starter | 16,024 | 0.089921 | 0.090876 | -0.000955 | [-0.001558, -0.000364] | [-0.001546, -0.000320] | 0.0240 |
| 0 | bench | 6,438 | 0.107433 | 0.106737 | +0.000696 | [-0.000676, 0.002218] | [-0.000712, 0.001977] | 0.5848 |
| 1 | starter | 13,667 | 0.092401 | 0.093158 | -0.000757 | [-0.001402, -0.000146] | [-0.001384, -0.000097] | 0.0906 |
| 1 | bench | 5,662 | 0.105508 | 0.106341 | -0.000833 | [-0.002068, 0.000400] | [-0.001957, 0.000410] | 0.3683 |
| 2 | starter | 15,040 | 0.100047 | 0.100658 | -0.000612 | [-0.001259, -0.000036] | [-0.001172, -0.000039] | 0.1262 |
| 2 | bench | 6,794 | 0.106527 | 0.106570 | -0.000043 | [-0.001119, 0.001079] | [-0.001161, 0.001041] | 0.9714 |
| 3 | starter | 14,437 | 0.093860 | 0.094222 | -0.000362 | [-0.000882, 0.000177] | [-0.000924, 0.000163] | 0.3997 |
| 3 | bench | 6,160 | 0.104337 | 0.105314 | -0.000977 | [-0.002140, 0.000165] | [-0.002195, 0.000103] | 0.2189 |
| 4 | starter | 13,500 | 0.091676 | 0.092345 | -0.000669 | [-0.001256, -0.000029] | [-0.001257, -0.000063] | 0.1262 |
| 4 | bench | 5,658 | 0.097942 | 0.098517 | -0.000575 | [-0.001872, 0.000757] | [-0.001932, 0.000777] | 0.6334 |
| 5 | starter | 13,981 | 0.095574 | 0.096284 | -0.000710 | [-0.001422, -0.000038] | [-0.001455, 0.000015] | 0.1262 |
| 5 | bench | 6,415 | 0.099577 | 0.099719 | -0.000141 | [-0.001152, 0.000881] | [-0.001200, 0.000948] | 0.9056 |
| 6 | starter | 11,272 | 0.097712 | 0.098226 | -0.000514 | [-0.001151, 0.000077] | [-0.001174, 0.000085] | 0.2400 |
| 6 | bench | 4,628 | 0.088297 | 0.089537 | -0.001240 | [-0.002753, 0.000253] | [-0.002886, 0.000428] | 0.2653 |
| 7 | starter | 11,892 | 0.095189 | 0.096381 | -0.001192 | [-0.001813, -0.000668] | [-0.001762, -0.000597] | 0.0195 |
| 7 | bench | 5,320 | 0.105371 | 0.107999 | -0.002628 | [-0.003933, -0.001366] | [-0.003902, -0.001385] | 0.0195 |
| 8 | starter | 12,050 | 0.089644 | 0.090500 | -0.000856 | [-0.001595, -0.000151] | [-0.001548, -0.000230] | 0.0876 |
| 8 | bench | 5,288 | 0.096312 | 0.096789 | -0.000477 | [-0.001974, 0.000854] | [-0.002105, 0.000914] | 0.7380 |
| 9 | starter | 14,496 | 0.089867 | 0.090353 | -0.000485 | [-0.001039, 0.000034] | [-0.001089, 0.000091] | 0.2041 |
| 9 | bench | 6,644 | 0.103408 | 0.105153 | -0.001745 | [-0.002962, -0.000578] | [-0.002953, -0.000651] | 0.0357 |

### 4.4 Monotone trend and top-minus-bottom contrasts

| Window | Regime | Role | n | slope dBrier/decile | game 95% CI | date 95% CI | BH q (game) | top-bottom dBrier | game 95% CI | date 95% CI |
|---|---|---|---:|---:|---|---|---:|---:|---|---|
| F1 | blowout_rate_prior | starter | 69,640 | +0.000052 | [-0.000059, 0.000162] | [-0.000048, 0.000149] | 0.5641 | +0.001118 | [-0.001121, 0.004202] | [-0.001047, 0.003644] |
| F1 | blowout_rate_prior | bench | 30,221 | -0.000014 | [-0.000246, 0.000190] | [-0.000252, 0.000225] | 0.9544 | +0.000133 | [-0.003864, 0.003757] | [-0.004002, 0.003933] |
| F1 | abs_spread | starter | 69,640 | -0.000036 | [-0.000130, 0.000056] | [-0.000133, 0.000058] | 0.6484 | +0.000351 | [-0.000774, 0.001515] | [-0.000729, 0.001353] |
| F1 | abs_spread | bench | 30,221 | -0.000169 | [-0.000396, 0.000038] | [-0.000338, 0.000009] | 0.2956 | -0.001570 | [-0.004647, 0.001685] | [-0.003642, 0.000834] |
| F2 | blowout_rate_prior | starter | 66,719 | -0.000041 | [-0.000132, 0.000047] | [-0.000127, 0.000040] | 0.5852 | -0.000992 | [-0.002083, 0.000022] | [-0.002091, 0.000052] |
| F2 | blowout_rate_prior | bench | 28,786 | -0.000040 | [-0.000199, 0.000117] | [-0.000215, 0.000149] | 0.8090 | -0.000882 | [-0.003021, 0.001412] | [-0.003143, 0.001339] |
| F2 | abs_spread | starter | 66,719 | +0.000050 | [-0.000042, 0.000141] | [-0.000054, 0.000159] | 0.5641 | +0.000700 | [-0.000354, 0.001744] | [-0.000483, 0.001933] |
| F2 | abs_spread | bench | 28,786 | -0.000229 | [-0.000429, -0.000047] | [-0.000444, -0.000034] | 0.1024 | -0.002886 | [-0.005487, -0.000445] | [-0.005374, -0.000305] |
| Pooled | blowout_rate_prior | starter | 136,359 | -0.000001 | [-0.000071, 0.000072] | [-0.000063, 0.000064] | 0.9980 | -0.000440 | [-0.001498, 0.000603] | [-0.001388, 0.000629] |
| Pooled | blowout_rate_prior | bench | 59,007 | -0.000024 | [-0.000156, 0.000107] | [-0.000162, 0.000114] | 0.8320 | -0.000548 | [-0.002573, 0.001388] | [-0.002534, 0.001299] |
| Pooled | abs_spread | starter | 136,359 | +0.000005 | [-0.000064, 0.000075] | [-0.000064, 0.000074] | 0.9663 | +0.000470 | [-0.000294, 0.001305] | [-0.000361, 0.001279] |
| Pooled | abs_spread | bench | 59,007 | -0.000203 | [-0.000348, -0.000053] | [-0.000336, -0.000058] | 0.0468 | -0.002441 | [-0.004230, -0.000567] | [-0.004041, -0.000672] |

Starter-minus-bench slope difference (DiD):

| Window | Regime | slope diff | game 95% CI | date 95% CI | BH q (game) |
|---|---|---:|---|---|---:|
| F1 | blowout_rate_prior | +0.000066 | [-0.000173, 0.000318] | [-0.000196, 0.000327] | 0.7906 |
| F1 | abs_spread | +0.000133 | [-0.000122, 0.000370] | [-0.000073, 0.000343] | 0.5641 |
| F2 | blowout_rate_prior | -0.000002 | [-0.000188, 0.000192] | [-0.000196, 0.000184] | 0.9980 |
| F2 | abs_spread | +0.000279 | [0.000074, 0.000514] | [0.000067, 0.000482] | 0.0720 |
| Pooled | blowout_rate_prior | +0.000023 | [-0.000135, 0.000175] | [-0.000121, 0.000184] | 0.8986 |
| Pooled | abs_spread | +0.000208 | [0.000034, 0.000368] | [0.000075, 0.000366] | 0.0906 |

### 4.5 Calibration residual (hit - fair) top-minus-bottom decile, pooled

| Regime | Side | Role | n top | n bottom | top-bottom residual | game 95% CI | date 95% CI | BH q (game) |
|---|---|---|---:|---:|---:|---|---|---:|
| blowout_rate_prior | YES | starter | 10111 | 2151 | -0.002106 | [-0.017575, 0.014163] | [-0.018996, 0.013185] | 0.9295 |
| blowout_rate_prior | YES | bench | 3659 | 863 | +0.008528 | [-0.024886, 0.039711] | [-0.028733, 0.044397] | 0.7968 |
| blowout_rate_prior | NO | starter | 18472 | 4082 | -0.016115 | [-0.032418, 0.002131] | [-0.032490, 0.001293] | 0.2486 |
| blowout_rate_prior | NO | bench | 8303 | 2067 | +0.008160 | [-0.021435, 0.040323] | [-0.022482, 0.038201] | 0.7787 |
| abs_spread | YES | starter | 4983 | 5604 | -0.008905 | [-0.024304, 0.007540] | [-0.024516, 0.007456] | 0.5641 |
| abs_spread | YES | bench | 2119 | 1924 | +0.009708 | [-0.025207, 0.043788] | [-0.026178, 0.046053] | 0.7661 |
| abs_spread | NO | starter | 9513 | 10420 | +0.007429 | [-0.008442, 0.023995] | [-0.008934, 0.023429] | 0.6425 |
| abs_spread | NO | bench | 4525 | 4514 | -0.001013 | [-0.025898, 0.022823] | [-0.023238, 0.020280] | 0.9663 |

## 5. Dec 1-16 2026 forward real-ask sanity check (zero refit)

Forward panel has no blowout_rate_prior / spread_proxy_home / pct_min24 features (team_games ends 2026-10-20), so high-blowout cells cannot be formed on the forward panel. Reported below is the zero-refit NO-side real-ask check on the 80-98% alt-rung slice overall, plus all-sides and anchor-matched stored-mean selections. Real Kalshi ask is the executable price; fee is the exact taker fee.

| Selection | n | games | dates | hit rate | mean ask | post-fee ROI | game 95% CI | date 95% CI |
|---|---:|---:|---:|---:|---:|---:|---|---|
| all_sides_80_98 | 3,820 | 68 | 12 | 0.8788 | 0.8903 | -2.51% | [-0.0370, -0.0130] | [-0.0406, -0.0015] |
| NO_80_98 | 2,396 | 66 | 12 | 0.8836 | 0.8994 | -2.93% | [-0.0471, -0.0113] | [-0.0442, -0.0083] |
| YES_80_98 | 1,424 | 68 | 12 | 0.8708 | 0.8750 | -1.79% | [-0.0360, 0.0015] | [-0.0410, 0.0167] |
| NO_anchor_selected_thr0.00 | 87 | 36 | 10 | 0.8621 | 0.8918 | -4.45% | [-0.1127, 0.0312] | [-0.0808, 0.0388] |
| NO_anchor_selected_thr0.02 | 37 | 20 | 9 | 0.7838 | 0.8684 | -10.85% | [-0.2254, 0.0141] | [-0.1873, 0.0624] |

Anchor-matched 80-98% stored-mean vs real ask: n=1,896, Brier stored 0.106359 vs ask 0.105457, dBrier +0.000901 (game CI [-0.005028, 0.005522], date CI [-0.005366, 0.005333]).

## 6. Frozen evaluator, blind recompute, and multiplicity

- **Headline slice:** pooled OOS 2024-25 + 2025-26 NBA alt rungs, 80-98% fair slice, ZINB GLM, n = 195,366 (874 games, 323 dates). Canonical predictions CSV was generated for frozen_evaluator and blind_recompute and removed by disk hygiene (no EDGE winner); rebuild from the `.py`.
- **Frozen evaluator** (`eval --stake contract`, exact per-$1-face taker fee): n = 195,366, hit rate 0.888732, Brier 0.096064, LogLoss 0.333218, ECE(10) 0.006190, all-row proxy post-fee ROI -2.04%.
- **Frozen evaluator variants:** 13 variants evaluated (all rc=0: True), logged under `FBQ-108` in the append-only experiment log.
- **Blind recompute:** PROMOTE_OK (rc=0); split and claim comparisons in `research/freebuff_runs/fbq108_blind_recompute.txt`.
- **Test ledger:** 312 tests across every cell/trend/contrast/DiD/residual/forward comparison (including discarded variants). Minimum BH q = 0.01948; tests with q <= 0.05 = 40; minimum Holm adjusted p = 0.31169; 0 tests survive Holm.
- **Ledger multiplicity:** 13 variants tried under FBQ-108 (status counts {'keep': 1, 'discard': 12, 'crash': 0}), Bonferroni threshold 0.0038461538461538464.

## 7. Verdict

**NO EDGE**

- Pooled 80-98% alt-rung Brier: ZINB GLM 0.096064 vs translated fair 0.096785 (dBrier -0.000721).
- EDGE gate requires post-fee ROI > 0 with both game- and date-clustered CI lower bounds > 0 on executable prices, n >= 50, BH q <= 0.05, and blind_recompute PROMOTE_OK. Historical alt-rung prices are vig-free proxies; the forward Dec 2026 real-ask NO-side slice is reported above.
- DEPLOYABLE FIX gate requires a supported calibration/pricing change: pooled trend slope positive with both cluster CI lower bounds > 0, BH q <= 0.05, consistent sign in both test seasons, and positive top-decile dBrier with CI lower > 0. Gate met: no.
- Verdict is NO EDGE.

## 8. Limitations

- Historical alt-rung prices are proxies (`translated_main_fair`, ask == fair, vig-free), so historical ROI is optimistic and can never establish EDGE. Translated fair is a normal/Poisson translation from the main-line `nv_over` using player prior SD, not a fitted market shape; the ZINB-vs-fair gap therefore mixes shape and mean differences.
- The forward Dec 2026 panel has no blowout_rate_prior / spread_proxy_home / pct_min24 features, so the high-blowout NO-side real-ask cell requested in the brief cannot be formed; forward ROI is the overall 80-98% NO-side real-ask check only.
- Forward coverage is restricted to NBA props in the four stat markets (points/rebounds/assists/threes); steals/blocks/steals_blocks are dropped because the historical ZINB GLM has no matching stat model.
- Decile cutpoints use train-season unique-game quantiles; discrete `blowout_rate_prior` values produce unequal bin sizes (ties).
- ZINB GLM is fit on train-season main-line actuals only; no test-season rows entered fitting, alpha estimation, or scaling. Cluster bootstrap uses 1,000 draws; forward cluster counts are small (66 games, 12 dates), so forward CIs are wide.

**Why it missed:** The ZINB-vs-translated-fair gap does not show a robust monotone increase in high-blowout deciles with both cluster CIs excluding 0 and BH/Holm support, and the forward real-ask NO-side slice is negative after fees; historical prices are vig-free proxies.

**Next hypothesis:** Test a blowout-regime shape adjustment (dispersion/zero-inflation interacted with blowout_rate_prior and |spread_proxy_home|) directly inside the ZINB GLM on a forward panel that includes pregame spread and prior-minutes features, with pre-registered fee-adjusted NO-side real-ask ROI and Holm correction.

## 9. Five-line summary

1. **OOS metric:** walk-forward NBA alt rungs 2024-25 + 2025-26 pooled 80-98% n=195,366: ZINB GLM Brier 0.096064 vs translated fair 0.096785 (dBrier -0.000721); F1 dBrier -0.000827, F2 dBrier -0.000611.
2. **95% CI / multiplicity:** pooled 80-98 dBrier -0.000721; 312 tests, min BH q 0.01948, min Holm p 0.31169, 0 Holm survivors; forward NO-side 80-98 real-ask ROI -2.93% (n=2,396, game CI [-0.0471, -0.0113], date CI [-0.0442, -0.0083]).
3. **Mechanism:** translated fair is a normal/Poisson translation from the main-line `nv_over` using player prior SD; ZINB GLM adds feature mean shifts, dispersion and zero-inflation. Pooled blowout_rate_prior trend slopes: starter -0.000001, bench -0.000024; abs_spread trend slopes: starter +0.000005, bench -0.000203.
4. **Verdict:** NO EDGE — headline frozen evaluator n=195,366, Brier 0.096064, all-row proxy post-fee ROI -2.04%, blind recompute PROMOTE_OK.
5. **Artifacts:** `research/freebuff_runs/fbq108_blowout_regime_alt_rung_translation_gap.md`, `research/freebuff_runs/fbq108_blowout_regime_alt_rung_translation_gap.json`, `research/freebuff_runs/fbq108_blowout_regime_alt_rung_translation_gap.py`, `research/freebuff_runs/fbq108_blowout_regime_alt_rung_translation_gap_tests.csv`, `research/freebuff_runs/fbq108_headline_claims.json`, `research/freebuff_runs/fbq108_blind_recompute.txt`, `research/freebuff_runs/fbq108_work/eval/`.
