# Printed Model % vs actual hits on already-settled held-out sides (CURRENT 4)

Written by Model Researcher 2026-11-29 ~7:40 PM PT. Paper only. No production change. Shrink below is specified, not applied. R_prod, FITTED_MARKUP, live ranking, and the frozen holdout PREREG were not touched.

## What this is, and what it is not

Universe: unique ticker+side rows already in round_48 through round_103 `results*.json` that pass the frozen T0 filters (start after T0 = 2026-11-29 00:25:44 PT, model p and ask observed at or after T0 and before start, settlement after T0, binary result). Unique n=4174, 13 games, one date. 0 timing fails, 0 cross-round dups. Round 118 also counted 4174 already-scored ticker-side pairs.

Descriptive reliability of recorded model p. Grok Bot named the cuts (sport, market, pregame vs live, 80% example) before this was run. Not a new promotion test. Not a rewrite of the holdout PREREG. One Sunday. No date-cluster CI. About 1840 opposite-side pairs (3680 of 4174 rows have the other side in the set). Wilson treats sides as independent and is too narrow. Asks are recorded side prices, not fills. Paper candidates, not tickets.

Observation basis: 2738 paper candidate freeze; 1436 candidate freeze, forecast generated before T0. **Live-timed model p: n=0.** Pregame vs live is not scored. CBB n=0. CFB n=0.

`a` is the toward-0.5 multiplier that matches the bucket mean: p' = 0.5 + a*(p-0.5). Specified only. Not applied.

## Lead counterarguments

1. Pooled 80-90 is not the 80% hits ~68% pattern. Mean p 0.8447, hit 322/382 = 0.8429, 13 games, Wilson [0.8031, 0.8760], a=0.995. A blanket 80% shrink is not supported.
2. NFL 80-90 (n=57, 3 games, hit 41/57 = 0.7193 vs mean p 0.8430, Wilson [0.5917, 0.8192], ask 0.7840) is not uniform. Rush yards 8/15 = 0.5333 vs p 0.8497 drives most of it. Rec yards 19/23 = 0.8261 vs p 0.8420 does not. Receptions 12/16 = 0.7500 vs p 0.8353. Pass yards n=3. Production NFL props already use R_prod = ask.
3. NBA p>=0.95 hit 18/37 = 0.4865 vs mean p 0.9923 is not 37 independent forecasts. Of the 41 sides at p>=0.95, 30 are p=1.0 NO rungs: 15 Anunoby (11 hit, 4 missed) and 15 Morant (2 hit, 13 missed). The other 11 sides have p in [0.95, 1) and hit 9/11. Morant NO at p=1.0 going 2/15 is the cluster, not a 41-forecast 54% rate. Linear shrink is the wrong form.
4. Spreads and totals never printed p>=0.60. Their problem is around 0.50.
5. One date. Cannot certify. Cannot call CLOSER or BEATS-ASK.

## Specified shrink (paper, not applied)

- All 70-80, 80-90, 90-95, and NBA 80-90: a near 1. No shrink. Do not map an 80% print to 68%.
- NFL prop 80-90 pooled: a=0.639. A printed 0.80 becomes 0.692; 0.84 becomes 0.717; 0.90 becomes 0.756. Ask mean was 0.784, closer to the hit rate than the model was. Prefer keep-ask over this shrink. Cannot promote.
- NFL rush yards 80-90 only: a=0.095. A printed 0.85 becomes about 0.53. n=15, 3 games. Too small to adopt, and it would be a new slice if used alone.
- All 95+ a=0.075 (0.99 becomes about 0.54). NBA 95+ a=-0.027. Do not call these 90/90. R_prod already treats p>=0.95 as missing and uses the ask. On all 41 sides, ask 0.6071 vs hit 0.5366, still high vs hits.
- Spreads: model 0.4612 vs hit 0.2105 on the <50 side (n=76) and 0.5303 vs 0.7419 on the 50-60 side (n=62). Ask 0.2558 and 0.7145. No 80% shrink applies. Game-line calibration remains the gap.
- Totals: <50 n=53 p 0.4748 hit 0.5094 ask 0.3889; 50-60 n=44 p 0.5234 hit 0.3409 ask 0.5180.

## Pregame vs live

n=0 live-timed p in the holdout. Not scored. Fox 2+ reb on the live 45-leg receipt is a different, clock-ignoring in-game p and was not graded. See `live_clock_2026-11-29/PREREG.md`.

## p>=0.95 composition (41 sides)

p=1.0 NO rungs are 15 Anunoby (11 hit, 4 missed) and 15 Morant (2 hit, 13 missed). That is 30 of the 41 sides at p>=0.95. The other 11 sides are p in [0.95, 1) and hit 9/11. All 41 hit 22/41. Do not quote 14 and 13. Do not quote 3 of 15 Anunoby missed; the rows show 4 missed.

Anunoby p=1.0 NO misses, from result=0 and market_result=yes on the NO side:
- `KXNBAREB-26NOV29ATLNYK-NYKOANUNOBY8-2` ask 0.09
- `KXNBAREB-26NOV29ATLNYK-NYKOANUNOBY8-4` ask 0.34
- `KXNBAPTS-26NOV29ATLNYK-NYKOANUNOBY8-10` ask 0.24
- `KXNBAPRA-26NOV29ATLNYK-NYKOANUNOBY8-15` ask 0.21

Morant p=1.0 NO hits (2 of 15): `KXNBA3PT-26NOV29NOPPOR-PORJMORANT1-3` and `KXNBAREB-26NOV29NOPPOR-PORJMORANT1-4`. The other 13 Morant p=1.0 NOs missed.

## Confidence

High: arithmetic, T0 filters, n=4174, live n=0, pooled 80-90 is not 68%, p>=0.95 is not 90/90, nothing applied to production.
Moderate: NFL 80-90 overconfident this date; rush yards is the driver; 3 games; CI still wide.
Low: that a=0.639 or the rush-yards a holds next week.
Unknown: live Model % vs hits.

## Numbers from by_series.py (unique T0 rows)

unique=4174
series={'KXNHLPTS': 121, 'KXNBA3PT': 738, 'KXNBAAST': 513, 'KXNBAPRA': 560, 'KXNBAPTS': 667, 'KXNBAREB': 698, 'KXNFLPASSYDS': 32, 'KXNFLREC': 162, 'KXNFLSPREAD': 138, 'KXNFLTOTAL': 97, 'KXNFLRSHYDS': 158, 'KXNFLRECYDS': 290}
basis={'candidate freeze; forecast generated before T0': 1436, 'paper candidate freeze': 2738}
live=0
ALL n=4174 games=13
  lt50 n=2330 games=13 mean_p=0.2598 hit=592/2330=0.2541 wilson=[0.2368,0.2721] ask=0.2727 a=1.024
  50-60 n=493 games=13 mean_p=0.5455 hit=261/493=0.5294 wilson=[0.4853,0.5731] ask=0.5797 a=0.647
  60-70 n=470 games=13 mean_p=0.6506 hit=316/470=0.6723 wilson=[0.6287,0.7132] ask=0.6571 a=1.144
  70-80 n=416 games=13 mean_p=0.7514 hit=312/416=0.7500 wilson=[0.7062,0.7892] ask=0.7633 a=0.995
  80-90 n=382 games=13 mean_p=0.8447 hit=322/382=0.8429 wilson=[0.8031,0.8760] ask=0.8312 a=0.995
  90-95 n=42 games=12 mean_p=0.9136 hit=38/42=0.9048 wilson=[0.7793,0.9623] ask=0.8581 a=0.979
  95+ n=41 games=8 mean_p=0.9889 hit=22/41=0.5366 wilson=[0.3875,0.6794] ask=0.6071 a=0.075
NBA n=3176 games=8
  lt50 n=1763 games=8 mean_p=0.2498 hit=426/1763=0.2416 wilson=[0.2222,0.2622] ask=0.2707 a=1.033
  50-60 n=310 games=8 mean_p=0.5509 hit=164/310=0.5290 wilson=[0.4735,0.5839] ask=0.5709 a=0.571
  60-70 n=387 games=8 mean_p=0.6507 hit=268/387=0.6925 wilson=[0.6448,0.7364] ask=0.6619 a=1.277
  70-80 n=343 games=8 mean_p=0.7519 hit=259/343=0.7551 wilson=[0.7069,0.7976] ask=0.7694 a=1.013
  80-90 n=312 games=8 mean_p=0.8444 hit=269/312=0.8622 wilson=[0.8195,0.8960] ask=0.8408 a=1.052
  90-95 n=24 games=7 mean_p=0.9114 hit=22/24=0.9167 wilson=[0.7415,0.9768] ask=0.8746 a=1.013
  95+ n=37 games=7 mean_p=0.9923 hit=18/37=0.4865 wilson=[0.3345,0.6411] ask=0.5838 a=-0.027
NFL n=877 games=3
  lt50 n=497 games=3 mean_p=0.3014 hit=145/497=0.2918 wilson=[0.2535,0.3332] ask=0.2817 a=1.048
  50-60 n=167 games=3 mean_p=0.5342 hit=88/167=0.5269 wilson=[0.4515,0.6012] ask=0.5969 a=0.788
  60-70 n=75 games=3 mean_p=0.6491 hit=45/75=0.6000 wilson=[0.4869,0.7034] ask=0.6359 a=0.671
  70-80 n=64 games=3 mean_p=0.7478 hit=49/64=0.7656 wilson=[0.6487,0.8525] ask=0.7325 a=1.072
  80-90 n=57 games=3 mean_p=0.8430 hit=41/57=0.7193 wilson=[0.5917,0.8192] ask=0.7840 a=0.639
  90-95 n=13 games=3 mean_p=0.9150 hit=12/13=0.9231 wilson=[0.6669,0.9863] ask=0.8208 a=1.019
  95+ n=4 games=1 mean_p=0.9575 hit=4/4=1.0000 wilson=[0.5101,1.0000] ask=0.8225 a=1.093
NHL n=121 games=2
  lt50 n=70 games=2 mean_p=0.2156 hit=21/70=0.3000 wilson=[0.2054,0.4154] ask=0.2577 a=0.703
  50-60 n=16 games=2 mean_p=0.5575 hit=9/16=0.5625 wilson=[0.3318,0.7690] ask=0.5706 a=1.086
  60-70 n=8 games=2 mean_p=0.6602 hit=3/8=0.3750 wilson=[0.1368,0.6943] ask=0.6262 a=-0.780
  70-80 n=9 games=2 mean_p=0.7566 hit=4/9=0.4444 wilson=[0.1888,0.7334] ask=0.7511 a=-0.217
  80-90 n=13 games=2 mean_p=0.8584 hit=12/13=0.9231 wilson=[0.6669,0.9863] ask=0.8062 a=1.180
  90-95 n=5 games=2 mean_p=0.9209 hit=4/5=0.8000 wilson=[0.3755,0.9638] ask=0.8760 a=0.713
KXNBA3PT n=738 games=8
  lt50 n=422 games=8 mean_p=0.2240 hit=85/422=0.2014 wilson=[0.1659,0.2423] ask=0.2439 a=1.082
  50-60 n=64 games=8 mean_p=0.5548 hit=27/64=0.4219 wilson=[0.3087,0.5439] ask=0.5611 a=-1.424
  60-70 n=75 games=8 mean_p=0.6500 hit=58/75=0.7733 wilson=[0.6666,0.8534] ask=0.6575 a=1.822
  70-80 n=74 games=8 mean_p=0.7524 hit=57/74=0.7703 wilson=[0.6625,0.8513] ask=0.7653 a=1.071
  80-90 n=85 games=8 mean_p=0.8447 hit=77/85=0.9059 wilson=[0.8251,0.9515] ask=0.8444 a=1.178
  90-95 n=11 games=5 mean_p=0.9122 hit=10/11=0.9091 wilson=[0.6226,0.9838] ask=0.8764 a=0.993
  95+ n=7 games=2 mean_p=1.0000 hit=5/7=0.7143 wilson=[0.3589,0.9178] ask=0.6029 a=0.429
KXNBAAST n=513 games=8
  lt50 n=301 games=8 mean_p=0.2287 hit=60/301=0.1993 wilson=[0.1581,0.2481] ask=0.2436 a=1.108
  50-60 n=45 games=8 mean_p=0.5532 hit=26/45=0.5778 wilson=[0.4330,0.7103] ask=0.5771 a=1.461
  60-70 n=55 games=8 mean_p=0.6481 hit=38/55=0.6909 wilson=[0.5597,0.7972] ask=0.6553 a=1.289
  70-80 n=64 games=8 mean_p=0.7551 hit=52/64=0.8125 wilson=[0.7003,0.8894] ask=0.7883 a=1.225
  80-90 n=40 games=8 mean_p=0.8455 hit=36/40=0.9000 wilson=[0.7695,0.9604] ask=0.8330 a=1.158
  90-95 n=1 games=1 mean_p=0.9158 hit=1/1=1.0000 wilson=[0.2065,1.0000] ask=0.9000 a=1.202
  95+ n=7 games=4 mean_p=0.9877 hit=2/7=0.2857 wilson=[0.0822,0.6411] ask=0.5614 a=-0.439
KXNBAPRA n=560 games=8
  lt50 n=281 games=8 mean_p=0.3185 hit=113/281=0.4021 wilson=[0.3465,0.4604] ask=0.3730 a=0.539
  50-60 n=83 games=8 mean_p=0.5473 hit=40/83=0.4819 wilson=[0.3776,0.5878] ask=0.5673 a=-0.382
  60-70 n=83 games=8 mean_p=0.6524 hit=50/83=0.6024 wilson=[0.4948,0.7009] ask=0.6496 a=0.672
  70-80 n=64 games=8 mean_p=0.7500 hit=43/64=0.6719 wilson=[0.5500,0.7743] ask=0.7453 a=0.687
  80-90 n=39 games=8 mean_p=0.8458 hit=30/39=0.7692 wilson=[0.6166,0.8735] ask=0.7982 a=0.778
  90-95 n=3 games=2 mean_p=0.9062 hit=2/3=0.6667 wilson=[0.2077,0.9385] ask=0.8333 a=0.410
  95+ n=7 games=3 mean_p=0.9939 hit=2/7=0.2857 wilson=[0.0822,0.6411] ask=0.5557 a=-0.434
KXNBAPTS n=667 games=8
  lt50 n=365 games=8 mean_p=0.2580 hit=77/365=0.2110 wilson=[0.1722,0.2557] ask=0.2686 a=1.194
  50-60 n=59 games=8 mean_p=0.5477 hit=45/59=0.7627 wilson=[0.6402,0.8531] ask=0.5775 a=5.505
  60-70 n=92 games=8 mean_p=0.6522 hit=64/92=0.6957 wilson=[0.5954,0.7803] ask=0.6761 a=1.285
  70-80 n=67 games=8 mean_p=0.7425 hit=50/67=0.7463 wilson=[0.6307,0.8351] ask=0.7627 a=1.016
  80-90 n=72 games=8 mean_p=0.8464 hit=61/72=0.8472 wilson=[0.7468,0.9125] ask=0.8521 a=1.002
  90-95 n=4 games=2 mean_p=0.9222 hit=4/4=1.0000 wilson=[0.5101,1.0000] ask=0.8875 a=1.184
  95+ n=8 games=3 mean_p=0.9916 hit=4/8=0.5000 wilson=[0.2152,0.7848] ask=0.5887 a=0.000
KXNBAREB n=698 games=8
  lt50 n=394 games=8 mean_p=0.2370 hit=91/394=0.2310 wilson=[0.1921,0.2751] ask=0.2492 a=1.023
  50-60 n=59 games=8 mean_p=0.5529 hit=26/59=0.4407 wilson=[0.3215,0.5671] ask=0.5753 a=-1.121
  60-70 n=82 games=8 mean_p=0.6498 hit=58/82=0.7073 wilson=[0.6013,0.7947] ask=0.6667 a=1.384
  70-80 n=74 games=8 mean_p=0.7587 hit=57/74=0.7703 wilson=[0.6625,0.8513] ask=0.7842 a=1.045
  80-90 n=76 games=8 mean_p=0.8411 hit=65/76=0.8553 wilson=[0.7591,0.9172] ask=0.8522 a=1.042
  90-95 n=5 games=4 mean_p=0.9032 hit=5/5=1.0000 wilson=[0.5655,1.0000] ask=0.8800 a=1.240
  95+ n=8 games=4 mean_p=0.9891 hit=5/8=0.6250 wilson=[0.3057,0.8632] ask=0.6063 a=0.256
KXNFLPASSYDS n=32 games=2
  lt50 n=18 games=2 mean_p=0.1956 hit=4/18=0.2222 wilson=[0.0900,0.4522] ask=0.3006 a=0.912
  50-60 n=4 games=2 mean_p=0.5650 hit=2/4=0.5000 wilson=[0.1500,0.8500] ask=0.5600 a=0.000
  60-70 n=2 games=1 mean_p=0.6900 hit=2/2=1.0000 wilson=[0.3424,1.0000] ask=0.6950 a=2.632
  70-80 n=2 games=2 mean_p=0.7550 hit=1/2=0.5000 wilson=[0.0945,0.9055] ask=0.5100 a=0.000
  80-90 n=3 games=2 mean_p=0.8583 hit=2/3=0.6667 wilson=[0.2077,0.9385] ask=0.6433 a=0.465
  90-95 n=2 games=2 mean_p=0.9300 hit=2/2=1.0000 wilson=[0.3424,1.0000] ask=0.8250 a=1.163
  95+ n=1 games=1 mean_p=0.9650 hit=1/1=1.0000 wilson=[0.2065,1.0000] ask=0.8800 a=1.075
KXNFLREC n=162 games=3
  lt50 n=98 games=3 mean_p=0.2350 hit=26/98=0.2653 wilson=[0.1880,0.3604] ask=0.2449 a=0.886
  50-60 n=13 games=3 mean_p=0.5414 hit=4/13=0.3077 wilson=[0.1268,0.5763] ask=0.5185 a=-4.640
  60-70 n=23 games=3 mean_p=0.6456 hit=13/23=0.5652 wilson=[0.3681,0.7437] ask=0.6478 a=0.448
  70-80 n=12 games=3 mean_p=0.7430 hit=10/12=0.8333 wilson=[0.5520,0.9530] ask=0.7700 a=1.372
  80-90 n=16 games=3 mean_p=0.8353 hit=12/16=0.7500 wilson=[0.5050,0.8982] ask=0.8081 a=0.746
KXNFLRECYDS n=290 games=3
  lt50 n=163 games=3 mean_p=0.2576 hit=41/163=0.2515 wilson=[0.1912,0.3233] ask=0.2840 a=1.025
  50-60 n=30 games=3 mean_p=0.5440 hit=15/30=0.5000 wilson=[0.3315,0.6685] ask=0.5397 a=0.000
  60-70 n=32 games=3 mean_p=0.6472 hit=19/32=0.5938 wilson=[0.4226,0.7448] ask=0.6316 a=0.637
  70-80 n=33 games=3 mean_p=0.7465 hit=26/33=0.7879 wilson=[0.6225,0.8932] ask=0.7303 a=1.168
  80-90 n=23 games=3 mean_p=0.8420 hit=19/23=0.8261 wilson=[0.6286,0.9302] ask=0.7735 a=0.954
  90-95 n=6 games=2 mean_p=0.9100 hit=6/6=1.0000 wilson=[0.6097,1.0000] ask=0.7950 a=1.220
  95+ n=3 games=1 mean_p=0.9550 hit=3/3=1.0000 wilson=[0.4385,1.0000] ask=0.8033 a=1.099
KXNFLRSHYDS n=158 games=3
  lt50 n=89 games=3 mean_p=0.2361 hit=31/89=0.3483 wilson=[0.2575,0.4517] ask=0.2727 a=0.575
  50-60 n=14 games=3 mean_p=0.5493 hit=6/14=0.4286 wilson=[0.2138,0.6741] ask=0.5300 a=-1.449
  60-70 n=18 games=3 mean_p=0.6522 hit=11/18=0.6111 wilson=[0.3862,0.7970] ask=0.6217 a=0.730
  70-80 n=17 games=3 mean_p=0.7526 hit=12/17=0.7059 wilson=[0.4687,0.8672] ask=0.7365 a=0.815
  80-90 n=15 games=3 mean_p=0.8497 hit=8/15=0.5333 wilson=[0.3012,0.7519] ask=0.8027 a=0.095
  90-95 n=5 games=2 mean_p=0.9150 hit=4/5=0.8000 wilson=[0.3755,0.9638] ask=0.8500 a=0.723
KXNFLSPREAD n=138 games=3
  lt50 n=76 games=3 mean_p=0.4612 hit=16/76=0.2105 wilson=[0.1340,0.3150] ask=0.2558 a=7.462
  50-60 n=62 games=3 mean_p=0.5303 hit=46/62=0.7419 wilson=[0.6212,0.8345] ask=0.7145 a=7.998
KXNFLTOTAL n=97 games=3
  lt50 n=53 games=3 mean_p=0.4748 hit=27/53=0.5094 wilson=[0.3788,0.6388] ask=0.3889 a=-0.375
  50-60 n=44 games=3 mean_p=0.5234 hit=15/44=0.3409 wilson=[0.2188,0.4886] ask=0.5180 a=-6.797
KXNHLPTS n=121 games=2
  lt50 n=70 games=2 mean_p=0.2156 hit=21/70=0.3000 wilson=[0.2054,0.4154] ask=0.2577 a=0.703
  50-60 n=16 games=2 mean_p=0.5575 hit=9/16=0.5625 wilson=[0.3318,0.7690] ask=0.5706 a=1.086
  60-70 n=8 games=2 mean_p=0.6602 hit=3/8=0.3750 wilson=[0.1368,0.6943] ask=0.6262 a=-0.780
  70-80 n=9 games=2 mean_p=0.7566 hit=4/9=0.4444 wilson=[0.1888,0.7334] ask=0.7511 a=-0.217
  80-90 n=13 games=2 mean_p=0.8584 hit=12/13=0.9231 wilson=[0.6669,0.9863] ask=0.8062 a=1.180
  90-95 n=5 games=2 mean_p=0.9209 hit=4/5=0.8000 wilson=[0.3755,0.9638] ask=0.8760 a=0.713
NFL 80-90 by series
  KXNFLPASSYDS n=3 hits=2 mean_p=0.8583 ask=0.6433
  KXNFLREC n=16 hits=12 mean_p=0.8353 ask=0.8081
  KXNFLRECYDS n=23 hits=19 mean_p=0.8420 ask=0.7735
  KXNFLRSHYDS n=15 hits=8 mean_p=0.8497 ask=0.8027
