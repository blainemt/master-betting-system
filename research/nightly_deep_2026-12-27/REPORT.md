# Nightly deep model improvement — 2026-12-27 PT

**Promotions: 0. Rollbacks: 0.** Flags are recorded in this report, following the Dec 23 nightly report convention. No live model, daemon, or database was changed.

## Counterarguments and scope
Most current-season data reviewed here was already exposed. The tracker contains selected legs, and legs within a game are correlated. Placed-leg records were not filtered to pregame entries. Kalshi ask is not a no-vig probability. NBA and NHL tracker probabilities beat the ask on Brier and log loss, but buying every tracked leg still lost money after fees.

Dec 26 supplied new settled data, so evaluation was rerun. All heavy evaluation ran on Agent37 (evaluation batch `b65c6170008b46e4b21960f828fbed5c`). The canonical daily grading script runs heavy local jobs and starts services, so it was not run. This cloud evaluation scores recorded served probabilities; it is not a full multi-season retraining of every sport. The new NBA experiment below is a multi-season walk-forward test.

CFB models exist (`models/v2/cfb`, `research/college_pregame_2026-11-28`) and CBB models exist (`research/cbb`). CFB is scored only on placed legs. CBB tracker data ends Dec 23; no newer CBB tracker data was scored. The November 29 holdout and Round 450 CBB capture remained sealed.

## Dec 26 results
- Dec 26 realized ticket P&L: **-$196.7684** on **$215.4268** staked, from 40 lost tickets and 2 winning cash-outs (`research/bankroll_scaling/LEDGER.md`).
- Round 549 (`d438d76ea`): 1,265 exposed Dec 26 legs / 19 games, 0 promotions. FBQ-029 NBA shadow calibration worsened Brier by +0.002230 (n=972, Holm p=0.00774).
- Round 548: copula dependence; paper-only shape results, no real-Kalshi out-of-sample win, 0 promotions.
- `research/MODEL_SCOREBOARD.md` and `research/MODEL_VS_MARKET.md` are stale (October 2026).

## Evaluation against real Kalshi prices
Tracker: last live pre-tip quote per ticker and side. ROI includes fee `ceil(0.07*p*(1-p)*100)/100`. Edge legs are those where model probability exceeds ask plus fee. Positive model-minus-ask difference means the model is worse.

### Forward tracker
| Cohort | n / games | Dates | Brier model / ask | Log loss model / ask | ΔBrier [game 95% CI] | ROI all legs | Edge legs: ROI |
|---|---:|---|---:|---:|---|---:|---:|
| all ALL | 32368 / 961 | 2026-12-03 to 2026-12-26 | 0.132120 / 0.128216 | 0.427599 / 0.415445 | 0.003904 [0.002573, 0.005284] | -2.71% | 6425: -2.99% |
| all nba | 15313 / 117 | 2026-12-03 to 2026-12-26 | 0.136835 / 0.137610 | 0.436908 / 0.441643 | -0.000775 [-0.001187, -0.000363] | -2.86% | 239: 1.98% |
| all nba|player_assists | 2963 / 117 | 2026-12-03 to 2026-12-26 | 0.126873 / 0.127755 | 0.410684 / 0.415524 | -0.000882 [-0.001559, -0.000274] | -2.21% | 62: -10.58% |
| all nba|player_points | 4014 / 117 | 2026-12-03 to 2026-12-26 | 0.147128 / 0.147883 | 0.463649 / 0.467497 | -0.000755 [-0.001284, -0.000247] | -3.78% | 95: 3.60% |
| all nba|player_rebounds | 4349 / 117 | 2026-12-03 to 2026-12-26 | 0.136761 / 0.137814 | 0.437188 / 0.443862 | -0.001053 [-0.001747, -0.000467] | -2.90% | 68: 12.44% |
| all nba|player_threes | 3987 / 117 | 2026-12-03 to 2026-12-26 | 0.133958 / 0.134368 | 0.429170 / 0.432604 | -0.000411 [-0.000804, -0.000035] | -2.38% | 14: -2.82% |
| all ncaab | 14626 / 734 | 2026-12-03 to 2026-12-23 | 0.126706 / 0.117007 | 0.417000 / 0.382876 | 0.009700 [0.006797, 0.012457] | -2.64% | 5386: -3.20% |
| all ncaab|moneyline | 431 / 430 | 2026-12-03 to 2026-12-23 | 0.149354 / 0.132843 | 0.465752 / 0.405633 | 0.016511 [0.007585, 0.025776] | -2.36% | 200: -7.71% |
| all ncaab|spread | 6604 / 726 | 2026-12-03 to 2026-12-23 | 0.117801 / 0.104947 | 0.389988 / 0.344670 | 0.012853 [0.008681, 0.017114] | -2.67% | 2285: -4.58% |
| all ncaab|total | 7591 / 727 | 2026-12-03 to 2026-12-23 | 0.133168 / 0.126599 | 0.437731 / 0.414822 | 0.006569 [0.002708, 0.010662] | -2.63% | 2901: -1.87% |
| all nhl | 2429 / 110 | 2026-12-03 to 2026-12-26 | 0.134989 / 0.136491 | 0.432735 / 0.446404 | -0.001503 [-0.002961, -0.000082] | -2.19% | 800: -2.82% |
| all nhl|player_points | 2429 / 110 | 2026-12-03 to 2026-12-26 | 0.134989 / 0.136491 | 0.432735 / 0.446404 | -0.001503 [-0.002961, -0.000082] | -2.19% | 800: -2.82% |
| dec26 ALL | 1265 / 19 | 2026-12-26 to 2026-12-26 | 0.128157 / 0.128183 | 0.414073 / 0.414021 | -0.000026 [-0.000599, 0.000689] | -1.31% | 64: -5.56% |
| dec26 nba | 972 / 8 | 2026-12-26 to 2026-12-26 | 0.130336 / 0.130625 | 0.421779 / 0.422621 | -0.000289 [-0.000922, 0.000357] | -1.66% | 11: 27.84% |
| dec26 nba|player_assists | 184 / 8 | 2026-12-26 to 2026-12-26 | 0.120444 / 0.120936 | 0.389705 / 0.390348 | -0.000492 — | -0.43% | 3: -51.46% |
| dec26 nba|player_points | 261 / 8 | 2026-12-26 to 2026-12-26 | 0.148495 / 0.149061 | 0.473387 / 0.474869 | -0.000566 — | -2.49% | 7: 69.90% |
| dec26 nba|player_rebounds | 276 / 8 | 2026-12-26 to 2026-12-26 | 0.135973 / 0.136018 | 0.442176 / 0.443661 | -0.000045 — | -3.34% | 1: 16.28% |
| dec26 nba|player_threes | 251 / 8 | 2026-12-26 to 2026-12-26 | 0.112508 / 0.112628 | 0.369200 / 0.368815 | -0.000120 — | 0.12% | 0: — |
| dec26 nhl | 293 / 11 | 2026-12-26 to 2026-12-26 | 0.120929 / 0.120082 | 0.388507 / 0.385489 | 0.000847 [-0.000669, 0.002610] | -0.13% | 53: -11.21% |
| dec26 nhl|player_points | 293 / 11 | 2026-12-26 to 2026-12-26 | 0.120929 / 0.120082 | 0.388507 / 0.385489 | 0.000847 — | -0.13% | 53: -11.21% |
| dec24_26 ALL | 1990 / 24 | 2026-12-25 to 2026-12-26 | 0.131155 / 0.131477 | 0.420363 / 0.421938 | -0.000322 [-0.000878, 0.000231] | -2.04% | 82: -5.92% |
| dec24_26 nba | 1697 / 13 | 2026-12-25 to 2026-12-26 | 0.132921 / 0.133445 | 0.425863 / 0.428231 | -0.000524 [-0.001078, -0.000014] | -2.37% | 29: 5.71% |
| dec24_26 nba|player_assists | 319 / 13 | 2026-12-25 to 2026-12-26 | 0.116157 / 0.116404 | 0.380051 / 0.380020 | -0.000246 [-0.001150, 0.000704] | 0.01% | 7: -32.43% |
| dec24_26 nba|player_points | 460 / 13 | 2026-12-25 to 2026-12-26 | 0.147841 / 0.148625 | 0.469398 / 0.473598 | -0.000785 [-0.001780, 0.000137] | -3.32% | 13: 41.57% |
| dec24_26 nba|player_rebounds | 483 / 13 | 2026-12-25 to 2026-12-26 | 0.140693 / 0.141413 | 0.445768 / 0.449974 | -0.000720 [-0.001895, 0.000107] | -4.56% | 6: -9.09% |
| dec24_26 nba|player_threes | 435 / 13 | 2026-12-25 to 2026-12-26 | 0.120807 / 0.121041 | 0.391319 / 0.391470 | -0.000234 [-0.000641, 0.000208] | -0.69% | 3: -13.42% |
| dec24_26 nhl | 293 / 11 | 2026-12-26 to 2026-12-26 | 0.120929 / 0.120082 | 0.388507 / 0.385489 | 0.000847 [-0.000669, 0.002610] | -0.13% | 53: -11.21% |
| dec24_26 nhl|player_points | 293 / 11 | 2026-12-26 to 2026-12-26 | 0.120929 / 0.120082 | 0.388507 / 0.385489 | 0.000847 [-0.000669, 0.002610] | -0.13% | 53: -11.21% |
| dec16_23 ALL | 13249 / 361 | 2026-12-16 to 2026-12-23 | 0.130340 / 0.126247 | 0.424243 / 0.410500 | 0.004093 [0.002199, 0.006450] | -2.32% | 2508: -1.99% |
| dec16_23 nba | 7042 / 56 | 2026-12-16 to 2026-12-23 | 0.132358 / 0.132640 | 0.426178 / 0.428301 | -0.000281 [-0.000693, 0.000088] | -2.25% | 126: -0.35% |
| dec16_23 nba|player_assists | 1361 / 56 | 2026-12-16 to 2026-12-23 | 0.118460 / 0.118271 | 0.391091 / 0.391023 | 0.000190 — | -1.04% | 32: -16.67% |
| dec16_23 nba|player_points | 1863 / 56 | 2026-12-16 to 2026-12-23 | 0.148020 / 0.148737 | 0.465054 / 0.468175 | -0.000717 — | -4.22% | 49: 6.90% |
| dec16_23 nba|player_rebounds | 2007 / 56 | 2026-12-16 to 2026-12-23 | 0.130103 / 0.130635 | 0.420778 / 0.424961 | -0.000532 — | -1.81% | 39: 6.08% |
| dec16_23 nba|player_threes | 1811 / 56 | 2026-12-16 to 2026-12-23 | 0.129192 / 0.129101 | 0.418540 / 0.418998 | 0.000091 — | -1.65% | 6: -11.11% |
| dec16_23 ncaab | 5767 / 285 | 2026-12-16 to 2026-12-23 | 0.128868 / 0.118819 | 0.424619 / 0.388523 | 0.010049 [0.005653, 0.014990] | -2.68% | 2236: -2.54% |
| dec16_23 ncaab|moneyline | 154 / 154 | 2026-12-16 to 2026-12-23 | 0.130433 / 0.119136 | 0.418693 / 0.370282 | 0.011296 — | -1.43% | 64: -7.23% |
| dec16_23 ncaab|spread | 2680 / 283 | 2026-12-16 to 2026-12-23 | 0.121441 / 0.108431 | 0.405152 / 0.359944 | 0.013011 — | -3.46% | 919: -5.89% |
| dec16_23 ncaab|total | 2933 / 284 | 2026-12-16 to 2026-12-23 | 0.135572 / 0.128295 | 0.442718 / 0.415594 | 0.007277 — | -2.01% | 1253: 0.08% |
| dec16_23 nhl | 440 / 20 | 2026-12-16 to 2026-12-21 | 0.117335 / 0.121291 | 0.388334 / 0.413655 | -0.003956 [-0.007118, -0.000919] | 1.44% | 146: 4.93% |
| dec16_23 nhl|player_points | 440 / 20 | 2026-12-16 to 2026-12-21 | 0.117335 / 0.121291 | 0.388334 / 0.413655 | -0.003956 — | 1.44% | 146: 4.93% |

### Model versions, Dec 24–26
| Cohort | n / games | Dates | Brier model / ask | Log loss model / ask | ΔBrier [game 95% CI] | ROI all legs | Edge legs: ROI |
|---|---:|---|---:|---:|---|---:|---:|
| nba / nba-p0-cv-selected | 1697 / 13 | 2026-12-25 to 2026-12-26 | 0.132921 / 0.133445 | 0.425863 / 0.428231 | -0.000524 — | -2.37% | 29: 5.71% |
| nhl / nhl-p0-cv-selected | 293 / 11 | 2026-12-26 to 2026-12-26 | 0.120929 / 0.120082 | 0.388507 / 0.385489 | 0.000847 — | -0.13% | 53: -11.21% |

### Placed legs (modeled)
| Cohort | n / games | Dates | Brier model / ask | Log loss model / ask | ΔBrier [game 95% CI] | ROI all legs | Edge legs: ROI |
|---|---:|---|---:|---:|---|---:|---:|
| all nba | 3901 / 205 | 2026-11-04 to 2026-12-26 | 0.111709 / 0.108095 | 0.379273 / 0.364912 | 0.003614 [0.002235, 0.005085] | -1.78% | 737: -2.21% |
| all ncaab | 450 / 142 | 2026-11-04 to 2026-12-16 | 0.147655 / 0.140866 | 0.494782 / 0.450498 | 0.006789 [0.000231, 0.014016] | -4.95% | 184: -10.70% |
| all ncaaf | 41 / 21 | 2026-11-28 to 2026-12-26 | 0.108667 / 0.108210 | 0.370269 / 0.368159 | 0.000457 [-0.000544, 0.001319] | 0.11% | 0: — |
| all nfl | 441 / 41 | 2026-11-15 to 2026-12-26 | 0.126664 / 0.116809 | 0.417131 / 0.380308 | 0.009855 [0.003961, 0.018256] | 0.45% | 107: -0.89% |
| all nhl | 846 / 135 | 2026-11-04 to 2026-12-26 | 0.123635 / 0.122453 | 0.403682 / 0.399662 | 0.001183 [-0.001308, 0.003926] | 0.21% | 432: 0.60% |
| dec26 nba | 217 / 8 | 2026-12-26 to 2026-12-26 | 0.113668 / 0.112328 | 0.379444 / 0.372471 | 0.001340 [-0.002411, 0.005131] | -3.57% | 57: -1.92% |
| dec26 ncaaf | 9 / 5 | 2026-12-26 to 2026-12-26 | 0.190000 / 0.189611 | 0.565645 / 0.565063 | 0.000389 [-0.001957, 0.001873] | 1.89% | 0: — |
| dec26 nfl | 20 / 2 | 2026-12-26 to 2026-12-26 | 0.059972 / 0.049400 | 0.259682 / 0.203196 | 0.010572 — | 3.60% | 4: -15.73% |
| dec26 nhl | 21 / 9 | 2026-12-26 to 2026-12-26 | 0.007235 / 0.008367 | 0.088222 / 0.095415 | -0.001132 [-0.001319, -0.000935] | 8.81% | 6: 9.49% |
| dec24_26 nba | 386 / 12 | 2026-12-25 to 2026-12-26 | 0.109257 / 0.107568 | 0.369939 / 0.363055 | 0.001688 [-0.001891, 0.005398] | -1.70% | 122: -1.97% |
| dec24_26 ncaaf | 9 / 5 | 2026-12-26 to 2026-12-26 | 0.190000 / 0.189611 | 0.565645 / 0.565063 | 0.000389 [-0.001957, 0.001873] | 1.89% | 0: — |
| dec24_26 nfl | 87 / 4 | 2026-12-25 to 2026-12-26 | 0.071341 / 0.070225 | 0.278437 / 0.268624 | 0.001116 — | 5.87% | 15: 8.33% |
| dec24_26 nhl | 21 / 9 | 2026-12-26 to 2026-12-26 | 0.007235 / 0.008367 | 0.088222 / 0.095415 | -0.001132 [-0.001319, -0.000935] | 8.81% | 6: 9.49% |

## Flags
1. **CBB degraded versus Kalshi ask (high confidence).** All three CBB markets are worse on both Brier and log loss. This repeats the Dec 23 flag. No new CBB tracker data since Dec 23. Recommended: keep CBB on paper and do not treat its deviations from the market as betting edges.
2. **NFL placed legs degraded versus Kalshi ask (moderate confidence).** n=441 / 41 games; Brier difference +0.009855 [0.003961, 0.018256].
3. **NBA placed legs degraded versus Kalshi ask (moderate confidence).** n=3,901 / 205 games; Brier difference +0.003614 [0.002235, 0.005085]. This differs from the broader NBA forward tracker, where the model beats the ask.
4. **FBQ-029 NBA shadow calibration (moderate confidence).** Keep unpromoted, per round 549.
5. CFB: only 41 modeled placed legs / 21 games / 2 dates; indistinguishable from the ask. No degradation conclusion.

No rollback was made: these comparisons do not identify a specific live change that should be reverted. The registry's current model was v4 after the Dec 26 iteration.

## Calibration refits (paper only)
Form: `q = ask + w*(served_p - ask)`. Walk-forward fits use only earlier dates. All saved candidates have `live: false`. No candidate meets the V5 promotion gate of at least 100 games and 30 dates per cell after freeze with both confidence intervals below zero and Holm p<.05.

| Cell | Final w | Fit n / games | WF n | Brier before → after | Log loss before → after | Ask Brier / log loss | Edge ROI before → after |
|---|---:|---:|---:|---|---|---|---|
| placed / nba_spread | 0 | 110 / 45 | 66 | 0.143677 → 0.117403 | 0.485331 → 0.397479 | 0.117403 / 0.397479 | 16: 19.67% → 0: — |
| placed / nba_total | 0 | 94 / 44 | 51 | 0.138210 → 0.137912 | 0.436287 → 0.438204 | 0.137912 / 0.438204 | 11: 11.56% → 0: — |
| placed / nba_teamtotal | 0 | 165 / 55 | 82 | 0.149341 → 0.141666 | 0.507692 → 0.461600 | 0.141654 / 0.461148 | 31: -14.59% → 0: — |
| placed / nba_95 | 0.15 | 270 / 75 | 227 | 0.037629 → 0.036821 | 0.159242 → 0.151064 | 0.036531 / 0.148445 | 64: -4.07% → 25: -0.86% |
| placed / nfl_80_90 | 0.09 | 138 / 26 | 88 | 0.121480 → 0.113029 | 0.401904 → 0.371291 | 0.109474 / 0.359778 | 31: -12.68% → 18: -13.48% |
| tracker / nba_95 | 1 | 1095 / 117 | 1016 | 0.043407 → 0.043407 | 0.187521 → 0.187521 | 0.043586 / 0.191888 | 0: — → 0: — |

- NHL spread (n=29, last Nov 28) and NHL total (n=32, last Nov 22): skipped, no new settled data. No NHL team-total data.
- The forward tracker had no NBA/NHL game-line rows; game-line refits use placed legs only, through Dec 25. Each spread and total series pools all recorded rungs, including alternate lines; alternate lines were not separated into their own cells.
- CFB: fitted w=0 on 41 legs; no walk-forward sample. On 9 Dec 26 legs, a fit on earlier data changed Brier 0.190000 → 0.189611 and log loss 0.565645 → 0.565063.
- NBA totals: mixed result; log loss worsened.
- Tracker NBA 95%+: w=1, no change.

### Forward check: fit before Dec 24, score Dec 24–26
| Cell | w | n | Brier before → after | Log loss before → after |
|---|---:|---:|---|---|
| placed / nba_spread | 0 | 4 | 0.017725 → 0.016425 | 0.142252 → 0.136503 |
| placed / nba_total | 0 | 3 | 0.019750 → 0.017933 | 0.150924 → 0.143205 |
| placed / nba_teamtotal | 0 | 6 | 0.017308 → 0.015017 | 0.136235 → 0.126571 |
| placed / nba_95 | 0.15 | 26 | 0.001350 → 0.001374 | 0.034994 → 0.033644 |
| placed / nfl_80_90 | 0.13 | 54 | 0.070239 → 0.067840 | 0.273149 → 0.262821 |
| placed / cfb_all | 0 | 9 | 0.190000 → 0.189611 | 0.565645 → 0.565063 |
| tracker / nba_95 | 1 | 118 | 0.048700 → 0.048700 | 0.208243 → 0.208243 |

### Frozen V5 calibration, forward after Dec 16
| Cell | w | n / games / dates | Brier served → frozen | Log loss served → frozen |
|---|---:|---:|---|---|
| nba / player_assists | 1 | 1361 / 56 / 7 | 0.116843 → 0.116843 | 0.385992 → 0.385992 |
| nba / player_points | 1 | 1893 / 56 / 7 | 0.150748 → 0.150748 | 0.473288 → 0.473288 |
| nba / player_rebounds | 1 | 2024 / 56 / 7 | 0.136311 → 0.136311 | 0.435479 → 0.435479 |
| nba / player_threes | 1 | 1831 / 56 / 7 | 0.129679 → 0.129679 | 0.418582 → 0.418582 |
| ncaab / moneyline | 0 | 126 / 126 / 6 | 0.137767 → 0.124769 | 0.439982 → 0.384157 |
| ncaab / spread | 0 | 2246 / 237 / 6 | 0.120604 → 0.108459 | 0.402320 → 0.357731 |
| ncaab / total | 0.22 | 2464 / 238 / 6 | 0.129922 → 0.124932 | 0.424691 → 0.407832 |
| nhl / player_points | 1 | 640 / 27 / 4 | 0.121146 → 0.121146 | 0.393794 → 0.393794 |

### Walk-forward calibration by tracker market
| Cell | Last w | n | Brier before → after | Log loss before → after |
|---|---:|---:|---|---|
| nba / player_assists | 1 | 2770 | 0.125777 → 0.125777 | 0.407458 → 0.407458 |
| nba / player_points | 1 | 3744 | 0.148140 → 0.148282 | 0.466380 → 0.467665 |
| nba / player_rebounds | 1 | 4055 | 0.135412 → 0.135412 | 0.434018 → 0.434018 |
| nba / player_threes | 1 | 3717 | 0.133515 → 0.133609 | 0.428042 → 0.429000 |
| ncaab / moneyline | 0 | 338 | 0.136530 → 0.118699 | 0.434948 → 0.366211 |
| ncaab / spread | 0.03 | 5382 | 0.118126 → 0.103180 | 0.391200 → 0.339653 |
| ncaab / total | 0.2 | 5999 | 0.135155 → 0.128616 | 0.442949 → 0.416708 |
| nhl / player_points | 1 | 1820 | 0.133079 → 0.133680 | 0.427088 → 0.430839 |

## Experiment: NBA player-specific matchup elasticity
Preregistration: `PREREG.md`, commit `563f92e31`. Codex CLI was not used: standing orders say Blaine stopped using Codex on Dec 23, and the CLI is a broken symlink. The experiment was written directly and run on Agent37. First attempt `3c5b505c2c5843609f1051f12252a1be` failed because the market-baseline prediction overwrote the market column. After that implementation fix, batch `2d4c439f36d84f86bfdc708556643144` succeeded with the same preregistered design.

**Verdict: rejected, not promoted (high confidence that this specification should not be promoted).** The challenger worsened both log loss and Brier versus the generic baseline in both historical folds and on pooled current Kalshi legs. The differences are small and not statistically significant.

Historical rows use bookmaker no-vig prices; only the current-season transfer uses real Kalshi asks. Current box-score history begins Nov 18, 2026, leaving a gap after the historical data ended Apr 12, 2026. Leakage perturbation check passed (max absolute difference 0).

| Test | n / games | Log loss baseline → challenger | Δ log loss [game 95% CI] | Brier baseline → challenger | Δ Brier [game 95% CI] |
|---|---:|---|---|---|---|
| 2024-25 vs generic | 25256 / 439 | 0.682161 → 0.682276 | 0.000115 [-0.000056, 0.000292] | 0.244639 → 0.244695 | 0.000056 [-0.000028, 0.000142] |
| 2025-26 vs generic | 23975 / 435 | 0.683152 → 0.683236 | 0.000085 [-0.000036, 0.000205] | 0.245061 → 0.245103 | 0.000042 [-0.000018, 0.000101] |
| Pooled historical vs generic | 49231 / 874 | 0.682643 → 0.682744 | 0.000100 [-0.000008, 0.000205] | 0.244845 → 0.244894 | 0.000049 [-0.000005, 0.000100] |
| Pooled historical vs calibrated market | 49231 / 874 | 0.682616 → 0.682744 | 0.000128 [-0.000027, 0.000294] | 0.244831 → 0.244894 | 0.000062 [-0.000013, 0.000144] |
| Historical synthetic NO alt lines | 49095 / 874 | 0.355853 → 0.355956 | 0.000103 [-0.000078, 0.000282] | 0.108170 → 0.108219 | 0.000049 [-0.000003, 0.000103] |
| Kalshi: adjusted served vs served | 15313 / 117 | 0.436908 → 0.436959 | 0.000050 [-0.000089, 0.000174] | 0.136835 → 0.136847 | 0.000012 [-0.000032, 0.000050] |
| Kalshi: adjusted served vs ask | 15313 / 117 | 0.441643 → 0.436959 | -0.004684 [-0.008134, -0.001916] | 0.137610 → 0.136847 | -0.000763 [-0.001216, -0.000346] |
| Kalshi: adjusted ask vs ask | 15313 / 117 | 0.441643 → 0.441704 | 0.000061 [-0.000077, 0.000184] | 0.137610 → 0.137624 | 0.000014 [-0.000028, 0.000051] |
| Dec 26 Kalshi: adjusted served vs served | 972 / 8 | 0.421779 → 0.421694 | -0.000085 [-0.000658, 0.000440] | 0.130336 → 0.130310 | -0.000027 [-0.000193, 0.000116] |
| Kalshi NO ask ≥ 0.80: adjusted served vs served | 6853 / 117 | 0.358275 → 0.358358 | 0.000083 — | 0.104807 → 0.104827 | 0.000020 — |

All 15,313 current NBA tracker legs matched. Holm-adjusted p-values for the four registered tests: hist_2025-26 0.760; hist_2024-25 0.760; kalshi_adjusted_vs_ask 0.818; kalshi_adjusted_vs_served 0.818.

Real Kalshi ROI after fees, selecting legs where probability exceeds ask plus fee:
- Served model: 239 legs, 1.97%.
- Adjusted served model: 265 legs, 1.54%.
- Adjusted ask: 1 leg, 14.94%.
- Dec 26: served 11 legs, 27.84%; adjusted 12 legs, -2.91%.

The adjusted served model still beats the Kalshi ask because the served NBA model already did; the personal matchup adjustment itself reduced accuracy. Current Kalshi dates are exposed and diagnostic only.

No bets placed. No Firecrawl credits used. No push.
