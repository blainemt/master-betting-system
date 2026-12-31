# CLA-928 scripts — tempo suppression and pace control, walk-forward pass 4

Report: `../cla-928_walk_forward_validation_tempo_suppression_and_pace_control.md` (written 2026-12-30).
Everything here ran as Python in the `run_claude_architect.py` session. No database was opened.

## Run order

| Step | Command (from the repo root) | Time | Output |
|---|---|---|---|
| 1 | `python3 research/claude_architect/reports/CLA-928_scripts/build928.py` | 2 s | `ncaab928_feat.csv` |
| 2 | `python3 .../analyze928.py` | 18 s | `analyze928.out`, `res928.json`, `wf928.csv.gz` |
| 3 | `python3 .../analyze928b.py` | 100 s | `analyze928b.out`, `res928b.json` |
| 4 | `python3 .../nfl928.py` | 5 s | `nfl928.out`, `res928_nfl.json` |

## Holdout seal

`data/cbb/games.parquet` contains final scores for games on and after December 27, 2026, which are sealed.
`build928.py` drops them in the first statement after the read (`game_day < "2026-12-27"` and
`start_utc < 2026-12-27T08:00Z`) and cuts the box-score files to the surviving game ids. Keep that line first in
any script that reuses these sources. `ncaab928_feat.csv` is safe to read: its newest game is December 23, 2026.

## Sources worth reusing

- `data/cbb/games.parquet`: seasons 2023–2027 (season = ending year), exact scores, half scores, possessions, tempo.
- `data/cbb/team_box_YYYY.parquet`, `player_box_YYYY.parquet`: ESPN box scores per season.
- `data/cbb/closing_lines.parquet`: explicit closing total, spread and moneyline for 2024–2027 (ESPN BET in 2024 and
  2025, mostly DraftKings after). Retrospective closes, not contemporaneous quotes.
- Together: about 16,000 lined D-I games where both teams have 4+ earlier games. Any one-season college
  game-level lead can be replicated on three earlier seasons in seconds.

## `ncaab928_feat.csv` columns

`game_id, season, game_day, neutral, periods, home_id, away_id, home_score, away_score, tempo` (realised),
`n_h, n_a` (earlier games), `muT, muS` (as-of league tempo and steal rate), `t_h, t_a` (tempo effects),
`P` (expected pace), `tsum, mm` (mismatch), `ixT` (tempo product), `cx` (pace control), `sch` (schedule gap),
`sx` (expected steal rate; frozen flag cut 0.10333), `nx` (non-steal turnovers), `al_sum, f_sum` (steals allowed
and forced halves), `stl_rate` (realised), `book, home_spread, total, home_ml, away_ml` (close),
`tot, R` (total and total minus close), `marg`.

## Results in one screen

- Steal-under flag, YES Over close − 20, three earlier seasons: 90.0% flagged vs 90.5% unflagged (3,727 / 10,845
  games), z −0.9. Retired.
- Mismatch → over: negative slope in all three earlier seasons. Retired.
- Monthly expanding walk-forward, 11,305 test games: best feature on the 90% class −4.1e-5 Brier (z −1.4).
- Pace and the under tail: real (z −3.5) but equal to the closing-line scale; pace added to the line z −0.3.
- Player floors and ceilings, 79,680 player-games: opponent tempo adds nothing to a market baseline.
- NFL F533-1: gain under a constant-sigma normal baseline was a level shift; against an empirical baseline z −0.1.

## Traps met in this session

- A Bash `cat > file <<'EOF'` whose body held braces and quotes was refused, and so was a shell `for` loop with
  `${f}`. Create scripts with the Write tool and run them as `python3 path/script.py`.
- Writes outside `research/claude_architect/reports/` are refused by `write_guard_hook.py`, including the
  auto-memory folder. The memory note for this brief was therefore not saved; this README carries its content.
- When a sigma-model challenger beats a constant-sigma normal baseline, compare mean predicted probability with
  the realised rate before crediting the feature (section 9 of the report).
- `closing_lines.parquet` has a `home_ml` of 0 in a few rows; the implied-probability helper warns on divide by zero
  and those rows fall out through the 85% filter.
