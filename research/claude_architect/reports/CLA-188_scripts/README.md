# CLA-188 scripts — devig methods, side bias, Kalman recalibration and count tails for 90%+ legs

Everything in the CLA-188 report was computed with the single-line `jq` programs below, pasted inline (the runner refused `python3`, DuckDB and `jq -f`). No database was opened and no parquet was read. `R` stands for `/workspace/master-betting/research/claude_architect/reports` and `S` for `R/CLA-188_scripts`; write the paths out in full when pasting, because the runner also refuses shell variables. Programs contain no apostrophes, so each can be wrapped in single quotes.

`cla188_devig_tail_shadow.py` is a prototype of report section 11. **It has not been executed.** First test: `python3 cla188_devig_tail_shadow.py selftest` must print `selftest ok`.

## Files

| File | Rows | Columns |
|---|---|---|
| `dv_rows.jsonl` | 22,573 | Kalshi legs asked 0.80+ with a bid (Dec 3–26 2026). `l` leg, `se` series, `sd` side, `sp` sport, `d` slate date, `g` game, `a` own ask, `b` own bid, `c` production `cal_p`, `y` hit, `w` width in cents, `m` mid (additive), `pr` proportional, `pw` power, `sh` Shin |
| `ml_ncaab.jsonl` | NCAAB 2026-27 | `qf`, `qd` raw implied closing moneyline of favourite and underdog (DraftKings), `y` favourite won, `d` date |
| `ml_ncaaf.jsonl` | NCAAF 2026 | same |
| `ml_nfl.jsonl` | 5,509 (2006-10-01 to 2026-12-26) | same, from `data/raw/nfl_games.csv`; ties dropped |
| `nfl_pm.jsonl` | NFL | `pc` proportional home win probability, `hm` home margin |
| `mlb_tail.jsonl` | 86,649 | MLB walk-forward tail legs 2022–2025. `t` `NOC` (NO Over `floor(tc)+j+0.5`) or `YFL` (YES Over `floor(tc)-j-0.5`), `j`, `y`, `pp` Poisson, `pn` NB2, `pe` pooled empirical residual, `d`, `s` test season, `al` dispersion, `bias` mean bias; parameters from seasons before `s` |

## Shared definitions (prepend to every scoring program)

```
def r4: (. * 10000 | round) / 10000; def r5: (. * 100000 | round) / 100000; def gap(f): length as $n | (map(.y - f) | add / $n) as $r | [($r * 100 | r4), (((group_by(.d) | map(map(.y - f - $r) | add) | map(. * .) | add | sqrt) / $n) * 100 | r4)]; def br(f): (map((.y - f) * (.y - f)) | add / length); def dbr(f; g): length as $n | (map(((.y - f) * (.y - f)) - ((.y - g) * (.y - g))) | add / $n) as $r | [($r | r5), (((group_by(.d) | map(map(((.y - f) * (.y - f)) - ((.y - g) * (.y - g)) - $r) | add) | map(. * .) | add | sqrt) / $n) | r5)];
```

`gap(f)` returns `[hit minus mean f in pp, date-clustered SE in pp]`. `dbr(f; g)` returns the paired Brier difference `f − g` and its date-clustered SE.

```
def pw($a; $q): if ($a + $q) <= 1.0000001 then $a else (reduce range(0; 40) as $i ([1, 6]; ((.[0] + .[1]) / 2) as $k | if (pow($a; $k) + pow($q; $k)) > 1 then [$k, .[1]] else [.[0], $k] end) | ((.[0] + .[1]) / 2) as $k | pow($a; $k)) end;
def shin($a; $q): ($a + $q) as $S | if $S <= 1.0000001 then $a else ($a - $q) as $m | ((($S - 1) * ($m * $m - $S)) / ($S * ($m * $m - 1))) as $z | (((($z * $z) + 4 * (1 - $z) * $a * $a / $S) | sqrt) - $z) / (2 * (1 - $z)) end;
def phi: . as $x | (if $x < 0 then (0 - $x) else $x end) as $a | (1 / (1 + 0.2316419 * $a)) as $t | (1 - (((0 - $a * $a / 2) | exp) / 2.5066282746) * $t * (0.319381530 + $t * ((0 - 0.356563782) + $t * (1.781477937 + $t * ((0 - 1.821255978) + $t * 1.330274429))))) as $c | if $x < 0 then (1 - $c) else $c end;
def phinv($p): reduce range(0; 40) as $i ([(0 - 5), 5]; ((.[0] + .[1]) / 2) as $m | if ($m | phi) < $p then [$m, .[1]] else [.[0], $m] end) | ((.[0] + .[1]) / 2);
```

## P1. Build `dv_rows.jsonl` (report 4.1)

```
cat R/CLA-174_scripts/panel_ft.jsonl R/CLA-174_scripts/panel_dec26.jsonl | jq -c '<pw> <shin> select(.a != null and .b != null and .b > 0 and .a >= 0.8 and .a < 1 and .y != null) | (1 - .b) as $q | {l, se, sd, sp, d, g, a, b, c, y, w: (((.a - .b) * 100) | round), m: ((.a + .b) / 2), pr: (.a / (.a + $q)), pw: pw(.a; $q), sh: shin(.a; $q)}' > S/dv_rows.jsonl
```

## P2. Kalshi 90c+ legs by class, band and width (report 4.2, 5)

```
jq -s -r '<defs> def row: [length, (map(.d) | unique | length), (map(.y) | add / length | r4), (map(.a) | add / length | r4)] + gap(.a) + gap(.pw) + gap(.m) + gap(.pr) + [(br(.a) | r5), (br(.pw) | r5), (br(.m) | r5), (br(.pr) | r5)] + dbr(.a; .m) + dbr(.pw; .m) + dbr(.pr; .m); map(select(.a >= 0.9) | . + {cls: (if .sp == "nba" then "nba_prop_" + .sd elif .sp == "nhl" then "nhl_pts_" + .sd else ("ncaab_" + .se[8:] + "_" + .sd) end), band: (if .a >= 0.99 then "99" elif .a >= 0.95 then "95-98" else "90-94" end), wb: (if .w <= 1 then "w1" elif .w == 2 then "w2" elif .w <= 5 then "w3-5" elif .w <= 7 then "w6-7" else "w8+" end)}) as $A | ($A | map(select(.w <= 5))) as $T | (["ALL_tight"] + ($T | row) | @tsv), ($T | group_by(.cls)[] | ([.[0].cls] + row | @tsv)), ($T | group_by(.sp + "_" + .sd + "_" + .band)[] | ([(.[0].sp + "_" + .[0].sd + "_" + .[0].band)] + row | @tsv)), ($A | group_by(.wb)[] | ([.[0].wb] + row | @tsv))' S/dv_rows.jsonl
```

Columns: label, n, dates, hit, mean ask, then gap and SE for ask, power, mid, proportional, then four Briers, then paired Brier vs mid (ask, power, proportional), each with SE.

## P3. Kalshi walk-forward fitted spread share and method selector (report 4.4)

```
jq -s -r '<defs> def clp: if . > 0.995 then 0.995 elif . < 0.5 then 0.5 else . end; map(select(.a >= 0.9 and .w <= 5) | . + {k: (.sp + "_" + .sd), wd: (.a - .b)}) | group_by(.k)[] | .[0].k as $k | (group_by(.d)) as $D | [foreach $D[] as $grp ({sw2: 0, swe: 0, cb: [0, 0, 0, 0], i: 0, out: []}; (if .sw2 > 0 then (.swe / .sw2) else 0.5 end) as $lam | (.cb | index(min)) as $bi | .out = [$grp[] | . + {pl: ((.a - $lam * .wd) | clp), ps: ([.a, .pw, .m, .pr][$bi]), lam: $lam, bi: $bi}] | .sw2 += ($grp | map(.wd * .wd) | add) | .swe += ($grp | map(.wd * (.a - .y)) | add) | .cb = [(.cb[0] + ($grp | map((.y - .a) * (.y - .a)) | add)), (.cb[1] + ($grp | map((.y - .pw) * (.y - .pw)) | add)), (.cb[2] + ($grp | map((.y - .m) * (.y - .m)) | add)), (.cb[3] + ($grp | map((.y - .pr) * (.y - .pr)) | add))] | .i += 1; if .i > 5 then .out[] else empty end)] | select(length > 50) | ([$k, length, (map(.d) | unique | length), (map(.y) | add / length | r4)] + gap(.m) + gap(.pl) + gap(.ps) + [(br(.m) | r5), (br(.pl) | r5), (br(.ps) | r5)] + dbr(.pl; .m) + dbr(.ps; .m) + [(.[-1].lam | r4), (map(.lam) | min | r4), (map(.lam) | max | r4), (group_by(.d) | map(.[0].bi) | group_by(.) | map([.[0], length]) | tostring)] | @tsv)' S/dv_rows.jsonl
```

Selector index: 0 ask, 1 power, 2 mid, 3 proportional.

## P4. Kalman intercept recalibration of `cal_p` (report 6)

```
cat R/CLA-174_scripts/panel_ft.jsonl R/CLA-174_scripts/panel_dec26.jsonl | jq -s -r '<defs> def lg: (. / (1 - .)) | log; def sg: 1 / (1 + ((0 - .) | exp)); def cl: if . > 0.999 then 0.999 elif . < 0.001 then 0.001 else . end; map(select(.c != null and .c >= 0.9 and .y != null and .b != null and .b > 0 and .a != null and (.a - .b) <= 0.051) | . + {m: ((.a + .b) / 2)} | . + {mn: (if .c < .m then .c else .m end)}) | group_by(.sp)[] | .[0].sp as $sp | (group_by(.d)) as $D | (0, 0.002, 0.01, 0.05, 0.25) as $Q | [foreach $D[] as $grp ({x: 0, P: 1, i: 0, out: []}; .x as $x | .out = [$grp[] | . + {pk: (((.c | cl | lg) + $x) | sg), xs: $x}] | (.out | map(.y - .pk) | add) as $gs | (.out | map(.pk * (1 - .pk)) | add) as $h | (.P + $Q) as $Pp | (3 / $h) as $R | ($Pp / ($Pp + $R)) as $K | .x = ($x + $K * ($gs / $h)) | .P = ((1 - $K) * $Pp) | .i += 1; if .i > 3 then .out[] else empty end)] | ([$sp, $Q, length, (map(.d) | unique | length), (map(.y) | add / length | r4), (map(.c) | add / length | r4)] + gap(.c) + gap(.pk) + gap(.m) + gap(.mn) + [(br(.c) | r5), (br(.pk) | r5), (br(.m) | r5), (br(.mn) | r5)] + dbr(.pk; .c) + dbr(.pk; .m) + [(map(.xs) | min | r4), (map(.xs) | max | r4), (.[-1].xs | r4)] | @tsv)'
```

## P5. Build the moneyline tables (report 4.3)

```
jq -c 'select(.lined == true and .qh != null and .qa != null and .sh != null and .sa != null and .sh != .sa) | (if .qh >= .qa then {qf: .qh, qd: .qa, y: (if .sh > .sa then 1 else 0 end)} else {qf: .qa, qd: .qh, y: (if .sa > .sh then 1 else 0 end)} end) + {sp: "ncaab", d: .day}' R/CLA-044_scripts/analysis_2027.jsonl > S/ml_ncaab.jsonl
jq -c 'def imp: if . < 0 then (0 - .) / ((0 - .) + 100) else 100 / (. + 100) end; select(.hs != null and .mh != null and .ma != null) | .["as"] as $av | select($av != null and .hs != $av) | (.mh | imp) as $h | (.ma | imp) as $a | (if $h >= $a then {qf: $h, qd: $a, y: (if .hs > $av then 1 else 0 end)} else {qf: $a, qd: $h, y: (if $av > .hs then 1 else 0 end)} end) + {sp: "ncaaf", d: .d}' R/CLA-062_scripts/gx.jsonl > S/ml_ncaaf.jsonl
jq -R -c 'def imp: if . < 0 then (0 - .) / ((0 - .) + 100) else 100 / (. + 100) end; split(",") | select(.[0] != "game_id") | {d: .[4], av: ((.[8] | tonumber?) // null), hs: ((.[10] | tonumber?) // null), ma: ((.[24] | tonumber?) // null), mh: ((.[25] | tonumber?) // null)} | select(.av != null and .hs != null and .ma != null and .mh != null and .av != .hs) | (.mh | imp) as $h | (.ma | imp) as $a | (if $h >= $a then {qf: $h, qd: $a, y: (if .hs > .av then 1 else 0 end)} else {qf: $a, qd: $h, y: (if .av > .hs then 1 else 0 end)} end) + {sp: "nfl", d: .d}' /workspace/master-betting/data/raw/nfl_games.csv > S/ml_nfl.jsonl
```

Run each as its own call; three `jq` commands chained after a `cd` were refused.

## P6. Sportsbook favourites by band (report 4.3)

```
cat S/ml_ncaab.jsonl S/ml_ncaaf.jsonl S/ml_nfl.jsonl | jq -s -r '<defs> <pw> map(select(.qf >= 0.85 and .qf < 1 and .qd > 0) | . + {ad: (.qf - (.qf + .qd - 1) / 2), pr: (.qf / (.qf + .qd)), pw: pw(.qf; .qd), v: (.qf + .qd - 1)}) | group_by(.sp)[] | .[0].sp as $sp | . as $A | ([0.85, 0.9], [0.9, 0.95], [0.95, 1], [0.9, 1]) as $b | ($A | map(select(.qf >= $b[0] and .qf < $b[1]))) as $G | select(($G | length) > 0) | $G | ([$sp, ($b | tostring), length, (map(.d) | unique | length), (map(.y) | add / length | r4), (map(.qf) | add / length | r4), (map(.v) | add / length | r4)] + gap(.qf) + gap(.pw) + gap(.ad) + gap(.pr) + [(br(.qf) | r5), (br(.pw) | r5), (br(.ad) | r5), (br(.pr) | r5)] + dbr(.qf; .ad) + dbr(.pw; .ad) + dbr(.pr; .ad) | @tsv)'
```

## P7. Sportsbook walk-forward fitted overround share and selector (report 4.4)

Same input and row mapping as P6, then per sport: `foreach` over date groups with state `{sw2, swe, cb}`; `lam = swe/sw2` from earlier dates with `swe += Σ v(qf − y)`, `sw2 += Σ v²`; `pl = qf − lam·v`; selector over `[qf, pw, ad, pr]`; the first quarter of dates only trains; score legs with `qf >= 0.9`. The body is P3 with `.a → .qf`, `.wd → .v`, `.m → .ad`, no clip, and `if .i > $skip` where `$skip = (dates/4 | floor)`.

## P8. MLB walk-forward tail legs (report 7.1)

Build:

```
jq -s -c 'def cl($S; $x): ($S | bsearch($x + 0.000001)) as $i | if $i < 0 then (0 - 1 - $i) else ($i + 1) end; (map(select(.tc != null and .ft != null) | . + {s: (.d[0:4] | tonumber)})) as $A | (2022, 2023, 2024, 2025, 2026) as $S | ($A | map(select(.s < $S))) as $T | ($T | length) as $nt | ($T | map(.ft - .tc) | add / $nt) as $bias | (($T | map(((.ft - .tc - $bias) * (.ft - .tc - $bias)) - (.tc + $bias)) | add) / ($T | map((.tc + $bias) * (.tc + $bias)) | add)) as $al | (1 / $al) as $r | ($T | map(.ft - .tc) | sort) as $R | $A[] | select(.s == $S) | . as $g | (.tc + $bias) as $mu | ((.tc | floor) + 8) as $km | (reduce range(0; $km + 1) as $x ({cp: [], cn: [], sp: 0, sn: 0}; (((0 - $mu) + $x * ($mu | log) - (($x + 1) | lgamma)) | exp) as $pp | ((((($x + $r) | lgamma) - ($r | lgamma) - (($x + 1) | lgamma)) + $r * (($r / ($r + $mu)) | log) + $x * (($mu / ($r + $mu)) | log)) | exp) as $pn | .sp += $pp | .sn += $pn | .cp += [.sp] | .cn += [.sn])) as $C | ( ((2, 3, 4, 5, 6, 7) as $j | ((.tc | floor) + $j) as $K | {t: "NOC", j: $j, y: (if $g.ft <= $K then 1 else 0 end), pp: $C.cp[$K], pn: $C.cn[$K], pe: (cl($R; $K - $g.tc) / $nt)}), ((2, 3, 4, 5) as $j | ((.tc | floor) - $j) as $K | select($K >= 1) | {t: "YFL", j: $j, y: (if $g.ft >= $K then 1 else 0 end), pp: (1 - $C.cp[$K - 1]), pn: (1 - $C.cn[$K - 1]), pe: (1 - (cl($R; $K - 1 - $g.tc) / $nt))}) ) | . + {d: $g.d, s: $S, al: $al, bias: $bias}' R/CLA-113_scripts/games_mlb.jsonl > S/mlb_tail.jsonl
```

Score (per tail: each model on its own 0.90+ legs, the common set with `pe >= 0.85`, by season, by band):

```
jq -s -r '<defs> def row(f): [length, (map(.d) | unique | length), (map(.y) | add / length | r4), (map(f) | add / length | r4)] + gap(f) + [(br(f) | r5)]; group_by(.t)[] | .[0].t as $t | (([$t, "pois90"] + (map(select(.pp >= 0.9)) | row(.pp))) | @tsv), (([$t, "nb2_90"] + (map(select(.pn >= 0.9)) | row(.pn))) | @tsv), (([$t, "emp90"] + (map(select(.pe >= 0.9)) | row(.pe))) | @tsv), ((map(select(.pe >= 0.85))) as $C | ([$t, "common_pe85", ($C | length), ($C | map(.y) | add / length | r4)] + ($C | gap(.pp)) + ($C | gap(.pn)) + ($C | gap(.pe)) + [($C | br(.pp) | r5), ($C | br(.pn) | r5), ($C | br(.pe) | r5)] + ($C | dbr(.pp; .pe)) + ($C | dbr(.pn; .pe)) | @tsv)), (group_by(.s)[] | ([$t, ("s" + (.[0].s | tostring) + "_nb2_90")] + (map(select(.pn >= 0.9)) | row(.pn)) | @tsv)), (map(select(.pn >= 0.9) | . + {bd: (if .pn >= 0.98 then "98+" elif .pn >= 0.95 then "95-98" else "90-95" end)}) | group_by(.bd)[] | ([$t, ("nb2_band_" + .[0].bd)] + row(.pn) | @tsv))' S/mlb_tail.jsonl
```

The source file has no 2026 MLB season, so the `2026` pass emits nothing.

## P9. NHL league-level tails by season (report 7.2)

```
cat R/CLA-084_scripts/g_hist.jsonl R/CLA-084_scripts/g_2026.jsonl | jq -s -r 'def r4: (. * 10000 | round) / 10000; (map(select(.hg != null and .ag != null) | {s, d, t: (.fin // .tot)})) as $A | (2024, 2025, 2026) as $S | ($A | map(select(.s < $S))) as $T | ($T | length) as $nt | ($T | map(.t) | add / $nt) as $mu | ($T | map((.t - $mu) * (.t - $mu)) | add / $nt) as $var | ($A | map(select(.s == $S))) as $E | (reduce range(0; 12) as $x ({cp: [], s: 0}; .s += (((0 - $mu) + $x * ($mu | log) - (($x + 1) | lgamma)) | exp) | .cp += [.s]) | .cp) as $CP | ((7, 8, 9, 10) as $K | [$S, ("NO_over_" + ($K | tostring) + ".5"), ($E | length), $nt, ($mu | r4), ($var | r4), ($E | map(if .t <= $K then 1 else 0 end) | add / length | r4), ($CP[$K] | r4), ($T | map(if .t <= $K then 1 else 0 end) | add / $nt | r4)] | @tsv), ((3, 4) as $K | [$S, ("YES_over_" + (($K - 1) | tostring) + ".5"), ($E | length), $nt, ($mu | r4), ($var | r4), ($E | map(if .t >= $K then 1 else 0 end) | add / length | r4), ((1 - $CP[$K - 1]) | r4), ($T | map(if .t >= $K then 1 else 0 end) | add / $nt | r4)] | @tsv)'
```

Columns: season start year, rung, test games, training games, training mean, training variance, realized, Poisson, prior-season empirical.

## P10. Live `normal_tail_under` on six sports (report 8.1)

```
jq -s -r '<defs> <phi> {"nba": 18, "ncaab": 16, "nfl": 13.5, "ncaaf": 16, "nhl": 2.2, "mlb": 4.3} as $SD | map(select(.tc != null and .ft != null)) | group_by(.sp)[] | .[0].sp as $sp | $SD[$sp] as $sd | [.[] | . as $g | (1.2816, 1.6449, 2.0537) as $z | ((($g.tc + $z * $sd) | floor) + 0.5) as $hi | ((($g.tc - $z * $sd) | ceil) - 0.5) as $lo | ({t: "NOC", z: $z, p: ((($hi - $g.tc) / $sd) | phi), y: (if $g.ft < $hi then 1 else 0 end), d: $g.d}, {t: "YFL", z: $z, p: (1 - ((($lo - $g.tc) / $sd) | phi)), y: (if $g.ft > $lo then 1 else 0 end), d: $g.d})] | ((group_by(.t + "_" + (.z | tostring))[] | ([$sp, .[0].t, .[0].z, length, (map(.d) | unique | length), (map(.y) | add / length | r4), (map(.p) | add / length | r4)] + gap(.p) + [(br(.p) | r5)] | @tsv)), (group_by(.t)[] | ([$sp, .[0].t, "all", length, (map(.d) | unique | length), (map(.y) | add / length | r4), (map(.p) | add / length | r4)] + gap(.p) + [(br(.p) | r5)] | @tsv)))' R/CLA-113_scripts/games_nba.jsonl R/CLA-113_scripts/games_ncaab.jsonl R/CLA-113_scripts/games_ncaaf.jsonl R/CLA-113_scripts/games_nfl.jsonl R/CLA-113_scripts/games_nhl.jsonl R/CLA-113_scripts/games_mlb.jsonl
```

## P11. Live `normal_margin_cover` on three sports (report 8.2)

Build `nfl_pm.jsonl` from `nfl_games.csv` (`pc` = proportional home probability from columns 26 and 25, `hm` = column 11 minus column 9), then over `games_ncaab.jsonl`, `games_ncaaf.jsonl` and `nfl_pm.jsonl`: favourite probability `p = max(pc, 1 − pc)`, favourite margin `fm`, `mu = SD·phinv(p)` with SD 11 / 15.5 / 13.5; legs at `z` = 1.2816, 1.6449, 2.0537: NO on `fm > floor(mu + z·SD) + 0.5` with probability `phi((hi − mu)/SD)`, YES on `fm > ceil(mu − z·SD) − 0.5` with probability `1 − phi((lo − mu)/SD)`. Games with `pc` outside (0.02, 0.98) are dropped.

## P12. NCAAB margin ceiling by devig (report 8.2)

Same legs as P11 on `R/CLA-044_scripts/analysis_2027.jsonl`, with `p_win` taken in turn from `ph_prop`, `ph_add`, `ph_pow`, split at favourite probability 0.80.

## P13. Quote lead time (report 9)

```
jq -s -r '<r4> <gap> map(select(.a != null and .b != null and .b > 0 and .a >= 0.9 and (.a - .b) <= 0.051 and .lead != null and .y != null) | . + {m: ((.a + .b) / 2), lb: (if .lead <= 30 then "1_le30m" elif .lead <= 120 then "2_30-120m" elif .lead <= 360 then "3_2-6h" else "4_6h+" end)}) | (group_by(.lb)[] | ([.[0].lb, length, (map(.d) | unique | length), (map(.y) | add / length | r4), (map(.m) | add / length | r4)] + gap(.m) + gap(.a) | @tsv))' R/CLA-174_scripts/panel_ft.jsonl
```

## Golden values

| Check | Value |
|---|---|
| C1. `jq -s -c "{n: length, maxdiff: (map((.sh - .m) | if . < 0 then (0 - .) else . end) | max)}" S/dv_rows.jsonl` | `{"n":22573,"maxdiff":1.1102230246251565e-15}` (Shin equals the mid) |
| C2. P2 first row | `ALL_tight 11428 22 0.9339 0.9423 -0.8337 0.2108 -0.3505 0.205 0.2751 0.1966 1.2055 0.1911 0.06104 0.06097 0.06097 0.06115 …` |
| C3. P8 score, first NB2 rows | `NOC nb2_90 11294 685 0.9201 0.9207 -0.0601 0.3107 0.07336` and `YFL nb2_90 15575 685 0.9428 0.9457 -0.29 0.236 0.05328` |
| Devig on ask 0.82, bid 0.80 | proportional 0.803922, power 0.813151, Shin 0.81 |
| Devig on ask 0.99, bid 0.93 | proportional 0.933962, power 0.984399, Shin 0.96 |
| P6 NCAAB `[0.9,1]` | `646 52 0.9644 0.9648 0.0313`, gaps −0.0419, 0.5303, 1.5224, 2.8641 |
| P8 build, parameters | 2022: α 0.1300, bias 0.437; 2023: 0.1308, 0.402; 2024: 0.1293, 0.431; 2025: 0.1266, 0.441 |
| P9 NO Over 9.5 realized | 0.9261, 0.9291, 0.9233 (Poisson 0.8997, 0.9051, 0.9026) |
| P10 MLB pooled | `NOC all 31359 834 0.9175 0.9431 -2.552 0.2395`; `YFL all 31359 834 0.9748 0.9432 3.1631 0.105` |
| P11 NCAAB pooled | `NO_fav_by_more all 6072 53 0.9119 0.9433 -3.1383 0.5273` |
| P12 NCAAB heavy favourites | proportional −6.4597, additive −4.4858, power −2.5606 |

## Traps met

- In `jq`, `.as` works as a field read but `{as: …}` does not; bind `.["as"] as $av`.
- A cell where every leg hits has a near-zero date-clustered SE (NCAAB YES at 99c: 173 of 173). Quote the binomial SE there.
- Brier values across models in P8 are on different leg sets (each model's own 0.90+ legs); only the `common_pe85` row is a paired comparison.
- `panel_dec26.jsonl` has no `lead` field, so P13 covers Dec 3–25 only.
- The MLB mean in P10 is CLA-113's effective closing total, not a raw line.
