# Head coach: quote arithmetic still has to lead to settled games

Round 143 correctly found that buying both sides of its selected CBB books had a negative conditional payout floor, but that did not establish whether a one-sided forecast beats the ask. This round measures that one-sided hurdle and price slippage using the same frozen books. It also shows why the extreme lexicographic rung selection makes these scenarios a poor substitute for calibrated forecasts. Next drill: grade the existing cohorts after their gates, not another snapshot of the same games.

**Verdict: NEEDS_FORWARD_DATA; no model promotion.** No settlement was accessed, no new economic preregistration or cohort was opened, and no genuine economic test was scored. The quote arithmetic is reproducible given the frozen file and assumptions; execution, official settlement and prospective profitability remain unknown. [Coaching](COACH_PROMPTS.md) and the [analysis plan](PREREG.md) were committed as `f00e10359` before the computation.

## What the recorded asks require

For a binary contract paying $1 on a win, the assumed-probability break-even is **ask + 0.07 × ask × (1 − ask)**, using the original unrounded fee proxy. This is a hurdle, not a probability forecast. The frozen R137 sample has one lexicographically selected spread and one total per game, leading to extreme and unrepresentative rungs. Selection code was written after quote capture, a custody limitation documented by R137.

| CBB market, side | Quotes / games / date | Median ask | Median break-even | Range of break-even | +1¢ feasible |
|---|---:|---:|---:|---:|---:|
| Spread YES | 47 / 47 / 1 | 21.00¢ | 22.1613% | 5.3325–99.0693% | 44 / 47 |
| Spread NO | 47 / 47 / 1 | 86.00¢ | 86.8428% | 12.7392–99.0693% | 45 / 47 |
| Total YES | 47 / 47 / 1 | 97.00¢ | 97.2037% | 83.9877–99.0693% | 43 / 47 |
| Total NO | 47 / 47 / 1 | 12.00¢ | 12.7392% | 7.4557–94.3948% | 47 / 47 |

All 188 side observations had the required recorded time, receipt hash and displayed size; 94 tickers cover 47 games and are not 188 independent games. Displayed size is not a fill. Of the 47 total-YES quotes, an **assumed** 95% win probability would clear the original fee proxy at 8 prices; on the same 43 stressable quotes, it clears 8 at base and 5 after +1¢. An assumed 75% chance for spread NO clears 17 of 45 stressable prices at base and 14 after stress. The full fixed 60%, 75%, 90%, and 95% scenario counts are in [hurdles.json](hurdles.json). These invented scenario probabilities are neither model predictions nor evidence that a side wins at that rate. Applying 95% to both sides would not be a coherent joint forecast; each side is a separate counterfactual.

The 99¢ sides cannot be shocked to an executable 100¢ ask under the price constraint in this analysis. The 99¢ exclusions are 3 spread YES, 2 spread NO and 4 total YES, **nine side observations** in total. Fee rounding and product-specific fee terms are unauthenticated; a contract's actual billed costs may differ from the unrounded proxy. No result covers voids or nonbinary settlement, and size can disappear. An independently written [integer-cent check](verify.py) reproduced all 112 grouped summary and scenario values using the same source; it is not a second sample. The [calculation](hurdles.py) pins the R137 source hash, `outcomes_accessed=false`, and reads no results.

## Existing registrations formally reported

| Registration | Status and next gate |
|---|---|
| [R137 CBB width](../round_137/PREREG.md) | 94 contracts across 47 games; four economic slots unscored. Do not access selected outcomes before **Dec 2, 04:00 PT**, all terminal, and independent identity and official-rule review keyed to the cohort. One date cannot meet the ≥10-date inferential gate. |
| [R138 CBB balanced width](../round_138/PREREG.md) | 92 contracts across 47 games; four slots unscored. Failed book batches and a selector tie-break defect permanently preclude inference under that protocol; any later grade is descriptive only. Same embargo and independent review. |
| [R139 V3 CBB totals](../round_139/PREREG_V3.md) | 94 pairs across the same 47 recorded games, two settlement slots unscored; the same embargo plus independent identity and rule review. It is not independent replication. |

Three already-open registrations formally reported, **0 scored, 0 retired, 0 new economic preregs, 0 new cohorts**. Ten planned economic slots remain unscored. This round has **m=0 settled economic tests**, so BH/BY is not applicable to its descriptive arithmetic; p=1 placeholders in the frozen protocols are not measured p-values. No effect estimate, economic CI or claim about price efficiency is available.

C1.8 remains **OPEN / SPEC**: its original NBA/NFL/NHL validation is distinct from these CBB books. C3.2, C3.4 and C5.5 were not tested. The candidate [OURS] depth-withdrawal claim, its falsifier, and future prereg requirements are recorded in [the plan](PREREG.md), but it is deliberately not registered or enrolled; novelty is unverified. The explicit round-only scope excludes shared playbook, claim registry, integration map, class outline, feature universe and engine edits. No integration gate passed.

## Scoreboard and next drill

| Sport / market | Newly settled independent contracts | Model / ask log loss and calibration | Paper ROI at ask plus fee / +1¢ |
|---|---:|---|---|
| CBB spreads | 0 | Unknown: no independent frozen model forecast or permitted settlement | Unknown / unknown |
| CBB totals | 0 | Unknown: no independent frozen model forecast or permitted settlement | Unknown / unknown |
| Other sports and markets | Not assessed | Unknown | Unknown |

Previously exposed mixed-sport reference, not this cohort: 473 Nov 13–15 selected legs, model / ask log loss **0.375 / 0.313**, observed / model / ask **89.6% / 79.8% / 90.6%**. Newly graded forward model legs in the 75–<85% / 85–<95% buckets: **0 / 0**. Round-built ≥750x paper constructs / authenticated maker prices / proven positive-EV tickets / newly settled / hits: **0 / 0 / 0 / 0 / 0**; day-wide totals unknown. Gross payout-implied chance is **0.133333% at 750x** and **0.100000% at 1000x**; actual fill price, calibrated joint and EV gap are unknown.

After the embargo, independently establish all-terminal status without exposing outcomes and authenticate identities, settlement rules and relevant fees against each cohort hash. Only then grade each original protocol; preserve R138's descriptive-only status and report +1¢ feasible-price sensitivity separately. If complete outcome-blind terminality cannot be established, keep the cohort sealed. A future independent multi-day economic study is necessary for inference and promotion.

## Scope

The entire archive of main-loop reports and all other-lane reports were not exhaustively reviewed; no comprehensive novelty claim is made. This round accessed no named protected pool or cohort outcomes. No bets, orders, RFQs, venue tickets, deletion, protected-service change or push occurred.
