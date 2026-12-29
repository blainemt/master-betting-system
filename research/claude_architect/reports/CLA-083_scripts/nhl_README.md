# CLA-083 NHL helper files

Computed 2026-12-26 with inline single-line `jq` (Python, DuckDB and awk were refused). No SQLite or parquet file was opened. Programs were run by hand; this file was not executed.

## Files

| File | Content |
|---|---|
| `nhl_gctx26.jsonl` | 2026-27 rows of `CLA-060_scripts/gctx.jsonl` (goalie quality before the game, per team-game) |
| `nhl_pg.jsonl` | 11,358 skater-games, 2026-11-02 to 2026-12-22. Built by `cat CLA-060_scripts/sg.jsonl nhl_gctx26.jsonl CLA-068_scripts/feat.jsonl \| jq -s -c` : per player sorted by date, row `i >= 8`, window = previous 20 games. Fields: outcomes `s, g, p, m`; windows `ws, wp, wg`; `toi`, `l3`, `xtoi`; `c` (cumulative PP attempts, points, shots before the date); `pptoi0` (prior-season PP seconds per game); `tt`, `ot` (own and opponent per-game cumulatives before the date); `gq`, `gn1`, `gisn1`, `gb2b` (opposing starter) |
| `nhl_legs.jsonl` | One row per skater-game, stat (`sog`, `pts`, `gls`) and rung for date blocks 1–4. `mu` window mean; `mus = (sum + 5 L) / (n + 5)` with `L` the block-0 position mean; `p0` = negative binomial tail (size 15) for shots, Poisson tail for points and goals, at `mus`; `pe` = add-half window frequency; `rg` = `up` when `mu + d <= k <= mu + dm` ((1.5, 5) shots, (0.5, 3) points, (0.5, 2.5) goals), `fl` when `k <= mu - 1` (shots), else `mid`; flags `f` (`tu, td, pp1, ppn, wg, sg, bu, gb, pu, pl, ssa, sga, pk, hm`); `nf` = count of `tu, pp1, wg, pu, sga` |
| `nhl_oof_sog.jsonl`, `nhl_oof_pts.jsonl`, `nhl_oof_gls.jsonl` | Empty. The 17-weight Newton logistic fits were stopped at the 15-minute background cap. Ignore |

## Flag cuts

`tu`: last-3 ice time minus window mean >= 1.5; `td`: <= -1.5; `pp1`: PP shot-attempt share >= 0.12; `wg`: `gq >= 0.1083`; `sg`: `gq <= 0.0947`; `pu`: pace >= 119.6; `pl`: pace <= 108.2; `ssa`: opponent shots allowed >= 29.4; `sga`: opponent goals allowed >= 3.64; `pk`: opponent short-handed seconds >= 357; `bu`: starter is not the rolling No.1 (46% of rows, not audited, unused); `ppn` matched zero rows (coding slip, untested).

## Passes (report section)

| Section | Pass over `nhl_legs.jsonl` |
|---|---|
| 3.3 | group by stat and region: n, observed, mean `p0`, mean `pe`, Brier of each, clustered `cs(.y - .p0)`; by rung; bins of `p0` of width 0.05 |
| 3.4 | `rg == "up"`: each flag on, flag count, five fixed bands of `gq`, `pace`, `ppsh`, `l3d`, `oga` |
| 3.5 | blocks 2–4: ratio observed / `p0` learned on earlier blocks, global and by flag-count level (0, 1, 2, 3+); Brier of `p0`, global-ratio and level-ratio arms; paired difference with `cs` |
| 3.6, 3.7 | shots floor legs by `p0` band and flag; `up` legs with `p0 <= 0.10` by flag count and by rung above or at-or-below the window maximum |
| 3.7 real legs | `CLA-060_scripts/ft_legs.jsonl` + `ft_results.jsonl` joined on team, tip date, lower-cased `initial. surname` and rung; NO legs with a last pre-game ask above zero; 2,012 of 2,399 joined |

Clustered error: `def cs(f): length as $n | ((map(f) | add) / $n) as $m | (group_by(.sd) | map((map(f) | add) - length * $m)) as $d | ($d | length) as $C | [$m, ((($d | map(. * .) | add) * $C / ($C - 1) | sqrt) / $n)];`
