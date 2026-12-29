# FBQ-681: Anytime-Valid E-Process Capital Router vs Static Equal-Weight

**Verdict:** NO EDGE  |  **EDGE:** False  |  **DEPLOYABLE FIX:** False  |  **Full F3 coverage gate:** True  |  **Runtime:** 117.1 s

Research only. Read-only SQLite (`data/odds_hist.db` via `file:...?mode=ro`, audit only), read-only parquet/JSON, exact ceil Kalshi fees, ET `slate_date` joins, Nov 28-29 excluded, DNP excluded. No live wiring, no bets, no trading APIs, no secrets, no git commit/push.

## 1. Executive Summary

- Verdict NO EDGE because the strict gate requires beating BOTH B1_market_close AND Kalshi mid on F1 & F2 OOS, but historical Kalshi mid is unavailable in the 2023-25 real-vig book panel (odds_hist Kalshi rows=0; shadow_sim starts Dec-2026).
- F1/F2 OOS vs B1_market_close: F1 pass=False F2 pass=False (pass tests=0); strict both-baseline pass=False.
- F3 real-Kalshi score vs Kalshi mid pass=True (2 tests); F3 taker ROI 15+ET-date both-cluster pass=False (0 cells); maker pass=False (shadow dates=10<15 diagnostic only).
- Capital router vs static EW on F3: log-wealth router=-0.7863 vs static=-0.3296; maxDD router=63.79% vs static=49.64%; route-vs-EW growth pass=False.

Formal tests: **578** (with p: 578); BH q<=0.05: **147**; Holm q<=0.05: **0**; families with any BH pass: **17**.

## 2. Data, Split & Guardrail Audit

- F3 real Kalshi panel: **63,294** side rows / **31,644** tickers over **18 ET dates** (2026-12-03 to 2026-12-25); by_sport={'NBA': 27416, 'NCAAB': 24680, 'NFL': 7102, 'NHL': 4096}; dates_by_sport={'NBA': 17, 'NCAAB': 17, 'NFL': 3, 'NHL': 14}.
- F3 coverage gate (15+ ET dates, 23k+ legs): **True**; spread <= 0.05, exact ceil taker fee 0.07, maker fee 0.0175, translated_main_fair banned=True, DNP excluded=True.
- Historical Kalshi mid availability: **False** (odds_hist prop_lines=689,912, Kalshi rows=0; top books=[['betmgm', 102273], ['draftkings', 98431], ['betonlineag', 97881], ['williamhill_us', 89947]]).
- shadow_sim.parquet: rows=9989, games=435, ET dates=10 (2026-12-08 to 2026-12-21; <15 => mandatory maker sim diagnostic only).
- real_kalshi_combos rows=1869 modes={'combo': 167, 'unknown': 1608, 'mve_rfq': 60, 'mve_taker_limit_buy': 22, 'mve_rfq_accept': 12}; requote rows=646 (2-3 leg=10); settled true 2/3-leg RFQ combo outcomes=0.

### Real-vig historical audits (zero translated_main_fair)
| sport | raw_rows | lines | sides | 80_95_rows | fair==ask_rate | translated_main_fair_used | served_cov |
| --- | --- | --- | --- | --- | --- | --- | --- |
| NBA | 147886 |  | 145610 | 33 | 0.0000 | 0 |  |
| NFL | 41038 | 40781 | 78214 | 1 | 0.0000 | 0 |  |
| NHL | 5277 | 5277 | 10105 | 93 | 0.0000 | 0 |  |
| NCAAB |  |  | 66979 | 2762 | 0.0000 | 0 | 1.0 |

## 3. t2735u Creative Features & Exact Discrete FFT PMFs

- Creative features were invented and walk-forward tested only on strictly causal inputs: NBA form/line gap, form z-line, form x minutes share, b2b x SD, FFT NB p_over; NFL snap gap, role combo, dud x snap, rest x snap; NHL TOI x PP share, point rate x TOI, PP trend x TOI, b2b x TOI; NCAAB tempo gap, implied gap, abs spread fraction, b2b x rest.
- Exact discrete FFT PMF feature `t2735u_fft_p_over` uses moment-matched half-step negative-binomial / Poisson component PMFs convolved by inverse FFT on the integer grid.
- t2735u univariate WF tests vs B1_market_close: **104** cluster cells; passing BH direction tests: **11**.
| sport | fold | feature | metric | n | delta | CI95 | p | cluster |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| NHL | F2 | t2735u_toi_x_ppshare | logloss | 1552 | -0.00386 | [-0.00621, -0.00159] | 0.0030 | gid |
| NHL | F2 | t2735u_toi_x_ppshare | logloss | 1552 | -0.00386 | [-0.00621, -0.00148] | 0.0020 | date |
| NHL | F2 | t2735u_rate_x_toi | logloss | 1552 | -0.00355 | [-0.00596, -0.00123] | 0.0030 | gid |
| NHL | F2 | t2735u_rate_x_toi | logloss | 1552 | -0.00355 | [-0.00596, -0.00109] | 0.0070 | date |
| NHL | F2 | t2735u_pp_trend_x_toi | logloss | 1552 | -0.00270 | [-0.00512, -0.00049] | 0.0230 | gid |
| NHL | F2 | t2735u_pp_trend_x_toi | logloss | 1552 | -0.00270 | [-0.00508, -0.00037] | 0.0200 | date |
| NHL | F2 | t2735u_b2b_x_toi | logloss | 1552 | -0.00211 | [-0.00469, 0.00064] | 0.1199 | gid |
| NHL | F2 | t2735u_b2b_x_toi | logloss | 1552 | -0.00211 | [-0.00483, 0.00040] | 0.1039 | date |
| NHL | F2 | t2735u_toi_x_ppshare | brier | 1552 | -0.00183 | [-0.00298, -0.00075] | 0.0010 | gid |
| NHL | F2 | t2735u_toi_x_ppshare | brier | 1552 | -0.00183 | [-0.00302, -0.00068] | 0.0010 | date |
| NHL | F2 | t2735u_rate_x_toi | brier | 1552 | -0.00167 | [-0.00282, -0.00062] | 0.0020 | gid |
| NHL | F2 | t2735u_rate_x_toi | brier | 1552 | -0.00167 | [-0.00283, -0.00059] | 0.0060 | date |

## 4. F1/F2 Out-of-Sample Score Results (vs B1_market_close)

Historical Kalshi mid is unavailable, so F1/F2 OOS results are vs real-vig B1_market_close only. Pass cells (BH direction): F1=False, F2=False, strict both-baseline=False.
| sport | fold | model | metric | band | n | delta | CI95 | p | q_bh | pass |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| NBA | F1 | ResidLogit_base | logloss | all | 49816 | -0.00017 | [-0.00079, 0.00043] | 0.5447 | 0.7532 | False |
| NBA | F2 | ResidLogit_creative | logloss | all | 46834 | -0.00072 | [-0.00134, -0.00006] | 0.0350 | 0.0996 | False |
| NFL | F1 | ResidLogit_creative | brier | all | 25713 | 0.00015 | [-0.00151, 0.00173] | 0.8056 | 0.9522 | False |
| NFL | F2 | ResidLogit_base | brier | all | 29029 | 0.00014 | [-0.00098, 0.00124] | 0.8286 | 0.9602 | False |
| NHL | F1 | ResidLogit_base | brier | all | 2981 | 0.00151 | [-0.00134, 0.00430] | 0.2709 | 0.4877 | False |
| NHL | F2 | ResidLogit_base | brier | all | 3101 | 0.00118 | [-0.00131, 0.00383] | 0.3638 | 0.5940 | False |
| NCAAB | F2 | Served_f_p_model | brier | 90_95 | 516 | 0.00588 | [0.00146, 0.01038] | 0.0140 | 0.0539 | False |
| NBA_combo | F1 | FairCorrMarkup_rho-0.015_yy | logloss | all | 870 | 0.00001 | [-0.00518, 0.00469] | 0.9635 | 1.0000 | False |
| NBA_combo | F2 | FairCorrMarkup_rho-0.025_yy | logloss | all | 849 | -0.00498 | [-0.01026, 0.00044] | 0.0670 | 0.1640 | False |

Historical NBA fair-correlation combo OOS audit: rho_f3=-0.0247; audit={'consensus_main_pts_rows': 38282, 'fair_eq_ask_rate': 0.0, 'translated_main_fair_used': 0, 'yes_lines': 19141, 'no_lines': 19141, 'fold_F1_rho': -0.014574103126682936, 'fold_F1_matched_pairs': 870, 'fold_F2_rho': -0.024539473909709078, 'fold_F2_matched_pairs': 849}; summaries=16.

## 5. F3 Real-Kalshi Baseline & Maker Diagnostics

- F3 score vs Kalshi mid pass: **True** (2 passing tests).
- F3 real-ask taker ROI 15+ ET-date both-cluster pass: **False** (0 cells).
- Mandatory shadow_sim maker pass: **False** (shadow dates=10<15, adverse-selection reduction pass=False).

### Mandatory maker_fill_simulator.py on shadow_sim.parquet (diagnostic only)
| sport | side | band | variant | n | n_fill | fill_rate | y_all | y_fill | AS_vs_all | ROI_fill | gid CI95 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ALL | yes | 80_82 | bid | 229 | 30 | 0.131 | 0.8122 | 0.8667 | 0.0544 | 7.48% | [-8.16%, 20.29%] |
| ALL | yes | 80_82 | bid1c | 229 | 59 | 0.258 | 0.8122 | 0.8475 | 0.0352 | 4.95% | [-7.80%, 15.34%] |
| ALL | yes | 83_89 | bid | 590 | 96 | 0.163 | 0.8475 | 0.8229 | -0.0245 | -4.31% | [-15.13%, 4.27%] |
| ALL | yes | 83_89 | bid1c | 590 | 197 | 0.334 | 0.8475 | 0.8528 | 0.0053 | -0.93% | [-6.41%, 4.29%] |
| ALL | yes | 90_95 | bid | 442 | 50 | 0.113 | 0.9118 | 0.9200 | 0.0082 | 0.83% | [-8.28%, 7.59%] |
| ALL | yes | 90_95 | bid1c | 442 | 102 | 0.231 | 0.9118 | 0.8824 | -0.0294 | -3.68% | [-11.93%, 3.68%] |
| ALL | no | 80_82 | bid | 92 | 9 | 0.098 | 0.7609 | 0.7778 | 0.0169 | -3.58% | [-38.65%, 24.69%] |
| ALL | no | 80_82 | bid1c | 92 | 23 | 0.250 | 0.7609 | 0.7826 | 0.0217 | -3.33% | [-24.71%, 16.96%] |
| ALL | no | 83_89 | bid | 518 | 35 | 0.068 | 0.8726 | 0.8857 | 0.0131 | 2.55% | [-10.57%, 12.98%] |
| ALL | no | 83_89 | bid1c | 518 | 109 | 0.210 | 0.8726 | 0.8899 | 0.0173 | 2.94% | [-3.95%, 9.33%] |
| ALL | no | 90_95 | bid | 599 | 30 | 0.050 | 0.9165 | 0.9667 | 0.0501 | 5.57% | [-2.80%, 9.78%] |
| ALL | no | 90_95 | bid1c | 599 | 128 | 0.214 | 0.9165 | 0.9141 | -0.0025 | -0.59% | [-6.52%, 4.62%] |
| NBA | yes | 80_82 | bid | 183 | 27 | 0.148 | 0.8251 | 0.8519 | 0.0267 | 5.70% | [-12.80%, 20.28%] |
| NBA | yes | 80_82 | bid1c | 183 | 52 | 0.284 | 0.8251 | 0.8462 | 0.0210 | 4.79% | [-8.64%, 15.76%] |
| NBA | yes | 83_89 | bid | 474 | 84 | 0.177 | 0.8439 | 0.8333 | -0.0105 | -3.06% | [-14.37%, 6.11%] |
| NBA | yes | 83_89 | bid1c | 474 | 168 | 0.354 | 0.8439 | 0.8512 | 0.0073 | -1.09% | [-6.80%, 4.68%] |
| NBA | yes | 90_95 | bid | 348 | 43 | 0.124 | 0.9138 | 0.9070 | -0.0068 | -0.41% | [-11.40%, 7.38%] |
| NBA | yes | 90_95 | bid1c | 348 | 86 | 0.247 | 0.9138 | 0.8721 | -0.0417 | -4.70% | [-14.01%, 3.39%] |
| NBA | no | 80_82 | bid | 41 | 3 | 0.073 | 0.7073 | 0.3333 | -0.3740 | -59.02% | [-100.00%, 23.46%] |
| NBA | no | 80_82 | bid1c | 41 | 9 | 0.220 | 0.7073 | 0.5556 | -0.1518 | -31.79% | [-69.47%, 6.01%] |
| NBA | no | 83_89 | bid | 294 | 13 | 0.044 | 0.8810 | 0.8462 | -0.0348 | -2.40% | [-26.84%, 15.50%] |
| NBA | no | 83_89 | bid1c | 294 | 55 | 0.187 | 0.8810 | 0.8727 | -0.0082 | 0.90% | [-10.26%, 10.35%] |
| NBA | no | 90_95 | bid | 345 | 18 | 0.052 | 0.9188 | 0.9444 | 0.0256 | 3.22% | [-11.80%, 10.02%] |
| NBA | no | 90_95 | bid1c | 345 | 87 | 0.252 | 0.9188 | 0.9195 | 0.0007 | -0.01% | [-6.84%, 5.79%] |
| NCAAB | yes | 80_82 | bid | 45 | 3 | 0.067 | 0.7556 | 1.0000 | 0.2444 | 23.46% | [21.95%, 25.00%] |

### Extended quote_time_log maker panel (strict min-ask<=L at bid+1c; diagnostic, 18 ET dates)
audit={'qlog_entry_rows': 100864, 'matched_core_rows': 56100, 'unique_tickers': 28078, 'n_dates': 18, 'date_min': '2026-12-03', 'date_max': '2026-12-25', 'n_fill_1c': 6931, 'fill_rate_1c': 0.12354723707664884, 'n_fill_bid': 3487, 'strict_rule': 'min ask strictly after entry snapshot and pre-tip <= L at bid+1c (passive capped at ask-1c)'}

| sport | n | n_fill | fill_rate | y_all | y_fill | AS_vs_all | ROI_fill | gid CI95 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ALL | 56100 | 6931 | 0.124 | 0.4997 | 0.4652 | -0.0345 | -5.20% | [-7.57%, -2.92%] |
| NBA | 27394 | 3425 | 0.125 | 0.4999 | 0.4470 | -0.0529 | -6.12% | [-9.00%, -2.95%] |
| NHL | 4090 | 414 | 0.101 | 0.5000 | 0.4130 | -0.0870 | -4.17% | [-11.96%, 3.56%] |
| NCAAB | 24616 | 3092 | 0.126 | 0.4994 | 0.4922 | -0.0071 | -4.39% | [-8.22%, -0.60%] |

## 6. Validated 2-Leg Fair-Correlation-Markup Combos

- Construction: NBA same-team top-2 PTS pairs, bivariate Gaussian copula with fitted residual rho=-0.0247; combo ask = ask1*ask2*M_fair where M_fair = P_copula(cell)/(p1_market*p2_market); zero nth-root smearing; no naive same-player SGP baseline.
- Audit: {'n_pairs_candidates': 214, 'n_combo_rows': 428, 'n_dates': 17, 'n_gids': 107, 'rho': -0.02465614232347269, 'directions': {'COMBO_YY': 214, 'COMBO_YN': 214}, 'fair_markup': 'P_copula(cell)/(p1_market*p2_market); zero nth-root smearing'}

| direction | n | dates | gids | avg_ask | hit | mean_p_model | mean_p_indep | ROI |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| all | 428 | 17 | 107 | 0.1734 | 0.1589 | 0.1674 | 0.1674 | -15.43% |
| yy | 214 | 17 | 107 | 0.1144 | 0.1168 | 0.1097 | 0.1133 | -7.77% |
| yn | 214 | 17 | 107 | 0.2324 | 0.2009 | 0.2250 | 0.2215 | -19.33% |

| test | cluster | n | dates | ROI | CI95 | p | q_bh |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ROI|f3_combo_diag|F3|NBA|fair_corr_markup_all|combo|gid | gid | 428 | 17 | -15.43% | [-31.61%, 0.36%] | 0.0590 | n/a |
| ROI|f3_combo_diag|F3|NBA|fair_corr_markup_all|combo|date | date | 428 | 17 | -15.43% | [-25.57%, -2.70%] | 0.0210 | n/a |

## 7. Capital Router Benchmark (F3 Real-Ask Panel)

- Engine: W0=1000.0, discrete integer contracts floor(budget/n_posted/cost), exact ceil fees, 50% slate exposure cap, top-20 arm selections per ET date, anytime-valid GRAPA betting e-process (causal lambda from prior arm returns) x Thompson-Kelly arm weights (Beta posterior + causal sampled Kelly, exploration floor 0.02). B=2000 paired ET-date path bootstrap and gid/date row-level ROI bootstrap.

| portfolio | terminal W | log wealth | max drawdown | n_bets | n_dates | ruin |
| --- | --- | --- | --- | --- | --- | --- |
| EPROC_THOMPSON_KELLY | 455.54 | -0.7863 | 63.79% | 1588 | 18 | False |
| STATIC_EW | 719.23 | -0.3296 | 49.64% | 1682 | 18 | False |

- Paired log-wealth diff (router - static EW): point=-0.4567, B=2000 date-cluster CI=[-0.5134, 0.7285], p=0.7756.
- Paired max-drawdown diff (router - static EW): point=14.15%, date-cluster CI=[-26.59%, 22.31%], p=0.9275.
- Row-level ROI diff router - static EW: gid point=-10.56% CI=[-19.06%, -2.33%]; date point=-10.56% CI=[-22.45%, 0.23%].

### Router arm books
| arm | n_rows | dates | gids | n_filled | avg_cost | hit | avg_edge |
| --- | --- | --- | --- | --- | --- | --- | --- |
| TAKER_MODEL_EDGE | 360 | 18 | 136 | 360 | 0.4580 | 0.4472 | 0.2800 |
| TAKER_FAV_80_95 | 360 | 18 | 256 | 360 | 0.8537 | 0.8556 | 0.0843 |
| TAKER_FORM_EDGE | 350 | 18 | 104 | 350 | 0.2815 | 0.2914 | 0.1336 |
| MAKER_BID1C | 360 | 18 | 137 | 76 | 0.4431 | 0.4500 | 0.2999 |
| VALIDATED_COMBOS | 252 | 17 | 100 | 252 | 0.1355 | 0.1349 | -0.0165 |

### Router average weights and final e-values
| arm | avg_weight | active_dates | final_E | max_E | Ville20_cross | win_bets | loss_bets | n_filled |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| TAKER_MODEL_EDGE | 0.0960 | 18 | 0.698 | 1.127 |  | 152 | 195 | 347 |
| TAKER_FAV_80_95 | 0.1203 | 18 | 0.885 | 1.002 |  | 251 | 49 | 300 |
| TAKER_FORM_EDGE | 0.0848 | 18 | 0.969 | 1.000 |  | 93 | 237 | 330 |
| MAKER_BID1C | 0.1365 | 18 | 0.955 | 1.015 |  | 32 | 44 | 76 |
| VALIDATED_COMBOS | 0.0661 | 17 | 0.525 | 1.007 |  | 33 | 218 | 251 |

### Formal router growth / drawdown tests (B=2000 clustered)
| test | kind | cluster | n | delta | CI95 | p | q_bh | q_holm | pass |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| GROWTH|router|F3|EPROC_THOMPSON_KELLY_minus_STATIC_EW|log_wealth|date | growth | date | 18 | -0.45671 | [-0.51345, 0.72854] | 0.7756 | 0.9301 | 1.000000 | False |
| GROWTH|router|F3|EPROC_THOMPSON_KELLY_minus_STATIC_EW|roi_diff|gid | growth | gid | 1682 | -0.10562 | [-0.19060, -0.02333] | 0.0110 | 0.0435 | 1.000000 | False |
| GROWTH|router|F3|EPROC_THOMPSON_KELLY_minus_STATIC_EW|roi_diff|date | growth | date | 1682 | -0.10562 | [-0.22446, 0.00228] | 0.0620 | 0.1564 | 1.000000 | False |
| DD|router|F3|EPROC_THOMPSON_KELLY_minus_STATIC_EW|max_dd|date | drawdown_diff | date | 18 | 0.14147 | [-0.26585, 0.22312] | 0.9275 | 1.0000 | 1.000000 | False |

### Standalone arm ROI (clustered; maker arm filled rows only)
| arm | kind | cluster | n | dates | ROI | CI95 | p | q_bh |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| fair_corr_markup_all | combo_roi | gid | 428 | 17 | -15.43% | [-31.61%, 0.36%] | 0.0590 | 0.1502 |
| TAKER_MODEL_EDGE_standalone | roi | gid | 360 | 18 | -2.36% | [-18.97%, 14.07%] | 0.7566 | 0.9188 |
| TAKER_FAV_80_95_standalone | roi | gid | 360 | 18 | 0.21% | [-4.13%, 4.25%] | 0.9425 | 1.0000 |
| TAKER_FORM_EDGE_standalone | roi | gid | 350 | 18 | 3.54% | [-14.36%, 21.36%] | 0.7296 | 0.9048 |
| MAKER_BID1C_filled | maker | gid | 76 | 18 | -4.31% | [-39.07%, 31.62%] | 0.8096 | 0.9550 |
| MAKER_BID1C_filled | maker | date | 76 | 18 | -4.31% | [-37.38%, 25.53%] | 0.7916 | 0.9415 |
| VALIDATED_COMBOS_standalone | roi | gid | 252 | 17 | -0.43% | [-25.28%, 24.87%] | 0.9835 | 1.0000 |

## 8. Frozen Evaluator / Blind Recompute

- frozen_evaluator variants: ['F3_ALL_80_95_Model', 'F3_NFL_80_95_ResidLogitHist', 'F3_NBA_80_95_Served']; preds_rows=25221; blind_recompute summary keys=['result', 'preds', 'reproduction_ok', 'promotion_edge', 'brier_skill_vs_market', 'preds_sha256', 'claimed', 'tol', 'n_recomputed', 'split', 'comparisons', 'blocks']; temp prediction files deleted=True.

## 9. Multiplicity, Gates & Conclusion

| gate | value |
| --- | --- |
| EDGE | False |
| DEPLOYABLE_FIX | False |
| f3_full_coverage_gate | True |
| historical_kalshi_mid_available | False |
| hist_pass_F1_B1 | False |
| hist_pass_F2_B1 | False |
| hist_pass_matched_both_baselines | False |
| f3_kalshi_mid_score_pass | True |
| f3_roi_pass_both | False |
| f3_roi_pass_maker | False |
| adverse_sel_reduction_pass | False |
| shadow_n_dates | 10 |
| router_beat_static_ew_pass | False |

- Multiplicity families: {'hist_score_NBA': 16, 'hist_score_NFL': 16, 'hist_score_NHL': 16, 'hist_score_NCAAB': 20, 'hist_creative_t2735u': 104, 'hist_score_combo': 16, 'f3_roi_NBA': 12, 'f3_gap_NBA': 6, 'f3_cliff_NBA': 8, 'f3_roi_NFL': 10, 'f3_gap_NFL': 4, 'f3_cliff_NFL': 6, 'f3_roi_NHL': 6, 'f3_cliff_NHL': 4, 'f3_roi_NCAAB': 12, 'f3_gap_NCAAB': 6, 'f3_cliff_NCAAB': 8, 'f3_roi_ALL': 12, 'f3_gap_ALL': 6, 'f3_cliff_ALL': 8, 'f3_score_mid_NBA': 32, 'f3_score_mid_NFL': 28, 'f3_score_mid_NHL': 16, 'f3_score_mid_NCAAB': 32, 'f3_score_mid_ALL': 32, 'f3_arm_workhorse_yes': 4, 'f3_arm_score_workhorse_yes': 8, 'f3_arm_zero_actual_high_bust_no': 8, 'f3_arm_score_zero_actual_high_bust_no': 16, 'f3_maker': 76, 'as_reduction': 6, 'f3_qlog_maker': 8, 'f3_combo_diag': 2, 'router_growth': 1, 'router_growth_gid': 2, 'router_dd': 1, 'f3_router_arm_TAKER_MODEL_EDGE': 2, 'f3_router_arm_TAKER_FAV_80_95': 2, 'f3_router_arm_TAKER_FORM_EDGE': 2, 'f3_router_maker': 2, 'f3_router_arm_VALIDATED_COMBOS': 2}

### Limitations
- Historical Kalshi mid is absent from data/odds_hist.db (zero Kalshi rows; US sportsbooks only) and the shadow maker cache starts Dec-2026, so strict both-baseline F1/F2 certification is structurally unavailable.
- Mandatory maker_fill_simulator.py run on fbq404_work/shadow_sim.parquet covers 10 ET dates (NBA/NCAAB/NHL; no NFL props), below the 15+ ET-date maker gate; the extended quote_time_log resting-order panel (strict min ask<=L at bid+1c) is diagnostic and does not replace the shadow_sim gate.
- F3 validated combos are 2-leg NBA same-team PTS pairs priced with a Gaussian-copula fair-correlation markup fitted on pre-F3 real-vig residuals; no settled true 2-leg/3-leg RFQ combo outcomes exist locally, and zero nth-root smearing is used.
- The capital router uses discrete integer contracts floor(budget/n_posted/cost), exact ceil Kalshi fees, a 50% slate exposure cap, and W0=1000; only 20 ET dates are available, so e-process / Thompson-Kelly learning is short-horizon and bootstrap power is limited.
- NFL/NCAAB F3 legs come from the derived ladder / quote_time_log panels (DNP excluded for NBA/NHL via ET box joins); name/line matching may drop some unmatched rows conservatively.

### Next Steps
- Collect historical Kalshi mid/ask history for 2023-25 F1/F2 and a >=15 ET-date maker shadow cache including NFL props; extend the F3 real-ask window beyond Dec-2026 so the e-process / Thompson-Kelly router can be evaluated over more ET dates; re-run the frozen evaluator and blind recomputation on the winner if any strict gate passes.

## 10. Artifacts

- Script: `research/freebuff_runs/fbq681_anytime_valid_multi_arm_bandit_strategy_capital_router.py`
- Report: `research/freebuff_runs/fbq681_anytime_valid_multi_arm_bandit_strategy_capital_router.md`
- Metrics: `research/freebuff_runs/fbq681_anytime_valid_multi_arm_bandit_strategy_capital_router.json`
- Verified summary appended to `research/freebuff_runs/MASTER_FINDINGS.md`

