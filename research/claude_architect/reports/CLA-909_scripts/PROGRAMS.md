# CLA-909 scripts: season-forward walk-forward of the drive / paint twin

Report: `../cla-909_walk_forward_validation_drives_and_paint_touches.md`. Research only.

Built December 30, 2026 (PT) with inline one-line `jq` programs. `python3 -c` was refused in this runner, so `cla909_season_forward_shadow.py` was **never executed**. No SQLite database was opened. No game dated on or after December 27, 2026 was read past its header date: the extract drops any 2026-27 summary whose `header.competitions[0].date` is at or after `2026-12-27T08:00Z` before it touches plays or scores (two files on disk fall in that range).

`R` below stands for `/workspace/master-betting/research/claude_architect/reports`. Type the path out when re-running, because shell variables are refused in the runner.

## Files

| File | Rows | Content |
|---|---:|---|
| `pgA.jsonl` | 1,237 | One row per game in `data/nba_factors/summary_slim` (2025-26 regular season, plus one stray October 2026 game that is de-duplicated later). `pl[]` = per player: `pts`, `reb`, `ast`, `fga`, `fgm`, `tpa`, `fta`, `trip`, `drv`, `drvm`, `pnt`, `rim` |
| `pgB.jsonl` | 344 | Same layout for `data/raw/nba_v2/summary` (2026-27, through the Dec 25 ET slate). Adds `ou`, `sp` (pickcenter close) and `bx[]` (box minutes, points, rebounds, assists, FGA) |
| `feat909.jsonl` | 17,640 | 20-game window. `k: "p"` player rows (16,050 in 2025-26, 326 in 2026-27) and `k: "g"` game rows |
| `feat909_w12.jsonl` | 23,459 | 12-game window. Player rows 19,724 + 2,408; game rows 1,107 + 220 (these game rows carry `hm`, `aw`, `ou`) |
| `feat909c.jsonl` | 38,386 | Both windows (`W` = 20 or 12) with the opponent controls `opa` (points allowed), `ofa` (FGA allowed), `otp` |
| `j909.jsonl` | 6,961 | Real Kalshi NBA legs (CLA-607 `j607b.jsonl`, Dec 3-25) joined on game id + athlete id to the 12-game-window 2026-27 features |
| `res_wf_w20.jsonl`, `res_wf_w12.jsonl` | 84 each | Walk-forward results, base model M0 (no opponent control) |
| `res_wf_m1.jsonl` | 168 | Walk-forward results, base model M1 (opponent points and FGA allowed in the base), both windows |
| `res_real_legs.jsonl` | 48 | Real 85%+ legs: gap to the mid by feature tercile, date-clustered slope, forward split |
| `res_game_totals.jsonl`, `res_game_totals_b.jsonl`, `res_game_totals_ctl.jsonl` | 2 each | Game-total index tests |
| `cla909_season_forward_shadow.py` | | Prototype parser, as-of feature builder and log-only shadow row. Not executed |

## Twin rules (identical for both seasons, text only)

- Shot: play type matches `Shot|Layup|Dunk|Hook|Bank|Roll` and does not match `Turnover|Foul|Rebound`.
- Drive attempt (`drv`): a shot whose type contains "Driving".
- Paint attempt (`pnt`): a two-pointer whose text distance is 8 ft or less (when the text has no distance: type matches `Layup|Dunk|Tip|Roll|Hook`). Rim (`rim`): 4 ft or less.
- Free-throw trip (`trip`): a "Free Throw - 1 of N" play.
- Points: the change in home + away score on the play, credited to the first athlete. Assists: second athlete on a made shot whose text contains "assists".
- The 2025-26 files carry no shot coordinates, so the CLA-143 lane rule (17 <= x <= 33) cannot be used there. The distance rule runs on both seasons.

## Extract check

| Check | 2025-26 | 2026-27 |
|---|---:|---:|
| Team-games where summed player points equal the final score | 2,305 / 2,474 (93.2%) | 634 / 688 (92.2%) |
| Player-games where points equal the box | no box on disk | 7,476 / 7,578 (98.7%) |
| Rebounds equal the box | | 7,520 / 7,578 (99.2%) |
| Assists equal the box | | 7,543 / 7,578 (99.5%) |
| FGA equal the box | | 7,228 / 7,578 (95.4%) |

## Program outline

All programs were pasted inline between single quotes. Each is one line, with no apostrophes and no `#`.

P1 extract (run once per season folder, output `pgA.jsonl` / `pgB.jsonl`):
`cat <folder>/*.json | jq -c '<normalise either layout to {s, g, d, comp, ou, sp, plays[{p,t,x,h,a,tm,ath}], bx}> | <walk plays by index, score delta = (h+a) - previous (h+a)> | <classify per the twin rules> | group_by(.id) -> pl[]'`

P2 features (`cat pgA.jsonl pgB.jsonl | jq -s -c`):
1. `unique_by(.g)`; season A when the date is before `2026-08`, else B.
2. Team table: for each season + team, sorted by date, index `i >= 8`: mean over the earlier games of drives allowed (`od`), paint attempts allowed (`opn`), FGA allowed (`ofa`), points allowed (`opa`), points for. Keyed by game id + team.
3. Player table: for each season + athlete, sorted by date, index `i >= W`: window `l = a[i-W:i]`, history `h = a[0:i]`.
   - Rungs: `kf = sorted(l)[2]` and `kc = sorted(l)[17] + 1` for W = 20; `[1]` and `[10] + 1` for W = 12. Points and assists.
   - Base inputs: window mean and SD; `hrF` = share of `h` at or above `kf`; `hrC` = share of `h` below `kc`; `n = i`.
   - Features: `d20` = drives per game over `l`; `dsh` = drives / team drives; `ddiet` = drives / FGA; `pdiet` = paint attempts / FGA; `trip` = trips per game; opponent `od`, `opn` from step 2.

P3 walk-forward harness (`jq -s -c` on the feature file):
- Classes: `PF` points floor (`muP >= 10`, `kfP >= 5`, y = pts >= kf); `PC` points NO ceiling (`muP >= 10`, y = pts < kc); `AF` assists floor (`muA >= 3`, `kfA >= 1`); `AC` assists NO ceiling (`muA >= 3`).
- Base M0: logistic on `[1, cushion, hr, n/50]`, cushion = (mean - kf) / max(SD, 1) for floors and (kc - mean) / max(SD, 1) for ceilings (0.5 floor on the SD for assists). Base M1 adds `(opa - 115) / 5` and `(ofa - 89) / 3`.
- Folds: test months 2026-01, 2026-02, 2026-03, 2026-04 with training = every 2025-26 row dated before the test month. Fold `B`: train on all of 2025-26, test on 2026-27 with nothing refitted.
- Features are standardised with the training fold's mean and SD. Each feature is fitted as a two-parameter offset logistic on top of the base logit (6 Newton steps, ridge 0.001). `JOINT` fits all seven plus `ddiet x od` at once.
- Output per class x set x feature: `n`, `dates`, `hit`, `p0` (base mean), `B0`, `dB` = Brier(augmented) - Brier(base), `se` (date-clustered), `t`, `b0` (rows with base p >= 0.90), `b1` (rows with augmented p >= 0.90), `tz` (feature terciles at z = +-0.43: n, hit, base mean).

P4 real legs (`jq -s -c` on `j909.jsonl`): legs with last pre-tip mid >= 0.85, width <= 0.05 and mid < 0.995, grouped by market + side. Per feature: standardise inside the cell, slope of (hit - mid) on z with a date-cluster sandwich, tercile table, and a forward split (fit on Dec 3-14, score Dec 15-25).

P5 game totals (`jq -s -c` on the `k: "g"` rows of `feat909_w12.jsonl`): index = both teams' as-of drives for + drives allowed (`drive`) or paint attempts for + allowed (`paint`); `base` = (A points for + B points allowed + B points for + A points allowed) / 2. One- and two-variable OLS of `tot - base` (and `tot - ou` in 2026-27) on the standardised index.

## Traps met

- `jq --arg` was refused ("Shell expansion syntax in paths"). Loop over classes inside the program instead.
- An object value of the form `{a: X - Y}` is a jq syntax error. Wrap it: `{a: (X - Y)}`.
- `(expr1, expr2) as [$a, $b]` on numbers kills the run with exit code 5. Bind each value with its own `as`.
- Reading a results file while the background job is still writing gives "Unfinished JSON term". Wait for the completion notice.
- The crude game-total base averages offence and defence, so it is under-dispersed. Any index that correlates with the base shows a spurious slope against `tot - base` unless the base is in the regression (report section 6).
- The twin's level is not stationary across seasons (drives per team-game 19.4 in Nov 2025 against 17.8 in Nov 2026). Standardise inside the current season.
