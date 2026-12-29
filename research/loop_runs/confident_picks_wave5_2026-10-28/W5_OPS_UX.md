# Worker 5 — Ops scripts, Streamlit twin sync, empty-state honesty, box supervisor

Work in /workspace/master-betting AND optionally /workspace/betting-streamlit for sync. Local commits in each repo OK. NEVER push either. No orders.

## Exclusive edit scope
- scripts/* for Saturday NFL slate / daily top bets / ensure_running / supervisor_example — fix underlying broken scripts if in-repo
- ui_unders.py, ui_paper_bankroll.py, ui_status.py, ui_home.py empty-state copy honesty
- /workspace/betting-streamlit: port useful lists/rules/unders/HC explanations if the twin is meant to mirror; keep publish.sh untouched regarding remotes if push-risk; local commit only
- tests for scripts/UI
- research/loop_runs/confident_picks_wave5_2026-10-28/W5_SUMMARY.md

## Goals
1. Find why daily top bets / Saturday NFL slate routines failed — fix scripts so a dry-run CLI works offline or fails with clear exit codes.
2. Bankroll/paper CLV UX: show CLV fields when present; honest empty when not.
3. Unders/NFL/NHL Alt50 empty states already partially done — ensure they cite real exclusion counters from freeze JSON.
4. Sync high-value rule text (89/90/15) and unders/HC concepts into Streamlit twin without copying secrets.
5. Confirm scripts/ensure_running.sh + supervisor_example.sh are sane on this box; do not reconfigure Blaine's Mac.

## Done when
summaries + local commits; smoke scripts bash -n; note remaining routine-platform issues that aren't in-repo.
