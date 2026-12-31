# CLA-938 scripts: walk-forward validation of booster-leg counts (pass 4)

Claude Architect worker 8, Dec 30 2026, 6:05–6:30 AM PT. Research only.

- Every number came from the inline single-line `jq` programs below. `python3 -c` needed approval in this runner and was not run; the Python in report section 9.3 is **unexecuted**.
- No SQLite database, `-wal`/`-shm`, parquet or protected app was opened. No network call, order or RFQ. No production file edited, no daemon touched, no git command. Nothing sent to Runpod (no pass took more than a few seconds).
- **Holdout:** graded inputs are `g781.jsonl` (game-date token ≤ 26DEC26) and `bl788.jsonl` (Pacific date ≤ Dec 26). The pool snapshots (Dec 26–29) were read for quotes only; the top-level `watch_items` text was never read.

Paths: `R/` = `/workspace/master-betting/research/claude_architect/reports/`, `G` = `R/CLA-781_scripts/g781.jsonl`, `B` = `R/CLA-788_scripts/bl788.jsonl`, `P` = `R/CLA-883_scripts/s1_pool_legs215.jsonl`, `S/` = `R/CLA-938_scripts/`. Type absolute paths when pasting; no `cd`.

Shared helpers used inside the programs: `def mean: add / length;` and `def tst:` (one-sample t on a list: mean ÷ (sd ÷ √n)). For a date-clustered t the list is the per-date **sum** of residuals.

## A1 inventory rows by class × slate → `S/a1_inventory_by_date.jsonl`
```
jq -s -c 'map(select(.m != null and .a1 >= 0.8 and 0.98 >= .a1 and 4 >= .w and (.s == "nhl" and .cls == "yes_floor" | not))) | map(. + {u: (if .prop then (.g + "|" + (.l|split("-")[2])) else (.g + "|" + .mk) end), c: (.s + "/" + .cls)}) | group_by([.c, .d]) | map(. as $R | ($R | group_by(.u) | map(max_by(.m))) as $U | ($U|map(select(.m >= 0.9))) as $N | {c: $R[0].c, d: $R[0].d, n: ($R|length), em: ($R|map(1 - .m)|add), ea: ($R|map(1 - .a1)|add), ms: ($R|map(1 - .y)|add), v: ($R|map(.m * (1 - .m))|add), nu: ($U|length), emu: ($U|map(1 - .m)|add), eau: ($U|map(1 - .a1)|add), msu: ($U|map(1 - .y)|add), vu: ($U|map(.m * (1 - .m))|add), n90: ($N|length), em90: (($N|map(1 - .m)|add) // 0), ea90: (($N|map(1 - .a1)|add) // 0), ms90: (($N|map(1 - .y)|add) // 0), v90: (($N|map(.m * (1 - .m))|add) // 0)}) | .[]' G > S/a1_inventory_by_date.jsonl
```
Units here are within class (a player with a YES floor and a NO ceiling counts once in each class).

## A2 inventory summary (report 3.1–3.3)
```
jq -s -c 'def r3: . * 1000 | round / 1000; def mean: add / length; def tst: (length) as $n | (add / $n) as $m | (map(. - $m | . * .) | add / ($n - 1) | sqrt) as $s | if $s == 0 then null else ($m / ($s / ($n | sqrt)) | r3) end; group_by(.c) | map(sort_by(.d) as $R | ($R|length) as $n | ($R[0:($n / 2 | floor)]) as $H1 | ($R[($n / 2 | floor):]) as $H2 | [range(5; $n) as $i | ($R[0:$i]) as $P | (($P|map(.ms)|add) + 20) as $a | (($P|map(.em)|add) + 20) as $b | $R[$i] | {ea: ((.ms - .ea)|fabs), em: ((.ms - .em)|fabs), ec: ((.ms - .em * $a / $b)|fabs), sa: (.ms - .ea), sm: (.ms - .em), sc: (.ms - .em * $a / $b)}] as $W | {c: $R[0].c, dates: $n, n: ($R|map(.n)|add), nu: ($R|map(.nu)|add), miss: ($R|map(.ms)|add), em: ($R|map(.em)|add|r3), ea: ($R|map(.ea)|add|r3), ratio_mid: ((($R|map(.ms)|add) / ($R|map(.em)|add))|r3), ratio_ask: ((($R|map(.ms)|add) / ($R|map(.ea)|add))|r3), h1: ((($H1|map(.ms)|add) / ($H1|map(.em)|add))|r3), h2: ((($H2|map(.ms)|add) / ($H2|map(.em)|add))|r3), phi_s: ($R|map((.ms - .em) * (.ms - .em) / .v)|mean|r3), phi_u: ($R|map(select(.vu > 0))|map((.msu - .emu) * (.msu - .emu) / .vu)|mean|r3), ratio_u: ((($R|map(.msu)|add) / ($R|map(.emu)|add))|r3), n90: ($R|map(.n90)|add), miss90: ($R|map(.ms90)|add), em90: ($R|map(.em90)|add|r3), ea90: ($R|map(.ea90)|add|r3), phi_u90: ($R|map(select(.v90 > 0))|map((.ms90 - .em90) * (.ms90 - .em90) / .v90)|mean|r3), wf_n: ($W|length), mae_ask: ($W|map(.ea)|mean|r3), mae_mid: ($W|map(.em)|mean|r3), mae_cal: ($W|map(.ec)|mean|r3), bias_ask: ($W|map(.sa)|mean|r3), bias_mid: ($W|map(.sm)|mean|r3), bias_cal: ($W|map(.sc)|mean|r3), t_mid_vs_ask: ($W|map(.em - .ea)|tst), t_cal_vs_mid: ($W|map(.ec - .em)|tst)}) | .[]' S/a1_inventory_by_date.jsonl
```
Class-ratio forecast = Σ(1 − mid) × (earlier misses + 20) ÷ (earlier expected + 20). Scored from the 6th slate of each class.

## B1 de-duplicated 90%+ units → `S/u938.jsonl` (3,332 rows)
```
jq -s -c 'map(select(.m != null and .a1 >= 0.8 and 0.98 >= .a1 and 4 >= .w and (.s == "nhl" and .cls == "yes_floor" | not))) | map(. + {u: (if .prop then (.g + "|" + (.l|split("-")[2])) else (.g + "|" + .mk) end), c: (.s + "/" + .cls)}) | group_by(.u) | map(max_by(.m)) | map(select(.m >= 0.9)) | map({c, s, cls, d, g, u, m, a: .a1, y, w, qa, V}) | .[]' G > S/u938.jsonl
```
Units here are across classes (one leg per player per game, one per line family per game), so there are fewer than the 4,474 within-class 90%+ units of A1.

## B2 synthetic tickets → `S/tk938.jsonl` (4,307 rows)
```
jq -s -c '. as $A | ($A | group_by(.c) | map(group_by(.d) | map({c: .[0].c, d: .[0].d, n: length, r: (map(.y - .m)|add)})) | map(sort_by(.d) | . as $D | [range(0; length) as $i | {key: ($D[$i].c + "|" + $D[$i].d), value: ((($D[0:$i]|map(.r)|add) // 0) / ((($D[0:$i]|map(.n)|add) // 0) + 200))}]) | add | from_entries) as $O | [("nbaYES", "noCEIL", "coreKAL", "ncaabLINE", "all") as $U | $A | map(select(if $U == "nbaYES" then .c == "nba/yes_floor" elif $U == "noCEIL" then .cls == "no_ceiling" elif $U == "coreKAL" then .s != "ncaab" elif $U == "ncaabLINE" then .s == "ncaab" else true end)) | group_by(.d)[] | sort_by(0 - .m) as $S | (4, 8, 12, 16) as $K | (($S|length) / $K | floor) as $T | select($T > 0) | range(0; $T) as $t | [range(0; $K) as $j | $S[$j * $T + $t]] as $L0 | ($L0 | map(. + {q: ([([(.m + $O[.c + "|" + .d]), 0.995] | min), 0.5] | max)})) as $L | {U: $U, d: $L[0].d, K: $K, t: $t, miss: ($L|map(1 - .y)|add), pa0: ($L|reduce .[] as $x (1; . * $x.a)), pm0: ($L|reduce .[] as $x (1; . * $x.m)), pq0: ($L|reduce .[] as $x (1; . * $x.q)), sa: ($L|map((1 - .a) / .a)|add), sm: ($L|map((1 - .m) / .m)|add), sq: ($L|map((1 - .q) / .q)|add), games: ($L|map(.g)|unique|length)}] | .[]' S/u938.jsonl > S/tk938.jsonl
```
`$O` = walk-forward class offset (earlier dates only): Σ(y − mid) ÷ (n + 200). Ticket `t` takes ranks `t, T+t, 2T+t, …` of the slate's units sorted by mid (round-robin). `pa0/pm0/pq0` = product of asks / mids / offset probabilities. At-most-one-miss probability = `p0 × (1 + s)` with `s = Σ(1 − p) ÷ p`.

## B3 ticket summary → `S/b3_ticket_budget_summary.json` (report 4.2)
```
jq -s -c 'def r3: . * 1000 | round / 1000; def r4: . * 10000 | round / 10000; def mean: add / length; def tst: (length) as $n | (add / $n) as $m | (map(. - $m | . * .) | add / ($n - 1) | sqrt) as $s | if $s == 0 then null else ($m / ($s / ($n | sqrt)) | r3) end; group_by(.U) | map((map(.d)|unique|sort) as $D | map(select(.d >= $D[5])) | group_by(.K)[] | map(. + {c: (if .miss == 0 then 1 else 0 end), o: (if 1 >= .miss then 1 else 0 end), pa1: (.pa0 * (1 + .sa)), pm1: (.pm0 * (1 + .sm)), pq1: (.pq0 * (1 + .sq))}) as $R | ($R | group_by(.d)) as $G | {U: $R[0].U, K: $R[0].K, n: ($R|length), dates: ($G|length), games: ($R|map(.games)|mean|r3), miss: ($R|map(.miss)|mean|r3), clean: ($R|map(.c)|mean|r3), pa0: ($R|map(.pa0)|mean|r3), pm0: ($R|map(.pm0)|mean|r3), pq0: ($R|map(.pq0)|mean|r3), one: ($R|map(.o)|mean|r3), pa1: ($R|map(.pa1)|mean|r3), pm1: ($R|map(.pm1)|mean|r3), pq1: ($R|map(.pq1)|mean|r3), bA0: ($R|map((.c - .pa0) * (.c - .pa0))|mean|r4), bM0: ($R|map((.c - .pm0) * (.c - .pm0))|mean|r4), bQ0: ($R|map((.c - .pq0) * (.c - .pq0))|mean|r4), bA1: ($R|map((.o - .pa1) * (.o - .pa1))|mean|r4), bM1: ($R|map((.o - .pm1) * (.o - .pm1))|mean|r4), bQ1: ($R|map((.o - .pq1) * (.o - .pq1))|mean|r4), t_c_mid: ($G|map(map(.c - .pm0)|add)|tst), t_o_mid: ($G|map(map(.o - .pm1)|add)|tst), t_c_ask: ($G|map(map(.c - .pa0)|add)|tst), t_o_ask: ($G|map(map(.o - .pa1)|add)|tst), t_bM_bA_0: ($G|map(map((.c - .pm0) * (.c - .pm0) - (.c - .pa0) * (.c - .pa0))|add)|tst), t_bM_bA_1: ($G|map(map((.o - .pm1) * (.o - .pm1) - (.o - .pa1) * (.o - .pa1))|add)|tst), t_bQ_bM_1: ($G|map(map((.o - .pq1) * (.o - .pq1) - (.o - .pm1) * (.o - .pm1))|add)|tst)})' S/tk938.jsonl > S/b3_ticket_budget_summary.json
```
Suffix 0 = clean target, 1 = at-most-one-miss target; A = ask, M = mid, Q = offset. Negative `t_bM_bA` favours the mid.

## B4 reliability by fifth (report 4.3)
```
jq -s -c 'def r3: . * 1000 | round / 1000; def mean: add / length; group_by(.U) | map((map(.d)|unique|sort) as $D | map(select(.d >= $D[5])) | map(. + {c: (if .miss == 0 then 1 else 0 end), o: (if 1 >= .miss then 1 else 0 end), pa1: (.pa0 * (1 + .sa)), pm1: (.pm0 * (1 + .sm))}) | . as $R | ($R|length) as $n | {U: $R[0].U, n: $n, dates: ($R|map(.d)|unique|length), one_by_fifth: ($R|sort_by(.pm1) as $S | [range(0; 5) as $q | $S[($q * $n / 5 | floor):(($q + 1) * $n / 5 | floor)] | {n: length, pm1: (map(.pm1)|mean|r3), pa1: (map(.pa1)|mean|r3), one: (map(.o)|mean|r3)}]), clean_by_fifth: ($R|sort_by(.pm0) as $S | [range(0; 5) as $q | $S[($q * $n / 5 | floor):(($q + 1) * $n / 5 | floor)] | {n: length, pm0: (map(.pm0)|mean|r3), pa0: (map(.pa0)|mean|r3), clean: (map(.c)|mean|r3)}])}) | .[]' S/tk938.jsonl
```

## B5 leg-level Brier on scored slates (report 4.5)
```
jq -s -c 'def r4: . * 10000 | round / 10000; def mean: add / length; . as $A | (<the $O offset table of B2>) as $O | ($A|map(.d)|unique|sort) as $D | $A | map(select(.d >= $D[5])) | map(. + {q: ([([(.m + $O[.c + "|" + .d]), 0.995] | min), 0.5] | max), uni: (if .s == "ncaab" then "ncaab_line" elif .cls == "yes_floor" then "nba_yes_floor" else "nba_nhl_no_ceiling" end)}) | [(group_by(.uni)[]), (map(. + {uni: "ALL"}))] | map({uni: .[0].uni, n: length, dates: (map(.d)|unique|length), hit: (map(.y)|mean|r4), mid: (map(.m)|mean|r4), ask: (map(.a)|mean|r4), cal: (map(.q)|mean|r4), b_mid: (map((.y - .m) * (.y - .m))|mean|r4), b_ask: (map((.y - .a) * (.y - .a))|mean|r4), b_cal: (map((.y - .q) * (.y - .q))|mean|r4)}) | .[]' S/u938.jsonl
```

## C1 tail-booster stacks → `S/tt938.jsonl` (8,990 rows)
```
jq -s -c 'map(select(.k == 1.5)) | group_by([.sp, .d, .ev]) | map(max_by(.pn)) | map(select(.pn >= 0.9)) | (. as $A | [("own", "all") as $M | $A | (if $M == "own" then group_by([.sp, .d]) else group_by(.d) end)[] | sort_by(0 - .pn) as $S | (2, 3, 4, 6, 8) as $K | (($S|length) / $K | floor) as $T | select($T > 0) | range(0; $T) as $t | [range(0; $K) as $j | $S[$j * $T + $t]] as $L | {U: (if $M == "own" then $L[0].sp else "ALL" end), d: $L[0].d, K: $K, miss: ($L|map(1 - .y)|add), p0: ($L|reduce .[] as $x (1; . * $x.pn)), s: ($L|map((1 - .pn) / .pn)|add), b0: ($L|reduce .[] as $x (1; . * $x.pb)), sb: ($L|map((1 - .pb) / .pb)|add)}]) | .[]' B > S/tt938.jsonl
```
One unit per game: the tail with the highest closing-line probability `pn`. `b0` (open-line product) is biased by that selection and is not reported.

## C2 stack summary by sport × K (report 5, per-sport rows)
```
jq -s -c 'def r4: . * 10000 | round / 10000; def mean: add / length; def tst: <as above, r4>; map(. + {c: (if .miss == 0 then 1 else 0 end), o: (if 1 >= .miss then 1 else 0 end), p1: (.p0 * (1 + .s))}) | group_by([.U, .K]) | map(. as $R | ($R|group_by(.d)) as $G | {U: $R[0].U, K: $R[0].K, n: ($R|length), dates: ($G|length), miss: ($R|map(.miss)|mean|r4), clean: ($R|map(.c)|mean|r4), p0: ($R|map(.p0)|mean|r4), one: ($R|map(.o)|mean|r4), p1: ($R|map(.p1)|mean|r4), br0: ($R|map((.c - .p0) * (.c - .p0))|mean|r4), t_c: ($G|map(map(.c - .p0)|add)|tst), t_o: ($G|map(map(.o - .p1)|add)|tst)}) | .[]' S/tt938.jsonl
```
`t_o` is degenerate for NBA, NHL and NCAAF (no stack had two misses).

## C3 core without NCAAB, by season (report 5)
```
jq -s -c 'def r4: …; def mean: …; def tst: …; map(select(.k == 1.5 and .sp != "NCAAB")) | group_by([.sp, .d, .ev]) | map(max_by(.pn)) | map(select(.pn >= 0.9)) | [group_by(.d)[] | sort_by(0 - .pn) as $S | (2, 4, 6, 8) as $K | (($S|length) / $K | floor) as $T | select($T > 0) | range(0; $T) as $t | [range(0; $K) as $j | $S[$j * $T + $t]] as $L | {d: $L[0].d, sn: (if "2025-07-01" > $L[0].d then "s2024_25" elif "2026-07-01" > $L[0].d then "s2025_26" else "s2026_27" end), K: $K, miss: ($L|map(1 - .y)|add), p0: ($L|reduce .[] as $x (1; . * $x.pn)), s: ($L|map((1 - .pn) / .pn)|add), nsp: ($L|map(.sp)|unique|length)}] | map(. + {c: (if .miss == 0 then 1 else 0 end), o: (if 1 >= .miss then 1 else 0 end), p1: (.p0 * (1 + .s))}) | [(group_by([.K, .sn])[]), (map(. + {sn: "all"}) | group_by(.K)[])] | map(. as $R | ($R|group_by(.d)) as $G | {K: $R[0].K, sn: $R[0].sn, n: ($R|length), dates: ($G|length), sports: ($R|map(.nsp)|mean|r4), clean: ($R|map(.c)|mean|r4), p0: ($R|map(.p0)|mean|r4), one: ($R|map(.o)|mean|r4), p1: ($R|map(.p1)|mean|r4), t_c: ($G|map(map(.c - .p0)|add)|tst), t_o: ($G|map(map(.o - .p1)|add)|tst)}) | .[]' B
```

## C4 slate dispersion of tail boosters (report 5)
```
jq -s -c 'def r3: …; def mean: …; map(select(.k == 1.5)) | group_by([.sp, .d, .ev]) | map(max_by(.pn)) | map(select(.pn >= 0.9)) | group_by(.sp) | map(. as $A | ($A | group_by(.d) | map(select(length >= 4)) | map({n: length, ms: (map(1 - .y)|add), em: (map(1 - .pn)|add), v: (map(.pn * (1 - .pn))|add)})) as $D | {sp: $A[0].sp, legs: ($A|length), hit: ($A|map(.y)|mean|r3), p: ($A|map(.pn)|mean|r3), slates4: ($D|length), legs_in: ($D|map(.n)|add), miss: ($D|map(.ms)|add), exp: ($D|map(.em)|add|r3), phi: ($D|map((.ms - .em) * (.ms - .em) / .v)|mean|r3), mean_n: ($D|map(.n)|mean|r3)}) | .[]' B
```

## D1 pool count persistence → `S/d1_pool_count_persistence.jsonl` (report 6.1)
```
jq -s -c 'def r3: . * 1000 | round / 1000; map({T, day: .gen[0:10], U: (.L | map(select(.ph == "pregame" and .st != null and .a >= 0.8 and 0.9801 > .a and 0.0401 > .w and .m >= 0.9 and (.sp == "NBA" or .sp == "NFL" or .sp == "NHL" or .sp == "NCAAF" or .sp == "NCAAB" or .sp == "MLB") and ((.t|endswith(":yes")) or .k != "prot_prop"))) | map({key: (.gk + "|" + (.pk // .k)), value: [.st, (if .k == "prot_prop" then "prot" else "line" end)]}) | from_entries)}) as $S | [range(0; $S|length) as $i | range($i + 1; $S|length) as $j | (($S[$j].T - $S[$i].T) / 60) as $gap | select(240 > $gap and $gap > 0) | (if 25 > $gap then "a_0_25" elif 45 > $gap then "x" elif 90 > $gap then "b_45_90" elif 150 > $gap then "x" else "c_150_240" end) as $gb | select($gb != "x") | ("prot", "line") as $c | ($S[$i].U | to_entries | map(select(.value[1] == $c and .value[0] > $S[$j].T)) | map(.key)) as $Ki | ($S[$j].U | to_entries | map(select(.value[1] == $c and .value[0] > $S[$j].T)) | map(.key)) as $Kj | select(($Ki|length) > 0) | {day: $S[$i].day, gb: $gb, c: $c, ni: ($Ki|length), nj: ($Kj|length), kept: (($Ki - ($Ki - $Kj))|length)}] | group_by([.c, .gb, .day]) | map({c: .[0].c, gb: .[0].gb, day: .[0].day, pairs: length, ni: (map(.ni)|add), nj: (map(.nj)|add), kept: (map(.kept)|add), mae: ((map((.nj - .ni)|fabs)|add) / length|r3), mean_ni: ((map(.ni)|add) / length|r3)}) | map(. + {ret: (.kept / .ni|r3), newshare: (if .nj > 0 then ((.nj - .kept) / .nj|r3) else null end), mape: (.mae / .mean_ni|r3)}) | .[]' P > S/d1_pool_count_persistence.jsonl
```
Both sets are restricted to units whose start is after the later snapshot. `ret` = kept ÷ earlier count; `newshare` = (later − kept) ÷ later; `mape` = mean |later − earlier| ÷ mean earlier. Pairs overlap; no standard errors.

## D2 pool capacity per day (report 6.2)
```
jq -s -c 'def r3: . * 1000 | round / 1000; def med: sort | .[(length / 2 | floor)]; map(. as $S | {day: .gen[0:10], T, L: (.L | map(select(.ph == "pregame" and .st != null and .st > $S.T and .a >= 0.8 and 0.9801 > .a and 0.0401 > .w and .m >= 0.9 and (.sp == "NBA" or .sp == "NFL" or .sp == "NHL" or .sp == "NCAAF") and ((.t|endswith(":yes")) or .k != "prot_prop"))) | group_by(.gk + "|" + (.pk // .k)) | map(max_by(.m)))}) | map(select((.L|length) > 0)) | map({day, n: (.L|length), prot: (.L|map(select(.k == "prot_prop"))|length), prot96: (.L|map(select(.k == "prot_prop" and .a >= 0.96))|length), line: (.L|map(select(.k != "prot_prop"))|length), games: (.L|map(.gk)|unique|length), cap: (.L|map((1 / .a)|log)|add), capg: (.L|group_by(.gk)|map(max_by(.m))|map((1 / .a)|log)|add), em: (.L|map(1 - .m)|add)}) | group_by(.day) | map({day: .[0].day, snaps: length, n: (map(.n)|med), n_min: (map(.n)|min), n_max: (map(.n)|max), prot: (map(.prot)|med), prot96: (map(.prot96)|med), line: (map(.line)|med), games: (map(.games)|med), exp_miss_all: (map(.em)|med|r3), mult_units: (map(.cap)|med|exp|r3), mult_games: (map(.capg)|med|exp|r3)}) | .[]' P
```

## E1 price-band efficiency (report 7)
```
jq -s -c 'def r3: . * 1000 | round / 1000; (map(.d)|unique|sort) as $D | ($D[($D|length) / 2 | floor]) as $mid | map(. + {uni: (if .s == "ncaab" then "ncaab" elif .cls == "yes_floor" then "nba_yes" else "no_ceil" end), band: (if 0.92 > .m then "a_90_92" elif 0.94 > .m then "b_92_94" elif 0.96 > .m then "c_94_96" else "d_96_985" end), half: (if $mid > .d then "H1" else "H2" end)}) | [(group_by([.uni, .band])[]), (map(. + {uni: "ALL"}) | group_by([.band, .half])[])] | map((length) as $n | ((map(.y)|add) / $n) as $h | ((map((1 / .a)|log)|add) / $n) as $lift | {uni: .[0].uni, band: .[0].band, half: (if .[0].uni == "ALL" then .[0].half else "both" end), n: $n, hit: ($h|r3), mid: ((map(.m)|add) / $n|r3), ask: ((map(.a)|add) / $n|r3), lift: ($lift|r3), cost: (if $h >= 1 then 0 else ((0 - ($h|log))|r3) end), eff: (if $h >= 1 then null else (($lift / (0 - ($h|log)))|r3) end), legs2x: ((0.6931 / $lift)|r3), clean2x: ((($h|log) * 0.6931 / $lift)|exp|r3)}) | .[]' S/u938.jsonl
```

## Check values

- Eligible sides 19,068; misses 2,161; expected at mid 2,198.5; at ask 2,018.6. Within-class units 6,734; 90%+ within-class units 4,474 with 274 misses (275.8 at mid, 230.8 at ask).
- `u938.jsonl` 3,332 rows on 22 slates (Dec 3–26; none after Dec 26).
- `tk938.jsonl` 4,307 rows; scored (6th slate on): all 1,280, NBA + NHL 771, NO ceilings 632, NCAAB 486, NBA YES 99.
- `tt938.jsonl` 8,990 rows; units at 1.5σ: NCAAB 1,956, NFL 756, NBA 404, NHL 271, NCAAF 189.
- Pool: 215 snapshots, Dec 26 19:19 to Dec 29 23:53 PT.

## Traps met

- A cell with a 100% hit rate makes `lift / −ln(hit)` divide by zero; guard it.
- `(.t|endswith(":yes") or .k != …)` pipes the string into `.k`; wrap the `endswith` in its own parentheses.
- A t-statistic on a bounded target that never fails in a cell (no two-miss stack) is meaningless; report the counts.
