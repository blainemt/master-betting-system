# Head coach: we still haven't scored the games

Round 142 found a serious grading hazard: its mock showed a grader could decode partial outcomes before confirming that every selected contract was terminal. That protects the study, but it does not establish a price edge. This round drills the cost of crossing both sides of a real CBB book while keeping the already-frozen outcomes sealed. Next drill: complete the independent identity, official-rule and outcome-blind all-terminal checks after the embargo, then score the existing cohorts rather than opening another.

**Verdict: NEEDS_FORWARD_DATA; no model promotion.** The quote arithmetic is reproducible, but no settled economic hypothesis was scored and no fill was observed. Confidence is high in the calculations conditional on the saved quotes; unknown for actual execution, contract rules and prospective profit. [Coach prompts](COACH_PROMPTS.md) and [the analysis plan](PREREG.md) were committed as `49c6aa983` before this calculation. This is a descriptive cost bound, not the original C1.8 test or evidence against a one-sided trading edge.

## What the actual CBB books imply

On the previously frozen R137 Dec 1 cohort, the saved asks and displayed quantities describe 47 spreads and 47 totals across 47 recorded game IDs. For one YES and one NO contract on the **same** ticker, conditional on both filling at their displayed asks and complementary binary settlement, the pair pays $1. Subtracting both asks and the protocol's unrounded fee proxy gives the following conditional net payout per pair:

| CBB market | Pairs | Median cost, both asks + fee proxy | Median net payout | Range of net payout | Negative / zero / positive |
|---|---:|---:|---:|---:|---:|
| Spread | 47 | $1.054381 | −$0.054381 | −$0.962730 to −$0.036842 | 47 / 0 / 0 |
| Total | 47 | $1.077105 | −$0.077105 | −$0.934641 to −$0.046594 | 47 / 0 / 0 |

There were no missing or invalid price inputs; all 94 had recorded displayed size of at least one on both sides. Those observations do not guarantee simultaneous fills: the two bids were recorded during an orderbook request, not verified executable at a later instant, and size can disappear. Fee rounding, official contract terms, identity, void handling and potential nonbinary outcomes remain unauthenticated. The loss bound is conditional on complementary $1 binary payout, and does not extend automatically to a void. Mean original costs were $1.120670 for spreads and $1.142645 for totals; the extreme costs materially affect those means. There is no confidence interval: this is descriptive arithmetic on this selected one-day cohort, not an estimate of a population effect.

A +1¢ shock to each side leaves 42 spread pairs and 43 total pairs with both stressed asks at or below 99¢. On **those same subsets**, mean paired cost rises from $1.087722 to $1.107610 for spreads and from $1.109380 to $1.129226 for totals. The remaining 5 spread and 4 total pairs would require a 100¢ stressed side; those stress prices are mathematical only. The base and stressed subsets must not be compared to the means over all 47. The [script](cost_bounds.py) and [small results file](quote_bounds.json) include source hash, counts and distributions. A separate decimal-arithmetic calculation reproduced both family counts, means, medians, extrema, negative-bound counts and feasible-stress denominators. It was not a second market sample.

## Existing registrations formally reported

| Registration | Current state and next gate |
|---|---|
| [R137 CBB width](../round_137/PREREG.md) | 94 contracts, four economic slots unscored. No selected outcomes before **Dec 2 04:00 PT**, all terminal, and independent identity and official-rule review. One date cannot meet the ≥10-date inference gate. |
| [R138 CBB balanced width](../round_138/PREREG.md) | 92 contracts, four unscored slots; failed book batches and a tie-break defect permanently bar inference under its protocol. Same embargo and independent review; any eventual grade is descriptive only. |
| [R139 V3 CBB totals](../round_139/PREREG_V3.md) | 94 pairs, two unscored settlement slots; same embargo and separately authenticated identity and official rules keyed to the cohort hash. Same 47 recorded games, not an independent replication. |
| [R139 V1/V2](../round_139/REPORT.md) | V1 selected zero pairs and V2 requested no target books; neither has an enrolled settlement sample. Empty enrollment does not prove efficiency. |

Three already-open preregs are formally reported, **0 scored**, **0 retired**, **0 new economic preregs** and **0 new cohorts**. Ten planned R137/R138/R139 V3 economic slots remain unscored. This round runs **m=0 settled economic tests**; BH/BY is not applicable to its quote arithmetic, and existing p=1 placeholders are not measured p-values. Independent all-terminal evidence must avoid exposing partial results: if that cannot be established without outcome access, keep the cohorts sealed. No new calibrated effect size, economic confidence interval or market edge was estimated.

C1.8 remains **OPEN / SPEC**: this CBB adaptation is distinct from the frozen NBA/NFL/NHL claim. C5.5 and C3.2 were not tested. The [handoff](PLAYBOOK_HANDOFF.md) records the proposed claim and pending shared updates; the explicit round-only write scope excludes edits to the shared playbook, registry, integration map, feature universe and engine.

## Scoreboard and parlay readiness

| Sport / market | Newly settled independent contracts | Model / ask log loss and calibration | Paper ROI at ask plus fee / +1¢ |
|---|---:|---|---|
| CBB spreads and totals | 0 | Unknown: no independent frozen model forecast or permitted settlement | Unknown / unknown |
| Other sports / market types | Not assessed | Unknown | Unknown |

Previously exposed mixed-sport selected reference, not this cohort: 473 Nov 13–15 legs, model / ask log loss **0.375 / 0.313**, observed / model / ask **89.6% / 79.8% / 90.6%**. This round newly graded **0** forward model legs in both the 75–<85% and 85–<95% buckets. Round-built ≥750x paper constructs / authenticated maker prices / proven positive-EV tickets / newly settled / hits: **0 / 0 / 0 / 0 / 0**; day-wide totals are unknown. Gross breakeven is **0.133333% at 750x** and **0.100000% at 1000x**; model joint chance, actual payout and fill-price EV gap are unknown.

After the embargo, independently establish all-terminal status without seeing outcomes, authenticate identities and settlement rules against each cohort hash, and grade under the frozen plans only if every gate passes. Keep R138 descriptive and original claim holdouts sealed. The proposed depth-withdrawal idea remains unregistered and unenrolled while this lane has multiple unscored cohorts.

## Scope and exposure

The required broad archive and all other-lane reports were not exhaustively reviewed; large tool output was truncated, so no comprehensive novelty claim is made. During background review, the mass-search leaderboard displayed previously published aggregate results labeled as a sealed holdout, and the historical-trends summary displayed its published holdout aggregates. This was an avoidable exposure; neither was used in this analysis. No underlying sealed rows or named H_SPREAD or R18F pool were accessed. No bet, order, RFQ, venue ticket, deletion, protected-service change or push occurred.
