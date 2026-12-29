# Head coach — an impossible validation gate and thin evidence are not progress

Round 144 correctly found that R139 demands 10 validation dates from an eight-date window, but this did not measure an edge or score a game. The lane has two frozen unscored cohorts, and neither is gradeable under its original gates today. We need more genuine priced forward evidence, but opening another cohort now would violate the lane cap. This round drills a practical question on the already-exposed CBB pilot: how large a probability shift would overcome its real displayed asks and fee proxy? Next, score the four-game pilot descriptively only after its original time, identity, venue settlement and custody gates, then address the two-cohort limit before registering an independently feasible study. Do not silently repair the R139 validation calendar.

**Verdict: NEEDS_FORWARD_DATA; no edge or model promotion.** Confidence is high in the conditional arithmetic, unknown in actual execution and true probabilities. [Coaching](COACH_PROMPTS.md) and the deterministic [protocol](PREREG.md) were committed as `1fdb7b38e` before calculating hurdles. This opens **zero new economic preregs or cohorts**, formally reports **two** existing studies, and scores **zero** economic tests. The new work is not a Firecrawl news signal or an OOS economic test.

## CBB early Eastern-clock totals: hurdle at the captured ask

The four R139 pilot books were captured before tip. Normalize their two-sided asks to obtain the preregistered market-derived baseline `q = YES ask / (YES ask + NO ask)`. The table gives the log-odds increase needed, separately for the purchased YES or NO side, to make expected binary-contract profit zero at the displayed ask plus `0.07 × ask × (1 − ask)`. A profitable assumption needs a **strictly larger** increase. The +1¢ columns recompute that fee at the stressed ask. A shift in log odds is not a percentage-point probability edge.

| Captured contract | YES / NO asks | YES hurdle | NO hurdle | YES / NO hurdle with +1¢ |
|---|---:|---:|---:|---:|
| Boston College–Georgia total | 52¢ / 50¢ | 0.11095 | 0.10925 | 0.15110 / 0.14930 |
| UNC Greensboro–VMI total | 52¢ / 49¢ | 0.09075 | 0.08940 | 0.13090 / 0.12945 |
| USI–West Georgia total | 48¢ / 54¢ | 0.10767 | 0.11279 | 0.14776 / 0.15316 |
| Vassar–Bryant total | 84¢ / 88¢ | 1.77649 | 2.01785 | 1.85291 / 2.11622 |

The last book is unusually wide; its normalized baseline is not a calibrated fair probability. The preregistered ±0.10 scenarios pass the fee hurdle in **one YES and one NO screen, both on UNC Greensboro–VMI**; neither passes after +1¢. These are opposing hypothetical forecasts, not independent predictions or earned profit. Positive displayed quantity does not establish a fill; binary payoff and unrounded fee are assumptions, and venue fee rounding and settlement terms remain to be verified. The calculations reproduce R139's original flags. [Code](hurdle.py) and [results](hurdles.json) retain all four inputs and thresholds. Four synthetic [unit tests](test_hurdle.py) pass, checking inverse odds, strict direction, stressed fee and price boundaries. They validate arithmetic, not book authenticity or settlement.

There are **0 newly run statistical tests**, so no new BH/BY correction is applicable. R139 still has four planned statistical slots, 0 scored; its original BH/BY family, game grouping and date-cluster bootstrap are unchanged. Effect sizes, 95% CIs, hit rate, economic ROI, +1¢ ROI, calibration, Brier and log loss remain unknown. No actual model probability was estimated.

## Formal reporting of open preregistrations

- **CBB R139: WAITING; GO gate structurally unattainable.** Four Dec 1 ET pilot books are frozen. The pilot can be graded only after **noon PT Dec 2** and all original exact-venue terminal settlement, timing, rules, game identity and custody conditions pass. R143 showed the earlier grader accepts certain invalid synthetic cases, so it cannot alone establish clearance. The pilot is excluded from validation; discovery Dec 2–9 PT and validation Dec 10–17 PT were not automatically captured. Eight validation dates cannot meet the registered 10-date minimum. The Dec 18–24 holdout remains sealed until at least noon PT Dec 28 and the other prerequisites. Do not widen the original window or change its gate.
- **NHL R135/R136: WAITING, source-blocked.** Nine previously exposed Nov 3 total books await authenticated exact binary venue settlements and independently supported actual puck-drop times under the recovery protocol. Earlier current-market lookups returned 403; that is not proof that historical records do not exist. Both directional tests remain unscored, and the one-day sample cannot meet the inference requirement of 20 dates. Do not repeat blocked requests unchanged. Parent Firecrawl forward Nov 25–Dec 21 stays sealed until Dec 22.

Neither study has been retired, and neither is proof for or against an economic edge. A future separately registered CBB study needs a feasible calendar, its own independently captured asks and outcomes, and the lane-cap condition satisfied first.

## Scoreboard and parlay readiness

| Sport / market | Newly settled independent legs | Model / ask log loss; calibration | Paper ROI at ask + fee / +1¢ |
|---|---:|---|---|
| CBB early-tip totals, R139 | 0 | Unknown; scenarios are untrained | Unknown / unknown |
| NHL totals, R135/R136 | 0 | Unknown; no independent model | Unknown / unknown |
| NFL, CFB, NBA and others | Not assessed | Unknown | Unknown |

Prior exposed selected Nov 13–15 mixed-sport reference: **473 legs**, model/ask log loss **0.375/0.313**, hit/model/ask **89.6%/79.8%/90.6%**. This is neither a new OOS score nor sport-specific evidence; ROI is unknown. New ≥750x paper constructs / authenticated maker prices / proven positive EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Whole-day ticket counts, calibrated joint, actual fill and haircut remain unknown. Before costs, 750x and 1000x need joint win probabilities of **0.133333% and 0.100000%**. No 99%-versus-50% opportunity is demonstrated.

**Original candidate [OURS, OPEN, untested]:** A CBB total's apparent news-driven opportunity may disappear faster in available depth than at the best displayed ask, with either order of disappearance possible. Falsify in a separately preregistered eligible forward cohort with first-observed team news, as-issued schedule and identity, synchronized price and size, both directions, native terminal settlement, game/date clusters, all tested directions in BY, fees and +1¢ stress. No novelty claim across lanes, and no new cohort was opened.

For background, 750 accessible direct main-loop reports were read as bytes, ordered path/NUL/content/NUL SHA-256 `d791bd0bc5be5cab5abf01af3ac9b4456c20118ed50560aeb21e0eb111d88e5c`; they were not individually reanalyzed. No target outcomes, held-out sets, bets, orders, RFQs, venue tickets, network calls, Firecrawl credits, protected processes, frozen lists, preregs, real-bet files, deletions or pushes were touched. Shared scoreboard had concurrent uncommitted changes; only this lane's files are committed.
