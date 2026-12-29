# CLA-394 scripts: follow-through on CLA-358 (by-sport leg rules)

Every program below ran inline as a one-line jq program on Dec 27, 2026, between 9:05 and 9:30 PM PT. Python was refused in this runner (`python3 --version` / `python3 file.py` needed approval), so `cla394_rules.py` is **unexecuted**; its parity targets are the golden values here. No database was opened. No Dec 27+ outcome was read: Dec 27 data are pre-game quotes, fill receipts and pool snapshots only.

Paths: `R=/workspace/master-betting/research/claude_architect/reports`.

Inputs (all saved extracts or read-only JSON files):

- `$R/CLA-295_scripts/wf_plc.jsonl`: 7,272 unique placed legs, Nov 8 to Dec 26 (`a` ask, `y` outcome, `sp`, `cls`, `sd`, `gk`, `d`, `t`).
- `$R/CLA-295_scripts/tickets_dec27.jsonl`: 23 Dec 27 tickets, pre-bet legs (`a`, `b`) and fill fields (`filled_mult`, `all_in`, `posted_mult`). No outcomes.
- `$R/CLA-088_scripts/legs_u.jsonl`: 962 graded Dabble legs (`slip`, `hit`, anchor `pinn // book // q // pf`).
- `/workspace/master-betting/data/real_kalshi_combos.jsonl`: fill receipts (`cost`, `contracts`, `fees`, `max_payout`). Read with jq only.
- `/workspace/master-betting/data/prewarm_pool/latest_pool.json`: prewarm pool generated 2026-12-27 20:56 PT (Dec 27/28 tokens, GET-only).

## P1. NBA YES floors: PROT against standard series, by band and date (Dec 16 to 26)

```
grep '"kind":"leg"' $R/CLA-295_scripts/wf_plc.jsonl | jq -s -c 'def s: length as $n | if $n == 0 then {n:0} else (map(.y)|add/$n) as $h | (map(.a)|add/$n) as $a | (group_by(.gk) | map((map(.y - .a)|add)) | map(. * .) | add) as $ss | {n:$n, G:(map(.gk)|unique|length), hit:($h*1000|round/1000), ask:($a*1000|round/1000), gap:(($h-$a)*1000|round/10), se:((($ss|sqrt)/$n)*1000|round/10), brier:(map((.y-.a)*(.y-.a))|add/$n*10000|round/10000)} end; map(select(.a != null and .sp == "nba" and .sd == "yes" and (.cls == "prot_floor_yes" or .cls == "std_prop_yes") and .d >= "2026-12-16")) | (group_by(.cls + "|" + (if .a < 0.85 then "lt85" elif .a < 0.96 then "85_96" else "96p" end)) | map({k:(.[0].cls + "|" + (if .[0].a < 0.85 then "lt85" elif .[0].a < 0.96 then "85_96" else "96p" end))} + s)), (map(select(.a >= 0.85 and .a < 0.96)) | group_by(.d + "|" + .cls) | map({k:(.[0].d + "|" + .[0].cls)} + s)) | .[]'
```

Golden: `prot_floor_yes|85_96` n 450, hit 0.853, ask 0.902, gap −4.9, SE 1.9. `std_prop_yes|85_96` n 278, 0.878 / 0.898, gap −2.1, SE 2.3.

## P2. Every class on Dec 21 to 26 by band (date-effect check)

```
grep '"kind":"leg"' $R/CLA-295_scripts/wf_plc.jsonl | jq -s -c 'def s: length as $n | if $n == 0 then {n:0} else (map(.y)|add/$n) as $h | (map(.a)|add/$n) as $a | (group_by(.gk) | map((map(.y - .a)|add)) | map(. * .) | add) as $ss | {n:$n, G:(map(.gk)|unique|length), hit:($h*1000|round/1000), ask:($a*1000|round/1000), gap:(($h-$a)*1000|round/10), se:((($ss|sqrt)/$n)*1000|round/10), exp_miss:(map(1-.a)|add*10|round/10), miss:(map(1-.y)|add)} end; map(select(.a != null and .d >= "2026-12-21" and .d <= "2026-12-26" and .sp != "ncaab")) | (group_by(.sp + "|" + .cls + "|" + .sd + "|" + (if .a < 0.85 then "lt85" elif .a < 0.96 then "85_96" elif .a <= 0.985 then "96_985" else "985p" end)) | map({k:(.[0].sp + "|" + .[0].cls + "|" + .[0].sd + "|" + (if .[0].a < 0.85 then "lt85" elif .[0].a < 0.96 then "85_96" elif .[0].a <= 0.985 then "96_985" else "985p" end))} + s) | map(select(.n >= 15))), [map(select(.a >= 0.96 and .a <= 0.985)) | {k:"ALL|96_985"} + s] | .[]'
```

Golden: `nba|std_prop_yes|yes|85_96` n 92, gap −5.4, SE 3.8. `nba|prop_no_ceiling|no|85_96` n 450, gap +0.4, SE 1.5.

## P3. By stat, and the matched-game difference (Dec 16 to 26, 85 to 96c)

```
grep '"kind":"leg"' $R/CLA-295_scripts/wf_plc.jsonl | jq -s -c 'def s: length as $n | if $n == 0 then {n:0} else (map(.y)|add/$n) as $h | (map(.a)|add/$n) as $a | (group_by(.gk) | map((map(.y - .a)|add)) | map(. * .) | add) as $ss | {n:$n, G:(map(.gk)|unique|length), hit:($h*1000|round/1000), ask:($a*1000|round/1000), gap:(($h-$a)*1000|round/10), se:((($ss|sqrt)/$n)*1000|round/10)} end; map(select(.a != null and .d >= "2026-12-16" and .sp == "nba" and .sd == "yes" and (.cls == "prot_floor_yes" or .cls == "std_prop_yes") and .a >= 0.85 and .a < 0.96) | . + {st:(.t|split("-")[0]|sub("^KXNBA";"")|sub("PROT";""))}) | (group_by(.st) | map({k:("stat|" + .[0].st), prot:(map(select(.cls == "prot_floor_yes"))|s), std:(map(select(.cls == "std_prop_yes"))|s)})), [ (group_by(.gk) | map(select((map(.cls)|unique|length) == 2)) | map((map(select(.cls == "prot_floor_yes") | .y - .a)|add/length) - (map(select(.cls == "std_prop_yes") | .y - .a)|add/length))) as $D | {k:"matched_game_prot_minus_std", games:($D|length), mean_pp:($D|add/length*1000|round/10), se_pp:(($D|add/length) as $m | ($D|map((. - $m)*(. - $m))|add/(length-1)/length)|sqrt*1000|round/10)} ] | .[]'
```

Golden: matched games 22, PROT − std +0.4 pp, SE 5.2. `stat|PTS` PROT n 105 gap −8.5 (4.2), std n 55 gap +1.5 (3.7).

## P4. YES player props by period (A = Nov 8 to Dec 15, B = Dec 16 to 26), sport and band

```
grep '"kind":"leg"' $R/CLA-295_scripts/wf_plc.jsonl | jq -s -c 'def s: length as $n | if $n == 0 then {n:0} else (map(.y)|add/$n) as $h | (map(.a)|add/$n) as $a | (group_by(.gk) | map((map(.y - .a)|add)) | map(. * .) | add) as $ss | {n:$n, G:(map(.gk)|unique|length), D:(map(.d)|unique|length), hit:($h*1000|round/1000), ask:($a*1000|round/1000), gap:(($h-$a)*1000|round/10), se:((($ss|sqrt)/$n)*1000|round/10), exp_miss:(map(1-.a)|add*10|round/10), miss:(map(1-.y)|add), brier:(map((.y-.a)*(.y-.a))|add/$n*10000|round/10000)} end; map(select(.a != null and .sd == "yes" and (.cls == "prot_floor_yes" or .cls == "std_prop_yes") and .sp != "ncaab")) | group_by((if .d <= "2026-12-15" then "A_le1215" else "B_ge1216" end) + "|" + .sp + "|" + (if .a < 0.85 then "lt85" elif .a < 0.90 then "85_90" elif .a < 0.94 then "90_94" elif .a < 0.96 then "94_96" else "96p" end)) | map({k:(.[0] | (if .d <= "2026-12-15" then "A_le1215" else "B_ge1216" end) + "|" + .sp + "|" + (if .a < 0.85 then "lt85" elif .a < 0.90 then "85_90" elif .a < 0.94 then "90_94" elif .a < 0.96 then "94_96" else "96p" end))} + s) | map(select(.n >= 10)) | .[]'
```

Golden: `A_le1215|nba|96p` n 48, hit 0.938, ask 0.969, gap −3.2, SE 3.4, 3 misses against 1.5 expected. `B_ge1216|nba|96p` n 86, 1.000 / 0.973, 0 misses against 2.3 expected.

## P5. Walk-forward YES-floor regime gate (K = 3 prior slates, n ≥ 60, gap ≤ −2.5 pp)

```
grep '"kind":"leg"' $R/CLA-295_scripts/wf_plc.jsonl | jq -s -c 'map(select(.a != null and .sp == "nba" and .sd == "yes" and (.cls == "prot_floor_yes" or .cls == "std_prop_yes") and .a >= 0.85 and .a <= 0.985)) as $L | ($L|map(.d)|unique) as $D | ($L | map(select(.a < 0.96)) | group_by(.d) | map({key:.[0].d, value:{n:length, r:(map(.y - .a)|add)}}) | from_entries) as $S | [range(0; $D|length) as $i | $D[$i] as $d | ([range([0,$i-3]|max; $i)] | map($D[.]) | map($S[.] // {n:0,r:0})) as $W | ($W|map(.n)|add // 0) as $wn | ($W|map(.r)|add // 0) as $wr | {d:$d, wn:$wn, wgap:(if $wn > 0 then ($wr/$wn*1000|round/10) else null end), on:($wn >= 60 and ($wr/$wn) <= -0.025)}] as $G | ($G|map({key:.d, value:.on})|from_entries) as $ON | $G[], ($L | map(. + {on:$ON[.d], hi:(.a >= 0.96)}) | group_by((if .on then "ON" else "OFF" end) + "|" + (if .hi then "96p" else "85_96" end)) | map({k:(.[0] | (if .on then "ON" else "OFF" end) + "|" + (if .hi then "96p" else "85_96" end)), n:length, D:(map(.d)|unique|length), hit:(map(.y)|add/length*1000|round/1000), ask:(map(.a)|add/length*1000|round/1000), gap:((map(.y - .a)|add/length)*1000|round/10), se:(((group_by(.gk)|map(map(.y - .a)|add)|map(.*.)|add)|sqrt)/length*1000|round/10), lneff:(((map(.y)|add)/(map(.a)|add))|log*1000|round/1000)}) | .[])'
```

Golden: ON dates Dec 18, 22, 23, 25, 26. `ON|85_96` n 485, 0.868 / 0.901, gap −3.3, SE 1.8, lneff −0.037. `OFF|85_96` n 765, 0.893 / 0.902, gap −0.9, SE 1.2, lneff −0.010. `ON|96p` n 59, 1.000 / 0.970. `OFF|96p` n 52, 0.962 / 0.966.

## P6. Regime-gate sensitivity grid (K ∈ {2, 3, 5} × threshold ∈ {−2.0, −2.5, −3.0} pp; 9 versions)

Same as P5 with `(2,3,5) as $K | (-0.02, -0.025, -0.03) as $thr` generators and the gate evaluated on 85 to 96c legs only. Seven of the nine versions select the same five ON dates (golden as P5). `K=3, −3.0`: ON Dec 18, 25, 26; ON gap −2.1 (2.4), OFF −1.8 (1.1). `K=5, −3.0`: ON Dec 22, 25, 26; ON −4.2 (2.9), OFF −1.4 (1.1).

## P7. Fill decomposition: combo price ticks and fee (Dec 27 receipts) → `dec27_tick_trim.jsonl`

Tick check:

```
jq -c '(1 / .filled_mult) as $q | ($q / 1.07) as $p | {ticket, filled:(.filled_mult*100|round/100), all_in_px:($q*1000000|round/1000000), px_ex_fee:($p*1000000|round/1000000), ticks:($p*10000*100|round/100), m_if_no_fee:(1/$p|round)}' $R/CLA-295_scripts/tickets_dec27.jsonl
```

Trim counterfactual (drop lowest-mid legs while posted product stays ≥ filled × 1.07 / 0.80):

```
jq -c '(.legs|map(select(.b != null and .a != null) | . + {m:((.a + .b)/2)})|sort_by(.m)) as $L | (1 / .filled_mult) as $q | (.filled_mult * 1.07) as $fx | ($L|map(.a|log)|add|(0 - .)) as $sa | ($L|map(.m|log)|add) as $lm | ($fx / 0.80 | log) as $goal | (reduce range(0; $L|length) as $i ({drop:0, s:$sa, lm:$lm}; if .s - (0 - ($L[$i].a|log)) >= $goal then .drop += 1 | .s -= (0 - ($L[$i].a|log)) | .lm -= ($L[$i].m|log) else . end)) as $T | {ticket, tm:.target_multiple, legs:($L|length), posted:($sa|exp|round), filled:(.filled_mult|round), fair_ticks:(10000 / ($sa|exp)*100|round/100), fill_ticks:((10000 / $fx)*10|round/10), excess_nats:(($sa - ($fx|log))*100|round/100), pwin_mid:($lm|exp), trim_drop:$T.drop, trim_posted:($T.s|exp|round), pwin_trim:($T.lm|exp), pwin_gain_x:((($T.lm - $lm)|exp)*10|round/10), stake:.all_in}' $R/CLA-295_scripts/tickets_dec27.jsonl > $R/CLA-394_scripts/dec27_tick_trim.jsonl
```

Totals:

```
jq -s -c 'map(. + {v0:(.pwin_mid * .filled * .stake), v1:(.pwin_trim * .filled * .stake)}) | {stake:(map(.stake)|add*100|round/100), v_orig:(map(.v0)|add*100|round/100), v_trim:(map(.v1)|add*100|round/100), by_tm:(group_by(.tm)|map({tm:.[0].tm, n:length, stake:(map(.stake)|add*100|round/100), v0:(map(.v0)|add*100|round/100), v1:(map(.v1)|add*100|round/100), legs0:(map(.legs)|add), dropped:(map(.trim_drop)|add), excess_nats_mean:(map(.excess_nats)|add/length*100|round/100)}))}' $R/CLA-394_scripts/dec27_tick_trim.jsonl
```

Golden: stake $68.73, value at mid $14.76 as placed, $20.98 trimmed (only if the maker's price holds). The 1000x tier goes from $0.74 to $3.22 with 100 of 502 legs dropped. `D27_PROT_A_1000X`: fair 0.26 ticks, filled 19 ticks, trim 25 legs, posted 715x, P(win) at mid ×82.5.

Historical grid check over the ledger (Sep to Nov receipts):

```
jq -c 'select(.max_payout != null and .cost != null and .contracts != null and (.contracts|tonumber) > 0 and (.cost|tonumber) > 0) | {d:(.placed_at|tostring|.[0:10]), mode, c:(.contracts|tonumber), cost:(.cost|tonumber), fees:((.fees // 0)|tonumber), mp:(.max_payout|tonumber)}' /workspace/master-betting/data/real_kalshi_combos.jsonl | jq -s -c 'map(. + {px:(.cost/.c), pxn:((.cost - .fees)/.c), m:(.mp/.cost)}) | map(. + {off:((.px*10000) - ((.px*10000)|round) | fabs), offn:((.pxn*10000) - ((.pxn*10000)|round) | fabs)}) | {n:length, on_grid_gross:(map(select(.off < 0.02))|length), on_grid_net:(map(select(.offn < 0.02))|length)}'
```

Golden: 269 receipts, 257 on the $0.0001 grid by gross cost per contract. In these older rows `cost` is the pre-fee price.

## P8. Same-game game-line residual correlation by pair type

```
grep '"kind":"leg"' $R/CLA-295_scripts/wf_plc.jsonl | jq -s -c 'map(select(.a != null and .a >= 0.80 and .a <= 0.99 and .cls == "game_line") | . + {r:(.y - .a), ty:(.t|split("-")[0]|sub("^KX(NBA|NHL|NFL|NCAAMB|NCAAF|NCAAWB)";"")), tm:((.t|split("-")[2] // "")|sub("[0-9.]+$";""))}) | (map(.r*.r)|add/length) as $v | [group_by(.gk)[] | . as $g | [range(0; length) as $i | range($i+1; length) as $j | {p:([$g[$i].ty, $g[$j].ty]|sort|join("+")), st:(if $g[$i].tm == $g[$j].tm then "sameteam" else "diff" end), sp:$g[$i].sp, x:($g[$i].r * $g[$j].r)}][]] | group_by(.sp + "|" + .p) | map({k:(.[0].sp + "|" + .[0].p), pairs:length, rho:(map(.x)|add/length/$v*1000|round/1000)}) | map(select(.pairs >= 25)) | .[]'
```

Golden: `nba|SPREAD+TOTAL` 376 pairs, 0.189. `nba|TOTAL+TOTAL` 157 pairs, 0.488. `nhl|SPREAD+TOTAL` 49 pairs, −0.137. `ncaab|SPREAD+TOTAL` 309 pairs, −0.094.

## P9. Dabble 16-leg slips under CLA-358 §5.6

```
jq -s -c 'map(select(.hit != null) | . + {pa:(.pinn // .book // .q // .pf)}) | map(select(.pa != null)) | group_by(.slip) | map({slip:.[0].slip, d:.[0].date, n:length, hits:(map(.hit)|add), exp:(map(.pa)|add), n80:(map(select(.pa >= 0.80))|length), n75:(map(select(.pa >= 0.75))|length), pall:(map(.pa|log)|add|exp), won:(all(.[]; .hit == 1))}) | {slips:length, by_n:(group_by(.n)|map([.[0].n, length])), s16:(map(select(.n == 16)) | {n:length, won:(map(select(.won))|length), sum_pall:(map(.pall)|add*100|round/100), mean_hits:(map(.hits)|add/length*100|round/100), mean_exp:(map(.exp)|add/length*100|round/100), rule_ok:(map(select(.n75 == 16 and .n80 >= 12)) | {n:length, mean_miss:(map(16 - .hits)|add/(if length > 0 then length else 1 end)*100|round/100), mean_exp_miss:(map(16 - .exp)|add/(if length > 0 then length else 1 end)*100|round/100)}), rule_fail:(map(select((.n75 == 16 and .n80 >= 12)|not)) | {n:length, mean_miss:(map(16 - .hits)|add/length*100|round/100), mean_exp_miss:(map(16 - .exp)|add/length*100|round/100), mean_n80:(map(.n80)|add/length*10|round/10)})})}' $R/CLA-088_scripts/legs_u.jsonl
```

Golden: 31 sixteen-leg slips, 0 won against 0.81 expected, mean hits 10.94 against 10.90 expected. 3 slips meet §5.6 (misses 1.67 against 1.53 expected). The 28 that fail average 0.9 legs at an anchor of 0.80 or higher.

## P10. Strict eligibility on the 8:56 PM prewarm pool (Dec 28 slate)

```
jq -c '{nhl_series:(.series_scanned|map(select(test("NHL")))), by_type:.pool_by_type, by_sport:.pool_by_sport, legs:(.legs|map({t:.ticker, sd:.side, sp:.sport, lt:.leg_type, pr:.protected, a:.side_ask, b:.side_bid, st:.start_utc, ph:.phase}) | map(. + {m:((.a + .b)/2), w:(.a - .b), g:(.t|split("-")[1])}) | map(. + {ok:(.sp != "NCAAB" and .w <= 0.05 and .a <= 0.985 and .m >= 0.85 and (if .pr and .sd == "yes" then .a >= 0.96 else true end))}) | {n:length, ok:(map(select(.ok))|length), ok_by_sport:(map(select(.ok))|group_by(.sp)|map([.[0].sp, length])), mult_all_ok:(map(select(.ok)|(0 - (.a|log)))|add|exp*100|round/100), games_ok:(map(select(.ok))|map(.g)|unique|length)})}' /workspace/master-betting/data/prewarm_pool/latest_pool.json
```

Golden: 43 legs (NBA 11, NCAAF 6, NFL 5, NHL 21), 1 protected floor, 1 NHL tail total NO. 24 eligible on 11 games, uncapped product 4.17x. `KXNHLTOTAL` is in `series_scanned`.
