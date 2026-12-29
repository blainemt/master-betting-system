# CLA-520 scripts (NHL-01 cross-sport transfer)

All programs ran as single-line inline `jq` in the Claude Architect parallel runner (Dec 28, 2026, 12:27–1:05 AM PT; `python3` needs approval there). Report: `../cla-520_cross_sport_transfer_shot_attempt_to_sog_conversion_blocked.md`. Use absolute paths on both sides of every redirect (`R` below stands for `/workspace/master-betting/research/claude_architect/reports`).

## Build order

1. `nhl_j520.jsonl` (8,113 rows): `cat R/CLA-507_scripts/nhl_prod_join.jsonl R/CLA-499_scripts/nhl_pred.jsonl | jq -n -c` reduce into maps keyed `g_p` (rows with `.q` versus feature rows), emit the join with `pd g p grp mt y q gen st n f_acc f_blk f_hi la lb pa pb`.
2. `res_nhl_terciles.jsonl`: train-window tercile cuts (`q(a;p)` = sorted value at floor(n·p)), residual `y[k] − q[k]`, player-clustered T3 − T1 (`cl(k)`: group by player, sum residuals, var = Σr²/n²). Folds as in the report, §2.3. Features iterated as `("f_acc","f_blk","f_hi") as $fe | .[$fe]`.
3. `res_nhl_tilt_wf.jsonl`: two-regressor OLS on centred `f_acc` and `f_blk` by closed-form 2×2 solve, plus the two solo slopes; ΔBrier on test with player-clustered SE.
4. `res_nhl_85pool.jsonl`: test rows with `q[0] ≥ 0.85`, terciles of `miss = −f_acc − f_blk`, `f_blk` and `f_acc`, by group.
5. `nhl_d26.jsonl`: `cat nhl_j520.jsonl CLA-499_scripts/nhl_asof.jsonl CLA-239_scripts/replay_compact.jsonl | jq -n -c` dispatching on `.q` (training rows for the frozen slope), `.h` (keep each player's latest as-of row and add that game's own counts to get the season-to-date `blk`/`att`), `.d == "2026-12-26"` (forward rows). Keep only rows with `R[0][1]` non-null and `gen < start`. Slopes are frozen on forwards with `pd < 2026-12-23`.
6. `res_nhl_d26.json`: forwards with `n ≥ 5`. Fixed cuts 0.185/0.25; tilt `q + s·(fb − mb)` clipped to [0.005, 0.995].
7. `nba_asof3.jsonl`: `jq -s -c` over `CLA-067_scripts/pg.jsonl`, sorted by date. Per player (minutes > 0), emit prior season 3PA/3PM/minutes and a last-10 window of `[tpa, tpm]`, then update.
8. `nba_legs3.jsonl`: `cat nba_asof3.jsonl CLA-053_scripts/nba_panel_box.jsonl | jq -n -c`. Join `player_threes` legs on `gid|lowercase letters-only name`. League 3P% is pooled from the as-of outcomes (0.3553). Features `p3s` (k = 30), `vol10`, `luck10`, `hot`; keep `l10_n ≥ 5`.
9. `res_nba_threes.json`: cuts from legs with `dt < 2026-12-15`; residual `hit − mp`; date-clustered SE.
10. `ncaab_tg.jsonl`: `cat data/cbb/summaries/*.json | jq -c` (background, about 2 min). Guard `header.competitions[0].date < "2026-12-27T08:00Z"`. Team statistics are parsed from `boxscore.teams[].statistics` `name/displayValue` pairs (`fieldGoalsMade-fieldGoalsAttempted` split on "-").
11. `ncaab_asof.jsonl`: join to `CLA-044_scripts/analysis_2027.jsonl` on game id. Sort by date and accumulate per team `fga, efgn, ba` (opponent blocks), `bd` (own blocks), `ofga`, and a last-5 `[efgn, fga]` window. Emit lined games with both teams `n ≥ 4`.
12. `res_ncaab_totals.jsonl`, `res_ncaab_control.jsonl`: November cuts; outcomes mean `tres`, `tres ≥ 15`, `tres ≤ −15`; double sort by close-total terciles (143.5 / 152.5); `luck_n8` restricted to both teams `n ≥ 8` with train before Dec 8.

## jq traps hit this run

- Inside `[range(3)] | map(. as $b | map(...))`, the inner `map` runs on the number `$b`. Bind the array first (`($P|map(select(...))) as $c`).
- The last-5 eFG equals season eFG for teams with ≤ 5 games, so a November `luck` tercile is degenerate (cuts −0.001/0). Require `n ≥ 8`.

## Golden values

- `nhl_j520.jsonl`: 8,113 rows; 5,383 forwards; mean `f_blk` 0.2672 (all skaters).
- Forwards pooled Nov 15–Dec 22, `f_blk` 1+: T1/T2/T3 n 871/1,064/773, T3 − T1 +6.1 pp, t 3.05.
- Forwards Nov 15 fold, `f_blk` solo 1+: ΔBrier −0.00032 ± 0.00012.
- Dec 26: 394 rows, 257 forwards; frozen `mb` 0.21772, `s1` 0.24234, `s2` 0.30299; ΔBrier −0.00046 / −0.00143.
- NBA: 2,740 joined threes legs; league 3P% 0.35527.
- NCAAB: 2,757 team-box games; 1,564 as-of lined games (633 Nov, 931 Dec); residual SD 16.69.
