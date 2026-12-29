# Head coach: a better interval is still not a market edge

Round 128 identified a broken percentile interval, but its squared-error contrast had very low detection power and could not answer whether real prices are beatable. This round drills the Brier endpoint already named in C1.8 using an interval for independent days, with unequal groups and nested ladders. The interval passed this particular synthetic coverage screen, but even quadrupling the number of days failed the fixed 80% directional detection target. Next, stop mistaking more simulations for market data: authenticate pregame native quotes, size, game identity and final settlement for a separately frozen prospective cohort, then evaluate the original claim without opening sealed sets.

**Verdict: synthetic coverage screen PASS; practical-detection screen NOT_GO; C1.8 NEEDS_FORWARD_DATA and remains OPEN; model promotion NOT_GO.** Confidence is high in the reported synthetic arithmetic, moderate in these finite-simulation coverage and power estimates, and unknown for actual markets. Brier compares predictive accuracy and depends on the distribution of outcomes; a difference in Brier does not by itself prove a difference in calibration.

[Coaching](COACH_PROMPTS.md) and the [first preregistration](PREREG.md) were committed in `bf34d8228`. Before generating outcomes, a correction committed as `86aa6ffae` changed the original symmetric price grid, whose average Bernoulli Brier contrast cancels exactly, to .30/.40/.50 and fixed the analytic truth. This is a documented pre-generation correction; no outcomes preceded it. This experiment used no real market data.

## Coverage and detection drill

Each cell comprises **1,200 synthetic datasets**. The 48-day design has 96 games, 288 narrow and 576 wide players, and 2,592 nested rung observations per dataset; the 192-day design has 384 games, 1,152 narrow and 2,304 wide players and 10,368 observations. All rungs within players and games remain nested within day. A common day factor and shared game factors create dependence; distinct days are assumed independent. The estimator averages wide-minus-narrow Brier loss within each day; a Student-t interval is formed across days. Shifted groups have success probabilities 4 percentage points above their common quoted midpoint, producing analytically known Brier contrasts of +.008 for a wide shift and −.008 for a narrow shift. Because the shift also changes outcome variance, the direction is not a calibration-quality ranking.

| Days | Scenario and true Brier contrast | Mean estimate (Monte Carlo SE) | Interval misses truth, 95% Wilson CI | Correct-sign zero exclusion, 95% Wilson CI |
|---:|---|---:|---:|---:|
| 48 | Null, 0 | −.000071 (.000173) | 59/1,200 = 4.92% [3.83%, 6.29%] | Null rejection 4.92% [3.83%, 6.29%] |
| 48 | Wide shift, +.008 | +.007876 (.000179) | 59/1,200 = 4.92% [3.83%, 6.29%] | 301/1,200 = 25.08% [22.71%, 27.61%] |
| 48 | Narrow shift, −.008 | −.007702 (.000175) | 58/1,200 = 4.83% [3.76%, 6.20%] | 259/1,200 = 21.58% [19.35%, 24.00%] |
| 192 | Null, 0 | +.000083 (.000088) | 60/1,200 = 5.00% [3.90%, 6.38%] | Null rejection 5.00% [3.90%, 6.38%] |
| 192 | Wide shift, +.008 | +.008204 (.000087) | 50/1,200 = 4.17% [3.17%, 5.45%] | 918/1,200 = 76.50% [74.02%, 78.81%] |
| 192 | Narrow shift, −.008 | −.007848 (.000093) | 62/1,200 = 5.17% [4.05%, 6.57%] | 851/1,200 = 70.92% [68.28%, 73.42%] |

All six exact tests of departure from 5% noncoverage have **BH q=1 and BY q=1**, family m=6. No interval was invalid. Wrong-sign rejections were 2 and 1 in the 48-day shifted cells and zero in the larger shifted cells. Lack of detected coverage failure is not proof of exact 95% coverage. Even with 192 independent days, neither direction met the prespecified 80% correct-sign detection bar. These are different estimands and designs from R128, so their power percentages are not an apples-to-apples method comparison.

[Study](study.py) and [results](results.json) record the seeds and all outputs. [Verification](verification.json) independently checks 45 arithmetic assertions, including analytic truths, counts, exact p-values and multiplicity; it does not independently rerun random generation or validate real data. The study uses fixed midpoints, one dependence structure, equal game counts per day and 4-pp shifts. It does not test selection bias, dynamic roster news, repeated teams across days, DNP, price depth, nonstationarity or causal effects.

## Scoreboard and 750x readiness

| Sport and market | New independent model vs market log loss / calibration | Paper ROI at actual ask / +1¢ |
|---|---|---|
| NBA player props and game lines | Not measured | Unknown / unknown |
| NHL player props and game lines | Not measured | Unknown / unknown |
| NFL player props and game lines | Not measured | Unknown / unknown |
| CFB, NCAAB and other markets | Not measured | Unknown / unknown |

Previously exposed selected mixed-sport reference: 473 legs, model/ask log loss .375/.313, hit/model/ask 89.6%/79.8%/90.6%; not evidence from this round. New independent graded model legs in the 75–<85% and 85–<95% buckets: 0 / 0. Round-built ≥750x paper constructs / authenticated maker-priced / shown positive EV / settled / hits: **0 / 0 / 0 / 0 / 0**. Whole-day counts, calibrated joint probabilities and actual fill haircut are unknown. Gross payout-implied probability is 0.133333% at 750x and 0.100000% at 1000x; the gap to a calibrated joint chance at a real maker price is unknown. A scoreboard entry is provided [in this round](SCOREBOARD_ENTRY.md).

## Handoff and limitations

The original C1.8 real-data dates and claim stay unchanged. An original cancellation-to-replenishment sequence hypothesis and falsifier appear in [PREREG.md](PREREG.md); it is untested and its archive-wide novelty is unverified. No historical multi-season predictive test or frozen real-claim validation was completed. The requested shared playbook/status/registry/model-integration and class-outline updates are outside this round's explicit write boundary, and no model feature was changed. The shared scoreboard already contains concurrently staged work; the round entry is separate to avoid committing someone else's changes. The report corpus was requested but terminal output was truncated, so individual substantive review of every earlier report cannot be verified.

**Holdout exposure:** the required mass-search leaderboard read inadvertently displayed already-published aggregate values for its sealed holdout. No underlying holdout rows, H_SPREAD forward pool, or PREREG_R18F_NFL_QBREC were queried, and those aggregates were not used to select or score this study. Nonetheless, viewing those published sealed-period summaries conflicts with the no-peeking instruction. Future leaderboard reads must filter sealed-period fields before display. No bets, orders, RFQs, tickets, deletions, pushes or protected-service edits occurred.
