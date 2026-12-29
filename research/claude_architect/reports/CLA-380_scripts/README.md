# CLA-380 scripts: leg-selection rules for C. Simulation & Correlation

Written 2026-12-27 PT (from 20:48) by Claude Architect Worker 7. Read-only research. No SQLite database, `-wal`/`-shm` file, or production file was opened. No order or RFQ was sent. Nothing was committed.

**What ran:** every pass below is an inline single-line `jq` program, run from `research/claude_architect/reports/`. `python3 -c` was refused in this runner at the start of the session. The Python in the report (section 8) has **never been executed**.

**Inputs (all inherited extracts; none rebuilt here):**

| File | Rows | Use |
|---|---:|---|
| `../CLA-356_scripts/asof_slim.jsonl` | 18,607 | Tracked NBA/NHL prop legs Dec 3–26 with own **mid** `p`, ask `a`, outcome `y`, game `g`, player code `sub`, family, side `sd` |
| `../CLA-282_scripts/legs_keys.jsonl` | 14,598 | Placed Kalshi ticket-leg rows Oct 21 – Dec 26 (413 tickets by `tk`), ask, outcome, level, unit, team side |
| `../CLA-282_scripts/b_pairs.jsonl` | ~200k | Same-game placed-leg pairs with relation `rel` and orientation product `oo` |
| `../CLA-282_scripts/a_blocks.jsonl` | 4,273 | Ticket-game blocks with atoms (dir, side, gf, unit) and product of asks `pc` |

## Outputs

| File | Built by | Contents |
|---|---|---|
| `p2_mid_pair_rho.jsonl` | P2 | Mid-centered same-game pair correlations (phi scale) by sport × relation × direction pair, game-clustered SE, H1/H2 split at Dec 15 |
| `p7_block_flags.jsonl` | P7a | One row per block: `d, g, sport, y, pc, na`, flags `anti_PM`, `anti_PT`, `mix_same`, `stack` |
| `p9_pairs.jsonl` | P9a | 30,760 tracked pairs (same player, same ladder, NHL teammates) with mids, joint outcome `yy`, residual product `s`, weight `w` |
| `p9_wf_out.jsonl` | P9b | Walk-forward (test Dec 10–26) pair-joint Brier: independence `q0` vs correlation overlay `q1` |

## Programs (verbatim bodies)

P1 — mid coverage of placed legs:
```
cat CLA-356_scripts/asof_slim.jsonl CLA-282_scripts/legs_keys.jsonl | jq -n -c 'reduce inputs as $r ({a:{}, n:0, hit:0, sp:{}}; if ($r|has("sub")) then .a[$r.t+":"+$r.sd] = $r.p else .n += 1 | .sp[$r.sport] += 1 | (if .a[$r.m+":"+$r.s] != null then .hit += 1 | .sp[$r.sport+"_hit"] += 1 else . end) end) | {n, hit, sp}'
```
Golden: n 14,598, joined 3,730 (NBA 3,019 of 8,882; NHL 711 of 2,920).

P2 — mid-centered pair correlation, tracked legs at mid 0.80–0.99 (writes `p2_mid_pair_rho.jsonl`):
```
jq -s -c 'map(select(.p != null and .y != null and .p >= 0.80 and .p <= 0.99)) | (reduce .[] as $r ({}; .[$r.sp+"|"+$r.cl+"|"+$r.sd] += [$r.y - $r.p]) | map_values(add/length)) as $M | map(. + {e: (.y - .p - $M[.sp+"|"+.cl+"|"+.sd]), v: (.p*(1-.p)), tm: .sub[0:3], h: (if .d < "2026-12-15" then "H1" else "H2" end)}) | group_by(.g) | map(. as $L | [range(0; length) as $i | range($i+1; length) as $j | $L[$i] as $A | $L[$j] as $B | select($A.t != $B.t) | (if $A.sub == $B.sub then (if $A.fam == $B.fam then "ladder" else "same" end) elif $A.tm == $B.tm then "tm" else "opp" end) as $rel | (if $A.sd == $B.sd then $A.sd + $B.sd else "mix" end) as $al | {k: ($A.sp+"|"+$rel+"|"+$al), h: $A.h, s: ($A.e*$B.e), w: (($A.v*$B.v)|sqrt)}] | group_by(.k) | map({k: .[0].k, h: .[0].h, s: (map(.s)|add), w: (map(.w)|add), n: length})) | flatten | group_by(.k) | map(. as $G | (map(.s)|add) as $S | (map(.w)|add) as $W | ($S/$W) as $r | {k: $G[0].k, n: (map(.n)|add), G: length, r: ($r*1000|round/1000), se: (((map((.s - $r*.w) | . * .) | add) | sqrt) / $W * 1000 | round / 1000), H1: (map(select(.h=="H1")) | if length>0 then ((map(.s)|add)/(map(.w)|add)*1000|round/1000) else null end), H2: (map(select(.h=="H2")) | if length>0 then ((map(.s)|add)/(map(.w)|add)*1000|round/1000) else null end)}) | .[]' CLA-356_scripts/asof_slim.jsonl
```
Team is the first three letters of the player code; two-letter Kalshi team codes would be misread (none seen in NBA; NHL not audited).

P3 — stacked vs solo placed player legs, against mid and ask:
```
cat CLA-356_scripts/asof_slim.jsonl CLA-282_scripts/legs_keys.jsonl | jq -n -c 'reduce inputs as $r ({a:{}, L:[]}; if ($r|has("sub")) then .a[$r.t+":"+$r.sd] = $r.p else .L += [$r + {mid: .a[$r.m+":"+$r.s]}] end) | .L | map(select(.mid != null and .lvl=="P")) | group_by(.tk+"|"+.game+"|"+.unit) | map((length) as $n | map(. + {st: ($n >= 2)})) | flatten | group_by(.m+":"+.s) | map(.[0] + {st: (map(.st)|any)}) | map(. + {k: (.sport+"|"+.s+"|"+(if .st then "stack" else "solo" end))}) | group_by(.k) | map(. as $X | (group_by(.game) | map({e1: (map(.y - .mid)|add), e2: (map(.y - .a)|add), n: length})) as $C | (length) as $N | ((map(.y - .mid)|add)/$N) as $m1 | ((map(.y - .a)|add)/$N) as $m2 | {k: $X[0].k, n: $N, G: ($C|length), hit: ((map(.y)|add)/$N*1000|round/1000), mid: ((map(.mid)|add)/$N*1000|round/1000), ask: ((map(.a)|add)/$N*1000|round/1000), d_mid: ($m1*1000|round/1000), se_mid: (($C|map((.e1 - .n*$m1)|.*.)|add|sqrt)/$N*1000|round/1000), d_ask: ($m2*1000|round/1000), se_ask: (($C|map((.e2 - .n*$m2)|.*.)|add|sqrt)/$N*1000|round/1000), brier_mid: ((map((.y - .mid)|.*.)|add)/$N*10000|round/10000), brier_ask: ((map((.y - .a)|.*.)|add)/$N*10000|round/10000)}) | .[]'
```
A unique leg-side is "stack" if it ever sat on a ticket with another leg on the same player in the same game.

P6 — signed same-game player × game-leg correlation on placed legs (ask-centered within key and cell):
```
jq -s -c 'map(select(.rel=="PT" or .rel=="PM" or .rel=="PTT") | . + {k: (.sport+"|"+.rel+"|"+(if .oo > 0 then "aligned" else "anti" end))}) | (reduce .[] as $r ({}; .[$r.k+$r.ci] += [$r.ei] | .[$r.k+"#"+$r.cj] += [$r.ej]) | map_values(add/length)) as $M | map(. + {pr: ((.ei - $M[.k+.ci]) * (.ej - $M[.k+"#"+.cj]) * .oo)}) | group_by(.k) | map(. as $P | (group_by(.g) | map({s: (map(.pr)|add), w: (map(.vv)|add)})) as $C | ((map(.pr)|add)/(map(.vv)|add)) as $r | {k: $P[0].k, n: length, G: ($C|length), r_signed: ($r*1000|round/1000), se: ((($C | map((.s - $r*.w)|.*.) | add)|sqrt)/(map(.vv)|add)*1000|round/1000)}) | .[]' CLA-282_scripts/b_pairs.jsonl
```
`r_signed` is outcome correlation × orientation. For an `anti` pair the outcome correlation is `−r_signed`.

P7a — block flags (writes `p7_block_flags.jsonl`):
```
jq -c 'select(.pc != null) | . as $b | ($b.atoms) as $A | {d, g, sport, y, pc, na, anti_PM: ([$A[] as $x | $A[] as $z | select($x.gf=="P" and $z.gf=="M" and ($x.dir*$x.side*$z.dir*$z.side) < 0)] | length > 0), anti_PT: ([$A[] as $x | $A[] as $z | select($x.gf=="P" and $z.gf=="T" and ($x.dir*$z.dir) < 0)] | length > 0), mix_same: ([$A[] as $x | $A[] as $z | select($x.gf=="P" and $z.gf=="P" and $x.unit==$z.unit and $x.dir != $z.dir)] | length > 0), stack: ($A | map(select(.gf=="P")) | group_by(.unit) | map(length) | (max // 0) >= 2)}' CLA-282_scripts/a_blocks.jsonl
```

P7b — block hit vs product of asks by flag class and half (split 2026-12-11):
```
jq -s -c 'map(select(.na >= 2) | . + {f: (if .anti_PM or .anti_PT or .mix_same then "anti" elif .stack then "stack_aligned" else "clean" end), h: (if .d < "2026-12-11" then "H1" else "H2" end)}) | group_by(.f) | map(. as $X | [($X | map(. + {h: "ALL"})), ($X|map(select(.h=="H1"))), ($X|map(select(.h=="H2")))] | map(select(length>0) | . as $Y | (length) as $N | ((map(.y - .pc)|add)/$N) as $m | (group_by(.g) | map({e: (map(.y - .pc)|add), n: length})) as $C | {f: $Y[0].f, h: $Y[0].h, n: $N, G: ($C|length), hit: ((map(.y)|add)/$N*1000|round/1000), pc: ((map(.pc)|add)/$N*1000|round/1000), d: ($m*1000|round/1000), se: (($C|map((.e - .n*$m)|.*.)|add|sqrt)/$N*1000|round/1000), brier_pc: ((map((.y - .pc)|.*.)|add)/$N*10000|round/10000), brier_base: ((map(.y)|add/$N) as $b | (map((.y - $b)|.*.)|add)/$N*10000|round/10000)})) | flatten | .[]' CLA-380_scripts/p7_block_flags.jsonl
```
P7c (by sport × flag combination) is the same with `group_by(.sport + "|" + .f)`, `.f` = the joined list of PM/PT/MIX/STK flags, rows with n ≥ 15.

P8 — wave dispersion by slate date:
```
jq -s -c 'group_by(.d) | map(group_by(.tk) | map({y: (map(.y)|min), P: (reduce (unique_by(.m+":"+.s)|.[]) as $l (1; . * $l.a))}) | {K: length, W: (map(.y)|add), E: (map(.P)|add), V: (map(.P*(1-.P))|add), Pany_ind: (1 - (reduce .[] as $t (1; . * (1 - $t.P)))), any: (if (map(.y)|add) > 0 then 1 else 0 end)}) | {dates: length, tickets: (map(.K)|add), wins: (map(.W)|add), E: (map(.E)|add*100|round/100), D: ((map((.W - .E)|.*.)|add) / (map(.V)|add) * 100|round/100), dates_any: (map(.any)|add), E_dates_any_ind: (map(.Pany_ind)|add*100|round/100)}' CLA-282_scripts/legs_keys.jsonl
```
Golden: 47 dates, 452 ticket-date groups, 20 wins, E 29.82, D 0.93, 14 dates with a win vs 18.02 expected.

P9a — tracked dependent pairs (writes `p9_pairs.jsonl`):
```
jq -s -c 'map(select(.p != null and .y != null and .p >= 0.80 and .p <= 0.99)) | group_by(.g) | .[] | . as $L | range(0;length) as $i | range($i+1;length) as $j | $L[$i] as $A | $L[$j] as $B | select($A.t != $B.t) | (if $A.sub == $B.sub then (if $A.fam == $B.fam then "ladder" else "same" end) elif $A.sub[0:3] == $B.sub[0:3] then "tm" else "opp" end) as $rel | select($rel == "ladder" or $rel == "same" or ($rel == "tm" and $A.sp == "nhl")) | (if $A.sd == $B.sd then $A.sd + $B.sd else "mix" end) as $al | {d: $A.d, g: $A.g, k: ($A.sp+"|"+$rel+"|"+$al), pi: $A.p, pj: $B.p, yy: ($A.y*$B.y), s: (($A.y-$A.p)*($B.y-$B.p)), w: (($A.p*(1-$A.p)*$B.p*(1-$B.p))|sqrt)}' CLA-356_scripts/asof_slim.jsonl
```

P9b — walk-forward correlation overlay (rho from strictly earlier dates, shrink G/(G+10), test Dec 10–26):
```
jq -s -c 'group_by(.d) as $D | reduce range(0; $D|length) as $t ({acc:{}, out:[]}; . as $st | ($D[$t]) as $rows | .out += [$rows[] | . as $r | ($st.acc[$r.k] // {s:0,w:0,G:0}) as $c | (if $c.w > 0 then ($c.s/$c.w) * ($c.G/($c.G+10)) else 0 end) as $rho | ($r.pi*$r.pj) as $q0 | ([([$q0 + $rho*$r.w, 0] | max), ([$r.pi,$r.pj]|min)] | min) as $q1 | {d: $r.d, g: $r.g, k: $r.k, yy: $r.yy, q0: $q0, q1: $q1, rho: $rho}] | reduce ($rows|group_by(.k)|.[]) as $grp (.; .acc[$grp[0].k] = ((.acc[$grp[0].k] // {s:0,w:0,G:0}) | .s += ($grp|map(.s)|add) | .w += ($grp|map(.w)|add) | .G += ($grp|map(.g)|unique|length)))) | .out | map(select(.d >= "2026-12-10")) | group_by(.k) | map({k: .[0].k, n: length, G: (map(.g)|unique|length), rate: (map(.yy)|add/length*1000|round/1000), q0: (map(.q0)|add/length*1000|round/1000), q1: (map(.q1)|add/length*1000|round/1000), rho_last: (last.rho*1000|round/1000), b0: (map((.yy-.q0)|.*.)|add/length*100000|round/100000), b1: (map((.yy-.q1)|.*.)|add/length*100000|round/100000), gd: (group_by(.g) | map((map((.yy-.q1)|.*.)|add) - (map((.yy-.q0)|.*.)|add))) | {sum: add, se: ((map(.*.)|add) - ((add*add)/length) | if . > 0 then sqrt else 0 end)}}) | map(. + {z_gain: (if .gd.se > 0 then ((0 - .gd.sum)/.gd.se*100|round/100) else null end)} | del(.gd)) | .[]' CLA-380_scripts/p9_pairs.jsonl
```
Mid residuals in P9 are uncentered (mid is near-calibrated per CLA-103), so rho here includes any cell-level mid bias.

P10 — Dabble 16-leg beta-binomial miss-count table:
```
jq -c 'def lg($x): $x | lgamma; [0.965, 0.95, 0.93] | map(. as $p | [0.0001, 0.02, 0.0387, 0.06] | map(. as $r | ((1/$r) - 1) as $s | ($p*$s) as $a | ((1-$p)*$s) as $b | ([range(0;17)] | map(. as $k | (lg(17) - lg($k+1) - lg(17-$k)) + (lg($a+$k) + lg($b+16-$k) - lg($a+$b+16)) - (lg($a) + lg($b) - lg($a+$b)) | exp)) as $pm | {p: $p, rho: $r, VR: ((1 + 15*$r)*100|round/100), P16: ($pm[16]*1000|round/1000), P15: ($pm[15]*1000|round/1000), P_ge15: (($pm[15]+$pm[16])*1000|round/1000), P_le13: ($pm[0:14]|add*1000|round/1000)})) | flatten | .[]' <<< '{}'
```
Note: `lgamma` is a filter in jq (`x | lgamma`), not a one-argument function.

P11 — wave shared-leg effect on P(at least one win):
```
jq -c '[[5,0.80],[100,0.70],[250,0.60],[500,0.47],[1000,0.48]] | map(. as [$M,$R] | ($R/$M) as $P | [0.92, 0.96] | map(. as $q | [10, 30] | map(. as $K | {M: $M, P_ticket: ($P*10000|round/10000), q_shared: $q, K: $K, any_ind: ((1 - pow(1-$P; $K))*10000|round/10000), any_shared_all: (($q * (1 - pow(1 - $P/$q; $K)))*10000|round/10000), any_shared_third: (($q * (1 - pow(1 - $P/$q; ($K/3|floor))) * pow(1-$P; $K - ($K/3|floor)) + (1 - pow(1-$P; $K - ($K/3|floor))))*10000|round/10000)}))) | flatten | .[]' <<< '{}'
```
`any_shared_third` is approximate (it treats the two ticket groups as independent given the shared leg, which is exact for the unshared group).
