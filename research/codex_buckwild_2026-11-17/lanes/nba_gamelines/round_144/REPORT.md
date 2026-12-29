# Head coach: R143 identified an inference ceiling, but did not score a single game

The exact sign-flip bound was a useful correction, not a market edge. The lane still lacks a trained team model, authenticated ask and depth, and settled out-of-sample economics. Before a future grader can be trusted, it must also check that the forecasts it scores are the registered ones. This round challenged that narrow issue using invented records only.

**Verdict: NEEDS_FORWARD_DATA.** No real market, outcome, coefficient, model or economic test was evaluated; no model is promoted. Confidence is high in the synthetic code observation and unknown in any NBA pricing edge.

## Frozen preregistration disposition and capacity

- [R137 moneyline](../round_137/PREREG.md): **WAITING**, not scored or retired. Five Dec 2 ET games; four planned coefficient-by-side tests. The protocol explicitly seals current-season outcomes and requires separate authorization for access. Ask freshness, side depth, full-game terms and settlements require independent authentication.
- [R139 totals](../round_139/PREREG.md): **WAITING**, not scored or retired. Twenty-nine rungs on one Dec 1 ET game; four planned coefficient-by-side tests. Current-season outcomes are explicitly sealed under that protocol. NO depth, freshness, contract terms and settlement remain unauthenticated.

These are formal reports of existing open preregistrations, not economic scores or retirements. They do not open a slot for a third frozen cohort. The Dec 1 3:09 AM PT manager rule forbids another lane preregistration while both remain unscored; accordingly there is no new `PREREG.md` or new price capture this round. The main request to preregister and score a fresh real-price test remains unfulfilled. The older requirement for separate authorization to inspect the sealed season remains in force; time passing alone does not unseal it.

## Synthetic scorer challenge

The R139 [legacy grading primitives](../round_141/grading_primitives.py) check ranges and slot names, but their `validate` function does not recompute the registered scenario formula or test YES/NO probability complements. Six synthetic tests in [test_scenario_guard.py](test_scenario_guard.py) passed. In particular, the legacy validator accepted an invented row with a deliberately wrong NO probability, another with the wrong coefficient sign copied into the positive slot, and another with inconsistent schedule exposure. None are observations of a real cohort. Either defect could let a future scorer analyze the wrong forecast if the caller fails to authenticate the frozen inputs first.

The separate [scenario_guard.py](scenario_guard.py) checks all four fixed R139 probabilities against the declared midpoint, scheduled-exposure count and ±0.08 logistic shifts. It rejects the three fabricated errors, nonfinite values and invalid exposure. It is **not integrated into the old grader** and grants no authority to load real data. It cannot authenticate the midpoint, the exposure source, contract identity, quote, timestamp, depth or settlement: a consistently substituted exposure and matching forecasts still pass, as the sixth synthetic test demonstrates. Checking source custody and completeness is a separate necessary step. R137 uses a different formula and needs its own independently checked guard; do not apply this R139 guard unchanged.

No test uses a database, network, cohort file or real settlement. The legacy scorer was imported from its source file only. This is a software integrity check, not the round's requested preregistered price test, evidence of a real error, or evidence of model improvement.

## Scoreboard and paper readiness

| Sport / market | New settled rows / games | Model vs ask log loss, calibration | Paper ROI at ask + fee / +1¢ |
|---|---:|---|---|
| NBA moneyline YES / NO | 0 / 0 | Unknown | Unknown / unknown |
| NBA totals YES / NO | 0 / 0 | Unknown | Unknown / unknown |
| NBA spread, team total and other sports | Not evaluated | Unknown | Unknown / unknown |

Economic tests scored **0 of 8 planned**; no effect size, CI, inference p-value, BH/BY q-value or hit rate is available. The 473-leg mixed-sport Nov 13–15 selected reference had model/ask log loss **0.375 / 0.313**, hit/model/ask **89.6% / 79.8% / 90.6%**; it is previously exposed and is not a new NBA game-line result. New independent graded legs in the 75–<85% and 85–<95% probability bands: **0 / 0**.

Round-built 750x+ paper constructs / authenticated maker payouts / proven positive-EV constructs / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Whole-day ticket counts, model joint chance, payout-implied chance from a real fill, and a transferable haircut are unknown. Before costs, breakeven joint chance is **0.133333% at 750x** and **0.100000% at 1000x**. A measured model-joint gap cannot be computed.

## Next drill

Keep both cohorts sealed. When outcome access is separately authorized, first independently authenticate the source exposures, market identity and rules, pregame timestamps, native side-specific asks and depth, and complete final settlements. Validate R139's four frozen scenarios against its exact formula, respecting the original fixed-stress screen, before running its original score; create an equivalent R137-specific check. Compute the predeclared game-cluster tests and the four-slot BH/BY corrections while reporting the wider adaptive family limitation and exact sign-flip sensitivity. One game cannot support a game-cluster interval; neither cohort can satisfy its independent-replication gate.

The shared scoreboard had concurrent staged and unstaged changes from other lanes, so this round's [scoreboard entry](SCOREBOARD_ENTRY.md) is kept locally in this round instead of capturing those unrelated edits. No order, bet, RFQ or venue ticket was placed; no protected process, frozen dataset, preregistration, held-out outcome or model was changed. Local commits only.
