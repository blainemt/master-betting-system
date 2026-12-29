# CLA-669 scripts

All programs were run inline with `jq` (python3 needed approval in this runner and was not used). `S` = `/workspace/master-betting/research/claude_architect/reports`. Every input ends before Dec 27 (tracker starts Dec 3–26; NCAAB ends Dec 23).

## P1 join: `q669.jsonl` (27,844 rows)

`cat S/CLA-638_scripts/path.jsonl S/CLA-638_scripts/j638.jsonl | jq -n -c '<P1>' > S/CLA-669_scripts/q669.jsonl`

```
reduce inputs as $r ({P:{}, J:[]}; if ($r|has("aF")) then .P[$r.l] = $r else .J += [$r] end) | .P as $P | .J[] | select($P[.l] != null and .y != null) | $P[.l] as $p | select($p.aF != null and $p.bF != null and $p.aE != null and $p.bE != null) | {l, sp, se, sd, d, g, ent, y, tip: $p.tip, pF: ((($p.aF + $p.bF)/2)*1000|round/1000), pE: ((($p.aE + $p.bE)/2)*1000|round/1000), pL: ((($p.aL + $p.bL)/2)*1000|round/1000), aF: $p.aF, aE: $p.aE, aL: $p.aL, wF: $p.wF, wE: $p.wE, wL: $p.wL, ldF: $p.ldF, ldE: $p.ldE, ldL: $p.ldL, injF, injL}
```

Fields: F = first quote, E = last quote at least 180 min before the start, L = last pre-tip quote; widths in cents; ld = minutes before the start.

## P2 count replay: `p2_count_replay.tsv`

`jq -s -r '<P2>' S/CLA-669_scripts/q669.jsonl > S/CLA-669_scripts/p2_count_replay.tsv`

```
def r3: (. * 1000 | round) / 1000; def best($pf; $wf; $veto): map(select(.[$pf] >= 0.85 and 0.97 >= .[$pf] and 5 >= .[$wf] and ($veto == false or (.pL - .pF) > (0 - 0.02)))) | if length == 0 then null else (max_by(.[$pf]) | {p: .[$pf], y, pL}) end; def tk($G; $pf; $wf; $veto; $K): [$G[] | best($pf; $wf; $veto)] | map(select(. != null)) | sort_by(0 - .p) | .[0:$K]; def sc($T): {miss: ($T|map(1 - .y)|add), pm: ($T|map(1 - .p)|add), pmL: ($T|map(1 - .pL)|add), clean: (if ($T|map(.y)|min) == 1 then 1 else 0 end)}; . as $A | [("nba","nhl","ncaab","core","all") as $grp | ($A|map(select(($grp == "all") or ($grp == "core" and .sp != "ncaab") or (.sp == $grp)))) | group_by(.d)[] | .[0].d as $d | group_by(.g) as $G | (3,5,8,12,16) as $K | [tk($G; "pF"; "wF"; false; $K), tk($G; "pE"; "wE"; false; $K), tk($G; "pL"; "wL"; false; $K), tk($G; "pF"; "wF"; true; $K)] as $T4 | select(($T4|map(length)|min) == $K) | {grp: $grp, d: $d, K: $K, r: ($T4|map(sc(.)))}] | group_by(.grp + "|" + (.K|tostring))[] | length as $n | select($n >= 5) | .[0] as $h | (map(.r[2].miss - .r[0].miss)) as $x | ($x|add/$n) as $m | (map(.r[3].miss - .r[0].miss)) as $v | ($v|add/$n) as $mv | (map(.r[1].miss - .r[0].miss)) as $e | ($e|add/$n) as $me | [$h.grp, $h.K, $n, "S", (map(.r[0].clean)|add/$n|r3), (map(.r[0].miss)|add/$n|r3), (map(.r[0].pm)|add/$n|r3), "E", (map(.r[1].clean)|add/$n|r3), (map(.r[1].miss)|add/$n|r3), (map(.r[1].pm)|add/$n|r3), "L", (map(.r[2].clean)|add/$n|r3), (map(.r[2].miss)|add/$n|r3), (map(.r[2].pm)|add/$n|r3), "V", (map(.r[3].clean)|add/$n|r3), (map(.r[3].miss)|add/$n|r3), "dL", ($m|r3), (((($x|map((. - $m)*(. - $m))|add)/($n*($n - 1)))|sqrt)|r3), "dE", ($me|r3), (((($e|map((. - $me)*(. - $me))|add)/($n*($n - 1)))|sqrt)|r3), "dV", ($mv|r3), (((($v|map((. - $mv)*(. - $mv))|add)/($n*($n - 1)))|sqrt)|r3)] | @tsv
```

## P3 budget (first pass): `p3_swap_budget.tsv`

The BUD columns are correct; the K8 swap columns in this file are wrong (the `agg` def mapped over the caller instead of its argument) and are superseded by P3b. Budget body as in P7 with target 0.75 only.

## P3b swap decomposition: `p3b_swap.tsv`

```
def r3: (. * 1000 | round) / 1000; def best($pf; $wf): map(select(.[$pf] >= 0.85 and 0.97 >= .[$pf] and 5 >= .[$wf])) | if length == 0 then null else (max_by(.[$pf]) | {p: .[$pf], y, pL, pF, l, g}) end; def tk($G; $pf; $wf; $K): [$G[] | best($pf; $wf)] | map(select(. != null)) | sort_by(0 - .p) | .[0:$K]; def agg: length as $n | if $n == 0 then [0] else (map(.y - .pL)|add/$n) as $m | (group_by(.g) | map(map(.y - .pL - $m)|add)) as $c | [$n, (map(.y)|add/$n|r3), (map(.pF)|add/$n|r3), (map(.pL)|add/$n|r3), "seL", ((($c|map(. * .)|add)|sqrt)/$n|r3)] end; . as $A | ("nba","nhl","core","ncaab","all") as $grp | ($A|map(select(($grp == "all") or ($grp == "core" and .sp != "ncaab") or (.sp == $grp)))) | [group_by(.d)[] | group_by(.g) as $G | (tk($G; "pF"; "wF"; 8)) as $S | (tk($G; "pL"; "wL"; 8)) as $L | ($S|map(.l)) as $sl | ($L|map(.l)) as $ll | {so: ($S|map(. as $x | select(($ll|index($x.l)) == null))), lo: ($L|map(. as $x | select(($sl|index($x.l)) == null))), co: ($S|map(. as $x | select(($ll|index($x.l)) != null)))}] as $W | [$grp, "K8_Sonly", ($W|map(.so[])|agg[]), "K8_Lonly", ($W|map(.lo[])|agg[]), "common", ($W|map(.co[])|agg[])] | @tsv
```

## P4 last-mid calibration (printed, not saved)

```
def r3: (. * 1000 | round) / 1000; def st: length as $n | (map(.y - .pL)|add/$n) as $m | (group_by(.g) | map(map(.y - .pL - $m)|add)) as $c | [$n, ($c|length), (map(.pL)|add/$n|r3), (map(.y)|add/$n|r3), ($m|r3), ((($c|map(. * .)|add)|sqrt)/$n|r3)]; def bl: if 30 > .ldL then "a<30" elif 90 > .ldL then "b30-90" elif 240 > .ldL then "c90-240" else "d240+" end; def bm: if .pL - .pF >= 0.04 then "UP4" elif .pL - .pF >= 0.02 then "UP2" elif (0 - 0.02) >= .pL - .pF then "DN2" else "FL" end; def bp: if .pL >= 0.95 then "95+" elif .pL >= 0.90 then "90-95" else "85-90" end; map(select(.pL >= 0.85 and 0.97 >= .pL and 5 >= .wL)) as $U | ($U|group_by(.sp)[] | (["SP", .[0].sp] + st | @tsv), (group_by(bl)[] | (["LD", .[0].sp, (.[0]|bl)] + st) | @tsv), (group_by(bm)[] | (["MV", .[0].sp, (.[0]|bm)] + st) | @tsv), (group_by(bp)[] | (["PB", .[0].sp, (.[0]|bp)] + st) | @tsv))
```

Pick-mix check (which classes S and L pick at K = 8, all three sports):

```
def best($pf; $wf): map(select(.[$pf] >= 0.85 and 0.97 >= .[$pf] and 5 >= .[$wf])) | if length == 0 then null else (max_by(.[$pf]) | {p: .[$pf], y, pL, pF, sp, se, sd, ldL, l}) end; group_by(.d) | map(group_by(.g) as $G | {S: ([$G[] | best("pF"; "wF")] | map(select(. != null)) | sort_by(0 - .p) | .[0:8]), L: ([$G[] | best("pL"; "wL")] | map(select(. != null)) | sort_by(0 - .p) | .[0:8])}) | {S_mix: (map(.S[]) | group_by(.se + .sd) | map([.[0].se, .[0].sd, length, (map(.y)|add), (map(.p)|add/length)])), L_mix: (map(.L[]) | group_by(.se + .sd) | map([.[0].se, .[0].sd, length, (map(.y)|add), (map(.p)|add/length)])), L_lead: (map(.L[].ldL) | sort | [.[0], .[length/4|floor], .[length/2|floor], .[length*3/4|floor], .[length - 1]])}
```

## P5 Brier at F, E, L (printed)

```
def r3: (. * 1000 | round) / 1000; def st: length as $n | if $n == 0 then [0] else (map(.y - .pL)|add/$n) as $m | (group_by(.g) | map(map(.y - .pL - $m)|add)) as $c | [$n, ($c|length), (map(.pF)|add/$n|r3), (map(.pL)|add/$n|r3), (map(.y)|add/$n|r3), ($m|r3), ((($c|map(. * .)|add)|sqrt)/$n|r3), "brierF", (map((.pF - .y)*(.pF - .y))|add/$n*10000|round/10000), "brierE", (map((.pE - .y)*(.pE - .y))|add/$n*10000|round/10000), "brierL", (map((.pL - .y)*(.pL - .y))|add/$n*10000|round/10000)] end; map(select(.pF >= 0.85 and 0.97 >= .pF and 5 >= .wF)) | map(. + {h: (if .d >= "2026-12-14" then "H2" else "H1" end), fam: (.sp + "_" + (if (.se|test("SPREAD|TOTAL|GAME")) then "line" else "prop" end) + "_" + .sd)}) | (group_by(.fam)[] | (["FAM", .[0].fam, "all"] + st | @tsv), (group_by(.h)[] | (["FAM", .[0].fam, .[0].h] + st) | @tsv))
```

## P6 robustness and Dabble-16 veto: `p6_robust_dabble.tsv`

```
def r3: (. * 1000 | round) / 1000; def best($pf; $wf; $wmax; $nv): map(select(.[$pf] >= 0.85 and 0.97 >= .[$pf] and $wmax >= .[$wf] and ($nv == false or .sp != "ncaab" or (.pL - .pF) > (0 - 0.02)))) | if length == 0 then null else (max_by(.[$pf]) | {p: .[$pf], y}) end; def tk($G; $pf; $wf; $wmax; $nv; $K): [$G[] | best($pf; $wf; $wmax; $nv)] | map(select(. != null)) | sort_by(0 - .p) | .[0:$K]; def sc($T): {miss: ($T|map(1 - .y)|add), pm: ($T|map(1 - .p)|add), clean: (if ($T|map(.y)|min) == 1 then 1 else 0 end)}; def ms($i): map(.r[$i].miss)|add/length|r3; def cl($i): map(.r[$i].clean)|add/length|r3; def pm($i): map(.r[$i].pm)|add/length|r3; def dd($i; $j): length as $n | map(.r[$i].miss - .r[$j].miss) as $x | ($x|add/$n) as $m | [($m|r3), (((($x|map((. - $m)*(. - $m))|add)/($n*($n - 1)))|sqrt)|r3)]; . as $A | [("core","ncaab","all") as $grp | ($A|map(select(($grp == "all") or ($grp == "core" and .sp != "ncaab") or (.sp == $grp)))) | group_by(.d)[] | .[0].d as $d | group_by(.g) as $G | (5,8,12,16) as $K | [tk($G; "pF"; "wF"; 10; false; $K), tk($G; "pL"; "wL"; 5; false; $K), tk($G; "pL"; "wL"; 5; true; $K)] as $T | select(($T|map(length)|min) == $K) | {grp: $grp, K: $K, r: ($T|map(sc(.)))}] | group_by(.grp + "|" + (.K|tostring))[] | select(length >= 5) | [.[0].grp, .[0].K, length, "S10", cl(0), ms(0), pm(0), "L", cl(1), ms(1), pm(1), "LV", cl(2), ms(2), pm(2), "dL", dd(1; 0)[], "dLV_L", dd(2; 1)[]] | @tsv
```

## P7 budget rule with paired SE: `p7_budget_se.tsv`

```
def r3: (. * 1000 | round) / 1000; def best($pf; $wf): map(select(.[$pf] >= 0.85 and 0.97 >= .[$pf] and 5 >= .[$wf])) | if length == 0 then null else (max_by(.[$pf]) | {p: .[$pf], y}) end; def tk($G; $pf; $wf): [$G[] | best($pf; $wf)] | map(select(. != null)) | sort_by(0 - .p); def bud($T; $tgt): reduce $T[] as $x ({pr: 1, L: []}; if (.pr * $x.p) >= $tgt then .pr = .pr * $x.p | .L += [$x] else . end) | {n: (.L|length), pc: .pr, cl: (if (.L|length) > 0 and (.L|map(.y)|min) == 1 then 1 else 0 end), mi: (.L|map(1 - .y)|add // 0), pmi: (.L|map(1 - .p)|add // 0)}; def mse($x): ($x|length) as $n | ($x|add/$n) as $m | [($m|r3), (((($x|map((. - $m)*(. - $m))|add)/($n*($n - 1)))|sqrt)|r3)]; . as $A | ("nba","nhl","core") as $grp | (0.75, 0.60) as $tgt | ($A|map(select(($grp == "core" and .sp != "ncaab") or (.sp == $grp)))) | [group_by(.d)[] | group_by(.g) as $G | {S: bud(tk($G; "pF"; "wF"); $tgt), L: bud(tk($G; "pL"; "wL"); $tgt)}] as $D | [$grp, $tgt, ($D|length), "S_legs", ($D|map(.S.n)|add/length|r3), "S_clean_minus_pred", mse($D|map(.S.cl - .S.pc))[], "S_miss_minus_pred", mse($D|map(.S.mi - .S.pmi))[], "L_legs", ($D|map(.L.n)|add/length|r3), "L_clean_minus_pred", mse($D|map(.L.cl - .L.pc))[], "L_miss_minus_pred", mse($D|map(.L.mi - .L.pmi))[], "L_minus_S_clean", mse($D|map(.L.cl - .S.cl))[]] | @tsv
```

## P8 G3 lag test on NCAAB totals (printed)

`jq -s -r '<P8>' S/CLA-643_scripts/nc643.jsonl`

```
def r3: (. * 1000 | round) / 1000; def erf($x): ($x | if . < 0 then 0 - . else . end) as $a | (1 / (1 + 0.3275911 * $a)) as $t | (1 - ((((1.061405429 * $t - 1.453152027) * $t + 1.421413741) * $t - 0.284496736) * $t + 0.254829592) * $t * ((0 - $a * $a) | exp)) as $y | if $x < 0 then 0 - $y else $y end; def Phi($z): 0.5 * (1 + erf($z / 1.4142135623730951)); def st: length as $n | if $n == 0 then [0] else (map(.y - .lm)|add/$n) as $m | (group_by(.g) | map(map(.y - .lm - $m)|add)) as $c | [$n, ($c|length), (map(.lm)|add/$n|r3), (map(.y)|add/$n|r3), ($m|r3), ((($c|map(. * .)|add)|sqrt)/$n|r3)] end; map(select(.ok == true and .to != null and .tc != null and .tot != null and .y != null and .d < "2026-12-27")) | (group_by(.g)|map(.[0])|map((.tot - .tc)*(.tot - .tc))|add/length|sqrt) as $sd | map((1 - Phi((.k - 0.5 - .to)/$sd)) as $yo | (1 - Phi((.k - 0.5 - .tc)/$sd)) as $yc | (if .sd == "yes" then ($yc - $yo) else ($yo - $yc) end) as $ds | . + {ds: $ds, dk: (.lm - .fm), lag: ($ds - (.lm - .fm))}) | map(select(.lm >= 0.85 and 0.97 >= .lm and 0.05 >= .lw)) as $U | (["SD", ($sd|r3), "n", ($U|length)] | @tsv), ($U | group_by(if (0 - 0.02) >= .ds then "a_DS_AG" elif .ds >= 0.02 then "c_DS_UP" else "b_DS_FL" end)[] | (["DS", (if (0 - 0.02) >= .[0].ds then "a_DS_AG" elif .[0].ds >= 0.02 then "c_DS_UP" else "b_DS_FL" end)] + st) | @tsv), ($U | group_by(if (0 - 0.02) >= .ds and (0 - 0.02) >= .lag then "a_DROP_rule" elif (0 - 0.02) >= .ds then "b_AG_followed" elif .ds >= 0.02 and .lag >= 0.02 then "d_BOOST_rule" else "c_other" end)[] | (["G3", (.[0] | if (0 - 0.02) >= .ds and (0 - 0.02) >= .lag then "a_DROP_rule" elif (0 - 0.02) >= .ds then "b_AG_followed" elif .ds >= 0.02 and .lag >= 0.02 then "d_BOOST_rule" else "c_other" end)] + st) | @tsv), ($U | group_by(.sd)[] | .[0].sd as $s | (group_by(if (0 - 0.02) >= .ds and (0 - 0.02) >= .lag then "a_DROP" elif (0 - 0.02) >= .ds then "b_AGF" else "c_rest" end)[] | (["G3side", $s, (.[0] | if (0 - 0.02) >= .ds and (0 - 0.02) >= .lag then "a_DROP" elif (0 - 0.02) >= .ds then "b_AGF" else "c_rest" end)] + st) | @tsv))
```

## P9 NCAAB DN2 by class and half (printed)

```
def r3: (. * 1000 | round) / 1000; def st: length as $n | if $n == 0 then [0] else (map(.y - .pL)|add/$n) as $m | (group_by(.g) | map(map(.y - .pL - $m)|add)) as $c | [$n, ($c|length), (map(.pF)|add/$n|r3), (map(.pL)|add/$n|r3), (map(.y)|add/$n|r3), ($m|r3), ((($c|map(. * .)|add)|sqrt)/$n|r3)] end; map(select(.sp == "ncaab" and .pL >= 0.85 and 0.97 >= .pL and 5 >= .wL)) | map(. + {h: (if .d >= "2026-12-14" then "H2" else "H1" end), cl: ((.se | ltrimstr("KXNCAAMB")) + "_" + .sd), mv: (if (0 - 0.02) >= (.pL - .pF) then "DN2" else "notDN" end)}) | group_by(.cl)[] | .[0].cl as $c | group_by(.h)[] | .[0].h as $h | group_by(.mv)[] | (["NC", $c, $h, .[0].mv] + st) | @tsv
```

## P10 NCAAB DN2 pooled; news label change x move (printed)

```
def r3: (. * 1000 | round) / 1000; def st: length as $n | if $n == 0 then [0] else (map(.y - .pL)|add/$n) as $m | (group_by(.g) | map(map(.y - .pL - $m)|add)) as $c | [$n, ($c|length), (map(.pF)|add/$n|r3), (map(.pL)|add/$n|r3), (map(.y)|add/$n|r3), ($m|r3), ((($c|map(. * .)|add)|sqrt)/$n|r3)] end; map(select(.pL >= 0.85 and 0.97 >= .pL and 5 >= .wL)) | map(. + {h: (if .d >= "2026-12-14" then "H2" else "H1" end), mv: (if (0 - 0.02) >= (.pL - .pF) then "DN2" elif (.pL - .pF) >= 0.02 then "UP2" else "FL" end), nw: (if (.injF // "") != (.injL // "") then "NEWS" else "quiet" end)}) | (map(select(.sp == "ncaab" and .mv == "DN2")) | (["NCDN2", "all"] + st | @tsv), (group_by(.h)[] | (["NCDN2", .[0].h] + st) | @tsv)), (map(select(.sp == "ncaab" and .mv != "DN2")) | (["NCnotDN2", "all"] + st | @tsv)), (map(select(.sp != "ncaab")) | group_by(.sp + "|" + .nw + "|" + .mv)[] | (["NEWS", .[0].sp, .[0].nw, .[0].mv] + st) | @tsv), (map(select(.sp != "ncaab" and .nw == "NEWS")) | map([.injF, .injL]|tostring) | group_by(.) | map([.[0], length]) | tostring)
```

## Traps hit

- `["LD", .sp, (if … .ldL …)]` inside `group_by(...)[]` indexes the group array; take the label from `.[0]`.
- `cl: (.se | ltrimstr(…)) + "_" + .sd` inside an object fails to compile; wrap the whole value in parentheses.
- A helper `def agg($R)` that then calls `map(...)` maps over the caller, not `$R` (P3 swap columns wrong; P3b fixed with a zero-arg `def agg`).
