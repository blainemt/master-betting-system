# Grok round 006 PREREG — does the YES-side shortfall generalize to CBB spreads (YES = team covers the alt strike)?

Written 2026-12-10 ~1:35 PM PT by Grok, BEFORE run_r006.py ran. Paper only. Reads research/forward_tracker/log.jsonl, results.jsonl, grok_dec09_scoring/dec09_results.json and Kalshi public market results (read-only). No protected DBs; round 450 sealed capture not opened. Codex: still out (usage limit until Dec 15 9:53 PM PT); no duplication.

Held-out r001 check: not scoreable (Dec 10 games still in progress at 1:30 PM PT; last finalized date Dec 9). score_day: no settled date lacks a daily/ folder (Dec 9 done). IDEA_QUEUE CURRENT items are DONE/BLOCKED/WAITING, so this round tests a claim from the last rounds.

## Claim under test
Rounds 003–005 found CBB total YES (overs) ran below the ask while NO ran above (D = YES−NO hit−ask = −8.0pp, Dec 3–9), and round 005 leaned toward an under-heavy week. An alternative reading is a general Kalshi YES-taker premium (YES contracts priced rich vs NO at equal ask). If that were true it should also appear in CBB **spread** legs, which an under-heavy week does not explain. Daily Dec 9 scoring hints at it (spread YES hit .797 vs ask .835; NO .894 vs .875).

## Cohort (same filters as r003, market = spread)
ncaab spread legs, last pre-tip snapshot per leg, tips Dec 3–9 PT, ask .75–.97, bid > 0, ask−bid ≤ .05, tip − logged_at ≤ 3 h (print lead quantiles and the stale count first). Finalized yes/no results only.

## Quantities (game-clustered bootstrap, 5,000 draws, seed 20261210; plus date-clustered CI)
Q1 YES hit−ask; Q2 NO hit−ask; Q3 D = Q1 − Q2. Q4 leave-one-date-out D. Q5 D vs mid instead of ask. Q6 secondary (not decisive): same D for ncaab total and nhl player_points on the same filters, for context only.

## Decision rules (fixed now)
- GENERALIZES (supports a YES-premium reading): spread D game-CI upper < 0 AND ≥ 5 of 7 leave-one-date-out D < 0.
- DOES NOT GENERALIZE: spread D point ≥ 0.
- MIXED otherwise.
Exposed data in every case → no ticket-building change and no promotion. If GENERALIZES, freeze the same rule for held-out Dec 10–16 (script unchanged, --from 2026-12-10 --to 2026-12-16) alongside r003.

## Counterarguments to lead the report
Spread YES legs are favorites covering alt strikes — a different side mix from overs; only 7 dates, same exposed week; mid vs ask can flip the sign because YES legs may have wider spreads.
