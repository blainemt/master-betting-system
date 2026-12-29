# Alt-ladder leg finder + alt-parlay builder: results (Nov 23, 2026, ~7:15 PM PT)

Preregistration: PREREG.md (+3 amendments, all written before any TEST result). TRAIN slates Oct 21 - Nov 8, TEST slates Nov 9 - Nov 23, 2026. Data: 32k graded pregame Kalshi rungs (pick_log, last view >=15 min before start); 0.99/0.01 placeholder asks dropped.

## Verdict
- **Nothing promoted.** No sport/family cell passed the preregistered test (ROI>0 at Bonferroni p<0.0083, Brier beats the ask, >=20 games). The live builder is wired but places nothing until a cell passes; every build is logged as SHADOW for forward testing.
- **NBA injury adjustment: built, not promoted.** TEST log-loss change vs no adjustment -0.00030 (game-clustered p=0.47). Fitted on 2023-25 boxes: each point of a missing rotation player's scoring moves his team's mean by -0.070 and the opponent's by +0.021 (a 30-ppg star out = about 2.7 points of margin).
- **NHL goalie adjustment: built, not promoted** (TEST log-loss change -0.00247, p=0.06, needed <0.05; the 2023-24 slope also had the wrong sign).
- **Benter blend (TRAIN fit) puts essentially all weight on the Kalshi price** for game lines (model weight negative: nba -0.33, nfl -0.40, nhl -0.38; price weight 1.28-1.49). Our game model adds no independent information beyond Kalshi's price right now.

## TEST calibration by sport (rungs priced 75%+ by Kalshi)
| Cell | rungs | games | hit | Kalshi ask | calibrated Model % | Brier blend vs ask (all rungs) |
|---|---|---|---|---|---|---|
| nba|game | 559 | 27 | 0.807 | 0.869 | 0.850 | 0.1712 vs 0.1720 |
| nba|prop | 36 | 19 | 0.806 | 0.832 | 0.913 | 0.1668 vs 0.1640 |
| nfl|game | 255 | 12 | 0.898 | 0.858 | 0.859 | 0.1451 vs 0.1476 |
| nfl|prop | 51 | 13 | 0.961 | 0.911 | 0.859 | 0.0615 vs 0.0530 |
| nhl|game | 114 | 19 | 0.816 | 0.843 | 0.856 | 0.1820 vs 0.1830 |
| nhl|prop | 67 | 5 | 0.821 | 0.852 | nan | nan vs nan |

## TEST qualifying single legs (cal >= 75%, beats ask + fee + 1c; cost includes fee)
| Cell | legs | games | hit | cal | ask | ROI | 90% CI (game bootstrap) |
|---|---|---|---|---|---|---|---|
| nba|game | 3 | 3 | 0.667 | 0.761 | 0.728 | -10.1% | -55% to +35% |
| nba|prop | 39 | 23 | 0.744 | 0.870 | 0.780 | -6.1% | -21% to +9% |
| nfl|game | 10 | 10 | 1.000 | 0.826 | 0.791 | +24.7% | +20% to +29% |
| nhl|game | 16 | 16 | 0.875 | 0.873 | 0.842 | +2.9% | -13% to +18% |

## Alt-parlay builder backtest ($1 tickets, 4-7 legs, <=2 per game, games not reused)
| Split | fill | tickets | wins | legs hit | mean cal joint | mean mult | ROI |
|---|---|---|---|---|---|---|---|
| test | 0.8 | 6 | 1 | 31/38 | 0.386 | 3.59 | -33% |
| test | 0.9 | 8 | 1 | 38/47 | 0.419 | 3.54 | -43% |
| test | 1.0 | 8 | 1 | 38/47 | 0.419 | 3.93 | -37% |
| train | 0.8 | 19 | 5 | 100/124 | 0.365 | 4.18 | +6% |
| train | 0.9 | 19 | 5 | 100/124 | 0.365 | 4.70 | +20% |
| train | 1.0 | 19 | 5 | 100/124 | 0.365 | 5.22 | +33% |

Secondary expanding weekly walk-forward (Oct 28 - Nov 23, fill 0.9, not used for promotion): 13 tickets, 3 wins, legs 68/82, ROI +78% (one 9.8x NBA win drives it; too few tickets to mean anything).
By sport mix (walk-forward): nba: 1/6 won, ROI +106%; nba+nfl+nhl: 1/2 won, ROI +212%; nba+nhl: 1/3 won, ROI +51%; nfl+nhl: 0/2 won, ROI -100%

## What this means in plain words
- On NBA nights the 75%+ alt rungs on Kalshi are *overpriced* in TEST: they hit 0.807 vs a 0.869 average ask (559 rungs, 27 games). An honest finder therefore finds almost no NBA game legs (3 in two weeks). That is why NBA-only nights produce nothing, and the fix is not to lower the bar.
- NFL game alts at 75%+ are *underpriced* in TEST (hit 0.898 vs ask 0.858, 12 games) and the finder's NFL legs went 10/10 (ROI +25%). That replicates the earlier NFL pocket, but 10 games is below the 20-game bar, so it stays shadow until more Sundays come in.
- NBA player floors looked underpriced in TRAIN (+3% ROI) but flipped in TEST (0.744 hit vs 0.870 cal, ROI -6%). Not stable.
- NHL game alts: TEST legs 14/16, ROI +3% (CI spans zero).
- Same-game correlation measured on TRAIN is ~0 for game-game and game-prop pairs (rho {"game-game": 0.003, "game-prop": -0.007, "prop-prop": -0.054}); the builder never credits negative correlation.
- Exploratory side-aware blend (home/away/over/under dummies, seen in pooled data) did NOT beat the ask on TEST; dropped.
- Tonight's (Nov 23) NBA board through the new builder: 1,272 rung-sides considered, 1 qualifying leg, so no ticket (research/bankroll_scaling/alt_builds/2026-11-23_nba_demo.json).

Files: results.json, secondary.json, tickets.csv, legs.csv, rungs_scored.parquet, games.parquet; params data/engine/alt_ladder_v1.json, data/engine/availability_v1.json; code engine/alt_ladder.py, engine/availability.py, scripts/alt_parlay_build.py.
