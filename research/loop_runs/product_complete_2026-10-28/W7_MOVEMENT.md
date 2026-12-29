# Worker 7 — Price history in pick drawers (OWN files)

Work in /workspace/master-betting. Orchestrator commits if `.git` read-only. Never push/orders/secrets. **ZERO Odds API**. Use cached quotes only.

## Scope
YOU MAY EDIT: app_picks.py (movement helper + pass-through only), picks_view.py (drawer Price history block markup only), tests/test_picks_view.py, tests/test_app_picks.py, research/loop_runs/product_complete_2026-10-28/W7_SUMMARY.md

DO NOT EDIT: alt50.py, ui_*, outside_models/*, dabble_*, daily_top50.py, research/live_snipe/*

## Goals
1. Ensure each pick drawer shows Opening → Current → Closing (if final) from existing `app_picks.movement` using cached quotes. Missing stages show "—"/missing — never invent closes.
2. Keep all required test literals in picks_view.
3. Focused tests for movement display with open-only, open+current, open+close fixtures.
4. W7_SUMMARY.md

Done when: drawer shows price history block; tests pass.
