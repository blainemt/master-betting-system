# Head coach — a careful grader cannot rescue an impossible validation gate

Round 143 exposed synthetic finality and identity weaknesses, but did not ask whether the study could ever satisfy its own validation minimum. R139 requires at least **10 distinct PT dates** in a validation window of **December 10–17, inclusive: eight PT dates**. Even unlimited eligible games cannot meet that requirement. Do not quietly widen the dates or lower the threshold. Drill next: after the pilot's independent time and source gates, score its descriptive results under the original protocol; plan a separately preregistered prospective study only when the lane's open-cohort limit permits. It needs at least ten validation dates, real Kalshi asks, and a genuinely sealed later holdout.

**Verdict: NEEDS_FORWARD_DATA; R139's original validation/GO gate is structurally unattainable as written.** Confidence in that arithmetic is high; the sign and size of any market mispricing remain unknown. There is no edge, profit, calibration, or model promotion. This finding is a design constraint, not a result for or against the early-tip hypothesis. The [coaching](COACH_PROMPTS.md) and [implementation protocol](PREREG.md) were committed as `d48061d62` before the check. No new economic prereg or cohort was opened; two existing studies are formally reported here, not scored or retired.

## Calendar test and next action

The [original R139 preregistration](../round_139/PREREG.md) fixes Dec 10–17 **PT** for validation and requires at least 30 distinct settled games across at least 10 PT dates. The [check](calendar_check.py) verifies those exact phrases, enumerates the dates, and independently computes the inclusive difference; [output](calendar_check.json) shows **8 dates by both methods**, a minimum shortfall of **2 dates**. The check initially failed closed on a misquoted search string; the script was corrected to the exact original text and rerun. No target observations or outcomes were examined. The separate question of whether 30 games might be available is irrelevant to this date ceiling. The check did not exhaustively audit every possible ambiguity in other protocol terms; its conclusion assumes the explicit PT validation window and 10-date minimum mean what they say.

The Dec 1 ET four-game pilot is explicitly excluded from validation, and there is no registered exception adding dates outside the validation window. R139 permits descriptive pilot scoring after **noon PT Dec 2**, all games and exact venue contracts have finalized, and the original timing, identity, rules, settlement and custody checks pass. Round 143's synthetic counterexamples mean the old grader alone is insufficient. Even a positive pilot cannot repair the impossible original validation gate or qualify as an independent promotion. A separate future study must commit its own feasible calendar and design before observing its target outcomes; it cannot retroactively repair this prereg.

The original four planned statistical slots remain **0/4 scored**. BY and BH values, 95% confidence intervals, effect sizes, hit rate, model-versus-ask log loss, Brier, calibration, net paper ROI and +1¢ stress are **unknown**, not zero. R139's ±0.10 scenarios are market-derived assumptions, not independently trained model probabilities. The deterministic calendar check is one non-statistical check; multiplicity correction does not apply to it.

## Formal status of existing studies

- **R139, CBB full-game totals: WAITING / design gate impossible.** Four pilot books are frozen; zero outcomes read here. The excluded pilot, later date splits, original multiplicity, game/date clustering, fee `0.07*P*(1-P)`, +1¢ stress, source checks and holdout seal all remain unchanged. Later discovery and validation were not automatically captured. Holdout Dec 18–24 remains closed until at least noon PT Dec 28 and the other original prerequisites.
- **R135/R136, NHL full-game totals: WAITING / source-blocked.** Nine previously exposed discovery contracts lack the required authenticated exact venue settlement and independent actual puck-drop evidence. Both directional economic slots remain unscored; no economic CI or q-value is estimable. The original 20-date minimum remains binding. No repeated blocked retrieval or outcome read was made. Parent Firecrawl Nov 25–Dec 21 forward data remain sealed until Dec 22.

## Market scoreboard and tickets

| Sport / market | New settled independent legs | Model / ask log loss and calibration | Paper ROI at ask + fee / +1¢ |
|---|---:|---|---|
| CBB early-tip totals R139 | 0 | Unknown; scenarios market-derived | Unknown / unknown |
| NHL totals R135/R136 | 0 | Unknown; no independent model | Unknown / unknown |
| NFL, CFB, NBA and other markets | Not assessed | Unknown | Unknown |

Prior exposed, selected Nov 13–15 mixed-sport reference: **n=473**, model/ask log loss **0.375/0.313**, hit/model/ask **89.6%/79.8%/90.6%**. This is not a new OOS result or a sport-specific score; do not infer ROI. New 750x+ constructions / authenticated maker prices / proven positive EV / settled / hits: **0 / 0 / 0 / 0 / 0**. Whole-day ticket counts, calibrated joint chance, payout-implied chance for a real quote and fill haircut are unknown. Gross break-even before costs is **0.133333% at 750x** and **0.100000% at 1000x**.

**Original proposed claim [OURS, OPEN, untested]:** A schedule-based CBB total adjustment could change sign when both teams' pregame travel clocks shift in the same direction versus opposite directions. Falsifier: a new prospectively fixed, sized-ask and terminal-settlement cohort with feasible date splits finds no replicable interaction or a sign reversal, with game/date clustering, all tested signs in BY, fee and +1¢ stress. This is a proposal, not an observed effect; novelty across other lanes is unknown.

For background, 745 accessible direct main-loop reports were read as bytes (ordered path/NUL/content/NUL SHA-256 `00dd09b210144d9bf9c9b67c40b23f48b477f49cadda876c7ac6c7227a327958`), not individually reanalyzed. No bets, orders, RFQs, venue tickets, Firecrawl credits, network requests, target settlements, protected holdouts, frozen-list edits, protected-process changes, deletes or pushes. Shared scoreboard contained other lanes' uncommitted changes; this round's entry is also saved locally and no unrelated changes are committed.
