# CLA-321 scripts: yards before contact, leg-selection rules

Written 2026-12-27 (PT). Research only. Report: `../cla-321_leg_selection_rules_yards_before_contact.md`.

Every number in the report came from the single-line `jq` programs below. Python and DuckDB were refused in this runner, so `rush_leg_rules.py` and `test_rush_leg_rules.py` were **never executed**. No database was opened. No result for a game played on or after 2026-12-27 was read: the Week 16 feed is pre-game data only.

`R/` stands for `/workspace/master-betting/research/claude_architect/reports/` and `D/` for `R/CLA-321_scripts/`. Shell variables are refused in the runner, so type the paths in full. `jq -f` is refused too: paste a program body inline.

## What ran and what did not

| Piece | Ran? |
|---|---|
| P0, A1, A2, D, OLS, TAIL, RE, RB, XT, AR, L1, L2 (analysis) | Yes |
| S1 leg tagger, S2 ticket audit (`s1_leg_tagger.jq`, `s2_ticket_audit.jq`) | Yes, on real inputs and on the fixtures |
| Re-run and byte comparison: D, OLS, RE, S1, S2 | Yes, all identical (see Verification) |
| A1, A2, TAIL, RB, XT, AR, L1, L2 as written in this file | Transcribed from the session; not re-run from this text |
| `rush_leg_rules.py`, `test_rush_leg_rules.py` | **No.** Never executed |
| Exact yards before contact (PFR weekly advanced rushing) | **No.** Not in the repo. Everything uses stand-ins |

## Inputs (read-only)

- `R/CLA-081_scripts/preds.jsonl`: walk-forward rushing rung probabilities (`kind == "p"`, `mk == "ry"`), rungs `ks` = 25, 40, 50, 60, 75, 100, 125, model `p2`, outcomes `y`, context `f.fav` (spread from the back's side, positive = favoured), `f.tot`, `f.vol4`.
- `R/CLA-226_scripts/wk_rb_2020_2026.jsonl`: weekly RB/FB rows (`car, ry, fd, r10, r20`) for the efficiency stand-in.
- `R/CLA-226_scripts/ref_pl_pbp26.jsonl`: 2026 play-level as-of stuff rate (`pl_stuff`, `c_car`).
- `R/CLA-127_scripts/tg.jsonl`: team-games (`sc, osc, sp, tl, home`).
- `R/CLA-312_scripts/ql.jsonl`, `fl_all.jsonl`: quarterback and receiver floor legs.
- `R/CLA-226_scripts/shadow_nfl10_2026w16.jsonl`: Week 16 pre-game feed (43 backs).
- `R/CLA-217_scripts/shadow_rows_placed_nfl.jsonl` (266 rows, one per unique ticker and side) and `R/CLA-312_scripts/led_nfl.jsonl` (422 placed NFL ticket-leg rows).
- `R/CLA-055_scripts/legs_graded.jsonl`: graded Dabble legs.

## Outputs

| File | Rows | Content |
|---|---:|---|
| `rpg.jsonl` | 5,182 | One row per running-back game 2022 to 2026: `g, s, w, wk, tm, opp, pid, nm, x` (yards), `ks, p, y` (7 rungs), `fav, tot, vol4, md8, sh4`, stand-ins `nx, grind, x10, c8, ypc8`, 2026 `st, cc`, game `home, sp, tl, sc, osc, gt` |
| `dep.jsonl` | 2 | Dependence map at floors 0.85 and 0.90 |
| `ols.jsonl` | 3 | Spread-controlled regressions, cells by season, walk-forward Brier, floors 0.80, 0.85, 0.90 |
| `rule_eval.jsonl` | 3 | Keep and veto cells, fixed cuts, reliability tables, same three floors |
| `ticket_audit_placed.jsonl` | 17 | S2 on the placed tickets that carried a rushing leg (schema `cla321.ticket_audit.v1`) |
| `shadow_rush_rules_2026w16.jsonl` | 43 | S1 on the Week 16 feed (schema `cla321.rush_rules.v1`, 26 top-level keys) |
| `s1_leg_tagger.jq`, `s2_ticket_audit.jq` | | Stage program bodies as run |
| `tests/fixture_feed.jsonl`, `tests/expected_tagger.jsonl` | 14 / 14 | Synthetic feed rows and the S1 output (timestamp removed) |
| `tests/fixture_tickets.jsonl`, `tests/expected_audit.jsonl` | 57 / 16 | Synthetic rows in the three S2 input shapes (6 panel, 19 leg, 32 ledger; 17 tickets, one without a rushing leg) and the S2 output |
| `rush_leg_rules.py`, `test_rush_leg_rules.py` | | Python port and unittest file (not executed) |

## Definitions

- Leg: one per player-game per floor `T`, the tightest rung whose model probability `p2` is at least `T`. `q` = that probability, `h` = outcome.
- `nx` (stand-in for yards before contact): over the back's previous games this season (up to 8, at least 30 carries), `(ry - 10*(r10 - r20) - 20*r20) / max(car - r10, 1)`. Null when the window holds under 30 carries ("thin").
- Walk-forward thirds: for test season S (2023 to 2026) the cuts are the terciles of `nx` among floor legs of earlier seasons.
- Fixed cuts used by the stages: low below 3.31, high at or above 3.83.
- `fav`: closing spread from the back's side, positive = his team is favoured. Underdog = `fav < 0`. Zero counts as not an underdog.
- Cells: first letter L (low `nx`) or N (anything else, thin included); second letter D (underdog) or N.
- `z = (y - p)/sqrt(p(1 - p))`. All standard errors cluster on season-week unless stated.

## Programs

### P0. Panel builder (`rpg.jsonl`)

```
mkdir -p D && grep '"kind":"p","mk":"ry"' R/CLA-081_scripts/preds.jsonl | cat R/CLA-226_scripts/wk_rb_2020_2026.jsonl R/CLA-226_scripts/ref_pl_pbp26.jsonl R/CLA-127_scripts/tg.jsonl - | jq -c -n 'reduce inputs as $r ({W:[], R:{}, G:{}, P:[]}; if $r.src=="wkm" then .W += [$r] elif $r.src=="ref" then .R[$r.pid+"|"+$r.g] = {cc:$r.c_car, st:$r.pl_stuff, ly:$r.pl_ly} elif ($r|has("qs")) then .G[$r.g+"|"+$r.tm] = {home:$r.home, sp:$r.sp, tl:$r.tl, sc:$r.sc, osc:$r.osc, gt:$r.gt} elif ($r.kind=="p" and $r.mk=="ry" and $r.stub==0) then .P += [$r] else . end) | . as $D | ($D.W | group_by(.pid+"|"+(.s|tostring)) | map(sort_by(.w) | . as $a | range(0;length) as $i | $a[$i] as $c | ($a[0:$i] | .[-8:]) as $h | ($h|map(.car)|add // 0) as $car | select($car >= 30) | ($h|map(.fd)|add) as $fd | ($h|map(.r10)|add) as $r10 | ($h|map(.r20)|add) as $r20 | ($h|map(.ry)|add) as $ry | {key:($c.pid+"|"+$c.g), value:{nx:(($ry - 10*($r10 - $r20) - 20*$r20)/([($car - $r10),1]|max)), grind:(($fd - $r10)/$car), x10:($r10/$car), c8:$car, n8:($h|length), ypc8:($ry/$car)}}) | from_entries) as $F | $D.P[] | . as $r | ($F[$r.pid+"|"+$r.g]) as $f | ($D.R[$r.pid+"|"+$r.g]) as $ref | ($D.G[$r.g+"|"+$r.tm]) as $gm | {g:$r.g, s:$r.s, w:$r.w, wk:($r.s*100+$r.w), tm:$r.tm, opp:$r.opp, pid:$r.pid, nm:$r.nm, x:$r.x, ks:$r.ks[0:7], p:$r.p2[0:7], y:$r.y[0:7], fav:$r.f.fav, tot:$r.f.tot, vol4:$r.f.vol4, md8:$r.f.md8, sh4:$r.f.sh4, nx:$f.nx, grind:$f.grind, x10:$f.x10, c8:$f.c8, ypc8:$f.ypc8, st:$ref.st, cc:$ref.cc, home:$gm.home, sp:$gm.sp, tl:$gm.tl, sc:$gm.sc, osc:$gm.osc, gt:$gm.gt}' > D/rpg.jsonl
```

Check pass printed: rows 5,182; by season 1,092 / 1,091 / 1,091 / 1,053 / 855; `nx` present 3,390; `st` present 518; game joined 5,182; `fav` equals the home-side spread sign on all 5,182; lowest-rung floors 1,989 (0.80), 1,462 (0.85), 828 (0.90).

### A1. Walk-forward efficiency thirds and spread bands

```
jq -s -c 'def st: length as $n | if $n == 0 then {n:0} else (map(.h - .q)|add) as $a | ($a/$n) as $gap | (group_by(.wk)|map({a:(map(.h - .q)|add), b:length})) as $W | {n:$n, wks:($W|length), hit:((map(.h)|add)/$n), p:((map(.q)|add)/$n), gap:$gap, se:(($W|map((.a - $gap*.b)|.*.)|add|sqrt)/$n), brier:((map((.h - .q)|.*.)|add)/$n)} end; (0.8,0.85,0.9) as $T | (map(. as $r | ([range(0;7) | select($r.p[.] >= $T)] | max) as $i | select($i != null) | $r + {k:$r.ks[$i], q:$r.p[$i], h:$r.y[$i]})) as $L | ([(2023,2024,2025,2026) as $S | ($L|map(select(.s < $S and .nx != null)|.nx)|sort) as $xs | $xs[(($xs|length)/3|floor)] as $lo | $xs[(($xs|length)*2/3|floor)] as $hi | $L[] | select(.s == $S) | . + {j:(if .nx == null then "thin" elif .nx < $lo then "low" elif .nx < $hi then "mid" else "high" end), lo:$lo, hi:$hi}]) as $X | {T:$T, all:($L|st), wf_all:($X|st), nx:($X|group_by(.j)|map({j:.[0].j}+st)), cuts:($X|group_by(.s)|map({s:.[0].s, lo:.[0].lo, hi:.[0].hi})), fav:($L|group_by(if .fav <= (0 - 3.5) then 0 elif .fav < 3.5 then 1 else 2 end)|map({b:(.[0].fav|if . <= (0 - 3.5) then "dog3.5+" elif . < 3.5 then "close" else "fav3.5+" end)}+st)), dog:($L|map(select(.fav < 0))|st), notdog:($L|map(select(.fav >= 0))|st), low_dog:($X|map(select(.j=="low" and .fav < 0))|st), low_notdog:($X|map(select(.j=="low" and .fav >= 0))|st), notlow_dog:($X|map(select(.j!="low" and .fav < 0))|st), notlow_notdog:($X|map(select(.j!="low" and .fav >= 0))|st), low_by_s:($X|map(select(.j=="low"))|group_by(.s)|map({s:.[0].s}+st)), high_by_s:($X|map(select(.j=="high"))|group_by(.s)|map({s:.[0].s}+st))} | walk(if type=="number" then (.*10000|round/10000) else . end)' D/rpg.jsonl
```

### A2. Season, rung, volume and the 2026 stuff-rate buckets

```
jq -s -c 'def st: length as $n | if $n == 0 then {n:0} else (map(.h - .q)|add) as $a | ($a/$n) as $gap | (group_by(.wk)|map({a:(map(.h - .q)|add), b:length})) as $W | (group_by(.pid)|map({a:(map(.h - .q)|add), b:length})) as $PL | {n:$n, wks:($W|length), pl:($PL|length), hit:((map(.h)|add)/$n), p:((map(.q)|add)/$n), gap:$gap, se:(($W|map((.a - $gap*.b)|.*.)|add|sqrt)/$n), se_pl:(($PL|map((.a - $gap*.b)|.*.)|add|sqrt)/$n), brier:((map((.h - .q)|.*.)|add)/$n)} end; (0.8,0.85,0.9) as $T | (map(. as $r | ([range(0;7) | select($r.p[.] >= $T)] | max) as $i | select($i != null) | $r + {k:$r.ks[$i], q:$r.p[$i], h:$r.y[$i]})) as $L | {T:$T, by_s:($L|group_by(.s)|map({s:.[0].s}+st)), rung:($L|group_by(.k)|map({k:.[0].k}+st)), vol:($L|group_by(if .vol4 < 12 then 0 elif .vol4 < 16 then 1 else 2 end)|map({v:(.[0].vol4|if . < 12 then "u12" elif . < 16 then "12-16" else "16+" end)}+st)), stuff26:($L|map(select(.s==2026 and .cc != null))|group_by(if .cc < 30 or .st == null then 0 elif .st >= 0.20 then 3 elif .st < 0.15 then 1 else 2 end)|map({b:(.[0]|if .cc < 30 or .st == null then "thin" elif .st >= 0.20 then "veto" elif .st < 0.15 then "clean" else "mid" end)}+st)), stuff26_veto_dog:($L|map(select(.s==2026 and .cc != null and .cc >= 30 and .st != null and .st >= 0.20 and .fav < 0))|st), stuff26_veto_notdog:($L|map(select(.s==2026 and .cc != null and .cc >= 30 and .st != null and .st >= 0.20 and .fav >= 0))|st), stuff26_clean_dog:($L|map(select(.s==2026 and .cc != null and .cc >= 30 and .st != null and .st < 0.15 and .fav < 0))|st), stuff26_clean_notdog:($L|map(select(.s==2026 and .cc != null and .cc >= 30 and .st != null and .st < 0.15 and .fav >= 0))|st), s26_nojoin:($L|map(select(.s==2026 and .cc == null))|length)} | walk(if type=="number" then (.*10000|round/10000) else . end)' D/rpg.jsonl
```

### D. Dependence map (`dep.jsonl`; re-run, identical)

```
cat R/CLA-127_scripts/tg.jsonl D/rpg.jsonl R/CLA-312_scripts/ql.jsonl R/CLA-312_scripts/fl_all.jsonl | jq -s -c 'def zz($y;$p): (($y - $p)/(($p*(1 - $p))|sqrt)); def phi: (if . < 0 then (0 - .) else . end) as $a | (1/(1 + 0.2316419*$a)) as $t | (1 - (0.3989422804*((0 - $a*$a/2)|exp))*($t*(0.319381530 + $t*((0 - 0.356563782) + $t*(1.781477937 + $t*((0 - 1.821255978) + $t*1.330274429)))))) as $c | if . < 0 then (1 - $c) else $c end; def cs(nu; de): (map(de)|add) as $d | (map(nu)|add) as $n | ($n/$d) as $r | (group_by(.wk)|map({a:(map(nu)|add), b:(map(de)|add)})) as $W | {pairs:$d, r:$r, se:(($W|map((.a - $r*.b)|.*.)|add|sqrt)/$d)}; def hr: {n:length, hit:(if length > 0 then ((map(.h)|add)/length) else null end), p:(if length > 0 then ((map(.q)|add)/length) else null end)}; ["TC14","TC17","TF14","TF17","SF17"] as $KS | (0.85, 0.9) as $T | (map(select(.ks != null) | . as $r | ([range(0;7)|select($r.p[.] >= $T)]|max) as $i | select($i != null) | {g, tm, opp, s, wk, pid, q:$r.p[$i], h:$r.y[$i], z:zz($r.y[$i];$r.p[$i]), fav, sc, osc, tl, sp, home})) as $RL | (map(select(.qs != null and .home==1 and .sc != null and .tl != null)) | map({g, s, tot:(.sc+.osc), tl, asp:(.sp|fabs), fm:(if .sp >= 0 then (.sc - .osc) else (.osc - .sc) end)} | . + {c:{TC14:(if .tot < .tl + 14 then 1 else 0 end), TC17:(if .tot < .tl + 17 then 1 else 0 end), TF14:(if .tot > .tl - 14 then 1 else 0 end), TF17:(if .tot > .tl - 17 then 1 else 0 end), SF17:(if .fm < .asp + 17 then 1 else 0 end)}})) as $GC | (reduce ((2022,2023,2024,2025,2026) as $S | ($GC|map(select(.s < $S))) as $tr | {S:$S, p:($KS | map(. as $k | {key:$k, value:(($tr|map(.c[$k])|add)/($tr|length))}) | from_entries)}) as $e ({}; .[$e.S|tostring] = $e.p)) as $BP | (reduce $GC[] as $x ({}; .[$x.g] = $x)) as $GM | (map(select(.mk=="py")) | reduce .[] as $q ({}; .[$q.g+"|"+$q.tm] = $q)) as $QB | (map(select(.T==0.85)) | group_by(.g+"|"+.tm+"|"+.pid) | map(sort_by(.mk)|last) | group_by(.g+"|"+.tm) | map({key:(.[0].g+"|"+.[0].tm), value:{n:length, S:(map(zz(.y;.p))|add)}}) | from_entries) as $RC | ($RL | group_by(.g+"|"+.tm) | map({g:.[0].g, tm:.[0].tm, opp:.[0].opp, wk:.[0].wk, s:.[0].s, n:length, S:(map(.z)|add), Q:(map(.z*.z)|add), fav:.[0].fav})) as $TG | ($RL | map(. + {pw:((.fav/13.45)|phi), w:(if .sc > .osc then 1 else 0 end), mg:(.sc - .osc)})) as $RW | def tails($L): $KS | map(. as $k | {k:$k} + ($L | map(select($GM[.g] != null) | . as $l | $GM[$l.g] as $gm | $BP[($l.s|tostring)][$k] as $bp | {wk:$l.wk, v:($l.z*zz($gm.c[$k];$bp)), th:$gm.c[$k], both:($l.h*$gm.c[$k]), pr:($l.q*$bp)}) | length as $n | ((map(.v)|add)/$n) as $r | {n:$n, r:$r, se:((group_by(.wk)|map((map(.v)|add) - $r*length)|map(.*.)|add|sqrt)/$n), tail_hit:((map(.th)|add)/$n), both:((map(.both)|add)/$n), prod:((map(.pr)|add)/$n)})); {T:$T, legs:($RL|length), tg:($TG|length), win:{pw:(($RW|map(.pw)|add)/($RW|length)), w:(($RW|map(.w)|add)/($RW|length)), r:($RW|cs(.z*zz(.w;.pw); 1)), r_fav:($RW|map(select(.fav > 0))|cs(.z*zz(.w;.pw); 1)), r_dog:($RW|map(select(.fav < 0))|cs(.z*zz(.w;.pw); 1)), hit_win:($RW|map(select(.w==1))|hr), hit_loss:($RW|map(select(.w==0))|hr), by_margin:($RW|group_by(if .mg <= (0 - 14) then 0 elif .mg < 0 then 1 elif .mg == 0 then 2 elif .mg < 14 then 3 else 4 end)|map({m:(.[0].mg|if . <= (0 - 14) then "L14+" elif . < 0 then "L1-13" elif . == 0 then "tie" elif . < 14 then "W1-13" else "W14+" end)}+hr)), bigfav_ml:($RW|map(select(.fav >= 7))|{n:length, both:((map(.h*.w)|add)/length), prod:((map(.q*.pw)|add)/length), w:((map(.w)|add)/length), pw:((map(.pw)|add)/length), hit:((map(.h)|add)/length), q:((map(.q)|add)/length)})}, same_team_rb:($TG | cs((.S*.S - .Q)/2; .n*(.n - 1)/2)), opp_rb:($TG | group_by(.g) | map(select(length==2) | {wk:.[0].wk, nu:(.[0].S*.[1].S), de:(.[0].n*.[1].n)}) | cs(.nu; .de)), cross_game:($TG | group_by(.wk) | map(. as $w | ($w|group_by(.g)|map({S:(map(.S)|add), n:(map(.n)|add)})) as $G | {wk:$w[0].wk, nu:((($G|map(.S)|add) as $A | $A*$A - ($G|map(.S*.S)|add))/2), de:((($G|map(.n)|add) as $N | $N*$N - ($G|map(.n*.n)|add))/2)}) | cs(.nu; .de)), qb:($TG | map(select($QB[.g+"|"+.tm] != null) | . as $t | $QB[$t.g+"|"+$t.tm] as $q | {wk:$t.wk, nu:($t.S*zz($q.y;$q.p)), de:$t.n}) | cs(.nu; .de)), opp_qb:($TG | map(select($QB[.g+"|"+.opp] != null) | . as $t | $QB[$t.g+"|"+$t.opp] as $q | {wk:$t.wk, nu:($t.S*zz($q.y;$q.p)), de:$t.n}) | cs(.nu; .de)), recv:($TG | map(select($RC[.g+"|"+.tm] != null) | . as $t | $RC[$t.g+"|"+$t.tm] as $c | {wk:$t.wk, nu:($t.S*$c.S), de:($t.n*$c.n)}) | cs(.nu; .de)), opp_recv:($TG | map(select($RC[.g+"|"+.opp] != null) | . as $t | $RC[$t.g+"|"+$t.opp] as $c | {wk:$t.wk, nu:($t.S*$c.S), de:($t.n*$c.n)}) | cs(.nu; .de)), tails_all:tails($RL), tails_fav:tails($RL|map(select(.fav > 0))), tails_dog:tails($RL|map(select(.fav < 0)))} | walk(if type=="number" then (.*10000|round/10000) else . end)' > D/dep.jsonl
```

Tail codes: `TC14`, `TC17` = total stays under close + 14 / + 17 (NO Over); `TF14`, `TF17` = total over close minus 14 / 17; `SF17` = favourite's margin under spread + 17. Base rates are unconditional rates from earlier seasons. Win probability is `Phi(fav / 13.45)`. Receiver floors come from `fl_all.jsonl` at 0.85 in both passes.

### OLS. Spread-controlled regressions and walk-forward Brier (`ols.jsonl`; re-run, identical)

```
jq -s -c 'def inv($A): ($A|length) as $n | reduce range(0;$n) as $i ([range(0;$n) as $r | $A[$r] + [range(0;$n) | if . == $r then 1 else 0 end]]; . as $M | ([range($i;$n)] | max_by($M[.][$i]|fabs)) as $p | ($M | .[$i] = $M[$p] | .[$p] = $M[$i]) as $M2 | $M2[$i][$i] as $d | ($M2[$i] | map(./$d)) as $row | [range(0;$n) as $r | if $r == $i then $row else ($M2[$r][$i]) as $fct | [range(0;2*$n) as $c | $M2[$r][$c] - $fct*$row[$c]] end]) | map(.[$n:]); def dot($a;$b): reduce range(0;($a|length)) as $i (0; . + $a[$i]*$b[$i]); def ols($names): . as $R | ($names|length) as $k | (reduce $R[] as $r ({A:[range(0;$k)|[range(0;$k)|0]], b:[range(0;$k)|0]}; .A as $A | .b as $b | {A:[range(0;$k) as $i | [range(0;$k) as $j | $A[$i][$j] + $r.v[$i]*$r.v[$j]]], b:[range(0;$k) as $i | $b[$i] + $r.v[$i]*$r.e]})) as $S | inv($S.A) as $I | ($I | map(dot(.;$S.b))) as $beta | ($R | group_by(.wk) | map(. as $g | [range(0;$k) as $j | ($g | map(.v[$j]*(.e - dot(.v;$beta))) | add)])) as $SC | {n:($R|length), wks:($SC|length), coef:[range(0;$k) as $j | ($SC | map(dot($I[$j]; .) | .*.) | add | sqrt) as $se | {name:$names[$j], b:$beta[$j], se:$se, z:($beta[$j]/$se)}]}; def b01($c): if $c then 1 else 0 end; def ck: (if .j=="low" then "l" else "n" end) + (if .fav < 0 then "d" else "n" end); def cl: if . > 0.995 then 0.995 elif . < 0.5 then 0.5 else . end; (0.8,0.85,0.9) as $T | (map(. as $r | ([range(0;7) | select($r.p[.] >= $T)] | max) as $i | select($i != null) | $r + {k:$r.ks[$i], q:$r.p[$i], h:$r.y[$i]})) as $L | ([(2023,2024,2025,2026) as $S | ($L|map(select(.s < $S and .nx != null)|.nx)|sort) as $xs | $xs[(($xs|length)/3|floor)] as $lo | $xs[(($xs|length)*2/3|floor)] as $hi | $L[] | select(.s == $S) | . + {j:(if .nx == null then "thin" elif .nx < $lo then "low" elif .nx < $hi then "mid" else "high" end)}]) as $X | ([(2024,2025,2026) as $S | ($X|map(select(.s < $S))) as $tr | ($tr | group_by(ck) | map({key:(.[0]|ck), value:((map(.h - .q)|add)/(length + 50))}) | from_entries) as $sh | (($tr|map(.h - .q)|add)/(($tr|length) + 50)) as $g | $X[] | select(.s==$S) | ((.q + ($sh[ck] // 0))|cl) as $pf | ((.q + $g)|cl) as $pc | {wk, s, d_raw:((($pf - .h)|.*.) - ((.q - .h)|.*.)), d:((($pf - .h)|.*.) - (($pc - .h)|.*.))}]) as $B | {T:$T, m_spread:($L | map({wk, e:(.h - .q), v:[1, (.fav/6)]}) | ols(["c","fav6"])), m_hl:($X | map(select(.j=="low" or .j=="high") | {wk, e:(.h - .q), v:[1, b01(.j=="high")]}) | ols(["c","high_minus_low"])), m_nx_fav:($X | map({wk, e:(.h - .q), v:[1, (.fav/6), b01(.j=="low"), b01(.j=="high"), b01(.j=="thin")]}) | ols(["c","fav6","low","high","thin"])), m_int:($X | map({wk, e:(.h - .q), v:[1, b01(.fav < 0), b01(.j=="low"), b01(.j=="high"), b01(.j=="thin"), b01(.j=="low" and .fav < 0)]}) | ols(["c","dog","low","high","thin","low_x_dog"])), cells_by_s:($X | group_by(.s) | map({s:.[0].s, cells:(group_by(ck)|map({c:(.[0]|ck), n:length, gap:((map(.h - .q)|add)/length), hit:((map(.h)|add)/length)}))})), brier_wf:($B | length as $n | ((map(.d)|add)/$n) as $m | ((map(.d_raw)|add)/$n) as $mr | {n:$n, d_vs_ctrl:$m, se:((group_by(.wk)|map((map(.d)|add) - $m*length)|map(.*.)|add|sqrt)/$n), d_vs_raw:$mr, se_raw:((group_by(.wk)|map((map(.d_raw)|add) - $mr*length)|map(.*.)|add|sqrt)/$n), by_s:(group_by(.s)|map({s:.[0].s, n:length, d:((map(.d)|add)/length)}))})} | walk(if type=="number" then (.*100000|round/100000) else . end)' D/rpg.jsonl > D/ols.jsonl
```

The dependent variable is the residual `h - q`. Standard errors are a season-week cluster sandwich. The Brier block fits one additive shift per cell on earlier test seasons (shrunk: sum of residuals over n + 50), scores 2024 to 2026, and compares with a single global shift (`d_vs_ctrl`) and with the raw probability (`d_vs_raw`).

### TAIL. Right-tail rungs and script dependence by efficiency bucket

```
jq -s -c 'def zz($y;$p): (($y - $p)/(($p*(1 - $p))|sqrt)); def phi: (if . < 0 then (0 - .) else . end) as $a | (1/(1 + 0.2316419*$a)) as $t | (1 - (0.3989422804*((0 - $a*$a/2)|exp))*($t*(0.319381530 + $t*((0 - 0.356563782) + $t*(1.781477937 + $t*((0 - 1.821255978) + $t*1.330274429)))))) as $c | if . < 0 then (1 - $c) else $c end; def st(hh; qq): length as $n | if $n == 0 then {n:0} else (map(hh - qq)|add) as $a | ($a/$n) as $gap | (group_by(.wk)|map({a:(map(hh - qq)|add), b:length})) as $W | {n:$n, hit:((map(hh)|add)/$n), p:((map(qq)|add)/$n), gap:$gap, se:(($W|map((.a - $gap*.b)|.*.)|add|sqrt)/$n)} end; def cr: length as $n | ((map(.v)|add)/$n) as $r | {n:$n, r:$r, se:((group_by(.wk)|map((map(.v)|add) - $r*length)|map(.*.)|add|sqrt)/$n)}; ([(2023,2024,2025,2026) as $S | (map(select(.s < $S and .nx != null and .p[0] >= 0.85)|.nx)|sort) as $xs | $xs[(($xs|length)/3|floor)] as $lo | $xs[(($xs|length)*2/3|floor)] as $hi | .[] | select(.s == $S) | . + {j:(if .nx == null then "thin" elif .nx < $lo then "low" elif .nx < $hi then "mid" else "high" end)}]) as $X | {tail100:{starters:($X|map(select(.vol4 >= 14))|st(.y[5]; .p[5])), by_nx:($X|map(select(.vol4 >= 14))|group_by(.j)|map({j:.[0].j}+st(.y[5]; .p[5]))), fav:($X|map(select(.vol4 >= 14 and .fav >= 3.5))|st(.y[5]; .p[5])), dog:($X|map(select(.vol4 >= 14 and .fav <= (0 - 3.5)))|st(.y[5]; .p[5])), high_fav:($X|map(select(.vol4 >= 14 and .fav >= 3.5 and .j=="high"))|st(.y[5]; .p[5])), p20:($X|map(select(.p[5] >= 0.20))|st(.y[5]; .p[5])), p20_high_fav:($X|map(select(.p[5] >= 0.20 and .fav > 0 and .j=="high"))|st(.y[5]; .p[5])), p20_other:($X|map(select(.p[5] >= 0.20 and ((.fav > 0 and .j=="high")|not)))|st(.y[5]; .p[5]))}, tail75:{by_nx:($X|map(select(.vol4 >= 14))|group_by(.j)|map({j:.[0].j}+st(.y[4]; .p[4]))), fav:($X|map(select(.vol4 >= 14 and .fav >= 3.5))|st(.y[4]; .p[4])), dog:($X|map(select(.vol4 >= 14 and .fav <= (0 - 3.5)))|st(.y[4]; .p[4]))}, win_dep_by_nx:($X | map(select(.p[0] >= 0.85) | . as $r | ([range(0;7)|select($r.p[.] >= 0.85)]|max) as $i | {wk, j, fav, v:(zz($r.y[$i];$r.p[$i]) * zz((if $r.sc > $r.osc then 1 else 0 end); (($r.fav/13.45)|phi)))}) | {low:(map(select(.j=="low"))|cr), mid:(map(select(.j=="mid"))|cr), high:(map(select(.j=="high"))|cr), thin:(map(select(.j=="thin"))|cr)}), carries_dep:(map(select(.p[0] >= 0.85)) | {n:length, x_win:((map(select(.sc > .osc)|.x)|add)/(map(select(.sc > .osc))|length)), x_loss:((map(select(.sc < .osc)|.x)|add)/(map(select(.sc < .osc))|length))})} | walk(if type=="number" then (.*10000|round/10000) else . end)' D/rpg.jsonl
```

Rung index 4 is 75 yards, index 5 is 100 yards. Cuts here are the terciles of `nx` among player-games with a 0.85 lowest-rung probability in earlier seasons.

### RE. Keep and veto cells, fixed cuts, reliability (`rule_eval.jsonl`; re-run, identical)

```
jq -s -c 'def inv($A): ($A|length) as $n | reduce range(0;$n) as $i ([range(0;$n) as $r | $A[$r] + [range(0;$n) | if . == $r then 1 else 0 end]]; . as $M | ([range($i;$n)] | max_by($M[.][$i]|fabs)) as $p | ($M | .[$i] = $M[$p] | .[$p] = $M[$i]) as $M2 | $M2[$i][$i] as $d | ($M2[$i] | map(./$d)) as $row | [range(0;$n) as $r | if $r == $i then $row else ($M2[$r][$i]) as $fct | [range(0;2*$n) as $c | $M2[$r][$c] - $fct*$row[$c]] end]) | map(.[$n:]); def dot($a;$b): reduce range(0;($a|length)) as $i (0; . + $a[$i]*$b[$i]); def ols($names): . as $R | ($names|length) as $k | (reduce $R[] as $r ({A:[range(0;$k)|[range(0;$k)|0]], b:[range(0;$k)|0]}; .A as $A | .b as $b | {A:[range(0;$k) as $i | [range(0;$k) as $j | $A[$i][$j] + $r.v[$i]*$r.v[$j]]], b:[range(0;$k) as $i | $b[$i] + $r.v[$i]*$r.e]})) as $S | inv($S.A) as $I | ($I | map(dot(.;$S.b))) as $beta | ($R | group_by(.wk) | map(. as $g | [range(0;$k) as $j | ($g | map(.v[$j]*(.e - dot(.v;$beta))) | add)])) as $SC | {n:($R|length), coef:[range(0;$k) as $j | ($SC | map(dot($I[$j]; .) | .*.) | add | sqrt) as $se | {name:$names[$j], b:$beta[$j], se:$se, z:($beta[$j]/$se)}]}; def b01($c): if $c then 1 else 0 end; def st: length as $n | if $n == 0 then {n:0} else (map(.h - .q)|add) as $a | ($a/$n) as $gap | (group_by(.wk)|map({a:(map(.h - .q)|add), b:length})) as $W | {n:$n, hit:((map(.h)|add)/$n), p:((map(.q)|add)/$n), gap:$gap, se:(($W|map((.a - $gap*.b)|.*.)|add|sqrt)/$n), brier:((map((.h - .q)|.*.)|add)/$n)} end; def ck: (if .j=="low" then "l" else "n" end) + (if .fav < 0 then "d" else "n" end); def cl: if . > 0.995 then 0.995 elif . < 0.5 then 0.5 else . end; (0.8,0.85,0.9) as $T | (map(. as $r | ([range(0;7) | select($r.p[.] >= $T)] | max) as $i | select($i != null) | $r + {k:$r.ks[$i], q:$r.p[$i], h:$r.y[$i]})) as $L | ([(2023,2024,2025,2026) as $S | ($L|map(select(.s < $S and .nx != null)|.nx)|sort) as $xs | $xs[(($xs|length)/3|floor)] as $lo | $xs[(($xs|length)*2/3|floor)] as $hi | $L[] | select(.s == $S) | . + {j:(if .nx == null then "thin" elif .nx < $lo then "low" elif .nx < $hi then "mid" else "high" end)}]) as $X | ([(2024,2025,2026) as $S | ($X|map(select(.s < $S))) as $tr | ($tr | group_by(ck) | map({key:(.[0]|ck), value:((map(.h - .q)|add)/(length + 50))}) | from_entries) as $sh | $X[] | select(.s==$S) | . + {pa:((.q + ($sh[ck] // 0))|cl), sh:($sh[ck] // 0)}]) as $B | {T:$T, hl_ctrl:($X | map(select(.j=="low" or .j=="high") | {wk, e:(.h - .q), v:[1, b01(.j=="high"), (.fav/6)]}) | ols(["c","high_minus_low","fav6"])), nx_cont:($X | map(select(.nx != null) | {wk, e:(.h - .q), v:[1, ((.nx - 3.55)/0.5), (.fav/6)]}) | ols(["c","nx_per_half_yard","fav6"])), keep_nn:($X|map(select(ck=="nn"))|st), drop_rest:($X|map(select(ck!="nn"))|st), veto_ld:($X|map(select(ck=="ld"))|st), keep_not_ld:($X|map(select(ck!="ld"))|st), fixed_cut:{low_dog:($L|map(select(.s >= 2023 and .nx != null and .nx < 3.31 and .fav < 0))|st), ok:($L|map(select(.s >= 2023 and ((.nx == null or .nx >= 3.31) and .fav >= 0)))|st), high_fav:($L|map(select(.s >= 2023 and .nx != null and .nx >= 3.83 and .fav >= 0))|st)}, rel_raw:($B|group_by(if .q < 0.85 then 0 elif .q < 0.9 then 1 elif .q < 0.95 then 2 else 3 end)|map({bin:(.[0].q|if . < 0.85 then "80-85" elif . < 0.9 then "85-90" elif . < 0.95 then "90-95" else "95+" end), n:length, p:((map(.q)|add)/length), hit:((map(.h)|add)/length)})), rel_adj:($B|group_by(if .pa < 0.8 then (0 - 1) elif .pa < 0.85 then 0 elif .pa < 0.9 then 1 elif .pa < 0.95 then 2 else 3 end)|map({bin:(.[0].pa|if . < 0.8 then "u80" elif . < 0.85 then "80-85" elif . < 0.9 then "85-90" elif . < 0.95 then "90-95" else "95+" end), n:length, p:((map(.pa)|add)/length), hit:((map(.h)|add)/length)})), brier_raw:(($B|map((.q - .h)|.*.)|add)/($B|length)), brier_adj:(($B|map((.pa - .h)|.*.)|add)/($B|length)), shifts_2026:($B|map(select(.s==2026))|group_by(ck)|map({c:(.[0]|ck), sh:.[0].sh}))} | walk(if type=="number" then (.*10000|round/10000) else . end)' D/rpg.jsonl > D/rule_eval.jsonl
```

### RB. Robustness: clipped slope, star backs, leave one season out, season halves

```
jq -s -c 'def inv($A): ($A|length) as $n | reduce range(0;$n) as $i ([range(0;$n) as $r | $A[$r] + [range(0;$n) | if . == $r then 1 else 0 end]]; . as $M | ([range($i;$n)] | max_by($M[.][$i]|fabs)) as $p | ($M | .[$i] = $M[$p] | .[$p] = $M[$i]) as $M2 | $M2[$i][$i] as $d | ($M2[$i] | map(./$d)) as $row | [range(0;$n) as $r | if $r == $i then $row else ($M2[$r][$i]) as $fct | [range(0;2*$n) as $c | $M2[$r][$c] - $fct*$row[$c]] end]) | map(.[$n:]); def dot($a;$b): reduce range(0;($a|length)) as $i (0; . + $a[$i]*$b[$i]); def ols($names): . as $R | ($names|length) as $k | (reduce $R[] as $r ({A:[range(0;$k)|[range(0;$k)|0]], b:[range(0;$k)|0]}; .A as $A | .b as $b | {A:[range(0;$k) as $i | [range(0;$k) as $j | $A[$i][$j] + $r.v[$i]*$r.v[$j]]], b:[range(0;$k) as $i | $b[$i] + $r.v[$i]*$r.e]})) as $S | inv($S.A) as $I | ($I | map(dot(.;$S.b))) as $beta | ($R | group_by(.wk) | map(. as $g | [range(0;$k) as $j | ($g | map(.v[$j]*(.e - dot(.v;$beta))) | add)])) as $SC | {n:($R|length), coef:[range(0;$k) as $j | ($SC | map(dot($I[$j]; .) | .*.) | add | sqrt) as $se | {name:$names[$j], b:$beta[$j], se:$se, z:($beta[$j]/$se)}]}; def st: length as $n | if $n == 0 then {n:0} else (map(.h - .q)|add) as $a | ($a/$n) as $gap | (group_by(.wk)|map({a:(map(.h - .q)|add), b:length})) as $W | {n:$n, hit:((map(.h)|add)/$n), p:((map(.q)|add)/$n), gap:$gap, se:(($W|map((.a - $gap*.b)|.*.)|add|sqrt)/$n)} end; def clip: if . < 2.5 then 2.5 elif . > 4.5 then 4.5 else . end; (0.8,0.85,0.9) as $T | (map(select(.s >= 2023) | . as $r | ([range(0;7) | select($r.p[.] >= $T)] | max) as $i | select($i != null) | $r + {k:$r.ks[$i], q:$r.p[$i], h:$r.y[$i]})) as $L | {T:$T, nx_clip:($L | map(select(.nx != null) | {wk, e:(.h - .q), v:[1, ((.nx|clip) - 3.55)/0.5, (.fav/6)]}) | ols(["c","nx_clipped_per_half_yard","fav6"])), star_ok:($L|map(select(.vol4 >= 16 and (.nx == null or .nx >= 3.31) and .fav >= 0))|st), star_ld:($L|map(select(.vol4 >= 16 and .nx != null and .nx < 3.31 and .fav < 0))|st), star_all:($L|map(select(.vol4 >= 16))|st), loso:[(2023,2024,2025,2026) as $S | {drop:$S, ok:($L|map(select(.s != $S and (.nx == null or .nx >= 3.31) and .fav >= 0))|st|.gap), ld:($L|map(select(.s != $S and .nx != null and .nx < 3.31 and .fav < 0))|st|.gap)}], ok_first_half:($L|map(select(.w <= 9 and (.nx == null or .nx >= 3.31) and .fav >= 0))|st), ok_second_half:($L|map(select(.w >= 10 and (.nx == null or .nx >= 3.31) and .fav >= 0))|st), ld_first_half:($L|map(select(.w <= 9 and .nx != null and .nx < 3.31 and .fav < 0))|st), ld_second_half:($L|map(select(.w >= 10 and .nx != null and .nx < 3.31 and .fav < 0))|st)} | walk(if type=="number" then (.*10000|round/10000) else . end)' D/rpg.jsonl
```

### XT. Stuff rate against `nx`, and the placed backs

```
jq -s -c '(map(select(.s==2026 and .st != null and .nx != null and .cc >= 30))) as $R | ($R|length) as $n | (($R|map(.st)|add)/$n) as $ms | (($R|map(.nx)|add)/$n) as $mn | {n:$n, corr_st_nx:((($R|map((.st - $ms)*(.nx - $mn))|add)) / ((($R|map((.st - $ms)|.*.)|add)|sqrt) * (($R|map((.nx - $mn)|.*.)|add)|sqrt))), xtab:($R|group_by((if .st >= 0.20 then "veto" elif .st < 0.15 then "clean" else "mid" end) + "/" + (if .nx < 3.31 then "low" elif .nx < 3.83 then "mid" else "high" end))|map({k:((.[0]|if .st >= 0.20 then "veto" elif .st < 0.15 then "clean" else "mid" end) + "/" + (.[0]|if .nx < 3.31 then "low" elif .nx < 3.83 then "mid" else "high" end)), n:length})), placed:(map(select((.g=="2026_15_NE_KC" or .g=="2026_16_BUF_DEN" or .g=="2026_16_LA_SEA") and (.nm|test("Stevenson|Walker|Cook|Corum|Wilson|Williams|Mixon|Johnson")))|{g, nm, tm, fav, nx, st, cc, vol4, x, p25:.p[0], p40:.p[1], p50:.p[2], p60:.p[3], sc, osc})), wk_max:(map(select(.s==2026)|.w)|max), g16:(map(select(.s==2026 and .w==16)|.g)|unique)}' D/rpg.jsonl
```

### AR. Worked-example arithmetic

```
jq -n -c 'def sd($p): (($p*(1 - $p))|sqrt); def j($r;$a;$b): ($a*$b + $r*sd($a)*sd($b)); def rt($r;$a;$b): (j($r;$a;$b)/($a*$b)); {aligned_fav:{joint:j(0.0913;0.90;0.76), ratio:rt(0.0913;0.90;0.76)}, anti_dog:{joint:j(0 - 0.2189;0.90;0.76), ratio:rt(0 - 0.2189;0.90;0.76)}, aligned_low:{joint:j(0.2682;0.90;0.76), ratio:rt(0.2682;0.90;0.76)}, anti_low:{joint:j(0 - 0.2682;0.90;0.76), ratio:rt(0 - 0.2682;0.90;0.76)}, anti_high:{joint:j(0 - 0.0424;0.90;0.76), ratio:rt(0 - 0.0424;0.90;0.76)}, dog_no_over:{joint:j(0 - 0.1094;0.93;0.87), prod:(0.93*0.87), ratio:rt(0 - 0.1094;0.93;0.87)}, all_no_over:{ratio:rt(0 - 0.0392;0.90;0.886)}, three_floor:{nn:pow(0.9433;3), all:pow(0.9105;3), ld:pow(0.8313;3)}, two_floor:{nn:pow(0.9433;2), all:pow(0.9105;2), ld:pow(0.8313;2)}, dabble:{base16:pow(0.86;16), two_ld:(pow(0.86;14)*pow(0.8008;2)), two_nn:(pow(0.86;14)*pow(0.9137;2)), ratio:(pow(0.9137;2)/pow(0.8008;2))}, power:{n_for_4pt_t3_p90:((0.9*0.1)/pow(0.04/3;2)), n_for_6pt_t3_p85:((0.85*0.15)/pow(0.06/3;2)), se_60:((0.9*0.1/60)|sqrt)}, nn_vs_rest:{T85:{d:(0.9433 - 0.887), se:((0.0107*0.0107 + 0.012*0.012)|sqrt)}, T80:{d:(0.9137 - 0.8389), se:((0.0107*0.0107 + 0.0116*0.0116)|sqrt)}, T90:{d:(0.9558 - 0.9065), se:((0.011*0.011 + 0.0151*0.0151)|sqrt)}}, lowhigh_r:{d:(0.2682 - 0.0424), se:((0.0594*0.0594 + 0.0367*0.0367)|sqrt)}} | walk(if type=="number" then (.*10000|round/10000) else . end)'
```

The two-group standard errors in `nn_vs_rest` and `lowhigh_r` treat the groups as independent although they share weeks; read them as approximate.

### L1. Placed rushing legs (exploration behind S2)

```
cat R/CLA-217_scripts/shadow_rows_placed_nfl.jsonl R/CLA-312_scripts/led_nfl.jsonl | jq -s -c '(map(select(.feature_set != null)) | reduce .[] as $r ({}; .[$r.ticker+"|"+$r.side] = {sg:$r.stat_group, series:$r.series, prot:$r.is_prot, gid:$r.game_id, tm:$r.team, thr:$r.threshold, ig:$r.placed_in_game})) as $M | map(select(.combo != null) | . + ($M[.ticker+"|"+.side] // {})) as $J | ($J | group_by(.combo)) as $TK | ($J | map(select(.sg=="rushing"))) as $RU | {tickets_nfl:($TK|length), tickets_with_rush:($TK|map(select(any(.[]; .sg=="rushing")))|length), by_date:($TK|map(select(any(.[]; .sg=="rushing")))|group_by(.[0].date)|map({d:.[0][0].date, tix:length, won:(map(select(.[0].ticket_won))|length)})), rush_rows:($RU|length), uniq:($RU|unique_by(.ticker+"|"+.side)|map({t:.ticker, side, prot, tm, thr, ask, result, actual, ig, n_tix:(. as $u | $RU|map(select(.ticker==$u.ticker and .side==$u.side))|length)})), game_series:($J|map(select(.sg=="game"))|group_by(.series)|map({k:.[0].series, n:length}))}'
```

### L2. Dabble rushing legs

```
jq -s -c '{n:length, nfl:(map(select(.league=="nfl"))|length), nfl_stats:(map(select(.league=="nfl"))|group_by(.stat+"/"+.side)|map({k:(.[0].stat+"/"+.[0].side), n:length, hit:(map(.hit)|add)})), leagues:(group_by(.league)|map({k:.[0].league, n:length}))}' R/CLA-055_scripts/legs_graded.jsonl
```

### S1. Leg tagger (`s1_leg_tagger.jq`)

```
jq -c '<body of s1_leg_tagger.jq>' R/CLA-226_scripts/shadow_nfl10_2026w16.jsonl > D/shadow_rush_rules_2026w16.jsonl
```

One feed row in, one shadow row out. Reads `features.nx8`, `features.stuff_rate`, `features.carries_std`, `context.team_spread_fav`, `context.carries_l4`, `market.lowest_rung`, `market.lowest_rung_mid`, ids and names. Actions: cell LD gives `SWITCH_PLAYER`; cell NN gives `ELIGIBLE` unless carries over the last four games are under 10; everything else `RANK_DOWN`. Every row has `mode: "shadow"`, `promoted: false`, `stake_change_usd: 0`.

Summary pass:

```
jq -s -c '{rows:length, cells:(group_by(.cell)|map({c:.[0].cell, n:length})), actions:(group_by(.shadow_action)|map({a:.[0].shadow_action, n:length})), keys:(.[0]|keys|length), mid85:(map(select(.market.lowest_rung_mid_std != null and .market.lowest_rung_mid_std >= 0.85))|map({p:.player_name, tm:.team, cell, act:.shadow_action, rung:.market.lowest_rung_std, mid:.market.lowest_rung_mid_std, c4:.features.carries_l4})), eligible_with_ladder:(map(select(.shadow_action=="ELIGIBLE" and .market.lowest_rung_std != null))|map({p:.player_name, tm:.team, rung:.market.lowest_rung_std, mid:.market.lowest_rung_mid_std, nx:.features.nx8, fav:.features.team_spread_fav})), ld:(map(select(.cell=="LD"))|map(.player_name))}' D/shadow_rush_rules_2026w16.jsonl
```

### S2. Ticket audit (`s2_ticket_audit.jq`)

```
cat R/CLA-217_scripts/shadow_rows_placed_nfl.jsonl R/CLA-312_scripts/led_nfl.jsonl D/rpg.jsonl | jq -s -c '<body of s2_ticket_audit.jq>' > D/ticket_audit_placed.jsonl
```

Three input shapes in one stream, told apart by a field only one has: leg rows carry `feature_set` (ticker, side, `stat_group`, `series`, `is_prot`, `game_id`, `team`, `threshold`, `placed_in_game`); ledger rows carry `combo` (ticker, side, `player`, `ask`, `result`, ticket fields); panel rows carry `ks` (`g, tm, nm, nx, fav`, season 2026 only). One output row per ticket that holds a rushing leg.

Status: `FAIL_STANDING_RULE` when any of `RUSH_YES_NOT_PROT`, `RUSH_NO_CEILING`, `NESTED_RUNG`, `BAND` is above zero; else `WARN_SHADOW` when any of `ANTI_SCRIPT_PAIR`, `DOG_RB_NO_OVER`, `LD_CELL`, `MULTI_RUSH_FLOOR_GAME` is above zero; else `PASS`. `ALIGNED_PAIR`, `IN_GAME` and `RUSH_FLOOR_PLAYERS` are informational.

Summary pass:

```
jq -s -c '{tickets:length, status:(group_by(.audit_status)|map({k:.[0].audit_status, n:length, won:(map(select(.ticket_won))|length)})), flag_tix:(reduce .[] as $t ({}; reduce ($t.flags|to_entries[]) as $f (.; .[$f.key] += (if $f.value > 0 then 1 else 0 end)))), flag_sum:(reduce .[] as $t ({}; reduce ($t.flags|to_entries[]) as $f (.; .[$f.key] += $f.value))), rush_miss_tix:(map(select(.rush_misses > 0))|length), lost_with_rush_miss:(map(select((.ticket_won|not) and .rush_misses > 0))|length), no_miss_rows:(map(.no_legs[]|select(.result=="miss"))|length), no_rows:(map(.no_legs[])|length), yes_miss_rows:(map(.yes_legs[]|select(.result=="miss"))|length), yes_rows:(map(.yes_legs[])|length)}' D/ticket_audit_placed.jsonl
```

## Verification (2026-12-27)

Each program was re-run to a temporary file in this folder, compared with `cmp`, and the temporary file removed.

| Program | Compared with | Result |
|---|---|---|
| D | `dep.jsonl` | identical (2 rows) |
| OLS | `ols.jsonl` | identical (3 rows) |
| RE | `rule_eval.jsonl` | identical (3 rows) |
| S2 on placed tickets | `ticket_audit_placed.jsonl` | identical (17 rows) |
| S1 on the Week 16 feed | `shadow_rush_rules_2026w16.jsonl` with `generated_at_utc` deleted from both | identical (43 rows) |

## Golden values

- Panel: 5,182 rows; floors 1,989 / 1,462 / 828 at 0.80 / 0.85 / 0.90.
- A1, floor 0.85, walk-forward 2023 to 2026 (1,140 legs): low third 353 legs 87.0% (rated 89.7%), mid 298 legs 90.9% (90.5%), high 361 legs 93.9% (89.8%), thin 128 legs 94.5% (89.9%). Underdog by 3.5 or more: 347 legs 85.6% (90.0%). Favoured by 3.5 or more: 560 legs 92.9% (90.1%).
- Cells, floor 0.85: LD 160 legs 83.1% (rated 89.9%); LN 193 legs 90.2% (89.5%); ND 311 legs 90.7% (90.0%); NN 476 legs 94.3% (90.0%).
- OLS, floor 0.85: spread slope +0.0244 per 6 points (z 3.30); high minus low +0.0685 (z 2.96), +0.0595 with the spread in the model (z 2.59); interaction `low_x_dog` −0.0376 (z −0.92). Unclipped `nx` slope z 0.66; clipped to 2.5 to 4.5, z 2.21.
- Walk-forward Brier, cell shifts against a global shift, test 2024 to 2026: −0.00164 ± 0.00053 (0.80), −0.00110 ± 0.00044 (0.85), −0.00031 ± 0.00034 (0.90).
- Dependence, floor 0.85: floor with own team winning +0.144 ± 0.027 (favourites +0.091, underdogs +0.219); hit 95.0% when the team wins, 85.2% when it loses; cross-game −0.008 ± 0.008; opposing backs +0.027 ± 0.061 (372 pairs); own quarterback floor +0.048 ± 0.038; own receivers −0.025 ± 0.016; `TC17` −0.039 ± 0.021 (underdog backs at 0.90: −0.109 ± 0.045).
- Script dependence by bucket (0.85): low +0.268 ± 0.059, mid +0.113 ± 0.058, high +0.042 ± 0.037, thin +0.124 ± 0.073.
- 2026 stuff rate against `nx`: correlation −0.565 on 518 player-games.
- S1: 43 rows; cells LD 11, LN 10, ND 10, NN 12; actions `ELIGIBLE` 5, `RANK_DOWN` 27, `SWITCH_PLAYER` 11; 26 top-level keys.
- S2: 17 tickets; `FAIL_STANDING_RULE` 13 (3 won), `WARN_SHADOW` 1, `PASS` 3; 25 NO rows (7 missed), 11 YES rows (2 missed); tickets with flag above zero: `RUSH_NO_CEILING` 11, `RUSH_YES_NOT_PROT` 3, `ANTI_SCRIPT_PAIR` 1, `MULTI_RUSH_FLOOR_GAME` 1, `ALIGNED_PAIR` 4, `IN_GAME` 2, `NESTED_RUNG` 0, `BAND` 0, `LD_CELL` 0, `DOG_RB_NO_OVER` 0.
- Fixtures: tagger 14 rows; audit 16 rows from 17 tickets (statuses: FAIL 5, WARN 5, PASS 6).

## Defects and edge behaviours (found by reading the stages and running the fixtures)

None of these changes a row of the two shipped outputs; each was checked against the real inputs. The Python port copies the same behaviour so that its tests can assert equality.

- **D1. Prefix collision in the name match (S2).** A ledger player is matched to the first panel row on his team whose name he starts with. Fixture `FIX-T12`: "Dan Dowling" is read as "Dan Dow" (cell LN instead of NN). Real inputs: no collision.
- **D2. Suffix on the panel side only (S2).** Panel "Cal Carter Jr." against ledger "Cal Carter" gives no match and cell `NA` (`FIX-T13`). A suffix on the ledger side matches ("James Cook III" against panel "James Cook").
- **D3. Player key is a display string (S2).** `NESTED_RUNG`, `BAND`, `MULTI_RUSH_FLOOR_GAME` and `RUSH_FLOOR_PLAYERS` group on the panel name, or on the ledger string when no panel row matches. Ledger strings from Dec 21 carry the rung ("Patrick Mahomes: 15+ rushing yards (NO)"), so two rungs on an unmatched player are not seen as nested (`FIX-T16`). Checked on the real tickets with the ticker player code (third dash-separated segment): no nested rung and no band exists, so the shipped zeros are right. Fix: key on the ticker code (`player_key_from_ticker` in the port, unused).
- **D4. Null team on a rushing leg (S2).** Every same-game YES moneyline or spread leg then counts as `ANTI_SCRIPT_PAIR` (`FIX-T14`). Real inputs: no rushing leg has a null team or game id.
- **D5. Own-team moneyline NO is not counted (S2).** `KXNFLGAME` NO on the back's own team is the same bet as the opponent winning, yet no flag fires (`FIX-T15`). Real inputs: no such leg shares a game with a YES rushing leg.
- **D6. Team totals are ignored (S2).** `KXNFLTEAMTOTAL` legs never enter a pair flag. Two real tickets (suffixes MZNGRATHN and E2I2NMAUR) pair an underdog back's floor with his own team's team-total NO; both tickets won. The dependence of a floor on a team total was not measured.
- **D7. Own-team spread NO is neutral (S2).** `KXNFLSPREAD` NO on the back's own team is counted nowhere (one real ticket, suffix 34LI2IMEF). `KXNFLSPREAD` NO on the opponent counts as aligned.
- **D8. Quarterback legs (S2).** A quarterback has no panel row: cell `NA`, `eff` reads "thin" (a label, not a measurement), `LD_CELL` and `DOG_RB_NO_OVER` can never fire, but team-based pair flags and the standing-rule flags do. The script correlations were measured on running backs only.
- **D9. In-game legs are counted (S2).** `IN_GAME` is informational; in-game legs still enter every other flag and the miss counts. Real tickets: 3 in-game NO rows (2 hit, 1 miss) on 2 tickets, so pre-game NO rows are 22 with 6 misses. Both tickets fail on other pre-game NO legs or on the in-game one alone (suffix BQJXZA24Y holds only the in-game NO leg).
- **D10. In-game flag is per leg, not per ticket (S2).** The leg table has one row per ticker and side (266 rows, 266 keys, no conflicts), so a leg reused on a later ticket inherits the first ticket's flag. The three in-game rushing legs each sit on one ticket.
- **D11. Legs without a leg-table row are invisible (S2).** A ledger row whose ticker and side are missing from the leg table has no `stat_group` and is skipped. Real inputs: 0 of 422 unmatched.
- **D12. Null ledger player (S2).** jq `startswith` fails on null when the team has panel rows, which stops the whole run. Real inputs: none.
- **D13. Matched back with a null spread (S2).** jq orders null below numbers, so the cell reads as an underdog (second letter D) while `DOG_RB_NO_OVER` requires a known spread. Real panel: no null spread.
- **D14. Unknown spread counts as not an underdog (S1).** `script` is "unknown", the cell second letter is N, and a not-low back can be `ELIGIBLE` (`Fixture NullSpreadMid`). All 43 real rows have a spread.
- **D15. Thin sample can be `ELIGIBLE` (S1).** Under 30 carries counts as not-low. One real row: Isiah Pacheco (15 carries, favoured by 6, no ladder).
- **D16. Null carries over the last four games read as a light role (S1).** jq `null < 10` is true (`Fixture NullCarriesL4`). Real rows: none null.
- **D17. No probability floor in either stage.** A Protected YES at a 72 cent ask passes S2 (real ticket suffix GE5MUZTLU). The floor check lives elsewhere.
- **D18. `NESTED_RUNG` also fires on the same rung held on both series** (standard and Protected), which is a duplicate, not a nested rung. It does catch a standard YES and a Protected YES at different rungs on a matched back (`FIX-T03`).

## Traps

- Python (`python3 -c`, script files) and DuckDB are refused in this runner. The port is unexecuted.
- `date` inside a batch of parallel calls prints the batch start.
- Legs are one per player-game: the tightest rung that clears the floor. Counting every qualifying rung repeats players and understates errors.
- `fav` is positive when the back's team is favoured. `sp` in `tg.jsonl` is positive when the home team is favoured.
- The fixed cuts 3.31 and 3.83 are the terciles of 2022 to 2025 legs at the 0.85 floor, so cells built with them carry slight look-ahead for 2023 to 2025. The walk-forward cells (`keep_nn`, `veto_ld` in RE) are the primary numbers.
- S1 output carries a run timestamp; delete `generated_at_utc` before comparing runs.
- `dep.jsonl` uses receiver floors at 0.85 for both rushing floors (0.85 and 0.90).
- The Week 16 ladder mids come from the Dec 26 18:20 UTC standard-series snapshot (no Protected tickers). One row (Sean Tucker, 40+ at 85 cents with 8 carries a game) looks like a mis-joined ladder inherited from the CLA-226 feed; not checked.
- A jq program containing the substring `git`, or the bare word `env`, is refused; `jq -f` is refused.
