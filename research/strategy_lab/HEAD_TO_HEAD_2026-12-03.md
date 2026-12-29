# Head-to-head: few cheap legs vs long chalk stacks (Strategy Lab Exp 153, written Dec 2 2026 ~11:05 PM PT)
Order: Blaine via Grok Bot, 10:51 PM PT. Paper only, offline. Full numbers: exp153_rungs_h2h_results.json, exp153_SUMMARY.txt.

## Bottom line
- **Neither shape is +EV at any target.** Cheap legs (~.55) lose less than chalk stacks (.85-.99) at every target: **2-4.5x more EV per $1**.
- **The calibrated floor removes the cheap shape.** At 75%+ there are 48 cheap legs in 17 nights; at 80%+, 14; at 85%+, 1. At the 70% floor it is buildable on only 18-59% of nights. Chalk stacks are feasible at every floor.
- **Which cuts help.** The 2-cent price-rise skip lifts chalk EV by 14-28%. It barely changes cheap legs (+1-3%). Pair-packing (two same-direction legs per player) helps more on paper, but the maker may charge for it. That charge is not measured.

## Inputs
- **Fill share (after one fee):** from 550 real fills (199 days). It is a piecewise curve by posted multiple, with no extrapolation: .825 at 56x posted, .790 at 137x, .684 at 444x, .456 at 1,081x, .314 at 1,819x, .217 at 2,631x.
  - The 1,000x rung is the thinnest. A log-linear fit gives .32, and Ideas Bot's receipts fit gives .38.
  - Real fills top out around 700-1,200x: only 13 of 550 fills reached 1,000x real.
- **Leg pools (Nov 6-27).** Holdout check for both pools: date_min 2026-11-06, date_max 2026-11-27.
  - Cheap pool: k_legs asks .50-.60, h .9688 [.949, .988]. 17 days, 247 games.
  - Chalk pool: k_legs asks .85-.90 plus Exp 43 sides at .90-.99, h .9824 [.977, .987]. 21 days, 311 games.
  - The .90-.99 legs carry no model p, so they are assumed to clear every floor.
- **EV per $1** = fill share × h^n. P(all-hit at ask) = 1/posted.

## No floor (both shapes buildable on 100% of nights)
| real target (posted) | cheap: legs, P(hit) at h .9841 | cheap EV [95% CI] | chalk: legs, P(hit) at h .9841 | chalk EV [95% CI] |
|---|---|---|---|---|
| 50x (56) | 7, 1.60% | **.661** [.566, .769] | 57, 0.72% | .300 [.223, .401] |
| 100x (137) | 9, 0.63% | **.594** [.483, .719] | 69, 0.24% | .232 [.164, .331] |
| 250x (444) | 11, 0.19% | **.483** [.381, .604] | 85, 0.058% | .151 [.098, .233] |
| 500x (1,081) | 12, 0.076% | **.311** [.239, .403] | 98, 0.019% | .080 [.048, .134] |
| 750x (1,819) | 13, 0.045% | **.208** [.155, .281] | 105, 0.010% | .049 [.028, .083] |
| 1,000x (2,631) | 14, 0.030% | **.139** [.100, .193] | 110, 0.0065% | .031 [.018, .054] |

The ask mix is about .55 (cheap) vs about .93 (chalk). Chalk needs 57-110 legs, and at 250x+ there are enough legs on 95% of nights.

## By calibrated floor
- **70%:** the cheap shape becomes the model-disagreement shape: NO legs priced ~.56 that the model puts at 70%+.
  - Only 162 legs (93 games, median 8 eligible players per night). h 1.058 [.929, 1.191].
  - EV: 1.30 [.45, 3.27] at 50x, 1.32 [.40, 3.70] at 100x, 1.28 [.30, 4.64] at 250x, .95 at 500x, .69 at 750x, .48 at 1,000x.
  - **Too thin to trust.** Every CI includes losses. Past model-vs-ask tests (Exps 142/145) found no model edge. It is buildable on 59% / 47% / 29% / 18% of nights at 50x / 100x / 250x / 500x+.
  - Chalk at 70%: .305 (50x) down to .031 (1,000x).
- **75%:** cheap is **infeasible** (48 legs in 17 nights). Chalk: .307 (50x), .234, .154, .082, .050, .032 (1,000x).
- **80%:** cheap is **infeasible** (14 legs). Chalk: .302 (50x), .231, .152, .081, .048, .031.
- **85%:** cheap is **infeasible** (1 leg). Chalk needs 61-120 legs: .291 (50x), .220, .140, .075, .045, .028 (1,000x).
- **Dec 2 pool.json view:** not recomputed here. Use Exp 145 with Ideas Bot's correction: without the floor, a 1,000x ticket keeps .677-.743 of its value. With the floor, the 17:16 pool is feasible at 250x (25 legs, .598) and 500x (31 legs, .535). It is infeasible only at 750x and above.

## Cost cuts (central values, no floor)
- **2-cent rise skip.** Skip chalk legs whose ask rose ≥2¢ in the prior 2-3 h: they return −5.05¢ vs −1.68¢ for flat legs, a gap of −3.37¢ [−5.26, −1.62] (Exp 147). Each half alone is too short: 10 and 11 days.
  - Chalk EV with the skip: 50x .341, 100x .271, 250x .183, 500x .100, 750x .062, 1,000x .039 (+14% to +28%).
  - Cheap EV with the skip: +1% to +3% (.669 at 50x, .143 at 1,000x).
- **Pair-packing.** Exp 153 lift per pair: cheap YES .55-.75 1.088 [1.063, 1.114]; chalk NO .80-.90 1.024 [1.015, 1.033].
  - Gross (assumes the maker doesn't charge for pairs): cheap .852 (50x), .833, .737, .517, .346, .251 (1,000x). Chalk .581 (50x), .517, .408, .254, .166, .112.
  - Net of the same-player charge seen in barred-day RFQ quotes (×.647, CI .43-1.42): cheap .551 (50x) to .163 (1,000x); chalk .376 to .073.
  - **Whether the maker charges for pairs is the open question.** Nothing in the data settles it.

## Where data is too thin
- The 1,000x fill share ranges from .22 to .38 depending on the fit.
- Floor-passing cheap legs: 162 or fewer.
- No model p for chalk legs at .90 and above.
- The skip-filter halves are 10 and 11 days.
- Same-player maker pricing comes from one barred day of quotes.
- No graded model-covered nights after Nov 29.
