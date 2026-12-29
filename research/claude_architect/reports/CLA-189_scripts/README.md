# CLA-189 scripts and extracts

Walk-forward checks of the "Top gaps we are NOT doing yet" list in
`research/discovery/external_models_gap_audit_2026-12-23.md`. Built 2026-12-27 in the
Claude Architect parallel runner, where Python and DuckDB are refused. Everything is a
single-line `jq` program run from the repository root. `S=` below stands for
`research/claude_architect/reports`; write the full path when running (shell variables
are refused in the runner).

`cla189_gap_shadow_proto.py` was written by hand and never executed.

## Files

| File | Rows | Fields |
|---|---|---|
| `ew_rows.jsonl` | 6,123 | NBA player-game: `g` game id, `k` letters-only name, `tm`, `d` slate date (tip − 8 h), `n` prior games, actual `min pts reb ast tpm`, `E[0..7]` = `{m, p, r, a, t}` minutes and per-minute rates at half-lives 1, 2, 3, 5, 10, 20, 40, flat |
| `sse_by_date.jsonl` | 40 | per slate date (rows with `n ≥ 5`): `mse[j]` minutes squared error, `sse.<stat>[i][j]` squared error of rate half-life `i` × minutes half-life `j` |
| `sel_by_date.jsonl` | 32 | per test date: `ps` per-stat `[i, j]` choice, `gh` global index, `mh` minutes index, test errors `e`, `em` |
| `legs_hl.jsonl` | 13,215 | Kalshi NBA tracker legs with `pf pg pp` (flat, global, per-stat projection) and `l5 l10 l20` leg-hit shares |
| `legs_feat.jsonl` | 13,215 | adds `mid w s r` (anchor ratio), `qprod qf qg qp qanc` (normal-curve probabilities), `fps fpg ftl fr` (tilt features) |
| `team_anchor.jsonl` | 214 | team-game: `S` summed points means, `PM` summed projected minutes, `np` players, `T` market team total, `act` actual points |
| `goalie_wf.jsonl` | 6,352 | NHL team-game: `ck` cell, `p` walk-forward P(No.1 starts), `y`, `gga`, `tot` |
| `ladders.jsonl` | 4,790 | NBA player-stat ladders: `r[]` = `{k, q, w, ev}` rung, YES-probability mid, width, event result |
| `ladder_inv.jsonl` | 295 | tail rungs priced from the main rung at production dispersion: `pmed pmean pline` |
| `ladder_grid.jsonl` | 295 | the same at six dispersion multipliers (0.25, 0.4, 0.5, 0.65, 0.8, 1) |
| `dabble_tl.jsonl` | 419 | graded Dabble NBA legs with `l5 l10 l20` at the Dabble line |

Inputs: `CLA-053_scripts/{box_rows,nba_panel_box,fc_rows}.jsonl`, `CLA-082_scripts/pg82.jsonl`,
`CLA-182_scripts/panel.jsonl`, `CLA-110_scripts/tg.jsonl`, `CLA-088_scripts/legs_u.jsonl`.

## Programs

### P1 half-life projections (`ew_rows.jsonl`)

```
jq -c -s 'group_by(.k) | map(sort_by(.dte)) | .[] | . as $gs | range(0; length) as $i | $gs[$i] as $r | select($r.min > 0) | ($gs[0:$i] | map(select(.min > 0)) | reverse) as $pr | select(($pr|length) >= 3) | [1,2,3,5,10,20,40,100000] as $H | {g:$r.g, k:($r.k|gsub("[^a-z]";"")), tm:$r.tm, d:(($r.dte[0:16] + ":00Z") | fromdateiso8601 - 28800 | todate | .[0:10]), n:($pr|length), min:$r.min, pts:$r.pts, reb:$r.reb, ast:$r.ast, tpm:$r.tpm, E:[ $H[] as $h | ($pr | to_entries | map(.value + {w: pow(0.5; (.key / $h))})) as $w | ($w|map(.w)|add) as $sw | ($w|map(.w * .min)|add) as $sm | {m:($sm / $sw), p:(($w|map(.w * .pts)|add) / $sm), r:(($w|map(.w * .reb)|add) / $sm), a:(($w|map(.w * .ast)|add) / $sm), t:(($w|map(.w * .tpm)|add) / $sm)} ]}' S/CLA-053_scripts/box_rows.jsonl > S/CLA-189_scripts/ew_rows.jsonl
```

### P2 squared error per date, then walk-forward choice

```
jq -c -s 'map(select(.n >= 5)) | group_by(.d) | .[] | . as $rs | {d:$rs[0].d, n:($rs|length), mse:[range(0;8) as $j | ($rs|map((.E[$j].m - .min) | . * .)|add)], sse:( [["p","pts"],["r","reb"],["a","ast"],["t","tpm"]] | map(. as $s | {key:$s[0], value:[range(0;8) as $i | [range(0;8) as $j | ($rs | map(((.E[$i][$s[0]] * .E[$j].m) - .[$s[1]]) | . * .) | add)]]}) | from_entries)}' ew_rows.jsonl > sse_by_date.jsonl
```

Selection (`sel_by_date.jsonl`): for test index `t` in 8..39, sum the matrices of dates
`0..t−1`; per stat take the `[i, j]` with the smallest sum; the global index is the `h`
minimising `Σ_stat C[stat][h][h] / C[stat][7][7]`; the minutes index minimises summed `mse`.
Test error is the test date's own matrix entry at the chosen indices.

Check values (32 test dates, 4,256 player-games): RMSE flat / global / per-stat — points
6.0340 / 6.0203 / 6.0066; rebounds 2.4929 / 2.4895 / 2.4759; assists 1.8298 / 1.8252 /
1.8196; threes 1.2573 / 1.2569 / 1.2559; minutes 6.4419 / 6.3437 / 6.1473. Last fold:
`ps = {p:[6,2], r:[7,2], a:[7,1], t:[6,2]}`, `gh = 4`, `mh = 1`.

### P3 leg join (`legs_hl.jsonl`, `legs_feat.jsonl`)

`cat ew_rows.jsonl sel_by_date.jsonl pg82.jsonl nba_panel_box.jsonl | jq -c -n 'foreach inputs as $r (state; update; emit)'`
dispatching on a field only one file has (`E`, `gh`, `wp`, `ticker`). Join key is
`gid + "|" + letters-only lowercase player`. `l5/l10/l20` come from the `wp wr wa`
windows of `pg82.jsonl` (prior games only, most recent last; no threes). `legs_feat`
adds, with `s = +1` for YES and `−1` for NO:

```
mid = (ask + bid)/2            w = ask − bid
qX  = Φ(s · (projection_X − thr + 0.5) / sd)      X in prod (production mean), f, g, p
fps = s · (pp − mean)/sd       fpg = s · (pp − pg)/sd
ftl = l10 − mid
r   = T / (S · 240 / PM)       fr = s · mean · (r − 1)/sd      qanc uses mean · r   (points legs only)
```

Φ is the Abramowitz–Stegun 7.1.26 error-function form. Mean |qprod − production mp| = 0.024.

### P4 one-parameter tilt on the mid, refit before each test date

```
jq -c -s 'def lg: (. / (1 - .)) | log; def sgm: 1 / (1 + ((0 - .)|exp)); def fit($rows; $f): reduce range(0; 10) as $i (0; . as $b | ($rows | map((((.mid|lg) + ($b * .[$f]))|sgm) as $p | [(.[$f] * (.hit - $p)), (.[$f] * .[$f] * $p * (1 - $p))]) | [(map(.[0])|add), (map(.[1])|add)]) as $gh | if $gh[1] > 0 then ($b + ($gh[0] / $gh[1])) else $b end); def cl(f): (group_by(.d) | map({n:length, s:(map(f)|add)})) as $c | ($c|map(.n)|add) as $N | (($c|map(.s)|add) / $N) as $m | ($c|length) as $D | {diff:$m, se:(if $D < 2 then 0 else ((($c | map((.s - (.n * $m)) | . * .) | add) * $D / ($D - 1)) | sqrt) / $N end), n:$N, D:$D}; map(select(.w < 0.055 and .mid >= 0.6 and .mid <= 0.985)) as $all | ["fps","fpg","ftl","fr"][] | . as $f | ($all | map(select(.[$f] != null))) as $R | ($R | map(.d) | unique) as $ds | [range(5; ($ds|length)) as $t | $ds[$t] as $D | fit(($R | map(select(.d < $D))); $f) as $b | ($R | map(select(.d == $D)) | map(. + {b:$b, pm:(((.mid|lg) + ($b * .[$f]))|sgm)}))[]] as $T | {f:$f, test_n:($T|length), b_min:($T|map(.b)|min), b_max:($T|map(.b)|max), all:($T | cl(((.pm - .hit) | . * .) - ((.mid - .hit) | . * .))), hi_yes:($T | map(select(.mid >= 0.9 and .side == "yes")) | cl(((.pm - .hit) | . * .) - ((.mid - .hit) | . * .))), hi_no:($T | map(select(.mid >= 0.9 and .side == "no")) | cl(((.pm - .hit) | . * .) - ((.mid - .hit) | . * .)))}' legs_feat.jsonl
```

Check values (Brier change against the mid, all test legs): `fps` +0.00006 ± 0.00004
(n 7,939); `fpg` +0.00010 ± 0.00008; `ftl` +0.00005 ± 0.00018 (n 5,626); `fr` +0.00046 ±
0.00026 (n 2,086).

### P5 team anchor (`team_anchor.jsonl`)

`cat pg82.jsonl fc_rows.jsonl box_rows.jsonl | jq -c -n 'reduce inputs …'`: tip and
market fields from `pg82` (`T = tot/2 − tsp/2`), actual points from box rows, forecast
rows grouped by `e|tm` and fetch stamp `f[0:19]`. Keep the latest fetch with
`f[0:16] < tip[0:16]`, then `unique_by(.k)` (the extract repeats player rows), then sum
`player_points[0]` and `pm` over players with a non-zero mean.

Check values: 214 team-games; mean `S` 127.53, `PM` 275.95, `T` 111.69, actual 111.90;
RMSE `T` 10.809, `S·240/PM` 11.652; slope of `(act − S240)` on `(T − S240)` 0.809 (SE 0.136).

### P6 starting-goalie cells (`goalie_wf.jsonl`)

Rows of `tg.jsonl` with `n1id` and `n1share` present, grouped by date in order. Cell key =
`B|S` (second night of a back-to-back) + `P|N` (No.1 played the previous game) +
`lo|md|hi` (`n1share` under 0.55, under 0.70, else). Prediction =
`(cell wins + 5 · base) / (cell games + 5)` from strictly earlier dates, `base` = running
rate (0.55 before any data). State updates after each date.

Check values: Brier 0.2018 against 0.2491 (2025-26, n 2,592); 0.1950 against 0.2483
(2026-27, n 1,168).

### P7 ladder inversion (`ladders.jsonl`, `ladder_inv.jsonl`, `ladder_grid.jsonl`)

Ladders: NBA rows of `CLA-182_scripts/panel.jsonl`; ticker minus its last field is the
ladder key, the last field is the rung; YES-probability mid `q = mid` (YES rows) or
`1 − mid` (NO rows), averaged when both sides are tracked.

Main rung: the tight rung with `q` in 0.35–0.65 nearest 0.5. Tail rungs: tight, `q ≥ 0.88`
or `q ≤ 0.12`. NB2 survival and inversion:

```
def nbsf($k; $mu; $al): (1 / $al) as $r | (1 - ([range(0; $k)] | map(. as $x | ((($x + $r)|lgamma) - ($r|lgamma) - (($x + 1)|lgamma) + ($r * (($r / ($r + $mu))|log)) + ($x * (($mu / ($r + $mu))|log))) | exp) | add));
def solve($k; $q; $al): reduce range(0; 40) as $i ([0.05, 90]; ((.[0] + .[1]) / 2) as $m | if nbsf($k; $m; $al) < $q then [$m, .[1]] else [.[0], $m] end) | (.[0] + .[1]) / 2;
```

Median reading `mu = solve(k0; q0; alpha)`; mean reading
`mu = (k0 − 0.5) + sqrt(line + alpha·line²) · Φ⁻¹(q0)`. Production alpha: points 0.24,
rebounds 0.14, assists 0.104, threes 0.144 (lower-quartile or constant values of
`(sd² − mean)/mean²` in `fc_rows.jsonl`). Walk-forward: for test date index 4 onward pick,
for each reading, the multiplier with the smallest summed squared error to outcomes on
earlier dates.

Check values: in sample at production alpha, floors (146) mid 0.9155, median 0.8834, mean
0.8569, realised 0.9384; ceilings (149) mid 0.0726, median 0.0923, mean 0.0610, realised
0.0336. Walk-forward (test from 2026-12-07): floors (134) Brier mid 0.05717, median
0.05642, mean 0.05687; ceilings (130) 0.03177, 0.03221, 0.03016.

### P8 Dabble lights (`dabble_tl.jsonl`)

`cat box_rows.jsonl legs_u.jsonl | jq -c -n 'foreach inputs …'`: box rows stored per
letters-only player key; each graded NBA full-game leg takes that player's rows with slate
date before the slip date, maps the stat name token by token (`points`, `rebounds`,
`assists`, `threes`, summed for combined stats) and scores More as `value > line`, Less as
`value < line`.

Check values: 419 legs, 216 with ten prior games, 170 of those with a Dabble price; bands
red / yellow / green = 24 / 118 / 28 legs hitting 41.7% / 67.8% / 57.1%.

### P9 placed-leg cross-check of the last-10 bands

`grep "KXNBA" research/loss_autopsy/legs_all.jsonl | jq -c -s '…'`: keep rows with
`result` hit or miss, `ask` 0.90–0.99, `l10_side_rate` present and `n_prior ≥ 10`;
`unique_by([.ticker, .side, .slate_date])`; band green `l10_side_rate ≥ 0.999`, yellow
`≥ 0.9`, else red; compare hit rate with the ask, errors clustered by `slate_date`.

Check values: 1,020 unique legs, none protected; green 494 legs 94.33% against 93.23c;
yellow 368 legs 90.22% against 92.33c; red 158 legs 90.51% against 92.08c.

## Traps met

- `fc_rows.jsonl` repeats player rows inside a fetch; without `unique_by(.k)` a team shows
  about 20 players and 375 projected minutes.
- A `null` standard error (one date in a cell) stops a program that multiplies it; guard
  with `if $D < 2 then 0 …`.
- `jq` object keys named `in` were avoided (`ia`, `ib`) because `in` is a builtin.
- The box rows skip Nov 18–30, so half-lives in "games" skip those games.
