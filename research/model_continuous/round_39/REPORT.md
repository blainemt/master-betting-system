# Round 39 — WAITING for the November 29 holdout

The strongest counterargument is that this round provides no evidence that the model beats Kalshi: no comparisons were scored. Even a favorable result from one Sunday would be a limited, dependent sample, and the frozen production rule equals the ask by construction in several slices.

CURRENT 4 applies the unchanged [holdout preregistration](../holdout_2026-11-29/PREREG.md). Its first-add commit `e1e8852cba5257e32c036da88571e8c3ec0cd414` sets T0 at 12:25:44 a.m. Pacific on November 29. The [schedule check](schedule_check.json), completed at 7:31:37 a.m. Pacific, found no post-T0 game scheduled to have started in the returned November 28–29 NBA, NHL, NFL, men's college basketball and college football feeds. The earliest post-T0 scheduled start returned was 9:00 a.m. Pacific. The check inspected event names and scheduled times, not scores or statuses. Feed coverage and schedule changes were not independently verified; no qualifying settled game was identified.

**Exposed real-Kalshi comparisons scored: 0. Held-out OOS comparisons against real Kalshi asks: 0. Models or policies promoted: 0.** No outcome cohort was opened or scored, so hit rates, model-versus-ask scores, confidence intervals and untimed-leg counts were not measured. The engine and configuration hashes match the frozen preregistration. CURRENT 4 remains OPEN / WAITING. No bets, orders, RFQs, spending, Firecrawl calls, production changes or live database writes were made.

After eligible games settle, verify each game's start, post-T0 and pre-start observation times for the model probability and same-side ask, and post-T0 settlement. Score only the frozen slices, separating ticket-associated from other records and excluding untimed legs from held-out OOS. Confidence: **high** in the number of comparisons scored and the returned schedule check; feed coverage is unverified.

VERDICT_SUMMARY: WAITING; 0 exposed real-Kalshi comparisons scored, 0 held-out OOS comparisons, and 0 models or policies promoted; confidence: high.
