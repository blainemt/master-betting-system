# Head-coach review — round 141

Round 141 built a useful calculator but graded no economic outcome. Its weather check stopped short of kickoff, and its grader cannot authenticate its inputs. Repeating either exercise would not prove an edge. This round's drill was to find the actual total-contract rules needed for a valid later score, check the existing forecast window, and keep the four open cohorts sealed. That is preparation, not a model breakthrough.

**Verdict: NEEDS_FORWARD_DATA.** Four open preregs are formally reported below; none was scored or retired. Zero new economic preregs were opened, zero statistical tests were run, and no model change was promoted. The [continuation record](PREREG.md) and [coach board](COACH_PROMPTS.md) were committed as `09a7b1393` before the public queries. This is not a new hypothesis or a replacement protocol.

| Prior cohort | Previously reported capture | Status |
|---|---:|---|
| [R136 close-game totals](../round_136/REPORT.md) | 13 Dec 1; 0 in the Dec 2 one-shot | Open, sealed; Dec 3 one-shot remains unused. |
| [R137 mismatch totals](../round_137/REPORT.md) | 20 | Open, sealed. |
| [R138 early-clock totals](../round_138/REPORT.md) | 1 | Open, sealed. |
| [R139 heavy-favorite totals](../round_139/REPORT.md) | 14 | Open, sealed. |

Cohorts overlap and the counts cannot be added as independent games. None may be scored until noon PT Dec 5 **and** all selected contracts settle. These one-to-three-date pilots cannot meet the preregistered 10-date inference gate. No ROI, effect size, CI, p-value, q-value or calibration estimate exists for this round. Each pilot's planned family is two two-sided log-loss comparisons with BH/BY across m=2; the broader adaptive search multiplicity is unknown. Do not confuse this status report with a score.

## Settlement drill

At 4:12 AM PT Dec 1, the public [series metadata](series_metadata.json) identified `KXNCAAMBTOTAL` and linked the [basketball totals terms](https://assets.kalshi.com/contract_terms/BASKETBALLTOTALS.pdf). The exact terms document retrieved then is [archived](basketball_totals_terms.pdf), with [receipt and hash](rules_receipt.json). The current series metadata is not evidence that every enrolled market used identical terms at capture; authenticate each selected contract's own terms and final settlement only after the seal.

The linked terms state that full-game totals normally include overtime, unless the particular time period excludes it, and that above/below are strict comparisons. Whole-number totals can create an equality issue; the R136 protocol already excludes them. For cancellations, prolonged delays and some incomplete games, the terms provide for settlement at a last fair price determined by the exchange, subject to exceptions for official finals and already-decided totals. They also say that post-game corrections do not affect the contract. The series page's event-specific rules may differ in wording from the generic terms; reconcile the actual event and applicable version rather than assuming these generic terms settle a conflict. A final score alone cannot authenticate a fair-price resolution or a payout. The R141 offline grader accepts supplied payouts and does not independently verify them; for a void, its stressed hypothetical payout also needs separate verification.

The source did **not** establish any enrolled market's identity, quote size, fill, settlement, original terms version, or official final. No enrolled ticker or outcome was queried in this drill.

## Existing NFL09 wind protocol

At **4:12 AM PT Dec 1**, a new NWS check ended at **4:00 PM PT Dec 7**, before the prior schedule's Dallas at Seattle kickoff at **5:15 PM PT**. [Weather receipt](wind_check.json) includes request and response times and hashes for the [point](nws_point.json) and [hourly forecast](nws_hourly.json). The prior schedule and outdoor venue were not freshly verified. There was no unique forecast for the kickoff hour, no quote request, no new priced leg and no economic result. An adjacent forecast is not a substitute. Recheck when the hourly window covers kickoff and reverify the schedule, outdoor status, lead time, exact native under ask, depth and rules. Repeated observations of the same game do not become independent games. NFL09's ≥40 distinct qualifying games and positive one-sided 90% lower confidence bound after fees and +1¢ remain unmet.

## Next drill and scoreboard

Use R136's existing Dec 3 ET one-shot only after listings are likely present, before the original 95-minute cutoff, and without retry. When Dec 5 noon PT **and** final settlement have passed, independently collect each original enrolled market's applicable terms and terminal payout alongside official result evidence; grade unchanged asks and fixed forecasts, including fee, +1¢, voids and the original inference gates. Do not add a cohort while two unscored cohorts remain open. Continue the separate wind capture if its timing and source gates permit.

The [local scoreboard](SCOREBOARD_ENTRY.md) records zero newly settled legs, unknown sport/market model-vs-ask loss, calibration and ROI, and zero round-built 750x+ tickets. At 750x and 1000x, gross break-even probabilities are 0.133333% and 0.100000% before fees; model joint probability, maker payout, fill haircut and EV are unknown.

Five new Firecrawl trends and mechanical era tests were not completed. The required credit accounting and shared catalog edits lie outside this round's explicitly authorized write scope; no Firecrawl credits were spent. Public historical splits, MLB wind and a verified free sharp-close archive remain open gaps; no [LIT→OURS] claim was confirmed. The shared playbook and feature universe were not modified because they fall outside the allowed round folder. The requested prior main-round reports were read programmatically: [736 files and digest](archive_coverage.json); that establishes file coverage, not an individual critical review of each report. No sealed outcomes, protected files, betting accounts or services were accessed or changed. Paper only; no bets, orders, RFQs or tickets; local commits only.
