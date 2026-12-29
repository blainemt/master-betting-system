# Worker 1 — Fix RotoWire NHL lines parser against real 2026-10-28 HTML

No push/orders/commit.

Fixture HTML saved at research/loop_runs/confident_picks_wave9_2026-10-28/nhl_lineups_sample.html (also /tmp/nhl_lineups.html). Live page uses classes like `lineup is-nhl`, `lineup__player`, and `is-confirmed` (count=5), NOT the literal strings "Confirmed Lines"/"Confirmed Lineup".

## Exclusive scope
- recorder/nhl_lines.py, tests/test_recorder_nhl_lines.py
- W1_SUMMARY.md in wave9 dir

## Goals
1. Parse matchups, home/away abbrevs, player names from lineup__player, map to events.
2. status=confirmed only when matchup/lineup has explicit is-confirmed (or equivalent real markup you verify in the fixture). Otherwise projected.
3. Scratches from lineup__inj / Scratch labels as appropriate — fail closed.
4. Tests against the saved fixture must produce matched rows for WSH/PHI etc.
5. Do not relax admission rules.

Done: tests pass with fixture producing >0 projected or confirmed rows; summary.
