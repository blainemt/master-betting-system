# Head coach: a tested calculator is still not an edge

Round 143 checked inference on invented examples, but did not measure profit or establish that the frozen prices were executable. It also left a practical question unanswered: how much must the extra $1 payout matter before the 43-game study can make money, and how much evidence can that sample supply? This round derives a necessary win-count bound from the already reported R141 price screen and drills sample sensitivity with an explicitly hypothetical calculation. The next drill is the original real-price grade after the release and all authentication gates—not another rewrite of the grader.

**Verdict: NEEDS_FORWARD_DATA. No economic outcome test, model promotion or survivor.** Confidence is high in the conditional arithmetic below; profitability, outcome counts and actual fillability remain unknown. The two open preregs are formally reported here; **zero** are newly opened, scored or retired. No `PREREG.md` was created: the Dec 1 close-as-many-as-you-open rule forbids a new one while this lane has two unscored frozen cohorts. Retiring a viable study merely to evade that constraint would destroy evidence. This does not satisfy the older goal of a scored economic test this round.

## Open studies: preserve both seals

- [R141](../round_141/PREREG.md): 43 prospectively selected NCAAB winner/spread games, two directional pair-profit tests planned, **0 scored**. Do not inspect discovery outcomes before **Dec 3, noon PT**, and only then if all selected markets are terminal and identity, corrections, matching settlement/void rules, and direct depth semantics are independently authenticated. Minimum 20 eligible games per direction, m=2 BH/BY, game bootstrap and +1¢ per leg are already fixed. The original forward validation and later holdout have not been collected or opened.
- [R138B](../round_138/PREREG_B.md): 51 prospectively selected NCAAB winner games, feature-cell family **unscored**. Do not inspect discovery outcomes before **Dec 4, noon PT**, and only after terminal settlement and identity, corrections, void rules, venue settlement equivalence and complementary-depth semantics are independently authenticated. Its game-clustered inference, eligibility, complete-family BH/BY and stress gates remain as registered. Its separate validation and holdout have not been collected or opened.

These are adaptive studies, not globally blind replications. Neither the frozen roster/quotes nor outcomes were read during this round; the observation count and price summaries below come from the already published R141 report. No settlement, live quote, account, order or RFQ endpoint was called.

## New result from already reported R141 prices

For pair A, assuming the identical binary settlement rules required by R141, each game pays **$1 plus $1 if the chosen team wins but fails its positive-margin spread**. Call that a narrow win. If all 43 captured pairs survive authentication, aggregate profit equals `43 + narrow_wins − sum(ask costs + smooth fees)`.

R141 reported that the best conditional floor margin was **−5.593¢** per pair, and the median was **−21.992¢**. Thus every pair cost at least approximately $1.05593, and at least 22 of the 43 cost at least approximately $1.21992. Allowing for rounding to 0.001 cent, aggregate cost above $43 is at least **$6.012555**. Since the number of narrow wins is an integer, **at least 7 of 43 narrow wins are necessary for positive aggregate pair-A ROI** under the registered fee proxy. Seven are not necessarily sufficient: the actual sum of individual costs may be higher. Any exclusion, changed fee treatment, unequal settlement or failed identity/depth check invalidates this particular 43-game bound. It is a calculation on a previously published price summary, not a new sample, outcome test or forecast. The +1¢ outcome ROI remains unknown.

## How much can 43 games tell us? A hypothetical, not a result

[Exact binomial calculation](pair_power.py) assumes 43 independent, identically distributed games, fixed asks of 50¢ and 60¢ for pair A, and a constant narrow-win probability. The assumed asks are **invented**, not R141's prices. Smooth fee costs give a pair cost of **$1.134300**, or **$1.154146** after +1¢ per leg and recomputed fees. Under these assumptions, six narrow wins make observed base ROI positive and seven make stressed ROI positive. The table shows expected ROI and the probability of observed outcomes, not confidence intervals for real prices or realized results.

| Assumed narrow-win chance | Expected base ROI | Chance observed base ROI > 0 | Chance stressed ROI > 0 | Chance of positive two-sided BY result if other slot p=1 |
|---:|---:|---:|---:|---:|
| 10% | −3.02% | 25.69% | 13.33% | 0.02% |
| 15% | +1.38% | 64.11% | 47.13% | 0.85% |
| 20% | +5.79% | 88.55% | 78.42% | 7.33% |
| 25% | +10.20% | 97.43% | 93.88% | 26.30% |
| 30% | +14.61% | 99.58% | 98.75% | 54.41% |
| 40% | +23.42% | >99.99% | 99.98% | 93.05% |

The last column uses the registered two-sided game-level t reference and BY at q=.10 **under the explicit hypothetical condition that the other test has p=1**; it is not the actual joint family power. On this constant-cost example, counts 13–42 pass positively under that condition. Zero-variance outcomes follow R143's conservative synthetic convention of p=1; the preregistration itself does not fix that numerical edge case. The associated p-values are discrete and t approximation can be inaccurate for rare Bernoulli events. The simulation is an exact enumeration of the binomial model, not 43 real observations, not an alternative or amendment to the registered test, and not a validation or 95% ROI CI. Real game-to-game costs, price/propensity dependence, same-day correlations, exclusions and execution could all change this calculation. An independent binomial-CDF check reproduced the 30% example's **54.4077%** and base-positive probability **99.5799%**.

## Accounting, scoreboard and next drill

[Counts](TEST_COUNTS.csv): **0** newly registered or executed sports hypotheses, **0** search cells, **0** BH/BY economic results, **0** survivors. The inherited heterogeneous counter remains **11,404**; it is neither a unique-cell count nor a project-wide FDR denominator. [Scoreboard](SCOREBOARD.md) carries the exposed NBA market-type diagnostics and their limitations; no new model-vs-market log loss, calibration or paper ROI is available. Parlay-readiness counts and confidence intervals for independently forecast 75–85% and 85–95% legs are unavailable in this round.

R144 ≥750x constructions / maker-priced / proven positive EV / settled / hits: **0 / 0 / 0 / 0 / 0**. These are round counts; full-day totals, calibrated joint probabilities and actual fill haircuts are unknown. Gross break-even joint chance is **0.133333% at 750x** and **0.100000% at 1000x**, before costs; no model-to-break-even gap can be estimated. No bets, orders, RFQs, venue tickets or pushes were made.

On or after Dec 3 noon PT, independently authenticate every R141 gate, then score its two original slots only if all conditions pass; retain every exclusion and the registered family, game bootstrap and stressed prices. Otherwise leave it WAITING. Independently do the same for R138B only after its own Dec 4 release. Once a slot becomes available, prioritize a genuinely prospective, timestamped and depth-authenticated native-Kalshi NBA feature test rather than a historical replay. The shared scoreboard and playbook have unrelated uncommitted work and the authorized round scope excludes those files, so the scoreboard and count are round-local. [Manifest](prior_reports_manifest.json) records mechanical byte reads of 742 top-level prior reports, not substantive adjudication of all reports. No held-out dataset was opened.
