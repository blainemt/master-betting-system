# CLA-918 scripts — PP1 time-on-ice share, walk-forward pass 4 (NHL-04)

Every number in the report came from the inline `jq` programs below (`python3` is refused in this runner). Each program is one line with no apostrophes; they are wrapped here for reading. `R` stands for `/workspace/master-betting/research/claude_architect/reports`. No database was opened. No outcome dated 2026-12-27 or later was read.

## Shared definitions (prepend to the programs that use them)

```
def sg: 1 / (1 + ((0 - .) | exp));
def lg: (. / (1 - .)) | log;
def cl: if 0.01 > . then 0.01 elif . > 0.99 then 0.99 else . end;
def mean: if length == 0 then null else (add / length) end;
# two-parameter offset logistic, rows {o, x, y}: p = sg(o + a + c*x); 20 Newton steps
def fit: . as $R | reduce range(0; 20) as $it ([0, 0]; . as $b
  | (reduce $R[] as $r ([0,0,0,0,0]; (($r.o + $b[0] + $b[1] * $r.x) | sg) as $p | ($p * (1 - $p)) as $w
      | [.[0] + ($r.y - $p), .[1] + ($r.y - $p) * $r.x, .[2] + $w, .[3] + $w * $r.x, .[4] + $w * $r.x * $r.x])) as $s
  | ($s[2] + 0.0001) as $A | ($s[4] + 0.0001) as $C | ($A * $C - $s[3] * $s[3]) as $det
  | [($b[0] + ($C * $s[0] - $s[3] * $s[1]) / $det), ($b[1] + ($A * $s[1] - $s[3] * $s[0]) / $det)]);
# arm features on a panel row
def fx($a): if $a == "R" then (.mid | cl | lg) elif $a == "Z" then 0
  elif $a == "S" then (.sh10 - 0.45)
  elif $a == "C" then (if .cls == "PP1" then 1 else 0 end)
  elif $a == "D" then (if .shl != null then (.shl - .sh10) else null end)
  elif $a == "P" then (.sh10 * (.tpp10 + .con10) / 120 - 2)
  elif $a == "O" then (if .pps != null and .tps != null and .tps >= 37.5 then (([(1.25 * .pps / .tps), 1] | min) - .sh10) else null end)
  elif $a == "V" then (if .pps != null then (.pps / 60 - 2) else null end)
  elif $a == "T" then (if .tps != null then (.tps / 75 - 4.5) else null end) else null end;
```

Notes: `.tps` is `j616.st.team_pp_sec`, which is the skater sum ÷ 4, so `1.25 * pps / tps` is the realised share on the ÷ 5 scale of `sh10`, and `tps / 75` is team PP minutes on that scale. In this jq build `exp`, `log`, `sqrt` are zero-arity.

## 0. ESPN folder census (header date only)

```
cat data/raw/grading/espn_nhl_*.json | jq -c '{id:.header.id, d:.header.competitions[0].date}'
 | jq -s -c 'map(. + {pt:(.d | strptime("%Y-%m-%dT%H:%MZ") | mktime - 28800 | strftime("%Y-%m-%d"))})
   | {n:length, by_pt:(group_by(.pt) | map([.[0].pt, length])), sealed_ids:(map(select(.pt >= "2026-12-27")) | length)}'
```
Golden: 338 files; 21 dated Dec 27–29 PT; none for Dec 12–15 or Dec 18–25.

## 1. `tgraw918.jsonl` (634 team-games)

```
jq -s -c 'group_by(.gid) | map((group_by(.t) | map({t:.[0].t, tpp:.[0].tpp, d:.[0].d, gid:.[0].gid, tg:(map(.g)|add)})) as $T
  | select(($T|length) == 2)
  | (($T[0] + {opp:$T[1].t, con:$T[1].tpp, og:$T[1].tg}), ($T[1] + {opp:$T[0].t, con:$T[0].tpp, og:$T[0].tg}))) | .[]'
  R/CLA-523_scripts/nhl_sg523.jsonl > R/CLA-918_scripts/tgraw918.jsonl
```

## 2. `p918.jsonl` (2,871 legs)

`cat tgraw918.jsonl R/CLA-616_scripts/j616.jsonl | jq -s -c` with `mean` and `def dn: (strptime("%Y-%m-%d") | mktime) / 86400;`:

```
(map(select(has("src") | not)) | group_by(.t) | reduce .[] as $a ({}; .[$a[0].t] = ($a | sort_by(.d)))) as $H
| map(select(has("src"))) | map(. as $l | ($l.leg | split("-")[1][7:]) as $m
  | (if ($m | startswith($l.team)) then $m[($l.team | length):] else $m[0:(($m | length) - ($l.team | length))] end) as $opp
  | (($H[$l.team] // []) | map(select($l.d > .d)) | .[-10:]) as $p
  | (($H[$opp] // []) | map(select($l.d > .d)) | .[-10:]) as $q
  | {src:$l.src, dup:$l.dup, d:$l.d, leg:$l.leg, gid:$l.gid, team:$l.team, opp:$opp, pl:$l.pl, stat:$l.stat, sd:$l.sd, k:$l.k, y:$l.y,
     cls:$l.cls, sh10:$l.sh10, shl:$l.shl, mid:($l.path.mid_last // $l.mid), ask:$l.ask, w:$l.w, age:($l.path.age_min // null),
     rs:(...), pps:($l.st.pp_sec // null), tps:($l.st.team_pp_sec // null),
     dressed:(if $l.st != null then $l.st.dressed else null end), tgl:(if $l.st != null then ($l.st.tg | add) else null end),
     tc:($l.dk.tc // null), np:($p | length), nq:($q | length), tpp10:($p | map(.tpp) | mean), con10:($q | map(.con) | mean),
     stale:(if ($p | length) > 0 then (($l.d | dn) - ($p | last | .d | dn)) else null end)}) | .[]
```
The stored `rs` field is on the ÷ 4 scale and is **not used**; the arms recompute the share from `pps` and `tps`. Golden: 2,122 tracked NO legs with a mid (hit 0.830, mid 0.821); 2,100 of them have `sh10`.

Analysis filter everywhere: `.src != "placed_dec01_22" and .sd == "no" and .mid != null and .sh10 != null`.

## 3. Walk-forward → `wf918.jsonl` (22,502 rows)

```
map(select(<analysis filter>)) as $A0
| ("R","Z","S","C","D","P","O","V","T") as $a | ("all","hi") as $g
| ($A0 | map(. as $r | ($r | fx($a)) as $x | select($x != null)
     | {d:$r.d, leg:$r.leg, y:$r.y, mid:$r.mid, cls:$r.cls, k:$r.k, x:$x, o:(if $a == "R" then 0 else ($r.mid | cl | lg) end)})) as $A
| ($A | map(.d) | unique) as $D | range(5; $D | length) as $i
| ($A | map(select($D[$i] > .d and ($g == "all" or .mid >= 0.85))) | fit) as $b
| ($A | map(select(.d == $D[$i]))[] | {a:$a, g:$g, d, leg, y, mid, cls, k, p:((.o + $b[0] + $b[1] * .x) | sg), b0:$b[0], b1:$b[1]})
```

## 4. Walk-forward cells → `res_wf918.jsonl`

Per `a + g` group, for all rows, `mid >= 0.85`, `mid >= 0.90` and `cls == "PP1"`:

```
def cell: (map(.d) | unique | length) as $G | length as $n
  | ((map((.p - .y) * (.p - .y) - (.mid - .y) * (.mid - .y)) | add) / $n) as $m
  | (group_by(.d) | map((map((.p - .y) * (.p - .y) - (.mid - .y) * (.mid - .y)) | add) - (length * $m)) | map(. * .) | add) as $ss
  | ((($ss * $G / ($G - 1)) | sqrt) / $n) as $se
  | {n:$n, nd:$G, hit, mid, p, bm, ba, dB:$m, se:$se, t:($m / $se)};
```
Golden (trained on all): S all +0.00048 (t 0.767); C m90 +0.00006 (t 0.203); P m90 0.00000 (t 0.018); O pp1 −0.00118 (t −0.889); V m90 −0.00027 (t −1.217).

## 5. In-sample slopes → `res_slopes918.jsonl`

`fse` = `fit` plus a date-clustered sandwich. With `$h` = [Σw, Σwx, Σwx²], per-date score sums `$g`, `$m00/$m01/$m11` their cross-products and `$det = h0*h2 − h1²`:
`se_c = sqrt((h1²·m00 − 2·h0·h1·m01 + h0²·m11) · G/(G−1)) / det`. Cells with a constant feature return null.
Golden at mid ≥ 0.90: S −0.543 ± 0.542; C −0.514 ± 0.266; D −0.825 ± 0.668; P −0.154 ± 0.123; O −2.486 ± 1.279.

## 6. Buckets → `res_buckets918.json`

Cell = `[n, dates, hit, mid, residual, date-clustered SE, Brier]`. Keys: `B1` mid band × class; `B2` share band at mid ≥ 0.90; `B3`/`B3b` expected-PP-minutes tercile at mid ≥ 0.85 / 0.90 (cuts 1.6252 and 2.9125 from the panel distribution); `B4`/`B4h` staleness × PP1; `B5`/`B5h` Dec 26 by class; `B6` rung × class at mid ≥ 0.90.

## 7. `HVPP_NO90` flag

Profile: analysis filter plus `mid >= 0.90` and `sh10 * (tpp10 + con10) / 120 >= 2.9124673`. Golden: 105 legs, 44 players, 23 teams; 91 hits; Dec 3–10 56 of 67; Dec 11–26 35 of 38.
Walk-forward: `x = 1` when flagged, train on `mid >= 0.85` (or `0.90`) before each date, score test legs at `mid >= 0.90`. Golden: −0.00107 ± 0.00063 (t −1.70); flagged test legs 57 of 66; fold coefficients −0.42 to −0.58 (last −0.45).

## 8. Top-16 selection

```
def top(f): group_by(.d) | map(sort_by(0 - f) | reduce .[] as $r ({seen:{}, out:[]}; ($r.leg | split("-")[2]) as $pl
  | if (.out | length) >= 16 or .seen[$pl] then . else (.seen[$pl] = true | .out += [$r]) end) | .out) | flatten;
```
on `wf918.jsonl` rows with `g == "all"`, per arm: `top(.p)` against `top(.mid)`. Golden: mid 149 of 158; C 150; S 149; P 149.

## 9. Dabble → `d918.jsonl` (562 legs), cells, walk-forward

Build: `cat R/CLA-523_scripts/nhl_sg523.jsonl data/iteration/dabble_2026-12-29/dabble_ledger.csv | jq -R -s -c`. Lines starting with `{` are skater-games; the rest are CSV rows split on commas (columns: 6 player, 7 team, 9 league, 10 event_id, 11 event_date, 12 market, 13 line, 14 side, 17 result, 19 model_p). Filter **before any output**: `.[9] == "nhl" and "2026-12-27" > .[11] and .[11] > "2026-10-01"` and result win or loss. Distinct on player, date, market, line, side. History key: lower-case letters of the name plus team; prior games need `d < event_date` and `gid != event_id`; `sh10 = Σpp / Σtpp` over the last 10, 5+ needed, capped at 1.
Golden: 562 legs, 33 dates, 403 with a model probability, 0 leak rows, 40 legs on Dec 26. "Less" 294 legs 0.605 vs 0.697; shots + points "less" 221 legs 0.557 vs 0.672.
Walk-forward: offset `logit(model_p)`, arms Z, C (`sh10 >= 0.45`), U (`sh10 == null`), S; folds from the 6th date. Output `res_dabble_wf918.json`.

## 10. Game and team level

Game table from `tgraw918.jsonl`: both teams need 5+ earlier games on file. `epp = (tpp10_A + con10_B)/2 + (tpp10_B + con10_A)/2`; `rpp` = realised PP seconds of both teams; goals exclude the shootout winner. Golden: 230 games; r(epp, rpp) 0.073; r(epp, goals) 0.101; r(rpp, goals) 0.119; 10+ goals 23 of 230.
Team table: 460 team-games; `e = (tpp10 + con10_opp)/2`; baseline `lam = (own goals L10 + opponent goals-against L10)/2` with a Poisson tail as offset. Golden: 6+ slope per 40 s +0.286 ± 0.175; 5+ +0.108 ± 0.114.

## Traps met

- `def top($f)` evaluates the argument against the caller; use a filter parameter `def top(f)`.
- The sandwich divides by zero when the feature is constant in a cell (PP1 dummy on PP1-only legs); guard on the feature variance.
- A cell where nearly every leg hits has a collapsed SE; read the counts.
- Two files passed to one `jq -R -s` are concatenated, so a census over both ledgers double-counts.
