# GB-221 item 6 replay: more qualifying legs on the 250x/500x/1000x tiers

Decision: **SHADOW**. On the live strict qualifying pool, adding every remaining qualifying leg raises the curve-estimated filled multiple only modestly, and the posted multiple stays far below the ~523x posted needed for a filled 250x (500x filled needs ~1094x posted). No placer code was changed.

Curve: ARXIV-1 isotonic posted->filled refit on 382 pre-holdout RFQ fills (`fill_curve.py`). Refit says filled 250x needs ~534x posted and filled 500x ~1097x; the published planner values 523.2x and 1094.1x are used as the targets. A filled 1000x is not reached by the curve at any realistic posted multiple, so the 1000x tier takes every qualifying compatible leg.

Baseline = live `ordered_ladder.build` run offline on the same qualifying pool. Qualifying = ask 0.85-0.95, forward-recalibrated in-house model p >= 0.85 and >= ask + fee, protected props, allowed sports, sharp disagreement <= 7pp. Side-first and the fresh model-gate re-price need live data and are not replayed. Compatibility uses the live Kalshi rules (one line per player-stat / market unit, conflicts).

## Strict live qualifying pool

| slate | slot | qualifying | tier | baseline legs | baseline posted | baseline est. filled | baseline leg hit | more-legs legs | more-legs posted | more-legs est. filled | more-legs leg hit | min recal p |
|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2026-12-27 | AM | 29 | 250 | 24 | 28.7 | 18.4 | 0.8696 | 29 | 45.6 | 25.3 | 0.8929 | 0.8601 |
| 2026-12-27 | AM | 29 | 500 | 28 | 42.9 | 25.3 | 0.8889 | 29 | 45.6 | 25.3 | 0.8929 | 0.8601 |
| 2026-12-27 | AM | 29 | 1000 | 29 | 45.6 | 25.3 | 0.8929 | 29 | 45.6 | 25.3 | 0.8929 | 0.8601 |
| 2026-12-27 | PM | 12 | 250 | 9 | 3.0 | 2.9 | 1.0 | 12 | 3.9 | 3.9 | 1.0 | 0.8768 |
| 2026-12-27 | PM | 12 | 500 | 11 | 3.7 | 3.6 | 1.0 | 12 | 3.9 | 3.9 | 1.0 | 0.8768 |
| 2026-12-27 | PM | 12 | 1000 | 12 | 3.9 | 3.9 | 1.0 | 12 | 3.9 | 3.9 | 1.0 | 0.8768 |
| 2026-12-28 | AM | 7 | 250 | 5 | 2.0 | 2.0 | 0.8 | 7 | 2.2 | 2.2 | 0.8571 | 0.8855 |
| 2026-12-28 | AM | 7 | 500 | 6 | 2.1 | 2.1 | 0.8333 | 7 | 2.2 | 2.2 | 0.8571 | 0.8855 |
| 2026-12-28 | AM | 7 | 1000 | 7 | 2.2 | 2.2 | 0.8571 | 7 | 2.2 | 2.2 | 0.8571 | 0.8855 |
| 2026-12-28 | PM | 14 | 250 | 11 | 3.8 | 3.8 | 0.9091 | 14 | 4.6 | 4.2 | 0.9286 | 0.876 |
| 2026-12-28 | PM | 14 | 500 | 13 | 4.3 | 4.2 | 0.9231 | 14 | 4.6 | 4.2 | 0.9286 | 0.876 |
| 2026-12-28 | PM | 14 | 1000 | 14 | 4.6 | 4.2 | 0.9286 | 14 | 4.6 | 4.2 | 0.9286 | 0.876 |
| 2026-12-29 | AM | 24 | 250 | 19 | 7.1 | 6.3 | 0.9474 | 24 | 9.6 | 8.2 | 0.9583 | 0.8731 |
| 2026-12-29 | AM | 24 | 500 | 23 | 9.0 | 7.3 | 0.9565 | 24 | 9.6 | 8.2 | 0.9583 | 0.8731 |
| 2026-12-29 | AM | 24 | 1000 | 24 | 9.6 | 8.2 | 0.9583 | 24 | 9.6 | 8.2 | 0.9583 | 0.8731 |
| 2026-12-29 | PM | 31 | 250 | 24 | 13.3 | 10.4 | 0.9167 | 30 | 19.4 | 14.9 | 0.9333 | 0.8664 |
| 2026-12-29 | PM | 31 | 500 | 29 | 18.3 | 14.2 | 0.931 | 30 | 19.4 | 14.9 | 0.9333 | 0.8664 |
| 2026-12-29 | PM | 31 | 1000 | 30 | 19.4 | 14.9 | 0.9333 | 30 | 19.4 | 14.9 | 0.9333 | 0.8664 |
| 2026-12-30 | AM | 39 | 250 | 21 | 16.5 | 13.7 | 0.9048 | 29 | 36.0 | 25.3 | 0.8276 | 0.8657 |
| 2026-12-30 | AM | 39 | 500 | 25 | 23.6 | 18.4 | 0.92 | 29 | 36.0 | 25.3 | 0.8276 | 0.8657 |
| 2026-12-30 | AM | 39 | 1000 | 26 | 25.4 | 18.4 | 0.9231 | 29 | 36.0 | 25.3 | 0.8276 | 0.8657 |
| 2026-12-30 | PM | 41 | 250 | 23 | 22.1 | 16.9 | 0.9565 | 30 | 45.4 | 25.3 | 0.9333 | 0.8657 |
| 2026-12-30 | PM | 41 | 500 | 27 | 31.6 | 20.3 | 0.963 | 30 | 45.4 | 25.3 | 0.9333 | 0.8657 |
| 2026-12-30 | PM | 41 | 1000 | 28 | 33.6 | 25.3 | 0.9643 | 30 | 45.4 | 25.3 | 0.9333 | 0.8657 |

## Widened qualifying pool (ask 0.85-0.95, best_p >= 0.85, model or sharp): what more-legs pays once items 2-4 widen coverage

| slate | slot | wide qualifying | strict qualifying | tier | legs | posted | est. filled | reached posted target | leg hit | all legs hit |
|---|---|---:|---:|---|---:|---:|---:|---|---:|---|
| 2026-12-27 | AM | 195 | 29 | 250 | 49 | 576.9 | 300.3 | True | 0.875 (42/48) | None |
| 2026-12-27 | AM | 195 | 29 | 500 | 55 | 1188.0 | 579.3 | True | 0.8519 (46/54) | None |
| 2026-12-27 | AM | 195 | 29 | 1000 | 191 | 54352520.7 | 1477.7 | True | 0.9189 (170/185) | None |
| 2026-12-27 | PM | 99 | 12 | 250 | 63 | 554.4 | 300.3 | True | 0.9194 (57/62) | None |
| 2026-12-27 | PM | 99 | 12 | 500 | 74 | 1107.3 | 538.4 | True | 0.9315 (68/73) | None |
| 2026-12-27 | PM | 99 | 12 | 1000 | 96 | 4099.1 | 743.2 | True | 0.9474 (90/95) | None |
| 2026-12-28 | AM | 71 | 7 | 250 | 67 | 539.2 | 294.5 | True | 0.9552 (64/67) | False |
| 2026-12-28 | AM | 71 | 7 | 500 | 71 | 683.4 | 364.1 | False | 0.9577 (68/71) | False |
| 2026-12-28 | AM | 71 | 7 | 1000 | 71 | 683.4 | 364.1 | True | 0.9577 (68/71) | False |
| 2026-12-28 | PM | 74 | 14 | 250 | 64 | 529.7 | 271.9 | True | 0.9531 (61/64) | False |
| 2026-12-28 | PM | 74 | 14 | 500 | 74 | 952.9 | 459.6 | False | 0.9459 (70/74) | False |
| 2026-12-28 | PM | 74 | 14 | 1000 | 74 | 952.9 | 459.6 | True | 0.9459 (70/74) | False |
| 2026-12-29 | AM | 128 | 24 | 250 | 54 | 549.6 | 298.6 | True | 0.9231 (48/52) | None |
| 2026-12-29 | AM | 128 | 24 | 500 | 61 | 1111.9 | 542.9 | True | 0.8983 (53/59) | None |
| 2026-12-29 | AM | 128 | 24 | 1000 | 128 | 130440.2 | 1374.2 | True | 0.9355 (116/124) | None |
| 2026-12-29 | PM | 134 | 31 | 250 | 53 | 579.8 | 300.3 | True | 0.9231 (48/52) | None |
| 2026-12-29 | PM | 134 | 31 | 500 | 60 | 1212.6 | 579.3 | True | 0.8983 (53/59) | None |
| 2026-12-29 | PM | 134 | 31 | 1000 | 133 | 269941.5 | 1477.7 | True | 0.9318 (123/132) | None |
| 2026-12-30 | AM | 392 | 39 | 250 | 44 | 536.0 | 293.2 | True | 0.9091 (40/44) | False |
| 2026-12-30 | AM | 392 | 39 | 500 | 50 | 1182.4 | 579.3 | True | 0.88 (44/50) | False |
| 2026-12-30 | AM | 392 | 39 | 1000 | 210 | 5339135624.3 | 1477.7 | True | 0.942 (195/207) | None |
| 2026-12-30 | PM | 411 | 41 | 250 | 44 | 543.5 | 296.2 | True | 0.9318 (41/44) | False |
| 2026-12-30 | PM | 411 | 41 | 500 | 50 | 1240.6 | 579.3 | True | 0.94 (47/50) | False |
| 2026-12-30 | PM | 411 | 41 | 1000 | 215 | 7259684773.0 | 1477.7 | True | 0.9393 (201/214) | None |

## Actual placed tickets (reference)

- 2026-12-27|100.0: D27_PROT_A_100X 45 legs posted 143.9 filled 107.5269; D27_PROT_C90_100X 57 legs posted 153.6 filled 109.8901; D27_PROT_B_100X 45 legs posted 158.0 filled 125.0; D27_NBA_NO90_100X 49 legs posted 118.8 filled 128.2051; D27_NBA_YES90_100X 77 legs posted 177.2 filled 142.8571; D27_PM_PROT_100X 58 legs posted 159.4 filled 140.8451
- 2026-12-27|1000.0: D27_PROT_C90_1000X 124 legs posted 21195.2 filled 526.3158; D27_PROT_B_1000X 88 legs posted 33978.8 filled 526.3158; D27_PROT_A_1000X 73 legs posted 38301.2 filled 526.3158; D27_NBA_NO90_1000X 88 legs posted 2853.0 filled 2000.0; D27_NBA_YES90_1000X 129 legs posted 6167.1 filled 1111.1111; D27_PM_PROT_1000X 114 legs posted 1586.8 filled 1250.0
- 2026-12-27|250.0: D27_PROT_B_250X 56 legs posted 536.8 filled 263.1579; D27_PROT_A_250X 59 legs posted 557.2 filled 256.4103; D27_PROT_C90_250X 77 legs posted 650.9 filled 285.7143; D27_NBA_NO90_250X 59 legs posted 295.3 filled 312.5; D27_NBA_YES90_250X 97 legs posted 885.9 filled 333.3333; D27_PM_PROT_250X 72 legs posted 367.7 filled 344.8276
- 2026-12-27|50.0: D27_PROT_A_50X 39 legs posted 70.0 filled 58.8235; D27_PROT_C90_50X 46 legs posted 68.2 filled 55.5556; D27_PROT_B_50X 38 legs posted 68.3 filled 62.5; D27_PM_PROT_50X 49 legs posted 79.4 filled 71.4286
- 2026-12-27|500.0: D27_PROT_A_500X 68 legs posted 5006.8 filled 526.3158; D27_PROT_C90_500X 116 legs posted 7385.4 filled 500.0; D27_PROT_B_500X 76 legs posted 3000.9 filled 625.0; D27_NBA_NO90_500X 73 legs posted 537.6 filled 588.2353; D27_NBA_YES90_500X 110 legs posted 1787.2 filled 625.0; D27_PM_PROT_500X 103 legs posted 695.4 filled 666.6667
- 2026-12-27|None: untracked_20261227_AIZXQXLK5 44 legs posted None filled None
- 2026-12-28|100.0: D28_CONV_100X 18 legs posted 169.3 filled 108.7; D28_OPEN_100X 89 legs posted 168.4 filled 175.44; D28_EVE_85_100X 43 legs posted 121.0 filled 25.0; D28_EVE_90A_100X 65 legs posted 104.8 filled 43.48; D28_EVE_90B_100X 72 legs posted 131.0 filled 24.39; D28_PM_100X 63 legs posted 146.1 filled 83.33
- 2026-12-28|1000.0: D28_OPEN_1000X 112 legs posted 2515.3 filled 1000.0; D28_EVE_90A_1000X 91 legs posted 734.9 filled 101.01; D28_EVE_90B_1000X 91 legs posted 614.4 filled 106.38; D28_CONV_1000X 27 legs posted 1351.7 filled 769.23; D28_PM_1000X 82 legs posted 1499.9 filled 416.67; D28_EVE_85_1000X 47 legs posted 640.2 filled 312.5
- 2026-12-28|250.0: D28_CONV_250X 20 legs posted 374.1 filled 175.44; D28_OPEN_250X 99 legs posted 493.8 filled 400.0; D28_EVE_90A_250X 78 legs posted 303.7 filled 62.5; D28_EVE_90B_250X 79 legs posted 250.9 filled 52.63; D28_PM_250X 70 legs posted 349.4 filled 161.29; D28_EVE_85_250X 36 legs posted 171.5 filled 117.65
- 2026-12-28|50.0: D28_OPEN_50X 83 legs posted 91.5 filled 101.01; D28_CONV_50X 16 legs posted 71.7 filled 62.5; D28_EVE_85_50X 36 legs posted 66.0 filled 17.54; D28_EVE_90A_50X 62 legs posted 72.7 filled 27.03; D28_EVE_90B_50X 60 legs posted 58.0 filled 18.18; D28_PM_50X 33 legs posted 69.5 filled 45.45
- 2026-12-28|500.0: D28_OPEN_500X 107 legs posted 1312.3 filled 158.73; D28_EVE_90A_500X 83 legs posted 380.2 filled 58.82; D28_CONV_500X 26 legs posted 659.0 filled 454.55; D28_EVE_90B_500X 80 legs posted 306.8 filled 52.63; D28_PM_500X 77 legs posted 764.4 filled 277.78; D28_EVE_85_500X 40 legs posted 273.5 filled 175.44
- 2026-12-28|None: untracked_20261227_36ZKWPHWD 2 legs posted None filled None
- 2026-12-29|0.0: D29_RINSER_CBB 53 legs posted 17212.3 filled 5000.0; D29_RINSER_CBB_ML 40 legs posted 9325.7 filled 3333.33; D29_RINSER_CBB_ALT80 53 legs posted 69802.2 filled 2000.0; D29_RINSER_NBA 9 legs posted 51.4 filled 52.63; D29_RINSER_CBB_ALT90 53 legs posted 235.7 filled 270.27; D29_RINSER_CBB_90FLOOR 53 legs posted 32.5 filled 55.56; D29_RINSER_LOCKS75 35 legs posted 73.6 filled 76.92
- 2026-12-29|100.0: D29_OPEN_100X 35 legs posted 71.3 filled 55.56; D29_PM_100X 48 legs posted 99.0 filled 131.5789; D29_NBANHL_100X 71 legs posted 380.7 filled 128.2051; D29_LIVE_100X 14 legs posted 2.2 filled 2.0367; D29_LIVE80_100X 8 legs posted 4.2 filled 4.2553
- 2026-12-29|1000.0: D29_OPEN_1000X 58 legs posted 192.9 filled 144.93; D29_RETRY_1000X 78 legs posted 1738.4 filled 1428.57; D29_PM_1000X 81 legs posted 1398.6 filled 1111.1111; D29_NBANHL_1000X 88 legs posted 1007.3 filled 312.5; D29_LIVE_1000X 16 legs posted 2.6 filled 2.2321; D29_LIVE80_1000X 15 legs posted 6.4 filled 5.1282
- 2026-12-29|250.0: D29_OPEN_250X 44 legs posted 177.7 filled 126.58; D29_PM_250X 62 legs posted 273.7 filled 312.5; D29_NBANHL_250X 81 legs posted 803.8 filled 294.1176; D29_LIVE_250X 14 legs posted 1.9 filled 1.845; D29_LIVE80_250X 14 legs posted 8.3 filled 8.4034
- 2026-12-29|50.0: D29_OPEN_50X 53 legs posted 41.9 filled 33.33; D29_PM_50X 42 legs posted 51.5 filled 62.5; D29_NBANHL_50X 54 legs posted 97.7 filled 38.4615; D29_LIVE_50X 26 legs posted 4.6 filled 4.2373; D29_LIVE80_50X 14 legs posted 10.4 filled 10.101
- 2026-12-29|500.0: D29_OPEN_500X 57 legs posted 412.9 filled 294.12; D29_RETRY_500X 81 legs posted 950.3 filled 1000.0; D29_PM_500X 70 legs posted 546.8 filled 555.5556; D29_NBANHL_500X 95 legs posted 1573.2 filled 588.2353; D29_LIVE_500X 18 legs posted 3.4 filled 2.8902; D29_LIVE80_500X 15 legs posted 7.1 filled 6.135
- 2026-12-29|None: untracked_20261229_5UBI6HWBR 29 legs posted None filled None; D29_NIGHT_2 2 legs posted 2.3 filled 2.3761
- 2026-12-30|100.0: D30_AM_100X 17 legs posted 4.9 filled 4.44; D30_PM_LADDER_100X 17 legs posted 7.0 filled 5.52; D30_RERUN_100X 21 legs posted 14.1 filled 12.66; D30_MAX_100X 20 legs posted 16.3 filled 13.89
- 2026-12-30|1000.0: D30_PM_LADDER_R2_1000X 26 legs posted 35.4 filled 23.26; D30_AM_1000X 5 legs posted 1.6 filled 1.68; D30_RERUN_1000X 21 legs posted 14.0 filled 12.66; D30_GB214_LIVE_1000X 26 legs posted 31.3 filled 23.26; D30_TRUEMAX_1000X 31 legs posted 48.8 filled 25.0
- 2026-12-30|250.0: D30_AM_250X 17 legs posted 4.9 filled 4.48; D30_GB214_LIVE_RETRY_250X 18 legs posted 12.9 filled 11.49; D30_PM_LADDER_250X 14 legs posted 4.5 filled 3.98; D30_RERUN_250X 21 legs posted 13.7 filled 12.5; D30_MAX_250X 21 legs posted 19.3 filled 15.87
- 2026-12-30|50.0: D30_AM_50X 17 legs posted 5.6 filled 5.03; D30_PM_LADDER_R2_50X 27 legs posted 32.2 filled 23.26; D30_RERUN_50X 21 legs posted 14.6 filled 12.99
- 2026-12-30|500.0: D30_AM_500X 4 legs posted 1.4 filled 1.49; D30_RERUN_500X 22 legs posted 17.4 filled 15.38; D30_GB214_LIVE_500X 22 legs posted 13.2 filled 9.9

## Reading

- Strict pool: the 1000x baseline already holds nearly every qualifying leg (e.g. Dec 30 PM 28 of 30 compatible), so more-legs mostly lifts the 250x and 500x tiers up to the full qualifying set. Dec 30 AM 250x: 21 -> 29 legs, posted 16.5 -> 36.0, est. filled 13.7x -> 25.3x. Dec 30 PM 250x: 23 -> 30 legs, posted 22.1 -> 45.4, est. filled 16.9x -> 25.3x.
- Per-leg model quality stayed above the floor in every replay (minimum forward-recalibrated p 0.8599-0.8855). Realized leg hit of the extended ticket fell to 82.8% on Dec 30 AM (24/29) because three of the added legs missed, while staying >= 85% on the other slates.
- Widened pool: 250x tier reaches ~530-580x posted with 44-67 legs and estimated filled ~272-300x; 500x tier reaches ~1100-1240x posted with 50-74 legs and estimated filled ~538-579x on 6 of 8 slates (Dec 28 fell short); 1000x tier takes 71-215 legs. Realized per-leg hit on those tickets was 85.2%-95.8%. Ticket all-hit stayed rare, which is the remaining gap to "1000x with ease".
- So the payout gain depends on widening the qualifying pool (items 2-4). Promotion rule: make more-legs the default for 250x+ when forward shadow slates show a higher filled multiple than the live build and every leg on the ticket is at or above the 85% floor.
- Shadow output: `research/accel/ladder/shadow/latest.json`, rebuilt hourly by the grader supervisor. Latest pool (Dec 31 slate): 250x 18 legs / est. filled 10.8x baseline vs 24 legs / 18.4x more-legs; 500x 14.3x vs 18.4x; 1000x 15.1x vs 18.4x.
