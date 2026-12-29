# Worker 2 — Live estimator checks toward in-game placeable (dry-run only)

Work in /workspace/master-betting. NEVER orders/accept network. No commit.

## Context
Pregame joint filter n=0. Live first-crossing ≥89 hit ~77% (n=75). Full-rule live replay joints degrade with more legs. Need honest live placeable scanning that recomputes model from live state and checks admit()+freshness.

## Exclusive scope
- research/live_snipe/* (especially select_combo, live_state, dry_run, new live_placeable.py)
- tests/test_live_*.py
- research/loop_runs/confident_picks_wave6_2026-10-28/W2_SUMMARY.md
- research/cal89 live sections if appending

## Goals
1. Offline: from data/live_snipe scans_2026-10-21.jsonl (or finals), find legs where recomputed live model≥0.89 AND ask≤0.90 AND gap≤0.15; report counts and hit rates vs finals without placing anything.
2. Wire those candidates through dry_run freshness path in tests.
3. Document whether live path can produce placeable legs more often than pregame — READY/NOT-READY for live sniping with evidence.
4. Never call Kalshi private accept APIs.

Done: tests + summary; no commit.
