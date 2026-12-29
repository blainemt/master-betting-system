# CLA-061 helper files

Everything here was produced with `jq` and `cat` only. `python3` and `duckdb` were refused in the headless worker, and `jq -f` is refused too, so every program was passed to `jq` inline as one line. Nothing here reads a SQLite database or writes outside this directory.

| File | What it is | How it was made |
|---|---|---|
| `feat.jsonl` | 2,233 rows, one per lined D1-against-D1 game, 2026-11-01 to 2026-12-23. Market fields from CLA-044 (`p` = power-de-vigged favourite probability, `sp` = closing spread from the favourite's side, `ou`, `mres` = favourite margin − spread, `tres` = points − closing total), **as-of** style features for favourite (`F`) and underdog (`D`), realised box lines (`FB`, `DB`), and the running league rates (`L`) | `q01_build_feat.jq`, run inline: `jq -s -c '<program>' ../CLA-044_scripts/games_2027.jsonl ../CLA-044_scripts/analysis_2027.jsonl > feat.jsonl` |
| `pbp_marks.jsonl` | 2,747 rows, one per ESPN summary with play-by-play. Score `[home, away]` at half-time, 10:00, 5:00, 4:00, 2:00 and 1:00 left in the second half, end of regulation and final; free-throw attempts and makes and personal fouls in the last 2:00 and 4:00 of regulation by `[home, away]`; largest lead of each side | `q02_pbp_marks.jq`, run inline: `cat data/cbb/summaries/*.json \| jq -c '<program>' > pbp_marks.jsonl` |
| `q01_build_feat.jq`, `q02_pbp_marks.jq` | The two extract programs, verbatim, one line each | Saved for reuse where `jq -f` is allowed |

Both `.jsonl` files are regenerable and safe to delete.

## Feature definitions in `feat.jsonl`

Leak rule: a game's `F`, `D` and `L` use only D1-against-D1 games on an **earlier ET date**. The state is updated after each slate day.

Every rate is a ratio of season-to-date sums, shrunk to the running league rate: `post = (g·raw + k·league)/(g + k)`, `g` = the team's earlier D1 games.

| Key | Raw definition | k |
|---|---|---:|
| `g` | earlier D1 games | |
| `r3` / `d3` | 3PA/FGA, own / allowed | 5 / 12 |
| `ftr` / `dftr` | FTA/FGA, own / allowed | 10 / 10 |
| `tor` / `dtor` | turnovers / possessions, own / forced | 10 / 10 |
| `orr` / `dor` | OREB/(OREB + opponent DREB), own / allowed | 10 / 10 |
| `ftp` | FTM/FTA | 12 |
| `p3` / `dp3` | 3PM/3PA, own / allowed | 35 / 60 |
| `pfr` | personal fouls / possessions | 10 |
| `em` | 100·(points − points allowed)/possessions, multiplied by `g/(g + 6)`. Raw, **not** opponent-adjusted | |

Possessions per game: mean of both teams' `FGA − OREB + TO + 0.475·FTA`. Tempo fields (`tf`, `td`, `nhat`) are CLA-044's as-of values.

Fidelity: season-to-date sums built this way reproduce the KenPom 2026-12-26 snapshot's raw rates at r ≥ 0.9993 on all 365 teams (report §2.3).

## Analysis passes (run inline, not saved verbatim)

All are single `jq -s` programs over `feat.jsonl`, or over `cat feat.jsonl pbp_marks.jsonl` joined on `id` (rows with `.hid` are play-by-play rows; rows with `.F` are feature rows).

| Pass | Output in the report | Definition |
|---|---|---|
| Calibration by tercile | §3.1, §4.3, §5.4, §7.2, §7.3 | Sort by the feature, cut at `floor(n/3)`; hit rate, mean `p`, gap, `z = gap/√(mean p(1−p)/n)` |
| Dispersion | §3.4 | Tercile SD of `mres` and `tres`; log-scale slope per feature SD `b = mean(x_std·(z² − 1))/2`, SE `√(2/n)/2` |
| Upset anatomy | §4.1, §4.2 | Three-point make surprise `3·[(3PM_F − 3PA_F·p3_F) − (3PM_D − 3PA_D·p3_D)]` with the as-of shrunk `p3`; Pearson correlations with `mres` and `tres` |
| Home court | §6 | OLS of (home − away) box difference on the expected home margin from the close; intercept SE `s·√(1/n + x̄²/Sxx)` |
| Endgame and game state | §5.1–5.3, §8 | Points and free throws after the 2:00 mark of regulation by absolute lead at the mark; leader win rate by lead at each mark |
| Archetypes and cushions | §9, §10.2 | Fixed cut-offs from the heavy-favourite terciles; Wilson 95% intervals; survival of a leg placed a fixed number of points from the close |
| Month split | §7.4 | One-parameter logistic with the market logit as offset, Newton steps; fitted on one month, scored on the other; date-clustered SE of the log-loss difference |

## Known gaps

- The two `.jq` files are verbatim copies of the programs that ran inline. They were not re-executed from file, because `jq -f` is refused here.

- `em` is a raw margin, not an adjusted rating. It is a crude stand-in for the efficiency gap; the closing spread is the better measure.
- ESPN types every free throw as `MadeFreeThrow`; makes are the rows with `scoringPlay` true. Checked: play-by-play free-throw attempts equal the box score on non-overtime games (40.97 per game both ways), and the last-2:00 make rate is 73.0%.
- Eight lined games lack usable play-by-play marks; three lack a box score.
- "Neutral" is ESPN's flag. The listed home team on a neutral floor is not random (§6.2).
