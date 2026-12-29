# CLA-416 scripts: post-mortem of real Kalshi NFL receiving legs (receiver drops, contested targets, route role)

Every command below ran exactly as written: inline single-line `jq`, absolute paths, no `cd`. The runs were on December 27, 2026, between 9:40 and 9:50 PM PT. `python3` needed approval in this runner and was not used, so `cla416_receiver_postmortem.py` is **unexecuted**.

R = `/workspace/master-betting`, S = `R/research/claude_architect/reports/CLA-416_scripts`. Shell variables are refused in this runner, so write the paths out in full when you run these.

Sealing: every ticket leg comes from `CLA-407_scripts/dec_nfl_legs_v2.jsonl`, which keeps only tickets whose legs all carry a ticker date token on or before 26DEC26. ESPN box scores were read only for these four games (all on or before Dec 26 PT): 401873142 (BUF–DEN, Dec 25), 401873143 (LAR–SEA, Dec 25 PT), 401873145 (CIN–IND, Dec 26), and 401873147 (WAS–MIN, Dec 26 PT; 01:00Z Dec 27). No result for any Dec 27+ game was opened. `rec_quotes.jsonl` was used for Dec 27–28 **quote supply counts only** (no outcomes).

## Inputs reused

| File | From | Use |
|---|---|---|
| `CLA-407_scripts/dec_nfl_legs_v2.jsonl` | CLA-407 | 864 December NFL ticket-legs with tree class, ask, PRE/LIVE/UNK timing, ticket miss count `tnm` |
| `CLA-227_scripts/stage_b_asof.jsonl` | CLA-227 | As-of receiver twins (`croe`, `crel`, `yacoe`, `adot`, `snsh`, `cr`, `T`, `R`, `n`) plus the same-game line `act` |
| `CLA-227_scripts/thresholds_wf.jsonl` | CLA-227 | Flag cuts for season 2026 from 2023–2025 data only |
| `CLA-227_scripts/wf_legs.jsonl` | CLA-227 | Walk-forward model legs 2023–2026 (the universe of legs we did not place) |
| `CLA-227_scripts/rec_quotes.jsonl` | CLA-227 | Kalshi KXNFLREC / KXNFLRECYDS quotes captured 2026-12-26 18:25 UTC |
| `CLA-137_scripts/rp.jsonl` | CLA-137 | 35,593 WR/TE/RB player-games with at least one target, 2020–2026 |
| `data/_guardian_backfill/2026-12-26/nfl/nfl_games.csv` | nflverse | Closing spread and total |

## Stage J1: real receiving legs joined to as-of twins

```
jq -c 'select((.kind=="hist" and .s==2026 and .w >= 13) or .kind=="slate")' R/research/claude_architect/reports/CLA-227_scripts/stage_b_asof.jsonl > S/asof_2026w13_16.jsonl
jq -c 'select(.cls=="pass_rec")' R/research/claude_architect/reports/CLA-407_scripts/dec_nfl_legs_v2.jsonl > S/rec_ticket_legs.jsonl
cat S/asof_2026w13_16.jsonl S/rec_ticket_legs.jsonl | jq -c -n 'def kt: {"JAX":"JAC","LA":"LAR"}[.] // .; def toks: gsub("[.]";"") | split(" ") | map(select(length>0 and (test("^(Jr|Sr|II|III|IV|V)$")|not))); def keys: (.nm|toks) as $t | ($t[0][0:1]|ascii_upcase) as $i | [($i + ($t[-1]|gsub("[^A-Za-z]";"")|ascii_upcase)), ($i + ($t[1:]|join("")|gsub("[^A-Za-z]";"")|ascii_upcase))] | unique; reduce inputs as $r ({A:{}, L:[]}; if ($r|has("kind")) then (($r.tm|kt) as $k | reduce ($r|keys[]) as $q (.; .A[$k + $q] += [$r])) else .L += [$r] end) | .A as $A | .L[] | . as $l | (.t|split("-")) as $p | ($p[2]|gsub("[0-9]";"")) as $u | ($p[3]|tonumber) as $rung | (if (.ser|test("RECYDS")) then "recy" else "rec" end) as $mk | ($A[$u] // []) as $c | ([$c[] | select(.w == $l.wk)] | first) as $same | ([$c[] | select(.w < $l.wk)] | max_by(.w)) as $prev | ($same // $prev) as $m | $l + {u:$u, rung:$rung, mk:$mk, jn:(if $same then "same_week" elif $prev then "prior_week" else "none" end), pid:($m.pid // null), nm:($m.nm // null), pos:($m.pos // null), tw:($m.tw // null), act:(if $same then $same.act else null end)}' > S/rec_legs_joined.jsonl
```

Result: 479 ticket-legs. 430 joined to a WR/TE twin row; the 49 unjoined are RBs, which CLA-227 does not cover. Week-16 rows for BUF–DEN, CIN–IND, LAR–SEA and WAS–MIN joined to `slate` rows, which hold as-of twins but no outcome.

## Stage J2: flags (2026 cuts from 2023–2025 only)

```
jq -c '. as $l | ({"WR":{"a67":12.028,"a33":9.44,"s10":0.502,"c10":-0.07,"y67":0.21,"r33":-0.023},"TE":{"a67":7.415,"a33":5.82,"s10":0.474,"c10":-0.048,"y67":0.25,"r33":-0.005}}[.pos // "X"]) as $c | (if $c and .tw and .tw.ok then {deep:(.tw.adot >= $c.a67), shallow:(.tw.adot <= $c.a33), part:(.tw.snsh != null and .tw.snsh < $c.s10), lowrel:(.tw.crel <= $c.c10), hiyac:(.tw.yacoe >= $c.y67), lowcroe:(.tw.croe <= $c.r33)} else null end) as $f | . + {f:$f, tpg:(if .tw then (.tw.T / .tw.n) else null end), x:(if .act then (if .mk=="rec" then .act.rec else .act.recy end) else .actual end), cls2:((if .s=="yes" then "YES" else "NO" end) + "_" + .mk + (if .prot then "_PROT" else "" end))}' S/rec_legs_joined.jsonl > S/rec_legs_flagged.jsonl
```

## Stage J3: box lines for every leg (as-of act, ESPN for Dec 25–26, rp.jsonl for RBs)

```
cat R/data/raw/grading/espn_nfl_401873142.json R/data/raw/grading/espn_nfl_401873143.json R/data/raw/grading/espn_nfl_401873145.json R/data/raw/grading/espn_nfl_401873147.json | jq -c '.header.competitions[0].date as $d | .boxscore.players[] | .team.abbreviation as $tm | .statistics[] | select(.name=="receiving") | .keys as $k | .athletes[] | {d:$d, tm:$tm, nm:.athlete.displayName, st:([$k, .stats] | transpose | map({(.[0]):.[1]}) | add)}' > S/espn_rec_box_dec25_26.jsonl
grep '"s":2026' R/research/claude_architect/reports/CLA-137_scripts/rp.jsonl | jq -c 'select(.pos=="RB") | {src:"rp", nm, tm, w, rec, tgt, recy, yac}' > S/rp_rb_2026.jsonl
```

The join program that writes `S/rec_legs_final.jsonl` is the same name-key reducer as J1. It dispatches on `src=="rp"`, then on `has("st")` (ESPN), and otherwise treats the row as a leg. It writes `box` (`tgt`, `rec`, `recy`, `src`), `xb` (the realised stat for the leg's market) and `tpg`. Check: 463 of 463 graded legs with a box line reproduce Kalshi's grade (`xb >= rung` for YES, `xb < rung` for NO). Nine legs (Dawson Knox and Tory Horton) have no receiving line.

## Stage J4: as-of L8 player history (cushion, rung hit rate, target CV)

```
grep '"s":2026' R/research/claude_architect/reports/CLA-137_scripts/rp.jsonl | jq -c '{src:"rp", nm, tm, w, rec, tgt, recy}' > S/rp_all_2026.jsonl
```

Then `cat S/rp_all_2026.jsonl S/rec_legs_final.jsonl | jq -c -n '…'` (same key reducer). For each leg it takes the player's last 8 games strictly before the leg week and adds `l8 = {n, xm, xsd, xmin, tm, tsd, tmin, hit_rate_rung, cush = xm / rung, tcv = tsd / tm}`. The output is `S/rec_legs_l8.jsonl`, the master table for every analysis below. Caveat: `rp.jsonl` lists only games in which the player drew a target, so L8 means are slightly high for part-timers.

## A1: leg-level table (distinct ticker × side × timing)

```
jq -s -c 'def summ: {n:length, h:(map(select(.o=="hit"))|length), hr:((map(select(.o=="hit"))|length)/length*1000|round/1000), na:(map(select(.ask!=null))|length), mask:(if (map(select(.ask!=null))|length)>0 then (map(select(.ask!=null)|.ask)|add/length*1000|round/1000) else null end), gap:(if (map(select(.ask!=null))|length)>0 then (map(select(.ask!=null) | (if .o=="hit" then 1 else 0 end) - .ask)|add/length*1000|round/1000) else null end), brier:(if (map(select(.ask!=null))|length)>0 then (map(select(.ask!=null) | pow((if .o=="hit" then 1 else 0 end) - .ask; 2))|add/length*10000|round/10000) else null end)}; map(select(.o=="hit" or .o=="miss")) | unique_by(.t + "|" + .s + "|" + .timing) | {all:summ, by_cls:(group_by(.cls2)|map({k:.[0].cls2} + summ)), by_timing:(group_by(.timing)|map({k:.[0].timing} + summ)), by_pos:(group_by(.pos)|map({k:.[0].pos} + summ)), pre_by_cls:(map(select(.timing=="PRE")) | group_by(.cls2)|map({k:.[0].cls2} + summ)), ask_band:(map(select(.ask!=null)) | group_by(if .ask >= 0.96 then "96+" elif .ask >= 0.90 then "90-95" elif .ask >= 0.85 then "85-89" else "<85" end) | map({k:(.[0].ask|if . >= 0.96 then "96+" elif . >= 0.90 then "90-95" elif . >= 0.85 then "85-89" else "<85" end)} + summ))}' S/rec_legs_final.jsonl
```

## A2: miss autopsy (cause classes) → `S/a2_miss_autopsy.json`

Classes for YES misses:
- `Z_no_line`: no box line.
- `V_volume`: targets ≤ 0.67 × the as-of targets per game.
- `C_catch`: otherwise, if receptions − targets × as-of catch rate ≤ −1.0.
- `E_eff`: everything else.

Classes for NO misses:
- `V_spike`: targets ≥ 1.5 × the as-of targets per game.
- `C_catch_up`: otherwise, if receptions − targets × catch rate ≥ +1.0.
- `E_eff_up`: everything else.

The RB catch rate defaults to 0.78.

```
jq -s -c 'map(select(.o=="hit" or .o=="miss")) | unique_by(.t + "|" + .s) | map(. as $l | (.tw.cr // 0.78) as $cr | (if .box then .box else {tgt:0, rec:0, recy:0} end) as $b | (.tpg // null) as $tp | . + {cause:(if .o=="hit" then "hit" elif .s=="yes" then (if .box==null then "Z_no_line" elif ($tp != null and $b.tgt <= 0.67 * $tp) then "V_volume" elif ($b.rec - $b.tgt * $cr) <= -1.0 then "C_catch" else "E_eff" end) else (if ($tp != null and $b.tgt >= 1.5 * $tp) then "V_spike" elif ($b.rec - $b.tgt * $cr) >= 1.0 then "C_catch_up" else "E_eff_up" end) end), dist:(if .xb != null and .rung > 0 then (.xb / .rung * 100 | round / 100) else null end)}) | {yes:(map(select(.s=="yes" and .o=="miss")) | {n:length, by:(group_by(.cause)|map({k:.[0].cause, n:length, prot:(map(select(.prot))|length), pre:(map(select(.timing=="PRE"))|length)})), mk:(group_by(.mk)|map({k:.[0].mk, n:length})), med_dist:(map(.dist // 0)|sort|.[length/2|floor]), near:(map(select((.dist // 0) >= 0.8))|length)}), no:(map(select(.s=="no" and .o=="miss")) | {n:length, by:(group_by(.cause)|map({k:.[0].cause, n:length, pre:(map(select(.timing=="PRE"))|length)})), med_dist:(map(.dist // 0)|sort|.[length/2|floor])}), rows:(map(select(.o=="miss")) | map({t:(.t|split("-")[2:]|join("-")), s, pos, timing, ask, tgt:.box.tgt, rec:.box.rec, recy:.box.recy, tpg:(if .tpg then (.tpg*10|round/10) else null end), cr:(if .tw then (.tw.cr*100|round/100) else null end), cause, f:(if .f then (.f|to_entries|map(select(.value)|.key)|join(",")) else null end)}))}' S/rec_legs_final.jsonl > S/a2_miss_autopsy.json
```

## A3: flags on real legs and on the historical YES panel

Real legs: `jq -s -c 'def summ: …; map(select((.o=="hit" or .o=="miss") and .f != null)) | unique_by(.t + "|" + .s) | . as $A | ["deep","shallow","part","lowrel","hiyac","lowcroe"] | map(. as $fl | {flag:$fl, yes_on:…, yes_off:…, no_on:…, no_off:…})' S/rec_legs_final.jsonl`. The `summ` here adds `hr_a`, the hit rate on legs that have an ask.

Historical (passed-leg universe):

```
jq -s -c 'def summ: if length==0 then {n:0} else {n:length, hr:((map(.y)|add)/length*1000|round/1000), mp:((map(.p)|add)/length*1000|round/1000), gap:(((map(.y)|add) - (map(.p)|add))/length*1000|round/1000)} end; map(select(.c|test("^YES"))) | . as $A | {by_flag:(["deep","shallow","part","lowrel","hiyac"] | map(. as $fl | {flag:$fl, on:($A|map(select(.f[$fl]))|summ), off:($A|map(select(.f[$fl]|not))|summ), on_by_season:($A|map(select(.f[$fl]))|group_by(.s)|map({s:.[0].s} + summ))})), w14_16:($A|map(select(.s==2026 and .w>=14))|{all:summ, shallow:(map(select(.f.shallow))|summ), notshallow:(map(select(.f.shallow|not))|summ)})}' R/research/claude_architect/reports/CLA-227_scripts/wf_legs.jsonl
```

## A4: ticket counterfactuals → `S/a4_ticket_counterfactuals.json`

Within each ticket, legs are sorted by ask (highest first). `dup_team` marks a YES leg that has an earlier YES leg from the same team-game; `dup_player` marks a leg that has an earlier leg on the same player. `saved` = tickets whose every miss is removed by the rule. `rec_clean` = tickets whose receiving misses are all removed. `ml` = the product of 1/ask over the hits removed (the multiplier given up).

```
jq -s -c 'def yr: (.s=="yes"); def rm($nm): if $nm=="R1_yes_ask_lt85" then (yr and .ask != null and .ask < 0.85) elif $nm=="R1b_yes_ask_lt85_or_noask" then (yr and (.ask == null or .ask < 0.85)) elif $nm=="R2_live_or_unk" then (.timing != "PRE") elif $nm=="R3_one_yes_per_team" then (.dup_team == true) elif $nm=="R5_shallow_yes" then (yr and .f != null and .f.shallow) elif $nm=="R6_prot_yes_lt96" then (yr and .prot and .ask != null and .ask < 0.96) elif $nm=="R7_all_yes_rec" then yr elif $nm=="R8_catchrisk_yes" then (yr and .f != null and (.f.lowrel or .f.lowcroe)) elif $nm=="R9_deep_no" then (.s=="no" and .f != null and .f.deep) elif $nm=="R10_cush_lt15" then (yr and .l8.cush != null and .l8.cush < 1.5) elif $nm=="R11_one_per_player" then (.dup_player == true) else false end; group_by(.combo) | map(sort_by(0 - (.ask // 0)) | . as $L | to_entries | map(.key as $i | .value as $v | $v + {dup_team:($v.s=="yes" and ([$L[0:$i][] | select(.s=="yes" and .g==$v.g and .team==$v.team)]|length) > 0), dup_player:(([$L[0:$i][] | select(.u==$v.u)]|length) > 0)})) as $T | ["R1_yes_ask_lt85","R1b_yes_ask_lt85_or_noask","R2_live_or_unk","R3_one_yes_per_team","R5_shallow_yes","R6_prot_yes_lt96","R7_all_yes_rec","R8_catchrisk_yes","R9_deep_no","R10_cush_lt15","R11_one_per_player"] | map(. as $nm | ($T | map(. as $legs | ($legs | map(select((.o=="hit" or .o=="miss") and rm($nm)))) as $r | {tnm:$legs[0].tnm, rec_miss:($legs|map(select(.o=="miss"))|length), rm_n:($r|length), rm_miss:($r|map(select(.o=="miss"))|length), rm_hit:($r|map(select(.o=="hit"))|length), ml:($r|map(select(.o=="hit" and .ask != null and .ask > 0)|1/.ask)|reduce .[] as $x (1; . * $x))}) | map(select(.rm_n > 0))) as $A | {rule:$nm, tickets:($A|length), rm_legs:($A|map(.rm_n)|add), rm_miss:($A|map(.rm_miss)|add), rm_hit:($A|map(.rm_hit)|add), miss_share:(if ($A|length) > 0 then (($A|map(.rm_miss)|add) / ($A|map(.rm_n)|add) * 1000 | round / 1000) else null end), saved:($A|map(select(.tnm > 0 and .rm_miss == .tnm))|length), rec_clean:($A|map(select(.rec_miss > 0 and .rm_miss == .rec_miss))|length), med_mult_lost:(if ($A|length) > 0 then ($A|map(.ml)|sort|.[length/2|floor]*100|round/100) else null end)})' S/rec_legs_l8.jsonl > S/a4_ticket_counterfactuals.json
```

## A5: distinct-leg rule cells with game-clustered SE → `S/a5_rule_legs.json`

The input is distinct ticker × side × timing legs that have an ask. `cl` computes the mean of (hit − ask) with a game-cluster sandwich SE.

```
jq -s -c 'def yr: (.s=="yes"); def rm($nm): if $nm=="R1_yes_ask_lt85" then (yr and .ask < 0.85) elif $nm=="R1c_yes_ask_lt90" then (yr and .ask < 0.90) elif $nm=="R2_nonpre" then (.timing != "PRE") elif $nm=="R5_shallow_yes" then (yr and .f != null and .f.shallow) elif $nm=="R6_prot_yes_lt96" then (yr and .prot and .ask < 0.96) elif $nm=="R7_all_yes" then yr elif $nm=="R8_catchrisk_yes" then (yr and .f != null and (.f.lowrel or .f.lowcroe)) elif $nm=="R9_deep_no" then (.s=="no" and .f != null and .f.deep) elif $nm=="R10_cush_lt15" then (yr and .l8.cush != null and .l8.cush < 1.5) elif $nm=="R12_no_ask_lt85" then (.s=="no" and .ask < 0.85) elif $nm=="R13_low_it_yes" then (yr and .it != null and .it < 19.5) elif $nm=="KEEP_pre_ask90" then (.timing=="PRE" and .ask >= 0.90) elif $nm=="KEEP_pre_no_ask85" then (.timing=="PRE" and .s=="no" and .ask >= 0.85) elif $nm=="KEEP_pre_yes_ask90" then (.timing=="PRE" and yr and .ask >= 0.90) else false end; def cl: group_by(.g) | map({e:(map((if .o=="hit" then 1 else 0 end) - .ask)|add), n:length}) as $C | ($C|map(.n)|add) as $N | ($C|map(.e)|add/$N) as $m | {gap:($m*1000|round/1000), se:((($C|map(pow(.e - .n*$m; 2))|add) * ($C|length)/(($C|length)-1|if . < 1 then 1 else . end)) | sqrt / $N * 1000 | round / 1000), games:($C|length)}; map(select((.o=="hit" or .o=="miss") and .ask != null)) | unique_by(.t + "|" + .s + "|" + .timing) | . as $A | ["R1_yes_ask_lt85","R1c_yes_ask_lt90","R2_nonpre","R5_shallow_yes","R6_prot_yes_lt96","R7_all_yes","R8_catchrisk_yes","R9_deep_no","R10_cush_lt15","R12_no_ask_lt85","KEEP_pre_ask90","KEEP_pre_no_ask85","KEEP_pre_yes_ask90"] | map(. as $nm | ($A | map(select(rm($nm)))) as $S | if ($S|length) == 0 then {rule:$nm, n:0} else {rule:$nm, n:($S|length), hits:($S|map(select(.o=="hit"))|length), hr:(($S|map(select(.o=="hit"))|length)/($S|length)*1000|round/1000), mask:(($S|map(.ask)|add)/($S|length)*1000|round/1000), brier:(($S|map(pow((if .o=="hit" then 1 else 0 end) - .ask; 2))|add)/($S|length)*10000|round/10000)} + ($S|cl) end)' S/rec_legs_l8.jsonl > S/a5_rule_legs.json
```

`R13_low_it_yes` returns n = 0 because `.it` is not on the leg table; implied team total was tested at team-game level in A7.

## A6: teammate co-miss

Real tickets: player-game YES outcome (a miss on any YES leg for that player), pairs within team-games that have 2+ players. Result: phi 0.275, 62 pairs, 22 team-games.

Historical (2022–2026), `→ S/a6_teammate_phi_hist.json`:

```
jq -s -c 'map(select(.s >= 2021)) | group_by(.pid) | map(sort_by(.s*100 + .w) | . as $A | to_entries | map(.key as $i | .value as $v | ($A[([0,$i-8]|max):$i] | map(.recy)) as $h | select(($h|length) >= 6 and $v.s >= 2022) | ($h|add/length) as $m | select($m >= 30) | {g:$v.g, tm:$v.tm, s:$v.s, pid:$v.pid, m:$m, ra:(($m*0.5)|floor), rb:(($m*0.3)|floor), x:$v.recy})) | add | map(. + {ha:(if .x >= .ra then 1 else 0 end), hb:(if .x >= .rb then 1 else 0 end)}) | group_by(.g + "|" + .tm) | map(select(length >= 2)) | . as $TG | (map(.[])) as $R | {rows:($R|length), team_games:($TG|length), rungs:(["ha","hb"] | map(. as $k | ($R|map(1 - .[$k])|add/length) as $p | ($TG | map(. as $P | [range(0; $P|length) as $i | range($i+1; $P|length) as $j | [(1 - $P[$i][$k]), (1 - $P[$j][$k])]]) | add) as $pairs | (($pairs|map(.[0]*.[1])|add/length) - $p*$p) as $cov | {rung:$k, p_miss:($p*1000|round/1000), pairs:($pairs|length), phi:(($cov/($p*(1-$p)))*1000|round/1000)})), by_season_a:(…same per season…)}' R/research/claude_architect/reports/CLA-137_scripts/rp.jsonl
```

## A7: team target collapse vs pre-game spread and total → `S/team_games_tvr.jsonl`

```
cut -d, -f1,8,9,10,11,27,30 R/data/_guardian_backfill/2026-12-26/nfl/nfl_games.csv | jq -R -c 'split(",") | select(.[0] | test("^202[0-6]_[01][0-9]_")) | {src:"g", g:.[0], s:(.[0][0:4]|tonumber), w:(.[0][5:7]|tonumber), away:.[1], home:.[3], as:(.[2]|tonumber? // null), hs:(.[4]|tonumber? // null), sp:(.[5]|tonumber? // null), tot:(.[6]|tonumber? // null)}' > S/games_2020_2026.jsonl
cat S/games_2020_2026.jsonl R/research/claude_architect/reports/CLA-137_scripts/rp.jsonl | jq -c -n 'reduce inputs as $r ({G:{}, T:{}}; if $r.src=="g" then .G[$r.g] = $r else .T[$r.g + "|" + $r.tm] += $r.tgt end) | .G as $G | .T | to_entries | map((.key|split("|")) as $k | $G[$k[0]] as $g | select($g != null) | ($k[1] == $g.home) as $hm | {g:$k[0], s:$g.s, w:$g.w, tm:$k[1], tgt:.value, spr:(if $g.sp == null then null elif $hm then $g.sp else (0 - $g.sp) end), tot:$g.tot, it:(if $g.sp == null or $g.tot == null then null elif $hm then (($g.tot + $g.sp)/2) else (($g.tot - $g.sp)/2) end), pts:(if $hm then $g.hs else $g.as end), opp_pts:(if $hm then $g.as else $g.hs end)}) | group_by(.tm) | map(sort_by(.s*100 + .w) | . as $A | to_entries | map(.key as $i | .value + {l8:(if $i >= 4 then ($A[([0, $i-8]|max):$i] | map(.tgt) | add / length) else null end)})) | add | map(select(.l8 != null) | . + {tvr:(.tgt / .l8)}) | .[]' > S/team_games_tvr.jsonl
```

`tvr` is team targets ÷ the mean of the previous 8 team-games (across seasons). `spr` is positive when the team is favoured. `it` is the implied team total.

## A8: Dec 26 quoted universe (two games), taken versus passed

`S/dec26_quote_universe.jsonl` holds all 448 CIN–IND and WAS–MIN quotes joined to the ESPN box and to as-of slate twins. `S/dec26_taken.json` maps ticket legs to the standard ticker: `*PROT` is stripped because the capture has no PROT series, and CLA-303 found PROT mid = standard mid. `S/dec26_universe_sides.jsonl` has one row per side with mid ≥ 0.75. YES mid = (yb + ya)/2; NO mid = 1 − YES mid; the asks are `ya` and `na`. The 52 quotes on five players with no receiving line are excluded.

## Traps found this session

1. Week-16 BUF–DEN, CIN–IND, LAR–SEA and WAS–MIN legs join to CLA-227 `slate` rows, which have no outcome. Their box lines come from the ESPN grading files, read one by one. A glob would also read sealed Dec 27 files.
2. The Dec 26 quote capture has no `*PROT` series. Strip `PROT` from the series to match ticket legs, or only 5 of 35 taken legs match.
3. The real-leg table has asks on only 181 of 286 distinct legs, and those 181 fall in 8 games. Any game-clustered SE built on 5–8 clusters is unreliable. Read every cell in this brief as descriptive.
4. `rp.jsonl` omits games with zero targets. Per-player L8 means and historical miss rates are therefore slightly optimistic for part-timers.
5. An all-hit cell (`R9_deep_no`, 22 of 22) gives a near-zero clustered SE. It is not evidence.
