# CLA-676 scripts: follow-through on CLA-643 (booster engine × live/sharp)

Every pass is a read-only, one-line jq program over JSON/JSONL files already on disk. There was no SQLite, no network, no orders and no RFQs. `python3 -c "print(1)"` needed approval in this runner, so `cla676_gate_v2.py` is a desk-checked prototype that was **never executed**.

**Holdout:** graded rows are pre-Dec 27 only (`nc643`, `nba_news_var` filtered `d < "2026-12-27"`, `j670_nba`). The Dec 27–28 pool builds were read for quotes, labels and build metadata only. Drift, hold and dedupe statistics use pregame rows (lead ≥ 0). No result or post-tip path for any Dec 27+ game was read.

Abbreviations: `S` = `/workspace/master-betting/research/claude_architect/reports/CLA-676_scripts`, `P` = `/workspace/master-betting/data/prewarm_pool`. The commands were run with full absolute paths; they are shortened here only for readability.

## Inputs

| File | Use |
|---|---|
| `P/pool_2026122*.json` (88 builds, Dec 26 19:19 – Dec 28 04:31 PT) | quote panel |
| `reports/CLA-643_scripts/nc643.jsonl` | F6 robustness, G3 lab rate |
| `reports/CLA-058_scripts/pg2.jsonl`, `reports/CLA-078_scripts/nba_2027_ou.jsonl` | news-variance test |
| `reports/CLA-670_scripts/j670_nba.jsonl` | F6 core transfer check |

## Outputs

| File | Rows | What |
|---|---|---|
| `pool_panel.jsonl` | 24,577 | one row per leg per build: `b` build epoch (UTC), `bp` build PT minute, `tk`, `sd`, `sp`, `lt`, `gk`, `a`, `bi`, `w`, `ph`, `st` start epoch, `ss` start source, `pr` protected, `shp`/`sha`/`shs` sharp p/age/source, `ct` consensus total, `inj`, `pl`, `lead` |
| `panel_v.jsonl` | 24,577 | `pool_panel` + `fam`, `mid`, `blk`, `hld`, `v` (CLA-643 v1 verdict) |
| `nba_news_var.jsonl` | 266 | NBA games: `ou` close proxy, `tot`, `r` = tot − ou, `vnew_max`, `vnew_sum`, `vout_sum` |
| `cla676_gate_v2.py` | — | unexecuted Python port (gate v2, G8, hold tracker, shadow row v2) |

## Programs (exact bodies as run)

Panel build:

```
cat P/pool_2026122*.json | jq -c '(.generated_pt[0:19] + "Z" | fromdateiso8601 + 28800) as $T | .generated_pt as $G | .legs[] | (((.start_utc // "")[0:19] + "Z" | fromdateiso8601? // null)) as $st | {b:$T, bp:$G[0:16], tk:.ticker, sd:.side, sp:.sport, lt:.leg_type, gk:.game_key, a:.side_ask, bi:.side_bid, w:.spread, ph:.phase, st:$st, ss:.start_source, oc:.occurrence_utc, pr:.protected, shp:.sharp_p, sha:.sharp_age_min, shs:.sharp_source, ct:.consensus_total, inj:.injury_status, pl:.player, lead:(if $st == null then null else (($st - $T)/60|round) end)}' > S/pool_panel.jsonl
```

Stage V (v1 verdict per row):

```
jq -c '(if .lt == "prot_yes_floor" then "PROT_YES" elif (.lt == "team_total_no" or .lt == "tail_total_no" or .lt == "game_total_no") then "TAIL_TOTAL_NO" elif .lt == "team_total_yes" then "TOTAL_YES_FLOOR" elif .lt == "spread_no" then "ALT_SPREAD_NO" elif .lt == "moneyline_yes" then "ML_YES" else "OTHER" end) as $f | (if .a != null and .bi != null then ((.a + .bi)/2) else null end) as $m | . + {fam:$f, mid:$m, blk:([ (if .sp == "NCAAB" then "B_NCAAB" else empty end), (if $f == "PROT_YES" and 0.96 > (.a // 0) then "B_PROT_LT96" else empty end), (if $f == "PROT_YES" and .pr != true then "B_PROT_FLAG_FALSE" else empty end), (if .ph != "pregame" then "B_LIVE" else empty end), (if .lead != null and 0 > .lead then "B_STARTED" else empty end), (if (.inj // "") | test("Out|Doubtful") then "B_OWN_STATUS" else empty end)]), hld:([ (if (.w // 1) > 0.0401 then "H_WIDE_GT4C" else empty end), (if .a == null or .bi == null or .bi == 0 then "H_NO_TWO_SIDED" else empty end)])} | . + {v:(if (.blk|length) > 0 then "BLOCK" elif (.hld|length) > 0 then "HOLD" elif .fam == "ALT_SPREAD_NO" then "SHADOW" elif .fam == "TAIL_TOTAL_NO" and .a >= 0.85 then "BOOSTER" elif .fam == "PROT_YES" then "ANCHOR" else "FILLER" end)}' S/pool_panel.jsonl > S/panel_v.jsonl
```

Panel overview (phase × lead, start source, sharp source):

```
jq -s -c 'def lb: if .lead == null then "null" elif .lead < 0 then "a_started" elif .lead < 60 then "b_0_60" elif .lead < 180 then "c_60_180" elif .lead < 360 then "d_180_360" else "e_360+" end; {builds:(map(.bp)|unique|length), legs:(map(.tk+.sd)|unique|length), lt:(group_by(.lt)|map([.[0].lt,length])), ph_lead:(map(. + {lb:lb})|group_by([.ph,.lb])|map([.[0].ph,.[0].lb,length])), ss:(group_by(.ss)|map([.[0].ss,length])), shs:(group_by(.shs)|map([.[0].shs,length]))}' S/pool_panel.jsonl
```

P7a: verdicts, anchor supply by lead, anchors per build:

```
jq -s -c 'def lb: if .lead < 60 then "b_0_60" elif .lead < 180 then "c_60_180" elif .lead < 360 then "d_180_360" else "e_360+" end; map(select(.ph == "pregame" and .lead != null and .lead >= 0)) | map(. + {lb:lb}) | {fam_v:(group_by([.fam,.v])|map([.[0].fam,.[0].v,length])), anchor_by_lead:(map(select(.fam == "PROT_YES"))|group_by(.lb)|map({lb:.[0].lb, rows:length, ge96:(map(select(.a >= 0.96))|length), ge96_tight:(map(select(.a >= 0.96 and 0.0401 >= .w))|length), anchors:(map(select(.v == "ANCHOR"))|length)})), anchors_per_build:(map(select(.v == "ANCHOR"))|group_by(.bp)|map([.[0].bp, length, (map(.pl)|unique|length)])), builds_with_rows:(map(.bp)|unique|length)}' S/panel_v.jsonl
```

P7b: anchor rate by build window relative to game day:

```
jq -s -c 'def r3: .*1000|round/1000; map(select(.fam == "PROT_YES" and .ph == "pregame" and .lead != null and .lead >= 0)) | map(. + {hb:(((.b - 28800) % 86400 / 3600)|floor), gd:(.gk[0:7] == ("26DEC" + ((.b - 28800)|todate|.[8:10])))}) | map(. + {win:(if (.gd|not) then "a_prior_day" elif 9 > .hb then "b_gameday_lt09" elif 12 > .hb then "c_09_12" elif 15 > .hb then "d_12_15" else "e_15+" end)}) | group_by(.win) | map({win:.[0].win, rows:length, builds:(map(.bp)|unique|length), ge96:((map(select(.a >= 0.96))|length)/length|r3), anchor_rate:((map(select(.v == "ANCHOR"))|length)/length|r3), anchors_per_build:(((map(select(.v == "ANCHOR"))|length)/(map(.bp)|unique|length))*10|round/10), w_mean_ge96:(map(select(.a >= 0.96)|.w)|if length > 0 then (add/length|r3) else null end)})' S/panel_v.jsonl
```

P7c: anchors by sport, game-day 08–15 window; and all builds:

```
jq -s -c 'map(select(.fam == "PROT_YES" and .ph == "pregame" and .lead != null and .lead >= 0 and .bp >= "2026-12-27T08" and "2026-12-27T15" > .bp)) | group_by(.sp) | map({sp:.[0].sp, rows:length, anchors:(map(select(.v == "ANCHOR"))|length), players:(map(select(.v == "ANCHOR")|.pl)|unique|length), ge96_wide:(map(select(.a >= 0.96 and .w > 0.0401))|length), lt96:(map(select(0.96 > .a))|length)})' S/panel_v.jsonl
jq -s -c 'map(select(.fam == "PROT_YES")) | group_by(.sp) | map([.[0].sp, length, (map(select(.v == "ANCHOR"))|length)])' S/panel_v.jsonl
```

P8: drift and verdict flips between consecutive builds:

```
jq -s -c 'def lb: if .lead < 60 then "b_0_60" elif .lead < 180 then "c_60_180" elif .lead < 360 then "d_180_360" else "e_360+" end; def r3: .*1000|round/1000; map(select(.ph == "pregame" and .lead != null and .lead >= 0 and .mid != null)) | group_by(.tk + ":" + .sd) | map(sort_by(.b) | . as $L | [range(1; length) as $i | {fam:$L[$i].fam, lb:($L[$i]|lb), gap:(($L[$i].b - $L[$i-1].b)/60), dm:($L[$i].mid - $L[$i-1].mid), flip:($L[$i].v != $L[$i-1].v), v0:$L[$i-1].v, v1:$L[$i].v, shch:(($L[$i].shp // -1) != ($L[$i-1].shp // -1)), hassh:($L[$i].shp != null)}] | .[]) | map(select(.gap <= 30)) | group_by([.fam,.lb]) | map(. as $R | (length) as $n | {fam:.[0].fam, lb:.[0].lb, pairs:$n, gap_med:(map(.gap)|sort|.[($n/2|floor)]|round), mad:(map(.dm|fabs)|add/$n|r3), p2c:((map(select((.dm|fabs) >= 0.02))|length)/$n|r3), p5c:((map(select((.dm|fabs) >= 0.05))|length)/$n|r3), flip:((map(select(.flip))|length)/$n|r3), sh_rows:(map(select(.hassh))|length), sh_changed:((map(select(.hassh and .shch))|length))})' S/panel_v.jsonl
```

P8b: book consensus move vs Kalshi mid lead-lag (about 185 usable pairs, almost all flat):

```
jq -s -c 'def r4: .*10000|round/10000; map(select(.ph == "pregame" and .lead != null and .lead >= 0 and .mid != null and .ct != null and (.fam == "TAIL_TOTAL_NO" or .fam == "TOTAL_YES_FLOOR"))) | group_by(.tk + ":" + .sd) | map(sort_by(.b) | . as $L | [range(1; length) as $i | {sp:$L[$i].sp, fam:$L[$i].fam, gap:(($L[$i].b - $L[$i-1].b)/60), dm:($L[$i].mid - $L[$i-1].mid), adv:((if $L[$i].sd == "no" then 1 else -1 end) * ($L[$i].ct - $L[$i-1].ct)), nxt:(if $i + 1 < ($L|length) then ($L[$i+1].mid - $L[$i].mid) else null end)}] | .[]) | map(select(30 >= .gap)) | map(. + {mb:(if .adv >= 0.5 then "adverse" elif -0.5 >= .adv then "toward" else "flat" end)}) | group_by([.sp,.mb]) | map({sp:.[0].sp, mb:.[0].mb, n:length, mean_adv:(map(.adv)|add/length|r4), dmid_same:(map(.dm)|add/length|r4), dmid_next:((map(select(.nxt != null)|.nxt)) as $x | if ($x|length) > 0 then ($x|add/($x|length)|r4) else null end), moved_same:((map(select((.dm|fabs) >= 0.01))|length))})' S/panel_v.jsonl
```

P9: hold → release:

```
jq -s -c 'def r3: .*1000|round/1000; map(select(.ph == "pregame" and .lead != null and .lead >= 0 and (.fam == "PROT_YES" or .fam == "TAIL_TOTAL_NO"))) | group_by(.tk + ":" + .sd) | map(sort_by(.b) | . as $L | ([range(0; length) | select($L[.].v == "HOLD")] | first) as $h | select($h != null) | ([range($h; $L|length) | select($L[.].v == "ANCHOR" or $L[.].v == "BOOSTER")] | first) as $r | {fam:$L[0].fam, held_mid:$L[$h].mid, held_w:$L[$h].w, held_a:$L[$h].a, lead_h:$L[$h].lead, released:($r != null), wait:(if $r != null then (($L[$r].b - $L[$h].b)/60|round) else null end), rel_mid:(if $r != null then $L[$r].mid else null end), last_mid:($L|last|.mid), last_v:($L|last|.v)}) | group_by(.fam) | map(. as $R | {fam:.[0].fam, held:length, released:(map(select(.released))|length), wait_med:(map(select(.released)|.wait)|sort|if length > 0 then .[(length/2|floor)] else null end), wait_q75:(map(select(.released)|.wait)|sort|if length > 0 then .[(3*length/4|floor)] else null end), d_mid_rel:(map(select(.released)|(.rel_mid - .held_mid))|if length > 0 then (add/length|r3) else null end), held_mid_mean:(map(.held_mid)|add/length|r3), held_w_mean:(map(.held_w)|add/length|r3), never_released_last_v:(map(select(.released|not)|.last_v)|group_by(.)|map([.[0],length]))})' S/panel_v.jsonl
```

P10a: persistence and drop-outs:

```
jq -s -c 'def r3: .*1000|round/1000; (map(.b)|unique) as $B | map(select(.ph == "pregame" and .lead != null and .lead >= 0)) | group_by(.tk + ":" + .sd) | map(sort_by(.b) | . as $L | ($L[0].b) as $b0 | ($L|last|.b) as $b1 | ($L|last|.st) as $st | ([$B[] | select(. >= $b0 and $b1 >= .)]|length) as $span | {fam:$L[0].fam, sp:$L[0].sp, present:length, span:$span, dropped_before_tip:(($B|map(select(. > $b1 and ($st // 0) > .))|length) > 0), ever_boost:(map(select(.v == "BOOSTER"))|length > 0), ever_anchor:(map(select(.v == "ANCHOR"))|length > 0), first_v:$L[0].v, last_v:($L|last|.v), first_elig_lead:(map(select(.v == "BOOSTER" or .v == "ANCHOR"))|if length > 0 then .[0].lead else null end), last_lead:($L|last|.lead)}) | group_by(.fam) | map(. as $R | {fam:.[0].fam, legs:length, gaps:((map(select(.span > .present))|length)), dropped_before_tip:(map(select(.dropped_before_tip))|length), ever_elig:(map(select(.ever_boost or .ever_anchor))|length), elig_and_last_elig:(map(select((.ever_boost or .ever_anchor) and (.last_v == "BOOSTER" or .last_v == "ANCHOR")))|length), elig_then_dropped:(map(select((.ever_boost or .ever_anchor) and .dropped_before_tip))|length), first_elig_lead_med:(map(select(.first_elig_lead != null)|.first_elig_lead)|sort|if length > 0 then .[(length/2|floor)] else null end), last_lead_med:(map(.last_lead)|sort|.[(length/2|floor)])})' S/panel_v.jsonl
```

P10b: last state of boosters that left before tip:

```
jq -s -c 'def r3: .*1000|round/1000; (map(.b)|unique) as $B | map(select(.fam == "TAIL_TOTAL_NO" and .ph == "pregame" and .lead != null and .lead >= 0)) | group_by(.tk + ":" + .sd) | map(sort_by(.b) | . as $L | ($L|last) as $z | select(($B|map(select(. > $z.b and ($z.st // 0) > .))|length) > 0) | {tk:$z.tk[0:30], sp:$z.sp, last_a:$z.a, last_w:$z.w, last_lead:$z.lead, first_a:$L[0].a, n:length}) | {n:length, by_sp:(group_by(.sp)|map([.[0].sp,length])), last_a_hist:(group_by(if .last_a == null then "null" elif .last_a > 0.985 then "gt985" elif .last_a >= 0.95 then "95_985" elif .last_a >= 0.85 then "85_95" else "lt85" end)|map([(.[0].last_a), length])), last_lead_q:(map(.last_lead)|sort|[.[0], .[(length/4|floor)], .[(length/2|floor)], .[(3*length/4|floor)], .[-1:][0]]), sample:(.[0:8])}' S/panel_v.jsonl
```

Note: `last_a_hist` groups by band but prints the first leg's ask as its label. The three labels printed (0.94, 0.98, 0.99) are the bands 85–95, 95–98.5 and over 98.5.

P10c: replaced by a sibling rung?

```
jq -s -c '(map(.b)|unique) as $B | map(select(.ph == "pregame" and .lead != null and .lead >= 0)) | (map(select(.fam == "TAIL_TOTAL_NO")) | group_by(.gk) | map({key:.[0].gk, value:(group_by(.b)|map({b:.[0].b, tks:(map(.tk + ":" + .sd)|unique)}))}) | from_entries) as $G | map(select(.fam == "TAIL_TOTAL_NO")) | group_by(.tk + ":" + .sd) | map(sort_by(.b) | . as $L | ($L|last) as $z | ($B|map(select(. > $z.b and ($z.st // 0) > .))|first) as $nb | select($nb != null) | ($G[$z.gk] | map(select(.b == $nb))) as $nx | {tk:$z.tk, nb_has_game:(($nx|length) > 0), sibling:(($nx|length) > 0 and ($nx[0].tks|index($z.tk + ":" + $z.sd)) == null), reappears:(($G[$z.gk]|map(select(.b > $nb and (.tks|index($z.tk + ":" + $z.sd)) != null))|length) > 0)}) | {dropped:length, next_build_has_same_game_total:(map(select(.nb_has_game))|length), replaced_by_sibling:(map(select(.sibling))|length), reappears_later:(map(select(.reappears))|length)}' S/panel_v.jsonl
```

P10d: dedupe flips per game:

```
jq -s -c 'def r3: .*1000|round/1000; map(select(.fam == "TAIL_TOTAL_NO" and .ph == "pregame" and .lead != null and .lead >= 0)) | group_by(.gk) | map(. as $G | (group_by(.b)|map(sort_by(.tk)|{b:.[0].b, k:(map(.tk+":"+.sd)|join(",")), m:(map(.mid)|add/length), sp:.[0].sp})) as $S | {gk:.[0].gk, sp:.[0].sp, builds:($S|length), distinct:(map(.tk+":"+.sd)|unique|length), switches:([range(1; $S|length) as $i | select($S[$i].k != $S[$i-1].k) | (($S[$i].m - $S[$i-1].m)|fabs)])}) | {games:length, games_multi:(map(select(.distinct > 1))|length), switches:(map(.switches|length)|add), mean_abs_dmid_at_switch:([.[].switches[]]|if length > 0 then (add/length|r3) else null end), p_dmid_ge2c:([.[].switches[]]|if length > 0 then ((map(select(. >= 0.02))|length)/length|r3) else null end), by_sp:(group_by(.sp)|map([.[0].sp, length, (map(select(.distinct > 1))|length), (map(.switches|length)|add)]))}' S/panel_v.jsonl
```

P10e: per-build odds fetch status, tail vet drops, sharp age range, consensus coverage:

```
cat P/pool_2026122*.json | jq -c '{g:.generated_pt[5:16], f:.sharp_info.fetched, e:(.sharp_info.errors|length), tvd:.tail_vet_dropped, n:(.legs|length), sa:([.legs[]|.sharp_age_min|select(. != null)]|if length > 0 then [min, max] else null end), ct_n:([.legs[]|select(.consensus_total != null)]|length)}' | jq -s -c '{builds:length, fetched_pos:(map(select((.f // 0) > 0))|length), rows:map([.g,.f,.tvd,.sa,.ct_n])}'
cat P/pool_20261227T*.json | jq -c '{g:.generated_pt[11:16], f:.sharp_info.fetched, tt:([.legs[]|select(.leg_type == "team_total_no" or .leg_type == "tail_total_no" or .leg_type == "game_total_no")]|length), tty:([.legs[]|select(.leg_type == "team_total_yes")]|length), prot:([.legs[]|select(.leg_type == "prot_yes_floor")]|length), spr:([.legs[]|select(.leg_type == "spread_no")]|length), tvd:.tail_vet_dropped}' | jq -s -c 'group_by(.f > 0) | map({fetched:(.[0].f > 0), builds:length, tt_mean:(map(.tt)|add/length), tty_mean:(map(.tty)|add/length), spr_mean:(map(.spr)|add/length), prot_mean:(map(.prot)|add/length), tvd_mean:(map(.tvd)|add/length)})'
jq -c '{dropped:.dropped, dd:(.dropped_detail|if type == "array" then (.[0:6]) else (.|tostring|.[0:900]) end), tv:([.legs[]|select(.tail_vet_reasons != null)|.tail_vet_reasons]|.[0:4]), tvetted:([.legs[]|.tail_vetted]|group_by(.)|map([.[0],length])), ctx:.tail_ctx_source}' P/pool_20261227T1208.json
```

Code check: `grep -n -c "last_update"` over `research/live_snipe/prewarm_pool.py`, `tail_total_boosters.py` and `fast_parlay_placer.py` returned 0 for each file.

P11: own-status label transitions on `*PROT` legs:

```
jq -s -c 'def r3: .*1000|round/1000; map(select(.ph == "pregame" and .lead != null and .lead >= 0 and .fam == "PROT_YES")) | group_by(.tk + ":" + .sd) | map(sort_by(.b) | . as $L | [range(1; length) as $i | select(($L[$i].inj // "none") != ($L[$i-1].inj // "none")) | {from:($L[$i-1].inj // "none"), to:($L[$i].inj // "none"), dm:(if $L[$i].mid != null and $L[$i-1].mid != null then ($L[$i].mid - $L[$i-1].mid) else null end), dm_next:(if $i + 1 < ($L|length) and $L[$i+1].mid != null and $L[$i].mid != null then ($L[$i+1].mid - $L[$i].mid) else null end), lead:$L[$i].lead, v0:$L[$i-1].v, v1:$L[$i].v}] | .[]) | {n:length, trans:(group_by([.from,.to])|map({t:[.[0].from,.[0].to], n:length, dm:(map(select(.dm != null)|.dm)|if length > 0 then (add/length|r3) else null end), dm_next:(map(select(.dm_next != null)|.dm_next)|if length > 0 then (add/length|r3) else null end), v_change:(map(select(.v0 != .v1))|length)}))}' S/panel_v.jsonl
```

P12: Kalshi H → Last re-price by DK move (NCAAB lab):

```
jq -s -c 'def r3: .*1000|round/1000; map(select(.hm >= 0.85 and .hw < 0.0501 and .lw < 0.0501 and .hh >= 1)) | map(. + {bk:(if .al <= -2 then "a_adv2+" elif .al < 0 then "b_adv1" elif .al == 0 then "c_flat" else "d_toward" end), hl:(.lm - .hm)}) | group_by(.bk) | map(. as $R | (length) as $n | {bk:.[0].bk, n:$n, share:0, hl_mean:(map(.hl)|add/$n|r3), p_hl_dn2:((map(select(-0.02 >= .hl))|length)/$n|r3), p_hl_up2:((map(select(.hl >= 0.02))|length)/$n|r3), y_minus_h:(map(.y - .hm)|add/$n|r3), y_minus_l:(map(.y - .lm)|add/$n|r3)})' reports/CLA-643_scripts/nc643.jsonl
```

F5 lab estimate (hand-weighted from P12): adverse ≥ 2¢ = (941·0.045 + 530·0.011 + 524·0.011 + 1384·0.005) / 3379 = 1.8%; either direction = 3.2%.

P13: F6 robustness (date halves, mid bands; then exact move values):

```
jq -s -c 'map(select(.sd == "no" and .hm >= 0.85 and .hw < 0.0501 and .lw < 0.0501 and .hh >= 1)) | map(. + {cell:(.al > -2 and -1 >= .al), half:(if .d < "2026-12-14" then "h1" else "h2" end), hb:(if .hm < 0.9 then "85_90" elif .hm < 0.95 then "90_95" else "95+" end)}) | . as $A | [group_by([.half,.cell])[], group_by([.hb,.cell])[]] | map(. as $R | {key:(if (.[0].half != null and ((map(.half)|unique|length) == 1) and ((map(.hb)|unique|length) > 1)) then .[0].half else .[0].hb end), cell:.[0].cell, n:length, g:(map(.g)|unique|length), hit:((map(.y)|add/length)*1000|round/1000), hm:((map(.hm)|add/length)*1000|round/1000), z:((($R|map(.y - .hm)|add) / ([$R|group_by(.g)[]|(map(.y - .hm)|add|pow(.;2))]|add|sqrt))*100|round/100)})' reports/CLA-643_scripts/nc643.jsonl
jq -s -c 'map(select(.sd == "no" and .hm >= 0.85 and .hw < 0.0501 and .lw < 0.0501 and .hh >= 1)) | group_by(.al) | map(select(length >= 40) | . as $R | {al:.[0].al, n:length, g:(map(.g)|unique|length), hit:((map(.y)|add/length)*1000|round/1000), hm:((map(.hm)|add/length)*1000|round/1000), dcl:((map(.dcl)|add/length)*10|round/10), z:((($R|map(.y - .hm)|add) / ([$R|group_by(.g)[]|(map(.y - .hm)|add|pow(.;2))]|add|sqrt))*100|round/100)})' reports/CLA-643_scripts/nc643.jsonl
```

The key labelling in the first program is loose: half-split rows print `h1`/`h2`; mid-band rows print the band. Rows were matched to the report table by n.

F6 core transfer (CLA-670 placed NBA team legs, pregame, unique; the sign convention of `lm` follows CLA-670):

```
jq -s -c 'map(select(.y == .real and .lead > 0)) | group_by(.k) | map(min_by(.te)) | map(. + {al:((if .sd == "yes" then 1 else -1 end) * (if .fam == "TOT" then 1 else -1 end) * .lm)}) | group_by([.fam,.sd, (if .al <= -2 then "a_adv2+" elif .al < 0 then "b_adv1" elif .al == 0 then "c_flat" else "d_toward" end)]) | map({c:[.[0].fam,.[0].sd,(.[0].al|tostring)], n:length, g:(map(.gc)|unique|length), hit:(map(.y)|add/length*1000|round/1000), ask:(map(.a)|add/length*1000|round/1000)})' reports/CLA-670_scripts/j670_nba.jsonl
```

P14: news-variance join and summary:

```
cat reports/CLA-078_scripts/nba_2027_ou.jsonl reports/CLA-058_scripts/pg2.jsonl | jq -c -n 'reduce inputs as $r ({O:{},T:{}}; if ($r|has("ou")) then .O[$r.id] = $r else .T[$r.g + ":" + $r.t] = {g:$r.g, t:$r.t, vout:($r.vout // 0), vnew:($r.vnew // 0), nnew:($r.nnew // 0), sd:$r.sd} end) | .O as $O | (.T | to_entries | map(.value) | group_by(.g)) | map(select(length == 2) | . as $p | ($O[$p[0].g] // null) as $o | select($o != null and $o.ou != null and $o.sc != null and $o.d < "2026-12-27") | {g:$p[0].g, d:$o.d, ou:$o.ou, tot:($o.sc[0] + $o.sc[1]), r:(($o.sc[0] + $o.sc[1]) - $o.ou), vnew_max:([$p[].vnew]|max), vnew_sum:([$p[].vnew]|add), vout_sum:([$p[].vout]|add)}) | .[]' > S/nba_news_var.jsonl
jq -s -c 'def r3: .*1000|round/1000; def cls: if .vnew_max >= 30 then "c_big30" elif .vnew_sum >= 10 then "b_some" else "a_none" end; (map(.r)|add/length) as $mu | map(. + {c:cls, ar:((.r)|fabs)}) | group_by(.c) | map(. as $R | (length) as $n | (map(.r)|add/$n) as $m | {c:.[0].c, n:$n, days:(map(.d)|unique|length), mean_r:($m|r3), sd:((map(pow(.r - $m;2))|add/($n-1))|sqrt|r3), mad:(map(.ar)|add/$n|r3), mad_se:(((map(pow(.ar - (($R|map(.ar)|add)/$n);2))|add/($n-1))|sqrt)/($n|sqrt)|r3), p_over15:((map(select(.r >= 15))|length)/$n|r3), p_under15:((map(select(.r <= -15))|length)/$n|r3), p_abs20:((map(select(.ar >= 20))|length)/$n|r3), ou:(map(.ou)|add/$n|r3)})' S/nba_news_var.jsonl
```

z-scores and Holm bound:

```
jq -c '{z_news_mad:(((14.09 - 12.87) / (((1.292 * 1.292) + (0.962 * 0.962))|sqrt))*100|round/100), z_over15:((0.239 - 0.181) / ((0.21 * 0.79 * ((1/92) + (1/83)))|sqrt)*100|round/100), z_under15:((0.12 - 0.181) / ((0.15 * 0.85 * ((1/92) + (1/83)))|sqrt)*100|round/100), f6_p2:(1 - 0.99996), holm15_bound:(0.0000751 * 15)}' <<< '{}'
```

## Check values

- `pool_panel.jsonl` 24,577 rows, 88 builds, 1,641 legs. Stage V totals: ANCHOR 968, BOOSTER 1,164, SHADOW 3,197, FILLER 1,668, BLOCK (`*PROT`) 13,293, HOLD (`*PROT`) 643, HOLD (tail NO) 570, HOLD (YES floor) 460, HOLD (alt spread) 150.
- 04:31 Dec 28 build: 0 ANCHOR, which agrees with CLA-643's 0 placeable anchors.
- Dedupe: 50 games, 30 with a switch, 77 switches, mean |Δmid| 0.021, 43% ≥ 2¢.
- F6 exact cell: n 287, 96 games, hit 0.969, H 0.912, z 3.96 (identical to CLA-643 P1).
- News variance: 266 games (83 / 91 / 92).

## Python port notes (unexecuted)

- `verdict_v1` mirrors Stage V. Known divergence: Python `round()` uses banker's rounding for `lead` at exact half-minutes, whereas jq rounds half away from zero. This only matters at lead = 0 ± 0.5 min.
- `gate_leg_v2` keeps the pool-label `B_OWN_STATUS` block (conservative) and adds the ESPN-event status. G2 fails closed whenever `book_last_update` is None, and `F_CACHE_FRESH_PROXY` is a flag only.
- `choose_booster_per_game` with `hysteresis=0` and incumbents set to the previous build's kept leg should reproduce P10d's switch count when the pool's kept legs are fed in build order.
