# Round 46 — WAITING for an eligible November 29 comparison

The strongest counterargument is that this round provides no evidence the model beats Kalshi: no comparisons were scored. Even a complete Sunday would be a small, dependent sample, and the frozen production rule equals the ask by construction in several slices.

CURRENT 4 applies the unchanged [holdout preregistration](../holdout_2026-11-29/PREREG.md). Its first-add commit `e1e8852cba5257e32c036da88571e8c3ec0cd414` sets T0 at 12:25:44 a.m. Pacific on November 29. The checked engine and configuration hashes match that preregistration.

The [schedule check](schedule_check.json), completed between 12:33:52 and 12:33:59 p.m. Pacific, returned seven post-T0 final men's college basketball games. A final game is not proof that a Kalshi contract settled. The [source audit](source_audit.json) found no matching event IDs among the November 29 paper-trial included candidates and no same-line name or partial-ticker matches in 255 existing real-bet JSON and combo files. This is a limited text search, not a complete ticker mapping or proof that other records do not exist. The checked historical graded-leg file was last modified before T0.

The paper freeze included 490 candidate sides for Miami–Cleveland and 62 for Minnesota–Chicago; both games had started by the audit. A read-only Kalshi market check also covered those candidates and recorded modeled ticket legs from the started 10 a.m. NFL and 12:30 p.m. NBA games. All 360 distinct requested tickers were returned as active with no result; none was identified as settled. The audit covers only those recorded sources and markets, not every possible leg. A recorded ask is not a fill.

No eligible settled leg was identified, and no earlier date was scored. Untimed settled-leg counts and comparative Brier and log-loss metrics were not measured. **Exposed real-Kalshi comparisons scored: 0. Held-out OOS comparisons against real Kalshi asks: 0. Models or policies promoted: 0.** CURRENT 4 remains OPEN / WAITING. No bets, orders, RFQs, spending, Firecrawl calls, production changes or live database writes were made.

Next, after a qualifying contract settles, verify scheduled start, separately recorded post-T0 and pre-start model and same-side ask observation times, and post-T0 settlement, then score the frozen slices with ticket-associated and other records separated. Confidence is **high** in the counts scored and the returned market statuses, and **moderate** in the limited search's coverage of available records.

VERDICT_SUMMARY: WAITING; 0 exposed real-Kalshi comparisons scored, 0 held-out OOS comparisons, and 0 models or policies promoted; confidence: high.
