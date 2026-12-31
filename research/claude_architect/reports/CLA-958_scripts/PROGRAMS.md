# CLA-958 programs (inline jq, run December 30, 2026, 7:10–7:25 AM PT)

`python3` was refused in this runner. Every program below ran as a single-line inline `jq` call. `R` stands for `/workspace/master-betting/research/claude_architect/reports`. Paste a body between single quotes; none contains an apostrophe. Each body is one line when run (wrapped here only where marked).

Sealed data: nothing dated December 27, 2026 or later is read. `g781.jsonl` ends Dec 26, `pg927.jsonl` ends Dec 25, and the Dabble programs filter on event date ≤ 2026-12-26 before using any result.

## Stage S1: synthetic legs (`legs958.jsonl`, 81,608 rows)

`cat R/CLA-927_scripts/pg927.jsonl R/CLA-927_scripts/rd927.jsonl | jq -c -n '<S1>' > R/CLA-958_scripts/legs958.jsonl`

```
reduce inputs as $r ({pg:{}, rd:[]}; if ($r|has("tm")) then .pg[($r.s+"|"+$r.id+"|"+$r.d)] = {g:$r.g,tm:$r.tm,opp:$r.opp,ha:$r.ha,mar:$r.mar,tot:$r.tot,ot:$r.ot,ou:$r.ou,hsp:$r.hsp,min:$r.min} else .rd += [$r] end) | .pg as $pg | .rd[] | . as $r | $pg[($r.s+"|"+$r.id+"|"+$r.d)] as $p | select($p != null) | (if $r.k == "pts" then 2 else 1 end) as $dl | ([{r:"F1",thr:$r.lo,f:1},{r:"F0",thr:($r.lo - $dl),f:1},{r:"C1",thr:$r.hi,f:0},{r:"C0",thr:($r.hi + $dl),f:0}][]) as $q | select($q.f == 0 or $q.thr >= 1) | {s:$r.s,d:$r.d,g:$p.g,tm:$p.tm,opp:$p.opp,ha:$p.ha,id:$r.id,k:$r.k,r:$q.r,f:$q.f,thr:$q.thr,h:(if $q.f == 1 then (if $r.y >= $q.thr then 1 else 0 end) else (if $r.y <= $q.thr then 1 else 0 end) end),z:(if $r.sdv > 0 then ((if $q.f == 1 then ($r.m - $q.thr) else ($q.thr - $r.m) end) / $r.sdv) else null end),mar:$p.mar,tot:$p.tot,ot:$p.ot,ou:$p.ou,hsp:$p.hsp,min:$p.min,pmm:$r.pmm}
```

Fields: `s` season (A 2025-26, B 2026-27), `d`, `g`, `tm`, `opp`, `ha`, `id`, `k` stat, `r` rung, `f` 1 floor / 0 ceiling, `thr` strike, `h` hit, `z` depth in own SD, `mar` team margin, `tot`, `ot`, `ou`, `hsp` home closing spread (B only), `min` tonight, `pmm` as-of mean minutes.

## Stage S2: walk-forward leg probability (`lp958.jsonl`, 79,596 rows)

`jq -s -c '<S2>' R/CLA-958_scripts/legs958.jsonl > R/CLA-958_scripts/lp958.jsonl`

```
def zb: if . == null then "n" elif . < 1.25 then "a" elif . < 1.6 then "b" elif . < 2.0 then "c" elif . < 2.4 then "d" else "e" end; sort_by(.d) | group_by(.d) | reduce .[] as $day ({c:{}, out:[]}; .c as $c | .out += [$day[] | (.k+"|"+.r) as $k1 | ($k1+"|"+(.z|zb)) as $k2 | ($c[$k2] // [0,0]) as $c2 | ($c[$k1] // [0,0]) as $c1 | . + {zb:(.z|zb), p:(if $c2[0] >= 150 then ($c2[1]/$c2[0]) elif $c1[0] >= 150 then ($c1[1]/$c1[0]) else null end)}] | reduce $day[] as $x (.; ($x.k+"|"+$x.r) as $k1 | ($k1+"|"+($x.z|zb)) as $k2 | .c[$k1] = [((.c[$k1][0] // 0) + 1), ((.c[$k1][1] // 0) + $x.h)] | .c[$k2] = [((.c[$k2][0] // 0) + 1), ((.c[$k2][1] // 0) + $x.h)])) | .out[] | select(.p != null)
```

The probability of a leg is the hit rate of its stat × rung × depth-bin cell on strictly earlier dates (150 earlier legs needed; falls back to stat × rung).

Calibration check (report §4.1), `jq -s -c` on `lp958.jsonl`:

```
group_by(.s + .r) | map(. as $L | ($L | group_by(.d) | map((map(.h - .p) | add))) as $ed | {k: ($L[0].s + $L[0].r), n: ($L | length), dates: ($ed | length), hit: (($L | map(.h) | add) / ($L | length)), pbar: (($L | map(.p) | add) / ($L | length)), se_date: ((($ed | map(. * .) | add) | sqrt) / ($L | length)), brier: (($L | map((.h - .p) * (.h - .p)) | add) / ($L | length)), first: ($L | map(.d) | min)})
```

## Stage S3: expected margin and join (`em958.jsonl`, `lpe958.jsonl`)

`jq -s -c '<S3a>' R/CLA-927_scripts/pg927.jsonl > R/CLA-958_scripts/em958.jsonl`

```
(map(select(.g < "401838140" or .g > "401838143") | {s, g, d, ts, tm, opp, ha, mar}) | unique_by(.s + "|" + .g + "|" + .tm) | group_by(.s + "|" + .g) | sort_by(.[0].ts)) | reduce .[] as $G ({t:{}, out:[]}; .t as $t | .out += [$G[] | . as $x | ($t[($x.s + $x.tm)] // [0,0]) as $a | ($t[($x.s + $x.opp)] // [0,0]) as $b | {key: ($x.s + "|" + $x.g + "|" + $x.tm), em: (if $a[0] >= 10 and $b[0] >= 10 then (($a[1] / $a[0]) - ($b[1] / $b[0]) + (if $x.ha == "home" then 2.5 else (0 - 2.5) end)) else null end)}] | reduce $G[] as $x (.; (.t[($x.s + $x.tm)] // [0,0]) as $a | .t[($x.s + $x.tm)] = [($a[0] + 1), ($a[1] + $x.mar)])) | .out[]
```

Both teams of a game are scored from the pre-game state before either is updated (no same-game leak).

`cat R/CLA-958_scripts/em958.jsonl R/CLA-958_scripts/lp958.jsonl | jq -c -n '<S3b>' > R/CLA-958_scripts/lpe958.jsonl`

```
reduce inputs as $r ({e:{}, out:[]}; if ($r|has("em")) then .e[$r.key] = $r.em else .out += [$r + {em: .e[($r.s + "|" + $r.g + "|" + $r.tm)], tsp: (if $r.hsp == null then null elif $r.ha == "home" then $r.hsp else (0 - $r.hsp) end)}] end) | .out[]
```

`tsp` is the team's own closing spread (negative = favourite). Sign checks: `tsp ≤ −6` teams won by 6.6 on average; `em ≥ 6` teams won by 8.9.

## Stage P2: pair sums per game (`pairs_r1.jsonl`, `pairs_r0.jsonl`)

`jq -s -c '<P2>' R/CLA-958_scripts/lp958.jsonl > R/CLA-958_scripts/pairs_r1.jsonl` (for the 97% rung replace the first select with `.r == "F0" or .r == "C0"` and write `pairs_r0.jsonl`). About one minute each in the background.

```
map(select(.r == "F1" or .r == "C1")) | group_by(.s + .g) | map(. as $L | {s: $L[0].s, g: $L[0].g, d: $L[0].d, cells: (reduce range(0; ($L|length)) as $i ({}; reduce range(($i + 1); ($L|length)) as $j (.; $L[$i] as $a | $L[$j] as $b | (if $a.id == $b.id then (if $a.k == $b.k then null else "P" end) elif $a.tm == $b.tm then "T" else "O" end) as $rel | if $rel == null then . else ($rel + "|" + ([$a.r[0:1], $b.r[0:1]] | sort | add)) as $key | (($a.h - $a.p) * ($b.h - $b.p)) as $ee | (1 - $a.p) as $qa | (1 - $b.p) as $qb | (($a.p * $qa * $b.p * $qb) | sqrt) as $vv | .[$key] = [((.[$key][0] // 0) + $ee), ((.[$key][1] // 0) + $vv), ((.[$key][2] // 0) + 1), ((.[$key][3] // 0) + ($a.h * $b.h)), ((.[$key][4] // 0) + ($a.p * $b.p))] end)))}) | .[]
```

Cell keys: `P` same player other stat, `T` teammates, `O` opponents; `FF`, `CC`, `CF` directions. Values: Σ e₁e₂, Σ √(p₁q₁p₂q₂), pairs, Σ both-hit, Σ p₁p₂.

Aggregate (`out_p2_pair_rho.jsonl`), `jq -c -n '<P2agg>' R/CLA-958_scripts/pairs_r1.jsonl R/CLA-958_scripts/pairs_r0.jsonl`:

```
[inputs | . as $g | ($g.cells | to_entries[]) | {s: $g.s, g: $g.g, key: .key, a: .value[0], b: .value[1], n: .value[2], both: .value[3], pp: .value[4], f: (input_filename | split("/") | last | .[6:8])}] | group_by(.f + .s + .key) | map(. as $L | (($L | map(.a) | add) / ($L | map(.b) | add)) as $rho | {rung: $L[0].f, s: $L[0].s, key: $L[0].key, pairs: ($L | map(.n) | add), games: ($L | length), rho: ($rho * 10000 | round / 10000), se: (((($L | map((.a - ($rho * .b)) * (.a - ($rho * .b))) | add) | sqrt) / ($L | map(.b) | add)) * 10000 | round / 10000), both: ((($L | map(.both) | add) / ($L | map(.n) | add)) * 10000 | round / 10000), prod: ((($L | map(.pp) | add) / ($L | map(.n) | add)) * 10000 | round / 10000)}) | .[]
```

ρ = ΣA/ΣB over games; SE = √Σ(A_g − ρB_g)² / ΣB.

## Stage P3: box leg sets and prior-season credit (`bsets958.jsonl`, `out_p3_sets.json`)

`jq -s -c '<P3a>' R/CLA-958_scripts/lpe958.jsonl > R/CLA-958_scripts/bsets958.jsonl`

```
def mk($t; $L): ($L | length) as $n | {s: $L[0].s, d: $L[0].d, g: $L[0].g, t: $t, n: $n, hits: ($L | map(.h) | add), all: (if ($L | map(.h) | add) == $n then 1 else 0 end), prod: (reduce $L[] as $x (1; . * $x.p))}; (group_by(.s + "|" + .g + "|" + .id + "|" + .r) | map(select(length >= 2) | mk(("P" + .[0].r); .))) + (map(select(.r == "F0" or .r == "C0")) | group_by(.s + "|" + .g + "|" + .tm + "|" + .r) | map((group_by(.id) | map(max_by(.p))) | select(length >= 3) | mk(("T" + .[0].r); .))) + (map(select(.r == "F0")) | group_by(.s + "|" + .g) | map((group_by(.id) | map(max_by(.p))) | select(length >= 6) | mk(("G" + .[0].r); .))) | .[]
```

Set types: `PF1`, `PF0`, `PC1`, `PC0` (one player, several stats), `TF0`, `TC0` (team, one leg per player, 3+ players), `GF0` (game, one floor per player, 6+ players).

`jq -s -c '<P3b>' R/CLA-958_scripts/bsets958.jsonl > R/CLA-958_scripts/out_p3_sets.json`

```
. as $all | ($all | map(select(.s == "A")) | group_by(.t) | map({key: .[0].t, value: ((map(.all) | add) / (map(.prod) | add))}) | from_entries) as $mu | $all | group_by(.s + .t) | map(. as $L | $mu[$L[0].t] as $m | ($L | group_by(.g) | map({e: (map(.all - .prod) | add), dd: (map(((.all - .prod) * (.all - .prod)) - ((.all - ([1, (.prod * $m)] | min)) * (.all - ([1, (.prod * $m)] | min)))) | add)})) as $G | {s: $L[0].s, t: $L[0].t, sets: ($L | length), games: ($G | length), mean_n: ((($L | map(.n) | add) / ($L | length)) * 100 | round / 100), leg_hit: ((($L | map(.hits) | add) / ($L | map(.n) | add)) * 10000 | round / 10000), all: ((($L | map(.all) | add) / ($L | length)) * 10000 | round / 10000), prod: ((($L | map(.prod) | add) / ($L | length)) * 10000 | round / 10000), gap_pp: ((($G | map(.e) | add) / ($L | length)) * 10000 | round / 100), se_pp: (((($G | map(.e * .e) | add) | sqrt) / ($L | length)) * 10000 | round / 100), multA: ($m * 10000 | round / 10000), d_brier_credit: ((($G | map(.dd) | add) / ($L | length)) * 100000 | round / 100000), se_d: (((($G | map(.dd * .dd) | add) | sqrt) / ($L | length)) * 100000 | round / 100000)})
```

`d_brier_credit` = Brier(product) − Brier(product × season-A multiplier). Only the season-B rows are tests.

## Stage P4: game script

Realized-margin table (report §4.6, first table), `jq -s -c` on `lp958.jsonl`:

```
def mb: if . <= (0 - 15) then "1_L15" elif . <= (0 - 5) then "2_L5_14" elif . < 5 then "3_close" elif . < 15 then "4_W5_14" else "5_W15" end; map(. + {mbk: (.mar | mb), fam: (.r[0:1])}) | group_by(.s + .fam + .mbk) | map(. as $L | ($L | group_by(.g) | map((map(.h - .p) | add))) as $eg | {s: $L[0].s, fam: $L[0].fam, mb: $L[0].mbk, n: ($L | length), games: ($eg | length), hit: ((($L | map(.h) | add) / ($L | length)) * 10000 | round / 10000), p: ((($L | map(.p) | add) / ($L | length)) * 10000 | round / 10000), gap_pp: ((($eg | add) / ($L | length)) * 10000 | round / 100), se_pp: (((($eg | map(. * .) | add) | sqrt) / ($L | length)) * 10000 | round / 100)})
```

Expected-margin table (`out_p4_pregame_em.json`), `jq -s -c` on `lpe958.jsonl`:

```
def eb: if . <= (0 - 8) then "1_dog8" elif . <= (0 - 3) then "2_dog3_8" elif . < 3 then "3_even" elif . < 8 then "4_fav3_8" else "5_fav8" end; map(. + {ebk: (.em | eb), fam: (.r[0:1])}) | group_by(.s + .fam + .ebk) | map(. as $L | ($L | group_by(.g) | map((map(.h - .p) | add))) as $eg | ($L | unique_by(.g + .tm)) as $tg | {s: $L[0].s, fam: $L[0].fam, eb: $L[0].ebk, n: ($L | length), games: ($eg | length), hit: ((($L | map(.h) | add) / ($L | length)) * 10000 | round / 10000), p: ((($L | map(.p) | add) / ($L | length)) * 10000 | round / 10000), gap_pp: ((($eg | add) / ($L | length)) * 10000 | round / 100), se_pp: (((($eg | map(. * .) | add) | sqrt) / ($L | length)) * 10000 | round / 100), pL15: ((($tg | map(select(.mar <= (0 - 15))) | length) / ($tg | length)) * 1000 | round / 1000), pW15: ((($tg | map(select(.mar >= 15)) | length) / ($tg | length)) * 1000 | round / 1000)})
```

Closing-spread table for season B (`out_p4_closing_spread_B.json`): same program with `def tb: if . >= 8 then "1_dog8" elif . >= 3 then "2_dog3_8" elif . > (0 - 3) then "3_even" elif . > (0 - 8) then "4_fav3_8" else "5_fav8" end;` applied to `.tsp` on rows with `.tsp != null`.

Walk-forward shifts (`out_p4_wf_script.json`), `jq -s -c` on `lpe958.jsonl` (uses `eb` and `mb` above):

```
def cl: [0.995, ([0.01, .] | max)] | min; map(. + {ebk: (.em | eb), mbk: (.mar | mb), fam: (.r[0:1])}) | . as $all | ($all | map(select(.s == "A")) | group_by(.fam + .ebk) | map({key: (.[0].fam + .[0].ebk), value: ((map(.h - .p) | add) / length)}) | from_entries) as $se | ($all | map(select(.s == "A")) | group_by(.fam + .mbk) | map({key: (.[0].fam + .[0].mbk), value: ((map(.h - .p) | add) / length)}) | from_entries) as $sm | [$all[] | select(.s == "B") | . + {pe: ((.p + $se[(.fam + .ebk)]) | cl), po: ((.p + $sm[(.fam + .mbk)]) | cl)}] | group_by(.fam) | map(. as $L | ($L | group_by(.g) | map({de: (map(((.h - .p) * (.h - .p)) - ((.h - .pe) * (.h - .pe))) | add), dq: (map(((.h - .p) * (.h - .p)) - ((.h - .po) * (.h - .po))) | add)})) as $G | {fam: $L[0].fam, n: ($L | length), games: ($G | length), brier_base: (($L | map((.h - .p) * (.h - .p)) | add) / ($L | length)), d_pregame: (($G | map(.de) | add) / ($L | length)), se_pregame: ((($G | map(.de * .de) | add) | sqrt) / ($L | length)), d_oracle: (($G | map(.dq) | add) / ($L | length)), se_oracle: ((($G | map(.dq * .dq) | add) | sqrt) / ($L | length))})
```

## Stage P5: Kalshi sets from the tracker universe

Same-player sets (`ksets958.jsonl`), `jq -c -n '<P5a>' R/CLA-781_scripts/g781.jsonl`:

```
[inputs | select(.prop and .s == "nba" and .w <= 5 and .m != null and .m >= 0.8) | {d, g, m, y, side, mk, pl: ((.l | split("-")[2] // "") | gsub("[0-9]+";"")), bd: (if .m >= 0.9 then "A" else "B" end)}] | group_by(.bd + "|" + .g + "|" + .pl) | map(. as $L | ($L | group_by(.mk + .side) | map(max_by(.m))) as $K | select(($K | length) >= 2) | {bd: $L[0].bd, d: $L[0].d, g: $L[0].g, pl: $L[0].pl, n: ($K | length), ny: ($K | map(select(.side == "yes")) | length), prod: (reduce $K[] as $x (1; . * $x.m)), all: (if ($K | map(.y) | add) == ($K | length) then 1 else 0 end), hits: ($K | map(.y) | add), sm: ($K | map(.m) | add), legs: ($K | map([.mk, .side, .m, .y]))}) | .[]
```

`bd` A = mids 90c+, B = 80–90c. One leg per stat × side (highest mid).

By composition, `jq -s -c` on `ksets958.jsonl`:

```
map(. + {comp: (if .ny == .n then "YY" elif .ny == 0 then "NN" else "YN" end)}) | group_by(.bd + .comp) | map(. as $L | ($L | group_by(.g) | map((map(.all - .prod) | add))) as $eg | ($L | group_by(.d) | map((map(.all - .prod) | add))) as $ed | {bd: $L[0].bd, comp: $L[0].comp, sets: ($L | length), games: ($eg | length), dates: ($ed | length), legs: ($L | map(.n) | add), leg_hit: ((($L | map(.hits) | add) / ($L | map(.n) | add)) * 10000 | round / 10000), leg_mid: ((($L | map(.sm) | add) / ($L | map(.n) | add)) * 10000 | round / 10000), all: ($L | map(.all) | add), prod: (($L | map(.prod) | add) * 10 | round / 10), gap_pp: ((($eg | add) / ($L | length)) * 10000 | round / 100), se_game_pp: (((($eg | map(. * .) | add) | sqrt) / ($L | length)) * 10000 | round / 100), se_date_pp: (((($ed | map(. * .) | add) | sqrt) / ($L | length)) * 10000 | round / 100)})
```

Walk-forward credit, `jq -s -c` on `ksets958.jsonl`:

```
map(. + {comp: (if .ny == .n then "YY" elif .ny == 0 then "NN" else "YN" end)}) | . as $all | [$all[] | select(.d >= "2026-12-12") | . as $x | ($all | map(select(.d < $x.d and .bd == $x.bd and .comp == $x.comp))) as $tr | select(($tr | length) >= 50) | (($tr | map(.all) | add) / ($tr | map(.prod) | add)) as $mult | ([1, ($x.prod * $mult)] | min) as $pc | $x + {pc: $pc, mult: $mult}] | group_by(.bd) | map(. as $L | ($L | group_by(.g) | map((map(((.all - .prod) * (.all - .prod)) - ((.all - .pc) * (.all - .pc))) | add))) as $dg | {bd: $L[0].bd, sets: ($L | length), games: ($dg | length), dates: ($L | map(.d) | unique | length), all: ($L | map(.all) | add), prod: ($L | map(.prod) | add), credit: ($L | map(.pc) | add), brier_prod: (($L | map((.all - .prod) * (.all - .prod)) | add) / ($L | length)), brier_credit: (($L | map((.all - .pc) * (.all - .pc)) | add) / ($L | length)), d_brier: (($dg | add) / ($L | length)), se: ((($dg | map(. * .) | add) | sqrt) / ($L | length)), mult_range: ($L | map(.mult) | [min, max])})
```

Team stacks (`out_p5_kalshi_team_stacks.json`), `jq -c -n` on `g781.jsonl`. The team is the first three letters of the player token when the matchup string starts or ends with them, else the first two:

```
[inputs | select(.prop and .w <= 5 and .m != null and .m >= 0.9) | (.l | split("-")) as $t | ($t[1][7:]) as $mu | (($t[2] // "") | gsub("[0-9]+";"")) as $pl | {s, d, g, m, y, side, mk, pl: $pl, tm: (if ($mu | startswith($pl[0:3])) or ($mu | endswith($pl[0:3])) then $pl[0:3] else $pl[0:2] end)}] | group_by(.g + "|" + .tm) | map((group_by(.pl) | map(max_by(.m))) | select(length >= 3) | {s: .[0].s, d: .[0].d, g: .[0].g, tm: .[0].tm, n: length, hits: (map(.y) | add), sm: (map(.m) | add), v: (map(.m * (1 - .m)) | add), all: (if (map(.y) | add) == length then 1 else 0 end), prod: (reduce .[] as $x (1; . * $x.m))}) | group_by(.s) | map(. as $L | ($L | group_by(.g) | map({e: (map(.all - .prod) | add), r: (map(.hits - .sm) | add)})) as $G | {s: $L[0].s, team_sets: ($L | length), games: ($G | length), dates: ($L | map(.d) | unique | length), mean_n: ((($L | map(.n) | add) / ($L | length)) * 100 | round / 100), leg_hit: ((($L | map(.hits) | add) / ($L | map(.n) | add)) * 10000 | round / 10000), leg_mid: ((($L | map(.sm) | add) / ($L | map(.n) | add)) * 10000 | round / 10000), all: ((($L | map(.all) | add) / ($L | length)) * 10000 | round / 10000), prod: ((($L | map(.prod) | add) / ($L | length)) * 10000 | round / 10000), gap_pp: ((($G | map(.e) | add) / ($L | length)) * 10000 | round / 100), se_pp: (((($G | map(.e * .e) | add) | sqrt) / ($L | length)) * 10000 | round / 100), vr_team: ((($L | map((.hits - .sm) * (.hits - .sm)) | add) / ($L | map(.v) | add)) * 1000 | round / 1000), vr_game: ((($G | map(.r * .r) | add) / ($L | map(.v) | add)) * 1000 | round / 1000)})
```

The NHL row of that output uses 3+ players per team. The NHL table in the report (§4.5) is from `out_p5b_nhl_team_wf.json`: the same selection with `.s == "nhl"`, 2+ players per team, a multiplier fitted on dates before 2026-12-15, and a `summ` helper that reports the same columns for all dates, Dec 3–14 and Dec 15–26.

## Stage P6: minutes shock

`out_p6_minutes_oracle.json`, `jq -s -c` on `lpe958.jsonl`:

```
map(select(.f == 1 and .pmm != null and .pmm > 0) | . + {mr: (.min / .pmm)} | . + {mbk: (if .mr < 0.6 then "1_lt60" elif .mr < 0.8 then "2_60_80" else "3_ge80" end)}) | group_by(.s + .r) | map(. as $L | ($L | map(select(.h == 0)) | length) as $miss | {s: $L[0].s, r: $L[0].r, n: ($L | length), misses: $miss, cells: ($L | group_by(.mbk) | map({mb: .[0].mbk, n: length, share: ((length / ($L | length)) * 1000 | round / 1000), hit: (((map(.h) | add) / length) * 10000 | round / 10000), p: (((map(.p) | add) / length) * 10000 | round / 10000), miss_share: (((map(select(.h == 0)) | length) / $miss) * 1000 | round / 1000)}))})
```

`out_p6b_sameplayer_by_minutes.json`, `jq -s -c` on `lpe958.jsonl`:

```
map(select(.r == "F1" and .pmm != null and .pmm > 0)) | group_by(.s + "|" + .g + "|" + .id) | map(select(length >= 2) | . as $L | ($L[0].min / $L[0].pmm) as $mr | [range(0; length) as $i | range(($i + 1); length) as $j | {s: $L[0].s, mb: (if $mr < 0.8 then "lt80" else "ge80" end), a: $L[$i].h, b: $L[$j].h}]) | add | (group_by(.s + .mb) + group_by(.s)) | map(. as $P | (($P | map(.a + .b) | add) / (2 * ($P | length))) as $m | {s: $P[0].s, mb: (if ($P | map(.mb) | unique | length) == 1 then $P[0].mb else "all" end), pairs: ($P | length), hit: ($m * 10000 | round / 10000), both: ((($P | map(.a * .b) | add) / ($P | length)) * 10000 | round / 10000), phi: ((((($P | map(.a * .b) | add) / ($P | length)) - ($m * $m)) / ($m * (1 - $m))) * 10000 | round / 10000)})
```

`phi` here is the plain correlation of the two outcomes inside the group (pooled hit rate as the mean), not the residual correlation of Stage P2.

## Stage P8: cross-game box tickets

`out_p8_cross_game_tickets.json`, `jq -s -c` on `lpe958.jsonl`:

```
map(select(.r == "F0" or .r == "C0")) | group_by(.s + "|" + .d + "|" + .r) | map(. as $D | ($D | group_by(.g) | map(sort_by(0 - .p) | unique_by(.id) | sort_by(0 - .p))) as $G | select(($G | length) >= 4) | range(0; 4) as $j | ($G | map(select(length > $j) | .[$j])) as $T | select(($T | length) >= 4) | {s: $D[0].s, d: $D[0].d, r: $D[0].r, j: $j, n: ($T | length), hits: ($T | map(.h) | add), sm: ($T | map(.p) | add), v: ($T | map(.p * (1 - .p)) | add), all: (if ($T | map(.h) | add) == ($T | length) then 1 else 0 end), prod: (reduce $T[] as $x (1; . * $x.p))}) | group_by(.s + .r) | map(. as $L | ($L | group_by(.d) | map({e: (map(.all - .prod) | add), r: (map(.hits - .sm) | add)})) as $Dg | {s: $L[0].s, r: $L[0].r, tickets: ($L | length), dates: ($Dg | length), mean_n: ((($L | map(.n) | add) / ($L | length)) * 100 | round / 100), leg_hit: ((($L | map(.hits) | add) / ($L | map(.n) | add)) * 10000 | round / 10000), leg_p: ((($L | map(.sm) | add) / ($L | map(.n) | add)) * 10000 | round / 10000), all: ((($L | map(.all) | add) / ($L | length)) * 10000 | round / 10000), prod: ((($L | map(.prod) | add) / ($L | length)) * 10000 | round / 10000), gap_pp: ((($Dg | map(.e) | add) / ($L | length)) * 10000 | round / 100), se_pp: (((($Dg | map(.e * .e) | add) | sqrt) / ($L | length)) * 10000 | round / 100), vr_ticket: ((($L | map((.hits - .sm) * (.hits - .sm)) | add) / ($L | map(.v) | add)) * 1000 | round / 1000), vr_date: ((($Dg | map(.r * .r) | add) / ($L | map(.v) | add)) * 1000 | round / 1000)})
```

`out_p8b_vr_se_rank.json` repeats the ticket build and adds a date-clustered SE on the variance ratio (`num_d = Σ (hits − sm)²`, `den_d = Σ v`, SE = √Σ(num_d − VR·den_d)² / Σden) and the hit rate against p by rank `j`.

## Stage P7: Dabble slips

`jq -R -s -c '<P7a>' /workspace/master-betting/data/iteration/dabble_2026-12-29/dabble_ledger.csv > R/CLA-958_scripts/dab958.jsonl`

Only CSV fields 0–19 are used; the comma-shifted rows (28 or 30 fields) shift after field 19.

```
def pb($ps): reduce $ps[] as $p ([1]; . as $f | [range(0; ($f|length) + 1) as $k | ((if $k < ($f|length) then ($f[$k] * (1 - $p)) else 0 end) + (if $k > 0 then ($f[$k - 1] * $p) else 0 end))]); def lg: ((. / (1 - .)) | log); def sg: (1 / (1 + ((0 - .) | exp))); def cl: [0.98, ([0.02, .] | max)] | min; def mix($L; $s; $sided): ([[(0 - 1.7320508), 0.16666667], [0, 0.66666667], [1.7320508, 0.16666667]] | map(. as $u | (pb([$L[] | (((.q | lg) + ($s * $u[0] * (if $sided and .side == "less" then (0 - 1) else 1 end))) | sg)]) | map(. * $u[1]))) | reduce .[] as $v (null; if . == null then $v else [range(0; ($v|length)) as $i | (.[$i] + $v[$i])] end)); (split("\n") | .[1:] | map(select(length > 0) | split(",") | {slip: .[0], sd: .[1], key: (.[6] + "|" + .[11] + "|" + .[12] + "|" + .[13] + "|" + .[14]), ed: .[11], side: .[14], res: .[17], mp: (.[19] | if . == "" then null else tonumber end)})) as $rows | ($rows | group_by(.slip) | map(select(length == 16 and ((map(.ed) | max) <= "2026-12-26") and ((map(select(.mp == null)) | length) == 0)) | map(select(.res == "win" or .res == "loss")) | select(length >= 14)) | sort_by(.[0].sd)) as $S | $S[] | . as $L | $L[0].sd as $sd | ([$S[] | select(.[0].sd < $sd) | .[]] | unique_by(.key)) as $tr | (if ($tr | length) >= 150 then (($tr | map(.mp) | add) / ($tr | length)) as $mx | (($tr | map(if .res == "win" then 1 else 0 end) | add) / ($tr | length)) as $my | (($tr | map((.mp - $mx) * ((if .res == "win" then 1 else 0 end) - $my)) | add) / ($tr | map((.mp - $mx) * (.mp - $mx)) | add)) as $b | {a: ($my - ($b * $mx)), b: $b} else {a: 0, b: 1} end) as $cal | ($L | map(. + {y: (if .res == "win" then 1 else 0 end), q: (($cal.a + ($cal.b * .mp)) | cl), q0: (.mp | cl)})) as $LL | ($LL | map(.y) | add) as $K | {sd: $sd, slip: $L[0].slip, n: ($LL | length), K: $K, nless: ($LL | map(select(.side == "less")) | length), ntr: ($tr | length), cal: $cal, sp0: ($LL | map(.q0) | add), sp: ($LL | map(.q) | add), v: ($LL | map(.q * (1 - .q)) | add), l0: (pb($LL | map(.q0)) | .[$K] | log), c: ([0, 0.3, 0.6, 0.9] | map(. as $s | (mix($LL; $s; false) | .[$K] | log))), sdl: ([0, 0.3, 0.6, 0.9] | map(. as $s | (mix($LL; $s; true) | .[$K] | log)))}
```

Per slip: `l0` log score of the realized hit count for independent legs at raw `model_p`; `c[i]` for the common factor at s = 0, 0.3, 0.6, 0.9 on recalibrated legs (`c[0]` is recalibrated independent); `sdl[i]` for the side-loaded factor.

`jq -s -c '<P7b>' R/CLA-958_scripts/dab958.jsonl > R/CLA-958_scripts/out_p7_dabble.json` (walk-forward choice of s from slips on earlier dates, 15 earlier slips required; date-clustered SEs):

```
. as $S | [$S[] | . as $x | [$S[] | select(.sd < $x.sd)] as $pr | (if ($pr | length) >= 15 then ([range(0; 4)] | max_by(. as $i | ($pr | map(.c[$i]) | add))) else 0 end) as $ic | (if ($pr | length) >= 15 then ([range(0; 4)] | max_by(. as $i | ($pr | map(.sdl[$i]) | add))) else 0 end) as $is | $x + {ic: $ic, is: $is, l1: $x.c[0], l2: $x.c[$ic], l3: $x.sdl[$is], npr: ($pr | length)}] | {all_slips: length, all_dates: (map(.sd) | unique | length), all_vr_raw: ((map((.K - .sp0) * (.K - .sp0)) | add) / (map(.v) | add)), all_vr_cal: ((map((.K - .sp) * (.K - .sp)) | add) / (map(.v) | add)), test: (map(select(.npr >= 15)) | . as $T | ($T | group_by(.sd)) as $D | {slips: ($T | length), dates: ($D | length), first: ($T | map(.sd) | min), legs: ($T | map(.n) | add), hit: (($T | map(.K) | add) / ($T | map(.n) | add)), p_raw: (($T | map(.sp0) | add) / ($T | map(.n) | add)), p_cal: (($T | map(.sp) | add) / ($T | map(.n) | add)), vr_cal: (($T | map((.K - .sp) * (.K - .sp)) | add) / ($T | map(.v) | add)), l0: (($T | map(.l0) | add) / ($T | length)), l1: (($T | map(.l1) | add) / ($T | length)), l2: (($T | map(.l2) | add) / ($T | length)), l3: (($T | map(.l3) | add) / ($T | length)), d10: (($D | map(map(.l1 - .l0) | add) | add) / ($T | length)), se10: ((($D | map(map(.l1 - .l0) | add) | map(. * .) | add) | sqrt) / ($T | length)), d21: (($D | map(map(.l2 - .l1) | add) | add) / ($T | length)), se21: ((($D | map(map(.l2 - .l1) | add) | map(. * .) | add) | sqrt) / ($T | length)), d31: (($D | map(map(.l3 - .l1) | add) | add) / ($T | length)), se31: ((($D | map(map(.l3 - .l1) | add) | map(. * .) | add) | sqrt) / ($T | length)), ic: ($T | group_by(.ic) | map([.[0].ic, length])), is: ($T | group_by(.is) | map([.[0].is, length])), fixed_c: ([range(0; 4)] | map(. as $i | (($T | map(.c[$i]) | add) / ($T | length)))), fixed_s: ([range(0; 4)] | map(. as $i | (($T | map(.sdl[$i]) | add) / ($T | length)))), K16: ($T | map(select(.K == .n)) | length), Kdist: ($T | group_by(.n - .K) | map([(.[0].n - .[0].K), length]))})}
```

## Golden values

| Check | Value |
|---|---|
| `legs958.jsonl` rows / games | 81,608 / 1,228 |
| `lp958.jsonl` rows (A / B) | 69,743 / 9,853 |
| Same player FF ρ, 94% rung, A / B | 0.1292 ± 0.0177 / 0.0470 ± 0.0374 |
| Teammate FF ρ, 94% rung, A / B | 0.0038 ± 0.0050 / −0.0002 ± 0.0121 |
| `PF1` season B sets, all-hit, product | 915, 0.8514, 0.8432 |
| Kalshi band A sets, all-hit, product | 1,152, 952, 944.58 |
| Kalshi walk-forward band A Brier change | −0.000558 ± 0.000312 |
| Floors, lost by 15+, A / B gap | −2.96 ± 0.59 / −5.07 ± 1.80 pp |
| Dabble test slips, dates, legs | 52, 19, 828 |
| Dabble l0, l1, l2, l3 | −2.4129, −2.3143, −2.2933, −2.3086 |

## Runner notes

- jq needs spaces around `-` between a parenthesis and a variable (`($i + 1)`); `(0 - x)` replaces unary minus.
- `unique_by(.id)` after `sort_by(0 - .p)` keeps each player's highest-p leg because the grouping sort is stable.
- The Dabble ledger's `model_p` is empty on 402 pre-seal rows; slips with any empty value are dropped.
- The clock ran at about a third of the pace it felt: all analysis took 13 minutes.
