# FBQ-975: Builder floor-rule audit on real legs

Generated: 2026-12-31T02:26:05.877954+00:00. Research only; no bets, no trading APIs, no live changes, no SQLite opened or written. All new files are inside `research/freebuff_runs/`.

## 1. Verdict and strongest counterargument

- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False). Confidence: high against EDGE on real-ask ROI and ticket simulation; moderate on the calibration-fix branch because the real admitted floor-rule sample covers only 3 ET dates.
- **Strongest counterargument first:** The market already prices the floor-rule admission signal, and exact taker fees plus bid-ask spread exceed any remaining calibration advantage. Legs are Blaine's own selected tickets (selection bias), and same-game products of single-leg asks are not executable combo ROI.
- Primary test P1 (F3 Design B NBA, F=0.75, near-floor minus far-above-floor calibration gap): estimate=-0.0062, date CI=[-0.0342, 0.0287], game CI=[-0.0415, 0.0281], p_cons=0.7396, q_bh=1.0000, q_holm=1.0000.
- P1 direction across folds: historical=[None, None], F3=[0.005923456420403336, -0.05777817583134834, 0.010618870750914871]; consistent negative=False; sig BH/Holm=False; primary cell beats mid and ask on Brier and log-loss=False.
- EDGE cells passing all gates: **0** (single-leg real-ask ROI cells and real-ticket cells are reported below; no cell passes all gates).
- Multiplicity: 668 tests; BH q<=0.05: 0; Holm q<=0.05: 0.

## 2. Preregistered primary test and fixed split

- Preregistration written before scoring: `/workspace/master-betting/research/freebuff_runs/fbq975_work/preregistration.json` (**P1_F3_floor_gap**).
- P1 population: F3 Design B NBA panel (19 ET dates, 33,131 ticker-sides with model p before dedupe; 15-date / 23k-leg coverage gate passes), one side per (ET date, ticker) by larger model-minus-mid gap, spread<=0.05.
- P1 expectation/rule: p_cal is a Platt calibration of raw model p fit only on each Design B fold's earlier train dates (fold 1 train 12-03..06 -> test 12-07..13; fold 2 train 12-03..13 -> test 12-14..19; fold 3 train 12-03..19 -> test 12-21..27). Admission rule F=0.75. Near-floor = p_cal-0.75 in [0,0.05]; far-above = p_cal-0.75 >=0.10. Metric delta_gap = mean(y-p_cal | near) - mean(y-p_cal | far), two-sided date- and game-clustered bootstrap CIs.
- Historical multi-season folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26. F3 folds use canonical FBQ-911 Design B. No fitting on Nov 28-29, 2026.
- Real-ticket audit (P0): latest `leg_grades` row per ticker. Stated p: p_adj for `p_adj_ge_floor`, cal_use for `cal_use_ge_floor`, p_cal for the Dec-3 `cal_ge_floor` label (cal_use sensitivity reported). Real tickets are Blaine's own selected tickets: conditional audit only.
- Ticket floor simulation (P2): real graded tickets joined to real `posted_mult` only; pass if every leg stated p >= F'; exact ceil fee on buy price 1/posted_mult.

## 3. Coverage and guardrails

- Real `data/real_kalshi_combos.jsonl`: 2867 rows; 674 unique latest leg_grades tickets; 24067 exploded legs; 47 tickets carry `builder_floor_rule`; 989 legs carry non-null `leg_floor_rule`; 388 leg_grades tickets join to a real posted_mult.
- Historical panel `fs_parlay_legs.parquet`: 949971 raw rows; NBA real-vig consensus_main after side dedupe and spread<=0.05: 71891 legs over 467 ET dates, 1272 games, seasons ['2023-24', '2024-25', '2025-26']; translated_main_fair rows used=0.
- F3 panel (quote_time_log + results.jsonl derived `f3_panel.parquet`): all-sports raw rows=67455; NBA raw ticker-sides with model p=33131 over 19 ET dates; coverage gate (15+ dates and 23k+ legs)=**True**; after side dedupe and spread<=0.05: 15936 candidates.
- Guardrails: real-vig consensus_main / real Kalshi asks only; exact ceil taker fee = ceil(0.07*p*(1-p)*100 - 1e-12)/100; spread filters as above; DNP/void/unfinalized excluded; ET slate dates (ticker YYMMMDD ET date verified equal to F3 slate_date 100%); no maker-ROI claim; no same-game product-of-asks ROI claim.

## 4. Real admitted-leg floor audit (P0)

- Scored admitted legs with floor and stated p: **1405** over 47 tickets and **3 ET dates** (['2026-12-03', '2026-12-04', '2026-12-08']). Rule counts: {'cal_use_ge_floor': 513, 'p_adj_ge_floor': 474, 'cal_ge_floor': 418}; sport counts: {'NCAAB': 632, 'NHL': 496, 'NBA': 277}.
- This real sample fails the >=15 ET-date gate (only 3 ET dates). It is descriptive; the powered calibrations are the historical and F3 panels below.
- Overall admitted legs: n=1405, stated mean p=0.8203, hit=0.8078, gap=-0.0125, date CI=[-0.0359, -0.0026], game CI=[-0.0668, 0.0366], p_cons=0.6897.
- Note: `cal_use` is an ask-linked probability policy (`NBA YES .973*ask`, `NBA NO ask-.015`, NHL NO ask-.015 / ask-.105 at ask>=.90, NCAAB min(ask,p_cal)) per the builder source; it is not an independent model probability. `p_adj` is the calibrated model gate for NBA/NHL props, and `cal_use` is the gate for NCAAB.

### By sport and floor rule
| sport | rule | n | dates | stated mean p | hit | gap (hit-p) | gap date CI | gap game CI |
|---|---|---:|---:|---:|---:|---:|---|---|
| NBA | cal_ge_floor | 124 | 1 | 0.8148 | 0.8145 | -0.0003 | [-0.0003, -0.0003] | [-0.0590, 0.0523] |
| NBA | p_adj_ge_floor | 153 | 2 | 0.8310 | 0.6471 | -0.1839 | [-0.2067, -0.0554] | [-0.3787, 0.0236] |
| NCAAB | cal_ge_floor | 119 | 1 | 0.8332 | 0.8403 | 0.0072 | [0.0072, 0.0072] | [-0.0846, 0.0899] |
| NCAAB | cal_use_ge_floor | 513 | 3 | 0.8160 | 0.8324 | 0.0164 | [-0.0259, 0.1466] | [-0.0480, 0.0771] |
| NHL | cal_ge_floor | 175 | 1 | 0.8207 | 0.8629 | 0.0421 | [0.0421, 0.0421] | [-0.0570, 0.1248] |
| NHL | p_adj_ge_floor | 321 | 3 | 0.8191 | 0.8006 | -0.0185 | [-0.0980, 0.0176] | [-0.1436, 0.0845] |

### By distance from floor
| distance band | n | dates | stated mean p | hit | gap | gap date CI |
|---|---:|---:|---:|---:|---:|---|
| 0-0.025 | 471 | 3 | 0.7975 | 0.7983 | 0.0008 | [-0.0159, 0.0208] |
| 0.025-0.05 | 265 | 3 | 0.7913 | 0.7547 | -0.0366 | [-0.1602, -0.0089] |
| 0.05-0.10 | 392 | 3 | 0.8284 | 0.8214 | -0.0069 | [-0.0262, 0.0168] |
| >=0.10 | 277 | 3 | 0.8752 | 0.8556 | -0.0196 | [-0.0669, 0.0726] |

### By floor tier and rule
| floor | rule | n | dates | stated mean p | hit | gap | gap date CI |
|---|---|---:|---:|---:|---:|---:|---|
| 0.5 | cal_use_ge_floor | 22 | 1 | 0.7627 | 0.5909 | -0.1718 | [-0.1718, -0.1718] |
| 0.7 | cal_ge_floor | 121 | 1 | 0.7757 | 0.7851 | 0.0094 | [0.0094, 0.0094] |
| 0.7 | cal_use_ge_floor | 113 | 2 | 0.7671 | 0.7699 | 0.0028 | [-0.1031, 0.0255] |
| 0.7 | p_adj_ge_floor | 54 | 2 | 0.8421 | 0.7778 | -0.0643 | [-0.0779, -0.0215] |
| 0.75 | cal_ge_floor | 109 | 1 | 0.8163 | 0.7982 | -0.0181 | [-0.0181, -0.0181] |
| 0.75 | cal_use_ge_floor | 344 | 3 | 0.8284 | 0.8517 | 0.0234 | [-0.0058, 0.1680] |
| 0.75 | p_adj_ge_floor | 306 | 3 | 0.8059 | 0.6797 | -0.1261 | [-0.1407, -0.0586] |
| 0.8 | cal_ge_floor | 102 | 1 | 0.8409 | 0.8725 | 0.0317 | [0.0317, 0.0317] |
| 0.85 | cal_ge_floor | 86 | 1 | 0.8745 | 0.9419 | 0.0674 | [0.0674, 0.0674] |
| 0.85 | cal_use_ge_floor | 34 | 1 | 0.8875 | 1.0000 | 0.1125 | [0.1125, 0.1125] |
| 0.85 | p_adj_ge_floor | 114 | 1 | 0.8597 | 0.9298 | 0.0701 | [0.0701, 0.0701] |

- Real near-vs-far delta gap: n_near=741, n_far=286, gap_near=-0.0138, gap_far=-0.0136, est=-0.0002, date CI=[-0.0755, 0.0191], game CI=[-0.0991, 0.0953], p_cons=0.9565.

### Sensitivity with alternate stated probability (cal_use for Dec-3 `cal_ge_floor`)
| distance band | n | dates | stated mean p | hit | gap | gap date CI |
|---|---:|---:|---:|---:|---:|---|
| 0-0.025 | 151 | 3 | 0.8058 | 0.8543 | 0.0485 | [-0.2491, 0.0615] |
| 0.025-0.05 | 288 | 3 | 0.8051 | 0.8785 | 0.0734 | [0.0068, 0.0950] |
| 0.05-0.10 | 290 | 3 | 0.8319 | 0.8379 | 0.0060 | [-0.0891, 0.0477] |
| >=0.10 | 472 | 3 | 0.8864 | 0.8432 | -0.0431 | [-0.1083, 0.0588] |
| None | 204 | 3 | 0.7367 | 0.5490 | -0.1877 | [-0.3450, -0.1075] |

### All latest real legs calibration by sport (cal_use / p_cal / model_p / p_adj)
| sport | field | n | mean p | hit | gap |
|---|---|---:|---:|---:|---:|
| NBA | cal_use | 605 | 0.8082 | 0.7702 | -0.0380 |
| NBA | p_cal | 3903 | 0.8685 | 0.8504 | -0.0182 |
| NBA | model_p | 8622 | 0.8738 | 0.8900 | 0.0162 |
| NBA | p_adj | 277 | 0.8237 | 0.7220 | -0.1017 |
| NCAAB | cal_use | 723 | 0.8219 | 0.8313 | 0.0093 |
| NCAAB | p_cal | 784 | 0.8589 | 0.8380 | -0.0209 |
| NCAAB | model_p | 867 | 0.8866 | 0.8304 | -0.0562 |
| NCAAB | p_adj | 632 | 0.8550 | 0.8339 | -0.0212 |
| NCAAF | p_cal | 9 | 0.9573 | 0.6667 | -0.2906 |
| NCAAF | model_p | 78 | 0.8574 | 0.8333 | -0.0240 |
| NFL | p_cal | 57 | 0.8262 | 0.9474 | 0.1212 |
| NFL | model_p | 1000 | 0.8191 | 0.8330 | 0.0139 |
| NHL | cal_use | 535 | 0.7914 | 0.8150 | 0.0236 |
| NHL | p_cal | 686 | 0.8170 | 0.8353 | 0.0183 |
| NHL | model_p | 1591 | 0.8641 | 0.8435 | -0.0206 |
| NHL | p_adj | 496 | 0.8197 | 0.8226 | 0.0029 |

## 5. Reliability curves and calibration error with ET-date CIs

### Real admitted legs reliability by rule and stated-p band
| rule | band | n | dates | mean p | hit | gap |
|---|---|---:|---:|---:|---:|---:|
| cal_ge_floor | (0.7, 0.75] | 52 | 1 | 0.7291 | 0.7115 | -0.0175 |
| cal_ge_floor | (0.75, 0.8] | 79 | 1 | 0.7805 | 0.7468 | -0.0336 |
| cal_ge_floor | (0.8, 0.85] | 158 | 1 | 0.8288 | 0.8734 | 0.0446 |
| cal_ge_floor | (0.85, 0.9] | 101 | 1 | 0.8626 | 0.9109 | 0.0483 |
| cal_ge_floor | (0.9, 0.95] | 20 | 1 | 0.9200 | 0.9000 | -0.0200 |
| cal_ge_floor | (0.95, 1.0] | 8 | 1 | 0.9707 | 1.0000 | 0.0293 |
| cal_use_ge_floor | (-0.001, 0.7] | 18 | 2 | 0.6717 | 0.7778 | 0.1061 |
| cal_use_ge_floor | (0.7, 0.75] | 77 | 3 | 0.7332 | 0.7143 | -0.0189 |
| cal_use_ge_floor | (0.75, 0.8] | 135 | 3 | 0.7749 | 0.8074 | 0.0325 |
| cal_use_ge_floor | (0.8, 0.85] | 127 | 3 | 0.8355 | 0.8976 | 0.0621 |
| cal_use_ge_floor | (0.85, 0.9] | 86 | 3 | 0.8787 | 0.8605 | -0.0182 |
| cal_use_ge_floor | (0.9, 0.95] | 70 | 3 | 0.9108 | 0.8714 | -0.0394 |
| p_adj_ge_floor | (0.7, 0.75] | 16 | 2 | 0.7247 | 0.5625 | -0.1622 |
| p_adj_ge_floor | (0.75, 0.8] | 163 | 3 | 0.7777 | 0.5644 | -0.2132 |
| p_adj_ge_floor | (0.8, 0.85] | 124 | 3 | 0.8310 | 0.8065 | -0.0245 |
| p_adj_ge_floor | (0.85, 0.9] | 151 | 3 | 0.8613 | 0.9139 | 0.0526 |
| p_adj_ge_floor | (0.9, 0.95] | 18 | 1 | 0.9287 | 0.8333 | -0.0954 |
| p_adj_ge_floor | (0.95, 1.0] | 2 | 1 | 0.9581 | 1.0000 | 0.0419 |

### Historical pooled OOS reliability (floor 0.75 and 0.85)
| hist_F075 band | n | dates | mean p | hit | gap | gap date CI | gap game CI |
|---|---:|---:|---:|---:|---:|---|---|
| 0.75-0.80 | 26 | 18 | 0.7729 | 0.4615 | -0.3114 | [-0.4656, -0.1495] | [-0.4761, -0.1578] |
| 0.80-0.85 | 16 | 12 | 0.8241 | 0.3750 | -0.4491 | [-0.6691, -0.2046] | [-0.6673, -0.2212] |
| 0.85-0.90 | 6 | 5 | 0.8799 | 0.6667 | -0.2132 | [-0.5467, 0.1247] | [-0.5467, 0.1247] |
| 0.90-0.95 | 7 | 6 | 0.9226 | 0.4286 | -0.4940 | [-0.8232, -0.0817] | [-0.8225, -0.0821] |

| hist_F085 band | n | dates | mean p | hit | gap | gap date CI | gap game CI |
|---|---:|---:|---:|---:|---:|---|---|
| 0.85-0.90 | 6 | 5 | 0.8799 | 0.6667 | -0.2132 | [-0.5467, 0.1247] | [-0.5501, 0.1243] |
| 0.90-0.95 | 7 | 6 | 0.9226 | 0.4286 | -0.4940 | [-0.8226, -0.0817] | [-0.8232, -0.0822] |

### F3 Design B pooled OOS reliability (floor 0.75 and 0.85)
| f3_F075 band | n | dates | mean p | hit | gap | gap date CI | gap game CI |
|---|---:|---:|---:|---:|---:|---|---|
| 0.75-0.80 | 680 | 15 | 0.7754 | 0.7500 | -0.0254 | [-0.0493, 0.0084] | [-0.0627, 0.0104] |
| 0.80-0.85 | 851 | 15 | 0.8264 | 0.8085 | -0.0180 | [-0.0486, 0.0132] | [-0.0437, 0.0091] |
| 0.85-0.90 | 876 | 15 | 0.8755 | 0.8516 | -0.0239 | [-0.0446, -0.0036] | [-0.0456, -0.0020] |
| 0.90-0.95 | 797 | 15 | 0.9212 | 0.9072 | -0.0141 | [-0.0381, 0.0107] | [-0.0369, 0.0086] |

| f3_F085 band | n | dates | mean p | hit | gap | gap date CI | gap game CI |
|---|---:|---:|---:|---:|---:|---|---|
| 0.85-0.90 | 876 | 15 | 0.8755 | 0.8516 | -0.0239 | [-0.0454, -0.0037] | [-0.0459, -0.0022] |
| 0.90-0.95 | 797 | 15 | 0.9212 | 0.9072 | -0.0141 | [-0.0378, 0.0096] | [-0.0385, 0.0072] |

### Overall fold calibration (raw model_p vs Platt p_cal vs market mid)
| dataset | fold | train n | test n | test dates | hit | Brier raw | Brier p_cal | Brier mid | LogLoss p_cal | LogLoss mid | ECE p_cal |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| hist_F1_train_2023-24_test_2024-25 | hist | 22851 | 25166 | 162 | 0.5012 | 0.26091 | 0.24811 | 0.24484 | 0.68944 | 0.68265 | 0.0134 |
| hist_F2_train_2023-24_2024-25_test_2025-26 | hist | 48017 | 23874 | 161 | 0.5014 | 0.26044 | 0.24845 | 0.24541 | 0.69021 | 0.68387 | 0.0115 |
| f3_B_fold1 | F3 | 1855 | 4512 | 6 | 0.3854 | 0.14443 | 0.14317 | 0.14178 | 0.45357 | 0.45008 | 0.0187 |
| f3_B_fold2 | F3 | 6367 | 3304 | 3 | 0.3517 | 0.13278 | 0.12916 | 0.12731 | 0.41734 | 0.41196 | 0.0262 |
| f3_B_fold3 | F3 | 9671 | 6265 | 6 | 0.3658 | 0.13939 | 0.13540 | 0.13390 | 0.43398 | 0.42922 | 0.0166 |

## 6. Floor-threshold cells: calibration, real-ask ROI, placebo, market comparison

### Historical multi-season walk-forward (consensus_main real-vig ask; market close proxy = fair) - pooled OOS by floor
| floor | n | dates | hit | mean p_cal | gap | delta_gap near-far | delta_gap date CI | delta_gap game CI | ROI | ROI date CI | ROI game CI | placebo ROI | placebo diff | vs mid Brier | vs mid LogLoss | vs ask Brier | vs ask LogLoss |
|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---|---|---:|---:|---:|---:|---:|---:|
| 0.50 | 24447 | 323 | 0.5386 | 0.5335 | 0.0051 | 0.0978 | [0.0632, 0.1318] | [0.0625, 0.1313] | -8.40% | [-0.0948, -0.0731] | [-0.0955, -0.0727] | +0.10% | -8.50% | -0.00372 | -0.00781 | -0.00294 | -0.00621 |
| 0.60 | 1070 | 241 | 0.5626 | 0.6473 | -0.0847 | 0.2221 | [0.1273, 0.3110] | [0.1232, 0.3141] | -5.42% | [-0.1074, 0.0032] | [-0.1071, -0.0001] | -11.51% | +6.09% | -0.01518 | -0.03698 | -0.01560 | -0.03786 |
| 0.70 | 133 | 64 | 0.4887 | 0.7608 | -0.2721 | 0.2038 | [-0.0172, 0.3901] | [-0.0064, 0.4111] | -19.19% | [-0.3296, -0.0521] | [-0.3274, -0.0403] | -12.90% | -6.29% | -0.08609 | -0.21976 | -0.08065 | -0.20885 |
| 0.75 | 55 | 25 | 0.4545 | 0.8185 | -0.3640 | n/a | n/a | n/a | -23.66% | [-0.4131, -0.0331] | [-0.4563, -0.0347] | -20.45% | -3.21% | -0.14600 | -0.39286 | -0.13921 | -0.37999 |
| 0.80 | 29 | 16 | 0.4483 | 0.8594 | -0.4111 | n/a | n/a | n/a | -26.73% | [-0.5426, 0.0621] | [-0.5628, 0.0356] | +13.21% | -39.94% | -0.18611 | -0.53088 | -0.17782 | -0.51580 |
| 0.85 | 13 | 8 | 0.5385 | 0.9029 | -0.3644 | n/a | n/a | n/a | -8.58% | [-0.5538, 0.4326] | [-0.5565, 0.4351] | -8.40% | -0.18% | -0.14719 | -0.51988 | -0.14719 | -0.51922 |

Per-fold F=0.75 cells:
| fold | n | dates | hit | mean p_cal | gap | delta_gap near-far | ROI | ROI date CI |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| hist_F1_train_2023-24_test_2024-25 | 39 | 19 | 0.4872 | 0.8055 | -0.3183 | n/a | -19.18% | [-0.4078, 0.0502] |
| hist_F2_train_2023-24_2024-25_test_2025-26 | 16 | 6 | 0.3750 | 0.8503 | -0.4753 | n/a | -35.05% | [-0.6543, 0.1016] |

### F3 Design B NBA (real Kalshi ask; market mid = Kalshi mid) - pooled OOS by floor
| floor | n | dates | hit | mean p_cal | gap | delta_gap near-far | delta_gap date CI | delta_gap game CI | ROI | ROI date CI | ROI game CI | placebo ROI | placebo diff | vs mid Brier | vs mid LogLoss | vs ask Brier | vs ask LogLoss |
|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---|---|---:|---:|---:|---:|---:|---:|
| 0.50 | 4923 | 15 | 0.7792 | 0.7957 | -0.0165 | n/a | n/a | n/a | -2.92% | [-0.0489, -0.0087] | [-0.0487, -0.0115] | +84.09% | -87.02% | -0.00295 | -0.00780 | -0.00291 | -0.00758 |
| 0.60 | 4876 | 15 | 0.7818 | 0.7979 | -0.0161 | 0.0071 | [-0.0639, 0.0739] | [-0.0642, 0.0747] | -2.87% | [-0.0497, -0.0096] | [-0.0466, -0.0106] | +43.02% | -45.89% | -0.00267 | -0.00722 | -0.00264 | -0.00702 |
| 0.70 | 3950 | 15 | 0.8109 | 0.8285 | -0.0176 | 0.0124 | [-0.0226, 0.0437] | [-0.0208, 0.0463] | -2.72% | [-0.0468, -0.0077] | [-0.0472, -0.0081] | -27.81% | +25.09% | -0.00231 | -0.00675 | -0.00228 | -0.00652 |
| 0.75 | 3204 | 15 | 0.8324 | 0.8526 | -0.0202 | -0.0062 | [-0.0342, 0.0287] | [-0.0415, 0.0281] | -2.79% | [-0.0469, -0.0086] | [-0.0467, -0.0092] | +15.85% | -18.63% | -0.00170 | -0.00552 | -0.00161 | -0.00507 |
| 0.80 | 2524 | 15 | 0.8546 | 0.8734 | -0.0188 | -0.0039 | [-0.0364, 0.0226] | [-0.0332, 0.0259] | -2.29% | [-0.0464, -0.0021] | [-0.0403, -0.0057] | -20.12% | +17.83% | -0.00179 | -0.00619 | -0.00176 | -0.00589 |
| 0.85 | 1673 | 15 | 0.8781 | 0.8973 | -0.0192 | n/a | n/a | n/a | -1.95% | [-0.0400, -0.0007] | [-0.0371, -0.0016] | +4.77% | -6.71% | -0.00137 | -0.00542 | -0.00133 | -0.00495 |

Per-fold F=0.75 cells:
| fold | n | dates | hit | mean p_cal | gap | delta_gap near-far | ROI | ROI date CI |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| f3_B_fold1 | 1067 | 6 | 0.8322 | 0.8555 | -0.0233 | 0.0059 | -2.41% | [-0.0712, 0.0142] |
| f3_B_fold2 | 719 | 3 | 0.8401 | 0.8531 | -0.0131 | -0.0578 | -2.40% | [-0.0833, -0.0129] |
| f3_B_fold3 | 1418 | 6 | 0.8286 | 0.8502 | -0.0215 | 0.0106 | -3.27% | [-0.0498, -0.0040] |

### F3 by sport secondary (within-sport Platt folds)
- The required full-panel F3 coverage gate is True on the NBA panel (33,131 ticker-sides, 19 ET dates >= 15 and 23k+ legs); the per-sport flag below is only an informational 23k/15d flag for smaller sports.
| sport | raw with model p | after dedupe/spread | dates | per-sport 23k/15d flag | floor 0.75 n | hit | mean p_cal | gap | delta_gap near-far | ROI | ROI date CI |
|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---|
| NHL | 5122 | 2543 | 16 | False | 1033 | 0.8780 | 0.8555 | 0.0225 | -0.0132 | -0.40% | [-0.0338, 0.0269] |
| NCAAB | 21432 | 10164 | 19 | False | 2858 | 0.8733 | 0.8930 | -0.0197 | 0.0072 | -2.21% | [-0.0430, 0.0021] |

## 7. Alternative-floor simulation on real tickets (real posted_mult only)

- Real graded tickets with posted_mult and no void/unfinalized: 299 over 26 ET dates, 4 wins; rule-aware min stated p available on 43 tickets over 3 ET dates; all-leg min available p (p_adj/cal_use/p_cal/model_p per sport) on 169 tickets over 21 ET dates (1 wins). Recorded floor on 146 tickets.
- Buy price = 1/real posted_mult; exact ceil fee on that price; equal-weight ticket ROI and cost-weighted ROI are both shown. No synthetic product-of-asks price.
| floor filter | n | dates | wins | hit rate | mean posted mult | mean min stated p | ROI equal-weight | ROI eq date CI | ROI cost-weighted | ROI cost date CI |
|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---|
| rule_aware_all_available | 43 | 3 | 0 | 0.0000 | 632.01 | 0.7540 | -100.00% | [-1.0000, -1.0000] | -100.00% | [-1.0000, -1.0000] |
| min_avail_all_available | 169 | 21 | 1 | 0.0059 | 2280.14 | 0.7671 | -98.92% | [-1.0000, -0.9595] | -91.49% | [-1.0000, -0.7636] |
| rule_aware_min_stated_ge_0.50 | 43 | 3 | 0 | 0.0000 | 632.01 | 0.7540 | -100.00% | [-1.0000, -1.0000] | -100.00% | [-1.0000, -1.0000] |
| min_avail_ge_0.50 | 163 | 21 | 1 | 0.0061 | 2348.19 | 0.7812 | -98.88% | [-1.0000, -0.9581] | -91.42% | [-1.0000, -0.7560] |
| rule_aware_min_stated_ge_0.60 | 42 | 3 | 0 | 0.0000 | 640.06 | 0.7601 | -100.00% | [-1.0000, -1.0000] | -100.00% | [-1.0000, -1.0000] |
| min_avail_ge_0.60 | 154 | 21 | 1 | 0.0065 | 2442.93 | 0.7949 | -98.82% | [-1.0000, -0.9570] | -91.33% | [-1.0000, -0.7555] |
| rule_aware_min_stated_ge_0.65 | 42 | 3 | 0 | 0.0000 | 640.06 | 0.7601 | -100.00% | [-1.0000, -1.0000] | -100.00% | [-1.0000, -1.0000] |
| min_avail_ge_0.65 | 145 | 21 | 1 | 0.0069 | 2554.87 | 0.8050 | -98.74% | [-1.0000, -0.9521] | -91.22% | [-1.0000, -0.7543] |
| rule_aware_min_stated_ge_0.70 | 42 | 3 | 0 | 0.0000 | 640.06 | 0.7601 | -100.00% | [-1.0000, -1.0000] | -100.00% | [-1.0000, -1.0000] |
| min_avail_ge_0.70 | 135 | 21 | 1 | 0.0074 | 2613.73 | 0.8147 | -98.65% | [-1.0000, -0.9480] | -91.12% | [-1.0000, -0.7381] |
| rule_aware_min_stated_ge_0.75 | 31 | 3 | 0 | 0.0000 | 653.51 | 0.7797 | -100.00% | [-1.0000, -1.0000] | -100.00% | [-1.0000, -1.0000] |
| min_avail_ge_0.75 | 120 | 20 | 1 | 0.0083 | 2805.63 | 0.8280 | -98.48% | [-1.0000, -0.9425] | -90.94% | [-1.0000, -0.7403] |
| rule_aware_min_stated_ge_0.80 | 9 | 1 | 0 | 0.0000 | 91.38 | 0.8397 | -100.00% | [-1.0000, -1.0000] | -100.00% | [-1.0000, -1.0000] |
| min_avail_ge_0.80 | 93 | 18 | 1 | 0.0108 | 3377.93 | 0.8477 | -98.04% | [-1.0000, -0.9241] | -90.59% | [-1.0000, -0.7226] |
| rule_aware_min_stated_ge_0.85 | 6 | 1 | 0 | 0.0000 | 113.08 | 0.8509 | -100.00% | [-1.0000, -1.0000] | -100.00% | [-1.0000, -1.0000] |
| min_avail_ge_0.85 | 48 | 15 | 1 | 0.0208 | 68.85 | 0.8733 | -96.21% | [-1.0000, -0.8599] | -87.46% | [-1.0000, -0.6647] |
| rule_aware_min_stated_ge_0.90 | 0 | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| min_avail_ge_0.90 | 11 | 6 | 0 | 0.0000 | 8.50 | 0.9236 | -100.00% | [-1.0000, -1.0000] | -100.00% | [-1.0000, -1.0000] |

Fixed posted-multiple bands (hit rate vs 1/posted_mult):
| mult band | n | dates | hit rate | mean 1/posted_mult | mean min stated p |
|---|---:|---:|---:|---:|---:|
| (0.999, 10.0] | 27 | 12 | 0.0370 | 0.3128 | 0.8790 |
| (10.0, 25.0] | 8 | 5 | 0.0000 | 0.0706 | 0.8527 |
| (25.0, 50.0] | 5 | 5 | 0.0000 | 0.0282 | 0.8105 |
| (50.0, 100.0] | 28 | 11 | 0.0000 | 0.0143 | 0.7773 |
| (100.0, 250.0] | 33 | 15 | 0.0000 | 0.0072 | 0.7173 |
| (250.0, 1000.0] | 36 | 15 | 0.0000 | 0.0022 | 0.7449 |
| (1000.0, 1000000000.0] | 32 | 11 | 0.0000 | 0.0005 | 0.7119 |

## 8. Autonomous feature discovery (strict WF OOS, in BH/Holm ledger)

- Candidates invented: **10** (6 from PBP Dec-20-26 tables and 4 from multi-season player box); tests recorded: 26 rows.
- PBP source window: ['2026-12-20', '2026-12-21', '2026-12-22', '2026-12-23', '2026-12-25', '2026-12-26']; PBP box rows=1306; box parquet rows=91637 (2023-24..2026-27, strictly prior games).
- Verified source columns used: `nba_box`: season_label, date_et, gid, team, dnp, min, pts, key; `nba_player_box`: game_id, slate_date_et, team_abbrev, player_name, minutes_box, q1_minutes, usage_proxy_per_min, did_not_play; `nba_stints`: game_id, slate_date_et, player_name, duration_sec; `nba_plays`: game_id, slate_date_et, team_id, type; `nba_games`: game_id, slate_date_et, home_team_id, home_abbrev, home_score, away_team_id, away_abbrev, away_score. All tests are in the JSON `features.tests` and the global ledger. All features use only prior ET dates / prior games.
- No candidate survives BH/Holm. Largest positive dBrier is `f_pbp_q1_share_prior3` (0.000192, p_cons 0.256, n=3,701 over 4 matched dates); the remaining candidates are null or negative in both dBrier and dLogLoss.

| feature | coverage | fold | n_test | dates | dBrier | dBrier date CI | p_cons | dLogLoss | dLogLoss date CI | p_cons |
|---|---|---|---:|---:|---:|---|---:|---:|---|---:|
| f_box_pts_std10 | f3 0.941 hist 1.000 | hist|hist_F1_train_2023-24_test_2024-25 | 25166 | 162 | -0.000017 | [-0.0001, 0.0000] | 0.7166 | -0.000033 | [-0.0002, 0.0001] | 0.7376 |
| f_box_pts_std10 | f3 0.941 hist 1.000 | hist|hist_F2_train_2023-24_2024-25_test_2025-26 | 23874 | 161 | -0.000006 | [-0.0000, 0.0000] | 0.6632 | -0.000011 | [-0.0001, 0.0000] | 0.6722 |
| f_box_pts_std10 | f3 0.941 hist 1.000 | f3|f3_B_fold1 | 4512 | 6 | -0.000131 | [-0.0006, 0.0003] | 0.7791 | -0.000366 | [-0.0017, 0.0006] | 0.7576 |
| f_box_pts_std10 | f3 0.941 hist 1.000 | f3|f3_B_fold2 | 3304 | 3 | -0.000105 | [-0.0004, -0.0001] | 1.0000 | -0.000270 | [-0.0011, -0.0001] | 1.0000 |
| f_box_pts_std10 | f3 0.941 hist 1.000 | f3|f3_B_fold3 | 5322 | 5 | 0.000007 | [-0.0000, 0.0000] | 0.2539 | 0.000027 | [-0.0000, 0.0001] | 0.1974 |
| f_box_min_trend5 | f3 0.941 hist 0.981 | hist|hist_F1_train_2023-24_test_2024-25 | 25081 | 162 | -0.000018 | [-0.0001, 0.0000] | 0.8316 | -0.000042 | [-0.0001, 0.0000] | 0.8736 |
| f_box_min_trend5 | f3 0.941 hist 0.981 | hist|hist_F2_train_2023-24_2024-25_test_2025-26 | 23757 | 161 | 0.000001 | [-0.0000, 0.0000] | 0.1479 | 0.000001 | [-0.0000, 0.0000] | 0.2024 |
| f_box_min_trend5 | f3 0.941 hist 0.981 | f3|f3_B_fold1 | 4512 | 6 | 0.000021 | [-0.0001, 0.0002] | 0.4123 | 0.000110 | [-0.0002, 0.0006] | 0.2874 |
| f_box_min_trend5 | f3 0.941 hist 0.981 | f3|f3_B_fold2 | 3304 | 3 | 0.000021 | [-0.0001, 0.0001] | 0.4098 | 0.000023 | [-0.0004, 0.0002] | 0.4693 |
| f_box_min_trend5 | f3 0.941 hist 0.981 | f3|f3_B_fold3 | 5322 | 5 | 0.000047 | [-0.0000, 0.0001] | 0.2719 | 0.000177 | [-0.0001, 0.0005] | 0.2299 |
| f_box_team_opp_pts_allowed5 | f3 0.941 hist 1.000 | hist|hist_F1_train_2023-24_test_2024-25 | 25166 | 162 | -0.000032 | [-0.0001, 0.0000] | 0.8056 | -0.000064 | [-0.0002, 0.0001] | 0.8126 |
| f_box_team_opp_pts_allowed5 | f3 0.941 hist 1.000 | hist|hist_F2_train_2023-24_2024-25_test_2025-26 | 23874 | 161 | 0.000013 | [-0.0000, 0.0001] | 0.3253 | 0.000023 | [-0.0001, 0.0001] | 0.3313 |
| f_box_team_opp_pts_allowed5 | f3 0.941 hist 1.000 | f3|f3_B_fold1 | 4512 | 6 | -0.000125 | [-0.0002, -0.0000] | 0.9895 | -0.000351 | [-0.0005, -0.0001] | 0.9835 |
| f_box_team_opp_pts_allowed5 | f3 0.941 hist 1.000 | f3|f3_B_fold2 | 3304 | 3 | -0.000093 | [-0.0003, -0.0000] | 1.0000 | -0.000301 | [-0.0011, -0.0001] | 1.0000 |
| f_box_team_opp_pts_allowed5 | f3 0.941 hist 1.000 | f3|f3_B_fold3 | 5322 | 5 | -0.000024 | [-0.0001, 0.0000] | 0.8971 | -0.000084 | [-0.0002, 0.0000] | 0.9240 |
| f_box_rest_days | f3 0.941 hist 1.000 | hist|hist_F1_train_2023-24_test_2024-25 | 25166 | 162 | -0.000051 | [-0.0002, 0.0000] | 0.8501 | -0.000106 | [-0.0003, 0.0001] | 0.8386 |
| f_box_rest_days | f3 0.941 hist 1.000 | hist|hist_F2_train_2023-24_2024-25_test_2025-26 | 23874 | 161 | -0.000000 | [-0.0000, 0.0000] | 0.6847 | -0.000001 | [-0.0000, 0.0000] | 0.8196 |
| f_box_rest_days | f3 0.941 hist 1.000 | f3|f3_B_fold1 | 4512 | 6 | -0.000083 | [-0.0004, 0.0008] | 0.6517 | -0.000081 | [-0.0010, 0.0022] | 0.5937 |
| f_box_rest_days | f3 0.941 hist 1.000 | f3|f3_B_fold2 | 3304 | 3 | -0.000157 | [-0.0002, -0.0001] | 1.0000 | -0.000488 | [-0.0009, -0.0002] | 1.0000 |
| f_box_rest_days | f3 0.941 hist 1.000 | f3|f3_B_fold3 | 5322 | 5 | 0.000086 | [-0.0000, 0.0004] | 0.3548 | 0.000254 | [-0.0001, 0.0011] | 0.3633 |
| f_pbp_q1_share_prior3 | f3 0.270 | f3_pbp|pooled_dates | 3701 | 4 | 0.000192 | [-0.0001, 0.0004] | 0.2564 | 0.000109 | [-0.0016, 0.0011] | 0.4433 |
| f_pbp_usage_trend_prior3 | f3 0.041 | f3_pbp|pooled_dates | 442 | 1 | -0.009518 | [-0.0095, -0.0095] | 1.0000 | -0.025119 | [-0.0251, -0.0251] | 1.0000 |
| f_pbp_stint_cv_prior3 | f3 0.147 | f3_pbp|pooled_dates | 1573 | 2 | -0.000285 | [-0.0007, -0.0000] | 1.0000 | -0.000835 | [-0.0020, -0.0000] | 1.0000 |
| f_pbp_team_pace_prior3 | f3 0.273 | f3_pbp|pooled_dates | 3727 | 4 | -0.003339 | [-0.0063, 0.0003] | 0.9980 | -0.010532 | [-0.0200, 0.0013] | 0.9990 |
| f_pbp_team_blowout_prior3 | f3 0.273 | f3_pbp|pooled_dates | 3727 | 4 | -0.000824 | [-0.0014, -0.0001] | 1.0000 | -0.003635 | [-0.0062, -0.0004] | 1.0000 |
| f_pbp_team_opp_pts_prior3 | f3 0.273 | f3_pbp|pooled_dates | 3727 | 4 | -0.001327 | [-0.0027, 0.0011] | 0.9645 | -0.004280 | [-0.0090, 0.0045] | 0.9770 |

## 9. Multiplicity, gate components and next branches

- Global ledger: 668 tests; BH<=0.05: 0; Holm<=0.05: 0; EDGE cells passing gate: 0.
- Gate check components: ROI>0 with both clustered CI lower bounds>0 (checked across all floor cells and ticket sim); BH and Holm q<=0.05; n>=50 over >=15 ET dates; fold direction consistency; model beats market mid and ask on Brier/log-loss; price-matched placebo.
1. Collect 15+ ET dates of real leg_floor_rule legs with stamped p_adj/cal_use and settled outcomes to power the real-ticket audit (current sample is 3 ET dates).
2. Test a policy-level change on real posted_mult tickets: floor raised only for near-floor legs in the model-gated NBA/NHL family, with a pre-registered ticket-level RFQ quote panel (not product-of-asks) and maker adverse-selection simulation before any ROI claim.

## 10. Data limits

- Real admitted floor-rule sample is only 3 ET dates (Dec 3, 4, 8) / 47 tickets from Blaine's own selected tickets; it is conditional, not random, and underpowered for the >=15-date gate.
- F3 B1_market_close is unavailable in the local quote-time-log panel; Kalshi mid is used, so full EDGE gate cannot be certified on F3 alone.
- PBP play-by-play tables cover Dec 20-26, 2026 only (6 ET dates, 51 games); PBP feature tests use within-window expanding-date WF pooled over matched test dates and are low-powered.
- Historical OOS Platt calibration maps the raw overconfident model into the 0.35-0.65 range; floor 0.75+ cells are sparse (55 legs over 25 ET dates), unlike the live family-shrunk p_adj. Historical floor cells are directional only.
- F3 admitted floor cells show a small OOS calibration gap (about -1.6 to -2.0pp, clustered CIs excluding zero) but it is flat across distance from the floor (delta_gap CI includes zero, mixed fold signs) and p_cal does not beat Kalshi mid on Brier/log-loss. This is not a replicated near-floor mechanism and does not pass the deployable-fix gate.
- F3 folds train on only 4-15 dates, so the Platt calibration is noisy; the live builder p_adj is a family-shrunk recalibration not fully reproduced here.
- Real leg_grades do not carry game_id; game clustering uses the ticker event segment as a proxy.
- Same-game products of single-leg asks are diagnostic only and are never treated as executable combo ROI.
