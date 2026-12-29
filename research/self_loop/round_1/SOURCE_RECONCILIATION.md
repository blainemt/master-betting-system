# Supplemental source reconciliation (not the registered primary result)

Recorded at 2026-11-03T17:29:09.183255+00:00.

The registered master-quote replay is already complete: no fresh entry on Nov 2, no selected fresh control/veto trades, one losing stale-control selection on Nov 2. That result and its locks remain unchanged.

A metadata/schema audit found independently stored spread/total ladders in snapshots.db. This supplemental audit asks whether these contain missing *contemporaneous* prices. It is a post-registration source expansion, conducted after the registered results and finals were inspected. Its forecasts are chronological OOS with the identical frozen G01 parameters and selectors, but it is **exploratory, not blind or confirmatory**. It cannot rescue or promote a failed primary experiment.

Use the same 74 registered fixtures, target-date exclusions, fixed T−30 decision, 15-minute primary and 24-hour diagnostic age limits, 85% own-model floor, 5pp stress haircut, 3pp net edge, 10pp disagreement veto and one leg per game. Never substitute settlement prices. Match a ladder by its complete dated event token and exact team abbreviations/explicit aliases; native event_id must agree if supplied. Verify binary greater-than half-point semantics from the captured raw market body. YES/NO remain exact complements of one ticker. Preserve ticker, rules, recorded bid/ask and displayed size; unknown depth stays unknown. Never infer start time from occurrence_datetime (often expected finish).

Freeze and hash the supplemental forecast-only file before joining the same already-frozen finals. Report source coverage, freshness, calibration and selected performance separately from the registered results. Do not change the model, fee, veto or threshold after observing source-B performance. Report missing moneyline/team-total/CFB/live capture. No RFQs, orders, operational changes or validation claims.
