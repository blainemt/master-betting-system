# CLA-897 scripts: blitz rate and QB response, walk-forward pass 4

Written December 30, 2026 (PT). Every number in the report comes from the single-line `jq` programs below, run inline in this order. Python was refused in this runner, so `cla897_qb_response_shadow.py` is an **unexecuted** port.

Path shorthand used below (the real calls used absolute paths, no `cd`):

- `W` = `/workspace/master-betting`
- `S` = `W/research/claude_architect/reports/CLA-897_scripts`

Holdout: the 2026 weekly file is the December 26, 10:28 AM PT backfill (last games December 25). The games file is filtered to `gameday < 2026-12-27`. The PFF folders dated December 27 to 29 were not opened.

## Files

| File | Rows | Content |
|---|---:|---|
| `s1_rows.jsonl` | 22,888 | Passer rows (`k = "o"`) and defender rows (`k = "d"`) from the weekly files, 2020 to 2026 |
| `s2_tg.jsonl` | 3,842 | One row per defence team-game: defence totals (`qh`, `sk`, `dit`, `dbqh`), the offence passing line, every passer (`ps`), primary passer (`q`) |
| `s3_feat.jsonl` | 2,971 | One row per expected-starter game with strictly prior windows: QB last-8 means, QB shrunk INT and sack rates, four defence ranks, actual line `y` |
| `s4_legs.jsonl` | 48,312 | 22 leg classes x 2,196 test games (2022 to 2026): outcome `y`, band baseline `p0`, bucket labels, walk-forward bucket-shift `p1` |
| `s4b_legs.jsonl` | 48,312 | Same legs with centred ranks `x` and walk-forward linear-offset `pl` |
| `r0_classes.jsonl` | 22 | Class hit rate, baseline, Brier, by season |
| `r1_all.jsonl` | 88 | Bucket contrasts and bucket-shift Brier tests |
| `r2_slopes.jsonl` | 88 | Rank slopes and linear-offset Brier tests |
| `r3_pooled90.jsonl` | 4 | Pooled 90%+ groups by blitz and pressure bucket, by season, and the double-high cell |
| `r4_pairs.jsonl` | 10 | Same-quarterback pair dependence |
| `r5_tails.jsonl` | 8 | Tail-total legs against the game-level index |
| `multiple_testing_ledger.jsonl` | 7 | Test counts for the ledger |

Row layouts:

- `r1_all`: `[class, twin, n, hit%, p0%, n_lo, res_lo, res_mid, n_hi, res_hi, hi-lo, se, z, dBrier x1e4, se, t]`. Residual = hit minus baseline, in points.
- `r2_slopes`: `[class, twin, n, slope, se, z, dBrier x1e4, se, t]`. Slope = points of hit rate across the full rank range 0 to 1.

Twins: `bz` = blitz twin rank (`bz16r`), `pr` = pressure twin rank (`prr`), `ds` = defence sack-rate rank (`dsr`), `di` = defence interception-rate rank (`dir`).

Zero-based weekly-file columns: 3 position, 4 position group, 6 season, 7 week, 8 season type, 9 game id, 10 team, 11 opponent, 12 completions, 13 attempts, 14 passing yards, 15 passing TDs, 16 interceptions thrown, 17 sacks suffered, 32 carries, 70 `def_sacks`, 72 `def_qb_hits`, 73 `def_interceptions`. All seven files have 150 fields per row.

## S1. Passer and defender rows

```
cat W/data/raw/nfl_week_2020.csv W/data/raw/nfl_week_2021.csv W/data/raw/nfl_week_2022.csv W/data/raw/nfl_week_2023.csv W/data/raw/nfl_week_2024.csv W/data/raw/nfl_week_2025.csv W/data/_guardian_backfill/2026-12-26/nfl/nfl_week_2026.csv | jq -R -c 'def n(i): (.[i] | if . == "" or . == "NA" or . == null then 0 else tonumber end); gsub("\"[^\"]*\"";"") | split(",") | select(.[0] != "player_id") | [(if (n(13) > 0 or n(17) > 0) then {k:"o", pid:.[0], nm:.[1], pos:.[3], s:n(6), w:n(7), st:.[8], g:.[9], tm:.[10], opp:.[11], cmp:n(12), att:n(13), py:n(14), td:n(15), it:n(16), sk:n(17), car:n(32), nf:length} else empty end), (if (n(70) > 0 or n(72) > 0 or n(73) > 0) then {k:"d", pg:.[4], s:n(6), w:n(7), st:.[8], g:.[9], tm:.[10], opp:.[11], dsk:n(70), dqh:n(72), dit:n(73), nf:length} else empty end)] | .[]' > S/s1_rows.jsonl
```

## S2. Defence team-game table

```
jq -n -c 'reduce inputs as $r ({}; if $r.k == "d" then ($r.g + "|" + $r.tm) as $k | .[$k].g = $r.g | .[$k].d = $r.tm | .[$k].o = $r.opp | .[$k].s = $r.s | .[$k].w = $r.w | .[$k].st = $r.st | .[$k].qh += $r.dqh | .[$k].sk += $r.dsk | .[$k].dit += $r.dit | (if $r.pg == "DB" then .[$k].dbqh += $r.dqh else . end) else ($r.g + "|" + $r.opp) as $k | .[$k].g = $r.g | .[$k].d = $r.opp | .[$k].o = $r.tm | .[$k].s = $r.s | .[$k].w = $r.w | .[$k].st = $r.st | .[$k].att += $r.att | .[$k].osk += $r.sk | .[$k].cmp += $r.cmp | .[$k].py += $r.py | .[$k].oit += $r.it | .[$k].ps[$r.pid] = {nm: $r.nm, pos: $r.pos, att: $r.att, cmp: $r.cmp, py: $r.py, it: $r.it, sk: $r.sk, td: $r.td, car: $r.car} | (if ($r.att > ((.[$k].qa) // -1)) then (.[$k].qa = $r.att | .[$k].q = $r.pid) else . end) end) | to_entries[] | .value | select(.att != null) | . + {t: (.s * 100 + .w), qh: (.qh // 0), sk: (.sk // 0), dit: (.dit // 0), dbqh: (.dbqh // 0), db: (.att + .osk)}' S/s1_rows.jsonl > S/s2_tg.jsonl
```

Check: defence-side interceptions equal offence-side interceptions in every season; defence-side sacks are 99.2% to 99.7% of offence-side sacks.

## S3. Strictly prior features per expected starter

```
jq -s -c '. as $T | ($T | map(select(2022 > .s))) as $P | (($P | map(.dbqh) | add) / ($P | map(.db) | add)) as $lgb | (($P | map(.qh) | add) / ($P | map(.db) | add)) as $lgp | (($P | map(.sk) | add) / ($P | map(.db) | add)) as $lgs | (($P | map(.dit) | add) / ($P | map(.att) | add)) as $lgi | ($T | group_by(.d) | map(sort_by(.t) | . as $a | [range(0; length) | . as $i | $a[$i] as $c | ($a[0:$i] | map(select(2 > ($c.s - .s)))) as $h | ($h | .[-8:]) as $h8 | ($h | .[-16:]) as $h16 | {k: ($c.g + "|" + $c.d), t: $c.t, v: (if ($h8 | length) >= 4 then {bz16: ((($h16 | map(.dbqh) | add) + 150 * $lgb) / (($h16 | map(.db) | add) + 150)), pr: ((($h8 | map(.qh) | add) + 150 * $lgp) / (($h8 | map(.db) | add) + 150)), ds: ((($h8 | map(.sk) | add) + 150 * $lgs) / (($h8 | map(.db) | add) + 150)), di: ((($h16 | map(.dit) | add) + 300 * $lgi) / (($h16 | map(.att) | add) + 300))} else null end)}]) | add) as $DF | (reduce ($DF | map(select(.v != null)) | group_by(.t) | map(. as $G | ($G | length) as $n | select($n >= 8) | ($G | map(.v.bz16) | sort) as $s1 | ($G | map(.v.pr) | sort) as $s2 | ($G | map(.v.ds) | sort) as $s3 | ($G | map(.v.di) | sort) as $s4 | $G | map(. as $r | {k: $r.k, v: ($r.v + {bz16r: (($s1 | map(select($r.v.bz16 > .)) | length) / ($n - 1)), prr: (($s2 | map(select($r.v.pr > .)) | length) / ($n - 1)), dsr: (($s3 | map(select($r.v.ds > .)) | length) / ($n - 1)), dir: (($s4 | map(select($r.v.di > .)) | length) / ($n - 1))})})) | add | .[]) as $x ({}; .[$x.k] = $x.v)) as $DR | ($T | map(. as $x | {pid: $x.q, t: $x.t, s: $x.s} + ($x.ps[$x.q] | {att, cmp, py, it, sk})) | group_by(.pid) | map({key: .[0].pid, value: sort_by(.t)}) | from_entries) as $QH | (reduce ($T | group_by(.o) | map(sort_by(.t) | . as $a | [range(1; length) | . as $i | {k: ($a[$i].g + "|" + $a[$i].o), v: $a[$i - 1].q}]) | add | .[]) as $x ({}; .[$x.k] = $x.v)) as $EQ | $T[] | . as $x | ($EQ[$x.g + "|" + $x.o]) as $e | select($e != null) | ($x.ps[$e]) as $act | select($act != null) | (($QH[$e] // []) | map(select($x.t > .t and 2 > ($x.s - .s) and .att >= 15))) as $h | ($h | .[-8:]) as $h8 | ($h | .[-16:]) as $h16 | select(($h8 | length) >= 4) | ($DR[$x.g + "|" + $x.d]) as $dv | select($dv != null) | {g: $x.g, s: $x.s, w: $x.w, t: $x.t, st: $x.st, tm: $x.o, d: $x.d, qb: $e, nm: $act.nm, prim: ($x.q == $e), n8: ($h8 | length), cmp8: (($h8 | map(.cmp) | add) / ($h8 | length)), att8: (($h8 | map(.att) | add) / ($h8 | length)), py8: (($h8 | map(.py) | add) / ($h8 | length)), qir: ((($h16 | map(.it) | add) + 300 * $lgi) / (($h16 | map(.att) | add) + 300)), qsr: ((($h16 | map(.sk) | add) + 150 * $lgs) / (($h16 | map(.att + .sk) | add) + 150)), bz16r: $dv.bz16r, prr: $dv.prr, dsr: $dv.dsr, dir: $dv.dir, bz16: $dv.bz16, pr: $dv.pr, ds: $dv.ds, di: $dv.di, y: {cmp: $act.cmp, att: $act.att, py: $act.py, it: $act.it, sk: $act.sk}}' S/s2_tg.jsonl > S/s3_feat.jsonl
```

## S4. Legs, band baseline `p0`, walk-forward bucket shift `p1`

```
jq -s -c 'def tb: if 0.3334 > . then "lo" elif 0.6667 > . then "mid" else "hi" end; def ind: if . then 1 else 0 end; def off: if . == null then 0 else (.r / (.n + 100)) end; def cl: if 0.01 > . then 0.01 elif . > 0.995 then 0.995 else . end; . as $F | ($F | map(select(2022 > .s))) as $P | ($P | map(.qir) | sort) as $qi | ($qi[(($qi | length) / 3) | floor]) as $i1 | ($qi[(($qi | length) * 2 / 3) | floor]) as $i2 | ($P | map(.qsr) | sort) as $qs | ($qs[(($qs | length) / 3) | floor]) as $s1 | ($qs[(($qs | length) * 2 / 3) | floor]) as $s2 | [$F[] | . as $r | $r.y as $y | (if $i1 > $r.qir then "L" elif $i2 > $r.qir then "M" else "H" end) as $qit | (if $s1 > $r.qsr then "L" elif $s2 > $r.qsr then "M" else "H" end) as $qst | {t: $r.t, s: $r.s, g: $r.g, tm: $r.tm, bz: ($r.bz16r | tb), pr: ($r.prr | tb), ds: ($r.dsr | tb), di: ($r.dir | tb)} as $base | (["cmp_f60", ($y.cmp >= ((0.6 * $r.cmp8) | round)), ""], ["cmp_f70", ($y.cmp >= ((0.7 * $r.cmp8) | round)), ""], ["cmp_f80", ($y.cmp >= ((0.8 * $r.cmp8) | round)), ""], ["cmp_c130", (((1.3 * $r.cmp8) | round) > $y.cmp), ""], ["cmp_c145", (((1.45 * $r.cmp8) | round) > $y.cmp), ""], ["att_f60", ($y.att >= ((0.6 * $r.att8) | round)), ""], ["att_f70", ($y.att >= ((0.7 * $r.att8) | round)), ""], ["att_f80", ($y.att >= ((0.8 * $r.att8) | round)), ""], ["att_c130", (((1.3 * $r.att8) | round) > $y.att), ""], ["att_c145", (((1.45 * $r.att8) | round) > $y.att), ""], ["py_f50", ($y.py >= (0.5 * $r.py8)), ""], ["py_f60", ($y.py >= (0.6 * $r.py8)), ""], ["py_f70", ($y.py >= (0.7 * $r.py8)), ""], ["py_c150", ((1.5 * $r.py8) > $y.py), ""], ["py_c170", ((1.7 * $r.py8) > $y.py), ""], ["int_no2", (2 > $y.it), $qit], ["int_no3", (3 > $y.it), $qit], ["int_yes1", ($y.it >= 1), $qit], ["sk_no4", (4 > $y.sk), $qst], ["sk_no5", (5 > $y.sk), $qst], ["sk_no6", (6 > $y.sk), $qst], ["sk_yes1", ($y.sk >= 1), $qst]) as $c | $base + {c: $c[0], cell: ($c[0] + ":" + $c[2]), y: ($c[1] | ind)}] | group_by(.cell) | map(group_by(.t) as $W | foreach $W[] as $wk ({n: 0, h: 0, B: {}}; . as $S | (if $S.n >= 150 then ($S.h / $S.n) else null end) as $p0 | ($wk | map(. as $l | $l + {p0: $p0, p1: (if $p0 == null then null else {bz: (($p0 + ($S.B["bz:" + $l.bz] | off)) | cl), pr: (($p0 + ($S.B["pr:" + $l.pr] | off)) | cl), ds: (($p0 + ($S.B["ds:" + $l.ds] | off)) | cl), di: (($p0 + ($S.B["di:" + $l.di] | off)) | cl)} end)})) as $out | {n: ($S.n + ($wk | length)), h: ($S.h + ($wk | map(.y) | add)), B: (if $p0 == null then $S.B else (reduce $wk[] as $l ($S.B; reduce ("bz", "pr", "ds", "di") as $tw (.; ($tw + ":" + $l[$tw]) as $k | .[$k].n += 1 | .[$k].r += ($l.y - $p0)))) end), out: $out}; .out[])) | .[] | select(.p0 != null and .s >= 2022)' S/s3_feat.jsonl > S/s4_legs.jsonl
```

## S4b. Same legs with centred ranks and a walk-forward linear offset `pl`

Identical to S4 except: `$base` carries `x: {bz: ($r.bz16r - 0.5), pr: ($r.prr - 0.5), ds: ($r.dsr - 0.5), di: ($r.dir - 0.5)}` instead of bucket labels; the state holds `L` (per twin `sxx`, `sxy`) instead of `B`; and

```
def beta: if . == null then 0 else (.sxy / (.sxx + 10)) end;
pl: {bz: (($p0 + (($S.L.bz | beta) * $l.x.bz)) | cl), pr: ..., ds: ..., di: ...}
L update: reduce $wk[] as $l ($S.L; reduce ("bz", "pr", "ds", "di") as $tw (.; ($l.x[$tw]) as $x | ($l.y - $p0) as $rr | .[$tw].sxx += $x * $x | .[$tw].sxy += $x * $rr))
```

Output `S/s4b_legs.jsonl`.

## R0. Class summary

```
jq -s -c 'def p1r: ((. * 1000) | round) / 10; group_by(.c) | map({c: .[0].c, n: length, wk: (map(.t) | unique | length), hit: (((map(.y) | add) / length) | p1r), p0: (((map(.p0) | add) / length) | p1r), brier: ((((map((.p0 - .y) | . * .) | add) / length) * 100000 | round) / 100000), n90: (map(select(.p0 >= 0.9)) | length), hit90: ((map(select(.p0 >= 0.9))) as $A | if ($A | length) > 0 then ((($A | map(.y) | add) / ($A | length)) | p1r) else null end), p90: ((map(select(.p0 >= 0.9))) as $A | if ($A | length) > 0 then ((($A | map(.p0) | add) / ($A | length)) | p1r) else null end), bys: (group_by(.s) | map([.[0].s, length, (((map(.y) | add) / length) | p1r), (((map(.p0) | add) / length) | p1r)]))})[]' S/s4_legs.jsonl > S/r0_classes.jsonl
```

## R1. Bucket contrasts and bucket-shift Brier (week-clustered)

```
jq -s -c 'def p1r: ((. * 1000) | round) / 10; def stats($tw): . as $R | ($R | length) as $n | ($R | map(select(.[$tw] == "hi"))) as $H | ($R | map(select(.[$tw] == "lo"))) as $L | ($R | map(select(.[$tw] == "mid"))) as $M | (($H | map(.y - .p0) | add) / ($H | length)) as $rh | (($L | map(.y - .p0) | add) / ($L | length)) as $rl | (($M | map(.y - .p0) | add) / ($M | length)) as $rm | ($R | group_by(.t) | map((((map(select(.[$tw] == "hi") | (.y - .p0 - $rh)) | add) // 0) / ($H | length)) - (((map(select(.[$tw] == "lo") | (.y - .p0 - $rl)) | add) // 0) / ($L | length))) | map(. * .) | add | sqrt) as $se | ($R | map(((.p1[$tw] - .y) | . * .) - ((.p0 - .y) | . * .))) as $D | (($D | add) / $n) as $dB | (($R | group_by(.t) | map((map(((.p1[$tw] - .y) | . * .) - ((.p0 - .y) | . * .) - $dB) | add)) | map(. * .) | add | sqrt) / $n) as $sB | [$R[0].c, $tw, $n, ((($R | map(.y) | add) / $n) | p1r), ((($R | map(.p0) | add) / $n) | p1r), ($L | length), ($rl | p1r), ($rm | p1r), ($H | length), ($rh | p1r), (($rh - $rl) | p1r), ($se | p1r), ((($rh - $rl) / $se * 100 | round) / 100), (($dB * 100000 | round) / 10), (($sB * 100000 | round) / 10), (if $sB > 0 then (($dB / $sB * 100 | round) / 100) else null end)]; group_by(.c) | map(. as $R | ("bz", "pr", "ds", "di") as $tw | ($R | stats($tw))) | .[]' S/s4_legs.jsonl > S/r1_all.jsonl
```

## R2. Rank slopes and linear-offset Brier (week-clustered)

```
jq -s -c 'def stats($tw): . as $R | ($R | length) as $n | ($R | map(.x[$tw] * .x[$tw]) | add) as $sxx | (($R | map(.x[$tw] * (.y - .p0)) | add) / $sxx) as $b | (($R | group_by(.t) | map((map(.x[$tw] * ((.y - .p0) - $b * .x[$tw])) | add)) | map(. * .) | add | sqrt) / $sxx) as $se | (($R | map(((.pl[$tw] - .y) | . * .) - ((.p0 - .y) | . * .)) | add) / $n) as $dB | (($R | group_by(.t) | map((map(((.pl[$tw] - .y) | . * .) - ((.p0 - .y) | . * .) - $dB) | add)) | map(. * .) | add | sqrt) / $n) as $sB | [$R[0].c, $tw, $n, (($b * 1000 | round) / 10), (($se * 1000 | round) / 10), (($b / $se * 100 | round) / 100), (($dB * 100000 | round) / 10), (($sB * 100000 | round) / 10), (if $sB > 0 then (($dB / $sB * 100 | round) / 100) else null end)]; group_by(.c) | map(. as $R | ("bz", "pr", "ds", "di") as $tw | ($R | stats($tw))) | .[]' S/s4b_legs.jsonl > S/r2_slopes.jsonl
```

## R3. Pooled 90%+ groups

Groups (legs with `p0 >= 0.9`): `floor90` = `cmp_f60`, `att_f60`, `py_f50`; `ceil90` = `cmp_c145`, `att_c145`, `py_c150`, `py_c170`, `int_no3`; `sack90` = `sk_no6`, `sk_no5`; `other` = the rest (ignored in the report).

```
jq -s -c 'def p1r: ((. * 1000) | round) / 10; def dz($tw): . as $R | ($R | map(select(.[$tw] == "hi"))) as $H | ($R | map(select(.[$tw] == "lo"))) as $L | ($R | map(select(.[$tw] == "mid"))) as $M | (($H | map(.y - .p0) | add) / ($H | length)) as $rh | (($L | map(.y - .p0) | add) / ($L | length)) as $rl | ($R | group_by(.t) | map((((map(select(.[$tw] == "hi") | (.y - .p0 - $rh)) | add) // 0) / ($H | length)) - (((map(select(.[$tw] == "lo") | (.y - .p0 - $rl)) | add) // 0) / ($L | length))) | map(. * .) | add | sqrt) as $se | {tw: $tw, n: ($R | length), lo: [($L | length), ((($L | map(.y) | add) / ($L | length)) | p1r), ((($L | map(.p0) | add) / ($L | length)) | p1r)], mid: [($M | length), ((($M | map(.y) | add) / ($M | length)) | p1r), ((($M | map(.p0) | add) / ($M | length)) | p1r)], hi: [($H | length), ((($H | map(.y) | add) / ($H | length)) | p1r), ((($H | map(.p0) | add) / ($H | length)) | p1r)], d: (($rh - $rl) | p1r), se: ($se | p1r), z: ((($rh - $rl) / $se * 100 | round) / 100)}; map(select(.p0 >= 0.9)) | map(. + {grp: (if (.c == "cmp_f60" or .c == "att_f60" or .c == "py_f50") then "floor90" elif (.c == "cmp_c145" or .c == "att_c145" or .c == "py_c150" or .c == "py_c170" or .c == "int_no3") then "ceil90" elif (.c == "sk_no6" or .c == "sk_no5") then "sack90" else "other" end)}) | group_by(.grp) | map(. as $G | {grp: $G[0].grp, n: ($G | length), bz: ($G | dz("bz")), pr: ($G | dz("pr")), bz_by_season: ($G | group_by(.s) | map([.[0].s, (dz("bz") | .d, .se)])), heat: (($G | map(select(.bz == "hi" and .pr == "hi"))) as $A | ($G | map(select((.bz == "hi" and .pr == "hi") | not))) as $B | [($A | length), ((($A | map(.y) | add) / ($A | length)) | p1r), ((($A | map(.p0) | add) / ($A | length)) | p1r), ($B | length), ((($B | map(.y) | add) / ($B | length)) | p1r), ((($B | map(.p0) | add) / ($B | length)) | p1r)])})[]' S/s4_legs.jsonl > S/r3_pooled90.jsonl
```

## R4. Same-quarterback pair dependence

```
jq -s -c 'def p1r: ((. * 1000) | round) / 10; def phi($a; $b): map(select(.[$a] != null and .[$b] != null)) as $R | ($R | length) as $n | (($R | map(.[$a]) | add) / $n) as $pa | (($R | map(.[$b]) | add) / $n) as $pb | (($R | map(.[$a] * .[$b]) | add) / $n) as $pab | {pair: ($a + " x " + $b), n: $n, pa: ($pa | p1r), pb: ($pb | p1r), both: ($pab | p1r), indep: (($pa * $pb) | p1r), phi: ((($pab - $pa * $pb) / ((($pa * (1 - $pa)) * ($pb * (1 - $pb))) | sqrt) * 1000 | round) / 1000), miss_both: (($R | map(select(.[$a] == 0 and .[$b] == 0)) | length)), miss_both_indep: (((1 - $pa) * (1 - $pb) * $n * 10 | round) / 10)}; group_by(.g + "|" + .tm) | map(reduce .[] as $l ({}; .[$l.c] = $l.y)) | . as $Q | [(["cmp_f60", "py_f50"], ["att_f60", "py_f50"], ["cmp_f60", "att_f60"], ["cmp_c145", "py_c150"], ["att_c145", "cmp_c145"], ["int_no3", "py_f50"], ["int_no3", "cmp_f60"], ["sk_no6", "py_f50"], ["int_no3", "sk_no6"], ["cmp_f60", "cmp_c145"]) as $p | ($Q | phi($p[0]; $p[1]))] | .[]' S/s4_legs.jsonl > S/r4_pairs.jsonl
```

## R5. Tail-total legs against the game-level index

Games with both expected starters in `s3_feat.jsonl`. Index = mean of the two defences' ranks. Zero-based games-file columns: 0 game id, 4 game day, 8 away score, 10 home score, 29 closing total.

```
jq -R -s -c 'def p1r: ((. * 1000) | round) / 10; def tg: if 0.408 > . then "lo" elif 0.592 > . then "mid" else "hi" end; split("\n") | map(select(length > 0)) | (map(select(startswith("{")) | fromjson)) as $F | (map(select(startswith("{") | not)) | map(split(","))) as $C | (reduce ($C[1:][] | select(.[29] != "" and .[29] != "NA" and .[10] != "" and .[10] != "NA" and "2026-12-27" > .[4])) as $r ({}; .[$r[0]] = {tl: ($r[29] | tonumber), pts: (($r[10] | tonumber) + ($r[8] | tonumber))})) as $G | ($F | group_by(.g) | map(select(length == 2) | . as $p | $G[$p[0].g] as $gm | select($gm != null) | {g: $p[0].g, s: $p[0].s, t: $p[0].t, gb: (($p[0].bz16r + $p[1].bz16r) / 2), gp: (($p[0].prr + $p[1].prr) / 2), d: ($gm.pts - $gm.tl)})) as $L | [$L[] | . as $r | (["no_ov10", (10.5 > $r.d)], ["no_ov14", (14.5 > $r.d)], ["yes_ov10", ($r.d > -10.5)], ["yes_ov14", ($r.d > -14.5)]) as $c | $r + {c: $c[0], y: (if $c[1] then 1 else 0 end)}] | group_by(.c) | map(group_by(.t) as $W | [foreach $W[] as $wk ({n: 0, h: 0}; . as $S | {n: ($S.n + ($wk | length)), h: ($S.h + ($wk | map(.y) | add)), out: ($wk | map(. + {p0: (if $S.n >= 100 then ($S.h / $S.n) else null end)}))}; .out[])] | map(select(.p0 != null and .s >= 2022)) | . as $R | ($R | length) as $n | ("gb", "gp") as $tw | ($R | map((.[$tw] - 0.5) | . * .) | add) as $sxx | (($R | map((.[$tw] - 0.5) * (.y - .p0)) | add) / $sxx) as $b | (($R | group_by(.t) | map((map((.[$tw] - 0.5) * ((.y - .p0) - $b * (.[$tw] - 0.5))) | add)) | map(. * .) | add | sqrt) / $sxx) as $se | {c: $R[0].c, tw: $tw, n: $n, hit: ((($R | map(.y) | add) / $n) | p1r), p0: ((($R | map(.p0) | add) / $n) | p1r), bk: ($R | group_by(.[$tw] | tg) | map([(.[0][$tw] | tg), length, (((map(.y) | add) / length) | p1r)])), slope: ($b | p1r), se: ($se | p1r), z: (($b / $se * 100 | round) / 100)}) | .[]' W/data/_guardian_backfill/2026-12-26/nfl/nfl_games.csv S/s3_feat.jsonl > S/r5_tails.jsonl
```

## Placed legs in the new classes (audit only)

```
grep -h -E 'KXNFLPASS(COMP|INT)-26DEC(14|25)' W/data/real_kalshi_combos.jsonl | jq -c 'select((.row_type // .event // "") == "leg_grades") | .legs[] | select((.market_ticker // "") | test("KXNFLPASS(COMP|INT)-26DEC(14|25)")) | [.market_ticker, .side, .outcome, .side_ask]' | sort | uniq -c
```

The date tokens are fixed in the pattern so no sealed row can print.

## Traps met

- Sibling extracts that the earlier blitz briefs built on (`CLA-131_scripts/bzf.jsonl` and `dtg.jsonl`, `CLA-066_scripts/pg.jsonl`, `CLA-105_scripts/fl105.jsonl`, `CLA-081_scripts/preds.jsonl`, `CLA-130_scripts/tf.jsonl`) are no longer on disk. Rebuild from the weekly files with S1 to S3.
- The real charting files CLA-316 read (`research/nfl_specialist/ns9_cos028/raw/`, `research/matchup_features/cos061_tactical/nfl_tactical_features.parquet`) are also gone.
- `CLA-781_scripts/g781.jsonl` (the tracker universe) holds no NFL legs. The pool snapshots start December 26, 7:19 PM PT, so their NFL legs are on sealed games.
- A walk-forward shift that learns nothing still makes Brier worse by the variance of the learned offset, with a small standard error. "Worse at 2 standard errors" in R1 and R2 is that cost, not evidence of a reversed effect.
- The 22 classes share 2,196 quarterback games, so the 88 tests in each table are strongly correlated.
