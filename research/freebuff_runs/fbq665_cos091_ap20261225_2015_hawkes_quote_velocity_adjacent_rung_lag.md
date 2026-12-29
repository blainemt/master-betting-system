# FBQ-665 CoS-091 (AP-2026-12-25-2015): Hawkes Quote-Revision Velocity & Intra-Kalshi Adjacent-Rung Ladder Lag -> 35-70c Hidden Locks & Maker Toxicity Filter

- **Verdict:** `NO EDGE` | EDGE=False | DEPLOYABLE_FIX=False | F3 coverage gate=True
- **Gates detail:** taker ROI beats BOTH baselines pass=False (n=0); fill-conditional maker ROI pass=False (n=0); score beats BOTH B1_market_close AND Kalshi mid pass=False (n=0); maker |AS| reduction >=50% pass=False (n=0); F1/F2 hist score pass=False (n=0).
- **Multiplicity:** tests=153 (with p=152); BH<=0.05=132; Holm<=0.05=0; family BH<=0.05=132.
- **F3 coverage:** quote_time_log unique legs=66,491, ET dates=24 (2026-12-03 00:00:00..2026-12-26 00:00:00); results rows=30,802, settled dates=23; ET slate_date from game_start_utc; Nov 28-29 excluded; real Kalshi asks only; exact ceil taker fees; spread<=0.05; DNP excluded.

## 1. Data & Fixed Split
- Read-only inputs: Dec-2026 `quote_time_log/log/*.parquet` + `results.jsonl` (full 15+ ET `slate_date`), `data/odds_hist.db` (opened only with sqlite URI `file:...?mode=ro`), `fbq404_work/shadow_sim.parquet` via `maker_fill_simulator.py`. No DB writes, no live/API/secrets/bets/git push, zero `translated_main_fair` rows, no raw UTC `[:10]` date slicing.
- **Chronological expanding WF:** F1=`2023-24 -> 2024-25`, F2=`2023-24..2024-25 -> 2025-26` (odds_hist sharp-steam lag check + fresh-book-consensus OOS scoring), F3=Dec-2026 real Kalshi asks over 24 ET dates (zero gid overlap; Nov 28-29 excluded).
- **F3 ladder panel:** F3 ladder panel from quote_time_log: pregame, ask_valid, spread<=0.05, mtt 2..2400, ET slate_date from game_start_utc, Nov 28-29 excluded, real Kalshi bids/asks only (zero translated_main_fair rows), ladder = same (series, ladder_key) at one snapshot, rung sorted by line.

## 2. Method
- **Hawkes quote-revision intensity engine (local NumPy/SciPy MLE):** a revision event is a >=1c change in a ticker's yes-mid between consecutive snapshots. Per series a pooled univariate linear Hawkes `lambda(t)=mu+sum alpha*exp(-beta*(t-t_i))` is fitted by exact MLE over per-ticker realizations (vectorised prefix-sum likelihood); `lambda_rung` is evaluated at every ticker-snapshot and the ladder intensity is the sum over rungs. Top-decile ladder intensity (>=90th pct among ladder-snapshots that carry a >=1c revision) is the velocity trigger.
- **Bivariate cross-rung Hawkes:** 7-parameter MLE (mu1,mu2,a11,a12,a21,a22,beta); group 0 = most-revised rung of the ladder, group 1 = all other rungs. `a12`/`a21` measure how a shock on one rung excites the adjacent rung and `1/beta` is the cross-rung lag scale.
- **Adjacent-rung staleness detector:** for every >=3c sweep on a >=3-rung ladder we refit a strictly monotone PMF (Normal for margins, NB2 for counts) on the PRE-shock ladder, anchor its location so `SF(line_swept)=q_swept_new`, and read the implied post-shock fair on rungs +-1..+-2. A resting ask is a Hidden Lock candidate when `ask <= p_post - thr` (primary thr=3c) while still inside the 35-70c band and still tracking the pre-shock fair (`|ask - p_pre| <= 2c`).
- **Taker arms:** fill at the first snapshot >= detection_ts + latency (latency in {0,30,60,120}s; 30/60/120s resolve to the NEXT snapshot because cadence is ~30 min -- realized latency is reported). Exact Kalshi ceil taker fee 0.07. Every ROI is evaluated on the SAME rows against `B1_Kalshi_mid` (mid at the signal snapshot) and `B1_market_close` (last snapshot with mtt>0 yes_ask).
- **F3 score tests:** Brier/logloss of the shock-anchored (falling back to full-ladder) monotone PMF vs BOTH baselines, gid- and ET-date-clustered bootstrap, bands `all` / `35-70c` / `interior`. Full-ladder rows are a self-inclusion shrinkage and are disclosed as such.
- **Arm B maker toxicity filter:** LightGBM/CatBoost hazard for `ask_crosses_bid_pretip` on `fbq404_work/shadow_sim.parquet` through `maker_fill_simulator.py` (`standardize_shadow_cache` + `cell_stats`, strict min ask <= L at bid and bid+1c, maker fee 0.0175 ceil). Features are as-of latest snapshot <= entry_ts (leak-free); suppression thresholds are TRAIN hazard quantiles at 10/20/30%. Scored on fill-conditional maker ROI and on |AS| = |y_fill - y_all| reduction.
- **F1/F2 sharp-steam lag check** on `data/odds_hist.db` (sqlite URI `file:...?mode=ro` only): how often another book re-centres within 15/30 min of a >=2c move, plus fresh-book-consensus (book moved <=15 min) vs full consensus OOS Brier/logloss against `B1_market_close`.

## 3. F3 Panel & Coverage
- quote_time_log: 520 snapshots, 3,012,304 raw rows, 66,491 unique legs, 1,094 games, 24 ET slate_dates (2026-12-03 00:00:00..2026-12-26 00:00:00).
- Ladder panel after filters: 1,046,329 rows, 213,358 ladder-snapshots, 161,761 with >=3 rungs, 10,268 3c+ sweeps in >=3-rung ladders, median snapshot gap 30.05 min.
- Settlement: 30,802 results rows, 23 settled ET dates; NBA/NHL totals & spreads have ZERO settled rows and are therefore excluded from all ROI/scoring cells (kept only for detector yield).

## 4. Hawkes Quote-Revision Velocity
| series | n_events | branching | mean decay (min) | mu | alpha | beta |
|---|---|---|---|---|---|---|
| KXNCAAMBTOTAL | 16241 | 0.04 | 99.5 | 0.0064 | 0.0004 | 0.0100 |
| KXNCAAMBSPREAD | 12385 | 0.06 | 94.2 | 0.0059 | 0.0006 | 0.0106 |
| KXNBATOTAL | 10223 | 0.05 | 93.7 | 0.0051 | 0.0006 | 0.0107 |
| KXNBASPREAD | 8660 | 0.09 | 90.3 | 0.0049 | 0.0010 | 0.0111 |
| KXNHLTOTAL | 1661 | 0.06 | 87.1 | 0.0033 | 0.0007 | 0.0115 |
| KXNHLSPREAD | 1113 | 0.08 | 83.3 | 0.0034 | 0.0010 | 0.0120 |
| KXNBA3PT | 12681 | 0.08 | 123.9 | 0.0069 | 0.0006 | 0.0081 |
| KXNBAAST | 10119 | 0.06 | 141.5 | 0.0073 | 0.0004 | 0.0071 |
| KXNBAPTS | 14514 | 0.06 | 143.5 | 0.0073 | 0.0004 | 0.0070 |
| KXNBAREB | 13516 | 0.00 | 4.3 | 0.0075 | 0.0000 | 0.2309 |
| KXNHLPTS | 3489 | 0.00 | 361.5 | 0.0130 | 0.0000 | 0.0028 |

- Top-decile ladder-intensity thresholds set for 9 series; 7,464 ladder-snapshots are in the top decile.

**Cross-rung (bivariate) Hawkes:**
| series | n_events | a12 (other->primary) | a21 (primary->other) | cross lag (min) | branching cross |
|---|---|---|---|---|---|
| KXNCAAMBTOTAL | 23257 | 0.0026 | 0.0132 | 48.9 | 0.13 |
| KXNCAAMBSPREAD | 17373 | 0.0037 | 0.0076 | 48.5 | 0.18 |
| KXNBATOTAL | 12061 | 0.0011 | 0.0247 | 53.4 | 0.06 |
| KXNBASPREAD | 10976 | 0.0018 | 0.0110 | 53.4 | 0.09 |
| KXNHLTOTAL | 2439 | 0.0021 | 0.0088 | 60.6 | 0.13 |
| KXNHLSPREAD | 1352 | 0.0065 | 0.0061 | 60.3 | 0.39 |
| KXNBA3PT | 16284 | 0.0053 | 0.0120 | 52.6 | 0.28 |
| KXNBAAST | 12571 | 0.0073 | 0.0092 | 48.3 | 0.35 |
| KXNBAPTS | 17498 | 0.0065 | 0.0106 | 53.8 | 0.35 |
| KXNBAREB | 16927 | 0.0061 | 0.0111 | 52.5 | 0.32 |
| KXNHLPTS | 5681 | 0.0049 | 0.0136 | 13.9 | 0.07 |

## 5. Empirical Adjacent-Rung Lag
- Sweeps evaluated: 9,731; adjacent-rung pairs: 28,160; pairs that re-centre (>=1c) at all: 22,361 (79.4%).
- Of re-centred pairs: median lag=88.23333333333333 min, p25=32.8 min, p75=230.6 min, share within 180 min=0.6994320468673136.
- share of adjacent rungs that revise (>=1c) within 180 min of a 3c+ sweep on the paired rung; snapshot cadence ~30 min, so a 2-15 min lag is structurally unresolvable and is disclosed.

## 6. Detector Yield (35-70c Hidden Lock candidates)
| trigger | thr | side rows | strict flags | relax flags | band-only flags |
|---|---|---|---|---|---|
| hw_sweep | 0.02 | 6320 | 0 | 157 | 375 |
| sweep_all | 0.02 | 63860 | 61 | 2541 | 5171 |
| hw_sweep | 0.03 | 6320 | 0 | 104 | 236 |
| sweep_all | 0.03 | 63860 | 56 | 1885 | 3574 |
| hw_sweep | 0.04 | 6320 | 0 | 70 | 165 |
| sweep_all | 0.04 | 63860 | 55 | 1495 | 2730 |
| hw_sweep | 0.05 | 6320 | 0 | 54 | 130 |
| sweep_all | 0.05 | 63860 | 49 | 1228 | 2208 |
- One row per (trigger, thr): side-level adjacent-rung candidate rows and how many survive strict (pre-stale + band + no own sweep), relax (band + no own sweep) and band-only filters. Primary thr=0.03.

## 7. F3 Taker ROI vs BOTH Baselines
| id | n | ROI | ROI vs mid | ROI vs close | 95% CI | q(BH) |
|---|---|---|---|---|---|---|
| ROI|F3|ALL|ALL|hw_sweep_t0.03_lat0_flag_relax|taker|sd | 446 | -0.0317 | -0.0118 | 0.1407 | [-0.0894,0.0330] | 0.4032269579495966 |
| ROI|F3|ALL|ALL|hw_sweep_t0.03_lat0_flag_relax|taker|gid | 446 | -0.0317 | -0.0118 | 0.1407 | [-0.1078,0.0423] | 0.4965875271319565 |

**Paired ROI differences (same rows):**
| id | delta | 95% CI | q(BH) |
|---|---|---|---|
| ROI_D|F3|ALL|ALL|hw_sweep_t0.03_lat0_flag_relax|vs_mid|gid | -0.0199 | [-0.0227,-0.0173] | 0.0011509396816743143 |
| ROI_D|F3|ALL|ALL|hw_sweep_t0.03_lat0_flag_relax|vs_close|gid | -0.1723 | [-0.2232,-0.1250] | 0.0011509396816743143 |
| ROI_D|F3|ALL|ALL|hw_sweep_t0.03_lat0_flag_relax|vs_mid|sd | -0.0199 | [-0.0223,-0.0172] | 0.0011509396816743143 |
| ROI_D|F3|ALL|ALL|hw_sweep_t0.03_lat0_flag_relax|vs_close|sd | -0.1723 | [-0.2230,-0.1201] | 0.0011509396816743143 |

## 8. F3 Score: model vs B1_market_close AND Kalshi mid
| id | n | base loss | model loss | delta | 95% CI | q(BH) |
|---|---|---|---|---|---|---|
| F3SCORE|ALL_SETTLED|brier|all|B1_mid|gid | 26021 | 0.1278 | 0.1747 | 0.0469 | [0.0438,0.0503] | 0.0011509396816743143 |
| F3SCORE|ALL_SETTLED|brier|all|B1_mid|sd | 26021 | 0.1278 | 0.1747 | 0.0469 | [0.0426,0.0511] | 0.0011509396816743143 |
| F3SCORE|ALL_SETTLED|brier|band35_70|B1_mid|gid | 6993 | 0.1598 | 0.2489 | 0.0891 | [0.0824,0.0958] | 0.0011509396816743143 |
| F3SCORE|ALL_SETTLED|brier|interior|B1_mid|gid | 25743 | 0.1265 | 0.1729 | 0.0464 | [0.0432,0.0495] | 0.0011509396816743143 |
| F3SCORE|ALL_SETTLED|logloss|all|B1_mid|gid | 26021 | 0.4115 | 0.5479 | 0.1364 | [0.1270,0.1466] | 0.0011509396816743143 |
| F3SCORE|ALL_SETTLED|logloss|all|B1_mid|sd | 26021 | 0.4115 | 0.5479 | 0.1364 | [0.1216,0.1509] | 0.0011509396816743143 |
| F3SCORE|ALL_SETTLED|logloss|band35_70|B1_mid|gid | 6993 | 0.4934 | 0.6911 | 0.1977 | [0.1825,0.2138] | 0.0011509396816743143 |
| F3SCORE|ALL_SETTLED|logloss|interior|B1_mid|gid | 25743 | 0.4084 | 0.5433 | 0.1349 | [0.1255,0.1451] | 0.0011509396816743143 |
| F3SCORE|ALL_SETTLED|brier|all|B1_market_close|gid | 26021 | 0.1280 | 0.1747 | 0.0468 | [0.0438,0.0502] | 0.0011509396816743143 |
| F3SCORE|ALL_SETTLED|brier|all|B1_market_close|sd | 26021 | 0.1280 | 0.1747 | 0.0468 | [0.0427,0.0509] | 0.0011509396816743143 |
| F3SCORE|ALL_SETTLED|brier|band35_70|B1_market_close|gid | 6993 | 0.1601 | 0.2489 | 0.0888 | [0.0825,0.0951] | 0.0011509396816743143 |
| F3SCORE|ALL_SETTLED|brier|interior|B1_market_close|gid | 25743 | 0.1267 | 0.1729 | 0.0462 | [0.0432,0.0492] | 0.0011509396816743143 |
| F3SCORE|ALL_SETTLED|logloss|all|B1_market_close|gid | 26021 | 0.4123 | 0.5479 | 0.1356 | [0.1261,0.1448] | 0.0011509396816743143 |
| F3SCORE|ALL_SETTLED|logloss|all|B1_market_close|sd | 26021 | 0.4123 | 0.5479 | 0.1356 | [0.1217,0.1495] | 0.0011509396816743143 |
| F3SCORE|ALL_SETTLED|logloss|band35_70|B1_market_close|gid | 6993 | 0.4943 | 0.6911 | 0.1968 | [0.1820,0.2118] | 0.0011509396816743143 |
| F3SCORE|ALL_SETTLED|logloss|interior|B1_market_close|gid | 25743 | 0.4092 | 0.5433 | 0.1341 | [0.1251,0.1434] | 0.0011509396816743143 |
| F3SCORE|KXNBA3PT|brier|all|B1_mid|gid | 3472 | 0.1342 | 0.1861 | 0.0519 | [0.0453,0.0589] | 0.0011509396816743143 |
| F3SCORE|KXNBA3PT|brier|all|B1_mid|sd | 3472 | 0.1342 | 0.1861 | 0.0519 | [0.0462,0.0579] | 0.0011509396816743143 |
| F3SCORE|KXNBA3PT|brier|band35_70|B1_mid|gid | 1471 | 0.1496 | 0.2387 | 0.0891 | [0.0765,0.1021] | 0.0011509396816743143 |
| F3SCORE|KXNBA3PT|brier|interior|B1_mid|gid | 3472 | 0.1342 | 0.1861 | 0.0519 | [0.0453,0.0588] | 0.0011509396816743143 |
| F3SCORE|KXNBA3PT|logloss|all|B1_mid|gid | 3472 | 0.4298 | 0.5650 | 0.1352 | [0.1163,0.1540] | 0.0011509396816743143 |
| F3SCORE|KXNBA3PT|logloss|all|B1_mid|sd | 3472 | 0.4298 | 0.5650 | 0.1352 | [0.1188,0.1518] | 0.0011509396816743143 |
| F3SCORE|KXNBA3PT|logloss|band35_70|B1_mid|gid | 1471 | 0.4678 | 0.6702 | 0.2024 | [0.1705,0.2338] | 0.0011509396816743143 |
| F3SCORE|KXNBA3PT|logloss|interior|B1_mid|gid | 3472 | 0.4298 | 0.5650 | 0.1352 | [0.1149,0.1543] | 0.0011509396816743143 |
| F3SCORE|KXNBA3PT|brier|all|B1_market_close|gid | 3472 | 0.1342 | 0.1861 | 0.0518 | [0.0451,0.0587] | 0.0011509396816743143 |
| F3SCORE|KXNBA3PT|brier|all|B1_market_close|sd | 3472 | 0.1342 | 0.1861 | 0.0518 | [0.0463,0.0575] | 0.0011509396816743143 |
| F3SCORE|KXNBA3PT|brier|band35_70|B1_market_close|gid | 1471 | 0.1499 | 0.2387 | 0.0888 | [0.0765,0.1005] | 0.0011509396816743143 |
| F3SCORE|KXNBA3PT|brier|interior|B1_market_close|gid | 3472 | 0.1342 | 0.1861 | 0.0518 | [0.0451,0.0585] | 0.0011509396816743143 |
| F3SCORE|KXNBA3PT|logloss|all|B1_market_close|gid | 3472 | 0.4302 | 0.5650 | 0.1348 | [0.1177,0.1536] | 0.0011509396816743143 |
| F3SCORE|KXNBA3PT|logloss|all|B1_market_close|sd | 3472 | 0.4302 | 0.5650 | 0.1348 | [0.1202,0.1503] | 0.0011509396816743143 |
| F3SCORE|KXNBA3PT|logloss|band35_70|B1_market_close|gid | 1471 | 0.4688 | 0.6702 | 0.2014 | [0.1712,0.2298] | 0.0011509396816743143 |
| F3SCORE|KXNBA3PT|logloss|interior|B1_market_close|gid | 3472 | 0.4302 | 0.5650 | 0.1348 | [0.1166,0.1530] | 0.0011509396816743143 |
| F3SCORE|KXNBAAST|brier|all|B1_mid|gid | 2428 | 0.1276 | 0.1717 | 0.0442 | [0.0370,0.0513] | 0.0011509396816743143 |
| F3SCORE|KXNBAAST|brier|all|B1_mid|sd | 2428 | 0.1276 | 0.1717 | 0.0442 | [0.0380,0.0498] | 0.0011509396816743143 |
| F3SCORE|KXNBAAST|brier|band35_70|B1_mid|gid | 790 | 0.1611 | 0.2584 | 0.0972 | [0.0807,0.1135] | 0.0011509396816743143 |
| F3SCORE|KXNBAAST|brier|interior|B1_mid|gid | 2428 | 0.1276 | 0.1717 | 0.0442 | [0.0369,0.0507] | 0.0011509396816743143 |
| F3SCORE|KXNBAAST|logloss|all|B1_mid|gid | 2428 | 0.4131 | 0.5301 | 0.1170 | [0.0962,0.1380] | 0.0011509396816743143 |
| F3SCORE|KXNBAAST|logloss|all|B1_mid|sd | 2428 | 0.4131 | 0.5301 | 0.1170 | [0.0996,0.1343] | 0.0011509396816743143 |
| F3SCORE|KXNBAAST|logloss|band35_70|B1_mid|gid | 790 | 0.4964 | 0.7099 | 0.2136 | [0.1730,0.2507] | 0.0011509396816743143 |
| F3SCORE|KXNBAAST|logloss|interior|B1_mid|gid | 2428 | 0.4131 | 0.5301 | 0.1170 | [0.0954,0.1372] | 0.0011509396816743143 |

## 9. Arm B -- Maker Toxicity Filter (fill-conditional)
- shadow rows=9,989, as-of matched=9,601, train n=5,391 (dates<= 2026-12-13), test n=4,210, models=['LGBM_base', 'LGBM_hw', 'CB_hw'], base |AS|=0.036462132115956836.

| arm | n | fill rate | y_all | y_fill | |AS| | ROI_fill | 95% CI | q(BH) |
|---|---|---|---|---|---|---|---|---|
| BASE_TEST | 4210 | 0.128 | 0.501 | 0.537 | 0.036 | 0.0000 | [-0.0829,0.0745] |  |
| CB_hw_keep70 | 3044 | 0.080 | 0.507 | 0.535 | 0.028 | -0.0396 | [-0.1535,0.0706] | 0.8070291095586958 |
| CB_hw_keep80 | 3427 | 0.092 | 0.501 | 0.533 | 0.033 | -0.0212 | [-0.1325,0.0837] | 0.7235798159314504 |
| CB_hw_keep90 | 3824 | 0.110 | 0.500 | 0.524 | 0.024 | -0.0281 | [-0.1314,0.0719] | 0.7732824235364332 |
| LGBM_base_keep70 | 3629 | 0.113 | 0.497 | 0.516 | 0.019 | -0.0217 | [-0.1182,0.0610] | 0.7667760322737182 |
| LGBM_base_keep80 | 3664 | 0.113 | 0.494 | 0.510 | 0.016 | -0.0312 | [-0.1321,0.0504] | 0.830270179595517 |
| LGBM_base_keep90 | 3879 | 0.118 | 0.497 | 0.523 | 0.026 | -0.0141 | [-0.1085,0.0679] | 0.6992974101184701 |
| LGBM_hw_keep70 | 3109 | 0.083 | 0.497 | 0.518 | 0.021 | -0.0539 | [-0.1757,0.0539] | 0.8468738603671138 |
| LGBM_hw_keep80 | 3540 | 0.099 | 0.494 | 0.521 | 0.027 | -0.0403 | [-0.1384,0.0495] | 0.8466600033316676 |
| LGBM_hw_keep90 | 3925 | 0.114 | 0.500 | 0.538 | 0.038 | -0.0054 | [-0.0805,0.0715] | 0.6138856497677087 |

**|AS| reduction vs unfiltered test base (target >=50%):**
| arm | delta |AS| | 95% CI | base |AS| | q(BH) |
|---|---|---|---|---|
| LGBM_base_keep80 | -0.0103 | [-0.0710,0.0524] | 0.0365 | 0.8019418861997571 |
| LGBM_base_keep70 | -0.0084 | [-0.0675,0.0565] | 0.0365 | 0.8291628833470589 |
| LGBM_base_keep90 | -0.0071 | [-0.0681,0.0548] | 0.0365 | 0.8468738603671138 |
| LGBM_hw_keep70 | -0.0064 | [-0.0696,0.0647] | 0.0365 | 0.8468738603671138 |
| CB_hw_keep90 | -0.0064 | [-0.0648,0.0584] | 0.0365 | 0.8468738603671138 |
| LGBM_hw_keep80 | -0.0050 | [-0.0669,0.0624] | 0.0365 | 0.8748377489107795 |
| CB_hw_keep70 | -0.0018 | [-0.0679,0.0689] | 0.0365 | 0.9328135932033983 |
| LGBM_hw_keep90 | 0.0004 | [-0.0663,0.0626] | 0.0365 | 0.9635182408795601 |
| CB_hw_keep80 | -0.0005 | [-0.0645,0.0719] | 0.0365 | 0.9635182408795601 |

## 10. F1/F2 Sharp-Steam Lag (odds_hist.db, read-only)
- not run: cannot insert line, already exists

## 11. Multiplicity & Gates
- Formal tests=153 (with p=152); BH<=0.05=132; Holm<=0.05=0; family BH<=0.05=132 (Benjamini-Hochberg + Holm across all formal tests; family BH stored).
- F3 coverage gate=True; taker ROI beats BOTH=False (n=0); maker ROI=False (n=0); score beats BOTH=False (n=0); |AS| reduction >=50%=False (n=0); F1/F2 hist score=False (n=0).
- EDGE requires full F3 coverage AND (a real-ask taker arm with ROI>0 whose clustered 95% CI is >0 AND whose paired ROI difference vs BOTH B1_market_close and Kalshi mid has CI>0, all BH q<=0.05, or a fill-conditional maker ROI arm with gid- and ET-date-clustered CI>0 and BH q<=0.05). DEPLOYABLE FIX requires OOS Brier/logloss strictly beating BOTH B1_market_close and Kalshi mid (delta<0, CI<0, q<=0.05) OR >=50% fill-conditional maker |AS| reduction (CI<0, q<=0.05).

## 12. Verdict & Disclosures
**Verdict: `NO EDGE`**

**Disclosures / limitations (mandatory):**
- Snapshot cadence is ~30 minutes, so a true 2-15 minute adjacent-rung re-centering lag is structurally unresolvable; latency settings of 30/60/120 s all resolve to the NEXT snapshot (realized latency is reported per arm).
- Empirical share of adjacent rungs that re-centre within 180 min of a sweep = 0.6994320468673136; a large share of 'adjacent' rungs sweep in the SAME snapshot because the ladder reprices as a unit -- that is the null, not a signal.
- Only a small minority of adjacent rungs are >=3c below their anchored fair (asks carry roughly half a spread above fair), so candidate counts are small and every ROI cell is reported with its n.
- NBA/NHL totals and spreads have zero settled rows in results.jsonl; they are excluded from all ROI/scoring cells and appear only in detector-yield counts.
- Model probabilities use the full-ladder fit when the signal ladder did not sweep at the signal snapshot; that row is in-sample for its own rung and is a shrinkage, disclosed as such.
- Arm B is evaluated on the offline shadow fill cache (fbq404_work/shadow_sim.parquet), not on live orders; hazard suppression thresholds are TRAIN-set hazard quantiles and the test window is the last 40% of shadow dates.
- No DB writes (all sqlite opened with ?mode=ro), no live wiring, no orders/API/secrets/bets, no git push; new files are confined to research/freebuff_runs/.

- Runtime 397.6 s; seed=6652026; B=2000; all inputs read-only (parquet / `?mode=ro` sqlite); no DB writes, no live wiring, no orders/APIs/secrets/bets, no git push.
- Report: `fbq665_cos091_ap20261225_2015_hawkes_quote_velocity_adjacent_rung_lag.md` | metrics: `fbq665_cos091_ap20261225_2015_hawkes_quote_velocity_adjacent_rung_lag.json` | raw: `fbq665_hawkes_ladder_lag.json`.
