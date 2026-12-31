# FBQ-984: Selection-regret objective: train leg take/skip on fee-adjusted EV at the real ask vs floor and market-only rules

Generated: 2026-12-31T03:03:46.269945+00:00. Research only; no bets, no trading APIs, no live changes, no SQLite writes, no maker-ROI claim, no synthetic-ask ROI claim.

## Verdict and strongest counterargument

- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False). Confidence: moderate-high for NO EDGE on the pre-registered real selected-leg test; moderate for F3 and historical transfer given the panel limitations below.
- **Strongest counterargument first:** the recorded legs were already chosen by the builder and sit at high asks (pool n=6028, 34 ET dates, mean ask=0.8682, hit=0.8625). The all-selected fee-adjusted ROI is -2.0122%; the market ask is already at or above the realized hit rate, so a take/skip classifier must overcome exact taker fees and the builder's selection bias before any residual signal matters. The model can look helpful in one Dec-2026 sub-slice while still failing the full pre-registered gate.
- Primary contrast EV_FT vs FLOOR_80 on realized fee-adjusted net profit per leg: mean-profit delta +0.0133, ET-date CI [-0.0130, +0.0345], game CI [-0.0091, +0.0347], p=0.2837; ROI contrast +1.3937% (p=0.3556). The point estimate favors EV_FT slightly, but both rules have negative fee-adjusted ROI and every clustered CI includes zero.
- Real primary EV_FT selects 1043 legs on 31 ET dates with ROI -0.5564% (date CI [-3.6145%, +2.2309%]; game CI [-3.8596%, +2.3315%]); FLOOR_80 selects 4783 legs on 33 dates with ROI -1.9501%. Gate failures: roi_positive, ci_roi_date_lo_positive, ci_roi_game_lo_positive, bh_q_le_0.05, holm_le_0.05. Unavailable/not-applicable checks: beats_mid_brier, beats_mid_logloss, consistent_fold_direction.
- F3 Dec-2026 Design B check (n=28212, 16 dates): EV_F3 ROI -13.7000% (date CI [-16.5605%, -10.6035%]), FLOOR_80 ROI -2.2574%, ALL ROI -4.4847%. EV_F3 is worse than Kalshi mid on Brier by +0.0305 and on log-loss by +0.0847. F3 gate failures: roi_positive, ci_roi_date_lo_positive, ci_roi_game_lo_positive, placebo_roi_diff_positive, bh_q_le_0.05, holm_le_0.05, beats_mid_brier, beats_mid_logloss. Unavailable/not-applicable checks: beats_b1_close_brier, beats_b1_close_logloss, consistent_fold_direction.
- Historical folds H1/H2: EV_RICH ROI -12.0238% / -11.6241% vs FLOOR_80 ROI -7.8305% / -7.4275%; both mean-profit contrasts are negative, so direction is not consistent with an edge.
- Multiple testing: global ledger has 151 cells; BH q<=0.05 on 67 cells, Holm <=0.05 on 0 cells. The primary EV_FT-vs-FLOOR_80 contrast has BH q and Holm far above 0.05; no feature-discovery candidate survives Holm. The small calibration improvement of EV_FT over the recorded model does not replicate against the ask or Kalshi mid, so no DEPLOYABLE_FIX is claimed.

## Data, coverage and guardrails

- **Real selected-leg panel:** `data/real_kalshi_combos.jsonl` leg_grades deduped unique ticker-side legs; 8907 graded legs with valid real side_ask over 49 ET dates (2026-10-21..2026-12-30); with recorded model probability 6028; excluded 2026-11-28/29; DNP/void excluded; sports {'nba': 5740, 'nhl': 1315, 'cbb': 1038, 'nfl': 754, 'cfb': 60}.
- **Primary real pool:** n=6028, dates=34, games=1614, hit=0.8625, mean ask=0.8682; recorded model probability is `model_prob` from the export/recorded field; `p_cal_ask_fallback` (correlation ~0.9996 with ask) was NOT used as a model probability. Closing_market_price available on 4725 real rows; used only on the matched closing subset.
- **F3 Dec-2026 panel:** `fbq945_work/f3_dec2026_legs.parquet` filtered ask in (0,1), model_p present, spread <= 0.05: 35145 rows / 20 dates / 17885 tickers; Design B OOS n=28212, 16 dates, 14346 tickers (2026-12-07..2026-12-27); sports {'NBA': 20217, 'NCAAB': 11150, 'NHL': 3778}; coverage gate 15+ dates/23k+ legs = True. translated_main_fair used=0.
- **Historical NBA panel (consensus_main, real-vig):** 143106 rows, seasons ['2023-24', '2024-25', '2025-26'], 467 ET dates, 1272 games; ask != fair; |ask-fair| <= 0.05; model_p = norm.cdf(f_z) for YES / 1-norm.cdf(f_z) for NO; translated_main_fair used=0. **NCAAB (book_game_contract real-vig proxy):** 67913 rows, seasons ['2024-25', '2025-26'], 298 ET dates; translated_main_fair used=0.
- **PBP coverage:** local `research/feature_mart/pbp/` NBA data covers only 2026-12-20..2026-12-26 (6 dates); matched 1748 real NBA legs on ['2026-12-21', '2026-12-22', '2026-12-23', '2026-12-25', '2026-12-26'] and 4992 F3 rows on ['2026-12-21', '2026-12-22', '2026-12-23', '2026-12-25', '2026-12-26']; strict date-expanding OOS tests have 4 usable dates each. **Odds microstructure coverage:** prop_lines real-vig candidates matched all 143106 historical NBA rows.
- **Guardrails:** exact taker fee = ceil(0.07*p*(1-p)*100)/100; ET slate dates only (never UTC `[:10]` boxing); no `translated_main_fair` rows used for ROI/EDGE; no DNP/void; no SQLite opened; no live daemons/recorders/:8787/forever2.sh/fb_* touched; no maker-ROI claim; no synthetic-ask ROI claim; spread <= 0.05 enforced where spread exists (F3/historical); spread is not recorded on selected real legs (reported limitation).

## Method

- **Pre-registered primary model EV_FT:** L2 logistic hit-probability model pretrained on multi-season real-vig panels (NBA consensus_main 2023-24..2025-26 and NCAAB book_game_contract 2024-25..2025-26; n_pool=211019 = 143106 NBA + 67913 NCAAB), common features = logit ask, logit recorded model prob, gap, fee, side, market-type and sport dummies. Fine-tuned expanding on all strictly earlier real-leg ET dates (minimum 120 prior model-available rows), with the frozen pretrained model as the L2 prior. Take if `p_hat - (side_ask + exact fee) > 0`.
- **Comparators:** FLOOR_80 = recorded model probability >= 0.80 (current floor rule); MARKET_ONLY = market probability (historical fair, F3 Kalshi mid) minus fee-adjusted ask > 0; variants EV_FROZEN, EV_REGRET (profit-weighted), EV_TUNED (tuned tau on earlier dates), EV_INV (fade negative-EV selections), ALL; diagnostics on Dec-2026 only, closing-price subset, and full 8,907-leg pool.
- **Fixed split:** historical H1 train 2023-24 -> test 2024-25; H2 train 2023-24+2024-25 -> test 2025-26; transfer T_2026-27 = frozen historical pretrain + real expanding WF. F3 secondary uses canonical FBQ-911 Design B folds: train 12-03..06 -> test 12-07..13; train 12-03..13 -> test 12-14..19; train 12-03..19 -> test 12-21..27. 2026-11-28/29 is never used for fitting.
- **Inference:** 1,000 resamples for clustered bootstrap CIs (ET-date and game), 400 for feature-discovery cells; paired contrasts use the same cluster draw; price+date-matched placebo from the unselected pool for every main selection cell; global Benjamini-Hochberg and Holm correction across all 151 ledger cells.

### Pre-registered gate

| gate check | real primary (EV_FT vs FLOOR_80) | F3 secondary (EV_F3 vs FLOOR_80) |
|---|---:|---:|
| roi_positive | False | False |
| ci_roi_date_lo_positive | False | False |
| ci_roi_game_lo_positive | False | False |
| n_selected_ge_50 | True | True |
| dates_selected_ge_15 | True | True |
| placebo_roi_diff_positive | True | False |
| bh_q_le_0.05 | False | False |
| holm_le_0.05 | False | False |
| beats_mid_brier | NA | False |
| beats_mid_logloss | NA | False |
| beats_b1_close_brier | True | NA |
| beats_b1_close_logloss | True | NA |
| consistent_fold_direction | NA | NA |

EDGE requires every applicable gate check true. `NA` means the benchmark/check is unavailable or not applicable on that panel (full B1_market_close real-vig multi-book close is not archived for the real selected-leg panel; Kalshi mid is available only on F3; historical full-season folds show negative EV_RICH-vs-FLOOR_80 mean-profit contrasts in both H1 and H2). The real gate is already failed on ROI sign, both clustered ROI CI lower bounds, and BH/Holm; the F3 gate is failed on ROI, CI, placebo, BH/Holm, and mid-calibration checks.

## Primary results: real 2026-27 selected Kalshi legs

### Real selection rules (fee-adjusted, real side_ask)

| rule | n selected | dates | games | hit | mean ask | ROI | ROI CI (date) | ROI CI (game) | p (date) | mean profit/leg | placebo ROI | diff vs placebo |
|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|
| EV_FT | 1043 | 31 | 585 | 0.7728 | 0.7635 | -0.5564% | [-3.6145%, +2.2309%] | [-3.8596%, +2.3315%] | 0.6474 | -0.0043 | -2.3278% | +0.0177 (p=0.4136) |
| EV_FROZEN | 21 | 5 | 10 | 0.2381 | 0.2695 | -17.4917% | [-100.0000%, +35.5014%] | [-100.0000%, +25.8582%] | 0.5854 | -0.0505 | -6.9057% | -0.1059 (p=0.7093) |
| EV_REGRET | 45 | 8 | 27 | 0.3778 | 0.3956 | -8.9936% | [-52.4133%, +21.4126%] | [-36.9458%, +18.2245%] | 0.5554 | -0.0373 | -2.4968% | -0.0650 (p=0.6893) |
| EV_TUNED | 113 | 14 | 73 | 0.5133 | 0.5044 | -2.0932% | [-23.8544%, +10.8946%] | [-17.3713%, +12.9870%] | 0.7453 | -0.0110 | -3.7944% | +0.0170 (p=0.7532) |
| EV_INV | 4985 | 33 | 1500 | 0.8812 | 0.8901 | -2.2746% | [-3.4675%, -1.1018%] | [-3.2938%, -1.1941%] | 0.0020 | -0.0205 | -2.9133% | +0.0064 (p=0.7792) |
| FLOOR_80 | 4783 | 33 | 1383 | 0.8842 | 0.8908 | -1.9501% | [-3.0417%, -0.7869%] | [-3.0538%, -0.8811%] | 0.0020 | -0.0176 | -5.8484% | +0.0390 (p=0.2298) |
| FLOOR_70 | 5793 | 33 | 1553 | 0.8726 | 0.8797 | -2.1138% | [-3.0802%, -1.0735%] | [-3.2260%, -1.0821%] | 0.0020 | -0.0188 | -2.9011% | +0.0079 (p=0.7972) |
| FLOOR_75 | 5584 | 33 | 1519 | 0.8782 | 0.8854 | -2.0708% | [-3.0728%, -1.0920%] | [-3.1569%, -1.0168%] | 0.0020 | -0.0186 | -5.6709% | +0.0360 (p=0.1998) |
| FLOOR_85 | 3573 | 33 | 1143 | 0.8950 | 0.9029 | -1.9968% | [-3.2430%, -0.7996%] | [-3.2178%, -0.8193%] | 0.0060 | -0.0182 | -1.5517% | -0.0045 (p=0.7293) |
| FLOOR_90 | 1790 | 31 | 790 | 0.9101 | 0.9252 | -2.7015% | [-4.0615%, -1.3521%] | [-4.2698%, -1.0050%] | 0.0020 | -0.0253 | -1.4328% | -0.0127 (p=0.3536) |
| ALL | 6028 | 34 | 1614 | 0.8625 | 0.8682 | -2.0122% | [-3.0025%, -0.9883%] | [-3.1635%, -0.9355%] | 0.0020 | -0.0177 | NA | NA (p=1.0000) |
| MARKET_CLOSE_DIAG | 259 | 23 | 175 | 0.8571 | 0.8590 | -1.5870% | [-8.3927%, +3.2389%] | [-6.2451%, +3.1672%] | 0.5035 | -0.0138 | -1.8916% | +0.0030 (p=0.9411) |

### Real paired contrasts (selected legs minus baseline)

| contrast | n_a | n_b | estimate | date CI | game CI | p (date) | BH q | Holm |
|---|---:|---:|---:|---|---|---:|---:|---:|
| EV_FT_vs_FLOOR_80_mean_profit | 1043 | 4783 | +0.0133 | [-0.0130, +0.0345] | [-0.0091, +0.0347] | 0.2837 | 0.4558 | 1.0000 |
| EV_FT_vs_FLOOR_80_roi | 1043 | 4783 | +1.3937% | [-1.9115%, +4.1698%] | [-1.4263%, +4.0692%] | 0.3556 | 0.5370 | 1.0000 |
| EV_FROZEN_vs_FLOOR_80_mean_profit | 21 | 4783 | -0.0329 | [-0.3902, +0.1218] | [-0.3336, +0.0893] | 0.6873 | 0.8370 | 1.0000 |
| EV_REGRET_vs_FLOOR_80_mean_profit | 45 | 4783 | -0.0197 | [-0.2258, +0.0970] | [-0.1556, +0.0827] | 0.7173 | 0.8528 | 1.0000 |
| EV_TUNED_vs_FLOOR_80_mean_profit | 113 | 4783 | +0.0066 | [-0.1002, +0.0659] | [-0.0770, +0.0832] | 0.8871 | 0.9680 | 1.0000 |
| EV_INV_vs_FLOOR_80_mean_profit | 4985 | 4783 | -0.0029 | [-0.0093, +0.0041] | [-0.0081, +0.0026] | 0.3856 | 0.5653 | 1.0000 |
| EV_FT_vs_EV_FROZEN_mean_profit | 1043 | 21 | +0.0462 | [-0.1063, +0.4054] | [-0.0740, +0.3492] | 0.6134 | 0.7784 | 1.0000 |
| EV_FT_vs_ALL_mean_profit | 1043 | 6028 | +0.0134 | [-0.0127, +0.0340] | [-0.0064, +0.0325] | 0.2717 | 0.4460 | 1.0000 |

### Real calibration

| model | mean p | Brier | logloss |
|---|---:|---:|---:|
| EV_FT | 0.8527 | 0.1135 | 0.3804 |
| EV_FROZEN | 0.6405 | 0.1625 | 0.5125 |
| EV_REGRET | 0.7520 | 0.1244 | 0.4182 |
| recorded_model | 0.8519 | 0.1151 | 0.3906 |
| ask_implied | 0.8682 | 0.1112 | 0.3727 |
| hit rate | 0.8625 |  |  |

| calibration delta (model minus baseline) | estimate | ET-date/game CI | p | BH q | Holm |
|---|---:|---|---:|---:|---:|
| EV_FT_vs_recorded_model_brier | -0.00164 | [-0.00310, -0.00020] | 0.0240 | 0.0532 | 1.0000 |
| EV_FT_vs_recorded_model_logloss | -0.01021 | [-0.01681, -0.00411] | 0.0020 | 0.0063 | 0.3017 |
| EV_FT_vs_ask_implied_brier | +0.00229 | [+0.00132, +0.00332] | 0.0020 | 0.0063 | 0.3017 |
| EV_FT_vs_ask_implied_logloss | +0.00769 | [+0.00443, +0.01100] | 0.0020 | 0.0063 | 0.3017 |

Calibration interpretation: EV_FT is slightly better calibrated than the recorded model (Brier -0.00164, p=0.024; log-loss -0.01021, p=0.002) but is worse than the ask-implied probability (Brier +0.00229, p=0.002; log-loss +0.00769, p=0.002). On the closing-price subset it is only numerically better than the closing-market proxy (Brier -0.00093, p=0.278; log-loss -0.00042, p=0.891). This is not a replicated calibration improvement over the trading price.

### Closing-price subset diagnostic (n=3865; Kalshi close proxy, not full B1_market_close)

| model | mean p | Brier | logloss |
|---|---:|---:|---:|
| EV_FT | 0.8521 | 0.1096 | 0.3702 |
| closing_market_price | 0.8513 | 0.1105 | 0.3706 |
| recorded_model | 0.8453 | 0.1126 | 0.3847 |
| hit rate | 0.8665 |  |  |

| closing delta | estimate | CI | p |
|---|---:|---|---:|
| EV_FT_vs_closing_brier | -0.00093 | [-0.00265, +0.00073] | 0.2777 |
| EV_FT_vs_closing_logloss | -0.00042 | [-0.00537, +0.00407] | 0.8911 |

### Dec-2026 consistency slice (n=4576, 20 ET dates)

| rule | n selected | dates | hit | mean ask | ROI | ROI CI (date) | ROI CI (game) | p (date) |
|---|---:|---:|---:|---:|---:|---|---|---:|
| EV_FT | 818 | 20 | 0.7922 | 0.7773 | +0.1731% | [-2.3468%, +2.4627%] | [-3.3447%, +3.2841%] | 0.8851 |
| FLOOR_80 | 3984 | 20 | 0.8876 | 0.8945 | -1.9567% | [-3.2288%, -0.7321%] | [-3.2098%, -0.7742%] | 0.0020 |
| EV_TUNED | 75 | 9 | 0.5867 | 0.5687 | -0.3398% | [-26.0175%, +13.8107%] | [-19.0223%, +15.9718%] | 0.9850 |

### Full-pool variant (all 8907 graded real legs, model_prob imputed with ask where missing)

- n selected=1503, dates=47, ROI=-2.7082% (date CI [-5.5244%, -0.1004%]), p=0.0460.

## Historical NBA multi-season walk-forward (H1/H2)

| fold | train seasons | test n | test dates | test games | EV_RICH n | EV_RICH ROI | EV_COMMON ROI | FLOOR_80 ROI | ALL ROI | EV_RICH vs FLOOR_80 mean-profit | date CI | p |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|
| H1_2024-25 | 2023-24 | 50127 | 162 | 439 | 3263 | -12.0238% | -11.9864% | -7.8305% | -9.7882% | -0.0033 | [-0.0380, +0.0272] | 0.7972 |
| H2_2025-26 | 2023-24, 2024-25 | 47473 | 161 | 435 | 3031 | -11.6241% | -12.9378% | -7.4275% | -9.7892% | -0.0049 | [-0.0471, +0.0386] | 0.8831 |

### Historical calibration deltas (EV_RICH minus baseline)

| fold | contrast | estimate | CI (game) | p | BH q | Holm |
|---|---|---:|---|---:|---:|---:|
| H1_2024-25 | EV_RICH_vs_market_fair_brier | +0.00130 | [+0.00096, +0.00165] | 0.0020 | 0.0063 | 0.3017 |
| H1_2024-25 | EV_RICH_vs_market_fair_logloss | +0.00272 | [+0.00201, +0.00344] | 0.0020 | 0.0063 | 0.3017 |
| H1_2024-25 | EV_RICH_vs_recorded_model_brier | -0.01474 | [-0.01662, -0.01288] | 0.0020 | 0.0063 | 0.3017 |
| H1_2024-25 | EV_RICH_vs_recorded_model_logloss | -0.03806 | [-0.04352, -0.03312] | 0.0020 | 0.0063 | 0.3017 |
| H1_2024-25 | EV_RICH_vs_ask_implied_brier | +0.00019 | [-0.00020, +0.00057] | 0.3696 | 0.5472 | 1.0000 |
| H1_2024-25 | EV_RICH_vs_ask_implied_logloss | +0.00045 | [-0.00037, +0.00124] | 0.2937 | 0.4668 | 1.0000 |
| H2_2025-26 | EV_RICH_vs_market_fair_brier | +0.00114 | [+0.00075, +0.00151] | 0.0020 | 0.0063 | 0.3017 |
| H2_2025-26 | EV_RICH_vs_market_fair_logloss | +0.00234 | [+0.00154, +0.00309] | 0.0020 | 0.0063 | 0.3017 |
| H2_2025-26 | EV_RICH_vs_recorded_model_brier | -0.01389 | [-0.01585, -0.01197] | 0.0020 | 0.0063 | 0.3017 |
| H2_2025-26 | EV_RICH_vs_recorded_model_logloss | -0.03518 | [-0.04148, -0.02958] | 0.0020 | 0.0063 | 0.3017 |
| H2_2025-26 | EV_RICH_vs_ask_implied_brier | -0.00000 | [-0.00043, +0.00042] | 0.9950 | 1.0000 | 1.0000 |
| H2_2025-26 | EV_RICH_vs_ask_implied_logloss | +0.00001 | [-0.00089, +0.00088] | 0.9850 | 1.0000 | 1.0000 |

Pooled H1+H2 OOS calibration: n=97600, dates=323, hit=0.4990.

| model | mean p | Brier | logloss |
|---|---:|---:|---:|
| EV_COMMON | 0.4992 | 0.2470 | 0.6872 |
| EV_RICH | 0.4992 | 0.2465 | 0.6862 |
| recorded_model | 0.4991 | 0.2609 | 0.7229 |
| market_fair | 0.4991 | 0.2453 | 0.6837 |
| ask_implied | 0.5331 | 0.2464 | 0.6860 |

Historical interpretation: EV_RICH beats the recorded model on calibration but does NOT beat the real-vig market fair/ask; selection ROI is negative in both full-season folds and EV_RICH vs FLOOR_80 mean-profit point estimates are negative in both folds. MARKET_ONLY selected 0 rows in historical data because real-vig fair minus fee-adjusted ask is never positive (the exact fee consumes the available edge).

## F3 Dec-2026 Design B secondary execution check

| fold | train dates | test dates | train n | test n | test dates | test tickers | tau | EV_F3 Brier | Kalshi mid Brier | recorded model Brier |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| f3_fold1 | 2026-12-03..2026-12-06 | 2026-12-07..2026-12-13 | 6933 | 11724 | 7 | 5999 | 0.100 | 0.1668 | 0.1395 | 0.1483 |
| f3_fold2 | 2026-12-03..2026-12-13 | 2026-12-14..2026-12-19 | 18657 | 6764 | 3 | 3425 | 0.095 | 0.1670 | 0.1340 | 0.1401 |
| f3_fold3 | 2026-12-03..2026-12-19 | 2026-12-21..2026-12-27 | 25421 | 9724 | 6 | 4922 | 0.100 | 0.1668 | 0.1345 | 0.1385 |

### F3 selection rules

| rule | n selected | dates | hit | mean ask | ROI | ROI CI (date) | ROI CI (game) | p (date) | mean profit/leg | placebo ROI | diff vs placebo |
|---|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|
| EV_F3 | 13923 | 16 | 0.1704 | 0.1828 | -13.7000% | [-16.5605%, -10.6035%] | [-17.4848%, -9.8799%] | 0.0020 | -0.0271 | -2.4719% | -0.1123 (p=0.0020) |
| EV_F3_TUNED | 11221 | 16 | 0.1376 | 0.1489 | -15.2231% | [-18.5156%, -11.4673%] | [-19.8513%, -10.4257%] | 0.0020 | -0.0247 | -1.4104% | -0.1381 (p=0.0020) |
| EV_F3_COMMON | 13928 | 16 | 0.1703 | 0.1829 | -13.8012% | [-16.5764%, -10.7888%] | [-17.6383%, -9.9556%] | 0.0020 | -0.0273 | -2.3617% | -0.1144 (p=0.0020) |
| EV_INV | 14289 | 16 | 0.8138 | 0.8190 | -2.3569% | [-3.0664%, -1.6671%] | [-3.2672%, -1.3650%] | 0.0020 | -0.0196 | -13.0036% | +0.1065 (p=0.0020) |
| FLOOR_80 | 8489 | 16 | 0.8689 | 0.8771 | -2.2574% | [-3.1998%, -1.3039%] | [-3.3790%, -1.2143%] | 0.0020 | -0.0201 | -3.4345% | +0.0118 (p=0.2777) |
| FLOOR_75 | 10640 | 16 | 0.8478 | 0.8565 | -2.4720% | [-3.4723%, -1.5305%] | [-3.6122%, -1.3662%] | 0.0020 | -0.0215 | -5.1121% | +0.0264 (p=0.0619) |
| FLOOR_85 | 6073 | 16 | 0.8862 | 0.8963 | -2.3293% | [-3.5762%, -1.1638%] | [-3.4769%, -1.2239%] | 0.0020 | -0.0211 | -3.7497% | +0.0142 (p=0.1918) |
| MARKET_ONLY | 0 | 0 | NA | NA | NA | NA | NA | 1.0000 | NA | NA | NA (p=1.0000) |
| ALL | 28212 | 16 | 0.4963 | 0.5050 | -4.4847% | [-4.6008%, -4.3638%] | [-4.5813%, -4.3919%] | 0.0020 | -0.0233 | NA | NA (p=1.0000) |

### F3 paired contrasts

| contrast | n_a | n_b | estimate | date CI | game CI | p (date) | BH q | Holm |
|---|---:|---:|---:|---|---|---:|---:|---:|
| EV_F3_vs_FLOOR_80_mean_profit | 13923 | 8489 | -0.0070 | [-0.0192, +0.0062] | [-0.0215, +0.0102] | 0.3137 | 0.4883 | 1.0000 |
| EV_F3_vs_FLOOR_80_roi | 13923 | 8489 | -11.4426% | [-14.7138%, -7.5693%] | [-15.5721%, -6.5457%] | 0.0020 | 0.0063 | 0.3017 |
| EV_F3_TUNED_vs_FLOOR_80_mean_profit | 11221 | 8489 | -0.0046 | [-0.0160, +0.0090] | [-0.0193, +0.0123] | 0.4775 | 0.6739 | 1.0000 |
| EV_F3_COMMON_vs_FLOOR_80_mean_profit | 13928 | 8489 | -0.0072 | [-0.0193, +0.0058] | [-0.0217, +0.0100] | 0.2977 | 0.4683 | 1.0000 |
| EV_F3_vs_EV_INV_mean_profit | 13923 | 14289 | -0.0074 | [-0.0174, +0.0054] | [-0.0206, +0.0081] | 0.2697 | 0.4460 | 1.0000 |
| EV_F3_vs_ALL_mean_profit | 13923 | 28212 | -0.0038 | [-0.0088, +0.0027] | [-0.0104, +0.0041] | 0.2697 | 0.4460 | 1.0000 |

### F3 calibration

| model | mean p | Brier | logloss |
|---|---:|---:|---:|
| EV_F3 | 0.4956 | 0.1669 | 0.5193 |
| EV_F3_COMMON | 0.4950 | 0.1752 | 0.5385 |
| Kalshi_mid | 0.4969 | 0.1364 | 0.4349 |
| recorded_model | 0.4966 | 0.1430 | 0.4566 |
| ask_implied | 0.5050 | 0.1364 | 0.4351 |
| hit rate | 0.4963 |  |  |

| calibration delta (EV_F3 minus baseline) | estimate | CI (game) | p | BH q | Holm |
|---|---:|---|---:|---:|---:|
| EV_F3_vs_Kalshi_mid_brier | +0.03054 | [+0.02826, +0.03306] | 0.0050 | 0.0130 | 0.5137 |
| EV_F3_vs_Kalshi_mid_logloss | +0.08468 | [+0.07786, +0.09230] | 0.0050 | 0.0130 | 0.5137 |
| EV_F3_vs_recorded_model_brier | +0.02390 | [+0.01998, +0.02732] | 0.0050 | 0.0130 | 0.5137 |
| EV_F3_vs_recorded_model_logloss | +0.06277 | [+0.05014, +0.07372] | 0.0050 | 0.0130 | 0.5137 |
| EV_F3_vs_ask_implied_brier | +0.03045 | [+0.02805, +0.03296] | 0.0050 | 0.0130 | 0.5137 |
| EV_F3_vs_ask_implied_logloss | +0.08425 | [+0.07697, +0.09187] | 0.0050 | 0.0130 | 0.5137 |

### F3 per-fold ROI consistency

| fold | rule | n | ROI | mean profit/leg | p (date) |
|---|---|---:|---:|---:|---:|
| f3_fold1 | EV_F3 | 5792 | -11.7056% | -0.0229 | 0.0050 |
| f3_fold1 | FLOOR_80 | 3632 | -3.1080% | -0.0276 | 0.0050 |
| f3_fold1 | ALL | 11724 | -4.5842% | -0.0237 | 0.0050 |
| f3_fold2 | EV_F3 | 3344 | -14.9381% | -0.0295 | 0.0050 |
| f3_fold2 | FLOOR_80 | 1980 | -1.5627% | -0.0139 | 0.0050 |
| f3_fold2 | ALL | 6764 | -4.3367% | -0.0226 | 0.0050 |
| f3_fold3 | EV_F3 | 4787 | -15.2143% | -0.0304 | 0.0050 |
| f3_fold3 | FLOOR_80 | 2877 | -1.6666% | -0.0148 | 0.0050 |
| f3_fold3 | ALL | 9724 | -4.4686% | -0.0233 | 0.0050 |

F3 interpretation: the full F3 model is materially worse than Kalshi mid and recorded model on Brier/log-loss and selects low-hit legs with deeply negative ROI in every fold. MARKET_ONLY (`mid - fee-adjusted ask > 0`) selects 0 of 28,212 OOS rows because exact fees exceed the available half-spread. EV_F3's ROI contrast vs FLOOR_80 is negative and significant on the ROI metric, so the secondary execution check also fails.

## Mandatory autonomous feature discovery

All ten preregistered candidates (six PBP + four odds microstructure) plus both PBP panels were WF-tested out of sample and entered in the global BH/Holm ledger. PBP real/F3 tests use only 4 usable date-expanding test dates because local PBP covers only Dec 20-26 and the earliest date has no prior training rows.

| candidate | panel | n | dates | dBrier | p_brier | dLogloss | p_logloss | dROI | p_roi | best BH q | best Holm |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| odds_fair_dispersion | hist_nba_consensus_main | 97600 | 323 | -0.00000 | 0.1197 | -0.00000 | 0.1097 | -0.00043 | 0.5686 | 0.2209 | 1.0000 |
| odds_fair_move | hist_nba_consensus_main | 97600 | 323 | +0.00000 | 0.4140 | +0.00000 | 0.4090 | +0.00000 | 1.0000 | 0.5938 | 1.0000 |
| odds_vig_late_minus_mean | hist_nba_consensus_main | 97600 | 323 | -0.00000 | 0.2095 | -0.00000 | 0.1945 | +0.00000 | 1.0000 | 0.3490 | 1.0000 |
| odds_books_all | hist_nba_consensus_main | 97600 | 323 | -0.00000 | 0.0050 | -0.00000 | 0.0100 | -0.00072 | 0.3691 | 0.0130 | 0.5137 |
| pbp_q4_starter_share_prior | f3_nba_matched | 3411 | 4 | +0.00000 | 0.0100 | +0.00000 | 0.0599 | +0.00000 | 1.0000 | 0.0232 | 0.8978 |
| pbp_q4_starter_share_prior | real_nba_matched | 1290 | 4 | +0.00010 | 0.1047 | +0.00051 | 0.0848 | -0.00374 | 0.7980 | 0.1754 | 1.0000 |
| pbp_three_rate_prior | f3_nba_matched | 3411 | 4 | -0.00000 | 0.1247 | -0.00000 | 0.3292 | +0.00000 | 1.0000 | 0.2445 | 1.0000 |
| pbp_three_rate_prior | real_nba_matched | 1290 | 4 | +0.00001 | 0.0050 | +0.00004 | 0.0050 | -0.00259 | 0.7930 | 0.0130 | 0.5137 |
| pbp_ast_per_fgm_prior | f3_nba_matched | 3411 | 4 | +0.00000 | 0.2594 | +0.00000 | 0.1596 | +0.00000 | 1.0000 | 0.2980 | 1.0000 |
| pbp_ast_per_fgm_prior | real_nba_matched | 1290 | 4 | +0.00001 | 0.6334 | +0.00002 | 0.6983 | +0.01350 | 0.2594 | 0.4450 | 1.0000 |
| pbp_fg_pct_prior | f3_nba_matched | 3411 | 4 | +0.00000 | 0.0299 | +0.00000 | 0.0200 | +0.00000 | 1.0000 | 0.0450 | 1.0000 |
| pbp_fg_pct_prior | real_nba_matched | 1290 | 4 | -0.00001 | 0.0100 | -0.00002 | 0.0200 | +0.00093 | 0.8529 | 0.0232 | 0.8978 |
| pbp_turnover_rate_prior | f3_nba_matched | 3411 | 4 | +0.00000 | 0.0100 | +0.00000 | 0.0100 | +0.00000 | 1.0000 | 0.0232 | 0.8978 |
| pbp_turnover_rate_prior | real_nba_matched | 1290 | 4 | -0.00001 | 0.7980 | -0.00011 | 0.5636 | +0.00933 | 0.2145 | 0.3810 | 1.0000 |
| pbp_games_last7 | f3_nba_matched | 3411 | 4 | +0.00000 | 0.1945 | +0.00001 | 0.2344 | -0.00115 | 0.6135 | 0.3497 | 1.0000 |
| pbp_games_last7 | real_nba_matched | 1290 | 4 | -0.00005 | 0.4738 | -0.00039 | 0.2643 | +0.01160 | 0.5985 | 0.4460 | 1.0000 |

No feature-discovery cell survives global Holm correction (Holm <=0.05 count = 0); a few nominal Brier/log-loss cells have BH q<=0.05 in isolation, but none converts to positive ROI and none clears the preregistered EDGE gate. Full per-cell values are in the metrics JSON ledger (`res.ledger`).

## Decision, limitations and next branches

- **Decision: NO EDGE.** The pre-registered primary test fails: EV_FT fee-adjusted OOS ROI is negative (point estimate -0.5564%), both game- and ET-date-clustered 95% ROI CI lower bounds are below zero, EV_FT does not beat FLOOR_80 significantly, BH/Holm fail, and the F3 secondary check is decisively negative on ROI and calibration vs Kalshi mid. The model is not deployable and no selection-policy change is recommended.
- **Why EV_FT's apparent edge over FLOOR_80 is not enough:** point estimate +1.33pp mean profit/leg (+1.39pp ROI) has wide clustered CIs crossing zero (p=0.284/0.356), both rules lose money after fees, the all-selected fee-adjusted ROI is already -2.01%, and the Dec-2026 slice that looks slightly positive (EV_FT +0.17%, n=818) is post-hoc and its CI includes zero. The price-matched placebo difference is positive in point estimate but not significant and does not rescue a negative absolute ROI.
- **Data limitations:** primary real pool requires a recorded model probability (6,028 of 8,907 valid legs; 2,879 legs excluded), which is a selected subset; selected real legs lack recorded bid/spread so spread <=0.05 cannot be enforced there; full B1_market_close is unavailable (only Kalshi closing proxy on 3,865 legs); Kalshi mid is available only on F3; PBP coverage is only Dec 20-26 2026 so PBP discovery has 4 OOS dates. No maker-fill ROI was claimed.
- **Next branches:** (i) log bid/ask/spread and full multi-book close on every real leg so the EDGE gate can be evaluated without proxy gaps; (ii) test selection with a joint price/uncertainty model on a broader multi-season real-ask panel rather than the builder-selected subset; (iii) only pursue feature discovery further if a candidate first beats ask/mid calibration out of sample on full-season data; (iv) keep FLOOR_80 as the operational reference floor unless a future pre-registered study clears all gate checks.

## Artifacts

- Report: `research/freebuff_runs/fbq984_ml_selection_regret_model_vs_market_on_real_legs.md`
- Metrics JSON: `research/freebuff_runs/fbq984_ml_selection_regret_model_vs_market_on_real_legs.json`
- Script: `research/freebuff_runs/fbq984_ml_selection_regret_model_vs_market_on_real_legs.py`
- Preregistration: `research/freebuff_runs/fbq984_preregistration.json`
- Work inputs/logs: `research/freebuff_runs/fbq984_work/` (predictions CSV not retained because verdict is NO EDGE; `oos_preds_kept=false`).
