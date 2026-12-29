# Head coach: stop mistaking a pair residual for a priced advantage

Round 134 paired historical legs against products of saved asks and model probabilities, but neither authenticated simultaneous quote depth nor separated marginal miscalibration from correlation. The estimates were too uncertain for a same-game bonus. This round moved to an NBA pregame-style feature with four completed seasons; the remaining weakness is still serious: we condition on players who appeared and cannot show an actual executable price. Next drill must measure prospective player availability and exact-rung native prices before treating any improvement as usable.

**Verdict: DEVELOPMENTAL LEAD for both fixed player-threes predictors; NEEDS_FORWARD_DATA for C5.5 and market economics; NOT_GO for model promotion.** Confidence is moderate in the recorded local arithmetic and low in generalization; economic edge is unknown. Both positive predictive effects are extremely small. C5.5's frozen claim is about whether low-threes YES rungs are overpriced, which this experiment does not test. Keep **C5.5 OPEN / SPEC**, including the separate existing risk-rule status. The [preregistration](PREREG.md) and [coaching prompts](COACH_PROMPTS.md) were committed as `424276955` before scoring.

## Four-season predictive drill

A prior-ten-games interaction combines a player's share of team three-point attempts with the concentration of the other players' attempts among their top two shooters. The baseline already includes both pieces, recent threshold hit rate, minutes, attempts and makes; the challenger adds their product. Ridge-logistic models train on 2022–24 and are scored on 2024–25 and 2025–26. Those later seasons have been extensively searched and are **exposed development, not independent validation**. Scores are on the same 31,061 appearances in 2,163 games over 290 dates; training has 31,337 appearances. Only players who actually appeared are included, introducing hindsight roster selection. The logs' pregame vintage, missing appearances and revisions are not independently authenticated.

Gain is baseline minus challenger log loss per appearance; positive favors the challenger. Both local predictive gates passed, but the size is minute and the regularized model's other coefficients also change, so this does not isolate a causal interaction. Each season contributes 145 dates and at least 1,078 games.

| Made threes | 2024–25 gain | 2025–26 gain | Pooled gain, 95% date CI | 95% game CI | Baseline → challenger LL | Local BH / BY q |
|---|---:|---:|---|---|---|---|
| 1+ | +0.00000471 | +0.00000527 | +0.00000500 [0.00000358, 0.00000638] | [0.00000354, 0.00000645] | 0.50668591 → 0.50668092 | 0.000100 / 0.000208 |
| 2+ | +0.00000667 | +0.00000783 | +0.00000726 [0.00000525, 0.00000927] | [0.00000521, 0.00000932] | 0.54347085 → 0.54346359 | 0.000100 / 0.000208 |

Pooled hit / baseline / challenger mean probabilities are 62.979% / 62.745% / 62.743% for 1+, and 38.328% / 38.028% / 38.025% for 2+. Baseline / challenger Brier is 0.16688138 / 0.16687979 for 1+, and 0.18426688 / 0.18426458 for 2+. These are model-versus-model, not model-versus-market results. Two-sided date-block sign flips give p=0.000050 for each endpoint at the simulation resolution; BH and BY use **m=4**, including two unavailable economic endpoints assigned p=1. This local correction does not cover the much larger adaptive search. The 95% intervals resample games and dates separately and condition on fitted models; they do not account for recurring players, teams, training uncertainty, retrospective source revisions, or selection into appearing. Date sign flips assume block symmetry. No effect on real prices or profit can be inferred.

[Results](results.json) and [study](study.py) preserve scores and source hashes. Independent [verification](verification.json) checked 32 accounting, arithmetic and hash assertions, including multiplicity and the local lead gate; it did not independently reconstruct features, refit, reproduce resampling, validate historical vintages or authenticate prices. The [builder](build_study.py) reproduces the study from the referenced round-89 code.

## Scoreboard and parlay readiness

| Sport / market | Independent model vs native ask LL, Brier, calibration | Fee-adjusted paper ROI at ask / +1¢ |
|---|---|---|
| NBA 1+ / 2+ player threes | Unknown: no independently timed exact-rung forecast, sized ask and final settlement | Unknown / unknown |
| NBA other props / game lines; NFL; NHL; other sports | No new independent priced legs assessed | Unknown / unknown |

Prior exposed selected Nov 13–15 mixed-sport reference: n=473, model / ask LL 0.375 / 0.313, observed / model / ask 89.6% / 79.8% / 90.6%; this is not the present cohort. New independently graded 75–<85% / 85–<95% legs: 0 / 0. This round built 0 ≥750x paper constructs, captured 0 maker payouts, established 0 positive-EV tickets, and settled 0 for 0 hits; whole-day counts are unknown. Gross payout-implied chance is 0.133333% at 750x and 0.100000% at 1000x; the real fill haircut, calibrated joint chance and cost-adjusted EV gap are unknown.

## Handoff and next drill

The [original teammate-concentration claim and falsifier](PREREG.md) are OPEN, unfiled and not prospectively tested. The next lane round should freeze a stronger, participation-aware baseline and independent roster-eligible forward sample before looking at those outcomes, and obtain contemporaneous exact-rung ask, size, compatible settlement, +1¢ stress and fees. A small predictive improvement, even if replicated, need not beat the market or cover costs. Do not tune this historical interaction on the same two evaluation seasons.

The round-only write boundary excludes shared playbook files, claim registry, integration map, class outline, feature universe and engine. [Handoff](PLAYBOOK_HANDOFF.md) records the pending reconciliation; no shared claim, live feature, frozen preregistration or protected dataset was changed. The broad prior-report archive was not exhaustively reviewed; recent relevant reports and protocols were used.

**Custody disclosure:** broad background-reading commands displayed already-published aggregate current-season and leaderboard holdout summaries. That was an avoidable exposure of summaries; no rows of the named protected pools were opened, and those summaries did not inform this feature or its results. Do not treat those displayed aggregates as unseen for subsequent work. No orders, RFQs, bets, venue tickets, deletion, protected-service change or push occurred.
