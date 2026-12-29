# Batch 19 — Pregame injury-flip information arrival, Kalshi repricing latency & stale-quote execution (batch19_v1)

Generated 2026-12-27 05:22 PT. GPU: NVIDIA RTX 2000 Ada Generation. Smoke: False. Runtime 718.7 s.
Script SHA-256: 53c71f696aa0d3539dc41520cd3f3c84b3055760518599f32a1134554f907f38
Date range: 2026-12-03 .. 2026-12-26. Cutoff OK (all < 2026-12-27): True. Forward start: 2026-12-20.

**Result: 0 promoted, 12 paper leads, 23 rejected** across 35 predeclared strategies. MC trials completed: 315678660.

## Flip reconstruction & anti-lookahead
- tickers: 67216
- graded_tickers: 41272
- void_tickers: 305
- injury_reports: {"injury_rows": 14208, "injury_snapshots": 142, "injury_ts_min": "2026-11-25 08:06:45+00:00", "injury_ts_max": "2026-12-27 02:15:23+00:00", "status_counts": {"Out": 11720, "Day-To-Day": 2418, "Suspension": 70}, "unmapped_team_rows": 0}
- injury_transitions_total: 1089
- injury_transition_types: {"Day-To-Day->Healthy": 225, "Day-To-Day->Out": 189, "Healthy->Day-To-Day": 227, "Healthy->Out": 137, "Healthy->Suspension": 1, "Out->Day-To-Day": 188, "Out->Healthy": 121, "Suspension->Healthy": 1}
- injury_flips_pregame_matched: 623
- injury_flips_by_direction: {"neg": 340, "pos": 283}
- injury_flips_top2: 76
- injury_flips_top4: 173
- injury_flip_games: 125
- injury_flip_obs_gap_h_median: 8.168889
- kalshi_events_pro: 315
- kalshi_events_matched_to_books: 291
- book_events_with_h2h: 796
- book_shocks_ge2c: 43
- book_shocks_ge4c: 8
- book_shocks_by_sport: {"NBA": 27, "NHL": 13, "NFL": 3}
- injury_flip_contract_pairs: 91977
- injury_pairs_without_postflip_snapshot: 12406
- injury_pairs_without_preflip_snapshot: 79520
- injury_lookahead_violations_flip_after_decision: 0
- injury_lookahead_violations_decision_ge_tip: 0
- injury_lookahead_violations_pre_snapshot_ge_flip: 0
- book_flip_contract_pairs: 5381
- book_pairs_without_postflip_snapshot: 1747
- book_pairs_without_preflip_snapshot: 1531
- book_lookahead_violations_flip_after_decision: 0
- book_lookahead_violations_decision_ge_tip: 0
- book_lookahead_violations_pre_snapshot_ge_flip: 0
- event_rows_total: 1250568
- event_rows_settled: 1189483
- event_date_min: "2026-12-03"
- event_date_max: "2026-12-26"

## Stage A — injury shocks: latency, CLV, realized EV (beneficiary side, real asks)
| slice | n settled | games | mean ask | Kalshi move since pre | CLV (final mid - ask) | hit | EV after fee | t_min |
|---|---|---|---|---|---|---|---|---|
| first post-flip snapshot | 87074 | 125 | 0.5168 | -0.0000 | -0.0237 | 0.4931 | -0.0347 | -9.32 |
| all post-flip snapshots | 1141171 | 125 | 0.5073 | -0.0002 | -0.0110 | 0.4933 | -0.0247 | -4.96 |
| latency 0-30m (all post) | 39507 | 117 | 0.5022 | -0.0001 | -0.0127 | 0.4877 | -0.0259 | -3.95 |
| latency 30-60m (all post) | 53977 | 117 | 0.5053 | -0.0003 | -0.0130 | 0.4930 | -0.0235 | -5.42 |
| latency 60-120m (all post) | 69428 | 119 | 0.5051 | -0.0005 | -0.0161 | 0.4870 | -0.0295 | -4.57 |
| latency 120-240m (all post) | 127721 | 111 | 0.5080 | -0.0002 | -0.0143 | 0.4882 | -0.0314 | -4.89 |
| latency 240m+ (all post) | 850538 | 116 | 0.5077 | -0.0002 | -0.0099 | 0.4949 | -0.0234 | -4.50 |
| first post, latency 0-30m | 38565 | 117 | 0.5023 | -0.0001 | -0.0123 | 0.4875 | -0.0263 | -4.06 |
| first post, latency 30-60m | 11251 | 61 | 0.5143 | 0.0004 | -0.0196 | 0.4984 | -0.0270 | -6.11 |
| first post, latency 60-120m | 3813 | 52 | 0.5602 | 0.0025 | -0.0736 | 0.4933 | -0.0807 | -5.42 |
| first post, latency 120-240m | 5850 | 66 | 0.5478 | -0.0000 | -0.0555 | 0.4706 | -0.0887 | -5.25 |
| first post, latency 240m+ | 27595 | 112 | 0.5252 | 0.0000 | -0.0275 | 0.5037 | -0.0319 | -5.11 |
| first_post_by_role: opp_benefit | 5572 | 105 | 0.2973 | -0.0015 | -0.0238 | 0.2640 | -0.0451 | -2.28 |
| first_post_by_role: opp_hurt | 4316 | 101 | 0.7538 | 0.0011 | -0.0194 | 0.7317 | -0.0321 | -1.82 |
| first_post_by_role: own_prop | 2322 | 75 | 0.4825 | 0.0009 | -0.0253 | 0.4531 | -0.0349 | -2.71 |
| first_post_by_role: team_benefit | 4426 | 101 | 0.2976 | -0.0016 | -0.0288 | 0.2214 | -0.0880 | -3.80 |
| first_post_by_role: team_hurt | 5442 | 105 | 0.7546 | 0.0008 | -0.0156 | 0.7582 | -0.0064 | -0.29 |
| first_post_by_role: teammate_prop | 48617 | 116 | 0.5129 | 0.0003 | -0.0230 | 0.4920 | -0.0318 | -7.99 |
| first_post_by_role: total | 16379 | 124 | 0.5270 | -0.0005 | -0.0280 | 0.5025 | -0.0356 | -2.66 |
| first_post_by_kind: moneyline | 1136 | 125 | 0.5149 | -0.0006 | -0.0066 | 0.4859 | -0.0439 | -2.22 |
| first_post_by_kind: prop | 50939 | 116 | 0.5116 | 0.0004 | -0.0231 | 0.4903 | -0.0319 | -8.06 |
| first_post_by_kind: spread | 18620 | 124 | 0.5235 | -0.0003 | -0.0226 | 0.4932 | -0.0410 | -3.77 |
| first_post_by_kind: total | 16379 | 124 | 0.5270 | -0.0005 | -0.0280 | 0.5025 | -0.0356 | -2.66 |
| first_post_by_direction: neg | 48277 | 105 | 0.4686 | 0.0007 | -0.0224 | 0.4509 | -0.0311 | -4.67 |
| first_post_by_direction: pos | 38797 | 101 | 0.5769 | -0.0010 | -0.0254 | 0.5457 | -0.0392 | -7.30 |
| first_post_by_importance: top1 | 5884 | 27 | 0.5245 | -0.0012 | -0.0250 | 0.5036 | -0.0314 | -2.04 |
| first_post_by_importance: top2 | 10316 | 43 | 0.5227 | -0.0004 | -0.0215 | 0.5111 | -0.0219 | -1.84 |
| first_post_by_importance: top4 | 23368 | 77 | 0.5154 | 0.0001 | -0.0222 | 0.4936 | -0.0327 | -4.06 |
| first_post_by_importance: rank_gt4 | 63706 | 115 | 0.5173 | -0.0001 | -0.0243 | 0.4930 | -0.0355 | -9.04 |
| first_post_by_transition: Day-To-Day->Healthy | 17233 | 62 | 0.5724 | -0.0011 | -0.0201 | 0.5444 | -0.0364 | -5.46 |
| first_post_by_transition: Day-To-Day->Out | 18242 | 75 | 0.4635 | 0.0001 | -0.0186 | 0.4493 | -0.0279 | -3.42 |
| first_post_by_transition: Healthy->Day-To-Day | 20404 | 85 | 0.4763 | 0.0024 | -0.0275 | 0.4506 | -0.0386 | -4.56 |
| first_post_by_transition: Healthy->Out | 9631 | 44 | 0.4620 | -0.0008 | -0.0186 | 0.4543 | -0.0214 | -3.04 |
| first_post_by_transition: Out->Day-To-Day | 12699 | 51 | 0.5903 | -0.0018 | -0.0342 | 0.5565 | -0.0415 | -5.67 |
| first_post_by_transition: Out->Healthy | 8700 | 42 | 0.5665 | -0.0007 | -0.0234 | 0.5341 | -0.0401 | -4.20 |
| first_post_by_transition: Suspension->Healthy | 165 | 1 | 0.5648 | 0.0010 | -0.0006 | 0.4667 | -0.1087 | - |
| stale_filter_first_post: moved_lt_1c | 38430 | 124 | 0.4916 | -0.0034 | -0.0106 | 0.4787 | -0.0241 | -3.76 |
| stale_filter_first_post: moved_lt_2c | 41751 | 124 | 0.4960 | -0.0021 | -0.0107 | 0.4834 | -0.0238 | -3.87 |
| stale_filter_first_post: moved_ge_2c | 2005 | 79 | 0.6269 | 0.0431 | -0.0180 | 0.6299 | -0.0161 | -0.86 |
| stale_filter_first_post: moved_negative | 10096 | 109 | 0.4744 | -0.0153 | -0.0139 | 0.4600 | -0.0252 | -2.03 |
| stale_filter_all_post_snapshots: moved_lt_1c | 309805 | 124 | 0.4642 | -0.0117 | -0.0094 | 0.4387 | -0.0356 | -2.42 |
| stale_filter_all_post_snapshots: moved_lt_2c | 359124 | 124 | 0.4777 | -0.0084 | -0.0093 | 0.4541 | -0.0342 | -2.56 |

Reprice path (mean beneficiary mid change from pre-flip quote by latency bucket): {"0-30m": -0.000107, "30-60m": -0.000268, "60-120m": -0.000458, "120-240m": -0.000178, "240m+": -0.000193}

## Stage A — book shocks: latency, CLV, realized EV (beneficiary side, real asks)
| slice | n settled | games | mean ask | Kalshi move since pre | CLV (final mid - ask) | hit | EV after fee | t_min |
|---|---|---|---|---|---|---|---|---|
| first post-flip snapshot | 4920 | 27 | 0.5153 | 0.0004 | -0.0168 | 0.5232 | -0.0046 | -0.36 |
| all post-flip snapshots | 48312 | 27 | 0.5162 | -0.0004 | -0.0116 | 0.5382 | 0.0073 | 0.27 |
| latency 0-30m (all post) | 4340 | 18 | 0.5175 | 0.0002 | -0.0135 | 0.5376 | 0.0103 | 0.54 |
| latency 30-60m (all post) | 2385 | 18 | 0.5175 | 0.0010 | -0.0131 | 0.5421 | 0.0105 | 0.57 |
| latency 60-120m (all post) | 3752 | 13 | 0.5121 | -0.0001 | -0.0134 | 0.5640 | 0.0383 | 2.49 |
| latency 120-240m (all post) | 3717 | 8 | 0.5236 | 0.0010 | -0.0130 | 0.5819 | 0.0446 | 1.95 |
| latency 240m+ (all post) | 34118 | 12 | 0.5157 | -0.0011 | -0.0109 | 0.5305 | -0.0007 | -0.03 |
| first post, latency 0-30m | 3107 | 18 | 0.5227 | -0.0001 | -0.0143 | 0.5423 | 0.0096 | 0.59 |
| first post, latency 30-60m | 698 | 8 | 0.4940 | 0.0020 | -0.0110 | 0.4914 | -0.0210 | -1.54 |
| first post, latency 60-120m | 63 | 4 | 0.3997 | 0.0025 | -0.0183 | 0.3651 | -0.0360 | -0.35 |
| first post, latency 120-240m | 57 | 2 | 0.4895 | - | -0.0197 | 0.3158 | -0.1846 | -0.90 |
| first post, latency 240m+ | 995 | 12 | 0.5177 | 0.0050 | -0.0283 | 0.5075 | -0.0252 | -0.74 |
| first_post_by_role: opp_hurt | 424 | 27 | 0.7586 | 0.0064 | -0.0158 | 0.8160 | 0.0469 | 0.84 |
| first_post_by_role: prop_benefit_team | 2048 | 25 | 0.4054 | -0.0014 | -0.0164 | 0.4180 | -0.0008 | -0.05 |
| first_post_by_role: prop_hurt_team | 2062 | 25 | 0.6208 | -0.0005 | -0.0178 | 0.6028 | -0.0267 | -2.10 |
| first_post_by_role: team_benefit | 386 | 27 | 0.2855 | 0.0078 | -0.0140 | 0.3342 | 0.0370 | 0.60 |
| first_post_by_kind: moneyline | 64 | 27 | 0.5223 | 0.0085 | -0.0087 | 0.6250 | 0.0864 | 1.03 |
| first_post_by_kind: prop | 4110 | 25 | 0.5122 | -0.0009 | -0.0171 | 0.5107 | -0.0138 | -1.39 |
| first_post_by_kind: spread | 746 | 27 | 0.5340 | 0.0069 | -0.0155 | 0.5831 | 0.0384 | 0.75 |
| first_post_by_sport: NBA | 4362 | 17 | 0.5157 | 0.0002 | -0.0176 | 0.5222 | -0.0059 | -0.40 |
| first_post_by_sport: NFL | 54 | 2 | 0.5628 | - | -0.0132 | 0.4259 | -0.1488 | -0.49 |
| first_post_by_sport: NHL | 504 | 8 | 0.5075 | 0.0018 | -0.0091 | 0.5417 | 0.0227 | 0.61 |
| stale_filter_first_post: moved_lt_1c | 3016 | 22 | 0.5091 | -0.0039 | -0.0132 | 0.5322 | 0.0112 | 0.76 |
| stale_filter_first_post: moved_lt_2c | 3426 | 22 | 0.5140 | -0.0020 | -0.0125 | 0.5336 | 0.0078 | 0.50 |
| stale_filter_first_post: moved_ge_2c | 209 | 17 | 0.5528 | 0.0382 | -0.0073 | 0.5407 | -0.0288 | -0.39 |
| stale_filter_first_post: moved_negative | 896 | 21 | 0.5098 | -0.0155 | -0.0139 | 0.5190 | -0.0045 | -0.27 |
| stale_filter_all_post_snapshots: moved_lt_1c | 20601 | 22 | 0.5006 | -0.0137 | -0.0108 | 0.5791 | 0.0689 | 5.19 |
| stale_filter_all_post_snapshots: moved_lt_2c | 24117 | 22 | 0.5139 | -0.0099 | -0.0103 | 0.5875 | 0.0632 | 4.71 |
| first post, book jump >= 4c | 1310 | 7 | 0.5146 | 0.0010 | -0.0108 | 0.5214 | -0.0024 | -0.08 |

Reprice path (mean beneficiary mid change from pre-flip quote by latency bucket): {"0-30m": 0.00018, "30-60m": 0.000993, "60-120m": -6.9e-05, "120-240m": 0.000951, "240m+": -0.001066}

## Stage B — walk-forward GPU models (OOS)
- all_post_flip_oos: n_settle=952521, settle_brier_entry_ask=0.1584, settle_logloss_entry_ask=0.4850, settle_brier_entry_mid=0.1581, settle_brier_xgb=0.1632, settle_logloss_xgb=0.4994, settle_brier_cat=0.1656, settle_logloss_cat=0.5083, settle_brier_nn=0.1732, settle_logloss_nn=0.5349, settle_brier_ensemble=0.1636, settle_logloss_ensemble=0.5002, ensemble_beats_ask_logloss=False, n_stale=1004180, stale_base_rate=0.1141, stale_brier_baserate=0.1011, stale_brier_xgb=0.0992, stale_logloss_xgb=0.3377, stale_brier_cat=0.1021, stale_logloss_cat=0.3495, stale_brier_nn=0.1019, stale_logloss_nn=0.3570, stale_brier_ensemble=0.0993, stale_logloss_ensemble=0.3409
- first_post_flip_oos: n_settle=79291, settle_brier_entry_ask=0.1569, settle_logloss_entry_ask=0.4821, settle_brier_entry_mid=0.1547, settle_brier_xgb=0.1601, settle_logloss_xgb=0.4896, settle_brier_cat=0.1622, settle_logloss_cat=0.4978, settle_brier_nn=0.1665, settle_logloss_nn=0.5121, settle_brier_ensemble=0.1600, settle_logloss_ensemble=0.4894, ensemble_beats_ask_logloss=False, n_stale=84049, stale_base_rate=0.0960, stale_brier_baserate=0.0868, stale_brier_xgb=0.0850, stale_logloss_xgb=0.2989, stale_brier_cat=0.0884, stale_logloss_cat=0.3104, stale_brier_nn=0.0879, stale_logloss_nn=0.3187, stale_brier_ensemble=0.0857, stale_logloss_ensemble=0.3028
- stale_lt1c_oos: n_settle=247539, settle_brier_entry_ask=0.1534, settle_logloss_entry_ask=0.4702, settle_brier_entry_mid=0.1532, settle_brier_xgb=0.1585, settle_logloss_xgb=0.4867, settle_brier_cat=0.1615, settle_logloss_cat=0.4961, settle_brier_nn=0.1812, settle_logloss_nn=0.5621, settle_brier_ensemble=0.1613, settle_logloss_ensemble=0.4944, ensemble_beats_ask_logloss=False, n_stale=254924, stale_base_rate=0.0986, stale_brier_baserate=0.0888, stale_brier_xgb=0.0857, stale_logloss_xgb=0.2980, stale_brier_cat=0.0881, stale_logloss_cat=0.3100, stale_brier_nn=0.0887, stale_logloss_nn=0.3200, stale_brier_ensemble=0.0858, stale_logloss_ensemble=0.3027
- stale_lt2c_oos: n_settle=287365, settle_brier_entry_ask=0.1550, settle_logloss_entry_ask=0.4746, settle_brier_entry_mid=0.1548, settle_brier_xgb=0.1616, settle_logloss_xgb=0.4950, settle_brier_cat=0.1645, settle_logloss_cat=0.5052, settle_brier_nn=0.1817, settle_logloss_nn=0.5626, settle_brier_ensemble=0.1632, settle_logloss_ensemble=0.4995, ensemble_beats_ask_logloss=False, n_stale=295918, stale_base_rate=0.0989, stale_brier_baserate=0.0891, stale_brier_xgb=0.0859, stale_logloss_xgb=0.2987, stale_brier_cat=0.0881, stale_logloss_cat=0.3101, stale_brier_nn=0.0889, stale_logloss_nn=0.3204, stale_brier_ensemble=0.0860, stale_logloss_ensemble=0.3030
- injury_oos: n_settle=923012, settle_brier_entry_ask=0.1587, settle_logloss_entry_ask=0.4859, settle_brier_entry_mid=0.1583, settle_brier_xgb=0.1632, settle_logloss_xgb=0.4993, settle_brier_cat=0.1657, settle_logloss_cat=0.5086, settle_brier_nn=0.1736, settle_logloss_nn=0.5360, settle_brier_ensemble=0.1637, settle_logloss_ensemble=0.5005, ensemble_beats_ask_logloss=False, n_stale=972109, stale_base_rate=0.1141, stale_brier_baserate=0.1011, stale_brier_xgb=0.0991, stale_logloss_xgb=0.3375, stale_brier_cat=0.1022, stale_logloss_cat=0.3498, stale_brier_nn=0.1020, stale_logloss_nn=0.3573, stale_brier_ensemble=0.0993, stale_logloss_ensemble=0.3409
- book_oos: n_settle=29509, settle_brier_entry_ask=0.1492, settle_logloss_entry_ask=0.4566, settle_brier_entry_mid=0.1494, settle_brier_xgb=0.1639, settle_logloss_xgb=0.5004, settle_brier_cat=0.1617, settle_logloss_cat=0.4967, settle_brier_nn=0.1619, settle_logloss_nn=0.4990, settle_brier_ensemble=0.1610, settle_logloss_ensemble=0.4931, ensemble_beats_ask_logloss=False, n_stale=32071, stale_base_rate=0.1148, stale_brier_baserate=0.1016, stale_brier_xgb=0.0998, stale_logloss_xgb=0.3447, stale_brier_cat=0.0998, stale_logloss_cat=0.3414, stale_brier_nn=0.1007, stale_logloss_nn=0.3505, stale_brier_ensemble=0.0993, stale_logloss_ensemble=0.3423

## Stage C — strategies (real Kalshi asks, taker fee 0.07*P*(1-P))
| strategy | status | n all | EV all | CLV all | n fwd | wins/losses fwd | EV fwd | EV fwd maker fee | t_min wf | t_min fwd | bonf p | BH q |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| I01_inj_first_team_ml | REJECT | 756 | -0.0315 | -0.0055 | 266 | 130/136 | -0.0449 | -0.0337 | -1.05 | -1.52 | 1.0000 | 0.9997 |
| I02_inj_first_team_spread | REJECT | 11658 | -0.0386 | -0.0219 | 3989 | 1884/2105 | -0.0566 | -0.0486 | -2.12 | -2.76 | 1.0000 | 0.9997 |
| I03_inj_first_total | REJECT | 9681 | -0.0435 | -0.0260 | 3214 | 1528/1686 | -0.0556 | -0.0474 | -2.54 | -2.64 | 1.0000 | 0.9997 |
| I04_inj_first_teammate_props | REJECT | 35844 | -0.0285 | -0.0222 | 13017 | 6549/6468 | -0.0220 | -0.0139 | -6.24 | -5.96 | 1.0000 | 0.9997 |
| I05_inj_first_own_props | REJECT | 2175 | -0.0350 | -0.0244 | 952 | 473/479 | -0.0013 | 0.0068 | -4.18 | -0.07 | 1.0000 | 0.9997 |
| I06_inj_first_team_stale1 | REJECT | 7579 | -0.0218 | -0.0107 | 2309 | 1090/1219 | -0.0393 | -0.0311 | -0.87 | -2.04 | 1.0000 | 0.9997 |
| I07_inj_first_team_stale2 | REJECT | 8216 | -0.0219 | -0.0107 | 2505 | 1173/1332 | -0.0435 | -0.0353 | -0.74 | -2.21 | 1.0000 | 0.9997 |
| I08_inj_first_props_stale1 | REJECT | 14853 | -0.0138 | -0.0090 | 5466 | 2693/2773 | -0.0156 | -0.0076 | -2.29 | -15.10 | 1.0000 | 0.9997 |
| I09_inj_first_props_stale2 | REJECT | 16334 | -0.0136 | -0.0093 | 5987 | 2970/3017 | -0.0161 | -0.0080 | -2.31 | -8.12 | 1.0000 | 0.9997 |
| I10_inj_neg_top2_team | PAPER_LEAD | 1432 | 0.0279 | -0.0122 | 560 | 319/241 | 0.0597 | 0.0677 | 0.14 | 0.66 | 1.0000 | 0.8862 |
| I11_inj_neg_top2_team_stale2 | PAPER_LEAD | 839 | 0.0443 | -0.0031 | 342 | 200/142 | 0.0713 | 0.0793 | 0.38 | 0.80 | 1.0000 | 0.8862 |
| I12_inj_neg_top4_teammate_props | REJECT | 6834 | -0.0261 | -0.0217 | 2749 | 1115/1634 | -0.0359 | -0.0277 | -1.81 | -2.04 | 1.0000 | 0.9997 |
| I13_inj_neg_to_out_team | PAPER_LEAD | 5176 | -0.0027 | -0.0156 | 1783 | 945/838 | 0.0074 | 0.0155 | -0.33 | 0.23 | 1.0000 | 0.9997 |
| I14_inj_pos_team | REJECT | 6446 | -0.0671 | -0.0228 | 2385 | 1065/1320 | -0.0843 | -0.0761 | -2.80 | -3.11 | 1.0000 | 0.9997 |
| I15_inj_pos_top2_team | REJECT | 811 | -0.1051 | -0.0197 | 319 | 106/213 | -0.2056 | -0.1973 | -0.70 | -3.98 | 1.0000 | 0.9997 |
| I16_inj_team_latency_le30 | REJECT | 7635 | -0.0284 | -0.0131 | 2833 | 1369/1464 | -0.0413 | -0.0331 | -1.32 | -2.03 | 1.0000 | 0.9997 |
| I17_inj_team_latency_30_120 | REJECT | 22591 | -0.0289 | -0.0144 | 6376 | 3098/3278 | -0.0363 | -0.0281 | -1.54 | -1.96 | 1.0000 | 0.9997 |
| I18_inj_all_post_team_stale2 | REJECT | 73175 | -0.0355 | -0.0092 | 16938 | 7170/9768 | -0.0608 | -0.0523 | -1.18 | -1.88 | 1.0000 | 0.9997 |
| I19_inj_neg_top2_total_under | PAPER_LEAD | 1101 | 0.0191 | -0.0207 | 405 | 253/152 | 0.0457 | 0.0537 | 0.05 | 0.63 | 1.0000 | 0.8862 |
| B01_book_first_team | PAPER_LEAD | 810 | 0.0422 | -0.0149 | 245 | 161/84 | 0.1066 | 0.1146 | 0.22 | 1.10 | 1.0000 | 0.8862 |
| B02_book_first_team_ge4 | PAPER_LEAD | 237 | 0.0045 | -0.0047 | 105 | 69/36 | 0.1202 | 0.1283 | -0.54 | 0.60 | 1.0000 | 0.8862 |
| B03_book_first_team_stale1 | PAPER_LEAD | 434 | 0.1340 | -0.0156 | 158 | 114/44 | 0.1790 | 0.1869 | 1.39 | 1.66 | 1.0000 | 0.8862 |
| B04_book_first_team_stale2 | PAPER_LEAD | 543 | 0.1182 | -0.0129 | 183 | 126/57 | 0.1448 | 0.1526 | 1.48 | 1.40 | 1.0000 | 0.8862 |
| B05_book_first_props | REJECT | 4050 | -0.0147 | -0.0168 | 1363 | 723/640 | -0.0039 | 0.0042 | -1.46 | -0.50 | 1.0000 | 0.9997 |
| B06_book_first_props_stale2 | REJECT | 2883 | -0.0129 | -0.0122 | 901 | 480/421 | -0.0101 | -0.0020 | -1.21 | -0.69 | 1.0000 | 0.9997 |
| B07_book_nba_team | PAPER_LEAD | 696 | 0.0521 | -0.0166 | 245 | 161/84 | 0.1066 | 0.1146 | 0.30 | 1.10 | 1.0000 | 0.8862 |
| B08_book_nhl_team | REJECT | 60 | 0.0995 | 0.0026 | 0 | 0/0 | - | - | 0.90 | - | - | - |
| B09_book_nfl_team | REJECT | 54 | -0.1488 | -0.0132 | 0 | 0/0 | - | - | -0.49 | - | - | - |
| B10_book_ge4_team_stale2 | PAPER_LEAD | 141 | 0.0960 | -0.0049 | 45 | 35/10 | 0.2858 | 0.2929 | 0.03 | 1.84 | 1.0000 | 0.8862 |
| B11_book_all_post_team_stale1 | PAPER_LEAD | 3913 | 0.2517 | -0.0109 | 2523 | 2052/471 | 0.2624 | 0.2704 | 2.70 | 2.83 | 1.0000 | 0.8862 |
| B12_book_latency_le30_team | PAPER_LEAD | 706 | 0.1220 | -0.0090 | 280 | 177/103 | 0.0894 | 0.0975 | 2.16 | 0.70 | 1.0000 | 0.8862 |
| M01_model_stale_prob | REJECT | 31 | -0.1614 | -0.0098 | 0 | 0/0 | - | - | -1.82 | - | - | - |
| M02_model_settle_edge | REJECT | 7306 | -0.0385 | -0.0156 | 2090 | 1208/882 | -0.0291 | -0.0191 | -2.41 | -1.10 | 1.0000 | 0.9997 |
| M03_model_settle_edge_stale2 | REJECT | 4455 | -0.0241 | -0.0092 | 1071 | 583/488 | -0.0307 | -0.0207 | -0.90 | -1.05 | 1.0000 | 0.9997 |
| M04_model_inj_team_edge | REJECT | 3259 | -0.0452 | -0.0159 | 925 | 556/369 | -0.0301 | -0.0204 | -1.76 | -0.67 | 1.0000 | 0.9997 |

## Monte Carlo (GPU date-cluster bootstrap of real settled bets)
- I01_inj_first_team_ml: n=756 boot_mean=-0.0300 p05=-0.0618 p95=0.0042 P(EV>0)=0.065 dd_p95=35.550
- I02_inj_first_team_spread: n=11658 boot_mean=-0.0380 p05=-0.0611 p95=-0.0145 P(EV>0)=0.007 dd_p95=516.798
- I03_inj_first_total: n=9681 boot_mean=-0.0432 p05=-0.0657 p95=-0.0233 P(EV>0)=0.000 dd_p95=455.340
- I04_inj_first_teammate_props: n=35844 boot_mean=-0.0288 p05=-0.0360 p95=-0.0221 P(EV>0)=0.000 dd_p95=1050.378
- I05_inj_first_own_props: n=2175 boot_mean=-0.0347 p05=-0.0565 p95=-0.0106 P(EV>0)=0.012 dd_p95=93.776
- I06_inj_first_team_stale1: n=7579 boot_mean=-0.0220 p05=-0.0441 p95=0.0016 P(EV>0)=0.064 dd_p95=235.383
- I07_inj_first_team_stale2: n=8216 boot_mean=-0.0216 p05=-0.0443 p95=0.0021 P(EV>0)=0.069 dd_p95=256.889
- I08_inj_first_props_stale1: n=14853 boot_mean=-0.0139 p05=-0.0197 p95=-0.0072 P(EV>0)=0.003 dd_p95=242.053
- I09_inj_first_props_stale2: n=16334 boot_mean=-0.0136 p05=-0.0186 p95=-0.0077 P(EV>0)=0.001 dd_p95=253.219
- I10_inj_neg_top2_team: n=1432 boot_mean=0.0322 p05=-0.0335 p95=0.1082 P(EV>0)=0.764 dd_p95=51.002
- I11_inj_neg_top2_team_stale2: n=839 boot_mean=0.0466 p05=-0.0295 p95=0.1343 P(EV>0)=0.812 dd_p95=29.685
- I12_inj_neg_top4_teammate_props: n=6834 boot_mean=-0.0256 p05=-0.0428 p95=-0.0090 P(EV>0)=0.006 dd_p95=202.032
- I13_inj_neg_to_out_team: n=5176 boot_mean=-0.0021 p05=-0.0280 p95=0.0277 P(EV>0)=0.433 dd_p95=110.161
- I14_inj_pos_team: n=6446 boot_mean=-0.0671 p05=-0.0965 p95=-0.0344 P(EV>0)=0.001 dd_p95=468.770
- I15_inj_pos_top2_team: n=811 boot_mean=-0.1022 p05=-0.1846 p95=-0.0228 P(EV>0)=0.019 dd_p95=99.933
- I16_inj_team_latency_le30: n=7635 boot_mean=-0.0272 p05=-0.0455 p95=-0.0042 P(EV>0)=0.028 dd_p95=274.791
- I17_inj_team_latency_30_120: n=22591 boot_mean=-0.0291 p05=-0.0519 p95=-0.0048 P(EV>0)=0.022 dd_p95=809.755
- I18_inj_all_post_team_stale2: n=73175 boot_mean=-0.0345 p05=-0.0717 p95=0.0051 P(EV>0)=0.076 dd_p95=3500.273
- I19_inj_neg_top2_total_under: n=1101 boot_mean=0.0249 p05=-0.0566 p95=0.1103 P(EV>0)=0.688 dd_p95=60.498
- B01_book_first_team: n=810 boot_mean=0.0416 p05=-0.0150 p95=0.0931 P(EV>0)=0.893 dd_p95=24.417
- B02_book_first_team_ge4: n=237 boot_mean=-0.0088 p05=-0.2189 p95=0.1711 P(EV>0)=0.511 dd_p95=32.698
- B03_book_first_team_stale1: n=434 boot_mean=0.1333 p05=0.0532 p95=0.2153 P(EV>0)=0.998 dd_p95=5.183
- B04_book_first_team_stale2: n=543 boot_mean=0.1155 p05=0.0378 p95=0.1913 P(EV>0)=0.992 dd_p95=8.227
- B05_book_first_props: n=4050 boot_mean=-0.0148 p05=-0.0314 p95=-0.0008 P(EV>0)=0.043 dd_p95=74.500
- B06_book_first_props_stale2: n=2883 boot_mean=-0.0133 p05=-0.0281 p95=-0.0001 P(EV>0)=0.049 dd_p95=49.690
- B07_book_nba_team: n=696 boot_mean=0.0503 p05=-0.0224 p95=0.1157 P(EV>0)=0.877 dd_p95=29.508
- B08_book_nhl_team: n=60 boot_mean=0.1083 p05=-0.0263 p95=0.2677 P(EV>0)=0.916 dd_p95=2.452
- B09_book_nfl_team: n=54 boot_mean=-0.1488 p05=-0.1488 p95=-0.1488 P(EV>0)=0.000 dd_p95=8.036
- B10_book_ge4_team_stale2: n=141 boot_mean=0.0764 p05=-0.1858 p95=0.2543 P(EV>0)=0.757 dd_p95=10.225
- B11_book_all_post_team_stale1: n=3913 boot_mean=0.2495 p05=0.1663 p95=0.3286 P(EV>0)=1.000 dd_p95=0.000
- B12_book_latency_le30_team: n=706 boot_mean=0.1201 p05=0.0519 p95=0.1903 P(EV>0)=0.996 dd_p95=7.396
- M01_model_stale_prob: n=31 boot_mean=-0.0052 p05=-0.2089 p95=0.5276 P(EV>0)=0.244 dd_p95=6.058
- M02_model_settle_edge: n=7306 boot_mean=-0.0383 p05=-0.0640 p95=-0.0099 P(EV>0)=0.016 dd_p95=330.123
- M03_model_settle_edge_stale2: n=4455 boot_mean=-0.0245 p05=-0.0614 p95=0.0102 P(EV>0)=0.126 dd_p95=159.611
- M04_model_inj_team_edge: n=3259 boot_mean=-0.0425 p05=-0.0784 p95=0.0028 P(EV>0)=0.061 dd_p95=218.844

## Notes
- Injury flips: consecutive ESPN NBA injury snapshots (statuses Out / Day-To-Day / Suspension; unlisted = Healthy). Flip time = timestamp of the snapshot in which the new status is first observed (conservative; the true news time lies between the previous and current snapshot). Only flips strictly before tipoff of the team's next game (<= 36h ahead) and before 2026-12-27 00:00 PT are used.
- Negative shock = severity increase (Healthy->Day-To-Day/Out, Day-To-Day->Out); positive shock = severity decrease (Out->Day-To-Day/Healthy, Day-To-Day->Healthy).
- Player importance rank/share from the team's last 15 games strictly before game date.
- Beneficiary side: negative shock -> opponent ML/spread YES, hurt-team ML/spread NO, totals NO, hurt player's own props NO, teammate props YES; positive shock reversed. Sportsbook shock: team whose consensus no-vig h2h prob rose is the beneficiary.
- Sportsbook shocks: consecutive per-event sportsbook snapshots (gap <= 6h) with |consensus no-vig home h2h prob change| >= 2c; NBA/NHL/NFL mapped by team codes (NCAAB not mapped).
- Kalshi snapshot time = game_start_utc - minutes_to_tip. Decision snapshot = first Kalshi snapshot at or after the flip timestamp and before tip; pre-flip quote = last Kalshi snapshot strictly before the flip.
- Anti-lookahead asserted in UTC nanoseconds: flip_ts <= decision_ts < tipoff and pre_snapshot_ts < flip_ts on 100% of rows.
- CLV = final pregame beneficiary-side mid - entry ask. Realized EV = settlement - ask - 0.07*P*(1-P); maker fee 0.0175*P*(1-P) reported as sensitivity only.
- Voided contracts (player DNP) excluded from settlement EV.
- Walk-forward expanding date blocks; model strategies evaluated only on out-of-sample folds. Settlement models anchored on logit(entry_ask); stale-repricing models use zero baseline.
- Monte Carlo = GPU date-cluster bootstrap and date-order drawdown permutations of real settled bets.
- No LightGBM. Research/paper only; no bets placed.
