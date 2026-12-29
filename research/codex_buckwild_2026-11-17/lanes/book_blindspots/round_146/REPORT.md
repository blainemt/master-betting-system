# Head coach — round 145 review

Round 145 protected the seals and tested scoring arithmetic, but it delivered no settled native-price result or model improvement. Another synthetic check cannot establish a betting edge. This round produces a reusable way to expose joint-probability assumptions and formally reports the waiting studies. **NEEDS_FORWARD_DATA; NOT_GO for promotion.** Confidence is high in the mathematical bounds below, unknown in actual profitability.

## What the 750x goal demands

For correctly calibrated individual binary leg probabilities pᵢ, the probability all legs win is between **max(0, 1 − Σ(1 − pᵢ))** and **min(pᵢ)** without a dependence model. Both bounds can be attained under suitable joint distributions. The independence product is a scenario, not a lower bound or an authenticated forecast.

A deliberately fictional 40-leg example with each true marginal exactly 90% illustrates the problem: all failures aligned gives a **90%** joint win chance, while ten equally likely failure states distributed across the legs give **0%**, with the same marginal for every leg. Independence gives **1.4781%**. Against an entirely hypothetical 1000x gross payout and unit cost, break-even is **0.1%**: the independence scenario would exceed it, but the admissible joint range spans both sides. This is a probability demonstration only; no observed ask, payout, fill, fee, ticket or true marginal is implied. Whether that payout can coexist with realistic marginal prices is unverified. If the marginal estimates themselves are uncertain or miscalibrated, even these bounds do not establish a valid real-world range. Void and partial payouts require a different payoff model.

The isolated [calculator](joint_bounds.py) reports these bounds, a labeled independence scenario and the strict positive-EV threshold for a supplied gross payout and total cost. Example: `python3 research/codex_buckwild_2026-11-17/lanes/book_blindspots/round_146/joint_bounds.py --p 0.9 0.9 --gross-return 750`. It uses no feed, order, model integration or protected file. [Five tests](test_joint_bounds.py) passed, including explicit finite aligned/distributed failure constructions, threshold equality, additional costs and invalid inputs. These are mathematical and software checks, not a real-market or economic hypothesis test.

## Existing preregistrations: formal reports

- **R136 NCAAB winner: OPEN, UNGRADED.** Its original registration seals 2026–27 outcomes and calls for a separately preregistered 2027–28 prospective cohort. Its entry rule is analytically infeasible as established in R144; its separate forecast endpoints remain ungraded. No outcome examined.
- **R139 NCAAB ladder: OPEN, UNGRADED** for independent settled evaluation. Its reported 611-pair single-snapshot price screen is not fill or outcome evidence; a distinct prospective outcome cohort is required by its own plan.
- **K2 NBA prop: OPEN, UNGRADED.** The registered Nov 25–Dec 21 window is incomplete and the season holdout applies. Preserve the original method and the previously documented one-sided-versus-two-sided confidence-bound ambiguity; no intermediate outcomes inspected.
- **F1/P1–P3, B18/C8.7, B25/F6, F12:** no newly established released, mature, matched native-ask and settled cohort was identified. The requested shared Pinnacle collector is absent and outside this round's write scope. OPEN is not a null finding; no C8 claim is newly confirmed or refuted.

Three existing registrations formally reported; **0 newly opened, 0 newly scored, 0 retired, 0 economic tests and 0 newly graded legs**. This satisfies the status-report accounting but does **not** satisfy the requested settled real-Kalshi economic score. No effect estimate, confidence interval, p-value or BH/BY q-value exists for this round. The prior 433,547-test cumulative figure is a historical lower bound; simultaneous activity and the incomplete p-value ledger make a valid cumulative correction unavailable. There is no promotion.

## Next drill

Finish an original cohort only after its full window, explicit release and finality rules are met; apply unchanged formulas and authenticate matching prices, settlement and game identity. Do not register more cohorts while this lane has two unscored frozen cohorts, or retire one merely to open a slot. Collect the independent schedule audit for r119 only after its Dec 22 seal, if assigned; do not fabricate it. Identify a legitimate, mature unsealed native-price cohort before claiming a test.

[Three predictions](EXTRAPOLATION.md), [five candidates](BLINDSPOTS.csv), [five features](FEATURE_UNIVERSE.md) and an [original claim](CLAIM_PROPOSAL.md) are **OPEN / UNTESTABLE proposals**, not new preregistrations or measured results. Their novelty is not exhaustively established. Round-only write scope prevents editing shared book-evolution and playbook files. No 99%-versus-50% executable opportunity was established.

## Scoreboard and boundaries

New independently settled legs: **0**. Model-versus-ask log loss, calibration and fee-adjusted ROI by sport and market are unknown; R136's fixed zero-selection ROI is undefined. Prior exposed selected Nov 13–15 mixed-sport legs: n=473, model/ask log loss **0.375/0.313**, hit/model/ask **89.6%/79.8%/90.6%**; these are context, not new OOS evidence. [Local scoreboard](SCOREBOARD_ENTRY.md) records the round; an entry was also appended to the shared scoreboard. Round-built ≥750x paper constructs / authenticated maker payouts / proven +EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Day-wide counts, actual payout, haircut and calibrated joint chance are unknown. Gross pre-fee break-even is **0.133333% at 750x** and **0.100000% at 1000x**.

Firecrawl research credits spent: **0**. Read-only live account balance at **6:09 AM PT Dec 1** was **50,793**, with a 15,000 floor; concurrent usage may change it. The guard and harvest write shared files outside the authorized round folder, so neither was run. No external page or hidden instruction was ingested. Plan committed as `569c1f4f7` before the calculation. No bets, orders, RFQs, venue tickets, pushes, deletions, protected-process changes, frozen-test edits or sealed-outcome inspections occurred. The shared scoreboard has concurrent changes; it is not included in this round's commit.
