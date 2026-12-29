# Runpod GPU Batch 12 (batch12_v1): Non-Favorite Value (20c-79c), NO-Side Prop Fades & Sharp-Discrepancy Single / 2-3 Leg Portfolio

Generated 2026-12-27 09:57:16 UTC (machine clock). Script SHA-256 `9c6fc3299a296ec9252375dd9750539365cab501da1e38166c8f2b38ad3aa8e9`. Research / paper only. Runtime 400.3s. Device: NVIDIA RTX 2000 Ada Generation (cuda).

## Holdout and inputs
- Leg dates 2026-09-23 to 2026-12-26 (cutoff 2026-12-27, asserted). Unique graded legs 10132, with recorded price 8024, filled from snapshot close ask 239, dropped without real price 1869.
- Rows dropped on/after cutoff: 0; non-core dropped: 4; conflicting outcomes: 0.
- Snapshots: 3028906 rows, tickers 68103, dates 2026-12-03 to 2026-12-26, max |no_ask - (1 - yes_bid)| = 1.1102230246251565e-16.
- Ask sources: {"combo_side_ask": 7870, "snapshot_close_side_ask": 239, "real_ticket_fill_price": 98, "legs_all_ask": 56}
- Recorded vs snapshot close ask check: {"n": 3278, "median_abs_diff": 0.010000000000000009, "share_within_3c": 0.87248322147651}

## Universe partitions
| partition | n | n ex-NCAAB | hit rate | mean ask | EV after fee | sharp matched | by sport |
|---|---|---|---|---|---|---|---|
| NO_all | 4524 | 4187 | 0.8705 | 0.8688 | -0.0059 | 1614 | {"NBA": 2375, "NHL": 1220, "NFL": 573, "NCAAB": 337, "NCAAF": 19} |
| NO_NHL | 1220 | 1220 | 0.8607 | 0.8562 | -0.0038 | 170 | {"NHL": 1220} |
| NO_NBA | 2375 | 2375 | 0.8876 | 0.8808 | -0.0002 | 1215 | {"NBA": 2375} |
| NO_NFL | 573 | 573 | 0.8307 | 0.8427 | -0.0201 | 175 | {"NFL": 573} |
| mid_underdog_20_79 | 1584 | 1410 | 0.6976 | 0.6952 | -0.0118 | 475 | {"NBA": 770, "NHL": 317, "NFL": 310, "NCAAB": 174, "NCAAF": 13} |
| mid_underdog_20_79_YES | 991 | 863 | 0.6801 | 0.6777 | -0.0122 | 271 | {"NBA": 567, "NFL": 188, "NCAAB": 128, "NHL": 96, "NCAAF": 12} |
| mid_underdog_20_79_NO | 593 | 547 | 0.7268 | 0.7245 | -0.0112 | 204 | {"NHL": 221, "NBA": 203, "NFL": 122, "NCAAB": 46, "NCAAF": 1} |
| real_no_fade_of_overpriced_yes_close | 3514 | 2943 | 0.6616 | 0.6588 | -0.0054 | 1829 | {"NBA": 2391, "NCAAB": 571, "NHL": 500, "NFL": 52} |
| real_no_fade_of_overpriced_yes_t60 | 3514 | 2943 | 0.6616 | 0.6561 | -0.0028 | 1829 | {"NBA": 2391, "NCAAB": 571, "NHL": 500, "NFL": 52} |

## Real-quote NO-fade coverage
- Graded tickers 8260; with snapshot 3514; valid close no_ask 3514 (0.4254); valid T-60 no_ask 3514.
- By sport: {"NBA": {"graded_tickers": 5177, "with_close_no_ask": 2391, "with_t60_no_ask": 2391}, "NFL": {"graded_tickers": 947, "with_close_no_ask": 52, "with_t60_no_ask": 52}, "NHL": {"graded_tickers": 1369, "with_close_no_ask": 500, "with_t60_no_ask": 500}, "NCAAB": {"graded_tickers": 703, "with_close_no_ask": 571, "with_t60_no_ask": 571}, "NCAAF": {"graded_tickers": 64, "with_close_no_ask": 0, "with_t60_no_ask": 0}, "MLB": {"graded_tickers": 0, "with_close_no_ask": 0, "with_t60_no_ask": 0}}
- NO fade price = recorded snapshot no_ask (identical to 1 - yes_bid in this export; max abs diff reported). No NO ask is fabricated; tickers without a snapshot are excluded from the fade universe. close = last pregame snapshot; t60 = snapshot nearest 60 minutes pre-tip. sharp_minus_yes_ask = (1 - p_sharp_novig_NO) - yes_ask_ref.
- Sharp matched legs 3024 / 8263; fade close matched 1829 / 3514; fade t60 matched 1829 / 3514. Books: {"fanduel": 1054002, "draftkings": 961227, "betrivers": 902938, "williamhill_us": 864360, "bovada": 544853, "fanatics": 542734, "betmgm": 480437, "betonlineag": 58843, "mybookieag": 29580, "circasports": 3928, "lowvig": 92}

## Stage A: walk-forward OOS scores (Brier / logloss)
| slice | n | hit | ask | EV | Brier ask | Brier ens | Brier xgb | Brier cat | Brier torch | n sharp | Brier sharp (matched) | Brier ask (matched) | Brier ens (matched) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ALL_recorded_legs_main | 6042 | 0.8552 | 0.8592 | -0.0119 | 0.1159 | 0.1251 | 0.1243 | 0.1206 | 0.1760 | 2686 | 0.1276 | 0.1191 | 0.1260 |
| NO_all | 3658 | 0.8745 | 0.8671 | -0.0002 | 0.1037 | 0.1147 | 0.1114 | 0.1080 | 0.1815 | 1458 | 0.1102 | 0.1003 | 0.1076 |
| NO_NHL | 1131 | 0.8630 | 0.8559 | -0.0013 | 0.1131 | 0.1316 | 0.1192 | 0.1178 | 0.2769 | 118 | 0.1760 | 0.1868 | 0.2031 |
| NO_NBA | 2043 | 0.8908 | 0.8808 | 0.0030 | 0.0942 | 0.1019 | 0.1020 | 0.0971 | 0.1400 | 1159 | 0.1009 | 0.0899 | 0.0962 |
| NO_NFL | 465 | 0.8344 | 0.8338 | -0.0078 | 0.1199 | 0.1266 | 0.1313 | 0.1292 | 0.1272 | 175 | 0.1244 | 0.1097 | 0.1176 |
| mid_underdog_20_79 | 936 | 0.7041 | 0.7002 | -0.0102 | 0.2009 | 0.2105 | 0.2171 | 0.2156 | 0.2622 | 315 | 0.2157 | 0.2056 | 0.2207 |
| mid_underdog_20_79_YES | 467 | 0.6617 | 0.6764 | -0.0294 | 0.2174 | 0.2284 | 0.2371 | 0.2342 | 0.2567 | 166 | 0.2424 | 0.2412 | 0.2634 |
| mid_underdog_20_79_NO | 469 | 0.7463 | 0.7238 | 0.0090 | 0.1844 | 0.1927 | 0.1971 | 0.1971 | 0.2676 | 149 | 0.1860 | 0.1660 | 0.1732 |
| favorites_80plus_reference | 5611 | 0.8822 | 0.8894 | -0.0140 | 0.1013 | 0.1141 | 0.1081 | 0.1040 | 0.1938 | 2410 | 0.1161 | 0.1079 | 0.1138 |
| NCAAB_shadow_all | 676 | 0.8284 | 0.8505 | -0.0305 | 0.1346 | 0.1911 | 0.1463 | 0.1418 | 0.5288 | 65 | 0.1823 | 0.1750 | 0.1977 |
| NCAAB_shadow_mid_20_79 | 166 | 0.7048 | 0.7189 | -0.0279 | 0.2053 | 0.2836 | 0.2370 | 0.2322 | 0.5266 | 26 | 0.2676 | 0.2504 | 0.2895 |
| mid_20_79_NBA | 485 | 0.7072 | 0.7059 | -0.0127 | 0.1978 | 0.2095 | 0.2168 | 0.2199 | 0.2300 | 175 | 0.2175 | 0.1956 | 0.2210 |
| mid_20_79_NFL | 191 | 0.6859 | 0.6707 | 0.0010 | 0.2031 | 0.2162 | 0.2279 | 0.2141 | 0.2520 | 81 | 0.2149 | 0.2149 | 0.2171 |
| mid_20_79_NHL | 255 | 0.7098 | 0.7116 | -0.0158 | 0.2052 | 0.2086 | 0.2102 | 0.2088 | 0.3323 | 55 | 0.2133 | 0.2243 | 0.2260 |
| mid_20_79_NCAAF | 5 | 0.8000 | 0.6900 | 0.0954 | 0.1937 | 0.1874 | 0.1752 | 0.2056 | 0.1903 | 4 | - | - | - |
| mid_20_79_MLB | 0 | | | | | | | | | | | | |
| NO_all_wf_segment | 2444 | 0.8633 | 0.8565 | -0.0013 | 0.1105 | 0.1252 | 0.1188 | 0.1151 | 0.2246 | 499 | 0.1208 | 0.1115 | 0.1249 |
| mid_20_79_wf_segment | 741 | 0.7099 | 0.6977 | -0.0019 | 0.1990 | 0.2089 | 0.2143 | 0.2128 | 0.2719 | 149 | 0.2206 | 0.1985 | 0.2178 |
| NO_all_forward_segment | 1214 | 0.8970 | 0.8883 | 0.0020 | 0.0900 | 0.0934 | 0.0967 | 0.0937 | 0.0947 | 959 | 0.1046 | 0.0945 | 0.0986 |
| mid_20_79_forward_segment | 195 | 0.6821 | 0.7096 | -0.0416 | 0.2080 | 0.2166 | 0.2275 | 0.2264 | 0.2250 | 166 | 0.2114 | 0.2120 | 0.2233 |
| real_no_fade_close | 2205 | 0.6735 | 0.6709 | -0.0054 | 0.1159 | 0.1236 | 0.1273 | 0.1283 | 0.1318 | 1732 | 0.1189 | 0.1155 | 0.1245 |
| real_no_fade_close_yes_ref_ge_80 | 502 | 0.1335 | 0.1387 | -0.0135 | 0.1151 | 0.1222 | 0.1230 | 0.1227 | 0.1401 | 386 | 0.1082 | 0.1080 | 0.1164 |
| real_no_fade_close_protected | 0 | | | | | | | | | | | | |
| NCAAB_shadow_fade_close | 193 | 0.6062 | 0.6545 | -0.0575 | 0.1411 | 0.1483 | 0.1514 | 0.1456 | 0.1598 | 65 | 0.1836 | 0.1830 | 0.2013 |
| real_no_fade_t60 | 2205 | 0.6735 | 0.6675 | -0.0020 | 0.1156 | 0.1280 | 0.1255 | 0.1301 | 0.1937 | 1732 | 0.1189 | 0.1150 | 0.1300 |

## Stage B: predeclared candidates
Tests: 73. Status: {"PROMOTE": 0, "PAPER": 19, "REJECT": 54}. Forward start 2026-12-20. Promoted: none.

| candidate | type | status | WF n | WF EV | WF t | Fwd n | Fwd W/L | Fwd EV | Fwd t | Bonf p | BH q |
|---|---|---|---|---|---|---|---|---|---|---|---|
| COMBO2|fade_sharp_disagree | combo | PAPER | 55 | 1.6432 | 0.93 | 42 | 11/31 | 7.0533 | 1.40 | 1.0000 | 0.6580 |
| COMBO3|mid_NO_sharp_or_model_edge_gt_0 | combo | PAPER | 154 | 0.2851 | 1.31 | 74 | 47/27 | 0.4792 | 1.86 | 1.0000 | 0.5214 |
| COMBO2|mid_NO_sharp_or_model_edge_gt_0 | combo | PAPER | 157 | 0.0674 | 0.37 | 77 | 53/24 | 0.2185 | 1.33 | 1.0000 | 0.5862 |
| FADE_close|sharp_minus_yes_ask_le_-0.04 | fade | PAPER | 42 | 0.0417 | 0.64 | 20 | 8/12 | 0.1451 | 0.88 | 1.0000 | 0.7103 |
| U7_mid_20_79_NO|model_minus_ask_ge_0.02 | single | PAPER | 69 | 0.0557 | 1.29 | 38 | 33/5 | 0.1202 | 2.28 | 1.0000 | 0.5214 |
| U7_mid_20_79_NO|model_minus_ask_ge_0.04 | single | PAPER | 36 | 0.0679 | 1.16 | 33 | 28/5 | 0.0987 | 1.59 | 1.0000 | 0.5862 |
| U7_mid_20_79_NO|model_minus_ask_ge_0.06 | single | PAPER | 24 | 0.1097 | 1.03 | 27 | 22/5 | 0.0676 | 0.91 | 1.0000 | 0.7103 |
| COMBO3|model_edge_ge_0.02 | combo | PAPER | 358 | 0.0100 | 0.15 | 150 | 82/68 | 0.0584 | 0.54 | 1.0000 | 0.7638 |
| U3_NO_NBA|model_minus_ask_ge_0.06 | single | PAPER | 43 | 0.0510 | 1.03 | 94 | 83/11 | 0.0404 | 1.04 | 1.0000 | 0.7103 |
| U3_NO_NBA|model_minus_ask_ge_0.04 | single | PAPER | 77 | 0.0546 | 1.68 | 183 | 164/19 | 0.0347 | 1.33 | 1.0000 | 0.5862 |
| COMBO3|sharp_edge_ge_0.02 | combo | PAPER | 29 | 0.1338 | 0.21 | 100 | 60/40 | 0.0226 | 0.11 | 1.0000 | 0.8163 |
| U3_NO_NBA|model_minus_ask_ge_0.02 | single | PAPER | 170 | 0.0030 | 0.12 | 326 | 291/35 | 0.0167 | 0.82 | 1.0000 | 0.7103 |
| U3_NO_NBA|sharp_minus_kalshi_ge_0.02 | single | PAPER | 13 | 0.0894 | 1.15 | 30 | 26/4 | 0.0148 | 0.25 | 1.0000 | 0.8163 |
| U1_NO_all|model_minus_ask_ge_0.06 | single | PAPER | 65 | 0.0692 | 1.57 | 119 | 101/18 | 0.0102 | 0.29 | 1.0000 | 0.8163 |
| U3_NO_NBA|all | single | PAPER | 1197 | 0.0001 | 0.01 | 846 | 764/82 | 0.0072 | 0.54 | 1.0000 | 0.7681 |
| COMBO2|sharp_edge_ge_0.02 | combo | PAPER | 45 | 0.0429 | 0.13 | 104 | 72/32 | 0.0038 | 0.03 | 1.0000 | 0.8163 |
| U1_NO_all|model_minus_ask_ge_0.02 | single | PAPER | 285 | 0.0057 | 0.26 | 430 | 378/52 | 0.0031 | 0.17 | 1.0000 | 0.8163 |
| U1_NO_all|model_minus_ask_ge_0.04 | single | PAPER | 112 | 0.0497 | 1.68 | 231 | 199/32 | 0.0025 | 0.10 | 1.0000 | 0.8163 |
| U6_band_50_79|model_minus_ask_ge_0.06 | single | PAPER | 137 | 0.0032 | 0.09 | 58 | 40/18 | 0.0018 | 0.04 | 1.0000 | 0.8163 |
| COMBO3|fade_sharp_disagree | combo | REJECT | 52 | -1.0000 | - | 38 | 11/27 | 34.8619 | 1.42 | 1.0000 | 0.7103 |
| U8_mid_20_79_YES|sharp_minus_kalshi_ge_0.06 | single | REJECT | 3 | 0.0352 | 0.10 | 2 | 2/0 | 0.3098 | - | 1.0000 | 0.7638 |
| U6_band_50_79|sharp_minus_kalshi_ge_0.06 | single | REJECT | 6 | 0.0704 | 0.45 | 3 | 3/0 | 0.2727 | 5.05 | 1.0000 | 0.5214 |
| U7_mid_20_79_NO|sharp_minus_kalshi_ge_0.02 | single | REJECT | 11 | 0.0729 | 0.56 | 1 | 1/0 | 0.1984 | - | 1.0000 | 0.7186 |
| U7_mid_20_79_NO|sharp_minus_kalshi_ge_0.04 | single | REJECT | 6 | 0.2160 | 44.84 | 1 | 1/0 | 0.1984 | - | 0.0000 | 0.0000 |
| U7_mid_20_79_NO|sharp_minus_kalshi_ge_0.06 | single | REJECT | 4 | 0.2224 | 92.53 | 1 | 1/0 | 0.1984 | - | 0.0256 | 0.0118 |
| FADE_t60|sharp_minus_yes_ask_le_-0.04 | fade | REJECT | 26 | -0.0375 | -0.98 | 20 | 11/9 | 0.1510 | 0.97 | 1.0000 | 0.7103 |
| U4_NO_NFL|sharp_minus_kalshi_ge_0.06 | single | REJECT | 0 | - | - | 2 | 2/0 | 0.1506 | - | - | - |
| FADE_close|yes_ref_ge_80_and_sharp_minus_yes_ask_le_-0.04 | fade | REJECT | 37 | 0.0352 | 0.53 | 17 | 5/12 | 0.1378 | 0.74 | 1.0000 | 0.7186 |
| U4_NO_NFL|sharp_minus_kalshi_ge_0.04 | single | REJECT | 0 | - | - | 3 | 3/0 | 0.1316 | 5.19 | 1.0000 | 0.5214 |
| U2_NO_NHL|sharp_minus_kalshi_ge_0.02 | single | REJECT | 11 | -0.0128 | -0.07 | 2 | 2/0 | 0.1128 | - | 1.0000 | 0.8163 |
| U7_mid_20_79_NO|all | single | REJECT | 398 | -0.0027 | -0.13 | 71 | 59/12 | 0.0744 | 1.79 | 1.0000 | 0.5531 |
| COMBO2|model_edge_ge_0.02 | combo | REJECT | 371 | -0.0160 | -0.39 | 145 | 98/47 | 0.0708 | 0.85 | 1.0000 | 0.7103 |
| U6_band_50_79|model_minus_ask_ge_0.02 | single | REJECT | 266 | -0.0018 | -0.12 | 73 | 54/19 | 0.0384 | 0.87 | 1.0000 | 0.7103 |
| FADE_t60|yes_ref_ge_80_and_sharp_minus_yes_ask_le_-0.04 | fade | REJECT | 21 | -0.0316 | -0.52 | 11 | 2/9 | 0.0355 | 0.16 | 1.0000 | 0.8163 |
| U6_band_50_79|model_minus_ask_ge_0.04 | single | REJECT | 200 | -0.0036 | -0.21 | 66 | 48/18 | 0.0306 | 0.66 | 1.0000 | 0.7186 |
| U6_band_50_79|sharp_minus_kalshi_ge_0.04 | single | REJECT | 10 | -0.0620 | -0.35 | 7 | 5/2 | 0.0081 | 0.04 | 1.0000 | 0.8163 |
| U6_band_50_79|sharp_minus_kalshi_ge_0.02 | single | REJECT | 16 | -0.1144 | -0.82 | 14 | 10/4 | 0.0060 | 0.04 | 1.0000 | 0.8163 |
| U1_NO_all|all | single | REJECT | 2444 | -0.0013 | -0.18 | 1214 | 1089/125 | 0.0020 | 0.18 | 1.0000 | 0.8163 |
| U4_NO_NFL|all | single | REJECT | 286 | -0.0138 | -0.57 | 179 | 157/22 | 0.0018 | 0.06 | 1.0000 | 0.8163 |
| FADE_close|all_snapshot_no | fade | REJECT | 1032 | -0.0041 | -0.40 | 1173 | 853/320 | -0.0064 | -0.69 | 1.0000 | 0.9158 |
| FADE_close|yes_ref_ge_80 | fade | REJECT | 324 | -0.0171 | -0.97 | 178 | 25/153 | -0.0070 | -0.19 | 1.0000 | 0.8848 |
| U8_mid_20_79_YES|sharp_minus_kalshi_ge_0.02 | single | REJECT | 6 | -0.3430 | -1.12 | 13 | 9/4 | -0.0088 | -0.13 | 1.0000 | 0.8752 |
| U1_NO_all|sharp_minus_kalshi_ge_0.02 | single | REJECT | 26 | 0.0654 | 0.78 | 44 | 37/7 | -0.0138 | -0.30 | 1.0000 | 0.8848 |
| U2_NO_NHL|all | single | REJECT | 948 | 0.0026 | 0.18 | 183 | 163/20 | -0.0214 | -2.97 | 1.0000 | 0.9514 |
| FADE_close|model_minus_no_ask_ge_0.02 | fade | REJECT | 395 | 0.0038 | 0.17 | 386 | 274/112 | -0.0228 | -1.15 | 1.0000 | 0.9158 |
| U4_NO_NFL|model_minus_ask_ge_0.02 | single | REJECT | 15 | 0.0162 | 0.14 | 71 | 60/11 | -0.0231 | -3.21 | 1.0000 | 0.9462 |
| U8_mid_20_79_YES|sharp_minus_kalshi_ge_0.04 | single | REJECT | 5 | -0.2687 | -0.84 | 6 | 4/2 | -0.0236 | -1.32 | 1.0000 | 0.9158 |
| U6_band_50_79|all | single | REJECT | 715 | -0.0024 | -0.17 | 193 | 133/60 | -0.0371 | -1.00 | 1.0000 | 0.9158 |
| U4_NO_NFL|model_minus_ask_ge_0.06 | single | REJECT | 7 | 0.2306 | 1.69 | 21 | 16/5 | -0.0548 | -2.56 | 1.0000 | 0.9376 |
| U8_mid_20_79_YES|model_minus_ask_ge_0.04 | single | REJECT | 169 | -0.0138 | -0.57 | 35 | 20/15 | -0.0623 | -0.77 | 1.0000 | 0.9158 |
| U4_NO_NFL|model_minus_ask_ge_0.04 | single | REJECT | 9 | 0.1336 | 0.82 | 40 | 31/9 | -0.0681 | -1.62 | 1.0000 | 0.9158 |
| U8_mid_20_79_YES|model_minus_ask_ge_0.02 | single | REJECT | 203 | -0.0183 | -0.60 | 37 | 21/16 | -0.0731 | -1.00 | 1.0000 | 0.9158 |
| U1_NO_all|sharp_minus_kalshi_ge_0.04 | single | REJECT | 15 | 0.1609 | 15.03 | 13 | 10/3 | -0.0750 | -0.93 | 1.0000 | 0.9158 |
| U2_NO_NHL|model_minus_ask_ge_0.02 | single | REJECT | 100 | 0.0086 | 0.20 | 33 | 27/6 | -0.0757 | -1.92 | 1.0000 | 0.9158 |
| U8_mid_20_79_YES|model_minus_ask_ge_0.06 | single | REJECT | 116 | -0.0141 | -0.53 | 33 | 18/15 | -0.0807 | -0.99 | 1.0000 | 0.9158 |
| U1_NO_all|sharp_minus_kalshi_ge_0.06 | single | REJECT | 10 | 0.1689 | 7.99 | 8 | 6/2 | -0.0863 | -0.71 | 1.0000 | 0.9158 |
| U4_NO_NFL|sharp_minus_kalshi_ge_0.02 | single | REJECT | 2 | 0.3392 | - | 9 | 7/2 | -0.0916 | -0.57 | 1.0000 | 0.9158 |
| U8_mid_20_79_YES|all | single | REJECT | 343 | -0.0010 | -0.04 | 124 | 74/50 | -0.1080 | -1.80 | 1.0000 | 0.9482 |
| U3_NO_NBA|sharp_minus_kalshi_ge_0.04 | single | REJECT | 8 | 0.1651 | 11.35 | 7 | 5/2 | -0.1310 | -1.24 | 1.0000 | 0.9158 |
| U3_NO_NBA|sharp_minus_kalshi_ge_0.06 | single | REJECT | 4 | 0.1985 | 13.84 | 5 | 3/2 | -0.2379 | -1.00 | 1.0000 | 0.9158 |
| U2_NO_NHL|model_minus_ask_ge_0.06 | single | REJECT | 15 | 0.0458 | 0.38 | 4 | 2/2 | -0.3589 | -0.92 | 1.0000 | 0.9158 |
| U2_NO_NHL|model_minus_ask_ge_0.04 | single | REJECT | 26 | 0.0062 | 0.10 | 8 | 4/4 | -0.3826 | -1.85 | 1.0000 | 0.9482 |
| U5_band_20_50|all | single | REJECT | 26 | 0.0108 | 0.11 | 2 | 0/2 | -0.4723 | - | 1.0000 | 0.8848 |
| U5_band_20_50|model_minus_ask_ge_0.02 | single | REJECT | 6 | 0.1029 | 0.58 | 2 | 0/2 | -0.4723 | - | 1.0000 | 0.8848 |
| U5_band_20_50|model_minus_ask_ge_0.04 | single | REJECT | 5 | 0.1679 | 0.82 | 2 | 0/2 | -0.4723 | - | 1.0000 | 0.8681 |
| U5_band_20_50|model_minus_ask_ge_0.06 | single | REJECT | 3 | 0.1860 | 0.45 | 2 | 0/2 | -0.4723 | - | 1.0000 | 0.8848 |
| U2_NO_NHL|sharp_minus_kalshi_ge_0.04 | single | REJECT | 7 | 0.1561 | 5.35 | 0 | 0/0 | - | - | 1.0000 | 0.5214 |
| U2_NO_NHL|sharp_minus_kalshi_ge_0.06 | single | REJECT | 6 | 0.1491 | 5.52 | 0 | 0/0 | - | - | 1.0000 | 0.5214 |
| U5_band_20_50|sharp_minus_kalshi_ge_0.02 | single | REJECT | 1 | 0.5731 | - | 0 | 0/0 | - | - | - | - |
| U5_band_20_50|sharp_minus_kalshi_ge_0.04 | single | REJECT | 1 | 0.5731 | - | 0 | 0/0 | - | - | - | - |
| U5_band_20_50|sharp_minus_kalshi_ge_0.06 | single | REJECT | 1 | 0.5731 | - | 0 | 0/0 | - | - | - | - |
| FADE_close|protected | fade | REJECT | 0 | - | - | 0 | 0/0 | - | - | - | - |
| FADE_close|protected_and_sharp_minus_yes_ask_le_-0.04 | fade | REJECT | 0 | - | - | 0 | 0/0 | - | - | - | - |

Combo EV is per $1 staked; single/fade EV is per contract. Combo prices are approximate (product of real leg asks).

## Stage C: CUDA Monte Carlo bankroll (date-cluster bootstrap of real graded bets)
Trials total 6000020 (target 6000000, dummy 0).

| candidate | bets | trials | flat median ROI | flat P(profit) | flat median maxDD | 1/4 Kelly median ROI | 1/4 Kelly P(profit) | 1/8 Kelly median ROI | 1/8 Kelly P(profit) | realized clustered t |
|---|---|---|---|---|---|---|---|---|---|---|
| U1_NO_all|all | 3658 | 127660 | -0.0001 | 0.497 | 0.0081 | 0.1078 | 0.555 | -0.0003 | 0.500 | -0.03 |
| U1_NO_all|sharp_minus_kalshi_ge_0.02 | 70 | 127660 | 0.0187 | 0.653 | 0.0439 | 0.2694 | 0.873 | 0.1408 | 0.828 | 0.33 |
| U1_NO_all|sharp_minus_kalshi_ge_0.04 | 28 | 127660 | 0.0622 | 0.776 | 0.0505 | 0.1996 | 1.000 | 0.1184 | 1.000 | 0.82 |
| U1_NO_all|model_minus_ask_ge_0.02 | 715 | 127660 | 0.0060 | 0.674 | 0.0141 | 0.3308 | 0.657 | 0.0996 | 0.573 | 0.30 |
| U1_NO_all|model_minus_ask_ge_0.04 | 343 | 127660 | 0.0262 | 0.874 | 0.0208 | 0.7560 | 0.810 | 0.2453 | 0.665 | 0.90 |
| U1_NO_all|model_minus_ask_ge_0.06 | 184 | 127660 | 0.0549 | 0.915 | 0.0251 | 0.6071 | 0.814 | 0.1650 | 0.637 | 0.99 |
| U2_NO_NHL|all | 1131 | 127660 | -0.0022 | 0.442 | 0.0182 | -0.1524 | 0.323 | -0.0980 | 0.330 | -0.10 |
| U2_NO_NHL|model_minus_ask_ge_0.02 | 133 | 127660 | -0.0093 | 0.417 | 0.0519 | -0.1576 | 0.329 | -0.1054 | 0.336 | -0.33 |
| U2_NO_NHL|model_minus_ask_ge_0.04 | 34 | 127660 | -0.0879 | 0.202 | 0.1463 | -0.1911 | 0.310 | -0.1299 | 0.332 | -1.12 |
| U3_NO_NBA|all | 2043 | 127660 | 0.0036 | 0.679 | 0.0076 | 0.6281 | 0.786 | 0.3596 | 0.840 | 0.37 |
| U3_NO_NBA|sharp_minus_kalshi_ge_0.02 | 43 | 127660 | 0.0405 | 0.807 | 0.0352 | 0.1832 | 0.940 | 0.1171 | 0.970 | 0.78 |
| U3_NO_NBA|model_minus_ask_ge_0.02 | 496 | 127660 | 0.0163 | 0.917 | 0.0107 | 0.9371 | 0.906 | 0.4775 | 0.934 | 0.77 |
| U3_NO_NBA|model_minus_ask_ge_0.04 | 260 | 127660 | 0.0515 | 1.000 | 0.0140 | 1.5289 | 0.998 | 0.6567 | 0.997 | 1.97 |
| U3_NO_NBA|model_minus_ask_ge_0.06 | 137 | 127660 | 0.0595 | 1.000 | 0.0203 | 0.7711 | 0.995 | 0.3185 | 0.974 | 1.42 |
| U4_NO_NFL|all | 465 | 127660 | -0.0072 | 0.412 | 0.0370 | -0.1399 | 0.310 | -0.1662 | 0.268 | -0.42 |
| U4_NO_NFL|model_minus_ask_ge_0.02 | 86 | 127660 | -0.0277 | 0.313 | 0.0762 | -0.1415 | 0.323 | -0.1661 | 0.277 | -0.76 |
| U4_NO_NFL|model_minus_ask_ge_0.04 | 49 | 127660 | -0.0363 | 0.371 | 0.1218 | -0.1416 | 0.312 | -0.1639 | 0.248 | -0.72 |
| U4_NO_NFL|model_minus_ask_ge_0.06 | 28 | 127660 | 0.0758 | 0.655 | 0.0997 | -0.0047 | 0.495 | -0.0862 | 0.356 | 0.20 |
| U5_band_20_50|all | 28 | 127660 | -0.0836 | 0.358 | 0.2400 | -0.1084 | 0.286 | -0.0696 | 0.263 | -0.27 |
| U6_band_50_79|all | 908 | 127660 | -0.0117 | 0.277 | 0.0277 | -0.1531 | 0.355 | -0.1544 | 0.283 | -0.63 |
| U6_band_50_79|sharp_minus_kalshi_ge_0.02 | 30 | 127660 | -0.0726 | 0.280 | 0.1522 | -0.3082 | 0.057 | -0.1775 | 0.064 | -0.69 |
| U6_band_50_79|model_minus_ask_ge_0.02 | 339 | 127660 | 0.0110 | 0.702 | 0.0260 | -0.1477 | 0.361 | -0.1522 | 0.288 | 0.28 |
| U6_band_50_79|model_minus_ask_ge_0.04 | 266 | 127660 | 0.0100 | 0.666 | 0.0274 | -0.1957 | 0.316 | -0.1768 | 0.256 | 0.18 |
| U6_band_50_79|model_minus_ask_ge_0.06 | 195 | 127660 | 0.0093 | 0.618 | 0.0424 | -0.1445 | 0.358 | -0.1545 | 0.287 | 0.09 |
| U7_mid_20_79_NO|all | 469 | 127660 | 0.0160 | 0.726 | 0.0232 | 0.7492 | 0.987 | 0.3122 | 0.926 | 0.41 |
| U7_mid_20_79_NO|model_minus_ask_ge_0.02 | 107 | 127660 | 0.0961 | 0.987 | 0.0221 | 0.7681 | 0.990 | 0.3213 | 0.931 | 2.58 |
| U7_mid_20_79_NO|model_minus_ask_ge_0.04 | 69 | 127660 | 0.1089 | 0.965 | 0.0386 | 0.6865 | 0.976 | 0.2904 | 0.904 | 2.15 |
| U7_mid_20_79_NO|model_minus_ask_ge_0.06 | 51 | 127660 | 0.1269 | 0.914 | 0.0512 | 0.5464 | 0.910 | 0.2393 | 0.832 | 1.34 |
| U8_mid_20_79_YES|all | 467 | 127660 | -0.0457 | 0.134 | 0.0684 | -0.5710 | 0.045 | -0.3949 | 0.053 | -1.16 |
| U8_mid_20_79_YES|model_minus_ask_ge_0.02 | 240 | 127660 | -0.0389 | 0.166 | 0.0624 | -0.5691 | 0.043 | -0.3925 | 0.052 | -0.89 |
| U8_mid_20_79_YES|model_minus_ask_ge_0.04 | 204 | 127660 | -0.0295 | 0.213 | 0.0554 | -0.5690 | 0.038 | -0.3934 | 0.047 | -0.85 |
| U8_mid_20_79_YES|model_minus_ask_ge_0.06 | 149 | 127660 | -0.0391 | 0.209 | 0.0767 | -0.5006 | 0.074 | -0.3497 | 0.081 | -0.99 |
| FADE_close|all_snapshot_no | 2205 | 127660 | -0.0062 | 0.440 | 0.0401 | -0.7046 | 0.131 | -0.4010 | 0.236 | -0.66 |
| FADE_close|yes_ref_ge_80 | 502 | 127660 | -0.0542 | 0.372 | 0.1657 | -0.1061 | 0.453 | 0.1377 | 0.595 | -0.71 |
| FADE_close|sharp_minus_yes_ask_le_-0.04 | 62 | 127660 | 0.5182 | 0.861 | 0.1768 | 2.0811 | 0.945 | 0.9616 | 0.973 | 1.01 |
| FADE_close|yes_ref_ge_80_and_sharp_minus_yes_ask_le_-0.04 | 54 | 127660 | 0.5721 | 0.857 | 0.1974 | 2.0573 | 0.946 | 0.8950 | 0.949 | 0.85 |
| FADE_close|model_minus_no_ask_ge_0.02 | 781 | 127660 | 0.0227 | 0.712 | 0.0420 | -0.6714 | 0.137 | -0.3680 | 0.252 | -0.72 |
| FADE_t60|sharp_minus_yes_ask_le_-0.04 | 46 | 127660 | 0.1025 | 0.575 | 0.3033 | 0.1604 | 0.667 | 0.0960 | 0.685 | 0.54 |
| FADE_t60|yes_ref_ge_80_and_sharp_minus_yes_ask_le_-0.04 | 32 | 127660 | -0.0255 | 0.485 | 0.4865 | -0.1032 | 0.296 | -0.0593 | 0.297 | -0.14 |
| COMBO2|sharp_edge_ge_0.02 | 149 | 127660 | 0.0147 | 0.550 | 0.0960 | - | - | - | - | 0.13 |
| COMBO3|sharp_edge_ge_0.02 | 129 | 127660 | 0.0487 | 0.602 | 0.1363 | - | - | - | - | 0.24 |
| COMBO2|model_edge_ge_0.02 | 516 | 127660 | 0.0082 | 0.602 | 0.0313 | - | - | - | - | 0.22 |
| COMBO3|model_edge_ge_0.02 | 508 | 127660 | 0.0224 | 0.675 | 0.0411 | - | - | - | - | 0.48 |
| COMBO2|mid_NO_sharp_or_model_edge_gt_0 | 234 | 127660 | 0.1253 | 0.828 | 0.0743 | - | - | - | - | 0.90 |
| COMBO3|mid_NO_sharp_or_model_edge_gt_0 | 228 | 127660 | 0.3567 | 0.988 | 0.0541 | - | - | - | - | 2.29 |
| COMBO2|fade_sharp_disagree | 97 | 127660 | 3.8116 | 0.909 | 0.1441 | - | - | - | - | 1.43 |
| COMBO3|fade_sharp_disagree | 90 | 127660 | 14.1417 | 0.672 | 0.4494 | - | - | - | - | 1.00 |

## Gate
```
{
 "forward_n_min": 50,
 "forward_wins_min": 3,
 "forward_losses_min": 3,
 "wf_min_clustered_t_min": 2.0,
 "forward_min_clustered_t_min": 3.0,
 "bonferroni_p_max": 0.05,
 "bh_q_max": 0.05,
 "positive_ev_after_fee": true,
 "real_market_asks_only": true,
 "ncaab_never_promote": true
}
```

## Notes
- LightGBM not imported. GPU models: XGBoost device=cuda (binary logistic with market-logit base_margin, plus squared-error regression of realized post-fee EV), CatBoost task_type=GPU, PyTorch residual MLP with market-logit offset.
- Real prices only: combo side_ask, legs_all recorded ask, real-ticket fill_price, or the recorded snapshot close side ask when no recorded leg price exists. fs_parlay_legs historical rows are sportsbook-translated/consensus prices, not Kalshi asks, and were not used as prices; fs_parlay_forward_legs has no Kalshi ticker for most rows and was not merged.
- NO-fade universe uses only recorded snapshot no_ask (close and ~T-60 quotes); coverage reported; no fabricated NO asks and no zero-spread assumption. Fade outcome = NO wins on that ticker (graded NO leg hit, or YES leg missed).
- Sharp features from the Batch 09 matcher on pre-extracted pregame sportsbook odds (Pinnacle absent in extract). For NO fades p_sharp_novig is the NO-side probability; sharp_minus_yes_ask = (1 - p_sharp_novig) - yes_ask_ref.
- Walk-forward is strictly chronological by event date with game-overlap purge. Strategy tests use walk-forward OOS rows only. Forward segment = date >= 2026-12-20 and < 2026-12-27; WF segment = OOS rows before forward start.
- Combo prices are products of real leg asks plus Kalshi fee on the product: APPROXIMATION because combo quotes are not recorded. Combo legs are cross-game (distinct games), sampled per date with a fixed seed. Combo PnL is per $1 staked.
- Single/fade PnL is per contract: hit - ask - 0.07*ask*(1-ask).
- Monte Carlo: date-cluster bootstrap of REAL graded bets/combos with realized outcomes (no dummy trials). Flat = 1 unit per bet, ROI = total pnl / total staked. Quarter/eighth Kelly use the walk-forward ensemble probability, stake capped at 10% of bankroll, bankroll starts at 1. Combos: Kelly disabled (no joint model probability); flat only.
- Clustered t = min of game-clustered and date-clustered t of per-bet PnL. Bonferroni/BH across all predeclared candidates using the forward one-sided p (all-period p if forward p undefined).
- NCAAB is shadow-only and excluded from all candidate strategies.
