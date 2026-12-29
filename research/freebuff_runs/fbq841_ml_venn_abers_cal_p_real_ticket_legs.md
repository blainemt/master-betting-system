# FBQ-841 — Venn-Abers / beta calibration of builder cal_p on real ticket legs vs side_ask

Research only. No bets, no RFQs, no trading API calls, no SQLite DB opened or changed, no live/model changes, no git commit/push. Read-only inputs; new files only inside `research/freebuff_runs/`. ET game slate dates (`game_start_utc`/event ticker -> America/New_York). Fixed split train 2026-12-03..2026-12-12, test 2026-12-13..2026-12-26, expanding by ET date; no Nov 28-29 fitting. Generated: 2026-12-27T23:13:45.170989+00:00

## Verdict — NO EDGE

- **Verdict: NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`). Confidence: high for the Dec-2026 OOS test window; moderate-low beyond (9 primary test ET dates, 10 F3 test ET dates).
- **Strongest counterargument first:** The market ask already dominates: on primary test ask Brier=0.1048 vs raw builder cal_p=0.1051, every calibrated variant has delta Brier >= 0 and delta log-loss >= 0 vs ask, and the floor rule selects 1559 of 1607 legs and loses -1.35% after a ~1.1c exact taker fee. Calibration cannot create positive edge when the ask is already correct and the builder floor is below almost every ask.
- **Primary test panel:** n=1763 unique ticket legs, 9 ET dates, 155 games, spread<=0.05, real Kalshi side_ask.
- **EDGE gate:** test ET dates 9 < 15 required -> EDGE=False by construction; positive ROI selection with date-clustered CI lower > 0: False.

## 1. Data audit and guardrails

- **`kalshi_combo_legs.parquet`:** 17881 rows, 555 combo tickets, 10170 market tickers. Outcomes: {'hit': 14233, 'miss': 2924, 'unfinalized': 605, 'void': 119}. Non-null: side_ask=14498, model_p=9097, cal_p=1870, builder_model_floor=6825.
- **`cal_p` coverage finding:** logged combo `cal_p` exists only on 1870 rows, all in the ['2026-12-09'] grading batch (games 2026-12-01..08); zero logged `cal_p` on test dates. `graded_at` is a grading-batch time (a single batch covers up to 60 game dates), not the game date. We therefore use the ET game slate date from the Kalshi event date code, validated against quote_time_log game_start_utc -> America/New_York on 3199 matched legs: agreement=1.0000. Outcomes are validated against results.jsonl on 2505 matched legs: agreement=1.0000.
- **Primary panel build:** 8476 graded ticket-leg rows -> 4505 unique leg-sides after dedupe across tickets; 3199 matched to quote_time_log latest pregame snapshot (spread missing=1306 of the deduped legs); 3138 kept with spread<=0.05; train n=1375 (7 ET dates, 162 games), test n=1763 (9 ET dates, 155 games); game overlap train/test=0; floor rows train=716, test=1607 (9 dates).
- **cal_p sources (primary):** {'test': {'legs_all_logged': 1118, 'alt_ladder_recon': 365, 'ask_fallback': 265, 'model_p_fallback': 15}, 'train': {'combo_logged': 716, 'legs_all_logged': 276, 'alt_ladder_recon': 269, 'ask_fallback': 112, 'model_p_fallback': 2}}. Logged combo cal_p first; then real-ticket logged cal_p from `legs_all.jsonl` by (ticker, side); then documented `engine.alt_ladder.cal_prob` with `data/engine/alt_ladder_v1.json`; then NCAAB model_p; then side_ask missing-model fallback. Raw combo rows with ET event date 2026-11-28/29 = 1383; all excluded (0 fitted/used). Limitations: 0 logged combo cal_p on test dates; test cal_p is mostly legs_all logged cal_p plus reconstructed/fallback values (see counts above); only 9 test ET dates; B1 close unavailable; 1306 deduped legs have no quote_time_log spread and are excluded.
- **F3 validation panel:** 61911 settled side-legs / 30964 tickers / 20 ET dates (2026-12-03..2026-12-25); analysis spread<=0.05/ask 0.05..0.99 n=54251 (train 28269, test 25982, 10 test dates); sports {'NCAAB': 29166, 'NBA': 28499, 'NHL': 4246}.
- **Guardrails:** translated_main_fair rows used=0; real Kalshi asks only; exact taker fee `ceil(0.07*p*(1-p)*100)/100` per contract via `frozen_evaluator.taker_fee`; spread<=0.05; DNP/void excluded; no SQLite DB opened; no maker-ROI claim; no naive independent product SGP baseline; no nth-root smear; ET slate dates; chronological expanding walk-forward; date- and game-clustered CIs; BH and Holm over every p-value cell.

## 2. Methods

- **Builder cal_p:** observed/logged builder probability `cal_p` (or exact documented reconstruction where missing), anchored on `side_ask`. Raw model_p is not the comparison of record; side_ask and Kalshi latest-pregame mid are the market baselines.
- **Calibration methods fitted on train dates and evaluated OOS by expanding ET date:** Platt, isotonic, beta, Venn-Abers on `cal_p`; and the logit blend `a*logit(cal_p)+b*logit(side_ask)` (no intercept) with Platt / isotonic / beta / Venn-Abers on the blend score. Venn-Abers is inductive on the 1D score with isotonic PAVA intervals (proper/calibration split by game for the learned blend).
- **Metrics:** Brier, log loss, ECE (10 bins), reliability tables; paired Δ vs side_ask and vs Kalshi mid with ET-date-clustered t CIs and game-clustered p sensitivity; fee-adjusted ROI on selected/rejected/vetoed legs with exact fee; price-matched placebo (same n, sport x 0.02 ask-bin counts).

## 3. Primary OOS calibration results (real ticket legs)

Test = 2026-12-13..2026-12-26 (expanding walk-forward by ET date); spread<=0.05, unique leg-sides.

| method | n | Brier | Log loss | ECE | mean p | hit | ΔBrier vs ask | p(Brier vs ask) | ΔLL vs ask | p(LL vs ask) | ΔBrier vs mid | p(Brier vs mid) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ask | 1763 | 0.1048 | 0.3579 | 0.0082 | 0.8755 | 0.8746 | NA | NA | NA | NA | NA | NA |
| mid | 1763 | 0.1146 | 0.3824 | 0.0275 | 0.8471 | 0.8746 | NA | NA | NA | NA | NA | NA |
| raw_cal | 1763 | 0.1051 | 0.3584 | 0.0056 | 0.8741 | 0.8746 | NA | NA | NA | NA | NA | NA |
| raw_model | 871 | 0.0873 | 0.3134 | 0.0171 | 0.8989 | 0.9024 | NA | NA | NA | NA | NA | NA |
| platt | 1763 | 0.1051 | 0.3586 | 0.0120 | 0.8783 | 0.8746 | 0.0003 | 0.1770 | 0.0007 | 0.3285 | -0.0095 | 0.0576 |
| isotonic | 1763 | 0.1063 | 0.3847 | 0.0110 | 0.8805 | 0.8746 | 0.0015 | 0.0482 | 0.0268 | 0.0329 | -0.0083 | 0.0883 |
| beta | 1763 | 0.1053 | 0.3591 | 0.0097 | 0.8776 | 0.8746 | 0.0005 | 0.0873 | 0.0012 | 0.1185 | -0.0093 | 0.0600 |
| venn_abers | 1763 | 0.1060 | 0.3612 | 0.0077 | 0.8773 | 0.8746 | 0.0012 | 0.0516 | 0.0033 | 0.0261 | -0.0087 | 0.0777 |
| logit_blend | 1763 | 0.1049 | 0.3579 | 0.0096 | 0.8747 | 0.8746 | 0.0000 | 0.5101 | 0.0000 | 0.8989 | -0.0098 | 0.0526 |
| blend_platt | 1763 | 0.1050 | 0.3583 | 0.0133 | 0.8726 | 0.8746 | 0.0001 | 0.3861 | 0.0004 | 0.5185 | -0.0097 | 0.0563 |
| blend_isotonic | 1763 | 0.1061 | 0.3792 | 0.0124 | 0.8750 | 0.8746 | 0.0013 | 0.1283 | 0.0213 | 0.0170 | -0.0085 | 0.0986 |
| blend_beta | 1763 | 0.1051 | 0.3586 | 0.0115 | 0.8722 | 0.8746 | 0.0002 | 0.2534 | 0.0007 | 0.3394 | -0.0096 | 0.0579 |
| blend_venn_abers | 1763 | 0.1057 | 0.3614 | 0.0100 | 0.8708 | 0.8746 | 0.0008 | 0.1980 | 0.0035 | 0.1411 | -0.0090 | 0.0843 |

**Ask>=0.80 subset (builder-relevant high-price legs):**

| method | n | Brier | Log loss | ECE | mean p | hit | ΔBrier vs ask | p | ΔLL vs ask | p |
|---|---|---|---|---|---|---|---|---|---|---|
| ask | 1597 | 0.0951 | 0.3345 | 0.0036 | 0.8917 | 0.8910 | NA | NA | NA | NA |
| mid | 1597 | 0.1035 | 0.3558 | 0.0263 | 0.8647 | 0.8910 | NA | NA | NA | NA |
| raw_cal | 1597 | 0.0953 | 0.3346 | 0.0030 | 0.8895 | 0.8910 | NA | NA | NA | NA |
| platt | 1597 | 0.0953 | 0.3349 | 0.0053 | 0.8953 | 0.8910 | 0.0002 | 0.0260 | 0.0004 | 0.2231 |
| isotonic | 1597 | 0.0957 | 0.3543 | 0.0099 | 0.8988 | 0.8910 | 0.0006 | 0.0000 | 0.0197 | 0.0102 |
| beta | 1597 | 0.0954 | 0.3352 | 0.0053 | 0.8951 | 0.8910 | 0.0003 | 0.0499 | 0.0007 | 0.0110 |
| venn_abers | 1597 | 0.0956 | 0.3365 | 0.0067 | 0.8955 | 0.8910 | 0.0005 | 0.0004 | 0.0020 | 0.0110 |
| logit_blend | 1597 | 0.0951 | 0.3345 | 0.0080 | 0.8905 | 0.8910 | 0.0000 | 0.7682 | -0.0001 | 0.7701 |
| blend_platt | 1597 | 0.0951 | 0.3346 | 0.0124 | 0.8920 | 0.8910 | -0.0000 | 0.9492 | 0.0001 | 0.9023 |
| blend_isotonic | 1597 | 0.0955 | 0.3484 | 0.0066 | 0.8959 | 0.8910 | 0.0004 | 0.3605 | 0.0139 | 0.0844 |
| blend_beta | 1597 | 0.0951 | 0.3348 | 0.0111 | 0.8920 | 0.8910 | 0.0000 | 0.8106 | 0.0003 | 0.7010 |
| blend_venn_abers | 1597 | 0.0958 | 0.3379 | 0.0070 | 0.8910 | 0.8910 | 0.0007 | 0.2212 | 0.0034 | 0.1413 |

**Reliability bands on primary test (ask, raw cal_p, best calibrated, blend):**

| method | band | n | mean pred | hit rate | gap (hit-pred) |
|---|---|---|---|---|---|
| side_ask | 0.50-0.70 | 51 | 0.6442 | 0.6275 | -0.0168 |
| side_ask | 0.70-0.80 | 115 | 0.7545 | 0.7565 | 0.0020 |
| side_ask | 0.80-0.85 | 272 | 0.8210 | 0.8199 | -0.0011 |
| side_ask | 0.85-0.90 | 527 | 0.8734 | 0.8786 | 0.0051 |
| side_ask | 0.90-0.95 | 661 | 0.9199 | 0.9153 | -0.0047 |
| side_ask | 0.95-0.99 | 137 | 0.9656 | 0.9635 | -0.0021 |
| raw_cal | 0.50-0.70 | 51 | 0.6449 | 0.6471 | 0.0021 |
| raw_cal | 0.70-0.80 | 110 | 0.7550 | 0.7545 | -0.0005 |
| raw_cal | 0.80-0.85 | 290 | 0.8236 | 0.8241 | 0.0006 |
| raw_cal | 0.85-0.90 | 601 | 0.8755 | 0.8785 | 0.0031 |
| raw_cal | 0.90-0.95 | 593 | 0.9208 | 0.9174 | -0.0035 |
| raw_cal | 0.95-0.99 | 115 | 0.9663 | 0.9739 | 0.0076 |
| raw_cal | 0.99-1.00 | 3 | 0.9917 | 1.0000 | 0.0083 |
| platt | 0.50-0.70 | 66 | 0.6357 | 0.6061 | -0.0297 |
| platt | 0.70-0.80 | 102 | 0.7615 | 0.7941 | 0.0326 |
| platt | 0.80-0.85 | 264 | 0.8252 | 0.8220 | -0.0033 |
| platt | 0.85-0.90 | 561 | 0.8782 | 0.8788 | 0.0005 |
| platt | 0.90-0.95 | 631 | 0.9251 | 0.9128 | -0.0122 |
| platt | 0.95-0.99 | 136 | 0.9680 | 0.9706 | 0.0026 |
| platt | 0.99-1.00 | 3 | 0.9932 | 1.0000 | 0.0068 |
| beta | 0.00-0.50 | 2 | 0.4612 | 1.0000 | 0.5388 |
| beta | 0.50-0.70 | 64 | 0.6226 | 0.5938 | -0.0288 |
| beta | 0.70-0.80 | 92 | 0.7600 | 0.7935 | 0.0334 |
| beta | 0.80-0.85 | 251 | 0.8269 | 0.8207 | -0.0062 |
| beta | 0.85-0.90 | 583 | 0.8795 | 0.8765 | -0.0030 |
| beta | 0.90-0.95 | 667 | 0.9233 | 0.9160 | -0.0072 |
| beta | 0.95-0.99 | 103 | 0.9655 | 0.9709 | 0.0054 |
| beta | 0.99-1.00 | 1 | 0.9925 | 1.0000 | 0.0075 |
| blend_platt | 0.00-0.50 | 3 | 0.4871 | 1.0000 | 0.5129 |
| blend_platt | 0.50-0.70 | 75 | 0.6193 | 0.6000 | -0.0193 |
| blend_platt | 0.70-0.80 | 152 | 0.7660 | 0.7829 | 0.0169 |
| blend_platt | 0.80-0.85 | 266 | 0.8273 | 0.8459 | 0.0185 |
| blend_platt | 0.85-0.90 | 492 | 0.8772 | 0.8841 | 0.0070 |
| blend_platt | 0.90-0.95 | 631 | 0.9237 | 0.9128 | -0.0108 |
| blend_platt | 0.95-0.99 | 144 | 0.9687 | 0.9653 | -0.0034 |
| blend_beta | 0.00-0.50 | 5 | 0.4654 | 1.0000 | 0.5346 |
| blend_beta | 0.50-0.70 | 73 | 0.6132 | 0.5890 | -0.0242 |
| blend_beta | 0.70-0.80 | 149 | 0.7677 | 0.7785 | 0.0109 |
| blend_beta | 0.80-0.85 | 237 | 0.8270 | 0.8481 | 0.0211 |
| blend_beta | 0.85-0.90 | 524 | 0.8770 | 0.8817 | 0.0047 |
| blend_beta | 0.90-0.95 | 643 | 0.9226 | 0.9145 | -0.0081 |
| blend_beta | 0.95-0.99 | 132 | 0.9656 | 0.9621 | -0.0034 |

## 4. Re-running builder_model_floor selection with calibrated p

Legs with a builder_model_floor (ticket floor, max across tickets for duplicate legs); selection = p >= floor; fee-adjusted ROI in dollars (profit per $1 staked and per-contract P&L); real side_ask.

| rule | n sel | sel ROI | sel CI(date) | sel p(ROI<=0) | sel placebo ROI (p) | n rej | rej ROI | vetoed n | vetoed ROI |
|---|---|---|---|---|---|---|---|---|---|
| raw_cal | 1559 | -1.35% | [-2.47%, -0.07%] | 0.9825 | -1.15% (0.9461) | 48 | +11.88% | 0 | NA |
| raw_model | 1583 | -1.23% | [-2.42%, +0.18%] | 0.9515 | -1.15% (0.8643) | 24 | +16.62% | 0 | NA |
| ask | 1541 | -1.51% | [-2.57%, -0.38%] | 0.9990 | -1.10% (1.0000) | 66 | +12.40% | 0 | NA |
| platt | 1551 | -1.23% | [-2.44%, +0.27%] | 0.9410 | -1.14% (0.8104) | 56 | +6.34% | 11 | -16.67% |
| isotonic | 1530 | -1.34% | [-2.43%, +0.16%] | 0.9635 | -1.13% (0.8922) | 77 | +6.38% | 48 | +4.21% |
| beta | 1564 | -1.22% | [-2.39%, +0.19%] | 0.9495 | -1.09% (0.8802) | 43 | +8.08% | 5 | -13.79% |
| venn_abers | 1528 | -1.35% | [-2.43%, +0.12%] | 0.9665 | -1.14% (0.8643) | 79 | +6.44% | 50 | +4.40% |
| logit_blend | 1512 | -1.14% | [-1.91%, -0.15%] | 0.9880 | -1.13% (0.5629) | 95 | +1.41% | 50 | -7.79% |
| blend_platt | 1476 | -1.15% | [-1.82%, -0.21%] | 0.9945 | -1.01% (0.7784) | 131 | +0.84% | 86 | -4.84% |
| blend_isotonic | 1437 | -1.23% | [-1.94%, -0.31%] | 0.9950 | -1.15% (0.6587) | 170 | +1.13% | 130 | -1.98% |
| blend_beta | 1491 | -1.12% | [-1.85%, -0.02%] | 0.9770 | -0.99% (0.7784) | 116 | +0.75% | 71 | -6.25% |
| blend_venn_abers | 1416 | -1.06% | [-1.85%, +0.15%] | 0.9605 | -1.19% (0.3293) | 191 | -0.54% | 153 | -4.16% |

**Best calibrated veto detail (delta vs raw cal_p rule):**

- platt: vetoed n=11 ROI=-16.67%, promoted n=3 ROI=+13.74%, ΔROI(cal-raw)=+0.12% CI=-0.02%..+0.40%
- isotonic: vetoed n=48 ROI=+4.21%, promoted n=19 ROI=+14.24%, ΔROI(cal-raw)=+0.02% CI=-0.25%..+0.69%
- beta: vetoed n=5 ROI=-13.79%, promoted n=10 ROI=+16.20%, ΔROI(cal-raw)=+0.14% CI=+0.04%..+0.29%
- venn_abers: vetoed n=50 ROI=+4.40%, promoted n=19 ROI=+14.24%, ΔROI(cal-raw)=+0.00% CI=-0.27%..+0.66%
- logit_blend: vetoed n=50 ROI=-7.79%, promoted n=3 ROI=+9.89%, ΔROI(cal-raw)=+0.22% CI=-0.20%..+0.64%
- blend_platt: vetoed n=86 ROI=-4.84%, promoted n=3 ROI=+9.89%, ΔROI(cal-raw)=+0.21% CI=-0.41%..+0.76%
- blend_isotonic: vetoed n=130 ROI=-1.98%, promoted n=8 ROI=+12.76%, ΔROI(cal-raw)=+0.13% CI=-1.12%..+1.07%
- blend_beta: vetoed n=71 ROI=-6.25%, promoted n=3 ROI=+9.89%, ΔROI(cal-raw)=+0.23% CI=-0.29%..+0.78%
- blend_venn_abers: vetoed n=153 ROI=-4.16%, promoted n=10 ROI=+1.82%, ΔROI(cal-raw)=+0.30% CI=-0.88%..+1.26%

## 5. F3 validation (quote_time_log + results.jsonl, 20 ET dates)

F3 settled 61911 side-legs / 30964 tickers / 20 ET dates; analysis n=54251 (train 28269, test 25982, 10 test dates). Train 2026-12-03..2026-12-12, test 2026-12-13..2026-12-25.

| method | n | Brier | Log loss | ECE | mean p | hit | ΔBrier vs ask | p | ΔBrier vs mid | p |
|---|---|---|---|---|---|---|---|---|---|---|
**Subset all:**

| ask | 25982 | 0.1350 | 0.4318 | 0.0134 | 0.5243 | 0.5144 | NA | NA | NA | NA |
| mid | 25982 | 0.1349 | 0.4312 | 0.0073 | 0.5141 | 0.5144 | NA | NA | NA | NA |
| raw_cal | 25982 | 0.1369 | 0.4390 | 0.0109 | 0.5210 | 0.5144 | NA | NA | NA | NA |
| platt | 25982 | 0.1369 | 0.4388 | 0.0127 | 0.5165 | 0.5144 | 0.0019 | 0.0793 | 0.0020 | 0.0636 |
| isotonic | 25982 | 0.1370 | 0.4384 | 0.0068 | 0.5161 | 0.5144 | 0.0020 | 0.0742 | 0.0021 | 0.0598 |
| beta | 25982 | 0.1369 | 0.4388 | 0.0129 | 0.5165 | 0.5144 | 0.0019 | 0.0794 | 0.0020 | 0.0637 |
| logit_blend | 25982 | 0.1350 | 0.4319 | 0.0119 | 0.5243 | 0.5144 | -0.0000 | 0.6145 | 0.0001 | 0.0052 |
| blend_platt | 25982 | 0.1349 | 0.4315 | 0.0077 | 0.5147 | 0.5144 | -0.0001 | 0.0058 | 0.0000 | 0.2369 |
| blend_isotonic | 25982 | 0.1350 | 0.4328 | 0.0062 | 0.5151 | 0.5144 | -0.0000 | 0.6552 | 0.0001 | 0.0699 |
| blend_beta | 25982 | 0.1349 | 0.4314 | 0.0080 | 0.5148 | 0.5144 | -0.0001 | 0.0014 | 0.0000 | 0.5739 |

**Subset ask_ge_080:**

| ask | 9035 | 0.0984 | 0.3419 | 0.0093 | 0.8955 | 0.8862 | NA | NA | NA | NA |
| mid | 9035 | 0.0983 | 0.3412 | 0.0031 | 0.8849 | 0.8862 | NA | NA | NA | NA |
| raw_cal | 9035 | 0.0992 | 0.3460 | 0.0104 | 0.8882 | 0.8862 | NA | NA | NA | NA |
| platt | 9035 | 0.0994 | 0.3463 | 0.0143 | 0.8737 | 0.8862 | 0.0011 | 0.0291 | 0.0011 | 0.0126 |
| isotonic | 9035 | 0.0992 | 0.3456 | 0.0124 | 0.8738 | 0.8862 | 0.0009 | 0.0583 | 0.0009 | 0.0264 |
| beta | 9035 | 0.0994 | 0.3462 | 0.0144 | 0.8736 | 0.8862 | 0.0011 | 0.0290 | 0.0011 | 0.0125 |
| logit_blend | 9035 | 0.0984 | 0.3422 | 0.0106 | 0.8968 | 0.8862 | 0.0000 | 0.0113 | 0.0001 | 0.2172 |
| blend_platt | 9035 | 0.0983 | 0.3417 | 0.0075 | 0.8905 | 0.8862 | -0.0000 | 0.3267 | 0.0000 | 0.6234 |
| blend_isotonic | 9035 | 0.0983 | 0.3426 | 0.0042 | 0.8868 | 0.8862 | -0.0000 | 0.8079 | 0.0000 | 0.7036 |
| blend_beta | 9035 | 0.0983 | 0.3413 | 0.0036 | 0.8873 | 0.8862 | -0.0001 | 0.2007 | -0.0000 | 0.9150 |

## 6. Feature discovery (new candidate variables, WF OOS)

New variables from local box/quote tables: `spread_wide` and `late_quote` (market microstructure, quote_time_log); `box_l5_minutes` and `box_l5_minutes_cv` (prior-5-game NBA box-score minutes and minutes volatility, strictly earlier dates from `nba_box_player_games.parquet`). Incremental logistic calibration on logit(ask)+logit(cal_p)+feature vs base, expanding WF OOS. `late_quote` and `l5_minutes_cv` show no signal (all p>0.13); `spread_wide` has a small log-loss gain (BH q=0.017, Holm=0.108); `l5_minutes` has a tiny log-loss gain (delta=-7.9e-7, BH q=0.014, Holm=0.043, n=15,561, 8 test dates) but no Brier gain (p=0.142) and no ROI/selection is claimed.

| feature | family | subset | n | ΔBrier | p | ΔLL | p |
|---|---|---|---|---|---|---|---|
| spread_wide | MARKET_MICROSTRUCTURE | all | 25982 | -0.0000 | 0.0102 | NA | NA |
| spread_wide | MARKET_MICROSTRUCTURE | all | 25982 | NA | NA | -0.0001 | 0.0007 |
| spread_wide | MARKET_MICROSTRUCTURE | ask_ge_080 | 9035 | -0.0000 | 0.6749 | NA | NA |
| spread_wide | MARKET_MICROSTRUCTURE | ask_ge_080 | 9035 | NA | NA | -0.0001 | 0.4520 |
| late_quote | MARKET_MICROSTRUCTURE | all | 25982 | 0.0000 | 0.4950 | NA | NA |
| late_quote | MARKET_MICROSTRUCTURE | all | 25982 | NA | NA | 0.0000 | 0.5979 |
| late_quote | MARKET_MICROSTRUCTURE | ask_ge_080 | 9035 | 0.0000 | 0.8443 | NA | NA |
| late_quote | MARKET_MICROSTRUCTURE | ask_ge_080 | 9035 | NA | NA | -0.0000 | 0.3276 |
| l5_minutes | NBA_BOX_ROTATION | all | 15561 | -0.0000 | 0.1423 | NA | NA |
| l5_minutes | NBA_BOX_ROTATION | all | 15561 | NA | NA | -0.0000 | 0.0003 |
| l5_minutes | NBA_BOX_ROTATION | ask_ge_080 | 5316 | 0.0000 | 0.3103 | NA | NA |
| l5_minutes | NBA_BOX_ROTATION | ask_ge_080 | 5316 | NA | NA | 0.0000 | 0.3120 |
| l5_minutes_cv | NBA_BOX_ROTATION | all | 15561 | 0.0000 | 0.1324 | NA | NA |
| l5_minutes_cv | NBA_BOX_ROTATION | all | 15561 | NA | NA | 0.0000 | 0.1528 |
| l5_minutes_cv | NBA_BOX_ROTATION | ask_ge_080 | 5316 | 0.0000 | 0.3830 | NA | NA |
| l5_minutes_cv | NBA_BOX_ROTATION | ask_ge_080 | 5316 | NA | NA | 0.0000 | 0.4686 |

## 7. Multiplicity and gate

- **Multiple testing:** 165 cells with p-values: p<=0.05 37, BH q<=0.05 8, Holm<=0.05 3. Significant cells are primary isotonic/Venn-Abers Brier degradation vs ask in ask>=0.80, small F3 blend_beta/blend_platt metric differences vs ask/mid, and tiny F3 feature log-loss increments; none is a selection/ROI improvement. All cells and q/Holm values are in the JSON `multiple_testing.cells`.
- **EDGE gate checklist:** n>=50=True (n=1763); test ET dates>=15=False (n=9); positive ROI selection with CI lower>0=False; BH q<=0.05 any=True; Holm<=0.05 any=True; B1 book-close unavailable for Dec-2026 player props (Kalshi latest-pregame mid used as close proxy; results in F3 and primary mid columns).
- **Deployment fix evidence per method:** {"platt": {"brier_ok": false, "ll_ok": false, "sel_ok": false, "raw_roi": -0.01353068761744994, "cal_roi": -0.012327677438585118, "veto_roi": -0.16666666666666674, "n_vetoed": 11, "mid_ok": false}, "isotonic": {"brier_ok": false, "ll_ok": false, "sel_ok": false, "raw_roi": -0.01353068761744994, "cal_roi": -0.013373609485505077, "veto_roi": 0.042054335690360954, "n_vetoed": 48, "mid_ok": false}, "beta": {"brier_ok": false, "ll_ok": false, "sel_ok": false, "raw_roi": -0.01353068761744994, "cal_roi": -0.012153426314612035, "veto_roi": -0.13793103448275862, "n_vetoed": 5, "mid_ok": false}, "venn_abers": {"brier_ok": false, "ll_ok": false, "sel_ok": false, "raw_roi": -0.01353068761744994, "cal_roi": -0.013507418355093729, "veto_roi": 0.044014711116383866, "n_vetoed": 50, "mid_ok": false}, "logit_blend": {"brier_ok": false, "ll_ok": false, "sel_ok": true, "raw_roi": -0.01353068761744994, "cal_roi": -0.011366707441228556, "veto_roi": -0.0778937151176899, "n_vetoed": 50, "mid_ok": false}, "blend_platt": {"brier_ok": false, "ll_ok": false, "sel_ok": true, "raw_roi": -0.01353068761744994, "cal_roi": -0.011467483778748679, "veto_roi": -0.04839007485051208, "n_vetoed": 86, "mid_ok": false}, "blend_isotonic": {"brier_ok": false, "ll_ok": false, "sel_ok": true, "raw_roi": -0.01353068761744994, "cal_roi": -0.012252716602500206, "veto_roi": -0.019838838886009187, "n_vetoed": 130, "mid_ok": false}, "blend_beta": {"brier_ok": false, "ll_ok": false, "sel_ok": true, "raw_roi": -0.01353068761744994, "cal_roi": -0.01121594772547744, "veto_roi": -0.06250000000000006, "n_vetoed": 71, "mid_ok": false}, "blend_venn_abers": {"brier_ok": false, "ll_ok": false, "sel_ok": true, "raw_roi": -0.01353068761744994, "cal_roi": -0.010562959466361295, "veto_roi": -0.041600047537680034, "n_vetoed": 153, "mid_ok": false}}

## 8. Files and hygiene

- Script: `research/freebuff_runs/fbq841_ml_venn_abers_cal_p_real_ticket_legs.py`
- Metrics: `research/freebuff_runs/fbq841_ml_venn_abers_cal_p_real_ticket_legs.json`
- Report: `research/freebuff_runs/fbq841_ml_venn_abers_cal_p_real_ticket_legs.md`
- No OOS predictions CSV is kept because verdict is NO EDGE (kept only for EDGE/DEPLOYABLE FIX). No intermediate parquet/CSV dumps created. No existing git-tracked study report overwritten; no shared input parquet deleted or changed; no SQLite DB opened.

## 9. Five-line summary
1. Verdict NO EDGE; EDGE=False (test ET dates 9 < 15; no positive CI lower>0 selection); confidence high for Dec-2026 window.
2. Primary real ticket legs n=1763 (9 ET dates, spread<=0.05) train 1375 / test 1763; logged combo cal_p only 1870 rows (Dec 9 batch), filled from legs_all logged cal_p and documented cal_prob.
3. OOS calibration does not beat side_ask on primary real ticket legs (best delta Brier/LL >= 0 vs ask; isotonic/VA significantly worse in ask>=0.80); F3 blend_beta has a tiny log-loss gain vs ask (delta=-0.00047, Holm=0.024) but does not replicate on primary and gives no ROI proof.
4. Builder floor selection raw ROI=-1.35%; calibrated selection improves at best to -1.06%; all negative and not deployable.
5. F3 validation n=54251 (20 ET dates) confirms market dominance; l5_minutes has a tiny Holm-significant F3 log-loss increment (no Brier/ROI gain), no deployable feature; no maker/SQLite/bets used.
