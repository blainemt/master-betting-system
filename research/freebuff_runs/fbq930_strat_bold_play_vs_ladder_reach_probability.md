# FBQ-930 — Dubins-Savage bold play vs ladders: max P(reach $1M from $10) under measured real drag

Research only. No bets, no RFQs, no trading API calls, no DB writes, no live/model changes, no git push. Read-only shared inputs; new files only inside `research/freebuff_runs/`. ET slate dates (`game_start_utc` -> America/New_York). Cutoff `slate_date <= 2026-12-27`.
Generated: 2026-12-29T06:48:11.573841+00:00

## Verdict — NO EDGE

- **Verdict: NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`). Confidence: high against EDGE (all measured-drag cells negative EV; test window 14 ET dates < 15-date gate; no feature/model beats BH/Holm/B1/mid; fee-floor verdict is high confidence, least-drag multiplier ranking is moderate/low confidence on 8 train dates)
- **Strongest counterargument first:** Under the mandated per-contract ceil fee the $0.01 floor caps any single ticket with product ask A<=~0.14 at C=A+0.01>0.01, so net >100x (let alone 100,000x from $10 to $1M) is impossible in one win; bold play must chain multiple stages. All measured-drag regimes are negative EV, so every P(goal) magnitude is tiny (~1e-6 to 1e-5) and haircut/fee-mode contingent; band-mean drag differences across multipliers are small and noisy (8 train ET dates), and the least-drag multiplier is not stable train->test. Across M/regimes the bold vs ladder P(goal) ordering flips (e.g., f3_measured M=2 ladder 5e-6 vs bold 2e-6; f3_posterior M=2 bold 5e-6 vs ladder 0) with overlapping CIs and price-matched placebo reach probabilities at or above the real-drag cells, so no bold-play reach-probability advantage is established. The single-ticket bold path is only feasible (and only slightly different) under the batched-order fee sensitivity, not under the guardrail primary fee.

## 1. Parent measured drag-by-multiplier inputs (loaded and verified)

- **FBQ-899 verified:** per-leg F3 test n=38811, dates=14, games=578, ask=0.5318, mid=0.5218, hit=0.5222, overpay=0.0095, fee=0.0144, ROI=-9.31% (date CI [-10.94%, -7.99%]), t_date=-12.09, t_game=-10.09.
- **FBQ-899 architecture primary:** M10: k=3 A=0.1050 fee=0.0100 C=0.1150 net=8.70x; M100: k=6 A=0.0110 fee=0.0100 C=0.0210 net=47.58x; M1000: k=9 A=0.0012 fee=0.0100 C=0.0112 net=89.63x.

**FBQ-904 frontier (mid share 1.0; exact ceil fee per order C contracts):**

| target M | C contracts | k | A | fee/contract | C all-in | p ticket | ROI | net mult x |
|---|---|---|---|---|---|---|---|---|
| 10 | 1 | 3 | 0.108191 | 0.010000 | 0.118191 | 0.104700 | -11.41% | 8.46 |
| 10 | 5 | 3 | 0.108191 | 0.008000 | 0.116191 | 0.104700 | -9.89% | 8.61 |
| 10 | 10 | 3 | 0.108191 | 0.007000 | 0.115191 | 0.104700 | -9.11% | 8.68 |
| 10 | 100 | 3 | 0.108191 | 0.006800 | 0.114991 | 0.104700 | -8.95% | 8.70 |
| 10 | 500 | 3 | 0.108191 | 0.006760 | 0.114951 | 0.104700 | -8.92% | 8.70 |
| 100 | 1 | 6 | 0.011705 | 0.010000 | 0.021705 | 0.010962 | -49.50% | 46.07 |
| 100 | 5 | 6 | 0.011705 | 0.002000 | 0.013705 | 0.010962 | -20.02% | 72.96 |
| 100 | 10 | 6 | 0.011705 | 0.001000 | 0.012705 | 0.010962 | -13.72% | 78.71 |
| 100 | 100 | 6 | 0.011705 | 0.000900 | 0.012605 | 0.010962 | -13.04% | 79.33 |
| 100 | 500 | 6 | 0.011705 | 0.000820 | 0.012525 | 0.010962 | -12.48% | 79.84 |
| 1000 | 1 | 9 | 0.001266 | 0.010000 | 0.011266 | 0.001148 | -89.81% | 88.76 |
| 1000 | 5 | 9 | 0.001266 | 0.002000 | 0.003266 | 0.001148 | -64.86% | 306.15 |
| 1000 | 10 | 9 | 0.001266 | 0.001000 | 0.002266 | 0.001148 | -49.36% | 441.23 |
| 1000 | 100 | 9 | 0.001266 | 0.000100 | 0.001366 | 0.001148 | -16.00% | 731.85 |
| 1000 | 500 | 9 | 0.001266 | 0.000100 | 0.001366 | 0.001148 | -16.00% | 731.85 |

**FBQ-917 fee-inclusive target multiplier regimes:**

| regime | A target | C target | frozen mix | k | optimizer ROI | emp n | dates | emp ROI | emp date CI |
|---|---|---|---|---|---|---|---|---|---|
| M100_batch100 | 0.009300 | 0.010000 | {'45-55': 6, '75-85': 2} | 8 | 51.86% | 1800 | 12 | -70.83% | [-92.78%, -44.59%] |
| M100_single | 0.010000 | 0.020000 | {'45-55': 6, '75-85': 2} | 8 | -18.36% | 1800 | 12 | -80.08% | [-97.14%, -59.06%] |
| M1000_batch100 | 0.000900 | 0.001000 | {'45-55': 10} | 10 | 97.71% | 1500 | 10 | -24.83% | [-100.00%, 150.56%] |
| M1000_single | 0.001000 | 0.011000 | {'45-55': 9, '75-85': 3} | 12 | -81.03% | 1500 | 10 | -87.47% | [-100.00%, -71.52%] |

- Parent JSON verification: `{"899_has_per_leg": true, "899_has_architecture": true, "899_has_mc": true, "904_has_frontier": true, "904_has_fee_schedule": true, "917_has_band_test10": true, "917_has_regimes": true, "917_has_empirical_optimizer": true}`.

## 2. Data audit, fixed split, and guardrails

- **F3 real-Kalshi panel:** 67,455 settled side-legs / 33,736 tickers / 22 ET dates (2026-12-03..2026-12-27); sports {'NBA': 33131, 'NCAAB': 29166, 'NHL': 5158}.
- **Analysis universe (spread<=0.05, ask 0.05..0.99):** 60,654 side-legs; **train** 21,843 legs / 8 ET dates (2026-12-03..2026-12-10); **test** 38,811 legs / 14 ET dates (2026-12-11..2026-12-27); train/test game overlap = 0; Nov 28-29 rows = 0. **Test has 14 ET dates (<15 EDGE gate).**
- **F3 coverage gate (CoS-064 guardrail 2):** quote_time_log files=600, raw snapshot rows=3,432,646, results.jsonl rows=34399, settled tickers=33925, quote∩results matched tickers=33736; gate_15_et_dates=True, gate_23k_legs=True -> **PASS=True**.
- **Historical real-vig panel:** fs_parlay_legs.parquet `price_source==consensus_main` only: 146,287 rows / 472 dates / 1284 games; seasons {'2024-25': 50028, '2023-24': 49163, '2025-26': 47096}; translated_main_fair rows used = 0 (banned).
- **Guardrails:** exact taker fee `ceil(0.07*p*(1-p)*100 - 1e-12)/100` per $1 contract (primary); batched-order fee `ceil(7*N*A*(1-A)-1e-12)/100` per order (sensitivity); spread <= 0.05; DNP/void excluded; ET slate-date joins; zero translated_main_fair; no naive independent product SGP price baseline; no nth-root smear; no maker-ROI claim (taker only, maker_fill_simulator not invoked); no SQLite opened; no bets/RFQs/APIs/secrets; no git-tracked report overwritten.

## 3. Measured drag by price band (F3 test, real Kalshi asks, game-equal weights)

Ticket drag per leg includes overpay (ask - hit) and exact ceil fee. `p/C` uses the fee-inclusive single-leg cost.

| band | n | dates | games | ask | hit | fee | overpay | ROI | ROI date 95% CI | t_date | hit/C |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 05-15 | 7261 | 14 | 548 | 0.0985 | 0.0880 | 0.0100 | 0.0106 | -22.71% | [-34.32%, -10.04%] | -6.70 | 0.8105 |
| 15-25 | 5858 | 14 | 563 | 0.1905 | 0.1787 | 0.0164 | 0.0118 | -12.72% | [-23.87%, -6.90%] | -4.19 | 0.8489 |
| 25-35 | 3734 | 14 | 555 | 0.2905 | 0.2782 | 0.0200 | 0.0123 | -16.24% | [-16.59%, -5.33%] | -8.78 | 0.8961 |
| 35-45 | 1219 | 14 | 468 | 0.3894 | 0.3731 | 0.0200 | 0.0163 | -8.18% | [-14.56%, -1.71%] | -2.77 | 0.9112 |
| 45-55 | 684 | 14 | 263 | 0.4891 | 0.4715 | 0.0200 | 0.0176 | -5.51% | [-10.90%, -3.58%] | -4.91 | 0.9261 |
| 55-65 | 962 | 14 | 424 | 0.6019 | 0.6075 | 0.0200 | -0.0056 | -3.58% | [-7.28%, 1.63%] | -1.88 | 0.9769 |
| 65-75 | 2866 | 14 | 542 | 0.7019 | 0.7064 | 0.0200 | -0.0045 | -2.57% | [-4.80%, 0.76%] | -2.46 | 0.9785 |
| 75-85 | 5087 | 14 | 559 | 0.7982 | 0.7860 | 0.0178 | 0.0122 | -2.47% | [-5.28%, -2.40%] | -4.29 | 0.9607 |
| 85-95 | 7800 | 14 | 555 | 0.8984 | 0.8918 | 0.0100 | 0.0066 | -2.20% | [-2.88%, -0.47%] | -7.90 | 0.9817 |
| 95-100 | 3340 | 14 | 533 | 0.9714 | 0.9603 | 0.0100 | 0.0111 | -2.06% | [-3.23%, -1.23%] | -5.08 | 0.9785 |

- **Test overall:** n=38,811, dates=14, games=578, ask=0.5318, hit=0.5222, overpay=0.0095, fee=0.0144, **ROI -9.31%** (date CI [-11.76%, -7.22%]), t_date=-12.09, t_game=-10.09.
- **Train overall:** n=21,843, dates=8, ask=0.5280, hit=0.5181, ROI -9.87%.

## 4. Measured drag by multiplier (train-frozen mix, test real asks/hits, exact fee)

Frozen mix chosen on F3 train 10c game-weighted bands (FBQ-917-style 1-2 band optimizer, k<=80, |logA-log(1/M)|<=0.20); measured OOS on F3 test bands (real Kalshi asks, test hit rates, exact ceil fee). Per-contract fee floor makes net_mult_ceil<=~100x for A<=~0.14.

| target M | frozen mix | k | train A | test A | C ceil | p hit | p cal | ROI hit | ROI cal | ROI cal date CI | net ceil x | drag/L | C batch100 | net batch100 x |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2 | 45-55x1 | 1 | 0.488215 | 0.489131 | 0.509131 | 0.471531 | 0.470298 | -7.39% | -7.63% | [-10.23%, -3.50%] | 1.96 | 0.1175 | 0.506631 | 1.97 |
| 3 | 45-55x1,75-85x2 | 3 | 0.311184 | 0.311634 | 0.331634 | 0.291317 | 0.292503 | -12.16% | -11.80% | [-16.72%, -7.72%] | 3.02 | 0.1138 | 0.326734 | 3.06 |
| 5 | 45-55x2,75-85x1 | 3 | 0.190294 | 0.190968 | 0.210968 | 0.174763 | 0.174432 | -17.16% | -17.32% | [-22.38%, -10.36%] | 4.74 | 0.1222 | 0.201868 | 4.95 |
| 10 | 45-55x3,75-85x1 | 4 | 0.092904 | 0.093408 | 0.103408 | 0.082406 | 0.082035 | -20.31% | -20.67% | [-27.42%, -10.47%] | 9.67 | 0.1020 | 0.099408 | 10.06 |
| 20 | 45-55x4,75-85x1 | 5 | 0.045357 | 0.045689 | 0.055689 | 0.038857 | 0.038581 | -30.22% | -30.72% | [-38.34%, -18.60%] | 17.96 | 0.1271 | 0.048789 | 20.50 |
| 50 | 45-55x5,75-85x2 | 7 | 0.017679 | 0.017838 | 0.027838 | 0.014401 | 0.014309 | -48.27% | -48.60% | [-55.69%, -37.04%] | 35.92 | 0.1858 | 0.019138 | 52.25 |
| 100 | 45-55x6,75-85x2 | 8 | 0.008631 | 0.008725 | 0.018725 | 0.006791 | 0.006730 | -63.73% | -64.06% | [-69.90%, -54.19%] | 53.40 | 0.2573 | 0.009425 | 106.10 |
| 1000 | 45-55x9,75-85x2 | 11 | 0.001004 | 0.001021 | 0.011021 | 0.000712 | 0.000700 | -93.54% | -93.65% | [-95.06%, -90.80%] | 90.74 | 0.6115 | 0.001121 | 892.02 |
| 100000 | 45-55x16 | 16 | 0.000010 | 0.000011 | 0.010011 | 0.000006 | 0.000006 | -99.94% | -99.94% | [-99.96%, -99.88%] | 99.89 | 1.6216 | 0.000111 | 9030.56 |
| 200000 | 45-55x17 | 17 | 0.000005 | 0.000005 | 0.010005 | 0.000003 | 0.000003 | -99.97% | -99.97% | [-99.98%, -99.94%] | 99.95 | 1.7851 | 0.000105 | 9501.11 |

- **Least-drag multiplier (f3_posterior drag per log wealth): target gross M=10** (mix 45-55x3,75-85x1, k=4, drag/L=0.1020, test ROI hit=-20.31%, ROI cal=-20.67%); best p_cal/C at M=2. Both are train-frozen structural choices evaluated OOS; the drag/L ranking is noisy on 8 train ET dates.

## 5. Monte Carlo design and exact-fee policy simulator

- **Paths:** 1,000,000 per primary cell (placebo 200,000; historical 250,000), starting bankroll **<redacted>**, goal **$1,000,000** (100,000x). Integer contracts `N=floor(B/C)`; bankruptcy/ruin when `B < C_min` (cannot buy one contract); simulated horizon 400 rounds for bold/ladder, 1000 for fractional Kelly.
- **Regimes:** `['f3_measured', 'f3_posterior', 'edge0_mid', 'edge0_ask']`. `f3_measured` = direct test band hit products with ET-date-cluster bootstrap; `f3_posterior` = train-logistic calibration + test date-cluster residual bootstrap; `edge0_mid` = test mid products; `edge0_ask` = p=A (zero overpay, fees only); `placebo_breakeven` = p=C (price-matched zero-drag breakeven ticket, run at 200,000 paths for every policy x fee cell).
- **Fee modes:** `ceil` (primary, per-contract exact ceil fee) and `batch` (sensitivity, exact per-order ceil fee amortized over N contracts).
- **Fee-floor finding:** Under exact per-contract ceil fee C=A+fee(A)>=A+0.01 for A<=~0.14, so net multiple 1/C < 100x for every single ticket; reaching $10->$1M (100,000x) needs >=3 stages at ~46-100x net/stage. Under batched-order fee 7%*N*A*(1-A) is rounded up per order and amortized over N contracts; single longshot tickets (M=200000, A~5e-6) can then reach net >100,000x in one win if N is large enough, while still negative EV.
- **Policies:** bold play stakes the minimum contracts to reach the goal on a win when possible (`N_need=ceil((G-B)/(1-C))`), otherwise all-in; ladder rolls all-in every stage at the same ticket; fractional Kelly stakes f=0.25 or f=0.50 of bankroll per round at the least-drag ticket (note: measured edge p-C < 0, so Kelly optimal fraction is 0; these are over-betting stress cases).

### Headline: bold vs ladder, per-contract ceil fee, real test drag (`f3_measured`, `f3_posterior`)

| regime | M | bold P(goal) [CI] | bold placebo | bold ruin | bold med final | bold EV | bold med ruin rnd | ladder P(goal) [CI] | ladder placebo | ladder ruin | ladder med final | ladder EV | ladder med ruin rnd |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| f3_measured | 2 | 2.0000e-06 [5.4846e-07, 7.2931e-06] | 1.0000e-05 | 1.0000 | 0.3265 | 2.3526 | 1.0 | 5.0000e-06 [2.1357e-06, 1.1706e-05] | 0.0000 | 1.0000 | 0.3265 | 9.4837 | 1.0 |
| f3_measured | 3 | 2.0000e-06 [5.4846e-07, 7.2931e-06] | 1.5000e-05 | 1.0000 | 0.0510 | 2.1010 | 1.0 | 1.0000e-06 [1.7652e-07, 5.6651e-06] | 5.0000e-06 | 1.0000 | 0.0510 | 1.9546 | 1.0 |
| f3_measured | 5 | 3.0000e-06 [1.0203e-06, 8.8213e-06] | 1.0000e-05 | 1.0000 | 0.0845 | 3.0769 | 1.0 | 2.0000e-06 [5.4846e-07, 7.2931e-06] | 0.0000 | 1.0000 | 0.0845 | 5.1352 | 1.0 |
| f3_measured | 10 | 1.0000e-06 [1.7652e-07, 5.6651e-06] | 1.0000e-05 | 1.0000 | 0.0728 | 1.0678 | 1.0 | 0.0000 [0.0000, 3.8416e-06] | 0.0000 | 1.0000 | 0.0728 | 0.0678 | 1.0 |
| f3_measured | 20 | 3.0000e-06 [1.0203e-06, 8.8213e-06] | 5.0000e-06 | 1.0000 | 0.0317 | 3.0323 | 1.0 | 2.0000e-06 [5.4846e-07, 7.2931e-06] | 1.5000e-05 | 1.0000 | 0.0317 | 2.1050 | 1.0 |
| f3_measured | 50 | 3.0000e-06 [1.0203e-06, 8.8213e-06] | 1.5000e-05 | 1.0000 | 0.0062 | 3.0062 | 1.0 | 0.0000 [0.0000, 3.8416e-06] | 0.0000 | 1.0000 | 0.0062 | 0.0062 | 1.0 |
| f3_measured | 100 | 1.0000e-06 [1.7652e-07, 5.6651e-06] | 1.5000e-05 | 1.0000 | 0.0008 | 1.0009 | 1.0 | 0.0000 [0.0000, 3.8416e-06] | 0.0000 | 1.0000 | 0.0008 | 0.0009 | 1.0 |
| f3_measured | 1000 | 0.0000 [0.0000, 3.8416e-06] | 0.0000 | 1.0000 | 0.0039 | 0.0039 | 1.0 | 0.0000 [0.0000, 3.8416e-06] | 5.0000e-06 | 1.0000 | 0.0039 | 0.0039 | 1.0 |
| f3_measured | 100000 | 0.0000 [0.0000, 3.8416e-06] | 5.0000e-06 | 1.0000 | 0.0093 | 0.0093 | 1.0 | 0.0000 [0.0000, 3.8416e-06] | 0.0000 | 1.0000 | 0.0093 | 0.0093 | 1.0 |
| f3_measured | 200000 | 0.0000 [0.0000, 3.8416e-06] | 5.0000e-06 | 1.0000 | 0.0048 | 0.0048 | 1.0 | 0.0000 [0.0000, 3.8416e-06] | 0.0000 | 1.0000 | 0.0048 | 0.0048 | 1.0 |
| f3_posterior | 2 | 5.0000e-06 [2.1357e-06, 1.1706e-05] | 1.0000e-05 | 1.0000 | 0.3265 | 5.3526 | 1.0 | 0.0000 [0.0000, 3.8416e-06] | 0.0000 | 1.0000 | 0.3265 | 0.3526 | 1.0 |
| f3_posterior | 3 | 2.0000e-06 [5.4846e-07, 7.2931e-06] | 1.5000e-05 | 1.0000 | 0.0510 | 2.1007 | 1.0 | 1.0000e-06 [1.7652e-07, 5.6651e-06] | 5.0000e-06 | 1.0000 | 0.0510 | 1.9547 | 1.0 |
| f3_posterior | 5 | 1.0000e-06 [1.7652e-07, 5.6651e-06] | 1.0000e-05 | 1.0000 | 0.0845 | 1.0769 | 1.0 | 1.0000e-06 [1.7652e-07, 5.6651e-06] | 0.0000 | 1.0000 | 0.0845 | 2.6061 | 1.0 |
| f3_posterior | 10 | 1.0000e-06 [1.7652e-07, 5.6651e-06] | 1.0000e-05 | 1.0000 | 0.0728 | 1.0679 | 1.0 | 1.0000e-06 [1.7652e-07, 5.6651e-06] | 0.0000 | 1.0000 | 0.0728 | 8.1916 | 1.0 |
| f3_posterior | 20 | 1.0000e-06 [1.7652e-07, 5.6651e-06] | 5.0000e-06 | 1.0000 | 0.0317 | 1.0323 | 1.0 | 6.0000e-06 [2.7498e-06, 1.3092e-05] | 1.5000e-05 | 1.0000 | 0.0317 | 6.2504 | 1.0 |
| f3_posterior | 50 | 0.0000 [0.0000, 3.8416e-06] | 1.5000e-05 | 1.0000 | 0.0062 | 0.0062 | 1.0 | 0.0000 [0.0000, 3.8416e-06] | 0.0000 | 1.0000 | 0.0062 | 0.0062 | 1.0 |
| f3_posterior | 100 | 0.0000 [0.0000, 3.8416e-06] | 1.5000e-05 | 1.0000 | 0.0008 | 0.0009 | 1.0 | 1.0000e-06 [1.7652e-07, 5.6651e-06] | 0.0000 | 1.0000 | 0.0008 | 1.5238 | 1.0 |
| f3_posterior | 1000 | 0.0000 [0.0000, 3.8416e-06] | 0.0000 | 1.0000 | 0.0039 | 0.0039 | 1.0 | 0.0000 [0.0000, 3.8416e-06] | 5.0000e-06 | 1.0000 | 0.0039 | 0.0039 | 1.0 |
| f3_posterior | 100000 | 0.0000 [0.0000, 3.8416e-06] | 5.0000e-06 | 1.0000 | 0.0093 | 0.0093 | 1.0 | 0.0000 [0.0000, 3.8416e-06] | 0.0000 | 1.0000 | 0.0093 | 0.0093 | 1.0 |
| f3_posterior | 200000 | 0.0000 [0.0000, 3.8416e-06] | 5.0000e-06 | 1.0000 | 0.0048 | 0.0048 | 1.0 | 0.0000 [0.0000, 3.8416e-06] | 0.0000 | 1.0000 | 0.0048 | 0.0048 | 1.0 |

### Fractional Kelly stress cases (least-drag ticket, both fee modes and regimes)

| policy | fee | regime | P(goal) [CI] | placebo P(goal) | ruin | median final | EV | median ruin rnd | p25 ruin | p75 ruin |
|---|---|---|---|---|---|---|---|---|---|---|
| kelly_f25_M10 | ceil | f3_measured | 0.0000 [0.0000, 3.8416e-06] | 5.0000e-06 | 1.0000 | 0.0522 | 0.0514 | 27.0 | 22.0 | 37.0 |
| kelly_f25_M10 | ceil | f3_posterior | 0.0000 [0.0000, 3.8416e-06] | 5.0000e-06 | 1.0000 | 0.0503 | 0.0515 | 27.0 | 21.0 | 37.0 |
| kelly_f25_M10 | ceil | edge0_mid | 0.0000 [0.0000, 3.8416e-06] | 5.0000e-06 | 1.0000 | 0.0503 | 0.0512 | 27.0 | 22.0 | 38.0 |
| kelly_f25_M10 | ceil | edge0_ask | 0.0000 [0.0000, 3.8416e-06] | 5.0000e-06 | 1.0000 | 0.0503 | 0.0509 | 28.0 | 22.0 | 41.0 |
| kelly_f25_M10 | batch | f3_measured | 0.0000 [0.0000, 3.8416e-06] | 5.0000e-06 | 1.0000 | 0.0785 | 0.0685 | 26.0 | 16.0 | 36.0 |
| kelly_f25_M10 | batch | f3_posterior | 1.0000e-06 [1.7652e-07, 5.6651e-06] | 5.0000e-06 | 1.0000 | 0.0785 | 1.4002 | 27.0 | 16.0 | 37.0 |
| kelly_f25_M10 | batch | edge0_mid | 0.0000 [0.0000, 3.8416e-06] | 5.0000e-06 | 1.0000 | 0.0777 | 0.0672 | 27.0 | 21.0 | 38.0 |
| kelly_f25_M10 | batch | edge0_ask | 3.0000e-06 [1.0203e-06, 8.8213e-06] | 5.0000e-06 | 1.0000 | 0.0762 | 6.1618 | 27.0 | 21.0 | 41.0 |
| kelly_f50_M10 | ceil | f3_measured | 0.0000 [0.0000, 3.8416e-06] | 1.0000e-05 | 1.0000 | 0.0728 | 0.0638 | 11.0 | 8.0 | 13.0 |
| kelly_f50_M10 | ceil | f3_posterior | 1.0000e-06 [1.7652e-07, 5.6651e-06] | 1.0000e-05 | 1.0000 | 0.0728 | 1.1502 | 8.0 | 8.0 | 13.0 |
| kelly_f50_M10 | ceil | edge0_mid | 1.0000e-06 [1.7652e-07, 5.6651e-06] | 1.0000e-05 | 1.0000 | 0.0728 | 3.9123 | 11.0 | 8.0 | 13.0 |
| kelly_f50_M10 | ceil | edge0_ask | 1.0000e-06 [1.7652e-07, 5.6651e-06] | 1.0000e-05 | 1.0000 | 0.0728 | 1.5123 | 11.0 | 8.0 | 15.0 |
| kelly_f50_M10 | batch | f3_measured | 2.0000e-06 [5.4846e-07, 7.2931e-06] | 5.0000e-06 | 1.0000 | 0.0292 | 2.4602 | 11.0 | 8.0 | 13.0 |
| kelly_f50_M10 | batch | f3_posterior | 0.0000 [0.0000, 3.8416e-06] | 5.0000e-06 | 1.0000 | 0.0292 | 0.0380 | 8.0 | 8.0 | 13.0 |
| kelly_f50_M10 | batch | edge0_mid | 1.0000e-06 [1.7652e-07, 5.6651e-06] | 5.0000e-06 | 1.0000 | 0.0292 | 4.2080 | 11.0 | 8.0 | 15.0 |
| kelly_f50_M10 | batch | edge0_ask | 1.0000e-06 [1.7652e-07, 5.6651e-06] | 5.0000e-06 | 1.0000 | 0.0292 | 1.0820 | 11.0 | 8.0 | 15.0 |

### Fee-mode and regime sensitivity for key tickets (bold vs ladder)

| M | fee | regime | bold P(goal) | ladder P(goal) | placebo P(goal) | bold med final | ladder med final | bold EV | ladder EV |
|---|---|---|---|---|---|---|---|---|---|
| 2 | ceil | f3_measured | 2.0000e-06 | 5.0000e-06 | 1.0000e-05 | 0.3265 | 0.3265 | 2.3526 | 9.4837 |
| 2 | ceil | f3_posterior | 5.0000e-06 | 0.0000 | 1.0000e-05 | 0.3265 | 0.3265 | 5.3526 | 0.3526 |
| 2 | ceil | edge0_mid | 5.0000e-06 | 0.0000 | 1.0000e-05 | 0.3265 | 0.3265 | 5.3520 | 0.3522 |
| 2 | ceil | edge0_ask | 3.0000e-06 | 3.0000e-06 | 1.0000e-05 | 0.3265 | 0.3265 | 3.3519 | 5.8306 |
| 2 | batch | f3_measured | 5.0000e-06 | 3.0000e-06 | 5.0000e-06 | 0.3665 | 0.3665 | 5.3381 | 3.3151 |
| 2 | batch | f3_posterior | 4.0000e-06 | 3.0000e-06 | 5.0000e-06 | 0.3665 | 0.3665 | 4.3209 | 3.3156 |
| 2 | batch | edge0_mid | 3.0000e-06 | 3.0000e-06 | 5.0000e-06 | 0.3665 | 0.3665 | 3.2892 | 3.3134 |
| 2 | batch | edge0_ask | 1.0000e-06 | 3.0000e-06 | 5.0000e-06 | 0.3665 | 0.3665 | 1.2670 | 3.3123 |
| 10 | ceil | f3_measured | 1.0000e-06 | 0.0000 | 1.0000e-05 | 0.0728 | 0.0728 | 1.0678 | 0.0678 |
| 10 | ceil | f3_posterior | 1.0000e-06 | 1.0000e-06 | 1.0000e-05 | 0.0728 | 0.0728 | 1.0679 | 8.1916 |
| 10 | ceil | edge0_mid | 6.0000e-06 | 0.0000 | 1.0000e-05 | 0.0728 | 0.0728 | 6.0675 | 0.0675 |
| 10 | ceil | edge0_ask | 5.0000e-06 | 0.0000 | 1.0000e-05 | 0.0728 | 0.0728 | 5.0673 | 0.0673 |
| 10 | batch | f3_measured | 7.0000e-06 | 1.0000e-06 | 5.0000e-06 | 0.0592 | 0.0592 | 7.0609 | 1.0840 |
| 10 | batch | f3_posterior | 6.0000e-06 | 8.0000e-06 | 5.0000e-06 | 0.0592 | 0.0592 | 6.0603 | 8.2750 |
| 10 | batch | edge0_mid | 7.0000e-06 | 8.0000e-06 | 5.0000e-06 | 0.0592 | 0.0592 | 7.0608 | 8.2749 |
| 10 | batch | edge0_ask | 8.0000e-06 | 6.0000e-06 | 5.0000e-06 | 0.0592 | 0.0592 | 8.0613 | 6.2201 |
| 100 | ceil | f3_measured | 1.0000e-06 | 0.0000 | 1.5000e-05 | 0.0008 | 0.0008 | 1.0009 | 0.0009 |
| 100 | ceil | f3_posterior | 0.0000 | 1.0000e-06 | 1.5000e-05 | 0.0008 | 0.0008 | 0.0009 | 1.5238 |
| 100 | ceil | edge0_mid | 0.0000 | 0.0000 | 1.5000e-05 | 0.0008 | 0.0008 | 0.0009 | 0.0009 |
| 100 | ceil | edge0_ask | 2.0000e-06 | 0.0000 | 1.5000e-05 | 0.0008 | 0.0008 | 2.0009 | 0.0009 |
| 100 | batch | f3_measured | 4.0000e-06 | 0.0000 | 6.0000e-05 | 0.0054 | 0.0054 | 4.0054 | 0.0054 |
| 100 | batch | f3_posterior | 2.0000e-06 | 0.0000 | 6.0000e-05 | 0.0054 | 0.0054 | 2.0054 | 0.0054 |
| 100 | batch | edge0_mid | 4.0000e-06 | 1.0000e-06 | 6.0000e-05 | 0.0054 | 0.0054 | 4.0054 | 12.3074 |
| 100 | batch | edge0_ask | 6.0000e-06 | 1.0000e-06 | 6.0000e-05 | 0.0054 | 0.0054 | 6.0054 | 12.3074 |
| 1000 | ceil | f3_measured | 0.0000 | 0.0000 | 0.0000 | 0.0039 | 0.0039 | 0.0039 | 0.0039 |
| 1000 | ceil | f3_posterior | 0.0000 | 0.0000 | 0.0000 | 0.0039 | 0.0039 | 0.0039 | 0.0039 |
| 1000 | ceil | edge0_mid | 0.0000 | 0.0000 | 0.0000 | 0.0039 | 0.0039 | 0.0039 | 0.0039 |
| 1000 | ceil | edge0_ask | 0.0000 | 0.0000 | 0.0000 | 0.0039 | 0.0039 | 0.0039 | 0.0039 |
| 1000 | batch | f3_measured | 3.0000e-06 | 0.0000 | 0.0010 | 0.0005 | 0.0005 | 3.0005 | 0.0005 |
| 1000 | batch | f3_posterior | 5.0000e-06 | 0.0000 | 0.0010 | 0.0005 | 0.0005 | 5.0005 | 0.0005 |
| 1000 | batch | edge0_mid | 1.0000e-06 | 0.0000 | 0.0010 | 0.0005 | 0.0005 | 1.0922 | 0.0005 |
| 1000 | batch | edge0_ask | 9.0000e-06 | 1.0000e-06 | 0.0010 | 0.0005 | 0.0005 | 9.0922 | 8.3734 |
| 200000 | ceil | f3_measured | 0.0000 | 0.0000 | 5.0000e-06 | 0.0048 | 0.0048 | 0.0048 | 0.0048 |
| 200000 | ceil | f3_posterior | 0.0000 | 0.0000 | 5.0000e-06 | 0.0048 | 0.0048 | 0.0048 | 0.0048 |
| 200000 | ceil | edge0_mid | 0.0000 | 0.0000 | 5.0000e-06 | 0.0048 | 0.0048 | 0.0048 | 0.0048 |
| 200000 | ceil | edge0_ask | 0.0000 | 0.0000 | 5.0000e-06 | 0.0048 | 0.0048 | 0.0048 | 0.0048 |
| 200000 | batch | f3_measured | 5.0000e-06 | 1.0000e-06 | 0.0100 | 1.3456e-07 | 1.3456e-07 | 5.0000 | 1.7788 |
| 200000 | batch | f3_posterior | 5.0000e-06 | 2.0000e-06 | 0.0100 | 1.3456e-07 | 1.3456e-07 | 5.0000 | 3.5575 |
| 200000 | batch | edge0_mid | 8.0000e-06 | 0.0000 | 0.0100 | 1.3456e-07 | 1.3456e-07 | 8.0000 | 1.3456e-07 |
| 200000 | batch | edge0_ask | 1.0000e-06 | 4.0000e-06 | 0.0100 | 1.3456e-07 | 1.3456e-07 | 1.0000 | 7.1150 |

- Every MC cell has a price-matched breakeven placebo (`p=C`) at the same ticket cost/fee; the placebo P(goal) is shown in the tables and stored per cell in JSON. Bold play only differs from the all-in ladder near the goal (partial staking to hit $1M exactly); with negative EV both have tiny reach probabilities and median final wealth near zero.
- **Hypothesis answer:** across all M and regimes, measured-drag P(goal) is <=~5e-6 (upper 95% CI <=~2e-5) and overlaps the price-matched placebo (0 to ~1.5e-5); bold vs ladder ordering flips across M/regimes with overlapping CIs (e.g., f3_measured M=2 ladder 5e-6 vs bold 2e-6; f3_posterior M=2 bold 5e-6 vs ladder 0), and fractional Kelly is 0. Thus the hypothesis that bold play at the least-drag multiplier raises P($10 -> $1M) is **not supported**; bold and ladder are indistinguishable from each other and from zero, and both are below the breakeven placebo.

## 6. Empirical F3 real-ask ticket check (distinct game/entity tickets)

| M | mix | k | n tickets | dates | mean A | mean C | realized ROI | ROI date 95% CI | note |
|---|---|---|---|---|---|---|---|---|---|
| 2 | 45-55x1 | 1 | 2000 | 14 | 0.492700 | 0.512700 | -9.19% | [-15.58%, -1.74%] | p_cal=0.473974, analytic ROI cal=-7.63% |
| 3 | 45-55x1,75-85x2 | 3 | 2000 | 14 | 0.313535 | 0.333535 | -12.97% | [-18.81%, -6.33%] | p_cal=0.294442, analytic ROI cal=-11.80% |
| 5 | 45-55x2,75-85x1 | 3 | 2000 | 14 | 0.193981 | 0.212661 | -14.31% | [-23.40%, -5.96%] | p_cal=0.177384, analytic ROI cal=-17.32% |
| 10 | 45-55x3,75-85x1 | 4 | 2000 | 14 | 0.095667 | 0.105667 | -21.77% | [-33.60%, -10.61%] | p_cal=0.084160, analytic ROI cal=-20.67% |
| 20 | 45-55x4,75-85x1 | 5 | 2000 | 14 | 0.047139 | 0.057139 | -25.39% | [-39.74%, -10.51%] | p_cal=0.039895, analytic ROI cal=-30.72% |
| 50 | 45-55x5,75-85x2 | 7 | 2000 | 13 | 0.018596 | 0.028596 | -40.39% | [-65.53%, -8.76%] | p_cal=0.014961, analytic ROI cal=-48.60% |
| 100 | 45-55x6,75-85x2 | 8 | 2000 | 12 | 0.008983 | 0.018983 | -74.08% | [-89.60%, -53.03%] | p_cal=0.006946, analytic ROI cal=-64.06% |
| 1000 | 45-55x9,75-85x2 | 11 | 2000 | 10 | 0.001087 | 0.011087 | -91.06% | [-100.00%, -78.16%] | p_cal=0.000748, analytic ROI cal=-93.65% |
| 100000 | 45-55x16 | 16 | skipped | - | - | - | - | - | k_total>25 or M>1000: distinct-game single-date ticket infeasible/too deep |
| 200000 | 45-55x17 | 17 | skipped | - | - | - | - | - | k_total>25 or M>1000: distinct-game single-date ticket infeasible/too deep |

- Tickets are sampled from actual F3 test legs with distinct `game_key` and `entity` within each ticket (one leg per game/entity), real asks and real outcomes; deep tickets (k>25 or M>1000) are not single-date feasible and are marked skipped. The 14-date test window fails the >=15-date gate and no empirical ROI cell has CI lower bound > 0.

## 7. Historical seasons walk-forward (real-vig consensus_main, NBA)

| test season | train rows | test rows | test dates | M_best | mix | A | C | ROI hit | ROI cal | ROI date CI | bold P(goal) | ladder P(goal) | bold med final | ladder med final | bold EV | ladder EV |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2024-25 | 49163 | 50028 | 161 | 10 | 55-65x4 | 0.118596 | 0.128596 | -26.96% | -25.75% | [-31.48%, -22.72%] | 0.0000 | 0.0000 | 0.0981 | 0.0981 | 0.0953 | 0.0954 |
| 2025-26 | 99191 | 47096 | 159 | 10 | 55-65x4 | 0.119438 | 0.129438 | -26.19% | -25.78% | [-30.71%, -21.90%] | 0.0000 | 0.0000 | 0.0332 | 0.0332 | 0.0326 | 0.0326 |

- Train seasons < test season only (2023-24 -> 2024-25; 2023-24..2024-25 -> 2025-26); exact ceil per-contract fee; real-vig `consensus_main` only (translated_main_fair never used). M_best selected on train drag/L to avoid test peeking.

## 8. Feature discovery (5 new candidates, strict WF OOS + BH/Holm)

New candidate variables built from local box/schedule/snapshot tables (strictly prior or slate-level pregame information, no leakage):

- `slate_ask_iqr_sport`: nonnull 60,654 (100.0%); mean=1.1103, p10=1.0462, p90=1.1613.
- `game_valid_leg_count`: nonnull 60,654 (100.0%); mean=145.2548, p10=32.0000, p90=277.0000.
- `team_games_prev5d`: nonnull 36,270 (59.8%); mean=1.9045, p10=1.0000, p90=3.0000.
- `player_pts_per_min_form5`: nonnull 18,081 (29.8%); mean=0.0018, p10=-0.1590, p90=0.1700.
- `quote_span_minutes`: nonnull 57,633 (95.0%); mean=991.4860, p10=239.6000, p90=1593.3900.

- Definitions: `slate_ask_iqr_sport` = (q75-q25)/median ask within ET slate x sport (pricing dispersion); `game_valid_leg_count` = valid settled legs in the same game (opportunity breadth); `team_games_prev5d` = team games in the prior 5 calendar days from nba_games/nhl_games (fatigue/physicality); `player_pts_per_min_form5` = NBA player prior-5 minus prior-5-to-10 points per minute (opportunity quality/hidden luck); `quote_span_minutes` = latest minus earliest pregame snapshot minutes-to-tip per ticker+side (market attention span).
- WF tests: 112 cells (84 calibration, 28 selection; 60 skipped for <120 train rows). Fixed train 12-03..12-10 and daily expanding; test 12-11..12-27 (14 ET dates). WF logistic hit~logit(ask)+winsorized(z(-3,3)) feature; cells with <120 train rows skipped; selection top-quartile vs date x 5c ask bin price-matched placebo.

**Top calibration cells (smallest p; negative delta = feature model beats logit(ask) baseline):**

| scheme | feature | sample | metric | n | dates | mean delta | t | p | BH global | Holm global |
|---|---|---|---|---|---|---|---|---|---|---|
| expanding | slate_ask_iqr_sport | all | logloss_ask | 38811 | 14 | -0.000312 | -8.65 | 9.4633e-07 | 2.4911e-05 | 0.0001 |
| expanding | game_valid_leg_count | all | logloss_ask | 38811 | 14 | -0.000311 | -8.61 | 9.8853e-07 | 2.4911e-05 | 0.0001 |
| expanding | quote_span_minutes | all | logloss_ask | 35790 | 13 | -0.000304 | -8.10 | 3.2993e-06 | 6.9285e-05 | 0.0004 |
| expanding | quote_span_minutes | all | brier_mid | 35790 | 13 | 0.000054 | 6.54 | 2.7734e-05 | 0.0004 | 0.0033 |
| expanding | game_valid_leg_count | all | brier_mid | 38811 | 14 | 0.000050 | 6.28 | 2.8170e-05 | 0.0004 | 0.0033 |

**Top selection cells (top quartile vs date x 5c price-matched placebo):**

| scheme | feature | band | n | dates | obs ROI | placebo ROI | p | BH global | Holm global |
|---|---|---|---|---|---|---|---|---|---|
| expanding | quote_span_minutes | high | 1098 | 8 | -1.16% | -2.28% | 0.2400 | 0.4652 | 1.0000 |
| fixed | slate_ask_iqr_sport | high | 1049 | 8 | -3.90% | -2.70% | 0.2667 | 0.4941 | 1.0000 |
| expanding | game_valid_leg_count | all | 6981 | 11 | -11.56% | -9.54% | 0.2800 | 0.5113 | 1.0000 |
| fixed | player_pts_per_min_form5 | all | 3625 | 12 | -12.39% | -9.92% | 0.3000 | 0.5324 | 1.0000 |
| expanding | slate_ask_iqr_sport | high | 1130 | 9 | -3.55% | -2.61% | 0.3600 | 0.5997 | 1.0000 |

## 9. Brier / log-loss gate

- Calibrated logistic (hit ~ logit(ask)) on test: Brier model 0.13331 vs mid 0.13327 vs ask 0.13338; logloss model 0.42602 vs mid 0.42580 vs ask 0.42635.
- Beats Kalshi mid on both Brier and log-loss = False. B1_market_close: INCONCLUSIVE: no full real-vig consensus_main baseline for Dec-2026 Kalshi prop legs (historical consensus_main exists only through 2025-26; sharp_event_odds NBA player_* close lines cover only 2026-12-16..27 partial subset and were not merged); Kalshi-mid comparison fails. -> gate False.

## 10. Multiple testing + gates

- Ledger: 126 tests with finite p=126; global BH q<=0.05: 33; global Holm: 24; family BH: 35; family Holm: 33. Global-Holm passes by family: {'calibration_gate': 0, 'empirical_f3_roi': 2, 'feature_calib': 20, 'feature_selection': 0, 'historical_wf': 2}.
- Top global-Holm cells (none is a positive-ROI/edge cell):
  - historical_wf | 2024-25_M_best_ticket_roi | consensus_main | roi_vs_0 | point -0.269591 | p 0.0000 | global Holm 0.0000
  - historical_wf | 2025-26_M_best_ticket_roi | consensus_main | roi_vs_0 | point -0.261926 | p 0.0000 | global Holm 0.0000
  - empirical_f3_roi | ticket_M1000 | real_ask | roi_vs_0 | point -0.910627 | p 7.9822e-08 | global Holm 9.8979e-06
  - feature_calib | slate_ask_iqr_sport | all | logloss_ask | point -0.000312 | p 9.4633e-07 | global Holm 0.0001
  - feature_calib | game_valid_leg_count | all | logloss_ask | point -0.000311 | p 9.8853e-07 | global Holm 0.0001
- Positive-ROI/positive-edge betting cells passing global BH+Holm: 0.
- Feature calibration cells with global BH q<=0.05: beneficial (negative delta)=16, harmful (positive delta)=7; none is an ROI proof.
- EDGE gate components: n>=50 & >=15 ET dates = False; OOS fee-adjusted ROI>0 with game/date 95% CI lower bound>0 = False; BH q<=0.05 & Holm = False; model beats Kalshi mid & B1_market_close on Brier/log-loss = False; F3 coverage gate = True. -> **EDGE=False**, **DEPLOYABLE_FIX=False**.
- **Why it missed EDGE:** All policies under measured real F3 drag are negative EV (test per-leg ROI -9.31%, test dates 14 < 15 gate). Because the exact per-contract ceil fee makes C=A+0.01 for any ticket with A<=~0.14, a single ticket cannot net 100,000x; reaching $1M from $10 requires at least 3 consecutive stage wins at net <=~100x per stage, and the probability of that chain under measured drag is ~0 for every bold/ladder/fractional-Kelly cell (MC 1,000,000 paths; ceil-fee max observed P(goal)=1.100e-05, max upper 95% bound=1.970e-05). Bold staking only improves over always-all-in ladders near the goal; with negative EV and a hard fee floor it cannot create positive reach probability of practical size. No feature passes BH/Holm for selection ROI (some feature-calibration cells slightly beat the logit(ask) baseline, delta~-0.0003 logloss, but the fixed calibration gate loses to Kalshi mid and no selection cell has positive ROI vs placebo), every empirical real-ask ticket ROI CI is negative or spans 0, and the calibrated leg model does not beat Kalshi mid on Brier/log-loss with no B1_market_close baseline.

## 11. Next branches

1. Forward paper-test the per-contract vs batched-order fee mechanics on >=15 new settled ET dates, recording actual multi-contract fill fees and order sizes, and re-estimate the feasible single-ticket net-multiplier frontier (A<=0.14 fee floor vs proportional 7% fee) before comparing bold single longshot tickets with multi-stage ladders.
2. Pre-register a bold-play variant with fee-amortized order sizing (N>=100 contracts per order) and a price-matched breakeven placebo, plus a richer train window (more than 8 ET dates) to stabilize drag-by-multiplier ranking; do not use a single train-selected least-drag multiplier until band ranking is stable across >=2 disjoint windows.

## 12. Artifacts and hygiene

- Report: `/workspace/master-betting/research/freebuff_runs/fbq930_strat_bold_play_vs_ladder_reach_probability.md`; metrics: `/workspace/master-betting/research/freebuff_runs/fbq930_strat_bold_play_vs_ladder_reach_probability.json`; script: `/workspace/master-betting/research/freebuff_runs/fbq930_strat_bold_play_vs_ladder_reach_probability.py`.
- Frozen evaluator ran=True rc=0 blind_rc=0; temp files deleted=True.
- OOS predictions kept: **False** (verdict NO EDGE is not EDGE/DEPLOYABLE FIX); `/workspace/master-betting/research/freebuff_runs/fbq930_strat_bold_play_vs_ladder_reach_probability_preds.csv` not written. No intermediate prediction/panel dumps kept; no shared input parquet deleted; no git-tracked report overwritten; no git commit/push; MASTER_FINDINGS appended 5-line verified summary.
