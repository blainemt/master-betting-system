# Worker 2 — Tag period quotes in freeze params when present (no invented probs)

Work in /workspace/master-betting. Never push/orders/Odds API.

## Exclusive edit scope
period_markets.py, daily_top50.py OR top_lists.py OR edge_log.py ONLY to attach period availability counts into snapshot params_json when rebuilding lists, tests/test_period_markets.py, docs/FREEZE_PIPELINE.md short note, research/loop_runs/product_complete_wave4_2026-10-28/W2_SUMMARY.md

DO NOT invent period model probabilities or publish period-only lists.

## Goals
When rebuilding freezes, record period_markets.period_availability summary counts into list snapshot params (or a sibling readiness field) so Status/freeze_status can show period quote coverage. Fail closed if no quotes.

Done when: tests pass; summary written.
