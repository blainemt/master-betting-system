# Head-coach review of round 147

Round 147 correctly showed that the discount on a reverse ladder pair is only the largest middle probability consistent with a positive return. It stopped at the ceiling: it did not show how quickly the apparent room disappears when the gap has nonzero probability, and it did not score a settled trade. Round 148 drills that weakness on the original priced snapshot, but still has no measured middle probabilities or execution. **NEEDS_FORWARD_DATA; NOT_GO for promotion.** Confidence is high in the conditional arithmetic and unknown in profitability.

## Real asks, hypothetical middle rates

R139's previously exposed Dec 1 pregame CBB snapshot contains 611 adjacent reverse pairs across 43 games per market family. We fixed one pair per family and game using the largest base fee-adjusted ceiling, then retained that same selection after each leg's ask worsened 1¢. This is an in-snapshot price-only choice, not a forward selection or an executable fill. Both asks plus the analytic `0.07*p*(1-p)` fee proxy are included; actual order-level rounding, size and simultaneous fills are not established. For equal-size, compatible binary contracts the pair pays $0 if the outcome falls between the strikes and $1 otherwise. Thus conditional expected net dollars per pair equal **1 − total cost − middle probability**.

| Assumed middle probability, same for each selected pair | Spread positive at base / +1¢, out of 43 games | Total positive at base / +1¢, out of 43 games |
|---|---:|---:|
| 0% | 42 / 38 | 20 / 7 |
| 1% | 41 / 31 | 14 / 2 |
| 2.5% | 36 / 25 | 6 / 1 |
| 5% | 22 / 11 | 0 / 0 |
| 10% | 2 / 0 | 0 / 0 |

For illustration at a **5% assumed** middle probability, average expected net per selected spread pair is **+0.054¢ at base, −1.956¢ under stress**; the equivalent total figures are **−6.861¢ and −8.861¢**. These averages include all 43 selections, even negative-ceiling selections. They are conditional calculations, not observed profit, ROI, or estimates of actual middle rates. Different strikes can have very different middle probabilities, so imposing one common scenario is deliberately simplistic. No pair in this table is established as a positive-EV opportunity. Some contract postponement/cancellation rules include fair-price settlement; the binary payoff expression does not apply without confirming compatible actual outcomes and rules.

[The calculation](sensitivity.py) checks the saved margins against the component asks. An independent [decimal reconstruction](verify.py) reselects by a two-pass maximum and tie break and reproduces every count and mean; [aggregate output](sensitivity.json). Both use the same captured source; neither validates venue timestamps, rule compatibility, liquidity or fills. The snapshot's same-game pairs and same-day games are not independent economic tests; no CI or p-value is claimed.

## Existing preregs and next drill

- **R136 NCAAB winner: OPEN, UNGRADED.** Its original final-holdout rule requires a separately registered independent future cohort from 2027–28. The selection rule was shown infeasible in R144; fixed forecast endpoints remain open.
- **R139 NCAAB ladder: OPEN, UNGRADED.** Its current-season price screen is descriptive and the independent 2027–28 outcome test is not available. R148 did not inspect settlements.
- **K2 NBA props: OPEN, UNGRADED.** Its Nov 25–Dec 21 window is incomplete and the season holdout applies. Preserve its original confidence-bound convention and disclose the ambiguity documented in R143 at the permitted grade.
- **F1/P1–P3, B18/C8.7, B25/F6 and F12:** no newly established mature, released and matched native-ask settlement cohort; no claim newly confirmed or refuted.

Three already-open preregs formally reported; **0 newly scored, 0 retired, 0 new economic preregs, 0 inferential tests, 0 promotions**. The close-as-many-as-open accounting is satisfied, but the overriding request for an actual real-Kalshi-price settled score is **not completed**. Do not represent this scenario exercise as OOS scoring. Round BH/BY m=0; the historical cumulative count-only lower bound remains **433,547**, with complete test identities and p-values unavailable, so cumulative BH/BY cannot be computed. Do not open a replacement cohort to bypass the two-cohort cap.

Next, grade K2 only after its full original window and holdout are released; grade R136/R139 only under their original future-cohort and release rules. The forecast challenge is to estimate probability mass between two strikes prospectively, including discrete common score margins, then compare that forecast with contemporaneous sized asks and verified compatible settlement under a separately committed protocol when a cohort slot legitimately opens. The [five blind spots](BLINDSPOTS.csv), [three predictions](EXTRAPOLATION.md) and [original claim proposal](CLAIM_PROPOSAL.md) are **UNTESTABLE / OPEN proposals**, not additional preregistered studies. Novelty across the entire idea bank is unverified. Round-only scope prevents changes to shared book-evolution and playbook registries.

## Scoreboard and boundaries

No newly settled model legs: sport/market model versus ask log loss, calibration and fee-adjusted paper ROI are unknown. Previously exposed selected Nov 13–15 reference: 473 mixed-sport legs, model/ask log loss **0.375 / 0.313**, hit/model/ask **89.6% / 79.8% / 90.6%**; not new OOS evidence and no valid sport or market split is established here. [Local scoreboard entry](SCOREBOARD_ENTRY.md). Round-built 750x+ paper constructions / actual maker-priced / proven positive EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Whole-day counts, calibrated joint probability, and actual fill haircut are unknown. Gross pre-cost break-even is **0.133333% at 750x** and **0.100000% at 1000x**.

Firecrawl credits used **0**; live balance **unknown** because this round did not invoke the shared guard/harvest with their outside-round writes. No outside page or hidden instruction was ingested. Operational plan committed as `b54271a13` before this calculation. No bets, orders, RFQs, venue tickets, pushes, deletions, frozen-test edits, protected-service changes, held-out outcomes or real-bet files were touched.
