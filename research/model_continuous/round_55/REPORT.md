# Round 55 — waiting for additional eligible settlements

The strongest counterargument is that this round provides no new evidence that the model beats Kalshi: it scored no new comparisons. The previous held-out results cover only two games and cannot establish an edge or certify a segment.

CURRENT 4 follows the unchanged [holdout preregistration](../holdout_2026-11-29/PREREG.md), first committed at 12:25:44 a.m. Pacific on November 29. This round's [preregistration](PREREG.md) preceded its event and settlement checks. The engine and configuration SHA-256 hashes match the frozen hashes.

The [schedule check](schedule_check.json) and [paper candidate audit](audit.json), completed at approximately 3:15 p.m. Pacific, found 48 final post-T0 games in the returned schedules: 40 men's college basketball, six NFL, one NBA and one NHL. Of these, 46 had no included paper candidates; the others were Minnesota–Chicago and Miami–Cleveland. All 62 Minnesota–Chicago sides were scored in round 48, and 80 Miami–Cleveland sides in round 53. This round checked the remaining 410 Miami–Cleveland candidate sides across 228 markets. The [saved status check](results.json) returned 372 sides as active, one closed, and 37 determined; none had a settlement timestamp, and none were finalized. These are statuses for sides, not unique markets. A final game or a determined market is not itself a settled Kalshi contract.

The source search covers the returned schedules and the existing included paper candidates, not every possible source or offered market. Round 47 identified 51 unique settled ticket-associated NFL sides without individual model or ask observation times; those remain untimed and excluded. That prior check is not a census, and this round did not independently recheck every ticket source. A recorded native ask is not a fill.

**This round: 0 exposed real-Kalshi comparisons scored, 0 new held-out OOS comparisons against recorded real Kalshi asks, and 0 models or policies promoted.** The earlier 62 NHL and 80 NBA comparisons are not counted again. No new Brier or log-loss score was calculated. CURRENT 4 remains OPEN / WAITING. No production changes, bets, orders, RFQs, spending, Firecrawl calls, or live database writes were made.

Next, recheck the remaining markets and other eligible games when their contracts settle; score only additional qualifying sides under the unchanged rule. Confidence is **high** in the counts scored and the recorded checks, and **moderate** in the completeness of the limited source search.

VERDICT_SUMMARY: WAITING for additional eligible settlements; 0 exposed real-Kalshi comparisons scored, 0 new held-out OOS comparisons, and 0 models or policies promoted; confidence: high.
