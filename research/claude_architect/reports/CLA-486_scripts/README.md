# CLA-486 scripts: follow-through on CLA-450 (combo eligibility post-mortem)

Built 2026-12-27, 23:28 to about 23:55 PT, by Claude Architect Worker 7. Run from the repo root. Every input is an earlier report's extract or the quote-only prewarm pool. No SQLite database or parquet file was opened. No Dec 27+ game result was read. `python3 -c "print(1)"` was refused ("requires approval"), so every number comes from the single-line `jq` programs below, run exactly as written.

| Output | Content |
|---|---|
| `tickets486.jsonl` | 277 placed tickets, one row each: `ticket, d, tag, stake, contracts, won, n, m, legs[{u, a, y, f, cls, fam, game, gr, sport}]` |
| `q1_g1_threshold_sweep.jsonl` | protected-floor drop at t = 0.90…0.98, with and without unpriced protected legs: rescues, random-drop null, winners hurt |
| `q2_walkforward_threshold_cf.jsonl` | ticket counterfactual with the walk-forward threshold (Dec 21 0.91, later 0.95), the YES-floor variant, and fixed 0.95 / 0.96 |
| `q3_reuse_cap_cf.jsonl` | reuse cap 2 / 3 / 4 copies per slate (tickets in tag order) |
| `q4_reuse_vs_accuracy.jsonl` | unique-leg × slate hit vs ask by copy count; all, clean of E6/E1/E2E3, and E6 only |
| `q5_compliance_cascade.json` | research rule set (NO ceilings allowed): compliant-as-placed, all-hit after the drop, by remaining multiple |
| `q5b_cascade_live_rules_plus_gates.json` | the same with player NO ceilings blocked (live placer rule) |
| `q6_pool_2326_lint.json` | 23:26 pool summary and drift against CLA-450's 22:38 shadow |
| `q7_g1_walkforward_brier.json` | per-slate gate bucket: hit, ask, walk-forward offset, Brier at ask vs offset |
| `q8_fill_size_all62.json` | ln(filled/posted) on ln(posted), 62 fills, HC0 SE, bucket means |
| `q9_g1_family_cells.json` | Dec 22–26 protected floors under 95¢ / 95¢+ / 95–96¢, and by family; game-clustered |
| `q10_booster_same_game.json` | first pass of booster dependence (includes NCAAB; superseded by q12) |
| `q11_team_class_halves.json` | alt-spread NO under 90¢ and tail-total NO, by half and sport, game-clustered |
| `q12_booster_conditional.json` | core-five tail-total NO conditional on same-game partners |
| `shadow_cla486_pool_20261228_2326.jsonl` | schema `cla486.combo_elig_shadow.v2`, 83 legs, ungraded |
| `port_desk_check.md` | fork desk-check of `CLA-450_scripts/cla450_combo_elig_lint.py` |

Paths below use `R=research/claude_architect/reports` for readability only. The runner refuses shell variables in redirects, so the real calls spelled every path out in full. Replace `$R` with that path before running.

## tickets486.jsonl

```
cat $R/CLA-441_scripts/tk441.jsonl $R/CLA-450_scripts/legs450.jsonl | jq -n -c 'reduce inputs as $r ({}; if ($r|has("legs")) then .[$r.ticket].h = {contracts:$r.contracts, won:$r.won} else .[$r.ticket].l += [{u:($r.tk+"|"+$r.sd), a:$r.a, y:$r.y, f:$r.f, cls:$r.cls, fam:$r.fam, game:$r.game, gr:$r.gr, sport:$r.sport, d:$r.d, tag:$r.tag, stake:$r.stake}] end) | to_entries[] | select(.value.l != null) | {ticket:.key, d:.value.l[0].d, tag:.value.l[0].tag, stake:.value.l[0].stake, contracts:.value.h.contracts, won:.value.h.won, n:(.value.l|length), m:(.value.l|map(select(.y==0))|length), legs:(.value.l|map(del(.d,.tag,.stake)))}' > $R/CLA-486_scripts/tickets486.jsonl
```
Golden: `[277,4,661.14,4,0]` (tickets, won, stake, zero-miss tickets, won≠zero-miss).

## q1 threshold sweep

```
jq -s -c 'def hyp($n;$m;$k): if $k < $m or ($n-$k) < 2 then 0 else reduce range(0;$m) as $i (1; . * ($k-$i)/($n-$i)) end; . as $T | [0.90,0.92,0.94,0.95,0.96,0.97,0.98][] as $t | [false,true][] as $np | ($T | map(. as $tk | (.legs|map(select(.cls=="PROT_FLOOR_YES" and ((.a != null and .a < $t) or (.a == null and $np))))) as $D | {won, n, m, k:($D|length), dm:($D|map(select(.y==0))|length), dexp:($D|map(1-(.a//0.85))|add // 0), rem:(.n - ($D|length))})) as $R | {t:$t, null_prot_dropped:$np, tickets_touched:($R|map(select(.k>0))|length), legs_dropped:($R|map(.k)|add), dropped_misses:($R|map(.dm)|add), dropped_exp_miss:($R|map(.dexp)|add|.*10|round/10), rescued:($R|map(select((.won|not) and .k>0 and .dm==.m and .rem>=2))|length), null:($R|map(select(.won|not) | hyp(.n;.m;.k))|add|.*100|round/100), winners_hurt:($R|map(select(.won and .k>0))|length)}' $R/CLA-486_scripts/tickets486.jsonl
```
Golden at t = 0.96: rescued 23, null 5.85 (matches CLA-450).

## Walk-forward threshold (printed, not saved; values in report section 2.2)

```
jq -s -c '(map(select((.cls=="PROT_FLOOR_YES" or .cls=="STD_PROP_YES") and .a != null)) | group_by(.tk+.sd) | map({a:(map(.a)|add/length), y:.[0].y, d:.[0].d, p:(.[0].cls=="PROT_FLOOR_YES")})) as $U | ([$U[]|select(.p)|.d]|unique) as $D | [ $D[] as $d | ($U|map(select(.d < $d))) as $P | {d:$d, prior:($P|length), prior_prot:($P|map(select(.p))|length), t: ( [range(90;98)] | map(. as $c | ($P|map(select(.a*100 >= $c - 0.001))) as $S | select(($S|length) >= 10 and (($S|map(.y)|add)/($S|length) - ($S|map(.a)|add)/($S|length)) >= 0)) | first // null ), cells: ([92,94,95,96,97] | map(. as $c | ($P|map(select(.a*100 >= $c - 0.001))) as $S | [$c, ($S|length), (if ($S|length)>0 then (($S|map(.y)|add)/($S|length) - ($S|map(.a)|add)/($S|length))*1000|round/10 else null end)]))} ]' $R/CLA-450_scripts/legs450.jsonl
```
The protected-only variant is the same program with the first `select` restricted to `.cls=="PROT_FLOOR_YES"`.

## q2 walk-forward counterfactual

```
jq -s -c 'def hyp($n;$m;$k): if $k < $m or ($n-$k) < 2 then 0 else reduce range(0;$m) as $i (1; . * ($k-$i)/($n-$i)) end; def thr($v; $d): if $v=="fixed95" then 0.95 elif $v=="fixed96" then 0.96 elif $d=="2026-12-21" then 0.91 else 0.95 end; def flag($v; $cls): if $v=="wf_yes" then ($cls=="PROT_FLOOR_YES" or $cls=="STD_PROP_YES") else $cls=="PROT_FLOOR_YES" end; . as $T | ["wf_prot","wf_yes","fixed95","fixed96"][] as $v | ($T | map(. as $tk | thr($v; .d) as $t | (.legs|map(select(flag($v; .cls) and .a != null and .a < $t))) as $D | {won, n, m, stake, contracts, k:($D|length), dm:($D|map(select(.y==0))|length), dexp:($D|map(1-.a)|add // 0), pa:($D|map(.a)|reduce .[] as $x (1; . * $x)), rem:(.n - ($D|length))}) | map(. + {resc:((.won|not) and .k>0 and .dm==.m and .rem>=2)}) | map(. + {pnl_cf:(if .rem < 2 then 0 elif (.dm==.m) and (.contracts != null) then .contracts*.pa - .stake else 0 - .stake end), pnl:(if .won then .contracts - .stake else 0 - .stake end)})) as $R | {v:$v, touched:($R|map(select(.k>0))|length), legs_dropped:($R|map(.k)|add), dropped_misses:($R|map(.dm)|add), exp:($R|map(.dexp)|add|.*10|round/10), rescued:($R|map(select(.resc))|length), null:($R|map(select(.won|not)|hyp(.n;.m;.k))|add|.*100|round/100), pnl:($R|map(.pnl)|add|.*100|round/100), pnl_cf:($R|map(.pnl_cf)|add|.*100|round/100), rescued_gross:($R|map(select(.resc)|.contracts*.pa)|add|.*100|round/100)}' $R/CLA-486_scripts/tickets486.jsonl
```

## q3 reuse cap

```
jq -s -c 'def hyp($n;$m;$k): if $k < $m or ($n-$k) < 2 then 0 else reduce range(0;$m) as $i (1; . * ($k-$i)/($n-$i)) end; . as $T | [2,3,4][] as $cap | ($T | group_by(.d) | map(sort_by(.tag, .ticket) | reduce .[] as $t ({seen:{}, out:[]}; . as $s | ($t.legs | reduce .[] as $l ({seen:$s.seen, dl:[]}; if ((.seen[$l.u] // 0) >= $cap) then .dl += [$l] else .seen[$l.u] = ((.seen[$l.u] // 0) + 1) end)) as $r | {seen:$r.seen, out:($s.out + [$t + {D:$r.dl}])}) | .out[]) | map({won, n, m, stake, contracts, k:(.D|length), dm:(.D|map(select(.y==0))|length), dexp:(.D|map(1-(.a//0.85))|add // 0), pa:(.D|map(.a//0.85)|reduce .[] as $x (1; . * $x)), rem:(.n-(.D|length)), e6:(.D|map(select(.cls=="PROT_FLOOR_YES" and .a != null and .a < 0.96))|length)})) as $R | {cap:$cap, touched:($R|map(select(.k>0))|length), legs_dropped:($R|map(.k)|add), dropped_e6:($R|map(.e6)|add), dropped_misses:($R|map(.dm)|add), exp:($R|map(.dexp)|add|.*10|round/10), rescued:($R|map(select((.won|not) and .k>0 and .dm==.m and .rem>=2))|length), null:($R|map(select(.won|not)|hyp(.n;.m;.k))|add|.*100|round/100), winners_hurt:($R|map(select(.won and .k>0))|length)}' $R/CLA-486_scripts/tickets486.jsonl
```

## q4 reuse vs accuracy

```
jq -s -c 'map(select(.a != null)) | group_by(.tk+"|"+.sd+"|"+.d) | map({c:length, a:(map(.a)|add/length), y:.[0].y, d:.[0].d, e6:(.[0].cls=="PROT_FLOOR_YES" and (map(.a)|add/length) < 0.96), bad:(.[0].sport=="ncaab" or .[0].cls=="STD_PROP_YES")}) | [ ["all", .], ["clean_of_E6_E1_E2E3", map(select((.e6|not) and (.bad|not)))], ["E6_only", map(select(.e6))] ][] as [$lab, $S] | {set:$lab, cells:($S | group_by(if .c==1 then 1 elif .c<=3 then 2 elif .c<=7 then 4 else 8 end) | map({copies_from:(if .[0].c==1 then 1 elif .[0].c<=3 then 2 elif .[0].c<=7 then 4 else 8 end), n:length, hit:((map(.y)|add/length)*1000|round/10), ask:((map(.a)|add/length)*1000|round/10), gap:(((map(.y)|add) - (map(.a)|add))/length*1000|round/10), ticket_legs:(map(.c)|add), z:( (group_by(.d) | map((map(.y)|add) - (map(.a)|add))) as $g | (($g|add) / ((($g|map(.*.)|add) // 0)|sqrt + 0.000001)) * 100 | round/100)}))}' $R/CLA-450_scripts/legs450.jsonl
```

## q5 / q5b cascades

```
jq -s -c 'def bad($l; $d): ($l.sport=="ncaab") or ($l.cls=="STD_PROP_YES") or ($l.a == null) or ($l.a < 0.80) or ($l.cls=="PROT_FLOOR_YES" and $l.a < (if $d=="2026-12-21" then 0.91 else 0.95 end)) or ($l.cls=="ALT_SPREAD_NO" and $l.a < 0.90); def mb($x): if $x < 2 then "lt2x" elif $x < 10 then "2-10x" elif $x < 50 then "10-50x" elif $x < 100 then "50-100x" elif $x < 250 then "100-250x" else "250x+" end; map(. as $t | (.legs|map(select(bad(.; $t.d)|not))) as $K | {d, won, compliant_as_placed:(($K|length) == .n), kept:($K|length), allhit:(($K|length) >= 2 and ($K|all(.y==1))), mult:($K|map(1/.a)|reduce .[] as $x (1; . * $x)), exp_hit:($K|map(.a)|reduce .[] as $x (1; . * $x))}) | {tickets:length, compliant_as_placed:(map(select(.compliant_as_placed))|length), compliant_as_placed_won:(map(select(.compliant_as_placed and .won))|length), kept_ge2:(map(select(.kept>=2))|length), allhit_after_drop:(map(select(.allhit))|length), exp_allhit_at_ask:(map(select(.kept>=2)|.exp_hit)|add*100|round/100), by_mult:(map(select(.kept>=2)) | group_by(mb(.mult)) | map({b:mb(.[0].mult), n:length, allhit:(map(select(.allhit))|length), exp:(map(.exp_hit)|add*100|round/100)})), pre_prot_era:(map(select(.d < "2026-12-20" and .allhit))|length)}' $R/CLA-486_scripts/tickets486.jsonl
```
q5b adds `or ($l.cls=="PROP_CEILING_NO")` to `bad` and reports `kept_ge2, allhit, exp, allhit_ge10x, kept_ge2_ge50x, winners_kept_ge2`.

## q6 pool lint and drift

```
cat $R/CLA-450_scripts/shadow_cla450_pool_20261228.jsonl data/prewarm_pool/placer_compat_pool.json | jq -n -c '[inputs] as $all | ($all|map(select(.schema != null))) as $old | ($all|map(select(.schema == null))|.[0]|if type=="array" then . else .legs end) as $new | ($old|map({key:(.ticker+"|"+.side), value:.ask})|from_entries) as $O | ($new|map(. + {a:(.side_ask|tonumber? // null)})) as $N | {new_n:($N|length), games:($N|map(.game_key)|unique|length), by_type:($N|group_by(.leg_type)|map([.[0].leg_type, length, (map(.a)|add/length*1000|round/1000)])), prot:{n:($N|map(select(.protected==true))|length), ge95:($N|map(select(.protected==true and .a >= 0.95))|length), ge96:($N|map(select(.protected==true and .a >= 0.96))|length), ge96_games:($N|map(select(.protected==true and .a >= 0.96)|.game_key)|unique|length), ge95_games:($N|map(select(.protected==true and .a >= 0.95)|.game_key)|unique|length)}, g2_altspread_no_sub90:($N|map(select(.leg_type=="spread_no" and .a < 0.90))|length), wide_gt05:($N|map(select(.spread != null and (.spread|tonumber) > 0.05001))|length), ask99:($N|map(select(.a >= 0.99))|length), common:($N|map(select($O[.ticker+"|"+.side] != null))|length), added:($N|map(select($O[.ticker+"|"+.side] == null))|length), dropped_since:(($old|length) - ($N|map(select($O[.ticker+"|"+.side] != null))|length)), drift:($N|map(select($O[.ticker+"|"+.side] != null) | (.a - $O[.ticker+"|"+.side])) | {mean:(add/length*1000|round/1000), moved:(map(select(. != 0))|length), down2c:(map(select(. <= -0.02))|length), up2c:(map(select(. >= 0.02))|length)}), cross96:($N|map(select(.protected==true and $O[.ticker+"|"+.side] != null and ((.a >= 0.96) != ($O[.ticker+"|"+.side] >= 0.96))))|length), sports:($N|group_by(.sport)|map([.[0].sport,length]))}'
```
The pool file is rewritten every refresh, so this reproduces only against the 23:26:50 PT version (83 legs).

## q7 walk-forward Brier

```
jq -s -c '(map(select((.cls=="PROT_FLOOR_YES" or .cls=="STD_PROP_YES") and .a != null)) | group_by(.tk+.sd) | map({a:(map(.a)|add/length), y:.[0].y, d:.[0].d, p:(.[0].cls=="PROT_FLOOR_YES")})) as $U | ([$U[]|select(.p)|.d]|unique) as $D | [ $D[] as $d | (if $d=="2026-12-21" then 0.91 else 0.95 end) as $t | ($U|map(select(.d < $d and .a < $t))) as $P | ((($P|map(.y - .a)|add) // 0) / (($P|length) + 50)) as $off | ($U|map(select(.d == $d and .p))) as $C | ($C|map(select(.a < $t))) as $G | ($C|map(select(.a >= $t))) as $K | {d:$d, t:$t, off:($off*1000|round/10), gate_n:($G|length), gate_hit:(if ($G|length)>0 then ($G|map(.y)|add/length*1000|round/10) else null end), gate_ask:(if ($G|length)>0 then ($G|map(.a)|add/length*1000|round/10) else null end), bA:($G|map(pow(.y - .a;2))|add // 0), bB:($G|map(pow(.y - ([.a + $off, 0.995]|min);2))|add // 0), keep_n:($K|length), keep_hit:(if ($K|length)>0 then ($K|map(.y)|add/length*1000|round/10) else null end), keep_ask:(if ($K|length)>0 then ($K|map(.a)|add/length*1000|round/10) else null end), keep_brier:(if ($K|length)>0 then ($K|map(pow(.y - .a;2))|add/length*10000|round/10000) else null end)} ] | {slates:., tot:{gate_n:(map(.gate_n)|add), brier_ask:((map(.bA)|add)/(map(.gate_n)|add)*100000|round/100000), brier_off:((map(.bB)|add)/(map(.gate_n)|add)*100000|round/100000), diff_per_leg:(((map(.bB - .bA)|add)/(map(.gate_n)|add))*100000|round/100000), se_date:((map(pow(.bB - .bA;2))|add|sqrt)/(map(.gate_n)|add)*100000|round/100000), keep_n:(map(.keep_n)|add)}}' $R/CLA-450_scripts/legs450.jsonl
```

## q8 fill size

```
jq -s -c 'map(select(.pm > 0 and .fm > 0)) | map({x:(.pm|log), r:((.fm/.pm)|log), sd}) | . as $A | length as $n | (map(.x)|add/$n) as $mx | (map(.r)|add/$n) as $mr | ($A|map(pow(.x-$mx;2))|add) as $sxx | (($A|map((.x-$mx)*(.r-$mr))|add) / $sxx) as $b | ($mr - $b*$mx) as $a | ($A|map(pow(.r - $a - $b*.x;2))) as $e | {n:$n, slates:($A|map(.sd)|unique), mean_ratio:($A|map(.r|exp)|add/$n*1000|round/1000), b:($b*1000|round/1000), se_hc0:((reduce range(0;$n) as $i (0; . + pow(($A[$i].x-$mx);2) * $e[$i])) | sqrt / $sxx * 1000|round/1000), a:($a*1000|round/1000), pred:([5,25,50,100,250,500,1000]|map([., ((($a + $b*(.|log))|exp)*1000|round/1000)])), by_bucket:($A|group_by(if .x < (10|log) then 0 elif .x < (50|log) then 1 elif .x < (250|log) then 2 else 3 end)|map({b:(if .[0].x < (10|log) then "lt10" elif .[0].x < (50|log) then "10-50" elif .[0].x < (250|log) then "50-250" else "250+" end), n:length, ratio:(map(.r|exp)|add/length*1000|round/1000)}))}' $R/CLA-450_scripts/fills_in.jsonl
```
Trap: inside `reduce`, `.` is the accumulator; and `map(A)|add / (map(B)|add)` runs `map(B)` on the mapped numbers. Bind the array as `$A` first.

## q9 family cells

```
jq -s -c 'def st: length as $n | (map(.y - .a)|add/$n) as $d | (group_by(.game)|map(map(.y - .a)|add)) as $G | {n:$n, games:($G|length), hit:((map(.y)|add/$n)*1000|round/10), ask:((map(.a)|add/$n)*1000|round/10), gap:($d*1000|round/10), zg:(if ($G|map(.*.)|add) > 0 then ($d/(($G|map(.*.)|add|sqrt)/$n))*100|round/100 else null end), brier:((map(pow(.y - .a;2))|add/$n)*10000|round/10000)}; map(select(.cls=="PROT_FLOOR_YES" and .a != null and .d >= "2026-12-22")) | group_by(.tk) | map({a:(map(.a)|add/length), y:.[0].y, game:.[0].game, fam:.[0].fam, sport:.[0].sport, d:.[0].d}) | {gate_sub95:(map(select(.a < 0.95))|st), keep_95up:(map(select(.a >= 0.95))|st), band95:(map(select(.a >= 0.95 and .a < 0.96))|st), by_fam_sub95:(map(select(.a < 0.95))|group_by(.sport+"|"+.fam)|map({k:(.[0].sport+"|"+.[0].fam)} + st)|map(select(.n >= 10)))}' $R/CLA-450_scripts/legs450.jsonl
```

## q11 team classes

```
jq -s -c 'def st: length as $n | if $n == 0 then {n:0} else (map(.y - .a)|add/$n) as $d | (group_by(.game)|map(map(.y - .a)|add)) as $G | {n:$n, games:($G|length), hit:((map(.y)|add/$n)*1000|round/10), ask:((map(.a)|add/$n)*1000|round/10), gap:($d*1000|round/10), zg:(if ($G|map(.*.)|add) > 0 then ($d/(($G|map(.*.)|add|sqrt)/$n))*100|round/100 else null end)} end; map(select(.a != null and .sport != "ncaab" and (.cls=="ALT_SPREAD_NO" or .cls=="TAIL_TOTAL_NO"))) | group_by(.tk+.sd) | map({a:(map(.a)|add/length), y:.[0].y, game:.[0].game, cls:.[0].cls, d:.[0].d, sport:.[0].sport}) | {spread_sub90_by_half:(map(select(.cls=="ALT_SPREAD_NO" and .a < 0.90)) | group_by(.d <= "2026-12-15") | map({early:(.[0].d <= "2026-12-15")} + st)), spread_sub90_by_sport:(map(select(.cls=="ALT_SPREAD_NO" and .a < 0.90))|group_by(.sport)|map({s:.[0].sport} + st)), tail_by_sport:(map(select(.cls=="TAIL_TOTAL_NO" and .a >= 0.80))|group_by(.sport)|map({s:.[0].sport} + st)), tail_by_half:(map(select(.cls=="TAIL_TOTAL_NO" and .a >= 0.80))|group_by(.d <= "2026-12-15")|map({early:(.[0].d <= "2026-12-15")} + st)), tail_slates:(map(select(.cls=="TAIL_TOTAL_NO" and .a >= 0.80))|group_by(.d)|map([.[0].d[5:10], length, (map(.y)|add)]))}' $R/CLA-450_scripts/legs450.jsonl
```

## q12 booster conditional (core five)

```
jq -s -c 'def st: length as $n | if $n == 0 then {n:0} else (map(.b - .ba)|add/$n) as $d | (group_by(.game)|map(map(.b - .ba)|add)) as $G | {n:$n, games:($G|length), uniq_boosters:(map(.bu)|unique|length), hit:((map(.b)|add/$n)*1000|round/10), ask:((map(.ba)|add/$n)*1000|round/10), gap:($d*1000|round/10), zg:(if ($G|map(.*.)|add) > 0 then ($d/(($G|map(.*.)|add|sqrt)/$n))*100|round/100 else null end), uniq_hit:(group_by(.bu)|map(.[0].b)|add/length*1000|round/10)} end; [.[] | .legs | group_by(.game)[] | select(any(.cls=="TAIL_TOTAL_NO" and .a != null and .sport != "ncaab")) | . as $g | ($g|map(select(.cls=="TAIL_TOTAL_NO" and .a != null))[0]) as $b | ($g|map(select(.u != $b.u))) as $o | {b:$b.y, ba:$b.a, bu:$b.u, game:$b.game, n_o:($o|length), o_all_hit:($o|all(.y==1)), o_over:($o|any(.cls=="PROT_FLOOR_YES" or .cls=="STD_PROP_YES" or .cls=="TOTAL_FLOOR_YES" or .cls=="SPREAD_YES" or .cls=="MONEYLINE_YES")), o_only_no:(($o|length) > 0 and ($o|all(.cls=="PROP_CEILING_NO" or .cls=="ALT_SPREAD_NO" or .cls=="TAIL_TOTAL_NO" or .cls=="MONEYLINE_NO")))}] | {all:st, alone_in_game:(map(select(.n_o==0))|st), with_others:(map(select(.n_o > 0))|st), others_all_hit:(map(select(.n_o > 0 and .o_all_hit))|st), others_all_hit_with_over_yes:(map(select(.n_o > 0 and .o_all_hit and .o_over))|st), others_all_hit_only_no:(map(select(.n_o > 0 and .o_all_hit and .o_only_no))|st), others_some_miss:(map(select(.n_o > 0 and (.o_all_hit|not)))|st)}' $R/CLA-486_scripts/tickets486.jsonl
```
Trap: q10 (the first pass) had no NCAAB filter, and its "partners all hit" cell (83.5%) was entirely an NCAAB effect.

## Shadow file

```
jq -c '(if type=="array" then . else .legs end) as $L | ($L|group_by(.game_key)|map({key:.[0].game_key, value:length})|from_entries) as $GN | $L[] | (.side_ask|tonumber? // null) as $a | (.side_bid|tonumber? // null) as $b | {schema:"cla486.combo_elig_shadow.v2", pool_file_mtime_pt:"2026-12-27T23:26:50-08:00", ticker, side, sport:(.sport|ascii_downcase), leg_type, game:.game_key, protected:(.protected == true), ask:$a, bid:$b, width:(if $a != null and $b != null then (($a - $b)*100|round/100) else null end), start_utc, sharp_p, game_legs_in_pool:$GN[.game_key], hard:[ (if (.sport|ascii_downcase) == "ncaab" then "H1_ncaab" else empty end), (if $a == null then "A1_no_ask" else empty end), (if $a != null and $a < 0.80 then "H5_sub80" else empty end) ], soft:[ (if .protected == true and $a != null and $a < 0.95 then "G1_prot_sub95_wf" else empty end), (if .protected == true and $a != null and $a >= 0.95 and $a < 0.96 then "G1b_prot_95c_band" else empty end), (if .leg_type == "spread_no" and $a != null and $a < 0.90 then "G2_altspread_no_sub90" else empty end), (if $a != null and $a >= 0.99 then "W1_ask99" else empty end), (if $a != null and $b != null and ($a - $b) > 0.0501 then "W3_wide_gt5c" else empty end) ], booster_rule:(if .leg_type == "tail_total_no" or .leg_type == "team_total_no" then "B1_prefer_core5_tail_no" else null end)} | . + {live_action:(if (.hard|length) > 0 then "block" else "eligible" end), shadow_action:(if (.hard|length) > 0 then "block" elif (.soft|map(select(startswith("G1_") or startswith("G2_")))|length) > 0 then "shadow_demote" else "eligible" end), graded:false, outcome:null}' data/prewarm_pool/placer_compat_pool.json > $R/CLA-486_scripts/shadow_cla486_pool_20261228_2326.jsonl
```
Golden: 83 legs, 48 eligible, 35 demoted (G1 28, G2 7), G1b 3, W3 22, W1 1.
