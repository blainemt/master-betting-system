# Worker 1 — Capture confirmed NHL skater lines into lineup_snapshot

No push/orders/commit. Respect robots.txt and NHL Content-Signal (api-web.nhle.com allows use=reference, ai-train=no). Prefer api-web.nhle.com and/or ESPN already used by recorder. DailyFaceoff is Cloudflare-blocked here — do not evade.

## Exclusive scope
- recorder/sources.py (new nhl lines method), recorder/run.py wire-in, tests
- Optional parser helper under recorder/
- W1_SUMMARY.md in wave8 dir

## Goals
1. Fetch NHL expected/confirmed lines for today's/upcoming games. Only write status='confirmed' when the source explicitly marks confirmed/final lines (or equivalent). Expected/projected → status='projected' or 'unknown'. Scratches → starter=0 status=confirmed if explicitly scratched.
2. Match to master.db events by teams/date; fail closed on ambiguous match.
3. Unit tests with fixture HTML/JSON; optional live dry call behind a flag that doesn't break CI offline.
4. After implementation, if a live fetch in this environment yields confirmed rows, report counts; else document projected-only and that placeable still fail-closes until confirmations arrive near puck drop.

Done: tests + summary.
