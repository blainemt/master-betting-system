# Worker 4 — Live shadow board (no orders) + freshness archive fields

No orders/commit.

## Exclusive scope
- research/live_snipe/*, optional ui for shadow read-only
- tests
- W4_SUMMARY.md

## Goals
1. Shadow scanner that writes local JSON of live placeable candidates with required freshness timestamps fields (even if null) so future nights can prove freshness.
2. Extend dry_run to require those fields.
3. Document activation checklist for Blaine permission.

Done: tests + summary; still NOT auto-betting.
