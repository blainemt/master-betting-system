# Protected *PROT "pre-tipoff fair price" resolutions are graded as void: would-be misses drop out of *PROT hit rates

Pass 181, 2026-12-26 3:45 PM PT. Blindspots.

## Claim
`scripts/results_grading/append_leg_grades.py` maps `result == "scalar"` -> `void` and `ticket_won()` drops voids. For *PROT markets a scalar result has two very different causes: (a) Cancelled / never entered (a true void), and (b) the protection clause: the player entered in the first half, did not return after halftime, and did NOT reach the line, so the contract settles at the pre-tip fair price. Case (b) is, by the rule text, conditional on missing the line. Grading it as void removes a would-be miss from hit-rate denominators and makes a ticket "won" in the grader if every other leg hit, regardless of how Kalshi actually pays a combo with a fractionally-settled leg. `settlement_value` is `None` on these legs, so the fair price paid is not recorded anywhere in leg_grades.

## Evidence
Rule text (live public GET, `KXNBAREBPROT-26DEC26INDUTA-UTAKGEORGE3-2`, rules_secondary): "If the individual player enters the game during the first half of the game but does not enter the game after the conclusion of the first half ... this Contract resolves to the fair price prior to the opening tip of the game unless the player records the required number of rebounds."

Unique *PROT voids in the latest leg_grades rows: 14. 9 of them carry `expiration_value` "... protected pre-tipoff/pre-kickoff fair price" (e.g. `KXNBAREBPROT-26DEC21PORBKN-PORJMORANT1-2` "1 rebounds", `KXNBAPTSPROT-26DEC23GSWLAC-LACDGARLAND10-10` "2 points", 4 Amon-Ra St. Brown DET@MIN Dec 20 legs, "3 receptions" / "34 receiving yards"); 5 are "Cancelled". *PROT void rate 35/1,844 graded leg-rows = 1.9% vs non-PROT 105/16,439 = 0.64%. 24 tickets carry a *PROT void; all 24 lost on other legs, so no settled example yet shows how Kalshi pays a combo whose only "non-hit" is a fair-price leg.

Effect on calibration (deduped *PROT YES legs): 0.90-0.95 bucket 84.77% hit excluding fair-price legs vs 83.08% counting the 4 fair-price legs as misses; 0.85-0.90 83.22% -> 82.67%. Small now, but it biases exactly the bucket Blaine's star-floor strategy stacks.

## Money at stake
Calibration bias ~0.5-1.7 pp on *PROT YES buckets, compounded over 99-126 legs per ticket. Ticket-level P&L in the grader: unknown until the first otherwise-winning ticket with a fair-price leg; a mis-graded 250x-1000x ticket would overstate P&L by up to the full payout. Cash P&L from Kalshi settlement rows (`revenue`) is unaffected.

## Confidence
High on the classification (code docstring line 13 plus the 9 expiration_value strings). Unknown on combo payout semantics.

## Concrete test
1. Results & Grading / Bugs: add outcome `prot_fair` (distinct from `void`) when `expiration_value` contains "protected pre-" and store the leg's `settlement_value_dollars` from the market GET; re-emit leg_grades for the 24 affected tickets. Assert 9 legs reclassify, 5 Cancelled stay void.
2. In hit-rate tables report *PROT both ways (fair-price as miss / excluded).
3. Read the combo (`KXMVECROSSCATEGORY`) market rules or the first such settlement row and record how a fractional leg enters the combo payout; until then `ticket_won()` must return None, not True, for a ticket whose only non-hits are `prot_fair` legs.

## Responsible
Results & Grading (owner of append_leg_grades.py), Bugs (code fix), Model Researcher (re-run *PROT calibration after reclassification).
