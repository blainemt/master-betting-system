# Head coach: round 137 proved arithmetic, not a tradable advantage

The last round handled uncertain fills honestly but produced no real economic result. This round improves the interpretation of that uncertainty: it calculates how favorable the unknown fills would have to be to make total profit positive. The weakness remains decisive: these thresholds use outcomes and are not a pregame signal. Next drill: stop repeating accounting exercises; move to a different permitted real-price question if the sealed-cohort blocker persists. Keep the registered maker study intact and do not open its holdout.

## Verdict: NEEDS_FORWARD_DATA — no economic edge measured

**Real economic tests: 0 of 32 fixed cells. Eligible enrolled orders, authenticated fills, settled games, and independent model forecasts: 0 in this round.** No fill rate, time to fill, adverse-selection effect, hit rate, fee-adjusted EV, ROI, confidence interval, corrected p-value or +1c result can be calculated. This fails the instruction to run a real economic test; it is neither evidence of profit nor proof adverse selection erased the spread. No model or betting rule was promoted. Confidence is high that the study has no newly scored eligible cohort; the sign of actual maker EV is unknown.

The [preregistration](PREREG.md) and [coaching board](COACH_PROMPTS.md) were committed first as `95fd31cc2`. They preserve [round 37](../round_37/FORWARD_PREREG.md): discovery game dates October 2027–January 2028, validation February–April 2028, and a sealed final check October 2028–January 2029; the 2026–27 NBA season is sealed. The forward book, intention and settlement evidence has not accrued. The schedule cannot be changed to justify examining the sealed season.

## What the drill shows

[sensitivity.py](sensitivity.py) computes a payoff-weighted threshold for ambiguous positive-payoff fills under two extremes: none of the ambiguous negative-payoff orders fill, or all fill. It also returns a conservative intention-payoff envelope. These are ex post accounting sensitivities: they are neither actual fill rates nor a way to select orders in advance. They do not identify fills or an achievable strategy. A threshold of 100% with exactly zero profit is correctly labeled infeasible for *strictly positive* profit; a zero threshold can be either inclusive or exclusive.

The independent enumeration passed **7,380 nonempty synthetic vectors** and **one empty-vector case**, including every binary fill assignment for each vector, exact rational threshold checks and boundary cases. For a constructed example with −20¢ certified profit, +40¢ of unknown favorable payoff and −10¢ of unknown unfavorable payoff, the favorable-fill payoff share must exceed 50% if the unknown losses do not fill, or exceed 75% if they all fill. These figures describe a fabricated example, not real contracts. The test reads no quote, outcome or holdout data.

## Fees and forward plan

The published [Kalshi fee schedule](https://kalshi.com/docs/kalshi-fee-schedule.pdf) states a zero default maker multiplier, subject to listed exceptions; the [fee page](https://kalshi.com/fee-schedule) separately lists maker charges for most combos. Verify the exact NBA series, date, account, number of contracts and rounding at the time of any future study. The requested `0.07 × P × (1−P)` is an unrounded **stress**, not an authenticated maker fee. Quote crossing alone does not demonstrate a hypothetical fill: arrival, queue, chronological path and intervention assumptions still matter.

When the frozen cohort can be enrolled prospectively, preserve native side-specific price/size, original receipts, time and sequence gaps, as-known tip, official settlements and dated fees. Track all 32 cells and both signs, game/date clustering, BY correction, +1c and fee stress, and the preregistered independent validation and final gates. Separately recorded news can be explored only with receipt timing. Do not infer a profitable 750x ticket from a maker single-leg analysis.

## Scoreboard and parlay readiness

| Sport / market | New independently priced and graded legs | Model / ask log loss | Calibration, paper ROI at ask |
|---|---:|---|---|
| NBA player props | 0 | Unknown | Unknown |
| Other sports and markets | Not assessed | Unknown | Unknown |

The already exposed Nov 13–15 selected mixed-sport reference is n=473, model/ask log loss 0.375/0.313 and hit/model/ask 89.6%/79.8%/90.6%. It is not this round's test and cannot identify NBA maker EV. New independently graded 75–<85% / 85–<95% model legs: 0 / 0. Round-built 750x+ paper constructions / observed combo prices / proven positive EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Whole-day totals, combo haircut, actual payout-implied chance and calibrated joint probability are unknown. Gross break-even win probability at 750x / 1000x is **0.133333% / 0.100000%** before costs.

[OURS, OPEN] A maker study's apparent positive crossing proxy may coexist with an infeasible positive-profit threshold once certified losses and worst-case unknown losses are included. Falsify for a specific setup through a separately registered, genuinely forward cohort whose audited lower bound and clustered lower confidence bound are positive in independent discovery and validation. This round supplies no evidence that the claim holds in real markets.
