# Round 54 — waiting for additional held-out comparisons

The strongest counterargument is that this round adds no evidence that the model beats Kalshi: no new comparisons were scored. The earlier held-out sides came from just two games and cannot establish an edge or certify a segment.

CURRENT 4 follows the unchanged [holdout preregistration](../holdout_2026-11-29/PREREG.md), first committed at 12:25:44 a.m. Pacific on November 29. This round's [preregistration](PREREG.md) preceded its event and settlement checks. The engine and configuration hashes match the frozen hashes.

The [schedule check](schedule_check.json) and [paper candidate audit](audit.json), completed at 3:13 p.m. Pacific, found 47 final post-T0 games in the returned schedules. Of these, 45 had no included paper candidates; the other two were Minnesota–Chicago and Miami–Cleveland. All 62 Minnesota–Chicago sides were scored in round 48. Round 53 already scored 80 Miami–Cleveland sides; this round checked the remaining 410 sides across 228 markets. The [saved status check](results.json) returned all 410 as active at 3:13 p.m. Pacific, so none were newly scored. A final game does not itself mean a Kalshi contract has settled.

The source search covers the returned schedules and existing included paper candidates, not every possible source or offered market. Round 47 identified 51 unique settled ticket-associated NFL sides without individual model or ask observation times; these remain untimed and excluded. That prior check is not a census, and this round did not independently recheck all ticket sources. A recorded ask is not a fill.

**This round: 0 exposed real-Kalshi comparisons scored, 0 new held-out OOS comparisons against recorded real Kalshi asks, and 0 models or policies promoted.** The earlier 62 NHL and 80 NBA comparisons are not counted again. No new Brier or log-loss score was calculated. CURRENT 4 remains OPEN / WAITING. No production changes, bets, orders, RFQs, spending, Firecrawl calls, or live database writes were made.

Next, check the remaining markets and other eligible games when their contracts settle, and score only additional qualifying sides under the unchanged rule. Confidence is **high** in the counts scored and the recorded checks, and **moderate** in the completeness of the limited source search.

VERDICT_SUMMARY: WAITING for additional eligible settlements; 0 exposed real-Kalshi comparisons scored, 0 new held-out OOS comparisons, and 0 models or policies promoted; confidence: high.
