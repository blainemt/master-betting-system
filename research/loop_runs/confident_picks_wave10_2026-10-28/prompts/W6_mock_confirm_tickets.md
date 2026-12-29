# Worker 6 — Prove HC tickets appear once NHL confirmed (fixture-only)

Repo: /workspace/master-betting. Local commit your exclusive files only; never push; no orders.

## Exclusive write scope
- tests/test_nhl_confirm_to_tickets.py (new)
- research/loop_runs/confident_picks_wave10_2026-10-28/W6_SUMMARY.md
- Optionally a tiny research helper under research/cal89/ that builds a TEMP in-memory/file DB copy — do NOT mutate production snapshots.db admission evidence permanently.

## Goal
Using a **copy** of tonight's cached placeable candidates (the known ~28 numeric NHL points unders), inject fixture `lineup_snapshot` rows with status=confirmed,starter=1 for those players/teams/event_ids into an isolated temp DB. Then run admit() / hc_scanner / confident_picks_rebuild against that temp DB and show:
1. How many legs fully admit under unchanged rules
2. Whether any 2–4 leg paper HC tickets form
3. Exact blockers if tickets still fail (correlation/joint/EV)

This proves the pipeline is ticket-ready pending real confirmation. Do not relax rules. Do not write confirmed rows into production snapshots.db.

Commit: `Wave10 W6: fixture proof confirmed NHL → paper tickets`
