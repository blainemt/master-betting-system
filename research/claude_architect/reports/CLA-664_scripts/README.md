# CLA-664 scripts (inline jq; python3 refused in this runner)

Report: `../cla-664_live_and_sharp_market_integration_2_top_actionable_discoveri.md`. Research only. No SQLite opened, no RFQ, no order, no Dec 27+ result read. The only input is `R/CLA-645_scripts/e645.jsonl` (32,356 tracker legs, Dec 3–26, with outcome `y`).

`R` = `/workspace/master-betting/research/claude_architect/reports`, `S` = `R/CLA-664_scripts`. Type paths in full when pasting (the runner refuses shell variables). Every program is a single line. `cla664_harvest_gate.py` is the Python port of stage S1 plus live inputs; **not executed**.

Shared definitions used inline below:
- `r3` rounds to 3 dp.
- `cell(f)` returns n, games, hit, mean p, residual `y − f`, Brier and a game-clustered SE.
- A clean book means bid > 0.299 and ask − bid < 0.0501.
- The mid is (a + b)/2. Suffix 0 is the first pre-tip quote (screen); suffix 1 is the last pre-tip quote (submit stand-in).

## F1 raw ask screen vs gate (`f1_gate_replay.json`)
```
jq -s -c 'def r3: (. * 1000 | round / 1000); def cell(f): (map(.y - f) | add / length) as $r | {n:length, g:(map(.g)|unique|length), hit:(map(.y)|add/length|r3), p:(map(f)|add/length|r3), r:($r|r3), brier:(map((f - .y)*(f - .y))|add/length*10000|round/10000), se:(((group_by(.g)|map((map(.y - f - $r)|add) as $s | $s*$s)|add)|sqrt)/length|r3)}; map(. + {m0:((.a0+.b0)/2), m1:((.a1+.b1)/2), ok1:((.a1-.b1) < 0.0501 and .b1 > 0.299), ld:((.tip - .t1)/60), h:(if .d > "2026-12-14" then "late" else "early" end)} | . + {A:(.a0 > 0.8999 and 0.995 > .a0), G:(.ok1 and .m1 > 0.8999 and 0.985 > .a1), GL:(.ok1 and .m1 > 0.8999 and 0.985 > .a1 and 120 > .ld)}) as $X | {policyA: [$X | map(select(.A)) | group_by([.s,.h])[] | {s:.[0].s, h:.[0].h} + cell(.a0)], policyG: [$X | map(select(.G)) | group_by([.s,.h])[] | {s:.[0].s, h:.[0].h} + cell(.m1)], policyGL: [$X | map(select(.GL)) | group_by([.s,.h])[] | {s:.[0].s, h:.[0].h} + cell(.m1)], dropped_A_notGL: [$X | map(select(.A and (.GL|not))) | group_by(.s)[] | {s:.[0].s} + cell(.a0) + {vs_m1_clean:(map(select(.ok1)) | if length > 0 then {n:length, r:(map(.y - .m1)|add/length|r3), m1:(map(.m1)|add/length|r3)} else null end)}], added_GL_notA: [$X | map(select(.GL and (.A|not))) | group_by(.s)[] | {s:.[0].s} + cell(.m1)], keep_both: [$X | map(select(.A and .GL)) | group_by(.s)[] | {s:.[0].s} + cell(.m1) + {r_a0:(map(.y - .a0)|add/length|r3)}]}' R/CLA-645_scripts/e645.jsonl > S/f1_gate_replay.json
```
Check: policyA nba early n 2437 hit 0.895 r −0.045; policyG ncaab early n 2807 hit 0.940.

## F2 staleness (`f2_staleness.json`)
```
jq -s -c 'def r3: (. * 1000 | round / 1000); def cell(f): (same as F1); map(. + {m1:((.a1+.b1)/2), ok1:((.a1-.b1) < 0.0501 and .b1 > 0.299), ld:((.tip - .t1)/60)}) | map(select(.ok1 and .m1 > 0.8499 and 0.99 > .m1)) | map(. + {lb:(if 30 > .ld then "a_lt30" elif 120 > .ld then "b_30_120" elif 360 > .ld then "c_120_360" else "d_gt360" end)}) | {by_sport:[group_by([.s,.lb])[] | {s:.[0].s, lb:.[0].lb} + cell(.m1) + {r_a1:(map(.y - .a1)|add/length|r3), w:(map(.a1-.b1)|add/length|r3)}], pooled:[group_by(.lb)[] | {lb:.[0].lb} + cell(.m1) + {r_a1:(map(.y - .a1)|add/length|r3)}]}' R/CLA-645_scripts/e645.jsonl > S/f2_staleness.json
```
Paste `cell` in full, as in F1. Check: pooled b_30_120 n 9576 r +0.003.

## F3 CLV grade (`f3_clv_grade.json`)
```
jq -s -c 'def r3: (. * 1000 | round / 1000); map(. + {m1:((.a1+.b1)/2), ok0:((.a0-.b0) < 0.0501 and .b0 > 0.299), ok1:((.a1-.b1) < 0.0501 and .b1 > 0.299)}) | map(select(.ok0 and .ok1 and .a0 > 0.8499 and 0.99 > .a0)) | map(. + {x:(.m1 - .a0), z:(.y - .a0)}) | group_by(.s) | map(. as $S | ($S|length) as $n | ($S|map(.x)|add/$n) as $mx | ($S|map(.z)|add/$n) as $mz | ($S|map((.x-$mx)*(.x-$mx))|add) as $sxx | (($S|map((.x-$mx)*(.z-$mz))|add)/$sxx) as $b | ((($S|group_by(.g)|map((map((.x-$mx)*((.z-$mz) - $b*(.x-$mx)))|add) as $u | $u*$u)|add)|sqrt) / $sxx) as $se | ($S|group_by(.d)|map({x:(map(.x)|add/length), z:(map(.z)|add/length)})) as $D | ($D|length) as $k | ($D|map(.x)|add/$k) as $dx | ($D|map(.z)|add/$k) as $dz | {s:$S[0].s, n:$n, g:($S|map(.g)|unique|length), mean_clv:($mx|r3), mean_real:($mz|r3), slope:($b|r3), se:($se|r3), buckets:[$S|group_by(if .x < -0.0199 then "neg" elif .x > 0.0199 then "pos" else "flat" end)[] | {b:(if .[0].x < -0.0199 then "neg" elif .[0].x > 0.0199 then "pos" else "flat" end), n:length, clv:(map(.x)|add/length|r3), real:(map(.z)|add/length|r3), hit:(map(.y)|add/length|r3)}], dates:$k, sd_day_clv:(($D|map((.x-$dx)*(.x-$dx))|add/$k)|sqrt|r3), sd_day_real:(($D|map((.z-$dz)*(.z-$dz))|add/$k)|sqrt|r3), corr_day:((($D|map((.x-$dx)*(.z-$dz))|add)/((($D|map((.x-$dx)*(.x-$dx))|add)*($D|map((.z-$dz)*(.z-$dz))|add))|sqrt))|r3)})' R/CLA-645_scripts/e645.jsonl > S/f3_clv_grade.json
```
Check: nba n 6049 slope 0.751 se 0.267.

## F4 walk-forward binned recalibration (`f4_binned_recal_wf.json`)
```
jq -s -c 'def clip: if . < 0.01 then 0.01 elif . > 0.995 then 0.995 else . end; map(. + {m1:((.a1+.b1)/2), ok1:((.a1-.b1) < 0.0501 and .b1 > 0.299)}) | map(select(.ok1 and .m1 > 0.8499 and 0.99 > .m1)) | map(. + {bn:((.m1*50)|floor)}) | group_by(.s) | map(. as $S | ($S|map(.d)|unique|map(select(. > "2026-12-09"))) as $D | [ $D[] as $d | ($S|map(select(.d < $d))) as $tr | ($tr|group_by(.bn)|map({key:(.[0].bn|tostring), value:((map(.y - .m1)|add)/(length + 200))})|from_entries) as $T | $S[] | select(.d == $d) | ((.m1 + ($T[.bn|tostring] // 0))|clip) as $p | {g, bm:((.m1 - .y)*(.m1 - .y)), bf:(($p - .y)*($p - .y))} ] | . as $R | ($R|length) as $n | ($R|map(.bf - .bm)|add/$n) as $md | {s:$S[0].s, ntest:$n, dates:($D|length), brier_mid:($R|map(.bm)|add/$n*100000|round/100000), brier_recal:($R|map(.bf)|add/$n*100000|round/100000), d_x1e4:(($md*10000)|round), se_x1e4:((($R|group_by(.g)|map((map(.bf - .bm - $md)|add) as $s | $s*$s)|add)|sqrt)/$n*10000|round)})' R/CLA-645_scripts/e645.jsonl > S/f4_binned_recal_wf.json
```
Check: nba ntest 5532, brier 0.08042 → 0.0805.

## F5 tail bands (`f5_tail_bands.json`)
```
jq -s -c 'def r3: (. * 1000 | round / 1000); def cell(f): (map(.y - f) | add / length) as $r | {n:length, g:(map(.g)|unique|length), hit:(map(.y)|add/length|r3), p:(map(f)|add/length|r3), r:($r|r3), se:(((group_by(.g)|map((map(.y - f - $r)|add) as $s | $s*$s)|add)|sqrt)/length|r3)}; map(. + {m1:((.a1+.b1)/2), ok1:((.a1-.b1) < 0.0501 and .b1 > 0.299), sd:(.l|split(":")|last), pr:(.l|test("PROT"))}) | map(select(.ok1 and .a1 > 0.8999 and 0.995 > .a1)) | map(. + {ab:(if 0.93 > .a1 then "90_92" elif 0.96 > .a1 then "93_95" elif 0.98 > .a1 then "96_97" else "98_99" end)}) | {prot:(map(select(.pr))|length), cells:[group_by([.s,.ab])[] | {s:.[0].s, ab:.[0].ab} + cell(.m1) + {r_a1:(map(.y - .a1)|add/length|r3)}], side:[group_by([.sd,.ab])[] | {sd:.[0].sd, ab:.[0].ab} + cell(.m1) + {r_a1:(map(.y - .a1)|add/length|r3)}]}' R/CLA-645_scripts/e645.jsonl > S/f5_tail_bands.json
```
Check: prot 2; nba 98_99 n 338 r_a1 −0.028.

## F6 Dabble 16 proxy (`f6_sixteen_A_vs_G.json`)
```
jq -s -c 'def pick(k): sort_by(k) | reverse | reduce .[] as $x ({out:[], u:{}, gm:{}}; if (.out|length) > 15 then . elif (.u[$x.u] != null) then . elif ((.gm[$x.g] // 0) > 1) then . else .out += [$x] | .u[$x.u] = 1 | .gm[$x.g] = ((.gm[$x.g] // 0) + 1) end) | .out; map(. + {m1:((.a1+.b1)/2), ok1:((.a1-.b1) < 0.0501 and .b1 > 0.299), u:(.l|split("-")|.[0:3]|join("-"))}) | . as $X | [ (true,false) as $inc | $X | map(select($inc or .s != "ncaab")) | group_by(.d) | map(. as $S | ($S|map(select(.a0 > 0.8499 and 0.97 > .a0))|pick(.a0)) as $a | ($S|map(select(.ok1 and .m1 > 0.8499 and 0.97 > .m1))|pick(.m1)) as $b | {d:$S[0].d, na:($a|length), nb:($b|length), ha:($a|map(.y)|add), ea:($a|map(.a0)|add), hb:($b|map(.y)|add), eb:($b|map(.m1)|add), pa:(reduce ($a[]|.a0) as $p (1; . * $p)), pb:(reduce ($b[]|.m1) as $p (1; . * $p))}) | map(select(.na == 16 and .nb == 16)) | {ncaab:$inc, dates:length, A_hits:(map(.ha)|add), A_exp:(map(.ea)|add*10|round/10), A_all16:(map(select(.ha == 16))|length), A_all16_exp:(map(.pa)|add*100|round/100), G_hits:(map(.hb)|add), G_exp:(map(.eb)|add*10|round/10), G_all16:(map(select(.hb == 16))|length), G_all16_exp:(map(.pb)|add*100|round/100), A_le14:(map(select(15 > .ha))|length), G_le14:(map(select(15 > .hb))|length), rows:map([.d,.ha,.hb])} ]' R/CLA-645_scripts/e645.jsonl > S/f6_sixteen_A_vs_G.json
```
Check: ncaab true: 20 dates, A 284, G 305. The paired difference (G − A per date: mean 1.05, SD 1.70, SE 0.38) was computed from `rows` by hand-checked jq (mean of squares 3.85).

## F7 ask-screen attribution (`f7_ask_screen_attribution.json`)
```
jq -s -c 'def r3: (. * 1000 | round / 1000); def cell(f): (as F5); map(. + {m0:((.a0+.b0)/2), m1:((.a1+.b1)/2), ok1:((.a1-.b1) < 0.0501 and .b1 > 0.299)}) | map(select(.a0 > 0.8999 and 0.995 > .a0)) | map(. + {q0:(if .b0 < 0.30 then "one_sided" elif (.a0-.b0) > 0.0501 then "wide" else "clean" end)}) | map(. + {q1:(if .ok1|not then "bad_last" elif .m1 > 0.8999 then "pass_last" else "fail_last" end)}) | {share:[group_by(.q0)[] | [.[0].q0, length]], by_q0:[group_by([.s,.q0])[] | {s:.[0].s, q0:.[0].q0} + cell(.a0) + {m0:(map(.m0)|add/length|r3), b0:(map(.b0)|add/length|r3)}], clean_by_last:[map(select(.q0 == "clean")) | group_by(.q1)[] | {q1:.[0].q1} + cell(.a0) + {vs_m1:(map(select(.ok1))|if length > 0 then (map(.y - .m1)|add/length|r3) else null end)}]}' R/CLA-645_scripts/e645.jsonl > S/f7_ask_screen_attribution.json
```
Check: share clean 5620, one_sided 2299, wide 8720.

## F8 NBA/NHL YES props (`f8_yes_props_gate.json`)
This is F1's cell (with Brier) on `select(.s != "ncaab" and (.l|test(":yes")))` with policies A, G and `G96` (`.ok1 and .m1 > 0.9599 and 0.995 > .a1`). Output A, G by [s, half], G96 and A_notG by s. Check: G96 nba n 61 hit 0.984; A nhl 13 legs, all one-sided at the screen (bid ≤ 0.16).

## F10 placer emulation (`f10_placer_emulation.json`)
This is F1's cell on `select(.a0 > 0.8999 and 0.995 > .a0 and 0.0801 > (.a0 - .b0))` (ask band plus the placer's `--max-spread 0.08`). It is split into `placer_emul` by s, `by_width` (w0_5 / w6_8), `placer_notG` (with `vs_m1`), `placer_and_G` (with `r_a0`) and `yes_props_nba`. Check: nba placer_emul n 4289 hit 0.922 p 0.937; placer_notG nba n 1113 hit 0.892 vs_m1 −0.

## S1 gate stage (writes `shadow_gate664_dec03_26.jsonl`, schema `cla664.harvest_gate_leg.v1`)
```
jq -c '((.a0+.b0)/2) as $m0 | ((.a1+.b1)/2) as $m1 | (.l|split(":")|last) as $sd | (if (.mk|startswith("player")) then "prop_" + $sd else "game_" + $sd end) as $cls | (if .b1 < 0.30 then "ONE_SIDED" elif (.a1-.b1) > 0.0501 then "WIDE" else "CLEAN" end) as $bq | (if .b0 < 0.30 then "ONE_SIDED" elif (.a0-.b0) > 0.0501 then "WIDE" else "CLEAN" end) as $bq0 | ($m1 - $m0) as $dr | (if $bq != "CLEAN" then "BLOCK_BOOK" elif ($m1 > 0.8999 and 0.985 > .a1) then "PASS" elif $m1 > 0.8999 then "FAIL_CAP98" else "FAIL_FLOOR" end) as $act | {schema:"cla664.harvest_gate_leg.v1", leg:.l, sport:.s, market:.mk, cls:$cls, game:.g, date:.d, t_screen:.t0, t_submit:.t1, lead_min_submit:((.tip-.t1)/60|round), phase_at_submit:"PREGAME", ask_screen:.a0, bid_screen:.b0, book_screen:$bq0, ask_submit:.a1, bid_submit:.b1, book_submit:$bq, mid_screen:($m0*1000|round/1000), mid_submit:($m1*1000|round/1000), drift:($dr*1000|round/1000), steam:(if -0.0199 > $dr then "AGAINST" elif $dr > 0.0199 then "WITH" else "FLAT" end), requote:((if $dr > 0 then $dr else 0 - $dr end) > 0.0199), news_state:"NOT_EVALUATED", sharp_state:"NOT_EVALUATED", p_leg:($m1*1000|round/1000), floor:0.90, kalshi_eligible:(.s != "ncaab"), ask_screen_pass:(.a0 > 0.8999 and 0.995 > .a0), action:$act, y:.y}' R/CLA-645_scripts/e645.jsonl > S/shadow_gate664_dec03_26.jsonl
```
Check: 32,356 rows.

## F9 shadow summary (`f9_shadow_actions.json`)
```
jq -s -c 'def r3: (. * 1000 | round / 1000); {rows:length, by_action:[group_by([.sport,.action])[] | {s:.[0].sport, act:.[0].action, n:length, hit:(map(.y)|add/length|r3), p_leg:(map(.p_leg)|add/length|r3), ask_submit:(map(.ask_submit)|add/length|r3)}], ask_screen_pass_by_action:[map(select(.ask_screen_pass)) | group_by(.action)[] | {act:.[0].action, n:length, hit:(map(.y)|add/length|r3), ask_screen:(map(.ask_screen)|add/length|r3), p_leg:(map(.p_leg)|add/length|r3)}], requote_share_pass:(map(select(.action == "PASS")) | (map(select(.requote))|length) / length | r3)}' S/shadow_gate664_dec03_26.jsonl > S/f9_shadow_actions.json
```
Check: PASS nba 3566 hit 0.932; requote_share_pass 0.42.

## Port parity notes (Python not executed)
`shadow_row_e645` uses the same thresholds as S1, written as `x > 0.8999`-style comparisons with a 0.0001 slack. The classes are prop/game × side, as in S1. `shadow_row_live` adds phase, news, sharp and quote-age inputs and the `*PROT` 0.96 floor; S1 cannot exercise these. First check once python is allowed: `cmp` the e645 replay output against `shadow_gate664_dec03_26.jsonl` after normalising number formatting (for example with `jq -S -c .`).
