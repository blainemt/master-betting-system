# NBA situational factors — NS1 results (2026-10-21 PT)

Pre-registered in [PREREG.md](PREREG.md) (commits b1e9b1a, c632d84), then run once with `python3 -m models.nba_situ.analyze`. Raw output: `results.json`. Features: [FEATURES.md](FEATURES.md).
Data: 75,614 modal NBA contracts (2023-24 to 2025-26), priced at the median book. Projection v4 joined on 74,346. Coverage: 2025-26 play-by-play and officials fetched for all 1,237 games; heights on about 95% of contracts. **Odds API credits used: 0. Firecrawl credits used: 0.** The ESPN fetch was polite: one worker, ≥ 1.1 s per request, no 403 or 429 responses.

## Verdict
**0 survivors out of 38 tests.** One BH pass at q = .10; every test has q = 1.000. Each test is a single situational factor (or a model built from them) checked against real closing lines.
- **Probabilistic fit:** the combined model beats the market slightly. XGB gains +1.6 millinats [+0.5, +2.7] on 2025+ and Ridge +4.7 on 2024.
- **Betting:** that gain does not survive the vig. All 10 model bet tests have negative median-price ROI. The top-confidence decile loses −3.8% (ridge) and −4.0% (xgb).
- **Ranking:** nothing feeds the Top 50 ranking (the prereg requires a survivor). The features ship only as "Context (not a proven edge)" pick reasons (`models/nba_situ/live.py`, called from `picks_view.reasons`).
- **S02 (altitude second night):** N = 0. The historical prop sample contains none of those 50 games.

## Factor tests
| Test | Market / side | N / games | Hit − implied | Median-price ROI [95% CI] | 2025+ ROI (N) | p | q | Survivor |
|---|---|---:|---:|---:|---:|---:|---:|---|
| S01 | points under | 1427/524 | 3.1% | -0.8% [-5.6, 4.0] | 1.9% (421) | 0.640 | 1.000 | no |
| S02 | points under | 0/0 | — | — — | — (0) | 1.000 | 1.000 | no |
| S03 | points under | 794/158 | 2.1% | -2.6% [-8.5, 3.2] | 5.2% (227) | 0.803 | 1.000 | no |
| S04 | points under | 75/20 | 16.3% | 23.0% [1.3, 44.0] | -0.2% (28) | 1.000 | 1.000 | no |
| S05 | points over | 1452/294 | -0.3% | -7.3% [-11.7, -3.0] | -4.1% (449) | 1.000 | 1.000 | no |
| S06 | points under | 225/207 | -1.7% | -10.4% [-22.5, 1.9] | -9.2% (79) | 0.952 | 1.000 | no |
| S07 | rebounds over | 1488/932 | -0.4% | -7.3% [-12.0, -2.5] | -5.7% (490) | 0.999 | 1.000 | no |
| S08 | rebounds under | 1263/825 | 2.5% | -1.9% [-6.7, 3.1] | -0.5% (373) | 0.778 | 1.000 | no |
| S09 | points under | 403/266 | 3.2% | -0.6% [-9.6, 8.5] | 1.9% (94) | 0.553 | 1.000 | no |
| S10 | threes over | 2787/745 | 0.2% | -6.5% [-9.9, -2.9] | -3.5% (1059) | 1.000 | 1.000 | no |
| S11 | points under | 29/21 | 18.8% | 29.2% [-3.7, 63.7] | 24.8% (6) | 1.000 | 1.000 | no |
| S12 | points over | 112/35 | -5.1% | -16.0% [-29.8, -1.7] | -9.2% (64) | 0.989 | 1.000 | no |
| S13 | points under | 203/62 | 5.9% | 4.4% [-6.8, 15.4] | 13.9% (73) | 0.221 | 1.000 | no |
| S14 | points over | 695/234 | -3.0% | -12.3% [-19.0, -5.7] | -13.6% (145) | 1.000 | 1.000 | no |
| S15 | threes under | 951/680 | 0.8% | -5.6% [-11.5, 0.5] | -0.1% (299) | 0.964 | 1.000 | no |
| S16 | threes over | 1112/736 | -1.2% | -9.6% [-15.2, -3.9] | -4.2% (404) | 1.000 | 1.000 | no |
| S17 | points over | 1275/302 | -2.6% | -11.4% [-16.5, -6.2] | -16.6% (445) | 1.000 | 1.000 | no |
| S18 | points over | 146/120 | -10.3% | -26.6% [-40.4, -12.5] | -21.0% (73) | 1.000 | 1.000 | no |
| S19 | rebounds under | 15/15 | 1.7% | 0.4% [-49.2, 48.5] | -4.8% (14) | 1.000 | 1.000 | no |
| S20 | points under | 485/98 | -1.3% | -9.5% [-16.2, -2.9] | -19.2% (115) | 0.998 | 1.000 | no |
| S21 | points under | 153/27 | 2.1% | -2.5% [-17.1, 11.1] | -0.4% (49) | 1.000 | 1.000 | no |
| S22 | assists over | 417/314 | -2.2% | -11.0% [-19.9, -2.1] | -31.4% (91) | 0.991 | 1.000 | no |
| S24 | points under | 334/203 | 2.1% | -2.8% [-12.7, 6.9] | -6.0% (129) | 0.710 | 1.000 | no |
| X1 | points over | 579/255 | -1.3% | -9.0% [-16.4, -1.7] | -8.8% (225) | 0.993 | 1.000 | no |
| X2 | points under | 511/220 | 2.7% | -1.6% [-9.7, 6.5] | -5.5% (164) | 0.654 | 1.000 | no |
| X3 | rebounds under | 21/21 | -8.2% | -19.9% [-57.4, 20.2] | -36.4% (15) | 1.000 | 1.000 | no |
| S23 | points mixed | 3753/1169 | -0.8% | -8.1% [-11.0, -5.0] | -6.8% (1718) | 1.000 | 1.000 | no |
| M-R-points | points model | 5280/862 | 0.9% | -4.9% [-7.4, -2.5] | -3.5% (2185) | 1.000 | 1.000 | no |
| M-R-rebounds | rebounds model | 5596/845 | 1.6% | -3.7% [-6.2, -1.3] | -0.7% (1865) | 0.999 | 1.000 | no |
| M-R-assists | assists model | 5252/849 | 2.5% | -2.1% [-4.6, 0.3] | -0.2% (2218) | 0.958 | 1.000 | no |
| M-R-threes | threes model | 5589/841 | 1.3% | -4.5% [-7.0, -2.1] | -1.8% (2344) | 1.000 | 1.000 | no |
| TOP-R | all model | 5073/825 | 1.6% | -3.8% [-6.3, -1.1] | -1.1% (2468) | 0.998 | 1.000 | no |
| M-G-points | points model | 5563/867 | 1.0% | -4.8% [-7.2, -2.4] | -4.4% (2161) | 1.000 | 1.000 | no |
| M-G-rebounds | rebounds model | 5916/865 | 1.7% | -3.6% [-5.9, -1.4] | -3.5% (2421) | 0.999 | 1.000 | no |
| M-G-assists | assists model | 4991/861 | 2.2% | -2.6% [-5.2, -0.1] | -1.1% (2142) | 0.977 | 1.000 | no |
| M-G-threes | threes model | 5541/862 | 1.9% | -3.2% [-5.7, -0.7] | -2.8% (2289) | 0.996 | 1.000 | no |
| TOP-G | all model | 5073/860 | 1.5% | -4.0% [-6.6, -1.4] | -2.7% (2468) | 0.998 | 1.000 | no |
| ALT1 | alt model | 4981/1187 | 2.6% | -2.3% [-5.4, 0.7] | -3.2% (1653) | 0.924 | 1.000 | no |

## Combined model vs market (log loss, millinats per bet; + = better than market)
| Market:season | B1−mkt ΔLL [CI] | Ridge−mkt ΔLL [CI] | XGB−mkt ΔLL [CI] | Ridge−B1 | XGB−B1 | N |
|---|---|---|---|---|---|---:|
| player_points:2024 | -0.46 [-1.12, +0.21] | +3.25 [+1.00, +5.52] | +4.43 [+1.99, +6.98] | +3.72 | +4.89 | 6774 |
| player_points:2025 | -0.27 [-0.99, +0.38] | +2.10 [+0.33, +3.99] | +2.08 [+0.29, +3.91] | +2.37 | +2.35 | 6591 |
| player_rebounds:2024 | +0.79 [-0.84, +2.33] | +6.20 [+3.29, +8.96] | +3.65 [+1.38, +6.06] | +5.41 | +2.86 | 6671 |
| player_rebounds:2025 | -0.48 [-1.53, +0.54] | +0.33 [-1.41, +1.98] | +1.92 [-0.10, +3.99] | +0.81 | +2.40 | 6440 |
| player_assists:2024 | -0.66 [-1.13, -0.19] | +2.70 [+0.35, +4.99] | +2.64 [+0.58, +4.81] | +3.36 | +3.30 | 6499 |
| player_assists:2025 | -0.90 [-1.72, -0.06] | +0.33 [-1.82, +2.45] | +0.22 [-1.96, +2.26] | +1.24 | +1.12 | 5913 |
| player_threes:2024 | -0.57 [-1.65, +0.50] | +6.59 [+3.54, +9.77] | +3.41 [+0.66, +6.31] | +7.16 | +3.98 | 6099 |
| player_threes:2025 | -1.06 [-2.08, -0.05] | +0.18 [-2.16, +2.44] | +2.01 [-0.29, +4.50] | +1.23 | +3.07 | 5736 |
| all:2024 | -0.22 [-0.78, +0.35] | +4.65 [+3.23, +6.07] | +3.54 [+2.23, +4.89] | +4.87 | +3.76 | 26043 |
| all:2025 | -0.66 [-1.16, -0.15] | +0.77 [-0.30, +1.83] | +1.58 [+0.47, +2.71] | +1.43 | +2.24 | 24680 |

## Calibrated gap buckets (model side p − no-vig implied)
Big gaps are model error.
- Raw v4 gaps of 20+ points predicted 79.8% but hit 52.3%.
- After market anchoring, no gap reaches 10 points, and the 5–10 point bucket still loses.

| Model | Gap bucket (pts) | Season | N | Mean model p | Mean implied | Realized hit [CI] | ROI [CI] |
|---|---|---|---:|---:|---:|---:|---:|
| v4_raw | 0-5 | all | 16509 | 52.6% | 50.1% | 50.3% [49.5, 51.0] | -6.6% [-8.0, -5.1] |
| v4_raw | 0-5 | 2025 | 8333 | 52.7% | 50.2% | 50.5% [49.4, 51.6] | -6.2% [-8.3, -4.2] |
| v4_raw | 5-10 | all | 13064 | 57.6% | 50.2% | 51.5% [50.7, 52.4] | -4.5% [-6.0, -2.9] |
| v4_raw | 5-10 | 2025 | 6405 | 57.6% | 50.2% | 51.1% [49.9, 52.4] | -5.1% [-7.5, -2.7] |
| v4_raw | 10-20 | all | 13616 | 64.4% | 50.2% | 51.3% [50.4, 52.2] | -5.0% [-6.6, -3.3] |
| v4_raw | 10-20 | 2025 | 6572 | 64.5% | 50.3% | 51.7% [50.4, 53.0] | -4.3% [-6.8, -1.7] |
| v4_raw | 20-+ | all | 7534 | 79.8% | 50.2% | 52.3% [51.1, 53.6] | -2.8% [-5.1, -0.4] |
| v4_raw | 20-+ | 2025 | 3370 | 79.6% | 50.2% | 53.2% [51.2, 55.1] | -1.0% [-4.8, 2.5] |
| B1_v4_calibrated | 0-5 | all | 49854 | 52.6% | 50.8% | 52.4% [52.0, 52.9] | -3.8% [-4.7, -3.0] |
| B1_v4_calibrated | 0-5 | 2025 | 24491 | 52.5% | 50.8% | 52.4% [51.7, 53.1] | -3.6% [-5.0, -2.4] |
| B1_v4_calibrated | 5-10 | all | 869 | 57.3% | 50.8% | 50.1% [47.0, 53.2] | -8.7% [-14.4, -3.0] |
| B1_v4_calibrated | 5-10 | 2025 | 189 | 57.3% | 51.5% | 50.8% [42.7, 58.8] | -8.5% [-22.9, 5.8] |
| B1_v4_calibrated | 10-20 | all | 0 | | | | |
| B1_v4_calibrated | 10-20 | 2025 | 0 | | | | |
| B1_v4_calibrated | 20-+ | all | 0 | | | | |
| B1_v4_calibrated | 20-+ | 2025 | 0 | | | | |
| R_ridge | 0-5 | all | 36213 | 52.6% | 50.3% | 50.7% [50.2, 51.2] | -6.2% [-7.2, -5.2] |
| R_ridge | 0-5 | 2025 | 19766 | 52.6% | 50.5% | 51.0% [50.2, 51.7] | -5.8% [-7.2, -4.4] |
| R_ridge | 5-10 | all | 12040 | 57.6% | 50.7% | 52.7% [51.8, 53.7] | -3.3% [-5.0, -1.5] |
| R_ridge | 5-10 | 2025 | 4396 | 57.7% | 51.1% | 53.9% [52.4, 55.3] | -1.6% [-4.3, 1.2] |
| R_ridge | 10-20 | all | 2432 | 62.4% | 50.2% | 51.2% [49.3, 53.1] | -5.2% [-8.8, -1.5] |
| R_ridge | 10-20 | 2025 | 518 | 62.7% | 50.5% | 52.7% [48.3, 56.7] | -2.5% [-10.6, 5.2] |
| R_ridge | 20-+ | all | 38 | 73.2% | 50.1% | 71.1% [54.2, 83.3] | 32.4% [2.5, 54.1] |
| R_ridge | 20-+ | 2025 | 0 | | | | |
| G_xgb | 0-5 | all | 35996 | 52.5% | 50.2% | 50.7% [50.1, 51.2] | -6.2% [-7.1, -5.2] |
| G_xgb | 0-5 | 2025 | 19329 | 52.5% | 50.3% | 50.6% [49.8, 51.4] | -6.3% [-7.7, -4.8] |
| G_xgb | 5-10 | all | 12786 | 57.4% | 50.5% | 52.5% [51.6, 53.4] | -3.2% [-4.9, -1.6] |
| G_xgb | 5-10 | 2025 | 5031 | 57.4% | 50.7% | 53.4% [52.0, 54.8] | -1.8% [-4.5, 0.8] |
| G_xgb | 10-20 | all | 1932 | 61.8% | 49.8% | 51.1% [48.9, 53.3] | -4.0% [-8.2, 0.1] |
| G_xgb | 10-20 | 2025 | 320 | 60.6% | 49.2% | 48.1% [43.0, 53.2] | -8.4% [-18.5, 1.3] |
| G_xgb | 20-+ | all | 9 | 67.6% | 46.7% | 55.6% [22.2, 88.9] | 10.0% [-56.1, 77.7] |
| G_xgb | 20-+ | 2025 | 0 | | | | |

## High-probability calibration (contract level)
**Market-anchored (B1) and market probabilities are well calibrated at 70–80%.** Raw v4 is badly overconfident.
| Model | p_side ≥ | N | Mean model p | Mean implied | Realized hit [CI] |
|---|---:|---:|---:|---:|---:|
| B1 | 0.55 | 15974 | 59.8% | 57.7% | 60.0% [59.3, 60.8] |
| B1 | 0.60 | 6061 | 63.8% | 61.7% | 64.8% [63.6, 66.1] |
| B1 | 0.65 | 1544 | 68.9% | 67.0% | 70.9% [68.6, 73.2] |
| B1 | 0.70 | 356 | 76.1% | 74.5% | 79.2% [74.6, 83.4] |
| B1 | 0.80 | 41 | 84.4% | 83.4% | 92.7% [82.9, 100.0] |
| R | 0.55 | 21858 | 60.5% | 55.3% | 56.9% [56.3, 57.6] |
| R | 0.60 | 9896 | 64.5% | 58.3% | 60.8% [59.8, 61.8] |
| R | 0.65 | 3481 | 68.8% | 61.5% | 64.7% [63.1, 66.3] |
| R | 0.70 | 887 | 73.7% | 64.9% | 68.5% [65.3, 71.5] |
| R | 0.80 | 72 | 83.1% | 75.2% | 80.6% [71.0, 89.0] |
| G | 0.55 | 21534 | 60.4% | 55.2% | 56.8% [56.1, 57.4] |
| G | 0.60 | 9405 | 64.3% | 58.4% | 60.4% [59.4, 61.4] |
| G | 0.65 | 3175 | 68.6% | 61.9% | 64.9% [63.3, 66.6] |
| G | 0.70 | 757 | 73.7% | 66.1% | 71.5% [68.2, 74.6] |
| G | 0.80 | 65 | 83.5% | 79.0% | 81.5% [70.1, 91.8] |
| v4_raw | 0.55 | 34472 | 66.6% | 52.5% | 54.1% [53.6, 54.7] |
| v4_raw | 0.60 | 24534 | 70.3% | 53.4% | 55.1% [54.5, 55.8] |
| v4_raw | 0.65 | 15906 | 74.6% | 53.8% | 56.2% [55.4, 57.1] |
| v4_raw | 0.70 | 9524 | 79.4% | 53.8% | 56.2% [55.1, 57.3] |
| v4_raw | 0.80 | 3521 | 88.3% | 53.3% | 55.6% [53.8, 57.4] |
| market | 0.55 | 19621 | 58.9% | 58.9% | 60.4% [59.7, 61.0] |
| market | 0.60 | 5718 | 63.3% | 63.3% | 64.7% [63.4, 65.9] |
| market | 0.65 | 1139 | 68.7% | 68.7% | 73.0% [70.3, 75.5] |
| market | 0.70 | 293 | 75.7% | 75.7% | 79.9% [75.1, 84.4] |
| market | 0.80 | 17 | 89.1% | 89.1% | 94.1% [82.4, 100.0] |

## Alt-ladder calibration (box-outcome pseudo-strikes P(X ≥ k))
**The market-anchored NB is calibrated within about 1 point from 70% to 95%.** This is the right distribution for pricing alt strikes for parlays.
| Distribution | Predicted P(X ≥ k) bin | N | Mean predicted | Realized [CI] |
|---|---|---:|---:|---:|
| v4_raw | 0.70-0.75 | 18891 | 72.5% | 75.5% [74.9, 76.2] |
| v4_raw | 0.75-0.80 | 19880 | 77.5% | 80.2% [79.6, 80.9] |
| v4_raw | 0.80-0.85 | 21512 | 82.5% | 84.1% [83.6, 84.7] |
| v4_raw | 0.85-0.90 | 23911 | 87.6% | 88.6% [88.1, 89.0] |
| v4_raw | 0.90-0.95 | 29930 | 92.6% | 92.5% [92.2, 92.9] |
| v4_raw | all .70–.95, points | 62431 | 84.0% | 84.8% |
| v4_raw | all .70–.95, rebounds | 26751 | 84.1% | 86.7% |
| v4_raw | all .70–.95, assists | 17046 | 83.3% | 85.4% |
| v4_raw | all .70–.95, threes | 7896 | 80.6% | 82.2% |
| market_anchored | 0.70-0.75 | 20570 | 72.5% | 72.5% [71.8, 73.1] |
| market_anchored | 0.75-0.80 | 21583 | 77.5% | 78.2% [77.6, 78.8] |
| market_anchored | 0.80-0.85 | 23777 | 82.6% | 82.6% [82.0, 83.1] |
| market_anchored | 0.85-0.90 | 26177 | 87.6% | 87.1% [86.7, 87.6] |
| market_anchored | 0.90-0.95 | 33580 | 92.6% | 91.8% [91.4, 92.1] |
| market_anchored | all .70–.95, points | 68484 | 84.1% | 83.1% |
| market_anchored | all .70–.95, rebounds | 28999 | 84.1% | 84.8% |
| market_anchored | all .70–.95, assists | 18685 | 83.4% | 84.4% |
| market_anchored | all .70–.95, threes | 9519 | 81.5% | 81.6% |

## Off-modal strikes (ALT1 descriptive)
Strikes priced off the modal line are roughly fair. ALT1 ROI is −2.3% [−5.4, +0.7].
| Model p_alt bin | N | Mean model | Mean alt no-vig | Realized |
|---|---:|---:|---:|---:|
| 0.0 | 2 | 6.0% | 28.4% | 50.0% |
| 0.1 | 18 | 17.6% | 32.4% | 27.8% |
| 0.2 | 1373 | 27.9% | 31.9% | 29.2% |
| 0.3 | 14384 | 35.4% | 34.4% | 31.6% |
| 0.4 | 10168 | 43.9% | 44.3% | 42.4% |
| 0.5 | 9882 | 55.7% | 54.8% | 53.4% |
| 0.6 | 4731 | 63.6% | 63.3% | 61.7% |
| 0.7 | 253 | 72.1% | 66.8% | 69.6% |
| 0.8 | 7 | 82.9% | 51.9% | 85.7% |
| 0.9 | 2 | 95.2% | 52.3% | 100.0% |

## Where real 50%-to-80% gaps could plausibly come from
These are not situational factors. They are:
- stale lines after news (lineups or injuries in the last 30 minutes),
- soft or pick'em books that are slow to move (Dabble),
- Kalshi alt ladders that are thin or mispriced relative to a market-anchored distribution,
- low-attention markets.

The same anchored-NB comparison can be pointed at those quotes (forward capture).
