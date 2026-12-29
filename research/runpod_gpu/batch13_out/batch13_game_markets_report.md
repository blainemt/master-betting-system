# Runpod GPU Batch 13 (batch13_v1): team-level Kalshi markets, joint score models, cross-market consistency

Generated 2026-12-27 11:05:51 PT. Script SHA-256 b5b6ae57e898677c3b8070391be843db8f6a770e4d8e0a8c5b402c96ac6e9bb9. Device: cuda (NVIDIA RTX 2000 Ada Generation). Runtime 454.5s.

Research / paper only. Core 6 sports; NCAAB shadow-only. All dates < 2026-12-27.

## Holdout audit

- graded_legs_union: rows 43223 -> 43223, dates 2026-09-23 .. 2026-12-26
- nba_games.parquet: rows 3904 -> 3904, dates 2023-10-24 .. 2026-12-26
- nhl_games.parquet: rows 4547 -> 4547, dates 2023-10-10 .. 2026-12-26
- kalshi_pregame_snapshots: rows 3028906 -> 3028906, dates 2026-12-03 .. 2026-12-26
- sharp_event_odds_team_ladders: rows 574110 -> 574110, dates 2026-11-24 .. 2026-12-26

## Coverage

- snapshot_team_events_by_sport: {"NBA": 132, "NCAAB": 779, "NFL": 39, "NHL": 144}
- score_match: {"box_match": 276, "final_oriented": 152, "final_unoriented": 2, "unmatched": 664}
- settled_team_tickers: 17109
- settle_source_counts: {"score": 14681, "graded": 1503, "score_agrees_graded": 925}
- score_vs_graded: {"score_agrees_graded": 925, "score_conflicts_graded": 0}
- graded_conflicts: 0
- decision_rows: 35801
- decision_median_minutes_to_tip: 53.12
- candidate_markets: 35801
- candidates_with_model: 10496
- candidates_with_book_open: 4566
- candidates_settled: 15368
- team_total_recorded_rows: 55
- side_level_settled: 30791
- book_snapshot_kinds: {"nan": 30636, "open": 5165}
- history_games: {"NBA": 3904, "NHL": 4547}
- history_date_ranges: {"NBA": ["2023-10-24", "2026-12-26"], "NHL": ["2023-10-10", "2026-12-26"]}
- graded_prop_side_rows_decision: 636
- nfl_note: "No NFL/NCAAF historical score table in safe exports; NFL/NCAAF/NCAAB evaluated via settlement + consistency only (no score model)."

## Stage A: joint team-score models (walk-forward)

Features: h_pf, h_pa, a_pf, a_pa, h_pf5, h_pa5, a_pf5, a_pa5, h_win, a_win, h_rest, a_rest, h_b2b, a_b2b, h_gp, a_gp, pace_sum, margin_prior, total_prior, season_frac

- NBA fold 0 test 2026-12-03..2026-12-07: train games 3712 (max 2026-12-02), test events 18, RMSE {"xgb": {"rmse_home": 12.853856086730957, "rmse_away": 7.843346118927002, "n": 18}, "cat": {"rmse_home": 13.05269710405993, "rmse_away": 7.493912547011494, "n": 18}, "torch": {"rmse_home": 14.706414669587517, "rmse_away": 8.624033625782479, "n": 18}, "ens": {"rmse_home": 13.230749526837574, "rmse_away": 7.463955471330721, "n": 18}}
- NBA fold 1 test 2026-12-08..2026-12-13: train games 3730 (max 2026-12-07), test events 30, RMSE {"xgb": {"rmse_home": 12.177369117736816, "rmse_away": 12.788378715515137, "n": 30}, "cat": {"rmse_home": 12.410971783122598, "rmse_away": 12.914471200931448, "n": 30}, "torch": {"rmse_home": 14.398093934842633, "rmse_away": 13.388271301446663, "n": 30}, "ens": {"rmse_home": 12.503227364031204, "rmse_away": 12.695026340927678, "n": 30}}
- NBA fold 2 test 2026-12-14..2026-12-19: train games 3760 (max 2026-12-13), test events 43, RMSE {"xgb": {"rmse_home": 11.353443145751953, "rmse_away": 12.636051177978516, "n": 43}, "cat": {"rmse_home": 10.944636622017283, "rmse_away": 11.381277590449743, "n": 43}, "torch": {"rmse_home": 11.880128701357844, "rmse_away": 13.292592164212659, "n": 43}, "ens": {"rmse_home": 10.974216281488934, "rmse_away": 11.858326709025285, "n": 43}}
- NBA fold 3 test 2026-12-21..2026-12-26: train games 3815 (max 2026-12-20), test events 41, RMSE {"xgb": {"rmse_home": 12.694648742675781, "rmse_away": 12.816850662231445, "n": 41}, "cat": {"rmse_home": 12.708666276358926, "rmse_away": 12.45642928067742, "n": 41}, "torch": {"rmse_home": 12.909623766885206, "rmse_away": 12.758515003082774, "n": 41}, "ens": {"rmse_home": 12.347133869662875, "rmse_away": 12.379307782256944, "n": 41}}
- NHL fold 0 test 2026-12-03..2026-12-07: train games 4327 (max 2026-12-02), test events 38, RMSE {"xgb": {"rmse_home": 1.812691330909729, "rmse_away": 2.0326342582702637, "n": 38}, "cat": {"rmse_home": 1.8016659994992617, "rmse_away": 2.0302986750031398, "n": 38}, "torch": {"rmse_home": 2.0982725435452636, "rmse_away": 2.12579910690123, "n": 38}, "ens": {"rmse_home": 1.8600024660148535, "rmse_away": 2.0271648676547365, "n": 38}}
- NHL fold 1 test 2026-12-08..2026-12-12: train games 4365 (max 2026-12-07), test events 41, RMSE {"xgb": {"rmse_home": 2.1547694206237793, "rmse_away": 1.7128112316131592, "n": 41}, "cat": {"rmse_home": 2.1117209122905485, "rmse_away": 1.649814067569982, "n": 41}, "torch": {"rmse_home": 2.292919627994137, "rmse_away": 1.7677130279984845, "n": 41}, "ens": {"rmse_home": 2.167513750314622, "rmse_away": 1.679626358233147, "n": 41}}
- NHL fold 2 test 2026-12-13..2026-12-18: train games 4406 (max 2026-12-12), test events 29, RMSE {"xgb": {"rmse_home": 1.502223014831543, "rmse_away": 1.769924283027649, "n": 29}, "cat": {"rmse_home": 1.4861866678374678, "rmse_away": 1.678428742820773, "n": 29}, "torch": {"rmse_home": 1.800510519981668, "rmse_away": 1.8791414260370796, "n": 29}, "ens": {"rmse_home": 1.5386170559526546, "rmse_away": 1.7340756539882003, "n": 29}}
- NHL fold 3 test 2026-12-19..2026-12-26: train games 4446 (max 2026-12-18), test events 36, RMSE {"xgb": {"rmse_home": 1.7868218421936035, "rmse_away": 2.1796343326568604, "n": 36}, "cat": {"rmse_home": 1.734963758115956, "rmse_away": 2.0368125894752884, "n": 36}, "torch": {"rmse_home": 1.7662363812676958, "rmse_away": 2.0842570604400636, "n": 36}, "ens": {"rmse_home": 1.731761221754949, "rmse_away": 2.071367849105309, "n": 36}}

| sport | kind | part | n | events | LL Kalshi ask | LL ens | LL xgb | LL cat | LL torch | n book | LL book open | LL Kalshi (book subset) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NBA | moneyline | wf | 150 | 75 | 0.6161 | 0.6991 | 0.7477 | 0.6758 | 0.7790 | 19 | 0.6382 | 0.5973 |
| NBA | moneyline | forward | 114 | 57 | 0.6589 | 0.6414 | 0.7235 | 0.6809 | 0.6095 | 82 | 0.6759 | 0.6623 |
| NBA | moneyline | all | 264 | 132 | 0.6346 | 0.6742 | 0.7373 | 0.6780 | 0.7058 | 101 | 0.6688 | 0.6501 |
| NBA | spread | wf | 2459 | 75 | 0.4665 | 0.5275 | 0.5337 | 0.5076 | 0.6125 | 463 | 0.5189 | 0.4978 |
| NBA | spread | forward | 1844 | 56 | 0.5016 | 0.5188 | 0.5793 | 0.5337 | 0.5046 | 1581 | 0.5284 | 0.5291 |
| NBA | spread | all | 4303 | 131 | 0.4815 | 0.5238 | 0.5532 | 0.5188 | 0.5663 | 2044 | 0.5263 | 0.5220 |
| NBA | team_total | forward | 20 | 10 | 0.2307 | 0.1762 | 0.1829 | 0.2056 | 0.1945 | 0 | - | - |
| NBA | team_total | all | 20 | 10 | 0.2307 | 0.1762 | 0.1829 | 0.2056 | 0.1945 | 0 | - | - |
| NBA | total | wf | 2175 | 75 | 0.4648 | 0.5090 | 0.5053 | 0.4940 | 0.5997 | 407 | 0.4817 | 0.4616 |
| NBA | total | forward | 1621 | 56 | 0.4761 | 0.4977 | 0.5176 | 0.4960 | 0.5556 | 1406 | 0.4949 | 0.4957 |
| NBA | total | all | 3796 | 131 | 0.4696 | 0.5042 | 0.5105 | 0.4948 | 0.5809 | 1813 | 0.4919 | 0.4880 |
| NHL | moneyline | wf | 200 | 100 | 0.6193 | 0.6913 | 0.6818 | 0.6672 | 0.8062 | 0 | - | - |
| NHL | moneyline | forward | 88 | 44 | 0.7244 | 0.7874 | 0.8252 | 0.7593 | 0.8234 | 0 | - | - |
| NHL | moneyline | all | 288 | 144 | 0.6514 | 0.7207 | 0.7256 | 0.6954 | 0.8115 | 0 | - | - |
| NHL | spread | wf | 400 | 100 | 0.4913 | 0.5513 | 0.5453 | 0.5281 | 0.6411 | 48 | 0.4722 | 0.4688 |
| NHL | spread | forward | 176 | 44 | 0.5764 | 0.6596 | 0.6908 | 0.6307 | 0.6852 | 156 | 0.5575 | 0.5624 |
| NHL | spread | all | 576 | 144 | 0.5173 | 0.5844 | 0.5898 | 0.5594 | 0.6546 | 204 | 0.5374 | 0.5404 |
| NHL | team_total | forward | 6 | 4 | 0.4423 | 0.8328 | 0.8417 | 0.7307 | 0.9475 | 0 | - | - |
| NHL | team_total | all | 6 | 4 | 0.4423 | 0.8328 | 0.8417 | 0.7307 | 0.9475 | 0 | - | - |
| NHL | total | wf | 879 | 100 | 0.4481 | 0.4602 | 0.4598 | 0.4452 | 0.5034 | 95 | 0.4366 | 0.4306 |
| NHL | total | forward | 390 | 44 | 0.3809 | 0.4103 | 0.4554 | 0.4098 | 0.4012 | 309 | 0.4537 | 0.4415 |
| NHL | total | all | 1269 | 144 | 0.4275 | 0.4448 | 0.4584 | 0.4343 | 0.4720 | 404 | 0.4497 | 0.4389 |

## Stage B: cross-market consistency

- snapshots_scanned: 523
- event_snapshots_scanned: 37362
- yes_no: {"pairs": 926772, "crossed_book": 0, "sum_asks_lt_1": 0, "executable_after_fee": 0, "complement_identity_violations": 0}
- winners: {"pairs": 34321, "yes_sum_asks_lt_1": 64, "yes_executable_after_fee": 0, "no_sum_asks_lt_1": 181, "no_executable_after_fee": 0, "mid_sum_dev_gt_3c": 6}
- spread_ladder: {"adjacent_pairs": 357383, "mid_monotonicity_violations": 4748, "executable_after_fee": 0, "asks_inconsistent_before_fee": 1}
- total_ladder: {"adjacent_pairs": 443536, "mid_monotonicity_violations": 5891, "executable_after_fee": 0, "asks_inconsistent_before_fee": 10}
- ml_vs_spread: {"pairs": 359826, "executable_after_fee": 0, "mid_inconsistent_gt_3c": 0}
- team_total_vs_related: {"note": "team-total markets are not present in the pregame snapshot export; evaluated from recorded combo-leg asks only where timestamps coincide (see team_total_recorded)"}
- by_sport: {"NBA": {"event_snapshots": 4745, "executable": 0, "inconsistent": 505}, "NCAAB": {"event_snapshots": 26037, "executable": 0, "inconsistent": 10096}, "NFL": {"event_snapshots": 1344, "executable": 0, "inconsistent": 36}, "NHL": {"event_snapshots": 5236, "executable": 0, "inconsistent": 8}}
- executable_portfolios_distinct: 0
- executable_portfolios_raw: 0
- executable_settlement: {"n_distinct": 0, "n_settled": 0, "mean_realized_profit": null, "n_realized_loss": 0, "mean_locked_profit_expected": null}
- executable_by_type: {}

Executable examples:

Inconsistent but not executable examples:
- {"type": "spread_mid_nonmono", "snapshot_id": "20261203T2010Z", "easier": "KXNBASPREAD-26DEC03CLECHI-CHI22", "harder": "KXNBASPREAD-26DEC03CLECHI-CHI24", "mid_easier": 0.025, "mid_harder": 0.03}
- {"type": "spread_mid_nonmono", "snapshot_id": "20261203T2240Z", "easier": "KXNBASPREAD-26DEC03CLECHI-CHI22", "harder": "KXNBASPREAD-26DEC03CLECHI-CHI24", "mid_easier": 0.025, "mid_harder": 0.03}
- {"type": "spread_mid_nonmono", "snapshot_id": "20261204T1740Z", "easier": "KXNBASPREAD-26DEC05BOSDET-DET24", "harder": "KXNBASPREAD-26DEC05BOSDET-DET26", "mid_easier": 0.04, "mid_harder": 0.045}
- {"type": "spread_mid_nonmono", "snapshot_id": "20261204T1930Z", "easier": "KXNBASPREAD-26DEC05BOSDET-DET24", "harder": "KXNBASPREAD-26DEC05BOSDET-DET26", "mid_easier": 0.04, "mid_harder": 0.045}
- {"type": "spread_mid_nonmono", "snapshot_id": "20261204T2010Z", "easier": "KXNBASPREAD-26DEC05BOSDET-DET24", "harder": "KXNBASPREAD-26DEC05BOSDET-DET26", "mid_easier": 0.04, "mid_harder": 0.045}
- {"type": "total_mid_nonmono", "snapshot_id": "20261204T2230Z", "easier": "KXNBATOTAL-26DEC05BOSDET-235", "harder": "KXNBATOTAL-26DEC05BOSDET-237", "mid_easier": 0.06, "mid_harder": 0.07}
- {"type": "spread_mid_nonmono", "snapshot_id": "20261204T1900Z", "easier": "KXNBASPREAD-26DEC05MEMPOR-MEM21", "harder": "KXNBASPREAD-26DEC05MEMPOR-MEM23", "mid_easier": 0.025, "mid_harder": 0.04}
- {"type": "spread_mid_nonmono", "snapshot_id": "20261204T1930Z", "easier": "KXNBASPREAD-26DEC05MEMPOR-MEM21", "harder": "KXNBASPREAD-26DEC05MEMPOR-MEM23", "mid_easier": 0.025, "mid_harder": 0.035}
- {"type": "spread_mid_nonmono", "snapshot_id": "20261204T2010Z", "easier": "KXNBASPREAD-26DEC05MEMPOR-MEM21", "harder": "KXNBASPREAD-26DEC05MEMPOR-MEM23", "mid_easier": 0.025, "mid_harder": 0.04}
- {"type": "spread_mid_nonmono", "snapshot_id": "20261204T2040Z", "easier": "KXNBASPREAD-26DEC05MEMPOR-MEM21", "harder": "KXNBASPREAD-26DEC05MEMPOR-MEM23", "mid_easier": 0.025, "mid_harder": 0.035}
- {"type": "spread_mid_nonmono", "snapshot_id": "20261204T2100Z", "easier": "KXNBASPREAD-26DEC05MEMPOR-MEM21", "harder": "KXNBASPREAD-26DEC05MEMPOR-MEM23", "mid_easier": 0.025, "mid_harder": 0.03}
- {"type": "spread_mid_nonmono", "snapshot_id": "20261204T2130Z", "easier": "KXNBASPREAD-26DEC05MEMPOR-MEM21", "harder": "KXNBASPREAD-26DEC05MEMPOR-MEM23", "mid_easier": 0.025, "mid_harder": 0.03}
- {"type": "spread_mid_nonmono", "snapshot_id": "20261204T2200Z", "easier": "KXNBASPREAD-26DEC05MEMPOR-MEM21", "harder": "KXNBASPREAD-26DEC05MEMPOR-MEM23", "mid_easier": 0.025, "mid_harder": 0.035}
- {"type": "spread_mid_nonmono", "snapshot_id": "20261204T2230Z", "easier": "KXNBASPREAD-26DEC05MEMPOR-MEM21", "harder": "KXNBASPREAD-26DEC05MEMPOR-MEM23", "mid_easier": 0.025, "mid_harder": 0.035}
- {"type": "spread_mid_nonmono", "snapshot_id": "20261204T2310Z", "easier": "KXNBASPREAD-26DEC05MEMPOR-MEM21", "harder": "KXNBASPREAD-26DEC05MEMPOR-MEM23", "mid_easier": 0.025, "mid_harder": 0.035}

## Stage C: predeclared paper strategies

Predeclared strategies: 34. Status counts: {"REJECT": 28, "PAPER": 6}

| strategy | n | hit | mean price | pnl/contract | WF n | WF t | fwd n | fwd W/L | fwd pnl | fwd t | bonf p | BH q | basis | status | failures |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| S01_model_edge_ge3c_all | 6046 | 0.581 | 0.577 | -0.0089 | 3587 | -2.08 | 2459 | 1484/975 | 0.0142 | 0.49 | 1.000 | 0.694 | snapshot_decision_ask | REJECT | wf_clustered_t<2,forward_clustered_t<3,bonferroni,bh_q |
| S02_model_edge_ge6c_all | 4135 | 0.537 | 0.541 | -0.0178 | 2500 | -2.77 | 1635 | 922/713 | 0.0143 | 0.39 | 1.000 | 0.694 | snapshot_decision_ask | REJECT | wf_clustered_t<2,forward_clustered_t<3,bonferroni,bh_q |
| S03_model_edge_ge3c_moneyline | 400 | 0.450 | 0.460 | -0.0260 | 246 | -2.22 | 154 | 75/79 | 0.0261 | 0.51 | 1.000 | 0.694 | snapshot_decision_ask | REJECT | wf_clustered_t<2,forward_clustered_t<3,bonferroni,bh_q |
| S04_model_edge_ge3c_spread | 2707 | 0.563 | 0.557 | -0.0063 | 1542 | -1.43 | 1165 | 701/464 | 0.0331 | 0.81 | 1.000 | 0.694 | snapshot_decision_ask | REJECT | wf_clustered_t<2,forward_clustered_t<3,bonferroni,bh_q |
| S05_model_edge_ge3c_total | 2916 | 0.612 | 0.610 | -0.0100 | 1796 | -0.45 | 1120 | 688/432 | -0.0090 | -0.23 | 1.000 | 0.915 | snapshot_decision_ask | REJECT | wf_clustered_t<2,forward_clustered_t<3,bonferroni,bh_q,forward_ev<=0 |
| S06_model_edge_ge3c_yes | 2077 | 0.496 | 0.464 | 0.0199 | 1250 | 0.30 | 827 | 416/411 | 0.0355 | 0.84 | 1.000 | 0.694 | snapshot_decision_ask | PAPER | wf_clustered_t<2,forward_clustered_t<3,bonferroni,bh_q |
| S07_model_edge_ge3c_no | 3969 | 0.625 | 0.637 | -0.0240 | 2337 | -2.59 | 1632 | 1068/564 | 0.0034 | 0.10 | 1.000 | 0.746 | snapshot_decision_ask | REJECT | wf_clustered_t<2,forward_clustered_t<3,bonferroni,bh_q |
| S08_model_edge_ge3c_ask_20_60 | 2343 | 0.417 | 0.412 | -0.0107 | 1413 | -1.41 | 930 | 417/513 | 0.0202 | 0.48 | 1.000 | 0.694 | snapshot_decision_ask | REJECT | wf_clustered_t<2,forward_clustered_t<3,bonferroni,bh_q |
| S09_model_edge_ge3c_ask_60_90 | 2567 | 0.776 | 0.764 | -0.0003 | 1525 | -0.78 | 1042 | 833/209 | 0.0234 | 0.76 | 1.000 | 0.694 | snapshot_decision_ask | REJECT | wf_clustered_t<2,forward_clustered_t<3,bonferroni,bh_q |
| S10_xgb_edge_ge4c | 6027 | 0.556 | 0.561 | -0.0180 | 3536 | -0.61 | 2491 | 1362/1129 | -0.0248 | -0.90 | 1.000 | 1.000 | snapshot_decision_ask | REJECT | wf_clustered_t<2,forward_clustered_t<3,bonferroni,bh_q,forward_ev<=0 |
| S11_cat_edge_ge4c | 4555 | 0.517 | 0.512 | -0.0079 | 2806 | -1.00 | 1749 | 924/825 | 0.0089 | 0.23 | 1.000 | 0.730 | snapshot_decision_ask | REJECT | wf_clustered_t<2,forward_clustered_t<3,bonferroni,bh_q |
| S12_torch_edge_ge4c | 6854 | 0.529 | 0.525 | -0.0087 | 4256 | -2.13 | 2598 | 1520/1078 | 0.0422 | 1.47 | 1.000 | 0.694 | snapshot_decision_ask | REJECT | wf_clustered_t<2,forward_clustered_t<3,bonferroni,bh_q |
| S13_all_models_agree_edge_ge2c | 2995 | 0.572 | 0.583 | -0.0240 | 1845 | -2.76 | 1150 | 702/448 | 0.0224 | 0.48 | 1.000 | 0.694 | snapshot_decision_ask | REJECT | wf_clustered_t<2,forward_clustered_t<3,bonferroni,bh_q |
| S14_book_open_edge_ge3c | 714 | 0.290 | 0.279 | -0.0003 | 169 | -5.65 | 545 | 186/359 | 0.0553 | 0.75 | 1.000 | 0.694 | snapshot_decision_ask | REJECT | wf_clustered_t<2,forward_clustered_t<3,bonferroni,bh_q |
| S15_book_open_edge_ge5c | 293 | 0.365 | 0.310 | 0.0424 | 82 | -6.32 | 211 | 96/115 | 0.1357 | 1.24 | 1.000 | 0.694 | snapshot_decision_ask | PAPER | wf_clustered_t<2,forward_clustered_t<3,bonferroni,bh_q |
| S16_model_book_blend_edge_ge3c | 4868 | 0.535 | 0.541 | -0.0192 | 3362 | -2.28 | 1506 | 773/733 | 0.0129 | 0.34 | 1.000 | 0.694 | snapshot_decision_ask | REJECT | wf_clustered_t<2,forward_clustered_t<3,bonferroni,bh_q |
| S17_model_and_book_agree_edge_ge2c | 402 | 0.348 | 0.331 | 0.0045 | 86 | -9.58 | 316 | 122/194 | 0.0458 | 0.59 | 1.000 | 0.694 | snapshot_decision_ask | PAPER | wf_clustered_t<2,forward_clustered_t<3,bonferroni,bh_q |
| S18_model_edge_ge3c_NBA | 4846 | 0.577 | 0.568 | -0.0036 | 2744 | -1.91 | 2102 | 1280/822 | 0.0259 | 0.78 | 1.000 | 0.694 | snapshot_decision_ask | REJECT | wf_clustered_t<2,forward_clustered_t<3,bonferroni,bh_q |
| S19_model_edge_ge3c_NHL | 1200 | 0.598 | 0.616 | -0.0304 | 843 | -0.81 | 357 | 204/153 | -0.0547 | -2.96 | 1.000 | 1.000 | snapshot_decision_ask | REJECT | wf_clustered_t<2,forward_clustered_t<3,bonferroni,bh_q,forward_ev<=0 |
| S20_fade_model_disagrees_big | 1384 | 0.514 | 0.510 | -0.0129 | 853 | -1.38 | 531 | 290/241 | 0.0204 | 0.39 | 1.000 | 0.694 | snapshot_decision_ask | REJECT | wf_clustered_t<2,forward_clustered_t<3,bonferroni,bh_q |
| S21_home_ml_model_edge_ge3c | 204 | 0.426 | 0.447 | -0.0363 | 125 | -1.22 | 79 | 34/45 | -0.0215 | -0.39 | 1.000 | 0.922 | snapshot_decision_ask | REJECT | wf_clustered_t<2,forward_clustered_t<3,bonferroni,bh_q,forward_ev<=0 |
| S22_under_total_model_edge_ge3c | 1795 | 0.586 | 0.610 | -0.0355 | 1091 | -1.69 | 704 | 418/286 | -0.0297 | -0.62 | 1.000 | 0.997 | snapshot_decision_ask | REJECT | wf_clustered_t<2,forward_clustered_t<3,bonferroni,bh_q,forward_ev<=0 |
| S23_team_total_model_edge_ge3c | 23 | 1.000 | 0.878 | 0.1147 | 3 | - | 20 | 20/0 | 0.1160 | 16.61 | 0.000 | 0.000 | recorded_combo_leg_ask | PAPER | forward_n<50,forward_losses<3,wf_clustered_t<2 |
| S24_market_baseline_all_yes_mid | 2045 | 0.497 | 0.486 | -0.0062 | 1262 | 0.34 | 783 | 372/411 | -0.0293 | -1.13 | 1.000 | 1.000 | snapshot_decision_ask | REJECT | wf_clustered_t<2,forward_clustered_t<3,bonferroni,bh_q,forward_ev<=0 |
| P01_2leg_team_team_diff_game_model_edge | 5305 | 0.307 | 0.344 | -0.0495 | 3352 | -6.89 | 1953 | 586/1367 | -0.0417 | -3.98 | 1.000 | 1.000 | product_of_asks_APPROX | REJECT | wf_clustered_t<2,forward_clustered_t<3,bonferroni,bh_q,forward_ev<=0 |
| P02_2leg_team_team_diff_game_market_fav | 3423 | 0.452 | 0.467 | -0.0324 | 2265 | -2.58 | 1158 | 506/652 | -0.0457 | -3.22 | 1.000 | 1.000 | product_of_asks_APPROX | REJECT | wf_clustered_t<2,forward_clustered_t<3,bonferroni,bh_q,forward_ev<=0 |
| P03_2leg_same_game_ml_total_joint_edge | 97 | 0.144 | 0.180 | -0.0458 | 57 | -1.62 | 40 | 7/33 | -0.0119 | -0.33 | 1.000 | 0.921 | product_of_asks_APPROX | REJECT | forward_n<50,wf_clustered_t<2,forward_clustered_t<3,bonferroni,bh_q,forward_ev<=0 |
| P04_2leg_same_game_spread_total_joint_edge | 62 | 0.242 | 0.224 | 0.0056 | 39 | -0.01 | 23 | 6/17 | 0.0166 | 0.18 | 1.000 | 0.730 | product_of_asks_APPROX | PAPER | forward_n<50,wf_clustered_t<2,forward_clustered_t<3,bonferroni,bh_q |
| P10_2leg_same_game_ml_spread_joint | 35 | 0.314 | 0.165 | 0.1399 | 21 | 0.84 | 14 | 5/9 | 0.1783 | 1.34 | 1.000 | 0.694 | product_of_asks_APPROX | PAPER | forward_n<50,wf_clustered_t<2,forward_clustered_t<3,bonferroni,bh_q |
| P05_2leg_team_prop_model_team | 614 | 0.406 | 0.417 | -0.0252 | 371 | -1.76 | 243 | 104/139 | 0.0354 | 0.67 | 1.000 | 0.694 | product_of_asks_APPROX_independence | REJECT | wf_clustered_t<2,forward_clustered_t<3,bonferroni,bh_q |
| P06_2leg_team_prop_fav_team | 605 | 0.463 | 0.552 | -0.1059 | 356 | -5.03 | 249 | 124/125 | -0.0663 | -2.69 | 1.000 | 1.000 | product_of_asks_APPROX_independence | REJECT | wf_clustered_t<2,forward_clustered_t<3,bonferroni,bh_q,forward_ev<=0 |
| P08_2leg_team_prop_book_team | 222 | 0.153 | 0.169 | -0.0246 | 57 | 0.03 | 165 | 25/140 | -0.0336 | -1.76 | 1.000 | 1.000 | product_of_asks_APPROX_independence | REJECT | wf_clustered_t<2,forward_clustered_t<3,bonferroni,bh_q,forward_ev<=0 |
| P07_3leg_team_diff_games_model_edge | 22819 | 0.167 | 0.185 | -0.0263 | 14725 | -5.11 | 8094 | 1353/6741 | -0.0198 | -2.54 | 1.000 | 1.000 | product_of_asks_APPROX | REJECT | wf_clustered_t<2,forward_clustered_t<3,bonferroni,bh_q,forward_ev<=0 |
| P09_real_combos_with_team_legs | 170 | 0.006 | 0.025 | -0.0209 | 118 | -5.17 | 52 | 0/52 | -0.0169 | -2.95 | 1.000 | 1.000 | actual_combo_price | REJECT | forward_wins<3,wf_clustered_t<2,forward_clustered_t<3,bonferroni,bh_q,forward_ev<=0 |

NCAAB shadow: {"settled_side_rows": 8234, "events": 180, "note": "NCAAB shadow-only; no team-score model (no NCAAB score history matched); excluded from promotion"}

## Stage D: Monte Carlo

Total trials 5999842 (target 6000000), dummy trials 0.

- P01_2leg_team_team_diff_game_model_edge: {"type": "game_cluster_bootstrap_realized_pnl", "trials": 105883, "clusters": 1954, "mean": -0.04952317848801613, "p05": -0.059884607791900635, "p95": -0.039174314588308334, "prob_positive": 0.0}
- P02_2leg_team_team_diff_game_market_fav: {"type": "game_cluster_bootstrap_realized_pnl", "trials": 105883, "clusters": 2202, "mean": -0.032400745898485184, "p05": -0.04579724371433258, "p95": -0.01906784623861313, "prob_positive": 2.8333161026239395e-05}
- P03_2leg_same_game_ml_total_joint_edge: {"type": "game_cluster_bootstrap_realized_pnl", "trials": 105883, "clusters": 97, "mean": -0.045826543122529984, "p05": -0.1022891253232956, "p95": 0.014661435969173908, "prob_positive": 0.10260381549596786}
- P04_2leg_same_game_spread_total_joint_edge: {"type": "game_cluster_bootstrap_realized_pnl", "trials": 105883, "clusters": 62, "mean": 0.005946480203419924, "p05": -0.07969930022954941, "p95": 0.09987401962280273, "prob_positive": 0.5431938767433167}
- P05_2leg_team_prop_model_team: {"type": "game_cluster_bootstrap_realized_pnl", "trials": 105883, "clusters": 117, "mean": -0.025234907865524292, "p05": -0.07323022186756134, "p95": 0.023025866597890854, "prob_positive": 0.19365714490413666}
- P06_2leg_team_prop_fav_team: {"type": "game_cluster_bootstrap_realized_pnl", "trials": 105883, "clusters": 117, "mean": -0.10578574240207672, "p05": -0.15080077946186066, "p95": -0.060237519443035126, "prob_positive": 4.722193261841312e-05}
- P07_3leg_team_diff_games_model_edge: {"type": "game_cluster_bootstrap_realized_pnl", "trials": 105883, "clusters": 1696, "mean": -0.026361819356679916, "p05": -0.03405945003032684, "p95": -0.018642427399754524, "prob_positive": 0.0}
- P08_2leg_team_prop_book_team: {"type": "game_cluster_bootstrap_realized_pnl", "trials": 105883, "clusters": 67, "mean": -0.02413262240588665, "p05": -0.07906798273324966, "p95": 0.03619492053985596, "prob_positive": 0.2392829805612564}
- P09_real_combos_with_team_legs: {"type": "game_cluster_bootstrap_realized_pnl", "trials": 105883, "clusters": 90, "mean": -0.020918533205986023, "p05": -0.030924206599593163, "p95": -0.01222610380500555, "prob_positive": 0.0}
- P10_2leg_same_game_ml_spread_joint: {"type": "game_cluster_bootstrap_realized_pnl", "trials": 105883, "clusters": 35, "mean": 0.14035455882549286, "p05": 0.014987965114414692, "p95": 0.2742411494255066, "prob_positive": 0.9652068614959717}
- S01_model_edge_ge3c_all: {"type": "game_cluster_bootstrap_realized_pnl", "trials": 105883, "clusters": 274, "mean": -0.008952091448009014, "p05": -0.0395367331802845, "p95": 0.021397460252046585, "prob_positive": 0.31618863344192505}
- S02_model_edge_ge6c_all: {"type": "game_cluster_bootstrap_realized_pnl", "trials": 105883, "clusters": 266, "mean": -0.017887979745864868, "p05": -0.056031547486782074, "p95": 0.019953016191720963, "prob_positive": 0.22026199102401733}
- S03_model_edge_ge3c_moneyline: {"type": "game_cluster_bootstrap_realized_pnl", "trials": 105883, "clusters": 243, "mean": -0.02603968419134617, "p05": -0.07285327464342117, "p95": 0.020968252792954445, "prob_positive": 0.1806238889694214}
- S04_model_edge_ge3c_spread: {"type": "game_cluster_bootstrap_realized_pnl", "trials": 105883, "clusters": 255, "mean": -0.006388077512383461, "p05": -0.05270472541451454, "p95": 0.03952174261212349, "prob_positive": 0.41161471605300903}
- S05_model_edge_ge3c_total: {"type": "game_cluster_bootstrap_realized_pnl", "trials": 105883, "clusters": 270, "mean": -0.009861137717962265, "p05": -0.04814760759472847, "p95": 0.028070880100131035, "prob_positive": 0.3361446261405945}
- S06_model_edge_ge3c_yes: {"type": "game_cluster_bootstrap_realized_pnl", "trials": 105883, "clusters": 209, "mean": 0.020023634657263756, "p05": -0.022266773506999016, "p95": 0.061937592923641205, "prob_positive": 0.7831096649169922}
- S07_model_edge_ge3c_no: {"type": "game_cluster_bootstrap_realized_pnl", "trials": 105883, "clusters": 267, "mean": -0.0242280475795269, "p05": -0.061248332262039185, "p95": 0.011834431439638138, "prob_positive": 0.1359802782535553}
- S08_model_edge_ge3c_ask_20_60: {"type": "game_cluster_bootstrap_realized_pnl", "trials": 105883, "clusters": 270, "mean": -0.010664836503565311, "p05": -0.05303625762462616, "p95": 0.03232196345925331, "prob_positive": 0.33833572268486023}
- S09_model_edge_ge3c_ask_60_90: {"type": "game_cluster_bootstrap_realized_pnl", "trials": 105883, "clusters": 273, "mean": -0.0003478411817923188, "p05": -0.033728428184986115, "p95": 0.03197856992483139, "prob_positive": 0.5002124905586243}
- S10_xgb_edge_ge4c: {"type": "game_cluster_bootstrap_realized_pnl", "trials": 105883, "clusters": 276, "mean": -0.01808769442141056, "p05": -0.04793832078576088, "p95": 0.011509685777127743, "prob_positive": 0.15720181167125702}
- S11_cat_edge_ge4c: {"type": "game_cluster_bootstrap_realized_pnl", "trials": 105883, "clusters": 263, "mean": -0.007967695593833923, "p05": -0.04544634371995926, "p95": 0.02910320647060871, "prob_positive": 0.36401498317718506}
- S12_torch_edge_ge4c: {"type": "game_cluster_bootstrap_realized_pnl", "trials": 105883, "clusters": 274, "mean": -0.008658738806843758, "p05": -0.03825979679822922, "p95": 0.020865119993686676, "prob_positive": 0.3173030614852905}
- S13_all_models_agree_edge_ge2c: {"type": "game_cluster_bootstrap_realized_pnl", "trials": 105883, "clusters": 218, "mean": -0.024168245494365692, "p05": -0.06903596967458725, "p95": 0.020247923210263252, "prob_positive": 0.18609219789505005}
- S14_book_open_edge_ge3c: {"type": "game_cluster_bootstrap_realized_pnl", "trials": 105883, "clusters": 94, "mean": -0.0008634493569843471, "p05": -0.07280269265174866, "p95": 0.07489562034606934, "prob_positive": 0.4826742708683014}
- S15_book_open_edge_ge5c: {"type": "game_cluster_bootstrap_realized_pnl", "trials": 105883, "clusters": 32, "mean": 0.04356508329510689, "p05": -0.07189805805683136, "p95": 0.16971367597579956, "prob_positive": 0.7140050530433655}
- S16_model_book_blend_edge_ge3c: {"type": "game_cluster_bootstrap_realized_pnl", "trials": 105883, "clusters": 265, "mean": -0.019092373549938202, "p05": -0.05362429469823837, "p95": 0.015515057370066643, "prob_positive": 0.18037834763526917}
- S17_model_and_book_agree_edge_ge2c: {"type": "game_cluster_bootstrap_realized_pnl", "trials": 105883, "clusters": 65, "mean": 0.004288356751203537, "p05": -0.09553204476833344, "p95": 0.1066504567861557, "prob_positive": 0.5223596096038818}
- S18_model_edge_ge3c_NBA: {"type": "game_cluster_bootstrap_realized_pnl", "trials": 105883, "clusters": 130, "mean": -0.003581924829632044, "p05": -0.04128021374344826, "p95": 0.033709678798913956, "prob_positive": 0.4407978653907776}
- S19_model_edge_ge3c_NHL: {"type": "game_cluster_bootstrap_realized_pnl", "trials": 105883, "clusters": 144, "mean": -0.030446385964751244, "p05": -0.06265632063150406, "p95": 0.0016803861362859607, "prob_positive": 0.05949019268155098}
- S20_fade_model_disagrees_big: {"type": "game_cluster_bootstrap_realized_pnl", "trials": 105883, "clusters": 239, "mean": -0.01271657831966877, "p05": -0.06559858471155167, "p95": 0.04039408266544342, "prob_positive": 0.3470528721809387}
- S21_home_ml_model_edge_ge3c: {"type": "game_cluster_bootstrap_realized_pnl", "trials": 105883, "clusters": 204, "mean": -0.03620781749486923, "p05": -0.09064566344022751, "p95": 0.018530257046222687, "prob_positive": 0.1373780518770218}
- S22_under_total_model_edge_ge3c: {"type": "game_cluster_bootstrap_realized_pnl", "trials": 105883, "clusters": 166, "mean": -0.035513702780008316, "p05": -0.08216046541929245, "p95": 0.011336962692439556, "prob_positive": 0.10658934712409973}
- S23_team_total_model_edge_ge3c: {"type": "game_cluster_bootstrap_realized_pnl", "trials": 105883, "clusters": 10, "mean": 0.11445775628089905, "p05": 0.10441817343235016, "p95": 0.1244296133518219, "prob_positive": 1.0}
- S24_market_baseline_all_yes_mid: {"type": "game_cluster_bootstrap_realized_pnl", "trials": 105883, "clusters": 294, "mean": -0.0062491148710250854, "p05": -0.03682588040828705, "p95": 0.024313434958457947, "prob_positive": 0.3679438531398773}
- simulation: {"type": "correlated_bivariate_normal_score_simulation_real_settled_legs", "events": 276, "sims_per_event": 8695, "trials": 2399820, "legs": 21047, "mean_sim_p": 0.5008743738483529, "realized_hit": 0.5011640613864209, "mean_kalshi_ask": 0.509363567516464, "logloss_sim": 0.5185632027403949, "logloss_kalshi_ask": 0.4821041288112279, "sim_edge_ge3c_informational": {"n": 6044, "pnl_per_contract": -0.006558921378548092, "hit": 0.5814030443414957}}

## Notes

- Decision snapshot per event: snapshot with minutes_to_tip closest to 60 (prefer 15..360 min pregame).
- Sportsbook combination uses book ladders only when the book snapshot precedes the Kalshi decision snapshot; closing book snapshots are ~5 min pre-tip (after decision) and are not used.
- Model probabilities from bivariate normal joint scores with continuity correction; residual sd/cov from in-sample residuals inflated by sqrt(n/(n-p)).
- Constructed parlays priced at product of leg asks: APPROXIMATION (no combo quote exists). Real combos with team legs use actual combo price 1/multiplier.
- Executable arbitrage requires buying every leg at its recorded ask with fee 0.07*P*(1-P) per leg; midpoint monotonicity violations are reported as inconsistent-but-not-executable.
- NCAAB shadow-only. Forward window: game date >= 2026-12-18 and < 2026-12-27. Walk-forward strictly chronological; training games strictly earlier than test block start.
- MC: game-cluster bootstrap of realized PnL per strategy plus correlated bivariate-normal score simulation on real settled legs; no dummy trials.
- Home/away for NBA/NHL from box scores; when a snapshot event has no box match, ticker order away-then-home is assumed (verified on finals).
