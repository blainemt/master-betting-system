# Worker 3 — Calibrate NHL points unders (the emerging placeable set)

No push/orders/commit. Prefer offline grades.

## Exclusive scope
- research/cal89/*, scripts/cal89_report.py extensions, unders_tracking.py if needed
- tests
- W3_SUMMARY.md in wave7 dir

## Goals
1. From pick_log/list_grades/live finals, measure hit rate of NHL player_points unders at model≥0.89 and at joint 89/90/15 when prices exist.
2. Compare to market ask implied. Wilson CIs. Flag if model overconfident (gap rule already catches >15pts).
3. READY/NOT-YET for using NHL points unders as confident legs.

Done: report JSON/MD + tests.
