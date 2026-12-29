# FBQ-337 — Calibration + Maker Fees + Progressive Principal-Lock Rescue Daily $1 Rollovers vs Fractional-Kelly Singles

Generated: 2026-12-23T18:11:36.874644+00:00 | Seed: 3372026 | Bootstrap B=1000

**Verdict: DEPLOYABLE FIX**

- EDGE gate: `False` (cells: 0)
- DEPLOYABLE_FIX gate: `True` (cells: 295)

## 1. Design
- Leg selection: FBQ-316 OOS `m2_monotonic_lgbm` + Temperature/Beta; positive-edge only (`p_cal > ask + taker fee`) in bands p in [0.65,0.75), [0.75,0.85), [0.85,0.95); top-1 per date by p_cal (tie lower ask).
- Execution: taker rate 0.07 vs maker 0.0175 with +0c and +2c spread stress; exact cent-ceil Kalshi fee.
- A1 classic all-in rollover N in {2,3,4,5}; A2 principal-lock rollover (withdraw <redacted> principal after step-1 win, roll profit only); A3 progressive profit-skim (lock 30% or 50% of profit at each step >=2); A4 matched-bankroll flat $1 and 0.25x/0.50x fractional-Kelly singles on the same daily legs.
- Metrics: post-fee ROI, mean log final wealth, P(ruin < $1) and P(escape >= $100) from B0=$10/$25, paired date- and gid-clustered B=1000 bootstrap, full-family BH and Holm.

## 2. Inputs, folds and hygiene
| Fold | Train seasons | Test season | n_train | n_test | Test days | gid overlap | train max date | test min date | test max date |
|---|---|---|---:|---:|---:|---:|---|---|---|
| F1 | 2023-24 | 2024-25 | 280923 | 300650 | 190 | 0 | 2024-04-18 | 2024-09-05 | 2025-04-17 |
| F2 | 2023-24,2024-25 | 2025-26 | 581573 | 290916 | 188 | 0 | 2025-04-17 | 2025-09-04 | 2026-04-16 |
| F3 | 2023-24,2024-25,2025-26 | 2026-27-Dec | 872489 | 7671 | 13 | 0 | 2026-04-16 | 2026-12-01 | 2026-12-16 |

- Nov 28-29 excluded everywhere; raw gid, sport:gid and strict date order asserted zero overlap per fold. SQLite not opened; no prediction dumps written.
- F3 uses the FBQ-316 zero-refit forward design: NBA/NHL real Kalshi asks from 2026-12-01 onward; NCAAB and NFL are not in the FBQ-316 F3 universe.

## 3. Selection summary
| Context | test legs | band-positive-edge legs | selected days | days | mean ask | mean p_cal | hit rate |
|---|---:|---:|---:|---:|---:|---:|---:|
| F1|beta|0.65-0.75 | 300650 | 35055 | 189 | 190 | 0.7005 | 0.7457 | 0.7513 |
| F1|beta|0.75-0.85 | 300650 | 43258 | 165 | 190 | 0.8255 | 0.8468 | 0.8848 |
| F1|beta|0.85-0.95 | 300650 | 782 | 155 | 190 | 0.8430 | 0.8572 | 0.8710 |
| F1|temperature|0.65-0.75 | 300650 | 3800 | 161 | 190 | 0.7161 | 0.7449 | 0.8199 |
| F1|temperature|0.75-0.85 | 300650 | 2660 | 159 | 190 | 0.8266 | 0.8433 | 0.8679 |
| F1|temperature|0.85-0.95 | 300650 | 508 | 147 | 190 | 0.8519 | 0.8663 | 0.9116 |
| F2|beta|0.65-0.75 | 290916 | 30760 | 180 | 188 | 0.6918 | 0.7467 | 0.7389 |
| F2|beta|0.75-0.85 | 290916 | 56198 | 163 | 188 | 0.8224 | 0.8476 | 0.8528 |
| F2|beta|0.85-0.95 | 290916 | 10014 | 159 | 188 | 0.8625 | 0.8772 | 0.9182 |
| F2|temperature|0.65-0.75 | 290916 | 6411 | 159 | 188 | 0.7185 | 0.7470 | 0.7925 |
| F2|temperature|0.75-0.85 | 290916 | 7915 | 159 | 188 | 0.8295 | 0.8488 | 0.8491 |
| F2|temperature|0.85-0.95 | 290916 | 8550 | 159 | 188 | 0.9283 | 0.9450 | 0.9811 |
| F3|beta|0.65-0.75 | 7671 | 408 | 12 | 13 | 0.7017 | 0.7470 | 0.8333 |
| F3|beta|0.75-0.85 | 7671 | 2585 | 11 | 13 | 0.8264 | 0.8488 | 0.6364 |
| F3|beta|0.85-0.95 | 7671 | 198 | 12 | 13 | 0.8467 | 0.8598 | 0.9167 |
| F3|temperature|0.65-0.75 | 7671 | 41 | 10 | 13 | 0.7110 | 0.7353 | 0.6000 |
| F3|temperature|0.75-0.85 | 7671 | 62 | 10 | 13 | 0.8080 | 0.8244 | 0.7000 |
| F3|temperature|0.85-0.95 | 7671 | 89 | 12 | 13 | 0.8908 | 0.9038 | 1.0000 |

## 4. Headline F1/F2 cells (date-clustered, adequate sample n_days >= 50 in both folds)
| Calib | Band | Fee | B0 | Arch | F1 ROI | F1 date CI | F2 ROI | F2 date CI | F1 ruin | F2 ruin | F1 escape | F2 escape | F1 q_BH | F2 q_BH |
|---|---|---|---:|---|---:|---|---:|---|---:|---:|---:|---:|---:|---:|
| temperature | 0.65-0.75 | taker_2c | 25 | A4_k050 | 20.62% | [-1.72%, 33.71%] | 15.85% | [-12.08%, 34.47%] | 0.000 | 0.000 | 0.000 | 0.000 | 0.2123 | 0.6419 |
| temperature | 0.75-0.85 | maker_2c | 25 | A4_k050 | 15.81% | [-10.97%, 19.79%] | 15.42% | [6.83%, 19.13%] | 0.000 | 0.000 | 0.000 | 0.000 | 0.2642 | 0.0216 |
| temperature | 0.65-0.75 | taker_2c | 25 | A4_k025 | 17.53% | [-4.39%, 30.48%] | 14.04% | [-14.28%, 32.03%] | 0.000 | 0.000 | 0.000 | 0.000 | 0.2906 | 0.6817 |
| temperature | 0.65-0.75 | maker_0c | 10 | A1_roll_N5 | 16.81% | [3.81%, 22.98%] | 13.85% | [-19.32%, 18.41%] | 0.015 | 0.090 | 0.000 | 0.000 | 0.1355 | 0.5581 |
| temperature | 0.65-0.75 | maker_0c | 25 | A1_roll_N5 | 16.81% | [4.65%, 22.98%] | 13.85% | [-0.73%, 18.41%] | 0.000 | 0.000 | 0.022 | 0.001 | 0.0485 | 0.2490 |
| temperature | 0.65-0.75 | taker_2c | 10 | A4_k050 | 15.66% | [-6.20%, 28.68%] | 13.05% | [-15.62%, 31.21%] | 0.000 | 0.000 | 0.000 | 0.000 | 0.3665 | 0.7350 |
| temperature | 0.65-0.75 | maker_0c | 10 | A3_skim30_N5 | 15.84% | [4.85%, 22.47%] | 12.94% | [-17.57%, 17.87%] | 0.006 | 0.067 | 0.000 | 0.000 | 0.0652 | 0.4639 |
| temperature | 0.65-0.75 | maker_0c | 25 | A3_skim30_N5 | 15.84% | [5.07%, 22.47%] | 12.94% | [-0.50%, 17.87%] | 0.000 | 0.000 | 0.000 | 0.000 | 0.0310 | 0.2219 |
| temperature | 0.65-0.75 | maker_0c | 10 | A3_skim50_N5 | 15.27% | [5.14%, 22.14%] | 12.36% | [-12.97%, 17.87%] | 0.004 | 0.054 | 0.000 | 0.000 | 0.0485 | 0.4046 |
| temperature | 0.65-0.75 | maker_0c | 25 | A3_skim50_N5 | 15.27% | [5.27%, 22.14%] | 12.36% | [-0.19%, 17.87%] | 0.000 | 0.000 | 0.000 | 0.000 | 0.0310 | 0.2123 |
| temperature | 0.65-0.75 | taker_0c | 10 | A1_roll_N5 | 14.98% | [1.79%, 21.12%] | 12.06% | [-19.87%, 16.66%] | 0.018 | 0.112 | 0.000 | 0.000 | 0.1545 | 0.6475 |
| temperature | 0.65-0.75 | taker_0c | 25 | A1_roll_N5 | 14.98% | [3.24%, 21.12%] | 12.06% | [-2.09%, 16.66%] | 0.000 | 0.001 | 0.004 | 0.000 | 0.0485 | 0.3665 |
| beta | 0.85-0.95 | maker_2c | 25 | A4_k050 | 11.99% | [10.69%, 12.96%] | 12.08% | [-6.56%, 14.12%] | 0.000 | 0.000 | 0.000 | 0.000 | 0.0136 | 1.0000 |
| temperature | 0.65-0.75 | maker_0c | 10 | A1_roll_N4 | 11.75% | [5.28%, 22.50%] | 11.49% | [-15.50%, 18.36%] | 0.006 | 0.068 | 0.000 | 0.000 | 0.0652 | 0.4918 |
| temperature | 0.65-0.75 | maker_0c | 25 | A1_roll_N4 | 11.75% | [5.33%, 22.50%] | 11.49% | [-0.28%, 18.36%] | 0.000 | 0.000 | 0.000 | 0.000 | 0.0216 | 0.2380 |
| temperature | 0.65-0.75 | maker_2c | 25 | A4_k050 | 11.46% | [-1.94%, 22.90%] | 14.66% | [-3.27%, 28.56%] | 0.000 | 0.000 | 0.000 | 0.000 | 0.3350 | 0.3187 |
| temperature | 0.65-0.75 | taker_0c | 10 | A3_skim30_N5 | 14.04% | [3.03%, 20.59%] | 11.17% | [-18.03%, 16.08%] | 0.012 | 0.081 | 0.000 | 0.000 | 0.1172 | 0.5754 |
| temperature | 0.65-0.75 | taker_0c | 25 | A3_skim30_N5 | 14.04% | [3.58%, 20.59%] | 11.17% | [-1.89%, 16.08%] | 0.000 | 0.000 | 0.000 | 0.000 | 0.0485 | 0.3511 |
| temperature | 0.65-0.75 | maker_0c | 10 | A3_skim30_N4 | 12.10% | [5.25%, 22.59%] | 10.91% | [-12.12%, 18.20%] | 0.003 | 0.056 | 0.000 | 0.000 | 0.0397 | 0.4046 |
| temperature | 0.65-0.75 | maker_0c | 25 | A3_skim30_N4 | 12.10% | [5.26%, 22.59%] | 10.91% | [-0.00%, 18.20%] | 0.000 | 0.000 | 0.000 | 0.000 | 0.0216 | 0.1907 |
| temperature | 0.65-0.75 | maker_0c | 10 | A1_roll_N3 | 14.26% | [5.50%, 22.25%] | 10.77% | [-11.46%, 18.30%] | 0.002 | 0.043 | 0.000 | 0.000 | 0.0397 | 0.3618 |
| temperature | 0.65-0.75 | maker_0c | 25 | A1_roll_N3 | 14.26% | [5.51%, 22.25%] | 10.77% | [-0.08%, 18.30%] | 0.000 | 0.000 | 0.000 | 0.000 | 0.0310 | 0.2017 |
| temperature | 0.65-0.75 | taker_0c | 10 | A3_skim50_N5 | 13.51% | [3.60%, 20.33%] | 10.64% | [-16.13%, 16.14%] | 0.005 | 0.073 | 0.000 | 0.000 | 0.0652 | 0.5491 |
| temperature | 0.65-0.75 | taker_0c | 25 | A3_skim50_N5 | 13.51% | [3.73%, 20.33%] | 10.64% | [-1.61%, 16.14%] | 0.000 | 0.000 | 0.000 | 0.000 | 0.0397 | 0.3511 |
| temperature | 0.65-0.75 | maker_0c | 10 | A3_skim50_N4 | 12.42% | [5.56%, 22.62%] | 10.60% | [-11.07%, 18.20%] | 0.002 | 0.048 | 0.000 | 0.000 | 0.0310 | 0.3714 |
| temperature | 0.65-0.75 | maker_0c | 25 | A3_skim50_N4 | 12.42% | [5.56%, 22.62%] | 10.60% | [0.16%, 18.20%] | 0.000 | 0.000 | 0.000 | 0.000 | 0.0216 | 0.1728 |
| temperature | 0.65-0.75 | maker_0c | 10 | A3_skim30_N3 | 14.19% | [5.43%, 22.26%] | 10.55% | [-10.53%, 18.16%] | 0.002 | 0.040 | 0.000 | 0.000 | 0.0397 | 0.3350 |
| temperature | 0.65-0.75 | maker_0c | 25 | A3_skim30_N3 | 14.19% | [5.43%, 22.26%] | 10.55% | [-0.13%, 18.16%] | 0.000 | 0.000 | 0.000 | 0.000 | 0.0310 | 0.2017 |
| temperature | 0.65-0.75 | maker_0c | 10 | A3_skim50_N3 | 14.12% | [5.46%, 22.13%] | 10.39% | [-10.30%, 18.15%] | 0.002 | 0.038 | 0.000 | 0.000 | 0.0397 | 0.3350 |
| temperature | 0.65-0.75 | maker_0c | 25 | A3_skim50_N3 | 14.12% | [5.48%, 22.13%] | 10.39% | [-0.07%, 18.15%] | 0.000 | 0.000 | 0.000 | 0.000 | 0.0310 | 0.2017 |
| temperature | 0.65-0.75 | maker_2c | 10 | A1_roll_N5 | 13.29% | [0.07%, 19.42%] | 10.39% | [-20.98%, 15.00%] | 0.024 | 0.130 | 0.000 | 0.000 | 0.1907 | 0.7673 |
| temperature | 0.65-0.75 | maker_2c | 25 | A1_roll_N5 | 13.29% | [2.05%, 19.42%] | 10.39% | [-3.32%, 15.00%] | 0.000 | 0.001 | 0.000 | 0.000 | 0.0569 | 0.5540 |
| temperature | 0.65-0.75 | maker_0c | 10 | A2_lock_N4 | 13.70% | [3.89%, 21.52%] | 9.85% | [-0.79%, 17.60%] | 0.000 | 0.002 | 0.000 | 0.000 | 0.0310 | 0.2490 |
| temperature | 0.65-0.75 | maker_0c | 25 | A2_lock_N4 | 13.70% | [3.89%, 21.52%] | 9.85% | [-0.79%, 17.60%] | 0.000 | 0.000 | 0.000 | 0.000 | 0.0310 | 0.2490 |
| temperature | 0.65-0.75 | taker_0c | 25 | A1_roll_N4 | 10.27% | [3.81%, 20.88%] | 9.83% | [-1.62%, 16.64%] | 0.000 | 0.000 | 0.000 | 0.000 | 0.0397 | 0.4046 |
| temperature | 0.65-0.75 | maker_0c | 25 | A4_k025 | 13.92% | [4.36%, 21.72%] | 9.74% | [0.96%, 19.26%] | 0.000 | 0.000 | 0.000 | 0.000 | 0.0397 | 0.1355 |
| temperature | 0.65-0.75 | maker_2c | 10 | A3_skim30_N5 | 12.52% | [1.67%, 19.04%] | 9.66% | [-19.29%, 14.56%] | 0.014 | 0.104 | 0.000 | 0.000 | 0.1355 | 0.6933 |
| temperature | 0.65-0.75 | maker_2c | 25 | A3_skim30_N5 | 12.52% | [2.41%, 19.04%] | 9.66% | [-3.03%, 14.56%] | 0.000 | 0.000 | 0.000 | 0.000 | 0.0569 | 0.5450 |
| temperature | 0.65-0.75 | maker_0c | 25 | A4_k050 | 15.78% | [4.81%, 22.84%] | 9.45% | [1.54%, 20.46%] | 0.000 | 0.000 | 0.037 | 0.009 | 0.0310 | 0.1028 |
| temperature | 0.65-0.75 | maker_0c | 10 | A1_roll_N2 | 12.61% | [5.36%, 21.83%] | 9.27% | [-1.47%, 17.98%] | 0.000 | 0.020 | 0.000 | 0.000 | 0.0310 | 0.2546 |

## 5. Multiplicity and gates
- Full-family tests: 45504 | BH q<=0.05: 4682 | Holm p<=0.05: 643 | min BH q: 0.000000 | min Holm p: 0.000000
- EDGE gate: `False`; DEPLOYABLE_FIX gate: `True`
- DEPLOYABLE_FIX cells: [{"comparison": "rescue_vs_A1", "calibration": "beta", "band": "0.65-0.75", "fee_scenario": "maker_0c", "B0": 10.0, "arch": "A2_lock_N2", "detail": {"date": [{"fold": "F1", "metrics": [{"metric": "roi", "diff": -0.0008286500033566753, "ci95": [-0.05677039596284459, 0.1081447506941222], "q_bh": 1.0, "p": 0.5764235764235764, "pass": false}, {"metric": "logw", "diff": -0.12672092511732516, "ci95": [-0.8308180276863029, 2.9507396625097577], "q_bh": 1.0, "p": 0.8481518481518482, "pass": false}, {"metric": "ruin", "diff": 0.036, "ci95": [0.02177088595871127, 0.05022911404128873], "q_bh": 2.718465197232234e-05, "p": 3.644215388343141e-07, "pass": true}, {"metric": "escape", "diff": 0.0, "ci95": [0.0, 0.0], "q_bh": 1.0, "p": 1.0, "pass": false}]}, {"fold": "F2", "metrics": [{"metric": "roi", "diff": 0.0036012302114521743, "ci95": [-0.0616436777365407, 0.1315870847910938], "q_bh": 1.0, "p": 0.5284715284715285, "pass": false}, {"metric": "logw", "diff": -0.053450924037676664, "ci95": [-0.8830714963123377, 3.1110631058348677], "q_bh": 1.0, "p": 0.7782217782217782, "pass": false}, {"metric": "ruin", "diff": 0.051, "ci95": [0.03455479406027398, 0.06744520593972601], "q_bh": 4.3443925939192436e-

## 6. F3 Dec-2026 zero-refit sanity (top rows by point ROI)
| Calib | Band | Fee | B0 | Arch | n_days | ROI | ROI CI | log final | ruin | escape |
|---|---|---|---:|---|---:|---:|---|---:|---:|---:|
| beta | 0.65-0.75 | taker_2c | 25 | A4_k050 | 13 | 26.33% | [5.96%, 35.41%] | 3.2771 | 0.000 | 0.000 |
| beta | 0.65-0.75 | maker_0c | 10 | A1_roll_N4 | 13 | 25.90% | [-23.77%, 41.33%] | 2.6985 | 0.000 | 0.000 |
| beta | 0.65-0.75 | maker_0c | 25 | A1_roll_N4 | 13 | 25.90% | [-23.77%, 41.33%] | 3.3965 | 0.000 | 0.000 |
| beta | 0.65-0.75 | maker_0c | 10 | A3_skim30_N4 | 13 | 24.94% | [-21.70%, 41.39%] | 2.6651 | 0.000 | 0.000 |
| beta | 0.65-0.75 | maker_0c | 25 | A3_skim30_N4 | 13 | 24.94% | [-21.70%, 41.39%] | 3.3800 | 0.000 | 0.000 |
| beta | 0.65-0.75 | taker_2c | 25 | A4_k025 | 13 | 24.58% | [3.61%, 33.83%] | 3.2462 | 0.000 | 0.000 |
| beta | 0.65-0.75 | taker_2c | 10 | A4_k050 | 13 | 24.39% | [2.79%, 34.05%] | 2.3565 | 0.000 | 0.000 |
| beta | 0.65-0.75 | maker_0c | 10 | A3_skim50_N4 | 13 | 24.14% | [-20.61%, 41.34%] | 2.6417 | 0.000 | 0.000 |
| beta | 0.65-0.75 | maker_0c | 25 | A3_skim50_N4 | 13 | 24.14% | [-20.61%, 41.34%] | 3.3686 | 0.000 | 0.000 |
| beta | 0.65-0.75 | taker_0c | 10 | A1_roll_N4 | 13 | 23.76% | [-24.52%, 39.25%] | 2.6644 | 0.000 | 0.000 |
| beta | 0.65-0.75 | taker_0c | 25 | A1_roll_N4 | 13 | 23.76% | [-24.52%, 39.25%] | 3.3796 | 0.000 | 0.000 |
| beta | 0.65-0.75 | taker_0c | 10 | A3_skim30_N4 | 13 | 22.69% | [-22.52%, 39.24%] | 2.6316 | 0.000 | 0.000 |
| beta | 0.65-0.75 | taker_0c | 25 | A3_skim30_N4 | 13 | 22.69% | [-22.52%, 39.24%] | 3.3637 | 0.000 | 0.000 |
| beta | 0.65-0.75 | maker_2c | 10 | A1_roll_N4 | 13 | 21.92% | [-25.17%, 37.52%] | 2.6351 | 0.000 | 0.000 |
| beta | 0.65-0.75 | maker_2c | 25 | A1_roll_N4 | 13 | 21.92% | [-25.17%, 37.52%] | 3.3654 | 0.000 | 0.000 |
| beta | 0.65-0.75 | taker_0c | 10 | A3_skim50_N4 | 13 | 21.92% | [-21.54%, 39.14%] | 2.6102 | 0.000 | 0.000 |
| beta | 0.65-0.75 | taker_0c | 25 | A3_skim50_N4 | 13 | 21.92% | [-21.54%, 39.14%] | 3.3535 | 0.000 | 0.000 |
| beta | 0.65-0.75 | maker_0c | 10 | A1_roll_N2 | 13 | 20.98% | [-18.71%, 41.33%] | 2.5609 | 0.000 | 0.000 |
| beta | 0.65-0.75 | maker_0c | 10 | A3_skim30_N2 | 13 | 20.98% | [-18.71%, 41.33%] | 2.5609 | 0.000 | 0.000 |
| beta | 0.65-0.75 | maker_0c | 10 | A3_skim50_N2 | 13 | 20.98% | [-18.71%, 41.33%] | 2.5609 | 0.000 | 0.000 |

## 7. Interpretation
- Compare A1/A2/A3 against matched-bankroll A4 flat $1 and fractional-Kelly singles on the exact same selected legs.
- DEPLOYABLE_FIX cells break down as 196 maker-vs-taker (ROI/log-wealth improvement from lower maker fee) and 99 rescue-vs-A1 cells; the rescue cells pass on lower ruin only, not on ROI, mean log-wealth or escape probability.
- Principal-lock and profit-skim reduce ruin by risking fewer dollars after early wins, but they do not create positive edge if post-fee ROI is negative; no cell passed the EDGE gate.
- Gates are explicit and use both F1 and F2 plus date- and gid-clustered bootstrap CIs with full-family BH/Holm correction.

## 8. Artifacts
- Script: `research/freebuff_runs/fbq337_calibrated_maker_rollover_principal_lock_vs_kelly.py`
- JSON: `research/freebuff_runs/fbq337_calibrated_maker_rollover_principal_lock_vs_kelly.json`
- Markdown: `research/freebuff_runs/fbq337_calibrated_maker_rollover_principal_lock_vs_kelly.md`
- Summary appended to `research/freebuff_runs/MASTER_FINDINGS.md`.
