# CLA-334 analysis passes (executed inline with jq, 2026-12-27)

Every program below ran as a single-line inline `jq` program from the repo root. `python3`, `duckdb` and `jq -f`
are refused in the worker session. Paths: `R=research/claude_architect/reports`, `S=$R/CLA-239_scripts`,
`O=$R/CLA-334_scripts` (type the paths out; shell variables are refused). Inputs are the CLA-239 extracts
(`replay_compact.jsonl`, `box_rows_all.jsonl`, `stage_a_games.jsonl`, `stage_b_asof.jsonl`,
`dabble_sog_replay.jsonl`, `shadow_nhl01_2026-12-27.jsonl`). No SQLite database, parquet file or network source
was opened. No result for a game on or after 2026-12-27 was read.

Shared definitions used in several passes:

```
def fold: if .d <= "2026-11-13" then "F1" elif .d <= "2026-11-25" then "F2" elif .d <= "2026-12-09" then "F3" elif .d <= "2026-12-22" then "F4" else "H" end;
def cs(f): length as $n | ((map(f) | add) / $n) as $m | (group_by(.d) | map((map(f) | add) - length * $m)) as $D | ($D | length) as $C | {n: $n, m: ($m * 10000 | round / 100), se: (if $C > 1 then ((($D | map(. * .) | add) * $C / ($C - 1) | sqrt) / $n * 10000 | round / 100) else null end)};
```

A "floor" is the tightest rung with production probability at least 0.90:
`(.R | map(select(.[1] != null and .[1] >= 0.90)) | max_by(.[0]))`. On every one of the 1,002 rows that rung is 1.

## Pass A: pair dependence (`res_A_pair_dependence.json`)

`cat $S/replay_compact.jsonl $S/box_rows_all.jsonl | jq -s -c '<A>'`

```
(map(select(.bx == 1)) | reduce .[] as $b ({}; .[$b.g + "|" + $b.id] = $b.t)) as $T
| map(select(.bx == null and .sm != null and .d >= "2026-11-01"))
| map(. as $r
  | ($r.R | map(select(.[1] != null and .[1] >= 0.90)) | max_by(.[0])) as $f
  | ($r.R | map(select(.[1] != null and (1 - .[1]) >= 0.90)) | min_by(.[0])) as $c
  | {d: $r.d, g: $r.g, t: $T[$r.g + "|" + $r.id],
     fm: (if $f then (if $r.y >= $f[0] then 0 else 1 end) else null end),
     cm: (if $c then (if $r.y < $c[0] then 0 else 1 end) else null end),
     res: (if $r.sm >= 0.5 then (($r.y - $r.sm) / ($r.sm | sqrt)) else null end),
     ov: (if $r.sm >= 0.5 then (if $r.y > ($r.sm | floor) then 1 else 0 end) else null end),
     z1: (if $r.sm >= 1.5 then (if $r.y >= 1 then 0 else 1 end) else null end)})
| map(select(.t != null)) as $rows
| def pairstats(f): (map(select(f != null))) as $X
  | (($X | map(f) | add) / ($X | length)) as $mu
  | (($X | map((f - $mu) * (f - $mu)) | add) / ($X | length)) as $var
  | ($X | group_by(.d) | map(. as $D
      | (def sq($L): (($L | map(f - $mu) | add) as $s | ($L | map((f - $mu) * (f - $mu)) | add) as $s2
          | {S: (($s * $s - $s2) / 2), N: (($L | length) * (($L | length) - 1) / 2)});
         sq($D) as $all | ($D | group_by(.g) | map(sq(.))) as $G | ($D | group_by(.g + .t) | map(sq(.))) as $TT
         | {team: {S: ($TT | map(.S) | add), N: ($TT | map(.N) | add)},
            opp: {S: (($G | map(.S) | add) - ($TT | map(.S) | add)), N: (($G | map(.N) | add) - ($TT | map(.N) | add))},
            cross: {S: ($all.S - ($G | map(.S) | add)), N: ($all.N - ($G | map(.N) | add))}}))) as $PD
  | ($PD | length) as $C
  | [("team", "opp", "cross") as $cl | ($PD | map(.[$cl])) as $L
      | (($L | map(.S) | add) / ($L | map(.N) | add)) as $cov
      | ((($L | map((.S - .N * $cov) | . * .) | add) * $C / ($C - 1) | sqrt) / ($L | map(.N) | add)) as $se
      | {cl: $cl, pairs: ($L | map(.N) | add), corr: ($cov / $var * 10000 | round / 10000), se: ($se / $var * 10000 | round / 10000)}]
  | {n: ($X | length), mean: ($mu * 10000 | round / 10000), dates: $C, cls: .};
$rows | {floor_miss: pairstats(.fm), ceil_miss: pairstats(.cm), resid: pairstats(.res), over_mid: pairstats(.ov), zero_sog_m15: pairstats(.z1)}
```

The sum of products over unordered pairs in a group is `((sum a)^2 - sum a^2) / 2`, so same-team, opponent and
cross-game pair sums come from team, game and date totals without enumerating pairs. Standard errors are
clustered by date.

## Pass B: floor leg table and miss attribution (`floor_legs.jsonl`, `res_B_miss_attribution.json`)

Build: `cat $S/stage_a_games.jsonl $S/replay_compact.jsonl $S/box_rows_all.jsonl $S/stage_b_asof.jsonl | jq -s -c '<B1>' > $O/floor_legs.jsonl`

```
(map(select(.ga == 1)) | reduce (.[] | .g as $g | .P[] | [$g, .]) as $x ({}; .[$x[0] + "|" + $x[1].id] = [$x[1].s, $x[1].m, $x[1].b, $x[1].tb])) as $A
| (map(select(.tg != null)) | reduce .[] as $b ({}; .[$b.g + "|" + $b.id] = [$b.f.ah, $b.f.bh, $b.f.mh, $b.t])) as $F
| (map(select(.bx == 1)) | group_by(.id) | map(sort_by(.d) | . as $L
    | reduce range(0; length) as $i ({out: [], s: 0, n: 0};
        (($L[$i].toi // "0:00") | split(":") | (.[0] | tonumber) * 60 + (.[1] | tonumber)) as $sec
        | .out += [{k: ($L[$i].g + "|" + $L[$i].id), toi: $sec, pm: (if .n >= 5 then (.s / .n) else null end)}]
        | .s += $sec | .n += 1) | .out) | add | reduce .[] as $x ({}; .[$x.k] = [$x.toi, $x.pm])) as $TOI
| map(select(.ga == null and .tg == null and .bx == null and .sm != null and .d >= "2026-11-01" and .d <= "2026-12-22"))
| map(. as $r | ($r.g + "|" + $r.id) as $key
  | ($r.R | map(select(.[1] != null and .[1] >= 0.90)) | max_by(.[0])) as $f | select($f != null)
  | $A[$key] as $a | select($a != null) | $TOI[$key] as $t | $F[$key] as $ff | ($a | add) as $att
  | {d: $r.d, g: $r.g, id: $r.id, t: $ff[3], k: $f[0], p: $f[1], pb: $f[3], y: $r.y, att: $att, blk: ($a[2] + $a[3]), mis: $a[1],
     cr: $r.cr, rb: $r.rb, ah: $ff[0], lb: $r.lb,
     short: (if $t != null and $t[1] != null then (if $t[0] < 0.7 * $t[1] then 1 else 0 end) else null end),
     cls: (if $r.y >= $f[0] then "hit" elif $att < $f[0] then "miss_volume" else "miss_conv" end)})
| .[]
```

`att` = play-by-play SOG + missed + opponent-blocked + teammate-blocked; `y` = official box SOG; `short` = ice
time under 70% of the player's mean over his earlier games (needs five or more). December 26 has no
play-by-play on disk, so the table stops at December 22 (961 of the 1,002 floors).

Tables: `jq -s -c '<B2>' $O/floor_legs.jsonl`

```
def h: (if .cls == "hit" then 1 else 0 end);
def pc(f): ((map(select(f)) | length) / length * 1000 | round / 10);
def tab: {n: length, claim: ((map(.p) | add) / length * 1000 | round / 10), hit: pc(.cls == "hit"), vol: pc(.cls == "miss_volume"), conv: pc(.cls == "miss_conv"), gap: cs(h - .p), brier: ((map((h - .p) | . * .) | add) / length * 10000 | round / 10000)};
{all: tab, dates: (map(.d) | unique | length),
 misses: (map(select(.cls != "hit")) | {n: length, volume: (map(select(.cls == "miss_volume")) | length), zero_att: (map(select(.att == 0)) | length), conv: (map(select(.cls == "miss_conv")) | length), short_known: (map(select(.short != null)) | length), short: (map(select(.short == 1)) | length)}),
 hits_short: (map(select(.cls == "hit" and .short != null)) | {n: length, short: (map(select(.short == 1)) | length)}),
 by_short: (map(select(.short != null)) | group_by(.short) | map({short: .[0].short} + tab)),
 conv_detail: (map(select(.cls == "miss_conv")) | {n: length, att: ((map(.att) | add) / length * 100 | round / 100), blk: ((map(.blk) | add) / length * 100 | round / 100), mis: ((map(.mis) | add) / length * 100 | round / 100), att1: (map(select(.att == 1)) | length), att2: (map(select(.att == 2)) | length), att3p: (map(select(.att >= 3)) | length), blk_only: (map(select(.mis == 0)) | length), mis_only: (map(select(.blk == 0)) | length)}),
 hit_detail: (map(select(.cls == "hit")) | {att: ((map(.att) | add) / length * 100 | round / 100), y: ((map(.y) | add) / length * 100 | round / 100), y1: pc(.y == 1)}),
 by_cr: [(["LO", 0, 0.986], ["MID", 0.986, 1.030], ["HI", 1.030, 9]) as $b | map(select(.cr >= $b[1] and .cr < $b[2])) | select(length > 0) | {cr: $b[0]} + tab],
 by_rb: [(["LO", 0, 0.97], ["MID", 0.97, 1.03], ["HI", 1.03, 9]) as $b | map(select(.rb >= $b[1] and .rb < $b[2])) | select(length > 0) | {rb: $b[0]} + tab],
 by_ah: [([0, 4.5], [4.5, 5.5], [5.5, 6.5], [6.5, 99]) as $b | map(select(.ah >= $b[0] and .ah < $b[1])) | select(length > 0) | {ah: $b} + tab],
 ah_fold: [([0, 5.5], [5.5, 99]) as $b | ("F1", "F2", "F3", "F4") as $fo | map(select(.ah >= $b[0] and .ah < $b[1] and fold == $fo)) | select(length > 0) | {ah: $b, fo: $fo, n: length, claim: ((map(.p) | add) / length * 1000 | round / 10), hit: pc(.cls == "hit")}],
 per_team_game: (group_by(.g + .t) | map(length) | group_by(.) | map({legs: .[0], teamgames: length}))}
```

## Pass C: Dabble SOG legs

Model side: `jq -s -c '<C1>' $S/dabble_sog_replay.jsonl`

```
def tab: {n: length, dates: (map(.d) | unique | length), hit: ((map(.y) | add) / length * 1000 | round / 10), p_prod: ((map(.p_prod) | add) / length * 1000 | round / 10), p_blend: ((map(.p_blend) | add) / length * 1000 | round / 10), gap_prod: cs(.y - .p_prod), gap_blend: cs(.y - .p_blend), brier_prod: ((map((.y - .p_prod) | . * .) | add) / length * 10000 | round / 10000), brier_blend: ((map((.y - .p_blend) | . * .) | add) / length * 10000 | round / 10000), brier_const: (((map(.y) | add) / length) as $h | $h * (1 - $h) * 10000 | round / 10000)};
map(select(.p_prod != null)) | {all: tab, by_side: (group_by(.side) | map({side: .[0].side} + tab)),
 bands: [([0, 0.6], [0.6, 0.7], [0.7, 0.8], [0.8, 1.01]) as $b | (map(select(([.p_prod, .p_blend] | min) >= $b[0] and ([.p_prod, .p_blend] | min) < $b[1]))) | select(length > 0) | {band: $b} + tab],
 line_side: (group_by([.line, .side]) | map({line: .[0].line, side: .[0].side, n: length, hit: ((map(.y) | add) / length * 1000 | round / 10), p_prod: ((map(.p_prod) | add) / length * 1000 | round / 10)})),
 by_month: (group_by(.d[0:7]) | map({mo: .[0].d[0:7]} + tab))}
```

Price side (82 legs with a Dabble no-vig price `q`): `jq -s -c '<C2>' $S/dabble_sog_replay.jsonl`

```
map(select(.q != null)) | {n: length, dates: (map(.d) | unique | length),
 by_side: (group_by(.side) | map({side: .[0].side, n: length, hit: ((map(.y) | add) / length * 1000 | round / 10), q: ((map(.q) | add) / length * 1000 | round / 10), p_prod: ((map(.p_prod) | add) / length * 1000 | round / 10), brier_q: ((map((.y - .q) | . * .) | add) / length * 10000 | round / 10000), brier_prod: ((map((.y - .p_prod) | . * .) | add) / length * 10000 | round / 10000)})),
 qrange: [(map(.q) | min), (map(.q) | max)],
 q_bands: [([0, 0.55], [0.55, 0.60], [0.60, 0.70], [0.70, 1.01]) as $b | map(select(.q >= $b[0] and .q < $b[1])) | select(length > 0) | {band: $b, n: length, hit: ((map(.y) | add) / length * 1000 | round / 10), q: ((map(.q) | add) / length * 1000 | round / 10)}]}
```

## Pass D: floors by probability band and fold (`res_D_floor_bands.json`)

`jq -s -c '<D>' $S/replay_compact.jsonl`

```
def tab: {n: length, claim: ((map(.p) | add) / length * 1000 | round / 10), hit: ((map(.hit) | add) / length * 1000 | round / 10), gap: cs(.hit - .p), gapb: cs(.hit - .pb), brier: ((map((.hit - .p) | . * .) | add) / length * 10000 | round / 10000), brier_b: ((map((.hit - .pb) | . * .) | add) / length * 10000 | round / 10000)};
map(select(.sm != null and .d >= "2026-11-01"))
| map(. as $r | ($r.R | map(select(.[1] != null and .[1] >= 0.90)) | max_by(.[0])) as $f | select($f != null)
  | {d: $r.d, fo: ($r | fold), k: $f[0], p: $f[1], pb: $f[3], pmin: ([$f[1], $f[3]] | min), hit: (if $r.y >= $f[0] then 1 else 0 end),
     pre: (if $r.gen != null and $r.start != null and ($r.gen[0:19] < $r.start[0:19]) then 1 else 0 end), cr: $r.cr, lb: $r.lb})
| {all: tab, pregame_only: (map(select(.pre == 1)) | tab),
   by_band: [([0, 0.90], [0.90, 0.93], [0.93, 0.96], [0.96, 1.01]) as $b | map(select(.pmin >= $b[0] and .pmin < $b[1])) | select(length > 0) | {band: $b} + tab],
   by_k: (group_by(if .k >= 3 then 3 else .k end) | map({k: .[0].k} + tab)),
   band_fold: [([0, 0.90], [0.90, 0.93], [0.93, 0.96], [0.96, 1.01]) as $b | ("F1", "F2", "F3", "F4", "H") as $fo | map(select(.pmin >= $b[0] and .pmin < $b[1] and .fo == $fo)) | select(length > 0) | {band: $b, fo: $fo, n: length, claim: ((map(.p) | add) / length * 1000 | round / 10), hit: ((map(.hit) | add) / length * 1000 | round / 10)}]}
```

Rung-2 check: `jq -s -c '<D2>' $S/replay_compact.jsonl`

```
map(select(.sm != null and .d >= "2026-11-01"))
| {n: length,
   k2: [(0.90, 0.85, 0.80, 0.75) as $t | map(select(.R[1][1] != null and .R[1][1] >= $t)) | {t: $t, n: length, claim: (if length > 0 then ((map(.R[1][1]) | add) / length * 1000 | round / 10) else null end), hit: (if length > 0 then ((map(if .y >= 2 then 1 else 0 end) | add) / length * 1000 | round / 10) else null end)}],
   k2max: (map(.R[1][1]) | max), k1max: (map(.R[0][1]) | max),
   k1_85_90: (map(select(.R[0][1] >= 0.85 and .R[0][1] < 0.90)) | {n: length, claim: ((map(.R[0][1]) | add) / length * 1000 | round / 10), hit: ((map(if .y >= 1 then 1 else 0 end) | add) / length * 1000 | round / 10)})}
```

## Pass E: walk-forward probability threshold and the fixed composite (`res_E_walkforward_rule.json`)

`cat $S/replay_compact.jsonl $S/stage_b_asof.jsonl | jq -s -c '<E>'`. For each test fold the threshold is the
smallest value in 0.90, 0.91, ..., 0.96 whose legs in all earlier folds number 100 or more and hit 95% or more.
The body is the pass F body with a one-dimensional grid; it also prints the fixed composite by fold, the
position split and legs per date. The saved result file is the record.

## Pass F: walk-forward composite (`res_F_walkforward_composite.json`)

`cat $S/replay_compact.jsonl $S/stage_b_asof.jsonl | jq -s -c '<F>'`

```
def sm: {n: length, hits: (map(.hit) | add), hit: (if length > 0 then ((map(.hit) | add) / length * 1000 | round / 10) else null end), claim: (if length > 0 then ((map(.p) | add) / length * 1000 | round / 10) else null end), brier: (if length > 0 then ((map((.hit - .p) | . * .) | add) / length * 10000 | round / 10000) else null end)};
(map(select(.tg != null)) | reduce .[] as $b ({}; .[$b.g + "|" + $b.id] = $b.f.ah)) as $F
| map(select(.tg == null and .sm != null and .d >= "2026-11-01"))
| map(. as $r | ($r.R | map(select(.[1] != null and .[1] >= 0.90)) | max_by(.[0])) as $f | select($f != null)
  | {d: $r.d, fo: ($r | fold), p: $f[1], pmin: ([$f[1], $f[3]] | min), hit: (if $r.y >= $f[0] then 1 else 0 end), cr: $r.cr, ah: ($F[$r.g + "|" + $r.id] // 0)})
| . as $L
| [(0.90, 0.91, 0.92, 0.93, 0.94, 0.95) as $tp | (0, 5.0, 5.5, 6.0) as $ta | (0, 0.986) as $tc | {tp: $tp, ta: $ta, tc: $tc}] as $GRID
| def inr($c): (.pmin >= $c.tp and .ah >= $c.ta and .cr >= $c.tc);
{wf: [("F2", "F3", "F4", "H") as $fo | ($L | map(select(.fo < $fo))) as $tr
    | ($GRID | map(. as $c | ($tr | map(select(inr($c)))) as $S | $c + {n: ($S | length), hit: (if ($S | length) > 0 then (($S | map(.hit) | add) / ($S | length)) else 0 end)}) | map(select(.n >= 100 and .hit >= 0.95)) | max_by(.n)) as $ch
    | ($L | map(select(.fo == $fo))) as $te
    | if $ch == null then {fo: $fo, chosen: null} else {fo: $fo, chosen: $ch, in: ($te | map(select(inr($ch))) | sm), out: ($te | map(select(inr($ch) | not)) | sm)} end],
 core_gap: ($L | map(select(inr({tp: 0.93, ta: 5.5, tc: 0.986}))) | cs(.hit - .p)),
 rest_gap: ($L | map(select(inr({tp: 0.93, ta: 5.5, tc: 0.986}) | not)) | cs(.hit - .p)),
 core: ($L | map(select(inr({tp: 0.93, ta: 5.5, tc: 0.986}))) | sm),
 rest: ($L | map(select(inr({tp: 0.93, ta: 5.5, tc: 0.986}) | not)) | sm),
 core_F2H: ($L | map(select(.fo != "F1" and inr({tp: 0.93, ta: 5.5, tc: 0.986}))) | sm),
 rest_F2H: ($L | map(select(.fo != "F1" and (inr({tp: 0.93, ta: 5.5, tc: 0.986}) | not))) | sm)}
```

## Pass T: team goals by as-of shot profile (`res_T_team_goals.json`)

`cat $S/stage_a_games.jsonl $S/stage_b_asof.jsonl | jq -s -c '<T>'`

```
(map(select(.ga == 1)) | reduce (.[] | .g as $g | (.P | group_by(.t) | map({t: .[0].t, gl: (map(.g) | add), s: (map(.s) | add)}))[] | [$g, .]) as $x ({}; .[$x[0] + "|" + $x[1].t] = [$x[1].gl, $x[1].s])) as $G
| map(select(.tg != null and .d >= "2026-11-01" and .d <= "2026-12-22" and .tt != null and .ot != null and .tt.n >= 8 and .ot.n >= 8))
| group_by(.g + "|" + .t) | map(.[0])
| map(. as $r | $G[$r.g + "|" + $r.t] as $o | select($o != null) | ($r.tt) as $a | ($r.ot) as $b | ($r.lg.s / $r.lg.n) as $lgs
  | {d: $r.d, gl: $o[0], s: $o[1], xs: (($a.sf / $a.n) * ($b.sa / $b.n) / $lgs), cf: ($a.sf / ($a.sf + $a.mf + $a.bf + $a.tbf)), obr: ($b.ba / ($b.sa + $b.ma + $b.ba + $b.tba))})
| . as $L
| def pct(f): ((map(select(f)) | length) / length * 1000 | round / 10);
  def tab: {n: length, goals: ((map(.gl) | add) / length * 100 | round / 100), sog: ((map(.s) | add) / length * 10 | round / 10), le1: pct(.gl <= 1), ge6: pct(.gl >= 6)};
  def split(f): ($L | map(f) | sort) as $v | $v[(($v | length) / 3 | floor)] as $c1 | $v[(($v | length) * 2 / 3 | floor)] as $c2
    | {cuts: [($c1 * 1000 | round / 1000), ($c2 * 1000 | round / 1000)], lo: ($L | map(select(f < $c1)) | tab), mid: ($L | map(select(f >= $c1 and f < $c2)) | tab), hi: ($L | map(select(f >= $c2)) | tab)};
{all: ($L | tab), dates: ($L | map(.d) | unique | length), exp_sog: split(.xs), own_conv: split(.cf), opp_block: split(.obr)}
```

Team goals are goals from play (skater goal events in stage A; the shootout is excluded). Tercile cuts are taken
on the whole window, so the split is descriptive.

## Rule stage

`jq -s -c '<stage_r_rules.jq>' $S/shadow_nhl01_2026-12-27.jsonl > $O/shadow_rules_2026-12-27.jsonl`
(the program is saved as `stage_r_rules.jq` in this folder; see `README.md`).
