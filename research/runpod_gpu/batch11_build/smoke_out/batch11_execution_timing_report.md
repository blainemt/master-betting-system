# Batch 11 (batch11_v1): Execution Timing, Adverse Selection & Execution Prices

Generated 2026-12-27 09:19:30 PT. Script SHA-256 `bf0f3f940c752e8461e70100c0bed0103cd615405c59edf90cfd74781fb5c166`. Research/paper only. Smoke=True.
Runtime 85.0 s. GPU: NVIDIA RTX 2000 Ada Generation device=cuda.

## Holdout audit (all inputs < 2026-12-27)

| input | rows before | rows after | min date | max date |
|---|---|---|---|---|
| kalshi_combo_legs | 17881 | 17841 | 2026-09-23 | 2026-12-26 |
| real_ticket_legs_export | 18553 | 18523 | 2026-09-23 | 2026-12-26 |
| legs_all_jsonl | 8440 | 8440 | 2026-12-01 | 2026-12-25 |
| kalshi_pregame_snapshots | 3028906 | 3028906 | 2026-12-03 | 2026-12-26 |
| real_tickets_export | 579 | 574 | 2026-09-26 | 2026-12-26 |

## Coverage

```
{
 "exclusions": {
  "tickets_total": 555,
  "tickets_excluded": 2,
  "leg_ask_sources": {
   "side_ask": 14458,
   "nan": 2750,
   "same_market_other_ticket": 622,
   "export_fill_price": 11
  },
  "legs_with_placement_time": 17207,
  "legs_with_lead_h": 7424
 },
 "graded_leg_rows": 14421,
 "unique_legs": 7868,
 "unique_legs_by_sport": {
  "NBA": 4943,
  "NHL": 1335,
  "NFL": 857,
  "NCAAB": 680,
  "NCAAF": 53
 },
 "legs_with_snapshot_market": 3814,
 "legs_with_entry_snapshot": 3780,
 "legs_with_later_snapshot": 2789,
 "protected_legs": 830,
 "protected_legs_with_base_proxy_snapshot": 686,
 "legs_with_recorded_no_ask_at_entry": 3780,
 "legs_with_lead_time": 4646,
 "legs_in_game_entry": 586,
 "snapshot_rows": 2993170,
 "snapshot_tickers": 68103,
 "snapshot_range": [
  "2026-12-03 06:10:00+00:00",
  "2026-12-26 17:00:00+00:00"
 ]
}
```

## Stage 1: outcomes by timing and price movement

### by_lead_time

| group | n | hit | mean ask | EV/contract after fee | ROI on cost | protected share |
|---|---|---|---|---|---|---|
| in_game(<0h) | 594 | 0.8468 | 0.8792 | -0.0396 | -0.0446 | 0.1650 |
| 0-0.5h | 565 | 0.8761 | 0.8863 | -0.0170 | -0.0190 | 0.0920 |
| 0.5-2h | 1687 | 0.8714 | 0.8698 | -0.0058 | -0.0067 | 0.1334 |
| 2-6h | 1502 | 0.8529 | 0.8670 | -0.0219 | -0.0250 | 0.1718 |
| 6-24h | 284 | 0.8204 | 0.8403 | -0.0289 | -0.0340 | 0.2711 |
| >=24h | 14 | 0.8571 | 0.8064 | 0.0398 | 0.0487 | 0.2143 |
| unknown | 3222 | 0.8371 | 0.8325 | -0.0043 | -0.0051 | 0.0363 |

### protected_by_lead_time

| group | n | hit | mean ask | EV/contract after fee | ROI on cost | protected share |
|---|---|---|---|---|---|---|
| protected|in_game(<0h) | 98 | 0.7755 | 0.8931 | -0.1240 | -0.1378 | 1.0000 |
| protected|0-0.5h | 52 | 0.8654 | 0.9021 | -0.0426 | -0.0469 | 1.0000 |
| protected|0.5-2h | 225 | 0.8711 | 0.8971 | -0.0322 | -0.0356 | 1.0000 |
| protected|2-6h | 258 | 0.8333 | 0.8737 | -0.0478 | -0.0543 | 1.0000 |
| protected|6-24h | 77 | 0.7922 | 0.8625 | -0.0784 | -0.0900 | 1.0000 |
| protected|>=24h | 3 | 1.0000 | 0.8033 | 0.1856 | 0.2279 | 1.0000 |
| protected|unknown | 117 | 0.7521 | 0.8511 | -0.1068 | -0.1244 | 1.0000 |

### by_entry_type

| group | n | hit | mean ask | EV/contract after fee | ROI on cost | protected share |
|---|---|---|---|---|---|---|
| in_game_entry | 515 | 0.8388 | 0.8785 | -0.0469 | -0.0529 | 0.1903 |
| pregame_entry | 3596 | 0.8707 | 0.8712 | -0.0080 | -0.0091 | 0.1763 |
| entry_type_unknown | 3077 | 0.8339 | 0.8316 | -0.0065 | -0.0077 | 0.0318 |
| ncaab_shadow_only | 680 | 0.8265 | 0.8540 | -0.0357 | -0.0415 | 0.0000 |

### by_price_movement

| group | n | hit | mean ask | EV/contract after fee | ROI on cost | protected share |
|---|---|---|---|---|---|---|
| adverse_move_ask_down_gt_1c | 386 | 0.8212 | 0.8589 | -0.0458 | -0.0529 | 0.2746 |
| flat_within_1c | 2023 | 0.8764 | 0.8846 | -0.0151 | -0.0169 | 0.2056 |
| favorable_move_ask_up_gt_1c | 823 | 0.8761 | 0.8725 | -0.0040 | -0.0046 | 0.1920 |

Protected 80-95c: {"group": "protected_80_95", "n": 682, "hit": 0.8255131964809385, "mean_ask": 0.8820161290322582, "ev_after_fee_per_contract": -0.0636520956744868, "roi_on_cost": -0.07158634759594336, "protected_share": 1.0, "n_games": 49}

High-prob 80-95c: {"group": "high_prob_80_95", "n": 5445, "hit": 0.8806244260789715, "mean_ask": 0.8835968778696052, "ev_after_fee_per_contract": -0.010048895454545457, "roi_on_cost": -0.011282358202044011, "protected_share": 0.12525252525252525, "n_games": 486}

## Stage 2: GPU walk-forward models

Bust model: {"folds": [{"fold": 0, "train": 1170, "test": 3002, "start": "2026-11-15", "end": "2026-12-08", "test_target_rate": 0.8377748167888075}, {"fold": 1, "train": 4172, "test": 3696, "start": "2026-12-09", "end": "2026-12-26", "test_target_rate": 0.8690476190476191}], "scores": {"main_ex_ncaab": {"n": 6046, "hit": 0.8580879920608667, "brier_ask": 0.11476920691366191, "brier_xgb": 0.11906890170185573, "brier_cat": 0.1169337124040501, "brier_torch": 0.20253722329838098, "brier_ens": 0.12690433400482373, "logloss_ask": 0.3819056856103896, "logloss_ens": 0.41077006767685836}, "protected": {"n": 817, "hit": 0.8261933904528764, "brier_ask": 0.13649638922888616, "brier_xgb": 0.13992619760428993, "brier_cat": 0.13566340135533858, "brier_torch": 0.13344318471826286, "brier_ens": 0.13502793454555834, "logloss_ask": 0.437559440718714, "logloss_ens": 0.432162868120961}, "forward": {"n": 2326, "hit": 0.8658641444539983, "brier_ask": 0.11152253869303526, "brier_xgb": 0.11345981041075902, "brier_cat": 0.112472163263991, "brier_torch": 0.11069762470253196, "brier_ens": 0.11156964320672078, "logloss_ask": 0.37402346012957627, "logloss_ens": 0.374729599419245}, "ncaab_shadow_only": {"n": 652, "hit": 0.8266871165644172, "brier_ask": 0.1354627300613497, "brier_xgb": 0.13968791140474757, "brier_cat": 0.13938008507737368, "brier_torch": 0.6173194717413485, "brier_ens": 0.18814980684890895, "logloss_ask": 0.43484968635302873, "logloss_ens": 0.5586964632422127}}}

Adverse-move model: {"folds": [{"fold": 0, "train": 703, "test": 810, "start": "2026-12-10", "end": "2026-12-17", "test_target_rate": 0.12839506172839507}, {"fold": 1, "train": 1513, "test": 1261, "start": "2026-12-18", "end": "2026-12-25", "test_target_rate": 0.1950832672482157}], "scores": {"legs_with_post_entry_path": 2774, "oos_n": 2071, "adverse_rate": 0.16900048285852245, "brier_xgb": 0.1297983401679266, "brier_cat": 0.1273337643914878, "brier_torch": 0.15544911751326326, "brier_ens": 0.13091881640719155, "brier_baserate": 0.14043931965210874, "bust_rate_top_quartile_pred_adverse": 0.18725868725868722, "bust_rate_all": 0.13037180106228874}}

Features: ask, logit_ask, lead_h_fill, has_lead, in_game_fill, prot, is_no, snap_found, snap_proxy, entry_snap_ask_fill, snap_minus_entry_ask, snap_spread_fill, move_first_to_entry_fill, has_path, b08_bust_fill, has_b08, sp_NBA, sp_NFL, sp_NHL, sp_NCAAB, sp_NCAAF, sp_MLB

## Stage 3: predeclared execution strategies (legs)

| strategy | n | hit | mean price | PnL/contract | ROI on cost | fwd n | fwd W/L | fwd PnL | fwd t | real price | status |
|---|---|---|---|---|---|---|---|---|---|---|---|
| S0_buy_at_original_time | 7188 | 0.8527 | 0.8548 | -0.0101 | -0.0118 | 2326 | 2014/312 | -0.0245 | -3.87 | True | REJECT |
| S1_wait_later_pregame_snapshot | 2337 | 0.8656 | 0.8735 | -0.0153 | -0.0174 | 1226 | 1073/153 | -0.0142 | -2.03 | True | REJECT |
| S1_baseline_same_legs_original | 2337 | 0.8656 | 0.8735 | -0.0153 | -0.0174 | 1226 | 1073/153 | -0.0174 | -2.62 | True | REJECT |
| S2_limit_minus_1c | 922 | 0.8351 | 0.8606 | -0.0335 | -0.0386 | 630 | 533/97 | -0.0315 | -3.22 | True | REJECT |
| S2_baseline_same_legs_original_off1c | 922 | 0.8351 | 0.8706 | -0.0430 | -0.0490 | 630 | 533/97 | -0.0410 | -4.20 | True | REJECT |
| S2_limit_minus_2c | 379 | 0.8549 | 0.8512 | -0.0049 | -0.0057 | 330 | 282/48 | -0.0092 | -0.50 | True | REJECT |
| S2_baseline_same_legs_original_off2c | 379 | 0.8549 | 0.8712 | -0.0239 | -0.0272 | 330 | 282/48 | -0.0282 | -1.53 | True | REJECT |
| S2_limit_minus_3c | 162 | 0.8395 | 0.8341 | -0.0040 | -0.0048 | 148 | 123/25 | -0.0125 | -0.47 | True | REJECT |
| S2_baseline_same_legs_original_off3c | 162 | 0.8395 | 0.8641 | -0.0326 | -0.0373 | 148 | 123/25 | -0.0410 | -1.53 | True | REJECT |
| S3_buy_NO_protected_recorded_no_ask | 568 | 0.1444 | 0.1454 | -0.0094 | -0.0609 | 568 | 82/486 | -0.0094 | -1.15 | True | REJECT |
| S3_buy_NO_protected_hypothetical_1_minus_bid | 106 | 0.2358 | 0.1262 | 0.1022 | 0.7643 | 93 | 23/70 | 0.1137 | 2.06 | False | REJECT |

## Stage 4: real combos, price paid vs prod(leg asks); shortening/splitting

```
{
 "tickets_with_paid_price_and_full_leg_asks": 409,
 "realized_all_hit": 0.017114914425427872,
 "mean_price_paid": 0.041605746448093325,
 "mean_prod_leg_asks": 0.04205786700091859,
 "median_paid_over_prod": 1.5547742045025537,
 "share_paid_above_prod": 0.8777506112469438,
 "mean_fee_paid_per_contract": 0.0019693828612111297,
 "roi_at_paid_price": -0.9493713898986926,
 "roi_at_prod_leg_asks": -0.945123485544255,
 "by_leg_count": [
  {
   "leg_bin": "[1, 3)",
   "n": 3,
   "wins": 1,
   "realized": 0.3333333333333333,
   "mean_paid": 0.465141486109012,
   "mean_prod_ask": 0.45170000000000005,
   "median_paid_over_prod": 1.0435085135424707
  },
  {
   "leg_bin": "[17, 33)",
   "n": 119,
   "wins": 2,
   "realized": 0.01680672268907563,
   "mean_paid": 0.02953596756146744,
   "mean_prod_ask": 0.03175799372416619,
   "median_paid_over_prod": 1.5632133456673423
  },
  {
   "leg_bin": "[3, 5)",
   "n": 7,
   "wins": 1,
   "realized": 0.14285714285714285,
   "mean_paid": 0.18121738085238095,
   "mean_prod_ask": 0.16516536857142855,
   "median_paid_over_prod": 1.1266565925901313
  },
  {
   "leg_bin": "[33, 200)",
   "n": 204,
   "wins": 0,
   "realized": 0.0,
   "mean_paid": 0.012461013572120271,
   "mean_prod_ask": 0.009509121175086246,
   "median_paid_over_prod": 1.9060948427923265
  },
  {
   "leg_bin": "[5, 9)",
   "n": 10,
   "wins": 1,
   "realized": 0.1,
   "mean_paid": 0.38305337508037046,
   "mean_prod_ask": 0.4121495345737749,
   "median_paid_over_prod": 1.0098155541099043
  },
  {
   "leg_bin": "[9, 17)",
   "n": 66,
   "wins": 2,
   "realized": 0.030303030303030304,
   "mean_paid": 0.06765823505523641,
   "mean_prod_ask": 0.0734826167385543,
   "median_paid_over_prod": 1.1439438530153414
  }
 ]
}
```

| mode | k | scope | tickets | wins | realized | mean price approx | ROI after fee | t | fwd n | fwd ROI |
|---|---|---|---|---|---|---|---|---|---|---|
| random_subset | 2 | all | 1230 | 838 | 0.6813 | 0.6958 | -0.0001 | -0.00 | 330 | -0.0847 |
| random_subset | 2 | ex_ncaab | 1046 | 725 | 0.6931 | 0.6939 | 0.0295 | 0.69 | 326 | -0.0846 |
| random_subset | 2 | orig_long_ge8 | 1179 | 814 | 0.6904 | 0.7028 | -0.0248 | -1.06 | 327 | -0.0841 |
| random_subset | 3 | all | 1224 | 693 | 0.5662 | 0.5895 | -0.0677 | -2.18 | 329 | -0.1063 |
| random_subset | 3 | ex_ncaab | 1024 | 584 | 0.5703 | 0.5857 | -0.0477 | -1.41 | 321 | -0.1096 |
| random_subset | 3 | orig_long_ge8 | 1179 | 675 | 0.5725 | 0.5956 | -0.0581 | -1.87 | 326 | -0.1022 |
| random_subset | 4 | all | 1212 | 551 | 0.4546 | 0.5076 | -0.1220 | -2.51 | 329 | -0.1312 |
| random_subset | 4 | ex_ncaab | 982 | 451 | 0.4593 | 0.5039 | -0.0982 | -1.70 | 319 | -0.1455 |
| random_subset | 4 | orig_long_ge8 | 1179 | 540 | 0.4580 | 0.5092 | -0.1184 | -2.42 | 326 | -0.1281 |
| split_chunks | 2 | all | 20451 | 14855 | 0.7264 | 0.7469 | -0.0447 | -5.88 | 6742 | -0.0675 |
| split_chunks | 2 | ex_ncaab | 17629 | 12863 | 0.7297 | 0.7470 | -0.0398 | -4.89 | 6534 | -0.0677 |
| split_chunks | 2 | orig_long_ge8 | 20343 | 14802 | 0.7276 | 0.7477 | -0.0433 | -5.69 | 6733 | -0.0674 |
| split_chunks | 3 | all | 13431 | 8359 | 0.6224 | 0.6516 | -0.0673 | -5.89 | 4440 | -0.0976 |
| split_chunks | 3 | ex_ncaab | 11116 | 6988 | 0.6286 | 0.6525 | -0.0565 | -4.51 | 4257 | -0.0991 |
| split_chunks | 3 | orig_long_ge8 | 13365 | 8332 | 0.6234 | 0.6524 | -0.0662 | -5.78 | 4434 | -0.0976 |
| split_chunks | 4 | all | 9915 | 5355 | 0.5401 | 0.5719 | -0.0861 | -5.49 | 3282 | -0.1257 |
| split_chunks | 4 | ex_ncaab | 7963 | 4391 | 0.5514 | 0.5729 | -0.0656 | -3.76 | 3116 | -0.1225 |
| split_chunks | 4 | orig_long_ge8 | 9882 | 5344 | 0.5408 | 0.5723 | -0.0856 | -5.45 | 3279 | -0.1253 |

## Stage 5: CUDA Monte Carlo bootstrap on real tickets

Total MC trials: 124561 (target 100000); dummy trials: 0.

```
{
 "real_combos_at_paid_price": {
  "n_real_tickets": 409,
  "mean_pnl": -0.9493713898986926,
  "boot_p05": -0.9781475067138672,
  "boot_p95": -0.9236155152320862,
  "boot_prob_positive": 0.0,
  "mc_trials": 4908
 },
 "real_combos_at_prod_leg_asks": {
  "n_real_tickets": 409,
  "mean_pnl": -0.945123485544255,
  "boot_p05": -0.9719895720481873,
  "boot_p95": -0.9303250312805176,
  "boot_prob_positive": 0.0,
  "mc_trials": 4908
 },
 "legs|S0_buy_at_original_time": {
  "n_real_tickets": 7188,
  "mean_pnl": -0.010957326578706787,
  "boot_p05": -0.019086796790361404,
  "boot_p95": -0.019086796790361404,
  "boot_prob_positive": 0.0,
  "mc_trials": 7188
 },
 "legs|S1_wait_later_pregame_snapshot": {
  "n_real_tickets": 2337,
  "mean_pnl": -0.018707014027781858,
  "boot_p05": -0.03174170106649399,
  "boot_p95": -0.014675712212920189,
  "boot_prob_positive": 0.0,
  "mc_trials": 4674
 },
 "legs|S1_baseline_same_legs_original": {
  "n_real_tickets": 2337,
  "mean_pnl": -0.018703512499522932,
  "boot_p05": -0.01779257506132126,
  "boot_p95": -0.012835010886192322,
  "boot_prob_positive": 0.0,
  "mc_trials": 4674
 },
 "legs|S2_limit_minus_1c": {
  "n_real_tickets": 922,
  "mean_pnl": -0.041329413655167936,
  "boot_p05": -0.07986382395029068,
  "boot_p95": -0.02380356937646866,
  "boot_prob_positive": 0.0,
  "mc_trials": 4610
 },
 "legs|S2_baseline_same_legs_original_off1c": {
  "n_real_tickets": 922,
  "mean_pnl": -0.05171674594893046,
  "boot_p05": -0.08346499502658844,
  "boot_p95": -0.053334567695856094,
  "boot_prob_positive": 0.0,
  "mc_trials": 4610
 },
 "legs|S2_limit_minus_2c": {
  "n_real_tickets": 379,
  "mean_pnl": -0.006672515530795405,
  "boot_p05": -0.01728017069399357,
  "boot_p95": 0.0208079032599926,
  "boot_prob_positive": 0.38461538461538464,
  "mc_trials": 4927
 },
 "legs|S2_baseline_same_legs_original_off2c": {
  "n_real_tickets": 379,
  "mean_pnl": -0.028223567728438172,
  "boot_p05": -0.04862404987215996,
  "boot_p95": 0.00550471805036068,
  "boot_prob_positive": 0.07692307692307693,
  "mc_trials": 4927
 },
 "legs|S2_limit_minus_3c": {
  "n_real_tickets": 162,
  "mean_pnl": -0.006513419219049518,
  "boot_p05": -0.06760305166244507,
  "boot_p95": 0.038706596940755844,
  "boot_prob_positive": 0.5,
  "mc_trials": 5184
 },
 "legs|S2_baseline_same_legs_original_off3c": {
  "n_real_tickets": 162,
  "mean_pnl": -0.03911865725712421,
  "boot_p05": -0.11914072185754776,
  "boot_p95": 0.010397984646260738,
  "boot_prob_positive": 0.09375,
  "mc_trials": 5184
 },
 "legs|S3_buy_NO_protected_recorded_no_ask": {
  "n_real_tickets": 568,
  "mean_pnl": -0.08639584325674646,
  "boot_p05": -0.19337281584739685,
  "boot_p95": -0.0018724589608609676,
  "boot_prob_positive": 0.1111111111111111,
  "mc_trials": 5112
 },
 "legs|S3_buy_NO_protected_hypothetical_1_minus_bid": {
  "n_real_tickets": 106,
  "mean_pnl": 0.5501656710825279,
  "boot_p05": -0.0011046044528484344,
  "boot_p95": 1.1016098260879517,
  "boot_prob_positive": 0.9387755102040817,
  "mc_trials": 5194
 },
 "counterfactual|random_subset|k2": {
  "n_real_tickets": 1230,
  "mean_pnl": -9.538931076855445e-05,
  "boot_p05": -0.018512852489948273,
  "boot_p95": 0.0574234277009964,
  "boot_prob_positive": 0.5,
  "mc_trials": 4920
 },
 "counterfactual|random_subset|k3": {
  "n_real_tickets": 1224,
  "mean_pnl": -0.0676706295244738,
  "boot_p05": -0.11495243012905121,
  "boot_p95": -0.04152505099773407,
  "boot_prob_positive": 0.0,
  "mc_trials": 4896
 },
 "counterfactual|random_subset|k4": {
  "n_real_tickets": 1212,
  "mean_pnl": -0.12198134266771599,
  "boot_p05": -0.181247740983963,
  "boot_p95": -0.08697610348463058,
  "boot_prob_positive": 0.0,
  "mc_trials": 4848
 },
 "counterfactual|split_chunks|k2": {
  "n_real_tickets": 20451,
  "mean_pnl": -0.04465473421385024,
  "boot_p05": -0.047650326043367386,
  "boot_p95": -0.047650326043367386,
  "boot_prob_positive": 0.0,
  "mc_trials": 20451
 },
 "counterfactual|split_chunks|k3": {
  "n_real_tickets": 13431,
  "mean_pnl": -0.06727517397105152,
  "boot_p05": -0.06611133366823196,
  "boot_p95": -0.06611133366823196,
  "boot_prob_positive": 0.0,
  "mc_trials": 13431
 },
 "counterfactual|split_chunks|k4": {
  "n_real_tickets": 9915,
  "mean_pnl": -0.08609929707710816,
  "boot_p05": -0.06967820227146149,
  "boot_p95": -0.06967820227146149,
  "boot_prob_positive": 0.0,
  "mc_trials": 9915
 }
}
```

Gate: {"forward_n_min": 50, "forward_wins_min": 3, "forward_losses_min": 3, "wf_clustered_t_min": 2.0, "forward_clustered_t_min": 3.0, "bonferroni_p_max": 0.05, "bh_q_max": 0.05, "positive_ev_after_fee": true, "real_market_asks_only": true, "ncaab_never_promote": true}

Status counts: {"PROMOTE": 0, "SHADOW": 0, "REJECT": 11}

## Notes

- LightGBM not imported. GPU models: XGBoost device=cuda, CatBoost task_type=GPU (binary, proba shape checked), PyTorch residual nets.
- Kalshi pregame snapshots: recorded bid/ask for both sides, pregame only, snapshots Dec 3-26 2026; Protected series tickers are not snapshotted, so Protected legs use the underlying base-series market (PROT removed) as a price-path PROXY (snap_proxy=1).
- Limit orders: filled only if a later recorded pregame ask for that side is <= the limit; fill assumed at the limit; unfilled orders are no-trade. Queue position/size not recorded, so fills are an upper bound on fill probability only in the sense that displayed ask <= limit is required.
- Buy NO on Protected legs uses the recorded NO ask of the base-series market at/before placement (proxy); legs without a recorded NO ask use a hypothetical 1-(ask-1c) and are labelled hypothetical and not promotable.
- Combo price paid = 1 / fill_price_or_mult from real_tickets_export; fees paid per contract = fees_usd / (stake * mult). Cashed-out tickets excluded from realized comparisons.
- Shortening/splitting counterfactual tickets are priced at prod(leg asks) because no combo quotes exist for tickets that were never requested; labelled APPROXIMATION.
- Stage 5 MC: nonparametric bootstrap resamples of realized PnL of REAL tickets/legs (each trial = one real ticket draw); no dummy trials.
- NCAAB shadow-only: excluded from main strategy evaluation. Forward window: event date >= 2026-12-18 and < 2026-12-27.
- Walk-forward is strictly chronological by event date; test legs whose game appears in training are dropped.
