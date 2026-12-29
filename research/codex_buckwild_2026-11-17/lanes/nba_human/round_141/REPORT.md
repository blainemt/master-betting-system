# Head coach: custody is not an edge, and the next score must be safer

Round 140 got five sized native NBA total books and froze speculative forecasts before the games, but it did not score a single outcome or establish profitability. Its grader's generic ESPN `completed` check can admit an abnormal completion if the venue has a binary result. Drill normal-final and settlement agreement before treating its future score as evidence. Do not open another cohort while four recent lane cohorts are still awaiting settlement.

**Verdict: NEEDS_FORWARD_DATA. Confidence in an economic edge: unknown.** This round opened **zero** new preregistrations, scored **zero** directional outcome tests and promoted **nothing**. R137–R140 each have a frozen Dec 1 cohort with outcome tests still pending. The Dec 1 3:09 AM PT manager instruction prohibits another lane preregistration while at least two cohorts remain unscored. A status report, a price audit, and synthetic checks are not counted as closing or scoring a preregistration. Retiring a usable cohort merely to open a new one would waste evidence; none was retired.

## Work on the existing preregistered test

R140's [preregistration](../round_140/PREREG.md) was committed at 3:01 AM PT and its [cohort](../round_140/cohort.json) at 3:05 AM PT on Dec 1, before the scheduled games. Its 12 prespecified slots include six economic side tests and six model-shift tests. At the time of this report, no eligible target result is scored: effect sizes, confidence intervals, multiplicity-adjusted probabilities, calibration, and ROI remain unknown. No result from the holdout was accessed.

A separate [offline audit](audit_r140.py) checked all **259** response-body SHA-256 hashes and reconstructed eligible priced total rungs from the frozen pregame event metadata and books. It found **29 eligible rungs for each of five selected games**, and reproduced all **5/5** selected tickers, both asks, both displayed depths, and their book hashes. The output is [audit_results.json](audit_results.json). This checks the prescribed nearest-50-cent selection within the recorded event, not the completeness of the source schedule or all exclusion decisions, clock synchronization, actual fill, or future settlement. It is a verification of a selection rule, not an economic or prediction test.

The R140 grader's `binary` condition requires venue final binary result and `completed is True`, but does not require ESPN `STATUS_FINAL`, check the actual final score against the half-point threshold, or explicitly verify that the result agrees with that score. An abnormal completed ESPN status would pass that particular condition if the other fields also passed; no claim is made that this happened in any actual game. The separate validator checks normal final status, game and market IDs, scores against the frozen threshold, venue outcome and stored binary grade. Four synthetic guard checks passed: normal final accepted; completed-but-canceled, missing score, and score/venue disagreement rejected. They do not validate the live responses, fee accounting, exact settlement rules, or all grader arithmetic. The original grader and frozen cohort were not modified.

R140's existing embargo refused an outcome query before **Dec 2, 4:00 AM PT** (12:00 UTC), and the new offline validator independently refuses to open a grade file before that instant. After the gate, run the original R140 grader only under its preregistration, then supply its new local grade artifact to:

```bash
python3 -B research/codex_buckwild_2026-11-17/lanes/nba_human/round_141/audit_r140.py --grade /path/to/grade.json.gz
```

A flag requires investigating the original receipts and retaining affected cases as unresolved, not silently changing outcomes. Audit the actual responses, all fee and inference calculations, canceled/void counts, and window rules before reporting results. Do not access the Dec 8–14 sealed holdout. R138 has a separate earliest gate of Dec 2, 1:30 AM PT; R139 and R140 gates are Dec 2, 4:00 AM PT. Each still needs the applicable finality checks. R137 also remains unscored; follow its own preregistration and gate.

## Scoreboard and next drill

| Sport / market | New settled | Model / ask log loss and calibration | Paper ROI at ask + fee / +1¢ |
|---|---:|---|---|
| NBA full-game total, R140 | 0 of 5 | Unknown / unknown | Unknown / unknown |
| NBA winner, R138–139 | 0 newly graded | Unknown / unknown | Unknown / unknown |
| NBA spread, player props, other sports | Not newly tested | Unknown | Unknown |

Previously exposed selected mixed-sport Nov 13–15 legs: n=473, model/ask log loss about .375/.313 and hit/model/ask 89.6%/79.8%/90.6%; this is background, not fresh OOS proof. R140's ±3-point candidate forecasts are hypotheses, not calibrated probabilities. No ROI or interval can be computed before binary eligible settlements, and overlapping sides are not independent games.

Round-built paper 750x+ constructs / authenticated combo payouts / independently positive-EV constructs / newly settled / hits: **0 / 0 / 0 / 0 / 0**; day-wide counts are unknown. Gross joint break-even is **0.133333% at 750x**, **0.100000% at 1000x**. Calibrated joint chance, actual fill and haircut remain unknown. No bet, order, RFQ or venue ticket was made.

Next: after each embargo, grade the existing cohorts, review real raw outcomes and settle discrepancies, report every fixed slot with game/date clusters and the originally registered correction. Keep the lane cap until a cohort is genuinely scored or independently justified for retirement; use more separate pre-outcome dates only when the close-as-many-as-open rule permits. Fixing this status guard supports honest scoring, but it is not itself evidence that workload beats the market.
