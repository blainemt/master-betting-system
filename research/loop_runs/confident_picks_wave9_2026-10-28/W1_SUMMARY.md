# Worker 1 — RotoWire NHL parser

Updated only `recorder/nhl_lines.py`, `tests/test_recorder_nhl_lines.py`, and this summary.

The saved 2026-10-28 HTML now yields **20 projected skater rows** for PHI away at WSH home (10 per team), mapped to the supplied event identity and team names. Both POWER PLAY groups are parsed; injury sections and goalie highlights are excluded.

The fixture has no `data-gamedate`. Its explicit selected Today link permits using the fetch receipt's America/New_York date. Missing date without that selected link still fails closed. Unique event matching, abbreviation matching, the existing start-time tolerance, and pregame receipt checks remain unchanged.

All five fixture `is-confirmed` markers belong to goalie highlights. They do not confirm skater participation. Fixture skaters remain projected; the existing explicit confirmed-lines/lineup status path remains supported. Admission rules were not changed.

Only exact Scratch, Scratched, or Healthy Scratch injury labels produce confirmed negative participation rows. IR, IR-LT, Out, Questionable, and empty labels do not. Conflicting active/scratch evidence drops the player, including repeated scratch evidence.

Validation:
- `python3 -m pytest -q tests/test_recorder_nhl_lines.py`: 21 passed, 1 skipped (opt-in live call).
- `python3 -m pytest -q tests/test_recorder_nhl_lines.py tests/test_recorder_confirmed_lineup.py tests/test_nhl_confirmed_lineup.py tests/test_nhl_r2.py`: 54 passed, 1 skipped.
- `git diff --check`: passed.

No live fetch, orders, commit, or push performed.
