# CLA-807 scripts: pass 3 on CLA-765, live and sharp-market integration (same-player coupling, ticket probability, wave audit v3)

Claude Architect worker 6, 2026-12-28, 11:56 AM PT onward. Supports `../cla-807_implementation_prototype_follow_through_on_report_cla_765_li.md`.

## Rules followed
- No SQLite database, `-wal`/`-shm` file, network call, order or RFQ.
- No production file edited; no daemon restarted; no commit or push.
- Outcomes come only from placed legs on games Dec 3–26 (`CLA-765_scripts/l765.jsonl`, built from `CLA-650_scripts/j650.jsonl`) and from Dec 23–26 fills (`CLA-798_scripts/fills.jsonl`, filtered `sd <= 2026-12-26`). No Dec 27+ row was read for outcomes.
- Every number came from an inline one-line `jq` program, run with absolute paths and no `cd`.
- **`cla807_wave_gate.py` and `test_cla807_wave_gate.py` were NOT executed**, because python3 was refused in this runner. The jq stage WAS executed. The fixtures hold its input and output, and the tests assert parity with them.

`R` = `/workspace/master-betting/research/claude_architect/reports`.

| File | Rows / lines | What |
|---|---:|---|
| `pg807.jsonl` | 761 | One row per player-game (YES props, NCAAB excluded, graded, priced), contract-first per ticker. `legs` = all contracts; `fams` = safest rung per stat family (series with PROT stripped). |
| `pgbox807.jsonl` | 325 | NBA player-games with ≥ 2 families, joined to CLA-058 `pg2` box minutes (`bx`: min, b10, sd10, st). 195 joined; Dec 26 is absent from pg2. |
| `w3swap807.jsonl` | 91 | Every historical ticket with a same-player YES stack, with strict and loose W3 swap replays (candidate = placed contract on the same slate, same class and sport, a different entity, mid ≥ the extra's). |
| `stage_audit_v3.jq` | 1 | `cla807.wave_audit.v3` stage. It is the exact program last executed. |
| `wave_audit_v3_hist.jsonl` | 277 | v3 audit rows for every historical ticket (stage on all of `l765`). |
| `fixtures/audit_in.jsonl` | 2,849 | All `l765` legs of tickets whose slate (min `d`) ≤ 2026-12-11. That is 80 tickets on 8 slates, 1.3 MB. The Dec 21/23 option was 3.8 MB, so the smaller fallback was used. |
| `fixtures/audit_expected.jsonl` | 80 | Stage output on the fixture. **80/80 rows are byte-identical (`tojson`) to the same tickets in `wave_audit_v3_hist.jsonl`**, so the walk-forward shift on the fixture equals the full-history one. |
| `fixtures/live_cases.json` | 16 cases | Hand-built `live_leg_checks_v2` cases with expected decision and `p_leg`. |
| `cla807_wave_gate.py` | 462 | Stdlib port: `entity`, `family`, `side`, `prepare_legs` (pv, slate, price memory), `wf_class_shift`, `wave_audit_v3`, `live_leg_checks_v2`, `pair_coupling`, `build_player_games`. |
| `test_cla807_wave_gate.py` | 260 (30 tests) | Parsing, price memory, haircut-only, pair counts, W1E edges, live precedence fixes, fixture parity, plus optional full-history parity, `pair_coupling` (828/52/19.8/2.81) and pg807 parity. |
| `DESKCHECK_cla765.md` | 38 | 17 defects in the CLA-765 port. |

## Programs as run (verbatim) and outputs

### 1. pg807 build
```
jq -s -c 'map(select((.cls=="PROT_FLOOR_YES" or .cls=="STD_PROP_YES") and .sport!="ncaab" and .y!=null)) | map(. + {pv:(.p2 // .mid // .a)}) | map(select(.pv!=null)) | group_by(.tk) | map(sort_by(.T // 0) | .[0] + {nt:(map(.ticket)|unique|length)}) | map(. as $r | ($r.tk|split("-")) as $p | $r + {ent:($p[1]+"|"+($p[2]|sub("[0-9]+$";""))), ser:$p[0], fam:($p[0]|sub("PROT$";"")), rung:(($p[3]|tonumber?) // null)}) | group_by(.ent) | map({ent:.[0].ent, game:.[0].game, sport:.[0].sport, d:.[0].d, legs:map({tk, ser, fam, cls, pv, y, nt, rung}), fams:(group_by(.fam)|map(max_by(.pv)|{fam, ser, cls, pv, y, nt, tk}))}) | .[]' R/CLA-765_scripts/l765.jsonl > R/CLA-807_scripts/pg807.jsonl
```

### 2. Co-miss table (series vs family × four calibrations)
```
jq -s -c 'def pb2: . as $q | ($q|map(1-.)|reduce .[] as $x (1; .*$x)) as $p0 | (reduce range(0; $q|length) as $i (0; . + ($q[$i] * ([$q|to_entries[]|select(.key!=$i)|(1-.value)]|reduce .[] as $x (1; .*$x))))) as $p1 | (1-$p0-$p1); def bk: ((.pv*20)|floor/20|tostring); def clip: if . < 0.001 then 0.001 elif . > 0.999 then 0.999 else . end; . as $P | [$P[].legs[]] as $L | ($L|map(.pv - .y)|add/length) as $cg | (reduce ($L|group_by(.cls)[]) as $g ({}; .[$g[0].cls] = ($g|map(.pv - .y)|add/length))) as $CC | (reduce ($L|group_by(.cls+"|"+bk)[]) as $g ({}; .[$g[0].cls+"|"+($g[0]|bk)] = ((($g|map(.y)|add) + 20*($g|map(.pv)|add/length))/(($g|length)+20)))) as $BK | def ph($m): if $m=="price" then .pv elif $m=="global" then (.pv - $cg|clip) elif $m=="cls" then (.pv - $CC[.cls]|clip) else ($BK[.cls+"|"+bk]) end; def units($d): .legs | group_by(if $d=="ser" then .ser else .fam end) | map(max_by(.pv)); [ ["ser","fam"][] as $d | ["price","global","cls","bucket"][] as $m | [$P[] | . as $r | ($r|units($d)) as $u | select(($u|length) > 1) | {game:$r.game, sport:$r.sport, o:(if ($u|map(select(.y==0))|length) > 1 then 1 else 0 end), e:($u|map(1 - ph($m))|pb2)}] as $R | ($R|group_by(.game)|map({o:(map(.o)|add), e:(map(.e)|add)})) as $G | {def:$d, m:$m, pg:($R|length), games:($G|length), O:($R|map(.o)|add), E:(($R|map(.e)|add)*10|round/10), z:((($R|map(.o)|add) - ($R|map(.e)|add)) / ($G|map(pow(.o - .e;2))|add|sqrt)*100|round/100)} ] | {cg:$cg, CC:$CC, rows:.}' R/CLA-807_scripts/pg807.jsonl
```
Output:
```
{"cg":0.023741721854304627,"CC":{"PROT_FLOOR_YES":0.03319408740359894,"STD_PROP_YES":0.013695355191256836},"rows":[{"def":"ser","m":"price","pg":372,"games":74,"O":45,"E":19.2,"z":3.47},{"def":"ser","m":"global","pg":372,"games":74,"O":45,"E":25.4,"z":2.8},{"def":"ser","m":"cls","pg":372,"games":74,"O":45,"E":25.8,"z":2.77},{"def":"ser","m":"bucket","pg":372,"games":74,"O":45,"E":24.5,"z":2.94},{"def":"fam","m":"price","pg":352,"games":74,"O":37,"E":14.2,"z":3.46},{"def":"fam","m":"global","pg":352,"games":74,"O":37,"E":19,"z":2.9},{"def":"fam","m":"cls","pg":352,"games":74,"O":37,"E":19.5,"z":2.85},{"def":"fam","m":"bucket","pg":352,"games":74,"O":37,"E":18.4,"z":3}]}
```
(Note: the `z` expression is `(O − E) / sqrt(...) * 100 | round / 100`, so it multiplies only the quotient; the result is still z to 2 dp.)

### 3. Pair table (walk-forward class shift)
```
jq -s -c 'def clip: if . < 0.001 then 0.001 elif . > 0.999 then 0.999 else . end; def sn: sub("^KX(NBA|NFL|NHL)";""); . as $P | [$P[] | .d as $d | .legs[] | . + {d:$d}] as $L | ($P|map(.d)|unique) as $D | (reduce $D[] as $dd ({}; .[$dd] = (reduce ($L|map(select(.d < $dd))|group_by(.cls)[]) as $g ({}; .[$g[0].cls] = (($g|map(.pv - .y)|add)/(($g|length)+50)))))) as $WF | ($L|map(.pv - .y)|add/length) as $cg | [$P[] | . as $r | ($r.fams) as $u | select(($u|length) > 1) | range(0; $u|length) as $i | range($i+1; $u|length) as $j | ($u[$i]) as $a | ($u[$j]) as $b | {game:$r.game, d:$r.d, sport:$r.sport, pt:([($a.fam|sn),($b.fam|sn)]|sort|join("+")), both_prot:($a.cls=="PROT_FLOOR_YES" and $b.cls=="PROT_FLOOR_YES"), o:(if $a.y==0 and $b.y==0 then 1 else 0 end), e_g:((1-($a.pv - $cg|clip))*(1-($b.pv - $cg|clip))), e_wf:((1-($a.pv - ($WF[$r.d][$a.cls] // 0)|clip))*(1-($b.pv - ($WF[$r.d][$b.cls] // 0)|clip))), e_p:((1-$a.pv)*(1-$b.pv)), ma:(1-$a.y), mb:(1-$b.y)}] as $R | def agg: (group_by(.game)|map({o:(map(.o)|add), e:(map(.e_wf)|add)})) as $G | {pairs:length, games:($G|length), O:(map(.o)|add), Ewf:((map(.e_wf)|add)*10|round/10), Eg:((map(.e_g)|add)*10|round/10), Ep:((map(.e_p)|add)*10|round/10), ratio_wf:(((map(.o)|add)/(map(.e_wf)|add))*100|round/100), z_wf:((((map(.o)|add) - (map(.e_wf)|add)) / ($G|map(pow(.o - .e;2))|add|sqrt))*100|round/100)}; {all:($R|agg), early:($R|map(select(.d < "2026-12-16"))|agg), late:($R|map(select(.d >= "2026-12-16"))|agg), nba:($R|map(select(.sport=="nba"))|agg), nfl:($R|map(select(.sport=="nfl"))|agg), both_prot:($R|map(select(.both_prot))|agg), mixed:($R|map(select(.both_prot|not))|agg), with_pra:($R|map(select(.pt|test("PRA")))|agg), no_pra:($R|map(select(.pt|test("PRA")|not))|agg), by_pt:($R|group_by(.pt)|map(select(length > 14))|map({pt:.[0].pt} + agg))}' R/CLA-807_scripts/pg807.jsonl
```
Output (abridged to the headline cells; the by_pt rows are in the report):
```
all {pairs 828, games 74, O 52, Ewf 19.8, Eg 22, Ep 16.2, ratio_wf 2.62, z_wf 2.81}
early (<Dec 16) {95, 21, O 3, Ewf 1.9, z 0.66}   late {733, 53, O 49, Ewf 17.9, ratio 2.74, z 2.75}
nba {794, 68, 48, 18.5, z 2.64}   nfl {34, 6, 4, 1.4, z 1.06}
both_prot {485, 38, 33, 11.1, ratio 2.99, z 2.44}   mixed {343, 62, 19, 8.8, z 1.35}
with_pra {95, 19, 12, 2.6, z 2.21}   no_pra {733, 74, 40, 17.2, ratio 2.33, z 2.58}
by_pt: 3PT+AST 3/2.0; 3PT+PRA 4/0.6; 3PT+PTS 12/2.8 (z 2.32); 3PT+REB 3/2.9; AST+PRA 2/0.3; AST+PTS 7/2.1 (z 1.98); AST+REB 5/2.6; PRA+PTS 2/0.8; PRA+REB 4/0.9; PTS+REB 6/3.5; REC+RECYDS 3/0.6
```

### 4. pgbox807 join (NBA, Kalshi ticker ↔ CLA-058 pg2)
```
jq -c -n 'def nk: (split(" ") | map(select(test("^(Jr|Sr|II|III|IV)[.]?$")|not))) as $w | (($w[0][0:1]) + ($w[1:]|join(""))) | ascii_upcase | gsub("[^A-Z]";""); def km: {"GS":"GSW","NO":"NOP","NY":"NYK","SA":"SAS","UTAH":"UTA","WSH":"WAS"}[.] // .; def mo: {"10":"OCT","11":"NOV","12":"DEC"}[.]; reduce inputs as $r ({M:{},P:[]}; if ($r|has("fams")) then (if $r.sport=="nba" and ($r.fams|length) > 1 then .P += [$r] else . end) else .M[(($r.sd[2:4]) + ($r.sd[5:7]|mo) + ($r.sd[8:10])) + "|" + ($r.t|km) + ($r.nm|nk)] = {min:$r.min, b10:$r.b10, sd10:$r.sd10, st:$r.st} end) | .M as $M | [.P[] | . as $p | ($p.ent|split("|")) as $e | ($e[0][0:7] + "|" + $e[1]) as $k | $p + {bx:$M[$k]}] | map({ent, game, d, fams, bx}) | .[]' R/CLA-807_scripts/pg807.jsonl R/CLA-058_scripts/pg2.jsonl > R/CLA-807_scripts/pgbox807.jsonl
```

### 5. Minutes mechanism table
```
jq -s -c 'def pb2: . as $q | ($q|map(1-.)|reduce .[] as $x (1; .*$x)) as $p0 | (reduce range(0; $q|length) as $i (0; . + ($q[$i] * ([$q|to_entries[]|select(.key!=$i)|(1-.value)]|reduce .[] as $x (1; .*$x))))) as $p1 | (1-$p0-$p1); def clip: if . < 0.001 then 0.001 elif . > 0.999 then 0.999 else . end; def sb: if .bx==null then "nojoin" elif (.bx.min - .bx.b10) < -8 then "a_short_gt8" elif (.bx.min - .bx.b10) < -3 then "b_short_3_8" elif (.bx.min - .bx.b10) < 3 then "c_flat" else "d_over3" end; def vb: if .bx==null or .bx.b10==null or .bx.b10==0 then "nojoin" elif (.bx.sd10/.bx.b10) < 0.12 then "v1_low" elif (.bx.sd10/.bx.b10) < 0.2 then "v2_mid" else "v3_high" end; map(. + {o:(if (.fams|map(select(.y==0))|length) > 1 then 1 else 0 end), e:(.fams|map(1-(.pv - 0.03|clip))|pb2), m1:(if (.fams|map(select(.y==0))|length) > 0 then 1 else 0 end)}) as $R | def agg: {pg:length, O:(map(.o)|add), E:((map(.e)|add)*10|round/10), any_miss:(map(.m1)|add), comiss_given_miss:(((map(.o)|add) / ([(map(.m1)|add),1]|max))*100|round)}; {joined:($R|map(select(.bx!=null))|length), all:($R|agg), by_short:($R|group_by(sb)|map({b:(.[0]|sb)} + agg)), by_vol:($R|group_by(vb)|map({b:(.[0]|vb)} + agg))}' R/CLA-807_scripts/pgbox807.jsonl
```
Output:
```
{"joined":195,"all":{"pg":325,"O":33,"E":19.1,"any_miss":98,"comiss_given_miss":34},"by_short":[{"b":"a_short_gt8","pg":21,"O":9,"E":1.4,"any_miss":15,"comiss_given_miss":60},{"b":"b_short_3_8","pg":30,"O":4,"E":1.8,"any_miss":14,"comiss_given_miss":29},{"b":"c_flat","pg":89,"O":4,"E":5.5,"any_miss":21,"comiss_given_miss":19},{"b":"d_over3","pg":55,"O":2,"E":3.9,"any_miss":9,"comiss_given_miss":22},{"b":"nojoin","pg":130,"O":14,"E":6.4,"any_miss":39,"comiss_given_miss":36}],"by_vol":[{"b":"nojoin","pg":130,"O":14,"E":6.4,"any_miss":39,"comiss_given_miss":36},{"b":"v1_low","pg":66,"O":8,"E":4.8,"any_miss":21,"comiss_given_miss":38},{"b":"v2_mid","pg":91,"O":7,"E":5.2,"any_miss":24,"comiss_given_miss":29},{"b":"v3_high","pg":38,"O":4,"E":2.7,"any_miss":14,"comiss_given_miss":29}]}
```

### 6. w3swap807 build
```
jq -s -c 'map(. + {pv:(.p2 // .mid // .a)}) | group_by(.ticket) | map((map(.d)|min) as $s | ([.[]|.T|select(.!=null)]|min) as $tt | map(. + {slate:$s, tT:$tt})) | flatten | map(. + {ent:(if (.cls|test("PROP|PROT")) then ((.tk|split("-")) as $p | ($p[1]+"|"+($p[2]|sub("[0-9]+$";"")))) else .tk end), yp:(.cls=="PROT_FLOOR_YES" or .cls=="STD_PROP_YES")}) | . as $A | ($A | map(select(.yp and .pv!=null and .sport!="ncaab")) | group_by(.slate+"|"+.tk) | map((min_by(.T // 9000000000)) + {nt:(map(.ticket)|unique|length)}) | group_by(.slate+"|"+.cls) | reduce .[] as $g ({}; .[$g[0].slate+"|"+$g[0].cls] = ($g|map({tk, ent, sport, pv, y, T, nt})))) as $C | $A | group_by(.ticket) | map(. as $t | ($t|map(.ent)|unique) as $ents | ($t|map(select(.yp and .sport!="ncaab"))|group_by(.ent)|map(select(length > 1))) as $st | select(($st|length) > 0) | ($st|map(sort_by(0 - (.pv // 0))|.[1:])|flatten) as $X | def sw($strict): (reduce $X[] as $x ({used:$ents, out:[]}; . as $acc | ([$C[$t[0].slate+"|"+$x.cls][]? | select(.sport==$x.sport and (.ent as $e | $acc.used|index([$e])|not) and .pv >= ($x.pv // 0) and (($strict|not) or ((.T // 9000000000) <= ($t[0].tT // 0))))] | sort_by(0 - .pv, .nt, .tk) | first) as $c | .out += [{x:$x.tk, xcls:$x.cls, xpv:$x.pv, xy:$x.y, c:($c.tk // null), cpv:($c.pv // null), cy:($c.y // null), cnt:($c.nt // null)}] | if $c then .used += [$c.ent] else . end)) | .out; {ticket:$t[0].ticket, tag:$t[0].tag, slate:$t[0].slate, n:($t|length), tT:$t[0].tT, won:(if all($t[]; .y==1) then 1 else 0 end), nx:($X|length), xmiss:($X|map(select(.y==0))|length), rest_hit:([$t[]|select(.tk as $k | $X|map(.tk)|index([$k])|not)]|all(.y==1)), sw_strict:sw(true), sw_loose:sw(false)}) | .[]' R/CLA-765_scripts/l765.jsonl > R/CLA-807_scripts/w3swap807.jsonl
```

### 7. w3swap summary
```
jq -s -c 'def legagg(f): [.[] | .[f][]] as $S | {extras:($S|length), xhit:($S|map(.xy)|add), xpv:(($S|map(.xpv)|add/length)*1000|round/1000), resolved:($S|map(select(.c!=null))|length), r_xhit:($S|map(select(.c!=null)|.xy)|add), r_xpv:(($S|map(select(.c!=null)|.xpv)|add/([($S|map(select(.c!=null))|length),1]|max))*1000|round/1000), r_chit:($S|map(select(.c!=null)|.cy)|add), r_cpv:(($S|map(select(.c!=null)|.cpv)|add/([($S|map(select(.c!=null))|length),1]|max))*1000|round/1000), cand_nt_med:($S|map(select(.c!=null)|.cnt)|sort|.[length/2|floor])}; def tix(f): {tickets:length, won:(map(.won)|add), rest_hit:(map(select(.rest_hit))|length), rest_hit_xmiss:(map(select(.rest_hit and .xmiss > 0))|length), cf_win_full:(map(select(.rest_hit and (.[f]|all(.c!=null and .cy==1))))|length), cf_win_dropok:(map(select(.rest_hit and (.[f]|all(.c==null or .cy==1))))|length), cf_lose_from_win:(map(select(.won==1 and (.[f]|any(.c!=null and .cy==0))))|length), all_resolved:(map(select(.[f]|all(.c!=null)))|length)}; {strict:(legagg("sw_strict") + tix("sw_strict")), loose:(legagg("sw_loose") + tix("sw_loose")), slates:(map(.slate)|unique|length), withT:(map(select(.tT!=null))|length)}' R/CLA-807_scripts/w3swap807.jsonl
```
Output:
```
{"strict":{"extras":669,"xhit":524,"xpv":0.701,"resolved":399,"r_xhit":312,"r_xpv":0.678,"r_chit":364,"r_cpv":0.919,"cand_nt_med":3,"tickets":91,"won":0,"rest_hit":0,"rest_hit_xmiss":0,"cf_win_full":0,"cf_win_dropok":0,"cf_lose_from_win":0,"all_resolved":54},"loose":{"extras":669,"xhit":524,"xpv":0.701,"resolved":499,"r_xhit":385,"r_xpv":0.708,"r_chit":463,"r_cpv":0.93,"cand_nt_med":2,"tickets":91,"won":0,"rest_hit":0,"rest_hit_xmiss":0,"cf_win_full":0,"cf_win_dropok":0,"cf_lose_from_win":0,"all_resolved":69},"slates":10,"withT":88}
```

### 8. Same-player both-hit by side pairing (YY / NY / NN)
```
jq -s -c 'def clip: if . < 0.001 then 0.001 elif . > 0.999 then 0.999 else . end; map(. + {pv:(.p2 // .mid // .a)}) | map(select(.pv!=null and .y!=null and .sport!="ncaab" and (.cls=="PROT_FLOOR_YES" or .cls=="STD_PROP_YES" or .cls=="PROP_CEILING_NO"))) | group_by(.tk) | map(sort_by(.T // 0)|.[0]) | map(. as $r | ($r.tk|split("-")) as $p | $r + {ent:($p[1]+"|"+($p[2]|sub("[0-9]+$";""))), fam:($p[0]|sub("PROT$";"")), side:(if .cls=="PROP_CEILING_NO" then "N" else "Y" end)}) | . as $L | ($L|group_by(.cls)|reduce .[] as $g ({}; .[$g[0].cls] = ($g|map(.pv - .y)|add/length))) as $CC | [ $L | group_by(.ent)[] | . as $g | (group_by(.fam+.side)|map(max_by(.pv))) as $u | range(0; $u|length) as $i | range($i+1; $u|length) as $j | ($u[$i]) as $a | ($u[$j]) as $b | select($a.fam != $b.fam or $a.side != $b.side) | {game:$a.game, typ:([$a.side,$b.side]|sort|join("")), samefam:($a.fam==$b.fam), hh:(if $a.y==1 and $b.y==1 then 1 else 0 end), ha:$a.y, hb:$b.y, ea:($a.pv - $CC[$a.cls]|clip), eb:($b.pv - $CC[$b.cls]|clip), pa:$a.pv, pb:$b.pv} ] as $R | def agg: (group_by(.game)|map({o:(map(.hh)|add), e:(map(.ea*.eb)|add)})) as $G | {pairs:length, games:($G|length), both_hit:(map(.hh)|add), exp_cal:((map(.ea*.eb)|add)*10|round/10), exp_price:((map(.pa*.pb)|add)*10|round/10), exp_obs_marg:((map(.ha)|add)*(map(.hb)|add)/length*10|round/10), lift_pp_cal:((((map(.hh)|add) - (map(.ea*.eb)|add))/length)*1000|round/10), z:((((map(.hh)|add) - (map(.ea*.eb)|add)) / ($G|map(pow(.o - .e;2))|add|sqrt))*100|round/100)}; {CC:$CC, YY:($R|map(select(.typ=="YY"))|agg), NY:($R|map(select(.typ=="NY" and (.samefam|not)))|agg), NY_samefam:($R|map(select(.typ=="NY" and .samefam))|agg), NN:($R|map(select(.typ=="NN"))|agg)}' R/CLA-765_scripts/l765.jsonl
```
Output:
```
{"CC":{"PROP_CEILING_NO":-0.023710217755443852,"PROT_FLOOR_YES":0.03319408740359894,"STD_PROP_YES":0.01369535519125686},"YY":{"pairs":828,"games":74,"both_hit":612,"exp_cal":582,"exp_price":619.2,"exp_obs_marg":581.6,"lift_pp_cal":3.6,"z":1.27},"NY":{"pairs":1169,"games":91,"both_hit":880,"exp_cal":888.8,"exp_price":889.8,"exp_obs_marg":889.1,"lift_pp_cal":-0.7,"z":-0.35},"NY_samefam":{"pairs":292,"games":74,"both_hit":215,"exp_cal":221.2,"exp_price":221.9,"exp_obs_marg":219.5,"lift_pp_cal":-2.1,"z":-0.82},"NN":{"pairs":1095,"games":108,"both_hit":901,"exp_cal":891.9,"exp_price":846,"exp_obs_marg":891.4,"lift_pp_cal":0.8,"z":0.41}}
```

### 9. Fill efficiency by leg count × stack (fills ≤ Dec 26)
The first attempt failed to compile (misplaced paren before `as $L`). As run:
```
jq -s -c 'map(select(.sd <= "2026-12-26" and .stake > 0 and .payout != null)) | map(. as $f | ($f.legs|map(. + {e:((.t|split("-")) as $p | if ($p|length) > 2 then ($p[1]+"|"+($p[2]|sub("[0-9]+$";""))) else .t end)}) | map(. + {pl:((.e|split("|")[1] // "")|length > 4)})) as $L | ($L|map(.a)|reduce .[] as $x (1; . * ($x // 1))) as $ap | {sd:$f.sd, tag:$f.tag, n:($L|length), eff:(($f.payout/$f.stake)*$ap), yy:([$L[]|select(.pl and .s=="yes")]|group_by(.e)|map(length*(length-1)/2)|add // 0), sg:($L|group_by(.e|split("|")[0])|map(length*(length-1)/2)|add // 0)}) | map(. + {nb:(if .n < 20 then "a<20" elif .n < 50 then "b20-49" elif .n < 100 then "c50-99" else "d100+" end), hy:(.yy > 0)}) | group_by(.nb + (.hy|tostring)) | map({nb:.[0].nb, stack:.[0].hy, fills:length, eff_med:(map(.eff)|sort|.[length/2|floor]*1000|round/1000), eff_mean:((map(.eff)|add/length)*1000|round/1000), yy_mean:((map(.yy)|add/length)*10|round/10), sg_mean:((map(.sg)|add/length)|round)})' R/CLA-798_scripts/fills.jsonl
```
Output:
```
[{"nb":"a<20","stack":false,"fills":9,"eff_med":0.977,"eff_mean":0.956,"yy_mean":0,"sg_mean":17},{"nb":"a<20","stack":true,"fills":2,"eff_med":0.567,"eff_mean":0.473,"yy_mean":1.5,"sg_mean":34},{"nb":"b20-49","stack":false,"fills":32,"eff_med":0.824,"eff_mean":0.762,"yy_mean":0,"sg_mean":96},{"nb":"b20-49","stack":true,"fills":13,"eff_med":0.379,"eff_mean":2.539,"yy_mean":4.4,"sg_mean":140},{"nb":"c50-99","stack":false,"fills":9,"eff_med":0.557,"eff_mean":0.616,"yy_mean":0,"sg_mean":264},{"nb":"c50-99","stack":true,"fills":7,"eff_med":0.457,"eff_mean":0.534,"yy_mean":29.9,"sg_mean":582},{"nb":"d100+","stack":true,"fills":3,"eff_med":0.562,"eff_mean":0.448,"yy_mean":35.7,"sg_mean":731}]
```

### 10. OLS of log fill efficiency, slate-clustered SE (3 clusters, so the SEs are unreliable)
```
jq -s -c 'def inv: . as $A | ($A|length) as $n | reduce range(0;$n) as $i ([range(0;$n) as $r | $A[$r] + [range(0;$n) as $c | if $c==$r then 1 else 0 end]]; . as $M | ($M[$i][$i]) as $pv | ($M[$i]|map(./$pv)) as $ri | [range(0;$n) as $r | if $r==$i then $ri else ($M[$r][$i]) as $f | [range(0; 2*$n) as $c | $M[$r][$c] - $f*$ri[$c]] end]) | map(.[$n:]); map(select(.sd <= "2026-12-26" and .stake > 0 and .payout != null and .payout > 0)) | map(. as $f | ($f.legs|map(. + {e:((.t|split("-")) as $p | if ($p|length) > 2 then ($p[1]+"|"+($p[2]|sub("[0-9]+$";""))) else .t end)}) | map(. + {pl:((.e|split("|")[1] // "")|length > 4)})) as $L | ($L|map(.a)|reduce .[] as $x (1; . * ($x // 1))) as $ap | {sd:$f.sd, n:($L|length), le:((($f.payout/$f.stake)*$ap)|log), yy:([$L[]|select(.pl and .s=="yes")]|group_by(.e)|map(length*(length-1)/2)|add // 0), sg:($L|group_by(.e|split("|")[0])|map(length*(length-1)/2)|add // 0), nprot:($L|map(select(.t|split("-")[0]|test("PROT")))|length)}) | map(select(.le != null)) | . as $R | [$R[] | [1, (.n|log), (.sg/.n), (if .yy > 0 then 1 else 0 end), (.nprot/.n)]] as $X | ($R|map(.le)) as $y | ($X[0]|length) as $k | [range(0;$k) as $a | [range(0;$k) as $b | ($X|map(.[$a]*.[$b])|add)]] as $XtX | ($XtX|inv) as $Ai | [range(0;$k) as $a | ([range(0;$X|length) as $r | $X[$r][$a]*$y[$r]]|add)] as $Xty | [range(0;$k) as $a | ([range(0;$k) as $b | $Ai[$a][$b]*$Xty[$b]]|add)] as $bh | [range(0;$X|length) as $r | $y[$r] - ([range(0;$k) as $a | $X[$r][$a]*$bh[$a]]|add)] as $e | ($R|map(.sd)|unique) as $D | [ $D[] as $d | [range(0;$k) as $a | ([range(0;$X|length) as $r | select($R[$r].sd==$d) | $X[$r][$a]*$e[$r]]|add)] ] as $S | [range(0;$k) as $a | [range(0;$k) as $b | ($S|map(.[$a]*.[$b])|add)]] as $Mm | [range(0;$k) as $a | ([range(0;$k) as $b | ([range(0;$k) as $c | $Ai[$a][$c]*$Mm[$c][$b]]|add) * $Ai[$b][$a]]|add)] as $V | {nfills:($R|length), slates:($D|length), names:["int","log_n","sg_per_leg","has_yy","prot_share"], b:($bh|map(.*1000|round/1000)), se_slate:($V|map(sqrt*1000|round/1000))}' R/CLA-798_scripts/fills.jsonl
```
Output: `{"nfills":75,"slates":3,"names":["int","log_n","sg_per_leg","has_yy","prot_share"],"b":[-0.14,0.031,-0.093,-0.157,-0.196],"se_slate":[0.365,0.134,0.037,0.402,0.326]}`

### 11. OLS with HC0 (per-fill) SE, adding yy_per_leg
This is the same as §10 except: rows carry `mt` instead of `sd`; there is no `select(.le != null)`; the regressors are `[1, (.n|log), (.sg/.n), (if .yy > 0 then 1 else 0 end), (.nprot/.n), ((.yy/.n))]`; and the meat is `[range(0;$k) as $a | [range(0;$k) as $b | ([range(0;$X|length) as $r | $X[$r][$a]*$X[$r][$b]*$e[$r]*$e[$r]]|add)]]`. Full program as run:
```
jq -s -c 'def inv: . as $A | ($A|length) as $n | reduce range(0;$n) as $i ([range(0;$n) as $r | $A[$r] + [range(0;$n) as $c | if $c==$r then 1 else 0 end]]; . as $M | ($M[$i][$i]) as $pv | ($M[$i]|map(./$pv)) as $ri | [range(0;$n) as $r | if $r==$i then $ri else ($M[$r][$i]) as $f | [range(0; 2*$n) as $c | $M[$r][$c] - $f*$ri[$c]] end]) | map(.[$n:]); map(select(.sd <= "2026-12-26" and .stake > 0 and .payout != null and .payout > 0)) | map(. as $f | ($f.legs|map(. + {e:((.t|split("-")) as $p | if ($p|length) > 2 then ($p[1]+"|"+($p[2]|sub("[0-9]+$";""))) else .t end)}) | map(. + {pl:((.e|split("|")[1] // "")|length > 4)})) as $L | ($L|map(.a)|reduce .[] as $x (1; . * ($x // 1))) as $ap | {mt:$f.mt, n:($L|length), le:((($f.payout/$f.stake)*$ap)|log), yy:([$L[]|select(.pl and .s=="yes")]|group_by(.e)|map(length*(length-1)/2)|add // 0), sg:($L|group_by(.e|split("|")[0])|map(length*(length-1)/2)|add // 0), nprot:($L|map(select(.t|split("-")[0]|test("PROT")))|length)}) | . as $R | [$R[] | [1, (.n|log), (.sg/.n), (if .yy > 0 then 1 else 0 end), (.nprot/.n), ((.yy/.n))]] as $X | ($R|map(.le)) as $y | ($X[0]|length) as $k | [range(0;$k) as $a | [range(0;$k) as $b | ($X|map(.[$a]*.[$b])|add)]] as $XtX | ($XtX|inv) as $Ai | [range(0;$k) as $a | ([range(0;$X|length) as $r | $X[$r][$a]*$y[$r]]|add)] as $Xty | [range(0;$k) as $a | ([range(0;$k) as $b | $Ai[$a][$b]*$Xty[$b]]|add)] as $bh | [range(0;$X|length) as $r | $y[$r] - ([range(0;$k) as $a | $X[$r][$a]*$bh[$a]]|add)] as $e | [range(0;$k) as $a | [range(0;$k) as $b | ([range(0;$X|length) as $r | $X[$r][$a]*$X[$r][$b]*$e[$r]*$e[$r]]|add)]] as $Mm | [range(0;$k) as $a | ([range(0;$k) as $b | ([range(0;$k) as $c | $Ai[$a][$c]*$Mm[$c][$b]]|add) * $Ai[$b][$a]]|add)] as $V | {nfills:($R|length), stacked:($R|map(select(.yy > 0))|length), names:["int","log_n","sg_per_leg","has_yy","prot_share","yy_per_leg"], b:($bh|map(.*1000|round/1000)), se_hc0:($V|map(sqrt*1000|round/1000))}' R/CLA-798_scripts/fills.jsonl
```
Output: `{"nfills":75,"stacked":25,"names":["int","log_n","sg_per_leg","has_yy","prot_share","yy_per_leg"],"b":[-0.205,0.023,-0.076,0.07,0.042,-1.45],"se_hc0":[0.279,0.096,0.026,0.37,0.244,0.827]}`

### 12. Stage run on all history
`jq -s -c '<body of stage_audit_v3.jq>' R/CLA-765_scripts/l765.jsonl > R/CLA-807_scripts/wave_audit_v3_hist.jsonl`. Fixture: the same body on `fixtures/audit_in.jsonl` → `fixtures/audit_expected.jsonl`.

The first executed version differed in two ways: `n_yy_pairs` was `.ny*(.ny-1)/2` (it printed `-0` when ny = 0), and it had a signed-shift `p_ticket_cal` with `p_ticket_cop`. Its summaries were:
- Σ p_mid 4.70, Σ p_pm 4.52, **Σ p_cal 7.95**, Σ p_cop 8.00 against 4 wins (3 of the 4 winners have null p).
- By leg count: 25+ legs gave Σ p_mid 1.06 and Σ p_cal 3.41 against 0 wins.

This is why the shipped stage uses the haircut-only `p_ticket_hc`.

### 13. Summaries on the final stage
```
jq -s -c 'def pois0($l): ($l|-.|exp); {rows:length, dec:(group_by(.decision)|map([.[0].decision, length, (map(.y_ticket)|add)])), yy_t:(map(select(.n_yy_pairs > 0))|length), yy_pairs:(map(.n_yy_pairs)|add), opp_t:(map(select(.n_opp_pairs > 0))|length), nn:(map(select(.p_ticket_mid != null)) | {t:length, won:(map(.y_ticket)|add), s_mid:((map(.p_ticket_mid)|add)*100|round/100), s_pm:((map(.p_ticket_pm)|add)*100|round/100), s_hc:((map(.p_ticket_hc)|add)*100|round/100), s_diag:((map(.p_ticket_pair_diag)|add)*100|round/100)}), long12:(map(select(.p_ticket_mid != null and .n_legs >= 12)) | {t:length, won:(map(.y_ticket)|add), s_mid:((map(.p_ticket_mid)|add)*100|round/100), s_pm:((map(.p_ticket_pm)|add)*100|round/100), s_hc:((map(.p_ticket_hc)|add)*100|round/100), p0_mid:(pois0(map(.p_ticket_mid)|add)*1000|round/1000), p0_hc:(pois0(map(.p_ticket_hc)|add)*1000|round/1000)})}' R/CLA-807_scripts/wave_audit_v3_hist.jsonl
```
Output:
```
{"rows":277,"dec":[["DIVERSIFY_W1E",113,4],["OK",60,0],["REBUILD_R96",104,0]],"yy_t":91,"yy_pairs":868,"opp_t":41,"nn":{"t":232,"won":1,"s_mid":4.7,"s_pm":4.52,"s_hc":4.11,"s_diag":4.14},"long12":{"t":227,"won":0,"s_mid":2.58,"s_pm":2.48,"s_hc":2.16,"p0_mid":0.076,"p0_hc":0.115}}
```
Fixture check: `{"n":80,"dec":[["DIVERSIFY_W1E",48],["OK",32]],"yy":25,"opp":0,"pmcut":175}`. Joined by ticket to the history file: 80 pairs, 80 identical.

## Defects found in the main-thread stage and passes (packaging fork)

1. **Stage contract-first.** The walk-forward shift table `$CF` takes the first row per ticker in slate|ticker-sorted order, not the earliest-timed placement. A re-buy's price can stand in for the contract. Small effect, but the "first placement" in the brief is not what the code does. The port mirrors it for parity.
2. **Stage `y_ticket`.** It is 0 when any leg has null y, so on unsettled shadow tickets it reads as a loss. History has 0 null-y legs, so there is no impact there. For shadow use, emit null before settlement (spec change; the port mirrors jq).
3. **Dead notes on history.** `n_nested`, `n_band` and `r96_change` (R96 triggered only by price memory) are all 0 on 277 tickets. NESTED and BAND never fire within a ticket, and L4 never pushed a \*PROT under 96¢ on its own.
4. **Diagnostic field raises p.** `p_ticket_pair_diag` raises p (κ_YY 1.0515 > 1), and κ comes from the in-sample pass §8. It must never feed a decision.
5. **pg807 contract-first.** It uses `sort_by(.T // 0)`, so untimed placements (mostly Dec 26) sort first and win over the earliest timed one.
6. **Pass §8 calibration.** It uses in-sample class shifts `$CC`, not walk-forward. `exp_obs_marg` is Σha·Σhb/n (pooled marginals), not a pairwise expectation. Its z uses the calibrated expectation, so marginal miscalibration mixes into the coupling z (1.27 there against 2.81 for joint misses in §3).
7. **Pass §5 shift and join.** It uses a fixed 0.03 shift, not walk-forward. 130 of 325 player-games are unjoined (Dec 26 is missing from pg2, plus name/team mismatches). The minutes split is post-game (it explains the mechanism; it is not a selector).
8. **w3swap candidates.** It picks the highest-mid candidate, not the closest at or above the extra (mean 0.92 against 0.68), so it is not multiplier-neutral. Strict mode drops every untimed ticket (`tT // 0`). The candidate pool is placed contracts only.
9. **Fill-efficiency passes.** `Π (a // 1)` treats a null ask as 1 and inflates eff. §10 clusters on 3 slates, so its SEs are not usable. In §11, `has_yy` and `yy_per_leg` are collinear. The 20–49 stacked bucket has an outlier (eff_mean 2.539 against median 0.379).
10. **§2 z expression precedence.** `(O − E) / sqrt * 100 | round / 100` happens to give z to 2 dp, so the numbers are right; noted only for anyone copying it.
