# CLA-161 helper files

Everything here was produced with single-line `jq` programs. Python, DuckDB, `jq -f` and every gzip or zstd reader were refused in the headless worker. Nothing here reads a SQLite database or writes outside this directory. `R` below stands for `research/claude_architect/reports`.

## Files

| File | Rows | Content |
|---|---|---|
| `nba_bench_state.jsonl` | 688 | One row per NBA team-game of 2026-27 (344 games in `CLA-147_scripts/g147.jsonl`). `g`, `sd` (slate date = tip UTC − 10 h), `ts`, `t`, `opp`, `ha`, `mar`, `pl` = `[[athlete_id, started 0/1, minutes], …]`, `bm` (bench minutes tonight), `n10` (players at 10+ minutes tonight), `i` (team game index on disk), `pre` (state from the 10 games before this one; null under 5), `post` (state including this game), `jprev` (rotation overlap with the previous game) |
| `ncaab_bench_state.jsonl` | 5,514 | Same for NCAAB (window 8, needs 4, blowout 20). `dayn` = days since 1970-01-01 (Eastern date), `ish` (home), `pre`, `jprev`, `stprev` (starters new since the previous game). No `pl`, no `post` |
| `nba_legs161.jsonl` | 13,591 | Every row of `CLA-147_scripts/legs147x.jsonl` (13,215 `src: "panel"`, 376 `src: "prot"`) with `tm` (last team before the slate date), `b` (that team's `post` state from its last game before the slate date), `pn`, `psr`, `pmm`, `pmsd` (player's last 10 appearances before the slate date) |
| `ncaab_legs161.jsonl` | 11,846 | NCAAB rows of `CLA-090_scripts/legs_fl.jsonl` with a last quote before tip and a state for both teams: `m`, `side`, `gid`, `thr`, `la` (last ask), `lm` (last mid), `c1`, `hit`, `c` (tip date), game-level means `bsd`, `bsdnb`, `bpl`, `n10m`, `n10sd`, `jac`, `stchg`, `inst` |
| `ncaab_player_ref.jsonl` | 34,208 | NCAAB player-games with 4+ earlier appearances: `min`, `pts`, `mar`, `sp` (absolute closing spread), `fav`, `n10m` (team, earlier 8 games), `np`, `nnb` (earlier non-blowout games), `sr` (earlier start share), `rm` / `rmn` (earlier mean minutes: all games / non-blowout), `rp` / `rpn` (points) |
| `dabble_nba161.jsonl` | 476 | Graded Dabble NBA legs from `CLA-088_scripts/legs_u.jsonl` with `b` and player fields (team from the slip, player id through a letters-only lowercase name) |
| `nba_slopes.jsonl` | 160 | `[market, side, band, feature, legs, points per SD, z]` |
| `nba_buckets.jsonl` | 60 | `[family, feature, tercile, legs, dates, hit %, ask %, [diff, SE], Brier(ask), [cuts]]` |
| `nba_wf.jsonl` | 30 | `[family, feature, test legs, test dates, hit %, Brier mid, Brier baseline arm, Brier feature arm, [difference, SE]]` |
| `nba_robust.json`, `nba_controls.json`, `nba_asof_flags.json`, `nba_volstarter_wf.json` | — | Report sections 7 and 8 |
| `ncaab_real_results.json`, `ncaab_f03.json` | — | Report sections 5.1 and 5.3 |
| `cla161_bench_stability_shadow.py` | — | Shadow builder prototype. **Never executed.** Run `--selftest nba_bench_state.jsonl` first |

State block fields (`pre`, `post`, `b`): `n` games in window, `bsd`, `bmm`, `bsdnb`, `n10m`, `n10sd`, `jac`, `stchg`, `bpl`, `nbp`. Definitions are in report section 3.

## Shared definitions

```
def mean: if length==0 then null else (add/length) end;
def sdv: if length<2 then null else (mean as $m | ((map((. - $m)*(. - $m))|add)/(length - 1)) | sqrt) end;
def jac($a;$b): (($a - ($a - $b)) | length) as $i | (($a + $b) | unique | length) as $u | if $u==0 then null else ($i/$u) end;
def feats($mn;$bl): . as $w | if length<$mn then null else ([range(1;length) as $k | jac($w[$k].rot; $w[$k - 1].rot)]) as $j | ([range(1;length) as $k | (($w[$k].st - $w[$k - 1].st) | length)]) as $sc | ([$w[] | select((.mar|fabs) < $bl) | .bm]) as $nb | ([$w[].pl[] | .[0]] | unique) as $ids | ([$ids[] as $id | [$w[] | (.pl | map(select(.[0]==$id)) | .[0])] as $v | ($v | map(select(. != null))) as $pv | select(($pv|length) >= 3 and ((($pv | map(.[1]) | add) / ($pv|length)) < 0.5)) | [$v[] | if . == null then 0 else .[2] end] | select(mean >= 5) | sdv]) as $bp | {n: length, bsd: ([$w[].bm]|sdv), bmm: ([$w[].bm]|mean), bsdnb: (if ($nb|length)>=4 then ($nb|sdv) else null end), n10m: ([$w[].n10]|mean), n10sd: ([$w[].n10]|sdv), jac: ($j|mean), stchg: ($sc|mean), bpl: (if ($bp|length)>0 then ($bp|mean) else null end), nbp: ($bp|length)} end;
def cs(f): length as $n | ((map(f) | add) / $n) as $m | (group_by(.sd) | map((map(f) | add) - length * $m)) as $d | ($d | length) as $C | [$m, ((($d | map(. * .) | add) * $C / ($C - 1) | sqrt) / $n)];
def slope: length as $n | ((map(.x)|add)/$n) as $mx | ((map(.y)|add)/$n) as $my | (map((.x - $mx)*(.x - $mx))|add) as $sxx | ((map((.x - $mx)*(.y - $my))|add)/$sxx) as $b | (group_by(.c) | map(map((.x - $mx)*((.y - $my) - $b*(.x - $mx)))|add)) as $u | ($u|length) as $C | {b: $b, se: (((($u|map(. * .)|add) * $C/($C - 1))|sqrt)/$sxx), n: $n, C: $C};
```

`cs(f)`: mean of `f` and its standard error clustered on `.sd`. `slope`: one-regressor least squares on rows `{c, x, y}` with a cluster-robust standard error. Multi-regressor fits use `dot`, `solve` and `ols` from `R/CLA-147_scripts/README.md` section 3 with the column z-scoring wrapper described under "Controls" below.

## Builders

NBA team state (`feats(5;15)`, window 10):

```
jq -s -c '<mean, sdv, jac, feats> [ .[] | . as $g | ((.dt[0:16] + ":00Z") | fromdateiso8601) as $ts | (($ts - 36000) | strftime("%Y-%m-%d")) as $sd | .teams[] as $t | ($g.teams | map(select(.a != $t.a)) | .[0]) as $o | ([$g.players[] | select(.t == $t.a and ((.min // 0) > 0)) | [.id, (if .s then 1 else 0 end), .min]]) as $pl | {g: $g.id, sd: $sd, ts: $ts, t: $t.a, opp: $o.a, ha: $t.ha, mar: ($t.s - $o.s), pl: $pl, bm: ([$pl[] | select(.[1]==0) | .[2]] | add // 0), rot: ([$pl[] | select(.[2] >= 10) | .[0]] | sort), st: ([$pl[] | select(.[1]==1) | .[0]] | sort)} | .n10 = (.rot | length) ] | group_by(.t) | map(sort_by(.ts) | . as $gs | range(0; length) as $i | ($gs[$i] + {i: $i, post: ($gs[([0, $i - 9] | max):($i + 1)] | feats(5;15)), pre: (if $i == 0 then null else ($gs[([0, $i - 10] | max):$i] | feats(5;15)) end), jprev: (if $i==0 then null else jac($gs[$i].rot; $gs[$i - 1].rot) end)}) | del(.rot, .st)) | .[]' R/CLA-147_scripts/g147.jsonl > nba_bench_state.jsonl
```

NCAAB team state: `cat R/CLA-069_scripts/pbp_game_2027.jsonl R/CLA-044_scripts/analysis_2027.jsonl | jq -s -c`, index the rows that have `.day` by `id`, emit one row per team of each row that has `.pl` (players as `[id, starter, minutes]`, margin from `mh` signed for the team), group by team, sort by `dayn`, `pre = $gs[max(0, i − 8):i] | feats(4;20)`.

NBA leg join (date-based, so legs without a box score keep a state):

```
cat nba_bench_state.jsonl R/CLA-147_scripts/legs147x.jsonl | jq -s -c '<mean, sdv> (map(select(.src == null))) as $S | (map(select(.src != null))) as $L | ($S | reduce .[] as $r ({}; reduce $r.pl[] as $p (.; .[$p[0]] += [[$r.sd, $r.t, $p[1], $p[2]]]))) as $P | ($S | group_by(.t) | map({key: .[0].t, value: (sort_by(.ts) | map({sd, post}))}) | from_entries) as $T | $L[] | . as $l | (($P[($l.id // "x")] // []) | map(select(.[0] < $l.sd)) | sort_by(.[0])) as $h | (if ($h|length) > 0 then $h[($h|length) - 1][1] else null end) as $tm | ($h | .[([0, (length - 10)] | max):]) as $h10 | (if $tm == null then null else (($T[$tm] // []) | map(select(.sd < $l.sd)) | if length > 0 then .[length - 1].post else null end) end) as $b | {src, mk, side, sd, g, nm, id, opp, thr, ask, bid, cp, mp, hit, res, inbox, tm: $tm, b: $b, pn: ($h10|length), psr: ($h10 | map(.[2]) | mean), pmm: ($h10 | map(.[3]) | mean), pmsd: ($h10 | map(.[3]) | sdv)}' > nba_legs161.jsonl
```

The Dabble and placed-ticket joins are the same program with a name-to-id map built from `g147.jsonl` (`.players[].n`, lowercase letters only) and the slip's or ledger's own date. Use `($l.team // "x")` and `($l.player // "x")`: a null key stops jq with "Cannot index object with null".

## Analysis passes

Common filter for tracked legs: `.src=="panel" and .b != null and .pn >= 5 and .bid != null and (.ask - .bid) < 0.05 and .hit != null`. *PROT legs: `y = (.res=="hit")`, voids dropped, price = ask.

| Report section | Program outline |
|---|---|
| 4 | Pearson correlations over rows with `pre != null`; "deviation" = `.bm - .pre.bmm`; halves split at the median slate date |
| 5.1, 6.1 | For each market × side × band × feature with enough legs: z-score the feature inside the group, `slope` of `(hit − price)`, cluster = slate date |
| 5.1, 6.2 | Terciles at the group's own 33rd and 67th percentiles; `cs(.y - .ask)` |
| 5.2, 6.5 | Join `CLA-085_scripts/*_wf_legs.jsonl` on game id to both teams' `pre`; `slope` of `(y − pc)` |
| 5.3 | `ncaab_player_ref.jsonl`, rows with `sr >= 0.5 and rm >= 20 and nnb >= 3`; floors `min >= rm - 8`, `min >= rmn - 8`, `pts >= floor(0.4*rp)`, `pts >= floor(0.4*rpn)`; `ols` on z-scored `n10m` alone and with `sp`, `fav` |
| 6.3 | `def wf($f)`: dates sorted, test dates = `$D[4:]`; on each, training = earlier rows; `d0` = training mean of `(y − q)`; tercile cuts from training; tercile shift = `(sum(y − q) + 50*d0)/(n + 50)`; `p0 = clip(q + d0)`, `p1 = clip(q + shift)`; clip to [0.01, 0.995]; `q` = mid for tracked legs |
| 7, 8.1 | As-of flag: cut = training 67th percentile of `n10m` (YES 90c+) or 80th percentile of `pmsd` (NO 80c+), re-estimated per test date; flagged against unflagged with `cs` |
| 7, 8.2 Controls | Rows `{c: .sd, y: (.hit - .ask), xr: [flag], xs: [controls]}`; `x = [1] + xr + z-scored xs`; `ols`. Spread and trailing garbage rate come from `R/CLA-117_scripts/feat.jsonl` keyed `g + "|" + id` (`tsp`, `T.gtl`), so only legs with a box score have them |
| 8.2 Mechanism | Tonight's minutes from `nba_bench_state.jsonl` `pl`, keyed `g + "|" + id`; compare with `pmm` |
| 8.3 | `research/loss_autopsy/legs_all.jsonl`, `sport == "nba"`, `result` in hit / miss; unique leg = `ticker + side + slate_date` |

## Traps met

- `legs_fl.jsonl` holds NBA player legs only; it has no NBA total or spread leg, so the NBA tail-total cell in report section 6.5 has no real-leg check.
- The walk-forward function returns nothing for a family with four or fewer slate dates (the *PROT legs); it does not fail.
- Dividing a Brier difference by 100 before a helper that rounds to 0.1 prints zeros. Round Brier differences at 1e-6.
- Five `jq -s` passes ran side by side without stalling; the heaviest pass (walk-forward, 35 family × feature arms attempted, 30 with output) took under two minutes in the background.
- The clock ran slower than it felt: the whole brief took about 30 minutes.
