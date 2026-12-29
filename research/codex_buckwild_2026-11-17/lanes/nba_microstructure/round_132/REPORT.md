# Head coach: round 131 had a lead, but never faced the market

Round 131 found a small improvement for one points/assists joint outcome on previously searched historical seasons. Its best prompts required both signs, clustered uncertainty and real prices, but those safeguards did not produce an independent forecast, schedule-complete cohort or native combo offer. This round scores a different joint pair, threes and assists, rather than retuning that result. It still does not secure a priced cohort. The next drill is a separate future schedule-complete, pregame-committed forecast cohort and contemporaneous sized native offers, with compatible settlement; do not tune this exposed archive or promote a replay result.

## Verdict: NEEDS_FORWARD_DATA for economics and promotion

**Confidence:** moderate in the verified arithmetic conditional on the archive; low in generalization to a complete market; unknown for Kalshi profitability. The [preregistration](PREREG.md) and [coaching](COACH_PROMPTS.md) were committed as `032e37b23` before these target rows were opened or scored. The training and both replay seasons had already been researched, so chronological splitting is developmental, not independent out-of-sample confirmation. No model, forecast, strategy or ticket was promoted. The sealed 2026–27 season and named holdouts were not opened.

## Threes and assists together

Both competitors use the same discovery-fitted sportsbook-derived marginals. The baseline multiplies them; the challenger preserves them and applies one discovery-fitted 2×2 outcome odds ratio. Discovery contains **3,808 selected player pairs, 422 games and 141 dates**. Cell counts 00/01/10/11 are **1,061 / 951 / 901 / 895**, yielding odds ratio **1.10824**. This is an association, not evidence of a particular cause or maker mispricing.

The later replays contain **3,404 pairs / 431 games / 143 dates** in 2024–25 and **3,569 / 424 / 142** in 2025–26; pooled: **6,973 selected pairs / 855 games / 285 dates**. O and U mean over and under the respective threes/assists half-point lines. Positive gain means lower challenger log loss. Intervals are conditional 95% game-cluster bootstrap intervals; four outcomes are overlapping views of the same pairs.

| Threes / assists | Observed / product / dependent chance | Product → dependent log loss | Gain [95% game CI] | Replay A / B gain | BY q | Gate |
|---|---|---|---|---|---|---|
| OO | 23.161% / 22.435% / 23.033% | .533310 → .533121 | +.000188 [−.000139, +.000525] | +.000167 / +.000209 | 1.000 | NOT_GO |
| OU | 23.663% / 23.904% / 23.306% | .539690 → .539781 | −.000091 [−.000431, +.000238] | −.000324 / +.000132 | 1.000 | NOT_GO |
| UO | 24.337% / 26.002% / 25.404% | .546344 → .545929 | +.000415 [+.000137, +.000707] | +.000404 / +.000426 | .0942 | developmental lead |
| UU | 28.840% / 27.659% / 28.258% | .595052 → .594699 | +.000353 [+.000017, +.000689] | +.000122 / +.000573 | .4601 | NOT_GO |

Corresponding date-cluster gain intervals are [−.000151, +.000505], [−.000428, +.000241], [+.000131, +.000690], and [+.000039, +.000664]. Product → dependent Brier is .175099 → .175051, .177940 → .177948, .180983 → .180821, and .202699 → .202592. UO passed the local preregistered threshold narrowly, but its dependent forecast still exceeded the pooled observed rate by **1.067 percentage points**. Its positive gain may reflect correction of marginal miscalibration; it is not proof of a correctly specified dependence mechanism or calibration of a trade. UU's nominal interval is positive but its BY q fails the precommitted .10 threshold.

All **4/4** predictive tests ran; **0/4** native economic tests had qualifying evidence. BH and BY use all eight planned slots, assigning p=1 to the four unavailable economic tests; UO's BH q=.0347. This adjustment does not cover the much larger adaptive search. Bootstrap intervals condition on fitted models and do not fully address recurring players, teams, feed selection, source shocks or estimation uncertainty. Provider batch labels do not establish synchronized or executable prices.

Of 63,380 source rows, **27,755** were eligible market records; **10,781** paired. No row was removed by duplicate, ambiguous-group or post-join mismatch checks. The source selected played and graded players: scratches, voids, unlisted markets, independent player identity and source revisions are not resolved. Historical sportsbook-derived main lines are neither independently custodied forecasts nor native Kalshi asks and do not establish outcomes for soft alternate rungs. The [study](study.py), [results](results.json) and compressed [forecasts](predictions.csv.gz) reproduce the computation. An independent [verification](verification.json) passed **271** checks, rebuilding joins, labels and training fits, and checking scores, bootstrap, correction and joint roots; it did not authenticate provenance, quote timing, contract settlement or execution.

The prior top-level reports were mechanically read and hashed: **666 reports, 3,664,786 bytes**, inventory digest `982785b016d9fb0a4f1d645c69743b5eff806f2989d79497e00d09263abd5240`. This is an inventory, not a claim that every report received substantive expert review. Prior lane reports and targeted searches informed the distinct pair; novelty across all prior adaptive work is not guaranteed.

## Scoreboard and long-ticket readiness

| Sport / market | Independent model vs native ask log loss and calibration | Paper ROI at actual ask after fee / +1¢ |
|---|---|---|
| NBA same-player threes + assists | Unknown: no independently custodied joint forecast matched to an actual sized native combo offer and compatible settlement | Unknown / unknown |
| Other NBA markets and other sports | Not newly assessed | Not newly assessed |

New independently graded 75–<85% / 85–<95% model legs: **0 / 0**. Round-built ≥750x paper constructs / authenticated maker prices / demonstrated positive EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Whole-day counts, fill haircut and validated long-ticket joint versus actual payout are unknown. Gross break-even is **0.133333% at 750x** and **0.100000% at 1000x**, before fees; the gap to a validated actual-fill probability is unknown. The earlier selected Nov 13–15 mixed-sport reference remains n=473, model/ask log loss approximately .375/.313 and hit/model/ask 89.6%/79.8%/90.6%; it is historical context, not this study's result. No executable 99%-versus-50% gap was found.

**[OURS, OPEN]** Shared minutes may correlate a player's made threes and assists even when passing and shooting compete, but the sign can reverse and a maker may fully price any dependence. Falsify with a separate precommitted, schedule-complete future cohort, both signs, fixed forecasts, game/date clustering, full multiplicity, a prespecified equivalence margin, and authenticated native offer/size/settlement after fees and 1¢ stress. The lane boundary prevents updates to shared playbook and feature-universe files; five new blind spots are in the coaching prompts.
