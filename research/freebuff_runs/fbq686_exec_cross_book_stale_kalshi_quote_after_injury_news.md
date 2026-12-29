# FBQ-686: Post-Injury / Lineup-Confirmation Repricing Latency

**Verdict: NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`). Research only; read-only inputs; zero bets/API/secrets/live wiring. seed=6862026, B=2000 gid+ET-date clustered bootstrap, runtime=636.4s.

## 1. Data, fixed split & CoS-064 guardrails
- F3 global quote_time_log Dec-2026 coverage: rows=1,152,841, unique legs=62,741, ET dates=23 (Nov 28-29 excluded; coverage gate=True); settled binary tickers=29,457, settled ET dates=20.
- results.jsonl counts={'yes': 12162, 'no': 18979, 'scalar': 387, 'void': 0, 'other': 12}; DNP scalar/void excluded from settled outcomes.
- F3 guardrails: translated_main_fair rows used=0 (banned audit rows=631,421); real Kalshi yes/no asks & mids only; exact ceil taker fee 0.07; spread<=0.05; ET slate_date from UTC game_start_utc via America/New_York.
- Historical F1/F2 panel: real-vig consensus_main odds_hist rows=4,532; seasons={'2025-26': 3577, '2024-25': 955}; sports={'NFL': 2097, 'NBA': 1627, 'NHL': 808}. F1 (2023-24 -> 2024-25), F2 (2023-24..2024-25 -> 2025-26), zero gid overlap, chronology asserted.
- NCAAB multi-season chronological expanding WF (closing_all_books + fs_ncaab_features): rows=71,892; games=19,189; folds=['NCAAB_F1', 'NCAAB_F2', 'NCAAB_F3_WF'].

## 2. Sharp jumps & injury/lineup shock detection
| dataset | class | pairs | jumps>=5c | jumps<=15m | jumps<=45m | median_dt_s |
|---|---|---|---|---|---|---|
| quote_time_log | PRIMARY | 615691 | 466 | 0 | 466 | 1813.0 |
| quote_time_log | SECONDARY | 474409 | 567 | 0 | 567 | 1791.0 |
- quote_time_log jumps by series (<=45m, >=5c): {'KXNBAPTS': 211, 'KXNBASPREAD': 189, 'KXNBAREB': 166, 'KXNBAAST': 131, 'KXNBATOTAL': 87, 'KXNCAAMBTOTAL': 87, 'KXNBAGAME': 62, 'KXNBA3PT': 56, 'KXNCAAMBGAME': 25, 'KXNCAAMBSPREAD': 16, 'KXNHLPTS': 3}.
- odds_hist.db consecutive book-line pairs <=15m: pairs=7,807; jumps>=5c=6; by_sport={'NBA': 5, 'NFL': 1}; by_year={'2023': 6}; median_abs_jump=0.0638; median_gap_min=9.98; share other-book consensus aligned=NA (n_consensus=0; <30 -> descriptive only).
- quote_time_log injury/lineup status transitions: unique player events=53, games=37, dates=11, players=40, ticker transitions=715; median poll gap=1798.0s.
| transition | n events |
|---|---|
| Day-To-Day->Not listed | 22 |
| Not listed->Day-To-Day | 14 |
| Out->Not listed | 7 |
| Questionable->Not listed | 4 |
| Out->Questionable | 3 |
| Out->Day-To-Day | 2 |
| Not listed->Questionable | 1 |

## 3. Kalshi repricing half-life: primary game-lines vs secondary props
Injury-event paths (pre-event snapshot -> last pre-tip snapshot; snapshots ~30m cadence):
| class | ticker-events | events | median_first_capture | share>=0.5_first | median_half_life_h | exp_fit_half_life_h | fit_r2 |
|---|---|---|---|---|---|---|---|
| PRIMARY | 677 | 48 | 0.200 | 0.282 | 0.344 | NA | 0.138 |
| SECONDARY_OWN | 166 | 42 | 0.400 | 0.482 | 0.179 | NA | 0.125 |
| SECONDARY_OTHER | 1474 | 53 | 0.077 | 0.296 | 0.612 | NA | 0.190 |
Sharp-jump paths (>=5c jump, residual convergence to last pre-tip mid):
| class | jump events | games | median_abs_jump | share_dir=final | median_rem_after_jump | median_cap_next | exp_fit_half_life_h |
|---|---|---|---|---|---|---|---|
| PRIMARY | 438 | 102 | 0.060 | 0.957 | 0.167 | 0.200 | NA |
| SECONDARY | 539 | 84 | 0.070 | 0.980 | 0.100 | 0.500 | NA |
- Observed quote_time_log cadence median ~30.2 min; 0 jumps <=15m in quote_time_log; requested +15s/+60s/+180s sub-minute latency buckets are NOT observable in this dataset. Snapshots after a shock are ~30m apart (L0 event snapshot -> L1/L2/L3).

## 4. F3 OOS probability vs Kalshi mid (B1_market_close unavailable for Dec-2026)
- F3 OOS split: train ET dates=['2026-12-03', '2026-12-04', '2026-12-05', '2026-12-06', '2026-12-07', '2026-12-08', '2026-12-09']; OOS ET dates=['2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-14', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21', '2026-12-22', '2026-12-23', '2026-12-25']; primary frozen window=T2_30; real-vig B1_market_close available=False.
| cell | n | games | dates | Brier_mod | Brier_mid | dBrier_mid | CI_gid_dBrier | q_BH | pass_mid |
|---|---|---|---|---|---|---|---|---|---|
| F3_SCORE|T30_0|NBA|M_CAL | 10889 | 89 | 11 | 0.1358 | 0.1355 | 0.0003 | [0.0001, 0.0005] | 1.0000 | False |
| F3_SCORE|T2_30|NBA|M_CAL | 11301 | 89 | 11 | 0.1351 | 0.1347 | 0.0004 | [0.0002, 0.0006] | 1.0000 | False |
| F3_SCORE|ALL|NBA|M_CAL | 41893 | 89 | 11 | 0.1355 | 0.1351 | 0.0004 | [0.0002, 0.0006] | 1.0000 | False |
| F3_SCORE|T12_6|NBA|M_CAL | 8863 | 75 | 11 | 0.1359 | 0.1355 | 0.0004 | [0.0002, 0.0007] | 1.0000 | False |
| F3_SCORE|T6_2|NBA|M_CAL | 10840 | 88 | 11 | 0.1353 | 0.1348 | 0.0004 | [0.0002, 0.0007] | 1.0000 | False |
| F3_SCORE|T12_6|NBA|M_T2735U | 8863 | 75 | 11 | 0.1361 | 0.1355 | 0.0007 | [0.0001, 0.0012] | 1.0000 | False |
| F3_SCORE|T30_0|ALL|M_CAL | 19040 | 497 | 11 | 0.1291 | 0.1284 | 0.0007 | [0.0003, 0.0012] | 1.0000 | False |
| F3_SCORE|T12_6|NBA|M_SHOCK | 8863 | 75 | 11 | 0.1362 | 0.1355 | 0.0008 | [0.0002, 0.0013] | 1.0000 | False |
| F3_SCORE|ALL|ALL|M_CAL | 70482 | 509 | 12 | 0.1298 | 0.1290 | 0.0008 | [0.0004, 0.0012] | 1.0000 | False |
| F3_SCORE|T6_2|ALL|M_CAL | 18286 | 463 | 11 | 0.1299 | 0.1291 | 0.0008 | [0.0004, 0.0012] | 1.0000 | False |
| F3_SCORE|T2_30|ALL|M_CAL | 19480 | 498 | 11 | 0.1291 | 0.1283 | 0.0008 | [0.0004, 0.0012] | 1.0000 | False |
| F3_SCORE|T12_6|ALL|M_CAL | 13676 | 335 | 12 | 0.1315 | 0.1306 | 0.0008 | [0.0004, 0.0013] | 1.0000 | False |
- F3 score cells passing both Brier+LogLoss vs Kalshi mid (clustered CI upper<0, BH q<=0.05): 0; formal score cells=60.

## 5. F3 latency-conditioned taker ROI (real Kalshi asks, exact fees, DNP excluded)
- Requested +15s/+60s/+180s are not resolvable: quote_time_log polling gap median ~30m, 0 quote_time_log jumps<=15m. Reported buckets: S0 event snapshot, S1/S2/S3 next snapshots (median observed latencies shown).
| arm | bucket | n | dates | hit | avg_px | median_lat_s | ROI | CI_gid | CI_date | q_BH | pass |
|---|---|---|---|---|---|---|---|---|---|---|---|
| JUMP_REV_L3 | S3 | 142 | 18 | 0.570 | 0.538 | 5421 | 0.0266 | [-0.1083, 0.1733] | [-0.0963, 0.1785] | 1.0000 | False |
| JUMP_CONT_L0 | S0 | 323 | 19 | 0.505 | 0.507 | 0 | -0.0383 | [-0.1573, 0.0703] | [-0.1663, 0.0768] | 1.0000 | False |
| MODEL_EDGE_3_T2_30 | T2_30 | 1822 | 11 | 0.429 | 0.433 | NA | -0.0463 | [-0.1151, 0.0243] | [-0.1167, 0.0046] | 1.0000 | False |
| INJ_TEAMMATE_OPP_L0 | S0 | 4440 | 11 | 0.516 | 0.527 | 0 | -0.0469 | [-0.0783, -0.0165] | [-0.0880, -0.0170] | 1.0000 | False |
| INJ_TEAMMATE_OPP_L1 | S1 | 4160 | 10 | 0.513 | 0.524 | 1765 | -0.0474 | [-0.0820, -0.0132] | [-0.0919, -0.0146] | 1.0000 | False |
| JUMP_REV_L2 | S2 | 208 | 18 | 0.524 | 0.533 | 3555 | -0.0487 | [-0.1699, 0.0778] | [-0.1938, 0.0885] | 1.0000 | False |
| JUMP_CONT_L2 | S2 | 208 | 18 | 0.476 | 0.483 | 3555 | -0.0495 | [-0.1951, 0.0883] | [-0.1949, 0.1119] | 1.0000 | False |
| INJ_TEAMMATE_OPP_L2 | S2 | 3172 | 8 | 0.513 | 0.525 | 3621 | -0.0496 | [-0.0892, -0.0114] | [-0.0920, -0.0134] | 1.0000 | False |
| JUMP_CONT_L1 | S1 | 259 | 19 | 0.483 | 0.490 | 1776 | -0.0497 | [-0.1771, 0.0808] | [-0.1918, 0.0999] | 1.0000 | False |
| INJ_TEAMMATE_OPP_L3 | S3 | 2344 | 7 | 0.503 | 0.514 | 5542 | -0.0505 | [-0.0949, -0.0060] | [-0.1010, 0.0021] | 1.0000 | False |
| JUMP_REV_L1 | S1 | 258 | 19 | 0.516 | 0.525 | 1776 | -0.0515 | [-0.1670, 0.0719] | [-0.1843, 0.0782] | 1.0000 | False |
| MODEL_EDGE_5_T2_30 | T2_30 | 1144 | 11 | 0.422 | 0.430 | NA | -0.0548 | [-0.1306, 0.0307] | [-0.1389, -0.0137] | 1.0000 | False |
| JUMP_REV_L0 | S0 | 322 | 19 | 0.494 | 0.509 | 0 | -0.0634 | [-0.1768, 0.0512] | [-0.1881, 0.0615] | 1.0000 | False |
| INJ_OWN_DIR_L1 | S1 | 344 | 9 | 0.442 | 0.459 | 1765 | -0.0673 | [-0.1945, 0.0503] | [-0.2023, 0.1312] | 1.0000 | False |
| INJ_OWN_DIR_L0 | S0 | 380 | 10 | 0.434 | 0.452 | 0 | -0.0696 | [-0.1889, 0.0463] | [-0.1932, 0.1445] | 1.0000 | False |
| INJ_OWN_DIR_L3 | S3 | 184 | 5 | 0.446 | 0.475 | 5542 | -0.0897 | [-0.2921, 0.0707] | [-0.3149, 0.1359] | 1.0000 | False |
| INJ_OWN_DIR_L2 | S2 | 255 | 6 | 0.416 | 0.463 | 3774 | -0.1306 | [-0.2837, 0.0034] | [-0.3257, 0.0494] | 1.0000 | False |
| JUMP_CONT_L3 | S3 | 142 | 18 | 0.430 | 0.478 | 5421 | -0.1333 | [-0.3105, 0.0198] | [-0.3096, 0.0111] | 1.0000 | False |
- F3 taker ROI arms passing (ROI>0, both cluster CI lower>0, n_dates>=15, BH q<=0.05): 0 of 18 ok arms.

## 6. Historical F1/F2 expanding WF vs B1_market_close (real-vig consensus_main)
| fold | sport | model | n | n_train | Brier_mod | Brier_close | dBrier_close | CI_gid | q_BH | pass_B1 |
|---|---|---|---|---|---|---|---|---|---|---|
| F2 | ALL | M_OPEN_RAW | 3577 | 955 | 0.2467 | 0.2452 | 0.0015 | [0.0007, 0.0023] | 1.0000 | False |
| F2 | ALL | M_STEAM | 3577 | 955 | 0.2526 | 0.2452 | 0.0073 | [0.0042, 0.0107] | 1.0000 | False |
| F2 | ALL | M_T2735U | 3577 | 955 | 0.2546 | 0.2452 | 0.0094 | [0.0065, 0.0123] | 1.0000 | False |
| F2 | NBA | M_OPEN_RAW | 1010 | 617 | 0.2474 | 0.2436 | 0.0038 | [0.0019, 0.0057] | 1.0000 | False |
| F2 | NBA | M_STEAM | 1010 | 617 | 0.2502 | 0.2436 | 0.0066 | [0.0029, 0.0106] | 1.0000 | False |
| F2 | NBA | M_T2735U | 1010 | 617 | 0.2558 | 0.2436 | 0.0122 | [0.0063, 0.0186] | 1.0000 | False |
| F2 | NFL | M_OPEN_RAW | 2052 | 45 | 0.2466 | 0.2458 | 0.0008 | [-0.0001, 0.0016] | 1.0000 | False |
| F2 | NFL | M_STEAM | 2052 | 45 | 0.3153 | 0.2458 | 0.0695 | [0.0558, 0.0822] | 1.0000 | False |
| F2 | NFL | M_T2735U | 2052 | 45 | 0.3188 | 0.2458 | 0.0730 | [0.0597, 0.0862] | 1.0000 | False |
| F2 | NHL | M_OPEN_RAW | 515 | 293 | 0.2459 | 0.2463 | -0.0004 | [-0.0015, 0.0007] | 1.0000 | False |
| F2 | NHL | M_STEAM | 515 | 293 | 0.2533 | 0.2463 | 0.0070 | [-0.0049, 0.0184] | 1.0000 | False |
| F2 | NHL | M_T2735U | 515 | 293 | 0.2534 | 0.2463 | 0.0071 | [-0.0044, 0.0184] | 1.0000 | False |
- Historical Kalshi mid available=False -> strict dual-baseline gate uncertifiable. Cells beating real-vig B1_market_close (BH q<=0.05, clustered CI upper<0): 0.

## 7. NCAAB multi-season chronological expanding WF vs B1_market_close
| fold | market | n | n_train | Brier_mod | Brier_close | dBrier_close | CI_gid | q_BH | pass_B1 |
|---|---|---|---|---|---|---|---|---|---|
| NCAAB_F1 | NCAAB | 17171 | 16207 | 0.2272 | 0.2259 | 0.0014 | [0.0006, 0.0021] | 1.0000 | False |
| NCAAB_F1 | NCAAB | 5762 | 5411 | 0.2530 | 0.2499 | 0.0032 | [0.0018, 0.0045] | 1.0000 | False |
| NCAAB_F1 | NCAAB | 5762 | 5375 | 0.2661 | 0.2499 | 0.0163 | [0.0130, 0.0195] | 1.0000 | False |
| NCAAB_F1 | NCAAB | 5647 | 5421 | 0.1776 | 0.1769 | 0.0007 | [-0.0002, 0.0016] | 1.0000 | False |
| NCAAB_F2 | NCAAB | 17056 | 33378 | 0.2266 | 0.2265 | 0.0001 | [-0.0001, 0.0003] | 1.0000 | False |
| NCAAB_F2 | NCAAB | 5746 | 11173 | 0.2499 | 0.2500 | -0.0001 | [-0.0005, 0.0003] | 1.0000 | False |
| NCAAB_F2 | NCAAB | 5740 | 11137 | 0.2507 | 0.2500 | 0.0007 | [0.0002, 0.0011] | 1.0000 | False |
| NCAAB_F2 | NCAAB | 5570 | 11068 | 0.1786 | 0.1780 | 0.0006 | [-0.0000, 0.0012] | 1.0000 | False |
| NCAAB_F3_WF | NCAAB | 5541 | 50434 | 0.2157 | 0.2154 | 0.0003 | [-0.0001, 0.0006] | 1.0000 | False |
| NCAAB_F3_WF | NCAAB | 1892 | 16919 | 0.2517 | 0.2499 | 0.0018 | [0.0011, 0.0026] | 1.0000 | False |
| NCAAB_F3_WF | NCAAB | 1878 | 16877 | 0.2513 | 0.2501 | 0.0012 | [0.0004, 0.0021] | 1.0000 | False |
| NCAAB_F3_WF | NCAAB | 1771 | 16638 | 0.1413 | 0.1418 | -0.0005 | [-0.0012, 0.0002] | 1.0000 | False |
- NCAAB cells beating real-vig B1_market_close: 0. NCAAB historical closing lines have no intraday polling timestamps (latency not estimable).

## 8. Maker fill-conditional simulation (diagnostic only)
- shadow_sim rows=9,989; shadow ET dates=10 (<15 -> diagnostic_only=True, maker_claim_allowed=False); matched arms=15.
| cell | limit | n | n_fill | fill_rate | y_all | y_fill | adverse | ROI_fill | CI_gid_ROI | q_BH |
|---|---|---|---|---|---|---|---|---|---|---|
| ALL | bid | 9989 | 1260 | 0.126 | 0.506 | 0.527 | 0.0213 | -0.0097 | [-0.0620, 0.0381] | 1.0000 |
| ALL | bid1c | 9989 | 2508 | 0.251 | 0.506 | 0.510 | 0.0047 | -0.0178 | [-0.0519, 0.0156] | 1.0000 |
| sport:NBA | bid | 5536 | 677 | 0.122 | 0.500 | 0.536 | 0.0358 | -0.0361 | [-0.0941, 0.0181] | 1.0000 |
| sport:NBA | bid1c | 5536 | 1476 | 0.267 | 0.500 | 0.516 | 0.0152 | -0.0292 | [-0.0651, 0.0082] | 1.0000 |
| sport:NCAAB | bid | 3889 | 486 | 0.125 | 0.514 | 0.549 | 0.0354 | 0.0521 | [-0.0517, 0.1592] | 1.0000 |
| sport:NCAAB | bid1c | 3889 | 853 | 0.219 | 0.514 | 0.521 | 0.0065 | 0.0102 | [-0.0542, 0.0811] | 1.0000 |
| sport:NHL | bid | 564 | 97 | 0.172 | 0.500 | 0.351 | -0.1495 | -0.1532 | [-0.3261, 0.0169] | 1.0000 |
| sport:NHL | bid1c | 564 | 179 | 0.317 | 0.500 | 0.419 | -0.0810 | -0.0602 | [-0.1937, 0.0559] | 1.0000 |
| side:yes | bid | 4990 | 764 | 0.153 | 0.525 | 0.558 | 0.0321 | 0.0111 | [-0.0552, 0.0768] | 1.0000 |
| side:yes | bid1c | 4990 | 1366 | 0.274 | 0.525 | 0.539 | 0.0133 | 0.0013 | [-0.0454, 0.0498] | 1.0000 |
| side:no | bid | 4999 | 496 | 0.099 | 0.486 | 0.480 | -0.0061 | -0.0449 | [-0.1351, 0.0433] | 1.0000 |
| side:no | bid1c | 4999 | 1142 | 0.228 | 0.486 | 0.476 | -0.0095 | -0.0426 | [-0.1019, 0.0152] | 1.0000 |
| spread<=1c | bid | 5320 | 1025 | 0.193 | 0.504 | 0.531 | 0.0266 | 0.0129 | [-0.0462, 0.0689] | 1.0000 |
| spread<=1c | bid1c | 5320 | 1025 | 0.193 | 0.504 | 0.531 | 0.0266 | 0.0129 | [-0.0468, 0.0687] | 1.0000 |
| spread:2c | bid | 2865 | 176 | 0.061 | 0.507 | 0.568 | 0.0614 | -0.0270 | [-0.1427, 0.0870] | 1.0000 |
| spread:2c | bid1c | 2865 | 1214 | 0.424 | 0.507 | 0.499 | -0.0076 | -0.0299 | [-0.0688, 0.0073] | 1.0000 |

## 9. Creative t2735u causal features
- Features built strictly causally from PBP/DuckDB quote snapshots & status transitions: ['spread', 'log_mt', 'abs_d50', 'log_n_snap', 'has_model', 'model_resid', 'jump_decay', 'last_jump_mag', 'last_jump_dir_decay', 'recent_abs_move', 'has_own_event', 'own_event_sev_decay', 'has_game_event', 'game_event_sev_decay', 'same_game_primary_abs', 'cross_stale', 'own_x_modelresid', 'cross_stale_x_logmt', 'jumpdir_x_modelresid', 'own_x_spread', 'absd50_x_spread', 'jumpdecay_x_modelresid', 'game_event_x_modelresid', 'primary_abs_x_logmt'].
- Included in M_T2735U WF/OOS cells; F3 score pass cells=0; historical T2735U cells passing B1=0.

## 10. Multiplicity, gates & verdict
- Formal tests=120, finite p-values=120, BH q<=0.05=0, Holm q<=0.05=0, min_p=0.16292, min_q=1.00000; by_family={'hist_model': 12, 'ncaab_wf': 12, 'f3_score': 60, 'f3_roi': 18, 'maker_diag': 18}.
- Gates: F3_coverage_gate=True; hist_vs_B1_close_pass=0; ncaab_vs_B1_close_pass=0; F3_score_pass_mid=0; F3_roi_pass=0; hist_kalshi_mid_available=False; B1_market_close_F3_available=False; strict_dual=False.
- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False). Strict dual-baseline gate cannot be certified: historical Kalshi mid does not exist locally (F1/F2 are evaluated vs real-vig B1_market_close only), and real-vig B1_market_close does not exist for Dec-2026 F3 (odds_hist.db ends before Dec-2026; F3 baseline is Kalshi mid only). Per Blindspots Pass 178, 0/4 vs Kalshi mid alone or B1 alone is NO EDGE.

## 11. Frozen evaluator, blind recompute, limitations
- frozen_evaluator preds_rows=19480; variant=F3_M_T2735U_T2_30_OOS; metrics={'n': 19480, 'brier': 0.13235001887118772, 'brier_model': 0.13235001887118772, 'brier_market': 0.1284102823408624, 'brier_skill_vs_market': -0.030680849372072494, 'log_loss': 0.42640679059820746, 'ece_10bin': 0.018299252047856554, 'roi_pre_fee': -0.07145966476700001, 'roi_post_fee': -0.11311024753141657, 'hit_rate': 0.3918377823408624, 'p_value_roi_post_fee_le0': 1.0}; blind_recompute result=REPRO_OK_NO_EDGE; temp prediction dumps deleted=True.
- Why it missed: sub-minute (+15s/+60s/+180s) latency is not observable (quote_time_log cadence ~30m; only 26 odds_hist <=15m jumps, mostly isolated); F3 has no real-vig B1_market_close and historical folds have no Kalshi mid, so strict dual-baseline certification is structurally unavailable; news shocks are sparse (48 player status transitions) and Kalshi mid is close to odds_hist consensus close.
- Next hypothesis: capture sub-minute executable bid/ask snapshots around official injury report slots and compare primary game-line vs secondary prop convergence with live real-vig closing consensus.
- Limitations: quote_time_log snapshot cadence ~30 min (median gap ~1800s); status timing bracketed by polls; historical odds_hist early open snapshots sparse; shadow_sim covers 10 ET dates (<15); NCAAB closing_all_books has no intraday timestamps; no orderbook depth/slippage beyond ask.

## Artifacts
- `research/freebuff_runs/fbq686_exec_cross_book_stale_kalshi_quote_after_injury_news.py`
- `research/freebuff_runs/fbq686_exec_cross_book_stale_kalshi_quote_after_injury_news.json`
- `research/freebuff_runs/fbq686_exec_cross_book_stale_kalshi_quote_after_injury_news.md`
