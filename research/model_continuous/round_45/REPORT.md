# Round 45 — WAITING for an eligible November 29 comparison

The strongest counterargument is that this round establishes no edge over Kalshi: it scored no comparisons. One Sunday would also be a limited, dependent sample, and the frozen production rule equals the ask by construction for several slices.

CURRENT 4 applies the unchanged [holdout preregistration](../holdout_2026-11-29/PREREG.md). Its first-add commit `e1e8852cba5257e32c036da88571e8c3ec0cd414` sets T0 at 12:25:44 a.m. Pacific on November 29. The engine and configuration hashes match that preregistration.

The [schedule check](schedule_check.json), completed between 11:59:44 and 11:59:50 a.m. Pacific, returned 31 post-T0 games already started across the checked NBA, NHL, NFL, men's college basketball and college football feeds. Four men's college basketball games were final: Niagara at Maine, Merrimack at Colgate, Radford at UMass Lowell, and Mitchell at New Haven. A final game is not necessarily a settled Kalshi contract. Schedule coverage and changes were not independently verified.

No eligible settled leg was identified. The [source audit](source_audit.json) found zero of those four event IDs among the November 29 paper-trial included candidates; that freeze was at 10:59:18 a.m. Pacific, after all four scheduled starts, and its event list contains NBA, NFL and NHL only. A targeted same-line name and ticker search of 250 existing real-bet JSON and combo files found no match; this is not an exhaustive ticker mapping or proof that no other record exists. The checked graded-leg file's modification time was before T0. We did not establish a matched pre-start model probability, same-side Kalshi ask and post-T0 settlement for these finals. Untimed-leg counts were not measured. No earlier slate was scored.

**Exposed real-Kalshi comparisons scored: 0. Held-out OOS comparisons against real Kalshi asks: 0. Models or policies promoted: 0.** CURRENT 4 remains OPEN / WAITING. No bets, orders, RFQs, spending, Firecrawl calls, production changes or live database writes were made.

Next, once a qualifying settled leg is identified, verify its scheduled start, independently recorded probability and ask times at or after T0 and before start, and post-T0 settlement; then score the frozen slices and keep ticket-associated and other records separate. Confidence is **high** in the counts scored and the returned schedule statuses; confidence is **moderate** that the limited source search found all available matching records.

VERDICT_SUMMARY: WAITING; 0 exposed real-Kalshi comparisons scored, 0 held-out OOS comparisons, and 0 models or policies promoted; confidence: high.
