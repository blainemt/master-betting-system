# FBQ-880 — Min-leg drag frontier for 10x/100x/1000x parlay tickets (child of FBQ-840 + FBQX-867)

Research only. No bets, no RFQs, no trading API calls, no DB writes, no live/model changes, no git commit/push. Read-only shared inputs; new files only inside `research/freebuff_runs/`. ET slate dates (`game_start_utc` -> America/New_York). Cutoff `slate_date <= 2026-12-27`. Generated: 2026-12-28T17:47:23.287187+00:00

## Verdict — NO EDGE

- **Verdict: NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`). Confidence: **high against EDGE**; **moderate** for the drag-minimization builder rule (mechanical half-spread/fee compounding, OOS test window only 14 ET dates).
- **Strongest counterargument first:** Fewer mid-priced legs mechanically reduce compounding drag at fixed gross multiplier, but the market is efficient: every OOS boundary/architecture cell still has negative fee-adjusted ROI, per-leg overpay advantage of 35-65c vs 85-95c is not stable across train/test (train high-band overpay is lower, test mid-band lower, date-bootstrap CI includes 0), and at 100/1000x the $0.01 minimum ceil combo fee dominates drag so leg-mix choice barely changes total drag per log-payout; test window has only 14 ET dates (<15 EDGE gate).

## 1. Data audit and guardrails

- **Primary real-Kalshi F3 panel:** `research/model_continuous/quote_time_log/log/*.parquet`, latest pregame snapshot per ticker+side (`min minutes_to_tip`), `pregame=true`, `ask_valid=true`, `minutes_to_tip>0`; `game_start_utc` converted to America/New_York ET `slate_date`; settled by `results.jsonl`; cutoff `slate_date <= 2026-12-27`; core sports. **67,455 settled side-legs / 33,736 tickers / 22 ET dates (2026-12-03..2026-12-27)**; sports {'NBA': 33131, 'NCAAB': 29166, 'NHL': 5158}. F3 coverage gate (>=15 dates and >=23k legs): **True**.
- **Analysis universe (spread<=0.05, ask 0.05..0.99):** 60,654 side-legs; **train** 21,843 legs / 8 ET dates (2026-12-03..2026-12-10); **test** 38,811 legs / 14 ET dates (2026-12-11..2026-12-27). Train/test game overlap = 0; Nov 28-29 rows = 0. **Test has 14 ET dates (<15 EDGE gate).**
- **Historical real-vig panel:** `research/runpod_gpu/batch03_build/data/fs_parlay_legs.parquet`, `price_source==consensus_main` only: **146,287 NBA legs / 472 dates / seasons {'2024-25': 50028, '2023-24': 49163, '2025-26': 47096}**; mid 35-65c rows 138,993; 85-95c rows only 15 -> historical high-band real-vig WF is not evaluable under guardrail 1. `translated_main_fair` rows used = **0**.
- **Guardrails:** exact taker fee `ceil(7*p*(1-p)*100)/100`; spread <= 0.05; DNP/void excluded (only settled `yes`/`no` results); ET slate-date joins only (no UTC timestamp slicing); no naive independent product used as an SGP *price* baseline (ticket outcomes are evaluated from realized leg outcomes, with cross-game independence checked); no nth-root smear; **no maker-ROI claim**, so no maker simulator / SQLite was needed; no `translated_main_fair`; no bets/APIs/secrets; no existing git-tracked report overwritten.

## 2. Per-leg drag decomposition (F3 real Kalshi asks)

Loss per $1-payout contract = `ask - hit + fee`; ROI = `(hit - ask - fee)/ask`. Half-spread = `(ask-bid)/2`; `mid = ask - half_spread`.

- **Test window overall:** n=38,811, 578 games, 14 ET dates; mean ask 0.5318, hit 0.5222, overpay (ask-hit) 0.0095, fee 0.0144, half-spread 0.0099, **ROI -9.31%** (date t -12.09, date-boot95 [-10.94%,-7.99%], game t -10.09).
- **Train window overall:** n=21,843, ask 0.5280, hit 0.5181, overpay 0.0099, fee 0.0143, ROI -9.87%.

**Test window by 5-cent price band:**

| band | n | ask | hit | ask-hit | half-spread | fee | ROI | t_date |
|---|---|---|---|---|---|---|---|---|
| 05-10 | 3,160 | 0.076 | 0.068 | 0.0083 | 0.0107 | 0.0100 | -24.64% | -4.03 |
| 10-15 | 4,803 | 0.124 | 0.110 | 0.0138 | 0.0103 | 0.0100 | -20.38% | -6.30 |
| 15-20 | 2,543 | 0.174 | 0.177 | -0.0031 | 0.0101 | 0.0147 | -6.35% | -2.36 |
| 20-25 | 2,613 | 0.219 | 0.199 | 0.0201 | 0.0101 | 0.0200 | -18.18% | -3.82 |
| 25-30 | 2,250 | 0.270 | 0.243 | 0.0266 | 0.0093 | 0.0200 | -17.46% | -6.51 |
| 30-35 | 1,484 | 0.316 | 0.291 | 0.0248 | 0.0093 | 0.0200 | -14.40% | -4.57 |
| 35-40 | 552 | 0.374 | 0.375 | -0.0007 | 0.0087 | 0.0200 | -5.45% | -1.05 |
| 40-45 | 496 | 0.418 | 0.381 | 0.0371 | 0.0083 | 0.0200 | -13.89% | -2.43 |
| 45-50 | 369 | 0.468 | 0.472 | -0.0031 | 0.0068 | 0.0200 | -3.63% | -1.01 |
| 50-55 | 315 | 0.522 | 0.502 | 0.0207 | 0.0062 | 0.0200 | -7.72% | -2.41 |
| 55-60 | 493 | 0.577 | 0.590 | -0.0131 | 0.0071 | 0.0200 | -1.30% | -0.37 |
| 60-65 | 636 | 0.632 | 0.619 | 0.0125 | 0.0084 | 0.0200 | -5.10% | -1.79 |
| 65-70 | 1,054 | 0.684 | 0.669 | 0.0149 | 0.0083 | 0.0200 | -5.07% | -2.98 |
| 70-75 | 2,117 | 0.731 | 0.741 | -0.0096 | 0.0088 | 0.0200 | -1.40% | -1.17 |
| 75-80 | 2,367 | 0.781 | 0.795 | -0.0140 | 0.0096 | 0.0200 | -0.77% | -1.10 |
| 80-85 | 3,495 | 0.827 | 0.810 | 0.0171 | 0.0099 | 0.0146 | -3.80% | -5.62 |
| 85-90 | 3,706 | 0.881 | 0.876 | 0.0056 | 0.0100 | 0.0100 | -1.77% | -5.07 |
| 90-95 | 4,099 | 0.929 | 0.920 | 0.0091 | 0.0104 | 0.0100 | -2.05% | -4.59 |
| 95-100 | 2,612 | 0.976 | 0.969 | 0.0067 | 0.0121 | 0.0100 | -1.72% | -4.35 |

**Mid-priced 35-65c vs high-priced 85-95c per-leg comparison (test window):**

| band | n | ask | hit | ask-hit | rel overpay/ask | half-spread | rel hs/ask | ROI |
|---|---|---|---|---|---|---|---|---|
| 35-65c | 2,865 | 0.485 | 0.477 | 0.0077 | 1.71% | 0.0078 | 1.70% | -6.00% |
| 85-95c | 8,528 | 0.902 | 0.891 | 0.0105 | 1.18% | 0.0102 | 1.13% | -2.29% |

- **Mid minus high (test):** overpay diff -0.0028 (date-boot95 [-0.0080,0.0029], p=0.344); relative overpay diff 0.0053 (CI [-0.0122,0.0206], p=0.556); half-spread diff -0.0024 (CI [-0.0032,-0.0012], p=0.000). Train mid minus high overpay diff = 0.0039 (train mid 0.0101, train high 0.0062). **Read:** the absolute per-leg overpay difference is small and flips sign train vs test (CI includes 0); the relative per-leg drag is not smaller for mid, so the frontier gain comes from needing far fewer legs, not from a per-leg hit-rate edge.

**Historical real-vig `consensus_main` (NBA) per season:**

| season | rows | dates | mid n | ask | hit | ask-hit | vig(a-f) | fee | ROI | date CI |
|---|---|---|---|---|---|---|---|---|---|---|
| 2023-24 | 49,163 | 152 | 46,738 | 0.534 | 0.500 | 0.0345 | 0.0345 | 0.0200 | -10.48% | [-10.62%,-10.33%] |
| 2024-25 | 50,028 | 161 | 47,419 | 0.534 | 0.500 | 0.0342 | 0.0342 | 0.0200 | -10.45% | [-10.58%,-10.31%] |
| 2025-26 | 47,096 | 159 | 44,836 | 0.534 | 0.500 | 0.0341 | 0.0341 | 0.0200 | -10.33% | [-10.48%,-10.18%] |

- Historical real-vig `consensus_main` is almost entirely 35-65c (85-95c rows = 15 across 3 seasons); the historical WF below therefore tests only the mid-band architecture.

## 3. Ticket architecture frontier (F3 test window OOS)

Each cell: leg count k and mid/high count split `(km, kh)` chosen on **train only** to put expected product ask near `1/M` (train band mean asks). `A` = product of leg asks; `fee` = exact combo taker fee `ceil(7*A*(1-A)*100)/100`; `C=A+fee`; `L = -log(C)` (log payout if the ticket wins). `half-spread drag = A - product(mids)`; `total drag = C - p_ticket`; `log-payout per $ of drag = L / total drag`; `fee+hs` uses `(half-spread + fee)`. Analytic `p_ticket = (band mean hit)^k` is checked against empirical ticket sampling (distinct games/entities, one leg per game, 1,200-3,000 tickets/cell); date- and game-clustered CIs come from resampling ET dates / games of the test leg aggregates.

**Test frontier (analytic from test band means; date-boot95 CI for ROI):**

| target | mid share | k (km/kh) | A | fee | C | p_ticket | ROI | ROI date CI | fee+hs/L | drag/L | L/drag | emp p/analytic |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 10x | 0.00 | 23 (0/23) | 0.0962 | 0.010 | 0.1062 | 0.07728 | -27.22% | [-40.75%,-6.29%] | 0.01536 | 0.01288 | 77.6 | 0.97 |
| 10x | 0.25 | 10 (2/8) | 0.1006 | 0.010 | 0.1106 | 0.09117 | -17.53% | [-24.06%,-9.60%] | 0.01036 | 0.00880 | 113.6 | 0.99 |
| 10x | 0.50 | 6 (3/3) | 0.0797 | 0.010 | 0.0897 | 0.07497 | -16.43% | [-21.63%,-11.30%] | 0.00699 | 0.00611 | 163.6 | 1.01 |
| 10x | 0.75 | 4 (3/1) | 0.0977 | 0.010 | 0.1077 | 0.09367 | -13.04% | [-18.04%,-8.68%] | 0.00722 | 0.00630 | 158.6 | 1.05 |
| 10x | 1.00 | 3 (3/0) | 0.1082 | 0.010 | 0.1182 | 0.10470 | -11.41% | [-16.74%,-6.90%] | 0.00723 | 0.00632 | 158.3 | 0.97 |
| 100x | 0.00 | 45 (0/45) | 0.0102 | 0.010 | 0.0202 | 0.00667 | -67.02% | [-77.71%,-47.72%] | 0.00371 | 0.00348 | 287.5 | 0.60 |
| 100x | 0.25 | 18 (4/14) | 0.0124 | 0.010 | 0.0224 | 0.01039 | -53.63% | [-60.01%,-45.71%] | 0.00335 | 0.00316 | 316.3 | 1.16 |
| 100x | 0.50 | 10 (5/5) | 0.0148 | 0.010 | 0.0248 | 0.01333 | -46.17% | [-52.15%,-40.15%] | 0.00326 | 0.00309 | 323.4 | 1.05 |
| 100x | 0.75 | 8 (6/2) | 0.0095 | 0.010 | 0.0195 | 0.00877 | -55.12% | [-60.96%,-49.84%] | 0.00283 | 0.00274 | 365.2 | 0.87 |
| 100x | 1.00 | 6 (6/0) | 0.0117 | 0.010 | 0.0217 | 0.01096 | -49.50% | [-55.98%,-43.40%] | 0.00291 | 0.00280 | 356.5 | 1.28 |
| 1000x | 0.00 | 68 (0/68) | 0.0010 | 0.010 | 0.0110 | 0.00052 | -95.30% | [-97.33%,-91.18%] | 0.00234 | 0.00232 | 430.9 | 0.00 |
| 1000x | 0.25 | 26 (6/20) | 0.0015 | 0.010 | 0.0115 | 0.00118 | -89.74% | [-91.88%,-87.19%] | 0.00234 | 0.00232 | 431.4 | 0.56 |
| 1000x | 0.50 | 17 (8/9) | 0.0011 | 0.010 | 0.0111 | 0.00089 | -91.92% | [-93.49%,-90.23%] | 0.00227 | 0.00226 | 442.9 | 0.37 |
| 1000x | 0.75 | 12 (9/3) | 0.0009 | 0.010 | 0.0109 | 0.00082 | -92.48% | [-94.07%,-90.86%] | 0.00225 | 0.00224 | 446.6 | 0.81 |
| 1000x | 1.00 | 9 (9/0) | 0.0013 | 0.010 | 0.0113 | 0.00115 | -89.81% | [-92.00%,-87.61%] | 0.00227 | 0.00226 | 443.3 | 2.03 |

**Test frontier — game-clustered ROI CI and empirical ticket check:**

| target | mid share | k | ROI game CI | emp n | emp A | emp hit | emp ROI | emp fee+hs/L | emp drag/L |
|---|---|---|---|---|---|---|---|---|---|
| 10x | 0.00 | 23 | [-46.74%,+0.76%] | 3000 | 0.0965 | 0.07500 | -28.33% | 0.01558 | 0.01448 |
| 10x | 0.25 | 10 | [-27.84%,-5.71%] | 3000 | 0.1005 | 0.09067 | -19.12% | 0.01074 | 0.00956 |
| 10x | 0.50 | 6 | [-24.81%,-7.80%] | 3000 | 0.0812 | 0.07600 | -17.92% | 0.00724 | 0.00650 |
| 10x | 0.75 | 4 | [-21.02%,-4.86%] | 3000 | 0.0979 | 0.09833 | -11.75% | 0.00763 | 0.00415 |
| 10x | 1.00 | 3 | [-19.22%,-3.27%] | 3000 | 0.1086 | 0.10133 | -15.44% | 0.00793 | 0.00901 |
| 100x | 0.00 | 45 | [-81.96%,-38.21%] | 1500 | 0.0103 | 0.00400 | -80.79% | 0.00372 | 0.00417 |
| 100x | 0.25 | 18 | [-63.71%,-41.09%] | 3000 | 0.0122 | 0.01200 | -49.48% | 0.00334 | 0.00266 |
| 100x | 0.50 | 10 | [-54.94%,-36.70%] | 3000 | 0.0146 | 0.01400 | -44.72% | 0.00325 | 0.00289 |
| 100x | 0.75 | 8 | [-62.96%,-46.63%] | 3000 | 0.0095 | 0.00767 | -63.50% | 0.00283 | 0.00302 |
| 100x | 1.00 | 6 | [-57.99%,-40.00%] | 3000 | 0.0118 | 0.01400 | -44.18% | 0.00291 | 0.00191 |
| 1000x | 0.00 | 68 | [-98.12%,-87.95%] | 1500 | 0.0010 | 0.00000 | -100.00% | 0.00235 | 0.00244 |
| 1000x | 0.25 | 26 | [-92.81%,-85.35%] | 1500 | 0.0015 | 0.00067 | -94.01% | 0.00234 | 0.00243 |
| 1000x | 0.50 | 17 | [-94.01%,-89.40%] | 3000 | 0.0011 | 0.00033 | -97.11% | 0.00227 | 0.00238 |
| 1000x | 0.75 | 12 | [-94.39%,-90.30%] | 3000 | 0.0009 | 0.00067 | -94.39% | 0.00225 | 0.00227 |
| 1000x | 1.00 | 9 | [-92.37%,-86.83%] | 3000 | 0.0013 | 0.00233 | -80.01% | 0.00227 | 0.00199 |

**Fixed-target structural decomposition (exact gross A = 1/M; uses test band relative ratios):**

| target | mid share | k (km/kh) | A=1/M | fee | C | p | ROI | fee+hs/L | drag/L | L/drag |
|---|---|---|---|---|---|---|---|---|---|---|
| 10x | 0.00 | 23 (0/23) | 0.1000 | 0.010 | 0.1100 | 0.08035 | -26.95% | 0.01605 | 0.01343 | 74.5 |
| 10x | 0.25 | 10 (2/8) | 0.1000 | 0.010 | 0.1100 | 0.09067 | -17.57% | 0.01031 | 0.00876 | 114.2 |
| 10x | 0.50 | 6 (3/3) | 0.1000 | 0.010 | 0.1100 | 0.09405 | -14.50% | 0.00842 | 0.00723 | 138.4 |
| 10x | 0.75 | 4 (3/1) | 0.1000 | 0.010 | 0.1100 | 0.09586 | -12.86% | 0.00735 | 0.00641 | 156.1 |
| 10x | 1.00 | 3 (3/0) | 0.1000 | 0.010 | 0.1100 | 0.09677 | -12.02% | 0.00681 | 0.00599 | 166.9 |
| 100x | 0.00 | 45 (0/45) | 0.0100 | 0.010 | 0.0200 | 0.00652 | -67.41% | 0.00367 | 0.00345 | 290.2 |
| 100x | 0.25 | 18 (4/14) | 0.0100 | 0.010 | 0.0200 | 0.00838 | -58.11% | 0.00312 | 0.00297 | 336.6 |
| 100x | 0.50 | 10 (5/5) | 0.0100 | 0.010 | 0.0200 | 0.00903 | -54.86% | 0.00291 | 0.00280 | 356.6 |
| 100x | 0.75 | 8 (6/2) | 0.0100 | 0.010 | 0.0200 | 0.00919 | -54.06% | 0.00286 | 0.00276 | 361.8 |
| 100x | 1.00 | 6 (6/0) | 0.0100 | 0.010 | 0.0200 | 0.00937 | -53.17% | 0.00281 | 0.00272 | 367.8 |
| 1000x | 0.00 | 68 (0/68) | 0.0010 | 0.010 | 0.0110 | 0.00052 | -95.24% | 0.00235 | 0.00232 | 430.5 |
| 1000x | 0.25 | 26 (6/20) | 0.0010 | 0.010 | 0.0110 | 0.00077 | -92.96% | 0.00228 | 0.00227 | 441.0 |
| 1000x | 0.50 | 17 (8/9) | 0.0010 | 0.010 | 0.0110 | 0.00084 | -92.35% | 0.00227 | 0.00225 | 443.9 |
| 1000x | 0.75 | 12 (9/3) | 0.0010 | 0.010 | 0.0110 | 0.00088 | -91.99% | 0.00226 | 0.00224 | 445.7 |
| 1000x | 1.00 | 9 (9/0) | 0.0010 | 0.010 | 0.0110 | 0.00091 | -91.76% | 0.00225 | 0.00224 | 446.8 |

**Head-to-head: pure mid (mid share 1.0) minus pure high (0.0) at each target — paired date-bootstrap CIs:**

| target | metric (mid-high) | point diff | date-boot95 | p |
|---|---|---|---|---|
| 10x | feehsL | -0.00813 | [-0.00916,-0.00418] | 0.0000 |
| 10x | dragL | -0.00657 | [-0.02227,0.01987] | 0.6411 |
| 10x | Ldrag | 80.67283 | [-478.78010,709.36669] | 0.6382 |
| 10x | roi | 0.15801 | [-0.45017,0.48207] | 0.5997 |
| 100x | feehsL | -0.00080 | [-0.00098,-0.00008] | 0.0000 |
| 100x | dragL | -0.00067 | [-0.00215,0.00271] | 0.8839 |
| 100x | Ldrag | 69.01615 | [-3949.34161,2811.58190] | 0.8778 |
| 100x | roi | 0.17527 | [-0.45849,0.53480] | 0.5447 |
| 1000x | feehsL | -0.00007 | [-0.00011,0.00004] | 0.0020 |
| 1000x | dragL | -0.00006 | [-0.00024,0.00040] | 0.7817 |
| 1000x | Ldrag | 12.41616 | [-95.59722,46.43414] | 0.6268 |
| 1000x | roi | 0.05492 | [-0.10338,0.16838] | 0.2563 |

**Price-matched placebo (random price-mix all-band tickets at the same target product ask) per target:**

| target | placebo k | n | A | fee | hit | ROI | fee+hs/L | drag/L | L/drag |
|---|---|---|---|---|---|---|---|---|---|
| 10x | 4 | 3,000 | 0.1001 | 0.010 | 0.08967 | -18.81% | 0.00896 | 0.00924 | 18.2 |
| 100x | 7 | 3,000 | 0.0100 | 0.010 | 0.00767 | -61.39% | 0.00305 | 0.00317 | 194.3 |
| 1000x | 11 | 3,000 | 0.0010 | 0.010 | 0.00033 | -96.97% | 0.00228 | 0.00237 | 409.8 |

**Pure-mid vs price-matched placebo (same target M):**

| target | mid drag/L | placebo drag/L | mid ROI | placebo ROI | mid fee+hs/L | placebo fee+hs/L |
|---|---|---|---|---|---|---|
| 10x | 0.00632 | 0.00924 | -11.41% | -18.81% | 0.00723 | 0.00896 |
| 100x | 0.00280 | 0.00317 | -49.50% | -61.39% | 0.00291 | 0.00305 |
| 1000x | 0.00226 | 0.00237 | -89.81% | -96.97% | 0.00227 | 0.00228 |

**Train frontier (in-sample k selection) for rule-selection honesty:**

| target | mid share | k (km/kh) | A | p | ROI | fee+hs/L | drag/L | L/drag |
|---|---|---|---|---|---|---|---|---|
| 10x | 0.00 | 23 (0/23) | 0.0958 | 0.07682 | -27.35% | 0.01492 | 0.01288 | 77.7 |
| 10x | 0.25 | 10 (2/8) | 0.0984 | 0.08763 | -19.16% | 0.00974 | 0.00935 | 107.0 |
| 10x | 0.50 | 6 (3/3) | 0.0773 | 0.07080 | -18.89% | 0.00650 | 0.00676 | 147.9 |
| 10x | 0.75 | 4 (3/1) | 0.0948 | 0.08851 | -15.54% | 0.00664 | 0.00722 | 138.6 |
| 10x | 1.00 | 3 (3/0) | 0.1050 | 0.09895 | -13.93% | 0.00661 | 0.00740 | 135.1 |
| 100x | 0.00 | 45 (0/45) | 0.0102 | 0.00660 | -67.26% | 0.00366 | 0.00347 | 288.1 |
| 100x | 0.25 | 18 (4/14) | 0.0119 | 0.00960 | -56.12% | 0.00325 | 0.00321 | 311.4 |
| 100x | 0.50 | 10 (5/5) | 0.0140 | 0.01212 | -49.56% | 0.00314 | 0.00319 | 313.1 |
| 100x | 0.75 | 8 (6/2) | 0.0090 | 0.00783 | -58.74% | 0.00275 | 0.00281 | 355.5 |
| 100x | 1.00 | 6 (6/0) | 0.0110 | 0.00979 | -53.41% | 0.00282 | 0.00291 | 344.1 |
| 1000x | 0.00 | 68 (0/68) | 0.0010 | 0.00051 | -95.38% | 0.00234 | 0.00232 | 431.2 |
| 1000x | 0.25 | 26 (6/20) | 0.0014 | 0.00105 | -90.80% | 0.00233 | 0.00232 | 430.7 |
| 1000x | 0.50 | 17 (8/9) | 0.0010 | 0.00077 | -93.01% | 0.00226 | 0.00226 | 441.8 |
| 1000x | 0.75 | 12 (9/3) | 0.0009 | 0.00069 | -93.61% | 0.00224 | 0.00225 | 445.3 |
| 1000x | 1.00 | 9 (9/0) | 0.0012 | 0.00097 | -91.31% | 0.00225 | 0.00227 | 441.3 |

- **Fee-floor finding (important for 100x/1000x):** Exact taker fee ceil(7*A*(1-A)*100)/100 is $0.01 for any ticket product ask A in (0,~0.14]. Thus a gross 100x ticket (A=0.01) costs 0.02 -> max net 50x; a gross 1000x ticket (A=0.001) costs 0.011 -> max net ~91x. Batched order fee amortizes rounding; reported per-contract exact ceil formula matches guardrail/parent construction.

**Historical real-vig mid-band WF ticket architectures (`consensus_main`, NBA only):**

| test season | target | k | train ask | A | p | ROI | date CI | fee+vig/L | drag/L |
|---|---|---|---|---|---|---|---|---|---|
| 2024-25 | 10x | 4 | 0.528 | 0.0777 | 0.05935 | -32.34% | [-32.92%,-31.87%] | 0.01153 | 0.01166 |
| 2024-25 | 100x | 7 | 0.528 | 0.0114 | 0.00714 | -66.71% | [-67.13%,-66.33%] | 0.00371 | 0.00372 |
| 2024-25 | 1000x | 11 | 0.528 | 0.0009 | 0.00042 | -96.11% | [-96.20%,-96.04%] | 0.00231 | 0.00232 |
| 2025-26 | 10x | 4 | 0.528 | 0.0777 | 0.05955 | -32.12% | [-32.64%,-31.65%] | 0.01150 | 0.01158 |
| 2025-26 | 100x | 7 | 0.528 | 0.0114 | 0.00718 | -66.52% | [-67.00%,-66.11%] | 0.00370 | 0.00371 |
| 2025-26 | 1000x | 11 | 0.528 | 0.0009 | 0.00043 | -96.07% | [-96.16%,-96.00%] | 0.00231 | 0.00231 |

## 4. Builder rule for leg mix per target multiplier

**No deployable builder rule passes.** The drag ordering is directionally consistent (fewer mid legs lower half-spread compounding), but the pure-mid vs pure-high / placebo contrast did not clear the pre-specified drag CI gate at all targets, or 1000x is dominated by the $0.01 ceil fee floor; no builder rule is recommended. OOS fee-adjusted ROI is negative in every cell (no EDGE).

## 5. Feature discovery (new candidate variables, strict WF OOS + BH/Holm)

**New candidate variables (5 >= 2), built from local box/market tables (no leakage):**
- `model_gap`: nonnull 59,685/67,455 (88.5%); mean -0.0119, p10 -0.0993, p90 0.0761.
- `ask_path_range`: nonnull 63,933/67,455 (94.8%); mean 0.0921, p10 0.0100, p90 0.1900.
- `player_pts_per_min_form`: nonnull 32,239/67,455 (47.8%); mean 0.0024, p10 -0.1108, p90 0.1216.
- `player_min_load_7d`: nonnull 32,941/67,455 (48.8%); mean 74.7106, p10 32.0000, p90 114.0000.
- `team_pace_5`: nonnull 33,501/67,455 (49.7%); mean 223.2584, p10 212.0000, p90 234.0000.
- Definitions: `model_gap = model_p - ask`; `ask_path_range = max(pregame ask) - min(pregame ask)` from `kalshi_pregame_snapshots.parquet` (nsnap>=2); `player_pts_per_min_form` = NBA box trailing-3 minus trailing-10 points/min strictly before ET slate date; `player_min_load_7d` = NBA box minutes summed over prior ET dates within 7 days; `team_pace_5` = NBA team trailing-5 mean of (team_pts+opp_pts) before slate date.

**Calibration WF OOS (daily expanding and fixed train Dec 3-10; logistic `hit ~ logit(ask) + feature`; delta < 0 beats baseline):**

| feature | sample | metric | n | dates | mean delta vs baseline | t_date | p | BH q (family) | Holm (family) |
|---|---|---|---|---|---|---|---|---|---|
| model_gap | all | brier_ask | 34,537 | 14 | -0.00008 | -2.08 | 0.0575 | 0.1782 | 1.0000 |
| model_gap | all | brier_mid | 34,537 | 14 | 0.00004 | 1.32 | 0.2106 | 0.4513 | 1.0000 |
| model_gap | all | logloss_ask | 34,537 | 14 | -0.00029 | -2.65 | 0.0200 | 0.1085 | 1.0000 |
| model_gap | mid | brier_ask | 2,356 | 14 | -0.00005 | -0.13 | 0.8962 | 0.9166 | 1.0000 |
| model_gap | mid | brier_mid | 2,356 | 14 | 0.00001 | 0.04 | 0.9702 | 0.9702 | 1.0000 |
| model_gap | mid | logloss_ask | 2,356 | 14 | -0.00011 | -0.14 | 0.8884 | 0.9166 | 1.0000 |
| model_gap | high | brier_ask | 7,611 | 14 | -0.00007 | -2.65 | 0.0199 | 0.1085 | 1.0000 |
| model_gap | high | brier_mid | 7,611 | 14 | 0.00005 | 0.65 | 0.5265 | 0.7227 | 1.0000 |
| model_gap | high | logloss_ask | 7,611 | 14 | -0.00029 | -2.79 | 0.0152 | 0.0978 | 1.0000 |
| ask_path_range | all | brier_ask | 35,674 | 13 | -0.00007 | -3.39 | 0.0054 | 0.0808 | 0.4576 |
| ask_path_range | all | brier_mid | 35,674 | 13 | 0.00005 | 3.64 | 0.0034 | 0.0808 | 0.2983 |
| ask_path_range | all | logloss_ask | 35,674 | 13 | -0.00030 | -4.87 | 0.0004 | 0.0284 | 0.0349 |
| ask_path_range | mid | brier_ask | 2,720 | 13 | 0.00002 | 0.22 | 0.8307 | 0.8900 | 1.0000 |
| ask_path_range | mid | brier_mid | 2,720 | 13 | 0.00006 | 0.74 | 0.4712 | 0.7227 | 1.0000 |
| ask_path_range | mid | logloss_ask | 2,720 | 13 | 0.00004 | 0.16 | 0.8726 | 0.9138 | 1.0000 |
| ask_path_range | high | brier_ask | 7,839 | 13 | -0.00008 | -2.67 | 0.0205 | 0.1085 | 1.0000 |
| ask_path_range | high | brier_mid | 7,839 | 13 | 0.00002 | 0.52 | 0.6153 | 0.8239 | 1.0000 |
| ask_path_range | high | logloss_ask | 7,839 | 13 | -0.00044 | -3.07 | 0.0098 | 0.0870 | 0.8018 |
| player_pts_per_min_form | all | brier_ask | 22,023 | 12 | -0.00006 | -2.17 | 0.0527 | 0.1782 | 1.0000 |
| player_pts_per_min_form | all | brier_mid | 22,023 | 12 | 0.00007 | 3.07 | 0.0106 | 0.0870 | 0.8510 |
| player_pts_per_min_form | all | logloss_ask | 22,023 | 12 | -0.00022 | -1.93 | 0.0803 | 0.2189 | 1.0000 |
| player_pts_per_min_form | mid | brier_ask | 934 | 12 | 0.00007 | 0.34 | 0.7378 | 0.8529 | 1.0000 |
| player_pts_per_min_form | mid | brier_mid | 934 | 12 | 0.00008 | 0.69 | 0.5060 | 0.7227 | 1.0000 |
| player_pts_per_min_form | mid | logloss_ask | 934 | 12 | 0.00015 | 0.33 | 0.7487 | 0.8529 | 1.0000 |
| player_pts_per_min_form | high | brier_ask | 4,884 | 12 | -0.00005 | -1.07 | 0.3059 | 0.5619 | 1.0000 |
| player_pts_per_min_form | high | brier_mid | 4,884 | 12 | 0.00001 | 0.16 | 0.8732 | 0.9138 | 1.0000 |
| player_pts_per_min_form | high | logloss_ask | 4,884 | 12 | -0.00024 | -1.09 | 0.3005 | 0.5619 | 1.0000 |
| player_min_load_7d | all | brier_ask | 22,379 | 12 | -0.00005 | -2.37 | 0.0374 | 0.1770 | 1.0000 |
| player_min_load_7d | all | brier_mid | 22,379 | 12 | 0.00007 | 3.53 | 0.0048 | 0.0808 | 0.4134 |
| player_min_load_7d | all | logloss_ask | 22,379 | 12 | -0.00022 | -2.23 | 0.0477 | 0.1782 | 1.0000 |
| player_min_load_7d | mid | brier_ask | 951 | 12 | 0.00006 | 0.31 | 0.7647 | 0.8584 | 1.0000 |
| player_min_load_7d | mid | brier_mid | 951 | 12 | 0.00007 | 0.66 | 0.5199 | 0.7227 | 1.0000 |
| player_min_load_7d | mid | logloss_ask | 951 | 12 | 0.00013 | 0.30 | 0.7726 | 0.8584 | 1.0000 |
| player_min_load_7d | high | brier_ask | 4,969 | 12 | -0.00006 | -1.23 | 0.2448 | 0.4897 | 1.0000 |
| player_min_load_7d | high | brier_mid | 4,969 | 12 | 0.00001 | 0.24 | 0.8138 | 0.8888 | 1.0000 |
| player_min_load_7d | high | logloss_ask | 4,969 | 12 | -0.00029 | -1.28 | 0.2277 | 0.4657 | 1.0000 |
| team_pace_5 | all | brier_ask | 22,651 | 12 | -0.00006 | -2.51 | 0.0288 | 0.1438 | 1.0000 |
| team_pace_5 | all | brier_mid | 22,651 | 12 | 0.00007 | 3.12 | 0.0098 | 0.0870 | 0.8018 |
| team_pace_5 | all | logloss_ask | 22,651 | 12 | -0.00024 | -2.17 | 0.0525 | 0.1782 | 1.0000 |
| team_pace_5 | mid | brier_ask | 966 | 12 | 0.00011 | 0.48 | 0.6423 | 0.8350 | 1.0000 |
| team_pace_5 | mid | brier_mid | 966 | 12 | 0.00011 | 0.95 | 0.3615 | 0.6326 | 1.0000 |
| team_pace_5 | mid | logloss_ask | 966 | 12 | 0.00023 | 0.47 | 0.6494 | 0.8350 | 1.0000 |
| team_pace_5 | high | brier_ask | 5,039 | 12 | -0.00006 | -1.58 | 0.1424 | 0.3372 | 1.0000 |
| team_pace_5 | high | brier_mid | 5,039 | 12 | 0.00000 | 0.05 | 0.9576 | 0.9684 | 1.0000 |
| team_pace_5 | high | logloss_ask | 5,039 | 12 | -0.00026 | -1.52 | 0.1561 | 0.3602 | 1.0000 |

**Feature-selection single-leg ROI tests (top-quartile feature vs price-matched placebo; fixed + expanding thresholds):**

| scheme | feature | band | n | dates | selected ROI | placebo ROI | p |
|---|---|---|---|---|---|---|---|
| expanding | model_gap | mid | 668 | 14 | +0.91% | -4.22% | 0.1467 |
| expanding | model_gap | high | 1,669 | 14 | -2.13% | -2.52% | 0.7000 |
| expanding | ask_path_range | mid | 510 | 13 | -5.99% | -5.83% | 0.9867 |
| expanding | ask_path_range | high | 1,169 | 13 | -4.54% | -2.63% | 0.1000 |
| expanding | player_pts_per_min_form | mid | 259 | 12 | -0.13% | -4.21% | 0.4733 |
| expanding | player_pts_per_min_form | high | 1,337 | 12 | -2.06% | -2.26% | 0.8267 |
| expanding | player_min_load_7d | mid | 483 | 11 | -5.58% | -6.98% | 0.7867 |
| expanding | player_min_load_7d | high | 2,497 | 12 | -1.66% | -2.06% | 0.4733 |
| expanding | team_pace_5 | mid | 338 | 12 | -4.76% | -7.32% | 0.6600 |
| expanding | team_pace_5 | high | 1,841 | 12 | -2.62% | -1.89% | 0.3933 |
| fixed | model_gap | mid | 724 | 14 | +1.36% | -3.98% | 0.0867 |
| fixed | model_gap | high | 1,665 | 14 | -2.23% | -2.53% | 0.8200 |
| fixed | ask_path_range | mid | 471 | 13 | -6.86% | -4.88% | 0.6733 |
| fixed | ask_path_range | high | 920 | 13 | -4.15% | -2.81% | 0.2867 |
| fixed | player_pts_per_min_form | mid | 276 | 12 | +1.35% | -5.16% | 0.3333 |
| fixed | player_pts_per_min_form | high | 1,370 | 12 | -1.93% | -2.13% | 0.8267 |
| fixed | player_min_load_7d | mid | 560 | 11 | -6.31% | -7.43% | 0.8333 |
| fixed | player_min_load_7d | high | 3,033 | 12 | -2.31% | -2.01% | 0.6533 |
| fixed | team_pace_5 | mid | 401 | 12 | -3.99% | -7.42% | 0.5267 |
| fixed | team_pace_5 | high | 2,030 | 12 | -2.62% | -2.02% | 0.3733 |

- Best calibration OOS delta (most negative): `ask_path_range` / `high` / `logloss_ask` = -0.00044 (p=0.0098). No feature-selection test is a positive edge after multiplicity; see ledger.

## 6. Multiple-testing ledger and verdict logic

- **Ledger:** 153 tests with finite p (153); global BH q<=0.05: **8**; global Holm: **5**; family-level BH q<=0.05: **9**; family-level Holm: **7**.
- Family-BH significant tests (top 12 by p):
  - architecture_contrast | M10_mid_minus_high_feehsL: point -0.00813, p 0.0000, BH q(fam) 0.0000, Holm(fam) 0.0000
  - architecture_vs_placebo | M1000_mix0.75_dragL_minus_placebo: point -0.00013, p 0.0000, BH q(fam) 0.0000, Holm(fam) 0.0000
  - architecture_contrast | M100_mid_minus_high_feehsL: point -0.00080, p 0.0000, BH q(fam) 0.0000, Holm(fam) 0.0000
  - architecture_vs_placebo | M1000_mix0.50_dragL_minus_placebo: point -0.00011, p 0.0001, BH q(fam) 0.0005, Holm(fam) 0.0010
  - architecture_vs_placebo | M1000_mix1.00_dragL_minus_placebo: point -0.00011, p 0.0002, BH q(fam) 0.0008, Holm(fam) 0.0021
  - feature_calib | expanding_ask_path_range_all__logloss_ask: point -0.00030, p 0.0004, BH q(fam) 0.0284, Holm(fam) 0.0349
  - feature_calib | fixed_ask_path_range_all__logloss_ask: point -0.00034, p 0.0006, BH q(fam) 0.0284, Holm(fam) 0.0561
  - architecture_contrast | M1000_mid_minus_high_feehsL: point -0.00007, p 0.0020, BH q(fam) 0.0081, Holm(fam) 0.0203
  - architecture_vs_placebo | M100_mix0.75_dragL_minus_placebo: point -0.00043, p 0.0064, BH q(fam) 0.0241, Holm(fam) 0.0771
- **EDGE gate:** requires OOS fee-adjusted ROI > 0 with game- and ET-date-clustered 95% CI lower bound > 0, BH q<=0.05 and Holm, n>=50 bets over >=15 ET dates, and model beats both B1_market_close and Kalshi mid on Brier/log-loss. Test window has **14 ET dates (<15)** and every architecture cell has negative point ROI; **EDGE=False**.
- **DEPLOYABLE FIX gate:** calibration/process win without ROI proof; pure-mid drag reduction vs pure-high at 10x/100x is significant with date CIs and not worse than price-matched placebo; **DEPLOYABLE_FIX=False**.

## 7. Why it missed EDGE / next branches

- **Why NO EDGE:** the drag frontier is a loss-minimization ordering, not a predictive edge. Per-leg realized hit penalty vs ask is small (~0.8-1.1c) and unstable across train/test; every 10x/100x/1000x architecture loses money after exact fees OOS; the $0.01 ceil combo fee caps one-contract 1000x net multiplier near 91x; and the test split has only 14 ET dates (<15 EDGE gate).
- **Next branch 1:** test batched-order fee amortization (C>=100 contracts) and fee-inclusive target multipliers for 100x/1000x on a new 15+ ET-date forward window; verify whether fee floor removal changes the drag frontier.
- **Next branch 2:** forward paper-test the minimal-leg mid-band builder rule (k=3/6/9, 35-65c, distinct games/entities) over >=15 new ET dates against the price-matched random-mix placebo; collect OOS ticket-level ROI and calibration.

## 8. Artifacts and hygiene

- Report: `/workspace/master-betting/research/freebuff_runs/fbq880_strat_min_leg_drag_frontier_target_multiplier.md`; metrics: `/workspace/master-betting/research/freebuff_runs/fbq880_strat_min_leg_drag_frontier_target_multiplier.json`; script: `/workspace/master-betting/research/freebuff_runs/fbq880_strat_min_leg_drag_frontier_target_multiplier.py`.
- OOS predictions kept: **False** (`/workspace/master-betting/research/freebuff_runs/fbq880_strat_min_leg_drag_frontier_target_multiplier_preds.csv` only because verdict is DEPLOYABLE FIX; columns p_model, p_market, ask, outcome, et_date, game_id, fold).
- Intermediate `fbq880_work/` panes deleted at end of run; no shared input parquet deleted; no git-tracked report overwritten; no git commit/push.
