# CLA-312 scripts: QB-cluster leg-selection rules

Written 2026-12-27. Every number in the report marked [M] came from the single-line `jq` programs below. Python and DuckDB were refused in this runner; the Python in report §6.2 was not executed.

Paths are shortened here. `R/` stands for `/workspace/master-betting/research/claude_architect/reports/` and `L/` for `/workspace/master-betting/research/loss_autopsy/`. Shell variables are refused in the runner, so each program was run with full paths.

## Inputs (read-only)

- `R/CLA-081_scripts/preds.jsonl`: walk-forward receiver rung probabilities (`p2`), `ks` = rungs, `y` = outcomes.
- `R/CLA-127_scripts/tg.jsonl`: team-games; `qs` listed starter, `ok` = expected starter equals listed, `x.py` starter yards, `e.mpy` expected starter's last-8 mean yards, `sc`/`osc` scores, `tl` closing total, `sp` closing spread (positive = home favoured).
- `R/CLA-217_scripts/tgp.jsonl`: expected-starter bucket `bk`, `w10`, `nh`, `itt`.
- `R/CLA-217_scripts/shadow_rows_placed_nfl.jsonl`: parsed placed Kalshi NFL legs.
- `L/legs_all.jsonl`: placed ticket-leg ledger.

## Outputs

| File | Rows | Content |
|---|---:|---|
| `ctx.json` | 1 object | Key `game|team` → `bk, w10, nh, itt, inacc, eqb, eqn, ok, py, att, miss, empy, qb, gt` |
| `rl.jsonl` | 4,377 | Receiver floor legs at `p2` ≥ 0.90, one per player and market: `g, s, w, tm, opp, pid, nm, mk, k, p, y, x, c` |
| `fl_all.jsonl` | 3 thresholds | Same legs at T 0.80, 0.85, 0.90 with `bk, w10, ok, py, empy, qm, itt, wk`. Dedupe to one leg per player with `group_by(g|tm|pid|T) | map(sort_by(.mk)|last)` (prefers yards) |
| `ql.jsonl` | 1,560 | Quarterback yardage floor legs: `g, s, w, tm, pid, mk:"py", k, p, y, x, mpy, ntr` |
| `tgc.jsonl` | 1,869 | Team-games with 0.90+ receiver floors: `n, S, Q, m, sq, sq2, sp, p1, y1, h2, e2, h3, e3, qb{k,p,y,z,x}`, context `c` |
| `tg2.jsonl` | 2 × 2,732 | Team-games at T 0.8 and 0.9 only: floor sums `nf, Sf, Qf, mf, spf, pf`, ceiling sums `nc, Sc, mc, spc`, same-player products `same, nsame` |
| `led_nfl.jsonl` | 422 | NFL rows of the ledger |
| `tix.jsonl` | 48 | Tickets: `cl[]` clusters (`k, qb, bk, n, qbleg, miss`), `maxc, clmiss, nm, nl, pnl, won, ingame` |

Symbols: `z = (y − p)/sqrt(p(1 − p))`; `S` = sum of z in a team-game, `Q` = sum of z squared, so the sum over pairs of z·z is `(S² − Q)/2`.

## Programs

**P1. Context lookup**

```
cat R/CLA-217_scripts/tgp.jsonl R/CLA-127_scripts/tg.jsonl | jq -c -n 'reduce inputs as $r ({}; ($r.g+"|"+$r.tm) as $k | if ($r|has("eqn")) then .[$k].bk = $r.bk | .[$k].w10 = $r.w10 | .[$k].nh = $r.nh | .[$k].itt = $r.itt | .[$k].inacc = $r.inacc | .[$k].eqb = $r.eqb | .[$k].eqn = $r.eqn elif ($r|has("qs")) then .[$k].ok = $r.ok | .[$k].py = $r.x.py | .[$k].att = $r.x.att | .[$k].miss = $r.x.miss | .[$k].empy = $r.e.mpy | .[$k].qb = $r.qb | .[$k].gt = $r.gt else . end)' > R/CLA-312_scripts/ctx.json
```

**P2. Receiver floor legs at three thresholds (`fl_all.jsonl`; `rl.jsonl` is the same with the single threshold 0.9 and the full context object)**

```
cat R/CLA-312_scripts/ctx.json R/CLA-081_scripts/preds.jsonl | jq -c -n 'input as $ctx | inputs | select(.kind=="p" and (.mk=="recy" or .mk=="rec") and .stub==0) | . as $r | $ctx[$r.g+"|"+$r.tm] as $c | (0.8, 0.85, 0.9) as $T | ([range(0;4) | select($r.p2[.] >= $T)] | max) as $i | select($i != null) | {T:$T, g:$r.g, s:$r.s, wk:($r.s*100+$r.w), tm:$r.tm, pid:$r.pid, mk:$r.mk, k:$r.ks[$i], p:$r.p2[$i], y:$r.y[$i], bk:$c.bk, w10:$c.w10, ok:$c.ok, py:$c.py, empy:$c.empy, qm:$c.miss, itt:$c.itt}' > R/CLA-312_scripts/fl_all.jsonl
```

**P3. Quarterback floor legs (walk-forward ratio distribution)**

```
jq -s -c '(map(select(.e != null and .e.mpy != null and .ok==1 and .x.miss==0 and .gt=="REG"))) as $D | (2022,2023,2024,2025,2026) as $S | ($D | map(select(.s < $S) | (.x.py / .e.mpy)) | sort) as $R | ($R|length) as $n | $D[] | select(.s==$S) | . as $r | [125,150,175,200,225,250] as $KS | ($KS | map(((. - 0.5)/$r.e.mpy) as $v | ($R | bsearch($v)) as $ix | (if $ix < 0 then (0 - 1 - $ix) else $ix end) as $ins | (($n - $ins + 0.5)/($n + 1)))) as $P | ([range(0;6) | select($P[.] >= 0.9)] | max) as $i | select($i != null) | {g:$r.g, s:$r.s, w:$r.w, tm:$r.tm, pid:$r.qb, mk:"py", k:$KS[$i], p:$P[$i], y:(if $r.x.py >= $KS[$i] then 1 else 0 end), x:$r.x.py, mpy:$r.e.mpy, ntr:$n}' R/CLA-127_scripts/tg.jsonl > R/CLA-312_scripts/ql.jsonl
```

**P4. Bucket scoring (report §3.1, §3.2 yard bands)**

```
jq -s -c 'def st: (map(.y - .p)|add) as $a | length as $n | ($a/$n) as $gap | (group_by(.wk)|map({a:(map(.y - .p)|add), b:length})) as $W | {n:$n, wks:($W|length), hit:((map(.y)|add)/$n), p:((map(.p)|add)/$n), gap:$gap, se:(($W|map((.a - $gap*.b)|.*.)|add|sqrt)/$n), brier:((map((.y - .p)|.*.)|add)/$n)}; (group_by(.g+"|"+.tm+"|"+.pid+"|"+(.T|tostring)) | map(sort_by(.mk)|last)) | group_by(.T) | map({T:.[0].T, all:st, by_bk:(group_by(.bk)|map({k:.[0].bk}+st)), w10:(map(select(.w10==1))|st), changed:(map(select(.ok==0))|st), same:(map(select(.ok==1))|st), half1_inacc:(map(select(.s<=2024 and .bk=="inaccurate"))|st), half2_inacc:(map(select(.s>=2025 and .bk=="inaccurate"))|st), py_band:(map(select(.qm==0)) | group_by(if .py < 150 then 0 elif .py < 200 then 1 elif .py < 250 then 2 else 3 end) | map({band:(.[0].py | if . < 150 then "u150" elif . < 200 then "150-199" elif . < 250 then "200-249" else "250+" end)}+st))})' R/CLA-312_scripts/fl_all.jsonl
```

Worst tenth by season and the under-60% state (T 0.85): same dedupe, then `map(select(.w10==1))|group_by(.s)` and `select(.ok==1 and .empy != null and .py < 0.6*.empy)`.

**P5. Low-volume frequency by bucket (§3.2)**

```
jq -c 'to_entries | map(select(.key[0:4] >= "2022" and .value.gt == "REG" and .value.miss == 0 and .value.bk != null) | .value) | def rate(f): (map(select(f))|length) / length; {all:{n:length, u150:rate(.py < 150), u125:rate(.py < 125), u100:rate(.py < 100)}, by_bk:(group_by(.bk)|map({k:.[0].bk, n:length, u150:rate(.py < 150), u125:rate(.py < 125), u100:rate(.py < 100), itt:((map(.itt)|add)/length)})), w10:(map(select(.w10==1))|{n:length, u150:rate(.py < 150), u125:rate(.py < 125), u100:rate(.py < 100), itt:((map(.itt)|add)/length)}), changed:(map(select(.ok==0))|{n:length, u150:rate(.py < 150), u125:rate(.py < 125), u100:rate(.py < 100)}), same:(map(select(.ok==1))|{n:length, u150:rate(.py < 150), u125:rate(.py < 125), u100:rate(.py < 100)}), ratio_bk:(map(select(.ok==1 and .empy != null)) | group_by(.bk) | map({k:.[0].bk, n:length, r60:rate(.py < 0.6*.empy), r50:rate(.py < 0.5*.empy)}))}' R/CLA-312_scripts/ctx.json
```

**P6. Team-game sums for floors and ceilings (`tg2.jsonl`) and the pair summary (§3.3, §3.4)**

```
cat R/CLA-312_scripts/ctx.json R/CLA-081_scripts/preds.jsonl | jq -c -n 'def z($y;$p): (($y - $p)/(($p*(1 - $p))|sqrt)); input as $ctx | [inputs | select(.kind=="p" and (.mk=="recy" or .mk=="rec") and .stub==0)] | group_by(.g+"|"+.tm) | .[] | . as $rows | $ctx[$rows[0].g+"|"+$rows[0].tm] as $cx | (0.8, 0.9) as $T | ($rows | group_by(.pid) | map(. as $pr | ($pr|map(select(.mk=="recy"))|first) as $ry | ($pr|map(select(.mk=="rec"))|first) as $rc | (if $ry then ([range(0;4)|select($ry.p2[.] >= $T)]|max) else null end) as $i | (if $rc then ([range(0;4)|select($rc.p2[.] >= $T)]|max) else null end) as $j | (if $ry then ([range(4;7)|select($ry.p2[.] <= 0.1)]|min) else null end) as $c | {f:(if $i != null then {p:$ry.p2[$i], y:$ry.y[$i]} elif $j != null then {p:$rc.p2[$j], y:$rc.y[$j]} else null end), c:(if $c != null then {p:(1 - $ry.p2[$c]), y:(1 - $ry.y[$c])} else null end)} | {zf:(if .f then z(.f.y;.f.p) else null end), zc:(if .c then z(.c.y;.c.p) else null end), f:.f, c:.c})) as $P | ($P|map(select(.zf != null))) as $F | ($P|map(select(.zc != null))) as $C | {T:$T, g:$rows[0].g, tm:$rows[0].tm, s:$rows[0].s, wk:($rows[0].s*100+$rows[0].w), bk:$cx.bk, w10:$cx.w10, ok:$cx.ok, py:$cx.py, empy:$cx.empy, qmiss:$cx.miss, nf:($F|length), Sf:(($F|map(.zf)|add) // 0), Qf:(($F|map(.zf*.zf)|add) // 0), mf:(($F|map(1 - .f.y)|add) // 0), spf:(($F|map(.f.p)|add) // 0), pf:(($F|map(.f.p)|reduce .[] as $p (1; . * $p))), nc:($C|length), Sc:(($C|map(.zc)|add) // 0), mc:(($C|map(1 - .c.y)|add) // 0), spc:(($C|map(.c.p)|add) // 0), same:(($P|map(select(.zf != null and .zc != null)|.zf*.zc)|add) // 0), nsame:($P|map(select(.zf != null and .zc != null))|length)}' > R/CLA-312_scripts/tg2.jsonl
```

```
jq -s -c 'def corr(nu; de): (map(de)|add) as $d | (map(nu)|add) as $n | ($n/$d) as $r | (group_by(.wk)|map({a:(map(nu)|add), b:(map(de)|add)})) as $W | {pairs:$d, r:$r, se:(($W|map((.a - $r*.b)|.*.)|add|sqrt)/$d)}; group_by(.T) | map({T:.[0].T, tg:length, floors:(map(.nf)|add), floor_miss:((map(.mf)|add)/(map(.nf)|add)), floor_p:((map(.spf)|add)/(map(.nf)|add)), ceils:(map(.nc)|add), ceil_miss:((map(.mc)|add)/(map(.nc)|add)), ceil_p:((map(.spc)|add)/(map(.nc)|add)), ff:corr((.Sf*.Sf - .Qf)/2; .nf*(.nf - 1)/2), fc_other:corr(.Sf*.Sc - .same; .nf*.nc - .nsame), fc_same_player:corr(.same; .nsame), comiss_obs:(map(.mf*(.mf - 1)/2)|add), cond:((map(.mf*(.mf - 1))|add)/(map(.mf*(.nf - 1))|add)), pairmiss:((map(.mf*(.nf - 1))|add)/(map(.nf*(.nf - 1))|add)), stack2:(map(select(.nf==2))|{n:length, allhit:((map(select(.mf==0))|length)/length), prod:((map(.pf)|add)/length)}), stack3p:(map(select(.nf>=3))|{n:length, legs:(map(.nf)|add), allhit:((map(select(.mf==0))|length)/length), prod:((map(.pf)|add)/length), two_plus_miss:((map(select(.mf>=2))|length)/length)})})' R/CLA-312_scripts/tg2.jsonl
```

**P7. Cross-team, cross-game placebo, and the two quarterbacks in one game (§3.3)**

```
jq -s -c 'def corr(nu; de): (map(de)|add) as $d | (map(nu)|add) as $n | ($n/$d) as $r | (group_by(.wk)|map({a:(map(nu)|add), b:(map(de)|add)})) as $W | {pairs:$d, r:$r, se:(($W|map((.a - $r*.b)|.*.)|add|sqrt)/$d)}; map(select(.T==0.8 and .nf>0)) | {cross_team_same_game:(group_by(.g)|map(select(length==2)|{wk:.[0].wk, nu:(.[0].Sf*.[1].Sf), de:(.[0].nf*.[1].nf)})|corr(.nu; .de)), cross_game_same_week:(group_by(.wk)|map(. as $w | ($w|group_by(.g)|map({S:(map(.Sf)|add), n:(map(.nf)|add)})) as $G | {wk:$w[0].wk, nu:((($G|map(.S)|add) as $A | $A*$A - ($G|map(.S*.S)|add))/2), de:((($G|map(.n)|add) as $N | $N*$N - ($G|map(.n*.n)|add))/2)})|corr(.nu; .de))}' R/CLA-312_scripts/tg2.jsonl
```

```
jq -s -c 'def z: ((.y - .p) / ((.p * (1 - .p)) | sqrt)); group_by(.g) | map(select(length==2)) | {games:length, r:((map((.[0]|z)*(.[1]|z))|add)/length), both_hit:((map(.[0].y*.[1].y)|add)/length), prod:((map(.[0].p*.[1].p)|add)/length), both_miss:(map(select(.[0].y==0 and .[1].y==0))|length), exp_both_miss:(map((1 - .[0].p)*(1 - .[1].p))|add), se_r:((map((.[0]|z)*(.[1]|z))) as $v | (($v|add)/($v|length)) as $m | ((($v|map((. - $m)|.*.)|add)/($v|length))|sqrt)/(($v|length)|sqrt))}' R/CLA-312_scripts/ql.jsonl
```

**P8. Team-game table with the quarterback leg (`tgc.jsonl`) and quarterback-to-receiver dependence (§3.3, §3.4)**

```
cat R/CLA-312_scripts/rl.jsonl R/CLA-312_scripts/ql.jsonl | jq -s -c 'def z: ((.y - .p) / ((.p * (1 - .p)) | sqrt)); (map(select(.mk=="py")) | reduce .[] as $q ({}; .[$q.g+"|"+$q.tm] = $q)) as $QB | map(select(.mk != "py")) | group_by(.g+"|"+.tm+"|"+.pid) | map(sort_by(.mk) | last) | group_by(.g+"|"+.tm) | .[] | . as $a | (sort_by(0 - .p)) as $o | ($a | map(z)) as $z | ($a | map(1 - .p)) as $q | ($a|map(1 - .y)|add) as $m | ($QB[$a[0].g+"|"+$a[0].tm]) as $qb | {g:$a[0].g, tm:$a[0].tm, s:$a[0].s, wk:($a[0].s*100+$a[0].w), c:$a[0].c, n:($a|length), S:($z|add), Q:($z|map(.*.)|add), m:$m, sq:($q|add), sq2:($q|map(.*.)|add), sp:($a|map(.p)|add), p1:$o[0].p, y1:$o[0].y, h2:(if ($o|length)>=2 then $o[0].y*$o[1].y else null end), e2:(if ($o|length)>=2 then $o[0].p*$o[1].p else null end), h3:(if ($o|length)>=3 then $o[0].y*$o[1].y*$o[2].y else null end), e3:(if ($o|length)>=3 then $o[0].p*$o[1].p*$o[2].p else null end), qb:(if $qb then {k:$qb.k,p:$qb.p,y:$qb.y,z:($qb|z),x:$qb.x} else null end)}' > R/CLA-312_scripts/tgc.jsonl
```

```
jq -s -c 'map(select(.qb != null)) | def corr(nu; de): (map(de)|add) as $d | (map(nu)|add) as $n | ($n/$d) as $r | (group_by(.wk)|map({a:(map(nu)|add), b:(map(de)|add)})) as $W | {pairs:$d, r:$r, se:(($W|map((.a - $r*.b)|.*.)|add|sqrt)/$d)}; {tg:length, qb_recv:corr(.qb.z*.S; .n), recv_miss_given_qb_miss:(map(select(.qb.y==0))|{tg:length, legs:(map(.n)|add), miss:((map(.m)|add)/(map(.n)|add))}), recv_miss_given_qb_hit:(map(select(.qb.y==1))|{tg:length, legs:(map(.n)|add), miss:((map(.m)|add)/(map(.n)|add))}), qb_top1:{n:length, both:((map(.qb.y*.y1)|add)/length), prod:((map(.qb.p*.p1)|add)/length)}, qb_top2:(map(select(.h2 != null))|{n:length, all:((map(.qb.y*.h2)|add)/length), prod:((map(.qb.p*.e2)|add)/length)}), by_bk:(group_by(.c.bk)|map({k:.[0].c.bk, tg:length, r:corr(.qb.z*.S; .n)})), h1:(map(select(.s<=2023))|corr(.qb.z*.S; .n)), h2:(map(select(.s>=2024))|corr(.qb.z*.S; .n))}' R/CLA-312_scripts/tgc.jsonl
```

**P9. Tail legs against passing floors in the same game (§3.5)**

```
cat R/CLA-127_scripts/tg.jsonl R/CLA-312_scripts/fl_all.jsonl R/CLA-312_scripts/ql.jsonl | jq -s -c 'def zz($y;$p): (($y - $p)/(($p*(1 - $p))|sqrt)); ["TC14","TC17","TC21","TF14","TF17","TF21","SF17"] as $KS | (map(select(.qs != null and .home==1 and .sc != null and .tl != null)) | map({g, s, tot:(.sc+.osc), tl, asp:(.sp|fabs), fm:(if .sp >= 0 then (.sc - .osc) else (.osc - .sc) end)} | . + {c:{TC14:(if .tot < .tl + 14 then 1 else 0 end), TC17:(if .tot < .tl + 17 then 1 else 0 end), TC21:(if .tot < .tl + 21 then 1 else 0 end), TF14:(if .tot > .tl - 14 then 1 else 0 end), TF17:(if .tot > .tl - 17 then 1 else 0 end), TF21:(if .tot > .tl - 21 then 1 else 0 end), SF17:(if .fm < .asp + 17 then 1 else 0 end)}})) as $GC | (reduce ((2022,2023,2024,2025,2026) as $S | ($GC|map(select(.s < $S))) as $tr | {S:$S, p:($KS | map(. as $k | {key:$k, value:(($tr|map(.c[$k])|add)/($tr|length))}) | from_entries)}) as $e ({}; .[$e.S|tostring] = $e.p)) as $BP | (reduce $GC[] as $x ({}; .[$x.g] = $x)) as $GM | (map(select(.mk=="py"))) as $QL | (map(select(.T==0.85)) | group_by(.g+"|"+.tm+"|"+.pid) | map(sort_by(.mk)|last)) as $RL | def run($L): $KS | map(. as $k | {k:$k} + ($L | map(select($GM[.g] != null) | . as $l | $GM[$l.g] as $gm | $BP[($l.s|tostring)][$k] as $bp | {wk:($l.wk // ($l.s*100+$l.w)), v:(zz($l.y;$l.p) * zz($gm.c[$k];$bp)), both:($l.y*$gm.c[$k]), pr:($l.p*$bp), th:$gm.c[$k]}) | length as $n | ((map(.v)|add)/$n) as $r | {n:$n, r:$r, se:((group_by(.wk)|map((map(.v)|add) - $r*length)|map(.*.)|add|sqrt)/$n), tail_hit:((map(.th)|add)/$n), both:((map(.both)|add)/$n), prod:((map(.pr)|add)/$n)})); {qb:run($QL), recv:run($RL)}'
```

**P10. Ledger tickets and clusters (`tix.jsonl`, §3.6)**

```
grep '"sport": "nfl"' L/legs_all.jsonl > R/CLA-312_scripts/led_nfl.jsonl
cat R/CLA-217_scripts/shadow_rows_placed_nfl.jsonl R/CLA-312_scripts/led_nfl.jsonl | jq -s -c '(map(select(.feature_set != null)) | reduce .[] as $r ({}; .[$r.ticker+"|"+$r.side] = {sg:$r.stat_group, fam:$r.leg_family, gid:$r.game_id, tm:$r.team, ig:$r.placed_in_game, qb:$r.starter_name, bk:$r.qb_acc_bucket})) as $M | map(select(.combo != null)) | group_by(.combo) | .[] | . as $L | ($L | map(. + ($M[.ticker+"|"+.side] // {}))) as $J | ($J | map(select(.side=="yes" and (.sg=="qb_passing" or .sg=="receiving"))) | group_by(.gid+"|"+.tm) | map({k:(.[0].gid+"|"+.[0].tm), qb:.[0].qb, bk:.[0].bk, n:length, qbleg:(map(select(.sg=="qb_passing"))|length), miss:(map(select(.result=="miss"))|length)})) as $CL | {combo:$L[0].combo, date:$L[0].date, placed:$L[0].placed, won:$L[0].ticket_won, pnl:$L[0].ticket_pnl, nl:$L[0].ticket_n_legs, nm:$L[0].ticket_n_missed, nfl:($L|length), nflmiss:($J|map(select(.result=="miss"))|length), ingame:($J|map(select(.ig==true))|length), nomap:($J|map(select(.sg==null))|length), cl:$CL, maxc:(($CL|map(.n)|max) // 0), clmiss:(($CL|map(.miss)|add) // 0)}' > R/CLA-312_scripts/tix.jsonl
```

Summaries over `tix.jsonl` are `group_by(.date)` counts of `maxc >= 1/2/3`, `clmiss >= 1`, `(.won|not) and .clmiss == .nm` (lost to cluster legs alone), and per-cluster ticket counts via `.cl[]`.

**P11. Same-game NO-Over pairings on placed tickets (§3.6)**

```
cat R/CLA-217_scripts/shadow_rows_placed_nfl.jsonl R/CLA-312_scripts/led_nfl.jsonl | jq -s -c '(map(select(.feature_set != null)) | reduce .[] as $r ({}; .[$r.ticker+"|"+$r.side] = {sg:$r.stat_group, fam:$r.leg_family, gid:$r.game_id, tm:$r.team, series:$r.series})) as $M | map(select(.combo != null) | . + ($M[.ticker+"|"+.side] // {})) | group_by(.combo) | map(. as $T | ($T|map(select(.side=="yes" and (.sg=="qb_passing" or .sg=="receiving"))|.gid)|unique) as $pg | ($T|map(select(.series=="KXNFLTOTAL" and .side=="no")|.gid)|unique) as $ng | ($T|map(select(.series=="KXNFLTEAMTOTAL" and .side=="no")|.gid)|unique) as $tg | ($T|map(select(.series=="KXNFLTOTAL" and .side=="yes")|.gid)|unique) as $yg | {date:$T[0].date, won:$T[0].ticket_won, game_no:(($pg - ($pg - $ng))|length), team_no:(($pg - ($pg - $tg))|length), game_yes:(($pg - ($pg - $yg))|length)}) | {tickets:length, game_total_no_same_game:(map(select(.game_no > 0))|length), team_total_no_same_game:(map(select(.team_no > 0))|length), either:(map(select(.game_no > 0 or .team_no > 0))|length), game_total_yes_same_game:(map(select(.game_yes > 0))|length)}'
```

A first version matched the series with `test("TOTAL")`, which also catches `KXNFLTEAMTOTAL` and returned 10 tickets instead of 8. Match the series name exactly.

**P12. Band and nested-rung count on placed tickets (§3.6)**

Join as in P11 with `stat` and `threshold`, keep `stat_group` in `qb_passing`, `receiving`, `rushing`, then per ticket `group_by(.player+"|"+.stat)` and test for both sides present (band) or `group_by(.player+"|"+.stat+"|"+.side)` with length above 1 (nested). Result: 35 tickets with props, 0 band, 1 nested.

**P13. Worked-example arithmetic (§3.4, §4.6, §5)**

```
jq -n -c 'def sd($p): (($p*(1 - $p))|sqrt); def cv($r;$a;$b): ($r*sd($a)*sd($b)); {pair_ratio:(1 + cv(0.102;0.92;0.927)/(0.92*0.927)), triple_ratio:(1 + 2*cv(0.102;0.92;0.927)/(0.92*0.927) + cv(0.029;0.927;0.927)/(0.927*0.927)), no_over17_qb:cv(0 - 0.080;0.92;0.874), no_over17_recv:cv(0 - 0.048;0.887;0.874), ex3:{prod:(0.93*0.92*0.92*0.90), same:(0.93*0.92*0.92*0.90*(1 + 2*cv(0.102;0.93;0.92)/(0.93*0.92) + cv(0.008;0.92;0.92)/(0.92*0.92) + cv(0 - 0.080;0.93;0.90)/(0.93*0.90) + 2*cv(0 - 0.048;0.92;0.90)/(0.92*0.90))), cross:(0.93*0.92*0.92*0.90*(1 + 2*cv(0.102;0.93;0.92)/(0.93*0.92) + cv(0.008;0.92;0.92)/(0.92*0.92)))}, dabble:{all16:(pow(0.88;16)), with_band:(pow(0.88;16)*(0.88 + 0.90 - 1)/(0.88*0.90))}, n_for_3pt_at_t3:((0.887*0.113)/pow(0.03/3;2))}'
```

## Traps met in this run

- `tg2.jsonl` holds thresholds 0.8 and 0.9 only; a filter on 0.85 returns nothing. Use `fl_all.jsonl` for 0.85.
- `date` inside a parallel batch prints the batch start. The whole brief took about 25 minutes.
- The bucket in `ctx.json` is the expected starter's; `py` is the listed starter's yards. They are different men when `ok == 0`.
- Rows in `rl.jsonl` are one per player and market; dedupe to one per player before pair work, or same-player yards and receptions legs inflate the correlation.
