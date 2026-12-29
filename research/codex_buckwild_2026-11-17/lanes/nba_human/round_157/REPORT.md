# Head coach: R156 protected the seal, but did not prepare a score

R156 correctly stopped a fifth open cohort. Its one-line status could not establish profitability or make a future settlement score trustworthy. This round drilled a narrow scorer boundary with invented inputs. Next, grade the existing cohorts at their original gates only after the required independent identity, terms, finality and settlement checks; do not mistake this software test for an economic result.

**Verdict: NEEDS_FORWARD_DATA.** Confidence is high for the six explicit synthetic examples, and unknown for the real cohorts. There are four open, frozen NBA cohorts and none can yet be scored under its original clock gate. This cycle opens **zero** new preregs, formally reports **four** existing preregs, scores **zero** economic tests, and promotes **nothing**. A waiting status is not a score or closure. The requested new `PREREG.md` was not created: the Dec 1 manager rule prohibits opening another lane prereg with two or more unscored frozen cohorts. No cohort was retired to evade that rule. The [coaching board](COACH_PROMPTS.md) contains 32 two-direction questions and three concrete drills; this round tests software behavior, not a human-factor coefficient.

## Synthetic scorer challenge

[The reproducible script](synthetic_r137.py) loads the existing R137 scorer's code and supplies fabricated pairs and fabricated market results only; it never opens frozen cohort files, authentic game results, databases or network endpoints. Six cases produced these outcomes:

| Invented case | Existing `score()` treatment | Standalone identity check |
|---|---|---|
| Distinct tickers, matching response tickers, compatible binary results | 1 binary pair | accepted |
| A lookup key points to a market whose internal ticker is different | 1 binary pair | rejected |
| The same ticker is supplied as both pair legs | 1 binary pair | rejected |
| Nonbinary result | 0; counted nonbinary/void | passes identity only |
| One market not final | 0; counted unsettled | passes identity only |
| Incompatible nested results | 0; counted nesting violation | passes identity only |

This demonstrates a limitation of the `score(pairs, markets)` function **at its input boundary**, not a confirmed real-data problem. Its existing `main()` builds the market dictionary using each response item's own ticker, so the invented lookup-key/internal-ticker mismatch is not shown to be reachable through that normal path. The duplicate-leg case would require a defective or corrupted input pair; this test did not examine whether such a pair exists. The separate synthetic identity function is not wired into the original grader and does not authenticate event mapping, rule compatibility, venue settlement, ESPN finality, pair nesting, prices or execution. Passing it is necessary for this narrow check, not sufficient to grade.

Before any R137 economic interpretation, independently bind each exact distinct ticker to the frozen pair, authenticate participant, event, thresholds and applicable terms, reconcile final venue outcomes with a normal final and preserve every missing, disputed or nonbinary result. The existing scorer's `score()` supplies three family aggregates rather than the six original directional slots and omits a date-cluster interval and stress interval. Its preset p/q values of 1 correctly reflect this cohort's inadequate date count but do not replace a complete original-protocol report. Its bootstrap may return an interval even for one game; do not present that as meaningful uncertainty. R137's original stress caps prices at 99¢ and is a protocol sensitivity, not proof that a full-cent worse quote is available. A post-gate scorer and independent audit still need to satisfy the original prereg in full.

## Four open studies — status, not scores

| Study | Frozen sample previously reported | Earliest gate PT | Status |
|---|---:|---|---|
| [R137 ladders](../round_137/PREREG.md) | 286 pairs, 8 games | Dec 2, 4:00 a.m. | WAITING; verify identities, semantics, finality and all venue settlements. |
| [R138 recovery](../round_138/PREREG.md) | 4 overlapping factor-side rows, 1 game | Dec 2, 1:30 a.m. | WAITING; verify finality, original rules and settlement. |
| [R139 previous script](../round_139/PREREG.md) | 8 factor-side rows, 4 games | Dec 2, 4:00 a.m. | WAITING; verify identity, historical overtime terms and settlement. |
| [R140 prior starter workload](../round_140/PREREG.md) | 5 games | Dec 2, 4:00 a.m. | WAITING; verify exact full-game rules, independent finality and settlement. |

The time gate is necessary, not sufficient. Follow the original six or twelve slots, both directions, actual attempted and scored counts, original BH/BY family, game/date clustering, fee proxy and respective +1¢ stress. Unknown or void results remain unresolved or separately counted. Their seven-day validation windows cannot individually meet the preregistered ten-date promotion gate. The separately sealed Dec 8–14 windows, the explicitly protected H_SPREAD and NFL QB/receiver pools, and the manager's named embargoed cohorts were not accessed. No effect size, economic CI or p-value was estimated in this synthetic drill.

## Scoreboard and long-ticket readiness

New eligible settled observations: **0**; model and ask log loss, calibration, ask-plus-fee ROI and stress ROI by sport and market for this round are **unknown**. The [previous selected NBA/NHL sport-by-market reference](../../../round_922/SCOREBOARD_ENTRY.md) contains 476 exposed sides, with model/ask log loss **0.39956 / 0.37802**, hit/model/ask **85.92% / 84.59% / 85.80%**, and hypothetical fee-proxy ROI **−0.80%**. It is selected, incomplete and historical, not fresh OOS evidence or verified fills. **Live-tier only, understates historical loss (−$2.8k lifetime).**

Round-built 750x+ paper constructions / authenticated maker payouts / proven positive EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Whole-day counts, calibrated joint probability and actual fill haircut are unknown. Gross pre-fee joint break-even is **0.133333% at 750x** and **0.100000% at 1000x**. No executable 99%-versus-50% opportunity was established.

The full read of every prior main-loop report was not completed; no exhaustive novelty claim is made. No bets, orders, RFQs, venue tickets, protected service changes or target-outcome access occurred.

VERDICT_SUMMARY: NEEDS_FORWARD_DATA; 4 formally reported waiting, 0 scored, 0 newly opened preregs, 0 promotions; six fabricated scorer cases only.
