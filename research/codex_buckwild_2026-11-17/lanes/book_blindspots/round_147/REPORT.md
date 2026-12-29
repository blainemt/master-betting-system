# Head coach — round 146 review

Round 146 proved broad joint-probability bounds but gave no real-price economic score. Round 147 drills an actual NCAAB ladder receipt: the apparent discount on a reverse pair is a ceiling on the middle-event probability, not proof of profit. **NEEDS_FORWARD_DATA; NOT_GO for promotion.** Confidence is high in the conditional payoff identity and recorded-price arithmetic; unknown in execution and profitability.

## What the real-price snapshot says

We reused the previously exposed, preregistered [round 139 price-only snapshot](../round_139/REPORT.md), collected at 1:52 AM PT Dec 1. It contains 611 nonoverlapping adjacent spread/total pairs in 43 games. This is one snapshot, not a fresh cohort, realized outcome or independent OOS test.

Buy harder YES and easier NO at equal quantity. Under compatible binary rules, the combined payoff is $1 except when the actual result lies between the strikes, when it is $0. Hence, with both asks and the two analytic taker-fee proxies included, expected net return per pair is **(1 − cost) − probability of the middle**. A positive `1 − cost` is therefore the maximum middle probability consistent with positive expected net return; it says nothing about the actual probability. Fee rounding, voids or scalar payouts require separate treatment.

| Market | All pairs / games | Positive ceiling at ask + fee | After +1¢ each leg | Mean positive threshold, base / stressed | Maximum positive threshold, base / stressed |
|---|---:|---:|---:|---:|---:|
| NCAAB spread | 258 / 43 | 138 pairs, 42 games | 90 pairs, 38 games | 3.47% / 2.85% | 10.97% / 8.96% |
| NCAAB total | 353 / 43 | 33 pairs, 20 games | 7 pairs, 7 games | 1.35% / 0.92% | 4.54% / 2.53% |

Positive thresholds are conditional means over different subsets before and after stress; they are not returns, forecasts, executable opportunities or evidence of inefficiency. Remaining base/stressed pair counts were 120/168 spread and 320/346 total. Strike widths, locations and games differ; these pairs are dependent. Listing quote fields and sizes do not prove two simultaneous fills; rules and fee rounding remain unverified. No middle outcomes were examined, no new economic CI or p-value exists, and no calibrated joint probability is available. R139's separate guaranteed-minimum-payout screen had zero fee-positive bounds; that is a different construction, and the reverse pair here has **maximum**, not minimum, payout of $1.

The [calculation](price_ceiling.py) and [result](price_ceiling.json) independently recompute both fee-stressed margins against the stored values (maximum discrepancy < 5e−16 dollars). A separate [check](verify.py) reconstructs 611 pairs from the stored component YES bid/ask fields, reproduces all positive counts and enumerates the three possible nested binary states. The initial calculation aborted because its input validation mistakenly rejected 16 prices of exactly 99¢; after allowing 99¢, whose stressed value is exactly $1, it ran on all pairs. Nothing was excluded and the plan was not changed. The verifier shares the same saved snapshot; it cannot establish original venue depth, chronology, economic independence or settlement equivalence.

## Already-open registrations and next drill

- **R136 NCAAB winner: OPEN, UNGRADED.** Current-season outcomes are sealed and its independent prospective forecast evaluation is deferred to a separately registered 2027–28 cohort. Its registered entry rule cannot select a side, but its forecast endpoints remain open.
- **R139 NCAAB ladder: OPEN for future independent settled evaluation.** Its price-only screen was reported, and today's arithmetic is a descriptive reuse. The fixed independent multi-date outcome test has not been run.
- **K2 NBA props: OPEN, UNGRADED.** The Nov 25–Dec 21 window and season holdout remain intact, including the previously noted confidence-bound ambiguity.
- **F1/P1–P3, B18/C8.7, B25/F6 and F12:** no newly established mature, released, matched native-ask settlement cohort; no C8 claim is newly confirmed or refuted. No claim that the whole repository lacks eligible studies is made.

Three already-open preregs formally reported; **0 new cohorts or economic preregs, 0 newly scored, 0 retired, 0 new economic tests**. The close-as-many-as-open accounting is met, but the requested settled Kalshi score remains incomplete. Cumulative 433,547 is only a historical count lower bound; complete p-values and simultaneous-test counts are unavailable, so cumulative BH/BY q-values cannot be computed. No threshold or definition was changed to manufacture a score.

The next economic drill is a separately registered prospective test of actual middle frequency versus the cost ceiling, with sized timestamps and native settlement, after a cohort slot legitimately opens. A spread pair with an 8.96% stressed ceiling only has positive expected return if the true middle probability is below 8.96%; the snapshot supplies no such probability. Preserve existing seals and do not force-release or retire an entire study to create a slot. [Three predictions](EXTRAPOLATION.md), [five blind spots](BLINDSPOTS.csv), five features in [coaching prompts](COACH_PROMPTS.md) and an [original claim proposal](CLAIM_PROPOSAL.md) remain OPEN/UNTESTABLE, not preregistered economic studies. The explicit round-only write scope prevents changing the shared book-evolution and playbook registries.

## Scoreboard and boundaries

New independently settled legs: **0**; model-versus-ask log loss, calibration and fee-adjusted ROI by sport/market are unknown for this round. Prior exposed Nov 13–15 reference: 473 mixed-sport legs, model/ask log loss **0.375/0.313**, hit/model/ask **89.6%/79.8%/90.6%**; these are not a new OOS result. [Scoreboard entry](SCOREBOARD_ENTRY.md). Round-built 750x+ paper constructs / actual maker-priced / proven positive EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Day-wide counts, calibrated joint and actual fill are unknown; gross break-even is **0.133333% at 750x** and **0.100000% at 1000x**, before costs.

Firecrawl credits spent **0**; live balance **unknown**, because the prescribed guard and harvest write outside this round's authorized scope. Round 146 reported 50,793 at 6:09 AM PT Dec 1, a historical balance, not a current one. No external page or hidden instruction was ingested. The operational plan was committed as `cc952e67f` before this calculation. No bets, orders, RFQs, venue tickets, pushes, deletions, frozen-test edits, protected-service changes, held-out outcomes or real-bet files were touched.

A round entry was appended to the shared scoreboard. That file also contains changes from other work and is intentionally excluded from this round's commit; the committed local scoreboard entry preserves this round's record.
