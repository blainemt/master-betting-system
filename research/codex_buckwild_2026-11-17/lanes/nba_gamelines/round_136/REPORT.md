# Head-coach review: round 135 found access, not an edge

Two current boxes passed round 135's checks, but five remained unresolved and neither score conflict was matched. It did not demonstrate historical availability, improve a forecast, or face a real ask. The next drill was to fix the known team-identity obstacle without relaxing a dubious player row. **Verdict: NOT_GO for source repair or model promotion; NEEDS_FORWARD_DATA for priced model evaluation and the all-rung paper watch.**

## P17: one conflict mapped; no missing box recovered

The [protocol](PREREG.md) was committed as `648281608` before this test. On the same nine repeatedly exposed historical origins, normalizing ESPN's `GS` to `GSW` raised uniquely matched events from **3 to 4** and validated boxes from **2 to 3**. The new box belongs to a score-conflict origin, not the seven missing boxes. For the seven missing origins, the usable-box count remained **2/7**, unchanged from round 135: no origin gained or lost usable status. The point change is **0 percentage points**; a conservative 95% paired interval is **[−40.96, +40.96] points**, obtained by bounding the absolute paired difference by an exact binomial upper bound for 0/7 discordances. Its independence assumption is weak because cases share provider, selection and retrieval conditions. The exact McNemar calculation is degenerate, with no discordant pairs and p=1. The exact binomial 95% interval for the present recovery fraction is **3.67%–70.96%**, under the same restrictive assumptions.

The local family had three slots: one diagnostic and two YES/NO economic tests; only the diagnostic ran. BH and BY both give **q=1** with unrun slots entered as p=1. These corrections do not account for the much larger adaptive research history. The alias was suggested by an exposed prior result; the fixed sample is not independent validation. One rejected box still contains an unlabeled `--` minute row; four missing-origin games remain unmatched. We did not treat either condition as evidence that the source lacks a box.

The newly mapped regulation game, Golden State at Portland on October 23, 2024, is consistent with the prior player-box score of **140–104**, while the saved period source gives **139–104**. In the current ESPN box, the two teams' player-point sums equal its team scores and their recorded minutes sum to 240 each. This is agreement between current records, not proof of independent feeds, historical availability, or which historical record was authoritative at forecast time. The other conflict remains unresolved. No historical source was changed.

The [audit](audit.py) retains the original strict numeric validator, fetches only the one newly mapped historical summary, and reuses its [compressed response](new_receipts.json.gz) on replay; [results](results.json) include all nine selected origins. The separate [receipt verification](verification.json), produced by [verify.py](verify.py), checks the historical event, both teams, local date, response hashes, final score, and player points/minutes. It does not independently verify all player statistics, source lineage, or historical publication dates. The original synthetic regulation, overtime, incomplete-box, nonzero-DNP and period-disagreement validator fixtures passed, along with alias checks. No data from a sealed holdout was opened.

## Scoreboard and parlay readiness

| Sport / market | Independent priced and settled forecasts | Model vs native mid / ask log loss, calibration | Paper ROI at ask + fee / +1¢ |
|---|---:|---|---|
| NBA moneyline, spread, total, team total; YES / NO | 0 | Unknown | Unknown / unknown |
| Other sports / markets | Not evaluated | Unknown | Unknown |

New independently graded 75–<85% / 85–<95% model-probability legs: **0 / 0**; hit rates and return intervals are unknown. The earlier selected mixed-sport Nov 13–15 sample, n=473, had model/ask log loss **.375/.313** and observed/model/ask **89.6%/79.8%/90.6%**; it is not this round's independent NBA evidence.

Round-built ≥750x paper constructs / authenticated maker payouts / demonstrated positive EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Whole-day ticket totals, model joint chance, actual payout-implied chance and fill haircut remain unknown. Gross break-even is **0.133333% at 750x** and **0.100000% at 1000x**, before fees; the actual EV gap is unknown.

Round 125's offline reconciliation component remains short of an autonomous all-rung watch: it lacks complete native market discovery, independent prequote model custody, authenticated side-specific sized prices and verified settlement mapping. The Nov 25 start cannot be backdated. This round did not test a priced model forecast, build a usable full-universe team model, or promote a change.

## Next drill

Prioritize the paper-watch bottleneck: separately preregister and build complete market inventory and immutable prequote forecast capture, with side-specific sized quote timestamps and exact settlement identities. Validate the workflow using synthetic data first and a genuinely prospective, independently blinded unsealed cohort before claiming economics. Separately trace the four unmatched historical games through independently sourced team identities and local scheduling, and the ambiguous-minute row through an explicit provider data dictionary; fix neither by assumption. Seek preforecast immutable versions before any historical source replacement. No bet, order, RFQ, or venue ticket was placed, and commits are local only.
