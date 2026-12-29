# CLA-163 helper files

Everything here was produced with inline `jq` on 2026-12-27. Python, DuckDB and `jq -f` are refused in the headless worker, so each program was pasted as one line. Nothing here reads a SQLite database or writes outside this directory.

## Order the files were made in

| Step | Input | Program | Output |
|---|---|---|---|
| 1 | `cat data/raw/nba_v2/summary/*.json` | `q01_nba_possessions.jq` (`jq -c`) | `nba_poss.jsonl`, 344 rows |
| 2 | `nba_poss.jsonl` | flatten per team and per player; slate date = UTC tip minus 8 hours | `nba_tg.jsonl` (688), `nba_pg.jsonl` (7,221) |
| 3 | `nba_tg.jsonl` + `nba_pg.jsonl` + `../CLA-147_scripts/legs147x.jsonl` | as-of state per leg date (rows with `sd` strictly earlier), join on athlete id and opponent abbreviation | `nba_legs163.jsonl` (13,174) |
| 4 | `nba_legs163.jsonl` | the `q02_wf_harness.jq` logic, with `src == "panel"` legs under 5c wide mapped to `{cell: mk/side, sd, y: hit, pb: (ask + bid)/2, f}`; this run kept unrounded outputs | `nba_wf163.jsonl` (72) |
| 5 | `nba_tg.jsonl` + `../CLA-085_scripts/nba_feat.jsonl` | as-of game features for games where both teams have 5+ prior games | `nba_gf163.jsonl` (266) |
| 6 | `../CLA-069_scripts/game_feats_2027.jsonl` + `../CLA-119_scripts/kal_tot2.jsonl` | game-level features from `h.f`, `a.f`, `L`; join on `gid` | `ncaab_kal163.jsonl` (6,122) |
| 7 | `ncaab_kal163.jsonl` | harness, rows with `la − pb < 0.025` | `ncaab_kal_wf163.jsonl` (10) |
| 8 | `game_feats_2027.jsonl` + `../CLA-085_scripts/ncaab_wf_legs.jsonl` | join on `id`; baseline `p0` | `ncaab_wf163_rows.jsonl` (25,936), `ncaab_wf163_res.jsonl` (20) |
| 9 | `../CLA-069_scripts/legs_p_v3.jsonl` | five weekly folds from day 20780; six-weight logistic by Newton steps (ridge 1) on `b, fav, imp_rel, abs_spread, ou` | `ncaab_pl163_rows.jsonl` (22,864) |
| 10 | `ncaab_pl163_rows.jsonl` | harness | `ncaab_pl163_res.jsonl` (12) |

One-off `jq -s` passes (not saved as files) produced: the validity and reliability tables (report §3.2), process and market correlations (§4), protected-leg buckets and game-clustered slopes (§7.3), NO-ceiling slopes (§7.4), NBA tail slopes (§7.5), Dabble buckets (§7.7), and the stress tests (§8). Each is defined in the report section that quotes it.

## Row formats

- `nba_poss.jsonl`: `id`, `dt`, `teams[{id, ab, ha, sc}]`, `agg{team_id: {n, ls, ln, fs, fn, tr6, tr8, tr10, trp, sD, sL, sM, sX, sP, sd, em7, pts}}`, `pl{athlete_id: {t, fga, pts, tfga, tpts}}`, `box{team_id: {fga, fta, orb, tov, fbp, stl}}`. `ls/ln` = possession seconds and timed possessions; `trp` = points on 8-second transition possessions; `sd` here is the count of dead-ball (team rebound) starts.
- `nba_tg.jsonl`: `id, ts, sd` (slate date), `t, tid, opp, ha, sc, osc`, own `n, ls, ln, fs, fn, tr8, tr6, tr10, trp, liv, em7, pts`, opponent `on, ols, oln, otr8, otrp, oliv`, `fbp, ofbp` (official fast-break points), `bp` (box possessions), `stl`.
- `nba_pg.jsonl`: `id, sd, a` (athlete id), `t, fga, pts, tfga, tpts`.
- `nba_legs163.jsonl`: `src` (`panel` or `prot`), `mk, side, sd, nm, id, t, opp, thr, ask, bid, cp, mp, hit, res, ng, og, gp, L{tr, apl, ptr, tfs}`, `f{tr_exp, apl_exp, tr_g, apl_g, opp_trd, opp_apld, ptr, ptr_x, tfs}`.
- `nba_gf163.jsonl`: `id, sd, g, L, m{ou, sp, tres, mres, total, ot}`, `f{tr_g, apl_g, tr_gap, apl_gap}`, `s[2]` per-side as-of rates and realised values, `act{tr, apl, n}`.
- `ncaab_kal163.jsonl`: `cell` (`tot/no`, `tot/yes`), `sd` (date), `y, pb` (last mid), `la` (last ask), `soff, off, ptab, c1, gid, ou, sp, g`, `f{tr_sum, apl_g, apl_gap, tr_gap, inter}`.
- `*_res.jsonl` and `*_wf163.jsonl`: one row per cell × feature. `nba_wf163.jsonl` keeps raw values (`dB`, `seB`, `dLL`, `seLL`, `b0`, `b1`, `tz`, `s90{b, se}`); the NCAAB files keep rounded ones (`dB4` = Brier change × 10^4, `zB`, `b0/b1` = [legs, hit %, stated %], `tz` = [legs, hit − stated in points] by third, `s90` = [points per SD, z]).

## Traps met

- In a jq object literal a value with a binary operator needs its own parentheses: `{a: (x / y)}`.
- `select(.zB <= -2)` is true when `.zB` is missing, because null sorts below numbers.
- A team-level feature has one value per game, so a tercile table over legs overstates evidence by the legs-per-game count. Cluster by opponent-game before reading it.
- Several rungs of one game sit in the same tercile. Re-run any tail-total bucket with one leg per game.
- `nba_wf163.jsonl` z-values are unrounded; the NCAAB result files store z to one decimal.

## Not executed

`cla163_possession_shadow.py` was written here and never run. `q01` and `q02` were run inline; the `.jq` files hold the same single-line text.
