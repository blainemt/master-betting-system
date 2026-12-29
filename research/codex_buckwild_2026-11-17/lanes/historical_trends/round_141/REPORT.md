# Head-coach review — round 140

Round 140 closed no economic tests and used its one Dec 2 collection attempt before the matched totals were present. That absence described one snapshot, not a failed betting hypothesis or day-long availability. Four frozen cohorts are waiting; another study would pile up more claims without learning whether the first four work. The next drill is to protect the seals, verify exact rules and settlement, and score the original asks when their windows mature.

**Verdict: NEEDS_FORWARD_DATA.** No priced games were newly settled or scored, no model change was promoted, and no new hypothesis was registered. This round prepared a descriptive offline grader, checked its arithmetic with fabricated inputs, and checked an existing NFL09 forecast horizon. Those actions demonstrate no betting edge. The [continuation record](PREREG.md) and [coaching board](COACH_PROMPTS.md) were committed as `f04ab1a4c` before the weather query. This is not a replacement preregistration.

## Existing cohort status

| Prior preregistration | Captured games as previously reported | Status |
|---|---:|---|
| [136: close-game totals](../round_136/REPORT.md) | 13 Dec 1; 0 in Dec 2 one-shot | Open; no outcomes inspected. Dec 3 remains available under the original once-per-date rule. |
| [137: mismatch totals](../round_137/REPORT.md) | 20 | Open; no outcomes inspected. |
| [138: early-clock totals](../round_138/REPORT.md) | 1 | Open; no outcomes inspected. |
| [139: heavy-favorite totals](../round_139/REPORT.md) | 14 | Open; no outcomes inspected. |

These cohorts overlap and cannot be added as independent samples. Each is sealed until noon PT Dec 5 **and** every selected contract settles. New preregs **0**, existing preregs formally reported **4**, actual economic/statistical tests this round **0**; no CI, effect size, p or q exists here. Each original pilot plans two directional comparisons and local BH/BY across two, but these one-to-three-date cohorts cannot meet the preregistered minimum 10-date inference gate. Wider adaptive multiplicity remains unknown. A formal status report is not a score or retirement.

## Grading readiness

[grade_offline.py](grade_offline.py) provides separate ask, normalized quote, and fixed plus/minus scenario log loss, Brier and hit-minus-forecast calibration, plus both sides' aggregate hypothetical returns at quoted ask with rounded per-contract fees and a recomputed +1¢ stress. It excludes stress prices at or above $1, requires a unique ticker and game and exact complete settlement set, separates binary forecast scores from nonbinary/void results, and takes supplied actual payouts in the economic calculation. This is descriptive only; it does not compute CIs, significance or BH/BY, authenticate evidence, prove execution, or derive a hypothetical void payout at the stressed price. For stressed void economics verify the correct payout for the stressed hypothetical purchase separately; don't treat the supplied original payout as an authenticated stressed payout. Complete settlement, contract identity, rules, overtime, source chronology and each payout must be independently checked before use.

Four [fabricated-input checks](test_grade_offline.py) passed for fee rounding, ratio ROI, stress exclusion, void separation, missing or duplicate cases, missing evidence and invalid payouts. The command-line gate refused nonexistent inputs before trying to read them. The `score()` function is importable for synthetic tests, so its embargo is enforced by the command-line entry point, not by a Python security boundary. No actual frozen cohort or settlement was loaded. The small tests establish arithmetic and selected safeguards only; independent evidence review remains required. The first attempted test command used a wrong relative working path and failed before writing files; rerunning from the correct directory passed.

## NFL09 forward test

At **3:45:51 AM PT Dec 1**, fresh public NWS point/hourly responses were retrieved and SHA256-verified ([receipt](wind_check.json)). The forecast ended **3:00 PM PT Dec 7**, before the previously recorded Dallas at Seattle **5:15 PM PT Dec 7** kickoff. That schedule and roof were not freshly verified, and no exact kickoff forecast, native under ask, or eligible leg was captured. It is not valid to substitute an adjacent hour. Continue when the forecast spans the exact verified kickoff, with fresh roof and scheduled time, at least three hours lead, exact native ask and authenticated rules. The pre-existing ≥40 unique games and positive one-sided 90% lower confidence bound after fee and +1¢ remain unmet. No result about NFL09 profitability follows from a weather-horizon check.

## Scoreboard and next drill

The [round scoreboard](SCOREBOARD_ENTRY.md) reports no newly graded legs, unknown model-vs-ask log loss, calibration and ROI for NCAAB/NFL, and no round-built 750x+ tickets. It also records the exposed 473-leg mixed-sport reference, which is not this round's result. No day-wide ticket count, calibrated joint probability or actual combo fill was available. At 750x and 1000x, gross break-even probabilities are 0.133333% and 0.100000%, respectively, before fees; the actual model-to-fill gap is unknown.

For round 142: keep all four pilot outcomes sealed; use the existing R136 Dec 3 one-shot only at a sensible time after listings likely exist and before its 95-minute cutoff, with no retry. Once Dec 5 noon PT and full settlement both pass, independently obtain exact enrolled contracts' rules, settlement and official results; grade each unchanged cohort and report the planned metrics descriptively. Do not open a new cohort until the outstanding-cohort limit permits it. Keep the NFL09 weather/schedule/price check separate.

Five new Firecrawl trends and era tests, forecast-wind archive, public splits, MLB wind and sharp-close gap filling were not completed. Their requested shared catalog/credit-log edits fall outside this round's explicit write scope; no Firecrawl credits were spent. No [LIT→OURS] finding was confirmed. The 731 available main-loop REPORT files were read programmatically (path/content SHA256 `e3646469952aee6258937cdd0cd160f90ea944c5b42a85cb518969f89e200f03`), not individually critically reviewed. The shared scoreboard has this round’s appended entry; it was not committed because it also contains unrelated concurrent changes. The round-local scoreboard is committed. The shared playbook was not edited under the explicit round-only scope. No protected data or services were touched. Paper only; no bets, orders, RFQs or tickets; local commits only.
