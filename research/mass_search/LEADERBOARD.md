# Mass edge search — LEADERBOARD

Updated Dec 10 2026 03:32 PM PT · latest pass 20261210T1529 · PREREG v1 · paper only, never bets.

**Latest pass:** 67,704 Kalshi legs (295 games) + 31,912 NFL book-line sides (5,413 games). Cells enumerated 547,160; tested (min-N) **114,521**; BH q≤0.10 passes **0** (BY 0); null-permutation BH passes [0, 0]; LEADs 0; **SURVIVORs 0**.
**Cumulative tests across 32 passes: 3,242,485** (never reset; re-runs on unchanged data count again, so this overstates distinct hypotheses). Total survivors ever: 0.

Coverage caveat: Kalshi NFL legs exist only from Nov 15, so this pass's K discovery set has no NFL; NFL K cells become testable as days roll forward. G (NFL book closing lines 2006–2026) is sportsbook context, not Kalshi-executable.

Splits — K days: discovery 2026-11-06, 2026-11-10, 2026-11-11, 2026-11-12, 2026-11-13, 2026-11-14, 2026-11-15, 2026-11-17, 2026-11-18, 2026-11-19; validation 2026-11-20, 2026-11-21, 2026-11-22, 2026-11-23, 2026-11-24; sealed holdout 2026-11-25, 2026-11-26, 2026-11-27, 2026-11-28, 2026-11-29. G seasons: {'disc': '2006-2016', 'val': '2017-2020', 'hold': '2021+'}.

## Survivors (all passes)

None. Nothing has passed BH + validation + holdout + bootstrap.

## Latest pass: closest calls (top 15 by discovery p; NOT edges unless status says SURVIVOR)

| fam | cell | disc N/games | disc ROI | p | BH q | val N / ROI | holdout N / ROI | val+hold ROI [95% CI] | status |
|---|---|---|---|---|---|---|---|---|---|
| K | price=85-90 & gap=-3..0 & injury=clean & home=home | 167/53 | +8.8% | 0.0000 | 1.00 | 103 / -6.2% | 124 / -0.4% | -3.0% [-7.8%, +1.8%] | TOP50_NOT_BH |
| K | league=nba & price=85-90 & gap=-3..0 & home=home | 176/52 | +7.7% | 0.0001 | 1.00 | 106 / -7.8% | 115 / -2.4% | -5.0% [-9.9%, -0.0%] | TOP50_NOT_BH |
| G | bet_side=away & price=50-53 & line=sp3 | 152/152 | +26.9% | 0.0002 | 1.00 | 58 / -5.8% | 110 / +4.2% | +0.8% [-13.2%, +15.7%] | TOP50_NOT_BH |
| G | market=spread & bet_side=away & price=50-53 & line=sp3 | 152/152 | +26.9% | 0.0002 | 1.00 | 58 / -5.8% | 110 / +4.2% | +0.8% [-14.1%, +15.0%] | TOP50_NOT_BH |
| G | bet_side=under & div=1 & surface=grass & week=w10-14 | 190/190 | +23.6% | 0.0004 | 1.00 | 61 / -1.6% | 73 / -8.1% | -5.1% [-21.0%, +10.8%] | TOP50_NOT_BH |
| K | price=65-75 & gap=0..3 & rung=soft0 & tts=4-6h | 115/52 | +14.7% | 0.0006 | 1.00 | 55 / +3.2% | 69 / -7.4% | -2.7% [-16.4%, +9.5%] | TOP50_NOT_BH |
| G | bet_side=away & line=sp3.5-6.5 & roof=outdoors & surface=grass | 456/456 | +14.5% | 0.0008 | 1.00 | 193 / +9.3% | 241 / -5.1% | +1.3% [-7.6%, +10.4%] | TOP50_NOT_BH |
| K | price=85-90 & model_p=75-85 & rest=1day & rest_adv=less | 102/20 | +8.8% | 0.0009 | 1.00 | 56 / -0.1% | 86 / -0.5% | -0.3% [-7.7%, +6.1%] | TOP50_NOT_BH |
| G | bet_side=away & line=sp3.5-6.5 & surface=grass & gtype=REG | 483/483 | +13.8% | 0.0009 | 1.00 | 209 / +8.3% | 259 / -1.2% | +3.0% [-5.4%, +11.3%] | TOP50_NOT_BH |
| K | family=player_points & side=yes & price=45-55 & rest_adv=less | 117/54 | +25.9% | 0.0011 | 1.00 | 53 / +3.1% | 69 / -5.8% | -1.9% [-22.3%, +18.7%] | TOP50_NOT_BH |
| G | bet_side=away & line=sp3.5-6.5 & div=1 & surface=grass | 177/177 | +22.3% | 0.0012 | 1.00 | 83 / +5.9% | 96 / +4.9% | +5.4% [-7.8%, +19.6%] | TOP50_NOT_BH |
| K | side=yes & price=65-75 & gap=0..3 | 118/67 | +14.9% | 0.0014 | 1.00 | 67 / -4.2% | 83 / -7.1% | -5.8% [-18.8%, +7.0%] | TOP50_NOT_BH |
| K | family=player_threes & side=yes & gap=-15..-8 & model_p=25-50 | 149/63 | +22.1% | 0.0014 | 1.00 | 80 / +10.3% | 81 / -16.4% | -3.6% [-18.3%, +11.4%] | TOP50_NOT_BH |
| G | bet_side=away & line=sp3.5-6.5 & div=1 & roof=outdoors | 224/224 | +19.4% | 0.0015 | 1.00 | 90 / +2.3% | 108 / +7.2% | +5.0% [-9.6%, +18.6%] | TOP50_NOT_BH |
| K | family=player_points & price=75-85 & rest_adv=more & tts=4-6h | 127/30 | +10.2% | 0.0015 | 1.00 | 60 / +2.7% | 78 / -4.2% | -1.2% [-10.8%, +7.2%] | TOP50_NOT_BH |

## Baseline simulations (descriptive, val+holdout days; leg P&L net of fee at frozen ask; parlays use actual joint outcomes, haircut U[0.91,0.96])

- **model>=.75 & ask>=.75 (v6-style pool)**: 5,037 legs, hit 83.6% vs avg ask 84.0% (model 83.5%); single-leg ROI -2.1% [-3.4%, -0.7%]
  - 2leg_cross: 3000 draws, hit 72.3%, ROI -5.9% [-9.0%, -2.9%]
  - 2leg_same: 3000 draws, hit 70.2%, ROI -8.9% [-11.9%, -5.6%]
  - 3leg_cross: 2700 draws, hit 59.8%, ROI -8.5% [-12.0%, -5.3%]
  - 3leg_same: 3000 draws, hit 59.6%, ROI -8.6% [-13.4%, -3.7%]
  - 4leg_cross: 2700 draws, hit 49.3%, ROI -10.4% [-15.0%, -5.9%]
  - 4leg_same: 3000 draws, hit 50.4%, ROI -8.9% [-15.2%, -3.1%]
- **softest rung per player-market & model>=.80**: 3,590 legs, hit 84.2% vs avg ask 84.8% (model 85.6%); single-leg ROI -2.1% [-3.9%, -0.4%]
  - 2leg_cross: 3000 draws, hit 68.8%, ROI -12.4% [-16.4%, -8.2%]
  - 2leg_same: 3000 draws, hit 70.8%, ROI -10.1% [-14.6%, -5.2%]
  - 3leg_cross: 2700 draws, hit 61.1%, ROI -8.7% [-13.7%, -4.2%]
  - 3leg_same: 3000 draws, hit 58.0%, ROI -13.6% [-21.4%, -5.0%]
  - 4leg_cross: 2700 draws, hit 52.8%, ROI -8.2% [-12.7%, -2.9%]
  - 4leg_same: 3000 draws, hit 49.0%, ROI -14.9% [-24.1%, -6.4%]
- **model>=.90 (raw)**: 588 legs, hit 86.7% vs avg ask 85.6% (model 91.8%); single-leg ROI -0.1% [-3.7%, +3.4%]
  - 2leg_cross: 3000 draws, hit 72.7%, ROI -10.2% [-17.8%, -0.4%]
  - 2leg_same: 3000 draws, hit 75.4%, ROI -7.1% [-14.5%, +0.2%]
  - 3leg_cross: 2700 draws, hit 66.0%, ROI -7.1% [-16.4%, +5.1%]
  - 3leg_same: 3000 draws, hit 67.3%, ROI -5.5% [-15.6%, +6.4%]
  - 4leg_cross: 2700 draws, hit 56.1%, ROI -9.4% [-24.3%, +6.5%]
  - 4leg_same: 3000 draws, hit 56.3%, ROI -9.4% [-27.5%, +10.5%]

## Test-count log (every pass)

| pass | tested | cum | BH | null BH | leads | survivors |
|---|---|---|---|---|---|---|
| 20261128T1202 | 111,673 | 1,134,572 | 0 | [0, 0] | 0 | 0 |
| 20261128T1620 | 111,673 | 1,246,245 | 0 | [0, 0] | 0 | 0 |
| 20261129T0956 | 111,673 | 1,357,918 | 0 | [0, 0] | 0 | 0 |
| 20261129T1111 | 104,614 | 1,462,532 | 0 | [0, 0] | 0 | 0 |
| 20261129T1605 | 104,614 | 1,567,146 | 0 | [0, 0] | 0 | 0 |
| 20261130T0950 | 104,614 | 1,671,760 | 0 | [0, 0] | 0 | 0 |
| 20261130T1031 | 104,614 | 1,776,374 | 0 | [0, 0] | 0 | 0 |
| 20261130T1610 | 104,614 | 1,880,988 | 0 | [0, 0] | 0 | 0 |
| 20261201T1011 | 104,614 | 1,985,602 | 0 | [0, 0] | 0 | 0 |
| 20261201T1854 | 111,673 | 2,097,275 | 0 | [0, 0] | 0 | 0 |
| 20261202T1038 | 114,521 | 2,211,796 | 0 | [0, 0] | 0 | 0 |
| 20261202T1615 | 114,521 | 2,326,317 | 0 | [0, 0] | 0 | 0 |
| 20261203T1111 | 114,521 | 2,440,838 | 0 | [0, 0] | 0 | 0 |
| 20261203T1640 | 114,521 | 2,555,359 | 0 | [0, 0] | 0 | 0 |
| 20261204T1043 | 114,521 | 2,669,880 | 0 | [0, 0] | 0 | 0 |
| 20261204T1813 | 114,521 | 2,784,401 | 0 | [0, 0] | 0 | 0 |
| 20261209T0018 | 114,521 | 2,898,922 | 0 | [0, 0] | 0 | 0 |
| 20261209T1040 | 114,521 | 3,013,443 | 0 | [0, 0] | 0 | 0 |
| 20261210T0023 | 114,521 | 3,127,964 | 0 | [0, 0] | 0 | 0 |
| 20261210T1529 | 114,521 | 3,242,485 | 0 | [0, 0] | 0 | 0 |

Files: PREREG.md · search.py · registry.parquet/csv · TEST_COUNTS.csv · passes/<id>/ · survivors/ · daemon.sh (logs/daemon.log).
