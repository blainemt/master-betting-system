# Worker 1 — Near-miss placeable diagnostics + game-line / under coverage (rules unchanged)

Work in /workspace/master-betting. NEVER push/orders. Do NOT commit (parent commits; .git is RO in codex sandbox). Leave working tree clean of secrets.

## Context
Wave5 placeable scored 2,294 PROP YES strikes on 2026-10-28: 26 Model≥89, 2,140 ask≤90, **intersection 0**. Pick_log Kalshi mostly MLs: max model when ask≤0.90 was ~0.82. Rules 89/90/15 MUST NOT be relaxed.

## Exclusive scope
- engine/placeable.py (extend), scripts/rebuild_freezes.py placeable path, optional ui_placeable.py + app.py route hook
- tests/test_placeable.py
- research/loop_runs/confident_picks_wave6_2026-10-28/W1_SUMMARY.md

## Goals
1. Emit near-miss report: top legs by min(model, 1-ask distance to gates) — e.g. model 0.87 ask 0.88; model 0.91 ask 0.92 — with failure reasons. Persist under research/cal89 or list snapshot params.
2. Extend placeable to evaluate **game markets** present on ladder/quotes (ML/spread/total) using existing game_model paths if cached — fail closed if no model. Still admit() only.
3. If Kalshi ladder has under/NO priced sides already captured, score them without inventing contracts.
4. Optional /placeable read-only page: failure counters + near misses + "not a bet ticket".
5. Tests for near-miss ordering and unchanged thresholds.

Done: tests pass; summary with near-miss stats; no commit.
