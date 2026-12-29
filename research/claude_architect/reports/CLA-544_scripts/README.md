# CLA-544 scripts (Cross-Sport Transfer: By sport)

All numbers in the report come from the inline `jq` programs below, run from `/workspace/master-betting` on Dec 28, 2026, 01:30–01:55 PT. `python3` needed approval in this runner and was not used. `by_sport_transfer_shadow.py` is an **unexecuted** port of programs T1b/T2/T4.

No SQLite database was opened. Inputs are earlier extracts. Every game is dated Dec 26, 2026 or earlier, and no Dec 27+ result was read.

| Output | Input | Content |
|---|---|---|
| `res_t1_loso_placed.jsonl` | `CLA-295_scripts/wf_plc.jsonl` (`kind=="leg"`, ask 0.80–0.99) | Leave-one-sport-out class×side×band shift (shrink K=50) applied to the held-out sport: ΔBrier vs ask, game-clustered z |
| `t1b_wf_preds.jsonl` | same | Per-leg walk-forward predictions (prior dates only): own-sport cell, pooled cell, cross-sport-only cell, sport-only shift |
| `res_t1b_wf_placed.json` | `t1b_wf_preds.jsonl` (games Dec 2–26) | ΔBrier vs ask by arm and sport, game-clustered z |
| `res_t2_offered_cells.jsonl` | `CLA-103_scripts/panel_trk.jsonl` (ask 0.80–0.99, mid and cal_p present) | Offered tracker legs by sport×side×band: hit, ask, mid, hit−mid, game-clustered z, Brier for ask/mid/cal_p |
| `res_t3_tails_cells.jsonl` | `CLA-183_scripts/tails.jsonl` (q 0.90–1) | Research tail tables, all six sports, by sport×q band: hit−q, date-clustered z, Brier |
| `res_t3b_tails_loso.jsonl` | `res_t3_tails_cells.jsonl` | Analytical LOSO band shift: ΔBrier = s² − 2·s·d_own |
| `res_t4_gameline_sub.jsonl` | `wf_plc.jsonl` (game lines, ask 0.85–0.995) | Game-line subclasses (total, team total, spread, ML) by sport×side; exact binomial tails at the mean ask |

## Conventions
- Band: 80 = [0.80,0.85), 85 = [0.85,0.90), 90 = [0.90,0.96), 96 = [0.96,0.99) on placed/offered legs; research tails use 90 = [0.90,0.95), 95 = [0.95,0.98), 98 = [0.98,1).
- Game-clustered z = mean(r) / (sqrt(Σ_g R_g²)/n), with R_g the sum of residuals in game g. Where a cell hit 100%, quote the exact binomial instead.
- Shift = Σ(y−a)/(n+50), applied additively and clipped to [0.5, 0.995].

## Programs (single line each; paste inline)

T1 (LOSO, placed):
```
jq -s -c 'def bd: if .a<0.85 then "80" elif .a<0.90 then "85" elif .a<0.96 then "90" else "96" end; map(select(.kind=="leg" and .a!=null and .a>=0.80 and .a<0.99)) | map(. + {ck2:"\(.cls)|\(.sd)|\(bd)"}) as $L | ($L|map(.sp)|unique) as $S | [ $S[] as $s | ($L|map(select(.sp!=$s))|group_by(.ck2)|map({key:.[0].ck2, value:{n:length, r:(map(.y - .a)|add)}})|from_entries) as $T | ($L|map(select(.sp==$s))) as $H | ($H|map(. as $x | ($T[$x.ck2] // {n:0,r:0}) as $t | ($t.r/($t.n+50)) as $sh | ([([$x.a+$sh,0.995]|min),0.5]|max) as $p | {g:$x.gk, e:(pow($x.y - $p;2) - pow($x.y - $x.a;2)), ra:($x.y - $x.a), sh:$sh})) as $E | ($E|length) as $n | ($E|map(.e)|add/$n) as $m | ($E|group_by(.g)|map(map(.e)|add)) as $G | ($E|group_by(.g)|map(map(.ra)|add)) as $R | {sp:$s, n:$n, G:($G|length), hit_minus_ask_pp:(($E|map(.ra)|add/$n)*1000|round/10), z_resid:(($E|map(.ra)|add/$n)/(($R|map(.*.)|add|sqrt)/$n)*100|round/100), mean_xfer_shift_pp:(($E|map(.sh)|add/$n)*1000|round/10), brier_ask:(($H|map(pow(.y - .a;2))|add/$n)*100000|round/100000), dBrier_loso:($m*100000|round/100000), z:(if ($G|map(.*.)|add)>0 then ($m/(($G|map(.*.)|add|sqrt)/$n)*100|round/100) else null end)} ] | .[]' research/claude_architect/reports/CLA-295_scripts/wf_plc.jsonl
```

T1b (walk-forward arms; writes `t1b_wf_preds.jsonl`):
```
jq -s -c 'def bd: if .a<0.85 then "80" elif .a<0.90 then "85" elif .a<0.96 then "90" else "96" end; def gt($k): (.[$k] // {n:0,r:0}); def cl($p): ([([$p,0.995]|min),0.5]|max); map(select(.kind=="leg" and .a!=null and .a>=0.80 and .a<0.99)) | map(. + {ck2:"\(.cls)|\(.sd)|\(bd)"}) | group_by(.d) | reduce .[] as $day ({acc:{}, out:[]}; .acc as $A | .out += ($day|map(. as $x | ($A|gt("own|\($x.sp)|\($x.ck2)")) as $o | ($A|gt("all|\($x.ck2)")) as $al | ($A|gt("sp|\($x.sp)")) as $sp | {n:($al.n - $o.n), r:($al.r - $o.r)} as $cr | {sp:$x.sp, g:$x.gk, d:$x.d, y:$x.y, a:$x.a, p_own:cl($x.a + $o.r/($o.n+50)), p_all:cl($x.a + $al.r/($al.n+50)), p_cross:cl($x.a + $cr.r/($cr.n+50)), p_sport:cl($x.a + $sp.r/($sp.n+50)), n_own:$o.n, n_cross:$cr.n})) | reduce $day[] as $x (.; .acc["own|\($x.sp)|\($x.ck2)"] = ((.acc["own|\($x.sp)|\($x.ck2)"] // {n:0,r:0}) | {n:(.n+1), r:(.r + $x.y - $x.a)}) | .acc["all|\($x.ck2)"] = ((.acc["all|\($x.ck2)"] // {n:0,r:0}) | {n:(.n+1), r:(.r + $x.y - $x.a)}) | .acc["sp|\($x.sp)"] = ((.acc["sp|\($x.sp)"] // {n:0,r:0}) | {n:(.n+1), r:(.r + $x.y - $x.a)}))) | .out[]' research/claude_architect/reports/CLA-295_scripts/wf_plc.jsonl
```

T1b scoring (writes `res_t1b_wf_placed.json`):
```
jq -s -c 'def sc($f): (map({g, e:(pow(.y - (.[$f]);2) - pow(.y - .a;2))})) as $E | ($E|length) as $n | ($E|map(.e)|add/$n) as $m | ($E|group_by(.g)|map(map(.e)|add)) as $G | {d:($m*100000|round/100000), z:(if ($G|map(.*.)|add)>0 then ($m/(($G|map(.*.)|add|sqrt)/$n)*100|round/100) else null end)}; def blk: {n:length, G:(map(.g)|unique|length), brier_ask:((map(pow(.y - .a;2))|add/length)*100000|round/100000), own:sc("p_own"), pooled:sc("p_all"), cross:sc("p_cross"), sport_only:sc("p_sport")}; (map(select(.d>"2026-12-01"))) as $W | {all:($W|blk), by_sport:($W|group_by(.sp)|map({sp:.[0].sp} + blk))}' research/claude_architect/reports/CLA-544_scripts/t1b_wf_preds.jsonl
```

T2 (offered cells vs mid):
```
jq -s -c 'def bd: if .a<0.85 then "80" elif .a<0.90 then "85" elif .a<0.96 then "90" else "96" end; def st: (length) as $n | (map(.y - .m)|add/$n) as $d | (group_by(.g)|map(map(.y - .m)|add)) as $G | {n:$n, G:($G|length), hit:((map(.y)|add/$n)*1000|round/1000), ask:((map(.a)|add/$n)*1000|round/1000), mid:((map(.m)|add/$n)*1000|round/1000), d_mid_pp:($d*1000|round/10), z_mid:(if ($G|map(.*.)|add)>0 then ($d/(($G|map(.*.)|add|sqrt)/$n))*100|round/100 else null end), bA:((map(pow(.y - .a;2))|add/$n)*100000|round/100000), bM:((map(pow(.y - .m;2))|add/$n)*100000|round/100000), bC:((map(pow(.y - .c;2))|add/$n)*100000|round/100000)}; map(select(.a!=null and .m!=null and .c!=null and .a>=0.80 and .a<0.99)) | map(. + {b:bd}) | (group_by([.sp,.sd,.b])|map({k:"\(.[0].sp)|\(.[0].sd)|\(.[0].b)"} + st)) + (group_by(.sp)|map({k:"\(.[0].sp)|ALL"} + st)) | .[]' research/claude_architect/reports/CLA-103_scripts/panel_trk.jsonl
```

T3 (research tails by sport×band, streaming):
```
jq -n -c 'def bd: if .q<0.95 then "90" elif .q<0.98 then "95" else "98" end; reduce (inputs|select(.q>=0.9 and .q<1)) as $r ({}; ($r.src|split("_")[0]) as $s | ($r|bd) as $b | "\($s)|\($b)" as $k | "\($k)|\($r.cl)" as $ck | .c[$k].n += 1 | .c[$k].y += $r.y | .c[$k].q += $r.q | .c[$k].b += pow($r.y - $r.q;2) | .cl[$ck] += ($r.y - $r.q) | .cln[$ck] += 1) | . as $S | ($S.cl|to_entries|map({k:(.key|split("|")[0:2]|join("|")), v:.value})|group_by(.k)|map({key:.[0].k, value:{G:length, ss:(map(.v*.v)|add)}})|from_entries) as $C | [$S.c|to_entries[]|.key as $k|.value as $v|($C[$k]) as $cc|{k:$k, n:$v.n, G:$cc.G, hit:($v.y/$v.n*10000|round/10000), q:($v.q/$v.n*10000|round/10000), d_pp:((($v.y - $v.q)/$v.n)*1000|round/10), z:((($v.y - $v.q)/$v.n)/(($cc.ss|sqrt)/$v.n)*100|round/100), brier:($v.b/$v.n*100000|round/100000)}]|.[]' research/claude_architect/reports/CLA-183_scripts/tails.jsonl
```

T3b (analytical LOSO on T3 cells):
```
jq -s -c 'map(. + {sp:(.k|split("|")[0]), b:(.k|split("|")[1])}) as $C | [ $C[] as $c | ($C|map(select(.b==$c.b and .sp!=$c.sp))) as $O | (($O|map(.n*.d_pp)|add)/($O|map(.n)|add)/100) as $s | ($c.d_pp/100) as $d | {k:$c.k, n:$c.n, own_d_pp:$c.d_pp, xfer_shift_pp:($s*1000|round/10), dBrier_x1e5:((($s*$s) - 2*$s*$d)*100000|round/100), sign_agree:(($s*$d)>0)} ] | .[]' research/claude_architect/reports/CLA-544_scripts/res_t3_tails_cells.jsonl
```

T4 (game-line subclasses, 85c+, exact binomial):
```
jq -s -c 'def lc($n;$k): ($n+1|lgamma) - ($k+1|lgamma) - ($n-$k+1|lgamma); def up($n;$k;$p): [range($k;$n+1) as $i | (lc($n;$i) + $i*($p|log) + ($n-$i)*((1-$p)|log))|exp]|add; def lo($n;$k;$p): [range(0;$k+1) as $i | (lc($n;$i) + $i*($p|log) + ($n-$i)*((1-$p)|log))|exp]|add; def sub: (.t|split("-")[0]) as $s | if ($s|test("TEAMTOTAL")) then "team_total" elif ($s|test("TOTAL")) then "total" elif ($s|test("SPREAD|WINMARGIN")) then "spread" else "ml" end; map(select(.kind=="leg" and .cls=="game_line" and .a!=null and .a>=0.85 and .a<0.995)) | map(. + {sub:sub}) | group_by([.sp,.sub,.sd]) | map((length) as $n | (map(.y)|add) as $h | (map(.a)|add/$n) as $pa | (group_by(.gk)|map(map(.y - .a)|add)) as $G | {k:"\(.[0].sp)|\(.[0].sub)|\(.[0].sd)", n:$n, G:($G|length), hits:$h, ask:($pa*1000|round/1000), d_pp:(($h/$n - $pa)*1000|round/10), z_game:(if ($G|map(.*.)|add)>0 then (($h/$n - $pa)/(($G|map(.*.)|add|sqrt)/$n)*100|round/100) else null end), p_up:(up($n;$h;$pa)*1000|round/1000), p_lo:(lo($n;$h;$pa)*1000|round/1000)}) | .[]' research/claude_architect/reports/CLA-295_scripts/wf_plc.jsonl
```

T4b (pooled tail-total NO sets) and T2b (NHL points NO 80–85c split, per-date residuals) are the same helpers with `select` filters `sp!="ncaab"` / `sp=="ncaab"`, `test("TOTAL")`, `test("TEAMTOTAL")|not`, and `group_by(.d<="2026-12-12")` / `group_by(.d)`. Their outputs are quoted in report §4.4 and §4.2.

Dec 26 supply by sport (GB-145 series table, non-PROT):
```
jq -c '[.[] | select(.sport!="" and .sport!="Non-sports") | select(.series|test("PROT")|not) | {sp:.sport, gl:(.series|test("TOTAL|SPREAD|WINMARGIN|GAME|1H|1Q|1P")), d85, d90, d95}] | group_by([.sp,.gl]) | map({sp:.[0].sp, game_line:.[0].gl, d85:(map(.d85)|add), d90:(map(.d90)|add), d95:(map(.d95)|add)}) | .[]' research/discovery/gb145_rfq_experiments/series_table.json
```
