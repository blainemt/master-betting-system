# Worker 3 — Live snipe end-to-end dry-run (scan→select→freshness→accept stub)

Work ONLY in /workspace/master-betting. Local commits OK. NEVER push. NEVER call Kalshi accept/order endpoints. No real orders.

## Existing pieces
research/live_snipe/{freshness,select_combo,scan_lines,live_state,grade,tradeoff}.py — freshness.check / guarded_accept already fail-closed; CLI dry-run.

## Exclusive edit scope
- research/live_snipe/* (new pipeline module OK e.g. dry_run.py)
- tests/test_live_snipe*.py / tests/test_live_v2.py extensions
- Optional thin read-only UI status hook ONLY if already patterned (prefer staying in research + tests)
- research/loop_runs/confident_picks_wave5_2026-10-28/W3_SUMMARY.md

## Goals
1. Single entrypoint: load a plan fixture → mock/rescan → freshness.check → accept_stub that records would-accept but never hits network order APIs.
2. Cover: stale scan (>60s) abort; ask moved > tol abort; model not recomputed (est_stale) abort; rules fail abort; happy path would_accept=True.
3. Replay against data/live_snipe/* 2026-10-21 artifacts if useful for offline demo.
4. Document: "not authorized to snipe without Blaine's explicit yes on exact legs/price/amount".

## Done when
pytest green for new tests; summary; local commit.
