# Head coach: R138 missed the target and left us blind

Round 138 found no target total markets, but threw away the unmatched identifiers needed to explain why. Its fixed shifts were not a trained team model and no game was graded. The next drill is to keep an event inventory, preserve real pregame side asks, and test both signs of a specific workload hypothesis without opening the protected season. This round recovered priced rungs for one eligible game; that fixes part of the coverage problem, not the model.

**Verdict: NEEDS_FORWARD_DATA.** Confidence is high in the saved-row arithmetic; the existence, direction and size of an economic edge are unknown. Nothing is promoted. [Coaching](COACH_PROMPTS.md) and the [protocol](PREREG.md) were committed as `85288e0ca`; [capture and tests](capture.py) were committed as `4149d7110` before the public requests. All dates below refer to the Eastern schedule unless specified.

## What the paper capture found

At **Dec 1, 2026 12:59:54–12:59:58 AM PT**, the GET-only schedule and market requests returned HTTP 200 and the Kalshi market response completed in one page. The 22 target games on Dec 1–3 included 8 with at least one team scheduled the preceding Eastern date. The retained event inventory identified **8 NBA total events, all Dec 1**, comprising 232 rungs; 203 belonged to 7 games with neither team in the previous-date schedule. The one exposed listed game was **Toronto at Houston**, whose prior-day schedule included Houston. Its **29 rungs** passed the preset quote and pregame checks; all had one exposed team, so no two-exposed-team game was captured. Of the 7 additional exposed scheduled games on Dec 2, no target-date total event was returned in this open-market sweep. This explains R138's zero matching Dec 2–3 rows at the time of this later capture: those dates were absent from the retained inventory. It does not prove no contracts existed earlier, were listed later, or were available through another status or series.

The fresh hypothesis was that each team's previous-day scheduled game could shift total-rung YES log odds by either −0.08 or +0.08. These are arbitrary, untrained **market-anchored scenarios**, not calibrated team-model probabilities. Real scheduled participation, actual rest, travel, injuries and minutes are not established. Both signs and both sides were frozen before quote capture. The four scenario-by-side **quote screens** were computed on the 29 rungs; each side's paper screen requires scenario probability above its native side ask plus the continuous fee proxy `0.07 × ask × (1−ask)`.

| Scenario / side | Mean scenario % | Mean side ask | Screens after fee | Screens after fee and +1¢ |
|---|---:|---:|---:|---:|
| −0.08 / YES | 44.14% | 48.90¢ | 0 / 29 | 0 / 29 |
| −0.08 / NO | 55.86% | 58.03¢ | 0 / 29 | 0 / 29 |
| +0.08 / YES | 46.72% | 48.90¢ | 0 / 29 | 0 / 29 |
| +0.08 / NO | 53.28% | 58.03¢ | 0 / 29 | 0 / 29 |

These rungs share one physical game; 29 is not 29 independent games. The closest hypothetical edge was **−0.249¢ per contract** (+0.08 / YES), before the +1¢ stress. No forecast accuracy, causal workload effect, successful trade or ROI follows from these comparisons. The YES ask-size field was present on all 29, but native NO ask-size was absent on all 29. All 29 `updated_time` values were about **5.21 hours** before capture; the field's meaning for current quote freshness is not verified. Sizes, executable side depth, quote timing, actual fees and settlement rules were not authenticated. Displayed prices are not fills.

The [compact cohort](cohort.json) preserves source timestamps and hashes, schedule identities, event inventory, quote fields and scenarios; it excludes results. Inventory omits reserved Dec 4+ event identifiers even though the preregistered inventory sentence said all returned events: this conservative restriction preserves the sealed-period rule, so the inventory's scope is through Dec 3 only. Response bodies were not retained, so hashes alone do not independently verify their contents. [Independent saved-row checks](verification.json) reproduced the 29 arithmetic results, native asks, pregame gate and protocol/code hashes. Three synthetic tests passed, including alias/date matching, a two-team exposure fixture, complementary probabilities and the time gate. These checks do not authenticate source semantics, exhaustive matching, depth, liquidity or settlement.

## OOS scoreboard and next drill

| Sport / market | Forward rows / games graded | Model vs market log loss, Brier, calibration | Paper ROI at ask + fee / +1¢ |
|---|---:|---|---|
| NBA total, YES and NO | 29 / 0 | Unknown; scenarios are not trained forecasts | Unknown / unknown |
| NBA moneyline, spread, team total | 0 newly evaluated | Unknown | Unknown |
| Other sports | Not evaluated | Unknown | Unknown |

Four quote-screen scenarios were run. **Zero of four planned settlement inference tests were run**: hit rates, effect sizes, CIs, p-values and BH/BY q-values are unavailable. A local four-test correction would not account for the much wider adaptive search. The selected Nov 13–15 mixed-sport reference, n=473, has model/ask log loss **0.375/0.313** and hit/model/ask **89.6%/79.8%/90.6%**; it is not a result for this NBA cohort. New independently graded model legs in both the 75–<85% and 85–<95% ranges: **0**. Round-built 750x+ paper constructs / authenticated maker payouts / proven positive EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Whole-day counts, calibrated joint chances and fill haircut remain unknown. Gross joint break-even is **0.133333% at 750x** and **0.100000% at 1000x**, before costs.

Next, separately preregister a genuinely forward multi-date capture with enough listed games and explicit fresh quote/side-size custody; build a team-level model from timestamp-safe team form, actual workload, confirmed injuries and book consensus rather than arbitrary shifts. Validate the two-team exposure with real priced games. Respect the standing sealed-season rule: no grading until separately authorized, and never open the named held-out sets. The autonomous all-market watch and trained team model remain unfinished. No bet, order, RFQ or venue ticket was placed; no protected service or frozen data was changed.
