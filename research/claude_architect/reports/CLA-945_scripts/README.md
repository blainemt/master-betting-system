# CLA-945 scripts: walk-forward validation of the all-sport booster engine (pass 4)

Claude Architect worker 8, 2026-12-30, 06:27–06:55 AM PT. Research and shadow prototype only.

- Every number came from inline single-line `jq` programs (below). `cla945_engine_wf_shadow.py` is **unexecuted** (`python3 -c` needs approval in this runner).
- No SQLite database, `-wal`/`-shm`, parquet or protected app was opened. No network call, order or RFQ. No production file edited, no daemon touched, no git command.
- **Holdout:** every input was already cut at game date Dec 26 by its own brief (`g781`, `u938`, `P4_placed` by ticker token; `bl788` by Pacific date). No Dec 27+ outcome was read.

Paths (type them in full when pasting): `R` = `research/claude_architect/reports`, `G` = `R/CLA-781_scripts/g781.jsonl`, `U` = `R/CLA-938_scripts/u938.jsonl`, `P` = `R/CLA-792_scripts/P4_placed.jsonl`, `B` = `R/CLA-788_scripts/bl788.jsonl`, `S` = `R/CLA-945_scripts`.

## Files

| File | Rows | What |
|---|---:|---|
| `wf945_sides.jsonl` | 11,280 | Tracker sides (ask 0.90–0.99, width ≤ 5c, mid known) with as-of cell history: `vet` (frozen CLA-179 gate on sport × class), `vet2` (sport × market × side), `qa3` (ask + shrunk shift), `qm3`, `qm32` (mid + shrunk shift on class and fine cells) |
| `u945.jsonl` | 3,332 | `u938` units + `vet` (frozen gate at unit level), `vetm` (bias against mid ≥ −0.5 pts), `hn`, `hba`, `hbm` |
| `tk945.jsonl` | 6,357 | Synthetic tickets: universe `U` (CORE = NBA + NHL, ALL), policy `P` (B0, E1–E4), size `K`, date, misses, product of mids `pm`, product of asks `pa`, expected misses `em`, games |
| `multiple_testing_ledger.jsonl` | 12 | 11 families, 218 cells, plus a total row |
| `cla945_engine_wf_shadow.py` | | Shadow layer `cla945.booster_engine_wf.v1` (unexecuted) |

Shared helper used by several programs (two-group contrast with slate-clustered z; `f` and `grp` are filters):

```
def D($R; f; grp): ($R|map(select(grp))) as $A | ($R|map(select(grp|not))) as $B | ($A|length) as $na | ($B|length) as $nb | if ($na == 0 or $nb == 0) then {na: $na, nb: $nb} else (($A|map(f)|add)/$na) as $ma | (($B|map(f)|add)/$nb) as $mb | ($R|group_by(.d)|map(((map(select(grp)|f)|add) // 0) as $sa | (map(select(grp))|length) as $ca | ((map(select(grp|not)|f)|add) // 0) as $sb | (map(select(grp|not))|length) as $cb | ((($sa - $ma*$ca)/$na) - (($sb - $mb*$cb)/$nb)) | . * .)|add) as $v | ($R|map(.d)|unique|length) as $G | {na: $na, nb: $nb, hitA: (($A|map(.y)|add)/$na|r1), hitB: (($B|map(.y)|add)/$nb|r1), midA: (($A|map(.m)|add)/$na|r1), midB: (($B|map(.m)|add)/$nb|r1), askA: (($A|map(.a)|add)/$na|r1), askB: (($B|map(.a)|add)/$nb|r1), diff_pp: (($ma - $mb)|r1), z: ((($ma - $mb)/((($G/($G-1))*$v)|sqrt))|r2)} end;
def r1: . * 1000 | round / 10; def r2: . * 100 | round / 100;
```

## Programs

### A1 walk-forward gate on sides → `S/wf945_sides.jsonl`
```
jq -s -c 'map(select(.m != null and .a1 >= 0.90 and 0.99 >= .a1 and 5 >= .w)) | map({l, s, cls, mk, side, d, g, y, m, a: .a1, w, qa, V, prop, c: (.s + "/" + .cls), c2: (.s + "/" + .mk + "/" + .side)}) | (map(.d)|unique|sort) as $D | . as $A | $D[] as $d | ($A|map(select(.d < $d))) as $H | ($H|group_by(.c)|map({key: .[0].c, value: {n: length, nd: (map(.d)|unique|length), ba: ((map(.y - .a)|add)/length), bm: ((map(.y - .m)|add)/length)}})|from_entries) as $S | ($H|group_by(.c2)|map({key: .[0].c2, value: {n: length, nd: (map(.d)|unique|length), ba: ((map(.y - .a)|add)/length), bm: ((map(.y - .m)|add)/length)}})|from_entries) as $S2 | $A[] | select(.d == $d) | ($S[.c]) as $st | ($S2[.c2]) as $st2 | . + {hn: ($st.n // 0), vet: ($st != null and $st.n >= 60 and $st.nd >= 4 and $st.ba >= -0.015), vet2: ($st2 != null and $st2.n >= 60 and $st2.nd >= 4 and $st2.ba >= -0.015), qa3: (if $st == null then .a else ([([.a + $st.ba * $st.n / ($st.n + 100), 0.995]|min), 0.5]|max) end), qm3: (if $st == null then .m else ([([.m + $st.bm * $st.n / ($st.n + 100), 0.995]|min), 0.5]|max) end), qm32: (if $st2 == null then .m else ([([.m + $st2.bm * $st2.n / ($st2.n + 100), 0.995]|min), 0.5]|max) end)}' G > S/wf945_sides.jsonl
```

### A2 vetted vs not, sides (section 3.1, first table)
```
jq -s -c '<r1, r2, D> (map(.d)|unique|sort) as $DT | map(select(.d >= $DT[4])) as $R | {from: $DT[4], n: ($R|length), all_vs_mid_c: D($R; .y - .m; .vet), all_vs_ask_c: D($R; .y - .a; .vet), all_vs_mid_c2: D($R; .y - .m; .vet2), all_vs_ask_c2: D($R; .y - .a; .vet2), core_vs_mid_c2: D($R|map(select(.s != "ncaab")); .y - .m; .vet2), core_vs_ask_c2: D($R|map(select(.s != "ncaab")); .y - .a; .vet2), ncaab_vs_mid_c: D($R|map(select(.s == "ncaab")); .y - .m; .vet), ncaab_vs_mid_c2: D($R|map(select(.s == "ncaab")); .y - .m; .vet2), core_vs_mid_c: D($R|map(select(.s != "ncaab")); .y - .m; .vet)}' S/wf945_sides.jsonl
```

### A3 fine-cell detail
```
jq -s -c 'def r1: . * 1000 | round / 10; (map(.d)|unique|sort) as $DT | map(select(.d >= $DT[4])) | group_by(.c2) | map({c2: .[0].c2, n: length, vet_n: (map(select(.vet2))|length), vet_dates: (map(select(.vet2)|.d)|unique|length), dates: (map(.d)|unique|length), hit: ((map(.y)|add)/length|r1), mid: ((map(.m)|add)/length|r1), ask: ((map(.a)|add)/length|r1)}) | .[]' S/wf945_sides.jsonl
```

### A4 Brier, shifted forecasts against the mid (section 3.2)
```
jq -s -c 'def r5: . * 100000 | round / 100000; def r2: . * 100 | round / 100; def PB($R; p; q): ($R|length) as $N | (($R|map(((.y - (p)) * (.y - (p))) - ((.y - (q)) * (.y - (q))))|add)/$N) as $mu | ($R|group_by(.d)|map(((map(((.y - (p)) * (.y - (p))) - ((.y - (q)) * (.y - (q))))|add) - $mu*length) | . * .)|add) as $v | ($R|map(.d)|unique|length) as $G | {d: ($mu|r5), z: (($mu * $N / ((($G/($G-1))*$v)|sqrt))|r2)}; def B($R; p): (($R|map((.y - (p)) * (.y - (p)))|add)/($R|length)|r5); (map(.d)|unique|sort) as $DT | map(select(.d >= $DT[4])) as $R | [(["ALL", $R]), (["CORE", ($R|map(select(.s != "ncaab")))]), (["NCAAB", ($R|map(select(.s == "ncaab")))]), (["NBA_YES", ($R|map(select(.c == "nba/yes_floor")))]), (["NBA_NO", ($R|map(select(.c == "nba/no_ceiling")))]), (["NHL_NO", ($R|map(select(.c == "nhl/no_ceiling")))])] | map(.[0] as $u | .[1] as $X | {u: $u, n: ($X|length), b_mid: B($X; .m), b_ask: B($X; .a), b_qa3: B($X; .qa3), b_qm3: B($X; .qm3), b_qm32: B($X; .qm32), ask_minus_mid: PB($X; .a; .m), qa3_minus_mid: PB($X; .qa3; .m), qm3_minus_mid: PB($X; .qm3; .m), qm32_minus_mid: PB($X; .qm32; .m)}) | .[]' S/wf945_sides.jsonl
```

### B1 walk-forward gate on units → `S/u945.jsonl`, then the unit contrasts
```
jq -s -c '(map(.d)|unique|sort) as $D | . as $A | $D[] as $d | ($A|map(select(.d < $d))|group_by(.c)|map({key: .[0].c, value: {n: length, nd: (map(.d)|unique|length), ba: ((map(.y - .a)|add)/length), bm: ((map(.y - .m)|add)/length)}})|from_entries) as $S | $A[] | select(.d == $d) | ($S[.c]) as $st | . + {hn: ($st.n // 0), hba: ($st.ba // null), hbm: ($st.bm // null), vet: ($st != null and $st.n >= 60 and $st.nd >= 4 and $st.ba >= -0.015), vetm: ($st != null and $st.n >= 60 and $st.nd >= 4 and $st.bm >= -0.005)}' U > S/u945.jsonl

jq -s -c '<r1, r2, D> (map(.d)|unique|sort) as $DT | map(select(.d >= $DT[4])) as $R | {from: $DT[4], n: ($R|length), vet_all: D($R; .y - .m; .vet), vet_core: D($R|map(select(.s != "ncaab")); .y - .m; .vet), vet_ncaab: D($R|map(select(.s == "ncaab")); .y - .m; .vet), vetm_all: D($R; .y - .m; .vetm), vetm_core: D($R|map(select(.s != "ncaab")); .y - .m; .vetm), pass_nba: D($R|map(select(.s == "nba")); .y - .m; .V == "PASS"), pass_ncaab: D($R|map(select(.s == "ncaab")); .y - .m; .V == "PASS"), cells: ($R|group_by(.c)|map({c: .[0].c, n: length, vet: (map(select(.vet))|length), vetm: (map(select(.vetm))|length), hit: ((map(.y)|add)/length|r1), mid: ((map(.m)|add)/length|r1), ask: ((map(.a)|add)/length|r1)}))}' S/u945.jsonl
```

### B2 robustness of the vetted-unit result (by slate, by class, slate-paired t)
```
jq -s -c 'def r1: . * 1000 | round / 10; (map(.d)|unique|sort) as $DT | map(select(.d >= $DT[4])) as $R | {ncaab_vet_by_date: ($R|map(select(.s == "ncaab" and .vet))|group_by(.d)|map({d: .[0].d[8:10], n: length, miss: (map(1 - .y)|add), em: ((map(1 - .m)|add)*10|round/10), cells: (map(.cls)|unique|join(","))})), ncaab_vet_by_cls: ($R|map(select(.s == "ncaab" and .vet))|group_by(.cls)|map({cls: .[0].cls, n: length, miss: (map(1 - .y)|add), em: ((map(1 - .m)|add)*10|round/10)})), ncaab_notvet_by_cls: ($R|map(select(.s == "ncaab" and (.vet|not)))|group_by(.cls)|map({cls: .[0].cls, n: length, miss: (map(1 - .y)|add), em: ((map(1 - .m)|add)*10|round/10)})), date_sign_all: ($R|group_by(.d)|map(select((map(select(.vet))|length) >= 10 and (map(select(.vet|not))|length) >= 10)|((map(select(.vet)|.y - .m)|add)/(map(select(.vet))|length)) - ((map(select(.vet|not)|.y - .m)|add)/(map(select(.vet|not))|length)))|{dates: length, vet_better: (map(select(. > 0))|length), mean_pp: ((add/length)|r1), t: ((add/length) / ((map(. * .)|add)/length - ((add/length) * (add/length)) | sqrt) * ((length - 1)|sqrt) * 100 | round / 100)})}' S/u945.jsonl
```
`date_sign_core` is the same expression after `$R|map(select(.s != "ncaab"))`.

### B3 unit bucket table (section 3.3)
```
jq -s -c 'def r1: . * 1000 | round / 10; def r2: . * 100 | round / 100; def CZ($R): ($R|length) as $N | (($R|map(.y - .m)|add)/$N) as $mu | ($R|group_by(.d)|map(((map(.y - .m)|add) - $mu*length) | . * .)|add) as $v | ($R|map(.d)|unique|length) as $G | {n: $N, dates: $G, hit: (($R|map(.y)|add)/$N|r1), mid: (($R|map(.m)|add)/$N|r1), ask: (($R|map(.a)|add)/$N|r1), brier_mid: (($R|map((.y - .m) * (.y - .m))|add)/$N * 10000|round/10000), brier_ask: (($R|map((.y - .a) * (.y - .a))|add)/$N * 10000|round/10000), z_vs_mid: (if $v > 0 then (($mu * $N / ((($G/($G-1))*$v)|sqrt))|r2) else null end)}; map(. + {band: (if 0.92 > .m then "a_90_92" elif 0.94 > .m then "b_92_94" elif 0.96 > .m then "c_94_96" else "d_96_985" end), fam: (if .s == "ncaab" then ("ncaab_" + .cls) else .c end)}) | [(group_by([.fam, .band])[] | {fam: .[0].fam, band: .[0].band} + CZ(.)), (group_by(.fam)[] | {fam: .[0].fam, band: "ALL"} + CZ(.))] | .[]' U
```
Cells with no miss print a meaningless z; the report shows counts there.

### C1 synthetic tickets → `S/tk945.jsonl`
```
jq -s -c 'def deal($S; $K): (($S|length) / $K | floor) as $T | range(0; $T) as $t | [range(0; $K) as $j | $S[$j * $T + $t]]; (map(.d)|unique|sort) as $DT | map(select(.d >= $DT[4])) as $R | ("CORE", "ALL") as $U | ($R | map(select($U == "ALL" or .s != "ncaab"))) as $X | ("B0", "E1", "E2", "E3", "E4") as $P | ($X | group_by(.d)[]) as $day | (if $P == "B0" then $day elif $P == "E1" then ($day|group_by(.g)|map(max_by(.m))) elif $P == "E2" then ($day|map(select(.vet))) elif $P == "E3" then ($day|map(select(.vet))|group_by(.g)|map(max_by(.m))) else ($day|map(select(.m >= 0.94))) end) as $pool | ($pool|sort_by(0 - .m)) as $S | (4, 6, 8, 12, 16) as $K | deal($S; $K) as $L | {U: $U, P: $P, K: $K, d: $L[0].d, miss: ($L|map(1 - .y)|add), pm: ($L|reduce .[] as $x (1; . * $x.m)), pa: ($L|reduce .[] as $x (1; . * $x.a)), em: ($L|map(1 - .m)|add), games: ($L|map(.g)|unique|length)}' S/u945.jsonl > S/tk945.jsonl
```

### C2 ticket summary (section 3.5)
```
jq -s -c 'def r1: . * 1000 | round / 10; def r2: . * 100 | round / 100; def r3: . * 1000 | round / 1000; group_by([.U, .K, .P]) | map(length as $N | ((map(if .miss == 0 then 1 else 0 end)|add)/$N) as $cl | ((map(.pm)|add)/$N) as $pm | ((map((if .miss == 0 then 1 else 0 end) - .pm)|add)/$N) as $mu | (group_by(.d)|map(((map((if .miss == 0 then 1 else 0 end) - .pm)|add) - $mu*length) | . * .)|add) as $v | (map(.d)|unique|length) as $G | {U: .[0].U, K: .[0].K, P: .[0].P, T: $N, dates: $G, clean: ($cl|r1), pm: ($pm|r1), pa: ((map(.pa)|add)/$N|r1), gap: ($mu|r1), z: (if $v > 0 and $G > 1 then (($mu * $N / ((($G/($G-1))*$v)|sqrt))|r2) else null end), miss: ((map(.miss)|add)/$N|r3), em: ((map(.em)|add)/$N|r3), mult: ((map((1/.pa)|log)|add)/$N|exp|r3), games: ((map(.games)|add)/$N|r2)}) | .[]' S/tk945.jsonl

jq -s -c 'def r1: . * 1000 | round / 10; def r3: . * 1000 | round / 1000; group_by([.U, .K, .P]) | map(length as $N | {U: .[0].U, K: .[0].K, P: .[0].P, T: $N, ret_ask: ((map(if .miss == 0 then (1 / .pa) else 0 end)|add)/$N|r3), ret_mid: ((map(if .miss == 0 then (1 / .pm) else 0 end)|add)/$N|r3), onemiss_or_clean: ((map(if .miss <= 1 then 1 else 0 end)|add)/$N|r1), pred_le1: ((map(.pm * (1 + .em))|add)/$N|r1)}) | .[]' S/tk945.jsonl
```
`pred_le1` uses the CLA-938 approximation p0 × (1 + Σ(1 − p)) and is a rough guide only.

### C3 highest-mid unit per game against the rest (leg level)
```
jq -s -c '<r1, r2, D> (group_by(.d + "|" + .g) | map((max_by(.m).u) as $top | (length) as $k | map(. + {gmax: (.u == $top), gk: $k})) | flatten) as $R | ($R|map(select(.gk >= 2))) as $M | {all_gmax_vs_rest: D($M; .y - .m; .gmax), core: D($M|map(select(.s != "ncaab")); .y - .m; .gmax), ncaab: D($M|map(select(.s == "ncaab")); .y - .m; .gmax)}' S/u945.jsonl
```

### C4 sequential class monitor (section 3.4)
```
jq -s -c 'def r1: . * 1000 | round / 10; def r2: . * 100 | round / 100; (map(.d)|unique|sort) as $DT | ($DT[($DT|length)/2|floor]) as $mid | map(. + {fam: (if .s == "ncaab" then "ncaab_lines" else .c end)}) | [(group_by(.fam)[]), (map(. + {fam: "CORE"})|map(select(.s != "ncaab"))), (map(. + {fam: "ALL"}))] | map(. as $R | ($R|group_by(.d)|map({d: .[0].d, n: length, r: (map(.y - .m)|add), v: (map(.m * (1 - .m))|add)})|sort_by(.d)) as $S | (reduce $S[] as $x ({cr: 0, cv: 0, mx: 0, mn: 0, dmx: null, dmn: null}; .cr += $x.r | .cv += $x.v | (.cr / (.cv|sqrt)) as $z | if $z > .mx then .mx = $z | .dmx = $x.d else . end | if $z < .mn then .mn = $z | .dmn = $x.d else . end)) as $C | ($R|map(select(.d < $mid))) as $H1 | ($R|map(select(.d >= $mid))) as $H2 | {fam: $R[0].fam, n: ($R|length), miss: ($R|map(1 - .y)|add), exp_miss_mid: ($R|map(1 - .m)|add|r2), final_z: (($C.cr / ($C.cv|sqrt))|r2), max_z: ($C.mx|r2), max_date: $C.dmx, min_z: ($C.mn|r2), min_date: $C.dmn, h1: {n: ($H1|length), hit: (($H1|map(.y)|add)/($H1|length)|r1), mid: (($H1|map(.m)|add)/($H1|length)|r1)}, h2: {n: ($H2|length), hit: (($H2|map(.y)|add)/($H2|length)|r1), mid: (($H2|map(.m)|add)/($H2|length)|r1)}, split: $mid}) | .[]' S/u945.jsonl
```

### D1 placed unique contracts by family (section 3.6)
```
jq -s -c 'def r1: . * 1000 | round / 10; def r2: . * 100 | round / 100; def one($R): ($R|length) as $N | if $N == 0 then {n: 0} else (($R|map(.y - .ask)|add)/$N) as $mu | ($R|group_by(.date)|map(((map(.y - .ask)|add) - $mu*length) | . * .)|add) as $v | ($R|map(.date)|unique|length) as $G | {n: $N, dates: $G, miss: ($R|map(1 - .y)|add), hit: (($R|map(.y)|add)/$N|r1), ask: (($R|map(.ask)|add)/$N|r1), gap: ($mu|r1), z: (if $v > 0 and $G > 1 then (($mu * $N / ((($G/($G-1))*$v)|sqrt))|r2) else null end)} end; map(select(.y != null and .ask != null and .ask >= 0.90 and 0.99 >= .ask and .sport != "cbb")) | map(. + {fam: (if (.mk|test("PROT")) and .side == "yes" then "PROT_YES" elif (.mk|test("TOTAL")) and .side == "no" then "TAIL_TOTAL_NO" elif (.mk|test("TOTAL")) then "TOTAL_YES" elif (.mk|test("SPREAD|MARGIN")) and .side == "no" then "SPREAD_NO" elif (.mk|test("GAME|SPREAD|MARGIN")) then "OTHER_LINE" elif .side == "yes" then "PROP_YES_STD" else "NO_CEILING" end)}) | group_by(.ticker + .side) | map(min_by(.date + .combo)) | [(group_by(.sport + "/" + .fam)[] | {k: (.[0].sport + "/" + .[0].fam)} + one(.)), (map(select(.fam == "PROT_YES")) | ({k: "PROT_YES 90-95"} + one(map(select(0.96 > .ask)))), ({k: "PROT_YES 96-99"} + one(map(select(.ask >= 0.96))))), ({k: "CORE_TEAM_TAILS"} + one(map(select(.fam == "TAIL_TOTAL_NO" or .fam == "SPREAD_NO"))))] | .[]' P
```
The `cls` field stored in `P4_placed.jsonl` is wrong for game lines (CLA-792 README), so the family is rebuilt from the series name `mk`.

### D2 `*PROT` YES by slate and by twin mid
```
jq -s -c 'def r1: . * 1000 | round / 10; map(select(.y != null and .ask != null and .ask >= 0.90 and 0.99 >= .ask and .sport != "cbb" and (.mk|test("PROT")) and .side == "yes")) | group_by(.ticker + .side) | map(min_by(.date + .combo)) | {by_date: (group_by(.date)|map({d: .[0].date, lo_n: (map(select(0.96 > .ask))|length), lo_miss: (map(select(0.96 > .ask)|1 - .y)|add // 0), hi_n: (map(select(.ask >= 0.96))|length), hi_miss: (map(select(.ask >= 0.96)|1 - .y)|add // 0)})), twin: (map(. + {tb: (if .m == null then "twin_unknown" elif .m >= 0.90 then "twin_ge90" else "twin_lt90" end), ab: (if .ask >= 0.96 then "ask96_99" else "ask90_95" end)})|group_by([.ab, .tb])|map({ab: .[0].ab, tb: .[0].tb, n: length, miss: (map(1 - .y)|add), hit: ((map(.y)|add)/length|r1), ask: ((map(.ask)|add)/length|r1), twin_mid: (if .[0].m == null then null else ((map(.m)|add)/length|r1) end)}))}' P
```

### E1 line-relative tail picks by sport × season, band and type (section 3.7)
```
jq -s -c 'def r1: . * 1000 | round / 10; def r2: . * 100 | round / 100; def one($R): ($R|length) as $N | if $N == 0 then {n: 0} else (($R|map(.y - .pn)|add)/$N) as $mu | ($R|group_by(.d)|map(((map(.y - .pn)|add) - $mu*length) | . * .)|add) as $v | ($R|map(.d)|unique|length) as $G | {n: $N, dates: $G, miss: ($R|map(1 - .y)|add), hit: (($R|map(.y)|add)/$N|r1), pn: (($R|map(.pn)|add)/$N|r1), gap: ($mu|r1), z: (if $v > 0 and $G > 1 then (($mu * $N / ((($G/($G-1))*$v)|sqrt))|r2) else null end), brier: (($R|map((.y - .pn) * (.y - .pn))|add)/$N * 10000|round/10000)} end; map(select(.k == 1.5)) | map(. + {fold: (if .d < "2025-07-01" then "F1_2024_25" elif .d < "2026-07-01" then "F2_2025_26" else "F3_2026_27" end)}) | (group_by(.sp + "|" + .ev) | map(max_by(.pn))) as $PK | {engine_pick_pn93: [($PK|map(select(.pn >= 0.93))|group_by([.sp, .fold])[] | {sp: .[0].sp, fold: .[0].fold} + one(.))], pick_by_band: [($PK|map(. + {band: (if 0.90 > .pn then "lt90" elif 0.93 > .pn then "90_93" elif 0.96 > .pn then "93_96" else "96p" end)})|group_by([(.sp == "NCAAB"), .band])[] | {u: (if .[0].sp == "NCAAB" then "NCAAB" else "NBA_NHL_NFL_NCAAF" end), band: .[0].band} + one(.))], pick_all: one($PK|map(select(.sp != "NCAAB" and .pn >= 0.90))), by_typ: [(map(select(.sp != "NCAAB" and .pn >= 0.93))|group_by(.typ)[] | {typ: .[0].typ} + one(.))]}' B
```
`tot_under_no` (NO on the total finishing under line − kσ) is the same event as a YES Over floor.

### E2 walk-forward sport × type offset on tail legs
```
jq -s -c 'def r1: . * 1000 | round / 10; def r2: . * 100 | round / 100; def r5: . * 100000 | round / 100000; def cmp($R): ($R|length) as $N | if $N == 0 then {n: 0} else (($R|map(((.y - .q) * (.y - .q)) - ((.y - .pn) * (.y - .pn)))|add)/$N) as $mu | ($R|group_by(.d)|map(((map(((.y - .q) * (.y - .q)) - ((.y - .pn) * (.y - .pn)))|add) - $mu*length) | . * .)|add) as $v | ($R|map(.d)|unique|length) as $G | {n: $N, dates: $G, hit: (($R|map(.y)|add)/$N|r1), pn: (($R|map(.pn)|add)/$N|r1), q: (($R|map(.q)|add)/$N|r1), b_pn: (($R|map((.y - .pn) * (.y - .pn))|add)/$N|r5), b_q: (($R|map((.y - .q) * (.y - .q))|add)/$N|r5), d_brier: ($mu|r5), z: (if $v > 0 then (($mu * $N / ((($G/($G-1))*$v)|sqrt))|r2) else null end)} end; map(select(.pn >= 0.90 and (.k == 1.5 or .k == 2.0))) | group_by(.d) | (reduce .[] as $day ({C: {}, out: []}; . as $st | ($day | map(($st.C[.sp + "|" + .typ]) as $c | . + {off: (if $c == null then 0 else ($c.r / ($c.n + 200)) end)} | . + {q: ([([.pn + .off, 0.995]|min), 0.5]|max)})) as $rows | .out += $rows | reduce $day[] as $x (.; .C[$x.sp + "|" + $x.typ] |= ((. // {r: 0, n: 0}) | .r += ($x.y - $x.pn) | .n += 1))) | .out) as $O | {core_all: cmp($O|map(select(.sp != "NCAAB"))), core_2026: cmp($O|map(select(.sp != "NCAAB" and .d >= "2026-07-01"))), ncaab: cmp($O|map(select(.sp == "NCAAB"))), by_typ_core_2026: [($O|map(select(.sp != "NCAAB" and .d >= "2026-07-01"))|group_by(.typ)[] | {typ: .[0].typ} + cmp(.))], by_sp_2026: [($O|map(select(.d >= "2026-07-01"))|group_by(.sp)[] | {sp: .[0].sp} + cmp(.))], halves_over_vs_under: [($O|map(select(.sp != "NCAAB" and (.typ|test("^tot"))))|group_by([.typ, (.d >= "2025-12-01")])[] | {typ: .[0].typ, late: (.[0].d >= "2025-12-01"), n: length, hit: ((map(.y)|add)/length|r1), pn: ((map(.pn)|add)/length|r1)})]}' B
```
The offset for a date uses only earlier dates: the day's rows are scored against the state before the day is added to it.

## Hand calculations in the report

- Core team tails: P(≤ 3 misses | n = 82, miss rate 0.078) = 0.0013 + 0.0089 + 0.0305 + 0.0688 = 0.11.
- `*PROT` YES 96–99c: 0.976^85 = 0.127; one-sided 95% lower bound 0.05^(1/85) = 0.965.
- `*PROT` 96c+ promotion mark (200 contracts, ≥ 192 hits), Poisson approximation: P(≤ 8 misses) = 0.944 at a 2.4% miss rate, 0.155 at 6%, 0.022 at 8%.

## Runner notes

- `python3 -c` needed approval; everything ran in jq. Twelve analysis passes took about 15 minutes of wall clock; the report was one Write call.
- A clustered z on a cell with no miss, or with fewer than about ten slates, is not usable; report counts or an exact binomial.
