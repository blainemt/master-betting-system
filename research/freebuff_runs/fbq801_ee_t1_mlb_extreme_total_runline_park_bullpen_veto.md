# FBQ-801: EE all-sport boosters T1: MLB extreme total and run-line boosters with park, starter and bullpen HR/walk, and wind/temperature blowup vetoes

- **Verdict:** `INCONCLUSIVE` (price gate fails: no real historical or Dec-2026 MLB alternate total/run-line prices; EDGE=False, DEPLOYABLE_FIX=False).
- **Gates:** price_gate_pass=False, f3_mlb_coverage=False, hist_score_pass_F1=False, hist_score_pass_F2=False, veto_blowup_pass_both_cells=[], dual_baseline_met=False.
- **Multiplicity:** formal tests=118 (with p=118); BH<=0.05=3; Holm<=0.05=0; family BH<=0.05=2.
- **Data:** clean real-vig SBR closing games 2023-2025 n=6352 (by season {"2023": 2359, "2024": 2344, "2025": 1649}; 2025 odds end 2025-08-16); ET dates=506; statcast offense/pitching rows matched; strictly prior features only.
- **Guardrails:** fs_parlay_legs MLB rows=0, translated_main_fair used=0; odds_hist.db MLB rows=0; odds_api_historical has_mlb=False; shadow_sim MLB rows=0 (no maker claim); Dec-2026 quote_time_log MLB legs=0; read-only parquet/JSON and one ?mode=ro SQLite audit; no bets/API/secrets/git push.

## 0. Strongest counterargument first

- The market closing total already prices the park, weather, starters and bullpens (FBQ-530 found no OOS edge vs the closing total, and CLA-121 found park/weather features worsened Brier once the close was known). Without real alternate prices, a high base hit rate is **not** an edge: an 85-98c booster leg must clear the real ask plus the exact ceil taker fee, and no such ask exists locally for any MLB alternate total, team total or run line. A blowup-rate veto can only be a risk fix if it is significant out of sample under the dual-baseline rule; with Kalshi mid absent for MLB game lines, that gate cannot be met. This study therefore reports outcome base rates and diagnostic vetoes only and returns INCONCLUSIVE.

## 1. Data and fixed split

- **Clean closing odds:** `research/claude_architect/reports/CLA-046_scripts/sbr_clean.jsonl` (real-vig SBR retail consensus close, CLA-046 in-game-price filter applied) joined to `fbq530_work/games_panel.parquet` on ET/official date + teams + final score. Matched games by season: {"2023": 2359, "2024": 2344, "2025": 1649}; total n=6352; closing dates 2023-03-30..2025-08-16 (2025 odds stop on 2025-08-16).
- **Features (strictly prior, ET slate_date):** park factor from prior seasons of `fbq530_work/sbr_venues_runs.parquet`; weather from schedule (dome neutral); starter prior 8-start HR+BB/BF and prior 2-start pitch load from `fbq529_work/box_starters_*.parquet`; starter prior barrel/hard-hit allowed and bullpen 3-day prior pitch load/HR/barrel rate from `fbq530_work/sc_pitcher_game_*.parquet`; team prior 15-game barrel/hard-hit from `sc_team_bat_*.parquet`; home-plate umpire prior shrunk run residual vs close from `fbq529_work/games_*.parquet`; team prior 15-game errors from line_score JSON. Doubleheader same-ET-date games never feed each other.
- **Fixed split (MLB seasons replace the basketball F1/F2 labels):** F1 train 2023 -> test 2024; F2 train 2023-24 -> test 2025; zero game_pk overlap. F3 (2026-27 YTD frozen prior fit / Dec-2026 real-ask forward check) has zero MLB legs in `quote_time_log` and `results.jsonl` (MLB offseason) -> **F3 INCONCLUSIVE**. Nov 28-29 exclusion rows=0 (Dec-2026 window has no MLB games).
- **Cell definitions (X.5 Kalshi-style rungs, no pushes):** total UNDER at the smallest X.5 line >= close + T for T in {3.5,4.5,5.5,6.5} (actual cushion in [T, T+0.5]); total OVER at the largest X.5 line <= close - 4.5; team UNDER 8.5 (team runs <= 8); team OVER 0.5 (team scores >= 1); favorite +3.5 (closing de-vigged moneyline favorite wins by any margin or loses by <= 3). Blowup = loss of that leg.

## 2. Outcome base rates with Wilson 95% intervals (2023-2025, all folds pooled)

| cell | n | games | ET dates | hit rate | Wilson 95% CI | blowup rate |
|---|---|---|---|---|---|---|
| T_U35 | 6352 | 6352 | 506 | 0.7876 | [0.7774, 0.7975] | 0.2124 |
| T_U45 | 6352 | 6352 | 506 | 0.8429 | [0.8337, 0.8516] | 0.1571 |
| T_U55 | 6352 | 6352 | 506 | 0.8832 | [0.8751, 0.8909] | 0.1168 |
| T_U65 | 6352 | 6352 | 506 | 0.9139 | [0.9067, 0.9205] | 0.0861 |
| T_O45 | 6352 | 6352 | 506 | 0.8977 | [0.8900, 0.9049] | 0.1023 |
| TEAM_U85 | 12704 | 6352 | 506 | 0.8907 | [0.8852, 0.8961] | 0.1093 |
| TEAM_O05 | 12704 | 6352 | 506 | 0.9335 | [0.9290, 0.9377] | 0.0665 |
| FAV_P35 | 6352 | 6352 | 506 | 0.8493 | [0.8403, 0.8579] | 0.1507 |

By season (hit rate):

| cell | 2023 | 2024 | 2025 |
|---|---|---|---|
| T_U35 | 0.7774 (n=2359) | 0.7931 (n=2344) | 0.7944 (n=1649) |
| T_U45 | 0.8321 (n=2359) | 0.8490 (n=2344) | 0.8496 (n=1649) |
| T_U55 | 0.8745 (n=2359) | 0.8895 (n=2344) | 0.8866 (n=1649) |
| T_U65 | 0.9093 (n=2359) | 0.9177 (n=2344) | 0.9151 (n=1649) |
| T_O45 | 0.8885 (n=2359) | 0.9125 (n=2344) | 0.8896 (n=1649) |
| TEAM_U85 | 0.8855 (n=4718) | 0.8936 (n=4688) | 0.8942 (n=3298) |
| TEAM_O05 | 0.9362 (n=4718) | 0.9349 (n=4688) | 0.9275 (n=3298) |
| FAV_P35 | 0.8559 (n=2359) | 0.8498 (n=2344) | 0.8393 (n=1649) |

- Cross-check against CLA-046 pooled 2021-2025 base rates: T_U65 0.9139 (CLA-046 91.2%), TEAM_U85 0.8907 (89.4%), TEAM_O05 0.9335 (93.4%), FAV_P35 0.8493 (84.8%), T_O45 0.8977 (88.0%).

Subgroup base hit rates for main booster cells (pooled 2023-2025):

**T_U55**

- Park factor: pitcher_park(<0.95) n=1592 hit=0.8813 CI=[0.8645, 0.8963] blowup=0.1187; neutral(0.95-1.05) n=3787 hit=0.8849 CI=[0.8743, 0.8946] blowup=0.1151; hitter_park(>1.05) n=973 hit=0.8798 CI=[0.8578, 0.8987] blowup=0.1202
- Temperature: cold(<-8F) n=705 hit=0.8908 CI=[0.8656, 0.9117] blowup=0.1092; normal n=3450 hit=0.8829 CI=[0.8717, 0.8932] blowup=0.1171; hot(>8F) n=2197 hit=0.8812 CI=[0.8670, 0.8941] blowup=0.1188
- Wind/dome: calm/other n=2125 hit=0.8946 CI=[0.8808, 0.9069] blowup=0.1054; dome n=1154 hit=0.8700 CI=[0.8494, 0.8882] blowup=0.1300; wind_in>=3mph n=1118 hit=0.8855 CI=[0.8655, 0.9029] blowup=0.1145; wind_out>=3mph n=1955 hit=0.8772 CI=[0.8619, 0.8910] blowup=0.1228
- Starter prior HR+BB: low n=259 hit=0.8919 CI=[0.8482, 0.9241] blowup=0.1081; mid n=4908 hit=0.8810 CI=[0.8717, 0.8898] blowup=0.1190; high n=1185 hit=0.8903 CI=[0.8712, 0.9068] blowup=0.1097
- Bullpen prior 3-day pitch load: low(<=1) n=89 hit=0.8876 CI=[0.8054, 0.9378] blowup=0.1124; mid(2-80) n=173 hit=0.8902 CI=[0.8348, 0.9286] blowup=0.1098; high(>80) n=6090 hit=0.8829 CI=[0.8746, 0.8908] blowup=0.1171

**T_U65**

- Park factor: pitcher_park(<0.95) n=1592 hit=0.9171 CI=[0.9025, 0.9296] blowup=0.0829; neutral(0.95-1.05) n=3787 hit=0.9144 CI=[0.9051, 0.9229] blowup=0.0856; hitter_park(>1.05) n=973 hit=0.9065 CI=[0.8865, 0.9232] blowup=0.0935
- Temperature: cold(<-8F) n=705 hit=0.9163 CI=[0.8935, 0.9346] blowup=0.0837; normal n=3450 hit=0.9145 CI=[0.9047, 0.9234] blowup=0.0855; hot(>8F) n=2197 hit=0.9122 CI=[0.8996, 0.9233] blowup=0.0878
- Wind/dome: calm/other n=2125 hit=0.9219 CI=[0.9097, 0.9325] blowup=0.0781; dome n=1154 hit=0.9038 CI=[0.8854, 0.9195] blowup=0.0962; wind_in>=3mph n=1118 hit=0.9159 CI=[0.8982, 0.9308] blowup=0.0841; wind_out>=3mph n=1955 hit=0.9100 CI=[0.8965, 0.9219] blowup=0.0900
- Starter prior HR+BB: low n=259 hit=0.9266 CI=[0.8883, 0.9525] blowup=0.0734; mid n=4908 hit=0.9124 CI=[0.9042, 0.9200] blowup=0.0876; high n=1185 hit=0.9173 CI=[0.9002, 0.9317] blowup=0.0827
- Bullpen prior 3-day pitch load: low(<=1) n=89 hit=0.9101 CI=[0.8325, 0.9537] blowup=0.0899; mid(2-80) n=173 hit=0.9422 CI=[0.8969, 0.9683] blowup=0.0578; high(>80) n=6090 hit=0.9131 CI=[0.9058, 0.9200] blowup=0.0869

**T_O45**

- Park factor: pitcher_park(<0.95) n=1592 hit=0.9177 CI=[0.9032, 0.9302] blowup=0.0823; neutral(0.95-1.05) n=3787 hit=0.8983 CI=[0.8883, 0.9076] blowup=0.1017; hitter_park(>1.05) n=973 hit=0.8623 CI=[0.8392, 0.8825] blowup=0.1377
- Temperature: cold(<-8F) n=705 hit=0.9121 CI=[0.8889, 0.9308] blowup=0.0879; normal n=3450 hit=0.8986 CI=[0.8880, 0.9082] blowup=0.1014; hot(>8F) n=2197 hit=0.8917 CI=[0.8780, 0.9040] blowup=0.1083
- Wind/dome: calm/other n=2125 hit=0.8960 CI=[0.8823, 0.9083] blowup=0.1040; dome n=1154 hit=0.9021 CI=[0.8836, 0.9179] blowup=0.0979; wind_in>=3mph n=1118 hit=0.8900 CI=[0.8703, 0.9070] blowup=0.1100; wind_out>=3mph n=1955 hit=0.9013 CI=[0.8873, 0.9137] blowup=0.0987
- Starter prior HR+BB: low n=259 hit=0.9266 CI=[0.8883, 0.9525] blowup=0.0734; mid n=4908 hit=0.8983 CI=[0.8896, 0.9065] blowup=0.1017; high n=1185 hit=0.8886 CI=[0.8694, 0.9053] blowup=0.1114
- Bullpen prior 3-day pitch load: low(<=1) n=89 hit=0.9438 CI=[0.8751, 0.9758] blowup=0.0562; mid(2-80) n=173 hit=0.9075 CI=[0.8551, 0.9423] blowup=0.0925; high(>80) n=6090 hit=0.8967 CI=[0.8888, 0.9041] blowup=0.1033

**TEAM_U85**

- Park factor: pitcher_park(<0.95) n=3184 hit=0.9073 CI=[0.8968, 0.9169] blowup=0.0927; neutral(0.95-1.05) n=7574 hit=0.8909 CI=[0.8837, 0.8978] blowup=0.1091; hitter_park(>1.05) n=1946 hit=0.8628 CI=[0.8468, 0.8774] blowup=0.1372
- Temperature: cold(<-8F) n=1410 hit=0.9121 CI=[0.8961, 0.9257] blowup=0.0879; normal n=6900 hit=0.8939 CI=[0.8864, 0.9010] blowup=0.1061; hot(>8F) n=4394 hit=0.8789 CI=[0.8689, 0.8882] blowup=0.1211
- Wind/dome: calm/other n=4250 hit=0.8941 CI=[0.8845, 0.9030] blowup=0.1059; dome n=2308 hit=0.8895 CI=[0.8761, 0.9017] blowup=0.1105; wind_in>=3mph n=2236 hit=0.8976 CI=[0.8843, 0.9095] blowup=0.1024; wind_out>=3mph n=3910 hit=0.8839 CI=[0.8735, 0.8936] blowup=0.1161
- Starter prior HR+BB: low n=1393 hit=0.9067 CI=[0.8903, 0.9209] blowup=0.0933; mid n=8134 hit=0.8897 CI=[0.8827, 0.8963] blowup=0.1103; high n=3177 hit=0.8864 CI=[0.8749, 0.8969] blowup=0.1136
- Bullpen prior 3-day pitch load: low(<=1) n=180 hit=0.9111 CI=[0.8605, 0.9445] blowup=0.0889; mid(2-80) n=731 hit=0.9001 CI=[0.8763, 0.9198] blowup=0.0999; high(>80) n=11793 hit=0.8898 CI=[0.8841, 0.8954] blowup=0.1102

**FAV_P35**

- Park factor: pitcher_park(<0.95) n=1592 hit=0.8624 CI=[0.8446, 0.8785] blowup=0.1376; neutral(0.95-1.05) n=3787 hit=0.8484 CI=[0.8367, 0.8595] blowup=0.1516; hitter_park(>1.05) n=973 hit=0.8314 CI=[0.8066, 0.8537] blowup=0.1686
- Temperature: cold(<-8F) n=705 hit=0.8539 CI=[0.8259, 0.8781] blowup=0.1461; normal n=3450 hit=0.8536 CI=[0.8414, 0.8650] blowup=0.1464; hot(>8F) n=2197 hit=0.8411 CI=[0.8253, 0.8558] blowup=0.1589
- Wind/dome: calm/other n=2125 hit=0.8447 CI=[0.8287, 0.8595] blowup=0.1553; dome n=1154 hit=0.8562 CI=[0.8347, 0.8752] blowup=0.1438; wind_in>=3mph n=1118 hit=0.8569 CI=[0.8351, 0.8762] blowup=0.1431; wind_out>=3mph n=1955 hit=0.8460 CI=[0.8294, 0.8614] blowup=0.1540
- Starter prior HR+BB: low n=259 hit=0.8185 CI=[0.7671, 0.8607] blowup=0.1815; mid n=4908 hit=0.8513 CI=[0.8410, 0.8609] blowup=0.1487; high n=1185 hit=0.8481 CI=[0.8265, 0.8674] blowup=0.1519
- Bullpen prior 3-day pitch load: low(<=1) n=89 hit=0.8764 CI=[0.7921, 0.9296] blowup=0.1236; mid(2-80) n=173 hit=0.8671 CI=[0.8084, 0.9098] blowup=0.1329; high(>80) n=6090 hit=0.8484 CI=[0.8392, 0.8572] blowup=0.1516

## 3. Price gate (mandatory, coarse)

- **Price gate verdict: FAIL (no real alternate prices).** Historical MLB alternate total, team-total and run-line prices do not exist locally; `data/odds_api_historical/event_odds` has sport dirs ["sport=nba", "sport=ncaab", "sport=ncaaf", "sport=nfl", "sport=nhl"] (has_mlb=False); `data/odds_hist.db` (read-only ?mode=ro) has MLB rows=0; `fs_parlay_legs.parquet` MLB rows=0; the 2026 MLB Kalshi panel is `KXMLBKS` strikeout props only (31,815 rows; no KXMLBTOTAL/KXMLBSPREAD/KXMLBGAME quotes stored); Dec-2026 `quote_time_log` has MLB legs=0.
- **Consequence:** every cell below is outcome base rates only. Mean side ask, hit minus ask, exact ceil taker fee and fee-adjusted taker ROI are **not estimable** (reported as null / N/A). No maker-ROI claim (shadow_sim MLB rows=0). A price-matched placebo cell from the same sport/market/price band is **NOT APPLICABLE**; an outcome-only random-veto matched-retention placebo is shown instead as a descriptive check.

## 4. Booster accounting: base hit rate, fees/ask (price-gated), and veto blowup rates

Columns: n, games, ET dates, hit rate (Wilson 95% CI), mean ask / hit-ask / exact ceil fee / fee-adjusted taker ROI (all N/A: no real alternate price), blowup rate unvetoed, and OOS composite-veto blowup rate with retention and random-veto placebo mean. Veto thresholds are selected on the training seasons only (tail direction and threshold chosen to minimize train blowup rate with veto share <= 35% and >= 50 kept).

| fold | cell | n | games | dates | hit | CI | mean ask | hit-ask | fee | ROI | blowup | veto park | veto weather | veto starter | veto bpen | veto ump | veto comp | comp ret | rand placebo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F1_TEST_2024 | T_U35 | 2344 | 2344 | 184 | 0.7931 | [0.7762, 0.8090] | N/A | N/A | N/A | N/A | 0.2069 | 0.2158 | 0.2037 | 0.2119 | 0.2085 | 0.2057 | 0.2002 | 0.7521 | 0.2071 |
| F2_TEST_2025 | T_U35 | 1649 | 1649 | 140 | 0.7944 | [0.7742, 0.8132] | N/A | N/A | N/A | N/A | 0.2056 | 0.2049 | 0.2002 | 0.2069 | 0.2000 | 0.1935 | 0.1912 | 0.4948 | 0.2057 |
| ALL_2023_25 | T_U35 | 6352 | 6352 | 506 | 0.7876 | [0.7774, 0.7975] | N/A | N/A | N/A | N/A | 0.2124 | - | - | - | - | - | - | - | - |
| F1_TEST_2024 | T_U45 | 2344 | 2344 | 184 | 0.8490 | [0.8339, 0.8629] | N/A | N/A | N/A | N/A | 0.1510 | 0.1545 | 0.1436 | 0.1582 | 0.1543 | 0.1454 | 0.1474 | 0.8336 | 0.1512 |
| F2_TEST_2025 | T_U45 | 1649 | 1649 | 140 | 0.8496 | [0.8315, 0.8660] | N/A | N/A | N/A | N/A | 0.1504 | 0.1493 | 0.1459 | 0.1496 | 0.1496 | 0.1380 | 0.1373 | 0.4948 | 0.1504 |
| ALL_2023_25 | T_U45 | 6352 | 6352 | 506 | 0.8429 | [0.8337, 0.8516] | N/A | N/A | N/A | N/A | 0.1571 | - | - | - | - | - | - | - | - |
| F1_TEST_2024 | T_U55 | 2344 | 2344 | 184 | 0.8895 | [0.8762, 0.9016] | N/A | N/A | N/A | N/A | 0.1105 | 0.1143 | 0.1092 | 0.1144 | 0.1131 | 0.1071 | 0.1073 | 0.8746 | 0.1100 |
| F2_TEST_2025 | T_U55 | 1649 | 1649 | 140 | 0.8866 | [0.8704, 0.9010] | N/A | N/A | N/A | N/A | 0.1134 | 0.1149 | 0.1101 | 0.1137 | 0.1105 | 0.1043 | 0.1029 | 0.4948 | 0.1126 |
| ALL_2023_25 | T_U55 | 6352 | 6352 | 506 | 0.8832 | [0.8751, 0.8909] | N/A | N/A | N/A | N/A | 0.1168 | - | - | - | - | - | - | - | - |
| F1_TEST_2024 | T_U65 | 2344 | 2344 | 184 | 0.9177 | [0.9058, 0.9281] | N/A | N/A | N/A | N/A | 0.0823 | 0.0846 | 0.0832 | 0.0824 | 0.0836 | 0.0865 | 0.0795 | 0.8746 | 0.0823 |
| F2_TEST_2025 | T_U65 | 1649 | 1649 | 140 | 0.9151 | [0.9007, 0.9276] | N/A | N/A | N/A | N/A | 0.0849 | 0.0836 | 0.0785 | 0.0855 | 0.0823 | 0.0812 | 0.0723 | 0.4948 | 0.0847 |
| ALL_2023_25 | T_U65 | 6352 | 6352 | 506 | 0.9139 | [0.9067, 0.9205] | N/A | N/A | N/A | N/A | 0.0861 | - | - | - | - | - | - | - | - |
| F1_TEST_2024 | T_O45 | 2344 | 2344 | 184 | 0.9125 | [0.9004, 0.9233] | N/A | N/A | N/A | N/A | 0.0875 | 0.0751 | 0.0826 | 0.0797 | 0.0915 | 0.0779 | 0.0790 | 0.7935 | 0.0876 |
| F2_TEST_2025 | T_O45 | 1649 | 1649 | 140 | 0.8896 | [0.8736, 0.9039] | N/A | N/A | N/A | N/A | 0.1104 | 0.0959 | 0.1151 | 0.1077 | 0.1119 | 0.1043 | 0.1015 | 0.5555 | 0.1098 |
| ALL_2023_25 | T_O45 | 6352 | 6352 | 506 | 0.8977 | [0.8900, 0.9049] | N/A | N/A | N/A | N/A | 0.1023 | - | - | - | - | - | - | - | - |
| F1_TEST_2024 | TEAM_U85 | 4688 | 2344 | 184 | 0.8936 | [0.8844, 0.9021] | N/A | N/A | N/A | N/A | 0.1064 | 0.0998 | 0.1032 | 0.1079 | 0.1072 | 0.1041 | 0.0970 | 0.7521 | 0.1066 |
| F2_TEST_2025 | TEAM_U85 | 3298 | 1649 | 140 | 0.8942 | [0.8832, 0.9042] | N/A | N/A | N/A | N/A | 0.1058 | 0.1014 | 0.0951 | 0.1084 | 0.1052 | 0.1013 | 0.0852 | 0.4948 | 0.1061 |
| ALL_2023_25 | TEAM_U85 | 12704 | 6352 | 506 | 0.8907 | [0.8852, 0.8961] | N/A | N/A | N/A | N/A | 0.1093 | - | - | - | - | - | - | - | - |
| F1_TEST_2024 | TEAM_O05 | 4688 | 2344 | 184 | 0.9349 | [0.9275, 0.9417] | N/A | N/A | N/A | N/A | 0.0651 | 0.0635 | 0.0611 | 0.0637 | 0.0659 | 0.0653 | 0.0653 | 0.8238 | 0.0651 |
| F2_TEST_2025 | TEAM_O05 | 3298 | 1649 | 140 | 0.9275 | [0.9182, 0.9359] | N/A | N/A | N/A | N/A | 0.0725 | 0.0693 | 0.0692 | 0.0681 | 0.0741 | 0.0692 | 0.0694 | 0.8472 | 0.0725 |
| ALL_2023_25 | TEAM_O05 | 12704 | 6352 | 506 | 0.9335 | [0.9290, 0.9377] | N/A | N/A | N/A | N/A | 0.0665 | - | - | - | - | - | - | - | - |
| F1_TEST_2024 | FAV_P35 | 2344 | 2344 | 184 | 0.8498 | [0.8348, 0.8637] | N/A | N/A | N/A | N/A | 0.1502 | 0.1454 | 0.1425 | 0.1442 | 0.1502 | 0.1515 | 0.1578 | 0.7082 | 0.1500 |
| F2_TEST_2025 | FAV_P35 | 1649 | 1649 | 140 | 0.8393 | [0.8208, 0.8562] | N/A | N/A | N/A | N/A | 0.1607 | 0.1600 | 0.1560 | 0.1685 | 0.1708 | 0.1638 | 0.1532 | 0.4948 | 0.1603 |
| ALL_2023_25 | FAV_P35 | 6352 | 6352 | 506 | 0.8493 | [0.8403, 0.8579] | N/A | N/A | N/A | N/A | 0.1507 | - | - | - | - | - | - | - | - |

Vetoed cell vs unvetoed / placebo comparison: for each cell and fold the vetoed blowup rate should be compared with (a) the same unvetoed cell and (b) the random-veto matched-retention placebo mean (last column). A real price-matched placebo is not applicable because no MLB alternate price band exists.

## 5. Walk-forward veto tests (blowup-rate reduction, OOS)

- Veto tests: 8 cells x 6 veto families x 2 folds = 96 formal tests; BH q<=0.05 passing cells/folds: {"T_U35": [], "T_U45": [], "T_U55": [], "T_U65": [], "T_O45": [], "TEAM_U85": ["F2"], "TEAM_O05": [], "FAV_P35": []}; cells passing in both folds: [].
| fold | cell | veto | dir | thr | ret | blow all | blow kept | delta | CI gid | CI date | p | q_BH | placebo p |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F2 | TEAM_U85 | composite | high | 0.3525 | 0.495 | 0.1058 | 0.0852 | -0.0207 | [-0.0314, -0.0095] | [-0.0316, -0.0095] | 0.0010 | 0.0393 | 0.0033 |
| F1 | TEAM_U85 | composite | high | 0.5113 | 0.752 | 0.1064 | 0.0970 | -0.0094 | [-0.0147, -0.0039] | [-0.0146, -0.0043] | 0.0020 | 0.0590 | 0.0033 |
| F2 | TEAM_U85 | weather | high | 8.5000 | 0.711 | 0.1058 | 0.0951 | -0.0107 | [-0.0185, -0.0033] | [-0.0178, -0.0037] | 0.0040 | 0.0944 | 0.0033 |
| F1 | T_O45 | composite | high | 0.6704 | 0.794 | 0.0875 | 0.0790 | -0.0084 | [-0.0153, -0.0023] | [-0.0150, -0.0023] | 0.0130 | 0.2359 | 0.0033 |
| F2 | T_O45 | park | high | 1.0108 | 0.664 | 0.1104 | 0.0959 | -0.0145 | [-0.0261, -0.0033] | [-0.0251, -0.0034] | 0.0140 | 0.2359 | 0.0033 |
| F1 | T_O45 | park | high | 1.0085 | 0.631 | 0.0875 | 0.0751 | -0.0124 | [-0.0219, -0.0032] | [-0.0217, -0.0028] | 0.0180 | 0.2490 | 0.0066 |
| F1 | T_O45 | starter | high | 0.1126 | 0.770 | 0.0875 | 0.0797 | -0.0077 | [-0.0150, -0.0014] | [-0.0144, -0.0013] | 0.0190 | 0.2490 | 0.0166 |
| F1 | T_U45 | starter | high | 0.1148 | 0.828 | 0.1510 | 0.1582 | 0.0072 | [0.0012, 0.0134] | [0.0005, 0.0134] | 0.0280 | 0.3302 | 0.9867 |
| F1 | TEAM_O05 | weather | low | -1.5000 | 0.811 | 0.0651 | 0.0611 | -0.0040 | [-0.0076, -0.0005] | [-0.0079, -0.0004] | 0.0320 | 0.3342 | 0.0100 |
| F1 | T_U35 | park | high | 1.0361 | 0.765 | 0.2069 | 0.2158 | 0.0089 | [0.0001, 0.0176] | [0.0001, 0.0176] | 0.0500 | 0.4212 | 0.9734 |
| F1 | T_O45 | ump | high | 0.3013 | 0.553 | 0.0875 | 0.0779 | -0.0096 | [-0.0204, 0.0009] | [-0.0201, 0.0007] | 0.0730 | 0.4531 | 0.0399 |
| F2 | T_U65 | composite | high | 0.3525 | 0.495 | 0.0849 | 0.0723 | -0.0126 | [-0.0257, 0.0009] | [-0.0256, 0.0006] | 0.0690 | 0.4531 | 0.0465 |
| F1 | FAV_P35 | composite | low | -0.6906 | 0.708 | 0.1502 | 0.1578 | 0.0077 | [-0.0012, 0.0170] | [-0.0014, 0.0165] | 0.0970 | 0.5164 | 0.9568 |
| F1 | FAV_P35 | park | high | 1.0516 | 0.866 | 0.1502 | 0.1454 | -0.0048 | [-0.0110, 0.0010] | [-0.0111, 0.0006] | 0.1019 | 0.5164 | 0.0565 |
| F1 | FAV_P35 | weather | high | 6.5000 | 0.641 | 0.1502 | 0.1425 | -0.0077 | [-0.0182, 0.0025] | [-0.0193, 0.0027] | 0.1619 | 0.5164 | 0.1030 |
| F2 | FAV_P35 | bpen | low | 134.5000 | 0.664 | 0.1607 | 0.1708 | 0.0101 | [-0.0024, 0.0220] | [-0.0012, 0.0223] | 0.1129 | 0.5164 | 0.9269 |
| F2 | FAV_P35 | starter | low | 0.0986 | 0.698 | 0.1607 | 0.1685 | 0.0078 | [-0.0033, 0.0195] | [-0.0026, 0.0185] | 0.1599 | 0.5164 | 0.9169 |
| F2 | TEAM_O05 | composite | low | -0.6847 | 0.847 | 0.0725 | 0.0694 | -0.0030 | [-0.0068, 0.0007] | [-0.0073, 0.0010] | 0.1349 | 0.5164 | 0.0797 |

The table shows the 18 smallest BH q values; all 96 veto tests and the full per-cell/family results are in the JSON.

- **Interpretation:** the only veto test passing global BH q<=0.05 is the TEAM_U85 composite rule in F2 (blowup 0.1058 -> 0.0852, delta -0.0207, CI gid [-0.0314, -0.0095], q=0.0393, random-veto placebo p=0.0033). In F1 the same rule gives delta -0.0094 (q=0.0590). No cell passes in both folds at BH q<=0.05, so no DEPLOYABLE FIX is claimed; with no real alternate prices the outcome-only risk gain cannot be converted to ROI.

## 6. Score tests vs B1_market_close and new-candidate feature discovery (WF OOS)

- **B1_market_close baseline:** Student-t residual centered at the real-vig SBR closing total, fitted on training seasons only; extreme-cushion rungs at under cushions {3.5,4.5,5.5,6.5} and over cushion 4.5. Composite shift-t model shifts the residual location by the equal-weight park/weather/starter/bullpen/offense/umpire blowup score fitted on train only.

| fold | cell/grid | n | games | dBrier | dLogLoss | CI dBrier gid | CI dLL gid | p_joint |
|---|---|---|---|---|---|---|---|---|
| F1 | POOLED_GRID | 11720 | 2344 | 0.00002 | 0.00013 | [-0.00006, 0.00010] | [-0.00017, 0.00043] | 0.6527 |
| F1 | T_U35 | 2344 |  | -0.00025 | -0.00084 | - | - | 0.0430 |
| F1 | T_U45 | 2344 |  | -0.00015 | -0.00066 | - | - | 0.0340 |
| F1 | T_U55 | 2344 |  | -0.00005 | -0.00033 | - | - | 0.0690 |
| F1 | T_U65 | 2344 |  | 0.00002 | 0.00018 | - | - | 0.2399 |
| F1 | T_O45 | 2344 |  | 0.00054 | 0.00228 | - | - | 0.0010 |
| F2 | POOLED_GRID | 8245 | 1649 | -0.00002 | 0.00002 | [-0.00008, 0.00004] | [-0.00022, 0.00024] | 0.9085 |
| F2 | T_U35 | 1649 |  | -0.00017 | -0.00057 | - | - | 0.0730 |
| F2 | T_U45 | 1649 |  | -0.00008 | -0.00035 | - | - | 0.1129 |
| F2 | T_U55 | 1649 |  | -0.00001 | -0.00003 | - | - | 0.7586 |
| F2 | T_U65 | 1649 |  | 0.00006 | 0.00061 | - | - | 0.0010 |
| F2 | T_O45 | 1649 |  | 0.00009 | 0.00043 | - | - | 0.1479 |

- **Score test interpretation:** the pooled extreme-cushion grid does not improve on B1_market_close (F1 dBrier +0.00002, p=0.65; F2 dBrier -0.00002, p=0.91). The two BH-significant per-cell score differences are adverse: T_O45 F1 dBrier +0.00054 (q=0.039) and T_U65 F2 dBrier +0.00006 (q=0.039). Available-fold verdict is NO EDGE.

**New candidate variables (5 invented from local PBP/box tables), strictly WF OOS:**

| candidate | fold | beta | dBrier | dLogLoss | CI dBrier gid | CI dLL gid | p_joint |
|---|---|---|---|---|---|---|---|
| sp_hr_bb_prior | F1 | -0.0600 | -0.00005 | -0.00019 | [-0.00014, 0.00004] | [-0.00055, 0.00019] | 0.3248 |
| sp_pitch_load_prior | F1 | -0.0049 | 0.00001 | 0.00009 | [-0.00006, 0.00008] | [-0.00018, 0.00036] | 0.7786 |
| ump_run_resid_prior | F1 | 0.0515 | -0.00005 | -0.00020 | [-0.00015, 0.00006] | [-0.00062, 0.00023] | 0.3648 |
| bpen_hr_rate_prior | F1 | -0.0132 | 0.00000 | 0.00006 | [-0.00007, 0.00008] | [-0.00022, 0.00035] | 0.9185 |
| team_err_prior | F1 | -0.1043 | 0.00001 | 0.00012 | [-0.00011, 0.00013] | [-0.00039, 0.00064] | 0.8916 |
| sp_hr_bb_prior | F2 | -0.1456 | 0.00006 | 0.00037 | [-0.00011, 0.00024] | [-0.00047, 0.00121] | 0.5057 |
| sp_pitch_load_prior | F2 | 0.0531 | -0.00005 | -0.00015 | [-0.00013, 0.00003] | [-0.00047, 0.00018] | 0.3928 |
| ump_run_resid_prior | F2 | 0.0764 | -0.00013 | -0.00052 | [-0.00025, -0.00001] | [-0.00108, 0.00002] | 0.0670 |
| bpen_hr_rate_prior | F2 | -0.0284 | -0.00003 | -0.00009 | [-0.00010, 0.00004] | [-0.00036, 0.00018] | 0.5717 |
| team_err_prior | F2 | -0.0910 | -0.00006 | -0.00013 | [-0.00018, 0.00007] | [-0.00072, 0.00043] | 0.6457 |

- Candidate list: `sp_hr_bb_prior` = starter prior 8-start (HR+BB)/BF, both starters; `sp_pitch_load_prior` = starter prior 2-start mean pitch count, both starters; `ump_run_resid_prior` = home-plate umpire prior shrunk run residual vs close; `bpen_hr_rate_prior` = bullpen prior 3-day HR/BF allowed, both bullpens; `team_err_prior` = team prior 15-game errors/game, both teams.
- **Feature discovery result:** 0 of 5 new candidates pass both folds or BH q<=0.05; smallest raw p=0.067 (umpire prior run residual, F2, dBrier -0.00013); all betas are tiny and signs are inconsistent across folds.

## 7. F3 Dec-2026 real-ask coverage and 2026 MLB Kalshi panel

- **Dec-2026 quote_time_log:** files=544, rows=3,125,146, unique legs=69,693, ET dates=26 (2026-12-03 00:00:00..2026-12-28 00:00:00); results.jsonl rows=31,540; MLB rows=0, MLB legs=0; Nov 28-29 rows=0. Multi-sport coverage gate (15+ ET dates, 23k+ legs)=True; MLB coverage gate=False.
- **2026 MLB Kalshi panel:** `fbq529_work/kalshi_k_quotes.parquet` rows=31,815, series={"KXMLBKS": 31815} (strikeout props only=True); no 2026 total/run-line quote panel exists on the box.
- **F3 verdict:** INCONCLUSIVE for MLB real-ask ROI/EDGE (0 MLB legs; offseason; rookie 2027 Opening Day Mar 24 2027).

## 8. Frozen evaluator + blind recompute (F2 2025 primary cell T_U55)

- Variant `F2_MLB_TOTAL_UNDER_C55_SHIFT_T` rows=1649; frozen metrics: {"n": 1649, "brier": 0.10127078620888166, "brier_model": 0.10127078620888166, "brier_market": 0.10127855558472748, "brier_skill_vs_market": 7.671294086852853e-05, "log_loss": 0.35792886892501263, "ece_10bin": 0.02491335965505057, "roi_pre_fee": -0.028044286297559874, "roi_post_fee": -0.03766761019560382, "hit_rate": 0.8865979381443299, "p_value_roi_post_fee_le0": 1.0}.
- Blind recompute: {"result": "PROMOTE_OK", "label_sanity": "SKIPPED", "label_sanity_code": null, "label_check": {"label_sanity": "SKIPPED", "label_sanity_code": null, "promotion": null, "n": 1649, "checked": false, "corr": -0.0018620439957169447, "brier": 0.10127855558472748, "brier_inverse": 0.7387741978004282, "std_p_mkt": 0.008260504456880056, "diagnostic": "label sanity not checked: n=1649, std(p_mkt)=0.008261 (requires n >= 30 and std > 0.02)", "groups": []}, "reproduction_ok": true, "promotion_edge": "PASS", "brier_skill_vs_market": 7.671294086852853e-05, "tol": 0.01, "n_recomputed": 1649, "split": {"stat.
- Note: `p_market` is the B1_market_close model probability (not a real ask), so the frozen roi_* values are calibration diagnostics only and are not a tradable ROI claim. The temporary prediction CSV/JSON was deleted after evaluation per disk hygiene (verdict is not EDGE).

## 9. Forward-capture checklist for 2027 Kalshi MLB totals / run lines (specification only)

1. **Series/endpoints (verify live before capture; do not start capture in this study):** confirm Kalshi MLB game series `KXMLBTOTAL` (game total ladder), `KXMLBSPREAD` (run-line/spread ladder with alternates) and `KXMLBGAME` (moneyline) via metadata endpoints; record exact ticker format, strike_type, floor_strike, yes_sub_title and settlement rules.
2. **Snapshot cadence (pregame only):** capture all resting quotes at T-24h, T-6h, T-1h, T-10m and T-1m before first pitch, plus first/last pregame quote; reject any row with quote_ts >= game_start_utc; keep every snapshot (not only the last).
3. **Required fields per leg-snapshot:** ticker, event_ticker, series, game_start_utc, slate_date_ET, home/away team codes, rung/floor_strike, side (YES/NO or Over/Under), bid, ask, spread, last, volume, open_interest, quote_ts, source; plus final scores (home/away, innings, postponed/suspended flag).
4. **ET joins & settlement:** convert game_start_utc to America/New_York for slate_date; settle total rungs against official final total (extra innings included; shortened/suspended games flagged) and run-line rungs against official final margin; X.5 rungs have no pushes; never slice raw UTC date strings.
5. **Filters & fee math:** primary spread <= 0.05 (sensitivity <= 0.06); require a live two-sided pregame quote; compute exact ceil fee = ceil(7 * ask * (1 - ask) * 100)/100; exclude DNP/unsettled; never use translated_main_fair or fair==ask synthetic rows; report real asks only.
6. **Coverage & pre-registration:** target 2027 Opening Day Mar 24 2027; require >= 15 ET dates and >= 1,000 settled MLB total/run-line legs per cell family (and >= 50 bets per cell) for F3; pre-register cells (Under cushion 5.5/6.5, team Under 8.5, favorite +3.5) and freeze the 2023-2025 veto thresholds before any 2027 game; zero refit in F3.
7. **Backfill bridge:** request the Odds API historical 2026 game lines with alternate totals/spreads and team totals (CLA-046 §5 spec) to populate the missing 2026 price panel before 2027; store derived parquet under `research/freebuff_runs/` only.
8. **Maker rule:** any future maker-ROI claim must run `maker_fill_simulator.py` against `fbq404_work/shadow_sim.parquet` with strict fill-conditional `min ask <= L` simulation (currently zero MLB rows); until then make no maker claim.

## 10. Verdict rationale and limitations

- **Verdict: INCONCLUSIVE** (EDGE=False, DEPLOYABLE_FIX=False). The price gate fails because no real historical or Dec-2026 MLB alternate total, team-total or run-line asks exist; the outcome base-rate and veto analysis cannot be converted into ROI, and the dual-baseline rule (B1_market_close + Kalshi mid) cannot be satisfied for MLB game lines. F3 Dec-2026 has zero MLB legs (offseason), so F3 is INCONCLUSIVE.
- Closing totals already embed park, weather, probable starters and bullpen quality (consistent with FBQ-530/CLA-121): the composite shift-t does not beat B1_market_close on the pooled extreme-cushion grid, and 0 of 5 new candidate variables pass BH/Holm. The one favorable outcome-only signal is the TEAM_U85 composite veto (F2 blowup -2.07pp, q=0.039; F1 -0.94pp, q=0.059), which does not pass in both folds and has no price basis.
- Data limitations: 2025 SBR odds/statcast stop on 2025-08-16; no 2026 MLB closing totals locally; no team-total or alternate prices; `consensus_spread` in the parent panel is book-to-book total dispersion, not a run line, so favorite identity comes from CLA-046 clean moneyline/run-line data; weather is first-pitch observed weather; bullpen/umpire priors are proxies from local box/line-score data.
- No live wiring, no bets, no API calls, no SQLite writes, no secrets, no git push. All outputs stay under `research/freebuff_runs/`.

_Generated: 2026-12-27T09:32:22.086379+00:00; runtime 24.3s._