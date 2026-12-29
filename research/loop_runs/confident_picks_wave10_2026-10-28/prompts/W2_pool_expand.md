# Worker 2 — Expand placeable pool WITHOUT weakening rules

Repo: /workspace/master-betting. Local commits only for YOUR exclusive files; never push; no orders; no secrets.

## Exclusive write scope
- engine/placeable.py (coverage expansion only; must still call unchanged parlay_rules.admit)
- scripts/game_lines/* only if needed to feed placeable from cached game lines
- related tests: tests/test_placeable.py, tests/test_live_placeable.py
- research/cal89/placeable_expand_2026-10-28.json (or similar research JSON)
- research/loop_runs/confident_picks_wave10_2026-10-28/W2_SUMMARY.md
- ui_placeable.py only if needed to show new market kinds honestly

Do NOT change Model≥89, ask≤90¢, gap≤15pp, starter/NHL participation gates in engine/parlay_rules.py.

## Goals
1. Inventory which market kinds can currently enter placeable.build (NBA props YES, NHL unders, game ML/spread/total, NFL, etc.).
2. Expand the **scored/candidate pool** so game lines, spreads, totals, NHL, and NFL (if slate cached) are evaluated when model≥89 and ask≤90 can exist — without relaxing admit().
3. Use cached master/snapshots/Kalshi ladder only; no live spend that burns Odds API below 10k floor.
4. Report counts: scored by league/market; numeric 89∩90∩gap; full admit after lineup gates.
5. If expansion yields 0 admits, document structural reasons (e.g. NBA YES max model@ask≤90 ≈87.5%).
6. Commit exclusive files: `Wave10 W2: expand placeable pool (rules unchanged)`

## Done when
W2_SUMMARY.md has a table of cohort counts and whether any fully admitted legs exist from non-prop or game-line paths.
