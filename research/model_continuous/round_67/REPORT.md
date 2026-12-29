# Round 67 — no new comparisons in checked sources

The strongest counterargument is that this is a limited source check, not proof that no other eligible settled comparison exists. No new result was measured, so this round says nothing about whether the model beats the Kalshi ask.

**WAITING.** CURRENT 4 remains OPEN. The [round preregistration](PREREG.md) preceded the status check; the unchanged [holdout rule](../holdout_2026-11-29/PREREG.md) was first committed at 12:25:44 a.m. Pacific on November 29. The engine and configuration SHA-256 hashes matched that rule.

At approximately 4:01 p.m. Pacific, the schedule check returned final games with 1,436 included paper-candidate sides: 1,374 NBA and 62 NHL, across four games. All 1,436 ticker-side pairs were in previously saved cohorts, leaving **0 new held-out OOS comparisons** against real Kalshi asks. The independent [set check](absence_verification.json) confirms the overlap; [schedule](schedule_check.json), [candidate audit](audit.json), and [results](results.json) record the scope. No new market settlements were requested because no unscored candidate remained in these checked final games. A recorded ask is not a fill.

This audit covers included candidates in the returned schedules, not every offered market or every possible source. Round 47 identified 51 unique settled ticket-associated NFL sides without individual model or ask observation times; they remain excluded, and this round did not independently recheck all ticket sources. No exposed real-Kalshi comparisons were scored and no models or policies were promoted. No production changes, bets, orders, RFQs, spending, Firecrawl calls, or live database writes were made. Next, check other eligible games and sources as they settle under the unchanged rule; do not rescore earlier pairs. Confidence is **high** in the checked-source overlap, **moderate** in source-search completeness, and **unknown** for model performance from this round.

VERDICT_SUMMARY: WAITING for this round; 0 exposed real-Kalshi comparisons scored, 0 new held-out OOS comparisons, and 0 models or policies promoted; confidence: high.
