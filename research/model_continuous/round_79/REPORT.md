# Round 79 — waiting for additional finalized markets

The strongest counterargument is that this check covers only included paper candidates in the returned schedules, not every Kalshi market or every possible source. Markets can finalize after the check, so zero new scores is not evidence that the model beats or loses to the ask.

**WAITING; CURRENT 4 remains OPEN; confidence: high** in the checked counts and scope. The [round preregistration](PREREG.md) continued the unchanged [November 29 holdout](../holdout_2026-11-29/PREREG.md). The rule was frozen at 12:25:44 a.m. Pacific on November 29, and the production code and configuration hashes match that freeze. The paper forecast files checked against their seal.

At approximately 4:33 p.m. Pacific, the [schedule](schedule_check.json), [candidate audit](audit.json), and [prior-cohort comparison](absence_verification.json) identified 2,409 included paper candidate sides in checked final games. Of these, 2,257 had already been scored, leaving 152 previously unscored sides, all from Phoenix at Utah. All 83 requested distinct Kalshi tickers returned. The [market check](results.json) found 118 sides active, 15 inactive, and 19 determined but not finalized. None qualified for scoring at that check. A determined result was not treated as a finalized settlement. The independent [verification](verification.json) checked set accounting and found no scored sides to re-request; it did not independently re-request the 83 excluded tickers.

There were **0 new held-out OOS comparisons** against recorded real Kalshi asks, **0 exposed comparisons**, and **0 models or policies promoted**. Ticket-associated sides were not independently rescored; the 51 untimed NFL ticket sides identified in round 47 remain excluded. The returned college basketball schedule had 50 events and may be incomplete. A recorded ask is not a fill. No performance or certification conclusion can be drawn from this round.

Recheck remaining candidates after finalization under the same rule, excluding all previously scored ticker-side pairs. No production changes, bets, orders, RFQs, spending, Firecrawl calls, or live database writes were made.

VERDICT_SUMMARY: WAITING for this round; 0 exposed real-Kalshi comparisons scored, 0 new held-out OOS comparisons, and 0 models or policies promoted; confidence: high.
