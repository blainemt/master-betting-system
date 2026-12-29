# Head coach: verify the contract before trusting the math

R146 reconciled the winner-study prices and identities but could not establish explicit historical overtime terms. That was useful custody work, not a market edge or a settled test. The next weak point was R137: 286 ladder pairs had been priced without an independent check of every pair's captured wording and schedule match. This round drilled that weakness, without opening target outcomes.

**Verdict: NEEDS_FORWARD_DATA.** The pregame audit found internally consistent threshold wording, paired rules and batch-request timing for all 286 recorded pairs. Five spread pairs use a team label that our literal schedule-name check cannot match. They belong to one game, and the captured `LAC` ticker and ESPN team ID 12 / `LA Clippers` support a plausible alias for `Los Angeles C`; this is not independent authentication of that alias. Resolve it before treating those five pairs as authenticated. No settled economic test, new cohort, model promotion or proven executable edge resulted.

The [coaching board](COACH_PROMPTS.md) and [diagnostic plan](PREREG.md) were committed as `5eae72135` before running the audit. This cycle opens **zero** new economic preregs, scores **zero**, and formally reports **four** already-open studies. Reporting a waiting cohort is not scoring it. The lane's four frozen unscored cohorts and their outcome gates prohibit a new cohort or premature scoring under the current cap.

## The frozen price evidence

| Pregame check | Spreads | Totals | Player points |
|---|---:|---:|---:|
| Frozen pairs / physical games | 108 / 8 | 112 / 8 | 66 / 5 |
| Unique schedule/event, matching teams and scheduled start, pregame | 108 / 108 | 112 / 112 | 66 / 66 |
| Actor, title, threshold and primary-rule pattern consistent within pair | 108 / 108 | 112 / 112 | 66 / 66 |
| Exact primary wording after replacing only its own threshold; exact secondary wording | 108 / 108 | 112 / 112 | 66 / 66 |
| Same batch receipt includes both ticker books, request ≤5 seconds, receipt ≥60 minutes before start | 108 / 108 | 112 / 112 | 66 / 66 |
| Spread actor literally matches exactly one schedule team | 103 / 108 | Not applicable | Not applicable |
| Player ticker stems and displayed names match across pair | Not applicable | Not applicable | 66 / 66 |

The stronger rule-text check matters because the original screen replaced *every number* before comparing primary rules; doing that could conceal a difference in a date or other numeric term. Here no discrepancy remained when replacing only each contract's own threshold expression. The rule text is still archived market text, not independent evidence of the contemporaneous official rulebook. Exact primary/secondary equality within a pair does not prove all required participant, overtime, void, or settlement semantics. Player names and ticker stems do not independently establish roster membership or player identity. Schedule matching used the previous screen's aliases and unordered teams; it did not verify home/away placement.

All three frozen file links reproduced: books-to-metadata, screen-to-books, and books-to-screen-code. The [audit code](audit.py) and [per-pair findings](audit_results.json) include the source hashes and five unmatched-label details. The original capture retained parsed response bodies rather than exact original upstream bytes, so original body hashes cannot be re-created. The shared request time does not timestamp each book's last exchange update or prove that either price remained available; no actual fill is established. R137's separate prior verification of displayed depth and price arithmetic remains subject to those limits.

R137's original price screen found 0 positive conservative fee-adjusted bounds among 108 spread, 112 total and 66 points pairs, and 0 after its +1¢-per-leg stress. Those are existing quote-screen findings, not estimates of a middle probability or settled ROI. They assume compatible binary settlement and no execution slippage; even a negative minimum-payoff bound can have a positive expectation if the unmeasured middle probability is sufficiently large. Actual fees can differ from the unrounded `0.07 × p × (1 − p)` proxy. No new outcome confidence interval or p-value applies to the deterministic checks. The original six economic slots and their game/date clustering, BH/BY family and stress rule remain unchanged; zero settlement tests have been run.

## Existing studies, still sealed to outcomes

| Protocol | Frozen evidence | Earliest outcome gate, PT | Status |
|---|---|---|---|
| [R137 adjacent ladders](../round_137/PREREG.md) | 286 pairs, 8 physical games | Dec 2, 4:00 AM | WAITING; verify pair terms, player/alias identity and each venue settlement. |
| [R138 recovery and altitude](../round_138/PREREG.md) | 4 factor-side rows, 1 physical game | Dec 2, 1:30 AM | WAITING; confirm winner terms, finality and identity. |
| [R139 previous game script](../round_139/PREREG.md) | 8 factor-side rows, 4 physical games | Dec 2, 4:00 AM | WAITING; establish historical full-game/overtime terms and settlement. |
| [R140 starter workload](../round_140/PREREG.md) | 5 games | Dec 2, 4:00 AM | WAITING; verify full-game terms, normal finals and exact total settlements. |

Each gate is necessary but does not establish game or venue finality. Preserve every missing, void, canceled, disputed or nonbinary case, all original family slots and each study's fixed game/date sample and multiple-testing rules. The one-date frozen samples cannot satisfy the original ten-date inference gates. Do not access the Dec 8–14 holdout or separately named sealed cohorts.

## Scoreboard and parlay readiness

| Sport / market | New independently settled observations | Model / ask log loss and calibration | Paper ROI at ask + fee / +1¢ |
|---|---:|---|---|
| NBA spreads, totals, player points (R137) | 0 | Unknown / unknown | Unknown / unknown |
| NBA winners (R138–139) | 0 | Unknown / unknown | Unknown / unknown |
| NBA totals (R140) | 0 | Unknown / unknown | Unknown / unknown |
| Other sports / markets | Not assessed | Unknown | Unknown |

The previously exposed, selected Nov 13–15 mixed-sport reference remains 473 legs, model/ask log loss approximately .375/.313 and hit/model/ask 89.6%/79.8%/90.6%. It is neither a new OOS estimate nor a sport-specific result. Newly graded model 75–<85% / 85–<95% legs: **0 / 0**. Round-built 750x+ paper tickets, authenticated maker prices, settled tickets and hits: **0 / 0 / 0 / 0**; whole-day totals, calibrated joint chance and maker fill haircut are unknown. Gross break-even is **0.133333% at 750x** and **0.100000% at 1000x**; the model-to-break-even gap and actual-price EV are unknown. No 99%-versus-50% opportunity is established.

After the original gates, independently authenticate the Clippers alias and historical terms, then grade each eligible original cohort against venue final settlements with all voids and failures retained. Prioritize the scoring work rather than another pregame accounting round. This audit does not claim exhaustive hypothesis novelty across prior work. Shared playbook and feature-universe edits were outside the user's explicit lane scope; five candidate blind spots are recorded in the coaching board. Paper only; no bet, order, RFQ or ticket was placed, and no protected service or model was changed.

VERDICT_SUMMARY: NEEDS_FORWARD_DATA; 286 archived pregame pairs checked, five Los Angeles C actor labels unresolved under literal matching; four original cohorts reported waiting, zero economic scores, zero new economic preregs and zero promotions.
