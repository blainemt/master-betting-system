# Head coach: missing the price and roster still sinks the play

Round 135's threes concentration interaction improved log loss by only a few millionths on repeatedly searched seasons. It used hindsight participation and had no executable native prices; it did not test the C5.5 overpricing claim. This round challenged that baseline with a concrete, prior-game teammate absence proxy. Both new predictors failed the fixed developmental gate. Next drill: establish who was eligible before tip, use confirmed roster news instead of an absence proxy, and capture an exact-rung sized ask alongside a frozen forecast. A more complicated model is not a win until it survives those checks.

**Verdict: NOT_GO for the two developmental challengers; NEEDS_FORWARD_DATA for C5.5 and market economics; no promotion.** This is a predictive precursor, not the original frozen market test. C5.5 remains OPEN / SPEC. The [preregistration](PREREG.md) and initial [coaching prompts](COACH_PROMPTS.md) were committed as `fb7629ca1` before scoring; the coaching file later records the selected drill and three-level ladder.

## Four-season developmental test

Using four completed NBA seasons, train on 2022–24 and evaluate 2024–25 and 2025–26 separately. The challenger adds the prior-nine-game three-point-attempt share of teammates who appeared at least four times in those nine games but did not appear in the tenth, immediately preceding game. The fixed baseline already has the shooter's recent threshold rate, minutes and volume, team three-point concentration and the round-135 interaction. The proxy does **not** identify target-game injuries or even distinguish inactive players from unused active players. Records condition on target-game appearance, source vintage is unverified, and both evaluation seasons have already been repeatedly searched: neither is independent out-of-sample confirmation.

Gain = baseline minus challenger log loss, so positive favors the challenger. Matched evaluation has **31,061 appearances, 2,163 games and 290 dates**, with 31,337 training appearances. The proxy is positive for 28,316 evaluation appearances, averaging 13.16% of team attempts. This is volume exposure, not a count of confirmed absences.

| Made threes | 2024–25 gain | 2025–26 gain | Pooled gain, 95% date CI | 95% game CI | Baseline → challenger log loss | BH / BY q |
|---|---:|---:|---|---|---|---|
| 1+ | +.00000174 | −.00000017 | +.00000077 [−.00000527, +.00000674] | [−.00000504, +.00000654] | .50668092 → .50668015 | 1 / 1 |
| 2+ | +.00000179 | +.00000514 | +.00000349 [−.00000476, +.00001176] | [−.00000481, +.00001156] | .54346359 → .54346009 | 1 / 1 |

For 1+, observed / baseline / challenger probabilities were 62.979% / 62.743% / 62.746%; Brier was .16687979 / .16687845. For 2+, they were 38.328% / 38.025% / 38.029%; Brier was .18426458 / .18426242. Two-sided date-block sign-flip p-values were .8022 and .4124. The family has **m=4**: two predictive tests and two unavailable economic tests assigned p=1. Neither passes BY ≤.10 or the required positive date/game confidence bounds; 1+ also reverses sign across seasons. Intervals are conditional on fitted models and do not capture recurring players, teams, revisions, training uncertainty or appearance selection. Date sign-flip inference assumes independent, symmetric day shocks. Local multiplicity does not cover the wider adaptive search. Failure is not proof that actual confirmed injury effects do not exist.

[Study](study.py), [results with source hashes](results.json), and [verification](verification.json) preserve the calculation. Verification passed 24 checks of hashes, sample arithmetic, gains, multiplicity and gate logic; it did not independently reconstruct features, refit, rerun resampling or authenticate data timing or settlement. Each game/date bootstrap used 10,000 draws and the date sign-flip used 20,000 draws.

## Market scoreboard and parlay readiness

| Sport / market | Independent model versus market log loss and calibration | Fee-adjusted paper ROI at ask / +1¢ |
|---|---|---|
| NBA 1+ / 2+ player threes | Unknown: no prequote forecast, authenticated native ask, size and settlement | Unknown / unknown |
| NBA other props / game lines, NHL, NFL and other sports | No new independent priced legs assessed | Unknown / unknown |

Prior exposed selected Nov 13–15 mixed-sport reference: n=473, model / ask log loss .375 / .313, observed / model / ask 89.6% / 79.8% / 90.6%; these are not this round's sample. New independently graded 75–<85% / 85–<95% legs: 0 / 0. Round-built ≥750x paper constructs / authenticated maker payouts / demonstrated positive-EV / settled / hits: **0 / 0 / 0 / 0 / 0**; full-day counts are unknown. Gross payout-implied chances are .133333% at 750x and .100000% at 1000x, before costs. Actual haircut, calibrated joint probability and break-even gap are unknown. No 99%-versus-50% executable gap was established.

## Handoff and custody

The [original claim and forward falsifier](PREREG.md) remain OPEN and unfiled, with no assertion of archive-wide novelty; [handoff](PLAYBOOK_HANDOFF.md) identifies pending shared-playbook reconciliation. The user's explicit round-only write boundary excludes the shared playbook, registry, integration map, class outline, feature universe and engine. The scoreboard entry is also preserved [here](SCOREBOARD_ENTRY.md). No shared model feature or frozen preregistration was changed. This round did not run the original priced C5.5 validation; no independent season or forward priced cohort was evaluated.

Background reading printed published aggregate holdout-period figures in the mass-search leaderboard and historical H_SPREAD summaries in coach context. That exposure was avoidable and conflicts with the instruction not to peek: no underlying sealed rows, named H_SPREAD forward pool, or PREREG_R18F_NFL_QBREC pool were opened or used in the experiment. Do not treat displayed aggregate periods as unseen. Earlier source-reading output was truncated, and the 694-report archive was not exhaustively reviewed. No bets, orders, RFQs, venue tickets, deletions, protected-service changes or pushes occurred.
