# FBQ-FS-20261229-1942-0152: NCAAF blowout garbage-time usage shifts for backups vs alt lines

**Verdict: INCONCLUSIVE** (`EDGE=False`, `DEPLOYABLE_FIX=False`). Research only; no bets/orders/APIs/secrets; no SQLite opened; no live model code edited; no git commit/push.

## 0. Strongest counterargument first
- Local NCAAF data cover the 2026 season only (`data/raw/cfb/games.jsonl` 336 games, 318 completed; `data/raw/cfb/players.jsonl` panel ET 2026-10-27..2026-12-26), so fixed multi-season F1/F2 walk-forward folds cannot be run and official F3 `research/model_continuous/quote_time_log` / `research/forward_tracker/results.jsonl` has 0 NCAAF rows. Player props are main lines only (25 bowl events, 9 ET dates, 0 alternate player ladders). Any within-2026 diagnostic is single-season, bowl-heavy and non-promotable.
- Garbage-time participation is ex post: closing spreads already price blowout probability and teams pull starters differently; backup usage in blowouts is largely mechanical from the score state, not a pregame signal. No maker ROI claim is possible (shadow_sim has 0 NCAAF rows).
- The event_odds expected-blowout alt-line cells are supported by only 2 bowl games in local data; with so few clusters the cluster-bootstrap CIs understate uncertainty and any apparent calibration gap is non-promotable.

## 1. Data audit & guardrails
- `data/raw/cfb/games.jsonl`: rows=336, completed=318, seasons=[2026]; max fit/score date=2026-12-26; Nov 28-29 excluded.
- `data/raw/cfb/players.jsonl` panel rows=17504, events=261, ET dates=35; backup flags: pass=17152, rush=16611, rec=16213.
- PBP summary drives/plays: games=261, scrimmage plays=33483; GT primary = Q4+ with pre-play margin >= 21.
- quote_time_log: {'rows': 3432646, 'ncaaf_rows': 0}; results.jsonl: {'rows': 35508, 'ncaaf_rows': 0}.
- shadow_sim: {'NBA': 5536, 'NCAAB': 3889, 'NHL': 564} -> no NCAAF rows, no maker-ROI claim (guardrail 3).
- fs_parlay_legs: ncaaf_rows=0 (status=present_research_export_symlink); translated_main_fair rows used=0 (zero-vig synthetic banned).
- event_odds close: 25 NCAAF bowl events (2026-12-15..2026-12-26, 9 ET dates); alternate_spreads/alternate_totals + main-line player props only.
- Kalshi ladder_log: raw rows=269871, valid pregame tight tickers=1862, events=26, ET dates=10, markets={'spread': 764, 'teamtotal': 604, 'total': 494}. This is a bowl-only supplementary real-ask diagnostic, not official F3.

## 2. Mechanism: backup usage shifts in blowouts and garbage time
Ex-post diagnostic (game/ET-date clustered bootstrap, B=1000). Blowout = final abs margin >= 21; backup flag from strictly prior ET-date usage share (pass <0.30, rush <0.15, rec <0.10, or no prior games).

| test | n | blowout | non-blowout | delta | 95% CI | p |
|---|---:|---:|---:|---:|---|---:|
| backup_usage_share_rush | 522 | 0.5757 | 0.5211 | +0.0546 | [-0.0249, +0.1425] | 0.1518 |
| backup_usage_share_pass | 522 | 0.4664 | 0.4032 | +0.0632 | [-0.0328, +0.1607] | 0.1938 |
| backup_usage_share_rec | 520 | 0.5777 | 0.5676 | +0.0101 | [-0.0683, +0.0784] | 0.8152 |
| backup_carries_rush | 1602 | 4.1102 | 4.4145 | -0.3043 | [-0.7874, +0.2576] | 0.2677 |
| backup_attempts_pass | 469 | 11.5753 | 14.8233 | -3.2481 | [-5.8670, -0.8094] | 0.0160 |
| backup_receptions_rec | 1653 | 2.1486 | 2.2960 | -0.1474 | [-0.3376, +0.0428] | 0.1139 |
| team_gt_share_gt14q4 | 522 | 0.2322 | 0.0647 | +0.1675 | [+0.1512, +0.1843] | 0.0020 |
| team_gt_share_gt17q4 | 522 | 0.2075 | 0.0348 | +0.1727 | [+0.1557, +0.1901] | 0.0020 |
| team_gt_share_gt21q4 | 522 | 0.1917 | 0.0102 | +0.1815 | [+0.1657, +0.1983] | 0.0020 |
| team_gt_share_gt24q4 | 522 | 0.1423 | 0.0026 | +0.1397 | [+0.1178, +0.1617] | 0.0020 |
| team_gt_share_gt28q4 | 522 | 0.1131 | 0.0000 | +0.1131 | [+0.0933, +0.1349] | 0.0020 |
| team_gt_share_gt35q4 | 522 | 0.0524 | 0.0000 | +0.0524 | [+0.0353, +0.0722] | 0.0020 |
| team_gt_share_gt21q3 | 522 | 0.3025 | 0.0155 | +0.2871 | [+0.2518, +0.3218] | 0.0020 |
| team_gt_share_gt28q3 | 522 | 0.1785 | 0.0008 | +0.1778 | [+0.1421, +0.2166] | 0.0020 |
- GT-vs-full backup usage share (gt14q4): GT=0.6171 vs full=0.5446, delta=+0.0725 CI [+0.0490, +0.0958], p=0.0020, n=307.
- GT-vs-full backup usage share (gt17q4): GT=0.6357 vs full=0.5399, delta=+0.0958, n=249.
- GT-vs-full backup usage share (gt21q4): GT=0.6910 vs full=0.5639, delta=+0.1271 CI [+0.0890, +0.1649], p=0.0020, n=189.
- GT-vs-full backup usage share (gt24q4): GT=0.7282 vs full=0.5800, delta=+0.1482, n=137.
- GT-vs-full backup usage share (gt28q4): GT=0.7430 vs full=0.5902, delta=+0.1528, n=106.
- GT-vs-full backup usage share (gt35q4): GT=0.8337 vs full=0.6920, delta=+0.1418 CI [+0.0766, +0.2071], p=0.0020, n=48.
- GT-vs-full backup usage share (gt21q3): GT=0.6590 vs full=0.5683, delta=+0.0907, n=197.
- GT-vs-full backup usage share (gt28q3): GT=0.7092 vs full=0.5820, delta=+0.1271 CI [+0.0721, +0.1812], p=0.0020, n=110.
- Backup usage-share final-margin dose-response (ex-post diagnostic, >=21 vs <=7 clustered bootstrap):
  - rush: >=21=0.5757 vs <=7=0.5135, delta=+0.0622 CI [-0.0271, +0.1501], p=0.1798; buckets: 0-7=0.5135(n=190), 8-13=0.5087(n=82), 14-20=0.5511(n=82), 21+=0.5757(n=168).
  - pass: >=21=0.4664 vs <=7=0.3985, delta=+0.0680 CI [-0.0475, +0.1752], p=0.2398; buckets: 0-7=0.3985(n=190), 8-13=0.3877(n=82), 14-20=0.4298(n=82), 21+=0.4664(n=168).
  - rec: >=21=0.5777 vs <=7=0.5578, delta=+0.0199 CI [-0.0618, +0.1018], p=0.6733; buckets: 0-7=0.5578(n=189), 8-13=0.5550(n=82), 14-20=0.6027(n=82), 21+=0.5777(n=167).
- OOS logistic usage model (train ET<2026-12-01 -> test ET>=2026-12-01): n_test=749, Brier=0.0027 vs prior base 0.0027, logloss=0.0183 vs 0.0194.
- Late-game/PBP scoring mechanism (ex-post diagnostic, clustered bootstrap):
  - q4_pts_blowout: blowout=7.1905 vs non=7.3277, delta=-0.1372 CI [-1.2655, +1.0445], p=0.8112, n=522.
  - q4_share_blowout: blowout=0.2381 vs non=0.2751, delta=-0.0434 CI [-0.0813, -0.0025], p=0.0360, n=522.
  - h2_share_blowout: blowout=0.4528 vs non=0.4787, delta=-0.0380 CI [-0.0861, +0.0049], p=0.0959, n=522.
  - gt_pts_blowout: blowout=4.6190 vs non=0.4379, delta=+4.1812 CI [+3.3099, +5.1385], p=0.0020, n=522.
  - gt_pts_share_blowout: blowout=0.1690 vs non=0.0188, delta=+0.1452 CI [+0.1101, +0.1803], p=0.0020, n=522.
  - gt_vs_non_gt_ppp: GT=0.3952 vs non-GT=0.4655, delta=-0.0703 CI [-0.1353, -0.0041], p=0.0320, n=192.

## 3. Player props (main lines only): OOS, calibration, near-miss
- Panel rows=369; skipped={'player_unmatched': 25, 'dnp_or_missing_stat': 14, 'no_two_sided': 15}; split date=2026-12-22, n_train=176, n_test=193, test dates=5/4.

| variant | n | brier | logloss | ECE | reliability slope | hit |
|---|---:|---:|---:|---:|---:|---:|
| B1_MARKET | 193 | 0.2497 | 0.6926 | 0.0275 | 18.909378273993525 | 0.4819 |
| M_PRIOR | 193 | 0.3303 | 1.3447 | 0.2498 | 0.0007708293729900752 | 0.4819 |
| M_MARKET_BACKUP_BLOW | 193 | 0.2671 | 0.7284 | 0.1389 | 1.8342204873164167 | 0.4819 |
| M_MARKET_CAUSAL | 193 | 0.2760 | 0.7480 | 0.1612 | 0.4003276188633036 | 0.4819 |
- Real-ask edge>=0.03 ROI (M_PRIOR): n=170, ROI post-fee=-0.0978, CI [-0.2256, +0.0415], p=0.9081.
- Real-ask edge>=0.03 ROI (M_MARKET_BACKUP_BLOW): n=193, ROI post-fee=-0.1313, CI [-0.2715, -0.0102], p=0.9860.
- Real-ask edge>=0.03 ROI (M_MARKET_CAUSAL): n=193, ROI post-fee=-0.1313, CI [-0.2783, -0.0082], p=0.9790.
- Near-miss (exactly 0.5 from line) rate overall=0.0298; blowout=0.015748031496062992, non-blowout=0.0371900826446281; backup=0.018691588785046728, non-backup=0.03435114503816794.
- Near-miss rate by prop market player_pass_yds: 0.0244 (n=41).
- Near-miss rate by prop market player_rush_yds: 0.0000 (n=123).
- Near-miss rate by prop market player_reception_yds: 0.0488 (n=205).
- Mechanical inverse of near-miss over losses: n=4, hit=1.0000, post-fee ROI=0.8384 (ex-post selected, not tradable).

| p bin | n | mean pred | hit |
|---|---:|---:|---:|
| [0.5, 0.6) | 18 | 0.5785 | 0.3333 |
| [0.6, 0.7) | 175 | 0.6251 | 0.4971 |

## 4. Alt game lines (event_odds multi-book consensus & real Kalshi ladder)
- event_odds alt consensus rows=5327, split={'split_date': '2026-12-21', 'n_train': 2358, 'n_test': 2969}.
- alternate_totals: n=2792, hit=0.5383, mean market=0.4840; blowout hit=0.49015748031496065, market=0.485149139795989 (n_blowout=1016).
- alternate_spreads: n=2535, hit=0.5128, mean market=0.4963; blowout hit=0.5608695652173913, market=0.5039855151255451 (n_blowout=920).
- ex-post alt mechanism alternate_totals_blowout: delta hit-minus-market=-0.0776, CI [-0.2694, +0.1420], p=0.4535, n=2792 (not tradable).
- ex-post alt mechanism alternate_totals_exp_blowout: delta hit-minus-market=+0.1949, CI [+0.0322, +0.3629], p=0.0080, n=2792 (not tradable).
- ex-post alt mechanism alternate_spreads_blowout: delta hit-minus-market=+0.0633, CI [-0.2474, +0.3187], p=0.6454, n=2535 (not tradable).
- ex-post alt mechanism alternate_spreads_exp_blowout: delta hit-minus-market=+0.1929, CI [-0.0838, +0.4999], p=0.1898, n=2535 (not tradable).
- alt near-miss inverse mechanical: n=125, hit=0.8000, post-fee ROI=0.2879 (ex-post selected).

| alt variant | n | brier | logloss | ECE | hit |
|---|---:|---:|---:|---:|---:|
| B1_MARKET | 2969 | 0.1596 | 0.4819 | 0.0474 | 0.5173 |
| V_CAUSAL | 2969 | 0.2069 | 0.6371 | 0.1594 | 0.5173 |
- Alt real-ask edge>=0.03 ROI (V_CAUSAL): n=2510, ROI post-fee=-0.1627, CI [-0.2668, -0.0447], p=0.9950.
- Kalshi real ladder legs=1862, markets={'spread': 764, 'teamtotal': 604, 'total': 494}, coverage=10 ET dates / 26 games; split={'split_date': '2026-12-18', 'n_train': 505, 'n_test': 1357, 'train_dates': 4, 'test_dates': 6}.

| Kalshi variant | n | brier | logloss | ECE | reliability slope | hit |
|---|---:|---:|---:|---:|---:|---:|
| B1_MID | 1357 | 0.1849 | 0.5481 | 0.0805 | 1.0095721737829069 | 0.4989 |
| V_CAUSAL | 1357 | 0.2099 | 0.6370 | 0.1230 | 0.7985589816198847 | 0.4989 |
- Kalshi real-ask roi_edge03 ROI (V_CAUSAL): n=1121, ROI post-fee=-0.0195, CI [-0.1868, +0.1592], p=0.5974.
- Kalshi real-ask roi_edge05 ROI (V_CAUSAL): n=960, ROI post-fee=0.0031, CI [-0.1838, +0.2071], p=0.4805.
- Kalshi near-miss rate (spread): 0.0380 (n=764).
- Kalshi near-miss rate (total): 0.0385 (n=494).
- Kalshi near-miss rate (teamtotal): 0.0695 (n=604).
- Kalshi near-miss inverse rule (all): n=92, hit=0.5000, ROI post-fee=-0.0988, CI [-0.1737, -0.0153], p=0.9910.
- Kalshi near-miss inverse rule (spread): n=36, hit=0.5000, ROI post-fee=-0.1227, CI [-0.2581, -0.0392], p=1.0000.
- Kalshi near-miss inverse rule (teamtotal): n=43, hit=0.4651, ROI post-fee=-0.1336, CI [-0.2673, -0.0026], p=0.9770.
- ex-post Kalshi mechanism spread_blowout: delta hit-minus-mid=+0.2594, CI [+0.1770, +0.3331], p=0.0020, n=764 (not tradable).
- ex-post Kalshi mechanism spread_exp_blowout: delta hit-minus-mid=+0.0853, CI [-0.1552, +0.2614], p=0.4895, n=764 (not tradable).
- ex-post Kalshi mechanism total_blowout: delta hit-minus-mid=-0.1322, CI [-0.3794, +0.1304], p=0.3277, n=494 (not tradable).
- ex-post Kalshi mechanism total_exp_blowout: delta hit-minus-mid=+0.2761, CI [+0.0953, +0.4547], p=0.0040, n=494 (not tradable).
- ex-post Kalshi mechanism teamtotal_blowout: delta hit-minus-mid=-0.0823, CI [-0.2156, +0.0620], p=0.2817, n=604 (not tradable).
- ex-post Kalshi mechanism teamtotal_exp_blowout: delta hit-minus-mid=+0.0929, CI [-0.0013, +0.1887], p=0.0539, n=604 (not tradable).

| p bin | n | mean pred | hit |
|---|---:|---:|---:|
| [0.0, 0.1) | 304 | 0.0505 | 0.1908 |
| [0.1, 0.2) | 206 | 0.1481 | 0.3155 |
| [0.2, 0.3) | 162 | 0.2496 | 0.4259 |
| [0.3, 0.4) | 120 | 0.3473 | 0.5833 |
| [0.4, 0.5) | 109 | 0.4502 | 0.5596 |
| [0.5, 0.6) | 95 | 0.5523 | 0.6632 |
| [0.6, 0.7) | 88 | 0.6474 | 0.6932 |
| [0.7, 0.8) | 82 | 0.7473 | 0.7195 |
| [0.8, 0.9) | 90 | 0.8516 | 0.8667 |
| [0.9, 1.0) | 101 | 0.9484 | 0.9208 |

## 4b. Near-miss pregame predictability & inverse-side proxy (extended)
- props near-miss propensity model (train <=2026-12-22): n_test=193, prevalence train/test=0.0398/0.0207, AUC=0.373015873015873, Brier=0.0214 vs base 0.0207, logloss=0.1127 vs 0.1066; ex-post outcome label only.
- alt_game_lines near-miss propensity model (train <=2026-12-21): n_test=2969, prevalence train/test=0.0157/0.0182, AUC=0.4913220252842894, Brier=0.0179 vs base 0.0179, logloss=0.0917 vs 0.0911; ex-post outcome label only.
- kalshi near-miss propensity model (train <=2026-12-18): n_test=1357, prevalence train/test=0.0535/0.0464, AUC=0.5207919334658129, Brier=0.0450 vs base 0.0443, logloss=0.1972 vs 0.1884; ex-post outcome label only.
- Near-miss inverse proxy rule rules_oos/R1_prior_last_half: n=5 (n<20).
- Near-miss inverse proxy rule rules_oos/R2_prior_mean_toward_line: n=9 (n<20).
- Near-miss inverse proxy rule alt_rules_oos/R1_prior_half: n=52, hit=0.5000, ROI post-fee=-0.1173, CI [-0.1248, -0.1100], p=1.0000.
- Near-miss inverse proxy rule alt_rules_oos/R2_prior_toward_line: n=102, hit=0.5000, ROI post-fee=-0.1258, CI [-0.1323, -0.1180], p=1.0000.
- Near-miss inverse proxy rule kal_rules_oos/R1_prior_half: n=67, hit=0.5373, ROI post-fee=-0.0683, CI [-0.1685, +0.0390], p=0.8911.
- Near-miss inverse proxy rule kal_rules_oos/R2_prior_toward_line: n=73, hit=0.5342, ROI post-fee=-0.0608, CI [-0.1611, +0.0575], p=0.8462.

| alt market | exp_blow | offset bin | n | games | hit | market | delta | 95% CI | p |
|---|---|---|---:|---:|---:|---:|---:|---|---:|
| alternate_totals | True | le_-7 | 126 | 3 | 1.0000 | 0.8401 | +0.1599 | [+0.1588, +0.1607] | 0.0020 |
| alternate_totals | True | -7_-3 | 24 | 3 | 1.0000 | 0.6155 | +0.3845 | [+0.3808, +0.3903] | 0.0020 |
| alternate_totals | True | -3_3 | 36 | 3 | 1.0000 | 0.4941 | +0.5059 | [+0.4964, +0.5118] | 0.0020 |
| alternate_totals | True | 3_7 | 24 | 3 | 1.0000 | 0.3741 | +0.6259 | [+0.6153, +0.6322] | 0.0020 |
| alternate_totals | True | ge_7 | 128 | 3 | 0.2812 | 0.1746 | +0.1067 | [-0.1755, +0.4992] | 0.6074 |
| alternate_totals | False | le_-7 | 847 | 22 | 0.8678 | 0.8355 | +0.0323 | [-0.0622, +0.1230] | 0.4655 |
| alternate_totals | False | -7_-3 | 176 | 22 | 0.6591 | 0.6196 | +0.0395 | [-0.1644, +0.2423] | 0.6873 |
| alternate_totals | False | -3_3 | 264 | 22 | 0.6136 | 0.4965 | +0.1171 | [-0.0894, +0.2998] | 0.2537 |
| alternate_totals | False | 3_7 | 176 | 22 | 0.5114 | 0.3775 | +0.1338 | [-0.0819, +0.3388] | 0.2498 |
| alternate_totals | False | ge_7 | 991 | 22 | 0.1554 | 0.1687 | -0.0133 | [-0.1118, +0.0935] | 0.7792 |
| alternate_spreads | True | le_-7 | 115 | 3 | 0.3304 | 0.1760 | +0.1544 | [-0.1810, +0.8175] | 0.6214 |
| alternate_spreads | True | -7_-3 | 24 | 3 | 0.6250 | 0.3772 | +0.2478 | [-0.3861, +0.6195] | 0.5235 |
| alternate_spreads | True | -3_3 | 36 | 3 | 0.6667 | 0.4929 | +0.1738 | [-0.5000, +0.5133] | 0.5375 |
| alternate_spreads | True | 3_7 | 24 | 3 | 0.9167 | 0.6013 | +0.3154 | [+0.1383, +0.4082] | 0.0020 |
| alternate_spreads | True | ge_7 | 103 | 3 | 1.0000 | 0.8176 | +0.1824 | [+0.1686, +0.1943] | 0.0020 |
| alternate_spreads | False | le_-7 | 837 | 22 | 0.1637 | 0.1676 | -0.0039 | [-0.1082, +0.1196] | 0.8731 |
| alternate_spreads | False | -7_-3 | 173 | 22 | 0.4104 | 0.3710 | +0.0394 | [-0.1494, +0.2417] | 0.7732 |
| alternate_spreads | False | -3_3 | 253 | 22 | 0.4625 | 0.5054 | -0.0429 | [-0.2452, +0.1566] | 0.6214 |
| alternate_spreads | False | 3_7 | 171 | 22 | 0.6316 | 0.6390 | -0.0074 | [-0.2046, +0.1696] | 0.9331 |
| alternate_spreads | False | ge_7 | 799 | 22 | 0.8323 | 0.8396 | -0.0073 | [-0.1619, +0.1174] | 0.9630 |
- WARNING: 10 of 20 offset cells have <5 games; their cluster-bootstrap CIs understate uncertainty (e.g. expected-blowout cells come from only 2 bowl games). Treat these as descriptive only.
- Note: a realized near-miss is only known after the game resolves, so inverse-side selection conditioned on a realized near-miss is ex-post and not tradable; the pregame proxy rules above test whether a predictable proxy can be traded.

## 5. Frozen evaluator & blind recompute (Kalshi real-ask diagnostic)
- frozen_evaluator rows=1357, variant=DIAG_KALSHI_CAUSAL, metrics={"n": 1357, "brier": 0.2099193396812944, "brier_model": 0.2099193396812944, "brier_market": 0.18490681650700072, "brier_skill_vs_market": -0.13527096321701415, "log_loss": 0.6370461607368787, "ece_10bin": 0.12301178516976809, "roi_pre_fee": 0.2426333753982953, "roi_post_fee": 0.18828907193176236, "hit_rate": 0.498894620486367, "p_value_roi_post_fee_le0": 0.09345327336331834}.
- Note: frozen_evaluator canonical ROI uses the market baseline price, not the real Kalshi ask; the real-ask edge ROI with exact ceil fee is reported in Section 4 and in the metrics JSON (CI crosses 0; no EDGE claim).
- blind_recompute={"result": "REPRO_OK_NO_EDGE", "label_sanity": "OK", "label_sanity_code": null, "label_check": {"label_sanity": "OK", "label_sanity_code": null, "promotion": null, "n": 1357, "checked": true, "corr": 0.5348953247493895, "brier": 0.18490681650700072, "brier_inverse": 0.468665106853353, "std_p_mkt": 0.2649112324505641, "diagnostic": "label sanity OK: n=1357, corr(p_mkt, y)=0.534895, brier(p_mkt, y)=0.184907, brier(1 - p_mkt, y)=0.468665", "groups": [{"scope": "market=spread", "label_sanity": "OK", "n": 561, "corr": 0.4905993407564678, "brier": 0.18778190730837788, "brier_inverse": 0.463503832442 (reproduction only; no promotion claimed).

## 6. Multiplicity, leakage checks & verdict
- Global formal tests=94 (including failures/diagnostics counted in ledger), BH<=0.05=34, Holm<=0.05=0; positive-ROI BH-significant cells=0.
- Leakage checks: all kickoff UTC converted to America/New_York ET slate_date; prior features use strictly earlier ET dates; Nov 28-29 excluded; no ex-post blowout/GT feature enters pregame models; translated_main_fair used=0; no train/test game overlap in chronological walk-forward.
- Verdict: **INCONCLUSIVE** (`EDGE=False`, `DEPLOYABLE_FIX=False`). Fail-closed gates: F1/F2 multi-season NCAAF games/players/odds (2023-24..2025-26) absent locally; only 2026 season (data/raw/cfb/games.jsonl 336, data/raw/cfb/players.jsonl 2026-10-27..2026-12-26); official F3 research/model_continuous/quote_time_log and research/forward_tracker/results.jsonl NCAAF rows=0 (<15 ET dates, <23k legs); no NCAAF alternate player ladders (only main-line player props, 25 bowl events / 9 ET dates); Kalshi ladder diagnostic is bowl-only (9-10 ET dates, real KXNCAAFSPREAD/KXNCAAFTOTAL/KXNCAAFTEAMTOTAL) and not the official research/model_continuous/quote_time_log and research/forward_tracker/results.jsonl F3 source; no maker-ROI claim: shadow_sim has 0 NCAAF rows; no translated_main_fair rows used.
- Strongest counterargument: blowout score state mechanically drives backup usage, closing spreads already price blowout risk, and local data cannot support multi-season OOS or official F3 coverage; no diagnostic cell clears BH/Holm with positive clustered-CI ROI after exact taker fees.

## 7. Artifacts
- Script: `research/freebuff_runs/fbq_fs_20261229_1942_0152_ncaaf_blowout_garbage_time_usage.py`
- Metrics JSON: `research/freebuff_runs/fbq_fs_20261229_1942_0152_ncaaf_blowout_garbage_time_usage.json`
- Report: `research/freebuff_runs/fbq_fs_20261229_1942_0152_ncaaf_blowout_garbage_time_usage.md`
- Variant ledger CSV: `research/freebuff_runs/fbq_fs_20261229_1942_0152_ncaaf_blowout_garbage_time_usage_variant_ledger.csv`
- Raw OOS prediction panel deleted after non-EDGE/INCONCLUSIVE verdict per disk hygiene; only compact JSON, MD, ledger CSV and script remain.
