# Worker 5 — End-to-end confident_picks_rebuild + honest READY/EMPTY status

Repo: /workspace/master-betting. Local commits for status/rebuild glue; never push; no orders.

## Exclusive write scope
- scripts/confident_picks_rebuild.py (glue/robustness only)
- ui_home.py / ui_status.py / ui_placeable.py status copy if needed for honesty
- hc_scanner.py only if paper ticket reporting broken
- tests/test_confident_picks_rebuild.py, tests/test_confident_picks_status.py
- research/cal89/confident_board_2026-10-28.json (refresh)
- research/loop_runs/confident_picks_wave10_2026-10-28/W5_SUMMARY.md
- research/loop_runs/confident_picks_wave10_2026-10-28/CONFIDENT_PICKS_READY.md (final checklist)

Coordinate: wait/poll for W1 capture evidence if present; if NHL rows appear mid-run, rebuild again.

## Goals
1. Run `python3 scripts/confident_picks_rebuild.py --date 2026-10-28` end-to-end (append-only --write-placeable if admissions>0; else dry-run + report). Fix snapshot lock-on-insert if rebuild hits it (coordinate with W1 — prefer fixing in storage once).
2. Produce paper HC 2–4 tickets IF any legs fully admit; else 0 with blockers.
3. Leave Home `/` , `/placeable`, `/status` showing honest SYSTEM READY vs TONIGHT EMPTY vs any PLACEABLE count.
4. Keep :8787 up (restart via scripts/ensure_running.sh only if needed; don't kill blindly).
5. Smoke: bash scripts/smoke_app.sh http://127.0.0.1:8787
6. Commit: `Wave10 W5: e2e rebuild + ready checklist`

## Done when
CONFIDENT_PICKS_READY.md states clearly whether any placeable confident tickets exist NOW, algorithm blockers, and what Blaine must change if infeasible.
