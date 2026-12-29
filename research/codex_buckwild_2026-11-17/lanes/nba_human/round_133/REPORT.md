# Head coach: stop congratulating a model for precision its inputs cannot support

Round 132 tested six rotation interactions and none passed its fixed correction. It did answer its registered question, but the team still has no complete player-clock history or independently priced test. This round drills the input before adding another interaction. The drill found that the possible clock uncertainty itself changes sharply with game context; it did **not** show that actual model predictions or trading returns are wrong by that amount. Next, get complete exact-second player boxes and reconcile the whole schedule, then run a fresh predictive and prospective price test.

**Verdict: NOT_GO for model promotion; NEEDS_FORWARD_DATA for executable economics.** Confidence is high in the conditional arithmetic and sampled calculations, moderate in the descriptive historical contrast on these files, and unknown in any market edge. The [preregistration](PREREG.md) was committed as `350f3a9ff` before the tests. Neither the current-season holdout nor named sealed sets were read.

## What the clock drill actually found

For each team, we bounded the prior-game share of minutes held by its five most-used listed players, assuming each whole minute was truncated and its missing seconds were between 0 and 59. These are **conservative, conditional worst-case widths**. They are not estimates of actual error; they omit unlisted appearances, and one previously checked official box did omit a 56-second appearance. Thus these bounds do not cover the true complete roster. They also allow implausible combinations of seconds and do not enforce the fixed team-clock total. Their differences can arise mechanically from the listed-player count and do not establish a causal fatigue or coaching effect.

Validation uses 1,222 accepted games in the already-exposed 2023–24 season (eight games excluded), with 1,220 accepted 2022–23 discovery games. Widths and differences below are **percentage points of team-minute share**, not return, hit rate or prediction error. Game-cluster bootstrap intervals are 95%; date-cluster intervals in [results.json](results.json) are similar.

| Contrast | Validation team-games in groups | Mean bound widths | Difference [95% game CI] | BY q / gate |
|---|---:|---:|---:|---|
| 20+ point blowout vs 0–5 point game | 470 / 564 | 2.590 / 1.916 | +0.674 [+0.637, +0.709] | .000735 / local descriptive pass |
| Played on each of previous two calendar dates vs last recorded game 3+ days earlier | 0 / 472 | unavailable | unavailable | 1 / insufficient |
| Fifth and sixth minutes tied vs gap 3+ minutes | 282 / 1,297 | 2.267 / 2.127 | +0.140 [+0.082, +0.198] | .000735 / local descriptive pass |

The two eligible differences point the same way in the older discovery season: +0.560 and +0.176 percentage points. In November 2023, the corresponding descriptive differences were +0.643 and +0.049; those are not additional registered tests. A post-hoc check shows the blowout group lists 12.28 players per team-game versus 9.62 in close games, and the tie group 11.01 versus 10.39. The count directly enters the bound formula, so the contrast is not evidence that actual seconds are more inaccurate in blowouts. The incomplete appearance feed means even the listed counts are not validated roster counts.

Two of three measurement comparisons ran; the three-days-in-three group had no examples, so its comparison and CI are unavailable. The protocol mistakenly chose an effectively absent NBA schedule pattern rather than a usable back-to-back or 3-in-4 condition. That is a design failure, not a null result. The fixed correction includes six slots: two executed measurement tests, one unavailable measurement test and three unavailable economic tests, with p=1 for each unavailable slot. BY and BH control only this local family, not the long adaptive history. Game/date clustering does not cover all team dependence; no causation or independent predictive validation follows.

The first code run operationalized the fatigue group as one prior day rather than the two prior dates stated in the protocol. It was corrected and rerun before its output was inspected; the reported results follow the preregistered definition. [Study code](study.py) records the corrected rule. Independent checks recomputed both reported differences and tested the bounds on 5,000 random feasible clock vectors; they do not verify real seconds, missing appearances, or the confidence intervals ([verification](verification.json)).

## Market and parlay readiness

No feature-matched, independently custodied forecast with a sized native ask and final settlement was evaluated: **NBA points and NBA game-line model-versus-ask log loss, Brier, calibration and paper ROI are unknown, n=0**. Fee-adjusted ROI using `0.07 × ask × (1−ask)` and the +1¢ stress are also unknown. Other sports were not studied. Newly graded independent legs in the 75–<85% and 85–<95% forecast bands: 0 / 0. The historical measurement drill is not the requested priced economic test.

This round built **0** paper 750x+ tickets and observed 0 fills and 0 hits; day-wide totals, defensible model joint probabilities, actual maker fill haircut and expected value are unknown. Gross break-even chances are 0.133333% at 750x and 0.100000% at 1000x before fees. The model-to-break-even gap cannot be calculated. No executable 99%-versus-50% gap was found; no model was promoted.

## Next drill

Obtain complete independent historical boxes with exact seconds and all appearances, reconcile schedule and player IDs, then preregister a corrected **2-in-2 or 3-in-4** rest definition and compare actual clock reconstruction error and downstream rotation forecast changes in both directions. Check a complete schedule before committing to group feasibility. Freeze forecasts before future games, match native asks and displayed size, and evaluate final settlement after fees and +1¢. Do not treat the conditional bound as a model feature or a paper edge.
