# FBQ-773: Same-side game-outcome stacking
- Generated: 2026-12-27T02:12:27.882727+00:00
- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

## Strongest counterargument (first)
- Direct test of this counterargument on F1/F2 training folds: the market-anchor model B1 matches the empirical joint almost exactly (NCAAB F1 core pair empirical joint 0.269 vs B1 0.272; NBA F1 0.313 vs 0.324; NFL F1 0.320 vs 0.358, training rows), while the naive product is far below it (0.155 / 0.180 / 0.179). So the dependence is real and large versus naive product, but already embedded in market prices; the market does not leave an EV gap for a dependence-aware candidate to exploit.
- Same-game outcome legs are priced off the same margin/total distribution. For the core nested pair (underdog ML YES + favorite spread NO), the spread NO is implied by the ML YES, so the joint probability is exactly the underdog win probability already quoted by the market ML leg (or the market-implied margin distribution). Any remaining dependence is ticket-level variance, not EV; the naive product is wrong for SGP pricing, but the market's own leg prices already pin the joint. Our dual baselines therefore use market-implied dependence and direct Kalshi mid of the restrictive leg, not the naive product.

## Data inventory and guardrails
- Historical games by sport/season: {"NCAAB": {"2023-24": 5346, "2024-25": 5686, "2025-26": 5641, "2026-27": 1789}, "NBA": {"2023-24": 1216, "2024-25": 1220, "2025-26": 1212}, "NFL": {"2023-24": 272, "2024-25": 268, "2025-26": 271, "2026-27": 218}}; multi-book consensus games: {"NCAAB": {"2023-24": 5327, "2024-25": 0, "2025-26": 196, "2026-27": 368}, "NBA": {"2023-24": 0, "2024-25": 1220, "2025-26": 1212}, "NFL": {"2023-24": 0, "2024-25": 268, "2025-26": 271, "2026-27": 198}}. NCAAB multi-book real-vig consensus exists in 2023-24 only; NCAAB 2024-25/2025-26/2026-27 are single-book closing proxy (DraftKings/ESPN BET). NBA/NFL use odds_api close_alts multi-book consensus for 2024-25/25-26 test folds and single-book 2023-24 training proxy.
- F3 Dec-2026 Kalshi coverage: {"ncaab_series": {"KXNCAAMBGAME": 1463, "KXNCAAMBSPREAD": 10340, "KXNCAAMBTOTAL": 12727}, "ncaab_joined_results": 14960, "ncaab_et_dates_joined_results": 19, "ncaab_games_results": 603, "ncaab_date_min": "2026-12-03", "ncaab_date_max": "2026-12-23", "full_f3_coverage_gate": true, "other_sport_outcome_sources": "NBA from data/raw/nba_box PTS sums; NFL from data/raw/nfl_games scores; results.jsonl has no NBA/NFL game-series rows"}. CFB: {"status": "INCONCLUSIVE", "reason": "local CFB feed covers only Oct27-Dec24 2026 (256 games) and quote_time_log has no CFB game series"}.
- odds_api close_alts: {"NBA": {"events": 3024, "spread_alt_rows": 198446, "total_alt_rows": 246054, "multi_book_spread_events": 3024, "joined_games": 2461, "joined_by_season": {"2023-24": 0, "2024-25": 1220, "2025-26": 1212}}, "NFL": {"events": 778, "spread_alt_rows": 68181, "total_alt_rows": 72745, "multi_book_spread_events": 778, "joined_games": 752, "joined_by_season": {"2023-24": 0, "2024-25": 268, "2025-26": 271, "2026-27": 198}}}.
- No SQLite writes; odds_hist.db read-only only if needed (not required for pair construction); no translated_main_fair rows used; F3 ROI uses real Kalshi asks and exact ceil fee ceil(7*p*(1-p))/100; Nov 28-29 excluded; no maker-ROI claim (shadow_sim dates<15); no bets/APIs/secrets.

## H1 empirical dependence diagnostics (training seasons only)
| sport/fold | family | n rows | emp joint | product of marginals | B1 model joint | direct leg |
|---|---|---:|---:|---:|---:|---:|
| NCAAB_F1 | mlU_yes__spF_no | 21345 | 0.2690 | 0.1545 | 0.2715 | 0.2884 |
| NCAAB_F1 | mlF_yes__spU_no | 21345 | 0.7310 | 0.6281 | 0.7285 | 0.7116 |
| NCAAB_F1 | mlF_yes__spF_yes | 21345 | 0.4254 | 0.3110 | 0.4316 | 0.5010 |
| NCAAB_F1 | mlU_yes__spU_yes | 21345 | 0.1408 | 0.0379 | 0.1335 | n/a |
| NCAAB_F1 | mlU_yes__tot_over | 5346 | 0.1330 | 0.1355 | 0.1360 | n/a |
| NCAAB_F1 | mlF_yes__tot_under | 5346 | 0.3605 | 0.3630 | 0.3640 | n/a |
| NCAAB_F2 | mlU_yes__spF_no | 43958 | 0.2660 | 0.1535 | 0.2704 | 0.2874 |
| NCAAB_F2 | mlF_yes__spU_no | 43958 | 0.7340 | 0.6317 | 0.7296 | 0.7126 |
| NCAAB_F2 | mlF_yes__spF_yes | 43958 | 0.4227 | 0.3103 | 0.4341 | 0.5003 |
| NCAAB_F2 | mlU_yes__spU_yes | 43958 | 0.1395 | 0.0371 | 0.1346 | n/a |
| NCAAB_F2 | mlU_yes__tot_over | 11032 | 0.1360 | 0.1341 | 0.1356 | n/a |
| NCAAB_F2 | mlF_yes__tot_under | 11032 | 0.3662 | 0.3644 | 0.3644 | n/a |
| NBA_F1 | mlU_yes__spF_no | 4863 | 0.3132 | 0.1799 | 0.3235 | n/a |
| NBA_F1 | mlF_yes__spU_no | 4863 | 0.6868 | 0.5623 | 0.6765 | n/a |
| NBA_F1 | mlF_yes__spF_yes | 4863 | 0.4255 | 0.2922 | 0.4408 | n/a |
| NBA_F1 | mlU_yes__spU_yes | 4863 | 0.1814 | 0.0568 | 0.1755 | n/a |
| NBA_F1 | mlU_yes__tot_over | 1216 | 0.1398 | 0.1531 | 0.1618 | n/a |
| NBA_F1 | mlF_yes__tot_under | 1216 | 0.3380 | 0.3512 | 0.3382 | n/a |
| NBA_F2 | mlU_yes__spF_no | 9741 | 0.3094 | 0.1764 | 0.3181 | n/a |
| NBA_F2 | mlF_yes__spU_no | 9741 | 0.6906 | 0.5689 | 0.6819 | n/a |
| NBA_F2 | mlF_yes__spF_yes | 9741 | 0.4300 | 0.2970 | 0.4433 | 0.4287 |
| NBA_F2 | mlU_yes__spU_yes | 9741 | 0.1762 | 0.0545 | 0.1705 | n/a |
| NBA_F2 | mlU_yes__tot_over | 2436 | 0.1478 | 0.1562 | 0.1591 | n/a |
| NBA_F2 | mlF_yes__tot_under | 2436 | 0.3337 | 0.3421 | 0.3409 | n/a |
| NFL_F1 | mlU_yes__spF_no | 1088 | 0.3199 | 0.1790 | 0.3583 | 0.3490 |
| NFL_F1 | mlF_yes__spU_no | 1088 | 0.6801 | 0.5664 | 0.6417 | 0.6510 |
| NFL_F1 | mlF_yes__spF_yes | 1088 | 0.4403 | 0.2994 | 0.4371 | n/a |
| NFL_F1 | mlU_yes__spU_yes | 1088 | 0.1673 | 0.0535 | 0.2144 | n/a |
| NFL_F1 | mlU_yes__tot_over | 272 | 0.1434 | 0.1458 | 0.1792 | n/a |
| NFL_F1 | mlF_yes__tot_under | 272 | 0.3676 | 0.3701 | 0.3208 | n/a |
| NFL_F2 | mlU_yes__spF_no | 2158 | 0.3017 | 0.1654 | 0.3556 | 0.3484 |
| NFL_F2 | mlF_yes__spU_no | 2158 | 0.6983 | 0.5867 | 0.6444 | 0.6516 |
| NFL_F2 | mlF_yes__spF_yes | 2158 | 0.4518 | 0.3155 | 0.4380 | 0.4378 |
| NFL_F2 | mlU_yes__spU_yes | 2158 | 0.1599 | 0.0482 | 0.2098 | n/a |
| NFL_F2 | mlU_yes__tot_over | 540 | 0.1537 | 0.1492 | 0.1778 | n/a |
| NFL_F2 | mlF_yes__tot_under | 540 | 0.3574 | 0.3530 | 0.3222 | n/a |

### H1 core mlU_yes__spF_no by favorite spread size (train)
| sport/fold | fav size | n | emp joint | emp product | emp phi | B1 joint |
|---|---|---:|---:|---:|---:|---:|
| NCAAB_F1 | <=3 | 4901 | 0.4303 | 0.2516 | 0.7324 | 0.4293 |
| NCAAB_F1 | 3.5-6.5 | 6748 | 0.3414 | 0.1973 | 0.6153 | 0.3327 |
| NCAAB_F1 | 7-13.5 | 6512 | 0.1800 | 0.1017 | 0.4111 | 0.1971 |
| NCAAB_F1 | >=14 | 3140 | 0.0497 | 0.0284 | 0.1979 | 0.0521 |
| NCAAB_F2 | <=3 | 9954 | 0.4319 | 0.2538 | 0.7304 | 0.4314 |
| NCAAB_F2 | 3.5-6.5 | 14216 | 0.3438 | 0.1996 | 0.6152 | 0.3326 |
| NCAAB_F2 | 7-13.5 | 13048 | 0.1720 | 0.0979 | 0.3964 | 0.1942 |
| NCAAB_F2 | >=14 | 6660 | 0.0390 | 0.0223 | 0.1749 | 0.0493 |
| NBA_F1 | <=3 | 1223 | 0.4767 | 0.2795 | 0.8018 | 0.4414 |
| NBA_F1 | 3.5-6.5 | 1588 | 0.3652 | 0.2125 | 0.6430 | 0.3604 |
| NBA_F1 | 7-13.5 | 1760 | 0.1864 | 0.1054 | 0.4196 | 0.2409 |
| NBA_F1 | >=14 | 292 | 0.1096 | 0.0593 | 0.3231 | 0.1279 |
| NBA_F2 | <=3 | 2213 | 0.4564 | 0.2650 | 0.7787 | 0.4410 |
| NBA_F2 | 3.5-6.5 | 3328 | 0.3714 | 0.2179 | 0.6450 | 0.3584 |
| NBA_F2 | 7-13.5 | 3572 | 0.2016 | 0.1122 | 0.4485 | 0.2386 |
| NBA_F2 | >=14 | 628 | 0.0764 | 0.0397 | 0.2769 | 0.1242 |
| NFL_F1 | <=3 | 476 | 0.3529 | 0.1995 | 0.6479 | 0.4277 |
| NFL_F1 | 3.5-6.5 | 352 | 0.3409 | 0.1840 | 0.6641 | 0.3628 |
| NFL_F1 | 7-13.5 | 220 | 0.2545 | 0.1412 | 0.5237 | 0.2425 |
| NFL_F1 | >=14 | 40 | 0.1000 | 0.0700 | 0.2182 | 0.1300 |
| NFL_F2 | <=3 | 826 | 0.3668 | 0.2074 | 0.6674 | 0.4291 |
| NFL_F2 | 3.5-6.5 | 828 | 0.2754 | 0.1470 | 0.5761 | 0.3575 |
| NFL_F2 | 7-13.5 | 440 | 0.2636 | 0.1414 | 0.5563 | 0.2483 |
| NFL_F2 | >=14 | 64 | 0.0625 | 0.0371 | 0.2136 | 0.1217 |
- Note on H1 direction: the absolute dependence gap (empirical joint minus naive product) 'shrinks' as the favorite spread grows, opposite the pre-registered 'gap grows with spread magnitude' wording: NCAAB F1 core gap is 0.178 for fav<=3, 0.144 for 3.5-6.5, 0.078 for 7-13.5 and 0.022 for >=14; phi falls from 0.732 to 0.198. Dependence is strongest for close games, not big favorites.

### H1 core by rung offset (L - favorite anchor) (train)
| sport/fold | offset | n | emp joint | emp product | B1 joint |
|---|---|---:|---:|---:|---:|
| NCAAB_F1 | -3.75 | 89 | 0.1798 | 0.0626 | 0.1890 |
| NCAAB_F1 | -3.5 | 2273 | 0.2006 | 0.0779 | 0.2057 |
| NCAAB_F1 | -3.25 | 94 | 0.1596 | 0.0509 | 0.2017 |
| NCAAB_F1 | -3.0 | 1643 | 0.2526 | 0.0992 | 0.2525 |
| NCAAB_F1 | -2.75 | 12 | 0.5000 | 0.2500 | 0.3852 |
| NCAAB_F1 | -2.5 | 151 | 0.4040 | 0.1632 | 0.3938 |
| NCAAB_F1 | -2.25 | 14 | 0.5000 | 0.2500 | 0.4025 |
| NCAAB_F1 | -2.0 | 363 | 0.3857 | 0.1487 | 0.4112 |
| NCAAB_F1 | -1.75 | 11 | 0.3636 | 0.1322 | 0.4200 |
| NCAAB_F1 | -1.5 | 186 | 0.4462 | 0.1991 | 0.4288 |
| NCAAB_F1 | -1.25 | 9 | 0.3333 | 0.1111 | 0.4376 |
| NCAAB_F1 | -1.0 | 314 | 0.4745 | 0.2252 | 0.4464 |
| NCAAB_F1 | -0.75 | 10 | 0.4000 | 0.1600 | 0.4553 |
| NCAAB_F1 | -0.5 | 136 | 0.4779 | 0.2284 | 0.4642 |
| NCAAB_F1 | -0.25 | 124 | 0.2419 | 0.1210 | 0.2545 |
| NCAAB_F1 | 0.0 | 3307 | 0.2706 | 0.1339 | 0.2699 |
| NCAAB_F1 | 0.25 | 121 | 0.2149 | 0.1101 | 0.2517 |
| NCAAB_F1 | 0.5 | 1796 | 0.2717 | 0.1356 | 0.2785 |
| NCAAB_F1 | 3.25 | 122 | 0.2459 | 0.1552 | 0.2510 |
| NCAAB_F1 | 3.5 | 3307 | 0.2706 | 0.1754 | 0.2699 |
| NCAAB_F1 | 3.75 | 121 | 0.2149 | 0.1350 | 0.2517 |
| NCAAB_F1 | 4.0 | 1796 | 0.2717 | 0.1784 | 0.2785 |
| NCAAB_F1 | 6.75 | 122 | 0.2459 | 0.1895 | 0.2510 |
| NCAAB_F1 | 7.0 | 3307 | 0.2706 | 0.2021 | 0.2699 |
| NCAAB_F1 | 7.25 | 121 | 0.2149 | 0.1598 | 0.2517 |
| NCAAB_F1 | 7.5 | 1796 | 0.2717 | 0.2070 | 0.2785 |
| NCAAB_F2 | -3.75 | 89 | 0.1798 | 0.0626 | 0.1895 |
| NCAAB_F2 | -3.5 | 6107 | 0.1906 | 0.0742 | 0.2017 |
| NCAAB_F2 | -3.25 | 94 | 0.1596 | 0.0509 | 0.2021 |
| NCAAB_F2 | -3.0 | 2199 | 0.2942 | 0.1173 | 0.2843 |
| NCAAB_F2 | -2.75 | 12 | 0.5000 | 0.2500 | 0.3855 |
| NCAAB_F2 | -2.5 | 151 | 0.4040 | 0.1632 | 0.3941 |
| NCAAB_F2 | -2.25 | 14 | 0.5000 | 0.2500 | 0.4027 |
| NCAAB_F2 | -2.0 | 938 | 0.4030 | 0.1624 | 0.4114 |
| NCAAB_F2 | -1.75 | 11 | 0.3636 | 0.1322 | 0.4202 |
| NCAAB_F2 | -1.5 | 186 | 0.4462 | 0.1991 | 0.4289 |
| NCAAB_F2 | -1.25 | 9 | 0.3333 | 0.1111 | 0.4377 |
| NCAAB_F2 | -1.0 | 904 | 0.4591 | 0.2107 | 0.4466 |
| NCAAB_F2 | -0.75 | 10 | 0.4000 | 0.1600 | 0.4554 |
| NCAAB_F2 | -0.5 | 136 | 0.4779 | 0.2284 | 0.4643 |
| NCAAB_F2 | -0.25 | 124 | 0.2419 | 0.1210 | 0.2549 |
| NCAAB_F2 | 0.0 | 8993 | 0.2665 | 0.1337 | 0.2702 |
| NCAAB_F2 | 0.25 | 121 | 0.2149 | 0.1101 | 0.2521 |
| NCAAB_F2 | 0.5 | 1796 | 0.2717 | 0.1356 | 0.2789 |
| NCAAB_F2 | 3.25 | 122 | 0.2459 | 0.1552 | 0.2513 |
| NCAAB_F2 | 3.5 | 8993 | 0.2665 | 0.1740 | 0.2702 |
| NCAAB_F2 | 3.75 | 121 | 0.2149 | 0.1350 | 0.2521 |
| NCAAB_F2 | 4.0 | 1796 | 0.2717 | 0.1784 | 0.2789 |
| NCAAB_F2 | 6.75 | 122 | 0.2459 | 0.1895 | 0.2513 |
| NCAAB_F2 | 7.0 | 8993 | 0.2665 | 0.2002 | 0.2702 |
| NCAAB_F2 | 7.25 | 121 | 0.2149 | 0.1598 | 0.2521 |
| NCAAB_F2 | 7.5 | 1796 | 0.2717 | 0.2070 | 0.2789 |
| NBA_F1 | -3.5 | 439 | 0.2483 | 0.0956 | 0.2686 |
| NBA_F1 | -3.0 | 471 | 0.2675 | 0.1085 | 0.2983 |
| NBA_F1 | -2.5 | 64 | 0.5156 | 0.2659 | 0.4128 |
| NBA_F1 | -2.0 | 63 | 0.4603 | 0.2119 | 0.4272 |
| NBA_F1 | -1.5 | 66 | 0.4848 | 0.2351 | 0.4416 |
| NBA_F1 | -1.0 | 43 | 0.5581 | 0.3115 | 0.4561 |
| NBA_F1 | -0.5 | 69 | 0.3913 | 0.1531 | 0.4707 |
| NBA_F1 | 0.0 | 620 | 0.3032 | 0.1501 | 0.3134 |
| NBA_F1 | 0.5 | 596 | 0.3238 | 0.1673 | 0.3341 |
| NBA_F1 | 3.5 | 620 | 0.3032 | 0.1947 | 0.3134 |
| NBA_F1 | 4.0 | 596 | 0.3238 | 0.2097 | 0.3341 |
| NBA_F1 | 7.0 | 620 | 0.3032 | 0.2216 | 0.3134 |
| NBA_F1 | 7.5 | 596 | 0.3238 | 0.2374 | 0.3341 |
| NBA_F2 | -3.75 | 89 | 0.3146 | 0.1237 | 0.2673 |
| NBA_F2 | -3.5 | 1028 | 0.2568 | 0.0999 | 0.2684 |
| NBA_F2 | -3.25 | 91 | 0.2967 | 0.1206 | 0.2759 |
| NBA_F2 | -3.0 | 663 | 0.2655 | 0.1029 | 0.3037 |
| NBA_F2 | -2.75 | 11 | 0.5455 | 0.2975 | 0.4055 |
| NBA_F2 | -2.5 | 85 | 0.4824 | 0.2327 | 0.4127 |
| NBA_F2 | -2.25 | 17 | 0.3529 | 0.1246 | 0.4198 |
| NBA_F2 | -2.0 | 132 | 0.4167 | 0.1736 | 0.4270 |
| NBA_F2 | -1.75 | 10 | 0.3000 | 0.0900 | 0.4343 |
| NBA_F2 | -1.5 | 84 | 0.5238 | 0.2744 | 0.4415 |
| NBA_F2 | -1.25 | 9 | 0.3333 | 0.1111 | 0.4488 |
| NBA_F2 | -1.0 | 123 | 0.5203 | 0.2707 | 0.4561 |
| NBA_F2 | -0.75 | 14 | 0.4286 | 0.1837 | 0.4634 |
| NBA_F2 | -0.5 | 77 | 0.3766 | 0.1418 | 0.4707 |
| NBA_F2 | -0.25 | 124 | 0.3468 | 0.1790 | 0.3152 |
| NBA_F2 | 0.0 | 1424 | 0.3055 | 0.1530 | 0.3122 |
| NBA_F2 | 0.25 | 119 | 0.3109 | 0.1646 | 0.3132 |
| NBA_F2 | 0.5 | 769 | 0.3108 | 0.1580 | 0.3304 |
| NBA_F2 | 3.25 | 124 | 0.3468 | 0.2125 | 0.3152 |
| NBA_F2 | 3.5 | 1424 | 0.3055 | 0.1950 | 0.3122 |
| NBA_F2 | 3.75 | 119 | 0.3109 | 0.2038 | 0.3132 |
| NBA_F2 | 4.0 | 769 | 0.3108 | 0.2029 | 0.3304 |
| NBA_F2 | 6.75 | 124 | 0.3468 | 0.2405 | 0.3152 |
| NBA_F2 | 7.0 | 1424 | 0.3055 | 0.2203 | 0.3122 |
| NBA_F2 | 7.25 | 119 | 0.3109 | 0.2378 | 0.3132 |
| NBA_F2 | 7.5 | 769 | 0.3108 | 0.2288 | 0.3304 |
| NFL_F1 | -3.5 | 61 | 0.3279 | 0.1344 | 0.2803 |
| NFL_F1 | -3.0 | 92 | 0.2717 | 0.1004 | 0.3203 |
| NFL_F1 | -2.5 | 48 | 0.3125 | 0.0977 | 0.4091 |
| NFL_F1 | -2.0 | 34 | 0.4118 | 0.1696 | 0.4241 |
| NFL_F1 | -1.5 | 11 | 0.4545 | 0.2066 | 0.4391 |
| NFL_F1 | -1.0 | 13 | 0.2308 | 0.0533 | 0.4543 |
| NFL_F1 | -0.5 | 13 | 0.3846 | 0.1479 | 0.4695 |
| NFL_F1 | 0.0 | 138 | 0.3116 | 0.1400 | 0.3569 |
| NFL_F1 | 0.5 | 134 | 0.3284 | 0.1789 | 0.3598 |
| NFL_F1 | 3.5 | 138 | 0.3116 | 0.2010 | 0.3569 |
| NFL_F1 | 4.0 | 134 | 0.3284 | 0.2156 | 0.3598 |
| NFL_F1 | 7.0 | 138 | 0.3116 | 0.2235 | 0.3569 |
| NFL_F1 | 7.5 | 134 | 0.3284 | 0.2377 | 0.3598 |
| NFL_F2 | -3.75 | 28 | 0.1071 | 0.0153 | 0.3209 |
| NFL_F2 | -3.5 | 114 | 0.2982 | 0.1177 | 0.2792 |
| NFL_F2 | -3.25 | 36 | 0.1667 | 0.0324 | 0.3336 |
| NFL_F2 | -3.0 | 145 | 0.2828 | 0.1073 | 0.3202 |
| NFL_F2 | -2.75 | 10 | 0.3000 | 0.0900 | 0.3997 |
| NFL_F2 | -2.5 | 55 | 0.3091 | 0.0955 | 0.4073 |
| NFL_F2 | -2.25 | 10 | 0.2000 | 0.0400 | 0.4149 |
| NFL_F2 | -2.0 | 61 | 0.4098 | 0.1680 | 0.4225 |
| NFL_F2 | -1.75 | 9 | 0.4444 | 0.1975 | 0.4302 |
| NFL_F2 | -1.5 | 20 | 0.5000 | 0.2500 | 0.4379 |
| NFL_F2 | -1.25 | 5 | 0.6000 | 0.3600 | 0.4456 |
| NFL_F2 | -1.0 | 24 | 0.2917 | 0.0851 | 0.4533 |
| NFL_F2 | -0.75 | 5 | 0.2000 | 0.0400 | 0.4611 |
| NFL_F2 | -0.5 | 14 | 0.4286 | 0.1837 | 0.4688 |
| NFL_F2 | -0.25 | 54 | 0.2037 | 0.0717 | 0.3724 |
| NFL_F2 | 0.0 | 249 | 0.3173 | 0.1542 | 0.3542 |
| NFL_F2 | 0.25 | 53 | 0.2075 | 0.0862 | 0.3649 |
| NFL_F2 | 0.5 | 186 | 0.3333 | 0.1756 | 0.3518 |
| NFL_F2 | 3.25 | 52 | 0.2115 | 0.1098 | 0.3684 |
| NFL_F2 | 3.5 | 249 | 0.3173 | 0.2102 | 0.3542 |
| NFL_F2 | 3.75 | 53 | 0.2075 | 0.1096 | 0.3649 |
| NFL_F2 | 4.0 | 186 | 0.3333 | 0.2204 | 0.3518 |
| NFL_F2 | 6.75 | 52 | 0.2115 | 0.1424 | 0.3684 |
| NFL_F2 | 7.0 | 249 | 0.3173 | 0.2370 | 0.3542 |
| NFL_F2 | 7.25 | 53 | 0.2075 | 0.1410 | 0.3649 |
| NFL_F2 | 7.5 | 186 | 0.3333 | 0.2401 | 0.3518 |

## F1/F2/F3 probability tests (candidate vs market baselines)
| family | fold | model | base | n | d Brier | CI gid | CI date | d LogLoss | p | q_BH |
|---|---|---|---|---:|---:|---|---|---:|---:|---:|
| PROB_NCAAB_F1_mlU_yes__spF_no | F1 | pEMP | B1_MARKET_CLOSE | 22613 | 0.00015 | [-3e-05, 0.00032] | [-5e-05, 0.00034] | 0.00071 | 0.2160 | 0.9601 |
| PROB_LEG_NCAAB_F1_mlU_yes__spF_no | F1 | pEMP | B1_MARKET_LEG | 22165 | -0.00006 | [-0.00047, 0.00036] | [-0.00044, 0.00036] | -0.00096 | 1.0000 | 1.0000 |
| PROB_NCAAB_F1_mlU_yes__spF_no | F1 | pSK | B1_MARKET_CLOSE | 22613 | 0.00039 | [5e-05, 0.00075] | [-2e-05, 0.00079] | 0.00138 | 0.0620 | 0.4159 |
| PROB_LEG_NCAAB_F1_mlU_yes__spF_no | F1 | pSK | B1_MARKET_LEG | 22165 | 0.00019 | [-0.00015, 0.00053] | [-0.00019, 0.00055] | -0.00027 | 1.0000 | 1.0000 |
| PROB_NCAAB_F1_mlU_yes__spF_no | F1 | FEAT_mov_skew | B1_MARKET_CLOSE | 22565 | 0.00001 | [-7e-05, 0.0001] | [-6e-05, 9e-05] | -0.00014 | 1.0000 | 1.0000 |
| PROB_LEG_NCAAB_F1_mlU_yes__spF_no | F1 | FEAT_mov_skew | B1_MARKET_LEG | 22117 | -0.00018 | [-0.00064, 0.00025] | [-0.00063, 0.00028] | -0.00178 | 0.8860 | 1.0000 |
| PROB_NCAAB_F1_mlU_yes__spF_no | F1 | FEAT_pace_var | B1_MARKET_CLOSE | 22497 | -0.00008 | [-0.00013, -2e-05] | [-0.00014, -1e-05] | -0.00039 | 0.0260 | 0.2362 |
| PROB_LEG_NCAAB_F1_mlU_yes__spF_no | F1 | FEAT_pace_var | B1_MARKET_LEG | 22057 | -0.00026 | [-0.00074, 0.00017] | [-0.0007, 0.00021] | -0.00195 | 0.5020 | 1.0000 |
| PROB_NCAAB_F1_mlU_yes__spF_no | F1 | FEAT_blowout_rate | B1_MARKET_CLOSE | 22581 | -0.00008 | [-0.00015, -1e-05] | [-0.00016, -0.0] | -0.00040 | 0.0660 | 0.4295 |
| PROB_LEG_NCAAB_F1_mlU_yes__spF_no | F1 | FEAT_blowout_rate | B1_MARKET_LEG | 22133 | -0.00028 | [-0.00075, 0.00021] | [-0.00071, 0.0002] | -0.00205 | 0.4560 | 1.0000 |
| PROB_NCAAB_F1_mlF_yes__spU_no | F1 | pEMP | B1_MARKET_CLOSE | 22613 | 0.00015 | [-3e-05, 0.00032] | [-5e-05, 0.00034] | 0.00071 | 0.2160 | 0.9601 |
| PROB_LEG_NCAAB_F1_mlF_yes__spU_no | F1 | pEMP | B1_MARKET_LEG | 22165 | -0.00006 | [-0.00047, 0.00036] | [-0.00044, 0.00036] | -0.00096 | 1.0000 | 1.0000 |
| PROB_NCAAB_F1_mlF_yes__spU_no | F1 | pSK | B1_MARKET_CLOSE | 22613 | 0.00039 | [5e-05, 0.00075] | [-2e-05, 0.00079] | 0.00138 | 0.0620 | 0.4159 |
| PROB_LEG_NCAAB_F1_mlF_yes__spU_no | F1 | pSK | B1_MARKET_LEG | 22165 | 0.00019 | [-0.00015, 0.00053] | [-0.00019, 0.00055] | -0.00027 | 1.0000 | 1.0000 |
| PROB_NCAAB_F1_mlF_yes__spU_no | F1 | FEAT_mov_skew | B1_MARKET_CLOSE | 22565 | 0.00024 | [-3e-05, 0.00049] | [-5e-05, 0.00052] | 0.00033 | 0.8040 | 1.0000 |
| PROB_LEG_NCAAB_F1_mlF_yes__spU_no | F1 | FEAT_mov_skew | B1_MARKET_LEG | 22117 | 0.00005 | [-0.00054, 0.00064] | [-0.00057, 0.00069] | -0.00130 | 1.0000 | 1.0000 |
| PROB_NCAAB_F1_mlF_yes__spU_no | F1 | FEAT_pace_var | B1_MARKET_CLOSE | 22497 | -0.00003 | [-0.00018, 0.00012] | [-0.00021, 0.00015] | -0.00039 | 1.0000 | 1.0000 |
| PROB_LEG_NCAAB_F1_mlF_yes__spU_no | F1 | FEAT_pace_var | B1_MARKET_LEG | 22057 | -0.00022 | [-0.00081, 0.00032] | [-0.00076, 0.00036] | -0.00194 | 0.8700 | 1.0000 |
| PROB_NCAAB_F1_mlF_yes__spU_no | F1 | FEAT_blowout_rate | B1_MARKET_CLOSE | 22581 | -0.00003 | [-0.00018, 0.00012] | [-0.00021, 0.00015] | -0.00040 | 1.0000 | 1.0000 |
| PROB_LEG_NCAAB_F1_mlF_yes__spU_no | F1 | FEAT_blowout_rate | B1_MARKET_LEG | 22133 | -0.00023 | [-0.00076, 0.00033] | [-0.00077, 0.00033] | -0.00204 | 0.7900 | 1.0000 |
| PROB_NCAAB_F1_mlF_yes__spF_yes | F1 | pEMP | B1_MARKET_CLOSE | 22613 | -0.00026 | [-0.00042, -0.0001] | [-0.00043, -9e-05] | -0.00059 | 0.0080 | 0.1026 |
| PROB_LEG_NCAAB_F1_mlF_yes__spF_yes | F1 | pEMP | B1_MARKET_LEG | 5686 | 0.00022 | [-0.00014, 0.00059] | [-0.00016, 0.00059] | 0.00045 | 0.4100 | 1.0000 |
| PROB_NCAAB_F1_mlF_yes__spF_yes | F1 | pSK | B1_MARKET_CLOSE | 22613 | -0.00028 | [-0.00046, -0.0001] | [-0.00046, -0.00011] | -0.00063 | 0.0060 | 0.0844 |
| PROB_LEG_NCAAB_F1_mlF_yes__spF_yes | F1 | pSK | B1_MARKET_LEG | 5686 | 0.00014 | [-0.00018, 0.00048] | [-0.00021, 0.00048] | 0.00028 | 0.7920 | 1.0000 |
| PROB_NCAAB_F1_mlF_yes__spF_yes | F1 | FEAT_mov_skew | B1_MARKET_CLOSE | 22565 | 0.00005 | [-3e-05, 0.00013] | [-3e-05, 0.00014] | 0.00009 | 0.5600 | 1.0000 |
| PROB_LEG_NCAAB_F1_mlF_yes__spF_yes | F1 | FEAT_mov_skew | B1_MARKET_LEG | 5674 | 0.00023 | [-0.00011, 0.00059] | [-0.00014, 0.00059] | 0.00047 | 0.3540 | 1.0000 |
| PROB_NCAAB_F1_mlF_yes__spF_yes | F1 | FEAT_pace_var | B1_MARKET_CLOSE | 22497 | 0.00001 | [-4e-05, 6e-05] | [-4e-05, 6e-05] | 0.00000 | 1.0000 | 1.0000 |
| PROB_LEG_NCAAB_F1_mlF_yes__spF_yes | F1 | FEAT_pace_var | B1_MARKET_LEG | 5657 | 0.00020 | [-0.00013, 0.00054] | [-0.00016, 0.00055] | 0.00040 | 0.5080 | 1.0000 |
| PROB_NCAAB_F1_mlF_yes__spF_yes | F1 | FEAT_blowout_rate | B1_MARKET_CLOSE | 22581 | 0.00002 | [-4e-05, 8e-05] | [-6e-05, 0.0001] | 0.00003 | 1.0000 | 1.0000 |
| PROB_LEG_NCAAB_F1_mlF_yes__spF_yes | F1 | FEAT_blowout_rate | B1_MARKET_LEG | 5678 | 0.00019 | [-0.00014, 0.00053] | [-0.00016, 0.00055] | 0.00039 | 0.5300 | 1.0000 |
| PROB_NCAAB_F1_mlU_yes__spU_yes | F1 | pEMP | B1_MARKET_CLOSE | 22613 | 0.00001 | [-7e-05, 9e-05] | [-7e-05, 9e-05] | 0.00022 | 1.0000 | 1.0000 |
| PROB_NCAAB_F1_mlU_yes__spU_yes | F1 | pSK | B1_MARKET_CLOSE | 22613 | 0.00007 | [-2e-05, 0.00018] | [-4e-05, 0.00018] | 0.00036 | 0.2940 | 1.0000 |
| PROB_NCAAB_F1_mlU_yes__spU_yes | F1 | FEAT_mov_skew | B1_MARKET_CLOSE | 22565 | 0.00007 | [1e-05, 0.00014] | [1e-05, 0.00014] | 0.00032 | 0.1260 | 0.6700 |
| PROB_NCAAB_F1_mlU_yes__spU_yes | F1 | FEAT_pace_var | B1_MARKET_CLOSE | 22497 | 0.00001 | [-3e-05, 5e-05] | [-3e-05, 5e-05] | -0.00002 | 1.0000 | 1.0000 |
| PROB_NCAAB_F1_mlU_yes__spU_yes | F1 | FEAT_blowout_rate | B1_MARKET_CLOSE | 22581 | 0.00002 | [-3e-05, 7e-05] | [-3e-05, 7e-05] | 0.00000 | 1.0000 | 1.0000 |
| PROB_NCAAB_F1_mlU_yes__tot_over | F1 | pEMP | B1_MARKET_CLOSE | 5686 | 0.00001 | [-8e-05, 0.0001] | [-8e-05, 9e-05] | 0.00019 | 1.0000 | 1.0000 |
| PROB_NCAAB_F1_mlU_yes__tot_over | F1 | pSK | B1_MARKET_CLOSE | 5686 | -0.00001 | [-0.00015, 0.00013] | [-0.00016, 0.00014] | 0.00015 | 1.0000 | 1.0000 |
| PROB_NCAAB_F1_mlU_yes__tot_over | F1 | FEAT_mov_skew | B1_MARKET_CLOSE | 5674 | 0.00013 | [2e-05, 0.00025] | [-0.0, 0.00026] | 0.00045 | 0.1640 | 0.8125 |
| PROB_NCAAB_F1_mlU_yes__tot_over | F1 | FEAT_pace_var | B1_MARKET_CLOSE | 5657 | 0.00005 | [-2e-05, 0.00013] | [-2e-05, 0.00013] | 0.00008 | 1.0000 | 1.0000 |
| PROB_NCAAB_F1_mlU_yes__tot_over | F1 | FEAT_blowout_rate | B1_MARKET_CLOSE | 5678 | 0.00006 | [-3e-05, 0.00014] | [-3e-05, 0.00015] | 0.00010 | 1.0000 | 1.0000 |
| PROB_NCAAB_F1_mlF_yes__tot_under | F1 | pEMP | B1_MARKET_CLOSE | 5686 | 0.00013 | [-5e-05, 0.0003] | [-8e-05, 0.00034] | 0.00027 | 0.3360 | 1.0000 |
| PROB_NCAAB_F1_mlF_yes__tot_under | F1 | pSK | B1_MARKET_CLOSE | 5686 | 0.00021 | [1e-05, 0.0004] | [0.0, 0.00041] | 0.00046 | 0.0800 | 0.4714 |
| PROB_NCAAB_F1_mlF_yes__tot_under | F1 | FEAT_mov_skew | B1_MARKET_CLOSE | 5674 | 0.00000 | [-7e-05, 7e-05] | [-7e-05, 8e-05] | 0.00002 | 1.0000 | 1.0000 |
| PROB_NCAAB_F1_mlF_yes__tot_under | F1 | FEAT_pace_var | B1_MARKET_CLOSE | 5657 | 0.00002 | [-3e-05, 8e-05] | [-3e-05, 8e-05] | 0.00006 | 0.7260 | 1.0000 |
| PROB_NCAAB_F1_mlF_yes__tot_under | F1 | FEAT_blowout_rate | B1_MARKET_CLOSE | 5678 | 0.00004 | [-3e-05, 0.00012] | [-4e-05, 0.00013] | 0.00010 | 0.5500 | 1.0000 |
| PROB_NCAAB_F2_mlU_yes__spF_no | F2 | pEMP | B1_MARKET_CLOSE | 22561 | 0.00002 | [-0.00025, 0.00028] | [-0.00021, 0.00025] | 0.00026 | 1.0000 | 1.0000 |
| PROB_LEG_NCAAB_F2_mlU_yes__spF_no | F2 | pEMP | B1_MARKET_LEG | 21861 | 0.00057 | [0.00016, 0.001] | [0.00019, 0.00096] | 0.00030 | 1.0000 | 1.0000 |
| PROB_NCAAB_F2_mlU_yes__spF_no | F2 | pSK | B1_MARKET_CLOSE | 22561 | -0.00002 | [-0.00041, 0.00038] | [-0.00035, 0.00031] | 0.00032 | 1.0000 | 1.0000 |
| PROB_LEG_NCAAB_F2_mlU_yes__spF_no | F2 | pSK | B1_MARKET_LEG | 21861 | 0.00053 | [0.00013, 0.00094] | [0.00015, 0.00093] | 0.00035 | 1.0000 | 1.0000 |
| PROB_NCAAB_F2_mlU_yes__spF_no | F2 | FEAT_mov_skew | B1_MARKET_CLOSE | 22557 | -0.00005 | [-0.00018, 7e-05] | [-0.00016, 6e-05] | -0.00026 | 0.7660 | 1.0000 |
| PROB_LEG_NCAAB_F2_mlU_yes__spF_no | F2 | FEAT_mov_skew | B1_MARKET_LEG | 21857 | 0.00052 | [-2e-05, 0.00108] | [5e-05, 0.00099] | -0.00015 | 1.0000 | 1.0000 |
| PROB_NCAAB_F2_mlU_yes__spF_no | F2 | FEAT_pace_var | B1_MARKET_CLOSE | 22549 | -0.00005 | [-0.00015, 7e-05] | [-0.00014, 5e-05] | -0.00021 | 0.7140 | 1.0000 |
| PROB_LEG_NCAAB_F2_mlU_yes__spF_no | F2 | FEAT_pace_var | B1_MARKET_LEG | 21853 | 0.00053 | [-2e-05, 0.00106] | [4e-05, 0.00099] | -0.00009 | 1.0000 | 1.0000 |
| PROB_NCAAB_F2_mlU_yes__spF_no | F2 | FEAT_blowout_rate | B1_MARKET_CLOSE | 22561 | -0.00004 | [-0.00015, 8e-05] | [-0.00014, 6e-05] | -0.00024 | 0.8860 | 1.0000 |
| PROB_LEG_NCAAB_F2_mlU_yes__spF_no | F2 | FEAT_blowout_rate | B1_MARKET_LEG | 21861 | 0.00053 | [1e-05, 0.00106] | [7e-05, 0.00099] | -0.00012 | 1.0000 | 1.0000 |
| PROB_NCAAB_F2_mlF_yes__spU_no | F2 | pEMP | B1_MARKET_CLOSE | 22561 | 0.00002 | [-0.00025, 0.00028] | [-0.00021, 0.00025] | 0.00026 | 1.0000 | 1.0000 |
| PROB_LEG_NCAAB_F2_mlF_yes__spU_no | F2 | pEMP | B1_MARKET_LEG | 21861 | 0.00057 | [0.00016, 0.001] | [0.00019, 0.00096] | 0.00030 | 1.0000 | 1.0000 |
| PROB_NCAAB_F2_mlF_yes__spU_no | F2 | pSK | B1_MARKET_CLOSE | 22561 | -0.00002 | [-0.00041, 0.00038] | [-0.00035, 0.00031] | 0.00032 | 1.0000 | 1.0000 |
| PROB_LEG_NCAAB_F2_mlF_yes__spU_no | F2 | pSK | B1_MARKET_LEG | 21861 | 0.00053 | [0.00013, 0.00094] | [0.00015, 0.00093] | 0.00035 | 1.0000 | 1.0000 |
| PROB_NCAAB_F2_mlF_yes__spU_no | F2 | FEAT_mov_skew | B1_MARKET_CLOSE | 22557 | 0.00009 | [-0.00012, 0.00031] | [-0.0001, 0.00029] | 0.00002 | 1.0000 | 1.0000 |
| PROB_LEG_NCAAB_F2_mlF_yes__spU_no | F2 | FEAT_mov_skew | B1_MARKET_LEG | 21857 | 0.00067 | [4e-05, 0.00132] | [0.00012, 0.00122] | 0.00016 | 1.0000 | 1.0000 |
| PROB_NCAAB_F2_mlF_yes__spU_no | F2 | FEAT_pace_var | B1_MARKET_CLOSE | 22549 | 0.00008 | [-0.00011, 0.00027] | [-8e-05, 0.00025] | 0.00004 | 1.0000 | 1.0000 |
| PROB_LEG_NCAAB_F2_mlF_yes__spU_no | F2 | FEAT_pace_var | B1_MARKET_LEG | 21853 | 0.00066 | [2e-05, 0.00125] | [0.00012, 0.0012] | 0.00018 | 1.0000 | 1.0000 |
| PROB_NCAAB_F2_mlF_yes__spU_no | F2 | FEAT_blowout_rate | B1_MARKET_CLOSE | 22561 | 0.00007 | [-0.00012, 0.00027] | [-9e-05, 0.00024] | -0.00003 | 1.0000 | 1.0000 |
| PROB_LEG_NCAAB_F2_mlF_yes__spU_no | F2 | FEAT_blowout_rate | B1_MARKET_LEG | 21861 | 0.00065 | [5e-05, 0.00124] | [0.00013, 0.00117] | 0.00010 | 1.0000 | 1.0000 |
| PROB_NCAAB_F2_mlF_yes__spF_yes | F2 | pEMP | B1_MARKET_CLOSE | 22561 | -0.00038 | [-0.00066, -0.00012] | [-0.00069, -7e-05] | -0.00086 | 0.0240 | 0.2275 |
| PROB_LEG_NCAAB_F2_mlF_yes__spF_yes | F2 | pEMP | B1_MARKET_LEG | 5641 | -0.00007 | [-0.00039, 0.00025] | [-0.00037, 0.00025] | -0.00014 | 1.0000 | 1.0000 |
| PROB_NCAAB_F2_mlF_yes__spF_yes | F2 | pSK | B1_MARKET_CLOSE | 22561 | -0.00034 | [-0.00051, -0.00017] | [-0.00051, -0.00015] | -0.00072 | 0.0000 | 0.0000 |
| PROB_LEG_NCAAB_F2_mlF_yes__spF_yes | F2 | pSK | B1_MARKET_LEG | 5641 | -0.00007 | [-0.00038, 0.00024] | [-0.00035, 0.00023] | -0.00014 | 1.0000 | 1.0000 |
| PROB_NCAAB_F2_mlF_yes__spF_yes | F2 | FEAT_mov_skew | B1_MARKET_CLOSE | 22557 | 0.00004 | [-2e-05, 0.0001] | [-2e-05, 0.0001] | 0.00006 | 0.6580 | 1.0000 |
| PROB_LEG_NCAAB_F2_mlF_yes__spF_yes | F2 | FEAT_mov_skew | B1_MARKET_LEG | 5640 | 0.00005 | [-0.00028, 0.00036] | [-0.00028, 0.00036] | 0.00011 | 1.0000 | 1.0000 |
| PROB_NCAAB_F2_mlF_yes__spF_yes | F2 | FEAT_pace_var | B1_MARKET_CLOSE | 22549 | 0.00002 | [-3e-05, 8e-05] | [-4e-05, 7e-05] | 0.00002 | 1.0000 | 1.0000 |
| PROB_LEG_NCAAB_F2_mlF_yes__spF_yes | F2 | FEAT_pace_var | B1_MARKET_LEG | 5638 | 0.00005 | [-0.00029, 0.00038] | [-0.00027, 0.00035] | 0.00010 | 1.0000 | 1.0000 |
| PROB_NCAAB_F2_mlF_yes__spF_yes | F2 | FEAT_blowout_rate | B1_MARKET_CLOSE | 22561 | 0.00002 | [-3e-05, 8e-05] | [-3e-05, 8e-05] | 0.00002 | 1.0000 | 1.0000 |
| PROB_LEG_NCAAB_F2_mlF_yes__spF_yes | F2 | FEAT_blowout_rate | B1_MARKET_LEG | 5641 | 0.00005 | [-0.00027, 0.00037] | [-0.00026, 0.00036] | 0.00010 | 1.0000 | 1.0000 |
| PROB_NCAAB_F2_mlU_yes__spU_yes | F2 | pEMP | B1_MARKET_CLOSE | 22561 | -0.00004 | [-0.00011, 4e-05] | [-0.00011, 4e-05] | 0.00003 | 1.0000 | 1.0000 |
| PROB_NCAAB_F2_mlU_yes__spU_yes | F2 | pSK | B1_MARKET_CLOSE | 22561 | 0.00004 | [-8e-05, 0.00016] | [-8e-05, 0.00016] | 0.00030 | 0.9520 | 1.0000 |
| PROB_NCAAB_F2_mlU_yes__spU_yes | F2 | FEAT_mov_skew | B1_MARKET_CLOSE | 22557 | 0.00005 | [-4e-05, 0.00014] | [-3e-05, 0.00013] | -0.00007 | 1.0000 | 1.0000 |
| PROB_NCAAB_F2_mlU_yes__spU_yes | F2 | FEAT_pace_var | B1_MARKET_CLOSE | 22549 | 0.00003 | [-5e-05, 0.00011] | [-5e-05, 0.00011] | -0.00013 | 0.8860 | 1.0000 |
| PROB_NCAAB_F2_mlU_yes__spU_yes | F2 | FEAT_blowout_rate | B1_MARKET_CLOSE | 22561 | 0.00006 | [-3e-05, 0.00014] | [-2e-05, 0.00013] | -0.00006 | 1.0000 | 1.0000 |
| PROB_NCAAB_F2_mlU_yes__tot_over | F2 | pEMP | B1_MARKET_CLOSE | 5641 | 0.00001 | [-0.00012, 0.00014] | [-0.00011, 0.00012] | 0.00011 | 1.0000 | 1.0000 |
| PROB_NCAAB_F2_mlU_yes__tot_over | F2 | pSK | B1_MARKET_CLOSE | 5641 | 0.00002 | [-0.00014, 0.00017] | [-0.00012, 0.00015] | 0.00012 | 1.0000 | 1.0000 |
| PROB_NCAAB_F2_mlU_yes__tot_over | F2 | FEAT_mov_skew | B1_MARKET_CLOSE | 5640 | 0.00013 | [-3e-05, 0.00028] | [0.0, 0.00025] | 0.00042 | 0.3440 | 1.0000 |
| PROB_NCAAB_F2_mlU_yes__tot_over | F2 | FEAT_pace_var | B1_MARKET_CLOSE | 5638 | 0.00009 | [-5e-05, 0.00023] | [-4e-05, 0.00022] | 0.00037 | 0.4440 | 1.0000 |
| PROB_NCAAB_F2_mlU_yes__tot_over | F2 | FEAT_blowout_rate | B1_MARKET_CLOSE | 5641 | 0.00010 | [-5e-05, 0.00025] | [-2e-05, 0.00023] | 0.00033 | 0.4800 | 1.0000 |
| PROB_NCAAB_F2_mlF_yes__tot_under | F2 | pEMP | B1_MARKET_CLOSE | 5641 | 0.00019 | [-2e-05, 0.00039] | [-3e-05, 0.00043] | 0.00042 | 0.1660 | 0.8132 |
| PROB_NCAAB_F2_mlF_yes__tot_under | F2 | pSK | B1_MARKET_CLOSE | 5641 | 0.00014 | [-7e-05, 0.00034] | [-8e-05, 0.00037] | 0.00029 | 0.4520 | 1.0000 |
| PROB_NCAAB_F2_mlF_yes__tot_under | F2 | FEAT_mov_skew | B1_MARKET_CLOSE | 5640 | 0.00004 | [-7e-05, 0.00016] | [-7e-05, 0.00016] | 0.00009 | 1.0000 | 1.0000 |
| PROB_NCAAB_F2_mlF_yes__tot_under | F2 | FEAT_pace_var | B1_MARKET_CLOSE | 5638 | 0.00009 | [-2e-05, 0.00019] | [-1e-05, 0.0002] | 0.00018 | 0.2400 | 1.0000 |
| PROB_NCAAB_F2_mlF_yes__tot_under | F2 | FEAT_blowout_rate | B1_MARKET_CLOSE | 5641 | 0.00005 | [-6e-05, 0.00016] | [-6e-05, 0.00017] | 0.00010 | 0.8780 | 1.0000 |
| PROB_NBA_F1_mlU_yes__spF_no | F1 | pEMP | B1_MARKET_CLOSE | 4878 | 0.00013 | [-0.00011, 0.00035] | [-0.00012, 0.00035] | 0.00029 | 0.6200 | 1.0000 |
| PROB_NBA_F1_mlU_yes__spF_no | F1 | pSK | B1_MARKET_CLOSE | 4878 | 0.00029 | [-0.00038, 0.00096] | [-0.00037, 0.00097] | 0.00090 | 0.7600 | 1.0000 |
| PROB_NBA_F1_mlU_yes__spF_no | F1 | FEAT_mov_skew | B1_MARKET_CLOSE | 4878 | -0.00008 | [-0.00056, 0.00045] | [-0.00062, 0.00046] | -0.00056 | 1.0000 | 1.0000 |
| PROB_NBA_F1_mlU_yes__spF_no | F1 | FEAT_pace_var | B1_MARKET_CLOSE | 4878 | -0.00012 | [-0.00054, 0.00036] | [-0.00057, 0.00033] | -0.00072 | 1.0000 | 1.0000 |
| PROB_NBA_F1_mlU_yes__spF_no | F1 | FEAT_blowout_rate | B1_MARKET_CLOSE | 4878 | -0.00018 | [-0.00067, 0.00039] | [-0.00067, 0.00033] | -0.00088 | 0.9780 | 1.0000 |
| PROB_NBA_F1_mlF_yes__spU_no | F1 | pEMP | B1_MARKET_CLOSE | 4878 | 0.00013 | [-0.00011, 0.00035] | [-0.00012, 0.00035] | 0.00029 | 0.6200 | 1.0000 |
| PROB_NBA_F1_mlF_yes__spU_no | F1 | pSK | B1_MARKET_CLOSE | 4878 | 0.00029 | [-0.00038, 0.00096] | [-0.00037, 0.00097] | 0.00090 | 0.7600 | 1.0000 |
| PROB_NBA_F1_mlF_yes__spU_no | F1 | FEAT_mov_skew | B1_MARKET_CLOSE | 4878 | 0.00022 | [-0.00079, 0.00128] | [-0.00083, 0.00125] | 0.00006 | 1.0000 | 1.0000 |
| PROB_NBA_F1_mlF_yes__spU_no | F1 | FEAT_pace_var | B1_MARKET_CLOSE | 4878 | -0.00002 | [-0.00091, 0.0009] | [-0.0009, 0.00088] | -0.00057 | 1.0000 | 1.0000 |
| PROB_NBA_F1_mlF_yes__spU_no | F1 | FEAT_blowout_rate | B1_MARKET_CLOSE | 4878 | -0.00006 | [-0.00105, 0.001] | [-0.00101, 0.00088] | -0.00070 | 1.0000 | 1.0000 |
| PROB_NBA_F1_mlF_yes__spF_yes | F1 | pEMP | B1_MARKET_CLOSE | 4878 | -0.00035 | [-0.00124, 0.00056] | [-0.00126, 0.00055] | -0.00077 | 0.8600 | 1.0000 |
| PROB_LEG_NBA_F1_mlF_yes__spF_yes | F1 | pEMP | B1_MARKET_LEG | 3981 | 0.00039 | [-0.00042, 0.00125] | [-0.00049, 0.00126] | 0.00090 | 0.7240 | 1.0000 |
| PROB_NBA_F1_mlF_yes__spF_yes | F1 | pSK | B1_MARKET_CLOSE | 4878 | -0.00015 | [-0.00049, 0.00018] | [-0.0005, 0.0002] | -0.00033 | 0.7440 | 1.0000 |
| PROB_LEG_NBA_F1_mlF_yes__spF_yes | F1 | pSK | B1_MARKET_LEG | 3981 | 0.00059 | [2e-05, 0.00116] | [1e-05, 0.00117] | 0.00134 | 0.0880 | 0.5048 |
| PROB_NBA_F1_mlF_yes__spF_yes | F1 | FEAT_mov_skew | B1_MARKET_CLOSE | 4878 | -0.00017 | [-0.0004, 8e-05] | [-0.00042, 8e-05] | -0.00038 | 0.3320 | 1.0000 |
| PROB_LEG_NBA_F1_mlF_yes__spF_yes | F1 | FEAT_mov_skew | B1_MARKET_LEG | 3981 | 0.00073 | [0.00014, 0.00136] | [0.00014, 0.0013] | 0.00160 | 0.0340 | 0.2797 |
| PROB_NBA_F1_mlF_yes__spF_yes | F1 | FEAT_pace_var | B1_MARKET_CLOSE | 4878 | -0.00019 | [-0.00042, 6e-05] | [-0.00044, 6e-05] | -0.00041 | 0.2540 | 1.0000 |
| PROB_LEG_NBA_F1_mlF_yes__spF_yes | F1 | FEAT_pace_var | B1_MARKET_LEG | 3981 | 0.00073 | [0.00013, 0.00136] | [0.00014, 0.00129] | 0.00160 | 0.0380 | 0.2959 |
| PROB_NBA_F1_mlF_yes__spF_yes | F1 | FEAT_blowout_rate | B1_MARKET_CLOSE | 4878 | -0.00022 | [-0.00045, 2e-05] | [-0.00044, 0.0] | -0.00049 | 0.1020 | 0.5629 |
| PROB_LEG_NBA_F1_mlF_yes__spF_yes | F1 | FEAT_blowout_rate | B1_MARKET_LEG | 3981 | 0.00069 | [9e-05, 0.00131] | [0.00011, 0.00123] | 0.00153 | 0.0440 | 0.3308 |
| PROB_NBA_F1_mlU_yes__spU_yes | F1 | pEMP | B1_MARKET_CLOSE | 4878 | -0.00006 | [-0.00018, 6e-05] | [-0.00017, 5e-05] | -0.00008 | 1.0000 | 1.0000 |
| PROB_NBA_F1_mlU_yes__spU_yes | F1 | pSK | B1_MARKET_CLOSE | 4878 | -0.00001 | [-0.0002, 0.00017] | [-0.00022, 0.00018] | 0.00013 | 1.0000 | 1.0000 |
| PROB_NBA_F1_mlU_yes__spU_yes | F1 | FEAT_mov_skew | B1_MARKET_CLOSE | 4878 | 0.00030 | [-0.00013, 0.00074] | [-0.00012, 0.00072] | 0.00064 | 1.0000 | 1.0000 |
| PROB_NBA_F1_mlU_yes__spU_yes | F1 | FEAT_pace_var | B1_MARKET_CLOSE | 4878 | 0.00030 | [-7e-05, 0.00068] | [-7e-05, 0.00069] | 0.00068 | 0.9240 | 1.0000 |
| PROB_NBA_F1_mlU_yes__spU_yes | F1 | FEAT_blowout_rate | B1_MARKET_CLOSE | 4878 | 0.00022 | [-0.00019, 0.00066] | [-0.00018, 0.00068] | 0.00046 | 1.0000 | 1.0000 |
| PROB_NBA_F1_mlU_yes__tot_over | F1 | pEMP | B1_MARKET_CLOSE | 1220 | 0.00001 | [-0.00014, 0.00016] | [-0.00014, 0.00017] | -0.00009 | 1.0000 | 1.0000 |
| PROB_NBA_F1_mlU_yes__tot_over | F1 | pSK | B1_MARKET_CLOSE | 1220 | -0.00000 | [-0.00028, 0.00025] | [-0.00027, 0.00025] | 0.00012 | 1.0000 | 1.0000 |
| PROB_NBA_F1_mlU_yes__tot_over | F1 | FEAT_mov_skew | B1_MARKET_CLOSE | 1220 | 0.00029 | [-0.00039, 0.001] | [-0.00039, 0.00097] | 0.00062 | 1.0000 | 1.0000 |
| PROB_NBA_F1_mlU_yes__tot_over | F1 | FEAT_pace_var | B1_MARKET_CLOSE | 1220 | 0.00025 | [-0.00033, 0.00087] | [-0.00029, 0.00084] | 0.00048 | 1.0000 | 1.0000 |
| PROB_NBA_F1_mlU_yes__tot_over | F1 | FEAT_blowout_rate | B1_MARKET_CLOSE | 1220 | 0.00022 | [-0.00044, 0.00093] | [-0.00039, 0.00086] | 0.00057 | 1.0000 | 1.0000 |
| PROB_NBA_F1_mlF_yes__tot_under | F1 | pEMP | B1_MARKET_CLOSE | 1220 | 0.00028 | [-9e-05, 0.00065] | [-0.00011, 0.00067] | 0.00062 | 0.3060 | 1.0000 |
| PROB_NBA_F1_mlF_yes__tot_under | F1 | pSK | B1_MARKET_CLOSE | 1220 | -0.00017 | [-0.0005, 0.00015] | [-0.00053, 0.0002] | -0.00038 | 0.6320 | 1.0000 |
| PROB_NBA_F1_mlF_yes__tot_under | F1 | FEAT_mov_skew | B1_MARKET_CLOSE | 1220 | -0.00019 | [-0.00066, 0.00029] | [-0.0007, 0.00036] | -0.00045 | 0.8300 | 1.0000 |
| PROB_NBA_F1_mlF_yes__tot_under | F1 | FEAT_pace_var | B1_MARKET_CLOSE | 1220 | -0.00019 | [-0.00063, 0.00021] | [-0.00063, 0.00026] | -0.00044 | 0.7260 | 1.0000 |
| PROB_NBA_F1_mlF_yes__tot_under | F1 | FEAT_blowout_rate | B1_MARKET_CLOSE | 1220 | -0.00004 | [-0.00052, 0.00043] | [-0.00052, 0.00045] | -0.00004 | 1.0000 | 1.0000 |
| PROB_NBA_F2_mlU_yes__spF_no | F2 | pEMP | B1_MARKET_CLOSE | 4848 | 0.00023 | [-5e-05, 0.00051] | [-4e-05, 0.00051] | 0.00056 | 0.1620 | 0.8119 |
| PROB_NBA_F2_mlU_yes__spF_no | F2 | pSK | B1_MARKET_CLOSE | 4848 | 0.00022 | [-0.00048, 0.00096] | [-0.00052, 0.00089] | 0.00092 | 1.0000 | 1.0000 |
| PROB_NBA_F2_mlU_yes__spF_no | F2 | FEAT_mov_skew | B1_MARKET_CLOSE | 4848 | -0.00024 | [-0.0006, 0.00013] | [-0.00063, 0.00013] | -0.00090 | 0.4200 | 1.0000 |
| PROB_NBA_F2_mlU_yes__spF_no | F2 | FEAT_pace_var | B1_MARKET_CLOSE | 4848 | -0.00029 | [-0.00063, 7e-05] | [-0.00064, 8e-05] | -0.00105 | 0.2460 | 1.0000 |
| PROB_NBA_F2_mlU_yes__spF_no | F2 | FEAT_blowout_rate | B1_MARKET_CLOSE | 4848 | -0.00025 | [-0.00064, 0.00017] | [-0.00066, 0.00018] | -0.00108 | 0.4760 | 1.0000 |
| PROB_NBA_F2_mlF_yes__spU_no | F2 | pEMP | B1_MARKET_CLOSE | 4848 | 0.00023 | [-5e-05, 0.00051] | [-4e-05, 0.00051] | 0.00056 | 0.1620 | 0.8119 |
| PROB_NBA_F2_mlF_yes__spU_no | F2 | pSK | B1_MARKET_CLOSE | 4848 | 0.00022 | [-0.00048, 0.00096] | [-0.00052, 0.00089] | 0.00092 | 1.0000 | 1.0000 |
| PROB_NBA_F2_mlF_yes__spU_no | F2 | FEAT_mov_skew | B1_MARKET_CLOSE | 4848 | -0.00005 | [-0.00081, 0.00072] | [-0.00075, 0.00071] | -0.00063 | 1.0000 | 1.0000 |
| PROB_NBA_F2_mlF_yes__spU_no | F2 | FEAT_pace_var | B1_MARKET_CLOSE | 4848 | -0.00008 | [-0.00083, 0.00068] | [-0.00077, 0.00067] | -0.00072 | 1.0000 | 1.0000 |
| PROB_NBA_F2_mlF_yes__spU_no | F2 | FEAT_blowout_rate | B1_MARKET_CLOSE | 4848 | -0.00044 | [-0.0013, 0.00047] | [-0.00133, 0.00054] | -0.00159 | 0.6680 | 1.0000 |
| PROB_NBA_F2_mlF_yes__spF_yes | F2 | pEMP | B1_MARKET_CLOSE | 4848 | -0.00012 | [-0.0009, 0.00075] | [-0.00102, 0.00078] | -0.00025 | 1.0000 | 1.0000 |
| PROB_LEG_NBA_F2_mlF_yes__spF_yes | F2 | pEMP | B1_MARKET_LEG | 4504 | 0.00046 | [-0.00041, 0.00134] | [-0.00044, 0.00135] | 0.00099 | 0.6120 | 1.0000 |
| PROB_NBA_F2_mlF_yes__spF_yes | F2 | pSK | B1_MARKET_CLOSE | 4848 | 0.00002 | [-0.00029, 0.00036] | [-0.0003, 0.00035] | 0.00004 | 1.0000 | 1.0000 |
| PROB_LEG_NBA_F2_mlF_yes__spF_yes | F2 | pSK | B1_MARKET_LEG | 4504 | 0.00060 | [-0.00012, 0.00129] | [-0.00016, 0.00134] | 0.00131 | 0.2000 | 0.9277 |
| PROB_NBA_F2_mlF_yes__spF_yes | F2 | FEAT_mov_skew | B1_MARKET_CLOSE | 4848 | -0.00006 | [-0.00024, 0.00012] | [-0.00023, 0.00012] | -0.00015 | 1.0000 | 1.0000 |
| PROB_LEG_NBA_F2_mlF_yes__spF_yes | F2 | FEAT_mov_skew | B1_MARKET_LEG | 4504 | 0.00048 | [-0.00014, 0.00108] | [-0.00012, 0.00111] | 0.00102 | 0.2700 | 1.0000 |
| PROB_NBA_F2_mlF_yes__spF_yes | F2 | FEAT_pace_var | B1_MARKET_CLOSE | 4848 | -0.00004 | [-0.00022, 0.00013] | [-0.00022, 0.00013] | -0.00012 | 1.0000 | 1.0000 |
| PROB_LEG_NBA_F2_mlF_yes__spF_yes | F2 | FEAT_pace_var | B1_MARKET_LEG | 4504 | 0.00049 | [-0.00013, 0.0011] | [-0.00013, 0.00115] | 0.00106 | 0.2620 | 1.0000 |
| PROB_NBA_F2_mlF_yes__spF_yes | F2 | FEAT_blowout_rate | B1_MARKET_CLOSE | 4848 | -0.00013 | [-0.00036, 0.0001] | [-0.00037, 0.00011] | -0.00026 | 0.5520 | 1.0000 |
| PROB_LEG_NBA_F2_mlF_yes__spF_yes | F2 | FEAT_blowout_rate | B1_MARKET_LEG | 4504 | 0.00045 | [-0.00019, 0.00107] | [-0.00019, 0.00111] | 0.00101 | 0.3420 | 1.0000 |
| PROB_NBA_F2_mlU_yes__spU_yes | F2 | pEMP | B1_MARKET_CLOSE | 4848 | 0.00004 | [-5e-05, 0.00013] | [-5e-05, 0.00013] | 0.00009 | 1.0000 | 1.0000 |
| PROB_NBA_F2_mlU_yes__spU_yes | F2 | pSK | B1_MARKET_CLOSE | 4848 | 0.00000 | [-0.00022, 0.00023] | [-0.0002, 0.00021] | 0.00013 | 1.0000 | 1.0000 |
| PROB_NBA_F2_mlU_yes__spU_yes | F2 | FEAT_mov_skew | B1_MARKET_CLOSE | 4848 | 0.00024 | [-0.0001, 0.00057] | [-9e-05, 0.00059] | 0.00090 | 0.5040 | 1.0000 |
| PROB_NBA_F2_mlU_yes__spU_yes | F2 | FEAT_pace_var | B1_MARKET_CLOSE | 4848 | 0.00021 | [-0.00012, 0.00051] | [-9e-05, 0.00052] | 0.00072 | 0.6500 | 1.0000 |
| PROB_NBA_F2_mlU_yes__spU_yes | F2 | FEAT_blowout_rate | B1_MARKET_CLOSE | 4848 | 0.00015 | [-0.00019, 0.0005] | [-0.00019, 0.00053] | 0.00075 | 0.9160 | 1.0000 |
| PROB_NBA_F2_mlU_yes__tot_over | F2 | pEMP | B1_MARKET_CLOSE | 1212 | 0.00009 | [-3e-05, 0.00019] | [-3e-05, 0.0002] | 0.00041 | 0.2560 | 1.0000 |
| PROB_NBA_F2_mlU_yes__tot_over | F2 | pSK | B1_MARKET_CLOSE | 1212 | 0.00030 | [1e-05, 0.00055] | [1e-05, 0.00056] | 0.00130 | 0.0720 | 0.4616 |
| PROB_NBA_F2_mlU_yes__tot_over | F2 | FEAT_mov_skew | B1_MARKET_CLOSE | 1212 | -0.00033 | [-0.0008, 0.00018] | [-0.0008, 0.00015] | -0.00158 | 0.3860 | 1.0000 |
| PROB_NBA_F2_mlU_yes__tot_over | F2 | FEAT_pace_var | B1_MARKET_CLOSE | 1212 | -0.00037 | [-0.0008, 0.00012] | [-0.00081, 9e-05] | -0.00181 | 0.2140 | 0.9601 |
| PROB_NBA_F2_mlU_yes__tot_over | F2 | FEAT_blowout_rate | B1_MARKET_CLOSE | 1212 | -0.00034 | [-0.00085, 0.00022] | [-0.00083, 0.00022] | -0.00172 | 0.4320 | 1.0000 |
| PROB_NBA_F2_mlF_yes__tot_under | F2 | pEMP | B1_MARKET_CLOSE | 1212 | -0.00007 | [-0.00031, 0.00018] | [-0.00034, 0.00021] | -0.00015 | 1.0000 | 1.0000 |
| PROB_NBA_F2_mlF_yes__tot_under | F2 | pSK | B1_MARKET_CLOSE | 1212 | 0.00004 | [-0.00032, 0.00041] | [-0.00036, 0.00043] | 0.00009 | 1.0000 | 1.0000 |
| PROB_NBA_F2_mlF_yes__tot_under | F2 | FEAT_mov_skew | B1_MARKET_CLOSE | 1212 | 0.00011 | [-0.00024, 0.00046] | [-0.00027, 0.00048] | 0.00025 | 1.0000 | 1.0000 |
| PROB_NBA_F2_mlF_yes__tot_under | F2 | FEAT_pace_var | B1_MARKET_CLOSE | 1212 | 0.00003 | [-0.0003, 0.00036] | [-0.00032, 0.00036] | 0.00006 | 1.0000 | 1.0000 |
| PROB_NBA_F2_mlF_yes__tot_under | F2 | FEAT_blowout_rate | B1_MARKET_CLOSE | 1212 | 0.00024 | [-0.00014, 0.0006] | [-0.00016, 0.00061] | 0.00058 | 0.4660 | 1.0000 |
| PROB_NFL_F1_mlU_yes__spF_no | F1 | pEMP | B1_MARKET_CLOSE | 1070 | -0.00396 | [-0.00825, 0.00037] | [-0.00793, -0.00058] | -0.00912 | 0.0600 | 0.4159 |
| PROB_LEG_NFL_F1_mlU_yes__spF_no | F1 | pEMP | B1_MARKET_LEG | 1070 | -0.00225 | [-0.00675, 0.00219] | [-0.00671, 0.00195] | -0.00522 | 0.6400 | 1.0000 |
| PROB_NFL_F1_mlU_yes__spF_no | F1 | pSK | B1_MARKET_CLOSE | 1070 | -0.00249 | [-0.00603, 0.00106] | [-0.00646, 0.00109] | -0.00620 | 0.3760 | 1.0000 |
| PROB_LEG_NFL_F1_mlU_yes__spF_no | F1 | pSK | B1_MARKET_LEG | 1070 | -0.00078 | [-0.00351, 0.00183] | [-0.00305, 0.00167] | -0.00230 | 0.9760 | 1.0000 |
| PROB_NFL_F1_mlU_yes__spF_no | F1 | FEAT_mov_skew | B1_MARKET_CLOSE | 1070 | -0.00253 | [-0.00479, -0.00013] | [-0.00501, -0.0002] | -0.00600 | 0.0800 | 0.4714 |
| PROB_LEG_NFL_F1_mlU_yes__spF_no | F1 | FEAT_mov_skew | B1_MARKET_LEG | 1070 | -0.00082 | [-0.00325, 0.00171] | [-0.00305, 0.00148] | -0.00210 | 1.0000 | 1.0000 |
| PROB_NFL_F1_mlU_yes__spF_no | F1 | FEAT_pace_var | B1_MARKET_CLOSE | 1070 | -0.00226 | [-0.00422, -0.00036] | [-0.00449, -5e-05] | -0.00577 | 0.0340 | 0.2797 |
| PROB_LEG_NFL_F1_mlU_yes__spF_no | F1 | FEAT_pace_var | B1_MARKET_LEG | 1070 | -0.00055 | [-0.00289, 0.00168] | [-0.00237, 0.00144] | -0.00187 | 1.0000 | 1.0000 |
| PROB_NFL_F1_mlU_yes__spF_no | F1 | FEAT_blowout_rate | B1_MARKET_CLOSE | 1070 | -0.00110 | [-0.00263, 0.00043] | [-0.00283, 0.00053] | -0.00243 | 0.4260 | 1.0000 |
| PROB_LEG_NFL_F1_mlU_yes__spF_no | F1 | FEAT_blowout_rate | B1_MARKET_LEG | 1070 | 0.00061 | [-0.00164, 0.00281] | [-0.00139, 0.00285] | 0.00147 | 1.0000 | 1.0000 |
| PROB_NFL_F1_mlF_yes__spU_no | F1 | pEMP | B1_MARKET_CLOSE | 1070 | -0.00396 | [-0.00825, 0.00037] | [-0.00793, -0.00058] | -0.00912 | 0.0600 | 0.4159 |
| PROB_LEG_NFL_F1_mlF_yes__spU_no | F1 | pEMP | B1_MARKET_LEG | 1070 | -0.00225 | [-0.00675, 0.00219] | [-0.00671, 0.00195] | -0.00522 | 0.6400 | 1.0000 |
| PROB_NFL_F1_mlF_yes__spU_no | F1 | pSK | B1_MARKET_CLOSE | 1070 | -0.00249 | [-0.00603, 0.00106] | [-0.00646, 0.00109] | -0.00620 | 0.3760 | 1.0000 |
| PROB_LEG_NFL_F1_mlF_yes__spU_no | F1 | pSK | B1_MARKET_LEG | 1070 | -0.00078 | [-0.00351, 0.00183] | [-0.00305, 0.00167] | -0.00230 | 0.9760 | 1.0000 |
| PROB_NFL_F1_mlF_yes__spU_no | F1 | FEAT_mov_skew | B1_MARKET_CLOSE | 1070 | 0.00071 | [-0.00387, 0.00547] | [-0.00387, 0.00539] | 0.00105 | 1.0000 | 1.0000 |
| PROB_LEG_NFL_F1_mlF_yes__spU_no | F1 | FEAT_mov_skew | B1_MARKET_LEG | 1070 | 0.00242 | [-0.00226, 0.00717] | [-0.00282, 0.00743] | 0.00495 | 0.8360 | 1.0000 |
| PROB_NFL_F1_mlF_yes__spU_no | F1 | FEAT_pace_var | B1_MARKET_CLOSE | 1070 | -0.00300 | [-0.006, -0.00021] | [-0.00644, 0.00029] | -0.00750 | 0.0800 | 0.4714 |
| PROB_LEG_NFL_F1_mlF_yes__spU_no | F1 | FEAT_pace_var | B1_MARKET_LEG | 1070 | -0.00129 | [-0.00442, 0.00176] | [-0.00408, 0.00167] | -0.00360 | 0.7380 | 1.0000 |
| PROB_NFL_F1_mlF_yes__spU_no | F1 | FEAT_blowout_rate | B1_MARKET_CLOSE | 1070 | 0.00264 | [0.00048, 0.00484] | [0.00047, 0.00497] | 0.00597 | 0.0500 | 0.3695 |
| PROB_LEG_NFL_F1_mlF_yes__spU_no | F1 | FEAT_blowout_rate | B1_MARKET_LEG | 1070 | 0.00435 | [0.00164, 0.00712] | [0.00168, 0.00705] | 0.00987 | 0.0020 | 0.0363 |
| PROB_NFL_F1_mlF_yes__spF_yes | F1 | pEMP | B1_MARKET_CLOSE | 1070 | -0.00218 | [-0.00349, -0.00082] | [-0.00348, -0.00098] | -0.00461 | 0.0000 | 0.0000 |
| PROB_LEG_NFL_F1_mlF_yes__spF_yes | F1 | pEMP | B1_MARKET_LEG | 1068 | -0.00142 | [-0.00321, 0.00035] | [-0.00315, 0.00043] | -0.00285 | 0.2760 | 1.0000 |
| PROB_NFL_F1_mlF_yes__spF_yes | F1 | pSK | B1_MARKET_CLOSE | 1070 | 0.00049 | [-0.00289, 0.0037] | [-0.00258, 0.00403] | 0.00181 | 1.0000 | 1.0000 |
| PROB_LEG_NFL_F1_mlF_yes__spF_yes | F1 | pSK | B1_MARKET_LEG | 1068 | 0.00124 | [-0.00171, 0.0043] | [-0.00176, 0.00482] | 0.00355 | 0.8500 | 1.0000 |
| PROB_NFL_F1_mlF_yes__spF_yes | F1 | FEAT_mov_skew | B1_MARKET_CLOSE | 1070 | -0.00029 | [-0.00215, 0.00154] | [-0.00202, 0.00131] | -0.00065 | 1.0000 | 1.0000 |
| PROB_LEG_NFL_F1_mlF_yes__spF_yes | F1 | FEAT_mov_skew | B1_MARKET_LEG | 1068 | 0.00035 | [-0.00169, 0.00236] | [-0.0017, 0.0024] | 0.00084 | 1.0000 | 1.0000 |
| PROB_NFL_F1_mlF_yes__spF_yes | F1 | FEAT_pace_var | B1_MARKET_CLOSE | 1070 | -0.00073 | [-0.0017, 0.00016] | [-0.00138, -6e-05] | -0.00152 | 0.1500 | 0.7786 |
| PROB_LEG_NFL_F1_mlF_yes__spF_yes | F1 | FEAT_pace_var | B1_MARKET_LEG | 1068 | -0.00000 | [-0.00124, 0.00123] | [-0.00118, 0.00124] | 0.00017 | 1.0000 | 1.0000 |
| PROB_NFL_F1_mlF_yes__spF_yes | F1 | FEAT_blowout_rate | B1_MARKET_CLOSE | 1070 | 0.00055 | [-0.00036, 0.00137] | [-0.00029, 0.00143] | 0.00104 | 0.5180 | 1.0000 |
| PROB_LEG_NFL_F1_mlF_yes__spF_yes | F1 | FEAT_blowout_rate | B1_MARKET_LEG | 1068 | 0.00124 | [-2e-05, 0.00252] | [-0.00011, 0.0027] | 0.00265 | 0.1200 | 0.6459 |
| PROB_NFL_F1_mlU_yes__spU_yes | F1 | pEMP | B1_MARKET_CLOSE | 1070 | -0.00301 | [-0.00553, -0.00021] | [-0.0058, -0.00018] | -0.00970 | 0.0760 | 0.4667 |
| PROB_NFL_F1_mlU_yes__spU_yes | F1 | pSK | B1_MARKET_CLOSE | 1070 | -0.00356 | [-0.00738, 0.00056] | [-0.00736, 0.00091] | -0.01226 | 0.3500 | 1.0000 |
| PROB_NFL_F1_mlU_yes__spU_yes | F1 | FEAT_mov_skew | B1_MARKET_CLOSE | 1070 | -0.00212 | [-0.00392, -0.00013] | [-0.00425, 0.00029] | -0.00789 | 0.1040 | 0.5668 |
| PROB_NFL_F1_mlU_yes__spU_yes | F1 | FEAT_pace_var | B1_MARKET_CLOSE | 1070 | -0.00233 | [-0.00401, -0.00057] | [-0.00407, -0.00033] | -0.00898 | 0.0260 | 0.2362 |
| PROB_NFL_F1_mlU_yes__spU_yes | F1 | FEAT_blowout_rate | B1_MARKET_CLOSE | 1070 | -0.00124 | [-0.00245, 0.00012] | [-0.00261, 0.00012] | -0.00455 | 0.1620 | 0.8119 |
| PROB_NFL_F1_mlU_yes__tot_over | F1 | pEMP | B1_MARKET_CLOSE | 268 | 0.00019 | [-0.00282, 0.00325] | [-0.00251, 0.00289] | 0.00102 | 1.0000 | 1.0000 |
| PROB_NFL_F1_mlU_yes__tot_over | F1 | pSK | B1_MARKET_CLOSE | 268 | 0.00020 | [-0.00134, 0.00176] | [-0.00135, 0.00178] | 0.00137 | 1.0000 | 1.0000 |
| PROB_NFL_F1_mlU_yes__tot_over | F1 | FEAT_mov_skew | B1_MARKET_CLOSE | 268 | 0.00185 | [-0.00151, 0.00522] | [-0.00114, 0.00468] | 0.00829 | 0.4820 | 1.0000 |
| PROB_NFL_F1_mlU_yes__tot_over | F1 | FEAT_pace_var | B1_MARKET_CLOSE | 268 | -0.00070 | [-0.00344, 0.00208] | [-0.00329, 0.00191] | -0.00250 | 1.0000 | 1.0000 |
| PROB_NFL_F1_mlU_yes__tot_over | F1 | FEAT_blowout_rate | B1_MARKET_CLOSE | 268 | 0.00121 | [-0.00098, 0.00354] | [-0.00068, 0.00298] | 0.00507 | 0.4300 | 1.0000 |
| PROB_NFL_F1_mlF_yes__tot_under | F1 | pEMP | B1_MARKET_CLOSE | 268 | 0.00027 | [-0.00524, 0.00577] | [-0.00401, 0.005] | 0.00013 | 1.0000 | 1.0000 |
| PROB_NFL_F1_mlF_yes__tot_under | F1 | pSK | B1_MARKET_CLOSE | 268 | 0.00059 | [-0.00149, 0.00274] | [-0.0015, 0.00255] | 0.00114 | 1.0000 | 1.0000 |
| PROB_NFL_F1_mlF_yes__tot_under | F1 | FEAT_mov_skew | B1_MARKET_CLOSE | 268 | 0.00192 | [-0.00089, 0.0047] | [-0.00036, 0.004] | 0.00464 | 0.2180 | 0.9601 |
| PROB_NFL_F1_mlF_yes__tot_under | F1 | FEAT_pace_var | B1_MARKET_CLOSE | 268 | 0.00182 | [-0.00092, 0.00457] | [-0.00047, 0.004] | 0.00464 | 0.2600 | 1.0000 |
| PROB_NFL_F1_mlF_yes__tot_under | F1 | FEAT_blowout_rate | B1_MARKET_CLOSE | 268 | 0.00071 | [-0.00119, 0.00267] | [-0.00069, 0.00199] | 0.00185 | 0.6200 | 1.0000 |
| PROB_NFL_F2_mlU_yes__spF_no | F2 | pEMP | B1_MARKET_CLOSE | 1080 | 0.00166 | [-0.00363, 0.0073] | [-0.00441, 0.0077] | 0.00214 | 1.0000 | 1.0000 |
| PROB_LEG_NFL_F2_mlU_yes__spF_no | F2 | pEMP | B1_MARKET_LEG | 1080 | 0.00134 | [-0.00365, 0.00621] | [-0.00391, 0.00609] | 0.00222 | 1.0000 | 1.0000 |
| PROB_NFL_F2_mlU_yes__spF_no | F2 | pSK | B1_MARKET_CLOSE | 1080 | -0.00012 | [-0.00342, 0.00322] | [-0.00306, 0.00309] | -0.00291 | 1.0000 | 1.0000 |
| PROB_LEG_NFL_F2_mlU_yes__spF_no | F2 | pSK | B1_MARKET_LEG | 1080 | -0.00043 | [-0.00253, 0.00169] | [-0.00245, 0.00163] | -0.00284 | 1.0000 | 1.0000 |
| PROB_NFL_F2_mlU_yes__spF_no | F2 | FEAT_mov_skew | B1_MARKET_CLOSE | 1080 | -0.00023 | [-0.00275, 0.00233] | [-0.00249, 0.00233] | -0.00204 | 1.0000 | 1.0000 |
| PROB_LEG_NFL_F2_mlU_yes__spF_no | F2 | FEAT_mov_skew | B1_MARKET_LEG | 1080 | -0.00055 | [-0.00264, 0.00144] | [-0.00272, 0.00151] | -0.00196 | 1.0000 | 1.0000 |
| PROB_NFL_F2_mlU_yes__spF_no | F2 | FEAT_pace_var | B1_MARKET_CLOSE | 1080 | -0.00018 | [-0.00282, 0.00269] | [-0.00276, 0.00286] | -0.00164 | 1.0000 | 1.0000 |
| PROB_LEG_NFL_F2_mlU_yes__spF_no | F2 | FEAT_pace_var | B1_MARKET_LEG | 1080 | -0.00049 | [-0.00262, 0.00163] | [-0.00264, 0.0018] | -0.00156 | 1.0000 | 1.0000 |
| PROB_NFL_F2_mlU_yes__spF_no | F2 | FEAT_blowout_rate | B1_MARKET_CLOSE | 1080 | -0.00065 | [-0.00298, 0.00172] | [-0.00287, 0.00177] | -0.00312 | 1.0000 | 1.0000 |
| PROB_LEG_NFL_F2_mlU_yes__spF_no | F2 | FEAT_blowout_rate | B1_MARKET_LEG | 1080 | -0.00096 | [-0.00293, 0.00104] | [-0.00283, 0.00085] | -0.00305 | 0.6120 | 1.0000 |
| PROB_NFL_F2_mlF_yes__spU_no | F2 | pEMP | B1_MARKET_CLOSE | 1080 | 0.00197 | [-0.00331, 0.00763] | [-0.00415, 0.00801] | 0.00292 | 1.0000 | 1.0000 |
| PROB_LEG_NFL_F2_mlF_yes__spU_no | F2 | pEMP | B1_MARKET_LEG | 1080 | 0.00129 | [-0.00372, 0.00616] | [-0.00391, 0.00601] | 0.00208 | 1.0000 | 1.0000 |
| PROB_NFL_F2_mlF_yes__spU_no | F2 | pSK | B1_MARKET_CLOSE | 1080 | 0.00017 | [-0.00317, 0.00357] | [-0.00294, 0.00338] | -0.00221 | 1.0000 | 1.0000 |
| PROB_LEG_NFL_F2_mlF_yes__spU_no | F2 | pSK | B1_MARKET_LEG | 1080 | -0.00051 | [-0.0026, 0.00163] | [-0.00253, 0.00154] | -0.00304 | 1.0000 | 1.0000 |
| PROB_NFL_F2_mlF_yes__spU_no | F2 | FEAT_mov_skew | B1_MARKET_CLOSE | 1080 | 0.00176 | [-0.00387, 0.00765] | [-0.00447, 0.00794] | 0.00273 | 1.0000 | 1.0000 |
| PROB_LEG_NFL_F2_mlF_yes__spU_no | F2 | FEAT_mov_skew | B1_MARKET_LEG | 1080 | 0.00108 | [-0.00339, 0.00599] | [-0.00368, 0.00563] | 0.00189 | 1.0000 | 1.0000 |
| PROB_NFL_F2_mlF_yes__spU_no | F2 | FEAT_pace_var | B1_MARKET_CLOSE | 1080 | 0.00147 | [-0.00399, 0.00732] | [-0.00416, 0.0078] | 0.00233 | 1.0000 | 1.0000 |
| PROB_LEG_NFL_F2_mlF_yes__spU_no | F2 | FEAT_pace_var | B1_MARKET_LEG | 1080 | 0.00079 | [-0.00359, 0.00523] | [-0.00383, 0.0056] | 0.00149 | 1.0000 | 1.0000 |
| PROB_NFL_F2_mlF_yes__spU_no | F2 | FEAT_blowout_rate | B1_MARKET_CLOSE | 1080 | 0.00042 | [-0.00478, 0.00579] | [-0.0053, 0.00634] | -0.00093 | 1.0000 | 1.0000 |
| PROB_LEG_NFL_F2_mlF_yes__spU_no | F2 | FEAT_blowout_rate | B1_MARKET_LEG | 1080 | -0.00026 | [-0.00468, 0.00425] | [-0.00512, 0.00416] | -0.00176 | 1.0000 | 1.0000 |
| PROB_NFL_F2_mlF_yes__spF_yes | F2 | pEMP | B1_MARKET_CLOSE | 1080 | 0.00074 | [-0.00099, 0.0025] | [-0.00064, 0.00219] | 0.00161 | 0.5680 | 1.0000 |
| PROB_LEG_NFL_F2_mlF_yes__spF_yes | F2 | pEMP | B1_MARKET_LEG | 1080 | 0.00154 | [-0.00072, 0.00363] | [-0.00076, 0.00373] | 0.00352 | 0.3240 | 1.0000 |
| PROB_NFL_F2_mlF_yes__spF_yes | F2 | pSK | B1_MARKET_CLOSE | 1080 | 0.00171 | [-0.00148, 0.0049] | [-0.00137, 0.00508] | 0.00456 | 0.5740 | 1.0000 |
| PROB_LEG_NFL_F2_mlF_yes__spF_yes | F2 | pSK | B1_MARKET_LEG | 1080 | 0.00251 | [-0.00068, 0.0057] | [-0.00034, 0.00551] | 0.00647 | 0.1820 | 0.8625 |
| PROB_NFL_F2_mlF_yes__spF_yes | F2 | FEAT_mov_skew | B1_MARKET_CLOSE | 1080 | 0.00123 | [-0.00059, 0.00307] | [-0.00035, 0.00294] | 0.00285 | 0.2580 | 1.0000 |
| PROB_LEG_NFL_F2_mlF_yes__spF_yes | F2 | FEAT_mov_skew | B1_MARKET_LEG | 1080 | 0.00203 | [1e-05, 0.00409] | [-0.00019, 0.00416] | 0.00475 | 0.0960 | 0.5436 |
| PROB_NFL_F2_mlF_yes__spF_yes | F2 | FEAT_pace_var | B1_MARKET_CLOSE | 1080 | 0.00082 | [-0.00053, 0.00211] | [-0.00036, 0.00204] | 0.00206 | 0.3460 | 1.0000 |
| PROB_LEG_NFL_F2_mlF_yes__spF_yes | F2 | FEAT_pace_var | B1_MARKET_LEG | 1080 | 0.00162 | [-0.00015, 0.00327] | [-0.00015, 0.00345] | 0.00397 | 0.1360 | 0.7144 |
| PROB_NFL_F2_mlF_yes__spF_yes | F2 | FEAT_blowout_rate | B1_MARKET_CLOSE | 1080 | 0.00055 | [-0.0008, 0.00182] | [-0.00075, 0.0019] | 0.00147 | 0.8520 | 1.0000 |
| PROB_LEG_NFL_F2_mlF_yes__spF_yes | F2 | FEAT_blowout_rate | B1_MARKET_LEG | 1080 | 0.00135 | [-0.00041, 0.00308] | [-0.00048, 0.00312] | 0.00338 | 0.2820 | 1.0000 |
| PROB_NFL_F2_mlU_yes__spU_yes | F2 | pEMP | B1_MARKET_CLOSE | 1080 | -0.00073 | [-0.00379, 0.00222] | [-0.00379, 0.00213] | -0.00357 | 1.0000 | 1.0000 |
| PROB_NFL_F2_mlU_yes__spU_yes | F2 | pSK | B1_MARKET_CLOSE | 1080 | -0.00073 | [-0.00445, 0.00298] | [-0.00414, 0.00284] | -0.00140 | 1.0000 | 1.0000 |
| PROB_NFL_F2_mlU_yes__spU_yes | F2 | FEAT_mov_skew | B1_MARKET_CLOSE | 1080 | -0.00128 | [-0.00334, 0.00085] | [-0.00311, 0.00077] | -0.00443 | 0.7480 | 1.0000 |
| PROB_NFL_F2_mlU_yes__spU_yes | F2 | FEAT_pace_var | B1_MARKET_CLOSE | 1080 | -0.00144 | [-0.00358, 0.00082] | [-0.00348, 0.00078] | -0.00427 | 0.8940 | 1.0000 |
| PROB_NFL_F2_mlU_yes__spU_yes | F2 | FEAT_blowout_rate | B1_MARKET_CLOSE | 1080 | -0.00162 | [-0.00377, 0.0006] | [-0.00359, 0.00049] | -0.00642 | 0.3980 | 1.0000 |
| PROB_NFL_F2_mlU_yes__tot_over | F2 | pEMP | B1_MARKET_CLOSE | 271 | 0.00040 | [-0.0018, 0.00275] | [-0.00213, 0.00287] | 0.00042 | 1.0000 | 1.0000 |
| PROB_NFL_F2_mlU_yes__tot_over | F2 | pSK | B1_MARKET_CLOSE | 271 | -0.00003 | [-0.00117, 0.00137] | [-0.00115, 0.00128] | -0.00181 | 1.0000 | 1.0000 |
| PROB_NFL_F2_mlU_yes__tot_over | F2 | FEAT_mov_skew | B1_MARKET_CLOSE | 271 | 0.00141 | [-0.00223, 0.00534] | [-0.00276, 0.00548] | 0.00417 | 1.0000 | 1.0000 |
| PROB_NFL_F2_mlU_yes__tot_over | F2 | FEAT_pace_var | B1_MARKET_CLOSE | 271 | 0.00216 | [-0.00174, 0.00656] | [-0.00214, 0.00657] | 0.00829 | 0.6040 | 1.0000 |
| PROB_NFL_F2_mlU_yes__tot_over | F2 | FEAT_blowout_rate | B1_MARKET_CLOSE | 271 | 0.00054 | [-0.00322, 0.00431] | [-0.00344, 0.00468] | 0.00097 | 1.0000 | 1.0000 |
| PROB_NFL_F2_mlF_yes__tot_under | F2 | pEMP | B1_MARKET_CLOSE | 271 | 0.00147 | [-0.00135, 0.00418] | [-0.0022, 0.00456] | 0.00315 | 0.6180 | 1.0000 |
| PROB_NFL_F2_mlF_yes__tot_under | F2 | pSK | B1_MARKET_CLOSE | 271 | 0.00123 | [-0.00083, 0.00323] | [-0.00104, 0.0032] | 0.00266 | 0.4540 | 1.0000 |
| PROB_NFL_F2_mlF_yes__tot_under | F2 | FEAT_mov_skew | B1_MARKET_CLOSE | 271 | 0.00085 | [-0.00207, 0.00382] | [-0.0026, 0.00502] | 0.00210 | 1.0000 | 1.0000 |
| PROB_NFL_F2_mlF_yes__tot_under | F2 | FEAT_pace_var | B1_MARKET_CLOSE | 271 | 0.00051 | [-0.00272, 0.00384] | [-0.00363, 0.00521] | 0.00166 | 1.0000 | 1.0000 |
| PROB_NFL_F2_mlF_yes__tot_under | F2 | FEAT_blowout_rate | B1_MARKET_CLOSE | 271 | 0.00046 | [-0.00257, 0.00361] | [-0.00362, 0.0052] | 0.00133 | 1.0000 | 1.0000 |
| PROB_F3_NCAAB_mlU_yes__spF_no | F3 | pEMP | KALSHI_MID | 1933 | 0.00499 | [0.00025, 0.00965] | [0.00052, 0.00843] | 0.01755 | 0.0620 | 0.4159 |
| PROB_F3DEP_NCAAB_mlU_yes__spF_no | F3 | pEMP | KALSHI_MID_DEP | 1933 | -0.01473 | [-0.01808, -0.01117] | [-0.01846, -0.01157] | -0.06463 | 0.0000 | 0.0000 |
| PROB_F3_NCAAB_mlU_yes__spF_no | F3 | pSK | KALSHI_MID | 1933 | 0.00642 | [0.00101, 0.01169] | [0.00156, 0.01013] | 0.02282 | 0.0300 | 0.2565 |
| PROB_F3DEP_NCAAB_mlU_yes__spF_no | F3 | pSK | KALSHI_MID_DEP | 1933 | -0.01330 | [-0.01638, -0.01004] | [-0.0168, -0.01029] | -0.05936 | 0.0000 | 0.0000 |
| PROB_F3_NCAAB_mlU_yes__spF_no | F3 | FEAT_mov_skew | KALSHI_MID | 1303 | 0.00317 | [-0.00218, 0.00801] | [-0.00412, 0.00723] | 0.01254 | 0.4320 | 1.0000 |
| PROB_F3DEP_NCAAB_mlU_yes__spF_no | F3 | FEAT_mov_skew | KALSHI_MID_DEP | 1303 | -0.01650 | [-0.02065, -0.01226] | [-0.0203, -0.01224] | -0.06961 | 0.0000 | 0.0000 |
| PROB_F3_NCAAB_mlU_yes__spF_no | F3 | FEAT_pace_var | KALSHI_MID | 1143 | 0.00318 | [-0.00261, 0.00837] | [-0.0033, 0.00715] | 0.01227 | 0.5100 | 1.0000 |
| PROB_F3DEP_NCAAB_mlU_yes__spF_no | F3 | FEAT_pace_var | KALSHI_MID_DEP | 1143 | -0.01586 | [-0.02042, -0.01088] | [-0.0205, -0.01115] | -0.06641 | 0.0000 | 0.0000 |
| PROB_F3_NCAAB_mlU_yes__spF_no | F3 | FEAT_blowout_rate | KALSHI_MID | 1303 | 0.00327 | [-0.00207, 0.00811] | [-0.00397, 0.00726] | 0.01287 | 0.4040 | 1.0000 |
| PROB_F3DEP_NCAAB_mlU_yes__spF_no | F3 | FEAT_blowout_rate | KALSHI_MID_DEP | 1303 | -0.01640 | [-0.02057, -0.01215] | [-0.02022, -0.0121] | -0.06928 | 0.0000 | 0.0000 |
| PROB_F3_NCAAB_mlF_yes__spU_no | F3 | pEMP | KALSHI_MID | 907 | 0.00584 | [-0.00214, 0.01403] | [-0.00283, 0.01221] | 0.01460 | 0.2980 | 1.0000 |
| PROB_F3DEP_NCAAB_mlF_yes__spU_no | F3 | pEMP | KALSHI_MID_DEP | 907 | -0.00421 | [-0.00682, -0.00155] | [-0.0074, -0.0016] | -0.01424 | 0.0040 | 0.0581 |
| PROB_F3_NCAAB_mlF_yes__spU_no | F3 | pSK | KALSHI_MID | 907 | 0.00664 | [-0.00265, 0.01609] | [-0.00236, 0.01319] | 0.01714 | 0.2320 | 1.0000 |
| PROB_F3DEP_NCAAB_mlF_yes__spU_no | F3 | pSK | KALSHI_MID_DEP | 907 | -0.00341 | [-0.00607, -0.00085] | [-0.00669, -0.00043] | -0.01171 | 0.0180 | 0.1784 |
| PROB_F3_NCAAB_mlF_yes__spU_no | F3 | FEAT_mov_skew | KALSHI_MID | 634 | 0.00071 | [-0.00802, 0.00885] | [-0.01227, 0.00763] | 0.00190 | 1.0000 | 1.0000 |
| PROB_F3DEP_NCAAB_mlF_yes__spU_no | F3 | FEAT_mov_skew | KALSHI_MID_DEP | 634 | -0.00553 | [-0.00917, -0.0015] | [-0.00957, -0.00024] | -0.01738 | 0.0160 | 0.1661 |
| PROB_F3_NCAAB_mlF_yes__spU_no | F3 | FEAT_pace_var | KALSHI_MID | 563 | 0.00146 | [-0.00777, 0.01001] | [-0.00957, 0.00776] | 0.00338 | 1.0000 | 1.0000 |
| PROB_F3DEP_NCAAB_mlF_yes__spU_no | F3 | FEAT_pace_var | KALSHI_MID_DEP | 563 | -0.00482 | [-0.00874, -0.00071] | [-0.00897, 0.00024] | -0.01477 | 0.0380 | 0.2959 |
| PROB_F3_NCAAB_mlF_yes__spU_no | F3 | FEAT_blowout_rate | KALSHI_MID | 634 | 0.00075 | [-0.0081, 0.00909] | [-0.01261, 0.00788] | 0.00202 | 1.0000 | 1.0000 |
| PROB_F3DEP_NCAAB_mlF_yes__spU_no | F3 | FEAT_blowout_rate | KALSHI_MID_DEP | 634 | -0.00550 | [-0.00919, -0.00162] | [-0.00949, -0.00036] | -0.01727 | 0.0240 | 0.2275 |
| PROB_F3_NCAAB_mlF_yes__spF_yes | F3 | pEMP | KALSHI_MID | 1933 | 0.00541 | [0.00025, 0.01069] | [0.0004, 0.01033] | 0.01958 | 0.0660 | 0.4295 |
| PROB_F3DEP_NCAAB_mlF_yes__spF_yes | F3 | pEMP | KALSHI_MID_DEP | 1933 | -0.00205 | [-0.006, 0.00226] | [-0.00574, 0.00092] | -0.00794 | 0.6240 | 1.0000 |
| PROB_F3_NCAAB_mlF_yes__spF_yes | F3 | pSK | KALSHI_MID | 1933 | 0.00490 | [5e-05, 0.00983] | [0.00011, 0.00965] | 0.01852 | 0.0860 | 0.4999 |
| PROB_F3DEP_NCAAB_mlF_yes__spF_yes | F3 | pSK | KALSHI_MID_DEP | 1933 | -0.00256 | [-0.00626, 0.00139] | [-0.00614, 0.00027] | -0.00899 | 0.4760 | 1.0000 |
| PROB_F3_NCAAB_mlF_yes__spF_yes | F3 | FEAT_mov_skew | KALSHI_MID | 1303 | 0.00830 | [0.00204, 0.01495] | [0.00365, 0.01312] | 0.02799 | 0.0020 | 0.0363 |
| PROB_F3DEP_NCAAB_mlF_yes__spF_yes | F3 | FEAT_mov_skew | KALSHI_MID_DEP | 1303 | -0.00037 | [-0.00538, 0.00482] | [-0.00333, 0.00261] | 0.00048 | 1.0000 | 1.0000 |
| PROB_F3_NCAAB_mlF_yes__spF_yes | F3 | FEAT_pace_var | KALSHI_MID | 1143 | 0.00735 | [0.00098, 0.01397] | [0.00151, 0.01529] | 0.02434 | 0.0120 | 0.1377 |
| PROB_F3DEP_NCAAB_mlF_yes__spF_yes | F3 | FEAT_pace_var | KALSHI_MID_DEP | 1143 | -0.00138 | [-0.00606, 0.00367] | [-0.0052, 0.00313] | -0.00317 | 1.0000 | 1.0000 |
| PROB_F3_NCAAB_mlF_yes__spF_yes | F3 | FEAT_blowout_rate | KALSHI_MID | 1303 | 0.00828 | [0.00197, 0.01492] | [0.00358, 0.01314] | 0.02801 | 0.0040 | 0.0581 |
| PROB_F3DEP_NCAAB_mlF_yes__spF_yes | F3 | FEAT_blowout_rate | KALSHI_MID_DEP | 1303 | -0.00040 | [-0.0054, 0.00477] | [-0.00334, 0.00259] | 0.00050 | 1.0000 | 1.0000 |
| PROB_F3_NCAAB_mlU_yes__spU_yes | F3 | pEMP | KALSHI_MID | 907 | 0.00141 | [-0.00118, 0.00393] | [-0.00051, 0.00282] | 0.00497 | 0.2980 | 1.0000 |
| PROB_F3DEP_NCAAB_mlU_yes__spU_yes | F3 | pEMP | KALSHI_MID_DEP | 907 | -0.00289 | [-0.00489, -0.00075] | [-0.00535, -0.00035] | -0.01437 | 0.0180 | 0.1784 |
| PROB_F3_NCAAB_mlU_yes__spU_yes | F3 | pSK | KALSHI_MID | 907 | 0.00144 | [-0.00102, 0.00389] | [-0.00016, 0.00277] | 0.00519 | 0.3280 | 1.0000 |
| PROB_F3DEP_NCAAB_mlU_yes__spU_yes | F3 | pSK | KALSHI_MID_DEP | 907 | -0.00286 | [-0.00478, -0.0009] | [-0.00492, -0.00061] | -0.01415 | 0.0140 | 0.1489 |
| PROB_F3_NCAAB_mlU_yes__spU_yes | F3 | FEAT_mov_skew | KALSHI_MID | 634 | 0.00029 | [-0.00248, 0.00301] | [-0.00254, 0.00217] | 0.00048 | 1.0000 | 1.0000 |
| PROB_F3DEP_NCAAB_mlU_yes__spU_yes | F3 | FEAT_mov_skew | KALSHI_MID_DEP | 634 | -0.00380 | [-0.00618, -0.00108] | [-0.00656, -0.0001] | -0.01861 | 0.0120 | 0.1377 |
| PROB_F3_NCAAB_mlU_yes__spU_yes | F3 | FEAT_pace_var | KALSHI_MID | 563 | 0.00013 | [-0.00315, 0.00309] | [-0.00274, 0.00226] | -0.00057 | 1.0000 | 1.0000 |
| PROB_F3DEP_NCAAB_mlU_yes__spU_yes | F3 | FEAT_pace_var | KALSHI_MID_DEP | 563 | -0.00347 | [-0.00599, -0.00063] | [-0.00655, 0.00046] | -0.01668 | 0.0360 | 0.2907 |
| PROB_F3_NCAAB_mlU_yes__spU_yes | F3 | FEAT_blowout_rate | KALSHI_MID | 634 | 0.00029 | [-0.00249, 0.00301] | [-0.00266, 0.00226] | 0.00062 | 1.0000 | 1.0000 |
| PROB_F3DEP_NCAAB_mlU_yes__spU_yes | F3 | FEAT_blowout_rate | KALSHI_MID_DEP | 634 | -0.00379 | [-0.00618, -0.00104] | [-0.00658, -9e-05] | -0.01847 | 0.0120 | 0.1377 |
| PROB_F3_NCAAB_mlU_yes__tot_over | F3 | pEMP | KALSHI_MID | 3220 | -0.00385 | [-0.00528, -0.00217] | [-0.00538, -0.00226] | -0.02187 | 0.0000 | 0.0000 |
| PROB_F3DEP_NCAAB_mlU_yes__tot_over | F3 | pEMP | KALSHI_MID_DEP | 3220 | -0.00385 | [-0.00528, -0.00217] | [-0.00538, -0.00226] | -0.02187 | 0.0000 | 0.0000 |
| PROB_F3_NCAAB_mlU_yes__tot_over | F3 | pSK | KALSHI_MID | 3220 | -0.00361 | [-0.00489, -0.00216] | [-0.0051, -0.00215] | -0.02037 | 0.0000 | 0.0000 |
| PROB_F3DEP_NCAAB_mlU_yes__tot_over | F3 | pSK | KALSHI_MID_DEP | 3220 | -0.00361 | [-0.00489, -0.00216] | [-0.0051, -0.00215] | -0.02037 | 0.0000 | 0.0000 |
| PROB_F3_NCAAB_mlU_yes__tot_over | F3 | FEAT_mov_skew | KALSHI_MID | 2233 | -0.00516 | [-0.00685, -0.00333] | [-0.00696, -0.00243] | -0.02603 | 0.0000 | 0.0000 |
| PROB_F3DEP_NCAAB_mlU_yes__tot_over | F3 | FEAT_mov_skew | KALSHI_MID_DEP | 2233 | -0.00516 | [-0.00685, -0.00333] | [-0.00696, -0.00243] | -0.02603 | 0.0000 | 0.0000 |
| PROB_F3_NCAAB_mlU_yes__tot_over | F3 | FEAT_pace_var | KALSHI_MID | 1978 | -0.00485 | [-0.0068, -0.00289] | [-0.00674, -0.00254] | -0.02398 | 0.0000 | 0.0000 |
| PROB_F3DEP_NCAAB_mlU_yes__tot_over | F3 | FEAT_pace_var | KALSHI_MID_DEP | 1978 | -0.00485 | [-0.0068, -0.00289] | [-0.00674, -0.00254] | -0.02398 | 0.0000 | 0.0000 |
| PROB_F3_NCAAB_mlU_yes__tot_over | F3 | FEAT_blowout_rate | KALSHI_MID | 2233 | -0.00512 | [-0.00683, -0.00328] | [-0.00695, -0.0024] | -0.02584 | 0.0000 | 0.0000 |
| PROB_F3DEP_NCAAB_mlU_yes__tot_over | F3 | FEAT_blowout_rate | KALSHI_MID_DEP | 2233 | -0.00512 | [-0.00683, -0.00328] | [-0.00695, -0.0024] | -0.02584 | 0.0000 | 0.0000 |
| PROB_F3_NCAAB_mlF_yes__tot_under | F3 | pEMP | KALSHI_MID | 3220 | -0.00311 | [-0.00533, -0.00086] | [-0.00577, -0.00048] | -0.01894 | 0.0080 | 0.1026 |
| PROB_F3DEP_NCAAB_mlF_yes__tot_under | F3 | pEMP | KALSHI_MID_DEP | 3220 | -0.00311 | [-0.00533, -0.00086] | [-0.00577, -0.00048] | -0.01894 | 0.0080 | 0.1026 |
| PROB_F3_NCAAB_mlF_yes__tot_under | F3 | pSK | KALSHI_MID | 3220 | -0.00293 | [-0.00515, -0.0008] | [-0.0055, -0.00046] | -0.01881 | 0.0140 | 0.1489 |
| PROB_F3DEP_NCAAB_mlF_yes__tot_under | F3 | pSK | KALSHI_MID_DEP | 3220 | -0.00293 | [-0.00515, -0.0008] | [-0.0055, -0.00046] | -0.01881 | 0.0140 | 0.1489 |
| PROB_F3_NCAAB_mlF_yes__tot_under | F3 | FEAT_mov_skew | KALSHI_MID | 2233 | -0.00528 | [-0.00785, -0.00262] | [-0.00846, -0.00222] | -0.02990 | 0.0000 | 0.0000 |
| PROB_F3DEP_NCAAB_mlF_yes__tot_under | F3 | FEAT_mov_skew | KALSHI_MID_DEP | 2233 | -0.00528 | [-0.00785, -0.00262] | [-0.00846, -0.00222] | -0.02990 | 0.0000 | 0.0000 |
| PROB_F3_NCAAB_mlF_yes__tot_under | F3 | FEAT_pace_var | KALSHI_MID | 1978 | -0.00480 | [-0.00762, -0.00193] | [-0.00831, -0.0015] | -0.03014 | 0.0040 | 0.0581 |
| PROB_F3DEP_NCAAB_mlF_yes__tot_under | F3 | FEAT_pace_var | KALSHI_MID_DEP | 1978 | -0.00480 | [-0.00762, -0.00193] | [-0.00831, -0.0015] | -0.03014 | 0.0040 | 0.0581 |
| PROB_F3_NCAAB_mlF_yes__tot_under | F3 | FEAT_blowout_rate | KALSHI_MID | 2233 | -0.00534 | [-0.00794, -0.00267] | [-0.00855, -0.00233] | -0.03037 | 0.0000 | 0.0000 |
| PROB_F3DEP_NCAAB_mlF_yes__tot_under | F3 | FEAT_blowout_rate | KALSHI_MID_DEP | 2233 | -0.00534 | [-0.00794, -0.00267] | [-0.00855, -0.00233] | -0.03037 | 0.0000 | 0.0000 |
| PROB_F3_NBA_mlU_yes__spF_no | F3 | pEMP | KALSHI_MID | 2495 | 0.00005 | [-0.0032, 0.00298] | [-0.00274, 0.00308] | 0.00054 | 1.0000 | 1.0000 |
| PROB_F3DEP_NBA_mlU_yes__spF_no | F3 | pEMP | KALSHI_MID_DEP | 2495 | -0.00022 | [-0.00231, 0.00204] | [-0.0027, 0.00183] | -0.00079 | 1.0000 | 1.0000 |
| PROB_F3_NBA_mlU_yes__spF_no | F3 | pSK | KALSHI_MID | 2495 | -0.00038 | [-0.00612, 0.00485] | [-0.0052, 0.00504] | -0.00017 | 1.0000 | 1.0000 |
| PROB_F3DEP_NBA_mlU_yes__spF_no | F3 | pSK | KALSHI_MID_DEP | 2495 | -0.00065 | [-0.00249, 0.00113] | [-0.00155, 0.00035] | -0.00150 | 0.3520 | 1.0000 |
| PROB_F3_NBA_mlU_yes__spF_no | F3 | FEAT_mov_skew | KALSHI_MID | 2495 | -0.00036 | [-0.00336, 0.00249] | [-0.00301, 0.00247] | -0.00029 | 1.0000 | 1.0000 |
| PROB_F3DEP_NBA_mlU_yes__spF_no | F3 | FEAT_mov_skew | KALSHI_MID_DEP | 2495 | -0.00063 | [-0.00308, 0.00206] | [-0.00309, 0.00159] | -0.00162 | 1.0000 | 1.0000 |
| PROB_F3_NBA_mlU_yes__spF_no | F3 | FEAT_pace_var | KALSHI_MID | 2495 | -0.00018 | [-0.00323, 0.00276] | [-0.00305, 0.00293] | 0.00003 | 1.0000 | 1.0000 |
| PROB_F3DEP_NBA_mlU_yes__spF_no | F3 | FEAT_pace_var | KALSHI_MID_DEP | 2495 | -0.00045 | [-0.00277, 0.00215] | [-0.00268, 0.0016] | -0.00130 | 1.0000 | 1.0000 |
| PROB_F3_NBA_mlU_yes__spF_no | F3 | FEAT_blowout_rate | KALSHI_MID | 2495 | -0.00038 | [-0.00345, 0.00261] | [-0.00291, 0.00266] | -0.00054 | 1.0000 | 1.0000 |
| PROB_F3DEP_NBA_mlU_yes__spF_no | F3 | FEAT_blowout_rate | KALSHI_MID_DEP | 2495 | -0.00065 | [-0.00286, 0.00188] | [-0.00294, 0.00159] | -0.00187 | 1.0000 | 1.0000 |
| PROB_F3_NBA_mlF_yes__spU_no | F3 | pEMP | KALSHI_MID | 1498 | -0.00009 | [-0.0027, 0.00228] | [-0.00254, 0.00256] | 0.00003 | 1.0000 | 1.0000 |
| PROB_F3DEP_NBA_mlF_yes__spU_no | F3 | pEMP | KALSHI_MID_DEP | 1498 | -0.00014 | [-0.00193, 0.0017] | [-0.00218, 0.00127] | -0.00048 | 1.0000 | 1.0000 |
| PROB_F3_NBA_mlF_yes__spU_no | F3 | pSK | KALSHI_MID | 1498 | -0.00071 | [-0.00597, 0.00418] | [-0.00501, 0.00424] | -0.00105 | 1.0000 | 1.0000 |
| PROB_F3DEP_NBA_mlF_yes__spU_no | F3 | pSK | KALSHI_MID_DEP | 1498 | -0.00077 | [-0.00302, 0.00143] | [-0.00214, 0.00063] | -0.00155 | 0.5540 | 1.0000 |
| PROB_F3_NBA_mlF_yes__spU_no | F3 | FEAT_mov_skew | KALSHI_MID | 1498 | 0.00052 | [-0.00108, 0.00204] | [-0.00081, 0.00183] | 0.00130 | 0.8360 | 1.0000 |
| PROB_F3DEP_NBA_mlF_yes__spU_no | F3 | FEAT_mov_skew | KALSHI_MID_DEP | 1498 | 0.00047 | [-0.00224, 0.00342] | [-0.00259, 0.00318] | 0.00079 | 1.0000 | 1.0000 |
| PROB_F3_NBA_mlF_yes__spU_no | F3 | FEAT_pace_var | KALSHI_MID | 1498 | 0.00012 | [-0.00137, 0.00155] | [-0.00129, 0.00149] | 0.00044 | 1.0000 | 1.0000 |
| PROB_F3DEP_NBA_mlF_yes__spU_no | F3 | FEAT_pace_var | KALSHI_MID_DEP | 1498 | 0.00006 | [-0.00257, 0.0029] | [-0.00278, 0.00258] | -0.00006 | 1.0000 | 1.0000 |
| PROB_F3_NBA_mlF_yes__spU_no | F3 | FEAT_blowout_rate | KALSHI_MID | 1498 | -0.00098 | [-0.0033, 0.00108] | [-0.00331, 0.0014] | -0.00229 | 0.7520 | 1.0000 |
| PROB_F3DEP_NBA_mlF_yes__spU_no | F3 | FEAT_blowout_rate | KALSHI_MID_DEP | 1498 | -0.00103 | [-0.00379, 0.00197] | [-0.00403, 0.00116] | -0.00279 | 0.7240 | 1.0000 |
| PROB_F3_NBA_mlF_yes__spF_yes | F3 | pEMP | KALSHI_MID | 2495 | -0.00148 | [-0.00401, 0.00105] | [-0.00321, 0.00053] | -0.00276 | 0.4320 | 1.0000 |
| PROB_F3DEP_NBA_mlF_yes__spF_yes | F3 | pEMP | KALSHI_MID_DEP | 2495 | -0.00102 | [-0.00246, 0.00048] | [-0.00236, 0.00018] | -0.00225 | 0.4560 | 1.0000 |
| PROB_F3_NBA_mlF_yes__spF_yes | F3 | pSK | KALSHI_MID | 2495 | -0.00094 | [-0.00279, 0.00085] | [-0.00206, 0.00059] | -0.00195 | 0.4440 | 1.0000 |
| PROB_F3DEP_NBA_mlF_yes__spF_yes | F3 | pSK | KALSHI_MID_DEP | 2495 | -0.00048 | [-0.00101, 7e-05] | [-0.00095, 4e-05] | -0.00144 | 0.4160 | 1.0000 |
| PROB_F3_NBA_mlF_yes__spF_yes | F3 | FEAT_mov_skew | KALSHI_MID | 2495 | -0.00062 | [-0.00233, 0.00107] | [-0.00164, 0.00065] | 0.00055 | 1.0000 | 1.0000 |
| PROB_F3DEP_NBA_mlF_yes__spF_yes | F3 | FEAT_mov_skew | KALSHI_MID_DEP | 2495 | -0.00016 | [-0.00109, 0.00083] | [-0.00098, 0.00057] | 0.00106 | 1.0000 | 1.0000 |
| PROB_F3_NBA_mlF_yes__spF_yes | F3 | FEAT_pace_var | KALSHI_MID | 2495 | -0.00068 | [-0.00234, 0.00096] | [-0.00172, 0.00053] | 0.00027 | 1.0000 | 1.0000 |
| PROB_F3DEP_NBA_mlF_yes__spF_yes | F3 | FEAT_pace_var | KALSHI_MID_DEP | 2495 | -0.00022 | [-0.00111, 0.0007] | [-0.00101, 0.00052] | 0.00078 | 1.0000 | 1.0000 |
| PROB_F3_NBA_mlF_yes__spF_yes | F3 | FEAT_blowout_rate | KALSHI_MID | 2495 | -0.00090 | [-0.00272, 0.00091] | [-0.00217, 0.00062] | 0.00049 | 1.0000 | 1.0000 |
| PROB_F3DEP_NBA_mlF_yes__spF_yes | F3 | FEAT_blowout_rate | KALSHI_MID_DEP | 2495 | -0.00043 | [-0.00135, 0.00055] | [-0.00126, 0.00026] | 0.00101 | 1.0000 | 1.0000 |
| PROB_F3_NBA_mlU_yes__spU_yes | F3 | pEMP | KALSHI_MID | 1498 | 0.00095 | [-7e-05, 0.00193] | [9e-05, 0.00199] | 0.00088 | 1.0000 | 1.0000 |
| PROB_F3DEP_NBA_mlU_yes__spU_yes | F3 | pEMP | KALSHI_MID_DEP | 1498 | 0.00048 | [-0.00035, 0.0013] | [-0.0004, 0.00115] | 0.00052 | 1.0000 | 1.0000 |
| PROB_F3_NBA_mlU_yes__spU_yes | F3 | pSK | KALSHI_MID | 1498 | 0.00057 | [-0.00035, 0.0014] | [-0.00037, 0.00166] | -0.00002 | 1.0000 | 1.0000 |
| PROB_F3DEP_NBA_mlU_yes__spU_yes | F3 | pSK | KALSHI_MID_DEP | 1498 | 0.00010 | [-0.00069, 0.00085] | [-0.00075, 0.00068] | -0.00038 | 1.0000 | 1.0000 |
| PROB_F3_NBA_mlU_yes__spU_yes | F3 | FEAT_mov_skew | KALSHI_MID | 1498 | 0.00091 | [-2e-05, 0.00184] | [0.00016, 0.0017] | 0.00227 | 0.2920 | 1.0000 |
| PROB_F3DEP_NBA_mlU_yes__spU_yes | F3 | FEAT_mov_skew | KALSHI_MID_DEP | 1498 | 0.00044 | [-0.00083, 0.00178] | [-0.00087, 0.00151] | 0.00191 | 1.0000 | 1.0000 |
| PROB_F3_NBA_mlU_yes__spU_yes | F3 | FEAT_pace_var | KALSHI_MID | 1498 | 0.00093 | [0.0, 0.00183] | [0.00017, 0.00179] | 0.00209 | 0.3320 | 1.0000 |
| PROB_F3DEP_NBA_mlU_yes__spU_yes | F3 | FEAT_pace_var | KALSHI_MID_DEP | 1498 | 0.00045 | [-0.00079, 0.00179] | [-0.00084, 0.00156] | 0.00173 | 1.0000 | 1.0000 |
| PROB_F3_NBA_mlU_yes__spU_yes | F3 | FEAT_blowout_rate | KALSHI_MID | 1498 | 0.00046 | [-0.00051, 0.0014] | [-0.00031, 0.00139] | -0.00053 | 1.0000 | 1.0000 |
| PROB_F3DEP_NBA_mlU_yes__spU_yes | F3 | FEAT_blowout_rate | KALSHI_MID_DEP | 1498 | -0.00001 | [-0.00112, 0.00112] | [-0.00105, 0.00076] | -0.00089 | 1.0000 | 1.0000 |
| PROB_F3_NBA_mlU_yes__tot_over | F3 | pEMP | KALSHI_MID | 3509 | -0.00004 | [-0.00074, 0.00075] | [-0.0008, 0.00055] | -0.00078 | 1.0000 | 1.0000 |
| PROB_F3DEP_NBA_mlU_yes__tot_over | F3 | pEMP | KALSHI_MID_DEP | 3509 | -0.00004 | [-0.00074, 0.00075] | [-0.0008, 0.00055] | -0.00078 | 1.0000 | 1.0000 |
| PROB_F3_NBA_mlU_yes__tot_over | F3 | pSK | KALSHI_MID | 3509 | -0.00035 | [-0.00109, 0.00037] | [-0.00082, 0.00022] | -0.00129 | 0.4080 | 1.0000 |
| PROB_F3DEP_NBA_mlU_yes__tot_over | F3 | pSK | KALSHI_MID_DEP | 3509 | -0.00035 | [-0.00109, 0.00037] | [-0.00082, 0.00022] | -0.00129 | 0.4080 | 1.0000 |
| PROB_F3_NBA_mlU_yes__tot_over | F3 | FEAT_mov_skew | KALSHI_MID | 3509 | 0.00058 | [-0.00066, 0.00201] | [-0.00083, 0.00173] | 0.00122 | 1.0000 | 1.0000 |
| PROB_F3DEP_NBA_mlU_yes__tot_over | F3 | FEAT_mov_skew | KALSHI_MID_DEP | 3509 | 0.00058 | [-0.00066, 0.00201] | [-0.00083, 0.00173] | 0.00122 | 1.0000 | 1.0000 |
| PROB_F3_NBA_mlU_yes__tot_over | F3 | FEAT_pace_var | KALSHI_MID | 3509 | 0.00065 | [-0.00056, 0.00208] | [-0.00068, 0.00178] | 0.00146 | 1.0000 | 1.0000 |
| PROB_F3DEP_NBA_mlU_yes__tot_over | F3 | FEAT_pace_var | KALSHI_MID_DEP | 3509 | 0.00065 | [-0.00056, 0.00208] | [-0.00068, 0.00178] | 0.00146 | 1.0000 | 1.0000 |
| PROB_F3_NBA_mlU_yes__tot_over | F3 | FEAT_blowout_rate | KALSHI_MID | 3509 | 0.00017 | [-0.00098, 0.00144] | [-0.00109, 0.00117] | -0.00045 | 1.0000 | 1.0000 |
| PROB_F3DEP_NBA_mlU_yes__tot_over | F3 | FEAT_blowout_rate | KALSHI_MID_DEP | 3509 | 0.00017 | [-0.00098, 0.00144] | [-0.00109, 0.00117] | -0.00045 | 1.0000 | 1.0000 |
| PROB_F3_NBA_mlF_yes__tot_under | F3 | pEMP | KALSHI_MID | 3509 | -0.00046 | [-0.00102, 0.00012] | [-0.00121, 0.00015] | -0.00111 | 0.2640 | 1.0000 |
| PROB_F3DEP_NBA_mlF_yes__tot_under | F3 | pEMP | KALSHI_MID_DEP | 3509 | -0.00046 | [-0.00102, 0.00012] | [-0.00121, 0.00015] | -0.00111 | 0.2640 | 1.0000 |
| PROB_F3_NBA_mlF_yes__tot_under | F3 | pSK | KALSHI_MID | 3509 | -0.00033 | [-0.00127, 0.00058] | [-0.00098, 0.00039] | -0.00056 | 1.0000 | 1.0000 |
| PROB_F3DEP_NBA_mlF_yes__tot_under | F3 | pSK | KALSHI_MID_DEP | 3509 | -0.00033 | [-0.00127, 0.00058] | [-0.00098, 0.00039] | -0.00056 | 1.0000 | 1.0000 |
| PROB_F3_NBA_mlF_yes__tot_under | F3 | FEAT_mov_skew | KALSHI_MID | 3509 | -0.00021 | [-0.00109, 0.00071] | [-0.00102, 0.00066] | -0.00058 | 1.0000 | 1.0000 |
| PROB_F3DEP_NBA_mlF_yes__tot_under | F3 | FEAT_mov_skew | KALSHI_MID_DEP | 3509 | -0.00021 | [-0.00109, 0.00071] | [-0.00102, 0.00066] | -0.00058 | 1.0000 | 1.0000 |
| PROB_F3_NBA_mlF_yes__tot_under | F3 | FEAT_pace_var | KALSHI_MID | 3509 | -0.00025 | [-0.00117, 0.00067] | [-0.00103, 0.00051] | -0.00054 | 1.0000 | 1.0000 |
| PROB_F3DEP_NBA_mlF_yes__tot_under | F3 | FEAT_pace_var | KALSHI_MID_DEP | 3509 | -0.00025 | [-0.00117, 0.00067] | [-0.00103, 0.00051] | -0.00054 | 1.0000 | 1.0000 |
| PROB_F3_NBA_mlF_yes__tot_under | F3 | FEAT_blowout_rate | KALSHI_MID | 3509 | -0.00055 | [-0.00141, 0.00032] | [-0.00124, 0.00011] | -0.00127 | 0.6780 | 1.0000 |
| PROB_F3DEP_NBA_mlF_yes__tot_under | F3 | FEAT_blowout_rate | KALSHI_MID_DEP | 3509 | -0.00055 | [-0.00141, 0.00032] | [-0.00124, 0.00011] | -0.00127 | 0.6780 | 1.0000 |
| PROB_F3_NFL_mlU_yes__spF_no | F3 | pEMP | KALSHI_MID | 659 | -0.00017 | [-0.00396, 0.00424] | [-0.00629, 0.00434] | -0.00000 | 1.0000 | 1.0000 |
| PROB_F3DEP_NFL_mlU_yes__spF_no | F3 | pEMP | KALSHI_MID_DEP | 659 | -0.00537 | [-0.01526, 0.00644] | [-0.02174, 0.00771] | -0.01264 | 0.8660 | 1.0000 |
| PROB_F3_NFL_mlU_yes__spF_no | F3 | pSK | KALSHI_MID | 659 | 0.00286 | [-0.0024, 0.00757] | [-0.00284, 0.01261] | 0.00590 | 0.6200 | 1.0000 |
| PROB_F3DEP_NFL_mlU_yes__spF_no | F3 | pSK | KALSHI_MID_DEP | 659 | -0.00234 | [-0.0094, 0.0065] | [-0.0103, 0.00704] | -0.00674 | 1.0000 | 1.0000 |
| PROB_F3_NFL_mlU_yes__spF_no | F3 | FEAT_mov_skew | KALSHI_MID | 517 | 0.00002 | [-0.00495, 0.0049] | [-0.00281, 0.0087] | 0.00030 | 1.0000 | 1.0000 |
| PROB_F3DEP_NFL_mlU_yes__spF_no | F3 | FEAT_mov_skew | KALSHI_MID_DEP | 517 | -0.00176 | [-0.00912, 0.00782] | [-0.00951, 0.00937] | -0.00464 | 1.0000 | 1.0000 |
| PROB_F3_NFL_mlU_yes__spF_no | F3 | FEAT_pace_var | KALSHI_MID | 517 | -0.00100 | [-0.00607, 0.00393] | [-0.00393, 0.00723] | -0.00282 | 1.0000 | 1.0000 |
| PROB_F3DEP_NFL_mlU_yes__spF_no | F3 | FEAT_pace_var | KALSHI_MID_DEP | 517 | -0.00278 | [-0.01091, 0.00779] | [-0.01242, 0.00952] | -0.00776 | 1.0000 | 1.0000 |
| PROB_F3_NFL_mlU_yes__spF_no | F3 | FEAT_blowout_rate | KALSHI_MID | 517 | -0.00120 | [-0.00649, 0.00405] | [-0.0049, 0.0078] | -0.00411 | 1.0000 | 1.0000 |
| PROB_F3DEP_NFL_mlU_yes__spF_no | F3 | FEAT_blowout_rate | KALSHI_MID_DEP | 517 | -0.00298 | [-0.00965, 0.00529] | [-0.00934, 0.00518] | -0.00905 | 0.7580 | 1.0000 |
| PROB_F3_NFL_mlF_yes__spU_no | F3 | pEMP | KALSHI_MID | 490 | 0.00683 | [0.00248, 0.01171] | [0.00083, 0.01502] | 0.01593 | 0.0040 | 0.0581 |
| PROB_F3DEP_NFL_mlF_yes__spU_no | F3 | pEMP | KALSHI_MID_DEP | 490 | 0.01242 | [0.00153, 0.02496] | [-0.00459, 0.03439] | 0.02898 | 0.0980 | 0.5478 |
| PROB_F3_NFL_mlF_yes__spU_no | F3 | pSK | KALSHI_MID | 490 | -0.00501 | [-0.01086, 0.00098] | [-0.01288, 0.00627] | -0.01025 | 0.2080 | 0.9546 |
| PROB_F3DEP_NFL_mlF_yes__spU_no | F3 | pSK | KALSHI_MID_DEP | 490 | 0.00058 | [-0.00676, 0.00901] | [-0.0067, 0.01533] | 0.00280 | 1.0000 | 1.0000 |
| PROB_F3_NFL_mlF_yes__spU_no | F3 | FEAT_mov_skew | KALSHI_MID | 379 | 0.00146 | [-0.0035, 0.00652] | [-0.00137, 0.00568] | 0.00340 | 0.6060 | 1.0000 |
| PROB_F3DEP_NFL_mlF_yes__spU_no | F3 | FEAT_mov_skew | KALSHI_MID_DEP | 379 | -0.00091 | [-0.01082, 0.01089] | [-0.01302, 0.00897] | -0.00285 | 1.0000 | 1.0000 |
| PROB_F3_NFL_mlF_yes__spU_no | F3 | FEAT_pace_var | KALSHI_MID | 379 | -0.00209 | [-0.0067, 0.00268] | [-0.00946, 0.00176] | -0.00626 | 0.5760 | 1.0000 |
| PROB_F3DEP_NFL_mlF_yes__spU_no | F3 | FEAT_pace_var | KALSHI_MID_DEP | 379 | -0.00446 | [-0.01624, 0.00877] | [-0.02346, 0.00741] | -0.01251 | 0.8360 | 1.0000 |
| PROB_F3_NFL_mlF_yes__spU_no | F3 | FEAT_blowout_rate | KALSHI_MID | 379 | -0.00209 | [-0.00725, 0.00266] | [-0.00472, 0.00106] | -0.00742 | 0.2860 | 1.0000 |
| PROB_F3DEP_NFL_mlF_yes__spU_no | F3 | FEAT_blowout_rate | KALSHI_MID_DEP | 379 | -0.00446 | [-0.01459, 0.00606] | [-0.01491, 0.00329] | -0.01367 | 0.4680 | 1.0000 |
| PROB_F3_NFL_mlF_yes__spF_yes | F3 | pEMP | KALSHI_MID | 659 | 0.00293 | [0.00084, 0.00499] | [0.00035, 0.00611] | 0.00819 | 0.0040 | 0.0581 |
| PROB_F3DEP_NFL_mlF_yes__spF_yes | F3 | pEMP | KALSHI_MID_DEP | 659 | 0.00494 | [0.0008, 0.00905] | [0.0006, 0.01156] | 0.01433 | 0.0400 | 0.3060 |
| PROB_F3_NFL_mlF_yes__spF_yes | F3 | pSK | KALSHI_MID | 659 | -0.00492 | [-0.00893, -0.00018] | [-0.0109, 0.00077] | -0.01500 | 0.1840 | 0.8626 |
| PROB_F3DEP_NFL_mlF_yes__spF_yes | F3 | pSK | KALSHI_MID_DEP | 659 | -0.00291 | [-0.0068, 0.0013] | [-0.00754, 0.00212] | -0.00886 | 0.4580 | 1.0000 |
| PROB_F3_NFL_mlF_yes__spF_yes | F3 | FEAT_mov_skew | KALSHI_MID | 517 | -0.00149 | [-0.00508, 0.00203] | [-0.00521, 0.00292] | -0.00513 | 0.8340 | 1.0000 |
| PROB_F3DEP_NFL_mlF_yes__spF_yes | F3 | FEAT_mov_skew | KALSHI_MID_DEP | 517 | -0.00151 | [-0.00523, 0.00239] | [-0.0055, 0.00186] | -0.00376 | 0.8760 | 1.0000 |
| PROB_F3_NFL_mlF_yes__spF_yes | F3 | FEAT_pace_var | KALSHI_MID | 517 | -0.00166 | [-0.00531, 0.00225] | [-0.00639, 0.00336] | -0.00526 | 0.8560 | 1.0000 |
| PROB_F3DEP_NFL_mlF_yes__spF_yes | F3 | FEAT_pace_var | KALSHI_MID_DEP | 517 | -0.00168 | [-0.00618, 0.00309] | [-0.00747, 0.00271] | -0.00390 | 1.0000 | 1.0000 |
| PROB_F3_NFL_mlF_yes__spF_yes | F3 | FEAT_blowout_rate | KALSHI_MID | 517 | -0.00191 | [-0.00541, 0.00166] | [-0.00678, 0.00331] | -0.00691 | 0.5880 | 1.0000 |
| PROB_F3DEP_NFL_mlF_yes__spF_yes | F3 | FEAT_blowout_rate | KALSHI_MID_DEP | 517 | -0.00193 | [-0.00552, 0.00153] | [-0.00538, 0.00138] | -0.00554 | 0.5460 | 1.0000 |
| PROB_F3_NFL_mlU_yes__spU_yes | F3 | pEMP | KALSHI_MID | 490 | -0.00053 | [-0.00259, 0.00191] | [-0.00357, 0.00206] | -0.00091 | 1.0000 | 1.0000 |
| PROB_F3DEP_NFL_mlU_yes__spU_yes | F3 | pEMP | KALSHI_MID_DEP | 490 | -0.00315 | [-0.00731, 0.00191] | [-0.00873, 0.0006] | -0.01194 | 0.1800 | 0.8624 |
| PROB_F3_NFL_mlU_yes__spU_yes | F3 | pSK | KALSHI_MID | 490 | -0.00101 | [-0.00409, 0.00277] | [-0.00538, 0.00168] | -0.00197 | 1.0000 | 1.0000 |
| PROB_F3DEP_NFL_mlU_yes__spU_yes | F3 | pSK | KALSHI_MID_DEP | 490 | -0.00363 | [-0.00911, 0.00305] | [-0.01075, 0.00042] | -0.01300 | 0.3460 | 1.0000 |
| PROB_F3_NFL_mlU_yes__spU_yes | F3 | FEAT_mov_skew | KALSHI_MID | 379 | -0.00047 | [-0.00156, 0.00066] | [-0.0009, 0.00078] | -0.00163 | 0.7200 | 1.0000 |
| PROB_F3DEP_NFL_mlU_yes__spU_yes | F3 | FEAT_mov_skew | KALSHI_MID_DEP | 379 | -0.00232 | [-0.00543, 0.0016] | [-0.00543, -0.00086] | -0.01011 | 0.0120 | 0.1377 |
| PROB_F3_NFL_mlU_yes__spU_yes | F3 | FEAT_pace_var | KALSHI_MID | 379 | -0.00081 | [-0.00238, 0.00099] | [-0.00288, 5e-05] | -0.00283 | 0.2800 | 1.0000 |
| PROB_F3DEP_NFL_mlU_yes__spU_yes | F3 | FEAT_pace_var | KALSHI_MID_DEP | 379 | -0.00266 | [-0.00672, 0.00229] | [-0.00838, -0.00063] | -0.01131 | 0.0560 | 0.4069 |
| PROB_F3_NFL_mlU_yes__spU_yes | F3 | FEAT_blowout_rate | KALSHI_MID | 379 | -0.00118 | [-0.00368, 0.00139] | [-0.00183, 0.00027] | -0.00500 | 0.3240 | 1.0000 |
| PROB_F3DEP_NFL_mlU_yes__spU_yes | F3 | FEAT_blowout_rate | KALSHI_MID_DEP | 379 | -0.00303 | [-0.00625, 0.00097] | [-0.0058, -0.00196] | -0.01347 | 0.0000 | 0.0000 |
| PROB_F3_NFL_mlU_yes__tot_over | F3 | pEMP | KALSHI_MID | 855 | -0.00111 | [-0.00436, 0.00227] | [-0.0029, 0.0008] | -0.00658 | 0.3120 | 1.0000 |
| PROB_F3DEP_NFL_mlU_yes__tot_over | F3 | pEMP | KALSHI_MID_DEP | 855 | -0.00111 | [-0.00436, 0.00227] | [-0.0029, 0.0008] | -0.00658 | 0.3120 | 1.0000 |
| PROB_F3_NFL_mlU_yes__tot_over | F3 | pSK | KALSHI_MID | 855 | 0.00182 | [-0.0029, 0.00623] | [-0.00176, 0.00783] | 0.00029 | 1.0000 | 1.0000 |
| PROB_F3DEP_NFL_mlU_yes__tot_over | F3 | pSK | KALSHI_MID_DEP | 855 | 0.00182 | [-0.0029, 0.00623] | [-0.00176, 0.00783] | 0.00029 | 1.0000 | 1.0000 |
| PROB_F3_NFL_mlU_yes__tot_over | F3 | FEAT_mov_skew | KALSHI_MID | 665 | -0.00064 | [-0.00451, 0.00412] | [-0.00258, 0.00087] | -0.00580 | 0.6820 | 1.0000 |
| PROB_F3DEP_NFL_mlU_yes__tot_over | F3 | FEAT_mov_skew | KALSHI_MID_DEP | 665 | -0.00064 | [-0.00451, 0.00412] | [-0.00258, 0.00087] | -0.00580 | 0.6820 | 1.0000 |
| PROB_F3_NFL_mlU_yes__tot_over | F3 | FEAT_pace_var | KALSHI_MID | 665 | -0.00176 | [-0.00607, 0.00357] | [-0.0051, -0.00013] | -0.01097 | 0.0760 | 0.4667 |
| PROB_F3DEP_NFL_mlU_yes__tot_over | F3 | FEAT_pace_var | KALSHI_MID_DEP | 665 | -0.00176 | [-0.00607, 0.00357] | [-0.0051, -0.00013] | -0.01097 | 0.0760 | 0.4667 |
| PROB_F3_NFL_mlU_yes__tot_over | F3 | FEAT_blowout_rate | KALSHI_MID | 665 | -0.00184 | [-0.00547, 0.00263] | [-0.00371, -0.00045] | -0.01057 | 0.0300 | 0.2565 |
| PROB_F3DEP_NFL_mlU_yes__tot_over | F3 | FEAT_blowout_rate | KALSHI_MID_DEP | 665 | -0.00184 | [-0.00547, 0.00263] | [-0.00371, -0.00045] | -0.01057 | 0.0300 | 0.2565 |
| PROB_F3_NFL_mlF_yes__tot_under | F3 | pEMP | KALSHI_MID | 855 | 0.00162 | [-0.00644, 0.00976] | [-0.00512, 0.01567] | 0.00713 | 1.0000 | 1.0000 |
| PROB_F3DEP_NFL_mlF_yes__tot_under | F3 | pEMP | KALSHI_MID_DEP | 855 | 0.00162 | [-0.00644, 0.00976] | [-0.00512, 0.01567] | 0.00713 | 1.0000 | 1.0000 |
| PROB_F3_NFL_mlF_yes__tot_under | F3 | pSK | KALSHI_MID | 855 | -0.00030 | [-0.00772, 0.0068] | [-0.00626, 0.01326] | -0.00067 | 1.0000 | 1.0000 |
| PROB_F3DEP_NFL_mlF_yes__tot_under | F3 | pSK | KALSHI_MID_DEP | 855 | -0.00030 | [-0.00772, 0.0068] | [-0.00626, 0.01326] | -0.00067 | 1.0000 | 1.0000 |
| PROB_F3_NFL_mlF_yes__tot_under | F3 | FEAT_mov_skew | KALSHI_MID | 665 | 0.00227 | [-0.00941, 0.01506] | [-0.00792, 0.03378] | 0.01786 | 1.0000 | 1.0000 |
| PROB_F3DEP_NFL_mlF_yes__tot_under | F3 | FEAT_mov_skew | KALSHI_MID_DEP | 665 | 0.00227 | [-0.00941, 0.01506] | [-0.00792, 0.03378] | 0.01786 | 1.0000 | 1.0000 |
| PROB_F3_NFL_mlF_yes__tot_under | F3 | FEAT_pace_var | KALSHI_MID | 665 | 0.00182 | [-0.01045, 0.01533] | [-0.00927, 0.03668] | 0.01980 | 1.0000 | 1.0000 |
| PROB_F3DEP_NFL_mlF_yes__tot_under | F3 | FEAT_pace_var | KALSHI_MID_DEP | 665 | 0.00182 | [-0.01045, 0.01533] | [-0.00927, 0.03668] | 0.01980 | 1.0000 | 1.0000 |
| PROB_F3_NFL_mlF_yes__tot_under | F3 | FEAT_blowout_rate | KALSHI_MID | 665 | 0.00297 | [-0.00931, 0.0168] | [-0.00794, 0.0345] | 0.02775 | 1.0000 | 1.0000 |
| PROB_F3DEP_NFL_mlF_yes__tot_under | F3 | FEAT_blowout_rate | KALSHI_MID_DEP | 665 | 0.00297 | [-0.00931, 0.0168] | [-0.00794, 0.0345] | 0.02775 | 1.0000 | 1.0000 |

## F3 ROI tests (real Kalshi asks, exact ceil fee, deduped restrictive-leg trade)
| family | model | n | ROI | CI gid | CI date | total stake $ | total P&L $ | p | q_BH |
|---|---|---:|---:|---|---|---:|---:|---:|---:|
| ROI_F3_NCAAB | pEMP | 1919 | -0.0383 | [-0.10935980520030594, 0.03413367210528513] | [-0.08850452465305754, 0.03213397403688883] | 191900.00 | -20277.29 | 0.3040 | 1.0000 |
| ROI_F3_NCAAB | pSK | 1994 | -0.0409 | [-0.10967182109723295, 0.028816886791091723] | [-0.09156493271055462, 0.021076346964640426] | 199400.00 | -24805.71 | 0.2330 | 1.0000 |
| ROI_F3_NBA | pEMP | 300 | 0.0172 | [-0.22206092962000637, 0.242193441845279] | [-0.14666162535791996, 0.15946242149917678] | 30000.00 | -567.18 | 0.9060 | 1.0000 |
| ROI_F3_NBA | pSK | 383 | 0.0727 | [-0.21025696459516344, 0.36127206030544473] | [-0.18708144650736314, 0.26734535672057697] | 38300.00 | 2832.57 | 0.6680 | 1.0000 |
| ROI_F3_NFL | pEMP | 155 | -0.0673 | [-0.2509386671977716, 0.10771884454137977] | [-0.2327463794266707, 0.02269422919192453] | 15500.00 | -2883.70 | 0.4680 | 1.0000 |
| ROI_F3_NFL | pSK | 454 | 0.0692 | [0.00641202583592803, 0.12188349790126149] | [-0.027127461664903103, 0.17366427667062947] | 45400.00 | 3362.67 | 0.1780 | 0.8623 |

## F3 forward check summary
- {"NCAAB": {"coverage": {"n_pairs": 18560, "n_games": 315, "n_dates": 18, "date_min": "2026-12-03", "date_max": "2026-12-23", "families": {"mlU_yes__tot_over": 3220, "mlF_yes__tot_over": 3220, "mlF_yes__tot_under": 3220, "mlU_yes__tot_under": 3220, "mlU_yes__spF_no": 1933, "mlF_yes__spF_yes": 1933, "mlU_yes__spU_yes": 907, "mlF_yes__spU_no": 907}, "feature_nonnull": {"feat_mov_skew": 12806, "feat_pace_var": 11324, "feat_blowout_rate": 12806}}, "roi_nested_single_leg": {"pEMP": {"n_trades": 1919, "n_gid": 302, "n_dates": 18, "yes_share": 0.2808754559666493, "avg_edge": 0.05608298101541633, "avg_price": 0.4513913496612819, "win_rate": 0.4486711829077645, "roi": -0.03827895495213736, "mean_profit": -0.017858259510161546, "mean_cost": 0.466529442417926, "ci_roi_gid": [-0.10935980520030594, 0.03413367210528513], "p_roi_gid": 0.304, "ci_roi_date": [-0.08850452465305754, 0.03213397403688883], "p_roi_date": 0.225, "p_value": 0.304}, "pSK": {"n_trades": 1994, "n_gid": 301, "n_dates": 18, "yes_share": 0.29889669007021064, "avg_edge": 0.053970353278478704, "avg_price": 0.4394332998996991, "win_rate": 0.4358074222668004, "roi": -0.040934123541811536, "mean_profit": -0.018600802407221673, "mean_cost": 0.4544082246740221, "ci_roi_gid": [-0.10967182109723295, 0.028816886791091723], "p_roi_gid": 0.233, "ci_roi_date": [-0.09156493271055462, 0.021076346964640426], "p_roi_date": 0.187, "p_value": 0.233}}, "pair_buy_roi_descriptive": {"family": "mlU_yes__spF_no", "n": 1933, "mean_cost": 0.8831971029487844, "mean_roi": -0.8470324270393098, "hit_rate": 0.15312984997413348}}, "NBA": {"coverage": {"n_pairs": 22022, "n_games": 121, "n_dates": 19, "date_min": "2026-12-03", "date_max": "2026-12-25", "families": {"mlU_yes__tot_over": 3509, "mlF_yes__tot_over": 3509, "mlF_yes__tot_under": 3509, "mlU_yes__tot_under": 3509, "mlU_yes__spF_no": 2495, "mlF_yes__spF_yes": 2495, "mlU_yes__spU_yes": 1498, "mlF_yes__spU_no": 1498}, "feature_nonnull": {"feat_mov_skew": 22022, "feat_pace_var": 22022, "feat_blowout_rate": 22022}}, "roi_nested_single_leg": {"pEMP": {"n_trades": 300, "n_gid": 96, "n_dates": 18, "yes_share": 0.043333333333333335, "avg_edge": 0.016008918128654973, "avg_price": 0.39990000000000003, "win_rate": 0.4266666666666667, "roi": 0.017245489946753526, "mean_profit": 0.007233333333333322, "mean_cost": 0.4194333333333334, "ci_roi_gid": [-0.22206092962000637, 0.242193441845279], "p_roi_gid": 0.906, "ci_roi_date": [-0.14666162535791996, 0.15946242149917678], "p_roi_date": 0.849, "p_value": 0.906}, "pSK": {"n_trades": 383, "n_gid": 89, "n_dates": 19, "yes_share": 0.1227154046997389, "avg_edge": 0.017917047858234947, "avg_price": 0.3380678851174935, "win_rate": 0.3838120104438642, "roi": 0.07267950963222412, "mean_profit": 0.02600522193211487, "mean_cost": 0.3578067885117494, "ci_roi_gid": [-0.21025696459516344, 0.36127206030544473], "p_roi_gid": 0.668, "ci_roi_date": [-0.18708144650736314, 0.26734535672057697], "p_roi_date": 0.546, "p_value": 0.668}}, "pair_buy_roi_descriptive": {"family": "mlU_yes__spF_no", "n": 2495, "mean_cost": 1.0712104208416835, "mean_roi": -0.6504502135025587, "hit_rate": 0.37314629258517035}}, "NFL": {"coverage": {"n_pairs": 5718, "n_games": 45, "n_dates": 12, "date_min": "2026-12-03", "date_max": "2026-12-27", "families": {"mlU_yes__tot_over": 855, "mlF_yes__tot_over": 855, "mlF_yes__tot_under": 855, "mlU_yes__tot_under": 855, "mlU_yes__spF_no": 659, "mlF_yes__spF_yes": 659, "mlU_yes__spU_yes": 490, "mlF_yes__spU_no": 490}, "feature_nonnull": {"feat_mov_skew": 4452, "feat_pace_var": 4452, "feat_blowout_rate": 4452}}, "roi_nested_single_leg": {"pEMP": {"n_trades": 155, "n_gid": 41, "n_dates": 12, "yes_share": 0.5870967741935483, "avg_edge": 0.017659122548824627, "avg_price": 0.516, "win_rate": 0.4967741935483871, "roi": -0.06734496124031009, "mean_profit": -0.03587096774193549, "mean_cost": 0.5326451612903226, "ci_roi_gid": [-0.2509386671977716, 0.10771884454137977], "p_roi_gid": 0.468, "ci_roi_date": [-0.2327463794266707, 0.0226

## Archived ticket replay (read-only data/real_kalshi_combos.jsonl)
- Funnel: 452 graded tickets / 64 ET dates / 21908 game-leg pairs. Same-side stack tickets=227 (cross-game same-side=226, nested same-game=0); >=2 game legs=280; same-game game-leg tickets=139; wins=9.
- Pair types found in archived graded tickets: note there are 0 nested same-game ML YES + opponent spread NO pairs; archived stacking is dominated by cross-game same-side team-outcome legs.

| pair_type | n | tickets | dates | emp joint | emp product | emp phi | phi 95% date CI |
|---|---:|---:|---:|---:|---:|---:|---|
| cross_game_opposite_side_team_outcome | 1597 | 81 | 25 | 0.6124 | 0.5836 | 0.6542 | [-1.262, 1.39] |
| cross_game_same_side_team_outcome | 11662 | 226 | 48 | 0.5733 | 0.5606 | 0.3233 | [-0.315, 0.954] |
| cross_game_total_pair | 7867 | 183 | 28 | 0.6803 | 0.6705 | -0.4237 | [-1.143, 0.305] |
| same_game_ml_spread_other | 8 | 5 | 2 | 0.8750 | 0.8750 | 0.8809 | n/a |
| same_game_ml_total | 71 | 45 | 14 | 0.5634 | 0.5868 | -1.3352 | [-3.216, 0.651] |
| same_game_ml_yes_same_spread_no | 7 | 5 | 3 | 0.4286 | 0.4286 | -1.0236 | n/a |
| same_game_spread_spread | 3 | 1 | 1 | 0.6667 | 0.6667 | n/a | n/a |
| same_game_spread_total | 512 | 124 | 23 | 0.7285 | 0.7181 | 0.1915 | [-0.307, 0.729] |
| same_game_total_total | 181 | 40 | 11 | 0.7238 | 0.6822 | 0.2178 | [-1.263, 1.376] |

| ticket group | n | dates | hit rate | mean legs | mean game legs | mean miss rate | wins |
|---|---:|---:|---:|---:|---:|---:|---:|
| same_side_stack | 227 | 48 | 0.0044 | 30.34 | 14.38 | 0.2426 | 1 |
| no_same_side_stack | 225 | 46 | 0.0356 | 27.72 | 1.44 | 0.2272 | 8 |
| cross_game_same_side_stack | 226 | 48 | 0.0044 | 30.33 | 14.43 | 0.2429 | 1 |
| any_game_stack | 280 | 50 | 0.0071 | 29.51 | 12.79 | 0.2425 | 2 |
| no_game_stack | 172 | 38 | 0.0407 | 28.26 | 0.03 | 0.2227 | 7 |
- Stack vs no-stack miss rate: raw diff=0.0154; OLS stack coef controlling log(n_legs) and n_game_legs/10 = 0.0333, date-cluster bootstrap 95% CI=[-0.015, 0.083], p=0.202. Not significant after leg-count adjustment.
- Stack-ticket survival (n=136 with all leg asks): mean naive product=0.0234, dependence-adjusted=0.0239 (ratio mean=1.023, median=1.023, p10-p90=1.023-1.023); cross-game same-side lift=1.023; nested rule=min(pA,pB)/(pA*pB); rule=prod_ask * nested min-lift * cross_game_same_side_lift (capped at one cross exposure per ticket).
- Interpretation: counting same-side legs as one correlated exposure raises estimated survival by the cross-game same-side lift factor 1.023 (ratio median=1.023); archived graded tickets have no nested same-game pairs, and the empirical cross-game same-side phi date-cluster CI includes zero (0.323, CI roughly -0.32 to 0.88). Ticket hit rate was much lower for stack tickets (1/227 vs 8/225 wins) largely because they carry ~14x more game legs; after adjusting for log legs and game-leg count the miss-rate difference is not significant.

## Candidate features
- `feat_mov_skew`: favorite team prior 15-game margin-of-victory skew (lagged, rolling).
- `feat_pace_var`: average favorite+underdog prior 15-game total-points standard deviation (pace-driven variance).
- `feat_blowout_rate`: favorite team prior 15-game share of |margin|>=14 (blowout-rate prior).
- Distribution candidates: `pEMP` empirical standardized margin/total residual CDF; `pSK` discrete Skellam margin with variance-matched dispersion.

## Verdict and gates
- Gate: {"EDGE": false, "DEPLOYABLE_FIX": false, "verdict": "NO EDGE", "f12_ok": {"('NCAAB', 'pEMP', 'mlU_yes__spF_no')": {"F1": false, "F2": false}, "('NCAAB', 'pSK', 'mlU_yes__spF_no')": {"F1": false, "F2": false}, "('NCAAB', 'FEAT_mov_skew', 'mlU_yes__spF_no')": {"F1": false, "F2": false}, "('NCAAB', 'FEAT_pace_var', 'mlU_yes__spF_no')": {"F1": false, "F2": false}, "('NCAAB', 'FEAT_blowout_rate', 'mlU_yes__spF_no')": {"F1": false, "F2": false}, "('NCAAB', 'pEMP', 'mlF_yes__spU_no')": {"F1": false, "F2": false}, "('NCAAB', 'pSK', 'mlF_yes__spU_no')": {"F1": false, "F2": false}, "('NCAAB', 'FEAT_mov_skew', 'mlF_yes__spU_no')": {"F1": false, "F2": false}, "('NCAAB', 'FEAT_pace_var', 'mlF_yes__spU_no')": {"F1": false, "F2": false}, "('NCAAB', 'FEAT_blowout_rate', 'mlF_yes__spU_no')": {"F1": false, "F2": false}, "('NCAAB', 'pEMP', 'mlF_yes__spF_yes')": {"F1": false, "F2": false}, "('NCAAB', 'pSK', 'mlF_yes__spF_yes')": {"F1": false, "F2": true}, "('NCAAB', 'FEAT_mov_skew', 'mlF_yes__spF_yes')": {"F1": false, "F2": false}, "('NCAAB', 'FEAT_pace_var', 'mlF_yes__spF_yes')": {"F1": false, "F2": false}, "('NCAAB', 'FEAT_blowout_rate', 'mlF_yes__spF_yes')": {"F1": false, "F2": false}, "('NCAAB', 'pEMP', 'mlU_yes__spU_yes')": {"F1": false, "F2": false}, "('NCAAB', 'pSK', 'mlU_yes__spU_yes')": {"F1": false, "F2": false}, "('NCAAB', 'FEAT_mov_skew', 'mlU_yes__spU_yes')": {"F1": false, "F2": false}, "('NCAAB', 'FEAT_pace_var', 'mlU_yes__spU_yes')": {"F1": false, "F2": false}, "('NCAAB', 'FEAT_blowout_rate', 'mlU_yes__spU_yes')": {"F1": false, "F2": false}, "('NCAAB', 'pEMP', 'mlU_yes__tot_over')": {"F1": false, "F2": false}, "('NCAAB', 'pSK', 'mlU_yes__tot_over')": {"F1": false, "F2": false}, "('NCAAB', 'FEAT_mov_skew', 'mlU_yes__tot_over')": {"F1": false, "F2": false}, "('NCAAB', 'FEAT_pace_var', 'mlU_yes__tot_over')": {"F1": false, "F2": false}, "('NCAAB', 'FEAT_blowout_rate', 'mlU_yes__tot_over')": {"F1": false, "F2": false}, "('NCAAB', 'pEMP', 'mlF_yes__tot_under')": {"F1": false, 
- EDGE requires candidate beats BOTH B1_market_close (F1/F2) and Kalshi mid (F3) OOS on Brier/logloss, fee-adjusted taker ROI at real ask >0 with game/date clustered 95% CI lower>0 and BH q<=0.05, >=50 bets. DEPLOYABLE FIX requires the dual-baseline probability improvement without an ROI claim.

## Artifacts
- `fbq773_corr_same_side_game_outcome_stacking.md` / `fbq773_corr_same_side_game_outcome_stacking.json` / `fbq773_corr_same_side_game_outcome_stacking.py`; compact OOS panel retained only if EDGE/DEPLOYABLE FIX per FBQ-667 hygiene.
