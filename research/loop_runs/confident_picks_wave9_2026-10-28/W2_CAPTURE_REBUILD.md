# Worker 2 — After parser fix: capture + rebuild placeable + report admissions

Depends on W1 parser. No push/orders/commit.

## Exclusive scope
- scripts/confident_picks_rebuild.py glue if needed, research/cal89/confident_board_2026-10-28.json
- W2_SUMMARY.md

## Goals
1. Run published lines capture into snapshots (or document if network blocked in sandbox).
2. Run `python3 scripts/confident_picks_rebuild.py --date 2026-10-28` (non-dry if safe append-only) or dry-run + write report to research/cal89/.
3. Report admitted count and any paper tickets. If still 0, state blockers (projected-only, gap, etc.).

Done: summary with numbers.
