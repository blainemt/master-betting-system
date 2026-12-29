# CBB at-ask forward tracker

Run: 2026-12-03T11:27:42-08:00 (America/Los_Angeles). Target n>=200 ask-matched graded legs before CBB is trusted at the ask.

Tagged 62: **graded 0**, pending 62. Progress 0/200.

Ask convention: `side_ask` if present; else NO = `1 - bid_at_place` (because `ask_at_place` is the YES quote on these receipts); else `live_ask` / `ask`. Never grade a NO leg against raw `ask_at_place`.

| kind | graded | pending | games | mean ask | hit rate | gap (hit-ask) | Wilson 95% hit | cons. gap (game Jeffreys) | flag |
|---|---:|---:|---:|---:|---:|---:|---|---|---|
| TOTAL YES | 0 | 29 | 0 | — | — | — | — | — | pending |
| SPREAD YES | 0 | 1 | 0 | — | — | — | — | — | pending |
| SPREAD NO | 0 | 27 | 0 | — | — | — | — | — | pending |
| ML YES | 0 | 5 | 0 | — | — | — | — | — | pending |
| ALL CBB | 0 | 62 | 0 | — | — | — | — | — | pending |

Confidence: hit rates and gaps are not to be treated as a result while SMALL (n<30 or games<10) or while total graded n is below 200. The conservative gap uses a game-clustered Jeffreys interval minus mean ask (same idea as research/forward_tracker). Totals, spreads, and ML are reported separately because the 'all' reliability cohort is suspected to overstate regular-season spreads and ML, not totals.
