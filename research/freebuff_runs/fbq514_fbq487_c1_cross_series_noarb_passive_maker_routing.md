# FBQ-514: Cross-Series No-Arbitrage Passive-Maker Bid Placement & Synthetic Routing

**Date:** 2026-12-24 | **Verdict:** **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False) | Research only; zero live wiring.

## 1. Data audits and coverage

- Real-vig audit (`research/freebuff_runs/fs_parlay_legs.parquet`): price_source counts={'translated_main_fair': 631421, 'consensus_main': 147886, 'book_contract': 102378, 'book_game_contract': 68286}; zero translated_main_fair rows used in any claim; NCAAB game rows book_game_contract=68286.
- F3 full coverage gate: **True** (15+ ET dates=True, 23k+ legs=True); quote_time_log rows=2,951,200, unique_tickers=65,198, games=1,073, game ET dates=23, results.jsonl rows=30,799, settled yes/no=30,434, results ET dates=22 (2026-12-02..2026-12-24); Nov 28-29 excluded rows=0.
- F3 game-level filtered panel: rows=562,595, tickers=33,080, games=1,069, ET dates=21; entry snapshots=3,569 across 5 time-to-tip strata; contract rows=220,468; valid cheap-leg signals=96,933 (dates=17); outcome mapping NCAAB agreement=1.000000 on n=178172.

## 2. Methodology

- **F3 entry panel:** one snapshot per game per time-to-tip stratum (targets 180/90/60/30/15m) with real Kalshi yes/no quotes only; spread<=0.05 panel, strategy conditioned on tighter spread<=0.03; ET slate_date from UTC->America/New_York; Nov 28-29 excluded.
- **Cross-series signals:** per-team spread ladder probit fit P(win by > line); total ladder probit fit; SD_GAP_ML (spread-fit win prob vs ML devig), CROSS_ML_SPREAD (ML-implied spread rung pricing), VAR_DIV_SPREAD/TOTAL (spread rungs with total sigma and total rungs with spread sigma), and SPREAD_MONO/TOTAL_MONO (within-ladder monotonicity violations). The cheaper/lagging side of each violation is traded, with gap magnitude thresholds >=2c, >=3c, >=4c, >=5c.
- **Passive maker orders:** post `bid` or `bid+1c` (capped at ask-1c) on the lagging cheap leg; fill if strict future pre-tip min side-ask <= limit at any later snapshot; exact Kalshi ceil maker fee 0.0175*p*(1-p); cluster bootstrap B=2000 by game (gid) and ET slate_date; BH/Holm multiplicity global.
- **Baseline:** B1_market_close (devig fair quote) for scoring; baseline passive maker on all entry contracts with spread<=0.03 (and spread<=0.05) for ROI/adverse-selection comparison.
- **Guardrail 3:** maker_fill_simulator.py run on `fbq404_work/shadow_sim.parquet` (E[y | ask_crosses_bid_pretip], strict min ask <= L at bid and bid+1c), shadow ET date count reported; shadow covers 10 ET dates (<15 gate, diagnostic only).
- **Chronological WF OOS:** expanding-window logistic model across Dec-2026 F3 ET dates (first 5 ET dates train, then test each later ET date using only prior dates) on cross-series features vs B1_market_close; plus F1/F2 historical real-vig closing-line calibration (train 2023-24 -> 2024-25, train 2023-24..2024-25 -> 2025-26) on NCAAB/NFL/NHL.
- **Routing:** single/rollover cheap leg vs Kalshi native combo. No native combo/parlay series is quoted in F3 data; synthetic two-leg pair (ML YES + spread NO) cost with exact per-leg fees is compared.

## 3. Historical F1/F2 OOS vs B1_market_close

| sport | market | spec | fold | n_test | B1_Brier | model_Brier | dBrier | B1_LL | model_LL | dLL |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| NCAAB | ml | CROSS | F1 | 11294 | 0.1769 | 0.1766 | -0.0003 | 0.5245 | 0.5231 | -0.0014 |
| NCAAB | ml | CROSS | F2 | 11048 | 0.1785 | 0.1784 | -5.800e-05 | 0.5284 | 0.5276 | -0.0008 |
| NCAAB | ml | CROSS_Q | F1 | 11294 | 0.1769 | 0.1766 | -0.0003 | 0.5245 | 0.5231 | -0.0014 |
| NCAAB | ml | CROSS_Q | F2 | 11048 | 0.1785 | 0.1784 | -5.800e-05 | 0.5284 | 0.5276 | -0.0008 |
| NCAAB | ml | FULL | F1 | 11294 | 0.1769 | 0.1766 | -0.0003 | 0.5245 | 0.5231 | -0.0014 |
| NCAAB | ml | FULL | F2 | 11048 | 0.1785 | 0.1784 | -5.800e-05 | 0.5284 | 0.5276 | -0.0008 |
| NCAAB | spread | CROSS | F1 | 5762 | 0.2499 | 0.2503 | 0.0005 | 0.6929 | 0.6938 | 0.0009 |
| NCAAB | spread | CROSS | F2 | 5717 | 0.2500 | 0.2505 | 0.0005 | 0.6932 | 0.6942 | 0.0010 |
| NCAAB | spread | CROSS_Q | F1 | 5762 | 0.2499 | 0.2502 | 0.0003 | 0.6929 | 0.6935 | 0.0006 |
| NCAAB | spread | CROSS_Q | F2 | 5717 | 0.2500 | 0.2504 | 0.0003 | 0.6932 | 0.6939 | 0.0007 |
| NCAAB | spread | FULL | F1 | 5762 | 0.2499 | 0.2510 | 0.0012 | 0.6929 | 0.6953 | 0.0024 |
| NCAAB | spread | FULL | F2 | 5717 | 0.2500 | 0.2510 | 0.0010 | 0.6932 | 0.6953 | 0.0021 |
| NCAAB | total | CROSS | F1 | 5762 | 0.2499 | 0.2506 | 0.0007 | 0.6929 | 0.6943 | 0.0014 |
| NCAAB | total | CROSS | F2 | 5736 | 0.2500 | 0.2504 | 0.0004 | 0.6932 | 0.6940 | 0.0008 |
| NCAAB | total | CROSS_Q | F1 | 5762 | 0.2499 | 0.2502 | 0.0003 | 0.6929 | 0.6935 | 0.0006 |
| NCAAB | total | CROSS_Q | F2 | 5736 | 0.2500 | 0.2500 | -7.000e-06 | 0.6932 | 0.6932 | -1.400e-05 |
| NCAAB | total | FULL | F1 | 5762 | 0.2499 | 0.2510 | 0.0012 | 0.6929 | 0.6952 | 0.0024 |
| NCAAB | total | FULL | F2 | 5736 | 0.2500 | 0.2506 | 0.0005 | 0.6932 | 0.6943 | 0.0011 |
| NFL | ml | CROSS | F1 | 570 | 0.2010 | 0.2013 | 0.0003 | 0.5892 | 0.5906 | 0.0014 |
| NFL | ml | CROSS | F2 | 568 | 0.2109 | 0.2137 | 0.0028 | 0.6070 | 0.6135 | 0.0065 |
| NFL | ml | CROSS_Q | F1 | 570 | 0.2010 | 0.2013 | 0.0003 | 0.5892 | 0.5906 | 0.0014 |
| NFL | ml | CROSS_Q | F2 | 568 | 0.2109 | 0.2137 | 0.0028 | 0.6070 | 0.6135 | 0.0065 |
| NFL | ml | FULL | F1 | 570 | 0.2010 | 0.2013 | 0.0003 | 0.5892 | 0.5906 | 0.0014 |
| NFL | ml | FULL | F2 | 568 | 0.2109 | 0.2137 | 0.0028 | 0.6070 | 0.6135 | 0.0065 |
| NFL | spread | CROSS | F1 | 281 | 0.2509 | 0.2639 | 0.0130 | 0.6950 | 0.7250 | 0.0300 |
| NFL | spread | CROSS | F2 | 284 | 0.2495 | 0.2553 | 0.0058 | 0.6922 | 0.7040 | 0.0118 |
| NFL | spread | CROSS_Q | F1 | 281 | 0.2509 | 0.2555 | 0.0046 | 0.6950 | 0.7047 | 0.0098 |
| NFL | spread | CROSS_Q | F2 | 284 | 0.2495 | 0.2523 | 0.0028 | 0.6922 | 0.6979 | 0.0058 |
| NFL | spread | FULL | F1 | 281 | 0.2509 | 0.2680 | 0.0171 | 0.6950 | 0.7357 | 0.0408 |
| NFL | spread | FULL | F2 | 284 | 0.2495 | 0.2676 | 0.0181 | 0.6922 | 0.7328 | 0.0406 |
| NFL | total | CROSS | F1 | 282 | 0.2498 | 0.2644 | 0.0146 | 0.6928 | 0.7234 | 0.0306 |
| NFL | total | CROSS | F2 | 285 | 0.2502 | 0.2541 | 0.0039 | 0.6936 | 0.7016 | 0.0080 |
| NFL | total | CROSS_Q | F1 | 282 | 0.2498 | 0.2583 | 0.0085 | 0.6928 | 0.7103 | 0.0175 |
| NFL | total | CROSS_Q | F2 | 285 | 0.2502 | 0.2534 | 0.0032 | 0.6936 | 0.7002 | 0.0065 |
| NFL | total | FULL | F1 | 282 | 0.2498 | 0.2898 | 0.0399 | 0.6928 | 0.7852 | 0.0924 |
| NFL | total | FULL | F2 | 285 | 0.2502 | 0.2543 | 0.0041 | 0.6936 | 0.7026 | 0.0090 |
| NHL | ml | CROSS | F1 | 2624 | 0.2331 | 0.2330 | -9.100e-05 | 0.6582 | 0.6580 | -0.0002 |
| NHL | ml | CROSS | F2 | 2624 | 0.2444 | 0.2449 | 0.0005 | 0.6817 | 0.6827 | 0.0011 |
| NHL | ml | CROSS_Q | F1 | 2624 | 0.2331 | 0.2330 | -9.100e-05 | 0.6582 | 0.6580 | -0.0002 |
| NHL | ml | CROSS_Q | F2 | 2624 | 0.2444 | 0.2449 | 0.0005 | 0.6817 | 0.6827 | 0.0011 |
| NHL | ml | FULL | F1 | 2624 | 0.2331 | 0.2330 | -9.100e-05 | 0.6582 | 0.6580 | -0.0002 |
| NHL | ml | FULL | F2 | 2624 | 0.2444 | 0.2449 | 0.0005 | 0.6817 | 0.6827 | 0.0011 |

Strict historical pass cells (Brier AND log-loss both F1/F2, CI upper<0, BH q<=0.05, both gid/date clusters): 0 -> []; any-cluster pass cells: 0.

## 4. F3 chronological walk-forward OOS vs B1_market_close

- WF status=ok; rows=110234; total ET dates=17 (2026-12-03..2026-12-23); test folds=15; pooled OOS n=102967 dates=15 games=853; B1_Brier=0.1562, model_Brier=0.1584, dBrier=0.0022, B1_LL=0.4762, model_LL=0.4824, dLL=0.0062.
- WF OOS taker leg: n=17123 dates=14 ROI=-0.0904 CI_gid=[-0.1358, -0.0425] CI_date=[-0.1414, -0.0577]; WF maker bid fill=0.1262 n_fill=2160 ROI_fill=-0.1223; bid1c fill=0.1809 n_fill=3097 ROI_fill=-0.1122.
- F3 cheap-leg signal scoring (>=2c tight): n=85347 dates=17 B1_Brier=0.1535 model_Brier=0.1570 dBrier=0.0035 B1_LL=0.4711 model_LL=0.4878 dLL=0.0167.

## 5. F3 taker & fill-conditional maker arms (real Kalshi asks, exact fees)

### Taker ROI arms

| arm | n | ET dates | hit | ROI_post_fee | CI_gid | CI_date | BH_q_gid | BH_q_date |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| SIG_GE2C_TIGHT | 85347 | 17 | 0.4908 | -0.0457 | [-0.0616, -0.0299] | [-0.0628, -0.0282] | 0.0101 | 0.0101 |
| SIG_GE2C_ALLSPR | 91999 | 17 | 0.5065 | -0.0459 | [-0.0610, -0.0308] | [-0.0608, -0.0294] | 0.0101 | 0.0101 |
| SIG_GE3C_TIGHT | 74953 | 17 | 0.4841 | -0.0452 | [-0.0627, -0.0271] | [-0.0619, -0.0271] | 0.0101 | 0.0101 |
| SIG_GE4C_TIGHT | 63836 | 17 | 0.4781 | -0.0452 | [-0.0642, -0.0256] | [-0.0649, -0.0229] | 0.0101 | 0.0101 |
| SIG_GE5C_TIGHT | 51228 | 17 | 0.4718 | -0.0412 | [-0.0633, -0.0204] | [-0.0602, -0.0203] | 0.0101 | 0.0101 |
| FAM_SD_GAP_GE3C_TIGHT | 4877 | 17 | 0.4337 | -0.0468 | [-0.1422, 0.0509] | [-0.1471, 0.0468] | 0.4478 | 0.4713 |
| FAM_VAR_DIV_GE3C_TIGHT | 72297 | 17 | 0.4823 | -0.0457 | [-0.0647, -0.0289] | [-0.0632, -0.0262] | 0.0101 | 0.0101 |

### Passive maker arms

| arm | n | fill_rate | n_fill | y_all | y_fill | AS_vs_all | ROI_fill_ceil | ROI_CI_gid | ROI_CI_date | BH_q_gid | BH_q_date |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| SIG_GE2C_TIGHT_MAKER_BID | 85347 | 0.0888 | 7575 | 0.4908 | 0.5081 | 0.0173 | -0.0297 | [-0.0766, 0.0154] | [-0.0777, 0.0069] | 0.3331 | 0.2528 |
| SIG_GE2C_TIGHT_MAKER_BID1C | 85347 | 0.1619 | 13816 | 0.4908 | 0.4964 | 0.0056 | -0.0348 | [-0.0663, -0.0031] | [-0.0676, -0.0048] | 0.1038 | 0.0903 |
| SIG_GE2C_ALLSPR_MAKER_BID | 91999 | 0.0835 | 7685 | 0.5065 | 0.5109 | 0.0043 | -0.0311 | [-0.0771, 0.0139] | [-0.0733, 0.0075] | 0.3147 | 0.2352 |
| SIG_GE2C_ALLSPR_MAKER_BID1C | 91999 | 0.1539 | 14157 | 0.5065 | 0.5013 | -0.0052 | -0.0363 | [-0.0688, -0.0064] | [-0.0723, -0.0043] | 0.0903 | 0.0903 |
| SIG_GE3C_TIGHT_MAKER_BID | 74953 | 0.0822 | 6162 | 0.4841 | 0.5076 | 0.0235 | -0.0308 | [-0.0798, 0.0131] | [-0.0738, 0.0105] | 0.3147 | 0.2639 |
| SIG_GE3C_TIGHT_MAKER_BID1C | 74953 | 0.1583 | 11865 | 0.4841 | 0.4915 | 0.0074 | -0.0387 | [-0.0727, -0.0076] | [-0.0705, -0.0070] | 0.0903 | 0.0945 |
| SIG_GE4C_TIGHT_MAKER_BID | 63836 | 0.0778 | 4965 | 0.4781 | 0.5041 | 0.0260 | -0.0404 | [-0.0900, 0.0043] | [-0.0862, -0.0025] | 0.1707 | 0.1038 |
| SIG_GE4C_TIGHT_MAKER_BID1C | 63836 | 0.1553 | 9914 | 0.4781 | 0.4887 | 0.0106 | -0.0415 | [-0.0759, -0.0077] | [-0.0779, -0.0075] | 0.0761 | 0.0761 |
| SIG_GE5C_TIGHT_MAKER_BID | 51228 | 0.0743 | 3808 | 0.4718 | 0.5016 | 0.0297 | -0.0440 | [-0.0962, 0.0049] | [-0.1033, -0.0017] | 0.1611 | 0.1055 |
| SIG_GE5C_TIGHT_MAKER_BID1C | 51228 | 0.1522 | 7796 | 0.4718 | 0.4837 | 0.0119 | -0.0418 | [-0.0777, -0.0062] | [-0.0812, -0.0079] | 0.0903 | 0.0761 |

### Baseline passive maker (all entry contracts, spread<=0.03)

| policy | n | n_fill | fill_rate | y_all | y_fill | AS_vs_all | ROI_fill_ceil |
| --- | --- | --- | --- | --- | --- | --- | --- |
| bid | 206262 | 21531 | 0.1044 | 0.5000 | 0.4997 | -0.0003 | -0.0197 |
| bid1c | 206262 | 36122 | 0.1751 | 0.5000 | 0.4924 | -0.0076 | -0.0264 |

### Adverse-selection comparison vs baseline passive maker (tight<=0.03)

| arm | n_fill_strat | n_fill_base | AS_strat | AS_base | dAS_gid | CI_gid | d|AS|_gid | CI_abs_gid | d|AS|_date | CI_abs_date |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| SIG_GE2C_TIGHT_VS_BASE_TIGHT_BID | 7575 | 21531 | 0.0173 | -0.0003 | 0.0176 | [0.0011, 0.0345] | 0.0170 | [-0.0155, 0.0312] | NA | [NA, NA] |
| SIG_GE2C_TIGHT_VS_BASE_TIGHT_BID1C | 13816 | 36122 | 0.0056 | -0.0076 | 0.0132 | [0.0032, 0.0228] | -0.0021 | [-0.0164, 0.0184] | NA | [NA, NA] |
| SIG_GE3C_TIGHT_VS_BASE_TIGHT_BID | 6162 | 21531 | 0.0235 | -0.0003 | 0.0238 | [0.0058, 0.0426] | 0.0232 | [-0.0136, 0.0396] | NA | [NA, NA] |
| SIG_GE3C_TIGHT_VS_BASE_TIGHT_BID1C | 11865 | 36122 | 0.0074 | -0.0076 | 0.0151 | [0.0031, 0.0271] | -0.0002 | [-0.0175, 0.0216] | NA | [NA, NA] |
| SIG_GE4C_TIGHT_VS_BASE_TIGHT_BID | 4965 | 21531 | 0.0260 | -0.0003 | 0.0263 | [0.0041, 0.0484] | 0.0257 | [-0.0129, 0.0444] | NA | [NA, NA] |
| SIG_GE4C_TIGHT_VS_BASE_TIGHT_BID1C | 9914 | 36122 | 0.0106 | -0.0076 | 0.0182 | [0.0048, 0.0310] | 0.0029 | [-0.0174, 0.0255] | NA | [NA, NA] |
| SIG_GE5C_TIGHT_VS_BASE_TIGHT_BID | 3808 | 21531 | 0.0297 | -0.0003 | 0.0300 | [0.0040, 0.0549] | 0.0294 | [-0.0107, 0.0509] | NA | [NA, NA] |
| SIG_GE5C_TIGHT_VS_BASE_TIGHT_BID1C | 7796 | 36122 | 0.0119 | -0.0076 | 0.0195 | [0.0051, 0.0342] | 0.0042 | [-0.0179, 0.0265] | NA | [NA, NA] |

## 6. Maker simulation Guardrail 3 (shadow_sim.parquet)

- shadow_sim rows=9989, ET dates=10 (2026-12-08, 2026-12-09, 2026-12-10, 2026-12-11...), game-series rows=3889, signal-matched rows=1662; note: shadow_sim.parquet covers 10 ET dates (<15-date F3 gate); diagnostic Guardrail-3 simulation only, never used for EDGE claim.
| shadow_cell | n | n_fill | fill_rate | y_all | y_fill | AS_vs_all | ROI_fill_ceil |
| --- | --- | --- | --- | --- | --- | --- | --- |
| game_bid | 3889 | 486 | 0.1250 | 0.5140 | 0.5494 | 0.0354 | 0.0521 |
| game_bid1c | 3889 | 853 | 0.2193 | 0.5140 | 0.5205 | 0.0065 | 0.0102 |
| signal_matched_bid | 1662 | 175 | 0.1053 | 0.5535 | 0.6286 | 0.0750 | 0.2252 |
| signal_matched_bid1c | 1662 | 325 | 0.1956 | 0.5535 | 0.5692 | 0.0157 | 0.0813 |

## 7. Routing: single/rollover vs native combo

- Native combo/parlay series in F3 panel: []; results lines with combo/parlay: 0; note: No native Kalshi combo/parlay series is quoted in the Dec-2026 F3 quote_time_log game-level panel; routing comparison therefore uses single-leg/rollover vs synthetic two-leg pair cost (ML YES + spread NO) with exact per-leg maker/taker fees.
- Synthetic two-leg pair (ML YES + spread NO): n=6229, taker cost mean=1.1106 min=1.0300 arb(cost<1)=0; maker cost mean=1.0711 min=0.9900 arb(cost<1)=1; two-leg fees taker=0.0352 maker=0.0200.
  - ge2c: n=1793, taker_mean=1.1788, maker_mean=1.1398, taker_lt1=0, maker_lt1=0.
  - ge3c: n=1192, taker_mean=1.2165, maker_mean=1.1771, taker_lt1=0, maker_lt1=0.
  - ge4c: n=990, taker_mean=1.2377, maker_mean=1.1981, taker_lt1=0, maker_lt1=0.
  - ge5c: n=894, taker_mean=1.2491, maker_mean=1.2093, taker_lt1=0, maker_lt1=0.
- Single-leg maker bids: n=96933, mean_bid=0.4884 mean_fee_bid=0.0100, mean_bid1c=0.4934 mean_fee_bid1c=0.0100; Single-leg rollover needs one maker fill and one maker fee; synthetic two-leg pair needs two maker fills and two maker fees (unless a native combo market exists, which is not quoted in F3 data).

## 8. Multiplicity, gates and verdict

- Formal tests=264; BH q<=0.05 count=30; Holm<=0.05 count=0; B=2000 game- and ET-date-clustered bootstrap.
- Historical strict pass cells=0; F3 taker pass arms=[]; F3 maker pass arms=[]; AS-reduction pass arms=[].
- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False). Gate definitions: EDGE=F1&F2 both Brier+log-loss beat B1_market_close (both gid/date clusters CI<0, BH q<=0.05) AND positive F3 net-fee taker or fill-conditional maker ROI (15+ ET dates, both clusters CI>0, BH q<=0.05); DEPLOYABLE_FIX=hist strict pass OR fill-conditional |Delta_AS| reduction (n_fill>=20, both clusters, BH q<=0.05).

## 9. Frozen evaluator and blind recompute

- Primary F3 OOS prediction variant: `F3_WF_CROSS_OOS` rows=102967; frozen_evaluator status=ran; metrics={"n": 102967, "brier": 0.15843246, "brier_model": 0.15843246, "brier_market": 0.15630185, "brier_skill_vs_market": -0.01363139, "log_loss": 0.48230857, "ece_10bin": 0.01317651, "roi_pre_fee": -0.03235424, "roi_post_fee": -0.07488688, "hit_rate": 0.40946128, "p_value_roi_post_fee_le0": 0.99950025}; blind_recompute={"result": "PROMOTE_OK", "tol": 0.01, "n_recomputed": 102967, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-05 .. 2026-12-23)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 102967, "claimed": 102967.0, "units": "count", "recomputed": 102967, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier", "metric": "brier", "claimed_raw": 0.15843246, "claimed": 0.15843246, "units": "fraction", "recomputed": 0.15843246, "diff": 0.0, "status": "MATCH"}, {"claim_path": "log_loss", "metric": "log_loss", "claimed_raw": 0.48230857, "claimed": 0.48230857, "units": "fraction", "recomputed": 0.48230857, "diff": 0.0, "status": "MATCH"}, {"claim_path": "roi_post_fee", "metric": "roi_post_fee", "claimed_raw": -0.07488688, "claimed": -0.07488688, "units": "fraction", "recomputed": -0.07488688, "diff": 0.0, "status": "MATCH"}], "blocks": [], "notes": ["split column 'split' has no recognizable train/test labels (labels seen: f3)"], "recomputed": {"harness_version": "frozen_evaluator/1.0.0", "n": 102967, "columns_used": {"date": "date", "outcome": "outcome", "p_market": "p_market", "p_model": "p_model", "split": "split", "group": "gid"}, "hit_rate": 0.40946128, "hit_rate_wilson95": [0.4064612, 0.41246812], "prob_source": "p_model", "n_prob": 102967, "brier": 0.15843246, "log_loss": 0.48230857, "ece_10bin": 0.01317651, "brier_model": 0.15843246, "brier_market": 0.15630185, "brier_skill_vs_market": -0.01363139, "log_loss_market": 0.4764566, "stake": "flat_$1", "liquidity_default": "taker", "fee_series_default": "standard", "n_priced": 102967, "fees_total_usd": 4733.97, "capital_pre_fee_usd": 102967.0, "pnl_pre_fee_usd": -3331.41914622, "pnl_post_fee_usd": -8065.38914622, "roi_pre_fee": -0.03235424, "roi_post_fee": -0.07488688, "roi_one_contract_pre_fee": -0.01469808, "roi_one_contract_post_fee": -0.05055944, "roi_post_fee_boot95_row": [-0.086623, -0.06313746], "p_value_roi_post_fee_le0_row": 1.0, "roi_post_fee_boot95_cluster": [-0.12634703, -0.01959879], "cluster_col": "gid", "n_clusters": 853, "n_effective_cluster": 683.97096108, "p_value_roi_post_fee_le0": 0.999001, "dates_unparseable": 0, "date_min": "2026-12-05 00:00:00+00:00", "date_max": "2026-12-23 00:00:00+00:00", "dropped_rows": {"outcome_missing": 0, "price_invalid": 0}}, "harness_version": "frozen_evaluator/1.0.0"}. Temporary prediction files deleted after the run.

## 10. Limitations and guardrails

- Native Kalshi combo/parlay series are not quoted in the Dec-2026 F3 game-level quote_time_log; routing comparison uses single-leg/rollover vs synthetic two-leg pair cost with exact per-leg fees.
- shadow_sim.parquet game series cover 10 ET dates (<15-date F3 gate); Guardrail-3 maker simulation on it is diagnostic only and never used for an EDGE claim.
- NHL historical dataset has close_p_ml and close_tot but no real spread/total prices, so NHL historical tests are ML-only; NBA historical F1/F2 game-level real-vig prices are unavailable.
- F3 maker fills use strict future min side-ask <= passive limit after entry snapshot; multiple entry horizons per game are evaluated (180/90/60/30/15m bins) to obtain sufficient pre-tip future quotes.
- NCAAB F3 outcomes use data/cbb/games.parquet Dec-2026 scores matched by ET date + team names (validated against results.jsonl); NBA/NHL/NFL use ET-date box/nfl scores.
- Guardrails: zero translated_main_fair rows used; ET slate_date from UTC->America/New_York everywhere; full F3 15+ ET-date / 23k+ leg coverage gate passed; real Kalshi asks with spread<=0.05 and exact ceil fees; read-only derived inputs; no live wiring/APIs/secrets/bets; no git commit or push.

## 11. Artifacts

- Script: `research/freebuff_runs/fbq514_fbq487_c1_cross_series_noarb_passive_maker_routing.py`
- Report: `research/freebuff_runs/fbq514_fbq487_c1_cross_series_noarb_passive_maker_routing.md`
- Metrics: `research/freebuff_runs/fbq514_fbq487_c1_cross_series_noarb_passive_maker_routing.json`
- Findings append: `research/freebuff_runs/MASTER_FINDINGS.md`
- Shared inputs used read-only: `research/freebuff_runs/maker_fill_simulator.py`, `research/freebuff_runs/fbq404_work/shadow_sim.parquet`, `research/freebuff_runs/fs_parlay_legs.parquet`, `research/freebuff_runs/fs_nhl_dataset.parquet`, `data/cbb/closing_lines.parquet`, `data/cbb/games.parquet`, `data/raw/nfl_games.csv`, `research/forward_tracker/results.jsonl`, `research/model_continuous/quote_time_log/log/` snapshots.
