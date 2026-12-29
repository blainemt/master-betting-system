# FBQ-917 — Fee-inclusive target multiplier: leg-price mix choice for fixed 100x/1000x payout (child of FBQ-880 branch 1)

Research only. No bets, no RFQs, no trading API calls, no DB writes, no live/model changes, no git commit/push. Read-only shared inputs; new files only inside `research/freebuff_runs/`. ET slate dates (`game_start_utc` -> America/New_York). Cutoff `slate_date <= 2026-12-27`. Generated: 2026-12-29T02:01:08.734234+00:00

## Verdict — NO EDGE

- **Verdict: NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`). Confidence: high against EDGE (all OOS fee-adjusted ROI negative, 14 test ET dates <15 gate, no B1/mid model win); moderate on the drag-mix conclusion (band means noisy on 8 train dates; train/test ranking flips).
- **Strongest counterargument first:** Penalty differences are within noise and the train-selected mix overfits: train optimizer picks {'45-55': 6, '75-85': 2} for 100x (8 legs) and {'45-55': 10} for 1000x (10 legs) on 10c bands; per-leg overpay ranking is unstable train->test, every fee-adjusted OOS ticket ROI is negative, the $0.01 ceil combo fee caps 1-contract 100x/1000x net multipliers near 50x/91x so fee-inclusive targets need fee amortization, and the fixed F3 test window has only 14 ET dates (<15 EDGE gate).

## 1. Data audit, split and guardrails

- **Primary real-Kalshi F3 panel:** `research/model_continuous/quote_time_log/log/*.parquet` latest pregame snapshot per ticker+side (`min minutes_to_tip`), `pregame=true`, `ask_valid=true`, `minutes_to_tip>0`; `game_start_utc` -> America/New_York ET `slate_date`; settled by `results.jsonl`; cutoff `slate_date <= 2026-12-27`; core sports. **67,455 settled side-legs / 22 ET dates (2026-12-03..2026-12-27)**; sports {'NBA': 31199, 'NCAAB': 24349, 'NHL': 5106}. F3 coverage gate (>=15 ET dates and >=23k settled legs): **True**.
- **Analysis universe (spread<=0.05, ask 0.05..0.99):** **60,654** side-legs; **train** 21,843 legs / 8 ET dates (2026-12-03..2026-12-10); **test** 38,811 legs / 14 ET dates (2026-12-11..2026-12-27). Train/test game overlap = 0; Nov 28-29 rows = 0. **F3 test has 14 ET dates -> >=15-date EDGE gate: False.**
- **Historical real-vig panel:** `research/runpod_gpu/batch03_build/data/fs_parlay_legs.parquet`, `price_source==consensus_main` only: **146,287 NBA legs / 472 dates / seasons {'2024-25': 50028, '2023-24': 49163, '2025-26': 47096}**; `translated_main_fair` rows used = **0**. Walk-forward: test 2024-25 (train 2023-24), test 2025-26 (train 2023-24..2024-25).
- **Feature inputs:** `batch19_build/data/nba_box_player_games.parquet` (local box) and `nba_games.parquet`; all feature values use strictly prior ET game dates; no current-game score or post-tip data are used.
- **Guardrails (CoS-064):** (1) real Kalshi asks only; `translated_main_fair` used = **0**; real-vig `consensus_main` only for historical; exact taker fee `ceil(0.07*p*(1-p)*100)/100` per 1-contract ticket; spread <= 0.05; DNP/void excluded (only settled yes/no). (2) ET slate-date joins only (no UTC timestamp slicing); full multi-date `quote_time_log` + `results.jsonl` F3 panel used. (3) No maker-ROI claim, so no maker fill simulator / SQLite was needed; no SQLite DB opened. No bets/RFQs/API calls/secrets; no naive independent product used as an SGP price baseline; no nth-root smear; no git push.

## 2. Realized hit-minus-ask by ask band (train, clustered CIs)

Game-equal weights (`w=1/legs_in_game`); `overpay = ask - hit`; 95% CIs from cluster bootstrap closing games (`game_ci`) or ET dates (`date_ci`). `log_eff = log(hit)/log(ask)`; lower `log_eff` means lower relative hit decay per unit log-price (the optimizer objective). `roi = (hit - ask - exact_fee)/ask` per leg.

**Train 10-cent bands (8 ET dates, 394 games):**

| band | n | games | ask | hit | ask-hit | date CI overpay | game CI overpay | rel overpay | log_eff | half-spread | ROI/leg |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 05-15 | 4,261 | 390 | 0.099 | 0.090 | 0.0087 | [0.0035, 0.0167] | [-0.0052, 0.0230] | 0.0947 | 1.0399 | 0.0118 | -20.29% |
| 15-25 | 3,276 | 389 | 0.189 | 0.158 | 0.0306 | [0.0153, 0.0569] | [0.0125, 0.0477] | 0.1635 | 1.1063 | 0.0099 | -24.66% |
| 25-35 | 2,125 | 386 | 0.289 | 0.276 | 0.0128 | [-0.0141, 0.0334] | [-0.0152, 0.0383] | 0.0456 | 1.0365 | 0.0075 | -11.54% |
| 35-45 | 672 | 276 | 0.389 | 0.382 | 0.0070 | [-0.0713, 0.0925] | [-0.0508, 0.0600] | 0.0156 | 1.0192 | 0.0072 | -6.73% |
| 45-55 | 267 | 110 | 0.494 | 0.534 | -0.0404 | [-0.0878, 0.0171] | [-0.0758, -0.0093] | -0.0921 | 0.8885 | 0.0061 | +5.15% |
| 55-65 | 485 | 246 | 0.604 | 0.574 | 0.0307 | [-0.0442, 0.0895] | [-0.0290, 0.0932] | 0.0561 | 1.1036 | 0.0071 | -8.93% |
| 65-75 | 1,758 | 378 | 0.704 | 0.704 | 0.0003 | [-0.0199, 0.0246] | [-0.0278, 0.0297] | 0.0013 | 1.0013 | 0.0070 | -2.97% |
| 75-85 | 2,655 | 389 | 0.799 | 0.806 | -0.0073 | [-0.0198, 0.0059] | [-0.0284, 0.0137] | -0.0090 | 0.9597 | 0.0087 | -1.32% |
| 85-95 | 4,477 | 387 | 0.898 | 0.888 | 0.0096 | [-0.0048, 0.0205] | [-0.0051, 0.0247] | 0.0103 | 1.0998 | 0.0108 | -2.15% |
| 95-100 | 1,867 | 365 | 0.972 | 0.962 | 0.0094 | [0.0028, 0.0172] | [-0.0016, 0.0230] | 0.0096 | 1.3366 | 0.0135 | -1.99% |

**Test 10-cent bands (14 ET dates, 578 games):**

| band | n | games | ask | hit | ask-hit | date CI overpay | game CI overpay | rel overpay | log_eff | half-spread | ROI/leg |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 05-15 | 7,261 | 548 | 0.099 | 0.088 | 0.0109 | [-0.0009, 0.0226] | [-0.0005, 0.0220] | 0.1205 | 1.0505 | 0.0114 | -22.90% |
| 15-25 | 5,858 | 563 | 0.191 | 0.175 | 0.0166 | [-0.0017, 0.0385] | [-0.0021, 0.0344] | 0.0836 | 1.0549 | 0.0112 | -16.85% |
| 25-35 | 3,734 | 555 | 0.291 | 0.270 | 0.0211 | [0.0058, 0.0378] | [-0.0056, 0.0466] | 0.0697 | 1.0608 | 0.0104 | -13.90% |
| 35-45 | 1,219 | 468 | 0.393 | 0.368 | 0.0245 | [-0.0042, 0.0574] | [-0.0136, 0.0662] | 0.0578 | 1.0690 | 0.0098 | -10.90% |
| 45-55 | 684 | 263 | 0.493 | 0.481 | 0.0125 | [-0.0026, 0.0250] | [-0.0111, 0.0356] | 0.0240 | 1.0364 | 0.0072 | -6.47% |
| 55-65 | 962 | 424 | 0.599 | 0.617 | -0.0186 | [-0.0566, 0.0135] | [-0.0581, 0.0188] | -0.0322 | 0.9403 | 0.0089 | -0.12% |
| 65-75 | 2,866 | 542 | 0.703 | 0.703 | -0.0002 | [-0.0253, 0.0281] | [-0.0270, 0.0284] | -0.0002 | 0.9993 | 0.0099 | -2.83% |
| 75-85 | 5,087 | 559 | 0.798 | 0.791 | 0.0077 | [-0.0068, 0.0280] | [-0.0143, 0.0284] | 0.0092 | 1.0430 | 0.0105 | -3.16% |
| 85-95 | 7,800 | 555 | 0.898 | 0.892 | 0.0067 | [-0.0066, 0.0163] | [-0.0059, 0.0196] | 0.0075 | 1.0695 | 0.0110 | -1.86% |
| 95-100 | 3,340 | 533 | 0.973 | 0.966 | 0.0073 | [-0.0004, 0.0157] | [-0.0009, 0.0153] | 0.0077 | 1.2778 | 0.0122 | -1.79% |

**Train 5-cent band detail (full mapping; optimizer sensitivity uses these in JSON):**

| band | n | games | ask | hit | ask-hit | date CI overpay | game CI overpay | rel overpay | log_eff | ROI/leg |
|---|---|---|---|---|---|---|---|---|---|---|
| 05-10 | 1,825 | 381 | 0.076 | 0.073 | 0.0027 | [-0.0042, 0.0132] | [-0.0147, 0.0182] | 0.0578 | 1.0142 | -19.32% |
| 10-15 | 2,866 | 387 | 0.124 | 0.105 | 0.0187 | [0.0114, 0.0300] | [0.0023, 0.0324] | 0.1531 | 1.0784 | -23.56% |
| 15-20 | 1,479 | 372 | 0.173 | 0.149 | 0.0240 | [-0.0010, 0.0625] | [0.0041, 0.0450] | 0.1353 | 1.0851 | -21.63% |
| 20-25 | 1,367 | 373 | 0.220 | 0.187 | 0.0329 | [0.0124, 0.0576] | [0.0058, 0.0593] | 0.1462 | 1.1071 | -23.76% |
| 25-30 | 1,237 | 349 | 0.270 | 0.261 | 0.0090 | [-0.0280, 0.0371] | [-0.0256, 0.0397] | 0.0361 | 1.0259 | -11.04% |
| 30-35 | 999 | 318 | 0.322 | 0.306 | 0.0155 | [-0.0154, 0.0462] | [-0.0202, 0.0492] | 0.0506 | 1.0436 | -11.29% |
| 35-40 | 333 | 187 | 0.375 | 0.384 | -0.0094 | [-0.0910, 0.0628] | [-0.0713, 0.0518] | -0.0262 | 0.9748 | -2.72% |
| 40-45 | 228 | 159 | 0.417 | 0.387 | 0.0298 | [-0.0904, 0.1656] | [-0.0693, 0.1206] | 0.0737 | 1.0847 | -12.17% |
| 45-50 | 130 | 93 | 0.468 | 0.581 | -0.1127 | [-0.2215, 0.0111] | [-0.1983, -0.0304] | -0.2434 | 0.7159 | +20.07% |
| 50-55 | 137 | 77 | 0.519 | 0.488 | 0.0311 | [-0.0046, 0.0788] | [-0.0314, 0.0836] | 0.0579 | 1.0944 | -9.64% |
| 55-60 | 217 | 143 | 0.578 | 0.499 | 0.0797 | [-0.0071, 0.1553] | [-0.0034, 0.1546] | 0.1416 | 1.2706 | -17.62% |
| 60-65 | 364 | 201 | 0.631 | 0.639 | -0.0075 | [-0.0918, 0.0748] | [-0.0819, 0.0674] | -0.0114 | 0.9743 | -2.03% |
| 65-70 | 697 | 277 | 0.682 | 0.672 | 0.0100 | [-0.0196, 0.0402] | [-0.0347, 0.0546] | 0.0151 | 1.0386 | -4.45% |
| 70-75 | 1,207 | 342 | 0.732 | 0.741 | -0.0096 | [-0.0361, 0.0247] | [-0.0409, 0.0238] | -0.0128 | 0.9583 | -1.46% |
| 75-80 | 928 | 312 | 0.775 | 0.771 | 0.0041 | [-0.0227, 0.0386] | [-0.0285, 0.0416] | 0.0055 | 1.0210 | -3.13% |
| 80-85 | 1,889 | 385 | 0.827 | 0.841 | -0.0132 | [-0.0404, 0.0074] | [-0.0329, 0.0074] | -0.0161 | 0.9162 | -0.14% |
| 85-90 | 2,170 | 387 | 0.880 | 0.873 | 0.0073 | [-0.0188, 0.0248] | [-0.0091, 0.0267] | 0.0082 | 1.0655 | -1.96% |
| 90-95 | 2,339 | 387 | 0.930 | 0.913 | 0.0166 | [0.0098, 0.0207] | [0.0023, 0.0323] | 0.0178 | 1.2479 | -2.86% |
| 95-100 | 1,431 | 341 | 0.977 | 0.969 | 0.0077 | [-0.0047, 0.0193] | [-0.0040, 0.0217] | 0.0079 | 1.3432 | -1.81% |

- **Train->test band stability (10c bands):** Pearson/rank correlation of `log_eff` = 0.697 / 0.442; overpay = -0.228 / -0.127; train-best log_eff band = 45-55, test-best = 55-65. Rankings flip OOS.

## 3. Fee-inclusive target multiplier definitions and frozen optimizer mixes

- **1-contract exact-ceil fee floor:** 1-contract exact ceil fee is $0.01 on any ticket product ask A in (0,~0.14]; gross 100x A=0.01 costs C=0.02 -> max net 50x; gross 1000x A=0.001 costs C=0.011 -> max net ~90.9x. Fixed **gross** 100x/1000x single-contract cells are therefore labeled `single` and do not achieve net 100x/1000x.
- **Primary fee-inclusive target (`batch100`):** exact order fee for N=100 contracts `ceil(0.07*N*A*(1-A)*100)/100 / N`; solve `A + fee = 1/M`. Targets: 100x A=0.00930, C=0.01000 (net 100.0x); 1000x A=0.00090, C=0.00100 (net 1000.0x).
- **Optimizer (fit on F3 train only, then frozen):** eligible 10-cent bands with n>=200 and games>=30; for each integer mix of 1 or 2 bands with total legs <=50 and |log(product ask) - log(A_target)| <= 0.12, minimize total relative drag `sum k_b log(ask_b/hit_b)` at exact target; ties by fewer legs then product error. Expected ticket hit probability at exact target `p = A_target * prod(hit_b/ask_b)^k`; drag = `C_target - p`; ROI = `(p - C_target)/C_target`. Naive cells: mid 35-65c only, high 85-95c only, 50/50 mid/high (parent frontier analogy), and analytic all-band random (price-matched placebo target).

| cell | A_target | C_target | fee | net mult | frozen optimizer mix (band x legs) | k | train p_exact | train ROI | train drag/L | logA err | top1 alt |
|---|---|---|---|---|---|---|---|---|---|---|---|
| M100_batch100 | 0.00930 | 0.01000 | 0.0007 | 100.0 | 45-55x6,75-85x2 | 8 | 0.01519 | +51.86% | -0.00113 | 0.0059 | {'45-55': 6, '75-85': 2} |
| M100_single | 0.01000 | 0.02000 | 0.0100 | 50.0 | 45-55x6,75-85x2 | 8 | 0.01633 | -18.36% | 0.00094 | 0.0785 | {'45-55': 6, '75-85': 2} |
| M1000_batch100 | 0.00090 | 0.00100 | 0.0001 | 1000.0 | 45-55x10 | 10 | 0.00198 | +97.71% | -0.00014 | 0.0434 | {'45-55': 10} |
| M1000_single | 0.00100 | 0.01100 | 0.0100 | 90.9 | 45-55x9,75-85x3 | 12 | 0.00209 | -81.03% | 0.00198 | 0.1177 | {'45-55': 9, '75-85': 3} |

## 4. F3 test results (14 ET dates, 2026-12-11..2026-12-27)

Analytic exact-target metrics hold the fee-inclusive target cost fixed and propagate test band means; `roi_exact` = `(p_exact - C_target)/C_target`; `roi_act` uses realized band mean asks product. CIs are 95% cluster bootstraps (600-800 draws) over ET dates and games. Every cell is paired against the analytic all-band placebo at the same target.

| cell | builder | mix | k | A_actual | C_actual | p_exact | ROI exact | ROI date CI | ROI game CI | ROI actual | drag/L | vs placebo dROI [date CI] | p |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| M100_batch100 | optimizer | 45-55x6,75-85x2 | 8 | 0.00919 | 0.00989 | 0.00782 | -21.84% | [-34.59%, -5.21%] | [-41.98%, +3.38%] | -21.91% | 0.00047 | -3.83% [-16.41%, +11.50%] | 0.6300 |
| M100_batch100 | naive_mid_only | midx7 | 7 | 0.00681 | 0.00731 | 0.00846 | -15.45% | [-21.31%, -10.67%] | [-24.68%, -4.92%] | -15.30% | 0.00034 | +2.56% [-4.68%, +9.38%] | 0.5050 |
| M100_batch100 | naive_high_only | highx46 | 46 | 0.00930 | 0.01000 | 0.00600 | -40.02% | [-63.49%, +14.52%] | [-68.01%, +11.20%] | -40.02% | 0.00087 | -22.01% [-46.24%, +33.88%] | 0.3375 |
| M100_batch100 | naive_mid_high_50 | midx6,highx5 | 11 | 0.00835 | 0.00895 | 0.00817 | -18.28% | [-25.35%, -9.51%] | [-27.69%, -8.14%] | -18.02% | 0.00040 | -0.27% [-8.71%, +10.38%] | 0.9650 |
| M100_batch100 | placebo_analytic | allx7 | 7 | 0.01415 | 0.01515 | 0.00820 | -18.01% | [-20.36%, -16.16%] | [-18.75%, -17.26%] | -17.66% | 0.00039 | n/a | n/a |
| M100_batch100 | optimizer_5c | 15x25 | 25 | 0.00863 | 0.00923 | 0.00629 | -37.11% | [-67.39%, +12.12%] | [-75.79%, +23.60%] | -36.77% | 0.00081 | n/a | n/a |
| M100_single | optimizer | 45-55x6,75-85x2 | 8 | 0.00919 | 0.01919 | 0.00840 | -57.98% | [-64.84%, -49.04%] | [-68.81%, -44.42%] | -59.76% | 0.00296 | -2.06% [-8.82%, +6.18%] | 0.6300 |
| M100_single | naive_mid_only | midx6 | 6 | 0.01389 | 0.02389 | 0.00922 | -53.92% | [-56.67%, -51.69%] | [-58.27%, -49.04%] | -46.41% | 0.00276 | +2.00% [-1.48%, +5.33%] | 0.2925 |
| M100_single | naive_high_only | highx45 | 45 | 0.01029 | 0.02029 | 0.00651 | -67.45% | [-79.97%, -38.71%] | [-82.40%, -40.45%] | -66.97% | 0.00345 | -11.53% [-24.46%, +17.94%] | 0.3400 |
| M100_single | naive_mid_high_50 | midx6,highx5 | 11 | 0.00835 | 0.01835 | 0.00879 | -56.06% | [-59.86%, -51.35%] | [-61.13%, -50.61%] | -60.00% | 0.00287 | -0.14% [-4.68%, +5.58%] | 0.9650 |
| M100_single | placebo_analytic | allx7 | 7 | 0.01415 | 0.02415 | 0.00882 | -55.92% | [-57.18%, -54.93%] | [-56.32%, -55.51%] | -48.34% | 0.00286 | n/a | n/a |
| M100_single | optimizer_5c | 15x24 | 24 | 0.01044 | 0.02044 | 0.00687 | -65.65% | [-81.72%, -40.17%] | [-86.26%, -34.30%] | -64.91% | 0.00336 | n/a | n/a |
| M1000_batch100 | optimizer | 45-55x10 | 10 | 0.00085 | 0.00095 | 0.00070 | -30.43% | [-46.48%, -5.17%] | [-57.42%, +12.39%] | -30.80% | 0.00004 | -4.26% [-19.48%, +20.23%] | 0.7150 |
| M1000_batch100 | naive_mid_only | midx10 | 10 | 0.00080 | 0.00090 | 0.00079 | -21.45% | [-29.11%, -15.03%] | [-33.41%, -7.10%] | -22.39% | 0.00003 | +4.72% [-4.86%, +14.00%] | 0.3425 |
| M1000_batch100 | naive_high_only | highx69 | 69 | 0.00090 | 0.00100 | 0.00047 | -53.39% | [-77.86%, +22.99%] | [-81.85%, +17.67%] | -53.41% | 0.00008 | -27.22% [-53.31%, +51.05%] | 0.3450 |
| M1000_batch100 | naive_mid_high_50 | highx9,midx8 | 17 | 0.00134 | 0.00144 | 0.00074 | -25.92% | [-35.39%, -12.56%] | [-38.31%, -12.22%] | -23.41% | 0.00004 | +0.25% [-11.17%, +16.00%] | 0.9675 |
| M1000_batch100 | placebo_analytic | allx11 | 11 | 0.00124 | 0.00134 | 0.00074 | -26.17% | [-29.47%, -23.54%] | [-27.21%, -25.10%] | -24.08% | 0.00004 | n/a | n/a |
| M1000_batch100 | optimizer_5c | 15x37 | 37 | 0.00088 | 0.00098 | 0.00050 | -49.55% | [-80.92%, +18.69%] | [-87.72%, +37.12%] | -49.66% | 0.00007 | n/a | n/a |
| M1000_single | optimizer | 45-55x9,75-85x3 | 12 | 0.00088 | 0.01088 | 0.00077 | -93.00% | [-94.64%, -90.65%] | [-95.52%, -89.35%] | -93.76% | 0.00227 | -0.45% [-2.05%, +1.71%] | 0.6800 |
| M1000_single | naive_mid_only | midx10 | 10 | 0.00080 | 0.01080 | 0.00087 | -92.07% | [-92.84%, -91.42%] | [-93.27%, -90.62%] | -93.52% | 0.00225 | +0.48% [-0.49%, +1.41%] | 0.3425 |
| M1000_single | naive_high_only | highx68 | 68 | 0.00099 | 0.01099 | 0.00052 | -95.25% | [-97.72%, -87.63%] | [-98.12%, -88.16%] | -95.28% | 0.00232 | -2.70% [-5.34%, +5.10%] | 0.3475 |
| M1000_single | naive_mid_high_50 | highx9,midx8 | 17 | 0.00134 | 0.01134 | 0.00082 | -92.52% | [-93.47%, -91.17%] | [-93.77%, -91.13%] | -90.29% | 0.00226 | +0.03% [-1.13%, +1.62%] | 0.9675 |
| M1000_single | placebo_analytic | allx11 | 11 | 0.00124 | 0.01124 | 0.00082 | -92.54% | [-92.88%, -92.28%] | [-92.65%, -92.43%] | -90.94% | 0.00226 | n/a | n/a |
| M1000_single | optimizer_5c | 15x37 | 37 | 0.00088 | 0.01088 | 0.00056 | -94.90% | [-98.07%, -88.01%] | [-98.76%, -86.15%] | -95.46% | 0.00231 | n/a | n/a |

**Empirical realized tickets (single-ET-date tickets, distinct games/entities, one leg per game; 150 tickets/eligible date):** Binary all-hit realization at 100x/1000x has few expected wins in 1500-1950 tickets (often 0-15 wins), so its ROI is a check only; the analytic exact-target metrics above are primary. `mean logA dev` shows how far the frozen leg counts land from the target product on test asks (price drift).

| cell | builder | n tickets | dates | skipped dates | mean A | mean logA dev | ROI | ROI date CI | ROI game CI (Poisson) | drag/L | vs placebo empirical dROI [date CI] |
|---|---|---|---|---|---|---|---|---|---|---|---|
| M100_batch100 | placebo | 1950 | 13 | 1 | 0.00932 | -0.0015 | -12.12% | [-61.30%, +38.39%] | [-29.50%, +3.52%] | 0.00029 | n/a |
| M100_batch100 | optimizer | 1800 | 12 | 2 | 0.00862 | -0.0888 | -70.83% | [-92.78%, -44.59%] | [-80.47%, -60.42%] | 0.00139 | -58.71% [-106.86%, -11.97%] p=0.0160 |
| M100_batch100 | naive_mid_only | 1950 | 13 | 1 | 0.00547 | -0.6930 | -76.54% | [-93.89%, -54.90%] | n/a | 0.00076 | -64.42% [-113.79%, -18.66%] p=0.0040 |
| M100_batch100 | naive_high_only | 900 | 6 | 8 | 0.00928 | -0.0382 | -78.17% | [-100.00%, -49.08%] | n/a | 0.00170 | -66.05% [-125.56%, -0.68%] p=0.0480 |
| M100_batch100 | naive_mid_high_50 | 1950 | 13 | 1 | 0.00693 | -0.4429 | -16.02% | [-73.97%, +48.11%] | n/a | 0.00044 | -3.89% [-67.42%, +54.93%] p=0.9960 |
| M100_batch100 | optimizer_5c | 0 | 0 | 14 | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| M100_single | placebo | 1950 | 13 | 1 | 0.01006 | 0.0021 | -59.41% | [-74.13%, -42.04%] | [-65.10%, -51.52%] | 0.00303 | n/a |
| M100_single | optimizer | 1800 | 12 | 2 | 0.00866 | -0.1571 | -80.08% | [-97.14%, -59.06%] | [-86.32%, -73.72%] | 0.00370 | -20.66% [-37.05%, -3.25%] p=0.0280 |
| M100_single | naive_mid_only | 1950 | 13 | 1 | 0.01185 | 0.0317 | -65.66% | [-85.29%, -44.86%] | n/a | 0.00360 | -6.24% [-26.20%, +12.32%] p=0.5560 |
| M100_single | naive_high_only | 900 | 6 | 8 | 0.01018 | -0.0179 | -94.98% | [-100.00%, -84.93%] | n/a | 0.00490 | -35.56% [-55.01%, -13.15%] p=0.0040 |
| M100_single | naive_mid_high_50 | 1950 | 13 | 1 | 0.00699 | -0.4988 | -75.99% | [-91.57%, -58.96%] | n/a | 0.00303 | -16.58% [-31.88%, +1.63%] p=0.0760 |
| M100_single | optimizer_5c | 0 | 0 | 14 | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| M1000_batch100 | placebo | 1950 | 13 | 1 | 0.00090 | -0.0085 | +5.22% | [-100.00%, +149.42%] | [-32.87%, +53.54%] | -0.00000 | n/a |
| M1000_batch100 | optimizer | 1500 | 10 | 4 | 0.00078 | -0.1588 | -24.83% | [-100.00%, +150.56%] | [-68.64%, +30.84%] | 0.00003 | -30.06% [-249.42%, +192.41%] p=0.8840 |
| M1000_batch100 | naive_mid_only | 1950 | 13 | 1 | 0.00060 | -0.6367 | -100.00% | [-100.00%, -100.00%] | n/a | 0.00010 | -105.22% [-265.49%, +0.00%] p=0.2600 |
| M1000_batch100 | naive_high_only | 300 | 2 | 12 | 0.00107 | 0.1289 | -100.00% | [-100.00%, +0.00%] | n/a | 0.00018 | -105.22% [-265.49%, +100.00%] p=0.3400 |
| M1000_batch100 | naive_mid_high_50 | 1400 | 12 | 2 | 0.00104 | -0.0349 | -100.00% | [-100.00%, -100.00%] | n/a | 0.00018 | -105.22% [-265.49%, +0.00%] p=0.2600 |
| M1000_batch100 | optimizer_5c | 0 | 0 | 14 | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| M1000_single | placebo | 1950 | 13 | 1 | 0.00100 | -0.0062 | -95.32% | [-100.00%, -84.78%] | [-97.64%, -92.57%] | 0.00232 | n/a |
| M1000_single | optimizer | 1500 | 10 | 4 | 0.00082 | -0.2208 | -87.47% | [-100.00%, -71.52%] | [-91.63%, -82.60%] | 0.00210 | +7.85% [-9.77%, +26.86%] p=0.4680 |
| M1000_single | naive_mid_only | 1950 | 13 | 1 | 0.00060 | -0.7635 | -90.40% | [-100.00%, -75.99%] | n/a | 0.00211 | +4.92% [+0.00%, +14.69%] p=0.2400 |
| M1000_single | naive_high_only | 300 | 2 | 12 | 0.00117 | 0.1197 | -100.00% | [-100.00%, +0.00%] | n/a | 0.00249 | -4.68% [-14.04%, +100.00%] p=0.9160 |
| M1000_single | naive_mid_high_50 | 1411 | 12 | 2 | 0.00110 | -0.0818 | -80.38% | [-97.77%, -58.36%] | n/a | 0.00200 | +14.94% [-7.03%, +41.42%] p=0.2160 |
| M1000_single | optimizer_5c | 0 | 0 | 14 | n/a | n/a | n/a | n/a | n/a | n/a | n/a |

## 5. Historical real-vig walk-forward (consensus_main NBA)

Historical `consensus_main` covers at most 6 games per ET date (median 3), so single-date distinct-game empirical tickets with k>=7 cannot be formed; historical tests use analytic per-date product metrics (date- and game-clustered CIs). Cells whose test band has n<100 or games<20 are marked skipped (notably sparse 85-95c).
| season | cell | builder | mix | k | ROI analytic | ROI date CI | ROI game CI | vs placebo dROI | p | ROI empirical | emp n |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 2024-25 | M100_batch100 | optimizer | 55-65x8,65-75x1 |  | -44.33% | [-50.74%, -37.15%] | [-50.24%, -37.69%] | -0.0287 | 0.4486 | n/a | n/a |
| 2024-25 | M100_batch100 | naive_mid_only | midx7 |  | -41.91% | [-42.59%, -41.21%] | [-42.71%, -41.17%] | -0.0045 | 0.2229 | n/a | n/a |
| 2024-25 | M100_batch100 | placebo_analytic | allx7 |  | -41.47% | [-41.52%, -41.41%] | [-41.50%, -41.43%] | n/a | n/a | n/a | n/a |
| 2024-25 | M100_single | optimizer | 55-65x7,65-75x2 |  | -69.57% | [-72.95%, -65.76%] | [-72.76%, -66.05%] | -0.0104 | 0.5886 | n/a | n/a |
| 2024-25 | M100_single | naive_mid_only | midx7 |  | -68.77% | [-69.13%, -68.39%] | [-69.20%, -68.37%] | -0.0024 | 0.2229 | n/a | n/a |
| 2024-25 | M100_single | placebo_analytic | allx7 |  | -68.53% | [-68.56%, -68.50%] | [-68.55%, -68.51%] | n/a | n/a | n/a | n/a |
| 2024-25 | M1000_batch100 | optimizer | 55-65x13 |  | -58.14% | [-65.73%, -48.82%] | [-65.95%, -50.05%] | -0.0161 | 0.7343 | n/a | n/a |
| 2024-25 | M1000_batch100 | naive_mid_only | midx11 |  | -57.04% | [-57.83%, -56.22%] | [-57.96%, -56.17%] | -0.0052 | 0.2229 | n/a | n/a |
| 2024-25 | M1000_batch100 | placebo_analytic | allx11 |  | -56.52% | [-56.58%, -56.46%] | [-56.57%, -56.48%] | n/a | n/a | n/a | n/a |
| 2024-25 | M1000_single | optimizer | 55-65x12,65-75x1 |  | -95.70% | [-96.41%, -94.83%] | [-96.38%, -94.92%] | -0.0009 | 0.8429 | n/a | n/a |
| 2024-25 | M1000_single | naive_mid_only | midx11 |  | -95.66% | [-95.74%, -95.58%] | [-95.75%, -95.57%] | -0.0005 | 0.2229 | n/a | n/a |
| 2024-25 | M1000_single | placebo_analytic | allx11 |  | -95.61% | [-95.61%, -95.60%] | [-95.61%, -95.60%] | n/a | n/a | n/a | n/a |
| 2025-26 | M100_batch100 | optimizer | 55-65x8,65-75x1 |  | -43.59% | [-49.98%, -36.54%] | [-50.44%, -36.42%] | -0.0221 | 0.5514 | n/a | n/a |
| 2025-26 | M100_batch100 | naive_mid_only | midx7 |  | -41.77% | [-42.54%, -41.08%] | [-42.52%, -41.01%] | -0.0039 | 0.2743 | n/a | n/a |
| 2025-26 | M100_batch100 | placebo_analytic | allx7 |  | -41.38% | [-41.44%, -41.33%] | [-41.42%, -41.35%] | n/a | n/a | n/a | n/a |
| 2025-26 | M100_single | optimizer | 55-65x7,65-75x2 |  | -69.45% | [-73.07%, -65.56%] | [-72.91%, -65.80%] | -0.0096 | 0.6571 | n/a | n/a |
| 2025-26 | M100_single | naive_mid_only | midx7 |  | -68.70% | [-69.11%, -68.32%] | [-69.10%, -68.28%] | -0.0021 | 0.2743 | n/a | n/a |
| 2025-26 | M100_single | placebo_analytic | allx7 |  | -68.48% | [-68.51%, -68.45%] | [-68.51%, -68.47%] | n/a | n/a | n/a | n/a |
| 2025-26 | M1000_batch100 | optimizer | 55-65x13 |  | -56.74% | [-63.99%, -47.57%] | [-64.76%, -47.15%] | -0.0032 | 0.9486 | n/a | n/a |
| 2025-26 | M1000_batch100 | naive_mid_only | midx11 |  | -56.88% | [-57.77%, -56.07%] | [-57.74%, -55.99%] | -0.0046 | 0.2743 | n/a | n/a |
| 2025-26 | M1000_batch100 | placebo_analytic | allx11 |  | -56.42% | [-56.49%, -56.36%] | [-56.47%, -56.38%] | n/a | n/a | n/a | n/a |
| 2025-26 | M1000_single | optimizer | 55-65x12,65-75x1 |  | -95.60% | [-96.30%, -94.75%] | [-96.37%, -94.70%] | -0.0000 | 0.9714 | n/a | n/a |
| 2025-26 | M1000_single | naive_mid_only | midx11 |  | -95.64% | [-95.73%, -95.56%] | [-95.73%, -95.55%] | -0.0005 | 0.2743 | n/a | n/a |
| 2025-26 | M1000_single | placebo_analytic | allx11 |  | -95.60% | [-95.60%, -95.59%] | [-95.60%, -95.59%] | n/a | n/a | n/a | n/a |

## 6. Feature discovery (4 new candidates, strict WF OOS, BH/Holm)

New candidates built from local `nba_box_player_games.parquet` + `nba_games.parquet` with strictly prior ET game dates: ['player_starter_share_5', 'player_minutes_trend_5', 'opp_def_pts_allowed_5', 'player_pts_share_5'].
| feature | nonnull | coverage frac (all valid) | mean | p10 | p90 |
|---|---|---|---|---|---|
| player_starter_share_5 | 30694 | 0.506 | 0.7059 | 0.0000 | 1.0000 |
| player_minutes_trend_5 | 29919 | 0.493 | 0.5021 | -4.1333 | 5.2000 |
| opp_def_pts_allowed_5 | 28102 | 0.463 | 111.6328 | 104.2000 | 118.8000 |
| player_pts_share_5 | 30694 | 0.506 | 0.1321 | 0.0673 | 0.2078 |

- WF calibration tests: 120 (schemes expanding/fixed, samples all/mid/high, metrics vs recalibrated logit(ask) base and ask/mid). Selection ROI tests: 24. Smallest p examples below.

| scheme | feature | sample | metric | n | dates | mean delta | t_date | p |
|---|---|---|---|---|---|---|---|---|
| fixed | player_starter_share_5 | all | logloss_base | 22204 | 12 | -0.00000 | -4.50 | 0.0009 |
| expanding | player_pts_share_5 | all | brier_mid | 22204 | 12 | 0.00008 | 3.65 | 0.0038 |
| expanding | player_starter_share_5 | all | brier_mid | 22204 | 12 | 0.00008 | 3.64 | 0.0039 |
| expanding | opp_def_pts_allowed_5 | all | brier_mid | 19632 | 11 | 0.00008 | 3.66 | 0.0044 |
| expanding | player_starter_share_5 | all | logloss_base | 22204 | 12 | -0.00000 | -3.30 | 0.0071 |
| fixed | player_pts_share_5 | all | logloss_base | 22204 | 12 | -0.00000 | -3.05 | 0.0110 |
| fixed | opp_def_pts_allowed_5 | all | brier_base | 19632 | 11 | -0.00000 | -3.02 | 0.0130 |
| expanding | player_pts_share_5 | all | logloss_base | 22204 | 12 | -0.00000 | -2.69 | 0.0211 |
| expanding | player_minutes_trend_5 | all | brier_mid | 21759 | 12 | 0.00007 | 2.65 | 0.0225 |
| expanding | player_starter_share_5 | all | brier_ask | 22204 | 12 | -0.00005 | -2.45 | 0.0324 |

**Feature selection single-leg ROI vs price-matched placebo (top 10 by p):**

| scheme | feature | band | n | dates | selected ROI | placebo ROI | p |
|---|---|---|---|---|---|---|---|
| expanding | opp_def_pts_allowed_5 | all | 6682 | 10 | -6.79% | -9.94% | 0.0667 |
| expanding | opp_def_pts_allowed_5 | high | 1421 | 10 | -3.51% | -2.06% | 0.0933 |
| fixed | opp_def_pts_allowed_5 | high | 1619 | 10 | -3.38% | -2.10% | 0.1000 |
| fixed | opp_def_pts_allowed_5 | all | 7538 | 10 | -7.10% | -9.65% | 0.1867 |
| expanding | player_pts_share_5 | all | 5245 | 12 | -7.24% | -9.87% | 0.2533 |
| fixed | player_pts_share_5 | all | 5277 | 12 | -7.56% | -9.93% | 0.2733 |
| fixed | opp_def_pts_allowed_5 | mid | 372 | 10 | -1.28% | -5.78% | 0.4400 |
| expanding | opp_def_pts_allowed_5 | mid | 317 | 10 | -0.94% | -5.32% | 0.4733 |
| expanding | player_starter_share_5 | all | 11825 | 12 | -8.90% | -9.99% | 0.4800 |
| expanding | player_minutes_trend_5 | mid | 245 | 11 | -0.89% | -5.82% | 0.4933 |

## 7. Multiple-testing ledger

- Tests recorded: **362** (342 with finite p); global BH q<=0.05: **8**, global Holm: **7**; family BH: **12**, family Holm: **8**. Families: {'f3_cell_roi_pos': 20, 'f3_vs_placebo_analytic': 32, 'f3_emp_roi_pos': 20, 'f3_vs_placebo_emp': 32, 'band_overpay_train10': 10, 'band_overpay_test10': 10, 'band_overpay_train5': 19, 'band_overpay_test5': 19, 'hist_wf_cell_roi_pos': 24, 'hist_wf_vs_placebo_analytic': 32, 'feature_calib': 120, 'feature_selection': 24}.
| family | test_id | point | date CI | p | BH q | Holm p |
|---|---|---|---|---|---|---|
| f3_vs_placebo_emp | M1000_batch100_naive_mid_high_50_emp_d_dragL | 0.00018 | [0.0000, 0.0004] | 0.0000 | 0.0000 | 0.0000 |
| f3_vs_placebo_emp | M1000_single_naive_mid_only_emp_d_dragL | -0.00022 | [-0.0005, -0.0001] | 0.0000 | 0.0000 | 0.0000 |
| band_overpay_train10 | train10_05-15_overpay_ne0 | 0.00874 | [0.0035, 0.0167] | 0.0000 | 0.0000 | 0.0000 |
| band_overpay_train10 | train10_15-25_overpay_ne0 | 0.03065 | [0.0153, 0.0569] | 0.0000 | 0.0000 | 0.0000 |
| band_overpay_train5 | train5_10-15_overpay_ne0 | 0.01869 | [0.0114, 0.0300] | 0.0000 | 0.0000 | 0.0000 |
| band_overpay_train5 | train5_20-25_overpay_ne0 | 0.03292 | [0.0124, 0.0576] | 0.0000 | 0.0000 | 0.0000 |
| band_overpay_train5 | train5_90-95_overpay_ne0 | 0.01662 | [0.0098, 0.0207] | 0.0000 | 0.0000 | 0.0000 |
| feature_calib | calib_fixed_player_starter_share_5_all_logloss_base | -0.00000 | n/a | 0.0009 | 0.0383 | 0.3005 |
| band_overpay_test10 | test10_25-35_overpay_ne0 | 0.02106 | [0.0058, 0.0378] | 0.0025 | 0.0950 | 0.8350 |
| feature_calib | calib_expanding_player_pts_share_5_all_brier_mid | 0.00008 | n/a | 0.0038 | 0.0977 | 1.0000 |
| feature_calib | calib_expanding_player_starter_share_5_all_brier_mid | 0.00008 | n/a | 0.0039 | 0.0977 | 1.0000 |
| f3_vs_placebo_emp | M100_batch100_naive_mid_only_emp_d_roi | -0.64421 | [-1.1379, -0.1866] | 0.0040 | 0.0977 | 1.0000 |

## 8. Gate checks, verdict, why it missed, next branches

| cell | ROI>0 | dateLB>0 | gameLB>0 | empROI>0 | empDateLB>0 | empGameLB>0 | n>=50 | dates>=15 | BH<=.05 | Holm<=.05 | beats B1 | beats mid | EDGE | deploy cell |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| M100_batch100 | False | False | False | False | False | False | True | False | False | False | False | False | False | False |
| M1000_batch100 | False | False | False | False | False | False | True | False | False | False | False | False | False | False |
| M100_single | False | False | False | False | False | False | True | False | False | False | False | False | False | False |
| M1000_single | False | False | False | False | False | False | True | False | False | False | False | False | False | False |

- **EDGE gate:** every required condition must pass for some frozen optimizer cell. Result: **EDGE=False**. Reasons: all fee-adjusted OOS ticket ROI point estimates are negative; clustered 95% CIs include negative values; the fixed F3 test has 14 ET dates (<15); and no predictive model is claimed to beat B1 close and Kalshi mid on Brier/log-loss.
- **DEPLOYABLE FIX gate:** requires frozen optimizer to beat the price-matched placebo on drag/ROI with both date and game clustered CIs excluding 0, Holm<=0.05, empirical ticket sign agreement, and historical WF sign consistency. Result: **DEPLOYABLE_FIX=False** (historical_sign_consistent=False).
- **Why it missed / interpretation:** the optimizer is a loss-minimization ordering, not an alpha edge. Band per-leg hit-minus-ask differences are small and noisy on 8 train dates; the train-best band does not stay best on the 14-date test window, the $0.01 ceil fee floor dominates single-contract 100x/1000x payout, and fee-amortized (N=100) targets still have negative expected ROI after spread+fee. The band-mix choice cannot overcome vig/fee at these targets.
- **Next branches:** (1) Forward paper-test the frozen train-selected band mix on >=15 new settled ET dates with batched (N>=100) exact fees and a price-matched placebo; band ranking must be stable across >=2 disjoint windows before any builder rule is used. (2) Collect a richer 30-40c and 35-65c mid-band sample (more train dates/props) and test empirical-Bayes shrunk band means with game/date-clustered CIs; do not optimize per-band drag on 8 noisy train dates.

## 9. Artifacts and hygiene

- Report: `/workspace/master-betting/research/freebuff_runs/fbq917_strat_fee_inclusive_target_multiplier_choice_by_leg_price.md`; metrics: `/workspace/master-betting/research/freebuff_runs/fbq917_strat_fee_inclusive_target_multiplier_choice_by_leg_price.json`; script: `/workspace/master-betting/research/freebuff_runs/fbq917_strat_fee_inclusive_target_multiplier_choice_by_leg_price.py`.
- OOS predictions CSV kept: **False** (verdict NO EDGE is not EDGE/DEPLOYABLE FIX); frozen_evaluator ran=True rc=0 blind_rc=0; temp prediction files deleted; intermediate `fbq917_work/` panes deleted at end of run; no shared input parquet deleted; no git-tracked report overwritten; no git commit/push.

