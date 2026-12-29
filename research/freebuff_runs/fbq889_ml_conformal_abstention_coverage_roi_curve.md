# FBQ-889: Conformal risk control / selective prediction on FBQ-846 CatBoost (coverage-ROI curve)

Research run: 2026-12-28. Research only. Read-only derived files. No SQLite database was opened or changed. No recorder, live model, port, trading API, running process, git commit or push was touched. All new files are inside `/workspace/master-betting/research/freebuff_runs/`. Heavy CatBoost training and cluster bootstrap sweeps ran in Agent37 Tier 2 cloud sandboxes; local Python built compact panels, ran the global BH/Holm rollup and formatted this report.

## 1. Verdict and strongest counterargument

- **Verdict: NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`); confidence: high for rejecting positive fee-adjusted low-coverage ROI across tested historical cells, moderate for the F3 window because the F3 test window has 12 ET dates (<15 required).

- **F3 status: INCONCLUSIVE** (Dec-2026 fixed test window 2026-12-11..2026-12-27 has 12 ET dates vs 15 required; the full quote_time_log+results coverage is multi-date, but the fixed post-Dec-10 test window itself is below the 15-date gate, so F3 alone cannot certify EDGE).

- **Strongest counterargument first:** Low coverage leaves tiny samples and wide CIs; a positive top-1-5% ROI can be selection noise, and the conformal threshold calibrated on a short prior window can drift. We therefore require n>=50, >=15 ET dates, both game- and ET-date-clustered 95% CI lower bounds >0, global BH and Holm <=0.05, and beating both B1 close and Kalshi mid on Brier/log-loss at real asks.

- **Gate check:** 442 coverage-ROI cells tested; gate-passing cells (n>=50, >=15 dates, both CI lower bounds >0, global BH<=0.05, Holm<=0.05) = 0; F3 model-beats-mid comparisons = 0; F3 model-beats-B1 comparisons = 4; F3 test ET dates = 12; global beneficial BH = 0, beneficial Holm = 0.

## 2. Objective / hypothesis

- Parent diagnosis (FBQ-846): CatBoost optimized EV globally; most predictions are near the ask where fees dominate, and abstaining on all but the most confident cases is untested.

- Hypothesis: at low coverage (top 2-5% by conformal-calibrated margin) fee-adjusted ROI at real asks is positive OOS.

- Counterargument tested first: tiny coverage gives tiny n and wide CIs; selection noise and threshold drift can manufacture a positive curve.

## 3. Data, fixed splits and guardrails

- Historical panels rebuilt from the parent verified inputs: NBA assists/threes 44,817 contract rows; NHL points 7,572 rows. Real-vig consensus prices (books>=2, overround>1.02); `translated_main_fair` used=0.

- Season walk-forward: train seasons < test season (expanding), test 2024-25, 2025-26 (NHL also partial 2026-27); no Nov 28-29 rows fit. Split-conformal threshold calibrated on a held-out 25% of games from the most recent training season.

- Dec-2026 F3 real Kalshi legs: 20,124 target legs over 20 ET dates; fixed split train 2026-12-03..2026-12-10 (6,840 rows) and test 2026-12-11..2026-12-27 (13,284 rows), zero game overlap. Uses the full multi-date `quote_time_log` (584 files) joined to `results.jsonl`; parent full-universe audit: 53,449 graded pregame legs / 20 ET dates / 809 games (passes 15+ dates / 23k+ legs); this study's target-prop subset is 20,124 legs / 20 ET dates. ET dates from `game_start_utc` in America/New_York; box-score ET verification: {'NBA': {'box_games': 256, 'matched': 256, 'date_eq_et_frac': 1.0}, 'NHL': {'box_games': 492, 'matched': 492, 'date_eq_et_frac': 1.0}}.

- Real asks only (quote_time_log Kalshi ask), spread<=0.05, ask in [0.05,0.97], exact taker fee `ceil(7*p*(1-p)*100)/100`, DNP excluded; no maker-ROI claim; B1 close from sharp_event_odds exact-line player props where available.

## 4. Methods

- CatBoost log-loss model (parent FBQ-846 features; depth 4, 350 iterations, lr 0.05) trained walk-forward; conformal nonconformity score = p_model(selected side) - real ask. For each target coverage c in 1-50%, split-conformal threshold is the (1-c) quantile of held-out calibration scores; selected test rows have score >= threshold. A direct top-c% test-set oracle curve is also reported. Every selected cell gets game- and ET-date-clustered 95% bootstrap CIs, one-sided p, and a price-band-matched random-selection placebo (200 draws).

- New candidate features (strictly prior, WF-tested): NBA `cand_min_vol8` (prior 8-game minutes std), `cand_opp_cong4` (opponent prior 4-day congestion); NHL `cand_point_vol8` and `cand_sog_vol8` (prior 8-game points/SOG std); F3 `box_min_trend` (box_min3 - box_min8) and `box_min_vol8` (prior 8-game box minutes std). Each was added alone to the base model and tested OOS on every test season/cell. Global BH and Holm across all formal cells.

## 5. Dec-2026 F3 real-ask results (primary)

F3 test split rows: 13,284; test ET dates: 12; fixed-split hyperparams: ["2026-12-11", "2026-12-27"]; system status for the F3 coverage-ROI gate = **INCONCLUSIVE**.

### 5.1 Model vs Kalshi mid and B1 close (Brier/log-loss, full test)

| sport | market | family | model | estimate | ci_game_lo | ci_game_hi | p_value | n | dates |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| NBA | player_assists | f3_mid_brier | cb_logloss | 0.0079 | 0.0045 | 0.0114 | 0.0000 | 4236 | 12 |
| NBA | player_assists | f3_mid_logloss | cb_logloss | 0.0279 | 0.0164 | 0.0406 | 0.0000 | 4236 | 12 |
| NBA | player_assists | f3_b1_brier | cb_logloss | 0.0260 | 0.0051 | 0.0514 | 0.0351 | 301 | 8 |
| NBA | player_assists | f3_b1_logloss | cb_logloss | 0.0727 | 0.0180 | 0.1375 | 0.0258 | 301 | 8 |
| NBA | player_threes | f3_mid_brier | cb_logloss | 0.0026 | 0.0007 | 0.0045 | 0.0090 | 5676 | 12 |
| NBA | player_threes | f3_mid_logloss | cb_logloss | 0.0106 | 0.0034 | 0.0177 | 0.0028 | 5676 | 12 |
| NBA | player_threes | f3_b1_brier | cb_logloss | -0.0003 | -0.0102 | 0.0093 | 0.9493 | 392 | 8 |
| NBA | player_threes | f3_b1_logloss | cb_logloss | -0.0001 | -0.0247 | 0.0241 | 0.9910 | 392 | 8 |
| NHL | player_points | f3_mid_brier | cb_logloss | 0.0023 | -0.0006 | 0.0055 | 0.1467 | 2458 | 8 |
| NHL | player_points | f3_mid_logloss | cb_logloss | 0.0086 | -0.0036 | 0.0213 | 0.1876 | 2458 | 8 |
| NHL | player_points | f3_b1_brier | cb_logloss | -0.0001 | -0.0090 | 0.0117 | 0.9898 | 312 | 5 |
| NHL | player_points | f3_b1_logloss | cb_logloss | -0.0013 | -0.0239 | 0.0263 | 0.9182 | 312 | 5 |

### 5.2 Conformal coverage-ROI curve (real Kalshi asks, exact fee, cluster CIs, placebo)

| sport | market | target_coverage_pct | realized_coverage_pct | n | dates | games | mean_price | hit_rate | roi_pct | roi_ci_game_lo | roi_ci_game_hi | roi_ci_date_lo | roi_ci_date_hi | p_roi_game | placebo_mean_roi_pct | placebo_p | q_bh_global | p_holm_global |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| NBA | player_assists | 1.0000 | 0.4249 | 18 | 7 | 13 | 0.3694 | 0.3333 | 28.5239 | -73.2620 | 136.7238 | -69.1358 | 172.3692 | 0.6264 | -22.3974 | 0.1294 | 0.8006 | 1.0000 |
| NBA | player_assists | 2.0000 | 1.6761 | 71 | 11 | 47 | 0.4873 | 0.4507 | -0.9060 | -33.9451 | 35.3492 | -30.2295 | 40.4099 | 0.9587 | -14.0976 | 0.2090 | 0.9850 | 1.0000 |
| NBA | player_assists | 3.0000 | 2.2191 | 94 | 11 | 53 | 0.4893 | 0.4681 | 4.3907 | -23.5262 | 35.1934 | -19.3850 | 34.7854 | 0.7737 | -14.7934 | 0.0746 | 0.9087 | 1.0000 |
| NBA | player_assists | 4.0000 | 2.8093 | 119 | 11 | 61 | 0.5031 | 0.4790 | 0.0210 | -20.8799 | 24.2023 | -19.0723 | 28.8818 | 0.9986 | -13.0713 | 0.1194 | 0.9986 | 1.0000 |
| NBA | player_assists | 5.0000 | 2.9981 | 127 | 11 | 63 | 0.5052 | 0.4803 | -1.6737 | -24.3225 | 23.0782 | -20.9689 | 25.8629 | 0.8871 | -12.1666 | 0.1692 | 0.9453 | 1.0000 |
| NBA | player_assists | 7.5000 | 5.0283 | 213 | 12 | 79 | 0.5262 | 0.5070 | -5.0553 | -21.9900 | 13.5722 | -19.6078 | 13.3739 | 0.5816 | -10.1849 | 0.3035 | 0.7716 | 1.0000 |
| NBA | player_assists | 10.0000 | 7.2710 | 308 | 12 | 88 | 0.5559 | 0.5455 | -1.6824 | -18.0831 | 17.6591 | -14.3360 | 11.7645 | 0.8552 | -7.4108 | 0.2189 | 0.9419 | 1.0000 |
| NBA | player_assists | 15.0000 | 13.2200 | 560 | 12 | 96 | 0.5854 | 0.5768 | -5.4854 | -15.8530 | 6.3711 | -13.8061 | 1.5876 | 0.3494 | -7.5053 | 0.3383 | 0.5418 | 1.0000 |
| NBA | player_assists | 20.0000 | 18.1067 | 767 | 12 | 96 | 0.5986 | 0.5919 | -6.1766 | -15.9299 | 3.5761 | -13.7948 | 0.0524 | 0.2290 | -7.1592 | 0.4129 | 0.3872 | 1.0000 |
| NBA | player_assists | 25.0000 | 23.3239 | 988 | 12 | 96 | 0.6063 | 0.5962 | -7.9485 | -16.2453 | 0.4190 | -15.6771 | -0.7549 | 0.0746 | -7.4125 | 0.5473 | 0.1772 | 1.0000 |
| NBA | player_assists | 30.0000 | 29.8867 | 1266 | 12 | 96 | 0.6186 | 0.6003 | -10.7075 | -17.7867 | -3.6979 | -16.8545 | -4.6124 | 0.0042 | -7.6759 | 0.8109 | 0.0165 | 1.0000 |
| NBA | player_assists | 40.0000 | 39.6128 | 1678 | 12 | 96 | 0.6330 | 0.6174 | -10.2692 | -16.8249 | -3.8454 | -15.9520 | -4.0529 | 0.0037 | -7.6531 | 0.7910 | 0.0149 | 1.0000 |
| NBA | player_assists | 50.0000 | 52.1483 | 2209 | 12 | 96 | 0.6146 | 0.5989 | -10.9543 | -16.6804 | -5.3417 | -15.7696 | -5.7723 | 0.0004 | -8.5699 | 0.8507 | 0.0021 | 0.1502 |
| NBA | player_threes | 1.0000 | 0.1057 | 6 | 5 | 6 | 0.3783 | 0.3333 | -32.4679 | -100.0000 | 61.9460 | -100.0000 | 21.2956 | 0.4608 | -13.2591 | 0.5174 | 0.6759 | 1.0000 |
| NBA | player_threes | 2.0000 | 0.5814 | 33 | 10 | 24 | 0.3273 | 0.3030 | -22.1684 | -59.6524 | 22.6900 | -49.6789 | 3.2233 | 0.3151 | -16.7473 | 0.5124 | 0.5027 | 1.0000 |
| NBA | player_threes | 3.0000 | 1.1628 | 66 | 11 | 47 | 0.3447 | 0.3636 | 14.9446 | -33.4281 | 80.9658 | -30.6198 | 76.0809 | 0.6088 | -16.2186 | 0.0796 | 0.7889 | 1.0000 |
| NBA | player_threes | 4.0000 | 1.6032 | 91 | 11 | 57 | 0.3885 | 0.3956 | 12.3724 | -33.8169 | 70.6830 | -32.0668 | 59.3628 | 0.6448 | -13.3556 | 0.1095 | 0.8144 | 1.0000 |
| NBA | player_threes | 5.0000 | 2.5194 | 143 | 12 | 71 | 0.4359 | 0.4266 | 3.4719 | -26.3490 | 40.7696 | -34.3407 | 44.6587 | 0.8471 | -13.3941 | 0.1493 | 0.9418 | 1.0000 |
| NBA | player_threes | 7.5000 | 4.4221 | 251 | 12 | 89 | 0.5312 | 0.5458 | 6.0696 | -12.7504 | 32.1013 | -16.4991 | 31.1048 | 0.5942 | -9.1706 | 0.0846 | 0.7836 | 1.0000 |
| NBA | player_threes | 10.0000 | 6.0958 | 346 | 12 | 94 | 0.5627 | 0.5809 | 7.1282 | -9.1771 | 25.6840 | -9.4392 | 27.0537 | 0.4429 | -8.3684 | 0.0448 | 0.6551 | 1.0000 |
| NBA | player_threes | 15.0000 | 11.0641 | 628 | 12 | 96 | 0.6043 | 0.6131 | 0.7942 | -10.4209 | 13.1552 | -11.3450 | 16.3586 | 0.8967 | -7.6009 | 0.0746 | 0.9493 | 1.0000 |
| NBA | player_threes | 20.0000 | 16.3319 | 927 | 12 | 96 | 0.6263 | 0.6440 | 1.1314 | -7.3083 | 9.6582 | -8.3977 | 13.4937 | 0.8004 | -7.0897 | 0.0398 | 0.9213 | 1.0000 |
| NBA | player_threes | 25.0000 | 22.0049 | 1249 | 12 | 96 | 0.6336 | 0.6477 | -0.3332 | -7.1632 | 7.1820 | -8.6535 | 10.2134 | 0.9319 | -7.1241 | 0.0249 | 0.9656 | 1.0000 |
| NBA | player_threes | 30.0000 | 28.1008 | 1595 | 12 | 96 | 0.6336 | 0.6395 | -3.2351 | -9.2571 | 3.2382 | -10.1226 | 5.7534 | 0.3321 | -7.0961 | 0.0945 | 0.5194 | 1.0000 |
| NBA | player_threes | 40.0000 | 38.4954 | 2185 | 12 | 96 | 0.6239 | 0.6288 | -2.9337 | -7.9705 | 2.7538 | -9.0155 | 4.9901 | 0.2851 | -7.6021 | 0.0498 | 0.4613 | 1.0000 |
| NBA | player_threes | 50.0000 | 50.8809 | 2888 | 12 | 96 | 0.6019 | 0.6042 | -4.3830 | -8.8372 | 0.7802 | -9.3703 | 1.4257 | 0.0831 | -7.5730 | 0.0995 | 0.1900 | 1.0000 |
| NHL | player_points | 1.0000 | 0.2848 | 7 | 3 | 6 | 0.2200 | 0.1429 | -50.7389 | -100.0000 | 72.4138 | -100.0000 | -13.7931 | 0.3211 | -34.7545 | 0.5124 | 0.5074 | 1.0000 |
| NHL | player_points | 2.0000 | 0.5289 | 13 | 6 | 11 | 0.3646 | 0.3846 | -21.7940 | -78.6325 | 37.3951 | -56.8437 | 1.2873 | 0.4847 | -23.7494 | 0.4428 | 0.7047 | 1.0000 |
| NHL | player_points | 3.0000 | 1.5053 | 37 | 8 | 21 | 0.5368 | 0.5676 | -18.6895 | -48.8129 | 12.2540 | -38.2799 | -2.9231 | 0.2232 | -14.9186 | 0.5721 | 0.3813 | 1.0000 |
| NHL | player_points | 4.0000 | 3.0513 | 75 | 8 | 28 | 0.5759 | 0.6000 | -14.0841 | -35.1246 | 4.6150 | -30.3865 | 1.4343 | 0.1932 | -12.4590 | 0.5323 | 0.3477 | 1.0000 |
| NHL | player_points | 5.0000 | 4.7600 | 117 | 8 | 37 | 0.6079 | 0.6068 | -11.2585 | -26.4897 | 3.3925 | -20.9604 | -3.0204 | 0.1557 | -10.8810 | 0.5075 | 0.3021 | 1.0000 |
| NHL | player_points | 7.5000 | 8.1774 | 201 | 8 | 49 | 0.6517 | 0.6468 | -4.4100 | -15.7053 | 8.1783 | -10.1130 | 4.0585 | 0.5156 | -8.4254 | 0.2488 | 0.7257 | 1.0000 |
| NHL | player_points | 10.0000 | 10.5370 | 259 | 8 | 52 | 0.6508 | 0.6486 | -2.8751 | -15.0979 | 10.7369 | -10.0729 | 2.8011 | 0.6592 | -8.7078 | 0.1940 | 0.8275 | 1.0000 |
| NHL | player_points | 15.0000 | 16.8430 | 414 | 8 | 54 | 0.6612 | 0.6836 | -0.8120 | -10.5592 | 10.9664 | -6.2083 | 6.1468 | 0.8828 | -8.6992 | 0.0597 | 0.9453 | 1.0000 |
| NHL | player_points | 20.0000 | 22.8641 | 562 | 8 | 54 | 0.6748 | 0.6851 | -1.4170 | -9.9415 | 8.3140 | -4.8362 | 2.7753 | 0.7661 | -7.6590 | 0.0846 | 0.9056 | 1.0000 |
| NHL | player_points | 25.0000 | 27.5020 | 676 | 8 | 54 | 0.6816 | 0.7012 | -1.6110 | -9.2681 | 6.6579 | -5.7957 | 3.5741 | 0.7012 | -7.4000 | 0.0597 | 0.8601 | 1.0000 |
| NHL | player_points | 30.0000 | 32.7909 | 806 | 8 | 54 | 0.6824 | 0.7010 | -3.1952 | -10.0538 | 4.0914 | -5.7765 | 0.2128 | 0.3869 | -7.5437 | 0.0697 | 0.5852 | 1.0000 |
| NHL | player_points | 40.0000 | 41.2937 | 1015 | 8 | 54 | 0.6736 | 0.6916 | -3.1412 | -11.7456 | 7.7838 | -7.6949 | 1.5505 | 0.5352 | -7.8670 | 0.0846 | 0.7407 | 1.0000 |
| NHL | player_points | 50.0000 | 50.6916 | 1246 | 8 | 54 | 0.6572 | 0.6693 | -6.3645 | -13.2211 | 2.3063 | -10.2470 | -2.0616 | 0.1274 | -8.5768 | 0.2090 | 0.2607 | 1.0000 |

### 5.3 Direct top-coverage curve (oracle coverage on test)

| sport | market | target_coverage_pct | realized_coverage_pct | n | dates | mean_price | hit_rate | roi_pct | roi_ci_game_lo | roi_ci_date_lo | p_roi_game | placebo_p | q_bh_global |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| NBA | player_assists | 1.0000 | 1.0151 | 43 | 11 | 0.4505 | 0.3953 | 2.8201 | -46.3716 | -40.2555 | 0.9170 | 0.1940 | 0.9575 |
| NBA | player_assists | 2.0000 | 2.0066 | 85 | 11 | 0.4847 | 0.4588 | 2.0486 | -26.0940 | -23.7962 | 0.8954 | 0.1294 | 0.9493 |
| NBA | player_assists | 3.0000 | 3.0217 | 128 | 11 | 0.5025 | 0.4766 | -2.4418 | -23.3693 | -21.3928 | 0.8348 | 0.2537 | 0.9374 |
| NBA | player_assists | 4.0000 | 4.0132 | 170 | 12 | 0.5094 | 0.4941 | -2.6885 | -23.1298 | -20.7336 | 0.8028 | 0.1642 | 0.9213 |
| NBA | player_assists | 5.0000 | 5.0047 | 212 | 12 | 0.5249 | 0.5047 | -5.1898 | -21.9971 | -19.8283 | 0.5732 | 0.2488 | 0.7648 |
| NBA | player_assists | 7.5000 | 7.5071 | 318 | 12 | 0.5546 | 0.5566 | 2.3124 | -14.7130 | -11.9963 | 0.8029 | 0.0796 | 0.9213 |
| NBA | player_assists | 10.0000 | 10.0094 | 424 | 12 | 0.5730 | 0.5755 | 0.4864 | -12.3129 | -12.0567 | 0.9459 | 0.1045 | 0.9781 |
| NBA | player_assists | 15.0000 | 15.0142 | 636 | 12 | 0.5859 | 0.5770 | -4.6458 | -14.8578 | -12.7754 | 0.4087 | 0.2040 | 0.6162 |
| NBA | player_assists | 20.0000 | 20.0189 | 848 | 12 | 0.5983 | 0.5920 | -7.4600 | -16.6259 | -14.1806 | 0.1191 | 0.4726 | 0.2497 |
| NBA | player_assists | 25.0000 | 25.0000 | 1059 | 12 | 0.6120 | 0.6006 | -7.9792 | -16.1889 | -15.5703 | 0.0678 | 0.4975 | 0.1642 |
| NBA | player_assists | 30.0000 | 30.0047 | 1271 | 12 | 0.6178 | 0.5995 | -10.8680 | -17.8319 | -16.9453 | 0.0036 | 0.8159 | 0.0147 |
| NBA | player_assists | 40.0000 | 40.0142 | 1695 | 12 | 0.6339 | 0.6183 | -10.3770 | -16.9011 | -15.8607 | 0.0032 | 0.8109 | 0.0134 |
| NBA | player_assists | 50.0000 | 50.0000 | 2118 | 12 | 0.6196 | 0.6034 | -10.7326 | -16.9417 | -15.8380 | 0.0009 | 0.8060 | 0.0046 |
| NHL | player_points | 1.0000 | 1.0171 | 25 | 8 | 0.4772 | 0.5200 | -18.8964 | -55.1304 | -41.5376 | 0.3842 | 0.4279 | 0.5828 |
| NHL | player_points | 2.0000 | 2.0342 | 50 | 8 | 0.5544 | 0.5600 | -18.6758 | -43.1745 | -37.5474 | 0.1551 | 0.5920 | 0.3021 |
| NHL | player_points | 3.0000 | 3.0106 | 74 | 8 | 0.5726 | 0.5946 | -14.5319 | -36.0592 | -31.1390 | 0.1838 | 0.5174 | 0.3352 |
| NHL | player_points | 4.0000 | 4.0277 | 99 | 8 | 0.6069 | 0.6061 | -14.4523 | -31.4995 | -28.4007 | 0.0895 | 0.5622 | 0.1999 |
| NHL | player_points | 5.0000 | 5.0041 | 123 | 8 | 0.6126 | 0.6098 | -11.7495 | -26.9840 | -22.1566 | 0.1375 | 0.5473 | 0.2766 |
| NHL | player_points | 7.5000 | 7.5264 | 185 | 8 | 0.6484 | 0.6486 | -5.8251 | -19.8110 | -14.5186 | 0.4504 | 0.2786 | 0.6627 |
| NHL | player_points | 10.0000 | 10.0081 | 246 | 8 | 0.6527 | 0.6504 | -2.8635 | -16.1926 | -8.5317 | 0.6807 | 0.1343 | 0.8453 |
| NHL | player_points | 15.0000 | 15.0122 | 369 | 8 | 0.6641 | 0.6802 | -2.4396 | -11.8980 | -6.5904 | 0.6293 | 0.1194 | 0.8023 |
| NHL | player_points | 20.0000 | 20.0163 | 492 | 8 | 0.6664 | 0.6789 | -0.8394 | -9.0547 | -3.7930 | 0.8613 | 0.0597 | 0.9419 |
| NHL | player_points | 25.0000 | 25.0203 | 615 | 8 | 0.6811 | 0.6992 | -0.1203 | -8.2801 | -4.2116 | 0.9794 | 0.0199 | 0.9937 |
| NHL | player_points | 30.0000 | 30.0244 | 738 | 8 | 0.6852 | 0.7046 | -1.9155 | -8.7507 | -5.1263 | 0.6139 | 0.0647 | 0.7889 |
| NHL | player_points | 40.0000 | 40.0325 | 984 | 8 | 0.6749 | 0.6911 | -3.0798 | -11.7975 | -7.2508 | 0.5512 | 0.0945 | 0.7492 |
| NHL | player_points | 50.0000 | 50.0000 | 1229 | 8 | 0.6596 | 0.6721 | -5.9508 | -13.0688 | -10.0354 | 0.1722 | 0.1741 | 0.3211 |
| NBA | player_threes | 1.0000 | 1.0042 | 57 | 11 | 0.3335 | 0.3158 | -18.5967 | -50.8477 | -42.1903 | 0.2596 | 0.5522 | 0.4257 |
| NBA | player_threes | 2.0000 | 2.0085 | 114 | 12 | 0.4215 | 0.4298 | 9.9261 | -25.8908 | -33.9857 | 0.6495 | 0.0945 | 0.8174 |
| NBA | player_threes | 3.0000 | 3.0127 | 171 | 12 | 0.4739 | 0.4795 | 8.3819 | -18.1594 | -29.1035 | 0.5801 | 0.0597 | 0.7716 |
| NBA | player_threes | 4.0000 | 4.0169 | 228 | 12 | 0.5144 | 0.5219 | 6.3511 | -14.4312 | -19.1094 | 0.6099 | 0.0647 | 0.7889 |
| NBA | player_threes | 5.0000 | 5.0035 | 284 | 12 | 0.5445 | 0.5599 | 6.9681 | -11.5420 | -12.0757 | 0.4923 | 0.0647 | 0.7113 |
| NBA | player_threes | 7.5000 | 7.5053 | 426 | 12 | 0.5830 | 0.5986 | 3.5156 | -9.5377 | -11.1143 | 0.6430 | 0.0498 | 0.8144 |
| NBA | player_threes | 10.0000 | 10.0070 | 568 | 12 | 0.5929 | 0.6021 | 1.6169 | -10.7204 | -10.9685 | 0.8103 | 0.0597 | 0.9213 |
| NBA | player_threes | 15.0000 | 15.0106 | 852 | 12 | 0.6230 | 0.6408 | 1.1445 | -7.7193 | -9.0414 | 0.8116 | 0.0398 | 0.9213 |
| NBA | player_threes | 20.0000 | 20.0141 | 1136 | 12 | 0.6310 | 0.6461 | -0.8163 | -8.0521 | -9.2017 | 0.8373 | 0.0448 | 0.9374 |
| NBA | player_threes | 25.0000 | 25.0000 | 1419 | 12 | 0.6344 | 0.6448 | -1.3021 | -7.7091 | -8.9978 | 0.7130 | 0.0846 | 0.8680 |
| NBA | player_threes | 30.0000 | 30.0035 | 1703 | 12 | 0.6357 | 0.6430 | -3.4963 | -9.3451 | -10.2343 | 0.2768 | 0.1045 | 0.4515 |
| NBA | player_threes | 40.0000 | 40.0106 | 2271 | 12 | 0.6213 | 0.6266 | -3.2927 | -8.1771 | -9.3814 | 0.2188 | 0.0647 | 0.3752 |
| NBA | player_threes | 50.0000 | 50.0000 | 2838 | 12 | 0.6034 | 0.6057 | -4.0030 | -8.5665 | -9.1711 | 0.1207 | 0.0448 | 0.2513 |

## 6. Historical season walk-forward results

### 6.1 Model vs real-vig market close (Brier/log-loss, main)

| sport | market | family | model | estimate | ci_game_lo | ci_game_hi | p_value | n | dates |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| NBA | player_assists | season_brier | cb_logloss | 0.0051 | 0.0033 | 0.0069 | 0.0000 | 6499 | 161 |
| NBA | player_assists | season_logloss | cb_logloss | 0.0104 | 0.0067 | 0.0143 | 0.0000 | 6499 | 161 |
| NBA | player_assists | season_brier | cb_logloss | 0.0034 | 0.0015 | 0.0051 | 0.0003 | 5913 | 160 |
| NBA | player_assists | season_logloss | cb_logloss | 0.0068 | 0.0030 | 0.0104 | 0.0003 | 5913 | 160 |
| NBA | player_threes | season_brier | cb_logloss | 0.0086 | 0.0062 | 0.0109 | 0.0000 | 6099 | 161 |
| NBA | player_threes | season_logloss | cb_logloss | 0.0183 | 0.0133 | 0.0233 | 0.0000 | 6099 | 161 |
| NBA | player_threes | season_brier | cb_logloss | 0.0034 | 0.0016 | 0.0055 | 0.0006 | 5736 | 160 |
| NBA | player_threes | season_logloss | cb_logloss | 0.0071 | 0.0031 | 0.0114 | 0.0006 | 5736 | 160 |
| NHL | player_points | season_brier | cb_logloss | 0.0161 | 0.0094 | 0.0222 | 0.0000 | 1498 | 96 |
| NHL | player_points | season_logloss | cb_logloss | 0.0344 | 0.0202 | 0.0474 | 0.0000 | 1498 | 96 |
| NHL | player_points | season_brier | cb_logloss | 0.0102 | 0.0044 | 0.0165 | 0.0012 | 1537 | 92 |
| NHL | player_points | season_logloss | cb_logloss | 0.0219 | 0.0093 | 0.0355 | 0.0011 | 1537 | 92 |
| NHL | player_points | season_brier | cb_logloss | 0.0129 | 0.0082 | 0.0176 | 0.0000 | 2178 | 14 |
| NHL | player_points | season_logloss | cb_logloss | 0.0288 | 0.0183 | 0.0390 | 0.0000 | 2178 | 14 |

### 6.2 Historical conformal coverage-ROI cells (positive cells and summary)

- Historical conformal cells: 182; positive point-estimate ROI cells: 43; cells with both clustered CI lower bounds >0: 1.

- The single both-CI-positive historical cell is NBA player_assists 2024 secondary at 1% conformal coverage (n=51 over 32 dates, ROI +23.6%): it fails global BH (q_bh=0.095), fails Holm (p_holm=1.0), and is a tiny-n low-coverage selection-noise cell; not a deployable edge.

| sport | market | season | side | target_coverage_pct | realized_coverage_pct | n | dates | mean_price | hit_rate | roi_pct | roi_ci_game_lo | roi_ci_date_lo | p_roi_game | placebo_p | q_bh_global |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| NHL | player_points | 2025 | secondary | 1.0000 | 0.4046 | 6 | 5 | 0.4344 | 0.6667 | 53.5156 | -59.6929 | -59.6929 | 0.3303 | 0.0896 | 0.5188 |
| NHL | player_points | 2025 | primary | 2.0000 | 0.8766 | 13 | 10 | 0.4523 | 0.6923 | 48.6889 | -7.0590 | -7.0590 | 0.1368 | 0.0199 | 0.2766 |
| NHL | player_points | 2025 | primary | 1.0000 | 0.6069 | 9 | 6 | 0.4519 | 0.6667 | 37.5223 | -26.0159 | -26.0159 | 0.3429 | 0.0945 | 0.5336 |
| NBA | player_assists | 2024 | primary | 1.0000 | 0.2216 | 12 | 12 | 0.4356 | 0.5833 | 34.4977 | -29.3267 | -29.3267 | 0.3209 | 0.1095 | 0.5074 |
| NHL | player_points | 2024 | secondary | 1.0000 | 0.2099 | 3 | 2 | 0.5357 | 0.6667 | 27.4840 | -100.0000 | -100.0000 | 0.7464 | 0.2388 | 0.8953 |
| NHL | player_points | 2025 | primary | 3.0000 | 1.1463 | 17 | 14 | 0.4595 | 0.5882 | 24.2634 | -23.1945 | -23.1945 | 0.3826 | 0.0945 | 0.5822 |
| NBA | player_assists | 2024 | secondary | 1.0000 | 0.9417 | 51 | 32 | 0.4838 | 0.6275 | 23.5957 | 2.0886 | 4.7006 | 0.0349 | 0.0398 | 0.0954 |
| NHL | player_points | 2024 | secondary | 7.5000 | 1.3996 | 20 | 15 | 0.4962 | 0.6000 | 18.6151 | -37.6726 | -37.6726 | 0.5366 | 0.0995 | 0.7407 |
| NBA | player_threes | 2025 | secondary | 2.0000 | 1.4986 | 78 | 62 | 0.4635 | 0.5641 | 14.8293 | -7.3701 | -6.6386 | 0.1964 | 0.0249 | 0.3516 |
| NBA | player_threes | 2025 | secondary | 4.0000 | 3.4198 | 178 | 106 | 0.4647 | 0.5618 | 14.1990 | -0.5376 | -0.6657 | 0.0709 | 0.0050 | 0.1701 |
| NBA | player_assists | 2025 | secondary | 2.0000 | 2.6518 | 131 | 85 | 0.4660 | 0.5496 | 12.3636 | -6.2996 | -6.2272 | 0.1734 | 0.0199 | 0.3211 |
| NBA | player_threes | 2025 | secondary | 5.0000 | 3.9193 | 204 | 112 | 0.4646 | 0.5490 | 11.4741 | -3.0093 | -1.5923 | 0.1195 | 0.0100 | 0.2497 |
| NBA | player_assists | 2025 | secondary | 4.0000 | 4.2713 | 211 | 106 | 0.4682 | 0.5450 | 11.0326 | -1.9556 | -2.3466 | 0.1060 | 0.0050 | 0.2305 |
| NBA | player_threes | 2025 | secondary | 1.0000 | 0.5764 | 30 | 25 | 0.4618 | 0.5333 | 10.8311 | -21.7291 | -18.9032 | 0.5353 | 0.2139 | 0.7407 |
| NBA | player_threes | 2025 | secondary | 3.0000 | 2.5168 | 131 | 87 | 0.4608 | 0.5420 | 10.6451 | -5.3064 | -5.7376 | 0.2487 | 0.0498 | 0.4105 |
| NHL | player_points | 2025 | primary | 5.0000 | 2.4275 | 36 | 25 | 0.4612 | 0.5278 | 9.8394 | -27.8511 | -27.8511 | 0.6127 | 0.0846 | 0.7889 |
| NBA | player_assists | 2025 | secondary | 5.0000 | 5.1215 | 253 | 115 | 0.4691 | 0.5375 | 9.6239 | -1.9057 | -2.4520 | 0.1169 | 0.0050 | 0.2497 |
| NBA | player_assists | 2025 | secondary | 3.0000 | 3.6437 | 180 | 102 | 0.4690 | 0.5389 | 9.3541 | -4.7759 | -6.2103 | 0.2244 | 0.0050 | 0.3821 |
| NBA | player_assists | 2024 | secondary | 2.0000 | 1.3294 | 72 | 44 | 0.4867 | 0.5556 | 9.3288 | -11.2620 | -11.5110 | 0.3657 | 0.1244 | 0.5601 |
| NHL | player_points | 2025 | secondary | 10.0000 | 6.6757 | 99 | 53 | 0.4698 | 0.5354 | 7.8689 | -17.8591 | -17.8591 | 0.5641 | 0.3234 | 0.7556 |
| NHL | player_points | 2025 | secondary | 4.0000 | 3.1018 | 46 | 30 | 0.4626 | 0.5217 | 6.8697 | -32.6527 | -32.6527 | 0.7309 | 0.4080 | 0.8832 |
| NHL | player_points | 2025 | secondary | 5.0000 | 3.9110 | 58 | 36 | 0.4610 | 0.5172 | 6.7390 | -33.9241 | -33.9241 | 0.7200 | 0.3532 | 0.8722 |
| NHL | player_points | 2025 | secondary | 15.0000 | 10.0472 | 149 | 66 | 0.4893 | 0.5503 | 6.3349 | -14.3195 | -14.3195 | 0.5411 | 0.3134 | 0.7407 |
| NHL | player_points | 2024 | secondary | 4.0000 | 1.0497 | 15 | 11 | 0.4826 | 0.5333 | 5.9268 | -55.8007 | -55.8007 | 0.8665 | 0.2736 | 0.9419 |
| NHL | player_points | 2024 | secondary | 5.0000 | 1.0497 | 15 | 11 | 0.4826 | 0.5333 | 5.9268 | -55.8007 | -55.8007 | 0.8665 | 0.2736 | 0.9419 |
| NBA | player_assists | 2024 | secondary | 4.0000 | 2.7880 | 151 | 81 | 0.4811 | 0.5298 | 4.8495 | -9.6175 | -11.1778 | 0.5128 | 0.0945 | 0.7249 |
| NHL | player_points | 2025 | primary | 4.0000 | 1.4835 | 22 | 17 | 0.4703 | 0.5000 | 4.7629 | -41.7860 | -41.7860 | 0.8426 | 0.1343 | 0.9398 |
| NBA | player_assists | 2024 | secondary | 3.0000 | 1.8833 | 102 | 60 | 0.4826 | 0.5294 | 4.7629 | -13.9413 | -12.8316 | 0.5998 | 0.1542 | 0.7873 |
| NHL | player_points | 2025 | secondary | 3.0000 | 2.6972 | 40 | 27 | 0.4571 | 0.5000 | 4.6233 | -39.9477 | -39.9477 | 0.8261 | 0.4080 | 0.9320 |
| NBA | player_assists | 2025 | secondary | 7.5000 | 7.0243 | 347 | 128 | 0.4718 | 0.5130 | 4.0518 | -6.1712 | -6.6094 | 0.4439 | 0.0100 | 0.6551 |
| NBA | player_assists | 2024 | secondary | 5.0000 | 3.9143 | 212 | 97 | 0.4789 | 0.5142 | 2.7360 | -9.1339 | -9.2910 | 0.6626 | 0.0647 | 0.8290 |
| NBA | player_threes | 2025 | secondary | 7.5000 | 6.1287 | 319 | 135 | 0.4652 | 0.5047 | 2.4683 | -9.7743 | -9.2204 | 0.6862 | 0.1244 | 0.8460 |
| NHL | player_points | 2026 | primary | 5.0000 | 3.4428 | 65 | 13 | 0.3693 | 0.4000 | 1.6348 | -28.9307 | -22.3096 | 0.9133 | 0.0896 | 0.9575 |
| NHL | player_points | 2025 | secondary | 25.0000 | 17.2623 | 256 | 81 | 0.5035 | 0.5234 | 1.4040 | -13.8141 | -13.8141 | 0.8497 | 0.5672 | 0.9419 |
| NBA | player_threes | 2025 | secondary | 10.0000 | 8.2613 | 430 | 143 | 0.4636 | 0.4953 | 1.3347 | -8.5792 | -9.4480 | 0.7886 | 0.0896 | 0.9144 |
| NHL | player_points | 2025 | secondary | 20.0000 | 12.4747 | 185 | 70 | 0.4971 | 0.5243 | 1.2463 | -16.7232 | -16.7232 | 0.8860 | 0.5522 | 0.9453 |
| NHL | player_points | 2025 | secondary | 30.0000 | 22.7242 | 337 | 87 | 0.5097 | 0.5282 | 1.0474 | -12.1075 | -12.1075 | 0.8697 | 0.5672 | 0.9433 |
| NHL | player_points | 2024 | primary | 1.0000 | 2.0994 | 30 | 25 | 0.4126 | 0.4333 | 0.8583 | -35.7888 | -35.7888 | 0.9656 | 0.3731 | 0.9900 |
| NHL | player_points | 2025 | secondary | 40.0000 | 30.1416 | 447 | 89 | 0.5117 | 0.5257 | 0.7067 | -10.3678 | -10.3678 | 0.9032 | 0.5871 | 0.9521 |
| NHL | player_points | 2025 | secondary | 50.0000 | 47.1342 | 699 | 92 | 0.5219 | 0.5393 | 0.6316 | -7.7224 | -7.7224 | 0.8858 | 0.6070 | 0.9453 |
| NBA | player_threes | 2025 | secondary | 20.0000 | 16.2536 | 846 | 154 | 0.4682 | 0.4941 | 0.6273 | -6.1523 | -6.3660 | 0.8601 | 0.0697 | 0.9419 |
| NBA | player_threes | 2025 | secondary | 15.0000 | 12.6609 | 659 | 150 | 0.4645 | 0.4901 | 0.5370 | -7.0468 | -7.2408 | 0.8918 | 0.1244 | 0.9482 |
| NHL | player_points | 2024 | secondary | 10.0000 | 2.5192 | 36 | 26 | 0.5034 | 0.5278 | 0.1391 | -43.4087 | -43.4087 | 0.9948 | 0.2687 | 0.9986 |

## 7. Multiplicity and feature discovery

- Formal ledger: **488** tests; global BH q<=0.05: 155 (beneficial 0); global Holm<=0.05: 72 (beneficial 0).

| family | tests | bh_sig | holm_sig | beneficial_bh | beneficial_holm |
| --- | --- | --- | --- | --- | --- |
| coverage_roi | 442 | 137 | 62 | 0 | 0 |
| f3_b1_brier | 3 | 0 | 0 | 0 | 0 |
| f3_b1_logloss | 3 | 0 | 0 | 0 | 0 |
| f3_mid_brier | 3 | 2 | 1 | 0 | 0 |
| f3_mid_logloss | 3 | 2 | 1 | 0 | 0 |
| feature_discovery | 20 | 0 | 0 | 0 | 0 |
| season_brier | 7 | 7 | 4 | 0 | 0 |
| season_logloss | 7 | 7 | 4 | 0 | 0 |

### 7.1 New candidate-variable WF tests (delta Brier vs base CatBoost; negative = improvement)

| sport | market | season | candidate | estimate | ci_game_lo | ci_game_hi | p_value | q_bh_global | p_holm_global | delta_logloss | n |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| NBA | player_assists | 2024 | cand_min_vol8 | 0.0005 | -0.0004 | 0.0013 | 0.3158 | 0.5027 | 1.0000 | 0.0010 | 6499 |
| NBA | player_assists | 2024 | cand_opp_cong4 | 0.0001 | -0.0007 | 0.0008 | 0.8661 | 0.9419 | 1.0000 | 0.0002 | 6499 |
| NBA | player_assists | 2025 | cand_min_vol8 | 0.0001 | -0.0005 | 0.0007 | 0.7525 | 0.8997 | 1.0000 | 0.0002 | 5913 |
| NBA | player_assists | 2025 | cand_opp_cong4 | -0.0005 | -0.0011 | 0.0001 | 0.0591 | 0.1492 | 1.0000 | -0.0011 | 5913 |
| NBA | player_threes | 2024 | cand_min_vol8 | 0.0000 | -0.0009 | 0.0010 | 0.9767 | 0.9937 | 1.0000 | -0.0000 | 6099 |
| NBA | player_threes | 2024 | cand_opp_cong4 | -0.0002 | -0.0009 | 0.0006 | 0.7428 | 0.8953 | 1.0000 | -0.0004 | 6099 |
| NBA | player_threes | 2025 | cand_min_vol8 | -0.0005 | -0.0012 | 0.0001 | 0.1371 | 0.2766 | 1.0000 | -0.0012 | 5736 |
| NBA | player_threes | 2025 | cand_opp_cong4 | -0.0005 | -0.0011 | 0.0000 | 0.0871 | 0.1963 | 1.0000 | -0.0012 | 5736 |
| NHL | player_points | 2024 | cand_point_vol8 | 0.0027 | -0.0019 | 0.0078 | 0.2974 | 0.4780 | 1.0000 | 0.0070 | 1498 |
| NHL | player_points | 2024 | cand_sog_vol8 | 0.0001 | -0.0043 | 0.0050 | 0.9785 | 0.9937 | 1.0000 | 0.0011 | 1498 |
| NHL | player_points | 2025 | cand_point_vol8 | -0.0008 | -0.0046 | 0.0027 | 0.6639 | 0.8290 | 1.0000 | -0.0021 | 1537 |
| NHL | player_points | 2025 | cand_sog_vol8 | 0.0019 | -0.0015 | 0.0058 | 0.2772 | 0.4515 | 1.0000 | 0.0036 | 1537 |
| NHL | player_points | 2026 | cand_point_vol8 | 0.0009 | -0.0017 | 0.0036 | 0.5291 | 0.7407 | 1.0000 | 0.0019 | 2178 |
| NHL | player_points | 2026 | cand_sog_vol8 | 0.0019 | -0.0005 | 0.0050 | 0.1758 | 0.3230 | 1.0000 | 0.0039 | 2178 |
| NBA | player_assists | 2026 | box_min_trend | 0.0001 | -0.0013 | 0.0015 | 0.8795 | 0.9453 | 1.0000 | n/a | 4236 |
| NBA | player_assists | 2026 | box_min_vol8 | -0.0005 | -0.0025 | 0.0017 | 0.6714 | 0.8362 | 1.0000 | n/a | 4236 |
| NBA | player_threes | 2026 | box_min_trend | 0.0003 | -0.0011 | 0.0016 | 0.7010 | 0.8601 | 1.0000 | n/a | 5676 |
| NBA | player_threes | 2026 | box_min_vol8 | 0.0013 | -0.0000 | 0.0025 | 0.0750 | 0.1773 | 1.0000 | n/a | 5676 |
| NHL | player_points | 2026 | box_min_trend | 0.0009 | -0.0010 | 0.0028 | 0.3617 | 0.5573 | 1.0000 | n/a | 2458 |
| NHL | player_points | 2026 | box_min_vol8 | 0.0007 | -0.0012 | 0.0030 | 0.4937 | 0.7113 | 1.0000 | n/a | 2458 |

## 8. Frozen evaluator and blind recompute

- Canonical `frozen_evaluator.py` evaluation (entry price = real ask, exact taker fee ceil, flat $1, game-cluster bootstrap B=500; scores every OOS row so ROI is the buy-every-leg benchmark, all negative):

| eval | n | hit_rate | brier | log_loss | roi_pre_fee | roi_post_fee | ci_lo | ci_hi | p_roi_le0 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| nba/season_wf/cb_logloss | 24247 | 0.4691 | 0.2471 | 0.6875 | -0.1029 | -0.1360 | -0.1474 | -0.1237 | 1.0000 |
| nhl/season_wf/cb_logloss | 5213 | 0.4301 | 0.2469 | 0.6881 | -0.1142 | -0.1494 | -0.1866 | -0.1098 | 1.0000 |
| f3/fixed_test/cb_logloss | 12370 | 0.4964 | 0.1331 | 0.4324 | -0.0755 | -0.1108 | -0.1363 | -0.0846 | 1.0000 |

- `blind_recompute.py` on historical season walk-forward OOS predictions (NBA+NHL main): result=REPRO_OK_NO_EDGE, reproduction_ok=True, promotion_edge=FAIL, brier_skill_vs_market=-0.01731324, n=29460, blocks=[].

- `blind_recompute.py` on F3 fixed-test OOS predictions: result=REPRO_OK_NO_EDGE, reproduction_ok=True, promotion_edge=FAIL, brier_skill_vs_market=-0.03267435, n=12370, blocks=[].

## 9. Why it missed and next branches

- The low-coverage hypothesis failed because the CatBoost model does not beat the market on Brier/log-loss (F3 model-vs-mid lower metric count: 0; model-vs-B1 lower metric count: 4 of 6, all non-significant); selection on p_model - ask therefore tracks the model's calibration error and fees, not a positive edge. Coverage cells that are positive are small-n and fail CI/Holm/placebo. The F3 test window has 12 ET dates (<15 required) so F3 is labeled INCONCLUSIVE.

- Next branch 1: obtain a model that beats Kalshi mid and B1 close on Brier/log-loss before applying conformal abstention (e.g., add sharper market-microstructure/player-role state features with genuinely incremental signal).

- Next branch 2: rerun the coverage-ROI curve once the Dec-2026 forward tracker reaches >=15 settled test ET dates with near-tip real asks and B1 close coverage, with a pre-registered coverage grid and a longer conformal calibration window.

## 10. Files produced and disk hygiene

- Report: `/workspace/master-betting/research/freebuff_runs/fbq889_ml_conformal_abstention_coverage_roi_curve.md`; metrics JSON: `/workspace/master-betting/research/freebuff_runs/fbq889_ml_conformal_abstention_coverage_roi_curve.json`; script: `/workspace/master-betting/research/freebuff_runs/fbq889_ml_conformal_abstention_coverage_roi_curve.py`. OOS prediction CSV is kept only if EDGE or DEPLOYABLE FIX; verdict is NO EDGE, so `preds_csv_kept=False`. Intermediate work panels/parquets and temporary prediction dumps were deleted after frozen evaluator/blind recompute; only compact eval JSONs and summaries remain in `fbq889_work/`. No shared input parquet or existing study report was overwritten; no SQLite opened; no git commit or push.

## 11. Six-line summary

1. Verdict: NO EDGE (EDGE=False, DEPLOYABLE_FIX=False); strongest counterargument first: Low coverage leaves tiny samples and wide CIs; a positive top-1-5% ROI can be selection noise, and the conformal threshold calibrated on a short prior window can drift. We therefore require n>=50, >=15 ET dates, both game- and ET-date-clustered 95% CI lower bounds >0, global BH and Holm <=0.05, and beating both B1 close and Kalshi mid on Brier/log-loss at real asks.

2. F3 Dec-2026 real Kalshi asks: test 2026-12-11..2026-12-27, train 2026-12-03..2026-12-10; 13,284 test rows, 12 ET dates (<15 required) so F3 is labeled **INCONCLUSIVE**; model has lower Brier/log-loss than Kalshi mid in 0/6 comparisons and than B1 close in 4/6 (all B1 wins non-significant, p>0.9).

3. Conformal coverage-ROI curve: 442 cells; gate-passing cells (n>=50, >=15 dates, both CI lower bounds >0, BH and Holm <=0.05) = 0; global beneficial BH 0, beneficial Holm 0.

4. Historical season WF: 14 model-vs-market comparisons (all point estimates worse than market, 14/14 global-BH-significant harmful); all conformal coverage cells positive point-estimate 53 of 221, only 1 has both clustered CI lower bounds >0 and it fails global BH (q=0.095) and Holm (1.0).

5. Feature discovery: 20 WF tests of new prior-only candidates; no candidate passes both BH and Holm with a consistent improvement.

6. Guardrails/hygiene: real Kalshi asks only, real-vig consensus for historical (translated_main_fair=0), ET dates via America/New_York, exact taker fee, no maker claim, no SQLite opened, no bets/APIs/secrets/live wiring/git push; shared inputs untouched.
