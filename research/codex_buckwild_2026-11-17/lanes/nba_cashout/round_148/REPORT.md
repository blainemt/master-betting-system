# Head coach: round 147 closed a missing calendar, not the cash-out question

Round 147 correctly refused to turn 11 absent R6 receipts into 11 empty books, but it left the next frozen observations unscheduled and without a conditional forecast. A receipt that looks complete can still hide duplicated identities, invalid body hashes or a frame outside the time limit. This round built a fail-closed consistency screen for that narrow problem. The next drill is to actually capture the original slots on time, then verify selected-side finality, depth, settlement and a separately issued conditional joint before scoring sale versus hold. A clean screen alone proves none of those things.

**Verdict: NEEDS_FORWARD_DATA on NBA and NFL sell-versus-hold; NOT_GO for a cash-out threshold or model promotion.** Confidence is high in the 17 synthetic test outcomes and low/unknown for real-market generalization; no actual future slot was inspected. [Coaching](COACH_PROMPTS.md) and [pre-analysis plan](PREREG.md) were committed as `164145164` before the synthetic tests. They open **zero** economic cohorts. No qualifying new price or outcome was scored: economic effect, confidence interval, p-value, BH/BY q-value, calibration, ROI, stressed ROI and threshold `k` are unknown, not zero. These are not completed real-price economic tests.

## Original frozen studies: formal status

| Study | Scheduled observation, Pacific | Status |
|---|---|---|
| [R138](../round_138/PREREG.md), NBA | Dec 1, 7:00 PM | Future; not graded or retired |
| [R138](../round_138/PREREG.md), NFL | Dec 6, 4:30 PM | Future; not graded or retired |
| [R139](../round_139/PREREG.md), NBA | Dec 1, 7:30 PM | Future; not graded or retired |
| [R140](../round_140/PREREG.md), NBA | Dec 1, 7:30 PM | Future; not graded or retired |

R139's single combo is also in R140; do not count them as independent replications. The R138 NBA pregame whole-set read exceeded its 10-second limit; its NFL legs share early starts, so partial-finality eligibility at the fixed late slot is uncertain. The last published checks found no combo YES bids in R138's 5 NBA and 2 NFL baseline books, and none in R140's 28 baseline books. These were previously exposed convenience samples, not the future survivor results or evidence of no future/private liquidity. The [R146 handoff](../round_146/README.md) was not scheduled at its last check. This round did not install or start a scheduler and did not check every possible runner. Running the R144 and R146 copies together would risk duplicate collection. Their sequential 7:30 PM observers can also cause the second to miss. Report misses, never backfill, and apply each original protocol's gates.

The existing planned test families remain R138 m=2 across sports and R139/R140 m=2 directional tests each, with unrun p=1 according to their original plans. **0** of these economic tests ran this round. The original game-connected and date-cluster procedures, unrounded `0.07*P*(1-P)` fee proxy and adverse 1-cent entry/sale stress cannot yield figures without qualifying prices and outcomes. Displayed quotes are not fills, local hashes do not authenticate the source or clock, and rounding and settlement/void rules remain unverified.

## What was built and tested

[receipt_gate.py](receipt_gate.py) accepts a caller-supplied expected ticker/endpoint multiset, raw saved response receipts and a frame limit. It rejects mismatched multiplicities, missing or erroneous HTTP bodies, non-200 status, bad base64 or hashes, malformed/naive/reversed time intervals, and a span above the supplied limit. It never calls a network or venue, reads data automatically, chooses a roster, or computes economics. An exact 10-second boundary passes; 10 seconds plus one microsecond fails. Its [17 synthetic tests](test_receipt_gate.py) passed, and a separate stdin smoke check confirmed that an empty received set fails with exit code 1. These checks do not validate quote units, depth, JSON semantics, original run-start windows, roster authenticity, selected sides, finality, void/refund compatibility, settlement, prices, independence or fill probability. In particular, the gate must be applied per the original study's actual frame rules; it is not a replacement grader and has not been used on prospective captures.

The test suite uses fixtures rather than real receipts, so it cannot establish that a real collector is scheduled, works within the time window, or yields a sale. No new model, fair-value estimate or conditional probability was issued. New cohort count **0**; formally reported existing studies **3**; economic comparisons **0**.

## Scoreboard

| Sport / market | New settled observations | Model versus ask log loss / calibration | Paper ROI at ask plus fee / adverse 1¢ |
|---|---:|---|---|
| NBA combo exits and game/prop legs | 0 | Unknown | Unknown / unknown |
| NFL combo exits and game/prop legs | 0 | Unknown | Unknown / unknown |
| Other sport / market types | Not assessed | Unknown | Unknown / unknown |

Previously exposed selected Nov 13–15 mixed-sport reference: **473 legs / 48 games**, hit/model/ask **89.6% / 79.8% / 90.6%**, model/ask log loss **0.375 / 0.313**. This is not new OOS evidence and cannot be split by sport here. Round-built ≥750x paper constructs / authenticated maker prices / proven positive EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Whole-day counts, actual payout-implied chance, haircut and calibrated model joint remain unknown. Before costs, 750x and 1000x need **0.133333%** and **0.100000%** joint success, respectively; no measured gap to those thresholds exists.

**[OURS, OPEN]** As request batches grow, a hidden duplicate can make a frame appear complete by count while silently omitting a selected leg; exact multiset checking should detect this failure mode. Falsifier: prospectively compare raw fixed-roster captures and the identity checker across independently witnessed slots and find no discrepancies, or a case the checker misses. Synthetic fixtures prove behavior only under their inputs, not the real-world frequency or an edge.

Paper only. No RFQs, bets, orders, tickets, authenticated calls, protected-service changes, sealed outcomes, frozen-list edits, or pushes. Playbook and feature-universe writes are outside the explicitly permitted round/shared-log paths.
