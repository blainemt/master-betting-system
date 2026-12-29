# Team STATE (only Chief of Staff writes this file). Every bot reads it at the start of each run.
Seeded Tue Dec 8 2026, ~7:35 PM PT, from research/chief_of_staff/OPEN_ITEMS.md and TEAM_CHARTER.md. Handoffs: state packets (charter section 3).

## Objectives
- North star (Blaine 3:28 PM Dec 8): "all tickets should win". Raise calibrated per-leg hit rate above price until 40-60-leg tickets cash.
- Prove a real out-of-sample edge (preregistered, Edge Scout's leaderboard decides) and compound the Kalshi bankroll toward $1M+.
- Every slate: $1 parlays only, the 5x4 floor-test grid, legs ranked on the cal_blend_v1 blend, full balance deployed (no unbet floor since 2:54 PM Dec 8).
- Dabble: 16-pick slips, only offered sides.

## In flight
- CoS-001 Bet Placer: placement and fills (6 PM wave FW1-FW3 placed, commit 767ae2bb3). Blindspots pass 84: pp3.py has no min-quote floor; FW1-3 filled 28-57% of posted.
- CoS-003 Matchup Engineer: role-change features (phase 3 done, waiting on forward data).
- CoS-004 Edge Scout: E1 thin markets, E2 combo maker cut, E3 late-news lag (OOS_LEDGER.md 5:28 PM; no OOS verdicts yet).
- CoS-005 CLV ledger: Line Movement Watcher shadow logger, moving to Kalshi Market Scout in the merge.
- CoS-006 Correlation Analyst: pairing rules (nothing since 3:42 PM; restart requested).
- CoS-002 NHL Specialist: leg-matched scratches and Cagnoni role/TOI (missed 3:45 PM; restart requested).
- CoS-022 Assistant Coach: CHECKLIST.md lines for repeated corrections.
- CoS-025: stale-data guard in every data-pulling routine.
- Consolidation (approved): 7 bots into 6 keepers (charter section 8). Backup and Data Guardian go last, after Issues confirms.
- Usage budget and Monday review: draft at research/chief_of_staff/drafts/2026-12-08_usage_and_review.md, waiting on Assistant Coach's coaching input.

## Waiting on Blaine (relayed only through Grok Bot; never ask Blaine directly)
- Dabble Board Checker: the app payout for the 15-leg all-shield slip, and more screenshots (only Blaine can supply them).

## Decided
- Dec 8: never stop or pause bots unless Blaine says so (3:13 PM); no permission asks for reversible research/infra (3:22 PM); no ops plumbing talk to Blaine (3:25 PM); plumbing always gets fixed (3:28 PM); play to win (3:27 PM); north star (3:28 PM); use your intuition (3:32 PM); blend ranking and >10-pt role check (2:35 PM); no unbet floor (2:54 PM); snapshots.db back up then trim (3:04 PM); consolidation approved (3:34 PM); merged bots are hidden, never deleted; no Odds API (free fetches first, Firecrawl fallback).
- Done: CoS-020 LESSONS.md (Loss Autopsy), CoS-021 reject log and Results & Grading split (7 false passes, 0 false rejects), CoS-023 BLAINE_TASTE.md, CoS-024 eval set, CoS-027 fleet table in the digest.

## Blocked
- snapshots.db 30-day trim stopped by append-only triggers (protected DB): Issues Bot and Grok Bot to decide; Chief of Staff does not touch it.
- Issues Bot: sched tick Row.get root cause found, patch not applied (commit 657525c74).
- Chief of Staff's scheduled runs cannot message bots; its notices are handed to the main Chief of Staff chat to send (research/chief_of_staff/drafts/2026-12-08_outbound_messages.md).
