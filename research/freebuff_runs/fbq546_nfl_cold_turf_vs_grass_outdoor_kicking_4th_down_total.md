# FBQ-546: NFL Freezing-Temp (<32F) + Wind-Adjusted Kicking-Range Shrinkage -> 4th-Down Go-Rate Spike, Red-Zone TD Shift & Alt-Total Variance

**Verdict: NO EDGE**  (EDGE=False, DEPLOYABLE FIX=False; research only, zero live wiring, zero SQLite opened)

## Pass/Fail Gate

| Gate | Result | Evidence |
|---|---|---|
| Beats `B1_market_close` F1 & F2 OOS Brier/log-loss (CI, BH q<=0.05) | **False** | strict variants {'M_OFFSET': False, 'M_WX': False, 'M_WX_GO': False, 'M_T2735U': False, 'M_LGBM': False}; hist significant cells=0/288 |
| Positive net-of-fee real-ask taker ROI on 15+ ET-date Dec-2026 F3 (CI>0, BH q<=0.05) | **False** | F3 certifiable=False; NFL totals 11 ET dates/37 games; settled 10 dates/34 games; 0 NFL results rows |
| Fill-conditional maker adverse-selection reduction | **Not eligible** | shadow_sim NFL rows=0, matched F3 NFL total tickers=0 |
| **Final verdict** | **NO EDGE** | formal cells=448, BH q<=0.05=0, Holm q<=0.05=0 |

## Coverage & Guardrails

- Historical real-vig panel: 40,220 rows (seasons {2023: 12211, 2024: 13425, 2025: 14584}); 35-70c band 37,257 rows across 561 games and 145 ET dates.
- F1: train 2023 -> test 2024; F2: train 2023-24 -> test 2025; gid overlap 0 / 0; zero translated_main_fair rows; historical ask = real-vig `1/over_decimal`, `B1_market_close` = real-vig consensus_main `market_p`.
- PBP 2023-2026: 186,924 plays, 1079 games; nfl_games REG 2016-2025 for game-total expanding WF.
- Nov 28-29 excluded in F3; ET slate_date from UTC->America/New_York; exact ceil taker fee `ceil(0.07*C*P*(1-P)*100)/100`; DNP/unplayed excluded in F3 outcomes.

## Mechanism Diagnostics

- FG kicking-range shrinkage (fold-train logistic on outdoor PBP 2023-2025, n=2135 attempts, made rate=0.849): estimated equivalent yard loss at 50-yd reference:
  - 22F + 10mph: 1.85 yd; 22F + 15mph: 2.79 yd; 12F + 15mph: 3.70 yd.

| PBP 2023-2025 game-team outcome | Cold+wind mean | Warm/calm mean | Diff | 95% CI (game) | p(<=0) |
|---|---:|---:|---:|---|---:|
| 4th_down_go_opp_territory | 0.4406 | 0.2798 | 0.1608 | [0.0623, 0.2757] | 0.0035 |
| 4th_down_go_20_45_ydline | 0.4167 | 0.3111 | 0.1056 | [-0.0539, 0.3553] | 0.1086 |
| 4th_down_go_short_yardage | 0.8889 | 0.6341 | 0.2548 | [0.1000, 0.3736] | 0.0025 |
| red_zone_td_rate | 0.6578 | 0.5606 | 0.0972 | [-0.0714, 0.2381] | 0.1110 |
| deep_pass_rate | 0.1595 | 0.1705 | -0.0110 | [-0.0645, 0.0630] | 0.6637 |

- 2016-2025 nfl_games expanding WF game-total Gaussian model (train all prior seasons -> test season):

| Test season | n | RMSE market line | RMSE WX model | dLogScore WX vs line | dLogScore noWX vs line |
|---|---:|---:|---:|---:|---:|
| 2020 | 256 | 12.850 | 12.847 | -0.0013 | 0.0003 |
| 2021 | 272 | 13.282 | 13.298 | -0.0008 | -0.0033 |
| 2022 | 271 | 13.228 | 13.304 | -0.0057 | -0.0008 |
| 2023 | 272 | 13.130 | 13.010 | 0.0120 | -0.0002 |
| 2024 | 272 | 12.552 | 12.541 | 0.0053 | 0.0018 |
| 2025 | 272 | 13.186 | 13.102 | 0.0019 | 0.0014 |

- Game-total residual variance (actual total minus closing total_line) in 2016-2025 nfl_games:
  - freeze_lt32_outdoor: n=88, mean_resid=-1.67, var_resid=147.1 (base var=174.3); P(over+10)=0.148, P(under-10)=0.250.
  - wind_ge12_outdoor: n=387, mean_resid=-1.54, var_resid=165.5 (base var=174.2); P(over+10)=0.176, P(under-10)=0.243.
  - freeze_and_wind: n=31, mean_resid=-0.34, var_resid=169.2 (base var=173.6); P(over+10)=0.194, P(under-10)=0.226.

## F1 / F2 Out-of-Sample vs `B1_market_close` (all real-vig rows; 35-70c ROI band)

- `delta = B1 - model`; positive is better. M_OFFSET: market logit recalibration only; M_WX: + base priors + freezing/wind/kicking-shrink; M_WX_GO: + PBP 4th-down/RZ-TD/deep-pass priors; M_T2735U: + creative interactions/composites; M_LGBM: nonlinear anchored on M_T2735U features.

| Fold | Target | Variant | n | dBrier | dBrier CI(gid) | dBrier CI(date) | q_BH(Brier,gid) | dLogLoss(gid) |
|---|---|---|---:|---:|---|---|---:|---:|
| F1 | player_reception_yds_main | M_OFFSET | 2318 | -0.00046 | [-0.00138, 0.00044] | [-0.00148, 0.00056] | 1.0000 | -0.00092 |
| F1 | player_reception_yds_main | M_WX | 2318 | -0.00164 | [-0.00439, 0.00106] | [-0.00440, 0.00138] | 1.0000 | -0.00339 |
| F1 | player_reception_yds_main | M_WX_GO | 2318 | -0.00101 | [-0.00381, 0.00190] | [-0.00389, 0.00213] | 1.0000 | -0.00215 |
| F1 | player_reception_yds_main | M_T2735U | 2318 | -0.00078 | [-0.00367, 0.00226] | [-0.00347, 0.00238] | 1.0000 | -0.00171 |
| F1 | player_reception_yds_main | M_LGBM | 2318 | -0.01645 | [-0.02186, -0.01080] | [-0.02203, -0.01061] | 1.0000 | -0.03424 |
| F1 | player_reception_yds_alt | M_OFFSET | 4417 | -0.00045 | [-0.00128, 0.00040] | [-0.00116, 0.00022] | 1.0000 | -0.00088 |
| F1 | player_reception_yds_alt | M_WX | 4417 | -0.00252 | [-0.00556, 0.00048] | [-0.00528, 0.00022] | 1.0000 | -0.00506 |
| F1 | player_reception_yds_alt | M_WX_GO | 4417 | -0.00081 | [-0.00393, 0.00260] | [-0.00369, 0.00239] | 1.0000 | -0.00166 |
| F1 | player_reception_yds_alt | M_T2735U | 4417 | -0.00062 | [-0.00424, 0.00290] | [-0.00388, 0.00279] | 1.0000 | -0.00138 |
| F1 | player_reception_yds_alt | M_LGBM | 4417 | -0.01417 | [-0.02005, -0.00888] | [-0.02047, -0.00814] | 1.0000 | -0.02955 |
| F1 | player_receptions_main | M_OFFSET | 2151 | -0.00128 | [-0.00215, -0.00041] | [-0.00225, -0.00039] | 1.0000 | -0.00264 |
| F1 | player_receptions_main | M_WX | 2151 | -0.00384 | [-0.00663, -0.00121] | [-0.00702, -0.00091] | 1.0000 | -0.00801 |
| F1 | player_receptions_main | M_WX_GO | 2151 | -0.00419 | [-0.00753, -0.00102] | [-0.00825, -0.00027] | 1.0000 | -0.00900 |
| F1 | player_receptions_main | M_T2735U | 2151 | -0.00429 | [-0.00769, -0.00095] | [-0.00826, -0.00047] | 1.0000 | -0.00917 |
| F1 | player_receptions_main | M_LGBM | 2151 | -0.01867 | [-0.02351, -0.01383] | [-0.02501, -0.01317] | 1.0000 | -0.03922 |
| F1 | player_receptions_alt | M_OFFSET | 1279 | -0.00194 | [-0.00461, 0.00084] | [-0.00516, 0.00115] | 1.0000 | -0.00397 |
| F1 | player_receptions_alt | M_WX | 1279 | -0.00739 | [-0.01310, -0.00159] | [-0.01385, -0.00017] | 1.0000 | -0.01544 |
| F1 | player_receptions_alt | M_WX_GO | 1279 | -0.00884 | [-0.01520, -0.00229] | [-0.01705, -0.00038] | 1.0000 | -0.01918 |
| F1 | player_receptions_alt | M_T2735U | 1279 | -0.01019 | [-0.01715, -0.00281] | [-0.01957, -0.00059] | 1.0000 | -0.02229 |
| F1 | player_receptions_alt | M_LGBM | 1279 | -0.01022 | [-0.01621, -0.00437] | [-0.01613, -0.00416] | 1.0000 | -0.02186 |
| F1 | player_rush_yds_main | M_OFFSET | 1119 | -0.00171 | [-0.00383, 0.00025] | [-0.00465, 0.00066] | 1.0000 | -0.00491 |
| F1 | player_rush_yds_main | M_WX | 1119 | -0.00680 | [-0.01073, -0.00256] | [-0.01126, -0.00250] | 1.0000 | -0.01521 |
| F1 | player_rush_yds_main | M_WX_GO | 1119 | -0.00828 | [-0.01309, -0.00349] | [-0.01343, -0.00359] | 1.0000 | -0.01831 |
| F1 | player_rush_yds_main | M_T2735U | 1119 | -0.00839 | [-0.01361, -0.00369] | [-0.01394, -0.00355] | 1.0000 | -0.01835 |
| F1 | player_rush_yds_main | M_LGBM | 1119 | -0.01998 | [-0.02678, -0.01377] | [-0.02632, -0.01395] | 1.0000 | -0.04183 |
| F1 | player_rush_yds_alt | M_OFFSET | 2141 | -0.00062 | [-0.00240, 0.00120] | [-0.00246, 0.00136] | 1.0000 | -0.00134 |
| F1 | player_rush_yds_alt | M_WX | 2141 | -0.01011 | [-0.01669, -0.00363] | [-0.01680, -0.00433] | 1.0000 | -0.02158 |
| F1 | player_rush_yds_alt | M_WX_GO | 2141 | -0.01037 | [-0.01761, -0.00368] | [-0.01696, -0.00444] | 1.0000 | -0.02245 |
| F1 | player_rush_yds_alt | M_T2735U | 2141 | -0.01251 | [-0.02021, -0.00511] | [-0.01949, -0.00667] | 1.0000 | -0.02767 |
| F1 | player_rush_yds_alt | M_LGBM | 2141 | -0.01349 | [-0.02028, -0.00620] | [-0.02084, -0.00644] | 1.0000 | -0.02814 |
| F2 | player_reception_yds_main | M_OFFSET | 2437 | -0.00029 | [-0.00070, 0.00011] | [-0.00069, 0.00007] | 1.0000 | -0.00061 |
| F2 | player_reception_yds_main | M_WX | 2437 | 0.00089 | [-0.00121, 0.00291] | [-0.00130, 0.00302] | 1.0000 | 0.00175 |
| F2 | player_reception_yds_main | M_WX_GO | 2437 | 0.00067 | [-0.00179, 0.00315] | [-0.00205, 0.00295] | 1.0000 | 0.00128 |
| F2 | player_reception_yds_main | M_T2735U | 2437 | 0.00065 | [-0.00201, 0.00311] | [-0.00202, 0.00299] | 1.0000 | 0.00125 |
| F2 | player_reception_yds_main | M_LGBM | 2437 | -0.01911 | [-0.02446, -0.01397] | [-0.02457, -0.01388] | 1.0000 | -0.03942 |
| F2 | player_reception_yds_alt | M_OFFSET | 5387 | -0.00042 | [-0.00067, -0.00018] | [-0.00066, -0.00018] | 1.0000 | -0.00086 |
| F2 | player_reception_yds_alt | M_WX | 5387 | -0.00117 | [-0.00396, 0.00183] | [-0.00466, 0.00236] | 1.0000 | -0.00268 |
| F2 | player_reception_yds_alt | M_WX_GO | 5387 | -0.00184 | [-0.00592, 0.00180] | [-0.00590, 0.00200] | 1.0000 | -0.00439 |
| F2 | player_reception_yds_alt | M_T2735U | 5387 | -0.00189 | [-0.00599, 0.00192] | [-0.00594, 0.00229] | 1.0000 | -0.00469 |
| F2 | player_reception_yds_alt | M_LGBM | 5387 | -0.02173 | [-0.02707, -0.01643] | [-0.02691, -0.01653] | 1.0000 | -0.04487 |
| F2 | player_receptions_main | M_OFFSET | 2366 | -0.00016 | [-0.00028, -0.00004] | [-0.00026, -0.00005] | 1.0000 | -0.00032 |
| F2 | player_receptions_main | M_WX | 2366 | -0.00027 | [-0.00235, 0.00172] | [-0.00221, 0.00164] | 1.0000 | -0.00064 |
| F2 | player_receptions_main | M_WX_GO | 2366 | -0.00101 | [-0.00362, 0.00176] | [-0.00353, 0.00156] | 1.0000 | -0.00214 |
| F2 | player_receptions_main | M_T2735U | 2366 | -0.00164 | [-0.00450, 0.00113] | [-0.00416, 0.00093] | 1.0000 | -0.00347 |
| F2 | player_receptions_main | M_LGBM | 2366 | -0.02018 | [-0.02511, -0.01550] | [-0.02454, -0.01489] | 1.0000 | -0.04198 |
| F2 | player_receptions_alt | M_OFFSET | 610 | -0.00043 | [-0.00180, 0.00100] | [-0.00186, 0.00088] | 1.0000 | -0.00104 |
| F2 | player_receptions_alt | M_WX | 610 | -0.00618 | [-0.01205, -0.00026] | [-0.01202, -0.00047] | 1.0000 | -0.01299 |
| F2 | player_receptions_alt | M_WX_GO | 610 | -0.00611 | [-0.01307, 0.00065] | [-0.01282, 0.00022] | 1.0000 | -0.01323 |
| F2 | player_receptions_alt | M_T2735U | 610 | -0.00649 | [-0.01398, 0.00064] | [-0.01318, 0.00016] | 1.0000 | -0.01416 |
| F2 | player_receptions_alt | M_LGBM | 610 | -0.01911 | [-0.02802, -0.01017] | [-0.02710, -0.01153] | 1.0000 | -0.04024 |
| F2 | player_rush_yds_main | M_OFFSET | 1177 | 0.00032 | [-0.00115, 0.00182] | [-0.00127, 0.00186] | 1.0000 | 0.00071 |
| F2 | player_rush_yds_main | M_WX | 1177 | -0.00318 | [-0.00656, 0.00011] | [-0.00675, 0.00070] | 1.0000 | -0.00670 |
| F2 | player_rush_yds_main | M_WX_GO | 1177 | -0.00370 | [-0.00781, 0.00048] | [-0.00859, 0.00084] | 1.0000 | -0.00813 |
| F2 | player_rush_yds_main | M_T2735U | 1177 | -0.00397 | [-0.00849, 0.00039] | [-0.00857, 0.00055] | 1.0000 | -0.00860 |
| F2 | player_rush_yds_main | M_LGBM | 1177 | -0.01852 | [-0.02477, -0.01209] | [-0.02478, -0.01195] | 1.0000 | -0.03809 |
| F2 | player_rush_yds_alt | M_OFFSET | 2607 | 0.00018 | [-0.00094, 0.00128] | [-0.00125, 0.00145] | 1.0000 | 0.00036 |
| F2 | player_rush_yds_alt | M_WX | 2607 | -0.00201 | [-0.00680, 0.00266] | [-0.00661, 0.00229] | 1.0000 | -0.00430 |
| F2 | player_rush_yds_alt | M_WX_GO | 2607 | -0.00367 | [-0.00918, 0.00214] | [-0.01010, 0.00284] | 1.0000 | -0.00783 |
| F2 | player_rush_yds_alt | M_T2735U | 2607 | -0.00347 | [-0.00985, 0.00281] | [-0.00991, 0.00312] | 1.0000 | -0.00746 |
| F2 | player_rush_yds_alt | M_LGBM | 2607 | -0.01786 | [-0.02555, -0.01030] | [-0.02584, -0.00948] | 1.0000 | -0.03717 |

- Formal cells: 448 total; BH q<=0.05=0; Holm q<=0.05=0; hist significant cells=0.
- Best Brier delta cell: F2|player_reception_yds_main|M_WX|gid effect=0.00089 q_BH=1.0000.
- Best selection post-fee ROI cell: F2|player_reception_yds_main|M_OFFSET|gid n_sel=1 ROI=+57.38% q_BH=0.0746.

## F3 Dec-2026 Real-Ask Audit (NFL Totals)

- Global `quote_time_log`: 2,951,200 rows, 65,198 tickers, 23 ET dates; Nov 28-29 excluded rows=0; global 15+ dates/23k+ legs gate=True.
- `research/forward_tracker/results.jsonl`: 30,799 rows, 0 NFL rows. NFL totals in quote_time_log: 703 tickers, 37 games, 11 ET dates; entry band rows=557, settled rows=512 (34 games, 10 ET dates).
- Pre-tip weather files cover 6 games (3 settled); settled freezing outdoor games=0. F3 gate certifiable=False.
- F3 real-ask diagnostic (band 35-65c, spread<=0.05, exact ceil taker fee, settled games only):
  - F3_ALL_BAND_TAKER: n=512, games=34, dates=10, hit=0.5098, ROI=-5.50%, CI_gid=[-0.07829580847870568, -0.032585669937420854], CI_date=None.
  - F3_WX_EDGE_0.00: n=54, games=14, dates=7, hit=0.6111, ROI=+26.92%, CI_gid=[-0.2881394824781252, 0.6894270104055127], CI_date=None.
  - F3_WX_EDGE_0.02: n=14, games=4, dates=3, hit=0.7857, ROI=+61.05%, CI_gid=[-0.05660377358490571, 1.1314387211367674], CI_date=None.
  - F3_NOWX_EDGE_0.00: n=23, games=10, dates=7, hit=0.5652, ROI=+18.83%, CI_gid=[-0.5708307786633967, 0.6436206317249824], CI_date=None.
- F3_TOTAL_WX: n=512, dBrier(B1-model)=0.00231, dLogLoss(B1-model)=0.00476.
- F3_TOTAL_NOWX: n=512, dBrier(B1-model)=0.00086, dLogLoss(B1-model)=0.00178.

- F3 gate cannot certify per study rule: NFL totals have 11 ET dates (<15), research/forward_tracker/results.jsonl has 0 NFL rows, and there are 0 settled freezing outdoor games with pre-tip weather. F3 numbers are execution diagnostics only.

## Maker Simulation & Frozen Evaluator

- `maker_fill_simulator.py` (`standardize_shadow_cache`) on `research/freebuff_runs/fbq404_work/shadow_sim.parquet`: 9,989 rows, sports {'NBA': 5536, 'NCAAB': 3889, 'NHL': 564}, NFL rows=0, matched F3 NFL total tickers=0. No maker claim possible.
- `frozen_evaluator.py` on M_T2735U pooled F1+F2 selected OOS band rows: n=6012, hit=0.5226, brier_model=0.24960, log_loss=0.69266, ece=0.06296, roi_pre_fee=+0.11%, roi_post_fee=-3.59%, CI_gid=[-0.07429214730682356, 0.004130331099444233].
- `blind_recompute.py`: result=**PROMOTE_OK**, n_recomputed=6012, blocks=[], comparisons=[('n', 'MATCH'), ('hit_rate', 'MATCH'), ('brier_model', 'MATCH'), ('log_loss', 'MATCH'), ('roi_pre_fee', 'MATCH'), ('roi_post_fee', 'MATCH')].

## Limitations & Notes
- Historical NFL game-total/alt-total Kalshi quotes do not exist in allowed 2023-2025 inputs; F1/F2 B1_market_close tests use real-vig NFL player-prop closes (receptions, rec yds, rush yds, main+alt rungs).
- nflverse PBP local files cover 2023-2026 only; 2016-2022 weather mechanism uses nfl_games scores/total lines, not PBP.
- F3 NFL totals from quote_time_log cover 11 ET dates (37 games, 703 tickers), not 15+ ET dates; research/forward_tracker/results.jsonl has 0 NFL rows, so F3 outcomes are settled from completed data/raw/nfl_games.csv final scores (DNP excluded).
- F3 pre-tip weather forecast files cover only 6 of 37 NFL games; 0 settled freezing outdoor games on Dec 24 data cut, so F3 freezing-temp conditional ROI cannot be certified.
- research/freebuff_runs/fbq404_work/shadow_sim.parquet has 0 NFL rows; no fill-conditional maker claim is possible.
- Historical weather is missing for many outdoor rows (temp/wind missing 30-47% by season); fold-train medians are used with a missing indicator.

## Artifacts & Guardrails
- Script, metrics JSON and this report live in `research/freebuff_runs/`; temporary prediction dumps deleted after frozen evaluator; zero live wiring/API/secrets/bets; SQLite opened=none; no git commit/push.
- Appended 5-line verified summary to `research/freebuff_runs/MASTER_FINDINGS.md`.
