# Worker 4 — Final verification harness + remaining empty-state polish

Work in /workspace/master-betting. Never push/orders. Prefer SCHEDULER=0.

## Exclusive edit scope
scripts/smoke_app.sh (already has routes — verify), tests/test_product_smoke.py (new: starts isolated SCHEDULER=0 RECORDER=0 app on ephemeral port against temp DB or read-only copy strategy that won't lock production — prefer unittest with patched handlers if live bind risky), ui_status.py tiny polish if period counts appear, research/loop_runs/product_complete_wave4_2026-10-28/W4_SUMMARY.md + FINAL_VERIFICATION.md

DO NOT kill production :8787. DO NOT spend Odds API.

## Goals
1. Document verification commands and latest freeze counts for 2026-10-28.
2. Note blocked-on-Blaine: Dabble partial-hit payout table confirmation, NFL awaiting_source market defs, authorized live bet permissions, MLB season, recurring supervisor install on his machine.
3. Any leftover empty-state string bugs found while verifying — fix narrowly.

Done when: FINAL_VERIFICATION.md written; tests pass.
