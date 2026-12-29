# Round 49 — waiting for additional held-out comparisons

The strongest counterargument is that this round gives no new evidence that the model beats Kalshi: it scored no new comparisons. Round 48's 62 sides came from one game and cannot establish an edge or certify a segment.

CURRENT 4 uses the unchanged [holdout preregistration](../holdout_2026-11-29/PREREG.md), first committed at 12:25:44 a.m. Pacific on November 29. This round's [preregistration](PREREG.md) was written before the check. The engine and configuration SHA-256 hashes match the freeze.

The [schedule check](schedule_check.json) returned six final post-T0 NFL games and Minnesota–Chicago final in the NHL; it returned no final NBA games. The college-basketball request timed out, so its current status was not checked. The [candidate audit](audit.json) found no included paper-candidate sides for those six NFL games. It found 62 sides for Minnesota–Chicago, all already scored in round 48, so none were counted again. Final game status alone does not establish contract settlement.

Round 47's [coverage check](../round_47/coverage_verified.json) found 51 unique settled ticket-associated NFL sides without per-leg probability or ask observation times; these remain untimed and excluded. That is not a census of all untimed sides. This round checked the existing included paper capture and relied on the earlier ticket audit; it did not exhaust every possible source or independently establish that no other eligible leg exists. A recorded ask is not a fill.

**This round: 0 exposed real-Kalshi comparisons scored, 0 new held-out OOS comparisons against recorded real Kalshi asks, and 0 models or policies promoted.** No new Brier or log-loss comparison was calculated. The 62 held-out comparisons from one game in round 48 are prior-round results, not additional round 49 comparisons. CURRENT 4 stays OPEN / WAITING for further eligible settlements. No production changes, bets, orders, RFQs, spending, Firecrawl calls or live database writes were made.

Next, check later final games and their settled contracts against the existing timestamped probability and same-side native ask records; score only new eligible legs under the frozen rule, separately for paper and ticket sources. Confidence is **high** in this round's zero scored and zero promoted counts; confidence in the completeness of the limited source search is **moderate**.

VERDICT_SUMMARY: WAITING for additional settlements; 0 exposed real-Kalshi comparisons scored, 0 new held-out OOS comparisons, and 0 models or policies promoted; confidence: high.
