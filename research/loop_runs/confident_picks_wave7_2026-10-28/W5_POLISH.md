# Worker 5 — Route polish, alt50 path, smoke, box health

No commit/push/orders.

## Exclusive scope
- app.py routes (fix /alt50 404 if product expects it — alias or nav), smoke_app.sh, ui_home nav
- scripts/ensure_running.sh
- W5_SUMMARY.md

## Goals
1. All primary nav routes 200 on source smoke; fix alt50 404 or remove dead links.
2. Keep :8787 note for operator restart after pull.
3. Product smoke includes /placeable.

Done: tests + summary.
