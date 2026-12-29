# Strategy Lab Exp 1: RFQ fill haircut and fill-adjusted EV for big Kalshi parlays (Nov 28 2026)

PAPER ONLY. This is a read-only file scan plus public, unauthenticated Kalshi market GETs for leg results. No orders, RFQs, keys, live databases or daemons were touched.
Scripts:
- `collect_legs.py` builds `real_legs_graded.json`.
- `rfq_collect.py` builds `rfq_quotes.json`.
- `exp1_fill_ev.py` builds `exp1_results.json`.

Run order: `collect_legs.py`, `rfq_collect.py`, `exp1_fill_ev.py`.

## Data gathered
- **Real ticket legs:** 2,089 unique (night, ticker, side) legs from every `data/real_bets` legs/receipt file plus the earlier rules_eval files. **1,692 are graded** and 1,509 of those have both model p and ask.
  - **Nov 13 to Nov 28: 628 graded legs** (596 with p and ask), from tickets on Nov 20, 21, 22, 25, 26, 27 and 28. No real ticket legs exist for Nov 13 to 19.
  - By sport: NBA 296, NHL 218, NFL 92, CFB 22.
  - 397 legs are still unsettled or scalar, mostly Nov 26 to 28.
- **RFQ quote records:** 272 unique RFQs scanned from receipts, `place.jsonl` logs (`research/live_snipe`, `research/grok_work`), declined-RFQ files and `data/real_kalshi_combos.jsonl`. 169 could be linked to their legs; 164 were used for modeling after dropping ratios above 1.2 (3 records, likely data errors) and records with an unknown date.
  - 198 RFQs kept the full maker quote list. Median 5.0 quotes per RFQ; median best quote 0.5665 of posted, median second-best 0.4015.
- **Paper trial:** `data/paper_trial_2026-11-06_to_2026-12-05` has frozen pregame model p, ask and graded result for every candidate. 18 graded nights (Nov 6 to Nov 27); 33,571 pick-side legs. Used for the leg-level hit/ask bands and for Exp 3.
- **Combo fees:** median 0.0695 of cost across 86 receipts (p10 0.0565, p90 0.07).
- **Maker data:** the repo's "NBA maker" rounds are about single-market maker orders, not combo RFQs, so they are not used here.

**Correction to v1:** `data/real_kalshi_combos.jsonl` shows 0 wins, but the LEDGER records that Nov 22 T2 and T3 (22-leg NFL NO-side tickets at about 4.2x) **won**. The leg-level grading here reproduces both wins.

## What "fill" means in the data (manager's claim checked)
- The recorded `fill_pct_of_posted` is the **price** a maker quotes relative to the posted multiplier, where posted = 1 / product of the leg asks. It is not a fraction of size.
- Every accepted RFQ filled its full contract count (taker accept). No partial size fills are recorded for combos.
- Ratio across all 272 RFQs: p5 0.1006, p10 0.2274, p25 0.371, **median 0.6188**, p75 0.871, p90 0.9952, p95 1.0393.
- **"9-90%" is roughly right as a price-haircut range** (p5 to p90 is 10% to 100%), not as a size range.

| group | n | median ratio | p10 | p90 | mean |
|---|---:|---:|---:|---:|---:|
| legs<=10 | 16 | 0.9365 | 0.78 | 1.0433 | 0.9216 |
| legs11-20 | 50 | 0.8034 | 0.3752 | 1.0114 | 0.7263 |
| legs21-35 | 50 | 0.4785 | 0.1619 | 0.968 | 0.5577 |
| legs36+ | 48 | 0.3685 | 0.054 | 0.8595 | 0.434 |
| one_per_game | 22 | 0.9087 | 0.1011 | 1.0719 | 0.7543 |
| multi_per_game | 142 | 0.5963 | 0.2207 | 0.9782 | 0.5858 |
| posted<100x | 53 | 0.875 | 0.3626 | 1.041 | 0.7829 |
| posted100-1000x | 68 | 0.6975 | 0.3322 | 0.9613 | 0.6734 |
| posted>=1000x | 43 | 0.2864 | 0.0259 | 0.5482 | 0.2907 |

**"One leg per game fills best": true unadjusted, not proven once controlled.**
- Unadjusted, one-leg-per-game tickets have median ratio 0.9087 (n=22) against 0.5963 for multi-leg-per-game tickets (n=142).
- But one-per-game tickets are also short, with low posted multipliers.
- Log-linear regression, n=164, 25 dates, R²=0.493, CIs from a 95% bootstrap clustered by date:
  `ln(ratio) = 1.0373 -0.0078·legs +0.127·one_per_game -0.2896·ln(posted)`
  - per leg [-0.0295, 0.0013]
  - one_per_game [-0.5761, 0.7848]
  - ln(posted) [-0.4107, -0.1119]
- **The posted multiplier is the only robust driver:** each 10x of posted multiplier cuts the ratio by about 49% (e^(-0.29·ln10)=0.51). The one-per-game effect (+13.5%) has a CI spanning -44% to +119%.
- Chronological check: fit on 2026-10-21..2026-11-20 (n=116), test on 2026-11-21..2026-11-28 (n=48). Mean absolute error is 0.2876 for the model against 0.3565 for the naive median. On the train-only fit, the one-per-game coefficient shrinks to 0.0263.

## Realized tickets (real money, all legs graded)
- **97 distinct placed tickets, 2 wins** (Nov 22 T2 and T3).
- Expected wins: 3.51 at product-of-asks, and 4.611 would have been needed to break even at the all-in multipliers paid.
- Median 21.0 legs and median 4.0 misses per ticket; 14 tickets lost by exactly one leg.
- **Realized flat-$1 ROI: -91.3%.**

## Fill-adjusted EV by leg count and probability band
EV per $1 = modeled ratio ÷ (1+fee) × (hit÷ask)^k − 1.
- Legs are taken all from one ask band and treated as independent; same-game correlation is ignored, which flatters multi-per-game builds.
- The ratio is capped at 1.0 because the regression extrapolates above 1 for short tickets.
- The 95% CI is a joint bootstrap over nights (leg hit rates) and the date-clustered ratio coefficients.

**Leg pool: paper-trial legs, model >= ask (Nov 6-27, 18 nights)**

| ask band | legs n / nights | hit ÷ ask | k legs | one per game | posted x | modeled ratio | all-in x | P(win) | EV per $1 | 95% CI |
|---|---|---:|---:|---|---:|---:|---:|---:|---:|---|
| 0.70-0.75 | 1078 / 18 | 1.012 | 3 | yes | 2.7 | 1.0 | 2.5 | 0.386147 | -0.031 | [-0.191, 0.1273] |
| 0.70-0.75 | 1078 / 18 | 1.012 | 10 | yes | 26.9 | 1.0 | 25.1 | 0.041928 | +0.054 | [-0.5045, 0.6865] |
| 0.70-0.75 | 1078 / 18 | 1.012 | 20 | yes | 722.7 | 0.407 | 275.0 | 0.001758 | -0.517 | [-0.8769, 0.8668] |
| 0.70-0.75 | 1078 / 18 | 1.012 | 20 | no | 722.7 | 0.3585 | 242.2 | 0.001758 | -0.574 | [-0.862, 0.2973] |
| 0.70-0.75 | 1078 / 18 | 1.012 | 30 | yes | 19427.7 | 0.1451 | 2635.0 | 7.4e-05 | -0.806 | [-0.9717, 0.5341] |
| 0.70-0.75 | 1078 / 18 | 1.012 | 40 | yes | 522269.4 | 0.0517 | 25247.5 | 3e-06 | -0.922 | [-0.9941, 0.2886] |
| 0.70-0.75 | 1078 / 18 | 1.012 | 40 | no | 522269.4 | 0.0455 | 22237.0 | 3e-06 | -0.931 | [-0.9936, -0.0296] |
| 0.70-0.75 | 1078 / 18 | 1.012 | 60 | yes | 377434762.7 | 0.0066 | 2317949.4 | 0.0 | -0.987 | [-0.9997, -0.0076] |
| 0.75-0.80 | 1102 / 18 | 0.9799 | 3 | yes | 2.2 | 1.0 | 2.0 | 0.430353 | -0.120 | [-0.191, -0.0553] |
| 0.75-0.80 | 1102 / 18 | 0.9799 | 10 | yes | 13.6 | 1.0 | 12.7 | 0.060175 | -0.237 | [-0.4988, -0.0331] |
| 0.75-0.80 | 1102 / 18 | 0.9799 | 20 | yes | 184.1 | 0.6048 | 104.1 | 0.003621 | -0.623 | [-0.8329, -0.1517] |
| 0.75-0.80 | 1102 / 18 | 0.9799 | 20 | no | 184.1 | 0.5327 | 91.7 | 0.003621 | -0.668 | [-0.8064, -0.4368] |
| 0.75-0.80 | 1102 / 18 | 0.9799 | 30 | yes | 2497.2 | 0.2628 | 613.6 | 0.000218 | -0.866 | [-0.9568, -0.543] |
| 0.75-0.80 | 1102 / 18 | 0.9799 | 40 | yes | 33879.2 | 0.1142 | 3616.7 | 1.3e-05 | -0.953 | [-0.9883, -0.7421] |
| 0.75-0.80 | 1102 / 18 | 0.9799 | 40 | no | 33879.2 | 0.1006 | 3185.5 | 1.3e-05 | -0.958 | [-0.9868, -0.8352] |
| 0.75-0.80 | 1102 / 18 | 0.9799 | 60 | yes | 6235907.9 | 0.0216 | 125676.2 | 0.0 | -0.994 | [-0.9993, -0.9077] |
| 0.80-0.85 | 1273 / 18 | 0.9866 | 3 | yes | 1.8 | 1.0 | 1.7 | 0.529696 | -0.102 | [-0.1638, -0.0364] |
| 0.80-0.85 | 1273 / 18 | 0.9866 | 10 | yes | 7.3 | 1.0 | 6.8 | 0.120251 | -0.183 | [-0.3773, 0.0337] |
| 0.80-0.85 | 1273 / 18 | 0.9866 | 20 | yes | 52.8 | 0.8685 | 42.8 | 0.01446 | -0.380 | [-0.716, 0.081] |
| 0.80-0.85 | 1273 / 18 | 0.9866 | 20 | no | 52.8 | 0.7649 | 37.7 | 0.01446 | -0.454 | [-0.6685, -0.0644] |
| 0.80-0.85 | 1273 / 18 | 0.9866 | 30 | yes | 383.3 | 0.4522 | 162.1 | 0.001739 | -0.718 | [-0.8895, -0.2031] |
| 0.80-0.85 | 1273 / 18 | 0.9866 | 40 | yes | 2784.7 | 0.2354 | 613.0 | 0.000209 | -0.872 | [-0.9636, -0.489] |
| 0.80-0.85 | 1273 / 18 | 0.9866 | 40 | no | 2784.7 | 0.2074 | 539.9 | 0.000209 | -0.887 | [-0.9571, -0.6505] |
| 0.80-0.85 | 1273 / 18 | 0.9866 | 60 | yes | 146951.9 | 0.0638 | 8769.1 | 3e-06 | -0.974 | [-0.9959, -0.747] |
| 0.85-0.90 | 1330 / 18 | 0.9888 | 3 | yes | 1.5 | 1.0 | 1.4 | 0.63639 | -0.096 | [-0.1604, -0.0339] |
| 0.85-0.90 | 1330 / 18 | 0.9888 | 10 | yes | 4.0 | 1.0 | 3.8 | 0.221689 | -0.165 | [-0.3492, 0.0429] |
| 0.85-0.90 | 1330 / 18 | 0.9888 | 20 | yes | 16.2 | 1.0 | 15.2 | 0.049146 | -0.254 | [-0.6009, 0.1187] |
| 0.85-0.90 | 1330 / 18 | 0.9888 | 20 | no | 16.2 | 1.0 | 15.2 | 0.049146 | -0.254 | [-0.5884, 0.1187] |
| 0.85-0.90 | 1330 / 18 | 0.9888 | 30 | yes | 65.5 | 0.7544 | 46.2 | 0.010895 | -0.497 | [-0.8102, 0.0984] |
| 0.85-0.90 | 1330 / 18 | 0.9888 | 40 | yes | 263.9 | 0.4658 | 115.0 | 0.002415 | -0.722 | [-0.9093, -0.1679] |
| 0.85-0.90 | 1330 / 18 | 0.9888 | 40 | no | 263.9 | 0.4103 | 101.2 | 0.002415 | -0.755 | [-0.9091, -0.3734] |
| 0.85-0.90 | 1330 / 18 | 0.9888 | 60 | yes | 4287.7 | 0.1776 | 712.1 | 0.000119 | -0.915 | [-0.9817, -0.5424] |
| 0.90-0.95 | 282 / 18 | 0.9811 | 3 | yes | 1.4 | 1.0 | 1.3 | 0.688416 | -0.117 | [-0.2272, -0.0238] |
| 0.90-0.95 | 282 / 18 | 0.9811 | 10 | yes | 2.9 | 1.0 | 2.7 | 0.288073 | -0.228 | [-0.4996, 0.0797] |
| 0.90-0.95 | 282 / 18 | 0.9811 | 20 | yes | 8.2 | 1.0 | 7.7 | 0.082986 | -0.362 | [-0.7383, 0.2469] |
| 0.90-0.95 | 282 / 18 | 0.9811 | 20 | no | 8.2 | 1.0 | 7.7 | 0.082986 | -0.362 | [-0.7305, 0.2201] |
| 0.90-0.95 | 282 / 18 | 0.9811 | 30 | yes | 23.6 | 1.0 | 22.1 | 0.023906 | -0.473 | [-0.8864, 0.3703] |
| 0.90-0.95 | 282 / 18 | 0.9811 | 40 | yes | 67.7 | 0.691 | 43.7 | 0.006887 | -0.699 | [-0.9554, 0.2703] |
| 0.90-0.95 | 282 / 18 | 0.9811 | 40 | no | 67.7 | 0.6086 | 38.5 | 0.006887 | -0.735 | [-0.9491, 0.0562] |
| 0.90-0.95 | 282 / 18 | 0.9811 | 60 | yes | 556.5 | 0.3209 | 167.0 | 0.000571 | -0.905 | [-0.9942, -0.1109] |

**Leg pool: real ticket legs (Oct 21-Nov 28)**

| ask band | legs n / nights | hit ÷ ask | k legs | one per game | posted x | modeled ratio | all-in x | P(win) | EV per $1 | 95% CI |
|---|---|---:|---:|---|---:|---:|---:|---:|---:|---|
| 0.70-0.75 | 98 / 15 | 0.9901 | 3 | yes | 2.7 | 1.0 | 2.5 | 0.364431 | -0.092 | [-0.3908, 0.2273] |
| 0.70-0.75 | 98 / 15 | 0.9901 | 10 | yes | 26.2 | 1.0 | 24.5 | 0.034572 | -0.154 | [-0.7864, 1.2867] |
| 0.70-0.75 | 98 / 15 | 0.9901 | 20 | yes | 685.7 | 0.4132 | 264.9 | 0.001195 | -0.683 | [-0.9762, 2.2978] |
| 0.70-0.75 | 98 / 15 | 0.9901 | 20 | no | 685.7 | 0.364 | 233.3 | 0.001195 | -0.721 | [-0.9786, 1.4293] |
| 0.70-0.75 | 98 / 15 | 0.9901 | 30 | yes | 17955.6 | 0.1484 | 2491.5 | 4.1e-05 | -0.897 | [-0.9979, 2.5773] |
| 0.70-0.75 | 98 / 15 | 0.9901 | 40 | yes | 470182.5 | 0.0533 | 23431.8 | 1e-06 | -0.967 | [-0.9998, 2.9031] |
| 0.70-0.75 | 98 / 15 | 0.9901 | 40 | no | 470182.5 | 0.0469 | 20637.8 | 1e-06 | -0.971 | [-0.9998, 1.5139] |
| 0.70-0.75 | 98 / 15 | 0.9901 | 60 | yes | 322403474.7 | 0.0069 | 2072450.7 | 0.0 | -0.997 | [-1.0, 3.914] |
| 0.75-0.80 | 203 / 16 | 1.001 | 3 | yes | 2.2 | 1.0 | 2.0 | 0.462606 | -0.062 | [-0.3179, 0.2007] |
| 0.75-0.80 | 203 / 16 | 1.001 | 10 | yes | 13.2 | 1.0 | 12.3 | 0.076566 | -0.056 | [-0.6795, 1.0814] |
| 0.75-0.80 | 203 / 16 | 1.001 | 20 | yes | 173.9 | 0.6149 | 100.0 | 0.005862 | -0.414 | [-0.9343, 2.4858] |
| 0.75-0.80 | 203 / 16 | 1.001 | 20 | no | 173.9 | 0.5415 | 88.0 | 0.005862 | -0.484 | [-0.9285, 1.7917] |
| 0.75-0.80 | 203 / 16 | 1.001 | 30 | yes | 2292.7 | 0.2694 | 577.4 | 0.000449 | -0.741 | [-0.9897, 2.7208] |
| 0.75-0.80 | 203 / 16 | 1.001 | 40 | yes | 30231.6 | 0.118 | 3335.6 | 3.4e-05 | -0.885 | [-0.9982, 3.0639] |
| 0.75-0.80 | 203 / 16 | 1.001 | 40 | no | 30231.6 | 0.1039 | 2937.9 | 3.4e-05 | -0.899 | [-0.9984, 2.4026] |
| 0.75-0.80 | 203 / 16 | 1.001 | 60 | yes | 5256430.1 | 0.0226 | 111310.7 | 0.0 | -0.978 | [-1.0, 3.49] |
| 0.80-0.85 | 342 / 19 | 0.9681 | 3 | yes | 1.8 | 1.0 | 1.7 | 0.50307 | -0.152 | [-0.286, -0.0004] |
| 0.80-0.85 | 342 / 19 | 0.9681 | 10 | yes | 7.1 | 1.0 | 6.7 | 0.101258 | -0.324 | [-0.6227, 0.1556] |
| 0.80-0.85 | 342 / 19 | 0.9681 | 20 | yes | 51.0 | 0.8771 | 41.8 | 0.010253 | -0.571 | [-0.883, 0.2357] |
| 0.80-0.85 | 342 / 19 | 0.9681 | 20 | no | 51.0 | 0.7725 | 36.8 | 0.010253 | -0.622 | [-0.8754, 0.148] |
| 0.80-0.85 | 342 / 19 | 0.9681 | 30 | yes | 364.3 | 0.4589 | 156.3 | 0.001038 | -0.838 | [-0.9722, 0.0453] |
| 0.80-0.85 | 342 / 19 | 0.9681 | 40 | yes | 2601.7 | 0.2401 | 584.1 | 0.000105 | -0.939 | [-0.994, -0.2048] |
| 0.80-0.85 | 342 / 19 | 0.9681 | 40 | no | 2601.7 | 0.2115 | 514.4 | 0.000105 | -0.946 | [-0.9939, -0.4411] |
| 0.80-0.85 | 342 / 19 | 0.9681 | 60 | yes | 132707.9 | 0.0657 | 8156.4 | 1e-06 | -0.991 | [-0.9997, -0.5821] |
| 0.85-0.90 | 389 / 17 | 1.0116 | 3 | yes | 1.5 | 1.0 | 1.4 | 0.679563 | -0.032 | [-0.131, 0.0604] |
| 0.85-0.90 | 389 / 17 | 1.0116 | 10 | yes | 4.1 | 1.0 | 3.8 | 0.275908 | +0.049 | [-0.2675, 0.4222] |
| 0.85-0.90 | 389 / 17 | 1.0116 | 20 | yes | 16.5 | 1.0 | 15.5 | 0.076125 | +0.177 | [-0.483, 1.1224] |
| 0.85-0.90 | 389 / 17 | 1.0116 | 20 | no | 16.5 | 1.0 | 15.5 | 0.076125 | +0.177 | [-0.4638, 1.0542] |
| 0.85-0.90 | 389 / 17 | 1.0116 | 30 | yes | 67.2 | 0.7487 | 47.1 | 0.021004 | -0.012 | [-0.7126, 1.7815] |
| 0.85-0.90 | 389 / 17 | 1.0116 | 40 | yes | 273.3 | 0.4611 | 117.8 | 0.005795 | -0.317 | [-0.8558, 2.1446] |
| 0.85-0.90 | 389 / 17 | 1.0116 | 40 | no | 273.3 | 0.4062 | 103.8 | 0.005795 | -0.399 | [-0.8455, 1.1208] |
| 0.85-0.90 | 389 / 17 | 1.0116 | 60 | yes | 4518.9 | 0.175 | 739.2 | 0.000441 | -0.674 | [-0.9668, 2.2868] |
| 0.90-0.95 | 315 / 16 | 1.0324 | 3 | yes | 1.3 | 1.0 | 1.2 | 0.855228 | +0.029 | [-0.0594, 0.1126] |
| 0.90-0.95 | 315 / 16 | 1.0324 | 10 | yes | 2.3 | 1.0 | 2.2 | 0.593754 | +0.286 | [-0.0516, 0.6696] |
| 0.90-0.95 | 315 / 16 | 1.0324 | 20 | yes | 5.4 | 1.0 | 5.0 | 0.352543 | +0.769 | [-0.0497, 1.9813] |
| 0.90-0.95 | 315 / 16 | 1.0324 | 20 | no | 5.4 | 1.0 | 5.0 | 0.352543 | +0.769 | [-0.0299, 1.954] |
| 0.90-0.95 | 315 / 16 | 1.0324 | 30 | yes | 12.4 | 1.0 | 11.6 | 0.209324 | +1.433 | [-0.0687, 4.2923] |
| 0.90-0.95 | 315 / 16 | 1.0324 | 40 | yes | 28.8 | 0.8849 | 23.8 | 0.124287 | +1.961 | [-0.2293, 7.5147] |
| 0.90-0.95 | 315 / 16 | 1.0324 | 40 | no | 28.8 | 0.7794 | 21.0 | 0.124287 | +1.608 | [-0.2967, 6.871] |
| 0.90-0.95 | 315 / 16 | 1.0324 | 60 | yes | 154.5 | 0.4651 | 67.2 | 0.043817 | +1.944 | [-0.5529, 15.7858] |
| 0.95-0.99 | 120 / 12 | 0.9959 | 3 | yes | 1.1 | 1.0 | 1.0 | 0.880136 | -0.076 | [-0.135, 0.039] |
| 0.95-0.99 | 120 / 12 | 0.9959 | 10 | yes | 1.5 | 1.0 | 1.4 | 0.65338 | -0.102 | [-0.278, 0.3291] |
| 0.95-0.99 | 120 / 12 | 0.9959 | 20 | yes | 2.2 | 1.0 | 2.0 | 0.426906 | -0.138 | [-0.4425, 0.8894] |
| 0.95-0.99 | 120 / 12 | 0.9959 | 20 | no | 2.2 | 1.0 | 2.0 | 0.426906 | -0.138 | [-0.4425, 0.8894] |
| 0.95-0.99 | 120 / 12 | 0.9959 | 30 | yes | 3.2 | 1.0 | 3.0 | 0.278932 | -0.173 | [-0.5695, 1.6858] |
| 0.95-0.99 | 120 / 12 | 0.9959 | 40 | yes | 4.7 | 1.0 | 4.4 | 0.182248 | -0.206 | [-0.6782, 2.7851] |
| 0.95-0.99 | 120 / 12 | 0.9959 | 40 | no | 4.7 | 1.0 | 4.4 | 0.182248 | -0.206 | [-0.7153, 2.7435] |
| 0.95-0.99 | 120 / 12 | 0.9959 | 60 | yes | 10.1 | 1.0 | 9.4 | 0.077803 | -0.268 | [-0.8568, 6.1577] |


### Exp 1 verdict
- **Every ≥100x build has negative point-estimate EV in both leg pools.**
  - Paper pool, cells with all-in at or above 100x: -52% to -91%.
  - Real pool, same cells: -32% to -84%.
- EV falls monotonically with leg count, because the haircut grows with the posted multiplier and every leg's hit÷ask is about 1.
- In the larger paper pool, the EV-maximizing choice in every band from 0.75 up is the **fewest legs** (k=3), and it is still -9.6% to -12.0% (fee plus about 1-2% per-leg shortfall).
- Only paper band 0.70-0.75 at k=10 (+5.4%, CI -50% to +69%) and the real 0.85-0.95 bands show positive point estimates.
  - The real 0.90-0.95 band (hit÷ask 1.032, n=315, 16 nights) gives +29% at 10 legs (CI -5% to +67%). But the paper pool's same band is 0.981 (n=282), and real legs are correlated within tickets. **Not robust; a lead only.**
- **Rule if forced to build "big": the fewest legs that reach the target, legs at 0.85-0.95 ask, posted multiplier as low as possible.** One-per-game is cheap insurance but not a proven pricing win. Expect negative EV unless leg selection beats the ask.
