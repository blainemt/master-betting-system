# CLA-748 scripts — cross-sport transfer of CLA-722 leg-selection rules

Runner: Claude Architect worker 2, 2026-12-28 08:59–09:40 PT. `python3` needed approval (refused), so every number came from inline single-line `jq` programs run from the shell with absolute paths. The bodies below are verbatim (paths shortened to `R=/workspace/master-betting/research/claude_architect/reports`, `L=/workspace/master-betting/research/loss_autopsy/legs_all.jsonl`; in the actual calls every path was absolute).

Holdout trap: `legs_all.jsonl` has 68 rows (3 combos, all NFL `*PROT` YES < 96c) whose `date` is before Dec 27 but whose tickers carry `26DEC27`+ tokens. Every placed-leg program filters `(.ticker|test("26DEC2[789]|26DEC3")|not)`. `x3b_k8_exemption_band85.json` was produced before that filter was added; the affected legs carry no `model_p`, so its numbers equal the `b85` rows of `x3_k8_exemption_by_sport.json`.

## Shared definition (pasted into X1, X2)

```
def stats: length as $n | if $n==0 then {n:0} else ([.[]|.y-.p]|add) as $sr | (group_by(.g)|map([.[]|.y-.p]|add|.*.)|add) as $vg | (map(.y)|add) as $H | (map(.p)|add) as $P | {n:$n, games:(map(.g)|unique|length), hit:($H/$n*10000|round/10000), p:($P/$n*10000|round/10000), gap_pp:(100*$sr/$n*100|round/100), zc:(if $vg>0 then ($sr/($vg|sqrt)*100|round/100) else null end), f:($H/$P*100000|round/100000), r12:(pow($H/$P;12)*1000|round/1000), r17:(pow($H/$P;17)*1000|round/1000), r26:(pow($H/$P;26)*1000|round/1000), r40:(pow($H/$P;40)*1000|round/1000)} end;
```

(X2 replaces `r40` with `cop:(map(.copies)|add/$n*100|round/100)`.)

## X1 — tracker per-sport policy factors → `x1_tracker_sport_policy.json`

```
jq -s -c 'def player: (.l|split("-")[2]); def isprop: (.mk|startswith("player_")); <stats>; def pol($F; $k): if $k=="screen" then (select(.a0 != null and .a0 >= $F and .a0 < 0.98) | .p = .a0) elif $k=="place" then (select(.a1 != null and .w1 <= 0.08 and .a1 >= $F and .a1 < 0.98) | .p = .a1) else (select(.w1 != null and .w1 <= 0.05 and .m1 >= $F and .m1 <= 0.98 and .a1 < 0.98) | .p = .m1) end; def dd: group_by(if isprop then [.d, player] else [.d, .g, .mk] end) | map(max_by(.p)); . as $A | [ (0.85, 0.90) as $F | ("nba","nhl","ncaab") as $s | ("screen","place","gate") as $k | {F:$F, s:$s, pol:$k} + ([$A[] | select(.s==$s) | pol($F;$k)] | dd | stats) ]' $R/CLA-688_scripts/p688.jsonl > $R/CLA-748_scripts/x1_tracker_sport_policy.json
```

## X10 — gate halves and Brier → `x10_gate_halves_brier.json`

```
jq -s -c 'def player: (.l|split("-")[2]); def isprop: (.mk|startswith("player_")); def br(f): (map((.y - f) * (.y - f)) | add / length * 100000 | round / 100000); map(select(.w1 != null and .w1 <= 0.05 and .m1 >= 0.90 and .m1 <= 0.98 and .a1 < 0.98)) | group_by(if isprop then [.d, player] else [.d, .g, .mk] end) | map(max_by(.m1)) | map(.h = (if .d < "2026-12-15" then "H1" else "H2" end)) | group_by([.s,.h]) | map(length as $n | ([.[]|.y-.m1]|add) as $sr | (group_by(.g)|map([.[]|.y-.m1]|add|.*.)|add) as $vg | {s:.[0].s, h:.[0].h, n:$n, hit:(map(.y)|add/$n*1000|round/1000), mid:(map(.m1)|add/$n*1000|round/1000), gap_pp:(100*$sr/$n*100|round/100), zc:($sr/($vg|sqrt)*100|round/100), brier_mid:br(.m1), brier_ask:br(.a1), brier_screen_ask:(map(select(.a0 != null)) | br(.a0)), brier_base:((map(.y)|add/$n) as $b | map((.y-$b)*(.y-$b))|add/$n*100000|round/100000)})' $R/CLA-688_scripts/p688.jsonl
```

## X2 — placed unique legs by sport × class → `x2_placed_sport_class.json`

```
jq -s -c '<stats with cop>; map(select(.date < "2026-12-27" and (.ticker|test("26DEC2[789]|26DEC3")|not) and (.result=="hit" or .result=="miss") and .ask != null)) | map(.y = (if .result=="hit" then 1 else 0 end) | .lg = (.ticker+":"+.side) | .g = (.event_id // (.ticker|split("-")[1]))) | group_by(.lg) | map(.[0] + {copies:length}) | map(.cls = (if (.market|endswith("PROT")) then (if .ask >= 0.96 then "prot_yes_96" else "prot_yes_lt96" end) elif .player != null then "prop_"+.side else "line_"+.side end)) | . as $A | [ ($A | group_by([.sport,.cls])[] | {s:.[0].sport, cls:.[0].cls} + (map(.p=.ask)|stats)), ($A | group_by(.sport)[] | {s:.[0].sport, cls:"ALL"} + (map(.p=.ask)|stats)), ({s:"ALL", cls:"ALL"} + ($A|map(.p=.ask)|stats)) ]' $L
```

## X3 — K8 exemption by sport and band → `x3_k8_exemption_by_sport.json`

```
jq -s -c 'map(select(.date < "2026-12-27" and (.ticker|test("26DEC2[789]|26DEC3")|not) and (.result=="hit" or .result=="miss") and .ask != null)) | map(.y = (if .result=="hit" then 1 else 0 end) | .lg = (.ticker+":"+.side) | .g = (.event_id // (.ticker|split("-")[1]))) | group_by(.lg) | map(.[0] + {copies:length}) | map(select(.model_p != null) | .e = (.model_p - .ask) | .band = (if (.ask >= 0.85 and .ask < 0.98) then "b85" else "all" end) | .eb = (if .e >= 0.05 then "e_ge5" elif .e >= 0 then "e_0_5" else "e_lt0" end)) | . as $A | [ ("all","b85") as $b | ("ALL","nba","nhl","nfl","cbb","ncaaf") as $s | ("e_lt0","e_0_5","e_ge5") as $e | {band:$b, s:$s, eb:$e} ] | map(. as $k | ($A | map(select(($k.s=="ALL" or .sport==$k.s) and .eb==$k.eb and ($k.band=="all" or .band=="b85")))) as $R | ($R|length) as $n | if $n == 0 then $k + {n:0} else ([$R[]|.y-.ask]|add) as $sr | ($R|group_by(.g)|map([.[]|.y-.ask]|add|.*.)|add) as $vg | $k + {n:$n, games:($R|map(.g)|unique|length), hit:($R|map(.y)|add/$n*1000|round/1000), ask:($R|map(.ask)|add/$n*1000|round/1000), model:($R|map(.model_p)|add/$n*1000|round/1000), gap_ask_pp:(100*$sr/$n*100|round/100), zc:(if $vg>0 then ($sr/($vg|sqrt)*100|round/100) else null end), gap_model_pp:(100*(($R|map(.y)|add) - ($R|map(.model_p)|add))/$n*100|round/100), cop:($R|map(.copies)|add/$n*100|round/100)} end)' $L
```

## X4 — placed ticket pair dependence → `x4_placed_pair_dependence.json` (background, ~1 min)

```
jq -s -c 'map(select(.date < "2026-12-27" and (.ticker|test("26DEC2[789]|26DEC3")|not) and (.result=="hit" or .result=="miss") and .ask != null and .ask < 0.995 and .ask > 0.5)) | map({c:.combo, lg:(.ticker+":"+.side), s:.sport, d:.date, y:(if .result=="hit" then 1 else 0 end), a:.ask, pl:.player, tm:.player_team, g:(.event_id // (.ticker|split("-")[1]))}) | group_by(.c) | map(unique_by(.lg) | . as $T | [range(0;length) as $i | range($i+1;length) as $j | [$T[$i],$T[$j]] | sort_by(.lg)]) | add | unique_by(map(.lg)) | map(.[0] as $x | .[1] as $z | {s:(if $x.s==$z.s then $x.s else "mixed" end), t:(if $x.g != $z.g then (if $x.d==$z.d then "cross_game" else "cross_date" end) elif ($x.pl != null and $x.pl==$z.pl) then "same_player" elif ($x.pl != null and $z.pl != null and $x.tm != null and $x.tm==$z.tm) then "teammates" elif ($x.pl != null and $z.pl != null) then "opponents" elif ($x.pl == null and $z.pl == null) then "line_line" else "prop_line" end), rr:(($x.y-$x.a)*($z.y-$z.a)), vv:((($x.a*(1-$x.a))*($z.a*(1-$z.a)))|sqrt), dm:((1-$x.y)*(1-$z.y)), edm:((1-$x.a)*(1-$z.a)), gk:(if $x.g==$z.g then $x.g else $x.d end)}) | group_by([.s,.t]) | map((map(.rr)|add) as $S | (map(.vv)|add) as $V | ($S/$V) as $rho | ((group_by(.gk) | map(((map(.rr)|add) - $rho*(map(.vv)|add)) | .*.) | add | sqrt) / $V) as $se | {s:.[0].s, t:.[0].t, pairs:length, clusters:(map(.gk)|unique|length), rho:($rho*1000|round/1000), se:($se*1000|round/1000), dm:(map(.dm)|add), edm:(map(.edm)|add*10|round/10)})' $L
```

## X5 — NFL walk-forward residuals → `nfl_resid.jsonl`, `x5_nfl_pairs.json`

```
jq -c -n '[inputs | select(.kind=="p" and .s >= 2022 and ((.s==2026 and .w >= 16)|not))] | map(. as $r | ([range(0;7)] | map(select($r.p2[.] >= 0.80 and $r.p2[.] <= 0.97)) | last) as $i | {g, w:((.s|tostring)+"-"+(.w|tostring)), s, tm, pid, mk, rc:(.x - .mu[2]), yb:(if $i==null then null else .y[$i] end), pb:(if $i==null then null else .p2[$i] end)}) | group_by([.mk,.s]) | map((map(.rc*.rc)|add/length|sqrt) as $sd | map(.z = (.rc/$sd))) | add | .[]' $R/CLA-081_scripts/preds.jsonl > $R/CLA-748_scripts/nfl_resid.jsonl

jq -c -n '[inputs] | group_by(.g) | map(. as $G | [range(0;length) as $i | range($i+1;length) as $j | $G[$i] as $a | $G[$j] as $b | {w:$a.w, t:(if $a.pid==$b.pid then "same_player" elif $a.tm==$b.tm then "teammates" else "opponents" end), mp:([$a.mk,$b.mk]|sort|join("|")), zz:($a.z*$b.z), bin:($a.yb != null and $b.yb != null), rr:(if ($a.yb != null and $b.yb != null) then (($a.yb-$a.pb)*($b.yb-$b.pb)) else 0 end), vv:(if ($a.yb != null and $b.yb != null) then (($a.pb*(1-$a.pb)*$b.pb*(1-$b.pb))|sqrt) else 0 end), dm:(if ($a.yb != null and $b.yb != null) then ((1-$a.yb)*(1-$b.yb)) else 0 end), edm:(if ($a.yb != null and $b.yb != null) then ((1-$a.pb)*(1-$b.pb)) else 0 end)}]) | add | group_by([.t,.mp]) | map(length as $n | (map(.zz)|add/$n) as $c | ((group_by(.w)|map(((map(.zz)|add) - $c*length)|.*.)|add|sqrt)/$n) as $sec | map(select(.bin)) as $B | ($B|map(.rr)|add) as $S | ($B|map(.vv)|add) as $V | (if $V > 0 then $S/$V else null end) as $rho | {t:.[0].t, mp:.[0].mp, pairs:$n, corr:($c*1000|round/1000), se_c:($sec*1000|round/1000), bin_pairs:($B|length), rho_bin:(if $rho==null then null else ($rho*1000|round/1000) end), se_b:(if $V > 0 then ((($B|group_by(.w)|map(((map(.rr)|add) - $rho*(map(.vv)|add))|.*.)|add|sqrt)/$V)*1000|round/1000) else null end), dm:($B|map(.dm)|add), edm:($B|map(.edm)|add*10|round/10)})' $R/CLA-748_scripts/nfl_resid.jsonl > $R/CLA-748_scripts/x5_nfl_pairs.json
```

Supply per game (§6.2):

```
jq -s -c 'map(select(.yb != null)) | group_by(.g) | map({g:.[0].g, p85:(map(select(.pb >= 0.85))|map(.pid)|unique|length), p90:(map(select(.pb >= 0.90))|map(.pid)|unique|length), p80:(map(.pid)|unique|length)}) as $G | {games:($G|length), mean80:($G|map(.p80)|add/length*100|round/100), mean85:($G|map(.p85)|add/length*100|round/100), mean90:($G|map(.p90)|add/length*100|round/100), max85:($G|map(.p85)|max), share_ge16_80:(($G|map(select(.p80>=16))|length)/($G|length)), share_ge8_85:(($G|map(select(.p85>=8))|length)/($G|length)*1000|round/1000)}' $R/CLA-748_scripts/nfl_resid.jsonl
jq -s -c 'map(select((.mk|startswith("player_")) and .w1 != null and .w1 <= 0.05 and .m1 >= 0.90 and .m1 < 0.98 and .a1 < 0.98)) | group_by(.s) | map(.[0].s as $s | (group_by(.g) | map(map(.l|split("-")[2])|unique|length)) as $C | {s:$s, games:($C|length), mean_players:($C|add/length*10|round/10), min:($C|min), p10:($C|sort|.[(length/10|floor)]), share_ge16:(($C|map(select(. >= 16))|length)/($C|length)*1000|round/1000), share_ge8:(($C|map(select(. >= 8))|length)/($C|length)*1000|round/1000)})' $R/CLA-688_scripts/p688.jsonl
```

## X6 — MLB starters → `mlb_resid.jsonl`, `x6_mlb_pairs.json`

```
jq -c -n '[inputs] | group_by([.pid,.y]) | map(sort_by(.d) | [foreach .[] as $r ({sk:0,sp:0,n:0,o:null}; .o = (if .n >= 3 then {pk:$r.pk, d:$r.d, y:$r.y, pid:$r.pid, fld:$r.fld, k:$r.k, pa:$r.pa, rk:($r.k - .sk/.n), rp:($r.pa - .sp/.n), mk:(.sk/.n)} else null end) | .sk += $r.k | .sp += $r.pa | .n += 1; .o)] | map(select(. != null))) | add | (map(.rk*.rk)|add/length|sqrt) as $sk | (map(.rp*.rp)|add/length|sqrt) as $sp | map(.zk = (.rk/$sk) | .zp = (.rp/$sp)) | .[]' $R/CLA-525_scripts/mlb_sp_games.jsonl > $R/CLA-748_scripts/mlb_resid.jsonl

jq -c -n '[inputs] | . as $R | ($R | group_by(.pk) | map(select(length==2)) | map(.[0] as $a | .[1] as $b | {d:$a.d, kk:($a.zk*$b.zk), kp:((($a.zk*$b.zp)+($a.zp*$b.zk))/2), pp:($a.zp*$b.zp)})) as $O | ($R | map(.zk*.zp)) as $SP | ($R | group_by(.d) | map(. as $D | (map(.zk)|add) as $T | ($D|group_by(.pk)|map(map(.zk)|add|.*.)|add) as $Q | (length) as $N | ($D|group_by(.pk)|map(length*length)|add) as $Q2 | {d:.[0].d, s:(($T*$T - $Q)/2), np:(($N*$N - $Q2)/2)})) as $X | {rows:($R|length), same_pitcher_k_bf:{n:($SP|length), corr:(($SP|add/length)*1000|round/1000)}, opponents:{games:($O|length), kk:(($O|map(.kk)|add/length)*1000|round/1000), se_kk:((($O|map(.kk)|add/length) as $m | ($O|group_by(.d)|map((map(.kk)|add) - $m*length)|map(.*.)|add|sqrt)/($O|length))*1000|round/1000), kp:(($O|map(.kp)|add/length)*1000|round/1000), pp:(($O|map(.pp)|add/length)*1000|round/1000)}, cross_game_same_date:{pairs:($X|map(.np)|add), corr:((($X|map(.s)|add)/($X|map(.np)|add))*10000|round/10000), se:((($X|map(.s)|add)/($X|map(.np)|add)) as $c | ($X|map((.s - $c*.np)|.*.)|add|sqrt)/($X|map(.np)|add)*10000|round/10000)}}' $R/CLA-748_scripts/mlb_resid.jsonl
```

## X7 — Dabble slate feasibility → `x7_dabble_slate_feasibility.json`

```
jq -s -c 'map(select((.sp=="nfl" and .d >= "2020-09-01") or (.sp != "nfl"))) | group_by(.sp) | map(.[0].sp as $s | (group_by(.d) | map(length)) as $C | ($C|length) as $n | {sp:$s, slates:$n, med:($C|sort|.[($n/2|floor)]), g1:(($C|map(select(. == 1))|length)/$n*1000|round/1000), g2:(($C|map(select(. <= 2))|length)/$n*1000|round/1000), g5:(($C|map(select(. <= 5))|length)/$n*1000|round/1000), cap_d3:($C|map([3, ((16/.)|ceil)]|max)|group_by(.)|map([.[0],length])), legs_per_game_if_cap3_short:(($C|map(select(. <= 5))|length))})' $R/CLA-550_scripts/a3_games_unified.jsonl
```

(`legs_per_game_if_cap3_short` is a misnamed field: it is the count of dates with ≤ 5 games.)

Beta-binomial P(16/16) table (§6.3), seeded with p = 0.94:

```
jq -c '. as $p | [ (0, 0.02, 0.06, 0.135, 0.17) as $rho | (1,2,3,4,6,16) as $G | ([range(0;$G)] | map(((16/$G)|floor) + (if . < (16 % $G) then 1 else 0 end))) as $ns | {rho:$rho, G:$G, p16:(if $rho == 0 then pow($p;16) else ($ns | map(. as $n | ($p*(1-$rho)/$rho) as $al | ((1-$p)*(1-$rho)/$rho) as $be | ((($al+$n)|lgamma) + (($al+$be)|lgamma) - ($al|lgamma) - (($al+$be+$n)|lgamma)) | exp) | reduce .[] as $x (1; . * $x)) end)} | .p16 = (.p16*10000|round/10000)] | group_by(.rho) | map({rho:.[0].rho, by_G:(map([.G,.p16]))})' <<< '0.94'
```

## X8 — placement-quote gate by sport → `x8_placed_gate_by_sport.json`

```
jq -s -c 'def stats: length as $n | if $n==0 then {n:0} else ([.[]|.y-.p]|add) as $sr | (group_by(.g)|map([.[]|.y-.p]|add|.*.)|add) as $vg | {n:$n, games:(map(.g)|unique|length), hit:(map(.y)|add/$n*1000|round/1000), p:(map(.p)|add/$n*1000|round/1000), gap_pp:(100*$sr/$n*100|round/100), zc:(if $vg>0 then ($sr/($vg|sqrt)*100|round/100) else null end)} end; map(select(.a1 != null and .b1 != null and .y != null and .a != null and .d < "2026-12-27")) | group_by(.l) | map(.[0]) | map(.w = (.a1 - .b1) | .m = ((.a1 + .b1)/2) | .gk = (if .w > 0.0501 then "fail_wide" elif .m < 0.85 then "fail_low" elif (.m > 0.98 or .a1 >= 0.98) then "fail_98" else "pass" end)) | . as $A | [ ($A | group_by([.s,.gk])[] | {s:.[0].s, gk:.[0].gk, vs_fill_ask:(map(.p=.a)|stats), vs_mid:(map(.p=.m)|stats)}), ($A | group_by(.gk)[] | {s:"ALL", gk:.[0].gk, vs_fill_ask:(map(.p=.a)|stats), vs_mid:(map(.p=.m)|stats)}) ]' $R/CLA-715_scripts/placed_asof.jsonl
```

(`placed_asof.jsonl` has no rows on or after Dec 27; it covers NBA, NHL, NCAAB only.)

## X9 — real ticket win vs claimed → `x9_ticket_ratio_by_sport.json`

```
jq -s -c 'map(select(.date < "2026-12-27")) | group_by(.combo) | map(select(all(.[]; (.ticker|test("26DEC2[789]|26DEC3")|not) and (.result=="hit" or .result=="miss") and .ask != null and .ask > 0))) | map({c:.[0].combo, k:length, sp:(map(.sport)|unique|if length==1 then .[0] else "mixed" end), won:(if all(.[]; .result=="hit") then 1 else 0 end), claim:(reduce .[].ask as $a (1; . * $a)), kb:(if length <= 8 then "k2-8" elif length <= 14 then "k9-14" else "k15+" end)}) | . as $T | [ ($T | group_by(.sp)[] | {sp:.[0].sp, kb:"all"}), ($T | group_by(.kb)[] | {sp:"ALL", kb:.[0].kb}), {sp:"ALL", kb:"all"} ] | map(. as $k | ($T | map(select(($k.sp=="ALL" or .sp==$k.sp) and ($k.kb=="all" or .kb==$k.kb)))) as $R | ($R|length) as $n | $k + {tickets:$n, won:($R|map(.won)|add), claimed:($R|map(.claim)|add*100|round/100), ratio:(($R|map(.won)|add)/($R|map(.claim)|add)*1000|round/1000), mean_k:($R|map(.k)|add/$n*10|round/10), p_le_won:(($R|map(.claim)|add) as $L | ($R|map(.won)|add) as $w | [range(0;$w+1)] | map(. as $i | ($L|log)*$i - $L - ([range(1;$i+1)]|map(log)|add // 0) | exp) | add*10000|round/10000)})' $L
```

## Holdout check

```
jq -s -c 'map(select(.date < "2026-12-27")) | {sealed_token:(map(select(.ticker|test("26DEC2[789]|26DEC3")))|length), total:length, by_combo:(map(select(.ticker|test("26DEC2[789]|26DEC3")))|map(.combo)|unique|length)}' $L
→ {"sealed_token":68,"total":10289,"by_combo":3}
```
