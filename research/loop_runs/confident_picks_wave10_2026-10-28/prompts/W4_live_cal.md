# Worker 4 — Multi-night live calibration scaffolding + shadow log

Repo: /workspace/master-betting. Local commits only; never push; no orders; no auto-accept.

## Exclusive write scope
- research/live_snipe/* (shadow, grade, multi-night scaffold — extend, don't gut)
- docs or research markdown for LIVE_CALIBRATION.md
- tests/test_live*.py additions
- research/loop_runs/confident_picks_wave10_2026-10-28/W4_SUMMARY.md

## Goals
1. Scaffold multi-night live calibration: store per-night shadow observations with scan_ts/quote_ts/model_ts, admitted vs rejected, later grades when available.
2. Ensure shadow log can accumulate across nights so LIVE SNIPE can become READY after evidence (not tonight by fiat).
3. Keep order_ready/accepted always false; no RFQ/accept path wired.
4. Document activation checklist remains Blaine explicit yes on exact legs/price/amount.
5. Commit: `Wave10 W4: multi-night live calibration + shadow log`

## Done when
W4_SUMMARY.md shows how to append a night, how many nights exist, and honest LIVE SNIPE status (likely still NOT-READY).
