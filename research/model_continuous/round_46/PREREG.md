# Round 46 preregistration — November 29 frozen holdout

Apply CURRENT 4 and the unchanged [holdout preregistration](../holdout_2026-11-29/PREREG.md). Its first-add commit `e1e8852cba5257e32c036da88571e8c3ec0cd414` sets T0 at November 29, 2026, 12:25:44 a.m. Pacific. Do not change the rule or inspect earlier outcomes.

Check schedule statuses for games scheduled strictly after T0; a final game is only a candidate. Search existing recorded sources for qualifying legs with same-side model probability and real Kalshi ask each timestamped at or after T0 and strictly before scheduled start, plus binary settlement after T0. Document source coverage and timing gaps. Do not invent prices or timestamps, or equate a final game with a settled contract.

If qualifying settled legs exist, save and verify the cohort, report the frozen slices, Brier and clipped log loss, the ask type, games, dates, hits, model and production probabilities, and distinguish ticket-associated from other legs; report untimed legs separately, excluding them from held-out OOS. If none is identified, report WAITING with zero comparisons scored, leave CURRENT 4 OPEN / WAITING, and do not score earlier dates or pick another item.

No promotion, production changes, bets, orders, RFQs, spending, Firecrawl, or live database writes.
