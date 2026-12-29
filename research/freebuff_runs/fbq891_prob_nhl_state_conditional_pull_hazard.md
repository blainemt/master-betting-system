# FBQ-891: State-conditional NHL empty-net / goalie-pull hazard model

**Research only. Read-only inputs. No bets, no APIs, no DB writes.**

## Verdict: **NO EDGE** (F3 status: **INCONCLUSIVE**)

**Confidence:** Moderate confidence in **NO EDGE**: the historical walk-forward hazard translation does not beat B1 market close on Brier/log-loss with clustered-CI and BH/Holm support, and the Dec-2026 F3 real-ask test cannot certify ROI because it has only 10 test ET dates (<15) and 0 settled KXNHLTOTAL/KXNHLSPREAD joins in results.jsonl. The F3 evaluation is therefore **INCONCLUSIVE**, not a positive edge.

### Strongest counterargument first

A state-conditional hazard model can be well calibrated *inside* the game and still add zero out-of-sample information beyond an efficient closing market: the closing total and moneyline already embed late-game goal expectations, coach pull and empty-net risk. In this run the pregame-translated hazard features did not beat B1 close in historical walk-forward Brier/log-loss, and the F3 real-ask panel is too thin/incomplete to test ROI. Coach changes and only ~1 season of PBP cache for some priors further weaken the coach prior.

## What was done

- Built a discrete-time 20-second P3 hazard model from local NHL PBP (2023-24..2025-26): pull hazard on non-pulled trailing states (margin 1-3, final 15 min) and empty-net hazard on pulled/just-pulled states; causal empirical-Bayes coach priors (K=12/12/12/8/12) were merged without future leakage.
- Tested season walk-forward F1 (train 2023-24 -> test 2024-25) and F2 (train 2023-24..24-25 -> test 2025-26), then translated the fitted pull/EN hazard into pregame game features and market-anchored (B1 close offset) total/spread probabilities.
- Invented and walk-forward tested 5 new state candidates (`new_pen_diff_p3`, `new_fo_share_late`, `new_shot_diet_late`, `new_b2b_late`, `new_coach_en_late`) plus 4 game-level candidates (`new_pbp_att_share10`, `new_pbp_pp_sum10`, `new_pbp_fo_diff10`, `new_haz_x_line`), with BH and Holm across every formal cell.
- Evaluated Dec-2026 F3 real Kalshi asks (quote_time_log + legacy pregame snapshot supplement, spread <= 0.05, exact taker fee ceil(7*p*(1-p)*100)/100, ET slate dates) on fixed split train 2026-12-03..2026-12-10 vs test 2026-12-11..2026-12-27, with price-matched placebo for every ROI cell.

## Data audit

- PBP games: 4,395 (2023-24 1,312; 2024-25 1,312; 2025-26 1,312; 2026-27 459 through 2026-12-03).
- State risk: pull rows=124,132, pull events=3,946; EN risk rows=15,820, EN events=1,635.
- Games panel: 4,107 (3,936 historical + 171 F3); coach coverage=0.990; F3 consensus close coverage=1.000.
- F3 ticker panel: 1,745 tickers; matched to box_dec outcomes=1,745 (unmatched=0); dates all=18 train=8 test=10.
- Global F3 audit: quote_time_log files=587, rows=3,356,640, legs=75,821, games=1,244, ET dates=27; results.jsonl rows=34,399, settled ET dates=25, KXNHLTOTAL/KXNHLSPREAD joins=0; full coverage gate=True.

## State-level walk-forward hazard results

dBrier/dLogLoss are model minus state-only baseline (positive = model better), with game- and ET-date-clustered 95% CIs. `hyp` is base+projection+coach+hazard interactions.

| target | fold | model | n_test | events | dBrier | CI gid | CI date | dLogLoss | p_gid |
|---|---|---|---:|---:|---:|---|---|---:|---:|
| pull | F1 | proj | 37,434 | 1,207 | -0.000026 | [-0.00009,0.00003] | [-0.00008,0.00003] | 0.000052 | 0.8100 |
| pull | F1 | coach | 37,434 | 1,207 | -0.000039 | [-0.00010,0.00003] | [-0.00010,0.00002] | 0.000027 | 0.8740 |
| pull | F1 | hyp | 37,434 | 1,207 | 0.000039 | [-0.00001,0.00010] | [-0.00002,0.00010] | 0.000184 | 0.0880 |
| pull | F1 | pbp_full | 37,434 | 1,207 | 0.000049 | [-0.00002,0.00013] | [-0.00003,0.00012] | 0.000098 | 0.0840 |
| pull | F1 | new_all | 37,434 | 1,207 | 0.000061 | [-0.00001,0.00014] | [-0.00001,0.00014] | 0.000199 | 0.0400 |
| en | F1 | proj | 4,953 | 521 | 0.000009 | [-0.00019,0.00020] | [-0.00017,0.00020] | 0.000227 | 0.4680 |
| en | F1 | coach | 4,953 | 521 | -0.000184 | [-0.00041,0.00002] | [-0.00045,0.00009] | -0.000926 | 0.9560 |
| en | F1 | hyp | 4,953 | 521 | -0.000163 | [-0.00045,0.00013] | [-0.00046,0.00011] | -0.001001 | 0.8880 |
| en | F1 | pbp_full | 4,953 | 521 | -0.000396 | [-0.00081,0.00001] | [-0.00081,-0.00000] | -0.002367 | 0.9620 |
| en | F1 | new_all | 4,953 | 521 | -0.000262 | [-0.00061,0.00009] | [-0.00063,0.00008] | -0.001716 | 0.9440 |
| pull | F2 | proj | 36,329 | 1,162 | 0.000068 | [0.00002,0.00011] | [0.00003,0.00011] | 0.000160 | 0.0000 |
| pull | F2 | coach | 36,329 | 1,162 | 0.000065 | [0.00002,0.00011] | [0.00002,0.00011] | 0.000227 | 0.0100 |
| pull | F2 | hyp | 36,329 | 1,162 | 0.000090 | [0.00005,0.00014] | [0.00004,0.00014] | 0.000228 | 0.0000 |
| pull | F2 | pbp_full | 36,329 | 1,162 | 0.000073 | [0.00002,0.00014] | [0.00001,0.00012] | 0.000154 | 0.0020 |
| pull | F2 | new_all | 36,329 | 1,162 | 0.000105 | [0.00006,0.00016] | [0.00005,0.00016] | 0.000216 | 0.0000 |
| en | F2 | proj | 4,734 | 507 | 0.000144 | [-0.00004,0.00031] | [-0.00003,0.00033] | 0.000620 | 0.0560 |
| en | F2 | coach | 4,734 | 507 | 0.000080 | [-0.00010,0.00026] | [-0.00011,0.00027] | 0.000327 | 0.1920 |
| en | F2 | hyp | 4,734 | 507 | 0.000055 | [-0.00019,0.00031] | [-0.00018,0.00029] | 0.000294 | 0.3560 |
| en | F2 | pbp_full | 4,734 | 507 | 0.000158 | [-0.00020,0.00048] | [-0.00019,0.00049] | 0.000826 | 0.1800 |
| en | F2 | new_all | 4,734 | 507 | 0.000010 | [-0.00027,0.00029] | [-0.00025,0.00028] | 0.000115 | 0.4600 |

### New state candidate variables (vs `hyp`, WF OOS)

| target | fold | candidate | dBrier vs hyp | dLogLoss vs hyp | CI gid | p_gid |
|---|---|---|---:|---:|---|---:|
| pull | F1 | new_pen_diff_p3 | 0.000020 | 0.000037 | [-0.00000,0.00004] | 0.0360 |
| pull | F1 | new_fo_share_late | 0.000002 | -0.000012 | [-0.00002,0.00002] | 0.4240 |
| pull | F1 | new_shot_diet_late | -0.000004 | -0.000019 | [-0.00003,0.00002] | 0.6500 |
| pull | F1 | new_b2b_late | 0.000008 | 0.000003 | [-0.00001,0.00002] | 0.1700 |
| pull | F1 | new_coach_en_late | 0.000001 | 0.000005 | [0.00000,0.00000] | 0.0000 |
| en | F1 | new_pen_diff_p3 | 0.000006 | 0.000010 | [-0.00002,0.00003] | 0.3320 |
| en | F1 | new_fo_share_late | -0.000017 | -0.000153 | [-0.00011,0.00008] | 0.6220 |
| en | F1 | new_shot_diet_late | -0.000060 | -0.000368 | [-0.00017,0.00004] | 0.8640 |
| en | F1 | new_b2b_late | -0.000041 | -0.000268 | [-0.00020,0.00009] | 0.7100 |
| en | F1 | new_coach_en_late | -0.000005 | -0.000026 | [-0.00001,0.00000] | 0.9620 |
| pull | F2 | new_pen_diff_p3 | 0.000015 | 0.000020 | [-0.00001,0.00004] | 0.0720 |
| pull | F2 | new_fo_share_late | 0.000003 | -0.000028 | [-0.00001,0.00002] | 0.4040 |
| pull | F2 | new_shot_diet_late | 0.000009 | 0.000010 | [-0.00000,0.00002] | 0.0760 |
| pull | F2 | new_b2b_late | -0.000004 | -0.000005 | [-0.00001,0.00000] | 0.8560 |
| pull | F2 | new_coach_en_late | -0.000000 | -0.000001 | [-0.00000,0.00000] | 0.7180 |
| en | F2 | new_pen_diff_p3 | -0.000004 | -0.000036 | [-0.00003,0.00003] | 0.5820 |
| en | F2 | new_fo_share_late | -0.000022 | -0.000099 | [-0.00011,0.00005] | 0.7100 |
| en | F2 | new_shot_diet_late | 0.000013 | 0.000052 | [-0.00003,0.00006] | 0.3060 |
| en | F2 | new_b2b_late | -0.000027 | -0.000083 | [-0.00007,0.00001] | 0.8900 |
| en | F2 | new_coach_en_late | -0.000002 | -0.000013 | [-0.00000,0.00000] | 0.9020 |

## Historical game-level WF vs B1 market close

| fold | market | subset | model | n | Brier B1 | Brier model | dBrier | CI gid | CI date | dLogLoss | p_gid |
|---|---|---|---|---:|---:|---:|---:|---|---|---:|---:|
| F1 | total | main | haz_base | 1,312 | 0.249111 | 0.248690 | 0.0004209 | [-0.000334,0.001155] | [-0.000283,0.001196] | 0.0008354 | 0.1360 |
| F1 | total | main | haz_new_all | 1,312 | 0.249111 | 0.249273 | -0.0001624 | [-0.001133,0.000923] | [-0.001285,0.000923] | -0.0003371 | 0.6060 |
| F1 | total | main | haz_direct_shift | 1,312 | 0.249111 | 0.250252 | -0.0011413 | [-0.003580,0.001515] | [-0.003131,0.001074] | -0.0023096 | 0.8160 |
| F1 | total | all | haz_base | 10,496 | 0.152735 | 0.152543 | 0.0001924 | [-0.000110,0.000478] | [-0.000090,0.000497] | 0.0004395 | 0.1280 |
| F1 | spread | all | haz_base | 5,248 | 0.179943 | 0.180258 | -0.0003155 | [-0.000751,0.000100] | [-0.000815,0.000131] | -0.0006193 | 0.9260 |
| F1 | spread | all | haz_new_all | 5,248 | 0.179943 | 0.180296 | -0.0003531 | [-0.000783,0.000096] | [-0.000846,0.000097] | -0.0007113 | 0.9360 |
| F2 | total | main | haz_base | 1,312 | 0.248863 | 0.249146 | -0.0002831 | [-0.000888,0.000297] | [-0.000834,0.000311] | -0.0005683 | 0.8200 |
| F2 | total | main | haz_new_all | 1,312 | 0.248863 | 0.249153 | -0.0002895 | [-0.001232,0.000628] | [-0.001069,0.000538] | -0.0005817 | 0.7640 |
| F2 | total | main | haz_direct_shift | 1,312 | 0.248863 | 0.251315 | -0.0024520 | [-0.004921,0.000066] | [-0.004835,-0.000172] | -0.0049053 | 0.9710 |
| F2 | total | all | haz_base | 10,496 | 0.148515 | 0.148610 | -0.0000948 | [-0.000343,0.000164] | [-0.000325,0.000156] | -0.0002566 | 0.7730 |
| F2 | spread | all | haz_base | 5,248 | 0.176982 | 0.176769 | 0.0002135 | [-0.000166,0.000607] | [-0.000149,0.000582] | 0.0007560 | 0.1550 |
| F2 | spread | all | haz_new_all | 5,248 | 0.176982 | 0.176724 | 0.0002589 | [-0.000161,0.000687] | [-0.000125,0.000643] | 0.0008717 | 0.1080 |

Positive historical formal dBrier/dLogLoss cells: 22 of 56 (BH/Holm robust wins: 0).

## F3 Dec-2026 real-ask evaluation

- Fixed split: train 8 ET dates / 796 tickers / 62 games (2026-12-03..10); test 10 ET dates / 949 tickers / 74 games (2026-12-11..27); game overlap=0.
- Test ET dates: 2026-12-11, 2026-12-12, 2026-12-13, 2026-12-16, 2026-12-17, 2026-12-18, 2026-12-21, 2026-12-22, 2026-12-26, 2026-12-27.
- F3 status: **INCONCLUSIVE** — F3 test has only 10 ET dates (<15); results.jsonl has 0 KXNHLTOTAL/KXNHLSPREAD settled joins

### F3 probability calibration vs Kalshi mid and B1 close

| market | model | comparator | n | Brier base | Brier model | dBrier | CI gid | CI date | dLogLoss | p_gid |
|---|---|---|---:|---:|---:|---:|---|---|---:|---:|
| total | haz_base | ks_mid | 653 | 0.133446 | 0.145597 | -0.0121510 | [-0.024123,-0.001447] | [-0.025363,-0.000619] | -0.0289676 | 0.9840 |
| total | haz_base | b1_close | 653 | 0.139446 | 0.145597 | -0.0061517 | [-0.011568,-0.000048] | [-0.011847,0.000423] | -0.0155289 | 0.9750 |
| total | haz_new_all | ks_mid | 653 | 0.133446 | 0.150002 | -0.0165553 | [-0.029949,-0.004573] | [-0.030613,-0.006337] | -0.0430506 | 0.9970 |
| total | haz_new_all | b1_close | 653 | 0.139446 | 0.150002 | -0.0105561 | [-0.017638,-0.004172] | [-0.016173,-0.003602] | -0.0296118 | 1.0000 |
| spread | haz_base | ks_mid | 296 | 0.170025 | 0.176725 | -0.0066998 | [-0.014002,0.000648] | [-0.012130,-0.000568] | -0.0115011 | 0.9610 |
| spread | haz_base | b1_close | 296 | 0.168046 | 0.176725 | -0.0086787 | [-0.016563,-0.000698] | [-0.014707,-0.001934] | -0.0161491 | 0.9840 |
| spread | haz_new_all | ks_mid | 296 | 0.170025 | 0.175625 | -0.0056002 | [-0.014125,0.001517] | [-0.011564,0.002012] | -0.0071752 | 0.9360 |
| spread | haz_new_all | b1_close | 296 | 0.168046 | 0.175625 | -0.0075790 | [-0.015905,0.000954] | [-0.014221,-0.001238] | -0.0118232 | 0.9580 |

### F3 taker ROI cells and price-matched placebo (real asks, exact taker fee)

| band | market | model | arm | n | dates | mean ask | hit | ROI % | CI gid % | CI date % | placebo delta net c | placebo p_gid |
|---|---|---|---|---:|---:|---:|---:|---:|---|---|---:|---:|
| 35_70 | total | haz_base | ALL | 303 | 10 | 0.516 | 0.518 | -3.29 | [-5.15,-1.14] | [-5.41,-1.05] | 0.03 | 0.448 |
| 35_70 | total | haz_base | YES | 150 | 10 | 0.532 | 0.507 | -8.29 | [-27.27,10.86] | [-19.75,4.70] | -2.15 | 0.636 |
| 35_70 | total | haz_base | NO | 153 | 10 | 0.499 | 0.529 | 1.91 | [-17.35,21.32] | [-10.48,14.81] | 2.16 | 0.323 |
| 35_70 | total | haz_base | EDGE_ASK | 119 | 10 | 0.513 | 0.521 | -2.27 | [-23.28,17.99] | [-27.96,20.62] | 1.29 | 0.390 |
| 35_70 | total | haz_base | EDGE_MID | 128 | 10 | 0.515 | 0.508 | -5.11 | [-25.55,14.69] | [-27.86,11.54] | -0.44 | 0.524 |
| 35_70 | total | haz_new_all | ALL | 303 | 10 | 0.516 | 0.518 | -3.29 | [-5.17,-1.40] | [-5.35,-1.02] | 0.03 | 0.470 |
| 35_70 | total | haz_new_all | YES | 150 | 10 | 0.532 | 0.507 | -8.29 | [-25.76,10.08] | [-20.11,3.86] | -2.15 | 0.658 |
| 35_70 | total | haz_new_all | NO | 153 | 10 | 0.499 | 0.529 | 1.91 | [-19.41,22.61] | [-10.70,14.63] | 2.16 | 0.352 |
| 35_70 | total | haz_new_all | EDGE_ASK | 123 | 10 | 0.516 | 0.561 | 4.61 | [-16.08,26.27] | [-15.54,22.60] | 4.08 | 0.217 |
| 35_70 | total | haz_new_all | EDGE_MID | 130 | 10 | 0.517 | 0.569 | 6.06 | [-15.30,24.98] | [-14.31,24.43] | 4.78 | 0.188 |
| 35_70 | spread | haz_base | ALL | 141 | 10 | 0.549 | 0.575 | 1.00 | [-5.26,6.61] | [-4.13,6.57] | 0.12 | 0.442 |
| 35_70 | spread | haz_base | YES | 53 | 10 | 0.429 | 0.302 | -32.77 | [-60.80,-2.79] | [-63.59,-5.21] | -3.51 | 0.700 |
| 35_70 | spread | haz_base | NO | 88 | 10 | 0.621 | 0.739 | 15.25 | [-1.82,30.66] | [0.11,32.83] | 2.30 | 0.352 |
| 35_70 | spread | haz_base | EDGE_ASK | 50 | 10 | 0.467 | 0.420 | -13.72 | [-41.68,14.71] | [-36.10,6.19] | 1.86 | 0.394 |
| 35_70 | spread | haz_base | EDGE_MID | 56 | 10 | 0.483 | 0.429 | -14.74 | [-40.12,11.28] | [-38.28,4.18] | -0.09 | 0.504 |
| 35_70 | spread | haz_new_all | ALL | 141 | 10 | 0.549 | 0.575 | 1.00 | [-5.04,7.17] | [-3.81,6.71] | 0.12 | 0.457 |
| 35_70 | spread | haz_new_all | YES | 53 | 10 | 0.429 | 0.302 | -32.77 | [-61.16,-3.61] | [-62.65,-3.90] | -3.51 | 0.688 |
| 35_70 | spread | haz_new_all | NO | 88 | 10 | 0.621 | 0.739 | 15.25 | [-0.52,29.55] | [-0.40,33.59] | 2.30 | 0.309 |
| 35_70 | spread | haz_new_all | EDGE_ASK | 51 | 10 | 0.494 | 0.431 | -16.13 | [-45.57,8.83] | [-42.71,2.73] | -1.92 | 0.612 |
| 35_70 | spread | haz_new_all | EDGE_MID | 52 | 10 | 0.498 | 0.442 | -14.66 | [-40.26,12.48] | [-43.69,3.87] | -1.32 | 0.576 |
| ALL_VALID | total | haz_base | ALL | 1034 | 10 | 0.505 | 0.500 | -4.16 | [-4.19,-4.13] | [-4.22,-4.11] | 0.02 | 0.419 |
| ALL_VALID | total | haz_base | YES | 517 | 10 | 0.477 | 0.443 | -10.19 | [-23.52,3.92] | [-17.91,-2.31] | -2.07 | 0.741 |
| ALL_VALID | total | haz_base | NO | 517 | 10 | 0.534 | 0.557 | 1.24 | [-10.19,12.81] | [-5.32,7.83] | 2.11 | 0.267 |
| ALL_VALID | total | haz_base | EDGE_ASK | 339 | 10 | 0.447 | 0.437 | -5.97 | [-21.91,8.90] | [-26.59,12.01] | 0.18 | 0.516 |
| ALL_VALID | total | haz_base | EDGE_MID | 374 | 10 | 0.456 | 0.433 | -8.43 | [-23.74,6.15] | [-27.93,5.82] | -1.28 | 0.648 |
| ALL_VALID | total | haz_new_all | ALL | 1034 | 10 | 0.505 | 0.500 | -4.16 | [-4.20,-4.13] | [-4.22,-4.11] | 0.02 | 0.435 |
| ALL_VALID | total | haz_new_all | YES | 517 | 10 | 0.477 | 0.443 | -10.19 | [-23.06,2.71] | [-18.13,-2.45] | -2.07 | 0.724 |
| ALL_VALID | total | haz_new_all | NO | 517 | 10 | 0.534 | 0.557 | 1.24 | [-10.16,12.95] | [-5.97,8.05] | 2.11 | 0.271 |
| ALL_VALID | total | haz_new_all | EDGE_ASK | 351 | 10 | 0.469 | 0.447 | -7.93 | [-22.16,6.35] | [-21.41,4.11] | -1.44 | 0.667 |
| ALL_VALID | total | haz_new_all | EDGE_MID | 389 | 10 | 0.465 | 0.450 | -6.65 | [-20.46,7.59] | [-20.35,5.60] | -0.73 | 0.569 |
| ALL_VALID | spread | haz_base | ALL | 590 | 10 | 0.505 | 0.500 | -4.32 | [-4.38,-4.26] | [-4.36,-4.24] | -0.29 | 0.974 |
| ALL_VALID | spread | haz_base | YES | 295 | 10 | 0.256 | 0.214 | -21.85 | [-40.27,-3.49] | [-33.47,-9.36] | -0.85 | 0.671 |
| ALL_VALID | spread | haz_base | NO | 295 | 10 | 0.755 | 0.786 | 1.89 | [-4.30,8.52] | [-2.76,5.95] | 0.26 | 0.449 |
| ALL_VALID | spread | haz_base | EDGE_ASK | 175 | 10 | 0.348 | 0.354 | -3.22 | [-24.23,17.89] | [-18.26,19.12] | 4.53 | 0.092 |
| ALL_VALID | spread | haz_base | EDGE_MID | 194 | 10 | 0.358 | 0.361 | -4.06 | [-22.65,15.96] | [-20.77,17.51] | 3.54 | 0.174 |
| ALL_VALID | spread | haz_new_all | ALL | 590 | 10 | 0.505 | 0.500 | -4.32 | [-4.38,-4.25] | [-4.36,-4.24] | -0.29 | 0.973 |
| ALL_VALID | spread | haz_new_all | YES | 295 | 10 | 0.256 | 0.214 | -21.85 | [-40.53,-2.87] | [-33.51,-9.23] | -0.85 | 0.657 |
| ALL_VALID | spread | haz_new_all | NO | 295 | 10 | 0.755 | 0.786 | 1.89 | [-4.62,8.31] | [-2.40,6.06] | 0.26 | 0.471 |
| ALL_VALID | spread | haz_new_all | EDGE_ASK | 184 | 10 | 0.395 | 0.391 | -5.24 | [-23.54,11.81] | [-22.30,10.05] | 2.22 | 0.282 |
| ALL_VALID | spread | haz_new_all | EDGE_MID | 204 | 10 | 0.390 | 0.402 | -1.41 | [-18.35,16.09] | [-17.68,15.30] | 3.60 | 0.132 |

No F3 ROI cell met the EDGE gate (n>=50, >=15 ET dates, both clustered CI lower bounds >0, BH q<=0.05, Holm p<=0.05, and beating B1 close and Kalshi mid on Brier/log-loss).

## Gate checks

- Verdict: **NO EDGE**; F3 status: **INCONCLUSIVE**.
- Full F3 coverage: False; reasons: ['F3 test has only 10 ET dates (<15)', 'results.jsonl has 0 KXNHLTOTAL/KXNHLSPREAD settled joins'].
- F3 test ET dates=10 (need >=15), tickers=949, games=74, overlap=0.
- F3 ROI cells passing multiplicity: none.
- Robust probability wins (hist): 0; (F3): 0.

## Frozen evaluator, blind recompute, and maker diagnostic

- Primary F3 taker rows passed to frozen_evaluator: 1034 (ALL_VALID total, haz_base, both sides, real asks); returncode=0.
- blind_recompute returncode=0; result=REPRO_OK_NO_EDGE; promotion_edge=FAIL; brier_skill_vs_market=-0.09279; blocks=[]; notes=[].
- Maker diagnostic: shadow_sim rows=9989, KXNHLTOTAL/KXNHLSPREAD overlap rows=0; no maker-ROI claim made (Guardrail 3; shadow_quotes.db 0 bytes / no overlap).
- Temporary prediction CSV/JSON files from frozen/blind passed to evaluator were deleted; no `_preds.csv` retained because verdict is not EDGE/DEPLOYABLE FIX.

## Why it missed and next branches

Historical WF hazard models do not beat B1 market close on Brier/log-loss with BH/Holm and clustered CI support; F3 real-ask test is underpowered/incomplete (<15 ET dates and 0 results.jsonl KXNHLTOTAL/KXNHLSPREAD joins), so no ROI claim can be certified.

1. **Branch A (F3 coverage repair):** build the missing settled KXNHLTOTAL/KXNHLSPREAD outcomes join to results.jsonl for Dec-2026 and extend real-ask quote_time_log coverage to >=15 settled ET test dates, then rerun the fixed-split F3 taker/placebo gate with BH/Holm before making any ROI claim.
2. **Branch B (in-game timing microstructure):** replace the pregame-translated hazard summary with an in-game live-pricing hazard (pull duration, goalie identity, score-state transitions, PBP shot quality) and test only late-game total/spread rungs against the live Kalshi mid with strict game/date clustering; do not fit or claim on Nov 28-29.

## Guardrails and artifacts

- Read-only inputs only; no SQLite writes; no bets/API calls; no git commit/push. No translated_main_fair zero-vig rows; B1 uses real-vig consensus_nhl close; F3 uses real Kalshi asks with spread <=0.05 and exact taker fee. ET slate-date joins throughout; no naive independent-product SGP baseline and no nth-root smear.
- Artifacts: `research/freebuff_runs/fbq891_prob_nhl_state_conditional_pull_hazard.py`, `.json`, `.md`; compact 5-line summary appended to `research/freebuff_runs/MASTER_FINDINGS.md`; no `_preds.csv` retained.

