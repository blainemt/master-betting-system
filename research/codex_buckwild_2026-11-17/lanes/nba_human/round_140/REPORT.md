# Head coach review: four games still did not beat the market

Round 139 captured four real winner books but no settled outcomes or independent model probabilities. It improved data custody, not prediction or profit. This round drilled measured prior starter workload against a different market, native NBA total asks, and froze actual forecasts before the target games. Five games are still not evidence of an edge; the next drill is to grade the frozen cohort after its embargo and add independently preregistered dates without changing the thresholds or choosing a direction from these results.

**Verdict: NEEDS_FORWARD_DATA. Confidence in an economic edge: unknown.** The [preregistration](PREREG.md) was committed as `54aa6ba10` before capture; [cohort and receipts](cohort.json) were frozen in `f6ad092ab` before target games. All five selected games are scheduled, not settled. The study supplies fixed, speculative ±3 percentage point probability shifts, not a trained or calibrated model. Zero of the 12 planned tests has been scored. Effect sizes, confidence intervals, model versus market losses and paper ROI remain **unknown**. There is no promotion.

## The forward drill

ESPN's last completed game within three PT dates supplies each team's five starters and their reported minutes. Overlapping conditions are: A, either team at least 170 starter minutes; B, either team at most 145; C, both teams at least 165. ESPN provided whole-minute figures here; no unreported seconds were inferred. These are observed workload proxies, not verified fatigue, injury availability, coaching intent, or causal effects. The ±3-point signs are deliberately both tested, with the unshifted bid/ask midpoint as a further baseline.

| Dec 1 game | Away / home prior starter minutes | Condition | Full-game over line | YES / NO ask | YES / NO size |
|---|---:|---|---:|---:|---:|
| IND at CLE | 174 / 154 | A | 237.5 | 52¢ / 49¢ | 160 / 4,881.8 |
| MEM at PHI | 131 / 132 | B | 226.5 | 51¢ / 50¢ | 658 / 660.26 |
| ATL at MIA | 142 / 153 | B | 235.5 | 50¢ / 52¢ | 250 / 8,765.08 |
| TOR at HOU | 157 / 175 | A | 216.5 | 53¢ / 49¢ | 4,745.85 / 5,341.03 |
| LAC at PHX | 151 / 145 | B | 221.5 | 53¢ / 48¢ | 9,179.18 / 29,964.97 |

All eight ESPN games matched a venue event and had two usable previous starter boxes. The other three had none of A/B/C; C has zero qualifying games. Each selected game has two sides, but those sides are opposite outcomes, not independent games. The 259 original response bodies, including 232 order books, are hash-preserved in the [compressed receipt](receipt.json.gz), with zero capture errors and completed pagination. Book receipt times, exact contract rules, all ten starters per game, candidate counts, and fixed forecasts are in the cohort. Displayed depth is a snapshot, not a confirmed fill or proof that the quote persisted.

The captured full-game venue rules specify the over threshold and normal final settlement. The linked [Kalshi basketball total terms](https://assets.kalshi.com/contract_terms/BASKETBALLTOTALS.pdf) include overtime by default and allow fair-price settlement for certain canceled/abandoned games. The [series metadata receipt](terms_receipt.json) links that rules PDF to KXNBATOTAL; it was retrieved shortly after the book capture, so it does not independently prove historical version custody. We must retain unknown and nonbinary outcomes rather than treating them as losses.

Independent [verification](verification.json) checks all 259 body hashes, selected starters, sums and flags, selected-book prices and sizes, pregame timing, fixed forecasts and the series-to-terms link. It does **not** independently recheck every excluded rung, the minimum-distance selection across all rungs, the schedule-to-prior-game mapping, clock synchronization, contemporaneous rule version or eventual settlement. Those are remaining audit limits, not evidence of failure or success.

## Inference and next action

The 12-slot family consists of six economic tests (A/B/C × YES/NO) and six forecast tests (A/B/C × ± shift). At present: A has 2 games, B 3, C 0, all on one date. Provisional p=1 and BH/BY q=1 are missing-data placeholders under the protocol, not significance findings. No game-cluster or date-cluster ROI interval can yet be reported because no target outcomes are eligible. The precommitted 0.07·p·(1−p) unrounded fee and +1¢ stress are proxies; actual account fee rounding and any fill are unverified.

The [grader](grade_after_settlement.py) refuses to query target outcomes before **Dec 2, 4:00 AM PT**, eight hours after the latest scheduled tip of the entire captured slate. Its early embargo was checked; basic fee, log-loss and multiplicity arithmetic were checked on synthetic data only. After the gate, require final ESPN and binary venue results, preserve raw replies and audit the grader on those actual responses. Report conditional binary results and unresolved/void counts. The fixed forward validation period is Dec 1–7; more dates require separate pre-outcome captures and a preregistered extension to meet the ten-date gate. Do not open the Dec 8–14 sealed holdout or reuse these five outcomes to select a direction.

## Scoreboard and parlay readiness

| Sport / market | Newly priced games / settled | Model vs ask log loss, Brier and calibration | Paper ROI at ask plus fee / +1¢ |
|---|---:|---|---|
| NBA full-game total | 5 / 0 | Unknown; speculative forecasts frozen | Unknown / unknown |
| NBA props, winner and spread | 0 newly tested | Unknown | Unknown |
| Other sports | 0 newly tested | Unknown | Unknown |

Newly graded 75–<85% / 85–<95% model-probability legs: **0 / 0**. The earlier selected, exposed Nov 13–15 mixed-sport reference remains 473 legs, model / ask log loss about .375 / .313 and hit / model / ask 89.6% / 79.8% / 90.6%; it is not evidence for this cohort.

Round-built 750x+ paper constructs / maker-priced / independently positive EV / settled / hits: **0 / 0 / 0 / 0 / 0**. Day-wide counts are unknown. Gross break-even before costs is **0.133333% at 750x** and **0.100000% at 1000x**; calibrated joint probability, actual combo payout and gap to break-even are unknown. No fill, edge, or 99%-versus-50% claim is supported. No bets, orders, RFQs, venue tickets, protected datasets or live services were touched.
