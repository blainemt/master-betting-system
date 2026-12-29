# Head coach review — round 139

Round 139 got real displayed CBB prices and correct-looking fee arithmetic, but four seconds of listings did not establish execution or a profitable bet. Its wide-versus-narrow comparison also mixes different game-margin distributions and repeated rungs. We need independent outcomes and authenticated prices, not another unscored cohort. This round reproduced the reported arithmetic and accounted for the existing registrations. **NEEDS_FORWARD_DATA; no model promotion.** Confidence is high in this limited numerical reproduction and unknown for an executable edge.

## What was checked

The accounting and reproduction [plan](PREREG.md) was committed as `3cab80c17` before this round's calculation. A separate [script](reproduce.py) recomputed costs, margins and 1-cent-per-leg stress from all **611 previously selected** R139 price rows. Every saved cost and margin matched its input arithmetic, maximum absolute difference **0**. The output is [here](reproduction.json); it uses the retained selected rows, not a fresh price capture or independent source.

| Previously captured Dec 1 CBB market | Pairs | Games | Positive conditional lower bounds | Best lower-bound margin | Best after +1¢ each side |
|---|---:|---:|---:|---:|---:|
| Spread | 258 | 43 | 0 | −4.40¢ | −6.39¢ |
| Total | 353 | 43 | 0 | −6.47¢ | −8.46¢ |

The spread reverse-direction cost averages $1.007878 across 57 narrow pairs and $1.013255 across 75 wide pairs, a difference of **+0.538¢**. These are rung-weighted observations in overlapping games, not a matched causal effect or a statistically independent sample. Reverse-direction payout is at most $1; its apparent `1 − cost` is not a guaranteed gain. The purported lower bound requires consistent binary rules, and cancelled/scalar settlements may invalidate it. Listing responses are not verified exchange timestamps, live order-book depth, simultaneous fills or guarantees of execution. This reproduction does not independently validate selection completeness, raw response authenticity, schedules, rules or settlement. No new confidence interval is defensible.

## Existing preregistrations: formal status

- **R136 CBB winner:** 43 pregame games captured in its successful Dec 2 attempt, zero settled model comparisons. Its fixed protocol keeps 2026–27 outcomes sealed and calls for independently preregistered 2027–28 evaluation. **OPEN / UNGRADED**, not evidence of profit.
- **R139 CBB ladders:** 611 selected pairs, 43 games, one snapshot. Its price-only screen is reported above; the independent multi-date, outcome-based test remains **OPEN / UNGRADED** and requires a future separately registered cohort. No 2026–27 outcomes were inspected.
- **R138 v1 and v2 one-shot captures:** formally **CLOSED EMPTY**: v1 found no listed Dec 2 spread or total target events, v2 aborted its same-day pregame guard before requesting target listings. No settlement test is thereby scored; F138-1–3 and later prospective research questions are not retired. The frozen records remain unchanged.

No new preregistered hypothesis or frozen cohort was opened; zero economic or inferential tests were scored. This satisfies the close-as-many accounting without calling an empty capture a settled result. The explicit request to preregister and score a new economic hypothesis could not be completed while the two existing frozen cohorts remain ungraded and their season embargoes hold. Do not manufacture a release, retire a viable cohort to evade the rule, or treat quote-bound reproduction as a model win.

## Next drill

The [five candidate mechanisms](BLINDSPOTS.csv), [three extrapolation proposals](EXTRAPOLATION.md), and [original claim](CLAIM_PROPOSAL.md) are **UNTESTABLE / OPEN**, not newly registered hypotheses. They concern lineup corrections, simultaneous news, suspension length and depth recovery; each needs independently timed data and a separately committed prospective design once allowed. F1/P1–P3, C8.7/B18, B25 and F12 receive no new eligible evidence here. No C8 claim was changed. The narrower round-only scope prevents adding proposals to shared book-evolution and playbook files.

No round-specific inferential p-value, CI, BH/BY q-value or realized ROI exists. The prior cumulative count-only lower bound is **433,547**; incomplete p-value and concurrent-test ledgers preclude valid cumulative BH/BY. The local [scoreboard](SCOREBOARD_ENTRY.md) records zero newly settled legs and unknown model-versus-ask log loss, calibration and fee-adjusted ROI by market. Round-built ≥750x paper constructions / maker-priced / demonstrated positive EV / settled / hits: **0 / 0 / 0 / 0 / 0**. Whole-day totals, actual fill haircut and calibrated joint chance are unknown. Gross break-even joint chance is **0.133333% at 750x** and **0.100000% at 1000x**, before additional costs.

Firecrawl: **0 credits used**; guard reported **51,036 remaining** with a 15,000 floor at approximately 3:23 AM PT, a concurrent point-in-time value. The shared harvest collector was not run because it writes outside the authorized round directory. No external page or hidden instruction was consumed. No bets, orders, RFQs, venue tickets, pushes, deletions, frozen-data edits, held-out outcomes or protected-service changes.
