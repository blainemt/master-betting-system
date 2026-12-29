# CLA-160 helper files

Everything here was produced with single-line `jq` on 2026-12-27. Python and DuckDB are refused in the parallel runner, so the parquet files in `data/cbb` were not read. Nothing here opens a SQLite database or writes outside this directory. Paths below are relative to the repo root; `R=research/claude_architect/reports`, `OUT=$R/CLA-160_scripts`. Shell variables are shown for readability only: the runner refuses them, so each command was run with full paths.

## Files

| File | Rows | What it is |
|---|---|---|
| `cont_versions.jsonl` | 24 | Distinct versions of `data/cbb/roster_continuity_snapshots.json` (first fetch time per `sha256`, the all-zero receipt of 2026-12-03T06Z removed): `src`, `f`, `teams{espn_id: share}` |
| `cont_csv.jsonl` | 727 | `data/cbb/roster_continuity_2027.csv` as JSON lines: `t`, `c`, `pm` (prior-season minutes) |
| `tg_feat.jsonl` | 2,746 | NCAAB game table, Nov 1–Dec 23 2026 |
| `legs_wf.jsonl` | 25,984 | CLA-085 synthetic tail legs with features |
| `legs_kal.jsonl` | 11,889 | Real Kalshi NCAAB legs (CLA-090 panel) with features |
| `legs_pl.jsonl` | 140,943 | NCAAB player floor, NO-ceiling and minutes-floor legs |
| `legs_nba.jsonl` | 13,215 | Real Kalshi NBA legs (CLA-053 panel) with the team's as-of bench state |
| `res_*.jsonl` | | Harness output, one row per cell and feature |
| `cla160_bench_continuity_shadow.py` | | Prototype with a self-test. **Not executed** |

## Field guide

`tg_feat.jsonl`: `id` (ESPN game id), `day` (Eastern date), `dayn` (days since 1970-01-01), `d1`, `lined`, `neutral`, `sp` (HOME closing spread, negative = home favoured), `ou`, `sh`, `sa`, `ot`, `fav` (`h`/`a`, from CLA-061), `cv` (fetch time of the continuity version used), and for `H` and `A`:

- `t` ESPN team id; `ng` prior games; `ngc` prior competitive D1 games (decided by 12 or fewer);
- `bsh` raw bench share over all prior games (null under 3); `bsh5` same over the last five;
- `bshc` bench share over prior competitive D1 games (null under 2); `n10`, `n10c` mean count of players with 10+ minutes;
- `cont` as-of roster continuity (null before Nov 4 and for ids under 3,000 prior-season minutes); `contf` latest version (look-ahead; validation only);
- `abm`, `atm`, `an10`: this game's realised bench minutes, team minutes and 10+ minute count. Outcomes, never features.

Leg files share `grp` (cell), `dn` (day number), `y` (1 = hit), `p` (base probability), `x{feature: value}`.

- `legs_wf.jsonl` features: `cF`, `cD`, `cmin`, `csum`, `cdif` (continuity, favourite and underdog); `bF`, `bD`, `bsum`, `bdif` (`bshc`); `rF`, `rD`, `rsum`, `rdif` (`bsh`); `nsum`, `ndif` (`n10c`); vendor snapshot columns `kb*` (`Bench`), `kc*` (`Continuity`), `ke*` (`Exp`). `p` = CLA-085 `p1`.
- `legs_kal.jsonl`: `grp` = first three letters of the market + side (`tot_no` is NO Over); `la` ask, `lm` mid, `c1` production `cal_p`, `o` (`h`/`a` side of the named team, null on totals). Symmetric features `cmin`, `csum`, `bsum`, `bmin`, `rsum`, `nsum`; team-oriented `cT`, `cO`, `cdif`, `bT`, `bO`, `bdif`, `ndif` (null on totals).
- `legs_pl.jsonl`: `grp` in `{pts,reb,ast}_{fl90,ce90}` and `min_fl90`, each also with `_star` (prior mean minutes 28+). Floors: rung at least 5 points (2.5 rebounds or assists) under the 10-game mean with window probability 0.90+. Ceilings: rung 5–18 points (2.5–8) over the mean with window probability of a break 0.10 or less; `y` = 1 when the NO side hits. Features `b` (`bshc`), `r` (`bsh`), `n` (`n10c`), `c` (`cont`), `ob`, `oc` (opponent).
- `legs_nba.jsonl`: `grp` = stat + side; `p` mid; `ask`; `w` quote width; `mm` panel mean minutes; `ng` prior team games; `lag` days since the state was last updated; features `b`, `r`, `n` for the player's team.

## Program 1: game table `tg_feat.jsonl`

```
cat $R/CLA-069_scripts/game_feats_2027.jsonl $OUT/cont_versions.jsonl $OUT/cont_csv.jsonl $R/CLA-061_scripts/feat.jsonl | jq -s -c 'def mean: if length == 0 then null else (add / length) end; (map(select(.src == "snap")) | sort_by(.f)) as $V | (map(select(.src == "csv")) | reduce .[] as $r ({}; .[$r.t] = $r.pm)) as $PM | (map(select(has("F") and has("fav"))) | reduce .[] as $r ({}; .[$r.id] = $r.fav)) as $FAV | (map(select(has("dayn") and has("h")))) as $G | [$G[] | . as $g | ("h","a") as $sd | $g[$sd] as $me | select($me.act.tm != null and $me.act.tm > 0) | {g: $g.id, dayn: $g.dayn, sd: $sd, t: $me.id, d1: $g.d1, mar: (if $sd == "h" then ($g.sh - $g.sa) else ($g.sa - $g.sh) end), bm: $me.act.bm, tm: $me.act.tm, n10: $me.act.n10}] as $TG | ($TG | group_by(.t) | map(sort_by(.dayn) | . as $a | range(0; length) as $i | $a[$i] as $c | ($a | map(select(.dayn < $c.dayn))) as $h | ($h | map(select(.d1 and ((.mar | if . < 0 then 0 - . else . end) <= 12)))) as $hc | {key: ($c.g + "|" + $c.t), value: {ng: ($h | length), bsh: (if ($h | length) >= 3 then (($h | map(.bm) | add) / ($h | map(.tm) | add)) else null end), n10: (if ($h | length) >= 3 then ($h | map(.n10) | mean) else null end), ngc: ($hc | length), bshc: (if ($hc | length) >= 2 then (($hc | map(.bm) | add) / ($hc | map(.tm) | add)) else null end), n10c: (if ($hc | length) >= 2 then ($hc | map(.n10) | mean) else null end), bsh5: (if ($h | length) >= 3 then ($h[-5:] | (map(.bm) | add) / (map(.tm) | add)) else null end)}}) | from_entries) as $TF | $G[] | . as $g | ($g.day + "T15:00") as $cut | ($V | map(select(.f < $cut)) | last) as $v | ($V | last) as $vl | def side($sd): $g[$sd] as $me | ($TF[$g.id + "|" + $me.id] // {}) + {t: $me.id, cont: (if $v == null then null elif (($PM[$me.id] // 0) < 3000) then null else $v.teams[$me.id] end), contf: (if (($PM[$me.id] // 0) < 3000) then null else $vl.teams[$me.id] end), abm: $me.act.bm, atm: $me.act.tm, an10: $me.act.n10}; {id: $g.id, day: $g.day, dayn: $g.dayn, d1: $g.d1, lined: $g.lined, neutral: $g.neutral, sp: $g.spread, ou: $g.ou, sh: $g.sh, sa: $g.sa, ot: $g.ot, fav: $FAV[$g.id], cv: ($v.f // null), H: side("h"), A: side("a")}' > $OUT/tg_feat.jsonl
```

Point-in-time guards: bench history uses `select(.dayn < $c.dayn)`; continuity uses the latest version with `.f < day + "T15:00"`.

`cont_versions.jsonl` came from:

```
jq -c 'map(select((.teams | [.[]] | add) > 1)) | group_by(.sha256) | map(min_by(.fetched_at)) | sort_by(.fetched_at) | .[] | {src: "snap", f: .fetched_at, teams}' data/cbb/roster_continuity_snapshots.json
```

## Program 2: walk-forward harness

Adapted from `CLA-143_scripts/q03_wf_harness.jq`; the change is the per-feature null filter and the numeric day key. Shown for `legs_wf.jsonl`. For other leg files only the feature list `$FE` and the row mapping that builds `$ALL` change.

```
jq -s -c 'def lg: (. / (1 - .)) | log; def sg: 1 / (1 + ((0 - .) | exp)); def clip: if . < 0.002 then 0.002 elif . > 0.998 then 0.998 else . end; def cse(f): (map(f) | add / length) as $m | ((group_by(.sd) | map((map(f - $m) | add) | . * .) | add | sqrt) / length); def fit0($R): reduce range(0; 8) as $i (0; . as $a | (reduce $R[] as $r ({g: 0, h: 0}; (($r.o + $a) | sg) as $p | .g += ($r.y - $p) | .h += ($p * (1 - $p)))) as $G | $a + ($G.g / $G.h)); def fit($R): reduce range(0; 8) as $i ({a: 0, c: 0}; . as $w | (reduce $R[] as $r ({ga: 0, gc: 0, haa: 0, hac: 0, hcc: 0}; (($r.o + $w.a + $w.c * $r.z) | sg) as $p | ($p * (1 - $p)) as $v | .ga += ($r.y - $p) | .gc += (($r.y - $p) * $r.z) | .haa += $v | .hac += ($v * $r.z) | .hcc += ($v * $r.z * $r.z))) as $g | ($g.hcc + 1) as $hcc | ($g.gc - $w.c) as $gc | ($g.haa * $hcc - $g.hac * $g.hac) as $det | {a: ($w.a + (($hcc * $g.ga - $g.hac * $gc) / $det)), c: ($w.c + (($g.haa * $gc - $g.hac * $g.ga) / $det))}); def hq: {n: length, hit: (if length > 0 then (map(.y) | add / length) else null end), q: (if length > 0 then (map(.p0) | add / length) else null end)}; ["cmin","csum","cdif","cF","cD","bsum","bdif","bF","bD","rsum","rdif","nsum","ndif","kbsum","kbdif","kcmin","kcsum","kcdif","kesum","kedif"] as $FE | (map({cell: .grp, sd: .dn, y: .y, pb: .p, f: .x})) as $ALL | ($ALL | group_by(.cell))[] | . as $all | .[0].cell as $cell | ($all | map(.sd) | unique) as $D | ($D | length) as $nd | [range(1; 4) as $b | {b: $b, d0: $D[($nd * $b / 4 | floor)], d1: (if $b == 3 then 999999 else $D[($nd * ($b + 1) / 4 | floor)] end)}] as $folds | $FE[] as $fn | ($all | map(select(.f[$fn] != null))) as $af | select(($af | length) >= 200) | [$folds[] as $F | ($af | map(select(.sd < $F.d0))) as $tr | ($af | map(select(.sd >= $F.d0 and .sd < $F.d1))) as $te | select(($tr | length) >= 100) | ($tr | map(.f[$fn]) | add / length) as $m | (($tr | map((.f[$fn] - $m) * (.f[$fn] - $m)) | add / length) | sqrt) as $s | select($s > 0) | ($tr | map({o: (.pb | clip | lg), z: ((.f[$fn] - $m) / $s), y: .y})) as $R | fit($R) as $w | fit0($R) as $a0 | $te[] | (.pb | clip | lg) as $o | ((.f[$fn] - $m) / $s) as $z | {sd: .sd, y: .y, z: $z, p0: (($o + $a0) | sg), p1: (($o + $w.a + $w.c * $z) | sg), c: $w.c, b: $F.b}] as $P | select(($P | length) > 0) | {cell: $cell, f: $fn, n: ($P | length), nd: ($P | map(.sd) | unique | length), hit: ($P | map(.y) | add / length), c: ($P | group_by(.b) | map(.[0].c * 1000 | round / 1000)), B0: ($P | map((.p0 - .y) * (.p0 - .y)) | add / length), dB: ($P | map(((.p1 - .y) * (.p1 - .y)) - ((.p0 - .y) * (.p0 - .y))) | add / length), seB: ($P | cse(((.p1 - .y) * (.p1 - .y)) - ((.p0 - .y) * (.p0 - .y)))), b0: ($P | map(select(.p0 >= 0.9)) | hq), b1: ($P | map(select(.p1 >= 0.9)) | {n: length, hit: (if length > 0 then (map(.y) | add / length) else null end), q: (if length > 0 then (map(.p1) | add / length) else null end)}), tz: ($P | [map(select(.z < (0 - 0.43))), map(select(.z >= (0 - 0.43) and .z <= 0.43)), map(select(.z > 0.43))] | map(hq)), tz90: ($P | map(select(.p0 >= 0.9)) | [map(select(.z < (0 - 0.43))), map(select(.z >= (0 - 0.43) and .z <= 0.43)), map(select(.z > 0.43))] | map(hq))}' $OUT/legs_wf.jsonl > $OUT/res_wf.jsonl
```

Output fields: `cell`, `f`, `n` test legs, `nd` test dates, `c` training coefficient per fold, `B0` base Brier, `dB` Brier change (negative = better), `seB` its date-clustered standard error, `b0`/`b1` the 90%+ bucket under each model, `tz` hit rate by tercile of the training-standardised feature, `tz90` the same for legs with `p0` ≥ 0.90.

Row mappings used for the other runs:

| Output | Input | `$FE` | Mapping before `{cell, sd, y, pb, f}` |
|---|---|---|---|
| `res_kal.jsonl` | `legs_kal.jsonl` | `cmin csum bsum bmin rsum nsum cT cO cdif bT bO bdif ndif` | `select((.la - .lm) <= 0.02) \| ., (select(.la >= 0.88) \| .grp = (.grp + "_hi"))` |
| `res_pl.jsonl` | `legs_pl.jsonl` | `b r n c ob oc` | floors as they are; ceilings reduced to the lowest qualifying rung per player-game (`group_by(.grp + "\|" + .g + "\|" + .id) \| map(min_by(.k))`) |
| `res_nba.jsonl` | `legs_nba.jsonl` | `b r n` | `select(.w < 0.05) \| ., (select(.ask >= 0.88) \| .grp = (.grp + "_hi"))` |

## Run times and traps

- The harness does about 20,000 row-iterations a second. 20 features on four 6,500-leg families took just over 10 minutes and was stopped at the default background cap after three families (`res_wf.jsonl` ends in a truncated line). Start long fits with a timeout of 25 minutes, or split by family.
- `roster_continuity_snapshots.json` holds one all-zero receipt. Filter on the sum of values before taking "latest".
- The harness needs a numeric day key. Its last fold ends at the number 999999, and `jq` orders every number before every string, so a string date would leave the last fold empty. `legs_nba.jsonl` therefore carries `dn` as a day number next to the text date `dt`.
- KenPom `Bench` and `Continuity` are on different scales from the twins (33.2 against 35.7, 22.0 against 26.7). Do not carry thresholds across.
- `legs_nba.jsonl` uses `tip + 2 h` on the panel's Pacific timestamp read as UTC, which equals true tip minus 6 hours; it keeps the same game and same-evening games out of the team state.
