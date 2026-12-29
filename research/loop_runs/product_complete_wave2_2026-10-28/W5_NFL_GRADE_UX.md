# Worker 5 — NFL pending grading helpers + UX polish leftovers

Work in /workspace/master-betting. Local commits only; never push; no orders; no Odds API.

## Exclusive edit scope
YOU MAY EDIT/CREATE:
- models/real_voids.py / grading helpers for NFL box participation when explicit zeros or snap counts exist in local ESPN box JSON
- research/grading/NFL_PENDING_APPLY.md (apply plan — do NOT mass-void without evidence)
- scripts/classify_nfl_pending.py (read-only report or apply only rows with hard evidence)
- ui_status.py / ui_home.py empty-state polish only if leftover gaps
- static/app.js sortable/filter fixes if broken
- tests for grading helpers
- research/loop_runs/product_complete_wave2_2026-10-28/W5_SUMMARY.md
- docs/RUNBOOK.md grading subsection

DO NOT EDIT: alt50.py, dabble_payouts.py payout tables, ui_games.py deep live (done), history freeze wiring

## Goals
1. For the 38 Oct 23 NFL pending rows already classified: implement helpers that CAN grade when local box has explicit receiving/rushing zeros or clear wrong_sport_market quarantine flag — but default remains leave pending. Provide dry-run report.
2. wrong_sport_market rows: add quarantine flag in pick_log flags or a sidecar JSON so they stop polluting calibration (without deleting).
3. UX: fix any smoke gaps; ensure /status shows pending classification counts link to research/grading docs.
4. Never invent DNP voids from missing stats.

Done when: dry-run report + tests; optional quarantine write documented; summary written.
