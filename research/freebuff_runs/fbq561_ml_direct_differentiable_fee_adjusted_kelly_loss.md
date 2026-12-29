# FBQ-561 — Direct Differentiable Fee-Adjusted Log-Wealth (Kelly) Objective vs Binary Cross-Entropy

Generated: 2026-12-25 16:02:53 UTC | Seed: 5612026 | Bootstrap B=2000

## Verdict
- **DEPLOYABLE FIX**
- EDGE gate: `False`
- DEPLOYABLE FIX gate: `True`
- Historical strict B1-beating cells (both metrics/folds/clusters): `2`
- Historical loose cells: `12` — not gate-qualified
- F3 positive net-fee taker pass arms: `[]`
- Maker AS reduction pass arms (diagnostic, shadow 10 dates): `[]`

## Data & Guardrails
- F3 coverage gate: pass=`True` (quote_time_log rows=2,951,200, unique tickers=65,198, game ET dates=23, snapshot ET dates=21; results.jsonl rows=30,799, settled=30,434, ET dates=22); Nov 28-29 excluded rows=0.
- `translated_main_fair` rows used in any claim: 0. Historical baseline B1_market_close is devigged real-vig closing book probability (NBA nv_over, NHL/NFL market_p, NCAAB/NFL closing lines fair_two). F3 uses real Kalshi asks (all ask bands 0.05-0.95, spread<=0.05, exact ceil taker fee, DNP excluded).
- Historical panel rows=368056; seasons={'2015-16': 1572, '2016-17': 1586, '2017-18': 1580, '2018-19': 1574, '2019-20': 1578, '2020-21': 1602, '2021-22': 1694, '2022-23': 1674, '2023-24': 116644, '2024-25': 119894, '2025-26': 118658}; features MKT=40, FULL=238 (includes 34 creative t2735u composites and PBP-derived match features).
- F3 scored panel: rows=103419, unique tickers=53959, games=1032, ET dates=21 (2026-12-03..2026-12-24), outcome sources={'results_jsonl': 54026, 'box_scores': 19891, 'nba_box': 13101, 'cbb_games': 12223, 'nhl_box': 4178}.

## Objective / Models
- BCE: standard binary cross-entropy on coherent event side probability p_side = sigmoid(side_sign*(logit(B1)+delta(x))).
- KELLY: smooth differentiable fractional-Kelly log-wealth, cost c=ask+exact_ceil_fee, payout r=(1-c)/c, stake=fmax*sigmoid(alpha*(p_side-c)-offset), loss = -[y*log(1+f*r)+(1-y)*log(1-f)] + L2 residual.
- Variants: BCE/KELLY x MLP/GBDT x MKT/FULL. B1_market_close baseline is always in the residual and the comparator.
- Creative t2735u causal features: c_nba_blowout_garbage; c_nba_foul_min_risk; c_nba_min_risk; c_nba_mkt_disagree; c_nba_pace_blowout; c_nba_rest_travel; c_nba_tz_penalty; c_nba_vac_usage; c_nba_z_vol; c_ncaab_eff_margin; c_ncaab_foul_tot; c_ncaab_pace_tot; c_ncaab_paint_pace; c_ncaab_phys_pace; c_ncaab_rest_pace; c_ncaab_tempo_vol; c_ncaab_three_pace; c_nfl_air_diff; c_nfl_ewm_mom; c_nfl_funnel; c_nfl_implied_role; c_nfl_role_conc; c_nfl_rz_adot; c_nfl_short_rest; c_nfl_snap_stab; c_nfl_vac_tgt; c_nfl_wind_out; c_nflg_form; c_nflg_rest_spread; c_nflg_tot_prior_dome; c_nflg_total_wind; c_nhl_fatigue; c_nhl_finish_skill; c_nhl_form_spike; c_nhl_pdo_reg; c_nhl_travel_tz plus pre-tip tactical/shock/physicality match features (oracle columns excluded).

## F1/F2 Walk-Forward OOS (vs B1_market_close, all real-vig main lines)
F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; zero gid overlap asserted.

| fold | group | n | B1_brier | BCE_MLP_dB | KELLY_MLP_dB | BCE_GBDT_dB | KELLY_GBDT_dB | KELLY_MLP_dLL |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F1 | POOLED_ALL | 119894 | 0.2391 | -0.0002 | -0.0001 | -0.0002 | 4.200e-05 | -0.0003 |
| F2 | POOLED_ALL | 118658 | 0.2409 | 5.800e-05 | -0.0001 | -0.0003 | -0.0001 | -0.0002 |

NFL chronological expanding folds rows: 20. Best pooled NFL cells by delta Brier/log-loss are in JSON.

## F3 Dec-2026 Real Kalshi Ask Calibration & Taker ROI

| cell | model | n | dates | B1_brier | model_brier | dBrier | B1_LL | model_LL | dLL |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ALL | BCE_MLP_MKT | 103419 | 21 | 0.1612 | 0.1613 | 0.0002 | 0.4907 | 0.4911 | 0.0004 |
| ALL | BCE_MLP_FULL | 103419 | 21 | 0.1612 | 0.1612 | 5.000e-06 | 0.4907 | 0.4907 | 3.400e-05 |
| ALL | KELLY_MLP_MKT | 103419 | 21 | 0.1612 | 0.1612 | 1.100e-05 | 0.4907 | 0.4907 | 1.600e-05 |
| ALL | KELLY_MLP_FULL | 103419 | 21 | 0.1612 | 0.1612 | 2.000e-05 | 0.4907 | 0.4907 | 4.700e-05 |
| ALL | BCE_GBDT_MKT | 103419 | 21 | 0.1612 | 0.1612 | 9.000e-06 | 0.4907 | 0.4907 | 2.000e-05 |
| ALL | BCE_GBDT_FULL | 103419 | 21 | 0.1612 | 0.1612 | 7.000e-06 | 0.4907 | 0.4907 | 1.800e-05 |
| ALL | KELLY_GBDT_MKT | 103419 | 21 | 0.1612 | 0.1612 | 7.400e-05 | 0.4907 | 0.4911 | 0.0004 |
| ALL | KELLY_GBDT_FULL | 103419 | 21 | 0.1612 | 0.1612 | 1.500e-05 | 0.4907 | 0.4908 | 9.400e-05 |
| LOW_LT35 | BCE_MLP_MKT | 38703 | 21 | 0.1222 | 0.1223 | 7.500e-05 | 0.3981 | 0.3984 | 0.0003 |
| LOW_LT35 | BCE_MLP_FULL | 38703 | 21 | 0.1222 | 0.1222 | -5.000e-06 | 0.3981 | 0.3981 | 1.300e-05 |
| LOW_LT35 | KELLY_MLP_MKT | 38703 | 21 | 0.1222 | 0.1222 | -2.000e-06 | 0.3981 | 0.3981 | -1.600e-05 |
| LOW_LT35 | KELLY_MLP_FULL | 38703 | 21 | 0.1222 | 0.1222 | 1.000e-06 | 0.3981 | 0.3981 | 7.000e-06 |
| LOW_LT35 | BCE_GBDT_MKT | 38703 | 21 | 0.1222 | 0.1222 | -1.200e-05 | 0.3981 | 0.3981 | -2.300e-05 |
| LOW_LT35 | BCE_GBDT_FULL | 38703 | 21 | 0.1222 | 0.1222 | 3.000e-06 | 0.3981 | 0.3981 | 1.000e-05 |
| LOW_LT35 | KELLY_GBDT_MKT | 38703 | 21 | 0.1222 | 0.1223 | 0.0001 | 0.3981 | 0.3986 | 0.0005 |
| LOW_LT35 | KELLY_GBDT_FULL | 38703 | 21 | 0.1222 | 0.1223 | 1.400e-05 | 0.3981 | 0.3982 | 0.0001 |
| MID_35_65 | BCE_MLP_MKT | 29123 | 21 | 0.2419 | 0.2422 | 0.0003 | 0.6767 | 0.6774 | 0.0007 |
| MID_35_65 | BCE_MLP_FULL | 29123 | 21 | 0.2419 | 0.2419 | 2.200e-05 | 0.6767 | 0.6767 | 5.100e-05 |
| MID_35_65 | KELLY_MLP_MKT | 29123 | 21 | 0.2419 | 0.2419 | 4.000e-05 | 0.6767 | 0.6768 | 8.500e-05 |
| MID_35_65 | KELLY_MLP_FULL | 29123 | 21 | 0.2419 | 0.2419 | 6.200e-05 | 0.6767 | 0.6768 | 0.0001 |
| MID_35_65 | BCE_GBDT_MKT | 29123 | 21 | 0.2419 | 0.2419 | 5.000e-05 | 0.6767 | 0.6768 | 0.0001 |
| MID_35_65 | BCE_GBDT_FULL | 29123 | 21 | 0.2419 | 0.2419 | 1.600e-05 | 0.6767 | 0.6767 | 3.400e-05 |
| MID_35_65 | KELLY_GBDT_MKT | 29123 | 21 | 0.2419 | 0.2419 | 3.000e-06 | 0.6767 | 0.6767 | 6.000e-06 |
| MID_35_65 | KELLY_GBDT_FULL | 29123 | 21 | 0.2419 | 0.2419 | 2.100e-05 | 0.6767 | 0.6767 | 4.400e-05 |
| HIGH_GT65 | BCE_MLP_MKT | 35593 | 21 | 0.1375 | 0.1376 | 0.0001 | 0.4392 | 0.4395 | 0.0004 |
| HIGH_GT65 | BCE_MLP_FULL | 35593 | 21 | 0.1375 | 0.1375 | 3.000e-06 | 0.4392 | 0.4392 | 4.300e-05 |
| HIGH_GT65 | KELLY_MLP_MKT | 35593 | 21 | 0.1375 | 0.1375 | 1.000e-06 | 0.4392 | 0.4392 | -5.000e-06 |
| HIGH_GT65 | KELLY_MLP_FULL | 35593 | 21 | 0.1375 | 0.1375 | 7.000e-06 | 0.4392 | 0.4392 | 2.400e-05 |
| HIGH_GT65 | BCE_GBDT_MKT | 35593 | 21 | 0.1375 | 0.1375 | -3.000e-06 | 0.4392 | 0.4392 | -3.000e-06 |
| HIGH_GT65 | BCE_GBDT_FULL | 35593 | 21 | 0.1375 | 0.1375 | 5.000e-06 | 0.4392 | 0.4392 | 1.300e-05 |
| HIGH_GT65 | KELLY_GBDT_MKT | 35593 | 21 | 0.1375 | 0.1376 | 0.0001 | 0.4392 | 0.4397 | 0.0006 |
| HIGH_GT65 | KELLY_GBDT_FULL | 35593 | 21 | 0.1375 | 0.1375 | 1.200e-05 | 0.4392 | 0.4393 | 0.0001 |

| arm | n | games | dates | hit | mean_ask | roi_post_fee | CI_gid | CI_date | p_gid |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F3_ALL_TAKER | 103419 | 1032 | 21 | 0.4797 | 0.4887 | -0.0493 | [-0.0500, -0.0487] | [-0.0502, -0.0485] | 0.0010 |
| BCE_MLP_MKT|EDGE0 | 4004 | 215 | 19 | 0.6636 | 0.6710 | -0.0362 | [-0.0625, -0.0090] | [-0.0544, -0.0178] | 0.0070 |
| BCE_MLP_MKT|EDGE2 | 0 | None | None | NA | NA | NA | NA | NA | NA |
| BCE_MLP_MKT|EDGE4 | 0 | None | None | NA | NA | NA | NA | NA | NA |
| BCE_MLP_MKT|MAIN_EDGE0 | 3979 | 208 | 19 | 0.6622 | 0.6700 | -0.0368 | [-0.0636, -0.0088] | [-0.0557, -0.0189] | 0.0090 |
| BCE_MLP_MKT|MID_EDGE0 | 2029 | 204 | 18 | 0.5589 | 0.5648 | -0.0444 | [-0.0871, -0.0036] | [-0.0803, -0.0071] | 0.0310 |
| BCE_MLP_FULL|EDGE0 | 0 | None | None | NA | NA | NA | NA | NA | NA |
| BCE_MLP_FULL|EDGE2 | 0 | None | None | NA | NA | NA | NA | NA | NA |
| BCE_MLP_FULL|EDGE4 | 0 | None | None | NA | NA | NA | NA | NA | NA |
| BCE_MLP_FULL|MAIN_EDGE0 | 0 | None | None | NA | NA | NA | NA | NA | NA |
| BCE_MLP_FULL|MID_EDGE0 | 0 | None | None | NA | NA | NA | NA | NA | NA |
| KELLY_MLP_MKT|EDGE0 | 0 | None | None | NA | NA | NA | NA | NA | NA |
| KELLY_MLP_MKT|EDGE2 | 0 | None | None | NA | NA | NA | NA | NA | NA |
| KELLY_MLP_MKT|EDGE4 | 0 | None | None | NA | NA | NA | NA | NA | NA |
| KELLY_MLP_MKT|MAIN_EDGE0 | 0 | None | None | NA | NA | NA | NA | NA | NA |
| KELLY_MLP_MKT|MID_EDGE0 | 0 | None | None | NA | NA | NA | NA | NA | NA |
| KELLY_MLP_FULL|EDGE0 | 0 | None | None | NA | NA | NA | NA | NA | NA |
| KELLY_MLP_FULL|EDGE2 | 0 | None | None | NA | NA | NA | NA | NA | NA |
| KELLY_MLP_FULL|EDGE4 | 0 | None | None | NA | NA | NA | NA | NA | NA |
| KELLY_MLP_FULL|MAIN_EDGE0 | 0 | None | None | NA | NA | NA | NA | NA | NA |
| KELLY_MLP_FULL|MID_EDGE0 | 0 | None | None | NA | NA | NA | NA | NA | NA |
| BCE_GBDT_MKT|EDGE0 | 0 | None | None | NA | NA | NA | NA | NA | NA |
| BCE_GBDT_MKT|EDGE2 | 0 | None | None | NA | NA | NA | NA | NA | NA |
| BCE_GBDT_MKT|EDGE4 | 0 | None | None | NA | NA | NA | NA | NA | NA |
| BCE_GBDT_MKT|MAIN_EDGE0 | 0 | None | None | NA | NA | NA | NA | NA | NA |
| BCE_GBDT_MKT|MID_EDGE0 | 0 | None | None | NA | NA | NA | NA | NA | NA |
| BCE_GBDT_FULL|EDGE0 | 0 | None | None | NA | NA | NA | NA | NA | NA |
| BCE_GBDT_FULL|EDGE2 | 0 | None | None | NA | NA | NA | NA | NA | NA |
| BCE_GBDT_FULL|EDGE4 | 0 | None | None | NA | NA | NA | NA | NA | NA |
| BCE_GBDT_FULL|MAIN_EDGE0 | 0 | None | None | NA | NA | NA | NA | NA | NA |
| BCE_GBDT_FULL|MID_EDGE0 | 0 | None | None | NA | NA | NA | NA | NA | NA |
| KELLY_GBDT_MKT|EDGE0 | 5338 | 900 | 21 | 0.8580 | 0.8668 | -0.0219 | [-0.0344, -0.0095] | [-0.0343, -0.0093] | 0.0030 |
| KELLY_GBDT_MKT|EDGE2 | 0 | None | None | NA | NA | NA | NA | NA | NA |
| KELLY_GBDT_MKT|EDGE4 | 0 | None | None | NA | NA | NA | NA | NA | NA |
| KELLY_GBDT_MKT|MAIN_EDGE0 | 2607 | 318 | 19 | 0.8577 | 0.8631 | -0.0183 | [-0.0334, -0.0040] | [-0.0296, -0.0048] | 0.0130 |
| KELLY_GBDT_MKT|MID_EDGE0 | 0 | None | None | NA | NA | NA | NA | NA | NA |
| KELLY_GBDT_FULL|EDGE0 | 695 | 384 | 20 | 0.8576 | 0.8649 | -0.0198 | [-0.0506, 0.0097] | [-0.0539, 0.0104] | 0.1709 |
| KELLY_GBDT_FULL|EDGE2 | 0 | None | None | NA | NA | NA | NA | NA | NA |
| KELLY_GBDT_FULL|EDGE4 | 0 | None | None | NA | NA | NA | NA | NA | NA |
| KELLY_GBDT_FULL|MAIN_EDGE0 | 356 | 134 | 19 | 0.8708 | 0.8657 | -0.0056 | [-0.0467, 0.0294] | [-0.0430, 0.0337] | 0.7336 |
| KELLY_GBDT_FULL|MID_EDGE0 | 0 | None | None | NA | NA | NA | NA | NA | NA |

## Maker Fill-Conditional Simulation (Guardrail 3, diagnostic)
- maker_fill_simulator.py on shadow_sim.parquet: rows=9989, ET dates=10 (['2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21']), matched F3 rows=9693, matched dates=10.
- Gate note: shadow_sim.parquet covers 10 ET dates (<15-date F3 gate); maker simulation is diagnostic only and never used for an EDGE claim. Strict min ask <= L pre-tip fill rule; L=bid+1c; exact ceil maker fee 0.0175.
- base_bid1c: {"n": 9693, "n_fill": 2488, "fill_rate": 0.25668, "y_all": 0.49293, "y_fill": 0.50643, "y_unfilled": 0.48827, "adverse_vs_all": 0.0135, "adverse_vs_unfilled": 0.01816, "roi_fill_ceil": -0.018447, "ci_gid_adverse": [-0.010113180362233229, 0.03576493453267938], "ci_date_adverse": [-0.011597260307338675, 0.036792182439285614], "ci_gid_roi_fill": [-0.051464926521043106, 0.014817909743458974], "ci_date_roi_fill": [-0.04644899833931251, 0.01030328156763854]}
- Maker arms evaluated: 16; summary sample: [{"model": "BCE_MLP_MKT", "threshold": "EDGE0", "n": 2279, "dates": 10, "games": 407, "stats": {"n": 2279, "n_fill": 478, "fill_rate": 0.20974, "y_all": 0.69329, "y_fill": 0.70293, "y_unfilled": 0.69073, "adverse_vs_all": 0.00964, "adverse_vs_unfilled": 0.0122, "roi_fill_ceil": 0.010162, "ci_gid_adverse": [-0.02627907119467255, 0.04510551851480045], "ci_date_adverse": [-0.009578042412964227, 0.030594936948972702], "ci_gid_roi_fill": [-0.04541800643086816, 0.06350048413743971], "ci_date_roi_fill": [-0.020825418872719617, 0.04766538472359496]}, "delta_as_gid": {"point": -0.003855, "ci": [-0.022297, 0.03022], "p_two": 0.95052474, "arm_as": 0.009642, "base_as": 0.013498}, "delta_as_slate_date": {"point": -0.003855, "ci": [-0.022252, 0.017204], "p_two": 0.74162919, "arm_as": 0.009642, "base_as": 0.013498}}, {"model": "BCE_MLP_MKT", "threshold": "EDGE2", "n": 228, "dates": 10, "games": 61, "stats": {"n": 228, "n_fill": 37, "fill_rate": 0.16228, "y_all": 0.68421, "y_fill": 0.7027, "y_unfilled": 0.68063, "adverse_vs_all": 0.01849, "adverse_vs_unfilled": 0.02207, "roi_fill_ceil": 0.047542, "ci_gid_adverse": [-0.13991298073247188, 0.15356493773832483], "ci_date_adverse": [-0.1468916559127059, 0.1874669878206377], "ci_gid_roi_fill": [-0.19875, 0.2696205384670995], "ci_date_roi_fill": [-0.16413903023427118, 0.3106725146198823]}, "delta_as_gid": {"point": 0.004994, "ci": [-0.017016, 0.156669], "p_two": 0.29785107, "arm_as": 0.018492, "base_as": 0.013498}, "delta_as_slate_date": {"point": 0.004994, "ci": [-0.018977, 0.185841], "p_two": 0.30684658, "arm_as": 0.018492, "base_as": 0.013498}}, {"model": "BCE_MLP_FULL", "threshold": "EDGE0", "n": 1772, "dates": 10, "games": 397, "stats": {"n": 1772, "n_fill": 369, "fill_rate": 0.20824, "y_all": 0.72178, "y_fill": 0.71274, "y_unfilled": 0.72416, "adverse_vs_all": -0.00905, "adverse_vs_unfilled": -0.01143, "roi_fill_ceil": 0.030847, "ci_gid_adverse": [-0.05260342824669574, 0.032957678582763265], "ci_date_adverse": [-0.04787083319537946, 0.02032070800433137], "ci_gid_roi_fill": [-0.03717808252444114, 0.09906793919170911], "ci_date_roi_fill": [-0.04657837872169439, 0.10376901230802818]}, "delta_as_gid": {"point": -0.004452, "ci": [-0.027319, 0.045987], "p_two": 0.91854073, "arm_as": -0.009046, "base_as": 0.013498}, "delta_as_slate_date": {"point": -0.004452, "ci": [-0.030261, 0.041185], "p_two": 0.92253873, "arm_as": -0.009046, "base_as": 0.013498}}, {"model": "BCE_MLP_FULL", "threshold": "EDGE2", "status": "too_few", "n": 7}]

## Frozen Evaluator / Blind Recompute
- frozen_evaluator: status=ran, rows=103419, rc=0, metrics={"n": 103419, "brier": 0.16118477867647613, "brier_model": 0.16118477867647613, "brier_market": 0.1611645669557818, "brier_skill_vs_market": -0.00012541044893499276, "log_loss": 0.4907273469620192, "log_loss_market": 0.4906800105675245, "ece_10bin": 0.003090543475866543, "roi_pre_fee": -0.00017250913734144057, "roi_post_fee": -0.032429940298204736, "hit_rate": 0.4797184269815024, "p_value_roi_post_fee_le0": 1.0}
- blind_recompute: {"result": "PROMOTE_OK", "rc": 0}

## Multiplicity
- Formal tests=1268, BH q<=0.05=53, Holm p<=0.05=0, B=2000, clustering=game (gid) and ET slate_date.

## Artifacts / Guardrails
- Script: `research/freebuff_runs/fbq561_ml_direct_differentiable_fee_adjusted_kelly_loss.py` (0 live wiring)
- Metrics: `research/freebuff_runs/fbq561_ml_direct_differentiable_fee_adjusted_kelly_loss.json`
- Report: `research/freebuff_runs/fbq561_ml_direct_differentiable_fee_adjusted_kelly_loss.md`
- Read-only derived parquet/csv/json inputs; `data/odds_hist.db` opened `?mode=ro` audit only; zero SQLite writes, zero `translated_main_fair` rows used, zero synthetic asks, ET slate_date joins, Nov 28-29 excluded, exact ceil fees, DNP excluded, maker simulation via `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`; temp prediction dumps deleted.
