# Worker 1 — NHL confirmed-lineup evidence for placeable props (fail closed)

Work in /workspace/master-betting. No push/orders/commit (parent commits).

## Context
2026-10-28 placeable: model89∩ask90 = **32**, all NHL PROP points **unders**. Admitted 0 because `admit()` requires starter is True AND in_lineup is True. `confirmed_lineup_role` is NBA starting-five only. Snapshots DB has `lineup_snapshot`. Do NOT relax 89/90/15. Do NOT invent lineups.

## Exclusive scope
- engine/parlay_rules.py (NHL confirmed role helper + core_status/admit wiring for NHL props ONLY — keep NBA behavior)
- engine/blowout.py freeze_lineup if needed for NHL
- recorder/sources.py NHL lineup capture if broken
- feeds/lineups if present
- tests
- research/loop_runs/confident_picks_wave7_2026-10-28/W1_SUMMARY.md

## Goals
1. Define NHL confirmed participation evidence: e.g. confirmed forward/defense lines or explicit scratch list from recorder — player must be confirmed IN lineup (not scratched). Document definition in code docstring.
2. Stamp pregame_starter/in_lineup for NHL props when evidence exists before cutoff; else leave null (fail closed).
3. Re-run placeable offline for 2026-10-28; report admitted count. If still 0, explain (no NHL confirmed captures that day, etc.).
4. Tests: confirmed NHL skater admits when p/ask ok; scratched rejects; missing evidence rejects; NBA path unchanged.

Done: tests + summary with before/after admitted.
