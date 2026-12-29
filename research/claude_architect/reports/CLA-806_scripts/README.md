# CLA-806 scripts: live fill gate v2 (`cla806.live_fill_gate.v2`), executed jq prototype

Claude Architect worker 5, 2026-12-28, from about 11:46 AM PT. Supports `../cla-806_implementation_prototype_follow_through_on_report_cla_772_li.md`. Pass 3 on the CLA-772 topic: it turns CLA-772's unexecuted spec into two **executed** jq stages (leg tagger and ticket gate), replays them over every December placed ticket, adds the new tests listed below, and ships a Python port with unit tests written against the jq outputs.

## Safety

- Research, spec and prototype only. No bet, RFQ, Dabble slip, production edit, daemon action or git change.
- No SQLite database, `-wal`/`-shm` file, parquet file, protected app or network call. Every input is an earlier worker's JSONL extract.
- **Holdout.** Every graded outcome is from a game on or before Dec 26, 2026. `tk740.jsonl` already drops tickets holding 26DEC27+ legs, and `l765.jsonl` holds placed legs on games Dec 3–26 only. The prewarm pool snapshots (`CLA-704_scripts/poolsnap704.jsonl`) were inspected for leg kinds only (no player ceiling NO legs exist in them) and were **not used** in any count or test.
- `python3` is refused in this runner. The jq stages are the executed reference; `cla806_live_fill_gate.py` and its tests have **not** been run.

`R` = `/workspace/master-betting/research/claude_architect/reports` (shorthand only; type full paths, the runner refuses shell variables in paths).

## Inputs (read only)

| File | Rows | Use |
|---|---:|---|
| `R/CLA-765_scripts/l765.jsonl` | 10,953 | placed legs, Dec 3–26: `p2` placer mid, `a`/`b`, `lead` (min to start, negative = live), tracker `age`, `mnow`/`m60` (60-min steam), `nkall`, `r96`, `cls`, `y` |
| `R/CLA-740_scripts/tk740.jsonl` | 264 | ticket fills (via tkj772) |
| `R/CLA-772_scripts/tkj772.jsonl` | 264 | tickets: `ap` (Π ask), `n`, `r` (fill/posted), `win`, `nmiss`, `Tp`, `m`, `nlive`, `np96`, `medage` |

## Outputs

| File | Rows | What |
|---|---:|---|
| `tk806.jsonl` | 264 | tkj772 + ticket `tag` (from l765) + parsed `tgt` target multiple, `post` = 1/ap, `k` = post/tgt. 143 tickets have a target, 140 of them with `r > 0` |
| `q1_rolling_fill.json` | – | rolling-origin walk-forward (refit before every slate date, 12 folds, 166 test tickets) of fill models f0–f5 |
| `q2_ceiling_replay.json`, `q2b_ceiling_bins.json` | – | realized fill by k = posted/target bin, by target band, f2 residual factor per bin, matched-target ratio |
| `q3_target_fill_wf.json` | – | walk-forward on tagged tickets of f0/f1/f2 plus f6 (+ ln target) and f7 (+ ln target + ln k above 1) |
| `s1_swap806.jsonl` | 266 | each shared-NO (S1) contract, contract-first, with unshared NO swap candidates at ±2c in another game on the same slate (placed legs only, so a lower bound on supply) |
| `q4_s1_swap_bt.json` | – | S1 swap supply and realized swap backtest (game-clustered), train/test |
| `q5_brier_memory_class.json` | – | Brier of price memory (min of first-wave mid) and of the class correction, train gaps applied to Dec 23–26 |
| `stage_a_leg_tagger.jq` | – | **stage A** program (leg actions and labels) |
| `legs806.jsonl` | 10,953 | stage A output on l765 + s1_swap806 |
| `stage_b_ticket_gate.jq` | – | **stage B** program (ticket gate, shadow schema v2) |
| `shadow806_replay.jsonl` | 264 | stage B output: one shadow row per ticket, leg rows nested |
| `q6_replay_summary.json` | – | replay verdicts, reasons, labels |
| `q7_flag_calibration.json` | – | contract-first hit vs `p_leg_c`, game-clustered t and Brier, per flag, train Dec 3–22 / test Dec 23–26 |
| `fixtures806_legs.jsonl` | 21 | 20 synthetic leg rows (slates 2026-12-30/31, no real game) + 1 s1 row |
| `fixtures806_tickets.jsonl` | 5 | 5 synthetic tickets |
| `fixtures806_legs_expected.jsonl` | 20 | stage A output on the fixtures (jq, executed) |
| `fixtures806_shadow_expected.jsonl` | 5 | stage B output on the fixtures (jq, executed) |
| `cla806_live_fill_gate.py` | – | stdlib Python port of stages A and B (**not executed**) |
| `test_cla806_live_fill_gate.py` | – | unittest: parity with the expected files + named cases (**not executed**) |
| `desk_check_cla772_port.md` | – | desk check of CLA-772's unexecuted port (26 defects) |
| `multiple_testing_ledger.jsonl` | – | look families run in this brief |

## Programs (final versions, as run)

### tk806.jsonl
```
cat R/CLA-772_scripts/tkj772.jsonl R/CLA-765_scripts/l765.jsonl | jq -n -c 'def tgt: (split("_")|last) as $t | if ($t|test("^[0-9]+X?[AB]?$")) then ($t|capture("^(?<n>[0-9]+)").n|tonumber) elif ($t|test("[A-Z][0-9]+X?$")) then ($t|capture("(?<n>[0-9]+)X?$").n|tonumber) else null end; reduce inputs as $r ({T:[],G:{}}; if ($r|has("ticket")) then .G[$r.ticket] = $r.tag else .T += [$r] end) | .G as $G | .T[] | . + {tag:($G[.tk])} | . + {tgt:(if .tag == null then null else (.tag|tgt) end)} | . + {tgt:(if .tgt != null and .tgt >= 10 then .tgt else null end)} | . + {post:(if .ap > 0 then 1/.ap else null end)} | . + {k:(if .tgt != null and .post != null then .post/.tgt else null end)}' > R/CLA-806_scripts/tk806.jsonl
```
Target parse: last `_` token; `250`, `250X`, `1000A` → number; else trailing digits after a letter (`NO3PT1000` → 1000); kept only if ≥ 10. Tags with a `P` suffix (`40P`) or none (`HAa`, `MAX`) give null.

### q1_rolling_fill.json (ridge 1e-6 on the diagonal guards all-zero columns in early folds)
```
jq -s -c 'def gj: reduce range(0; length) as $i (.; (.[$i][$i]) as $p | .[$i] = (.[$i]|map(. / $p)) | . as $M | reduce range(0; length) as $j (.; if $j == $i then . else ($M[$j][$i]) as $f | .[$j] = ([range(0; $M[0]|length)] | map($M[$j][.] - $f * $M[$i][.])) end)) | map(last); def fit(F): . as $R | ($R|map(F)) as $X | ($R|map(.yv)) as $y | ($X[0]|length) as $k | [range(0;$k) as $a | [range(0;$k) as $b | ([range(0; $X|length) as $i | $X[$i][$a] * $X[$i][$b]]|add) + (if $a == $b then 0.000001 else 0 end)] + [([range(0;$X|length) as $i | $X[$i][$a] * $y[$i]]|add)]] | gj; def dot($u; $v): [range(0; $u|length) as $i | $u[$i] * $v[$i]] | add; def F($m): if $m == "f0" then [1] elif $m == "f1" then [1, .lp] elif $m == "f2" then [1, .lp, .ln] elif $m == "f3" then [1, .lp, .ln, .s96] elif $m == "f4" then [1, .lp, .ln, .sl] else [1, .lp, .ln, .st90] end; map(select(.r != null and .r > 0 and .ap > 0)) | map(. + {yv:(.r|log), lp:((1/.ap)|log), ln:(.n|log), s96:(.np96 / .n), sl:(if .m > 0 then .nlive / .m else 0 end), st90:(if .medage != null and .medage > 90 then 1 else 0 end)}) | . as $A | ($A|map(.d)|unique) as $D | ["f0","f1","f2","f3","f4","f5"] as $MS | [range(5; $D|length) as $i | $D[$i] as $d | ($A|map(select(.d < $d))) as $tr | ($A|map(select(.d == $d))) as $te | {d:$d, ntr:($tr|length), nte:($te|length), coef:($MS|map(. as $m | {key:$m, value:($tr|fit(F($m)))})|from_entries)} | . as $fold | . + {sse:($MS|map(. as $m | {key:$m, value:([$te[] | (dot(F($m); $fold.coef[$m])) as $yh | (.yv - $yh) * (.yv - $yh)]|add)})|from_entries)}] as $folds | {folds:($folds|map({d, ntr, nte, f2:(.coef.f2|map(.*1000|round/1000)), f3:(.coef.f3|map(.*1000|round/1000)), f5:(.coef.f5|map(.*1000|round/1000)), sse:(.sse|map_values(.*1000|round/1000))})), pooled:($MS|map(. as $m | {key:$m, value:{rmse:((($folds|map(.sse[$m])|add) / ($folds|map(.nte)|add))|sqrt*1000|round/1000), n:($folds|map(.nte)|add)}})|from_entries), late:($MS|map(. as $m | {key:$m, value:((($folds|map(select(.d >= "2026-12-16"))|map(.sse[$m])|add) / ($folds|map(select(.d >= "2026-12-16"))|map(.nte)|add))|sqrt*1000|round/1000)})|from_entries), wins_f2_vs_f1:($folds|map(select(.sse.f2 < .sse.f1))|length), wins_f2_vs_f0:($folds|map(select(.sse.f2 < .sse.f0))|length), nfolds:($folds|length)}' R/CLA-806_scripts/tk806.jsonl > R/CLA-806_scripts/q1_rolling_fill.json
```

### q2_ceiling_replay.json
```
jq -s -c 'map(select(.r != null and .r > 0 and .tgt != null and .k != null)) | map(. + {kb:(if .k <= 1.05 then "a_le1.05" elif .k <= 1.5 then "b_1.05-1.5" elif .k <= 3 then "c_1.5-3" else "d_gt3" end), tb:(if .tgt <= 75 then "t050" elif .tgt <= 175 then "t100" elif .tgt <= 375 then "t250" elif .tgt <= 750 then "t500" else "t1000" end), lr:(.r|log), ff:(.r * .post / .tgt)}) | def cell: {n:length, gr:((map(.lr)|add/length)|exp*1000|round/1000), med_fill_over_tgt:(map(.ff)|sort|.[length/2|floor]*1000|round/1000), exp_wins_ask:(map(.ap)|add*10000|round/10000), wins:(map(select(.win))|length), med_legs:(map(.n)|sort|.[length/2|floor])}; {by_k:(group_by(.kb)|map({kb:.[0].kb} + cell)), by_t_k:(group_by(.tb)|map(.[0].tb as $t | {tb:$t, cells:(group_by(.kb)|map({kb:.[0].kb} + cell))})), n:length, matched_ratio:(group_by(.tb)|map(select((map(select(.k <= 1.05))|length) > 0 and (map(select(.k > 1.5))|length) > 0) | {tb:.[0].tb, lo:(map(select(.k <= 1.05))|map(.lr)|add/length), hi:(map(select(.k > 1.5))|map(.lr)|add/length), nlo:(map(select(.k <= 1.05))|length), nhi:(map(select(.k > 1.5))|length)} | . + {ratio:((.lo - .hi)|exp*100|round/100)}))}' R/CLA-806_scripts/tk806.jsonl > R/CLA-806_scripts/q2_ceiling_replay.json
```

### q2b_ceiling_bins.json (f2 coefficients are CLA-772's Dec 1–22 fit; in-sample for Dec 1–22 tickets)
```
jq -s -c 'map(select(.r != null and .r > 0 and .tgt != null and .k != null)) | map(. + {kb:(if .k < 0.8 then "a_lt0.8" elif .k <= 1.05 then "b_0.8-1.05" elif .k <= 1.5 then "c_1.05-1.5" elif .k <= 3 then "d_1.5-3" else "e_gt3" end), lr:(.r|log), ff:(.r * .post / .tgt), e:((.r|log) - (0.839 - 0.398 * (.post|log) + 0.184 * (.n|log)))}) | group_by(.kb) | map({kb:.[0].kb, n:length, gr:((map(.lr)|add/length)|exp*1000|round/1000), f2_resid_fac:((map(.e)|add/length)|exp*100|round/100), se_e:((map(.e) as $v | ($v|add/length) as $m | ($v|map((. - $m)*(. - $m))|add/(length-1))|sqrt/(($v|length)|sqrt))*100|round/100), med_fill_over_tgt:(map(.ff)|sort|.[length/2|floor]*100|round/100), share_fill_ge_tgt:((map(select(.ff >= 1))|length) / length * 100 | round), sum_ap:(map(.ap)|add*10000|round/10000), mean_ev_ask:((map(.r - 1)|add/length)*100|round/100)})' R/CLA-806_scripts/tk806.jsonl > R/CLA-806_scripts/q2b_ceiling_bins.json
```

### q3_target_fill_wf.json
```
jq -s -c 'def gj: reduce range(0; length) as $i (.; (.[$i][$i]) as $p | .[$i] = (.[$i]|map(. / $p)) | . as $M | reduce range(0; length) as $j (.; if $j == $i then . else ($M[$j][$i]) as $f | .[$j] = ([range(0; $M[0]|length)] | map($M[$j][.] - $f * $M[$i][.])) end)) | map(last); def fit(F): . as $R | ($R|map(F)) as $X | ($R|map(.yv)) as $y | ($X[0]|length) as $k | [range(0;$k) as $a | [range(0;$k) as $b | ([range(0; $X|length) as $i | $X[$i][$a] * $X[$i][$b]]|add) + (if $a == $b then 0.000001 else 0 end)] + [([range(0;$X|length) as $i | $X[$i][$a] * $y[$i]]|add)]] | gj; def dot($u; $v): [range(0; $u|length) as $i | $u[$i] * $v[$i]] | add; def F($m): if $m == "f0" then [1] elif $m == "f1" then [1, .lp] elif $m == "f2" then [1, .lp, .ln] elif $m == "f6" then [1, .lp, .ln, .lt] else [1, .lp, .ln, .lt, .lk2] end; map(select(.r != null and .r > 0 and .ap > 0 and .tgt != null)) | map(. + {yv:(.r|log), lp:((1/.ap)|log), ln:(.n|log), lt:(.tgt|log), lk2:(if .k > 1 then (.k|log) else 0 end)}) | . as $A | ($A|map(.d)|unique) as $D | ["f0","f1","f2","f6","f7"] as $MS | [range(4; $D|length) as $i | $D[$i] as $d | ($A|map(select(.d < $d))) as $tr | ($A|map(select(.d == $d))) as $te | {d:$d, ntr:($tr|length), nte:($te|length), coef:($MS|map(. as $m | {key:$m, value:($tr|fit(F($m)))})|from_entries)} | . as $fold | . + {sse:($MS|map(. as $m | {key:$m, value:([$te[] | (dot(F($m); $fold.coef[$m])) as $yh | (.yv - $yh) * (.yv - $yh)]|add)})|from_entries)}] as $folds | ($A|fit(F("f6"))) as $full6 | ($A|fit(F("f7"))) as $full7 | {nall:($A|length), dates:($D|length), full_f6:($full6|map(.*1000|round/1000)), full_f7:($full7|map(.*1000|round/1000)), folds:($folds|map({d, ntr, nte, f6:(.coef.f6|map(.*1000|round/1000)), sse:(.sse|map_values(.*100|round/100))})), pooled:($MS|map(. as $m | {key:$m, value:((($folds|map(.sse[$m])|add) / ($folds|map(.nte)|add))|sqrt*1000|round/1000)})|from_entries), ntest:($folds|map(.nte)|add), wins_f6_vs_f2:($folds|map(select(.sse.f6 < .sse.f2))|length), nfolds:($folds|length), resid_by_k_f6:($A | map(. as $t | . + {e:(.yv - dot(F("f6"); $full6)), kb:(if .k < 0.8 then "a" elif .k <= 1.05 then "b" elif .k <= 1.5 then "c" elif .k <= 3 then "d" else "e" end)}) | group_by(.kb) | map({kb:.[0].kb, n:length, fac:((map(.e)|add/length)|exp*100|round/100)}))}' R/CLA-806_scripts/tk806.jsonl > R/CLA-806_scripts/q3_target_fill_wf.json
```
Late-fold pooled RMSE (folds Dec 21–26, 90 tickets) was read from the file with:
```
jq -c '[.folds[]|select(.d >= "2026-12-21")] | {n:(map(.nte)|add), f0:((map(.sse.f0)|add)), f1:(map(.sse.f1)|add), f2:(map(.sse.f2)|add), f6:(map(.sse.f6)|add), f7:(map(.sse.f7)|add)} | . as $s | map_values(.) | {n:$s.n, rmse:({f0:(($s.f0/$s.n)|sqrt), f1:(($s.f1/$s.n)|sqrt), f2:(($s.f2/$s.n)|sqrt), f6:(($s.f6/$s.n)|sqrt), f7:(($s.f7/$s.n)|sqrt)}|map_values(.*1000|round/1000))}' R/CLA-806_scripts/q3_target_fill_wf.json
```
(The stored per-fold SSE is rounded to 0.01, so these RMSEs carry rounding of about ±0.001.)

### s1_swap806.jsonl
```
jq -s -c 'map(select(.p2 != null)) | group_by(.d) | map(. as $S | ($S|map(.ticket)|unique|length) as $nt | ($S | group_by(.tk) | map(min_by(.T // 9999999999) + {sh:((map(.ticket)|unique|length) / $nt)})) as $C | ($C|map(select(.sd == "no" and .sport != "ncaab" and (.r96|not)))) as $NO | ($NO|map(select(.sh <= 0.20 and (.cls == "PROP_CEILING_NO" or .cls == "TAIL_TOTAL_NO" or .cls == "ALT_SPREAD_NO")))) as $U | $NO | map(select(.p2 < 0.95 and .sh > 0.20)) | map(. as $s | ($U | map(select(.game != $s.game and ((.p2 - $s.p2)|fabs) <= 0.02))) as $cand | {d:$s.d, tk:$s.tk, cls:$s.cls, game:$s.game, y:$s.y, p2:$s.p2, sh:$s.sh, ncand:($cand|length), ntt:($cand|map(select(.cls == "TAIL_TOTAL_NO"))|length), best:(if ($cand|length) > 0 then ($cand|min_by(((.p2 - $s.p2)|fabs)*1000 + (if .y == null then 1 else 0 end))|{tk, cls, y, p2, game}) else null end), cy:(if ($cand|map(select(.y != null))|length) > 0 then ($cand|map(select(.y != null))|map(.y)|add/length) else null end), cp:(if ($cand|map(select(.y != null))|length) > 0 then ($cand|map(select(.y != null))|map(.p2)|add/length) else null end)})) | flatten | .[]' R/CLA-765_scripts/l765.jsonl > R/CLA-806_scripts/s1_swap806.jsonl
```

### q4_s1_swap_bt.json
```
jq -s -c 'def cl(f): (map(select(f != null)) | group_by(.game) | map(map(f)|add)) as $g | (map(select(f != null))|length) as $n | if $n == 0 then {n:0} else (($g|add)/$n) as $m | (map(select(f != null))|group_by(.game)|map((map(f)|add) - $m*length)|map(.*.)|add) as $v | {n:$n, games:($g|length), mean:($m*1000|round/10), t:(if $v > 0 then ($m / (($v|sqrt)/$n)) * 100|round/100 else null end)} end; def per: {n:length, has_cand:((map(select(.ncand > 0))|length)/length*1000|round/10), has_tt:((map(select(.ntt > 0))|length)/length*1000|round/10), med_cand:(map(.ncand)|sort|.[length/2|floor]), s1_gap:cl(if .y != null then .y - .p2 else null end), best_gap:cl(if .best != null and .best.y != null then .best.y - .best.p2 else null end), paired_best_minus_s1:cl(if .y != null and .best != null and .best.y != null then (.best.y - .best.p2) - (.y - .p2) else null end), paired_poolmean_minus_s1:cl(if .y != null and .cy != null then (.cy - .cp) - (.y - .p2) else null end), s1_hit:((map(select(.y != null))|map(.y)|add) / (map(select(.y != null))|length)*1000|round/10), best_hit:((map(select(.best.y != null))|map(.best.y)|add) / (map(select(.best.y != null))|length)*1000|round/10)}; {all:per, train:(map(select(.d < "2026-12-23"))|per), test:(map(select(.d >= "2026-12-23"))|per), cand_cls:(map(select(.best != null))|group_by(.best.cls)|map([.[0].best.cls, length]))}' R/CLA-806_scripts/s1_swap806.jsonl > R/CLA-806_scripts/q4_s1_swap_bt.json
```

### q5_brier_memory_class.json
```
jq -s -c 'map(select(.p2 != null and .y != null and .T != null)) | group_by(.d) | map(. as $S | ($S|map(.ticket)|unique|length) as $nt | ($S|group_by(.tk)|map((map(.ticket)|unique|length) as $c | sort_by(.T) | . as $cp | [range(0; length) as $i | $cp[$i] + {sh:($c/$nt), rank:$i, pm:([$cp[0:$i+1][]|.p2]|min)}]) | flatten)) | flatten | map(. + {K:(if .r96 then "A" elif .sport == "ncaab" then "B" elif .sd == "no" and .p2 < 0.95 and .sh > 0.20 then "D" else "E" end), tr:(.d < "2026-12-23")}) | . as $A | ($A|map(select(.rank == 0 and .tr))|group_by(.K)|map({key:.[0].K, value:((map(.y - .p2)|add)/length)})|from_entries) as $G | def br(f): (map((f - .y) * (f - .y))|add/length*10000|round/10000); def cal: {n:length, games:(map(.game)|unique|length), hit:((map(.y)|add/length)*1000|round/10), p2:((map(.p2)|add/length)*1000|round/10), brier_p2:br(.p2), brier_pm:br(.pm), brier_cls:br([[.p2 + $G[.K], 0.999]|min, 0.01]|max), mean_pm:((map(.pm)|add/length)*1000|round/10)}; {gaps_train:($G|map_values(.*1000|round/10)), rebuy_rise_test:($A|map(select(.rank > 0 and .pm < .p2 and (.tr|not)))|group_by(.tk + .d)|map(first)|cal), rebuy_rise_train:($A|map(select(.rank > 0 and .pm < .p2 and .tr))|group_by(.tk + .d)|map(first)|cal), test_cf_by_K:($A|map(select(.rank == 0 and (.tr|not)))|group_by(.K)|map({K:.[0].K} + cal)), test_cf_all_nonB:($A|map(select(.rank == 0 and (.tr|not) and .K != "B"))|cal), deciles_test_E:($A|map(select(.rank == 0 and (.tr|not) and .K == "E"))|group_by(if .p2 >= 0.95 then "95+" elif .p2 >= 0.90 then "90-95" elif .p2 >= 0.85 then "85-90" else "lt85" end)|map({b:(if .[0].p2 >= 0.95 then "95+" elif .[0].p2 >= 0.90 then "90-95" elif .[0].p2 >= 0.85 then "85-90" else "lt85" end), n:length, hit:((map(.y)|add/length)*1000|round/10), p:((map(.p2)|add/length)*1000|round/10)}))}' R/CLA-765_scripts/l765.jsonl > R/CLA-806_scripts/q5_brier_memory_class.json
```

### Stage A (leg tagger) → legs806.jsonl
Body: `stage_a_leg_tagger.jq` (final version, includes the S1 two-ticket fix `$CT[$x.tk] >= 2` and ends with `| .[]`, so the output is one leg per line). `jq -f` is refused in this runner, so the body was pasted inline:
```
cat R/CLA-765_scripts/l765.jsonl R/CLA-806_scripts/s1_swap806.jsonl | jq -n -c '<body of stage_a_leg_tagger.jq>' > R/CLA-806_scripts/legs806.jsonl
cat R/CLA-806_scripts/fixtures806_legs.jsonl | jq -n -c '<same body>' > R/CLA-806_scripts/fixtures806_legs_expected.jsonl
```
(The very first stage A run lacked the trailing `.[]` and wrote one array line; it was flattened with `jq -c '.[]'` and then superseded by the final run above.)

### Stage B (ticket gate) → shadow806_replay.jsonl
Body: `stage_b_ticket_gate.jq` (final version, r_hat clipped to at most 1.0):
```
cat R/CLA-806_scripts/tk806.jsonl R/CLA-806_scripts/legs806.jsonl | jq -n -c '<body of stage_b_ticket_gate.jq>' > R/CLA-806_scripts/shadow806_replay.jsonl
cat R/CLA-806_scripts/fixtures806_tickets.jsonl R/CLA-806_scripts/fixtures806_legs_expected.jsonl | jq -n -c '<same body>' > R/CLA-806_scripts/fixtures806_shadow_expected.jsonl
```

### q6_replay_summary.json
```
jq -s -c 'def g(f): group_by(f) | map({k:(.[0]|f), n:length, wins:(map(select(.outcome == "WIN"))|length), exp_wins_mid:(map(.p_ticket_mid // empty)|add|if . != null then (. * 1000|round/1000) else null end), gr_r:((map(select(.r_realized != null and .r_realized > 0))|map(.r_realized|log)) as $v | if ($v|length) > 0 then (($v|add/length)|exp*100|round/100) else null end), med_post:(map(.posted_mult // empty)|sort|if length > 0 then .[length/2|floor] else null end)}); {verdict:g(.verdict), verdict_period:g((if .slate_date >= "2026-12-23" then "test" else "train" end) + "_" + .verdict), top_reasons:(map(select(.verdict != "OK")) | map((.leg_action_counts|keys) + .ticket_actions) | map(sort|join("+")) | group_by(.) | map([.[0], length]) | sort_by(0 - .[1]) | .[0:10]), tlabels:(map(.ticket_labels[])|group_by(.)|map([.[0],length])), any_action_share:{R1:(map(select(.leg_action_counts.R1_SWAP != null))|length), R2:(map(select(.leg_action_counts.R2_REMOVE_NCAAB != null))|length), R7:(map(select(.leg_action_counts.R7_REMOVE_WIDE != null))|length), F4:(map(select(.leg_action_counts.F4_BLOCK_STARTED != null))|length), L3:(map(select(.leg_action_counts.L3_BLOCK != null))|length), R5:(map(select(.ticket_actions|index("R5_REBUILD_OVERLAP")))|length), NOPRICE:(map(select(.leg_action_counts.NO_PRICE_REMOVE != null))|length)}, ok_tagged:(map(select(.verdict == "OK" and .tag != null))|length)}' R/CLA-806_scripts/shadow806_replay.jsonl > R/CLA-806_scripts/q6_replay_summary.json
```

### q7_flag_calibration.json (re-run on the final legs806)
```
jq -s -c 'map(select(.y != null and .p_leg_c != null and .T != null)) | group_by(.d + "|" + .leg) | map(min_by(.T)) | map(. + {e:(.y - .p_leg_c / 100), per:(if .d >= "2026-12-23" then "test" else "train" end)}) | def cl: (group_by(.game) | map(map(.e)|add)) as $g | length as $n | (($g|add) / $n) as $m | (group_by(.game)|map((map(.e)|add) - $m * length)|map(. * .)|add) as $v | {n:$n, games:($g|length), hit:((map(.y)|add/length)*1000|round/10), p:((map(.p_leg_c)|add/length)*10|round/10), gap:($m*1000|round/10), t:(if $v > 0 then ($m / (($v|sqrt)/$n))*100|round/100 else null end), brier:((map((.p_leg_c/100 - .y) * (.p_leg_c/100 - .y))|add/length)*10000|round/10000)}; . as $A | ["R1_SWAP","R2_REMOVE_NCAAB","R7_REMOVE_WIDE","L3_BLOCK","F4_BLOCK_STARTED","S1_SWAP_SHADOW","P1_STALE_QUOTE","PRICE_ROSE","STEAM_AGAINST","STEAM_FOR","NEWS_IN_FLIGHT","START_UNKNOWN","CLEAN"] | map(. as $f | {flag:$f, train:($A|map(select(.per == "train" and (if $f == "CLEAN" then (.actions|length) == 0 and ((.labels|index("S1_SWAP_SHADOW"))|not) else ((.actions + .labels)|index($f)) end))) | if length > 0 then cl else {n:0} end), test:($A|map(select(.per == "test" and (if $f == "CLEAN" then (.actions|length) == 0 and ((.labels|index("S1_SWAP_SHADOW"))|not) else ((.actions + .labels)|index($f)) end))) | if length > 0 then cl else {n:0} end)})' R/CLA-806_scripts/legs806.jsonl > R/CLA-806_scripts/q7_flag_calibration.json
```
Note: `index($f)` returns a position or `null`; in jq only `null` and `false` are falsy, so a flag at position 0 is still selected.

## Check values

- `tk806.jsonl` 264 tickets; 235 with a tag; 143 with a parsed target; 140 with a target and `r > 0` (the rows used by q2, q2b and q3).
- `q1`: 12 folds, 166 test tickets. Pooled RMSE of log r: f0 0.782, f1 0.572, **f2 0.567**, f3 0.570, f4 0.566, f5 0.586. f2 beats f1 on 8 of 12 folds.
- `q3` (tagged tickets): 7 folds, 109 test tickets. Pooled f1 0.586, f7 0.609, f2 0.663, f6 0.725. Late folds Dec 21–26 (90): f7 0.416, f1 0.634, f2 0.633; nearly all of the f7 gain is the Dec 21 fold.
- `q2b`: f2 residual factor 1.33 (SE 0.07 in log) for k 1.5–3 (n 47); 1.16 for k 1.05–1.5 (42); 1.11 for k 0.8–1.05 (10).
- `s1_swap806.jsonl` 266 contracts (matches CLA-772's 234 + 32). `q4`: 91% have an unshared NO candidate at ±2c in another game; paired best-swap gain +3.7 pp (t 1.26, 242 pairs, 45 games).
- `legs806.jsonl` 10,953 rows; 2,626 PROT YES (= every `PROT_FLOOR_YES` row; no Protas leg flagged); S1 labels on 1,396 rows, **269 slate-contracts**, 242 with a swap ticker. The S1 two-ticket fix changed **no** real contract: the two Dec 22 contracts that looked single-ticket among labelled rows are each carried by 3 tickets, with only one copy priced under 95c. (S1 is per copy, because the price test is per copy.)
- `shadow806_replay.jsonl` 264 tickets: **63 OK, 159 REBUILD, 42 BLOCK**. 1,374 S1 leg rows sit on tk806 tickets.
- `fixtures806_*`: 20 leg rows, 5 tickets; FX1 REBUILD, FX2 OK, FX3 BLOCK, FX5 REBUILD, FX4 OK.

## How to run

In this runner (no Python): paste the body of a `.jq` file inline after `jq -n -c` as shown above, one stage per call (bodies are about 4,500 characters each), with absolute paths and no `cd`.

Where Python is allowed (not done here):
```
python3 R/CLA-806_scripts/cla806_live_fill_gate.py --legs R/CLA-765_scripts/l765.jsonl --s1 R/CLA-806_scripts/s1_swap806.jsonl --tickets R/CLA-806_scripts/tk806.jsonl --out /path/shadow_py.jsonl --legs-out /path/legs_py.jsonl
python3 -m unittest discover -s R/CLA-806_scripts -p "test_cla806*.py" -v
```
Then compare `/path/shadow_py.jsonl` with `shadow806_replay.jsonl` by ticket (`jq -s` over both files keyed on `ticket`). `--mode live` adds `HOLD_START_UNKNOWN`; `--live-ticket-requested` drops F4 (only for a live ticket Blaine asked for in that session).

## CLA-772 port defects (from `desk_check_cla772_port.md`)

Fixed in the v2 jq stages and port:
- A1 short-fill and fill labels no longer change the verdict (separate `ticket_labels`).
- A2 Jaccard against earlier tickets of the same slate only.
- A3 unknown start on a PROT YES or alt-spread NO leg: label in replay, `HOLD_START_UNKNOWN` action in live mode (fail closed).
- A6 integer cents throughout (`floor(p*100 + 1e-6)`).
- B1 reads the l765 / tk806 rows on disk directly (probabilities converted to cents in the stage).
- B2 null `age` handled (P1 is a label and needs a non-null age).
- B3 null price → `NO_PRICE_REMOVE`, no division; posted uses the ticket `ap` and is null when `ap` is missing.
- B4 target parsed from the tag; missing → `NO_TARGET_TAG` label, F2′ skipped.
- B5 no injury-feed check in replay, so no blanket REBUILD.
- C1 PROT from the series suffix only (Protas test in fixtures). C2 NCAAB by sport or `KXNCAAMB`/`KXNCAAB` prefix. C3 R1 uses the mid basis (`p2`), documented. C4 S1 uses the placer mid, excludes NCAAB. C5 steam reprice only on line-type and tail-total classes. C9 n/a (new file).
- A4 partly: the reprice is `min(price, cents(mnow))`, so it cannot go negative; there is no 0.01 floor clip, which no row needs.

Still open (not implemented in v2):
- A5 the post-fill R4 re-quote rule (`r_realized` is filled from tk740 in replay only).
- C6 alt-spread detection uses l765 `cls`; a tk740-shaped adapter would need series-based classes.
- C7 W3 same-player YES unstack (no player-game key on the rows).
- C8 DP RFQ depth labels (no quote log input; only 15 Dec 26 receipts exist).
- C10 F2′ trim order.
- L1 injury-feed age and L2 teammate-Out hold (no feed timestamps on disk for replay).
- D1 is covered by `test_cla806_live_fill_gate.py`, but those tests have not been run.

## Stage behaviours worth knowing

- S1 and PRICE_ROSE are evaluated per copy: the same contract can be S1 on one ticket and not on another (price per copy).
- `share` counts every ticket on the slate in l765, including tickets missing from tk740 (277 l765 tickets vs 264 tk806 tickets).
- First-wave price uses the earliest-T copy with `p2` not null; PRICE_ROSE compares the copy price (which may fall back to `mid` or ask) with that `p2`.
- `steam_c` comes from the Kalshi tracker mid, not a sharp book; `NO_STEAM_INPUT` on every PROT leg (no tracker path).
- In replay F4 blocks every started leg, including on the tickets Blaine asked for live in December (for example D16_LIVE_*), so BLOCK counts overstate what a session with a live request would block.
- jq `round` is C `round` (half away from zero); the port's `jround` matches except at the float edge 0.49999999999999994, which no input produces.
