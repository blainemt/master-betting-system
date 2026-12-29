# CLA-105 scripts and extracts

Everything in the report was computed on 2026-12-26 with inline single-line `jq` programs. The parallel runner
refused `python3`, `duckdb` and `jq -f`, so programs are recorded here as text. Run from the repo root.
`R` stands for `research/claude_architect/reports` and must be typed in full where shell variables are refused.
Nothing here opens a database or the network.

`cla105_late_season_filters_proto.py` is the prototype from report sections 8 to 11. **It has not been executed.**

The extracts and the first five programs below were built by a first pass (Worker 6) that stopped before writing the
report. A second pass (Worker 7, same day) re-ran those tables, added `ceil105.jsonl` and the programs under
"Second pass", wrote the report and edited the prototype to match it. Section numbers below refer to the report as written.

## Extracts

| File | Rows | One row per | Fields |
|---|---:|---|---|
| `g105.jsonl` | 7,504 | NFL game 1999–2026 with a closing spread and total | `g`, `s`, `w`, `gt`, `per` (E weeks 1–14, L week 15 to the week before the last, F last regular-season week, P postseason), `d`, `h`, `a`, `sp` (positive = home favoured), `tl` closing total, `tot` points, `hm` home margin, `roof`, `temp`, `wind` (observed, null when missing), `hqc`/`aqc` starter differs from the previous game, `hqb`/`aqb` starter is not the most frequent starter, `hw`/`hl`/`aw`/`al` regular-season wins and losses before kickoff, `hr`/`ar` rest days |
| `nfl_legs105.jsonl` | 68,865 | test leg, 2010–2026 | `s`, `g`, `per`, `c` class (as in CLA-086: `TC` total ceiling, `TF` total floor, `SF` favourite ceiling, `SD` underdog floor with spread band suffix), `y`, `p0` pooled rate from earlier seasons, `p1` same class and period from earlier seasons shrunk to `p0` with weight 200, `nb` period-cell size |
| `floor_rows.jsonl` | 163,130 | player-game × market × rung at or below the prior median, 2020–2026, regular season and postseason | `s`, `w`, `st`, `g`, `tm`, `pid`, `pos`, `m` (`py`, `ry`, `recy`, `rec`), `k` rung, `md` median of the previous 8 games (current or previous season, at least 4), `use` mean attempts/carries/targets in that window, `v` outcome, `y`, `cu` attempts/carries/targets in the game |
| `floor_T.json` | 1 | – | hits and counts per `market_band` and `market_band_period` per season |
| `fl105.jsonl` | about 140,000 | `floor_rows` for seasons 2021+ | adds `bd` ratio band (`a35` ≤ 0.35, `b50`, `c65`, `d80`, `e100`), `per`, `p0` (same market and band, all earlier seasons), `p1` (same plus period, shrunk with weight 200), `tw`/`tls` team wins and losses before kickoff, `qc` team starter changed, `fav` spread from the team side, `roof`, `temp`, `wind`, `gt` |
| `fl105_late.jsonl` | 35,286 | rows with `per` L, F or P | same fields |
| `ceil105.jsonl` | one per player-game-market | first row of each `g`, `pid`, `m` in `fl105.jsonl` | `s`, `w`, `per`, `g`, `tm`, `pid`, `pos`, `m`, `md`, `v`, `use`, `tw`, `fav`, `roof`, `wind`, `qc` |

## Build order

1. `g105.jsonl` from `CLA-086_scripts/nfl_feat.jsonl`: sort by date, carry a per-season team record (regular-season games only), tag the period.
2. `nfl_legs105.jsonl` from `g105.jsonl`: the CLA-086 leg definitions, expanding by season; scores seasons 2010+.
3. `floor_rows.jsonl` from `CLA-066_scripts/pg.jsonl`: the CLA-102 step P-rows program with the regular-season filter removed and `st`, `tm` kept.
4. `floor_T.json`: streaming `reduce inputs` over `floor_rows.jsonl`.
5. `fl105.jsonl`: `cat floor_T.json g105.jsonl floor_rows.jsonl | jq -n 'input as $T | foreach inputs …'` (table first, then games, then rows).

## Programs (single line each; `…` marks the full file path)

Period tag and team record (step 1):
```sh
jq -s -c 'sort_by(.d, .g) | reduce .[] as $r ({t:{}, out:[]}; "\($r.s)|\($r.h)" as $hk | "\($r.s)|\($r.a)" as $ak | (.t[$hk] // {w:0,l:0}) as $H | (.t[$ak] // {w:0,l:0}) as $A | (if $r.gt != "REG" then "P" elif ($r.s <= 2020 and $r.w == 17) or ($r.s >= 2021 and $r.w == 18) then "F" elif $r.w >= 15 then "L" else "E" end) as $per | .out += [{g:$r.g, s:$r.s, w:$r.w, gt:$r.gt, per:$per, d:$r.d, h:$r.h, a:$r.a, sp:$r.sp, tl:$r.tl, tot:($r.hs+$r.as), hm:($r.hs-$r.as), roof:$r.roof, temp:$r.temp, wind:$r.wind, hqc:$r.hqc, aqc:$r.aqc, hqb:$r.hqb, aqb:$r.aqb, hw:$H.w, hl:$H.l, aw:$A.w, al:$A.l, hr:$r.hr, ar:$r.ar}] | (if $r.gt == "REG" then (.t[$hk] = {w:($H.w + (if $r.hs > $r.as then 1 else 0 end)), l:($H.l + (if $r.hs < $r.as then 1 else 0 end))} | .t[$ak] = {w:($A.w + (if $r.as > $r.hs then 1 else 0 end)), l:($A.l + (if $r.as < $r.hs then 1 else 0 end))}) else . end)) | .out[]' …/CLA-086_scripts/nfl_feat.jsonl > …/CLA-105_scripts/g105.jsonl
```

Floor cell table (step 4):
```sh
jq -n -c 'def band: (.k / .md) as $r | if $r <= 0.35 then "a35" elif $r <= 0.5 then "b50" elif $r <= 0.65 then "c65" elif $r <= 0.8 then "d80" else "e100" end; def per: if .st == "POST" then "P" elif (.s <= 2020 and .w == 17) or (.s >= 2021 and .w == 18) then "F" elif .w >= 15 then "L" else "E" end; reduce inputs as $r ({}; ($r | .m + "_" + band) as $c | ($r | per) as $p | ($r.s | tostring) as $s | .[$c][$s].h = ((.[$c][$s].h // 0) + $r.y) | .[$c][$s].n = ((.[$c][$s].n // 0) + 1) | .[$c + "_" + $p][$s].h = ((.[$c + "_" + $p][$s].h // 0) + $r.y) | .[$c + "_" + $p][$s].n = ((.[$c + "_" + $p][$s].n // 0) + 1))' …/floor_rows.jsonl > …/floor_T.json
```

Period × market × band table with a game-clustered standard error (report 4.1). Note: the second pass replaced
`select(...) |` inside `reduce` with `if ... then . else ... end`, because an empty update resets the reduce state:
```sh
jq -n -r 'reduce inputs as $r ({}; select($r.p0 != null) | ($r.per + "," + $r.m + "_" + $r.bd) as $c | .[$c].n = ((.[$c].n // 0) + 1) | .[$c].h = ((.[$c].h // 0) + $r.y) | .[$c].s0 = ((.[$c].s0 // 0) + $r.p0) | .[$c].s1 = ((.[$c].s1 // 0) + $r.p1) | .[$c].b0 = ((.[$c].b0 // 0) + ($r.y - $r.p0) * ($r.y - $r.p0)) | .[$c].b1 = ((.[$c].b1 // 0) + ($r.y - $r.p1) * ($r.y - $r.p1)) | .[$c].G[$r.g] = ((.[$c].G[$r.g] // 0) + $r.y - $r.p0)) | to_entries | sort_by(.key) | .[] | .value as $v | [.key, $v.n, ($v.G|length), ($v.h/$v.n*1000|round/10), ($v.s0/$v.n*1000|round/10), ($v.s1/$v.n*1000|round/10), ($v.b0/$v.n*10000|round/10000), ($v.b1/$v.n*10000|round/10000), ((($v.G | map(. * .) | add) | sqrt) / $v.n * 1000 | round / 10)] | join(",")' …/fl105.jsonl
```

Wins-bucket cells (report 4.2): `group_by([.per, .m, twb, bg])` over `fl105_late.jsonl` with
`def twb: if .tw >= 11 then "hi" elif .tw >= 7 then "mid" else "lo" end;` and
`def bg: if .bd == "a35" or .bd == "b50" then "le50" elif .bd == "c65" then "c65" else "gt65" end;`,
clustered on `.g + .tm`.

Per-season stability and the walk-forward haircut (report 4.3): streaming `reduce` keyed on `cell,season`
(sums of `y`, `p0`, squared error); the haircut for season S is `sum over earlier seasons of n × (hit − p0) / (rows + 50)`
and the adjusted Brier score is `b0 − 2 × haircut × (hit − p0) + haircut²`.

Ceilings (report 5): one row per player-game-market (the lowest rung row), `y = v < c × md` for c in 1.5, 2, 2.5;
expected = the pooled rate of all earlier seasons.

Absence of regulars (report 4.6): a regular has a stat row in each of the team's previous three games with 15 or more
attempts + carries + targets across them; absent = no stat row in the target game.

## Second pass: programs added (single line each; `…` = `research/claude_architect/reports`)

Shared tail used by the streaming tables (prints key, rows, games, hit %, expected %, gap, SE):
`| to_entries | sort_by(.key) | .[] | .value as $v | [.key, $v.n, ($v.G|length), ($v.h/$v.n*1000|round/10), ($v.s0/$v.n*1000|round/10), (($v.h - $v.s0)/$v.n*1000|round/10), ((($v.G | map(. * .) | add) | sqrt) / $v.n * 1000 | round / 10)] | join(",")`

Game legs by period and class family (report 3.1):
```sh
jq -n -r 'reduce inputs as $r ({}; if $r.p0 == null then . else reduce ([$r.per + "," + $r.c, $r.per + "," + $r.c[0:2] + "*", "ALL," + $r.c[0:2] + "*"][]) as $c (.; .[$c].n += 1 | .[$c].h += $r.y | .[$c].s0 += $r.p0 | .[$c].s1 += $r.p1 | .[$c].b0 += (($r.y - $r.p0) * ($r.y - $r.p0)) | .[$c].b1 += (($r.y - $r.p1) * ($r.y - $r.p1)) | .[$c].G[$r.g] += ($r.y - $r.p0)) end) | to_entries | sort_by(.key) | .[] | .value as $v | [.key, $v.n, ($v.G|length), ($v.h/$v.n*1000|round/10), ($v.s0/$v.n*1000|round/10), ($v.s1/$v.n*1000|round/10), ($v.b0/$v.n*10000|round/10000), ($v.b1/$v.n*10000|round/10000), ((($v.G | map(. * .) | add) | sqrt) / $v.n * 1000 | round / 10)] | join(",")' …/CLA-105_scripts/nfl_legs105.jsonl
```

Game legs by roof, wind, cold, top-team and quarterback-change cells (report 3.2): `cat g105.jsonl nfl_legs105.jsonl | jq -n -r`
with a `reduce inputs` that stores `.R[$r.g] = {in, w15, cold, hi, qc}` for rows that have `tl` (the game table) and
accumulates keys `ROOF|W15|COLD,<E or LFP>,<flag>,<family>` and `HI|QC,<period>,<flag>,<family>` for the leg rows.
`in` = roof dome or closed; `w15` = outdoor or open with wind ≥ 15; `cold` = outdoor or open with temp ≤ 32;
`hi` = either team has 11+ wins; `qc` = either starter changed.

Quarterback change, wind and temperature on floors (report 4.4, 4.5), streaming over `fl105.jsonl`:
```sh
jq -n -r 'def bg: if .bd == "a35" or .bd == "b50" then "le50" else "gt50" end; def wb: if (.roof == "dome" or .roof == "closed") then "in" elif .wind == null then "o_miss" elif .wind < 10 then "o_lt10" elif .wind < 15 then "o_10_14" else "o_15p" end; def tb: if (.roof == "dome" or .roof == "closed") then "in" elif .temp == null then "o_miss" elif .temp <= 32 then "o_cold32" else "o_warm" end; reduce inputs as $r ({}; if $r.p0 == null then . else reduce ([("QC," + $r.per + "," + $r.m + "_" + ($r|bg) + "," + ($r.qc|tostring)), ("W," + (if $r.per == "E" then "E" else "LFP" end) + "," + $r.m + "_" + ($r|bg) + "," + ($r|wb)), ("T," + $r.m + "_" + ($r|bg) + "," + ($r|tb))][]) as $c (.; .[$c].n += 1 | .[$c].h += $r.y | .[$c].s0 += $r.p0 | .[$c].G[$r.g] += ($r.y - $r.p0)) end) <shared tail>' …/CLA-105_scripts/fl105.jsonl
```

Team-quality control (report 4.2): same shape, key `per, market_bg, wq` with
`def wq: (.tw + .tls) as $gp | if $gp < 8 then "early" elif (.tw / $gp) <= 0.375 then "wlo" elif (.tw / $gp) >= 0.6875 then "whi" else "wmid" end;`, pass and rush rows only.

Flag stability and walk-forward haircut (report 4.3), over `fl105_late.jsonl` with `jq -s -r`: flags are
`LS1` (`per == "F"`, `m == "py"`, band above b50), `LS2` (`per` L or F, `py`, `tw <= 6`), `LS3` (`per == "F"`, `ry`, `tw >= 11`),
plus `P_RY_gt50`, `P_PY_gt50`, `L_RY_gt50`; per flag `group_by(.s)` then
`reduce` with `(.cr / (.cn + 50)) as $hc` and adjusted squared error `b - 2 * $hc * (h - e) + n * $hc * $hc`.

Floors rated 0.90+ with and without the vetoes (report 4.7), over `fl105_late.jsonl`:
`def veto: ((.per == "F" and .tw >= 11 and (.m == "ry" or .m == "py")) or ((.per == "L" or .per == "F") and .m == "py" and .tw <= 6)); map(select(.p0 != null and .p0 >= 0.9)) | group_by([.per, .m, veto])`.
In the pooled `ALL` rows the printed veto column is always `false`; the first row of each period is the kept group.

Four veto flags as one stack (report 4.8), over `fl105_late.jsonl` with `jq -s -r`: add `LS5A` (`m == "py"`, band above b50,
roof outdoors or open, `wind >= 15`) to the flag list above; build `$T[flag][season] = {n, d}` with `d` = sum of `y - p0`;
`def hc($f; $s): ([range(2021; $s)] | map($T[$f][(.|tostring)] // {n:0, d:0}) | ((map(.d)|add) // 0) / (((map(.n)|add) // 0) + 50));`
adjusted probability = `p0` + sum of `hc` over fired flags (floor −0.2, clipped to 0.01–0.99); then group by flagged,
by season, and by `p0 * 10 | floor`. Write negative constants as `(0 - 0.2)`.

Ceiling file and table (report 5):
```sh
jq -n -c 'foreach inputs as $r ({seen:{}}; ($r.g + "|" + $r.pid + "|" + $r.m) as $key | if .seen[$key] then .emit = null else .seen[$key] = 1 | .emit = ($r | {s, w, per, g, tm, pid, pos, m, md, v, use, tw, fav, roof, wind, qc}) end; .emit | select(. != null))' …/CLA-105_scripts/fl105.jsonl > …/CLA-105_scripts/ceil105.jsonl
jq -s -r 'def cs: (1.5, 2, 2.5); . as $A | [ $A[] | . as $r | cs as $c | {s: $r.s, per: $r.per, g: $r.g, m: $r.m, c: $c, tw: $r.tw, y: (if $r.v < $c * $r.md then 1 else 0 end)} ] | (reduce .[] as $x ({}; .["\($x.m)|\($x.c)|\($x.s)"].n += 1 | .["\($x.m)|\($x.c)|\($x.s)"].h += $x.y)) as $T | map(select(.s >= 2022) | . as $x | ([range(2021; $x.s)] | map($T["\($x.m)|\($x.c)|\(.)"]) | {n: (map(.n) | add), h: (map(.h) | add)}) as $e | . + {e: ($e.h / $e.n)}) | (group_by([.per, .m, .c]) + (map(select(.per == "F" and .tw >= 11)) | group_by([.m, .c]) | map(map(.per = "F_hi"))) + (map(select((.per == "L" or .per == "F") and .tw <= 6)) | group_by([.m, .c]) | map(map(.per = "LF_lo")))) | map(length as $n | (map(.y - .e) | add / $n) as $r | (group_by(.g) | map(map(.y - .e - $r) | add)) as $cl | [.[0].per, .[0].m, .[0].c, $n, ($cl|length), (map(.y)|add/$n*1000|round/10), (map(.e)|add/$n*1000|round/10), ($r*1000|round/10), ((($cl|map(.*.)|add)|sqrt)/$n*1000|round/10), (map((.y - .e) * (.y - .e))|add/$n*10000|round/10000)] | map(tostring) | join(",")) | .[]' …/CLA-105_scripts/ceil105.jsonl
```

Who sat (report 4.6):
```sh
cat …/CLA-105_scripts/g105.jsonl …/CLA-066_scripts/pg.jsonl | jq -n -r 'reduce inputs as $r ({G:{}, P:{}, pos:{}}; if ($r|has("tl")) then .G[$r.g] = {per: $r.per, h: $r.h, hw: $r.hw, aw: $r.aw, s: $r.s} else .P["\($r.s)|\($r.tm)"][$r.g][$r.pid] = ($r.att + $r.car + $r.tgt) | .pos[$r.pid] = $r.pos end) | . as $D | [ $D.P | to_entries[] | (.key | split("|")[1]) as $tm | (.value | to_entries | sort_by(.key)) as $gs | range(3; $gs|length) as $i | $gs[$i] as $cur | $D.G[$cur.key] as $gi | select($gi != null) | (if $gi.h == $tm then $gi.hw else $gi.aw end) as $tw | ($gs[$i-1].value) as $a | ($gs[$i-2].value) as $b | ($gs[$i-3].value) as $c | ($a | keys[]) as $pid | select($b[$pid] != null and $c[$pid] != null and ($a[$pid] + $b[$pid] + $c[$pid]) >= 15) | {per: $gi.per, wb: (if $tw >= 11 then "hi" elif $tw >= 7 then "mid" else "lo" end), pos: $D.pos[$pid], abs: (if $cur.value[$pid] == null then 1 else 0 end), low: (if $cur.value[$pid] != null and $cur.value[$pid] < 0.5 * (($a[$pid] + $b[$pid] + $c[$pid]) / 3) then 1 else 0 end)} ] | group_by([.per, (if .per == "E" then "all" else .wb end), .pos]) | map([.[0].per, (if .[0].per == "E" then "all" else .[0].wb end), .[0].pos, length, (map(.abs)|add), (map(.abs)|add/length*1000|round/10), (map(.low)|add/length*1000|round/10)] | map(tostring) | join(",")) | .[]'
```

NCAAF tail counts by group (report 6), over `…/CLA-062_scripts/gx.jsonl` with `jq -s -r`: `r = favourite margin − |s|`,
`tr = tp − t`; groups `reg`, `ccg`, `post_cfp` (events 401874295–401874298) and `post_bowl` (other `post` rows);
counts of `r <= k` and `r >= −k` for k in 10, 14, 17, 21 and of `tr <= k`, `tr >= −k` for k in 14, 17, 21, 24.

Real placed NFL legs (report 7), over `…/CLA-103_scripts/panel_plc.jsonl` with `jq -s -r`: `sp == "nfl"`, window split at
`d >= "2026-12-17"`, class from `fam`, `sd`, `prot`; hit, mean ask, gap, date-clustered SE and Brier of the ask.

## Traps met

- A `reduce` whose update emits two keys keeps only the last one; loop over keys with an inner `reduce`.
- The wins bucket is raw wins before kickoff, so in weeks 1–14 nearly every team is "lo". Controls for team quality use
  win percentage with 8+ games played (≤ 0.375 and ≥ 0.6875).
- Weather in `nfl_games.csv` is the observed kickoff value and is missing for most 2022, 2023 and 2026 outdoor games.
- Floor rows exist only for players with a stat row. A rested starter who is inactive has no row.
