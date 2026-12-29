# Worker 3 — Offline rebuild pipeline: lineup stamp → placeable → HC paper

No commit/push/orders. No live Kalshi refresh required if caches exist.

## Exclusive scope
- scripts/rebuild_freezes.py, scripts/confident_picks_rebuild.py (new OK)
- tests
- W3_SUMMARY.md

## Goals
1. One CLI that: stamps lineups on freezes (read-only evidence), rebuilds placeable, runs HC scan, writes research/cal89/confident_board_DATE.json with admitted legs + paper tickets + failure counters.
2. Dry-run safe; mode=ro on DBs where possible; append-only snapshots if writing list:placeable.
3. Document cron-friendly usage for Blaine's routines.

Done: CLI works offline; tests; summary.
