# CLA-148 scripts: referee crew whistle rate, walk-forward validation

All numbers in the report came from single-line `jq` programs (Python and DuckDB are refused in the parallel runner). `R` below is `research/claude_architect/reports`, `S` is this folder.

## Files

| File | Rows | Built from | Fields |
|---|---|---|---|
| `nba_hist.jsonl` | 3,660 | `research/context/ref_history/nba_games_refs.csv` | `gid`, `d`, `s` (season start year), `h`, `a`, `refs` (normalised names), `mins`, `pf`, `fta`, `pts` |
| `nba_2026.jsonl` | 346 (344 unique) | `R/CLA-067_scripts/pg.jsonl` | same; `pf`/`fta` are sums of player box lines, `mins` from player minutes |
| `nba_crew.jsonl` | 4,004 | the two above | `cw`, `cf`, `ct` as-of crew index on fouls, free throws, points per 48; `nmin`, `nav` prior games (after 0.6 season carry-over); `w`, `f`, `t` realised; `lgw`, `lgf`, `lgt` as-of league mean; `ew`, `ef`, `et` residual after league and team adjustment |
| `nba_legs_crew.jsonl` | 13,215 | `nba_crew` + `R/CLA-053_scripts/nba_panel_box.jsonl` | `gid`, `dt`, `mk`, `side`, `thr`, `ask`, `bid`, `cp`, `hit`, `player`, `j` (joined), `cw`, `cf`, `nmin`, `T` (crew bucket, cuts −0.8326 / −0.2090 from the 2025-26 index) |
| `wf_nba_legs.jsonl` | 2,286 | `nba_legs_crew` | walk-forward test rows: `k` class, `y`, `p0` ask, `cp`, `p1` crew-adjusted |
| `nhl_g.jsonl` | 4,354 | `R/CLA-084_scripts/feat.jsonl` + `research/context/ref_history/nhl_games_refs_asof.csv` | `w` power-play chances, `f` penalty minutes, `t` total goals, `fc` the history file's own crew index |
| `nhl_crew.jsonl` | 4,354 | `nhl_g` | same layout as `nba_crew` |
| `ncaab_g.jsonl` | 2,757 | `data/cbb/summaries/*.json` | `refs`, `h`, `a` (ESPN team ids), `pts`, `pf`, `fta`, `ts`; `per` is always null |
| `ncaab_crew.jsonl` | 2,696 | `ncaab_g` + `R/CLA-119_scripts/kt_rows.jsonl` (minutes) | same layout as `nba_crew`, plus `nh`, `na` team prior games; K = 40, Kt = 4 |
| `nfl_ref.jsonl` | 7,340 | `data/raw/nfl_games.csv` (columns 14 total, 30 total_line, 44 referee) | `g`, `s`, `d`, `x` as-of referee mean of total minus close (K = 40), `n`, `r` realised |
| `ctx_off.jsonl` | 176 | `research/context/2026-12-*.json` | pregame officials per NBA/NHL game: `k`, `ev`, `tip`, `fa` fetch time, `refs`, `nix` (NBA production indices), `hix` (NHL production indices) |
| `cla148_crew_shadow.py` | — | — | unexecuted Python prototype of the rater and shadow row |

## Traps

- `research/context/ref_history/nhl_games_refs_asof.csv`: 2026 rows carry a placeholder date (2026-12-31) and blank teams; take date and teams from `R/CLA-084_scripts/feat.jsonl` by game id. Referees stop at game 2026020419 (Nov 28).
- `nba_games_refs_asof.csv` has blank crew columns for all of 2023-24 (burn-in) and only two 2026 rows.
- ESPN NCAAB summaries carry no period count in `header.competitions[0].status`; overtime must come from another table.
- A cyclic-shift placebo with step 7 on 84 games returns to the identity every 12 shifts. Use step 1.
- `map(...) | add / length` on an empty group aborts the whole program; guard small cells.
- Context files key NHL games with ESPN abbreviations (`TB`, `NJ`, `LA`); the league tables use `TBL`, `NJD`, `LAK`. The first two letters (three for the New York teams) plus the date is a unique key.

## The rater (NBA form)

```
cat S/nba_hist.jsonl S/nba_2026.jsonl | jq -s -c 'def z: {n:0,w:0,f:0,t:0}; def upd($k; $e): .[$k] = ((.[$k] // z) | .n += 1 | .w += $e.w | .f += $e.f | .t += $e.t); def rate($o; $k; $K): ($o[$k] // z) | {n: .n, w: (.w/(.n+$K)), f: (.f/(.n+$K)), t: (.t/(.n+$K))}; 100 as $K | 8 as $Kt | 30 as $m0 | 0.6 as $dec | unique_by(.gid) | map(select((.refs|length) >= 2 and .pf != null and .mins > 0) | .w = (.pf*48/.mins) | .f = (.fta*48/.mins) | .t = (.pts*48/.mins)) | sort_by(.d) | group_by(.d) | reduce .[] as $G ({L:{}, T:{}, R:{}, P:null, cs:null, out:[]}; ($G[0].s) as $s | ($s|tostring) as $sk | (if .cs != null and .cs != $s then ((.L[(.cs|tostring)]) as $o | .P = {w:($o.w/$o.n), f:($o.f/$o.n), t:($o.t/$o.n)} | .R |= map_values({n:(.n*$dec), w:(.w*$dec), f:(.f*$dec), t:(.t*$dec)})) else . end) | .cs = $s | . as $st | ($st.L[$sk] // z) as $l | (if $st.P == null then (if $l.n > 0 then {w:($l.w/$l.n), f:($l.f/$l.n), t:($l.t/$l.n)} else {w:([$G[].w]|add/length), f:([$G[].f]|add/length), t:([$G[].t]|add/length)} end) else {w:(($l.w + $m0*$st.P.w)/($l.n+$m0)), f:(($l.f+$m0*$st.P.f)/($l.n+$m0)), t:(($l.t+$m0*$st.P.t)/($l.n+$m0))} end) as $lg | [$G[] | . as $g | rate($st.T; $g.h + "|" + $sk; $Kt) as $th | rate($st.T; $g.a + "|" + $sk; $Kt) as $ta | [$g.refs[] | rate($st.R; .; $K)] as $rr | {g: $g, dl: {w: ($g.w - $lg.w), f: ($g.f - $lg.f), t: ($g.t - $lg.t)}, e: {w: ($g.w - $lg.w - $th.w - $ta.w), f: ($g.f - $lg.f - $th.f - $ta.f), t: ($g.t - $lg.t - $th.t - $ta.t)}, row: {gid: $g.gid, d: $g.d, s: $s, cw: ($rr|map(.w)|add), cf: ($rr|map(.f)|add), ct: ($rr|map(.t)|add), nmin: ($rr|map(.n)|min), nav: ($rr|map(.n)|add/length), w: $g.w, f: $g.f, t: $g.t, lgw: $lg.w, lgf: $lg.f, lgt: $lg.t}}] as $rows | reduce $rows[] as $r (.; .L |= upd($sk; $r.g) | .T |= upd($r.g.h + "|" + $sk; $r.dl) | .T |= upd($r.g.a + "|" + $sk; $r.dl) | reduce $r.g.refs[] as $ref (.; .R |= upd($ref; $r.e)) | .out += [$r.row + {ew: $r.e.w, ef: $r.e.f, et: $r.e.t}])) | .out[]' > S/nba_crew.jsonl
```

NHL: same program on `nhl_g.jsonl` with `w`, `f`, `t` already present (drop the per-48 mapping). NCAAB: K = 40, Kt = 4, one season (no prior-season blend, no carry-over), team key without the season.

## Reusable functions (paste inside a `jq -s` program)

Game-clustered mean and slope of a per-leg quantity (cluster key `.gid`):

```
def cm(f): (map(f)|add/length) as $m | (group_by(.gid) | map((map(f - $m)|add) | .*.) | add) as $v | {m: $m, se: (($v|sqrt)/length)};
def sl(x; r): (map(x)|add/length) as $mx | (map(r)|add/length) as $mr | (map((x-$mx)*(x-$mx))|add) as $sxx | ((map((x-$mx)*(r-$mr))|add)/$sxx) as $b | (group_by(.gid) | map((map((x-$mx)*((r-$mr) - $b*(x-$mx)))|add) | .*.) | add) as $v | {b: $b, se: (($v|sqrt)/$sxx)};
```

One-parameter ridge logistic offset (rows `{x, y, l}` with `l` the base logit):

```
def sig: 1/(1+((0 - .)|exp));
def fitc($rows; $lam): reduce range(0;25) as $i (0; . as $c | ($rows | map(((.l + $c*.x)|sig) as $p | {g: (.x*(.y - $p)), h: (.x*.x*$p*(1-$p))})) as $gh | $c + ((($gh|map(.g)|add) - $lam*$c) / (($gh|map(.h)|add) + $lam)));
```

## Report section to inputs

| Section | Inputs | Filter |
|---|---|---|
| 4 | `nba_crew`, `nhl_crew`, `ncaab_crew`, `nfl_ref` | `nmin >= 10` (NCAAB: `nmin >= 5`, `nh >= 3`, `na >= 3`; NFL: `n >= 8`); cuts from the prior season |
| 5.1–5.3 | `nba_legs_crew` | `j`, `nmin >= 10`, `ask - bid < 0.05`, `ask >= 0.9`; folds by `dt` |
| 5.4 | `nba_legs_crew` + `R/CLA-067_scripts/feat.jsonl` | join on `gid` + letters-only lowercase name; `f.pf36 >= 3.2` |
| 5.5 | `nba_crew` + `R/CLA-082_scripts/oof_all.jsonl` | rows with `y` and `p0`; cluster on `g` |
| 5.6 | `nba_crew` + `R/CLA-088_scripts/legs_u.jsonl` | `lg == "nba"`, graded, join on `ev` |
| 5.7 | `ctx_off` + `nba_legs_crew`; `ctx_off` + `R/CLA-084_scripts/g_2026.jsonl` + `R/CLA-120_scripts/kl.jsonl` | NBA join on `ev`; NHL on date + home key |
| 6.1 | `nba_crew` + `R/CLA-085_scripts/nba_feat.jsonl`, `nba_wf_legs.jsonl` | `ou` and `total` present |
| 6.2 | `nhl_crew` + history CSV columns 21, 22 | veto = pp index > 0.15 or pim index > 0.75 or either index at or above its 2023-24 SD (0.136, 0.761) |
| 6.3 | `ncaab_crew` + `R/CLA-061_scripts/feat.jsonl`, `R/CLA-085_scripts/ncaab_wf_legs.jsonl`, `R/CLA-119_scripts/kal_tot2.jsonl` | games from Dec 1; cuts −0.539 / +0.399 |
| 6.4 | `nfl_ref` + `R/CLA-086_scripts/nfl_wf_legs.jsonl` | family = first two letters of `c` |
| 6.5 | `nba_crew` + `nba_games_refs_asof.csv` columns 31, 33, 35 | `crew_n_prior >= 30`; z scaled on 2024-25 |
