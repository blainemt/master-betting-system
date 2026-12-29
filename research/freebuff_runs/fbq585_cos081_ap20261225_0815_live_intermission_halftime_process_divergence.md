# FBQ-585 (CoS-081): Live 1st-Intermission / Halftime Score-vs-Process Divergence

**Verdict: `NO EDGE`** (EDGE=False, DEPLOYABLE_FIX=False; formal tests=168, BH q<=0.05=53, Holm<=0.05=0; B=2000 game/ET-date clustered bootstrap).

## Gate summary
- F1/F2 beat Kalshi live mid AND B1 close: `False` (NBA F1/F2 unavailable=True; historical Kalshi live mid available=False; NHL B1-only prob hits=24, Kalshi-mid hits=0).
- F3 NBA live band: rows=2492, events=108, ET dates=16 (coverage gate>=15: `True`); Kalshi-mid prob hits=0, B1 prob hits=29, ROI hits (15+ dates)=0.
- Global Dec-2026 F3 quote_time_log+results coverage gate: `True` (quote_time_log 22 ET dates / 63,570 tickers; results 30,802 rows / 20 dates / 30,603 matched tickers).
- NHL live-intermission process F3 gate: `False` (capture intermission dates=10, batches dates=5, PBP max date=2026-12-03).
- Maker: simulator run=`True`, claim allowed=`False`; shadow_sim has zero NBA/KXNHL game-line TOTAL/SPREAD/GAME rows and only 10 ET dates (<15); maker claim not allowed.

**Why NO EDGE:** NBA 2023-24/2024-25 PBP and 1H scores are absent locally, historical Kalshi live mid is absent, and NHL live-intermission Dec-2026 quotes have no 1P PBP overlap; therefore the mandatory F1/F2 beat-Kalshi-mid-AND-B1 gate cannot be met. All F3 and NHL OOS tests are reported as descriptive evidence.

## Mandatory pre-check OLS

- NBA: Y_2H_margin ~ close_spread + PROC + LUCK + L3: n=1349, R2=0.1154; close coef=-0.470 (p=0.00000), proc coef=-10.660 (p=0.17626), luck coef=-13.248 (p=0.00000), pace coef=- (p=-).
- NBA: Y_2H_margin + m1 + controls: n=1349, R2=0.1259; close coef=-0.510 (p=0.00000), proc coef=6.925 (p=0.44717), luck coef=0.286 (p=0.95016), pace coef=- (p=-).
- NBA: Y_2H_total ~ close_total + pace + PROC + LUCK + L3: n=1349, R2=0.0876; close coef=0.487 (p=0.00000), proc coef=5.539 (p=0.57698), luck coef=-0.776 (p=0.79708), pace coef=0.126 (p=0.06899).
- NHL: Y_remaining_margin ~ close_p_ml(logit) + 1P_attempt_share + 1P_PDO + L3: n=4084, R2=0.0527; close coef=1.023 (p=0.00000), process/pace coef=0.548 (p=0.07139), PDO coef=0.039 (p=0.63328).
- NHL: Y_remaining_margin + 1P goal margin + PROC: n=4084, R2=0.0531; close coef=1.026 (p=0.00000), process/pace coef=0.971 (p=0.02702), PDO coef=0.040 (p=0.83093).
- NHL: Y_remaining_total ~ close_tot + 1P_total + pace + PDO + L3: n=4084, R2=0.0022; close coef=0.129 (p=0.03074), process/pace coef=0.000 (p=0.92378), PDO coef=-0.091 (p=0.18775).

## Data coverage and guardrails
- NBA PBP parsed=1690 (by season {'2025-26': 1235, '2026-27': 455}); historical 2023-24/2024-25 PBP absent. Training zone rates={'rim': 0.7160600722539038, 'mid': 0.43514712070695627, 'three': 0.3639725053330173}.
- NBA training rows 2025-26=1231 (165 dates); 2026-27 pre-Dec25 close-line OOS diagnostic rows=118 (18 dates).
- F3 NBA live band raw=2492, events=108, dates=16; complete model rows=2492, complete dates=16; close sources={'gm_f3': 2141, 'tip_proxy': 351}; B1 sources={'quote_time_log_close': 2125, 'tip_proxy': 351, 'none': 13, 'v1_pregame': 3}.
- F3 global: real Kalshi asks used; translated_main_fair rows used=0; ET slate dates from timezone conversion; Nov 28-29 excluded; post-Dec25 untouched holdout excluded from modeling.
- NHL PBP team-level cache only (no coordinates/details/xGF/HDCF); proxies used: Corsi attempt share, SOG share, PDO proxy; NHL PBP max date=2026-12-03.

## NHL F1/F2 OOS (logistic residual over B1 closing)

**F1** train=['2023-24'] -> test=2024-25; test games=1312, dates=178.
- ML: n=1312, B1 Brier=0.2331, B1 logloss=0.6582.
  - M_SCORE: dBrier=-0.03291 CI_gid=[-0.0413, -0.0242] CI_date=[-0.0414, -0.0250]; dLL=-0.07535 p_cons_brier=0.0005.
  - M_PROC: dBrier=-0.03221 CI_gid=[-0.0410, -0.0237] CI_date=[-0.0406, -0.0235]; dLL=-0.07327 p_cons_brier=0.0005 ; proc-vs-score dBrier=0.00070.
  - M_PROC_T: dBrier=-0.03121 CI_gid=[-0.0400, -0.0226] CI_date=[-0.0399, -0.0225]; dLL=-0.07181 p_cons_brier=0.0005 ; proc-vs-score dBrier=0.00171.
- TOTAL: n=1312, B1 Brier=0.2491, B1 logloss=0.6914.
  - T_SCORE: dBrier=-0.05953 CI_gid=[-0.0685, -0.0508] CI_date=[-0.0683, -0.0506]; dLL=-0.13035 p_cons_brier=0.0005.
  - T_PROC: dBrier=-0.05903 CI_gid=[-0.0680, -0.0496] CI_date=[-0.0684, -0.0498]; dLL=-0.12899 p_cons_brier=0.0005 ; proc-vs-score dBrier=0.00050.
  - T_PROC_T: dBrier=-0.05791 CI_gid=[-0.0669, -0.0486] CI_date=[-0.0667, -0.0489]; dLL=-0.12657 p_cons_brier=0.0005 ; proc-vs-score dBrier=0.00162.
**F2** train=['2023-24', '2024-25'] -> test=2025-26; test games=1312, dates=167.
- ML: n=1312, B1 Brier=0.2444, B1 logloss=0.6817.
  - M_SCORE: dBrier=-0.03471 CI_gid=[-0.0435, -0.0258] CI_date=[-0.0429, -0.0265]; dLL=-0.07718 p_cons_brier=0.0005.
  - M_PROC: dBrier=-0.03472 CI_gid=[-0.0429, -0.0263] CI_date=[-0.0428, -0.0261]; dLL=-0.07713 p_cons_brier=0.0005 ; proc-vs-score dBrier=-0.00001.
  - M_PROC_T: dBrier=-0.03513 CI_gid=[-0.0436, -0.0268] CI_date=[-0.0435, -0.0269]; dLL=-0.07777 p_cons_brier=0.0005 ; proc-vs-score dBrier=-0.00042.
- TOTAL: n=1312, B1 Brier=0.2489, B1 logloss=0.6909.
  - T_SCORE: dBrier=-0.04916 CI_gid=[-0.0589, -0.0392] CI_date=[-0.0581, -0.0404]; dLL=-0.11059 p_cons_brier=0.0005.
  - T_PROC: dBrier=-0.04937 CI_gid=[-0.0591, -0.0396] CI_date=[-0.0587, -0.0404]; dLL=-0.11127 p_cons_brier=0.0005 ; proc-vs-score dBrier=-0.00020.
  - T_PROC_T: dBrier=-0.04942 CI_gid=[-0.0592, -0.0400] CI_date=[-0.0580, -0.0408]; dLL=-0.11136 p_cons_brier=0.0005 ; proc-vs-score dBrier=-0.00025.

- Note: process terms add ~0 over 1P scoreboard for NHL OOS; the large gain vs B1 close comes from conditioning on 1P goal margin, not from Corsi/PDO process.

## NBA 2026-27 OOS diagnostic (2025-26 train -> 2026-27 pre-Dec25 close-line panel)

- MARGIN: RMSE base=11.2713 proc=11.3655 (delta=0.09422); MAE base=9.1307 proc=9.1616.
- TOTAL: RMSE base=12.9816 proc=12.9281 (delta=-0.05349); MAE base=10.6139 proc=10.5424.

## F3 NBA live Dec-2026 real-ask band (35-70c, spread<=0.05)

- Coverage: rows=2492, events=108, dates=16, by market={'SPREAD': 1410, 'TOTAL': 992, 'ML': 90}, by schema={'new': 2489, 'v1': 3}.
| cell | model | n | dates | dBrier vs mid | CI_gid | p | dBrier vs B1 | ROI_ALL | ROI_EDGE |
|---|---|---|---|---|---|---|---|---|---|
| ALL_35_70 | base | 2492 | 16 | 0.01345 | [0.0020, 0.0246] | 0.9915 | -0.05760 | -0.0464 | -0.0745 |
| ALL_35_70 | proc | 2492 | 16 | 0.01355 | [0.0019, 0.0249] | 0.9895 | -0.05746 | -0.0464 | -0.0426 |
| ALL_35_70 | proc_t | 2492 | 16 | 0.01375 | [0.0023, 0.0257] | 0.9905 | -0.05724 | -0.0464 | -0.0331 |
| SPREAD | base | 1410 | 14 | 0.00822 | [-0.0053, 0.0220] | 0.8911 | -0.06296 | -0.0469 | -0.0166 |
| SPREAD | proc | 1410 | 14 | 0.00863 | [-0.0062, 0.0251] | 0.8566 | -0.06255 | -0.0469 | 0.0167 |
| SPREAD | proc_t | 1410 | 14 | 0.00905 | [-0.0069, 0.0250] | 0.8686 | -0.06213 | -0.0469 | 0.0286 |
| TOTAL | base | 992 | 13 | 0.02215 | [0.0030, 0.0415] | 0.9955 | -0.04979 | -0.0494 | -0.1722 |
| TOTAL | proc | 992 | 13 | 0.02163 | [0.0015, 0.0417] | 0.9940 | -0.05020 | -0.0494 | -0.1518 |
| TOTAL | proc_t | 992 | 13 | 0.02145 | [0.0007, 0.0419] | 0.9895 | -0.05033 | -0.0494 | -0.1520 |
| ML | base | 90 | 9 | -0.00054 | [-0.0285, 0.0291] | 0.4798 | -0.05875 | -0.0060 | 0.1463 |
| ML | proc | 90 | 9 | 0.00157 | [-0.0297, 0.0352] | 0.5762 | -0.05663 | -0.0060 | 0.2042 |
| ML | proc_t | 90 | 9 | 0.00247 | [-0.0270, 0.0385] | 0.5937 | -0.05573 | -0.0060 | 0.2751 |
| PROC_DIVERGE | base | 745 | 14 | 0.00870 | [-0.0060, 0.0246] | 0.9740 | -0.04325 | -0.0567 | -0.0581 |
| PROC_DIVERGE | proc | 745 | 14 | 0.01717 | [-0.0020, 0.0373] | 0.9820 | -0.03465 | -0.0567 | -0.0316 |
| PROC_DIVERGE | proc_t | 745 | 14 | 0.01667 | [-0.0032, 0.0366] | 0.9805 | -0.03512 | -0.0567 | -0.0140 |
| LUCK_EXTREME | base | 640 | 10 | 0.01109 | [-0.0103, 0.0340] | 0.8376 | -0.10064 | -0.0563 | -0.0339 |
| LUCK_EXTREME | proc | 640 | 10 | 0.01596 | [-0.0057, 0.0383] | 0.9350 | -0.09562 | -0.0563 | -0.0880 |
| LUCK_EXTREME | proc_t | 640 | 10 | 0.01637 | [-0.0075, 0.0400] | 0.9390 | -0.09516 | -0.0563 | -0.0592 |
| PROC_LUCK_OPPOSE | base | 448 | 8 | 0.00145 | [-0.0234, 0.0277] | 0.5582 | -0.09348 | -0.0606 | 0.0149 |
| PROC_LUCK_OPPOSE | proc | 448 | 8 | 0.00549 | [-0.0203, 0.0305] | 0.6617 | -0.08944 | -0.0606 | -0.0369 |
| PROC_LUCK_OPPOSE | proc_t | 448 | 8 | 0.00464 | [-0.0223, 0.0298] | 0.6282 | -0.09029 | -0.0606 | -0.0008 |
| T2735U_LATE_MOMENTUM | base | 776 | 11 | 0.01859 | [-0.0045, 0.0438] | 0.9350 | -0.02116 | -0.0392 | -0.1225 |
| T2735U_LATE_MOMENTUM | proc | 776 | 11 | 0.01707 | [-0.0077, 0.0430] | 0.9025 | -0.02268 | -0.0392 | -0.0360 |
| T2735U_LATE_MOMENTUM | proc_t | 776 | 11 | 0.01733 | [-0.0074, 0.0438] | 0.9050 | -0.02240 | -0.0392 | -0.0250 |
| T2735U_COMBO | base | 199 | 9 | 0.00360 | [-0.0291, 0.0379] | 0.6402 | -0.09937 | -0.0563 | -0.0318 |
| T2735U_COMBO | proc | 199 | 9 | 0.02406 | [-0.0183, 0.0655] | 0.9750 | -0.07833 | -0.0563 | -0.1655 |
| T2735U_COMBO | proc_t | 199 | 9 | 0.02224 | [-0.0194, 0.0622] | 0.9500 | -0.08002 | -0.0563 | -0.0933 |

## Creative t2735u PBP variables
- NBA creative: late-1H (last 4:00) margin momentum (`late1h_margin`), 1H lead changes, mismatch reversal `2*late_margin - m1`; tested via M_PROC_T/T_PROC_T and T2735U cells.
- NHL creative: late-1P attempt share, PDO-process gap, penalty tilt; tested via *_PROC_T OOS models.

## Maker fill-conditional audit (CoS-064 Guardrail 3)
- shadow_sim rows=9989, ET dates=10, NBA game-line rows=0, NBA prop rows=5536, NHL rows=564.
- maker_claim_allowed=False; shadow_sim has zero NBA/KXNHL game-line TOTAL/SPREAD/GAME rows and only 10 ET dates (<15); maker claim not allowed.

## Frozen evaluator / blind recompute
- frozen_evaluator: `{"preds_rows": 2492, "variant": "FBQ585_F3_M_PROC_ALL_35_70", "n_dates": 16, "metrics": {"n": 2492, "n_priced": 2492, "hit_rate": 0.5156500802568218, "roi_pre_fee": -0.0150315661909766, "roi_post_fee": -0.05184303735312941, "p_value_roi_post_fee_le0": 1.0, "brier_model": 0.2504444511768611, "brier_market": 0.23694333868378814, "brier_skill_vs_market": -0.05698034208545866, "log_loss": 0.6955628690304626}}`
- blind_recompute: `{"result": "PROMOTE_OK", "tol": 0.01, "n_recomputed": 2492, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-03 .. 2026-12-23)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 2492, "claimed": 2492.0, "units": "count", "recomputed": 2492, "diff": 0.0, "status": "MATCH"}, {"claim_path": "hit_rate", "metric": "hit_rate", "claimed_raw": 0.5156500802568218, "claimed": 0.5156500802568218, "units": "fraction", "recomputed": 0.5156500802568218, "diff": 0.0, "status`
- Temporary prediction/eval/claim files deleted after run; compact eval JSON/report/script remain.

## Limitations
- No NBA PBP/1H-score data locally for 2023-24 or 2024-25: NBA F1/F2 as specified cannot be built; only a 2025-26 -> 2026-27 pre-Dec25 close-line OOS diagnostic is reported.
- No historical Kalshi live mid exists locally; NHL F1/F2 OOS uses B1_market_close only, so the mandatory beat-Kalshi-mid-AND-B1 gate cannot be certified on F1/F2.
- NHL PBP cache is team-level only (no coordinates/details/player IDs), so true 1P xGF%/HDCF% cannot be constructed; Corsi attempt share, SOG share and PDO proxy are explicitly labeled proxies.
- NHL live intermission captures span 10 ET dates (Dec-2026), joined ladder quotes cover 8 dates and quote batches cover only 5 dates; the local PBP cache ends 2026-12-03, so no NHL live process F3 ROI can be certified.
- NBA live Dec-2026 files cover 106 new events across 14 ET dates plus 2 v1 events in gm_f3 (16 primary dates after close filtering, with tip-proxy close lines for events missing gm_f3/quote_time_log closes); post-Dec25 is untouched.
- maker_fill_simulator.py shadow_sim.parquet contains NBA props, NCAAB game/spread/total and NHL props only (10 ET dates, zero game-line TOTAL/SPREAD/GAME rows); maker results are diagnostic and no maker claim is made.
- F3 live NBA band includes both YES and NO side rows where both are present in the live quote ladder; exact ceil taker fees and real asks are used.

## Artifacts
- Script: `fbq585_live_process_divergence.py`
- Report: `fbq585_cos081_ap20261225_0815_live_intermission_halftime_process_divergence.md`
- Metrics: `fbq585_cos081_ap20261225_0815_live_intermission_halftime_process_divergence.json`
- MASTER_FINDINGS: 5-line verified summary appended (duplicate-guarded; skipped in SMOKE mode).
