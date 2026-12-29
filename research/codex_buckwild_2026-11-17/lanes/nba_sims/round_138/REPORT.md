# Head coach: R137 captured prices but never built a scoring model

R137's twelve rungs were priced, but the two midpoint nudges were arbitrary, its projected minutes were stale and no game had settled. That is not evidence of an edge. This round built a transparent 100,000-draw scoring prototype and froze its output against new native asks. It still has stale minutes, unestimated dependence and only one game. Next drill: obtain same-day authenticated player status and minutes for many games, fit and freeze a real correlated minutes/usage model, then grade a new multi-date cohort against executable prices. Do not mistake a forecast-minus-ask gap for a win.

**Verdict: NEEDS_FORWARD_DATA.** Confidence is high in retained quote arithmetic and deterministic simulation replay, low in these uncalibrated forecasts, and unknown in any market edge. Nothing is promoted. The [preregistration](PREREG.md) was locally committed as `d60133208` before capture; the [capture implementation](capture.py) was committed as `9dcabe22a` before capture. One two-sided test is planned, **zero outcome tests have run**; no confidence interval, p-value or BH/BY q-value is estimable.

## What was frozen

At **11:38:28–11:38:39 PM PT Nov 30**, public GETs returned eight eligible Dec 1 scheduled games. Five of eight matched a points event, and one produced eligible player/source matches. The [cohort](summary.json) contains **12 YES point-rung contracts on one game**, each with a captured YES and NO ask and displayed size ≥2 contracts. There were three event-match failures and four matched games with zero eligible rungs. All 12 player projected-minute inputs came from **6:11 PM PT Nov 29**, approximately 29.5 hours before capture, and are not Dec 1 injury or lineup confirmation. Eligibility matched names and team nicknames, but identity and settlement rules were not independently authenticated. Prior reports already exposed this slate and many of these same contracts; this is a new time-stamped capture, not a blind independent slate.

The model uses each matched player's 2025–26 regular-season points per recorded minute, the stale projected minutes, a normal minute shock, independent gamma scoring-rate shock, Poisson scoring, and a shared game pace shock. Each point probability has **100,000 draws**; the largest displayed binomial Monte Carlo standard error is **0.158 percentage points**, conditional on the simulated model. Monte Carlo precision does not cover model error. The correlations, variance and minutes shocks are fixed assumptions, not learned or calibrated; the model excludes injury/DNP, lineup competition, overtime and game-line outcomes. It is a prototype, not the requested full calibrated minutes/usage/box-score simulator.

| NBA points YES contracts, same 12 legs | Mean |
|---|---:|
| Simulation / midpoint / YES ask | 61.81% / 55.88% / 58.92% |
| Fee-proxy screens | 6 YES, 2 NO |
| Those 8 still above fee proxy after +1¢ | 5 |
| Settled outcomes | 0 |

The eight screens are hypothetical, unvalidated selections; they are not picks or observed returns. In particular, stale input or a misspecified model can readily create apparent gaps. The quote ask and displayed size indicate a historical observation, not a fill or sustained availability. Fees use the preregistered unrounded proxy; venue rounding and execution remain unverified.

The compressed [receipt](receipt.json.gz) preserves public responses and source inputs. [Verification](verification.json) checks hashes, recorded orderbook arithmetic, timing, source membership, screen calculations and deterministic simulation replay. It does not independently reconstruct source aggregates, complete selection, identity, quote freshness, contractual void handling or actual execution. [grade.py](grade.py) refuses all outcome reads before **Dec 2, 10 AM PT**, requires committed unchanged cohort/receipt and verification, and requires final games and all markets. It reports binary and nonbinary/void results separately. Its one-game guard intentionally refuses clustered inference; this cohort cannot satisfy the preregistered 200-contract/30-game threshold. Its validation-fitted blend, when available, will be descriptive and overfit, not a prospective blend weight.

## Scoreboard and parlay readiness

| Sport / market | Newly priced / settled | Model vs ask log loss, Brier, calibration | Paper ROI at ask + fee / +1¢ |
|---|---:|---|---|
| NBA points | 12 / 0, one game | Pending | Pending; 8 screened, no assumed fills |
| NBA other props and game lines | 0 / 0 | Not measured | Not measured |
| Other sports and market types | Not assessed | Not measured | Not measured |

Newly settled 75–<85% / 85–<95% model legs: **0 / 0**. Captured YES forecasts include 3 / 1 in those buckets, respectively, but have no outcomes. Round-built 750x+ constructions / measured maker payouts / proven positive EV / settled / hits: **0 / 0 / 0 / 0 / 0**; full-day counts are unknown. Calibrated joint chance and actual payout-implied chance are unknown. Gross break-even is **0.133333% at 750x** and **0.100000% at 1000x**, before costs. The exposed historical Nov 13–15 mixed-sport selected sample (n=473; hit/model/ask 89.6%/79.8%/90.6%; model/ask LL .375/.313) is context, not validation of this model.

Original OPEN claim: a precisely simulated model can create apparently large fee-clearing gaps primarily because an old role forecast and old scoring rate are stale; falsify in either direction using independently authenticated fresh minutes, a prespecified paired stale-versus-fresh forward test, real saved asks and game-clustered outcomes. No evidence of a 99%-versus-50% edge was obtained.

Paper only; no bets, RFQs, orders, venue tickets or pushes. Protected services, frozen lists, existing preregistrations, real-bet files and sealed holdouts were not modified or inspected. Prior main-loop rounds were mechanically indexed and hashed in the pre-existing [round 802 film](../../../round_802/PRIOR_ROUND_REVIEW.md), not individually substantively audited in this round.
