# FBQ-534 — Calibration Breakthrough: Venn-Abers + Heteroscedastic Student-t Scale-Head (35-65c Hidden Lock Band)

Generated: 2026-12-25 10:24:47 UTC | Seed: 5342026 | Bootstrap B=2000

## Verdict
- **NO EDGE**
- EDGE gate: `False`
- DEPLOYABLE FIX gate: `False`
- Historical strict B1-beating cells (both metrics/folds/gid+date clusters): `0`
- Historical single-cluster cells (gid only): `2` (NFL_PROP_receptions|ST_SCALE; NFL_PROP_receptions|VA_ST_BLEND) — not gate-qualified (date cluster q=0.057-0.105 > 0.05)
- F3 positive net-fee taker pass arms: `[]`
- Strict gate note: DEPLOYABLE FIX/EDGE requires both Brier and log-loss in both F1 & F2 on both gid and ET-date clustered CIs with BH q<=0.05. Single-cluster gid cells (NFL_PROP_receptions ST_SCALE/VA_ST_BLEND) fail the ET-date cluster, and F3 real-ask net-fee ROI is negative for every arm.

## Data & Guardrails
- F3 coverage gate: pass=`True` (quote_time_log rows=2,951,200, unique tickers=65,198, game ET dates=23, snapshot ET dates=21; results.jsonl rows=30,799, settled=30,434, ET dates=22); Nov 28-29 excluded rows=0.
- `translated_main_fair` rows used in any claim: 0. Historical baseline B1_market_close is devigged real-vig closing book probability (NBA nv_over, NHL/NFL market_p, NCAAB/NFL closing lines fair_two). F3 uses real Kalshi asks (ask 35-65c, spread<=0.05, exact ceil taker fee, DNP excluded).
- Historical panels: NCAAB_GL rows=100866 seasons={'2024-25': 34342, '2025-26': 33944, '2023-24': 32580}; NFL_GL rows=5076 seasons={'2025-26': 1706, '2024-25': 1696, '2023-24': 1674}; NBA_PROP rows=437466 seasons={'2024-25': 151292, '2025-26': 143550, '2023-24': 142624}; NHL_PROP rows=20302 seasons={'2023-24': 8046, '2025-26': 6186, '2024-25': 6070}; NFL_PROP rows=82076 seasons={'2025-26': 29168, '2024-25': 27650, '2023-24': 25258}
- F3 real-ask scored panel: rows=29732, unique tickers=15774, games=1003, ET dates=21, outcome sources={'nba_box': 9683, 'cbb_games': 8113, 'box_scores': 6659, 'results_jsonl': 5277}.

## Models
- B1_market_close: devigged closing market probability (baseline).
- VA_B1: inductive Venn-Abers calibrated raw market logit (PAVA intervals, midpoint).
- VA_M0: L2 logistic residual model on market logit + causal pre-tip features, calibrated by inductive Venn-Abers (3-fold OOF).
- ST_SCALE: heteroscedastic Student-t scale-head link p=t_cdf(mu(x)/sigma(x); df), df chosen on train; features include market logit and causal features.
- VA_ST_BLEND: equal-weight blend of VA_M0 and ST_SCALE.

## Walk-Forward Historical OOS (35-65c band, vs B1_market_close)
F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; zero gid overlap asserted.

| group | fold | n | B1_brier | VA_B1_dB | VA_M0_dB | ST_SCALE_dB | VA_ST_dB | VA_ST_dLL |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| NCAAB_GL_ML | F1 | 4452 | 0.243879 | -9.900e-05 | -0.0002 | 0.0002 | -0.0001 | -0.0002 |
| NCAAB_GL_ML | F2 | 4258 | 0.244324 | 0.0006 | 0.0003 | 0.0017 | 0.0008 | 0.0017 |
| NCAAB_GL_SPREAD | F1 | 11524 | 0.249867 | 0.0005 | 0.0001 | 0.0002 | 0.0001 | 0.0003 |
| NCAAB_GL_SPREAD | F2 | 11428 | 0.250022 | -2.600e-05 | -2.200e-05 | 5.100e-05 | -2.200e-05 | -4.500e-05 |
| NCAAB_GL_TOTAL | F1 | 11522 | 0.249827 | -1.400e-05 | 0.0002 | 0.0003 | 0.0002 | 0.0005 |
| NCAAB_GL_TOTAL | F2 | 11468 | 0.250017 | 3.200e-05 | -1.700e-05 | -2.000e-06 | -1.700e-05 | -3.400e-05 |
| NFL_GL_ML | F1 | 296 | 0.229152 | -0.0029 | 0.0051 | 0.0148 | 0.0069 | 0.0150 |
| NFL_GL_ML | F2 | 284 | 0.240901 | 0.0054 | 0.0067 | 0.0052 | 0.0052 | 0.0112 |
| NFL_GL_SPREAD | F1 | 562 | 0.250912 | 0.0033 | -0.0009 | 0.0205 | 0.0062 | 0.0134 |
| NFL_GL_SPREAD | F2 | 568 | 0.249506 | 0.0012 | 0.0005 | 0.0196 | 0.0073 | 0.0153 |
| NFL_GL_TOTAL | F1 | 564 | 0.249832 | 0.0008 | 0.0002 | 0.0096 | 0.0027 | 0.0054 |
| NFL_GL_TOTAL | F2 | 570 | 0.25024 | 0.0059 | -0.0002 | 0.0122 | 0.0034 | 0.0073 |
| NBA_ALT | F1 | 16030 | 0.236656 | -7.800e-05 | 0.0008 | 0.0181 | 0.0057 | 0.0122 |
| NBA_ALT | F2 | 15708 | 0.236578 | -0.0003 | 0.0001 | 0.0009 | 0.0003 | 0.0006 |
| NBA_PROP_ast | F1 | 12342 | 0.245497 | 0.0004 | 5.100e-05 | 0.0006 | 0.0002 | 0.0003 |
| NBA_PROP_ast | F2 | 11310 | 0.244686 | -2.100e-05 | -8.000e-05 | 0.0002 | 2.000e-05 | 4.500e-05 |
| NBA_PROP_pts | F1 | 13118 | 0.249096 | -6.300e-05 | 0.0001 | 0.0094 | 0.0017 | 0.0041 |
| NBA_PROP_pts | F2 | 12766 | 0.249445 | 2.200e-05 | -3.800e-05 | 0.0002 | 2.800e-05 | 5.400e-05 |
| NBA_PROP_reb | F1 | 12930 | 0.246289 | -0.0001 | 0.0002 | 0.0004 | 0.0001 | 0.0003 |
| NBA_PROP_reb | F2 | 12484 | 0.246672 | -3.200e-05 | -0.0002 | -0.0003 | -0.0003 | -0.0006 |
| NBA_PROP_tpm | F1 | 10856 | 0.243206 | 0.0004 | 0.0002 | 0.0038 | 0.0008 | 0.0021 |
| NBA_PROP_tpm | F2 | 10376 | 0.242663 | 2.000e-05 | 1.600e-05 | -0.0003 | -0.0002 | -0.0005 |
| NHL_PROP_points | F1 | 2678 | 0.246419 | 0.0007 | 0.0017 | 4.400e-05 | 0.0005 | 0.0010 |
| NHL_PROP_points | F2 | 2700 | 0.243706 | 0.0006 | 0.0006 | -0.0004 | -0.0001 | -0.0003 |
| NHL_PROP_shots_on_goal | F1 | 3046 | 0.246135 | 0.0008 | 0.0002 | 0.0017 | 0.0005 | 0.0011 |
| NHL_PROP_shots_on_goal | F2 | 3050 | 0.242606 | 1.000e-05 | 0.0010 | 0.0019 | 0.0012 | 0.0025 |
| NFL_PROP_reception_yds | F1 | 12622 | 0.249086 | -0.0001 | 0.0005 | 0.0005 | 0.0004 | 0.0008 |
| NFL_PROP_reception_yds | F2 | 15586 | 0.249418 | -1.900e-05 | 0.0004 | 0.0005 | 0.0004 | 0.0008 |
| NFL_PROP_receptions | F1 | 5076 | 0.243377 | 4.500e-05 | 0.0010 | -0.0022 | -0.0012 | -0.0026 |
| NFL_PROP_receptions | F2 | 5626 | 0.243199 | -3.000e-06 | -0.0002 | -0.0038 | -0.0025 | -0.0054 |
| NFL_PROP_rush_yds | F1 | 5976 | 0.249217 | 0.0010 | 0.0004 | 0.0007 | 0.0002 | 0.0005 |
| NFL_PROP_rush_yds | F2 | 7544 | 0.249641 | 0.0006 | 0.0001 | 0.0002 | 6.900e-05 | 0.0001 |

## F3 Dec-2026 Real Kalshi Ask Calibration & Taker ROI
| model | n | dates | B1_brier | model_brier | dBrier | B1_LL | model_LL | dLL |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| VA | 29732 | 21 | 0.2389 | 0.2394 | 0.0004 | 0.6707 | 0.6716 | 0.0009 |
| ST | 29732 | 21 | 0.2389 | 0.2409 | 0.0019 | 0.6707 | 0.6747 | 0.0040 |
| VA_ST_BLEND | 29732 | 21 | 0.2389 | 0.2399 | 0.0010 | 0.6707 | 0.6728 | 0.0021 |

| arm | n | games | dates | hit | mean_ask | roi_post_fee | CI_gid | CI_date | p_gid |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F3_ALL_BAND_TAKER | 29732 | 1003 | 21 | 0.4883 | 0.4968 | -0.0553 | [-0.0576, -0.0528] | [-0.0577, -0.0528] | 0.0010 |
| F3_VA_EDGE_0.00 | 13679 | 979 | 21 | 0.4958 | 0.5011 | -0.0485 | [-0.0543, -0.0427] | [-0.0543, -0.0422] | 0.0010 |
| F3_VA_EDGE_0.02 | 6723 | 866 | 20 | 0.5208 | 0.5231 | -0.0412 | [-0.0500, -0.0322] | [-0.0465, -0.0349] | 0.0010 |
| F3_VA_EDGE_0.04 | 777 | 441 | 20 | 0.5148 | 0.5520 | -0.0999 | [-0.1578, -0.0421] | [-0.1505, -0.0369] | 0.0030 |
| F3_ST_EDGE_0.00 | 22086 | 1002 | 21 | 0.4652 | 0.4761 | -0.0624 | [-0.0688, -0.0557] | [-0.0703, -0.0546] | 0.0010 |
| F3_ST_EDGE_0.02 | 13631 | 984 | 21 | 0.4774 | 0.4865 | -0.0574 | [-0.0629, -0.0520] | [-0.0632, -0.0507] | 0.0010 |
| F3_ST_EDGE_0.04 | 9682 | 972 | 21 | 0.4415 | 0.4529 | -0.0663 | [-0.0794, -0.0539] | [-0.0812, -0.0516] | 0.0010 |
| F3_VA_ST_EDGE_0.00 | 17040 | 994 | 21 | 0.4761 | 0.4837 | -0.0549 | [-0.0618, -0.0482] | [-0.0608, -0.0474] | 0.0010 |
| F3_VA_ST_EDGE_0.02 | 12581 | 969 | 21 | 0.4823 | 0.4926 | -0.0590 | [-0.0635, -0.0544] | [-0.0638, -0.0543] | 0.0010 |
| F3_VA_ST_EDGE_0.04 | 4661 | 866 | 20 | 0.4061 | 0.4224 | -0.0819 | [-0.1114, -0.0542] | [-0.1040, -0.0587] | 0.0010 |
| F3_ALL_BAND_TAKER_MID45_55 | 9168 | 925 | 21 | 0.4932 | 0.4997 | -0.0510 | [-0.0578, -0.0444] | [-0.0556, -0.0458] | 0.0010 |

## Maker Fill-Conditional Simulation (Guardrail 3, diagnostic)
- maker_fill_simulator.py on shadow_sim.parquet: rows=9989, ET dates=10 (['2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21']), band 35-65 rows=1805, matched F3 band rows=1805.
- Gate note: shadow_sim.parquet covers 10 ET dates (<15-date F3 gate); maker simulation is diagnostic only and never used for an EDGE claim. Strict min ask <= L pre-tip fill rule.
- band_cells: {"bid": {"n": 1805, "n_fill": 361, "fill_rate": 0.2, "y_all": 0.4892, "y_fill": 0.48476, "y_unfilled": 0.4903, "adverse_vs_all": -0.00443, "adverse_vs_unfilled": -0.00554, "roi_fill_ceil": -0.017682, "ci_gid_adverse": [-0.06984061320124055, 0.06424536965581061], "ci_date_adverse": [-0.06985157771846899, 0.0663618623827151], "ci_gid_roi_fill": [-0.14700606865820723, 0.11871588679397384], "ci_date_roi_fill": [-0.14387844828001795, 0.12649332660548304], "p_roi_fill_le0": 0.606197}, "bid1c": {"n": 1805, "n_fill": 535, "fill_rate": 0.2964, "y_all": 0.4892, "y_fill": 0.47477, "y_unfilled": 0.49528, "adverse_vs_all": -0.01443, "adverse_vs_unfilled": -0.02051, "roi_fill_ceil": -0.036382, "ci_gid_adverse": [-0.06446980635481847, 0.033685739349292206], "ci_date_adverse": [-0.061295016890613646, 0.03388453178771135], "ci_gid_roi_fill": [-0.13385214032015944, 0.059029624092234285], "ci_date_roi_fill": [-0.12328068113340922, 0.05574911089963017], "p_roi_fill_le0": 0.763118}}

## Frozen Evaluator / Blind Recompute
- frozen_evaluator: status=ran, rows=29732, rc=0, metrics={"n": 29732, "brier": 0.23992118992789022, "brier_model": 0.23992118992789022, "brier_market": 0.23892404395937036, "brier_skill_vs_market": -0.004173485229847396, "log_loss": 0.6727516020175607, "log_loss_market": 0.670664246579338, "ece_10bin": 0.02002401490220093, "roi_pre_fee": -0.002564529787537356, "roi_post_fee": -0.04171671133968559, "hit_rate": 0.48826180546212833, "p_value_roi_post_fee_le0": 1.0}
- blind_recompute: {"result": "PROMOTE_OK", "rc": 0}

## Multiplicity
- Formal tests=547, BH q<=0.05=126, Holm p<=0.05=0, B=2000, clustering=game (gid) and ET slate_date.

## Artifacts / Guardrails
- Script: `research/freebuff_runs/fbq534_ml_hidden_lock_35_65c_venn_abers_student_t_calibrator.py` (0 live wiring)
- Metrics: `research/freebuff_runs/fbq534_ml_hidden_lock_35_65c_venn_abers_student_t_calibrator.json`
- Report: `research/freebuff_runs/fbq534_ml_hidden_lock_35_65c_venn_abers_student_t_calibrator.md`
- Read-only derived parquet/csv/json inputs; `data/odds_hist.db` opened `?mode=ro` audit only; zero SQLite writes, zero `translated_main_fair` rows used, ET slate_date joins, Nov 28-29 excluded, exact ceil fees, DNP excluded, maker simulation via `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`.
