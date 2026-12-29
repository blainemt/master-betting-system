# Runpod GPU Batch 12 (batch12_v1): Non-Favorite Value (20c-79c), NO-Side Prop Fades & Sharp-Discrepancy Single / 2-3 Leg Portfolio

Generated 2026-12-27 01:44:46 PST (machine clock). Script SHA-256 `9c6fc3299a296ec9252375dd9750539365cab501da1e38166c8f2b38ad3aa8e9`. Research / paper only. Runtime 168.9s. Device: None (cpu).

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
| mid_underdog_20_79 | 1584 | 1410 | 0.6976 | 0.6951 | -0.0117 | 476 | {"NBA": 769, "NHL": 317, "NFL": 310, "NCAAB": 174, "NCAAF": 14} |
| mid_underdog_20_79_YES | 992 | 864 | 0.6804 | 0.6775 | -0.0118 | 272 | {"NBA": 567, "NFL": 188, "NCAAB": 128, "NHL": 96, "NCAAF": 13} |
| mid_underdog_20_79_NO | 592 | 546 | 0.7264 | 0.7245 | -0.0116 | 204 | {"NHL": 221, "NBA": 202, "NFL": 122, "NCAAB": 46, "NCAAF": 1} |
| real_no_fade_of_overpriced_yes_close | 3514 | 2943 | 0.6616 | 0.6588 | -0.0054 | 1829 | {"NBA": 2391, "NCAAB": 571, "NHL": 500, "NFL": 52} |
| real_no_fade_of_overpriced_yes_t60 | 3514 | 2943 | 0.6616 | 0.6561 | -0.0028 | 1829 | {"NBA": 2391, "NCAAB": 571, "NHL": 500, "NFL": 52} |

## Real-quote NO-fade coverage
- Graded tickers 8260; with snapshot 3514; valid close no_ask 3514 (0.4254); valid T-60 no_ask 3514.
- By sport: {"NBA": {"graded_tickers": 5177, "with_close_no_ask": 2391, "with_t60_no_ask": 2391}, "NFL": {"graded_tickers": 947, "with_close_no_ask": 52, "with_t60_no_ask": 52}, "NHL": {"graded_tickers": 1369, "with_close_no_ask": 500, "with_t60_no_ask": 500}, "NCAAB": {"graded_tickers": 703, "with_close_no_ask": 571, "with_t60_no_ask": 571}, "NCAAF": {"graded_tickers": 64, "with_close_no_ask": 0, "with_t60_no_ask": 0}, "MLB": {"graded_tickers": 0, "with_close_no_ask": 0, "with_t60_no_ask": 0}}
- NO fade price = recorded snapshot no_ask (identical to 1 - yes_bid in this export; max abs diff reported). No NO ask is fabricated; tickers without a snapshot are excluded from the fade universe. close = last pregame snapshot; t60 = snapshot nearest 60 minutes pre-tip. sharp_minus_yes_ask = (1 - p_sharp_novig_NO) - yes_ask_ref.
- Sharp matched legs 3024 / 8263; fade close matched 1829 / 3514; fade t60 matched 1829 / 3514. Books: {"fanduel": 313196, "draftkings": 261108, "fanatics": 253520, "williamhill_us": 203522, "bovada": 195764, "betrivers": 148448, "betmgm": 134153, "betonlineag": 58745, "mybookieag": 29580, "circasports": 3928, "lowvig": 92}

## Stage A: walk-forward OOS scores (Brier / logloss)
| slice | n | hit | ask | EV | Brier ask | Brier ens | Brier xgb | Brier cat | Brier torch | n sharp | Brier sharp (matched) | Brier ask (matched) | Brier ens (matched) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ALL_recorded_legs_main | 6042 | 0.8552 | 0.8591 | -0.0118 | 0.1159 | 0.1262 | 0.1178 | 0.1171 | 0.2073 | 2686 | 0.1276 | 0.1192 | 0.1293 |
| NO_all | 3658 | 0.8745 | 0.8671 | -0.0002 | 0.1037 | 0.1183 | 0.1066 | 0.1059 | 0.2189 | 1458 | 0.1102 | 0.1003 | 0.1153 |
| NO_NHL | 1131 | 0.8630 | 0.8559 | -0.0013 | 0.1131 | 0.1362 | 0.1167 | 0.1138 | 0.2986 | 118 | 0.1760 | 0.1868 | 0.2076 |
| NO_NBA | 2043 | 0.8908 | 0.8808 | 0.0030 | 0.0942 | 0.1066 | 0.0966 | 0.0971 | 0.1901 | 1159 | 0.1009 | 0.0899 | 0.1053 |
| NO_NFL | 465 | 0.8344 | 0.8338 | -0.0078 | 0.1199 | 0.1239 | 0.1224 | 0.1226 | 0.1531 | 175 | 0.1244 | 0.1097 | 0.1179 |
| mid_underdog_20_79 | 937 | 0.7044 | 0.7001 | -0.0098 | 0.2008 | 0.2078 | 0.2072 | 0.2038 | 0.2846 | 316 | 0.2156 | 0.2054 | 0.2196 |
| mid_underdog_20_79_YES | 468 | 0.6624 | 0.6763 | -0.0286 | 0.2173 | 0.2156 | 0.2213 | 0.2179 | 0.2627 | 167 | 0.2419 | 0.2405 | 0.2389 |
| mid_underdog_20_79_NO | 469 | 0.7463 | 0.7238 | 0.0090 | 0.1844 | 0.2001 | 0.1932 | 0.1898 | 0.3064 | 149 | 0.1860 | 0.1660 | 0.1979 |
| favorites_80plus_reference | 5610 | 0.8822 | 0.8894 | -0.0140 | 0.1013 | 0.1150 | 0.1025 | 0.1022 | 0.2226 | 2409 | 0.1160 | 0.1079 | 0.1173 |
| NCAAB_shadow_all | 676 | 0.8284 | 0.8505 | -0.0305 | 0.1346 | 0.1759 | 0.1372 | 0.1360 | 0.5198 | 65 | 0.1823 | 0.1750 | 0.1785 |
| NCAAB_shadow_mid_20_79 | 166 | 0.7048 | 0.7189 | -0.0279 | 0.2053 | 0.2453 | 0.2091 | 0.2074 | 0.5268 | 26 | 0.2676 | 0.2504 | 0.2595 |
| mid_20_79_NBA | 485 | 0.7072 | 0.7059 | -0.0127 | 0.1978 | 0.2025 | 0.2085 | 0.2038 | 0.2512 | 175 | 0.2175 | 0.1956 | 0.2134 |
| mid_20_79_NFL | 191 | 0.6859 | 0.6707 | 0.0010 | 0.2031 | 0.2111 | 0.2076 | 0.2055 | 0.2598 | 81 | 0.2149 | 0.2149 | 0.2268 |
| mid_20_79_NHL | 255 | 0.7098 | 0.7116 | -0.0158 | 0.2052 | 0.2163 | 0.2054 | 0.2034 | 0.3688 | 55 | 0.2133 | 0.2243 | 0.2321 |
| mid_20_79_NCAAF | 6 | 0.8333 | 0.6800 | 0.1385 | 0.1843 | 0.1738 | 0.1665 | 0.1743 | 0.1849 | 5 | - | - | - |
| mid_20_79_MLB | 0 | | | | | | | | | | | | |
| NO_all_wf_segment | 2444 | 0.8633 | 0.8565 | -0.0013 | 0.1105 | 0.1265 | 0.1130 | 0.1118 | 0.2321 | 499 | 0.1208 | 0.1115 | 0.1260 |
| mid_20_79_wf_segment | 741 | 0.7099 | 0.6977 | -0.0019 | 0.1990 | 0.2084 | 0.2055 | 0.2018 | 0.2887 | 149 | 0.2206 | 0.1985 | 0.2307 |
| NO_all_forward_segment | 1214 | 0.8970 | 0.8883 | 0.0020 | 0.0900 | 0.1019 | 0.0936 | 0.0939 | 0.1923 | 959 | 0.1046 | 0.0944 | 0.1097 |
| mid_20_79_forward_segment | 196 | 0.6837 | 0.7092 | -0.0396 | 0.2076 | 0.2056 | 0.2139 | 0.2114 | 0.2689 | 167 | 0.2111 | 0.2116 | 0.2096 |
| real_no_fade_close | 2205 | 0.6735 | 0.6709 | -0.0054 | 0.1159 | 0.1177 | 0.1183 | 0.1193 | 0.1234 | 1732 | 0.1189 | 0.1155 | 0.1175 |
| real_no_fade_close_yes_ref_ge_80 | 502 | 0.1335 | 0.1387 | -0.0135 | 0.1151 | 0.1163 | 0.1153 | 0.1154 | 0.1283 | 386 | 0.1082 | 0.1080 | 0.1094 |
| real_no_fade_close_protected | 0 | | | | | | | | | | | | |
| NCAAB_shadow_fade_close | 193 | 0.6062 | 0.6545 | -0.0575 | 0.1411 | 0.1448 | 0.1456 | 0.1482 | 0.1432 | 65 | 0.1836 | 0.1830 | 0.1877 |
| real_no_fade_t60 | 2205 | 0.6735 | 0.6675 | -0.0020 | 0.1156 | 0.1171 | 0.1173 | 0.1189 | 0.1230 | 1732 | 0.1189 | 0.1150 | 0.1167 |

## Stage B: predeclared candidates
Tests: 73. Status: {"PROMOTE": 0, "PAPER": 4, "REJECT": 69}. Forward start 2026-12-20. Promoted: none.

| candidate | type | status | WF n | WF EV | WF t | Fwd n | Fwd W/L | Fwd EV | Fwd t | Bonf p | BH q |
|---|---|---|---|---|---|---|---|---|---|---|---|
| U6_band_50_79|model_minus_ask_ge_0.02 | single | PAPER | 187 | 0.0000 | 0.00 | 31 | 28/3 | 0.2181 | 3.90 | 0.0328 | 0.0085 |
| FADE_close|sharp_minus_yes_ask_le_-0.04 | fade | PAPER | 42 | 0.0417 | 0.64 | 20 | 8/12 | 0.1451 | 0.88 | 1.0000 | 0.6147 |
| U3_NO_NBA|sharp_minus_kalshi_ge_0.02 | single | PAPER | 13 | 0.0894 | 1.15 | 30 | 26/4 | 0.0148 | 0.25 | 1.0000 | 0.7283 |
| U3_NO_NBA|all | single | PAPER | 1197 | 0.0001 | 0.01 | 846 | 764/82 | 0.0072 | 0.54 | 1.0000 | 0.6291 |
| COMBO3|fade_sharp_disagree | combo | REJECT | 12 | -1.0000 | - | 10 | 2/8 | 17.8242 | 0.95 | 1.0000 | 0.6147 |
| COMBO3|mid_NO_sharp_or_model_edge_gt_0 | combo | REJECT | 20 | 0.2514 | 0.73 | 5 | 5/0 | 1.8170 | 6.45 | 1.0000 | 0.2366 |
| COMBO2|mid_NO_sharp_or_model_edge_gt_0 | combo | REJECT | 26 | 0.0747 | 0.32 | 8 | 8/0 | 0.9151 | 4.46 | 1.0000 | 0.2491 |
| COMBO2|model_edge_ge_0.02 | combo | REJECT | 47 | -0.1139 | -0.59 | 27 | 19/8 | 0.3914 | 1.80 | 1.0000 | 0.2366 |
| COMBO3|model_edge_ge_0.02 | combo | REJECT | 33 | 0.4613 | 0.72 | 16 | 8/8 | 0.3593 | 0.92 | 1.0000 | 0.6147 |
| U6_band_50_79|model_minus_ask_ge_0.06 | single | REJECT | 9 | -0.2112 | -0.87 | 7 | 7/0 | 0.3484 | 9.10 | 0.1024 | 0.0160 |
| U8_mid_20_79_YES|model_minus_ask_ge_0.06 | single | REJECT | 9 | -0.1882 | -0.71 | 7 | 7/0 | 0.3484 | 9.10 | 0.1024 | 0.0160 |
| U8_mid_20_79_YES|sharp_minus_kalshi_ge_0.06 | single | REJECT | 3 | 0.0352 | 0.10 | 2 | 2/0 | 0.3098 | - | 1.0000 | 0.6224 |
| U1_NO_all|model_minus_ask_ge_0.04 | single | REJECT | 3 | -0.0705 | -0.41 | 1 | 1/0 | 0.2950 | - | 1.0000 | 0.7283 |
| U3_NO_NBA|model_minus_ask_ge_0.04 | single | REJECT | 2 | -0.2483 | - | 1 | 1/0 | 0.2950 | - | 1.0000 | 0.7751 |
| U7_mid_20_79_NO|model_minus_ask_ge_0.04 | single | REJECT | 2 | -0.2001 | - | 1 | 1/0 | 0.2950 | - | 1.0000 | 0.7751 |
| COMBO2|fade_sharp_disagree | combo | REJECT | 15 | 0.1259 | 0.17 | 12 | 2/10 | 0.2884 | 0.27 | 1.0000 | 0.7283 |
| U7_mid_20_79_NO|model_minus_ask_ge_0.02 | single | REJECT | 18 | 0.0767 | 0.75 | 6 | 6/0 | 0.2838 | 9.97 | 1.0000 | 0.2016 |
| U6_band_50_79|sharp_minus_kalshi_ge_0.06 | single | REJECT | 6 | 0.0704 | 0.45 | 3 | 3/0 | 0.2727 | 5.05 | 1.0000 | 0.2366 |
| U6_band_50_79|model_minus_ask_ge_0.04 | single | REJECT | 31 | -0.0382 | -0.29 | 18 | 16/2 | 0.2206 | 2.68 | 0.7815 | 0.0872 |
| U8_mid_20_79_YES|model_minus_ask_ge_0.04 | single | REJECT | 32 | -0.0080 | -0.07 | 17 | 15/2 | 0.2163 | 2.46 | 1.0000 | 0.1194 |
| U8_mid_20_79_YES|model_minus_ask_ge_0.02 | single | REJECT | 172 | -0.0049 | -0.18 | 25 | 22/3 | 0.2024 | 2.82 | 0.4113 | 0.0535 |
| U7_mid_20_79_NO|sharp_minus_kalshi_ge_0.02 | single | REJECT | 11 | 0.0729 | 0.56 | 1 | 1/0 | 0.1984 | - | 1.0000 | 0.6147 |
| U7_mid_20_79_NO|sharp_minus_kalshi_ge_0.04 | single | REJECT | 6 | 0.2160 | 44.84 | 1 | 1/0 | 0.1984 | - | 0.0000 | 0.0000 |
| U7_mid_20_79_NO|sharp_minus_kalshi_ge_0.06 | single | REJECT | 4 | 0.2224 | 92.53 | 1 | 1/0 | 0.1984 | - | 0.0256 | 0.0085 |
| FADE_t60|sharp_minus_yes_ask_le_-0.04 | fade | REJECT | 26 | -0.0375 | -0.98 | 20 | 11/9 | 0.1510 | 0.97 | 1.0000 | 0.6147 |
| U4_NO_NFL|sharp_minus_kalshi_ge_0.06 | single | REJECT | 0 | - | - | 2 | 2/0 | 0.1506 | - | - | - |
| FADE_close|yes_ref_ge_80_and_sharp_minus_yes_ask_le_-0.04 | fade | REJECT | 37 | 0.0352 | 0.53 | 17 | 5/12 | 0.1378 | 0.74 | 1.0000 | 0.6147 |
| U4_NO_NFL|sharp_minus_kalshi_ge_0.04 | single | REJECT | 0 | - | - | 3 | 3/0 | 0.1316 | 5.19 | 1.0000 | 0.2366 |
| U2_NO_NHL|sharp_minus_kalshi_ge_0.02 | single | REJECT | 11 | -0.0128 | -0.07 | 2 | 2/0 | 0.1128 | - | 1.0000 | 0.7283 |
| U3_NO_NBA|model_minus_ask_ge_0.02 | single | REJECT | 31 | -0.0146 | -0.18 | 9 | 8/1 | 0.1072 | 0.63 | 1.0000 | 0.6147 |
| U7_mid_20_79_NO|all | single | REJECT | 398 | -0.0027 | -0.13 | 71 | 59/12 | 0.0744 | 1.79 | 1.0000 | 0.2491 |
| U1_NO_all|model_minus_ask_ge_0.02 | single | REJECT | 35 | -0.0251 | -0.33 | 12 | 10/2 | 0.0426 | 0.23 | 1.0000 | 0.7283 |
| FADE_t60|yes_ref_ge_80_and_sharp_minus_yes_ask_le_-0.04 | fade | REJECT | 21 | -0.0316 | -0.52 | 11 | 2/9 | 0.0355 | 0.16 | 1.0000 | 0.7283 |
| U6_band_50_79|sharp_minus_kalshi_ge_0.04 | single | REJECT | 10 | -0.0620 | -0.35 | 7 | 5/2 | 0.0081 | 0.04 | 1.0000 | 0.7283 |
| U6_band_50_79|sharp_minus_kalshi_ge_0.02 | single | REJECT | 16 | -0.1144 | -0.82 | 14 | 10/4 | 0.0060 | 0.04 | 1.0000 | 0.7283 |
| U1_NO_all|all | single | REJECT | 2444 | -0.0013 | -0.18 | 1214 | 1089/125 | 0.0020 | 0.18 | 1.0000 | 0.7283 |
| U4_NO_NFL|all | single | REJECT | 286 | -0.0138 | -0.57 | 179 | 157/22 | 0.0018 | 0.06 | 1.0000 | 0.7283 |
| FADE_close|all_snapshot_no | fade | REJECT | 1032 | -0.0041 | -0.40 | 1173 | 853/320 | -0.0064 | -0.69 | 1.0000 | 0.8558 |
| FADE_close|yes_ref_ge_80 | fade | REJECT | 324 | -0.0171 | -0.97 | 178 | 25/153 | -0.0070 | -0.19 | 1.0000 | 0.7751 |
| FADE_close|model_minus_no_ask_ge_0.02 | fade | REJECT | 220 | 0.0032 | 0.12 | 199 | 136/63 | -0.0085 | -0.26 | 1.0000 | 0.7751 |
| U8_mid_20_79_YES|sharp_minus_kalshi_ge_0.02 | single | REJECT | 6 | -0.3430 | -1.12 | 13 | 9/4 | -0.0088 | -0.13 | 1.0000 | 0.7751 |
| U1_NO_all|sharp_minus_kalshi_ge_0.02 | single | REJECT | 26 | 0.0654 | 0.78 | 44 | 37/7 | -0.0138 | -0.30 | 1.0000 | 0.7751 |
| U2_NO_NHL|all | single | REJECT | 948 | 0.0026 | 0.18 | 183 | 163/20 | -0.0214 | -2.97 | 1.0000 | 0.9556 |
| U8_mid_20_79_YES|sharp_minus_kalshi_ge_0.04 | single | REJECT | 5 | -0.2687 | -0.84 | 6 | 4/2 | -0.0236 | -1.32 | 1.0000 | 0.8741 |
| U6_band_50_79|all | single | REJECT | 715 | -0.0024 | -0.17 | 194 | 134/60 | -0.0351 | -0.94 | 1.0000 | 0.8759 |
| U1_NO_all|sharp_minus_kalshi_ge_0.04 | single | REJECT | 15 | 0.1609 | 15.03 | 13 | 10/3 | -0.0750 | -0.93 | 1.0000 | 0.8741 |
| U1_NO_all|sharp_minus_kalshi_ge_0.06 | single | REJECT | 10 | 0.1689 | 7.99 | 8 | 6/2 | -0.0863 | -0.71 | 1.0000 | 0.8558 |
| U4_NO_NFL|sharp_minus_kalshi_ge_0.02 | single | REJECT | 2 | 0.3392 | - | 9 | 7/2 | -0.0916 | -0.57 | 1.0000 | 0.8337 |
| U8_mid_20_79_YES|all | single | REJECT | 343 | -0.0010 | -0.04 | 125 | 75/50 | -0.1043 | -1.74 | 1.0000 | 0.9556 |
| COMBO3|sharp_edge_ge_0.02 | combo | REJECT | 12 | 0.0184 | 0.03 | 25 | 13/12 | -0.1134 | -0.45 | 1.0000 | 0.8299 |
| U3_NO_NBA|sharp_minus_kalshi_ge_0.04 | single | REJECT | 8 | 0.1651 | 11.35 | 7 | 5/2 | -0.1310 | -1.24 | 1.0000 | 0.8759 |
| COMBO2|sharp_edge_ge_0.02 | combo | REJECT | 19 | -0.0044 | -0.02 | 25 | 14/11 | -0.1773 | -1.27 | 1.0000 | 0.9222 |
| U3_NO_NBA|sharp_minus_kalshi_ge_0.06 | single | REJECT | 4 | 0.1985 | 13.84 | 5 | 3/2 | -0.2379 | -1.00 | 1.0000 | 0.8558 |
| U5_band_20_50|all | single | REJECT | 26 | 0.0108 | 0.11 | 2 | 0/2 | -0.4723 | - | 1.0000 | 0.7751 |
| U1_NO_all|model_minus_ask_ge_0.06 | single | REJECT | 1 | 0.2853 | - | 0 | 0/0 | - | - | - | - |
| U2_NO_NHL|sharp_minus_kalshi_ge_0.04 | single | REJECT | 7 | 0.1561 | 5.35 | 0 | 0/0 | - | - | 1.0000 | 0.2366 |
| U2_NO_NHL|sharp_minus_kalshi_ge_0.06 | single | REJECT | 6 | 0.1491 | 5.52 | 0 | 0/0 | - | - | 1.0000 | 0.2366 |
| U2_NO_NHL|model_minus_ask_ge_0.02 | single | REJECT | 2 | -0.2773 | - | 0 | 0/0 | - | - | - | - |
| U2_NO_NHL|model_minus_ask_ge_0.04 | single | REJECT | 0 | - | - | 0 | 0/0 | - | - | - | - |
| U2_NO_NHL|model_minus_ask_ge_0.06 | single | REJECT | 0 | - | - | 0 | 0/0 | - | - | - | - |
| U3_NO_NBA|model_minus_ask_ge_0.06 | single | REJECT | 0 | - | - | 0 | 0/0 | - | - | - | - |
| U4_NO_NFL|model_minus_ask_ge_0.02 | single | REJECT | 2 | 0.0632 | - | 0 | 0/0 | - | - | - | - |
| U4_NO_NFL|model_minus_ask_ge_0.04 | single | REJECT | 1 | 0.2853 | - | 0 | 0/0 | - | - | - | - |
| U4_NO_NFL|model_minus_ask_ge_0.06 | single | REJECT | 1 | 0.2853 | - | 0 | 0/0 | - | - | - | - |
| U5_band_20_50|sharp_minus_kalshi_ge_0.02 | single | REJECT | 1 | 0.5731 | - | 0 | 0/0 | - | - | - | - |
| U5_band_20_50|sharp_minus_kalshi_ge_0.04 | single | REJECT | 1 | 0.5731 | - | 0 | 0/0 | - | - | - | - |
| U5_band_20_50|sharp_minus_kalshi_ge_0.06 | single | REJECT | 1 | 0.5731 | - | 0 | 0/0 | - | - | - | - |
| U5_band_20_50|model_minus_ask_ge_0.02 | single | REJECT | 3 | 0.1759 | 0.83 | 0 | 0/0 | - | - | 1.0000 | 0.6147 |
| U5_band_20_50|model_minus_ask_ge_0.04 | single | REJECT | 3 | 0.1759 | 0.83 | 0 | 0/0 | - | - | 1.0000 | 0.6147 |
| U5_band_20_50|model_minus_ask_ge_0.06 | single | REJECT | 1 | 0.4925 | - | 0 | 0/0 | - | - | - | - |
| U7_mid_20_79_NO|model_minus_ask_ge_0.06 | single | REJECT | 1 | 0.2853 | - | 0 | 0/0 | - | - | - | - |
| FADE_close|protected | fade | REJECT | 0 | - | - | 0 | 0/0 | - | - | - | - |
| FADE_close|protected_and_sharp_minus_yes_ask_le_-0.04 | fade | REJECT | 0 | - | - | 0 | 0/0 | - | - | - | - |

Combo EV is per $1 staked; single/fade EV is per contract. Combo prices are approximate (product of real leg asks).

## Stage C: CUDA Monte Carlo bankroll (date-cluster bootstrap of real graded bets)
Trials total 60010 (target 60000, dummy 0).

| candidate | bets | trials | flat median ROI | flat P(profit) | flat median maxDD | 1/4 Kelly median ROI | 1/4 Kelly P(profit) | 1/8 Kelly median ROI | 1/8 Kelly P(profit) | realized clustered t |
|---|---|---|---|---|---|---|---|---|---|---|
| U1_NO_all|all | 3658 | 1765 | -0.0003 | 0.484 | 0.0083 | -0.1194 | 0.129 | -0.0587 | 0.141 | -0.03 |
| U1_NO_all|sharp_minus_kalshi_ge_0.02 | 70 | 1765 | 0.0185 | 0.665 | 0.0446 | 0.0116 | 0.659 | 0.0060 | 0.666 | 0.33 |
| U1_NO_all|sharp_minus_kalshi_ge_0.04 | 28 | 1765 | 0.0629 | 0.776 | 0.0502 | -0.0007 | 0.495 | -0.0003 | 0.497 | 0.82 |
| U1_NO_all|model_minus_ask_ge_0.02 | 47 | 1765 | -0.0123 | 0.447 | 0.0894 | -0.1119 | 0.162 | -0.0558 | 0.171 | -0.12 |
| U2_NO_NHL|all | 1131 | 1765 | -0.0027 | 0.423 | 0.0184 | -0.0325 | 0.181 | -0.0161 | 0.184 | -0.10 |
| U3_NO_NBA|all | 2043 | 1765 | 0.0036 | 0.675 | 0.0075 | -0.0954 | 0.231 | -0.0462 | 0.239 | 0.38 |
| U3_NO_NBA|sharp_minus_kalshi_ge_0.02 | 43 | 1765 | 0.0407 | 0.806 | 0.0356 | 0.0226 | 0.825 | 0.0113 | 0.832 | 0.78 |
| U3_NO_NBA|model_minus_ask_ge_0.02 | 40 | 1765 | 0.0274 | 0.598 | 0.0831 | -0.1011 | 0.199 | -0.0501 | 0.206 | 0.15 |
| U4_NO_NFL|all | 465 | 1765 | -0.0062 | 0.424 | 0.0370 | 0.0135 | 0.678 | 0.0068 | 0.678 | -0.42 |
| U5_band_20_50|all | 28 | 1765 | -0.0832 | 0.357 | 0.2401 | 0.0588 | 0.645 | 0.0294 | 0.645 | -0.27 |
| U6_band_50_79|all | 909 | 1765 | -0.0110 | 0.291 | 0.0271 | 0.1063 | 0.620 | 0.0576 | 0.631 | -0.61 |
| U6_band_50_79|sharp_minus_kalshi_ge_0.02 | 30 | 1765 | -0.0729 | 0.289 | 0.1523 | -0.0770 | 0.371 | -0.0366 | 0.376 | -0.69 |
| U6_band_50_79|model_minus_ask_ge_0.02 | 218 | 1765 | 0.0524 | 0.890 | 0.0327 | 0.1161 | 0.636 | 0.0620 | 0.652 | 0.94 |
| U6_band_50_79|model_minus_ask_ge_0.04 | 49 | 1765 | 0.1305 | 0.795 | 0.1087 | 0.0823 | 0.607 | 0.0448 | 0.617 | 0.54 |
| U7_mid_20_79_NO|all | 469 | 1765 | 0.0166 | 0.717 | 0.0227 | 0.0409 | 0.863 | 0.0206 | 0.867 | 0.41 |
| U7_mid_20_79_NO|model_minus_ask_ge_0.02 | 24 | 1765 | 0.1839 | 0.938 | 0.0546 | 0.0437 | 0.873 | 0.0222 | 0.879 | 1.66 |
| U8_mid_20_79_YES|all | 468 | 1765 | -0.0479 | 0.135 | 0.0701 | 0.1125 | 0.626 | 0.0610 | 0.640 | -1.13 |
| U8_mid_20_79_YES|model_minus_ask_ge_0.02 | 197 | 1765 | 0.0388 | 0.854 | 0.0332 | 0.1187 | 0.642 | 0.0641 | 0.658 | 0.62 |
| U8_mid_20_79_YES|model_minus_ask_ge_0.04 | 49 | 1765 | 0.1513 | 0.843 | 0.0896 | 0.1599 | 0.688 | 0.0809 | 0.698 | 0.74 |
| FADE_close|all_snapshot_no | 2205 | 1765 | -0.0056 | 0.439 | 0.0400 | -0.3144 | 0.288 | -0.0425 | 0.458 | -0.66 |
| FADE_close|yes_ref_ge_80 | 502 | 1765 | -0.0558 | 0.378 | 0.1646 | 0.0583 | 0.547 | 0.0566 | 0.607 | -0.71 |
| FADE_close|sharp_minus_yes_ask_le_-0.04 | 62 | 1765 | 0.5182 | 0.872 | 0.1763 | 0.4753 | 0.998 | 0.2225 | 0.998 | 1.01 |
| FADE_close|yes_ref_ge_80_and_sharp_minus_yes_ask_le_-0.04 | 54 | 1765 | 0.5705 | 0.864 | 0.1983 | 0.3658 | 0.999 | 0.1739 | 0.999 | 0.85 |
| FADE_close|model_minus_no_ask_ge_0.02 | 419 | 1765 | 0.0345 | 0.678 | 0.0615 | -0.2619 | 0.315 | 0.0086 | 0.509 | -0.14 |
| FADE_t60|sharp_minus_yes_ask_le_-0.04 | 46 | 1765 | 0.0885 | 0.561 | 0.3042 | 0.0040 | 0.512 | 0.0043 | 0.529 | 0.54 |
| FADE_t60|yes_ref_ge_80_and_sharp_minus_yes_ask_le_-0.04 | 32 | 1765 | -0.0199 | 0.489 | 0.4719 | -0.1038 | 0.194 | -0.0516 | 0.194 | -0.14 |
| COMBO2|sharp_edge_ge_0.02 | 44 | 1765 | -0.1022 | 0.203 | 0.1666 | - | - | - | - | -0.81 |
| COMBO3|sharp_edge_ge_0.02 | 37 | 1765 | -0.0670 | 0.406 | 0.2360 | - | - | - | - | -0.30 |
| COMBO2|model_edge_ge_0.02 | 74 | 1765 | 0.0678 | 0.658 | 0.1262 | - | - | - | - | 0.38 |
| COMBO3|model_edge_ge_0.02 | 49 | 1765 | 0.3744 | 0.820 | 0.1146 | - | - | - | - | 0.98 |
| COMBO2|mid_NO_sharp_or_model_edge_gt_0 | 34 | 1765 | 0.2732 | 0.896 | 0.0978 | - | - | - | - | 1.20 |
| COMBO3|mid_NO_sharp_or_model_edge_gt_0 | 25 | 1765 | 0.5354 | 0.982 | 0.0893 | - | - | - | - | 1.57 |
| COMBO2|fade_sharp_disagree | 27 | 1765 | 0.1687 | 0.637 | 0.3182 | - | - | - | - | 0.36 |
| COMBO3|fade_sharp_disagree | 22 | 1765 | 7.5565 | 0.674 | 0.6667 | - | - | - | - | 0.91 |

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
