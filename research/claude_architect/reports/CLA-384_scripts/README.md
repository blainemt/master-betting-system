# CLA-384 scripts: leg-selection rules, niche open models / repos

Research and shadow only. Nothing here places orders, sends or accepts RFQs, loads credentials, opens a database, or edits production code. No result for any game on or after Dec 27, 2026 was read. The Dec 27 pool file holds pre-game quotes only (`result: null`).

**What ran.** Only `jq` ran (Dec 27, 2026, about 8:51–9:00 PM PT). `python3` was refused. `cla384_leg_rules.py` is a stdlib port of S1 and of the S2/T7 builder, written against the jq programs and **not executed**.

All commands run from `research/claude_architect/reports/`.

## Inputs (all written by earlier briefs)

| File | Rows | What |
|---|---:|---|
| `CLA-196_scripts/wf_trk_iso.jsonl` | 18,421 test legs | Tracked Kalshi legs, Dec 10–26, last pre-game quote (`a` ask, `m` mid, `w` width in dollars), production `cal_p` (`c`), walk-forward isotonic scores, result `y` |
| `CLA-196_scripts/wf_dabble_iso.jsonl` | 962 | Graded Dabble legs with engine probability `p`, pooled isotonic `ipool` |
| `CLA-286_scripts/s2_wf_placed.jsonl` | 8,021 | Placed ticket legs Oct 21–Dec 26 with sport-class cell `cs`, ask `a`, result `y`, date index `di` |
| `CLA-286_scripts/s4_trk_flags.jsonl` | 26,977 | Tracked legs Dec 3–26 with first ask `fa`, last mid `lm`, `clv_b` |
| `CLA-286_scripts/s5_ticket_replay.jsonl` | 339 | Placed tickets with per-leg ask, result, `PROT_SUB96`, `NEW_CATEGORY` |
| `CLA-286_scripts/shadow_legs_2026-12-27.jsonl` | 1,310 | Dec 27 pre-game candidate pool (NBA 1,201, NHL 109), no results |

## Programs (exactly as run)

Shared helper, pasted at the front of T1, T2, T4, T5, T8 (date-clustered sum SE with G/(G−1)):

```
def cse(f): (group_by(.d) | map([.[]|f]|add)) as $S | ($S|length) as $G | (if $G>1 then (($G/($G-1)) * ($S|map(.*.)|add)) | sqrt else null end);
```

**T1 model-vs-mid disagreement bands** → `t1_disagreement_bands.jsonl`
```
jq -s -c '<cse> [.[] | select(.w<=0.05 and .m>=0.85 and .m<0.97 and .c!=null)] | map(. + {b: (if (.c-.m) <= -0.05 then "1_le-5" elif (.c-.m) <= -0.02 then "2_-5..-2" elif (.c-.m) < 0.02 then "3_flat" elif (.c-.m) < 0.05 then "4_+2..+5" else "5_ge+5" end), live: (if .sp=="ncaab" then "ncaab" else "live5" end), mn2: ([.c,.m]|min)}) | (group_by([.live,.b]) + group_by(.live) + [.]) | map({live: (if (map(.live)|unique|length)==1 then .[0].live else "all" end), b: (if (map(.b)|unique|length)==1 then .[0].b else "ALL" end), n: length, nd: ([.[].d]|unique|length), ng: ([.[].g]|unique|length), hit: ((([.[].y]|add)/length*10000|round)/100), mid: ((([.[].m]|add)/length*10000|round)/100), c: ((([.[].c]|add)/length*10000|round)/100), gap_mid_pp: ((100*(([.[].y]|add) - ([.[].m]|add))/length*100|round)/100), se_pp: ((100*cse(.y-.m)/length*100|round)/100), brier_mid: (([.[]|(.m-.y)*(.m-.y)]|add)/length*100000|round/100000), brier_min: (([.[]|(.mn2-.y)*(.mn2-.y)]|add)/length*100000|round/100000), brier_c: (([.[]|(.c-.y)*(.c-.y)]|add)/length*100000|round/100000), dB_min_mid_se: (cse(((.mn2-.y)*(.mn2-.y))-((.m-.y)*(.m-.y)))/length*100000|round/100000)})[]' CLA-196_scripts/wf_trk_iso.jsonl
```

**T2 trailing 3-slate cell record (category auto-block test)** → `t2_cell_trailing_record.jsonl`
```
jq -s -c '<cse> [.[] | select(.a>=0.5 and .a<1)] | group_by(.cs) | map((group_by(.di)|map({di:.[0].di, s:(map(.y-.a)|add), n:length})) as $agg | .[] | . as $l | ($agg|map(select(.di < $l.di and .di >= $l.di-3))) as $w | ($w|map(.n)|add // 0) as $tn | $l + {tn:$tn, tg:(if $tn>0 then ($w|map(.s)|add)/$tn else null end)}) | map(. + {st: (if .tn<30 then "THIN" elif .tg <= -0.03 then "COLD" elif .tg >= 0.03 then "HOT" else "NEUTRAL" end), pr: (if .c5=="PROT_YES" then "prot" else "nonprot" end)}) | [.[]|select(.di>=10)] | (group_by(.st) + group_by([.pr,.st])) | map({st:.[0].st, pr:(if (map(.pr)|unique|length)==1 then .[0].pr else "all" end), n:length, nd:([.[].d]|unique|length), hit:((([.[].y]|add)/length*10000|round)/100), ask:((([.[].a]|add)/length*10000|round)/100), gap_pp:((100*(([.[].y]|add)-([.[].a]|add))/length*100|round)/100), se_pp:((100*cse(.y-.a)/length*100|round)/100), trail_gap_pp:((([.[].tg//0]|add)/length*10000|round)/100)})[]' CLA-286_scripts/s2_wf_placed.jsonl
```
T2b (printed only) is the same pipeline restricted to `.c5=="PROT_YES"` and grouped by `[.st, (if .a>=0.96 then "ge96" else "lt96" end)]`.

**T3 ticket veto replay** → `t3_ticket_veto_replay.jsonl`
```
jq -s -c '[.[] | select(.legs != null and (.legs|length)>0) | {t:.ticket_id, s:.slate, st:.stake_usd, n:(.legs|length), sub96:([.legs[]|select(.PROT_SUB96)]|length), newc:([.legs[]|select(.NEW_CATEGORY)]|length), win:([.legs[]|.y]|all(.==1)), miss:([.legs[]|select(.y==0)]|length), pw:([.legs[]|.ask]|reduce .[] as $x (1; .*$x)), em:([.legs[]|1-.ask]|add)}] | (. as $all | ["all","sub96_any","sub96_none","sub96_none_and_newc_none"] | map(. as $g | ($all | map(select(if $g=="all" then true elif $g=="sub96_any" then .sub96>0 elif $g=="sub96_none" then .sub96==0 else (.sub96==0 and .newc==0) end))) | {grp:$g, tickets:length, slates:([.[].s]|unique|length), wins:([.[]|select(.win)]|length), exp_wins_ask:(([.[].pw]|add)*100|round/100), legs:([.[].n]|add), miss:([.[].miss]|add), exp_miss_ask:(([.[].em]|add)*10|round/10), stake_usd:([.[].st]|add), mean_legs:((([.[].n]|add)/length)*10|round/10)}))[]' CLA-286_scripts/s5_ticket_replay.jsonl
```

**T4 Dabble engine calibration (test dates = 6th date onward)** → `t4_dabble_calibration.jsonl`
```
jq -s -c '<cse> ([.[].d]|unique|.[5]) as $d0 | [.[] | select(.d >= $d0 and .p != null)] | map(. + {b:(if .p<0.5 then "0_<50" elif .p<0.6 then "1_50-60" elif .p<0.7 then "2_60-70" elif .p<0.8 then "3_70-80" else "4_80+" end)}) | (group_by(.b) + [.]) | map({b:(if (map(.b)|unique|length)==1 then .[0].b else "ALL" end), n:length, nd:([.[].d]|unique|length), hit:((([.[].y]|add)/length*10000|round)/100), p:((([.[].p]|add)/length*10000|round)/100), gap_pp:((100*(([.[].y]|add)-([.[].p]|add))/length*100|round)/100), se_pp:((100*cse(.y-.p)/length*100|round)/100), brier_p:(([.[]|(.p-.y)*(.p-.y)]|add)/length*10000|round/10000), brier_iso:(([.[]|(.ipool-.y)*(.ipool-.y)]|add)/length*10000|round/10000), test_from:$d0})[]' CLA-196_scripts/wf_dabble_iso.jsonl
```

**T5 first-quote vs close (re-quote rule)** → `t5_clv_requote.jsonl`
```
jq -s -c '<cse> [.[] | select(.tight and .fa>=0.85 and .fa<0.95 and .lm!=null and .y!=null)] | map(. + {live:(if .sp=="ncaab" then "ncaab" else "live5" end)}) | (group_by([.live,.clv_b]) + group_by(.live)) | map({live:.[0].live, clv:(if (map(.clv_b)|unique|length)==1 then .[0].clv_b else "ALL" end), n:length, nd:([.[].d]|unique|length), hit:((([.[].y]|add)/length*10000|round)/100), first_ask:((([.[].fa]|add)/length*10000|round)/100), last_mid:((([.[].lm]|add)/length*10000|round)/100), gap_first_ask_pp:((100*(([.[].y]|add)-([.[].fa]|add))/length*100|round)/100), se1:((100*cse(.y-.fa)/length*100|round)/100), gap_last_mid_pp:((100*(([.[].y]|add)-([.[].lm]|add))/length*100|round)/100), se2:((100*cse(.y-.lm)/length*100|round)/100)})[]' CLA-286_scripts/s4_trk_flags.jsonl
```

**T8 calibration by quote width, mid 85–95c** → `t8_width_calibration.jsonl`
```
jq -s -c '<cse> [.[] | select(.m>=0.85 and .m<0.95 and .w<=0.05)] | map(. + {wb:(if .w<=0.0101 then "w1" elif .w<=0.0201 then "w2" else "w3_5" end), live:(if .sp=="ncaab" then "ncaab" else "live5" end)}) | (group_by([.live,.wb]) + group_by(.wb)) | map({live:(if (map(.live)|unique|length)==1 then .[0].live else "all" end), wb:.[0].wb, n:length, nd:([.[].d]|unique|length), ng:([.[].g]|unique|length), hit:((([.[].y]|add)/length*10000|round)/100), mid:((([.[].m]|add)/length*10000|round)/100), ask:((([.[].a]|add)/length*10000|round)/100), gap_mid_pp:((100*(([.[].y]|add)-([.[].m]|add))/length*100|round)/100), se_mid:((100*cse(.y-.m)/length*100|round)/100), gap_ask_pp:((100*(([.[].y]|add)-([.[].a]|add))/length*100|round)/100), se_ask:((100*cse(.y-.a)/length*100|round)/100), log_eff:((([.[]|(.m|log)/(.a|log)]|add)/length)*1000|round/1000)})[]' CLA-196_scripts/wf_trk_iso.jsonl
```

**T8b 1c-wide legs at mid 85–88c** → `t8b_floor_1c_cell.jsonl`
```
jq -s -c '<cse> [.[] | select(.m>=0.85 and .m<0.88 and .w<=0.0101)] | map(. + {live:(if .sp=="ncaab" then "ncaab" else "live5" end)}) | (group_by(.live) + [.]) | map({live:(if (map(.live)|unique|length)==1 then .[0].live else "all" end), n:length, nd:([.[].d]|unique|length), hit:((([.[].y]|add)/length*10000|round)/100), mid:((([.[].m]|add)/length*10000|round)/100), gap_mid_pp:((100*(([.[].y]|add)-([.[].m]|add))/length*100|round)/100), se:((100*cse(.y-.m)/length*100|round)/100)})[]' CLA-196_scripts/wf_trk_iso.jsonl
```

**S1 leg admission on the Dec 27 pool** → `s1_shadow_legs_2026-12-27.jsonl` (1,310 rows, 378 admitted)
```
jq -s -c '[.[] | . + {thr:(.ticker|split("-")|last|tonumber)}] | (map(select(.class5=="NO_PROP" and .tight_quote and .ask<0.98 and .mid>=0.85)) | group_by([.player,.family]) | map(max_by(.thr)|.leg_id)) as $noeli | (map(select(.class5=="YES_PROP" and .tight_quote and .ask<0.98 and .ask>=0.96)) | group_by([.player,.family]) | map(min_by(.thr)|.leg_id)) as $yeseli | map(. as $l | ([ (if .LIVE_EXCLUDED_SPORT then "V1_SPORT" else empty end), (if (.tight_quote|not) then "V2_WIDE" else empty end), (if .mid<0.85 then "V3_BAND_LOW" else empty end), (if .ask>=0.98 then "V4_PRICE98" else empty end), (if .class5=="YES_PROP" and .ask<0.96 then "V5_PROT_SUB96" else empty end), (if .class5=="NO_PROP" and .tight_quote and .ask<0.98 and .mid>=0.85 and (($noeli|index($l.leg_id))==null) then "V6_TIGHTER_RUNG" else empty end), (if .class5=="YES_PROP" and .tight_quote and .ask<0.98 and .ask>=0.96 and (($yeseli|index($l.leg_id))==null) then "V6_TIGHTER_RUNG" else empty end) ]) as $v | {schema:"cla384.leg_rules.leg.v1", shadow_only:true, asof_date:.asof_date, leg_id:.leg_id, ticker:.ticker, side:.side, sport:.sport, family:.family, player:.player, game_id:.game_id, class5:.class5, rung_thr:.thr, ask:.ask, bid:.bid, mid:.mid, width_c:.width_c, hours_to_start:(((.tip-.quote_t)/360|round)/10), p_leg:(if .tight_quote then .mid else null end), band:(if .mid>=0.98 then "B98" elif .mid>=0.95 then "B95_97" elif .mid>=0.85 then "B85_95" else "BLOW" end), role:(if .class5=="YES_PROP" then "PROT_FLOOR" elif .class5=="NO_PROP" then "NO_CEIL" else "LINE" end), needs_prot_twin:(.class5=="YES_PROP"), veto:$v, admit:($v|length==0), model_gap_display:.model_gap, new_category_display:.NEW_CATEGORY, result:null})[]' CLA-286_scripts/shadow_legs_2026-12-27.jsonl
```
Check values: 1,310 rows; 378 admitted (369 `NO_CEIL` over 176 players and 19 games; 9 `PROT_FLOOR` over 9 players and 5 games); vetoes V2 2, V3 733, V4 21, V5 437, V6 7 (a leg can carry several).

**S2 wave of four ladder tickets, ranked by mid, ≤5 legs/game, one leg per player, player on ≤2 tickets, target on fair (mid) multiplier** → `s2_ladder_tickets_2026-12-27.jsonl`. **T7 single tickets, target on product-of-asks multiplier, rank by mid vs rank by spread efficiency** → `t7_multiplier_efficiency.jsonl`. Both programs are long; their bodies are:

```
# S2
jq -s -c '(map(select(.admit)) | (map(select(.role=="PROT_FLOOR"))|sort_by(-.mid)) + (map(select(.role=="NO_CEIL"))|sort_by(-.mid))) as $cand | reduce ([100,250,500,1000][]) as $M ({use:{}, out:[]}; . as $st | (reduce $cand[] as $l ({legs:[], ln:0, pg:{}, pl:{}}; if .ln >= ($M|log) then . elif ((.pg[$l.game_id] // 0) >= 5) then . elif (.pl[$l.player] // false) then . elif (($st.use[$l.player] // 0) >= 2) then . else .legs += [$l] | .ln += (-($l.mid|log)) | .pg[$l.game_id] = ((.pg[$l.game_id] // 0)+1) | .pl[$l.player] = true end)) as $t | .out += [{schema:"cla384.leg_rules.ticket.v1", shadow_only:true, rung:$M, reached:($t.ln >= ($M|log)), legs:($t.legs|length), prot_floors:($t.legs|map(select(.role=="PROT_FLOOR"))|length), fair_mult_mid:(($t.ln|exp)*10|round/10), mult_at_ask:((-($t.legs|map(.ask|log)|add)|exp)*10|round/10), p_all_mid:((-$t.ln|exp)*100000|round/100000), exp_miss_mid:(($t.legs|map(1-.mid)|add)*100|round/100), games:($t.legs|map(.game_id)|unique|length), max_legs_one_game:($t.pg|to_entries|map(.value)|max), reused_players:($t.legs|map(select(($st.use[.player] // 0) >= 1))|length), stake_usd:2.5, fair_payout_usd:((($t.ln|exp)*2.5)*100|round/100), first5:($t.legs[0:5]|map({pl:.player,fam:.family,thr:.rung_thr,sd:.side,m:.mid,a:.ask}))}] | reduce $t.legs[] as $l (.; .use[$l.player] = ((.use[$l.player] // 0)+1))) | .out[]' CLA-384_scripts/s1_shadow_legs_2026-12-27.jsonl

# T7
jq -s -c 'def build($cand; $M): reduce $cand[] as $l ({legs:[], la:0, lm:0, pg:{}, pl:{}}; if .la >= ($M|log) then . elif ((.pg[$l.game_id] // 0) >= 5) then . elif (.pl[$l.player] // false) then . else .legs += [$l] | .la += (-($l.ask|log)) | .lm += (-($l.mid|log)) | .pg[$l.game_id] = ((.pg[$l.game_id] // 0)+1) | .pl[$l.player] = true end); map(select(.admit)) as $a | (($a|map(select(.role=="PROT_FLOOR"))|sort_by(-.mid)) + ($a|map(select(.role=="NO_CEIL"))|sort_by(-.mid))) as $bymid | (($a|map(select(.role=="PROT_FLOOR"))|sort_by((.mid|log)/(.ask|log))) + ($a|map(select(.role=="NO_CEIL"))|sort_by([((.mid|log)/(.ask|log)), -.mid]))) as $byeff | [["rank_mid",$bymid],["rank_eff",$byeff]] | map(.[0] as $nm | .[1] as $c | [100,250,500,1000] | map(. as $M | build($c; $M) | {ranker:$nm, ask_mult_target:$M, reached:(.la >= ($M|log)), legs:(.legs|length), ask_mult:((.la|exp)*10|round/10), p_win_mid:((-.lm|exp)*100000|round/100000), value_per_usd:(((-.lm|exp)*(.la|exp))*1000|round/1000), exp_miss_mid:((.legs|map(1-.mid)|add)*100|round/100), mean_width_c:((.legs|map(.width_c)|add)/(.legs|length)*100|round/100), mean_mid:((.legs|map(.mid)|add)/(.legs|length)*1000|round/1000)}))[][]' CLA-384_scripts/s1_shadow_legs_2026-12-27.jsonl
```

`t6_dec27_ladder_capacity.jsonl` is an earlier capacity pass (safest NO rung per player, band filter, one leg per player, PROT anchors at standard mid ≥ 0.955 and ask < 0.98, game caps 3/4/5). It is superseded by S1/S2 but kept because the report quotes its ≤3-per-game figure.

## Files

| File | What |
|---|---|
| `t1_…` to `t8_…jsonl` | Test outputs (T6 is the capacity pass) |
| `s1_shadow_legs_2026-12-27.jsonl` | Shadow leg rows, schema `cla384.leg_rules.leg.v1` |
| `s2_ladder_tickets_2026-12-27.jsonl` | Shadow ticket rows, schema `cla384.leg_rules.ticket.v1` |
| `multiple_testing_ledger.jsonl` | Every look in this brief |
| `cla384_leg_rules.py` | Unexecuted stdlib port of S1 and the builder, plus a Dabble 16 builder |
