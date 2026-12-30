# FBQ-952: Selection-conditioned calibration (Venn-Abers, Beta, Platt, isotonic)

Generated: 2026-12-29T19:26:53.082360+00:00. Research only; no bets, trading APIs, live changes, or SQLite opens.

## Verdict and strongest counterargument

- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False). Confidence: moderate.
- **Strongest counterargument first:** the market may already price the within-slate selection signal, and the exact taker fee plus spread may exceed any calibration advantage. A calibration lift on Brier/log-loss does not imply positive fee-adjusted ROI; the frozen selection rule is cross-game and its joint product price is only diagnostic.
- Primary gate (historical top-gap legs, conditional VA vs unconditional VA): pass Brier=False, pass log-loss=False, F3 same-direction=False.
- EDGE cells meeting all ROI/market gates: **0** of 27. B1_market_close is unavailable for NBA props in the local F3 panel, so the full EDGE gate cannot be certified.

## Preregistered primary test and fixed split

- Primary comparison: On historical pooled OOS frozen top-gap-in-ticket legs (season walk-forward F1+F2), conditional/hierarchical Venn-Abers vs unconditional Venn-Abers Brier score; log-loss is co-primary.
- Frozen ticket rule: {"ticket_size": 3, "max_tickets_per_et_date": 10, "score": "model_p - market mid (pre-entry)", "constraint": "distinct game_id per ticket; up to 3 legs; partial tickets when fewer than 3 distinct games are available; up to 10 tickets per ET date", "strata": ["top_gap (rank 1 within ticket)", "other_selected (rank 2-3)", "unselected"], "side_rule": "one side per ticker/player-market selected by larger raw model-minus-mid gap"}
- Historical folds: ['hist_F1_train_2023-24_test_2024-25', 'hist_F2_train_2023-24_2024-25_test_2025-26']
- F3 fold split: ['f3_B_fold1', 'f3_B_fold2', 'f3_B_fold3']

## Coverage and guardrails

- Historical NBA consensus_main after side dedupe: 71891 candidate legs, 467 ET dates, 1272 games, seasons ['2023-24', '2024-25', '2025-26']. translated_main_fair used=0.
- F3 NBA: raw ticker-sides before side dedupe=33131 over 19 ET dates; coverage gate (15+ dates and 23k+ ticker-sides)=True; after side dedupe and spread<=0.05: 15936 candidates.
- PBP feature coverage: 2350 matched F3 rows on 3 ET dates (['2026-12-20', '2026-12-21', '2026-12-22', '2026-12-23', '2026-12-25', '2026-12-26']).
- Frozen prior-season calibration -> all F3 dates sensitivity: train n=71891, test n=15936 over 19 ET dates.
- Guardrails: real-vig consensus_main and real Kalshi asks only; exact ceil taker fee; spread<=0.05; DNP/void excluded; ET slate dates; no maker-ROI or executable SGP-product claim; no Nov 28-29 fitting.

## Historical walk-forward OOS

### Calibration on frozen selected legs

| model | n | mean p | hit | Brier | logloss | ECE |
|---|---:|---:|---:|---:|---:|---:|
| market_mid | 7810 | 0.4954 | 0.5047 | 0.24654 | 0.68612 | 0.01062 |
| market_ask | 7810 | 0.5292 | 0.5047 | 0.24701 | 0.68709 | 0.02445 |
| raw_model | 7810 | 0.7272 | 0.5047 | 0.30116 | 0.83811 | 0.22242 |
| uncond_beta | 7810 | 0.5586 | 0.5047 | 0.25113 | 0.69546 | 0.05388 |
| uncond_platt | 7810 | 0.5551 | 0.5047 | 0.25199 | 0.69802 | 0.05034 |
| uncond_isotonic | 7810 | 0.5550 | 0.5047 | 0.25122 | 0.69568 | 0.05037 |
| uncond_venn_abers | 7810 | 0.5659 | 0.5047 | 0.25392 | 0.70245 | 0.06116 |
| cond_beta | 7810 | 0.5096 | 0.5047 | 0.24843 | 0.69000 | 0.00489 |
| cond_platt | 7810 | 0.5106 | 0.5047 | 0.24928 | 0.69176 | 0.00642 |
| cond_isotonic | 7810 | 0.5092 | 0.5047 | 0.24856 | 0.69019 | 0.00865 |
| cond_venn_abers | 7810 | 0.5105 | 0.5047 | 0.24902 | 0.69148 | 0.00996 |

### Calibration on frozen top-gap-in-ticket legs

| model | n | mean p | hit | Brier | logloss | ECE |
|---|---:|---:|---:|---:|---:|---:|
| market_mid | 3230 | 0.4961 | 0.5099 | 0.24657 | 0.68620 | 0.01492 |
| market_ask | 3230 | 0.5298 | 0.5099 | 0.24670 | 0.68647 | 0.02327 |
| raw_model | 3230 | 0.7610 | 0.5099 | 0.31535 | 0.89844 | 0.25111 |
| uncond_beta | 3230 | 0.5676 | 0.5099 | 0.25142 | 0.69604 | 0.05777 |
| uncond_platt | 3230 | 0.5721 | 0.5099 | 0.25412 | 0.70329 | 0.06218 |
| uncond_isotonic | 3230 | 0.5624 | 0.5099 | 0.25174 | 0.69686 | 0.05280 |
| uncond_venn_abers | 3230 | 0.5822 | 0.5099 | 0.25708 | 0.71038 | 0.07232 |
| cond_beta | 3230 | 0.5261 | 0.5099 | 0.24830 | 0.68974 | 0.01624 |
| cond_platt | 3230 | 0.5285 | 0.5099 | 0.24973 | 0.69273 | 0.01863 |
| cond_isotonic | 3230 | 0.5250 | 0.5099 | 0.24867 | 0.69034 | 0.01508 |
| cond_venn_abers | 3230 | 0.5268 | 0.5099 | 0.24971 | 0.69312 | 0.02072 |

### Fee-adjusted ROI at real asks

| cell | n | dates | ROI | date CI | game CI | p | placebo ROI | placebo diff [date CI] |
|---|---:|---:|---:|---|---|---:|---:|---|
| raw_frozen | 7810 | 323 | -8.09% | [-0.1016,-0.0599] | [-0.1029,-0.0588] | 1.0000 | -9.79% | +1.70% [-0.0109,0.0473] |
| uncond_beta_reselect | 7810 | 323 | -8.75% | [-0.1100,-0.0656] | [-0.1106,-0.0645] | 1.0000 | -12.06% | +3.31% [0.0024,0.0637] |
| cond_beta_reselect | 7810 | 323 | -10.61% | [-0.1282,-0.0844] | [-0.1287,-0.0830] | 1.0000 | -10.25% | -0.36% [-0.0337,0.0261] |
| uncond_platt_reselect | 7810 | 323 | -9.08% | [-0.1138,-0.0691] | [-0.1145,-0.0686] | 1.0000 | -15.17% | +6.09% [0.0279,0.0939] |
| cond_platt_reselect | 7810 | 323 | -10.02% | [-0.1228,-0.0778] | [-0.1225,-0.0783] | 1.0000 | -12.34% | +2.32% [-0.0077,0.0540] |
| uncond_isotonic_reselect | 7810 | 323 | -8.98% | [-0.1123,-0.0681] | [-0.1126,-0.0677] | 1.0000 | -11.05% | +2.07% [-0.0100,0.0511] |
| cond_isotonic_reselect | 7810 | 323 | -10.14% | [-0.1228,-0.0795] | [-0.1240,-0.0798] | 1.0000 | -13.11% | +2.97% [-0.0040,0.0614] |
| uncond_venn_abers_reselect | 7810 | 323 | -8.88% | [-0.1111,-0.0659] | [-0.1116,-0.0665] | 1.0000 | -9.66% | +0.78% [-0.0209,0.0388] |
| cond_venn_abers_reselect | 7810 | 323 | -10.03% | [-0.1223,-0.0783] | [-0.1226,-0.0777] | 1.0000 | -11.40% | +1.37% [-0.0169,0.0435] |

### Joint tickets (diagnostic product of single-leg asks only)

| cell | tickets | dates | mean joint hit | mean joint p | mean product ask | diagnostic product ROI |
|---|---:|---:|---:|---:|---:|---:|
| raw_frozen | 3230 | 323 | 0.2288 | 0.4787 | 0.2417 | -4.36% |
| uncond_venn_abers_reselect | 3230 | 323 | 0.1808 | 0.2538 | 0.2023 | -13.73% |
| cond_venn_abers_reselect | 3230 | 323 | 0.1783 | 0.2406 | 0.2080 | -17.13% |

## F3 Design B OOS

### Calibration on frozen selected legs

| model | n | mean p | hit | Brier | logloss | ECE |
|---|---:|---:|---:|---:|---:|---:|
| market_mid | 420 | 0.3581 | 0.4000 | 0.22548 | 0.64930 | 0.06799 |
| market_ask | 420 | 0.3672 | 0.4000 | 0.22440 | 0.64552 | 0.07121 |
| raw_model | 420 | 0.5659 | 0.4000 | 0.25719 | 0.71945 | 0.16592 |
| uncond_beta | 420 | 0.5028 | 0.4000 | 0.24239 | 0.68419 | 0.12578 |
| uncond_platt | 420 | 0.5109 | 0.4000 | 0.24336 | 0.68568 | 0.13958 |
| uncond_isotonic | 420 | 0.4826 | 0.4000 | 0.23906 | 0.67716 | 0.12066 |
| uncond_venn_abers | 420 | 0.4950 | 0.4000 | 0.24072 | 0.68003 | 0.13377 |
| cond_beta | 420 | 0.3773 | 0.4000 | 0.22941 | 0.66263 | 0.07186 |
| cond_platt | 420 | 0.3829 | 0.4000 | 0.22898 | 0.65879 | 0.07685 |
| cond_isotonic | 420 | 0.3926 | 0.4000 | 0.24318 | 0.75478 | 0.11117 |
| cond_venn_abers | 420 | 0.4001 | 0.4000 | 0.23526 | 0.67420 | 0.09764 |

### Calibration on frozen top-gap-in-ticket legs

| model | n | mean p | hit | Brier | logloss | ECE |
|---|---:|---:|---:|---:|---:|---:|
| market_mid | 150 | 0.3636 | 0.4600 | 0.22488 | 0.64655 | 0.09853 |
| market_ask | 150 | 0.3729 | 0.4600 | 0.22260 | 0.63968 | 0.10000 |
| raw_model | 150 | 0.5881 | 0.4600 | 0.24351 | 0.68916 | 0.12813 |
| uncond_beta | 150 | 0.5277 | 0.4600 | 0.23354 | 0.66351 | 0.11097 |
| uncond_platt | 150 | 0.5352 | 0.4600 | 0.23376 | 0.66378 | 0.10671 |
| uncond_isotonic | 150 | 0.5107 | 0.4600 | 0.23617 | 0.67120 | 0.10835 |
| uncond_venn_abers | 150 | 0.5211 | 0.4600 | 0.23462 | 0.66647 | 0.10792 |
| cond_beta | 150 | 0.4096 | 0.4600 | 0.23906 | 0.69307 | 0.14158 |
| cond_platt | 150 | 0.4087 | 0.4600 | 0.23613 | 0.67913 | 0.10803 |
| cond_isotonic | 150 | 0.4359 | 0.4600 | 0.25224 | 0.88227 | 0.16436 |
| cond_venn_abers | 150 | 0.4402 | 0.4600 | 0.24002 | 0.68753 | 0.13372 |

### Fee-adjusted ROI at real asks

| cell | n | dates | ROI | date CI | game CI | p | placebo ROI | placebo diff [date CI] |
|---|---:|---:|---:|---|---|---:|---:|---|
| raw_frozen | 420 | 15 | +3.75% | [-0.0820,0.1568] | [-0.1203,0.1987] | 0.3218 | -11.68% | +15.44% [0.0129,0.3074] |
| uncond_beta_reselect | 420 | 15 | +1.17% | [-0.0881,0.1174] | [-0.1091,0.1211] | 0.4423 | -12.07% | +13.24% [0.0000,0.2608] |
| cond_beta_reselect | 420 | 15 | -3.51% | [-0.0820,0.0082] | [-0.1145,0.0374] | 0.9445 | -2.66% | -0.85% [-0.0985,0.0767] |
| uncond_platt_reselect | 420 | 15 | +1.72% | [-0.0880,0.1248] | [-0.1096,0.1508] | 0.4048 | -6.50% | +8.22% [-0.0521,0.2136] |
| cond_platt_reselect | 420 | 15 | -3.54% | [-0.1064,0.0246] | [-0.1175,0.0399] | 0.8516 | -3.54% | -0.00% [-0.1085,0.1102] |
| uncond_isotonic_reselect | 420 | 15 | -5.20% | [-0.1219,0.0230] | [-0.1562,0.0541] | 0.9190 | -2.10% | -3.10% [-0.1517,0.0895] |
| cond_isotonic_reselect | 420 | 15 | -5.65% | [-0.1153,0.0061] | [-0.1388,0.0272] | 0.9620 | -5.21% | -0.44% [-0.0795,0.0643] |
| uncond_venn_abers_reselect | 420 | 15 | +2.11% | [-0.0747,0.1167] | [-0.0888,0.1383] | 0.3578 | -7.03% | +9.14% [-0.0209,0.2061] |
| cond_venn_abers_reselect | 420 | 15 | +2.23% | [-0.0415,0.0887] | [-0.0722,0.1123] | 0.3298 | -6.58% | +8.80% [-0.0235,0.1967] |

### Joint tickets (diagnostic product of single-leg asks only)

| cell | tickets | dates | mean joint hit | mean joint p | mean product ask | diagnostic product ROI |
|---|---:|---:|---:|---:|---:|---:|
| raw_frozen | 150 | 15 | 0.0800 | 0.2061 | 0.0702 | -10.59% |
| uncond_venn_abers_reselect | 150 | 15 | 0.1333 | 0.2243 | 0.1076 | +30.17% |
| cond_venn_abers_reselect | 150 | 15 | 0.1667 | 0.2398 | 0.1366 | +86.55% |

## F3 frozen prior-season calibration sensitivity

### Calibration on frozen selected legs

| model | n | mean p | hit | Brier | logloss | ECE |
|---|---:|---:|---:|---:|---:|---:|
| market_mid | 520 | 0.3489 | 0.3750 | 0.21054 | 0.61575 | 0.05759 |
| market_ask | 520 | 0.3578 | 0.3750 | 0.20991 | 0.61333 | 0.05781 |
| raw_model | 520 | 0.5455 | 0.3750 | 0.24259 | 0.68850 | 0.17244 |
| uncond_beta | 520 | 0.4535 | 0.3750 | 0.22117 | 0.63377 | 0.08040 |
| uncond_platt | 520 | 0.4893 | 0.3750 | 0.22894 | 0.65057 | 0.12358 |
| uncond_isotonic | 520 | 0.4379 | 0.3750 | 0.21980 | 0.63091 | 0.06288 |
| uncond_venn_abers | 520 | 0.4473 | 0.3750 | 0.21883 | 0.62866 | 0.07723 |
| cond_beta | 520 | 0.3853 | 0.3750 | 0.21324 | 0.61622 | 0.06630 |
| cond_platt | 520 | 0.4677 | 0.3750 | 0.23018 | 0.65319 | 0.13074 |
| cond_isotonic | 520 | 0.2556 | 0.3750 | 0.24171 | 1.40001 | 0.14728 |
| cond_venn_abers | 520 | 0.3051 | 0.3750 | 0.22365 | 0.66148 | 0.10513 |

### Calibration on frozen top-gap-in-ticket legs

| model | n | mean p | hit | Brier | logloss | ECE |
|---|---:|---:|---:|---:|---:|---:|
| market_mid | 190 | 0.3521 | 0.4158 | 0.20791 | 0.60580 | 0.06761 |
| market_ask | 190 | 0.3611 | 0.4158 | 0.20634 | 0.60118 | 0.06095 |
| raw_model | 190 | 0.5643 | 0.4158 | 0.23151 | 0.66315 | 0.14854 |
| uncond_beta | 190 | 0.4618 | 0.4158 | 0.21700 | 0.62432 | 0.05532 |
| uncond_platt | 190 | 0.4964 | 0.4158 | 0.22573 | 0.64395 | 0.10870 |
| uncond_isotonic | 190 | 0.4483 | 0.4158 | 0.21782 | 0.62635 | 0.04378 |
| uncond_venn_abers | 190 | 0.4592 | 0.4158 | 0.21449 | 0.61889 | 0.06258 |
| cond_beta | 190 | 0.3741 | 0.4158 | 0.21194 | 0.61072 | 0.08763 |
| cond_platt | 190 | 0.4875 | 0.4158 | 0.23725 | 0.66758 | 0.14918 |
| cond_isotonic | 190 | 0.2674 | 0.4158 | 0.24516 | 1.39787 | 0.16338 |
| cond_venn_abers | 190 | 0.3042 | 0.4158 | 0.23016 | 0.68264 | 0.13194 |

### Fee-adjusted ROI at real asks

| cell | n | dates | ROI | date CI | game CI | p | placebo ROI | placebo diff [date CI] |
|---|---:|---:|---:|---|---|---:|---:|---|
| raw_frozen | 520 | 19 | -0.26% | [-0.1078,0.1027] | [-0.1411,0.1339] | 0.5347 | -4.35% | +4.09% [-0.1018,0.1781] |
| uncond_beta_reselect | 520 | 19 | -3.39% | [-0.1770,0.1127] | [-0.2020,0.1298] | 0.6807 | -25.97% | +22.57% [0.0802,0.3999] |
| cond_beta_reselect | 520 | 19 | -1.98% | [-0.1607,0.1290] | [-0.1917,0.1424] | 0.6027 | -18.81% | +16.83% [-0.0097,0.3315] |
| uncond_platt_reselect | 520 | 19 | +7.74% | [-0.1988,0.4100] | [-0.2330,0.4376] | 0.3408 | -9.89% | +17.63% [-0.2027,0.6057] |
| cond_platt_reselect | 520 | 19 | +7.10% | [-0.1030,0.2513] | [-0.1271,0.2843] | 0.2479 | -13.41% | +20.51% [0.0116,0.4051] |
| uncond_isotonic_reselect | 520 | 19 | +2.09% | [-0.1342,0.1825] | [-0.1887,0.2492] | 0.4308 | -23.07% | +25.15% [-0.0580,0.5755] |
| cond_isotonic_reselect | 520 | 19 | -16.55% | [-0.3710,0.0331] | [-0.3812,0.0823] | 0.9455 | -18.26% | +1.70% [-0.2119,0.2686] |
| uncond_venn_abers_reselect | 520 | 19 | +5.65% | [-0.0957,0.2182] | [-0.1665,0.2816] | 0.3088 | -13.87% | +19.52% [-0.0211,0.4219] |
| cond_venn_abers_reselect | 520 | 19 | -17.53% | [-0.3720,0.0268] | [-0.3961,0.0837] | 0.9570 | -15.94% | -1.59% [-0.2421,0.2311] |

### Joint tickets (diagnostic product of single-leg asks only)

| cell | tickets | dates | mean joint hit | mean joint p | mean product ask | diagnostic product ROI |
|---|---:|---:|---:|---:|---:|---:|
| raw_frozen | 190 | 19 | 0.0737 | 0.1945 | 0.0685 | -14.05% |
| uncond_venn_abers_reselect | 190 | 19 | 0.0053 | 0.0442 | 0.0107 | -96.24% |
| cond_venn_abers_reselect | 190 | 19 | 0.0000 | 0.0250 | 0.0062 | -100.00% |

## Feature discovery (2 new local PBP candidates, strict WF OOS)

| feature | n test | dates | Brier base | Brier feat | dBrier [date CI] | dLogLoss [date CI] | p |
|---|---:|---:|---:|---:|---|---|---:|
| pbp_min_cv3 | 1573 | 2 | 0.12934 | 0.13325 | +0.00390 [0.0015,0.0056] | +0.01195 [0.0024,0.0188] | 0.0070 |
| pbp_usage3 | 3701 | 4 | 0.13504 | 0.13504 | -0.00000 [-0.0007,0.0006] | +0.00045 [-0.0018,0.0022] | 0.6477 |

## Primary test details

- hist Brier: estimate=-0.007364, date CI=[-0.0100,-0.0048], game CI=[-0.0100,-0.0048], p=0.0010, BH q prior-adj=0.0098, Holm q prior-adj=0.8426, n=3230.
- hist logloss: estimate=-0.017262, date CI=[-0.0231,-0.0115], game CI=[-0.0233,-0.0115], p=0.0010, BH q prior-adj=0.0098, Holm q prior-adj=0.8426, n=3230.
- F3 Brier: estimate=+0.005400, date CI=[-0.0160,0.0267], game CI=[-0.0163,0.0269], p=0.6447, BH q prior-adj=1.0000, Holm q prior-adj=1.0000, n=150.
- F3 logloss: estimate=+0.021062, date CI=[-0.0369,0.0838], game CI=[-0.0368,0.0882], p=0.5107, BH q prior-adj=1.0000, Holm q prior-adj=1.0000, n=150.

### Primary comparison by fold

| fold | n | dates | dBrier [date CI] | dLogLoss [date CI] |
|---|---:|---:|---|---|
| hist_fold_1 | 1620 | 162 | -0.00699 [-0.0107,-0.0031] | -0.01651 [-0.0251,-0.0078] |
| hist_fold_2 | 1610 | 161 | -0.00774 [-0.0112,-0.0043] | -0.01802 [-0.0257,-0.0103] |
| f3_fold_1 | 60 | 6 | +0.02315 [0.0017,0.0466] | +0.08452 [0.0047,0.1841] |
| f3_fold_2 | 30 | 3 | -0.03708 [-0.0579,0.0014] | -0.08516 [-0.1365,-0.0021] |
| f3_fold_3 | 60 | 6 | +0.00889 [-0.0318,0.0421] | +0.01072 [-0.0818,0.0880] |
| f3_hist_fold_3 | 190 | 19 | +0.01567 [-0.0087,0.0379] | +0.06375 [-0.0110,0.1345] |

## Multiplicity

- New tests: 211; prior counts carried: {'fbq921_infra_rescore_date_gated_cells_on_design_b': 486, 'fbq937_env_high_price_calibration_by_market_type': 62, 'fbq_ac1228_7_marginal_leg_winners_curse': 84}; effective BH/Holm m=843.
- New-only rejections: BH=112, Holm=0; prior-adjusted rejections: BH=100, Holm=0.
- Minimum q: new BH=0.0025, new Holm=0.2109, prior-adj BH=0.0098, prior-adj Holm=0.8426.

## Why the gate failed and next branches

- The market already prices most of the raw model gap. Selection-conditioned calibration can change Brier/log-loss slightly, but it does not generate a consistent, fee-adjusted positive ROI across both clustered CIs and multiplicity gates. The PBP feature test is underpowered (only 6 PBP dates available locally), so those candidates are diagnostic.
- Next branch 1: log a multi-season local PBP history (or a verified historical PBP table) so the two PBP candidates can be walk-forward tested on 15+ ET dates and 50+ selected legs.
- Next branch 2: obtain B1_market_close for NBA props and a longer real-ask Kalshi/NHL/NCAAB panel, then retest the primary conditional-VA comparison on 15+ dates without the current B1 gap.

## Artifacts

- Script: `research/freebuff_runs/fbq952_ml_venn_abers_beta_platt_hierarchical_calibration.py`
- Metrics: `research/freebuff_runs/fbq952_ml_venn_abers_beta_platt_hierarchical_calibration.json`
- Report: `research/freebuff_runs/fbq952_ml_venn_abers_beta_platt_hierarchical_calibration.md`
- OOS predictions CSV: not kept because verdict is not EDGE or DEPLOYABLE FIX.

