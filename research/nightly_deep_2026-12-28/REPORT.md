# Nightly deep model improvement — 2026-12-28 PT

**Promotions: 0. Shadow promotions: 0. Rollbacks: 0.** No live model, daemon, or database was changed.

## Counterarguments and scope
Dec 27 ticket profit came entirely from two winning parlays; 27 of 29 Dec 27 tickets lost. One profitable slate does not establish an edge. The forward tracker contains selected, correlated legs, and Kalshi ask includes the bid-ask spread. Placed legs were not filtered to pregame entries. Most historical data used here has been exposed before.

The forward-tracker evaluation scores recorded served probabilities. Its calibration fits are daily walk-forwards over a short current-season window and are secondary only. The CBB experiment is the full multi-season walk-forward test.

All evaluation and training ran on Agent37. First evaluation batch `6ad9f4267e7143499a67896f82e0c9f2` missed five Kalshi events because of HTTP 429; those events were retrieved and the evaluation was rerun in `41a995a57cfb4b4b94be74aba1d7a92c`, which is the source of the numbers below. The canonical daily grading script and Codex CLI were not run.

Preregistration: `PREREG.md`, commits `94420cd81` (evaluation and calibration) and `9d22ae323` (CBB experiment), both before the corresponding scoring.

## Dec 27 results
- Dec 27 slate: **29 tickets, 2 won, 27 lost; staked $90.8366; realized P&L +$432.4784 (+476.1%)**. Including one late Dec 26 ticket (−$4.9784), the 30 tickets settled Dec 27 returned **+$427.5000**. These totals match the sum of the individual ledger rows. Dec 26 slate was −$196.7684 on $215.4268.
- The two winners were `D27_NBA_YES90_250X` and `D27_NBA_YES90_100X`, combined net **+$516.4174**. Cashing out left **$1,003.9450** of gross payout on the table. The other 27 Dec 27 tickets lost $83.9390.
- Nine losing Dec 27 tickets included Houston winning YES, and three included Oklahoma City −1.5 NO; Oklahoma City won 119–102. Trey Murphy III's 1+ three was the only miss on two other tickets.
- Pre-Flight: 28 tickets overrode a BLOCK (26 lost, 2 won); 1 skipped Pre-Flight.
- Separate from P&L: <redacted> withdrawal and an unexplained **+$25.0000** cash change on exchange_index 0 (commit `e5d37ffbe`).
- Live-game frozen `clock_emp_v1` (commit `0e4ace6c8`): Dec 27, 33,246 rows / 12 games, model-minus-ask Brier **+0.0313** [90% CI +0.0057, +0.0541]. This is a live-game model, separate from pregame.
- Rounds 570–574: all 15 NBA looks null, 0 promotions.
  - 570 vig structure: ΔBrier +0.00003209 (overround); over-side vig skew and book breadth also null.
  - 571 opponent context: +0.00000078, −0.00000040, −0.00000591.
  - 572 rotation tightness: +0.00000081, +0.00000086, −0.00000018.
  - 573 team style rates: +0.00000186, +0.00001669, −0.00002221.
  - 574 opponent defensive profile: +0.00013659, −0.00000477, +0.00003911.

## Evaluation against real Kalshi prices
Tracker: last live pre-tip quote per ticker and side. New settlements come from native public Kalshi results. All 1,512 newly added tracker legs are from Dec 27. All 32,368 previous tracker legs and 8,078 previous placed legs are unchanged in probability, ask, and outcome. Added placed legs: 476, including legs without model probabilities. Remaining Dec 27 tracker legs without a binary result: 71 NBA legs (nonbinary, void, or otherwise unsettled).

ROI includes fee `ceil(0.07*p*(1-p)*100)/100`. Edge legs: model probability > ask + fee. Positive model-minus-ask difference means the model is worse.

### Change versus last night
| Tracker sport | Last night ΔBrier [95% CI] | Tonight ΔBrier [95% CI] |
|---|---|---|
| ALL | 0.003904 [0.002573, 0.005284] | 0.003725 [0.002465, 0.005094] |
| nba | -0.000775 [-0.001187, -0.000363] | -0.000738 [-0.001187, -0.000350] |
| ncaab | 0.009700 [0.006797, 0.012457] | 0.009700 [0.006797, 0.012457] |
| nhl | -0.001503 [-0.002961, -0.000082] | -0.001301 [-0.002677, 0.000042] |

### Forward tracker, all dates
| Cohort | n / games | Dates | Brier model / ask | Log loss model / ask | ΔBrier [game 95% CI] | ROI all legs | Edge legs: ROI |
|---|---:|---|---:|---:|---|---:|---:|
| ALL | 33880 / 980 | 2026-12-03 to 2026-12-27 | 0.132278 / 0.128553 | 0.427795 / 0.416278 | 0.003725 [0.002465, 0.005094] | -2.70% | 6499: -3.02% |
| nba | 16662 / 129 | 2026-12-03 to 2026-12-27 | 0.136882 / 0.137620 | 0.436973 / 0.441553 | -0.000738 [-0.001187, -0.000350] | -2.83% | 277: 0.00% |
| nba|player_assists | 3238 / 129 | 2026-12-03 to 2026-12-27 | 0.126452 / 0.127446 | 0.409293 / 0.414952 | -0.000994 [-0.001656, -0.000357] | -2.10% | 70: -11.70% |
| nba|player_points | 4367 / 129 | 2026-12-03 to 2026-12-27 | 0.146393 / 0.147038 | 0.461715 / 0.465111 | -0.000645 [-0.001140, -0.000161] | -3.59% | 116: 2.37% |
| nba|player_rebounds | 4736 / 129 | 2026-12-03 to 2026-12-27 | 0.136895 / 0.137877 | 0.437036 / 0.443202 | -0.000982 [-0.001616, -0.000391] | -2.95% | 75: 8.56% |
| nba|player_threes | 4321 / 129 | 2026-12-03 to 2026-12-27 | 0.135072 / 0.135446 | 0.432642 / 0.435872 | -0.000374 [-0.000777, -0.000007] | -2.51% | 16: -4.84% |
| ncaab | 14626 / 734 | 2026-12-03 to 2026-12-23 | 0.126706 / 0.117007 | 0.417000 / 0.382876 | 0.009700 [0.006797, 0.012457] | -2.64% | 5386: -3.20% |
| ncaab|moneyline | 431 / 430 | 2026-12-03 to 2026-12-23 | 0.149354 / 0.132843 | 0.465752 / 0.405633 | 0.016511 [0.007585, 0.025776] | -2.36% | 200: -7.71% |
| ncaab|spread | 6604 / 726 | 2026-12-03 to 2026-12-23 | 0.117801 / 0.104947 | 0.389988 / 0.344670 | 0.012853 [0.008681, 0.017114] | -2.67% | 2285: -4.58% |
| ncaab|total | 7591 / 727 | 2026-12-03 to 2026-12-23 | 0.133168 / 0.126599 | 0.437731 / 0.414822 | 0.006569 [0.002708, 0.010662] | -2.63% | 2901: -1.87% |
| nhl | 2592 / 117 | 2026-12-03 to 2026-12-27 | 0.134117 / 0.135418 | 0.429708 / 0.442277 | -0.001301 [-0.002677, 0.000042] | -2.13% | 836: -2.72% |
| nhl|player_points | 2592 / 117 | 2026-12-03 to 2026-12-27 | 0.134117 / 0.135418 | 0.429708 / 0.442277 | -0.001301 [-0.002677, 0.000042] | -2.13% | 836: -2.72% |

### Forward tracker, Dec 27
| Cohort | n / games | Dates | Brier model / ask | Log loss model / ask | ΔBrier [game 95% CI] | ROI all legs | Edge legs: ROI |
|---|---:|---|---:|---:|---|---:|---:|
| ALL | 1512 / 19 | 2026-12-27 to 2026-12-27 | 0.135657 / 0.135765 | 0.431988 / 0.434096 | -0.000108 [-0.001028, 0.000802] | -2.44% | 74: -6.08% |
| nba | 1349 / 12 | 2026-12-27 to 2026-12-27 | 0.137412 / 0.137739 | 0.437714 / 0.440537 | -0.000327 [-0.001267, 0.000536] | -2.57% | 38: -12.72% |
| nba|player_assists | 275 / 12 | 2026-12-27 to 2026-12-27 | 0.121918 / 0.124119 | 0.394308 / 0.408788 | -0.002201 [-0.006346, 0.000634] | -0.97% | 8: -20.64% |
| nba|player_points | 353 / 12 | 2026-12-27 to 2026-12-27 | 0.138031 / 0.137427 | 0.439727 / 0.437990 | 0.000605 [-0.000822, 0.001945] | -1.35% | 21: -3.20% |
| nba|player_rebounds | 387 / 12 | 2026-12-27 to 2026-12-27 | 0.138403 / 0.138585 | 0.435329 / 0.435778 | -0.000182 [-0.001222, 0.000742] | -3.53% | 7: -30.56% |
| nba|player_threes | 334 / 12 | 2026-12-27 to 2026-12-27 | 0.148367 / 0.148303 | 0.474089 / 0.474885 | 0.000064 [-0.000735, 0.000904] | -4.07% | 2: -21.26% |
| nhl | 163 / 7 | 2026-12-27 to 2026-12-27 | 0.121129 / 0.119425 | 0.384603 / 0.380787 | 0.001704 [-0.000334, 0.003887] | -1.37% | 36: -0.39% |
| nhl|player_points | 163 / 7 | 2026-12-27 to 2026-12-27 | 0.121129 / 0.119425 | 0.384603 / 0.380787 | 0.001704 [-0.000334, 0.003887] | -1.37% | 36: -0.39% |

### Fee-inclusive ROI confidence intervals, tracker
| Cohort | ROI all legs [game 95% CI] | ROI edge legs [game 95% CI] |
|---|---|---|
| all|nba | -2.83% [-3.65%, -2.04%] | 0.00% [-10.99%, 10.83%] |
| all|ncaab | -2.64% [-3.80%, -1.49%] | -3.20% [-5.99%, -0.36%] |
| all|nhl | -2.13% [-4.42%, 0.16%] | -2.72% [-7.03%, 1.47%] |
| all|ALL | -2.70% [-3.35%, -2.03%] | -3.02% [-5.32%, -0.71%] |
| dec27|nba | -2.57% [-6.01%, 0.82%] | -12.72% [-44.07%, 11.73%] |
| dec27|nhl | -1.37% [-6.28%, 3.44%] | -0.39% [-19.59%, 11.21%] |
| dec27|ALL | -2.44% [-6.28%, 0.44%] | -6.08% [-21.13%, 5.97%] |

Dec 27 model versions: `nba-p0-cv-selected` (1,349 legs) and `nhl-p0-cv-selected` (163).

### Placed legs (modeled)
#### All dates
| Cohort | n / games | Dates | Brier model / ask | Log loss model / ask | ΔBrier [game 95% CI] | ROI all legs | Edge legs: ROI |
|---|---:|---|---:|---:|---|---:|---:|
| nba | 4140 / 217 | 2026-11-04 to 2026-12-27 | 0.109211 / 0.105780 | 0.372126 / 0.357944 | 0.003431 [0.002064, 0.005002] | -1.71% | 760: -2.01% |
| ncaab | 450 / 142 | 2026-11-04 to 2026-12-16 | 0.147655 / 0.140866 | 0.494782 / 0.450498 | 0.006789 [0.000231, 0.014016] | -4.95% | 184: -10.70% |
| ncaaf | 41 / 21 | 2026-11-28 to 2026-12-26 | 0.108667 / 0.108210 | 0.370269 / 0.368159 | 0.000457 [-0.000544, 0.001319] | 0.11% | 0: — |
| nfl | 473 / 44 | 2026-11-15 to 2026-12-27 | 0.129666 / 0.119667 | 0.426520 / 0.389354 | 0.009999 [0.004204, 0.017380] | -0.32% | 112: -1.44% |
| nhl | 846 / 135 | 2026-11-04 to 2026-12-26 | 0.123635 / 0.122453 | 0.403682 / 0.399662 | 0.001183 [-0.001308, 0.003926] | 0.21% | 432: 0.60% |

#### Dec 27
| Cohort | n / games | Dates | Brier model / ask | Log loss model / ask | ΔBrier [game 95% CI] | ROI all legs | Edge legs: ROI |
|---|---:|---|---:|---:|---|---:|---:|
| nba | 239 / 12 | 2026-12-27 to 2026-12-27 | 0.068440 / 0.067988 | 0.255466 / 0.244211 | 0.000452 [-0.004772, 0.005704] | -0.65% | 23: 3.72% |
| nfl | 32 / 3 | 2026-12-27 to 2026-12-27 | 0.171032 / 0.159059 | 0.555913 / 0.514010 | 0.011973 — | -10.00% | 5: -10.91% |

No new CBB tracker data after Dec 23. No new CFB data after Dec 26. The November 29 holdout and Round 450 CBB capture were not opened.

## Flags
1. **NHL tracker advantage weakened (moderate confidence).** Cumulative ΔBrier moved from −0.001503 [−0.002961, −0.000082] to -0.001301 [-0.002677, 0.000042]; the interval now includes zero. Dec 27 NHL: 163 legs / 7 games, ΔBrier 0.001704 [-0.000334, 0.003887]. Dec 26 was also worse (+0.000847). NHL still has better cumulative log loss than the ask (0.429708 vs 0.442277). Watch only.
2. **CBB remains worse than Kalshi ask (high confidence).** ΔBrier +0.009700 [0.006797, 0.012457]; all three markets worse. Keep CBB on paper.
3. **NFL placed legs remain worse (moderate confidence).** n=473 / 44 games; ΔBrier 0.009999 [0.004204, 0.017380], from +0.009855 last night.
4. **NBA placed legs remain worse (moderate confidence).** n=4,140 / 217 games; ΔBrier 0.003431 [0.002064, 0.005002], slightly improved from +0.003614. The broader NBA tracker still beats the ask.
5. **NBA edge-leg ROI faded (low confidence).** Cumulative NBA tracker edge ROI fell from +1.98% (239 legs) to 0.00% (277 legs). Dec 27: 38 edge legs, -12.72%.
6. CFB: 41 modeled placed legs / 21 games; unchanged and indistinguishable from the ask.

No rollback is recommended because these results do not isolate a specific live change to revert.

## Calibration (paper only)
Form: `q = ask + w*(served_p - ask)`. Only cells with newly settled data were refit.

| Cell | n / games | Hit / served / ask | Brier served / ask | Log loss served / ask | ROI all | Dec 27 n | Dec 27 hit / served |
|---|---:|---|---|---|---:|---:|---|
| placed|nba_spread | 110 / 45 | 82.73% / 80.38% / 80.86% | 0.165341 / 0.145811 | 0.532175 / 0.465349 | 0.44% | 0 | — |
| placed|nba_total | 94 / 44 | 85.11% / 84.07% / 83.40% | 0.127997 / 0.122940 | 0.420998 / 0.402937 | 0.40% | 0 | — |
| placed|nba_teamtotal | 165 / 55 | 83.64% / 85.29% / 82.72% | 0.137837 / 0.132510 | 0.459798 / 0.430798 | -0.63% | 0 | — |
| placed|nhl_spread | 29 / 26 | 72.41% / 80.15% / 80.34% | 0.203957 / 0.200041 | 0.599075 / 0.584921 | -11.77% | 0 | — |
| placed|nhl_total | 32 / 25 | 75.00% / 80.56% / 80.34% | 0.194332 / 0.187034 | 0.581130 / 0.557166 | -8.61% | 0 | — |
| placed|nba_95 | 294 / 85 | 95.58% / 96.61% / 96.06% | 0.041981 / 0.040894 | 0.176012 / 0.167650 | -1.53% | 24 | 100.00% / 96.34% |
| placed|nfl_80_90 | 156 / 29 | 84.61% / 85.19% / 86.01% | 0.128173 / 0.121827 | 0.421246 / 0.403568 | -2.99% | 18 | 77.78% / 84.05% |
| placed|cfb_all | 41 / 21 | 87.81% / 85.95% / 86.54% | 0.108667 / 0.108210 | 0.370269 / 0.368159 | 0.11% | 0 | — |
| tracker|nba_95 | 1157 / 129 | 95.33% / 96.54% / 97.13% | 0.044702 / 0.044894 | 0.192214 / 0.196911 | -2.85% | 62 | 95.16% / 96.36% |

### Last night's frozen candidates scored on Dec 27
| Cell | Frozen w | n | Brier served → frozen | Log loss served → frozen |
|---|---:|---:|---|---|
| placed|nba_95 | 0.15 | 24 | 0.001476 → 0.001913 | 0.037368 → 0.039778 |
| placed|nfl_80_90 | 0.09 | 18 | 0.183654 → 0.186227 | 0.567613 → 0.586987 |
| tracker|nba_95 | 1 | 62 | 0.045865 → 0.045865 | 0.192040 → 0.192040 |

Both nontrivial frozen calibrations worsened on Dec 27, on small samples. Placed NBA 95%+: all 24 legs hit. NFL 80–90%: 18 legs in only 3 games.

### Refits
| Cell | Last night w → tonight w | Fit n / games | WF n | WF Brier before → after | WF log loss before → after | WF edge ROI before → after |
|---|---:|---:|---:|---|---|---|
| placed|nba_spread | 0 → 0 (carried) | 110 / 45 | — | — | — | — |
| placed|nba_total | 0 → 0 (carried) | 94 / 44 | — | — | — | — |
| placed|nba_teamtotal | 0 → 0 (carried) | 165 / 55 | — | — | — | — |
| placed|nba_95 | 0.15 → 0.16 | 294 / 85 | 251 | 0.034172 → 0.033483 | 0.147589 → 0.140423 | 71: -3.13% → 25: -0.86% |
| placed|nfl_80_90 | 0.09 → 0.15 | 156 / 29 | 106 | 0.132037 → 0.125459 | 0.430043 → 0.407918 | 31: -12.68% → 18: -13.48% |
| placed|cfb_all | 0 → 0 (carried) | 41 / 21 | — | — | — | — |
| tracker|nba_95 | 1 → 1 | 1157 / 129 | 1078 | 0.043548 → 0.043548 | 0.187780 → 0.187780 | 0: — → 0: — |

No new modeled NBA or NHL game-line legs were added, so those candidates were carried forward. Game-line series pool main and alternate rungs. The data do not label alternate lines separately; the table below uses price as a proxy.

| Game-line price band | n / games | Hit / served / ask | ΔBrier [game 95% CI] | ROI all |
|---|---:|---|---|---:|
| placed|nba_spread|safe_tail | 77 / 41 | 83.12% / 82.96% / 84.47% | 0.027373 [0.002235, 0.067378] | -3.09% |
| placed|nba_spread|middle | 33 / 25 | 81.82% / 74.35% / 72.42% | 0.001231 [-0.012359, 0.016971] | 9.93% |
| placed|nba_total|safe_tail | 76 / 40 | 88.16% / 86.10% / 85.95% | 0.001551 [-0.005555, 0.009507] | 1.15% |
| placed|nba_total|middle | 18 / 16 | 72.22% / 75.47% / 72.67% | 0.019854 [-0.010652, 0.056415] | -3.27% |
| placed|nba_teamtotal|safe_tail | 118 / 47 | 87.29% / 87.86% / 86.76% | 0.005733 [0.000011, 0.012496] | -0.79% |
| placed|nba_teamtotal|middle | 47 / 25 | 74.47% / 78.84% / 72.57% | 0.004309 [-0.014655, 0.028768] | -0.14% |
| placed|nhl_spread|safe_tail | 12 / 12 | 75.00% / 82.65% / 84.67% | 0.007722 [-0.000026, 0.015578] | -12.79% |
| placed|nhl_spread|middle | 17 / 17 | 70.59% / 78.38% / 77.29% | 0.001228 [-0.006166, 0.008255] | -10.98% |
| placed|nhl_total|safe_tail | 20 / 19 | 80.00% / 82.67% / 82.90% | 0.006646 [0.001042, 0.013705] | -5.27% |
| placed|nhl_total|middle | 12 / 11 | 66.67% / 77.04% / 76.08% | 0.008385 [-0.004720, 0.023713] | -14.62% |

NHL tracker walk-forward calibration worsened log loss: 0.423596 → 0.427039, difference 0.003443 [0.000172, 0.007976]. NBA points and threes walk-forward calibration also remained slightly worse. Frozen V5 weights are 1 for all NBA and NHL tracker markets, so V5 made no change on Dec 27. No candidate meets the V5 gate of 100 games and 30 dates after freeze. All saved candidates have `live: false`.

## Experiment: CBB transfer and returning-player production priors
Backlog P15 / B-FORM-06 / X-27 and CBB gap B-DAT-08. Hypothesis: the market misprices the previous-season production of a college team's current rotation, especially incoming transfers, beyond returning-minute share; possibly more so early in the season.

The NHL goalie-pull/empty-net hypothesis from `4583ea0a9` was not rerun: nightly_deep_2026-12-04 already tested it on NHL spreads and totals, and rounds 512, 519, 522 and 524 tested related NHL prop features.

First attempt `cff80f40da824247b3684f6d7b795124` failed while reporting the secondary Kalshi-native fit because a midpoint column was missing. Batch `ef9dab0fe4ce496f94f830fe54f24298` succeeded after that reporting fix, with the same preregistered design.

**Verdict: rejected, not promoted (high confidence).** The challenger worsened pooled log loss and Brier in all three historical markets and on real Kalshi contracts.

Folds: train 2023–24 → test 2024–25; train through 2024–25 → test 2025–26; train through 2025–26 → test 2026–27 through Dec 27. All 9 market-folds had zero game overlap. Leakage perturbation check: maximum absolute difference 0. CBB games on Nov 29, 2026 were excluded from training and scoring.

### Historical bookmaker closing lines
| Test | n / games | Log loss baseline → challenger | Δ log loss [game 95% CI] | Brier baseline → challenger | Δ Brier [game 95% CI] |
|---|---:|---|---|---|---|
| moneyline 2024–25 | 5647 / 5647 | 0.523321 → 0.523136 | -0.000184 [-0.001315, 0.001013] | 0.176752 → 0.176717 | -0.000035 [-0.000513, 0.000471] |
| moneyline 2025–26 | 5524 / 5524 | 0.527922 → 0.528591 | 0.000669 [-0.000253, 0.001618] | 0.178588 → 0.178796 | 0.000208 [-0.000167, 0.000592] |
| moneyline 2026–27 YTD | 2022 / 2022 | 0.477203 → 0.477393 | 0.000190 [-0.000452, 0.000844] | 0.161633 → 0.161772 | 0.000139 [-0.000135, 0.000403] |
| moneyline pooled | 13193 / 13193 | 0.518179 → 0.518410 | 0.000231 [-0.000386, 0.000900] | 0.175203 → 0.175297 | 0.000094 [-0.000171, 0.000366] |
| spread 2024–25 | 5762 / 5762 | 0.693000 → 0.692766 | -0.000234 [-0.001954, 0.001496] | 0.249926 → 0.249802 | -0.000124 [-0.000981, 0.000730] |
| spread 2025–26 | 5714 / 5714 | 0.692744 → 0.693738 | 0.000994 [-0.000251, 0.002232] | 0.249799 → 0.250292 | 0.000493 [-0.000127, 0.001110] |
| spread 2026–27 YTD | 2188 / 2188 | 0.692725 → 0.694481 | 0.001756 [0.000365, 0.003253] | 0.249789 → 0.250664 | 0.000875 [0.000183, 0.001622] |
| spread pooled | 13664 / 13664 | 0.692849 → 0.693447 | 0.000598 [-0.000327, 0.001554] | 0.249851 → 0.250145 | 0.000294 [-0.000163, 0.000769] |
| total 2024–25 | 5762 / 5762 | 0.693731 → 0.694160 | 0.000429 [-0.000869, 0.001656] | 0.250291 → 0.250503 | 0.000212 [-0.000431, 0.000822] |
| total 2025–26 | 5735 / 5735 | 0.693573 → 0.693676 | 0.000102 [-0.000860, 0.001102] | 0.250213 → 0.250261 | 0.000049 [-0.000430, 0.000547] |
| total 2026–27 YTD | 2188 / 2188 | 0.694644 → 0.695840 | 0.001196 [0.000103, 0.002408] | 0.250747 → 0.251342 | 0.000595 [0.000049, 0.001200] |
| total pooled | 13685 / 13685 | 0.693811 → 0.694225 | 0.000415 [-0.000301, 0.001087] | 0.250331 → 0.250536 | 0.000205 [-0.000150, 0.000537] |

Holm-adjusted p-values: historical moneyline, spread and total all 0.622; pooled Kalshi 0.046, where the significant Kalshi difference is a **worsening**.

Secondary gradient boosting, pooled historical. The stored field `boosting_vs_baseline` actually stores baseline minus boosting; the differences below are reversed so that negative values would mean boosting is better. Boosting was worse in all three markets.
- moneyline: log loss baseline 0.518179 → boosting 0.520393, Δ 0.002214 [0.000970, 0.003481]; Δ Brier 0.000654 [0.000161, 0.001143].
- spread: log loss baseline 0.692849 → boosting 0.694106, Δ 0.001257 [-0.000045, 0.002603]; Δ Brier 0.000615 [-0.000025, 0.001280].
- total: log loss baseline 0.693811 → boosting 0.695748, Δ 0.001937 [0.000860, 0.003053]; Δ Brier 0.000942 [0.000407, 0.001488].

Descriptive checks, challenger minus baseline in November–December, and challenger minus raw bookmaker probability pooled:
- moneyline: November–December n=6060, Δ log loss -0.000159, Δ Brier -0.000035; pooled vs raw bookmaker Δ log loss -0.000604, Δ Brier 0.000128.
- spread: November–December n=6518, Δ log loss -0.000321, Δ Brier -0.000163; pooled vs raw bookmaker Δ log loss 0.000469, Δ Brier 0.000229.
- total: November–December n=6539, Δ log loss 0.000741, Δ Brier 0.000368; pooled vs raw bookmaker Δ log loss 0.001231, Δ Brier 0.000613.

### Real Kalshi prices
Primary Kalshi scoring applies models trained on earlier bookmaker seasons to the Kalshi midpoint. The secondary Kalshi-native fit trains on 2025–26 Kalshi contracts and tests on 2026–27.

| Test | n / games | Log loss baseline → challenger | Δ log loss [game 95% CI] | Brier baseline → challenger | Δ Brier [game 95% CI] |
|---|---:|---|---|---|---|
| pooled vs baseline | 55230 / 6772 | 0.488419 → 0.489140 | 0.000721 [0.000190, 0.001279] | 0.158719 → 0.159118 | 0.000399 [0.000167, 0.000647] |
| 2025–26 vs baseline | 6674 / 4861 | 0.544375 → 0.544483 | 0.000108 [-0.000924, 0.001091] | 0.185261 → 0.185287 | 0.000026 [-0.000427, 0.000444] |
| 2026–27 vs baseline | 48556 / 1911 | 0.480728 → 0.481533 | 0.000805 [0.000153, 0.001437] | 0.155070 → 0.155521 | 0.000450 [0.000159, 0.000729] |
| moneyline vs baseline | 6177 / 6177 | 0.506347 → 0.506736 | 0.000390 [-0.000403, 0.001230] | 0.171509 → 0.171646 | 0.000137 [-0.000181, 0.000478] |
| spread vs baseline | 21195 / 2806 | 0.445253 → 0.444241 | -0.001012 [-0.001815, -0.000215] | 0.141558 → 0.141408 | -0.000150 [-0.000495, 0.000178] |
| total vs baseline | 27858 / 2847 | 0.517286 → 0.519398 | 0.002112 [0.001214, 0.003048] | 0.168939 → 0.169814 | 0.000875 [0.000465, 0.001292] |
| Kalshi-native 2026–27 vs baseline | 48556 / 1911 | 0.461128 → 0.463732 | 0.002604 [0.001402, 0.003899] | 0.148666 → 0.149453 | 0.000786 [0.000379, 0.001234] |

| Kalshi cohort | Challenger vs YES ask: Δ log loss | Challenger vs YES ask: Δ Brier | Baseline ROI [game 95% CI] | Challenger ROI [game 95% CI] |
|---|---|---|---|---|
| pooled | 0.010597 [0.006853, 0.014263] | 0.004744 [0.003751, 0.005734] | 43606: -13.23% [-15.55%, -10.97%] | 43783: -13.68% [-16.05%, -11.37%] |
| 2025–26 | -0.078492 [-0.092885, -0.064502] | -0.015759 [-0.019024, -0.012498] | 1933: -5.97% [-8.34%, -3.72%] | 2235: -6.51% [-9.11%, -3.95%] |
| 2026–27 | 0.022842 [0.018968, 0.026587] | 0.007562 [0.006485, 0.008603] | 41673: -14.34% [-16.95%, -11.73%] | 41548: -14.85% [-17.45%, -12.21%] |
| moneyline | 0.001905 [0.000590, 0.003336] | 0.000788 [0.000316, 0.001309] | 2006: -4.06% [-5.98%, -2.08%] | 2283: -4.81% [-7.01%, -2.56%] |
| spread | 0.004746 [0.000007, 0.009250] | 0.001283 [0.000023, 0.002547] | 17622: -14.62% [-18.64%, -10.51%] | 17371: -15.14% [-19.16%, -11.03%] |
| total | 0.016975 [0.010552, 0.023639] | 0.008255 [0.006521, 0.010053] | 23978: -15.14% [-18.73%, -11.67%] | 24129: -15.58% [-19.05%, -11.90%] |
| Kalshi-native 2026–27 | 0.005041 [0.002117, 0.007981] | 0.001494 [0.000709, 0.002328] | 25479: -3.53% [-4.70%, -2.40%] | 26730: -3.84% [-5.08%, -2.60%] |

ROI selects both YES and NO sides when predicted probability exceeds that side's ask plus fee; NO ask = 1 − YES bid.

| Kalshi YES ask band | n | Hit | Mean ask | Baseline | Challenger |
|---|---:|---:|---:|---:|---:|
| 0.0-0.2 | 15917 | 8.82% | 10.64% | 18.01% | 17.72% |
| 0.2-0.4 | 9900 | 26.62% | 29.03% | 34.68% | 34.34% |
| 0.4-0.6 | 9171 | 46.71% | 49.27% | 48.86% | 48.42% |
| 0.6-0.8 | 8246 | 68.00% | 69.69% | 63.47% | 63.00% |
| 0.8-1.0 | 11996 | 87.26% | 91.05% | 79.23% | 78.86% |

Why it missed: the historical pooled results show no incremental information over closing bookmaker lines (November–December moneyline and spread improved only slightly), and the current season is worse for spreads and totals. Transferring models fitted on main bookmaker lines to alternate Kalshi rungs also pulled tail probabilities toward the middle. In the Kalshi YES ask band below 20%, mean challenger probability was 17.72% versus 8.82% realized. The 2025–26 Kalshi comparison against the ask is favorable, but the challenger was still worse than the Kalshi midpoint there (Δ log loss 0.004698). The Kalshi-native fit reduced the gap but the added features still worsened it. Kalshi spread log loss improved versus baseline, but its Brier interval included zero and it remained worse than the ask.

Coverage exclusions: 2163 archived quotes invalid; 37 archived contracts without a final game; 1147 tracker legs with unrecognized team abbreviations; 5 contracts whose settlement disagreed with the final score. Added tracker contracts: 13472 across 734 games.

Frozen coefficients (standardized), fitted on 2023–24 through 2025–26:
- moneyline: transfer_contrib 0.0270, returning_contrib 0.0303, gap 0.0699, transfer_early 0.0127, returning_early 0.0228, gap_early -0.0696.
- spread: transfer_contrib 0.0468, returning_contrib 0.0671, gap 0.0367, transfer_early -0.0538, returning_early -0.0092, gap_early 0.0060.
- total: transfer_contrib 0.0754, returning_contrib -0.0400, gap 0.0793, transfer_early -0.0482, returning_early 0.0154, gap_early -0.0666.

Next branch: if revisited, use preseason roster snapshots so transfer quality is available before a player's first game, and fit directly on Kalshi alternate-line prices. This is not a priority given the negative result.

## Last night's frozen NBA personal-matchup experiment
Scored without refitting in Agent37 batch `9f291190f5a1477a8434f11ec288a6f6`; first attempt `023b01940f8b4d39a0d0f6a3514af502` failed on leftover code. Only Dec 27 is after last night's freeze. Earlier dates are descriptive.

| Cohort | n / games | Comparison | Δ log loss [game 95% CI] | Δ Brier [game 95% CI] |
|---|---:|---|---|---|
| Dec 27 | 1349 / 12 | adjusted served − served | 0.000314 [-0.000017, 0.000701] | 0.000088 [-0.000012, 0.000202] |
| Dec 27 | 1349 / 12 | adjusted served − ask | -0.002509 [-0.008849, 0.001737] | -0.000238 [-0.001141, 0.000528] |
| Dec 27 | 1349 / 12 | adjusted ask − ask | 0.000318 [-0.000009, 0.000705] | 0.000089 [-0.000010, 0.000197] |
| Dec 3–27 | 16662 / 129 | adjusted served − served | 0.000072 [-0.000053, 0.000192] | 0.000018 [-0.000020, 0.000054] |
| Dec 3–27 | 16662 / 129 | adjusted served − ask | -0.004508 [-0.007799, -0.001920] | -0.000720 [-0.001183, -0.000337] |
| Dec 3–27 | 16662 / 129 | adjusted ask − ask | 0.000082 [-0.000042, 0.000202] | 0.000020 [-0.000017, 0.000056] |

Edge ROI, one contract per leg: Dec 27 served 38: -12.72% (−$3.06); adjusted served 41: -8.99% (−$2.37). All dates: served 277: -0.00% (−$0.00); adjusted served 306: 0.16% ($0.33). The frozen adjustment slightly worsened the served NBA probabilities on Dec 27, with intervals including zero. It remains rejected (moderate confidence).

## Decision and execution
No promotion, no shadow registration, no rollback recommended. The promotion ledger was not changed. NHL tracker performance and the two frozen calibration candidates are watch items.

Agent37 batches:
- Evaluation: `6ad9f4267e7143499a67896f82e0c9f2` (five events rate-limited), `41a995a57cfb4b4b94be74aba1d7a92c` (final).
- CBB experiment: `cff80f40da824247b3684f6d7b795124` (failed), `ef9dab0fe4ce496f94f830fe54f24298` (final).
- Previous frozen experiment: `023b01940f8b4d39a0d0f6a3514af502` (failed), `9f291190f5a1477a8434f11ec288a6f6` (final).

All cloud instances from these batches were deleted. Shared-box available memory fell below 3 GiB at times because of other processes; no live process was touched.
