# FBQ-479 (XRES-032 Child #1) — Inverted Route-C: Tight-Spread (<=2c) Mid-Band (40-70c) Maker-First Singles & 2-Leg Rollover vs Wide-Spread Abstention

**Verdict: NO EDGE** | `EDGE=False`, `DEPLOYABLE_FIX=False`

## 1. Hypothesis, data, and guardrails
Test the inverted Route C: post passive maker (`bid` and passive-capped `bid+1c`) only on `spread <= 2c` legs in the 40-70c ask band (35-75c sensitivity) and abstain on `spread > 3c`; add an adverse-steam cancel veto (prior-snapshot mid/ask drop >=2c or >=3c before a crossing); compare zero-RFQ sequential 2-leg maker rollover vs single-leg maker vs taker B1 after exact ceil fees. Pre-registered compact grid: **24 cells**.

| Input | Coverage / audit |
|---|---|
| `research/freebuff_runs/fs_parlay_legs.parquet` real-vig (consensus_main / book_game_contract) | NBA consensus_main=147,179; NCAAB book_game_contract=68,260; translated_main_fair banned rows=631,421 |
| `research/model_continuous/quote_time_log/log/snap_*.parquet` + `research/forward_tracker/results.jsonl` | files=482, rows=2,923,016, legs=65,079, ET dates=23 (2026-12-03 00:00:00..2026-12-25 00:00:00); results rows=30,799, settled ET dates=22; full 15+ date coverage gate=True |
| `research/freebuff_runs/fbq404_work/shadow_sim.parquet` + `research/freebuff_runs/maker_fill_simulator.py` | rows=9,989, ET dates=10 (2026-12-08..2026-12-21), used as sanctioned fill-conditional replication guardrail only (dates<15 so not an F3 gate panel) |
| F3 quote panel (settled real Kalshi yes/no, spread<=0.05, pregame, T-240..T+0) | rows=409,956, tickers=28,108, games=853, ET dates=17 (2026-12-03..2026-12-23), unsettled/DNP dropped=422,713 |
| ET slate_date join + Nov 28-29 exclusion | ET slate_date from game_start_utc -> America/New_York; consistent with game_date_pt fraction=1.0000; Nov 28-29 excluded rows=0 dates=0 |

- Fees: exact Kalshi taker `ceil(0.07*P*(1-P)*100)/100`, maker `ceil(0.0175*P*(1-P)*100)/100` per $1-payout contract.
- Guardrail G1: zero `translated_main_fair` (fair==ask) rows used for any ROI/EDGE claim. Guardrail G2: ET `slate_date` conversion and full multi-date quote_time_log + results.jsonl coverage. Guardrail G3: every maker claim uses the sanctioned fill-conditional strict `min ask <= L` simulation on `shadow_sim.parquet` and the full F3 quote panel, reporting adverse selection vs all and vs unfilled.

## 2. Historical OOS F1/F2 calibrated edge-rank baseline B1
- Definition: B1 = calibrated edge-rank baseline: Platt calibration of real-vig fair on train season(s) (plus L2 logistic feature-augmented variant), applied OOS to the next season; edge=p_B1-ask-exact taker fee. B1 on F3 taker comparison uses the same real Kalshi ask/exact-fee universe (taker-all B1 cells).

| sport | fold | split | n_test | games | dates | chron_ok | Brier_fair | Brier_PLATT_B1 | Brier_feat | logloss_B1 | ECE_B1 | hit | taker_all_ROI | taker_ROI_CI_date | n_posedge | ROI_posedge | ROI_topdecile | rankIC |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NBA | F1 | 2023-24->2024-25 | 50,293 | 439 | 162 | True | 0.24501 | 0.24495 | 0.24498 | 0.68283 | 0.00269 | 0.4990 | -0.0979 | [-0.0984, -0.0975] | 0 | n/a | -0.0555 | 0.1337 |
| NBA | F2 | 2023-24,2024-25->2025-26 | 47,668 | 435 | 161 | True | 0.24556 | 0.24553 | 0.24555 | 0.68412 | 0.00194 | 0.4989 | -0.0979 | [-0.0984, -0.0973] | 0 | n/a | -0.0817 | 0.1291 |
| NCAAB | F2 | 2024-25->2025-26 | 33,944 | 5748 | 147 | True | 0.22674 | 0.22677 | 0.22683 | 0.63939 | 0.00760 | 0.5000 | -0.0819 | [-0.0820, -0.0818] | 4 | 0.1956 | -0.0365 | 0.2293 |

- Historical real-vig `fair` is already well calibrated OOS; Platt calibration slope is near 1.13-1.16 and adds only marginal Brier/logloss improvement. NBA F1/F2 have zero positive-edge (p_B1 - ask - fee > 0) taker legs because the real-vig ask carries ~2.4-3.4c overround; NCAAB F2 has only 4/33,944 positive-edge legs (ROI +19.6% unclustered, small sample) while its top-decile edge ROI is -3.6% and all-leg taker ROI is -8.2%. The calibrated edge-rank baseline B1 is therefore a strict, calibrated comparator with no broad positive-edge claim (no synthetic-ask ROI claims).

## 3. Sanctioned maker adverse-selection audit (`shadow_sim.parquet`, FBQ-400 simulator)
| Band | Spread | Policy | n | Fills | FillRate | y_all | y_fill | AS vs all (pp) | AS vs unfilled (pp) | Fill ROI | ROI CI date |
|---|---|---|---|---|---|---|---|---|---|---|---|
| <15 | le2c | bid | 1310 | 102 | 0.0779 | 0.0824 | 0.1078 | 2.54 | 2.75 | 0.0446 | [-0.2754, 0.4191] |
| <15 | le2c | bid1c | 1310 | 302 | 0.2305 | 0.0824 | 0.0894 | 0.70 | 0.90 | -0.1360 | [-0.4091, 0.1071] |
| <15 | gt3c | bid | 120 | 0 | 0.0000 | 0.0667 | n/a | n/a | n/a | n/a | n/a |
| <15 | gt3c | bid1c | 120 | 3 | 0.0250 | 0.0667 | 0.0000 | -6.67 | -6.84 | -1.0000 | [-1.0000, -1.0000] |
| 15-40 | le2c | bid | 2184 | 323 | 0.1479 | 0.2413 | 0.2632 | 2.19 | 2.57 | -0.0423 | [-0.2390, 0.1460] |
| 15-40 | le2c | bid1c | 2184 | 616 | 0.2821 | 0.2413 | 0.2468 | 0.55 | 0.76 | -0.0787 | [-0.2456, 0.0955] |
| 15-40 | gt3c | bid | 183 | 8 | 0.0437 | 0.2295 | 0.0000 | -22.95 | -24.00 | -1.0000 | [-1.0000, -1.0000] |
| 15-40 | gt3c | bid1c | 183 | 28 | 0.1530 | 0.2295 | 0.1429 | -8.67 | -10.23 | -0.3333 | [-0.7596, 0.0001] |
| 40-70 | le2c | bid | 1672 | 339 | 0.2028 | 0.5550 | 0.5457 | -0.93 | -1.17 | 0.0040 | [-0.1092, 0.1080] |
| 40-70 | le2c | bid1c | 1672 | 479 | 0.2865 | 0.5550 | 0.5386 | -1.64 | -2.30 | -0.0193 | [-0.0866, 0.0440] |
| 40-70 | 3c | bid | 67 | 6 | 0.0896 | 0.5075 | 0.6667 | 15.92 | 17.49 | 0.2987 | [0.0381, 0.7857] |
| 40-70 | 3c | bid1c | 67 | 15 | 0.2239 | 0.5075 | 0.4667 | -4.08 | -5.26 | -0.1272 | [-0.5561, 0.1377] |
| 40-70 | gt3c | bid | 24 | 2 | 0.0833 | 0.5417 | 0.0000 | -54.17 | -59.09 | -1.0000 | [-1.0000, -1.0000] |
| 40-70 | gt3c | bid1c | 24 | 3 | 0.1250 | 0.5417 | 0.3333 | -20.83 | -23.81 | -0.4949 | [-1.0000, 0.5625] |
| 40-70 | all | bid | 1763 | 347 | 0.1968 | 0.5530 | 0.5447 | -0.84 | -1.04 | 0.0017 | [-0.1133, 0.1060] |
| 40-70 | all | bid1c | 1763 | 497 | 0.2819 | 0.5530 | 0.5352 | -1.78 | -2.48 | -0.0259 | [-0.0978, 0.0415] |
| >70 | le2c | bid | 3019 | 437 | 0.1447 | 0.8516 | 0.8307 | -2.09 | -2.45 | 0.0188 | [-0.0113, 0.0409] |
| >70 | le2c | bid1c | 3019 | 842 | 0.2789 | 0.8516 | 0.8468 | -0.48 | -0.67 | 0.0150 | [-0.0126, 0.0408] |
| >70 | gt3c | bid | 290 | 11 | 0.0379 | 0.8414 | 0.5455 | -29.59 | -30.76 | -0.3007 | [-0.8117, 0.0841] |
| >70 | gt3c | bid1c | 290 | 34 | 0.1172 | 0.8414 | 0.6765 | -16.49 | -18.68 | -0.1700 | [-0.3201, -0.0224] |
| ALL | le2c | bid | 8185 | 1201 | 0.1467 | 0.5051 | 0.5362 | 3.11 | 3.65 | 0.0065 | [-0.0324, 0.0507] |
| ALL | le2c | bid1c | 8185 | 2239 | 0.2735 | 0.5051 | 0.5136 | 0.86 | 1.18 | -0.0101 | [-0.0400, 0.0208] |
| ALL | 3c | bid | 1187 | 38 | 0.0320 | 0.5139 | 0.3684 | -14.55 | -15.03 | -0.2616 | [-0.4855, -0.0200] |
| ALL | 3c | bid1c | 1187 | 201 | 0.1693 | 0.5139 | 0.5075 | -0.64 | -0.78 | -0.0330 | [-0.0888, 0.0308] |
| ALL | gt3c | bid | 617 | 21 | 0.0340 | 0.4976 | 0.2857 | -21.19 | -21.93 | -0.4881 | [-0.8162, -0.2307] |
| ALL | gt3c | bid1c | 617 | 68 | 0.1102 | 0.4976 | 0.4118 | -8.58 | -9.64 | -0.2216 | [-0.3499, -0.0758] |
| ALL | all | bid | 9989 | 1260 | 0.1261 | 0.5057 | 0.5270 | 2.13 | 2.44 | -0.0097 | [-0.0484, 0.0326] |
| ALL | all | bid1c | 9989 | 2508 | 0.2511 | 0.5057 | 0.5104 | 0.47 | 0.63 | -0.0178 | [-0.0452, 0.0113] |

- Shadow 40-70c tight<=2c maker cells (replication anchor): bid n=1672 fills=339 fillROI=0.0040 AS_all=-0.93pp AS_unf=-1.17pp CI_date=[-0.1092, 0.1080]; bid1c n=1672 fills=479 fillROI=-0.0193 AS_all=-1.64pp AS_unf=-2.30pp CI_date=[-0.0866, 0.0440]
- Shadow 40-70c wide>3c maker cells: bid n=24 fills=2 fillROI=-1.0000 AS_all=-54.17pp AS_unf=-59.09pp; bid1c n=24 fills=3 fillROI=-0.4949 AS_all=-20.83pp AS_unf=-23.81pp

## 4. F3 quote panel: pre-registered 24-cell grid
- Entry snapshot selection: one snapshot per ticker-side per non-overlapping time-to-tip bin (t180/t90/t60 nearest target, requiring a later pre-tip snapshot), ET `slate_date`, spread<=0.05, settled results only. Entries per bin: {'t180': 51329, 't30': 672, 't60': 52596, 't90': 53315}.

| cell | role | policy | n | n_fill | dates | fill_rate | y_all/AS_arm | y_fill/AS_base | AS_pp/y_delta_pp | ROI_fill/ROI_delta | CI_gid | CI_date | p_cell | q_BH | q_Holm | LODO_frac>0 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| C01_TIGHT4070_T180_BID | maker_primary | bid | 3430 | 1093 | 17 | 0.319 | 0.572 | 0.559 | -1.27 | -0.0132 | [-0.0687, 0.0454] | [-0.0557, 0.0224] | 0.7476 | 1.0000 | 1.0000 | 0.00 |
| C02_TIGHT4070_T180_BID1C | maker_primary | bid1c | 3430 | 1371 | 17 | 0.400 | 0.572 | 0.564 | -0.79 | -0.0125 | [-0.0614, 0.0341] | [-0.0532, 0.0201] | 0.7631 | 1.0000 | 1.0000 | 0.00 |
| C03_TIGHT4070_T90_BID | maker_window | bid | 3669 | 758 | 17 | 0.207 | 0.571 | 0.547 | -2.35 | -0.0306 | [-0.1059, 0.0436] | [-0.0858, 0.0261] | 0.8566 | 1.0000 | 1.0000 | 0.00 |
| C04_TIGHT4070_T90_BID1C | maker_window | bid1c | 3669 | 1001 | 17 | 0.273 | 0.571 | 0.544 | -2.65 | -0.0424 | [-0.1040, 0.0190] | [-0.1086, 0.0198] | 0.9120 | 1.0000 | 1.0000 | 0.00 |
| C05_TIGHT4070_T60_BID | maker_window | bid | 3749 | 539 | 17 | 0.144 | 0.570 | 0.532 | -3.73 | -0.0486 | [-0.1336, 0.0397] | [-0.1377, 0.0394] | 0.8606 | 1.0000 | 1.0000 | 0.00 |
| C06_TIGHT4070_T60_BID1C | maker_window | bid1c | 3749 | 738 | 17 | 0.197 | 0.570 | 0.533 | -3.72 | -0.0519 | [-0.1256, 0.0234] | [-0.1367, 0.0328] | 0.9165 | 1.0000 | 1.0000 | 0.00 |
| C07_TIGHT3575_T180_BID | maker_sensitivity | bid | 6543 | 1945 | 17 | 0.297 | 0.599 | 0.579 | -2.05 | -0.0170 | [-0.0565, 0.0254] | [-0.0469, 0.0060] | 0.9225 | 1.0000 | 1.0000 | 0.00 |
| C08_TIGHT3575_T180_BID1C | maker_sensitivity | bid1c | 6543 | 2545 | 17 | 0.389 | 0.599 | 0.583 | -1.67 | -0.0194 | [-0.0537, 0.0130] | [-0.0457, 0.0034] | 0.9485 | 1.0000 | 1.0000 | 0.00 |
| C09_STEAM2C_T180_BID | maker_steam_veto | bid | 3430 | 1056 | 17 | 0.308 | 0.572 | 0.559 | -1.30 | -0.0146 | [-0.0736, 0.0445] | [-0.0612, 0.0238] | 0.7496 | 1.0000 | 1.0000 | 0.00 |
| C10_STEAM2C_T180_BID1C | maker_steam_veto | bid1c | 3430 | 1330 | 17 | 0.388 | 0.572 | 0.564 | -0.78 | -0.0131 | [-0.0611, 0.0360] | [-0.0561, 0.0235] | 0.7541 | 1.0000 | 1.0000 | 0.00 |
| C11_STEAM3C_T180_BID | maker_steam_veto | bid | 3430 | 1080 | 17 | 0.315 | 0.572 | 0.559 | -1.25 | -0.0138 | [-0.0692, 0.0438] | [-0.0580, 0.0213] | 0.7551 | 1.0000 | 1.0000 | 0.00 |
| C12_STEAM3C_T180_BID1C | maker_steam_veto | bid1c | 3430 | 1356 | 17 | 0.395 | 0.572 | 0.563 | -0.83 | -0.0140 | [-0.0613, 0.0347] | [-0.0577, 0.0210] | 0.7616 | 1.0000 | 1.0000 | 0.00 |
| C13_TAKER4070_T180 | taker_B1 | taker_ask | 3430 | 3430 | 17 | 1.0 | 0.572 | 0.572 | 0.0 | -0.0395 | [-0.0591, -0.0220] | [-0.0587, -0.0205] | 1.0000 | 1.0000 | 1.0000 | n/a |
| C14_TAKER4070_T90 | taker_B1 | taker_ask | 3669 | 3669 | 17 | 1.0 | 0.571 | 0.571 | 0.0 | -0.0408 | [-0.0597, -0.0228] | [-0.0641, -0.0212] | 1.0000 | 1.0000 | 1.0000 | n/a |
| C15_TAKER3575_T180 | taker_B1 | taker_ask | 6543 | 6543 | 17 | 1.0 | 0.599 | 0.599 | 0.0 | -0.0330 | [-0.0449, -0.0218] | [-0.0473, -0.0207] | 1.0000 | 1.0000 | 1.0000 | n/a |
| C16_WIDE4070_GT3C_T180_BID | wide_abstain_compare | bid | 49 | 9 | 10 | 0.184 | 0.490 | 0.222 | -26.76 | -0.5833 | [-1.0000, 0.1279] | [-1.0000, 0.0101] | 0.9720 | 1.0000 | 1.0000 | 0.00 |
| C17_WIDE4070_GT3C_T180_BID1C | wide_abstain_compare | bid1c | 49 | 14 | 10 | 0.286 | 0.490 | 0.429 | -6.12 | -0.2376 | [-0.6706, 0.2553] | [-0.8092, 0.2595] | 0.8436 | 1.0000 | 1.0000 | 0.00 |
| C18_ROLL2_TIGHT4070_T180_BID | maker_rollover_2leg | bid | 1001 | 92 | 15 | 0.092 | 0.0695 | 0.0695 | 192.7 | 0.0478 | [-0.2424, 0.3472] | [-0.3185, 0.4309] | 0.4043 | 1.0000 | 1.0000 | n/a |
| C19_ROLL2_TIGHT4070_T180_BID1C | maker_rollover_2leg | bid1c | 1001 | 152 | 15 | 0.152 | 0.0655 | 0.0655 | 192.7 | 0.0626 | [-0.1478, 0.2825] | [-0.1355, 0.2798] | 0.2854 | 1.0000 | 1.0000 | n/a |
| C20_ASDELTA_TIGHTvWIDE4070_T180_BID | as_reduction | bid | 3430 | 1093 | 17 | AS | -1.27 | -26.76 | 25.49 | 0.2549 | [0.6119, 51.2284] | [0.9449, 48.7259] | 0.0200 | 0.4800 | 0.4800 | n/a |
| C21_ASDELTA_TIGHTvWIDE4070_T180_BID1C | as_reduction | bid1c | 3430 | 1371 | 17 | AS | -0.79 | -6.12 | 5.33 | 0.0533 | [-1.0945, 27.8224] | [-0.7050, 34.3551] | 0.0790 | 0.9235 | 1.0000 | n/a |
| C22_DELTA_MAKERvTAKER4070_T180_BID | net_exec_vs_taker | bid | 3430 | 1093 | 17 | delta | -0.0132 | -0.0395 | 2.63 | 0.0263 | [-0.0281, 0.0810] | [-0.0111, 0.0637] | 0.1729 | 1.0000 | 1.0000 | n/a |
| C23_DELTA_MAKERvTAKER4070_T180_BID1C | net_exec_vs_taker | bid1c | 3430 | 1371 | 17 | delta | -0.0125 | -0.0395 | 2.69 | 0.0269 | [-0.0194, 0.0707] | [-0.0062, 0.0586] | 0.1154 | 0.9235 | 1.0000 | n/a |
| C24_SHADOW_TIGHT4070_LE2C_BID | shadow_replication_anchor | bid | 1672 | 339 | 10 | 0.203 | 0.555 | 0.546 | -0.93 | 0.0040 | [-0.1218, 0.1304] | [-0.1092, 0.1080] | 0.4795 | 1.0000 | 1.0000 | 0.50 |

Note: cell-level p = max(gid-cluster one-sided p, ET-date-cluster one-sided p); BH/Holm are applied across the 24 pre-registered cells. Rollover cells report aggregate fill-conditional both-fill ROI (`sum(y1*y2-c1*c2)/sum(c1*c2)`) and mean all-in return `mean(y1*y2/(c1*c2)-1)`.

## 5. Steam veto, wide-spread abstention, and rollover detail
- Steam veto counts (t180, 40-70c, <=2c): entries=3430, prior-snapshot drop>=2c at entry=65, drop>=3c at entry=14, all-policy fill retention after veto: {"bid_no_veto": 0.31865889212827986, "bid_steam2c": 0.30787172011661806, "bid_steam3c": 0.31486880466472306, "bid1c_no_veto": 0.3997084548104956, "bid1c_steam2c": 0.3877551020408163, "bid1c_steam3c": 0.39533527696793}
- Taker B1 all-leg cells (same universe): C13_TAKER4070_T180 n=3430 ROI=-0.0395 CI_date=[-0.0587, -0.0205] q_BH=1.0000; C14_TAKER4070_T90 n=3669 ROI=-0.0408 CI_date=[-0.0641, -0.0212] q_BH=1.0000; C15_TAKER3575_T180 n=6543 ROI=-0.0330 CI_date=[-0.0473, -0.0207] q_BH=1.0000
- F3 model_p edge-rank descriptive (leave-one-ET-date-out Platt calibration): {"n": 2867, "n_dates": 17, "brier_model_p": 0.2613188667074572, "brier_lodo_cal": 0.23949910528388615, "brier_mid": 0.23321866062085805, "mean_model_p": 0.6005715151905674, "mean_lodo_cal": 0.5740066405772793, "hit_rate": 0.574468085106383, "n_posedge": 1002, "roi_posedge_taker": -0.06331309627059845, "n_topdec": 287, "roi_topdec_taker": -0.011830201809325005, "roi_all_taker": -0.03814707531302563, "spearman_cal_hit": 0.11167789219785561}
- Shadow-sim tight-vs-wide |Delta_AS| diagnostics (descriptive, within the sanctioned shadow audit): 40-70/bid AS_tight=-0.93pp AS_wide=-54.17pp improvement=53.24pp CI_gid=[31.91, 68.00] p=0.0011; 40-70/bid1c AS_tight=-1.64pp AS_wide=-20.83pp improvement=19.19pp CI_gid=[-1.25, 64.87] p=0.0548

## 6. Gates, multiplicity, and LODO jackknife
- Multiplicity: {"n_cells": 24, "n_p_values": 24, "n_bh_0_05": 0, "n_holm_0_05": 0, "cell_p_rule": "cell p = max(gid-cluster one-sided p, ET-date-cluster one-sided p); BH/Holm across 24 pre-registered cells", "secondary_cluster_tests": 48, "secondary_cluster_bh_0_05": 0, "secondary_cluster_holm_0_05": 0}
- Gate detail: {"EDGE": false, "DEPLOYABLE_FIX": false, "f3_full_coverage_gate": true, "maker_cells_pass": [], "n_maker_cells_pass": 0, "as_reduction_pass": [], "net_exec_vs_taker_pass": [], "gate_rules": "EDGE: F3 fill-conditional maker ROI >0 on both gid/date 95% CIs, n_fills>=150, 15+ ET dates, BH q<=0.05, beats taker B1 after exact ceil fees, LODO>0 on >=80% date exclusions. DEPLOYABLE FIX: |Delta_AS| reduction >=1.0pp or net execution improvement vs taker B1 with BH q<=0.05 (both clusters)."}
- Primary maker cell LODO jackknife (leave-one-ET-date-out): {"n_excluded_dates": 17, "frac_positive": 0.0, "min_roi": -0.021858841537398987, "max_roi": -0.0032710520456919957}
- **Verdict: NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`).

## 7. Frozen evaluator / blind recompute
- Frozen evaluator variant: FBQ479_F3_TIGHT4070_T180_BID_FILLS; metrics={"n": 1093, "brier": 0.26483591960979674, "roi_pre_fee": 0.00455419824737352, "roi_post_fee": -0.013179145939660207, "hit_rate": 0.5590118938700823, "p_value_roi_post_fee_le0": 0.6671664167916042}
- blind_recompute={"result": "PROMOTE_OK", "tol": 0.01, "n_recomputed": 1093, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-03 .. 2026-12-23)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 1093, "claimed": 1093.0, "units": "count", "recomputed": 1093, "diff": 0.0, "status": "MATCH"}, {"claim_path": "roi_post_fee", "metric": "roi_post_fee", "claimed_raw": -0.013179145939660207, "claimed": -0.013179145939660207, "units": "fraction", "recomputed": -0.013179145939660207, "diff": 0.0, "status": "MATCH"}, {"claim_path": "hit_rate", "metric": "hit_rate", "claimed_raw": 0.5590118938700823, "claimed": 0.5590118938700823, "units": "fraction", "recomputed": 0.5590118938700823, "diff": 0.0, "status": "MATCH"}], "blocks": [], "notes": ["split column 'split' has no recognizable train/test labels (labels seen: f3)"], "recomputed": {"harness_version": "frozen_evaluator/1.0.0", "

## 8. Why it missed / Next hypothesis
- **Why it missed:** On the full 17-ET-date Dec-2026 real-Kalshi quote panel, tight<=2c 40-70c passive maker fills at t180 show fill-conditional ROI=-0.0132 (CI_gid=[-0.0687, 0.0454], CI_date=[-0.0557, 0.0224], q_BH=1.0000), so the fill-conditional positive ROI seen in the 10-date shadow_sim cache does not replicate across the full quote panel: fills are selective on legs whose ask subsequently ticked down toward the bid (adverse selection) and the mid-band 40-70c claim has a vig/tick cost that erases the small maker edge. Wide-spread (>3c) 40-70c cells have too few fills (n_fill=9 bid / 14 bid1c) to certify a significant |Delta_AS| reduction, and the steam veto removes fills without turning the surviving fill ROI reliably positive.
- **Next hypothesis:** Test a pre-registered forward shadow-fill policy that requires both tight<=2c and a non-steaming prior-snapshot path AND uses the calibrated edge-rank (B1) only on legs where the real Kalshi ask is below a train-calibrated fair threshold, collecting 20+ ET dates so the wide-spread abstention |Delta_AS| and net-execution-vs-taker comparisons have enough fills to clear BH q<=0.05.

## 9. Limitations
- quote_time_log has a 10-30 minute snapshot cadence clipped to <=10 pregame snapshots per ticker-side and minutes_to_tip 0-240, so t180/t90/t60 entries are the only bins with later pre-tip snapshots; late-window t30/t15 bins are sparse to empty on this feed (t30 entries exist only for 3 dates, t15 none).
- shadow_sim.parquet covers only 10 ET dates (2026-12-08..2026-12-21) with late-window entries; it is the required CoS-064 G3 replication guardrail, not an F3 gate panel, and its 40-70c tight bid fill ROI differs from the full 17-date panel.
- The 40-70c wide>3c F3 cells have very few entries/fills (n=49 per policy, fills=9 bid / 14 bid1c) so |Delta_AS| reduction point estimates are large but clustered CIs are wide and fail BH q<=0.05.
- Historical fs_parlay_legs consensus_main/book_game_contract rows do not carry bid-ask spread; the real-vig overround bound ask-fair<=0.05 is used and spread-conditioned maker tests are F3-only.
- Steam-veto path cancellation uses snapshot-to-snapshot mid/ask drops at the 10-30 minute feed cadence; finer-grained cancel-on-opposite-tick behavior on the true quote feed is not observable here.
- All F3 quotes are pregame real Kalshi yes/no asks with finalized results only (DNP/unsettled excluded); no live orders, RFQs, or order APIs were used.
- Multiplicity is controlled across the 24 pre-registered cells with cell p = max(gid, date cluster one-sided p); cluster-level BH/Holm on all cluster tests is also reported as secondary.

## 10. Artifacts
- Script: `fbq479_xres032_c1_tight_spread_midband_maker_rollover_vs_wide_abstention.py`; Metrics: `fbq479_xres032_c1_tight_spread_midband_maker_rollover_vs_wide_abstention.json`; Report: `fbq479_xres032_c1_tight_spread_midband_maker_rollover_vs_wide_abstention.md`; 5-line verified summary appended to `MASTER_FINDINGS.md` after verify; all temp work caches and temporary prediction dumps deleted; no SQLite writes/live/API/secrets/bets/git push.
