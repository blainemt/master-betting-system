# Nightly deep model improvement — 2026-12-30 PT

**Promotions: 0. Shadow promotions: 0. Rollbacks: 0.** No live model, daemon, or database was changed.

## Counterarguments and scope
Only two days of settled games were added since the Dec 28 run. Single-day samples are small for NBA, NHL, NFL and CFB, and legs within a game are correlated. The forward tracker contains selected legs, and the Kalshi ask includes the bid-ask spread. Placed legs were not filtered to pregame entries, as on Dec 28. Most historical data has been exposed before. A model that beats the ask on Brier can still lose money after fees.

The forward-tracker evaluation scores recorded served probabilities. Its calibration fits are daily walk-forwards over the current season. The CBB experiment is a full multi-season walk-forward test.

All evaluation and training ran on Runpod, the first choice under CoS-111. Codex CLI, Firecrawl, and the canonical daily grading script were not run.

Preregistration: PREREG.md, commits 48e7ab852 (evaluation and calibration) and 7d2332fc7 (CBB experiment and forward scoring), both before the corresponding scoring.

## Dec 29 results
- Dec 29 slate: **36 tickets, 1 won, 35 lost; staked $154.9338; realized P&L −$148.9960 (−96.17%)** (high confidence). All 36 also settled on Dec 29. The stake equals the 51 recorded fills, including top-ups. P&L agrees with the three Dec 29 Results & Grading settlement checks: −$124.5193 − $22.4776 − $1.9991. The cash-out close row and later regrade rows were not double-counted.
- The only winner was D29_RINSER_NBA, cashed out for **+$0.9613** on $4.9765. The combo later settled NO, so holding would have lost the stake.
- Dec 28: 31 tickets, 1 won, 30 lost; staked $150.0890; P&L **−$148.1290**. Dec 27: 29 tickets, 2 won; staked $90.8366; P&L **+$432.4784**.
- Cash at the final Dec 29 check (bf022ff4b, 11:13 PM PT): **<redacted>**, 0 open positions. Some legs on already-lost tickets, including later bowl games, were still unfinalized. The unexplained +$25.0000 cash difference first flagged Dec 27 remains recorded as unexplained.
- Pre-Flight: 5 settled tickets were UNVERIFIED; 31 skipped Pre-Flight.
- Cooper Flagg 4+ threes NO missed on 6 of the 36 tickets; Miami team total over 101.5 YES missed on 5.

| Group | Tickets | Wins | Staked | P&L |
|---|---:|---:|---:|---:|
| CBB rinsers | 5 | 0 | $42.9272 | −$42.9272 |
| Retry tickets | 2 | 0 | $10.0140 | −$10.0140 |
| Other | 4 | 1 | $15.1849 | −$9.2471 |
| NBA/NHL | 5 | 0 | $14.8456 | −$14.8456 |
| Afternoon ladder | 5 | 0 | $24.6394 | −$24.6394 |
| Morning ladder | 5 | 0 | $24.8451 | −$24.8451 |
| Live tickets | 10 | 0 | $22.4776 | −$22.4776 |

## Evaluation against real Kalshi prices
Tracker: last live pre-tip quote per ticker and side. All 340 events fetched from native public Kalshi returned without errors. **All 33,880 previous tracker legs and 8,554 previous placed legs are unchanged** in probability, ask, and outcome. Added: 3,801 tracker legs and 1,038 placed legs, including placed legs without model probabilities. All added tracker legs are from Dec 28–29. Dec 29 tracker legs without a binary result: 41 NBA and 2 NHL.

No game appears on more than one date in either source, so daily walk-forward calibration has zero training/test game overlap.

Delta = model minus Kalshi ask; positive means the model is worse. ROI includes fee ceil(0.07*p*(1-p)*100)/100. Edge legs: model probability > ask + fee. CIs are 95% game-cluster bootstrap intervals; a dash means fewer than 5 games. NFL and CFB have no eligible tracker rows and are evaluated through placed legs. **MLB has no eligible tracker or placed rows** (offseason).

### Change versus Dec 28
| Source | Sport | Dec 28 n | Dec 30 n | Dec 28 ΔBrier [95% CI] | Dec 30 ΔBrier [95% CI] | Dec 28 Δlog loss | Dec 30 Δlog loss [95% CI] |
|---|---|---:|---:|---|---|---:|---|
| tracker | ALL | 33880 | 37681 | +0.003725 [+0.002465, +0.005094] | +0.004144 [+0.002868, +0.005477] | +0.011517 | +0.013581 [+0.008612, +0.018455] |
| tracker | nba | 16662 | 18310 | -0.000738 [-0.001187, -0.000350] | -0.000670 [-0.001063, -0.000327] | -0.004580 | -0.004278 [-0.007275, -0.001938] |
| tracker | nhl | 2592 | 3043 | -0.001301 [-0.002677, +0.000042] | -0.001108 [-0.002368, +0.000105] | -0.012569 | -0.011353 [-0.019512, -0.004092] |
| tracker | nfl | 0 | 0 | — | — | — | — |
| tracker | mlb | 0 | 0 | — | — | — | — |
| tracker | ncaaf | 0 | 0 | — | — | — | — |
| tracker | ncaab | 14626 | 16328 | +0.009700 [+0.006797, +0.012457] | +0.010521 [+0.007848, +0.013387] | +0.034124 | +0.038255 [+0.027621, +0.049657] |
| placed | nba | 4140 | 4479 | +0.003431 [+0.002064, +0.005002] | +0.003183 [+0.002006, +0.004635] | +0.014182 | +0.012745 [+0.007673, +0.018456] |
| placed | nhl | 846 | 859 | +0.001183 [-0.001308, +0.003926] | +0.001046 [-0.001439, +0.003472] | +0.004020 | +0.003283 [-0.005938, +0.012308] |
| placed | nfl | 473 | 491 | +0.009999 [+0.004204, +0.017380] | +0.010852 [+0.004928, +0.018115] | +0.037167 | +0.040792 [+0.015573, +0.070790] |
| placed | mlb | 0 | 0 | — | — | — | — |
| placed | ncaaf | 41 | 60 | +0.000457 [-0.000544, +0.001319] | -0.001027 [-0.002754, +0.000847] | +0.002110 | -0.005505 [-0.015258, +0.004166] |
| placed | ncaab | 450 | 484 | +0.006789 [+0.000231, +0.014016] | +0.007894 [+0.001288, +0.015069] | +0.044285 | +0.056462 [+0.013163, +0.111461] |

### Tracker — all
| Cohort | n / games | Dates | Brier model / ask | Log loss model / ask | ΔBrier [game 95% CI] | Δlog loss [game 95% CI] | ROI all legs | Edge legs: ROI |
|---|---:|---|---:|---:|---|---|---:|---:|
| ALL | 37681 / 1094 | 2026-12-03 to 2026-12-29 | 0.132369 / 0.128225 | 0.428794 / 0.415213 | +0.004144 [+0.002868, +0.005477] | +0.013581 [+0.008612, +0.018455] | -2.64% | 7505: -2.82% |
| nba | 18310 / 142 | 2026-12-03 to 2026-12-29 | 0.136508 / 0.137178 | 0.436046 / 0.440324 | -0.000670 [-0.001063, -0.000327] | -0.004278 [-0.007275, -0.001938] | -2.78% | 292: -1.74% |
| nhl | 3043 / 135 | 2026-12-03 to 2026-12-29 | 0.133313 / 0.134421 | 0.427577 / 0.438930 | -0.001108 [-0.002368, +0.000105] | -0.011353 [-0.019512, -0.004092] | -2.10% | 945: -2.02% |
| ncaab | 16328 / 817 | 2026-12-03 to 2026-12-29 | 0.127551 / 0.117031 | 0.420890 / 0.382635 | +0.010521 [+0.007848, +0.013387] | +0.038255 [+0.027621, +0.049657] | -2.57% | 6268: -2.99% |

### Tracker — dec29
| Cohort | n / games | Dates | Brier model / ask | Log loss model / ask | ΔBrier [game 95% CI] | Δlog loss [game 95% CI] | ROI all legs | Edge legs: ROI |
|---|---:|---|---:|---:|---|---|---:|---:|
| ALL | 2707 / 80 | 2026-12-29 to 2026-12-29 | 0.132982 / 0.123164 | 0.441403 / 0.398365 | +0.009818 [+0.002867, +0.018878] | +0.043038 [+0.014198, +0.081377] | -2.38% | 737: -3.59% |
| nba | 1127 / 9 | 2026-12-29 to 2026-12-29 | 0.128427 / 0.128594 | 0.414676 / 0.416793 | -0.000167 [-0.001040, +0.000506] | -0.002118 [-0.008706, +0.001921] | -1.66% | 10: -1.96% |
| nhl | 260 / 11 | 2026-12-29 to 2026-12-29 | 0.140947 / 0.140244 | 0.445206 / 0.442314 | +0.000703 [-0.001345, +0.003178] | +0.002891 [-0.003249, +0.009919] | -3.90% | 66: 1.45% |
| ncaab | 1320 / 60 | 2026-12-29 to 2026-12-29 | 0.135302 / 0.115164 | 0.463474 / 0.373975 | +0.020139 [+0.005928, +0.037983] | +0.089499 [+0.035520, +0.157607] | -2.69% | 661: -4.13% |

### Tracker — dec28
| Cohort | n / games | Dates | Brier model / ask | Log loss model / ask | ΔBrier [game 95% CI] | Δlog loss [game 95% CI] | ROI all legs | Edge legs: ROI |
|---|---:|---|---:|---:|---|---|---:|---:|
| ALL | 1094 / 34 | 2026-12-28 to 2026-12-28 | 0.133672 / 0.130590 | 0.428548 / 0.423943 | +0.003082 [-0.006040, +0.014178] | +0.004605 [-0.024924, +0.040009] | -1.37% | 269: 4.38% |
| nba | 521 / 4 | 2026-12-28 to 2026-12-28 | 0.142021 / 0.141593 | 0.452607 / 0.451898 | +0.000428 — | +0.000708 — | -3.46% | 5: -100.00% |
| nhl | 191 / 7 | 2026-12-28 to 2026-12-28 | 0.112007 / 0.112969 | 0.374655 / 0.388894 | -0.000962 [-0.006278, +0.002572] | -0.014239 [-0.049985, +0.005208] | 0.74% | 43: 6.38% |
| ncaab | 382 / 23 | 2026-12-28 to 2026-12-28 | 0.133119 / 0.124393 | 0.422682 / 0.403340 | +0.008726 [-0.018613, +0.035450] | +0.019342 [-0.061176, +0.105284] | 0.47% | 221: 5.95% |

### Placed — all
| Cohort | n / games | Dates | Brier model / ask | Log loss model / ask | ΔBrier [game 95% CI] | Δlog loss [game 95% CI] | ROI all legs | Edge legs: ROI |
|---|---:|---|---:|---:|---|---|---:|---:|
| nba | 4479 / 230 | 2026-11-04 to 2026-12-29 | 0.108163 / 0.104980 | 0.369374 / 0.356629 | +0.003183 [+0.002006, +0.004635] | +0.012745 [+0.007673, +0.018456] | -1.74% | 838: -1.74% |
| nhl | 859 / 141 | 2026-11-04 to 2026-12-29 | 0.122721 / 0.121675 | 0.400911 / 0.397628 | +0.001046 [-0.001439, +0.003472] | +0.003283 [-0.005938, +0.012308] | 0.26% | 439: 0.79% |
| nfl | 491 / 45 | 2026-11-15 to 2026-12-28 | 0.129175 / 0.118324 | 0.426116 / 0.385324 | +0.010852 [+0.004928, +0.018115] | +0.040792 [+0.015573, +0.070790] | -0.38% | 118: -2.71% |
| ncaaf | 60 / 26 | 2026-11-28 to 2026-12-29 | 0.113703 / 0.114730 | 0.374563 / 0.380068 | -0.001027 [-0.002754, +0.000847] | -0.005505 [-0.015258, +0.004166] | -0.97% | 9: 11.94% |
| ncaab | 484 / 151 | 2026-11-04 to 2026-12-29 | 0.155630 / 0.147736 | 0.525789 / 0.469327 | +0.007894 [+0.001288, +0.015069] | +0.056462 [+0.013163, +0.111461] | -6.11% | 214: -12.80% |

### Placed — dec29
| Cohort | n / games | Dates | Brier model / ask | Log loss model / ask | ΔBrier [game 95% CI] | Δlog loss [game 95% CI] | ROI all legs | Edge legs: ROI |
|---|---:|---|---:|---:|---|---|---:|---:|
| nba | 218 / 9 | 2026-12-29 to 2026-12-29 | 0.099481 / 0.100056 | 0.347136 / 0.348363 | -0.000574 [-0.001927, +0.000954] | -0.001226 [-0.009459, +0.007057] | -3.95% | 53: -2.42% |
| nhl | 13 / 6 | 2026-12-29 to 2026-12-29 | 0.063228 / 0.071077 | 0.220542 / 0.265266 | -0.007849 [-0.014847, -0.000050] | -0.044724 [-0.084556, -0.004447] | 3.18% | 7: 11.82% |
| ncaaf | 15 / 3 | 2026-12-29 to 2026-12-29 | 0.085892 / 0.091113 | 0.285764 / 0.313330 | -0.005221 — | -0.027566 — | 2.77% | 9: 11.94% |
| ncaab | 34 / 9 | 2026-12-29 to 2026-12-29 | 0.261174 / 0.238653 | 0.936176 / 0.718541 | +0.022521 [-0.018332, +0.068997] | +0.217634 [-0.072453, +0.580076] | -20.97% | 30: -24.84% |

### Placed — dec28
| Cohort | n / games | Dates | Brier model / ask | Log loss model / ask | ΔBrier [game 95% CI] | Δlog loss [game 95% CI] | ROI all legs | Edge legs: ROI |
|---|---:|---|---:|---:|---|---|---:|---:|
| nba | 121 / 4 | 2026-12-28 to 2026-12-28 | 0.087944 / 0.086468 | 0.315293 / 0.326534 | +0.001477 — | -0.011241 — | 1.41% | 25: 8.08% |
| nfl | 18 / 1 | 2026-12-28 to 2026-12-28 | 0.116288 / 0.083022 | 0.415491 / 0.279440 | +0.033265 — | +0.136051 — | -1.78% | 6: -22.63% |
| ncaaf | 4 / 2 | 2026-12-28 to 2026-12-28 | 0.269613 / 0.270125 | 0.751567 / 0.752397 | -0.000513 — | -0.000830 — | -30.80% | 0: — |

### Placed — new
| Cohort | n / games | Dates | Brier model / ask | Log loss model / ask | ΔBrier [game 95% CI] | Δlog loss [game 95% CI] | ROI all legs | Edge legs: ROI |
|---|---:|---|---:|---:|---|---|---:|---:|
| nba | 339 / 13 | 2026-12-28 to 2026-12-29 | 0.095363 / 0.095206 | 0.335771 / 0.340571 | +0.000158 [-0.002121, +0.002453] | -0.004801 [-0.020520, +0.007835] | -2.08% | 78: 0.75% |
| nhl | 13 / 6 | 2026-12-29 to 2026-12-29 | 0.063228 / 0.071077 | 0.220542 / 0.265266 | -0.007849 [-0.014847, -0.000050] | -0.044724 [-0.084556, -0.004447] | 3.18% | 7: 11.82% |
| nfl | 18 / 1 | 2026-12-28 to 2026-12-28 | 0.116288 / 0.083022 | 0.415491 / 0.279440 | +0.033265 — | +0.136051 — | -1.78% | 6: -22.63% |
| ncaaf | 19 / 5 | 2026-12-28 to 2026-12-29 | 0.124570 / 0.128800 | 0.383828 / 0.405765 | -0.004230 [-0.005895, +0.000433] | -0.021938 [-0.032588, +0.001597] | -3.48% | 9: 11.94% |
| ncaab | 34 / 9 | 2026-12-29 to 2026-12-29 | 0.261174 / 0.238653 | 0.936176 / 0.718541 | +0.022521 [-0.018332, +0.068997] | +0.217634 [-0.072453, +0.580076] | -20.97% | 30: -24.84% |

### Tracker — newly settled since Dec 28
| Cohort | n / games | Dates | Brier model / ask | Log loss model / ask | ΔBrier [game 95% CI] | Δlog loss [game 95% CI] | ROI all legs | Edge legs: ROI |
|---|---:|---|---:|---:|---|---|---:|---:|
| nba | 1648 / 13 | 2026-12-28 to 2026-12-29 | 0.132725 / 0.132703 | 0.426667 / 0.427891 | +0.000021 [-0.000645, +0.000534] | -0.001224 [-0.005940, +0.001658] | -2.23% | 15: -35.34% |
| nhl | 451 / 18 | 2026-12-28 to 2026-12-29 | 0.128691 / 0.128693 | 0.415327 / 0.419691 | -0.000002 [-0.002494, +0.002153] | -0.004364 [-0.021314, +0.005739] | -1.94% | 109: 3.36% |
| ncaab | 1702 / 83 | 2026-12-28 to 2026-12-29 | 0.134812 / 0.117235 | 0.454319 / 0.380566 | +0.017577 [+0.004578, +0.033331] | +0.073753 [+0.021544, +0.136320] | -2.00% | 882: -1.66% |

Market-level details are in evaluation.json.

### Fee-inclusive ROI confidence intervals
| Cohort | ROI all legs [game 95% CI] | ROI edge legs [game 95% CI] |
|---|---|---|
| tracker all nba | -2.78% [-3.57%, -2.10%] | -1.74% [-11.66%, 9.00%] |
| tracker all ncaab | -2.57% [-3.76%, -1.43%] | -2.99% [-5.50%, -0.46%] |
| tracker all nhl | -2.10% [-4.33%, 0.07%] | -2.02% [-6.11%, 1.80%] |
| tracker all ALL | -2.64% [-3.27%, -2.03%] | -2.82% [-5.21%, -0.57%] |
| tracker dec29 nba | -1.66% [-3.34%, -0.24%] | -1.96% [-36.52%, 50.64%] |
| tracker dec29 ncaab | -2.69% [-7.19%, 1.21%] | -4.13% [-12.33%, 3.81%] |
| tracker dec29 nhl | -3.90% [-9.98%, 1.76%] | 1.45% [-18.41%, 19.07%] |
| tracker dec29 ALL | -2.38% [-4.68%, -0.13%] | -3.59% [-10.75%, 4.17%] |
| placed all nba | -1.74% [-3.04%, -0.46%] | -1.74% [-5.16%, 1.68%] |
| placed all ncaab | -6.11% [-11.90%, -0.53%] | -12.80% [-24.59%, -2.22%] |
| placed all ncaaf | -0.97% [-15.53%, 10.72%] | 11.94% — |
| placed all nfl | -0.38% [-5.04%, 3.81%] | -2.71% [-16.48%, 8.53%] |
| placed all nhl | 0.26% [-3.08%, 3.67%] | 0.79% [-3.73%, 5.42%] |
| placed dec29 nba | -3.95% [-9.59%, 2.00%] | -2.42% [-17.75%, 3.45%] |
| placed dec29 ncaab | -20.97% [-51.95%, 7.53%] | -24.84% [-57.15%, 8.73%] |
| placed dec29 ncaaf | 2.77% — | 11.94% — |
| placed dec29 nhl | 3.18% [-10.57%, 13.64%] | 11.82% — |

### Served model versions, Dec 28–29
| Source / sport / version | n / games | Hit / model / ask | ΔBrier vs ask [95% CI] | Δlog loss vs ask [95% CI] | Edge legs: ROI |
|---|---:|---|---|---|---:|
| tracker|nba|nba-p0-cv-selected | 1648 / 13 | 83.07% / 83.24% / 83.55% | +0.000021 [-0.000645, +0.000534] | -0.001224 [-0.005940, +0.001658] | 15: -35.34% |
| tracker|ncaab|cbb_track_travel_v1_2026-11-30@b7605f8c | 1702 / 83 | 83.37% / 86.85% / 83.72% | +0.017577 [+0.004578, +0.033331] | +0.073753 [+0.021544, +0.136320] | 882: -1.66% |
| tracker|nhl|nhl-p0-cv-selected | 451 / 18 | 83.15% / 83.73% / 83.41% | -0.000002 [-0.002494, +0.002153] | -0.004364 [-0.021314, +0.005739] | 109: 3.36% |
| placed|nba|None | 71 / 9 | 81.69% / 88.68% / 89.41% | -0.001510 [-0.003930, +0.000716] | -0.009024 [-0.023319, +0.003712] | 2: 6.38% |
| placed|nba|data/predictions/nba_2026-12-28.json | 74 / 4 | 93.24% / 87.17% / 90.93% | +0.001107 — | -0.001583 — | 9: 8.70% |
| placed|nba|data/predictions/nba_2026-12-28_1645.json | 21 / 4 | 85.71% / 84.91% / 90.38% | +0.007351 — | -0.050915 — | 5: 11.11% |
| placed|nba|data/predictions/nba_2026-12-28_2012.json | 26 / 4 | 84.61% / 77.43% / 76.27% | -0.002215 — | -0.006683 — | 11: 5.88% |
| placed|nba|data/predictions/nba_2026-12-29.json | 105 / 9 | 89.52% / 91.14% / 91.86% | +0.001231 [-0.001454, +0.004505] | +0.012631 [-0.007280, +0.035869] | 19: -15.01% |
| placed|nba|data/predictions/nba_2026-12-29_1445.json | 5 / 4 | 100.00% / 93.01% / 91.20% | -0.002600 — | -0.019508 — | 2: 9.29% |
| placed|nba|models/sport_priors/team_scores.py:nba:joint-team-scores-recovery-v1 | 37 / 3 | 97.30% / 95.32% / 92.54% | -0.003628 — | -0.023117 — | 30: 4.20% |
| placed|ncaab|research/cbb_track_2026-11-30/shadow/forecasts.jsonl:cbb_track_travel_v1_2026-11-30 | 34 / 9 | 70.59% / 94.08% / 88.12% | +0.022521 [-0.018332, +0.068997] | +0.217634 [-0.072453, +0.580076] | 30: -24.84% |
| placed|ncaaf|kalshi_mid_market_implied | 5 / 5 | 60.00% / 63.80% / 64.40% | -0.001520 [-0.006930, +0.003245] | -0.002305 [-0.013972, +0.007524] | 0: — |
| placed|ncaaf|live_kalshi_side_ask_no_admitted_cfb_model | 5 / 5 | 60.00% / 82.20% / 82.20% | +0.000000 [+0.000000, +0.000000] | +0.000000 [+0.000000, +0.000000] | 0: — |
| placed|ncaaf|models/sport_priors/team_scores.py:cfb:joint-team-scores-recovery-v1 | 9 / 1 | 100.00% / 92.15% / 88.11% | -0.008086 — | -0.045032 — | 9: 11.94% |
| placed|nfl|data/predictions/nfl_2026-12-28_v4.json | 18 / 1 | 88.89% / 84.87% / 89.44% | +0.033265 — | +0.136051 — | 6: -22.63% |
| placed|nhl|None | 6 / 4 | 83.33% / 87.58% / 88.50% | -0.001012 — | -0.002942 — | 0: — |
| placed|nhl|models/sport_priors/team_scores.py:nhl:joint-team-scores-recovery-v1 | 7 / 3 | 100.00% / 95.43% / 88.14% | -0.013710 — | -0.080538 — | 7: 11.82% |

## Flags
1. **CBB degraded further (high confidence).** New tracker legs: 1,702 / 83 games, ΔBrier +0.017577 [+0.004578, +0.033331], mean served probability 86.85%, mean ask 83.72%, hit rate 83.37%. Dec 29 totals were the worst CBB tracker market: 689 legs, ΔBrier +0.027846 [+0.004053, +0.056791]. Cumulative CBB ΔBrier rose from +0.009700 to +0.010521. The recorded version is still cbb_track_travel_v1_2026-11-30. This agrees with Round 603, where GH-010 improved CBB versus the served model but remained worse than the ask.
2. **NFL placed legs degraded (low confidence).** Cumulative ΔBrier rose from +0.009999 to +0.010852. The only new NFL data are 18 legs from one Dec 28 game, ΔBrier +0.033265.
3. **NBA and NHL tracker advantages weakened slightly.** Cumulative NBA ΔBrier moved from −0.000738 to −0.000670, still significantly better than the ask. NHL moved from −0.001301 to −0.001108; its Brier interval still includes zero, while its log loss remains better than the ask. NBA edge ROI fell from 0.00% (277 legs) to −1.74% (292 legs).
4. Placed NBA improved slightly; placed CBB worsened. CFB moved toward slightly better than the ask, with an interval including zero.

No rollback: the new tracker data came from the same recorded model versions already present on Dec 28, and no specific recent live change is isolated as the cause. GB-206 (Dec 30, 12:04 AM PT) capped the ask at 0.95 and added vetoes for NCAAB total YES and NHL assists NO. GB-208 (Dec 30, 12:52 AM PT) raised the ladder floor to 87%. Both postdate the Dec 29 slate and have no forward settled tickets yet. Batch 22 was committed Dec 29 at 11:50 PM PT and did not meet its own success bar; it is a sportsbook-prop study, and no Dec 29 leg records it as a source.

## Calibration (paper only)
Form: q = ask + w*(served_p − ask). Only cells with newly settled data and at least 30 rows were refit. Frozen Dec 28 weights were scored first on new rows; differences below are frozen calibration minus served probability.

| Cell | New rows | Dec 28 w | Dec 30 w | Status | n / games | Hit / served / ask | Frozen Dec 28 on new rows: ΔBrier vs served [95% CI] | Frozen Dec 28 on new rows: Δlog loss vs served [95% CI] |
|---|---:|---:|---:|---|---:|---|---|---|
| placed|nba_spread | 55 | 0.00 | 0.00 | refit | 165 / 54 | 84.24% / 83.76% / 83.90% | +0.002244 [-0.000521, +0.004246] | +0.013517 [-0.002676, +0.025451] |
| placed|nba_total | 0 | 0.00 | 0.00 | carried forward | 94 / 44 | 85.11% / 84.07% / 83.40% | — | — |
| placed|nba_teamtotal | 40 | 0.00 | 0.00 | refit | 205 / 64 | 83.90% / 86.18% / 84.13% | +0.002861 [-0.000109, +0.005417] | +0.018775 [+0.000482, +0.034417] |
| placed|nhl_spread | 0 | — | — | not fitted (<30 rows) | 29 / 26 | 72.41% / 80.15% / 80.34% | — | — |
| placed|nhl_total | 5 | — | 0.00 | refit | 37 / 28 | 78.38% / 82.69% / 81.54% | — | — |
| placed|nhl_teamtotal | 8 | — | — | not fitted (<30 rows) | 8 / 5 | 87.50% / 88.99% / 87.75% | — | — |
| placed|nba_95 | 55 | 0.16 | 0.22 | refit | 349 / 97 | 95.70% / 96.68% / 95.88% | +0.001074 [-0.000077, +0.002157] | +0.004174 [-0.012506, +0.023099] |
| placed|nfl_80_90 | 11 | 0.15 | 0.09 | refit | 167 / 30 | 85.03% / 85.22% / 86.17% | -0.019334 — | -0.075969 — |
| placed|cfb_all | 19 | 0.00 | 1.00 | refit | 60 / 26 | 85.00% / 84.72% / 84.57% | +0.004230 [-0.000433, +0.005895] | +0.021938 [-0.001597, +0.032588] |
| tracker|nba_95 | 98 | 1.00 | 1.00 | refit | 1255 / 142 | 95.22% / 96.54% / 97.14% | +0.000000 [+0.000000, +0.000000] | +0.000000 [+0.000000, +0.000000] |

- NHL has no tracker game-line rows; NHL game lines are available only from placed legs. NHL spreads and NHL team totals remain below 30 rows.
- The CFB weight moved from 0 to 1 after only 19 new legs. This is an unstable 60-leg fit and stays paper only (low confidence).
- For the Dec 28 frozen CBB V5 calibration, evaluated on Dec 29: moneyline w=0, spread w=0, total w=0.22. Total ΔBrier versus served was −0.024925 [−0.048907, −0.005684] (689 legs).
- The older V5 CBB calibration after Dec 16 improved Brier and log loss in all three CBB markets, but covers only 8 dates, below the 30-date gate. Its forward results are against the served model, not evidence of beating Kalshi.

### Daily walk-forward calibration
| Tracker sport / market | Walk-forward n | ΔBrier calibrated vs served [95% CI] | Δlog loss calibrated vs served [95% CI] | Last w |
|---|---:|---|---|---:|
| nba|player_assists | 3370 | +0.000000 [+0.000000, +0.000000] | +0.000000 [+0.000000, +0.000000] | 1.00 |
| nba|player_points | 4521 | +0.000117 [-0.000035, +0.000351] | +0.001064 [-0.000088, +0.003133] | 1.00 |
| nba|player_rebounds | 4897 | +0.000000 [+0.000000, +0.000000] | +0.000000 [+0.000000, +0.000000] | 1.00 |
| nba|player_threes | 4495 | +0.000078 [-0.000020, +0.000239] | +0.000792 [-0.000102, +0.002475] | 1.00 |
| ncaab|moneyline | 380 | -0.017796 [-0.027305, -0.008363] | -0.070707 [-0.103955, -0.041242] | 0.00 |
| ncaab|spread | 6152 | -0.014570 [-0.018801, -0.010512] | -0.050670 [-0.065415, -0.036164] | 0.04 |
| ncaab|total | 6889 | -0.008421 [-0.012438, -0.004603] | -0.034938 [-0.050902, -0.019532] | 0.21 |
| nhl|player_points | 2434 | +0.000450 [-0.000057, +0.001075] | +0.002805 [+0.000205, +0.006331] | 1.00 |
| cell placed|nba_spread | 121 | -0.013312 [-0.036225, +0.002026] | -0.041776 [-0.122594, +0.010903] | 0.00 |
| cell placed|nba_teamtotal | 122 | -0.004221 [-0.011712, +0.001566] | -0.024824 [-0.063778, +0.006939] | 0.00 |
| cell placed|nhl_total | 5 | +0.012144 — | +0.077879 — | 0.00 |
| cell placed|nba_95 | 306 | -0.000381 [-0.001376, +0.000347] | -0.005150 [-0.013572, +0.002264] | 0.19 |
| cell placed|nfl_80_90 | 117 | -0.007778 [-0.016912, -0.001346] | -0.027187 [-0.059128, -0.004065] | 0.15 |
| cell placed|cfb_all | 15 | +0.005221 — | +0.027566 — | 0.00 |
| cell tracker|nba_95 | 1176 | +0.000000 [+0.000000, +0.000000] | +0.000000 [+0.000000, +0.000000] | 1.00 |

All frozen calibration candidates remain paper only.


## Experiment: CBB position-specific defensive matchups
Backlog B-MAT-01/B-MAT-02. Each team's previous-five-game rotation determines how its scoring, rebounding and turnovers are distributed across guards, forwards and centers. Those shares are matched to the opponent's prior defensive residuals by position. Baseline and challenger share market probability, Elo, and general offense and defense controls.

All nine market-fold fits had zero game overlap. The leakage perturbation check changed no features (maximum absolute difference 0). The new scoring matchup was nonzero for 97.5%–98.7% of team-games by season.

**Result: rejected (moderate-to-high confidence).** The primary challenger was worse than baseline when pooled in all three historical markets. Moneyline was significantly worse.

### Historical bookmaker closing lines
| Market | Test season | Train / test games | GID overlap | Δlog loss challenger − baseline [game 95% CI] | ΔBrier challenger − baseline [game 95% CI] |
|---|---|---:|---:|---|---|
| moneyline | 2025 | 5414 / 5647 | 0 | +0.000560 [-0.000127, +0.001251] | +0.000187 [-0.000108, +0.000465] |
| moneyline | 2026 | 11061 / 5524 | 0 | +0.000081 [-0.000241, +0.000423] | +0.000014 [-0.000117, +0.000146] |
| moneyline | 2027 | 16585 / 2072 | 0 | +0.001053 [+0.000263, +0.001903] | +0.000411 [+0.000074, +0.000760] |
| moneyline | pooled | — / 13243 | 0 | +0.000437 [+0.000115, +0.000774] | +0.000150 [+0.000017, +0.000286] |
| spread | 2025 | 5435 / 5762 | 0 | +0.000541 [+0.000081, +0.001025] | +0.000270 [+0.000041, +0.000511] |
| spread | 2026 | 11197 / 5714 | 0 | +0.000067 [-0.000136, +0.000272] | +0.000034 [-0.000068, +0.000136] |
| spread | 2027 | 16911 / 2252 | 0 | -0.000233 [-0.000780, +0.000282] | -0.000117 [-0.000390, +0.000140] |
| spread | pooled | — / 13728 | 0 | +0.000217 [-0.000010, +0.000443] | +0.000108 [-0.000005, +0.000221] |
| total | 2025 | 5441 / 5762 | 0 | -0.000178 [-0.001114, +0.000789] | -0.000091 [-0.000556, +0.000388] |
| total | 2026 | 11203 / 5735 | 0 | +0.000462 [-0.000409, +0.001263] | +0.000230 [-0.000205, +0.000628] |
| total | 2027 | 16938 / 2252 | 0 | +0.000448 [-0.000803, +0.001764] | +0.000223 [-0.000400, +0.000879] |
| total | pooled | — / 13749 | 0 | +0.000192 [-0.000327, +0.000767] | +0.000094 [-0.000163, +0.000381] |

Holm-adjusted primary p-values: historical moneyline 0.040 (challenger worse), historical spread 0.192, historical total 1.000, pooled Kalshi 1.000.

### Real Kalshi prices
| Kalshi cohort | Contracts / games | Δlog loss vs baseline [game 95% CI] | ΔBrier vs baseline [game 95% CI] | Δlog loss vs YES ask [game 95% CI] | ΔBrier vs YES ask [game 95% CI] | Baseline ROI | Challenger ROI |
|---|---:|---|---|---|---|---|---|
| pooled | 70823 / 7073 | -0.000128 [-0.000599, +0.000329] | -0.000047 [-0.000260, +0.000156] | +0.009893 [+0.006476, +0.013088] | +0.004026 [+0.003091, +0.004938] | 54894: -12.03% [-14.11%, -9.91%] | 54981: -11.57% [-13.53%, -9.47%] |
| season_2026 | 6674 / 4861 | +0.000431 [+0.000015, +0.000864] | +0.000171 [-0.000016, +0.000358] | -0.078173 [-0.092415, -0.064583] | -0.015639 [-0.018838, -0.012460] | 1930: -4.75% [-7.26%, -2.40%] | 1960: -4.36% [-6.71%, -1.94%] |
| season_2027 | 64149 / 2212 | -0.000186 [-0.000665, +0.000320] | -0.000070 [-0.000289, +0.000157] | +0.019056 [+0.015756, +0.022043] | +0.006071 [+0.005122, +0.006950] | 52964: -12.86% [-15.14%, -10.54%] | 53021: -12.38% [-14.60%, -10.07%] |
| market_moneyline | 6715 / 6715 | +0.000419 [+0.000077, +0.000770] | +0.000135 [+0.000003, +0.000272] | +0.001661 [+0.000501, +0.002884] | +0.000658 [+0.000271, +0.001068] | 2076: -2.23% [-4.21%, -0.30%] | 2117: -2.51% [-4.54%, -0.49%] |
| market_spread | 27787 / 3091 | +0.000179 [-0.000113, +0.000483] | +0.000030 [-0.000093, +0.000156] | +0.006989 [+0.002968, +0.010741] | +0.001827 [+0.000706, +0.002851] | 22589: -13.97% [-17.48%, -10.39%] | 22652: -13.40% [-16.98%, -9.98%] |
| market_total | 36321 / 3097 | -0.000464 [-0.001309, +0.000347] | -0.000140 [-0.000528, +0.000229] | +0.013637 [+0.008039, +0.018826] | +0.006330 [+0.004760, +0.007878] | 30229: -13.14% [-16.21%, -10.18%] | 30212: -12.56% [-15.71%, -9.35%] |
| source_archive | 41758 / 6038 | +0.000008 | +0.000010 | +0.002095 | +0.002256 | 30990: -10.67% [-13.41%, -8.06%] | 31076: -10.29% [-12.88%, -7.66%] |
| source_capture | 28468 / 1027 | -0.000331 | -0.000131 | +0.021066 | +0.006594 | 23429: -13.92% [-17.20%, -10.89%] | 23432: -13.32% [-16.45%, -10.25%] |
| source_tracker | 597 / 289 | +0.000036 | -0.000058 | +0.022638 | +0.005289 | 475: -37.17% [-63.18%, -6.49%] | 473: -37.32% [-64.94%, -6.23%] |
| native_2027 | 64149 / 2212 | +0.003476 [+0.001497, +0.005346] | +0.001178 [+0.000472, +0.001863] | +0.004326 [+0.000843, +0.007734] | +0.001428 [+0.000332, +0.002530] | 33582: -1.97% [-3.17%, -0.82%] | 37075: -2.60% [-3.88%, -1.38%] |
| native_2027_moneyline | 1953 / 1953 | +0.003268 | +0.001176 | +0.002915 | +0.000964 | 69: -10.71% [-28.98%, 7.08%] | 546: -9.85% [-17.14%, -2.77%] |
| native_2027_spread | 26831 / 2135 | +0.003063 | +0.000988 | +0.002779 | +0.001079 | 11307: -1.07% [-3.12%, 0.94%] | 13357: -1.48% [-3.62%, 0.56%] |
| native_2027_total | 35365 / 2141 | +0.003801 | +0.001323 | +0.005577 | +0.001719 | 22206: -2.38% [-3.86%, -1.00%] | 23172: -3.07% [-4.71%, -1.54%] |
| dec28_29 | 2496 / 85 | -0.000442 | -0.000211 | +0.029231 | +0.008792 | 2044: -13.19% [-24.04%, -1.76%] | 2042: -13.03% [-23.97%, -1.81%] |

On 70,823 Kalshi contracts across 7,073 games, the challenger did not significantly improve on baseline. It was worse than the Kalshi midpoint by +0.020829 log loss and +0.006296 Brier, and worse than the YES ask. One hypothetical contract on each selected edge cost $13,760.16 including fees and lost $1,592.16 (−11.57%; 95% CI −13.53% to −9.47%).

The secondary Kalshi-native fit, trained on 2025–26 Kalshi contracts, was significantly worse with the new features: Δlog loss +0.003476 [+0.001497, +0.005346]. In the 2025–26 Kalshi season, the challenger has lower loss than the YES ask but higher loss than the midpoint (+0.005018 log loss), so that comparison against the ask is not evidence of an edge.

The secondary gradient-boosting model beat the logistic baseline on historical data: Δlog loss −0.002564 [−0.003719, −0.001395] for moneyline, −0.001235 [−0.002142, −0.000343] for spreads, and −0.001115 [−0.001984, −0.000202] for totals. It has no matched gradient-boosting control without the new features, and it was not evaluated on Kalshi. Under the preregistration it cannot rescue the failed primary test. A future separately preregistered test could check whether the gain comes from nonlinear modeling itself.

One batch of 60 captured contracts failed to return native settlements and was excluded; 14,102 of 14,162 requested settlements were retrieved. Given 70,823 scored contracts and the size of the deficit against Kalshi, this is unlikely to change the decision (high confidence).

## Dec 28 frozen CBB transfer experiment: forward score
The Dec 28 frozen models were applied unchanged to Dec 28–29 Kalshi contracts. Zero overlapping games with the CBB data used by Dec 28.

| Cohort | Contracts / games | Δlog loss challenger − baseline [game 95% CI] | ΔBrier challenger − baseline [game 95% CI] | Δlog loss challenger − YES ask [game 95% CI] | ΔBrier challenger − YES ask [game 95% CI] | Baseline ROI | Challenger ROI |
|---|---:|---|---|---|---|---|---|
| pooled | 2496 / 85 | -0.000401 [-0.002600, +0.001849] | -0.000178 [-0.001092, +0.000763] | +0.028693 [+0.014274, +0.042524] | +0.008400 [+0.003947, +0.012585] | 2053: -13.16% [-24.85%, -0.86%] | 2055: -11.98% [-23.01%, -0.29%] |
| moneyline | 52 / 52 | +0.001833 [-0.001616, +0.005514] | +0.000644 [-0.000732, +0.002073] | -0.000454 [-0.008183, +0.008785] | +0.001355 [-0.001716, +0.005051] | 13: 8.79% [-9.42%, 22.76%] | 14: 5.26% [-10.79%, 15.32%] |
| spread | 1064 / 85 | -0.001663 [-0.005756, +0.002315] | -0.000532 [-0.002144, +0.001020] | +0.010618 [-0.014177, +0.032316] | +0.001984 [-0.004870, +0.008101] | 912: -7.71% [-27.08%, 10.44%] | 910: -7.71% [-26.27%, 10.64%] |
| total | 1380 / 85 | +0.000488 [-0.001660, +0.002579] | +0.000064 [-0.000903, +0.001014] | +0.043727 [+0.021572, +0.064729] | +0.013613 [+0.006336, +0.020706] | 1128: -17.59% [-32.95%, -2.44%] | 1131: -15.52% [-31.13%, -0.33%] |
| 2026-12-28 | 593 / 24 | -0.000619 [-0.005030, +0.003972] | -0.000148 [-0.002034, +0.001772] | +0.029200 [-0.002779, +0.057377] | +0.010367 [+0.001299, +0.019053] | 459: -24.68% [-44.89%, -3.07%] | 467: -23.45% [-43.17%, -3.22%] |
| 2026-12-29 | 1903 / 61 | -0.000333 [-0.002853, +0.002148] | -0.000187 [-0.001271, +0.000860] | +0.028535 [+0.012483, +0.043044] | +0.007788 [+0.002818, +0.012360] | 1594: -9.43% [-22.50%, 4.35%] | 1588: -8.12% [-20.99%, 5.48%] |

The frozen transfer challenger is indistinguishable from its baseline and significantly worse than Kalshi. It remains rejected (moderate confidence; two dates). The Kalshi settlement request for moneyline event KXNCAAMBGAME-26DEC29FRESUCI failed; one contract, KXNCAAMBGAME-26DEC29FRESUCI-UCI, was still scored using a settlement already available before that request.

## Decision and execution
No promotion, no shadow registration, no rollback. The promotion ledger was not changed. New calibration weights and experiment models are frozen for paper monitoring only. CBB remains the main watch item: shrinking its served probabilities toward Kalshi improved its losses against the served model in walk-forward checks, but this does not establish profitable bets after fees.

Runpod batches:
- Evaluation: e0992742fa1a477ab66815efbca25201 (success).
- First experiment and forward batch: 6fe24365d0db4f5a9007ee0c54617800 (forward scoring failed before producing results because of a script error; experiment cancelled while stalled on one-event-at-a-time Kalshi requests).
- Corrected forward scoring: 80a1ec14107b44e5929c26544f0a2a24 (success; fixed in commit 25ec5d3e7).
- Batched-settlement experiment rerun: d794449f3b6a4c3483155af0e4445b1f (success; commit 94aca46c6).

All four batches cleaned up their remote jobs with no cleanup errors. The shared existing Runpod pod was left running.
