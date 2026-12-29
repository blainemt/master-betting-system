# Head coach: timing warnings do not grade a cash-out

Round 141 showed that an on-time run can reach later frames well after its start; it did not produce a timed survivor bid, a joint forecast or a sale-versus-hold score. R140 also lacks an automated survivor grader. Drill that scoring problem with strict, invented cases and preserve the existing decision windows. Next, capture the already-frozen slots if an authorized process actually runs on time, retain every omission and frame timestamp, and score only after the original settlement gates. Do not add another economic cohort while these remain unscored.

**NEEDS_FORWARD_DATA for cash-out economics; NOT_GO for any sell threshold or model promotion.** Confidence is high in the tested arithmetic under the stated proxy and fixture assumptions; unknown in real bid availability, execution, fee rounding, rule compatibility, conditional model calibration and the direction of the edge. The [preregistration](PREREG.md) and [coaching](COACH_PROMPTS.md) were committed as `d163b149e` before the synthetic tests. No new economic cohort or economic hypothesis family was opened and no cohort retired.

## Existing protocols formally reported

| Existing prereg | Published pregame evidence | Fixed slot, Pacific | Status |
|---|---|---|---|
| [R138](../round_138/REPORT.md), NBA and NFL | Five NBA and two NFL combo books had no displayed YES bids; NBA whole-set skew exceeded its 10-second gate | NBA Dec 1 7:00 PM; NFL Dec 6 4:30 PM | Both future; last reported unscheduled. NFL legs share an early start, making a partially settled survivor unlikely. |
| [R139](../round_139/REPORT.md), NBA | One previously exposed seven-leg combo had no displayed YES bid | Dec 1 7:30 PM | Future; last reported unscheduled. |
| [R140](../round_140/REPORT.md), NBA | 28 fixed frames, 160 successful pregame public reads; no displayed combo YES bids | Dec 1 7:30 PM | Future; last reported unscheduled. |

These overlapping convenience cohorts are not independent. No future slot, settlement or protected pool was read; scheduling state was not independently rechecked. An unscheduled or missed observation is missing, not a zero bid. Each original preregistration controls its own eligible sample, timing and analysis. None is scored or retired here. There are **0/2** R140 directional economic tests run, with actual sale-minus-hold effect, 95% game-clustered CI, p-values and BH/BY q-values **unknown**; its planned family remains **m=2** and unrun p=1 is bookkeeping, not evidence of a null. Fair remaining probability, model/market log loss, calibration, entry ROI and actual +1¢ stress are also unknown. A sized displayed bid is not a fill.

## A tested arithmetic core, not a completed real-data grader

The pure offline [scorer](scorer.py) accepts normalized records whose capture, finality, settlement rules and terminal outcome have already been independently verified. It rejects missing verification, losing or unknown selected legs, missing winning or open legs, nonbinary terminal outcomes, invalid or undersized quotes, duplicate tickers and invalid game identities. It calculates net sale less hold payout, a conditional cheapest-open-leg ceiling comparison, a one-cent adverse stress and optional entry-based ROI. The fee is the preregistered **unrounded proxy** `0.07 × P × (1−P)`. The component helper joins ticket game overlaps transitively. This component is not a receipt parser, settlement verifier, venue adapter, bootstrap or deployable cash-out rule; caller-provided flags do not establish evidence. It never issues requests or accesses the cohort.

Nine [fabricated tests](test_scorer.py) passed, including positive and negative net-sale cases, opposite-side price complement with preserved size, missing depth, invalid finality and a three-ticket transitive overlap. An initial stress fixture expected **0.045777** and failed; independent arithmetic gives `0.59 − 0.07×0.59×0.41 − 0.51 − 0.07×0.51×0.49 = 0.045574`. The erroneous expected value was corrected and all nine tests passed. These synthetic values are not observed market data or effect estimates. No game-cluster CI or p-value is claimed from them.

Before using this core on R140, a future round must independently parse the retained responses, check source hashes and per-frame timing, map native status/result and selected side, verify exchange void/refund compatibility and actual fee rounding, obtain terminal results only after the prescribed finality gate, and preserve all exclusions. It must implement the original seed-140 connected-game bootstrap and date sensitivity, apply m=2 BH/BY, and honor the original independent-validation gates; the core deliberately does none of that. Missing entry price leaves ROI unknown. A calibrated conditional joint forecast would additionally need its own predecision timestamp and independent validation.

## Scoreboard

| Sport / market | New settled independent observations | Model / ask log loss and calibration | Paper ROI at ask + fee / adverse 1¢ |
|---|---:|---|---|
| NBA combo exit, game and prop constituents | 0 | Unknown; no frozen conditional joint forecast | Unknown; no qualified survivor bid or verified entry |
| NFL combo exit, spread and total constituents | 0 | Unknown | Unknown |
| Other sports / market types | Not assessed | Unknown | Unknown |

The exposed Nov 13–15 selected mixed-sport reference remains **473 legs**, hit/model/ask **89.6% / 79.8% / 90.6%**, model/ask log loss **0.375 / 0.313**; this is not a new independent result. Newly graded 75–<85% / 85–<95% legs: **0 / 0**. This round's 750x+ paper tickets / priced maker payouts / demonstrated positive EV / settled / hits: **0 / 0 / 0 / 0 / 0**; day-wide totals, calibrated joint, actual payout and fill haircut are unknown. Gross break-even is **0.133333% at 750x** and **0.100000% at 1000x** before fees.

**[OURS, OPEN]** When many partially overlapping combo exits are analyzed as if independent, their apparent precision can be overstated even if no two compared endpoints share a game directly. Falsifier: a separately preregistered future sample with verified game identities and settlement in which connected-component clustered uncertainty is no wider than a correctly specified ticket-level independent analysis; the three-ticket mock demonstrates transitivity, not an empirical effect. The lane-only write restriction prevents playbook and feature-universe edits. Paper only; no bets, tickets, orders, RFQs, account requests, protected-service edits, protected data writes or pushes.
