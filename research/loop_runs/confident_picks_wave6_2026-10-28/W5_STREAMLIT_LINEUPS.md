# Worker 5 — Streamlit twin rule sync + confirmed lineup capture path

Work in /workspace/master-betting; try /workspace/betting-streamlit (if sandbox blocks, document and put proposed diffs under research/loop_runs/.../streamlit_patches/). No push either repo. No commit required.

## Goals
1. Port 89%/90¢/15pt + HC paper + unders qualification copy into Streamlit twin safely (no secrets).
2. Improve confirmed lineup capture so future freezes get in_lineup=True when ESPN/recorder has confirmed fives — investigate recorder lineup_snapshot writers; fix bugs that leave only "projected" on game day. Fail closed. Do not invent confirmations.
3. scripts/ensure_running health; keep box :8787 up.
4. Summary W5_SUMMARY.md

Exclusive: feeds/recorder lineup code, betting-streamlit streamlit_app.py/display helpers, docs snippets, tests for lineup confirmed status.

Done: tests; summary; no commit.
