# Head coach: a scorer without verified receipts cannot score an edge

Round 142 tested the arithmetic, but its input flags were assertions and its future cash-out capture remained unscheduled. That is not a survivor observation. Drill the source receipts, keep frame timing separate from run timing, and do not call missing data a zero. This round tests a small offline custody check and formally reports the existing frozen protocols. Next, capture their original slots if a suitable scheduler becomes available and grade only when all original finality and settlement conditions are met.

**NEEDS_FORWARD_DATA** for cash-out economics; **NOT_GO** for promoting a sell threshold or model. Confidence: high in the eight specified synthetic fixture outcomes; unknown in actual future bid availability, execution, settlement compatibility, calibrated joint probability and economic direction. The [preregistration](PREREG.md) and [coaching](COACH_PROMPTS.md) were committed as `7c49d21cf` before fixture execution. No new economic prereg, cohort, market observations or outcome tests; no cohort retired.

## Existing preregs formally reported

| Study | Known pregame observations | Fixed survivor slot, Pacific | Status this round |
|---|---|---|---|
| [R138](../round_138/REPORT.md), NBA and NFL | Five NBA and two NFL combo books with no displayed YES bid; NBA whole-set skew exceeded the fixed 10-second gate | NBA Dec 1 7:00 PM; NFL Dec 6 4:30 PM | Future; previous report said unscheduled. NFL selections share early starts, making partial survival unlikely. |
| [R139](../round_139/REPORT.md), NBA | One previously exposed seven-leg combo book with no displayed YES bid | Dec 1 7:30 PM | Future; previous report said unscheduled. |
| [R140](../round_140/REPORT.md), NBA | 28 fixed frames, 160 successful pregame public reads, no displayed combo YES bids | Dec 1 7:30 PM | Future; previous report said unscheduled. |

At approximately 4:16 AM PT Dec 1, `at` and `crontab` were not available on PATH and the user systemd manager reported offline. We did not install another scheduler, launch a process that sleeps beyond the two-hour job limit, access the future slots or check settlement. No capture is claimed. These overlapping convenience samples are not independent, and lack of an observation is missing evidence, not a zero bid. R140's original family has **0/2** directional economic tests run (BH/BY planned m=2); its sale-minus-hold effect, 95% connected-game CI, p-values, q-values and 1¢ stress results are unknown. Planned but unrun p=1 is bookkeeping, not a measured result. No cohort is declared closed or scored merely by this report.

## Offline custody drill

The [receipt checker](receipt_check.py) recomputes hashes, verifies the exact expected ticker/endpoint multiset and requested URL, checks any supplied body ticker, rejects HTTP failures and reversed timestamps, recomputes frame span and separately reports run-start and frame-start offsets. It makes no network requests. The caller must independently supply the frozen expected roster, run and slot times; the code does not prove those inputs, source authenticity, price validity, depth, execution, finality, contract rule compatibility or a terminal outcome. A body without a ticker is not independently identified by the body. It is not a full R140 grader and imposes no new original-study exclusion.

All **8/8 fabricated cases** passed the specified checks: one internally consistent frame was accepted; seven single corruptions (digest, duplicate-for-missing endpoint, URL ticker, body ticker, HTTP status, reversed timestamp and declared skew) were rejected. In the accepted fixture the invented run began **2 seconds** after its slot, the frame began **30 seconds** after the slot and lasted **2 seconds**. This illustrates the distinction without making a claim about future observations. Command: `python3 -B test_receipt_check.py` from this directory. These are synthetic controls, not live-price results or effect estimates.

R140 still needs independent receipt and roster custody, native side and sized depth, timely capture under its original wording, confirmed winning and open selected legs, verified compatible void/refund rules, terminal combo payout, actual fee rounding and a separate independently frozen conditional joint forecast before a fair-value threshold can be evaluated. Its connected-game and date gates and independent validation remain unchanged. Model/ask Brier and log loss, calibration, ROI, optimal `k` and their CIs are **unknown**.

## Scoreboard

| Sport / market | New settled independent observations | Model / ask log loss and calibration | Paper ROI at actual ask + fee / adverse 1¢ |
|---|---:|---|---|
| NBA combo exit, game and prop constituents | 0 | Unknown; no frozen conditional forecast or final outcomes | Unknown; no qualified survivor bid or verified entry |
| NFL combo exit, spread and total constituents | 0 | Unknown | Unknown |
| Other sports / market types | Not assessed | Unknown | Unknown |

Exposed Nov 13–15 selected mixed-sport reference only: **473** legs, hit/model/ask **89.6% / 79.8% / 90.6%**, model/ask log loss **0.375 / 0.313**; not an independent result this round. New graded 75–<85% / 85–<95% legs: **0 / 0**. Round-built 750x+ paper tickets / priced maker payouts / demonstrated positive EV / settled / hits: **0 / 0 / 0 / 0 / 0**. Whole-day totals, joint probability, actual payout and fill haircut are unknown. Gross break-even before fees: **0.133333% at 750x**, **0.100000% at 1000x**.

**[OURS, OPEN]** An aggregate count of successful requests can hide a duplicated endpoint that replaces a required observation, falsely making a multi-leg frame appear complete. Falsifier: in a separately preregistered prospective custody study, independently verify the expected endpoint multiset and show no such discrepancy; the constructed example demonstrates possibility, not real-world frequency. The explicit lane-only scope prevents playbook and feature-universe edits. Paper only; no bets, orders, RFQs, tickets, account calls, protected-service edits, protected data writes or pushes.
