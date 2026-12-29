# Head-coach review — round 145

Round 145 guarded the seals and exposed a missing kickoff-hour forecast, but another weather receipt did not produce a priced edge. The next drill is the grading path: preserve the original selections, establish exact terms and final payouts, and compare both directions with actual asks after release. A test harness cannot substitute for settled data.

**Verdict: NEEDS_FORWARD_DATA.** Four existing college studies are formally reported below; zero new economic studies, cohorts or tests were opened or scored, and no model or strategy was promoted. [Coaching](COACH_PROMPTS.md) and the [continuation protocol](PREREG.md) were committed locally as `3696b6957` before this round's audit. A status report is not a score or retirement.

| Existing study | Previously reported enrollment | Current status |
|---|---:|---|
| [R136 close-game totals](../round_136/REPORT.md) | 13 on Dec 1 ET; 0 on Dec 2 attempt | Sealed; Dec 3 ET one-shot remains unused. |
| [R137 mismatch totals](../round_137/REPORT.md) | 20 | Sealed. |
| [R138 early-clock totals](../round_138/REPORT.md) | 1 | Sealed. |
| [R139 heavy-favorite totals](../round_139/REPORT.md) | 14 | Sealed. |

Counts overlap and cannot be added as independent games. The unchanged gate for each is noon PT Dec 5 **and** all selected exact contracts final. No selections, outcomes or exact-contract settlement were inspected. Each pilot planned two two-sided comparisons; **m=0 economic tests this round**, so effects, p, BH/BY q, clustered intervals, calibration and ROI are unavailable. The pilots have at most three dates and cannot meet their 10-date inference gates even after release. Broader adaptive multiplicity is unknown.

## What the drill established

The [protocol matrix](AUDIT_MATRIX.md) distinguishes the original close-game, mismatch, early-tip and heavy-favorite selectors and spells out the original grading requirements. The normalized ask-based reference and fixed shifts are price-derived scenarios, not independent calibrated model forecasts. Original data, prices, exact rule wording, prior capture chronology and execution were **not authenticated** by this review.

The local [advisory gate](release_gate.py) and [synthetic checks](test_release_gate.py) passed **11 test methods**, including the exact time boundary, malformed timezone, absent or nonfinal contract, changed selection digest and missing proof. The checks also demonstrate a material limitation: invented IDs and caller-supplied assertions can satisfy the gate. It does not bind IDs to selection bytes, authenticate inputs, force callers to use it, or protect the R141 scorer's directly callable function. It cannot establish compliance or profitability. After the seal, independent evidence and a faithful selection replay are still required before any scoring. If finality cannot be checked without outcome exposure before all contracts are final, continue waiting.

NFL09 remains open under its existing rules: pregame forecast covering the outdoor kickoff received at least three hours before it, exact native under ask, >=40 eligible games and a positive one-sided 90% lower confidence bound after fees and +1¢. No new weather request, qualifying game, price, settlement or economic test was made this cycle. Forecasts, stadium exposure, true historical issuance and depth remain unresolved; repeated same-game horizon checks are not independent observations.

## Scoreboard and next drill

[Round scoreboard](SCOREBOARD_ENTRY.md): zero newly settled NCAAB and NFL legs; model versus ask log loss, calibration and paper ROI unknown. Zero round-built 750x+ constructions, authenticated maker payouts, proven positive-EV tickets, settled tickets or hits; full-day counts and model joint probabilities unknown. Gross breakeven is 0.133333% at 750x and 0.100000% at 1000x before costs.

On Dec 3 ET use R136's one remaining capture only under its original unchanged protocol. After Dec 5 noon PT and independent all-contract finality, reconstruct and authenticate all original cohorts and calculate descriptive results; do not tune on them. Separately pursue original NFL09 forecast/price custody. Neither the requested five sourced trends and mechanical tests nor an economic test were completed in this round: the sealed-cohort cap and the real-price-first override prohibit opening another economic study, and Firecrawl shared credit accounting and catalog edits fall outside this round's allowed write scope. No billed Firecrawl request was made and no finding is confirmed for the playbook. Five candidate blind spots and an original untested claim are recorded locally in [coaching](COACH_PROMPTS.md), since shared feature and playbook files are outside this round's authorized write paths.

A mechanical archive scan read 756 main-loop reports as bytes; it is not a critical review of each report. Paper only; no bets, orders, RFQs or tickets; no sealed outcome or protected service touched. One first test invocation failed due to a working-directory path error and missing `python` alias, before creating files; the corrected `python3 -B` run passed.
