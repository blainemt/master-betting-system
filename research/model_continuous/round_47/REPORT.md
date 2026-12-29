# Round 47 — WAITING for an eligible held-out comparison

The strongest counterargument is that this round proves nothing about whether the model beats Kalshi: no eligible comparisons were scored. A single Sunday would also have dependent legs and could not certify a segment.

CURRENT 4 uses the unchanged [holdout preregistration](../holdout_2026-11-29/PREREG.md). Its first-add commit sets T0 at 12:25:44 a.m. Pacific on November 29. The current engine and configuration hashes match the frozen hashes. The round's [preregistration](PREREG.md) was written before this check.

The [schedule check](schedule_check.json), completed at about 1:42 p.m. Pacific, returned final statuses for six post-T0 NFL games and Minnesota–Chicago in the NHL. Final game status alone does not establish that a contract settled.

The [source audit](source_audit.json) identified **51 unique ticket-associated NFL yard-prop sides** with recorded model p, recorded same-side ask, and a finalized binary market result. Their leg records have no individual model-probability or ask observation timestamps. The ticket placement and injury-check times give context but do not supply the required individual observation times; the legs are **untimed and excluded**. Their results were not scored. The [coverage check](coverage_verified.json) reproduces the count. The individual asks are recorded ticket-associated market asks, not fills.

The November 29 paper capture contains **62 included Minnesota–Chicago candidate sides on 37 distinct tickers**, with a recorded native-quote fetch at 10:58:37 a.m. Pacific and a candidate freeze at 10:59:18 a.m., before the scheduled 11:00 a.m. start. At 1:43:46 p.m., the [market status check](nhl_market_status.json) returned all 37 tickers as inactive with no result; they were not eligible to score. A pregame recorded ask is not a fill.

The broader market audit requested 1,350 distinct recorded tickers and returned 1,250; one 100-ticker request received HTTP 429. Some markets for still-running NBA games had finalized, but the frozen protocol requires the game to settle. The searches cover selected existing files and do not prove that no other eligible source exists. Untimed counts above cover only the checked NFL ticket legs, not every possible November 29 record.

**Exposed real-Kalshi comparisons scored: 0. Held-out OOS comparisons against real Kalshi asks: 0. Models or policies promoted: 0.** No Brier or log-loss comparison was calculated. CURRENT 4 remains OPEN / WAITING. No earlier date was scored, and no production change, bet, order, RFQ, spending, Firecrawl call, or live database write was made.

Next, recheck the existing Minnesota–Chicago contracts after settlement and score only sides whose model and ask observation times satisfy the frozen rule; also look for independently timed ticket legs. Keep ticket and paper sources separate. Confidence is **high** in the counts scored and checked statuses; coverage of all possible sources is **moderate**.

VERDICT_SUMMARY: WAITING; 0 exposed real-Kalshi comparisons scored, 0 held-out OOS comparisons, and 0 models or policies promoted; confidence: high.
