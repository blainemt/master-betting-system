# CLA-150 helper files

Built 2026-12-26 PT with single-line inline `jq`. Python and DuckDB are refused in the research runner, so no parquet file was read and the Python prototype here was **not executed**. No database was opened, no production file was edited, no network call was made. `R/` stands for `research/claude_architect/reports/`, `S/` for `R/CLA-150_scripts/`.

## Files

| File | Rows | Built from | Content |
|---|---:|---|---|
| `tg150.jsonl` | 600 | `research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json` | One row per 2026-27 NHL game (Sep 29 to Dec 22). `H` and `A` hold the shooting side's counts keyed `<group>_<type>`. Types: `s` shot on goal or goal, `m` missed, `b` blocked by an opponent, `tb` blocked by a teammate. Groups: strength `ev`, `pp`, `sh`, `ot` (either net empty); shooter position `F`, `D`, `G`; score state at even strength `evL` (shooter leading), `evT`, `evR` (trailing); `p12` periods 1 and 2. Shootouts are dropped. The shooting side comes from the shooter's roster entry |
| `gf150.jsonl` | 600 | `tg150.jsonl` | One row per game with strictly prior-date team sums. `H`/`A` are the two teams as defences: `n` games, `af` attempts faced, `bk` opponent attempts blocked, `bk68` blocks including teammate blocks (the CLA-068 definition), `afe`/`bke` even strength, `afp`/`bkp` short-handed, `afD`/`bkD` and `afF`/`bkF` by shooter position, `afT`/`bkT` score tied, `afr`/`bkr`/`nr` road games only, `sf` shots on goal faced, `mf` misses faced, `oa`/`ob`/`os` own attempts, own attempts blocked, own shots, `gf`/`ga`, `L` last ten games as `[attempts faced, blocks, shots faced]`. `lg` holds the same sums for the league. `RH`/`RA` are this game's realised counts for home and away shooters (never a feature) |
| `hm.jsonl` | 21,600 | `R/CLA-068_scripts/feat.jsonl` | Player-game to team, opponent and home flag |
| `pl150.jsonl` | 12,861 | `gf150.jsonl`, `hm.jsonl`, `R/CLA-068_scripts/joined.jsonl` | Player-games with the production v3 shots pmf `sp` and points pmf `pp`, outcomes `s` and `pts`, and the opposing defence's features `f`: `n`, `idx` (block index, 600 pseudo-attempts), `idx68` (CLA-068 definition), `idxe` (even strength, 500), `idxD`/`idxF` (by shooter position, 250/400), `idx10` (last ten games, 300), `sfa` and `afa` (shots and attempts allowed per game over league, 10 pseudo-games) |
| `legs150.jsonl` | 113,535 | `pl150.jsonl` rows with `f.n >= 10` | One row per player-game and rung: shots 1+ to 6+, points 1+ to 3+. `py` production probability the rung is reached, `y` outcome, `pyt` probability after the elasticity-1 block tilt (shots only), `F` the tilt factor |
| `gam150.jsonl` | 12,615 | `pl150.jsonl` | Count log loss and rung probabilities for tilt strengths 0, 1, 2, 3 |
| `kl150.jsonl` | 2,136 | `gf150.jsonl`, `pl150.jsonl`, `R/CLA-060_scripts/ft_legs.jsonl`, `ft_results.jsonl` | Graded real Kalshi `KXNHLPTS` legs, Dec 3 to Dec 21, last pre-game ask and bid, production `cp`, result `w`, opponent, block index, shots-allowed index and their terciles (`bi`, `bs`; cuts learned on player-games before Dec 3) |
| `nba_tg150.jsonl` | 344 | `data/raw/nba_v2/summary/4019*.json` | NBA team blocks, field-goal and three-point attempts per game |
| `res_wf.jsonl`, `res_dsort.jsonl`, `res_gamma.json`, `res_kalshi.json`, `res_totals.json`, `res_dabble.json`, `res_nba.json` | | the files above | Results quoted in the report |
| `cla150_opp_block_shadow.py` | | report section 10 | Prototype shadow builder. **Not executed.** Run `--selftest` first |

Checks: `tg150.jsonl` totals are 32,948 shots on goal, 17,106 misses and 17,955 blocked events (16,470 by an opponent, 1,485 by a teammate). With the nine goalie attempts removed these match the CLA-068 totals exactly. `idx68` reproduces the CLA-068 index `f.rb` at r = 0.99992.

## Definitions

- Block index of defence T before a game: `((bk + 600 * b_lg) / (af + 600)) / b_lg`, with `b_lg = lg.bk / lg.af` from the same strictly prior-date state.
- Shots-allowed index: `((sf + 10 * s_lg) / (n + 10)) / s_lg`, `s_lg = lg.sf / lg.tg`.
- State update: a game enters team and league sums only when the pass reaches a later date.
- Tilt factor for a shooter: `F = (1 - b * idx - m) / (1 - b - m)` with 2025-26 position priors `b`, `m` = 0.2205, 0.2690 (forwards) and 0.365, 0.2261 (defence). Tilted pmf: `p'(x) = p(x) * F^(g * x) / Z`, `g` the tilt strength.
- Walk-forward blocks: Nov 8 to 21, Nov 22 to Dec 5, Dec 6 to 14, Dec 15 to 22. Tercile cuts, gap corrections and the tilt strength for a block are learned on all rows dated before the block starts.
- Date-clustered standard error of a mean: with per-date sums of deviations `a_d` from the overall mean, `se = sqrt(G / (G - 1) * sum(a_d^2)) / N`. A difference between two terciles uses the root sum of squares of the two errors.
- Leg convention: `q` is the probability the leg wins (for a NO leg `1 - py`), `y` whether it won; gap = hit rate minus mean `q`.

## Programs

Every program is one line with no apostrophes and was pasted inline (`jq -f` is refused). The two build programs (`tg150.jsonl`, `gf150.jsonl`) are printed in full in the report's appendix A. The `res_*` files hold the saved outputs of the analysis passes; `res_printed.md` holds the outputs of the passes that were only printed (team-game validity, arena check, real-leg robustness, the S1 flag check). The cluster function used throughout:

```
def cs(f): length as $n | if $n == 0 then [null, null] else ((map(f) | add) / $n) as $m | (group_by(.d) | map((map(f) | add) - length * $m)) as $dd | ($dd | length) as $C | [$m, (if $C > 1 then ((($dd | map(. * .) | add) * $C / ($C - 1) | sqrt) / $n) else null end)] end;
```

Walk-forward tercile function (`f` is the feature, rows carry `d`, `q`, `y`):

```
def wf($rows; f): [ (["2026-11-08","2026-11-21"],["2026-11-22","2026-12-05"],["2026-12-06","2026-12-14"],["2026-12-15","2026-12-22"]) as $B | ($rows | map(select(.d < $B[0]))) as $tr | ($rows | map(select(.d >= $B[0] and .d <= $B[1]))) as $te | select(($tr|length) >= 60 and ($te|length) > 0) | ($tr | map(f) | sort) as $q | ($q|length) as $n | [$q[($n/3|floor)], $q[(2*$n/3|floor)]] as $c | (($tr | map(.y - .q) | add) / $n) as $g0 | ([0,1,2] | map(. as $b | ($tr | map(select((f|terc($c)) == $b))) as $x | if ($x|length) >= 20 then (($x | map(.y - .q) | add) / ($x|length)) else $g0 end)) as $gt | $te[] | (f|terc($c)) as $b | . + {b: $b, blk: $B[0], a1: ((.q + $g0)|clip), a2: ((.q + $gt[$b])|clip)} ];
```

Team codes: Kalshi and ESPN write `LA`, `NJ`, `SJ`, `TB` (and ESPN `UTAH`) where the league file has `LAK`, `NJD`, `SJS`, `TBL`, `UTA`. Map them before any join; an unmapped join silently keeps 28 teams.
