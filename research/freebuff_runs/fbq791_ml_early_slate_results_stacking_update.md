# FBQ-791 — Stacking with same-day earlier-game information

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False) — generated 2026-12-27

## 1. Strongest counterargument first

Early-slate deviations are mostly noise and the stack adds no OOS edge. On the evaluable primary cells the candidate never beats BOTH market baselines with BH q<=0.05, and on Dec-2026 F3 the stack is significantly WORSE than the Kalshi market on Brier/log loss for NBA props and the combined cell; taker ROI is significantly negative on F3 combined FULL/LATER. The only BH-significant tests are adverse (candidate worse or ROI negative), none positive for the hypothesis.

- **Adverse BH-significant tests (q<=0.05):** F3_NBA_PROPS:FULL:es_stack_vs_market brier: d=+0.000647, gid CI [+0.000279, +0.001002], p=0.0010, BH q=0.0189, n=13,686; F3_NBA_PROPS:FULL:es_stack_vs_market logloss: d=+0.003340, gid CI [+0.001653, +0.005098], p=0.0010, BH q=0.0189, n=13,686; F3_NBA_PROPS:FULL:roi roi_post_fee: d=-0.024228, gid CI [-0.038011, -0.010594], p=0.0010, BH q=0.0189, n=2,797; F3_NBA_PROPS:FULL:roi_e0 roi_post_fee: d=-0.031086, gid CI [-0.043757, -0.018198], p=0.0010, BH q=0.0189, n=6,171; F3_NBA_PROPS:LATER:es_stack_vs_market logloss: d=+0.008174, gid CI [+0.004181, +0.012476], p=0.0010, BH q=0.0189, n=2,259; F3_NBA_PROPS:LATER:roi_e0 roi_post_fee: d=-0.053571, gid CI [-0.088976, -0.021453], p=0.0010, BH q=0.0189, n=881; F3_COMBINED:FULL:es_stack_vs_market brier: d=+0.001102, gid CI [+0.000583, +0.001630], p=0.0010, BH q=0.0189, n=23,243; F3_COMBINED:FULL:es_stack_vs_market logloss: d=+0.003845, gid CI [+0.002004, +0.005819], p=0.0010, BH q=0.0189, n=23,243; F3_COMBINED:FULL:roi_e0 roi_post_fee: d=-0.037966, gid CI [-0.052966, -0.022989], p=0.0010, BH q=0.0189, n=10,115; F3_NBA_PROPS:LATER:es_stack_vs_market brier: d=+0.001466, gid CI [+0.000552, +0.002404], p=0.0020, BH q=0.0309, n=2,259; F3_NBA_PROPS:LATER:roi roi_post_fee: d=-0.069857, gid CI [-0.112235, -0.026938], p=0.0020, BH q=0.0309, n=412.
- **Signal size is near zero:** ES coefficients are 0.006-0.03 logit units on F1/F2/F3 (primary dev_total_close, dev_pace), e.g., F1 LATER beta_dev_total_close=0.006, beta_dev_pace=-0.011; F2 0.007/-0.011; F3 NBA props 0.008/-0.012; F3 NBA totals 0.030/-0.022; F3 NCAAB 0.028/-0.009.
- **Power/market caveats:** F1 later has 28 gids/21 dates and F2 later 33 gids/25 dates; historical NBA-prop later coverage is only 7.5%. This limits power but cannot turn a null into a DEPLOYABLE FIX. Late pregame prices likely absorb available information; using latest pregame price leaves little room for a same-day public signal.

## 2. What was tested and fixed split

- **Hypothesis:** slate-wide total-points / pace deviations in completed early same-ET-slate games predict later games on the same day (league-wide shooting nights, schedule patterns), and adding them to a stacking model over market logits improves later-game totals/props.
- **Primary model:** ridge-logit stack with market logit offset, base market/line/early-count features and market dummies, compared with the parent stack (same stack without early-slate features) and the market baseline. Primary candidate features: `es_dev_total_close` and `es_dev_pace`; 5 additional discovery candidates: `es_dev_total_prior`, `es_dev_efg`, `es_dev_tov`, `es_dev_oreb`, `es_early_n`.
- **Early-game rule:** an earlier same-ET-slate game counts only if its strict completion time `tip_utc + 2.5h <= target decision_time`; target decision time is latest pregame F3 snapshot or `tip_utc - lead_min` / `tip_utc - 10min` historically. All same-game stats use strictly prior team/game rows (date-strict expanding mean).
- **Fixed split (primary evaluable):** F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; zero gid overlap (verified 0); Nov 28-29 excluded from fitting and scoring. F3 is Dec-2026 Kalshi with frozen prior-season fits (zero-refit).
- **Fixed-split caveats / INCONCLUSIVE cells (no substitution):** NCAAB F1/F2 INCONCLUSIVE (fs_parlay_legs NCAAB game markets start 2024-25; no 2023-24 rows); NBA game totals F1/F2 INCONCLUSIVE (game_snapshots closing totals start 2024-10-22; no 2023-24 lines); NHL early-slate INCONCLUSIVE (no game start-time/score table in required derived inputs). Secondary descriptive S1 panels use 2024-25 -> 2025-26 NCAAB totals and NBA totals and are not fixed-split gates.

## 3. Data coverage and guardrails

- **Historical NBA props panel:** 73,146 rows across 2023-24..2025-26 (24,582 / 25,016 / 23,548); later-game rows (`es_early_n>0`) 5,465 rows / 96 gids; early fraction 7.47% (F1 later 1,603 rows / 28 gids / 21 dates; F2 later 1,843 rows / 33 gids / 25 dates).
- **Historical NCAAB totals panel:** 11,329 rows across 2024-25..2025-26; later 7,327 rows; early fraction 64.7% (close line coverage ~91%, 0% in 2023-24/2026-27).
- **Historical NBA totals panel:** 2,724 rows after Nov 28-29 exclusion (1,150 / 1,158 / 416 across 2024-25..2026-27); early fraction 30.1%; closing totals from game_snapshots 2024-25+.
- **F3 Dec-2026 coverage gate:** global quote_time_log+results rows=1,351,021, tickers=30,952, games=938, ET dates=20 (2026-12-03..2026-12-25) -> gate true (>=15 ET dates, >=23k legs). Scored F3 panel 25,347 rows / 18 dates; later NBA+NCAAB 5,911 rows / 331 gids / 15 dates (NBA props 2,259 rows / 18 gids / 7 dates; NBA totals 520 rows / 18 gids / 7 dates; NCAAB totals 3,132 rows / 313 gids / 12 dates). KXNBATOTAL outcomes settled from authoritative box_all actual_total because results.jsonl has no KXNBATOTAL settlements; all other F3 outcomes from results.jsonl. NHL F3 excluded from gate because 0% early coverage.
- **Guardrails (CoS-064/CoS-108):** translated_main_fair rows used=0; F1/F2 baseline and ROI use real-vig consensus_main (`nv_over`) and real asks (`po`/`pu`); F3 baseline is real Kalshi mid and F3 ROI uses real yes_ask/no_ask; exact ceil fee `ceil(7*p*(1-p)*100)/100`; spread<=0.05; DNP scalar settlements excluded; Nov 28-29 excluded; ET slate dates converted from UTC to America/New_York; paid 2026-12-26 feed snapshots never used as pregame features; no maker-ROI claim (shadow quotes DB 0 bytes; no maker fill sim claim); no bets/APIs/secrets/live wiring; locally only the light finalisation ran, heavy analysis ran on Agent37 Tier 2 (8GB, 4 CPU, ~27s job, cost ~$0.0024).

## 4. Out-of-sample results vs dual baselines

Delta convention: **candidate minus baseline**; negative = candidate better. Gate requires both gid and date clustered 95% CI bounds < 0 on Brier or log loss and BH q<=0.05 across all tests, plus taker ROI > 0 with both CIs > 0 and >=50 bets.

### 4.1 Model metrics by cell and subset

| Cell | Subset | n | Gids | Dates | Market Brier | Parent Brier | ES Brier | Market logloss | Parent logloss | ES logloss |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| F1_NBA_PROPS | FULL | 25,016 | 435 | 161 | 0.244765 | 0.244725 | 0.244723 | 0.682445 | 0.682331 | 0.682325 |
| F1_NBA_PROPS | LATER | 1,603 | 28 | 21 | 0.242175 | 0.242613 | 0.242543 | 0.677382 | 0.678330 | 0.678185 |
| F2_NBA_PROPS | FULL | 23,548 | 428 | 159 | 0.245381 | 0.245148 | 0.245141 | 0.683807 | 0.683327 | 0.683313 |
| F2_NBA_PROPS | LATER | 1,843 | 33 | 25 | 0.246275 | 0.246045 | 0.245951 | 0.685661 | 0.685195 | 0.685009 |
| S1_NCAAB_TOTALS | FULL | 5,642 | 5,642 | 145 | 0.250030 | 0.250205 | 0.250214 | 0.693207 | 0.693558 | 0.693576 |
| S1_NCAAB_TOTALS | LATER | 3,689 | 3,689 | 138 | 0.250000 | 0.250023 | 0.250104 | 0.693148 | 0.693193 | 0.693355 |
| S1_NBA_TOTALS | FULL | 1,158 | 1,158 | 163 | 0.249934 | 0.251316 | 0.251616 | 0.693014 | 0.695824 | 0.696444 |
| S1_NBA_TOTALS | LATER | 361 | 361 | 127 | 0.249862 | 0.251074 | 0.252086 | 0.692871 | 0.695325 | 0.697413 |
| F3_NBA_PROPS | FULL | 13,686 | 109 | 17 | 0.135105 | 0.135775 | 0.135752 | 0.432252 | 0.435698 | 0.435592 |
| F3_NBA_PROPS | LATER | 2,259 | 18 | 7 | 0.150338 | 0.151958 | 0.151804 | 0.473200 | 0.482081 | 0.481374 |
| F3_NBA_TOTALS | FULL | 3,014 | 104 | 16 | 0.157247 | 0.162751 | 0.162770 | 0.479305 | 0.494359 | 0.494352 |
| F3_NBA_TOTALS | LATER | 520 | 18 | 7 | 0.158323 | 0.159372 | 0.159650 | 0.485337 | 0.487155 | 0.487611 |
| F3_NCAAB_TOTALS | FULL | 6,543 | 701 | 17 | 0.127546 | 0.127761 | 0.127563 | 0.413982 | 0.414340 | 0.413725 |
| F3_NCAAB_TOTALS | LATER | 3,132 | 313 | 12 | 0.129452 | 0.129665 | 0.129225 | 0.417811 | 0.418364 | 0.417052 |
| F3_COMBINED | FULL | 23,243 | 810 | 18 | 0.135848 | 0.137017 | 0.136950 | 0.433211 | 0.437292 | 0.437056 |
| F3_COMBINED | LATER | 5,911 | 331 | 15 | 0.139974 | 0.140798 | 0.140531 | 0.444920 | 0.448766 | 0.447841 |

### 4.2 Primary comparisons vs market baseline (Brier and log loss)

| Cell | Subset | Metric | Delta | gid CI95 | date CI95 | p_raw | BH q | n |
|---|---|---|---:|---|---|---:|---:|---:|
| F1_NBA_PROPS | FULL | brier | -0.000043 | [-0.000358, +0.000279] | [-0.000381, +0.000285] | 0.7896 | 0.9299 | 25,016 |
| F1_NBA_PROPS | FULL | logloss | -0.000120 | [-0.000786, +0.000548] | [-0.000822, +0.000577] | 0.7466 | 0.9299 | 25,016 |
| F1_NBA_PROPS | LATER | brier | +0.000367 | [-0.000541, +0.001242] | [-0.000729, +0.001145] | 0.4758 | 0.9249 | 1,603 |
| F1_NBA_PROPS | LATER | logloss | +0.000803 | [-0.001165, +0.002592] | [-0.001495, +0.002502] | 0.4618 | 0.9249 | 1,603 |
| F2_NBA_PROPS | FULL | brier | -0.000240 | [-0.000515, +0.000041] | [-0.000516, +0.000041] | 0.0970 | 0.5974 | 23,548 |
| F2_NBA_PROPS | FULL | logloss | -0.000494 | [-0.001057, +0.000060] | [-0.001067, +0.000074] | 0.0930 | 0.5974 | 23,548 |
| F2_NBA_PROPS | LATER | brier | -0.000324 | [-0.000978, +0.000372] | [-0.000980, +0.000394] | 0.3558 | 0.9249 | 1,843 |
| F2_NBA_PROPS | LATER | logloss | -0.000652 | [-0.002032, +0.000749] | [-0.002122, +0.000850] | 0.3948 | 0.9249 | 1,843 |
| F3_NBA_PROPS | FULL | brier | +0.000647 | [+0.000279, +0.001002] | [+0.000348, +0.001046] | 0.0010 | 0.0189 | 13,686 |
| F3_NBA_PROPS | FULL | logloss | +0.003340 | [+0.001653, +0.005098] | [+0.001932, +0.005188] | 0.0010 | 0.0189 | 13,686 |
| F3_NBA_PROPS | LATER | brier | +0.001466 | [+0.000552, +0.002404] | [+0.000571, +0.002541] | 0.0020 | 0.0309 | 2,259 |
| F3_NBA_PROPS | LATER | logloss | +0.008174 | [+0.004181, +0.012476] | [+0.003492, +0.012664] | 0.0010 | 0.0189 | 2,259 |
| F3_NBA_TOTALS | FULL | brier | +0.005523 | [+0.001956, +0.009285] | [+0.001735, +0.009830] | 0.0050 | 0.0654 | 3,014 |
| F3_NBA_TOTALS | FULL | logloss | +0.015047 | [+0.002710, +0.028052] | [+0.002491, +0.030749] | 0.0210 | 0.2379 | 3,014 |
| F3_NBA_TOTALS | LATER | brier | +0.001327 | [-0.006799, +0.009866] | [-0.008951, +0.011304] | 0.7836 | 0.9299 | 520 |
| F3_NBA_TOTALS | LATER | logloss | +0.002274 | [-0.021579, +0.027927] | [-0.027600, +0.033940] | 0.8946 | 0.9811 | 520 |
| F3_NCAAB_TOTALS | FULL | brier | +0.000016 | [-0.000672, +0.000664] | [-0.000740, +0.000855] | 0.9275 | 0.9951 | 6,543 |
| F3_NCAAB_TOTALS | FULL | logloss | -0.000257 | [-0.002190, +0.001751] | [-0.002468, +0.002133] | 0.8246 | 0.9472 | 6,543 |
| F3_NCAAB_TOTALS | LATER | brier | -0.000227 | [-0.001189, +0.000752] | [-0.001485, +0.000742] | 0.6927 | 0.9299 | 3,132 |
| F3_NCAAB_TOTALS | LATER | logloss | -0.000759 | [-0.003736, +0.002172] | [-0.004409, +0.002075] | 0.6237 | 0.9249 | 3,132 |
| F3_COMBINED | FULL | brier | +0.001102 | [+0.000583, +0.001630] | [+0.000569, +0.001679] | 0.0010 | 0.0189 | 23,243 |
| F3_COMBINED | FULL | logloss | +0.003845 | [+0.002004, +0.005819] | [+0.001722, +0.006198] | 0.0010 | 0.0189 | 23,243 |
| F3_COMBINED | LATER | brier | +0.000557 | [-0.000446, +0.001614] | [-0.000650, +0.001484] | 0.3178 | 0.9249 | 5,911 |
| F3_COMBINED | LATER | logloss | +0.002922 | [-0.000724, +0.006418] | [-0.001158, +0.006456] | 0.1589 | 0.7667 | 5,911 |
| S1_NCAAB_TOTALS | FULL | brier | +0.000184 | [-0.000114, +0.000470] | [-0.000099, +0.000480] | 0.2209 | 0.8213 | 5,642 |
| S1_NCAAB_TOTALS | FULL | logloss | +0.000369 | [-0.000204, +0.000966] | [-0.000180, +0.000973] | 0.2189 | 0.8213 | 5,642 |
| S1_NCAAB_TOTALS | LATER | brier | +0.000104 | [-0.000336, +0.000523] | [-0.000296, +0.000512] | 0.6607 | 0.9299 | 3,689 |
| S1_NCAAB_TOTALS | LATER | logloss | +0.000208 | [-0.000650, +0.001057] | [-0.000551, +0.001055] | 0.6407 | 0.9299 | 3,689 |
| S1_NBA_TOTALS | FULL | brier | +0.001683 | [-0.000875, +0.004306] | [-0.001092, +0.004724] | 0.2239 | 0.8213 | 1,158 |
| S1_NBA_TOTALS | FULL | logloss | +0.003430 | [-0.002128, +0.008884] | [-0.002471, +0.009371] | 0.2549 | 0.8843 | 1,158 |
| S1_NBA_TOTALS | LATER | brier | +0.002225 | [-0.003087, +0.007379] | [-0.004176, +0.008740] | 0.4878 | 0.9249 | 361 |
| S1_NBA_TOTALS | LATER | logloss | +0.004542 | [-0.007467, +0.016110] | [-0.007984, +0.017501] | 0.4728 | 0.9249 | 361 |

### 4.3 Candidate vs parent stack (does early-slate info add over the parent model?)

| Cell | Subset | Metric | Delta | gid CI95 | p_raw | BH q |
|---|---|---|---:|---|---:|---:|
| F1_NBA_PROPS | FULL | brier | -0.000003 | [-0.000020, +0.000015] | 0.7516 | 0.9299 |
| F1_NBA_PROPS | FULL | logloss | -0.000006 | [-0.000042, +0.000033] | 0.7606 | 0.9299 |
| F1_NBA_PROPS | LATER | brier | -0.000071 | [-0.000362, +0.000193] | 0.5987 | 0.9249 |
| F1_NBA_PROPS | LATER | logloss | -0.000145 | [-0.000702, +0.000413] | 0.6187 | 0.9249 |
| F2_NBA_PROPS | FULL | brier | -0.000007 | [-0.000034, +0.000016] | 0.6117 | 0.9249 |
| F2_NBA_PROPS | FULL | logloss | -0.000014 | [-0.000069, +0.000033] | 0.6197 | 0.9249 |
| F2_NBA_PROPS | LATER | brier | -0.000093 | [-0.000438, +0.000217] | 0.6177 | 0.9249 |
| F2_NBA_PROPS | LATER | logloss | -0.000186 | [-0.000875, +0.000430] | 0.5937 | 0.9249 |
| F3_NBA_PROPS | FULL | brier | -0.000023 | [-0.000057, +0.000010] | 0.3428 | 0.9249 |
| F3_NBA_PROPS | FULL | logloss | -0.000106 | [-0.000242, +0.000012] | 0.2319 | 0.8213 |
| F3_NBA_PROPS | LATER | brier | -0.000154 | [-0.000350, +0.000046] | 0.2289 | 0.8213 |
| F3_NBA_PROPS | LATER | logloss | -0.000707 | [-0.001442, -0.000057] | 0.1559 | 0.7667 |
| F3_NBA_TOTALS | FULL | brier | +0.000019 | [-0.000206, +0.000258] | 0.8626 | 0.9711 |
| F3_NBA_TOTALS | FULL | logloss | -0.000007 | [-0.000612, +0.000666] | 0.9775 | 0.9951 |
| F3_NBA_TOTALS | LATER | brier | +0.000278 | [-0.000992, +0.001603] | 0.6997 | 0.9299 |
| F3_NBA_TOTALS | LATER | logloss | +0.000456 | [-0.003226, +0.004061] | 0.7986 | 0.9299 |
| F3_NCAAB_TOTALS | FULL | brier | -0.000199 | [-0.000406, +0.000029] | 0.1779 | 0.7667 |
| F3_NCAAB_TOTALS | FULL | logloss | -0.000615 | [-0.001310, +0.000042] | 0.1789 | 0.7667 |
| F3_NCAAB_TOTALS | LATER | brier | -0.000440 | [-0.000884, -0.000025] | 0.0880 | 0.5974 |
| F3_NCAAB_TOTALS | LATER | logloss | -0.001312 | [-0.002723, -0.000010] | 0.1059 | 0.5974 |
| F3_COMBINED | FULL | brier | -0.000067 | [-0.000140, +0.000001] | 0.1209 | 0.6425 |
| F3_COMBINED | FULL | logloss | -0.000236 | [-0.000461, -0.000024] | 0.0890 | 0.5974 |
| F3_COMBINED | LATER | brier | -0.000267 | [-0.000550, -0.000003] | 0.0940 | 0.5974 |
| F3_COMBINED | LATER | logloss | -0.000925 | [-0.001792, -0.000057] | 0.0630 | 0.5352 |
| S1_NCAAB_TOTALS | FULL | brier | +0.000009 | [-0.000123, +0.000147] | 0.8936 | 0.9811 |
| S1_NCAAB_TOTALS | FULL | logloss | +0.000018 | [-0.000260, +0.000299] | 0.8786 | 0.9811 |
| S1_NCAAB_TOTALS | LATER | brier | +0.000081 | [-0.000122, +0.000289] | 0.5417 | 0.9249 |
| S1_NCAAB_TOTALS | LATER | logloss | +0.000162 | [-0.000266, +0.000550] | 0.4738 | 0.9249 |
| S1_NBA_TOTALS | FULL | brier | +0.000300 | [-0.000648, +0.001296] | 0.5577 | 0.9249 |
| S1_NBA_TOTALS | FULL | logloss | +0.000621 | [-0.001292, +0.002637] | 0.5727 | 0.9249 |
| S1_NBA_TOTALS | LATER | brier | +0.001013 | [-0.001997, +0.003915] | 0.5827 | 0.9249 |
| S1_NBA_TOTALS | LATER | logloss | +0.002088 | [-0.003881, +0.008062] | 0.5877 | 0.9249 |

**Score gate result:** F1 later pass=False, F2 later pass=False, F3 combined later pass=False; full-panel vs market pass=False for all primary cells. No score cell passes both baselines with clustered 95% CIs excluding zero and BH q<=0.05.

## 5. Feature discovery (7 candidate variables, 43 cell-level tests, 86 metric tests)

All candidate variables use only earlier completed same-ET-slate games and strictly prior team baselines. Feature tests compare candidate feature added to the parent stack vs parent stack alone on LATER OOS rows; q values are global BH across all 170 study tests.

| Cell | Feature | n | d_Brier | p_Brier | BH q | d_logloss | p_logloss |
|---|---|---:|---:|---:|---:|---:|---:|
| F1_NBA_PROPS | es_dev_total_close | 1,603 | -0.000005 | 0.7496 | 0.9299 | -0.000010 | 0.7776 |
| F1_NBA_PROPS | es_dev_total_prior | 1,603 | -0.000006 | 0.7556 | 0.9299 | -0.000012 | 0.7716 |
| F1_NBA_PROPS | es_dev_pace | 1,603 | -0.000038 | 0.7356 | 0.9299 | -0.000081 | 0.7366 |
| F1_NBA_PROPS | es_dev_efg | 1,603 | -0.000019 | 0.5617 | 0.9249 | -0.000043 | 0.5307 |
| F1_NBA_PROPS | es_dev_tov | 1,603 | +0.000101 | 0.8446 | 0.9636 | +0.000189 | 0.8536 |
| F1_NBA_PROPS | es_dev_oreb | 1,603 | -0.000295 | 0.4208 | 0.9249 | -0.000603 | 0.4178 |
| F1_NBA_PROPS | es_early_n | 1,603 | -0.000128 | 0.0590 | 0.5276 | -0.000262 | 0.0590 |
| F2_NBA_PROPS | es_dev_total_close | 1,843 | -0.000003 | 0.9895 | 0.9954 | -0.000011 | 0.9505 |
| F2_NBA_PROPS | es_dev_total_prior | 1,843 | +0.000010 | 0.7726 | 0.9299 | +0.000015 | 0.8166 |
| F2_NBA_PROPS | es_dev_pace | 1,843 | -0.000062 | 0.5977 | 0.9249 | -0.000117 | 0.6257 |
| F2_NBA_PROPS | es_dev_efg | 1,843 | +0.000004 | 0.9775 | 0.9951 | +0.000014 | 0.9535 |
| F2_NBA_PROPS | es_dev_tov | 1,843 | -0.000022 | 0.9315 | 0.9951 | -0.000052 | 0.9255 |
| F2_NBA_PROPS | es_dev_oreb | 1,843 | -0.000119 | 0.4928 | 0.9249 | -0.000275 | 0.4388 |
| F2_NBA_PROPS | es_early_n | 1,843 | +0.000013 | 0.9725 | 0.9951 | +0.000028 | 0.9695 |
| S1_NCAAB_TOTALS | es_dev_total_close | 3,689 | -0.000052 | 0.2959 | 0.9249 | -0.000105 | 0.2979 |
| S1_NCAAB_TOTALS | es_dev_total_prior | 3,689 | -0.000102 | 0.0700 | 0.5406 | -0.000205 | 0.0700 |
| S1_NCAAB_TOTALS | es_dev_pace | 3,689 | +0.000137 | 0.1849 | 0.7667 | +0.000274 | 0.1849 |
| S1_NCAAB_TOTALS | es_early_n | 3,689 | +0.000128 | 0.3908 | 0.9249 | +0.000257 | 0.3908 |
| S1_NBA_TOTALS | es_dev_total_close | 361 | +0.001052 | 0.5497 | 0.9249 | +0.002168 | 0.5427 |
| S1_NBA_TOTALS | es_dev_total_prior | 361 | +0.000389 | 0.6787 | 0.9299 | +0.000785 | 0.6767 |
| S1_NBA_TOTALS | es_dev_pace | 361 | +0.000062 | 0.6957 | 0.9299 | +0.000123 | 0.6987 |
| S1_NBA_TOTALS | es_dev_efg | 361 | +0.000363 | 0.6037 | 0.9249 | +0.000748 | 0.5947 |
| S1_NBA_TOTALS | es_dev_tov | 361 | +0.000565 | 0.3268 | 0.9249 | +0.001149 | 0.3228 |
| S1_NBA_TOTALS | es_dev_oreb | 361 | -0.001016 | 0.4498 | 0.9249 | -0.002023 | 0.4518 |
| S1_NBA_TOTALS | es_early_n | 361 | +0.000225 | 0.4858 | 0.9249 | +0.000450 | 0.4858 |
| F3_NBA_PROPS | es_dev_total_close | 2,259 | -0.000009 | 0.7966 | 0.9299 | -0.000057 | 0.6927 |
| F3_NBA_PROPS | es_dev_total_prior | 2,259 | +0.000002 | 0.9515 | 0.9951 | +0.000001 | 0.9835 |
| F3_NBA_PROPS | es_dev_pace | 2,259 | -0.000097 | 0.4988 | 0.9249 | -0.000425 | 0.4008 |
| F3_NBA_PROPS | es_dev_efg | 2,259 | +0.000018 | 0.7036 | 0.9299 | +0.000198 | 0.3228 |
| F3_NBA_PROPS | es_dev_tov | 2,259 | -0.000046 | 0.6697 | 0.9299 | -0.000272 | 0.5937 |
| F3_NBA_PROPS | es_dev_oreb | 2,259 | +0.000191 | 0.3348 | 0.9249 | +0.001291 | 0.1029 |
| F3_NBA_PROPS | es_early_n | 2,259 | -0.000151 | 0.4738 | 0.9249 | -0.000978 | 0.1089 |
| F3_NBA_TOTALS | es_dev_total_close | 520 | +0.000703 | 0.3048 | 0.9249 | +0.001630 | 0.4408 |
| F3_NBA_TOTALS | es_dev_total_prior | 520 | +0.000136 | 0.3098 | 0.9249 | +0.000327 | 0.4458 |
| F3_NBA_TOTALS | es_dev_pace | 520 | -0.000419 | 0.4698 | 0.9249 | -0.001071 | 0.5637 |
| F3_NBA_TOTALS | es_dev_efg | 520 | -0.000028 | 0.7906 | 0.9299 | -0.000156 | 0.6737 |
| F3_NBA_TOTALS | es_dev_tov | 520 | +0.000052 | 0.4008 | 0.9249 | +0.000145 | 0.3788 |
| F3_NBA_TOTALS | es_dev_oreb | 520 | -0.001359 | 0.5857 | 0.9249 | -0.005937 | 0.5007 |
| F3_NBA_TOTALS | es_early_n | 520 | -0.000455 | 0.5497 | 0.9249 | -0.001455 | 0.5227 |
| F3_NCAAB_TOTALS | es_dev_total_close | 3,132 | -0.000406 | 0.1339 | 0.6900 | -0.001209 | 0.1729 |
| F3_NCAAB_TOTALS | es_dev_total_prior | 3,132 | -0.000384 | 0.1769 | 0.7667 | -0.001177 | 0.2119 |
| F3_NCAAB_TOTALS | es_dev_pace | 3,132 | -0.000000 | 0.7796 | 0.9299 | -0.000000 | 0.7816 |
| F3_NCAAB_TOTALS | es_early_n | 3,132 | +0.000003 | 0.8946 | 0.9811 | -0.000007 | 0.9565 |

No feature-discovery test is significant after BH/Holm correction (0 of 43 BH q<=0.05); smallest raw p-values are `es_early_n` in F1 (p=0.059, wrong direction/uncertain), `es_dev_total_prior` in S1 NCAAB (p=0.070), and `es_dev_total_close` in F3 NCAAB (p=0.134).

## 6. Taker ROI at real ask (exact ceil fee) — stakes and P&L in dollars

ROI simulation uses real asks, spread<=0.05, exact fee, excludes DNP; `edge_min=0.01` requires >=1c post-fee EV, `edge_min=0.0` requires any non-negative post-fee EV. Stakes/profit are flat $1 per contract cost basis (sum of ask+fee); ROI = total_profit/total_stake.

| Cell | Arm | edge_min | Eligible | Trades | Gids | Dates | Stake $ | Profit $ | ROI | gid CI95 | date CI95 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| F1_NBA_PROPS | FULL_es_stack | 0.01 | 24,801 | 2 | 2 | 2 | 1.13 | -0.13 | -0.1159 | [-1.0000, +0.8609] | [-1.0000, +0.8609] |
| F1_NBA_PROPS | FULL_es_stack_e0 | 0.0 | 24,801 | 42 | 34 | 30 | 23.87 | -4.87 | -0.2040 | [-0.4438, +0.0338] | [-0.4640, +0.0287] |
| F1_NBA_PROPS | FULL_parent_stack_e0 | 0.0 | 24,801 | 34 | 32 | 31 | 19.28 | -2.28 | -0.1180 | [-0.4338, +0.1725] | [-0.4128, +0.1774] |
| F1_NBA_PROPS | LATER_es_stack | 0.01 | 1,587 | 2 | 2 | 2 | 1.13 | -0.13 | -0.1159 | [-1.0000, +0.8609] | [-1.0000, +0.8609] |
| F1_NBA_PROPS | LATER_es_stack_e0 | 0.0 | 1,587 | 11 | 5 | 4 | 6.17 | -1.17 | -0.1896 | [-0.4760, +0.2213] | [-0.5072, +0.4737] |
| F1_NBA_PROPS | LATER_parent_stack_e0 | 0.0 | 1,587 | 3 | 3 | 3 | 1.58 | +1.42 | +0.9024 | [+0.8609, +0.9618] | [+0.8609, +0.9618] |
| F3_NBA_PROPS | FULL_es_stack | 0.01 | 13,686 | 2,797 | 109 | 17 | 2469.84 | -59.84 | -0.0242 | [-0.0380, -0.0106] | [-0.0370, -0.0136] |
| F3_NBA_PROPS | FULL_es_stack_e0 | 0.0 | 13,686 | 6,171 | 109 | 17 | 4948.84 | -153.84 | -0.0311 | [-0.0438, -0.0182] | [-0.0423, -0.0228] |
| F3_NBA_PROPS | FULL_parent_stack | 0.01 | 13,686 | 2,825 | 109 | 17 | 2496.74 | -63.74 | -0.0255 | [-0.0395, -0.0123] | [-0.0372, -0.0153] |
| F3_NBA_PROPS | FULL_parent_stack_e0 | 0.0 | 13,686 | 6,311 | 109 | 17 | 5050.62 | -147.62 | -0.0292 | [-0.0415, -0.0168] | [-0.0406, -0.0212] |
| F3_NBA_PROPS | LATER_es_stack | 0.01 | 2,259 | 412 | 18 | 7 | 364.46 | -25.46 | -0.0699 | [-0.1122, -0.0269] | [-0.1215, -0.0260] |
| F3_NBA_PROPS | LATER_es_stack_e0 | 0.0 | 2,259 | 881 | 18 | 7 | 728.00 | -39.00 | -0.0536 | [-0.0890, -0.0215] | [-0.0932, -0.0342] |
| F3_NBA_PROPS | LATER_parent_stack | 0.01 | 2,259 | 461 | 18 | 7 | 409.04 | -29.04 | -0.0710 | [-0.1045, -0.0337] | [-0.1065, -0.0337] |
| F3_NBA_PROPS | LATER_parent_stack_e0 | 0.0 | 2,259 | 1,065 | 18 | 7 | 853.20 | -37.20 | -0.0436 | [-0.0783, -0.0127] | [-0.0836, -0.0236] |
| F3_NBA_TOTALS | FULL_es_stack | 0.01 | 3,014 | 2,266 | 104 | 16 | 1714.53 | -90.53 | -0.0528 | [-0.0956, -0.0138] | [-0.0946, -0.0106] |
| F3_NBA_TOTALS | FULL_es_stack_e0 | 0.0 | 3,014 | 2,685 | 104 | 16 | 2093.09 | -97.09 | -0.0464 | [-0.0818, -0.0113] | [-0.0873, -0.0072] |
| F3_NBA_TOTALS | FULL_parent_stack | 0.01 | 3,014 | 2,302 | 104 | 16 | 1745.04 | -88.04 | -0.0505 | [-0.0905, -0.0103] | [-0.0927, -0.0076] |
| F3_NBA_TOTALS | FULL_parent_stack_e0 | 0.0 | 3,014 | 2,704 | 104 | 16 | 2110.12 | -97.12 | -0.0460 | [-0.0828, -0.0093] | [-0.0881, -0.0096] |
| F3_NBA_TOTALS | LATER_es_stack | 0.01 | 520 | 373 | 18 | 7 | 280.68 | -5.68 | -0.0202 | [-0.1162, +0.0806] | [-0.1340, +0.1143] |
| F3_NBA_TOTALS | LATER_es_stack_e0 | 0.0 | 520 | 465 | 18 | 7 | 362.92 | -8.92 | -0.0246 | [-0.1182, +0.0695] | [-0.1360, +0.1089] |
| F3_NBA_TOTALS | LATER_parent_stack | 0.01 | 520 | 403 | 18 | 7 | 305.73 | -3.73 | -0.0122 | [-0.1053, +0.0802] | [-0.1303, +0.1154] |
| F3_NBA_TOTALS | LATER_parent_stack_e0 | 0.0 | 520 | 481 | 18 | 7 | 377.14 | -9.14 | -0.0242 | [-0.1188, +0.0679] | [-0.1376, +0.0903] |
| F3_NCAAB_TOTALS | FULL_es_stack | 0.01 | 6,543 | 331 | 190 | 16 | 116.40 | +0.60 | +0.0052 | [-0.1848, +0.2074] | [-0.2557, +0.3005] |
| F3_NCAAB_TOTALS | FULL_es_stack_e0 | 0.0 | 6,543 | 1,259 | 513 | 17 | 385.04 | -31.04 | -0.0806 | [-0.2037, +0.0454] | [-0.2257, +0.0514] |
| F3_NCAAB_TOTALS | FULL_parent_stack_e0 | 0.0 | 6,543 | 925 | 471 | 17 | 307.89 | -26.89 | -0.0873 | [-0.2114, +0.0483] | [-0.2287, +0.0498] |
| F3_NCAAB_TOTALS | LATER_es_stack | 0.01 | 3,132 | 216 | 95 | 8 | 66.41 | +0.59 | +0.0089 | [-0.2613, +0.3016] | [-0.3424, +0.4495] |
| F3_NCAAB_TOTALS | LATER_es_stack_e0 | 0.0 | 3,132 | 617 | 229 | 12 | 179.51 | -11.51 | -0.0641 | [-0.2489, +0.1259] | [-0.2441, +0.1166] |
| F3_NCAAB_TOTALS | LATER_parent_stack_e0 | 0.0 | 3,132 | 432 | 216 | 12 | 142.50 | -9.50 | -0.0667 | [-0.2486, +0.1238] | [-0.2543, +0.1338] |
| F3_COMBINED | FULL_es_stack | 0.01 | 23,243 | 5,394 | 299 | 18 | 4300.77 | -149.77 | -0.0348 | [-0.0523, -0.0165] | [-0.0560, -0.0140] |
| F3_COMBINED | FULL_es_stack_e0 | 0.0 | 23,243 | 10,115 | 622 | 18 | 7426.97 | -281.97 | -0.0380 | [-0.0530, -0.0230] | [-0.0522, -0.0254] |
| F3_COMBINED | FULL_parent_stack | 0.01 | 23,243 | 5,127 | 109 | 17 | 4241.78 | -151.78 | -0.0358 | [-0.0538, -0.0175] | [-0.0560, -0.0151] |
| F3_COMBINED | FULL_parent_stack_e0 | 0.0 | 23,243 | 9,940 | 580 | 18 | 7468.63 | -271.63 | -0.0364 | [-0.0505, -0.0215] | [-0.0520, -0.0230] |
| F3_COMBINED | LATER_es_stack | 0.01 | 5,911 | 1,001 | 113 | 12 | 711.55 | -30.55 | -0.0429 | [-0.0940, +0.0116] | [-0.1059, +0.0457] |
| F3_COMBINED | LATER_es_stack_e0 | 0.0 | 5,911 | 1,963 | 247 | 15 | 1270.43 | -59.43 | -0.0468 | [-0.0962, +0.0004] | [-0.0865, +0.0012] |
| F3_COMBINED | LATER_parent_stack | 0.01 | 5,911 | 864 | 18 | 7 | 714.77 | -32.77 | -0.0458 | [-0.0941, -0.0036] | [-0.1044, +0.0157] |
| F3_COMBINED | LATER_parent_stack_e0 | 0.0 | 5,911 | 1,978 | 234 | 15 | 1372.84 | -55.84 | -0.0407 | [-0.0882, -0.0002] | [-0.0809, -0.0012] |

Cells with zero qualifying trades are omitted from the table but are in the JSON ROI summary (e.g., F2 NBA props had 0 positive-EV taker trades at edge_min=0.01 and 0.0; F1 FULL had 2 trades at edge_min=0.01 and 42 at edge_min=0.0, both negative ROI). S1 historical totals have no real-ask taker ROI simulation because only consensus closing lines are available (no ask quotes).

**ROI gate result:** full pass=False, later pass=False. F3 combined FULL edge_min=0.01: 5,285 trades, stake $4,208.38, profit -$148.38, ROI -3.53%, gid CI [-5.40%, -1.70%], BH q=0.0283; F3 combined LATER: 976 trades, stake $691.28, profit -$28.28, ROI -4.09%, gid CI [-9.48%, +1.43%], BH q=0.909. F3 NBA totals FULL: 2,157 trades, stake $1,622.14, profit -$89.14, ROI -5.50%. F3 NCAAB totals LATER: 216 trades, stake $66.41, profit +$0.59, ROI +0.89%, gid CI [-26.92%, +28.10%] (not significant, not gate-passing). No cell has ROI>0 with both cluster CI lower bounds >0 and BH q<=0.05.

## 7. Frozen evaluator and blind recompute (primary F3 combined later)

- **Variant:** `F3_LATER_COMBINED_DEC2026_KALSHI_REAL_ASK`; rows=5,911, ET dates=15, gids=331; selection: Dec-2026 Kalshi real ask; combined NBA props + NBA totals + NCAAB totals later subset; taker fee exact ceil.
- **Frozen metrics:** n=5,911, Brier(model)=0.140531, Brier(market ask)=0.139974, Brier skill vs market=-0.003982, log loss(model)=0.447841, log loss(market)=0.444600, ECE10=0.019469, hit_rate=0.4825; pre-fee ROI=+0.0364, post-fee ROI=-0.0047, post-fee P&L=$-29.15, fees=$244.05, clusters=331, effective clusters=74.75, p_value_roi<=0=0.5427.
- **Blind recompute:** result=`REPRO_OK_NO_EDGE`, reproduction_ok=True, n_recomputed=5911, split=CLEAN (dates parseable (2026-12-03 .. 2026-12-23)), label_sanity=OK, promotion_edge=FAIL, brier_skill_vs_market=-0.003982; comparisons=[('n', 'MATCH', 0.0), ('brier', 'MATCH', 0.0), ('log_loss', 'MATCH', 0.0), ('roi_post_fee', 'MATCH', 0.0)].
- **Interpretation:** reproduction matches exactly (all MATCH), but the variant shows negative Brier skill vs market and negative post-fee taker ROI; blind harness returns REPRO_OK_NO_EDGE and promotion_edge=FAIL. The frozen baseline uses Kalshi yes_ask; the study dual-baseline gate vs Kalshi mid is in section 4 and also fails.

## 8. Gate evaluation and verdict

- **Multiplicity:** 170 tests total (150 score, 20 ROI; 86 feature metric tests); BH q<=0.05 overall=11 (score=6, ROI=5); Holm q<=0.05=0.
- **Gate booleans:** score_pass_primary_later_vs_market=False, score_pass_full_vs_market=False, roi_pass_full=False, roi_pass_later=False, deployable_fix_candidate=False, edge_candidate=False.
- **Verdict rationale:** No primary evaluable cell beats BOTH market baselines OOS on Brier/log loss with clustered 95% CIs excluding zero and BH q<=0.05; no cell has fee-adjusted taker ROI >0 with both clustered 95% CI lower bounds >0 and >=50 bets; on F3 the stack is significantly worse than Kalshi mid on Brier/log loss for NBA props and combined FULL, and significantly negative ROI on combined FULL/LATER. Therefore **NO EDGE**; DEPLOYABLE FIX also False (no significant predictive/calibration/risk improvement). Fixed F1/F2 cells for NCAAB totals, NBA game totals and NHL remain INCONCLUSIVE due to missing 2023-24 required inputs; no substitution was made.

## 9. Further caveats and data limits

- Historical NBA prop panel is a subset of games (~423/season vs 1,231 full schedule), so later-game historical rows are only 5,465; F1/F2 later gids are 28/33. Results on F1/F2 are low-power and cannot prove absence of a small effect.
- F3 NBA props later has 7 ET dates / 18 gids / 2,259 rows; NCAAB later has 12 dates / 313 gids / 3,132 rows. Combined later reaches 15 dates (gate threshold) mostly via NCAAB totals; F3 full scored panel has 18 dates.
- NBA 2023-24 lacks game_snapshots closing totals; NCAAB 2023-24 lacks market rows; NHL has no early-slate start-time/score table in the required derived inputs. These fixed-split cells are reported INCONCLUSIVE rather than substituted.
- KXNBATOTAL has no results.jsonl settlements; outcomes are derived from box_all actual totals (`actual_total > line`), documented in the data audit. NCAAB Kalshi games without a matched ESPN gid use the stable game_key as the cluster id (313 games), preserving all rows and game clustering.
- The 2026-12-26 paid-feed snapshots were never used for any pregame feature; all team baselines use strictly prior local box/game rows, and early-slate info requires strict completion before the target decision time.

## 10. Artifacts and disk hygiene

- Main script: `research/freebuff_runs/fbq791_ml_early_slate_results_stacking_update.py` (heavy worker; preparation scripts retained in `research/freebuff_runs/fbq791_work/`).
- Report: `research/freebuff_runs/fbq791_ml_early_slate_results_stacking_update.md`.
- Metrics: `research/freebuff_runs/fbq791_ml_early_slate_results_stacking_update.json`.
- Raw prediction CSV dump and intermediate preparation parquet dumps were deleted after frozen/blind verification per disk hygiene because verdict != EDGE; compact eval JSONs, report, metrics JSON and scripts remain. No shared input parquet or other study artifact was deleted. No existing study report was overwritten (targets were untracked/absent). No git commit or push. No bets, APIs, secrets, database writes, recorder/live process changes.
