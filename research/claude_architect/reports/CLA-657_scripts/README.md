# CLA-657 scripts (inline jq; python3 refused in this runner)

Report: `../cla-657_live_and_sharp_market_integration_d_picks_site_features_bett.md`. Research only. No SQLite opened, no RFQ, no order, no Dec 27+ result read (outcomes come from CLA-645 `e645.jsonl`, CLA-283 `cards_v2.jsonl`, CLA-193 `placed_lights.jsonl` and CLA-644 `j644.jsonl`, all ending Dec 26).

`R` = `/workspace/master-betting/research/claude_architect/reports`, `S` = `R/CLA-657_scripts`. Type paths in full when pasting (the runner refuses shell variables). Every program is one line.

| File | Rows | What |
|---|---:|---|
| `j657a.jsonl` | 14,186 | e645 row (first/last pre-tip ask, bid, cal_p, model_p, y) + CLA-283 card fields (cls, light, grade, l5/l10/l20, stat, thr, unit, mp) + CLA-193 status `st`. NBA, Dec 3–26 |
| `j657b.jsonl` | 2,116 | CLA-644 j644 placed NBA leg (a, y, inp, hz, fm/hm/lm) + CLA-193 placed lights (pcls, h5/n5/h10/n10/h20/n20, cp). Dec 1–25 |
| `p1 … p8 *.json` | — | Result tables cited in the report |
| `cla657_pick_card_live.py` | — | Gate prototype, not executed |

## J1 join (j657a)
```
cat R/CLA-283_scripts/cards_v2.jsonl R/CLA-193_scripts/nba_lights.jsonl R/CLA-645_scripts/e645.jsonl | jq -n -c 'reduce inputs as $r ({C:{}, S:{}, E:[]}; if ($r|has("schema")) then (if $r.sport == "nba" then .C[$r.leg] = {cls:$r.cls, light:$r.light, grade:$r.grade, l5:$r.l5, l10:$r.l10, l20:$r.l20, stat:$r.stat, thr:$r.thr, unit:$r.unit, mp:$r.model_p} else . end) elif ($r|has("t0")) then .E += [$r] elif ($r|has("h5")) then .S[$r.l] = {st:$r.st, pl:$r.pl} else . end) | . as $A | $A.E[] | select($A.C[.l] != null) | . + $A.C[.l] + {st:($A.S[.l].st)}' > S/j657a.jsonl
```

## J2 join (j657b)
```
cat R/CLA-193_scripts/placed_lights.jsonl R/CLA-644_scripts/j644.jsonl | jq -n -c 'reduce inputs as $r ({L:{}, J:[]}; if ($r|has("h5")) then .L[$r.k] = $r elif ($r|has("n_own")) then .J += [$r] else . end) | . as $A | $A.J[] | select(.sp == "nba") | ("\(.t)|\(.sd)") as $k | select($A.L[$k] != null) | . + {pcls:$A.L[$k].cls, h5:$A.L[$k].h5, n5:$A.L[$k].n5, h10:$A.L[$k].h10, n10:$A.L[$k].n10, h20:$A.L[$k].h20, n20:$A.L[$k].n20, cp:$A.L[$k].cp}' > S/j657b.jsonl
```
Check: 2,116 rows; 1,963 stamped; NO 1,097, PROT_YES 346, STD_YES 673; `lm` present on NO 431 and STD_YES 205 at 90–99c, never on PROT_YES.

Shared helpers used below (inline in each program): `r3` rounds to 3 dp; `cell(f)` returns n, games, hit, mean residual `y − f`, and game-clustered SE `sqrt(Σ_g (Σ (y − f − r̄))²)/n`.

## P1 light / grade × steam (`p1_light_grade_by_steam.json`)
```
jq -s -c 'def r3: (. * 1000 | round / 1000); def cell(f): (map(.y - f) | add / length) as $r | {n:length, g:(map(.g)|unique|length), hit:(map(.y)|add/length|r3), r:($r|r3), se:(((group_by(.g)|map((map(.y - f - $r)|add) as $s | $s*$s)|add)|sqrt)/length|r3)}; map(. + {m0:((.a0+.b0)/2), m1:((.a1+.b1)/2), ok0:((.a0-.b0) < 0.0501 and .b0 > 0.299), ok1:((.a1-.b1) < 0.0501 and .b1 > 0.299)} | . + {dr:(.m1 - .m0)} | . + {db:(if .dr < -0.0199 then "against" elif .dr > 0.0199 then "with" else "flat" end), lt:(.light // "none")}) as $A | {last90: ($A | map(select(.ok1 and .m1 > 0.8999 and 0.995 > .a1)) | [group_by([.lt,.db])[] | {lt:.[0].lt, db:.[0].db} + cell(.m1)] ), last90_light: ($A | map(select(.ok1 and .m1 > 0.8999 and 0.995 > .a1)) | [group_by(.lt)[] | {lt:.[0].lt} + cell(.m1)]), first90: ($A | map(select(.ok0 and .m0 > 0.8999 and 0.995 > .a0)) | [group_by([.lt,.db])[] | {lt:.[0].lt, db:.[0].db, m1ok:(map(select(.ok1))|length)} + cell(.a0) + {vs_m1:(map(select(.ok1))|map(.y - .m1)|add/length|r3)}]), grade_last90: ($A | map(select(.ok1 and .m1 > 0.8999 and 0.995 > .a1)) | [group_by([.grade,.db])[] | {gr:.[0].grade, db:.[0].db} + cell(.m1)])}' S/j657a.jsonl > S/p1_light_grade_by_steam.json
```
Check: last90_light green n 1,309 hit 0.943 r +0.004 se 0.007.

## P2 walk-forward shrunk cell offsets (`p2_wf_cells.json`)
```
jq -s -c 'def r4: (. * 10000 | round / 10000); map(. + {m0:((.a0+.b0)/2), m1:((.a1+.b1)/2), ok0:((.a0-.b0) < 0.0501 and .b0 > 0.299), ok1:((.a1-.b1) < 0.0501 and .b1 > 0.299)} | . + {lt:(.light // "none"), db:(if (.m1 - .m0) < -0.0199 then "A" elif (.m1 - .m0) > 0.0199 then "W" else "F" end)}) | map(select(.ok1 and .m1 > 0.8499 and 0.995 > .a1)) | . as $R | ($R|map(.d)|unique) as $D | [ ("light","light_steam","grade_steam") as $f | [ $D[5:][] as $d | ($R|map(select(.d < $d))) as $tr | ($tr | group_by(if $f == "light" then .lt elif $f == "light_steam" then [.lt,.db] else [.grade,.db] end) | map({k:(if $f == "light" then .[0].lt elif $f == "light_steam" then [.[0].lt,.[0].db] else [.[0].grade,.[0].db] end), o:((map(.y - .m1)|add) / (length + 200))}) | map({key:(.k|tojson), value:.o}) | from_entries) as $T | $R[] | select(.d == $d) | ((if $f == "light" then .lt elif $f == "light_steam" then [.lt,.db] else [.grade,.db] end)|tojson) as $k | (.m1 + ($T[$k] // 0)) as $p | {d, g, bm:((.m1 - .y)*(.m1 - .y)), bf:(($p - .y)*($p - .y))} ] | . as $X | (map(.bf - .bm)|add/length) as $md | {f:$f, n:length, dates:(map(.d)|unique|length), brier_mid:(map(.bm)|add/length|r4), brier_feat:(map(.bf)|add/length|r4), dbrier_x1e4:(($md*10000)|round), se_x1e4:(((group_by(.g)|map((map(.bf - .bm - $md)|add) as $s | $s*$s)|add)|sqrt)/length*10000|round)} ]' S/j657a.jsonl > S/p2_wf_cells.json
```
Check: n 5,270, 13 dates, brier_mid 0.0794, all three dbrier +1 (SE 1).

## P3 status and no-history (`p3_status_none_light.json`)
```
jq -s -c 'def r3: (. * 1000 | round / 1000); def cell(f): (map(.y - f) | add / length) as $r | {n:length, g:(map(.g)|unique|length), hit:(map(.y)|add/length|r3), r:($r|r3), se:(((group_by(.g)|map((map(.y - f - $r)|add) as $s | $s*$s)|add)|sqrt)/length|r3)}; map(. + {m0:((.a0+.b0)/2), m1:((.a1+.b1)/2), ok0:((.a0-.b0) < 0.0501 and .b0 > 0.299), ok1:((.a1-.b1) < 0.0501 and .b1 > 0.299)} | . + {lt:(.light // "none"), lst:(if .st == null then "na" elif .st == "Not listed" then "clear" else "listed" end)}) as $A | {st_values:($A|group_by(.st)|map([.[0].st,length])), status_light: ($A | map(select(.ok1 and .m1 > 0.8499 and 0.995 > .a1)) | [group_by([.lst,.lt])[] | {lst:.[0].lst, lt:.[0].lt} + cell(.m1)]), status_cls: ($A | map(select(.ok1 and .m1 > 0.8499 and 0.995 > .a1)) | [group_by([.lst,.cls])[] | {lst:.[0].lst, cls:.[0].cls} + cell(.m1)]), none_light: ($A | map(select(.ok1 and .m1 > 0.8499 and 0.995 > .a1)) | [group_by([(.d > "2026-12-15"), .lt == "none", .cls])[] | {late:(.[0].d > "2026-12-15"), none:(.[0].lt == "none"), cls:.[0].cls} + cell(.m1)])}' S/j657a.jsonl > S/p3_status_none_light.json
```

## P4 in-game green split (`p4_ingame_green_split.json`)
```
jq -s -c 'def r3: (. * 1000 | round / 1000); def lt: (if (.n5 == 0 or .n20 == 0) then "none" elif (.h5 == 5 and .h10 == 10 and (.h20/.n20) > 0.9499) then "green" elif (.h10 < 9 or .h5 < 4) then "red" else "yellow" end); def cell(f): (map(.y - f) | add / length) as $r | {n:length, g:(map(.gk)|unique|length), dts:(map(.d)|unique|length), hit:(map(.y)|add/length|r3), a:(map(.a)|add/length|r3), r:($r|r3), se:(((group_by(.gk)|map((map(.y - f - $r)|add) as $s | $s*$s)|add)|sqrt)/length|r3)}; map(select(.inp and .hz < 0 and .a > 0.8999 and 0.995 > .a) | . + {lt:lt, gy:(if lt == "green" then "green" else "notgreen" end)}) as $A | {by_half: [$A | group_by([(.d > "2026-12-15"), .gy])[] | {late:(.[0].d > "2026-12-15"), gy:.[0].gy} + cell(.a)], by_cls: [$A | group_by([.pcls, .gy])[] | {cls:.[0].pcls, gy:.[0].gy} + cell(.a)], by_min: [$A | group_by([(.hz > -30), .gy])[] | {first30:(.[0].hz > -30), gy:.[0].gy} + cell(.a)], diff: ([$A | group_by(.gy)[] | cell(.a)] | {d:((.[0].r - .[1].r)|r3), se:((.[0].se*.[0].se + .[1].se*.[1].se)|sqrt|r3)})}' S/j657b.jsonl > S/p4_ingame_green_split.json
```
Check: diff +0.065, se 0.041.

## P4b / P4c walk-forward in-game offsets (`p4b_wf_ingame_green.json`, `p4c_wf_ingame_pooled.json`)
```
jq -s -c 'def lt: (if (.n5 == 0 or .n20 == 0) then "none" elif (.h5 == 5 and .h10 == 10 and (.h20/.n20) > 0.9499) then "green" elif (.h10 < 9 or .h5 < 4) then "red" else "yellow" end); map(select(.inp and .hz < 0 and .a > 0.8999 and 0.995 > .a) | . + {gr:(if lt == "green" then 1 else 0 end)}) | sort_by(.d) | . as $R | ($R|map(.d)|unique) as $D | [ $D[3:][] as $d | ($R|map(select(.d < $d))) as $tr | ($tr|map(select(.gr == 1))) as $g1 | ($tr|map(select(.gr == 0))) as $g0 | (if ($g1|length) > 0 then (($g1|map(.y - .a)|add)/(($g1|length)+50)) else 0 end) as $o1 | (if ($g0|length) > 0 then (($g0|map(.y - .a)|add)/(($g0|length)+50)) else 0 end) as $o0 | $R[] | select(.d == $d) | (.a + (if .gr == 1 then $o1 else $o0 end)) as $p | {d, gk, ba:((.a - .y)*(.a - .y)), bf:(($p - .y)*($p - .y))} ] | (map(.bf - .ba)|add/length) as $md | {n:length, dates:(map(.d)|unique|length), brier_ask:(map(.ba)|add/length), brier_wf:(map(.bf)|add/length), d_x1e4:(($md*10000)|round), se_x1e4:(((group_by(.gk)|map((map(.bf - .ba - $md)|add) as $s | $s*$s)|add)|sqrt)/length*10000|round)}' S/j657b.jsonl > S/p4b_wf_ingame_green.json
```
P4c is the same with one pooled offset `(($tr|map(.y - .a)|add)/(($tr|length)+50))` and no light. Check: P4b −26 (SE 15), P4c −19 (SE 13), n 94, 6 dates.

## P5 placed phase × light × class (`p5_placed_phase_light.json`)
```
jq -s -c 'def r3: (. * 1000 | round / 1000); def lt: (if (.n5 == 0 or .n20 == 0) then "none" elif (.h5 == 5 and .h10 == 10 and (.h20/.n20) > 0.9499) then "green" elif (.h10 < 9 or .h5 < 4) then "red" else "yellow" end); def cell(f): (map(.y - f) | add / length) as $r | {n:length, g:(map(.gk)|unique|length), hit:(map(.y)|add/length|r3), a:(map(.a)|add/length|r3), r:($r|r3), se:(((group_by(.gk)|map((map(.y - f - $r)|add) as $s | $s*$s)|add)|sqrt)/length|r3)}; map(. + {ph:(if (.inp|not) then "unstamped" elif .hz < 0 then "ingame" else "pregame" end), lt:lt}) | map(select(.a > 0.8999 and 0.995 > .a)) as $A | {by_phase_light: [$A | group_by([.ph,.lt])[] | {ph:.[0].ph, lt:.[0].lt} + cell(.a)], by_phase_cls: [$A | group_by([.ph,.pcls])[] | {ph:.[0].ph, cls:.[0].pcls} + cell(.a)], prot_phase_light: [$A | map(select(.pcls == "PROT_YES")) | group_by([.ph,.lt])[] | {ph:.[0].ph, lt:.[0].lt} + cell(.a)], ingame_vs_lm: [$A | map(select(.ph == "ingame" and .lm != null)) | group_by(.lt)[] | {lt:.[0].lt} + cell(.lm) + {lm:(map(.lm)|add/length|r3)}], lm_by_cls: ($A | map(select(.lm != null)) | group_by(.pcls) | map([.[0].pcls, length]))}' S/j657b.jsonl > S/p5_placed_phase_light.json
```

## P6 sixteen-pick replay (`p6_sixteen_variants.json`)
```
jq -s -c 'def pick(k): sort_by(k) | reverse | reduce .[] as $x ({out:[], pl:{}, gm:{}}; if (.out|length) > 15 then . elif (.pl[$x.unit] != null) then . elif ((.gm[$x.g] // 0) > 2) then . else .out += [$x] | .pl[$x.unit] = 1 | .gm[$x.g] = ((.gm[$x.g] // 0) + 1) end) | .out; map(. + {m0:((.a0+.b0)/2), m1:((.a1+.b1)/2), ok0:((.a0-.b0) < 0.0501 and .b0 > 0.299), ok1:((.a1-.b1) < 0.0501 and .b1 > 0.299)} | . + {lt:(.light // "none"), ag:((.m1 - .m0) < -0.0199)}) | map(select(.ok1 and .m1 > 0.7999 and 0.9701 > .m1 and .unit != null)) | group_by(.d) | map(select(length > 40)) | map(. as $S | ($S|pick(.m1)) as $a | ($S|map(select(.lt != "none" and (.ag|not)))|pick(.m1)) as $b | ($S|pick(.m1 + (if .lt == "green" then 0.01 else 0 end))) as $c | ($S|map(select(.ok0))|pick(.m0)) as $f | {d:$S[0].d, na:($a|length), ha:($a|map(.y)|add), ea:($a|map(.m1)|add), hb:($b|map(.y)|add), eb:($b|map(.m1)|add), hc:($c|map(.y)|add), ec:($c|map(.m1)|add), hf:($f|map(.y)|add), ef:($f|map(.m0)|add), a16:(if ($a|map(.y)|add) == 16 then 1 else 0 end), b16:(if ($b|map(.y)|add) == 16 then 1 else 0 end), c16:(if ($c|map(.y)|add) == 16 then 1 else 0 end), f16:(if ($f|map(.y)|add) == 16 then 1 else 0 end)}) | {dates:length, full16:(map(select(.na == 16))|length), mid_last:{hits:(map(.ha)|add), exp:(map(.ea)|add), all16:(map(.a16)|add)}, mid_last_excl_none_against:{hits:(map(.hb)|add), exp:(map(.eb)|add), all16:(map(.b16)|add)}, mid_last_green_bonus:{hits:(map(.hc)|add), exp:(map(.ec)|add), all16:(map(.c16)|add)}, mid_first_stale:{hits:(map(.hf)|add), exp:(map(.ef)|add), all16:(map(.f16)|add)}, rows:map([.d,.na,.ha,.hb,.hc,.hf])}' S/j657a.jsonl > S/p6_sixteen_variants.json
```
Note: the stale-mid arm (`$f`) is graded on the same legs but ranked on m0; it is not re-filtered on m1.

## P7 stale fair / worst price (`p7_stale_worst_price.json`)
```
jq -s -c 'def r3: (. * 1000 | round / 1000); def cell(f): (map(.y - f) | add / length) as $r | {n:length, g:(map(.g)|unique|length), hit:(map(.y)|add/length|r3), r:($r|r3), se:(((group_by(.g)|map((map(.y - f - $r)|add) as $s | $s*$s)|add)|sqrt)/length|r3)}; map(. + {m0:((.a0+.b0)/2), m1:((.a1+.b1)/2), ok0:((.a0-.b0) < 0.0501 and .b0 > 0.299), ok1:((.a1-.b1) < 0.0501 and .b1 > 0.299)}) | map(select(.ok0 and .m0 > 0.8999 and 0.995 > .a0)) | map(. + {fair0:((.m0*100)|round), wst0:(((.m0*100)|round) - 1), a1c:(if .a1 == null then null else ((.a1*100)|round) end), fair1:(if .ok1 then ((.m1*100)|round) else null end)}) | map(. + {stale_dec:(if (.ok1|not) then "NO_BOOK" elif (.a1c > .wst0) then "ABOVE_WORST" elif (.wst0 - .a1c) > 1 then "DISCOUNT_2C_PLUS" else "WITHIN" end)}) | . as $A | {n:length, by_dec: [group_by(.stale_dec)[] | {dec:.[0].stale_dec, share:(length / ($A|length)|r3), fair0:(map(.m0)|add/length|r3), a1:(map(.a1)|add/length|r3)} + cell(.m0) + {vs_m1:(map(select(.ok1)) | if length > 0 then (map(.y - .m1)|add/length|r3) else null end), m1:(map(select(.ok1)) | if length > 0 then (map(.m1)|add/length|r3) else null end), fresh_rejects:(map(select(.ok1 and .m1 < 0.8999))|length)}], disc_true_drop: [map(select(.stale_dec == "DISCOUNT_2C_PLUS")) | group_by(.m1 > 0.8999)[] | {fresh_pass:(.[0].m1 > 0.8999)} + cell(.m0)]}' S/j657a.jsonl > S/p7_stale_worst_price.json
```
Check: n 2,864; DISCOUNT_2C_PLUS n 67, hit 0.836, r −0.089, SE 0.055, vs_m1 −0.038, 53 fresh rejects.

## P8 calibration and Brier (`p8_calibration_card_p.json`)
```
jq -s -c 'def r3: (. * 1000 | round / 1000); map(. + {m0:((.a0+.b0)/2), m1:((.a1+.b1)/2), ok0:((.a0-.b0) < 0.0501 and .b0 > 0.299), ok1:((.a1-.b1) < 0.0501 and .b1 > 0.299)}) | map(select(.ok0 and .ok1 and .m1 > 0.7999 and 0.995 > .a1)) | . as $R | {n:length, games:(map(.g)|unique|length), dates:(map(.d)|unique|length), brier_m1:(map((.m1 - .y)*(.m1 - .y))|add/length*100000|round/100000), brier_m0:(map((.m0 - .y)*(.m0 - .y))|add/length*100000|round/100000), brier_a1:(map((.a1 - .y)*(.a1 - .y))|add/length*100000|round/100000), brier_model:(map(select(.c1 != null)) | map((.c1 - .y)*(.c1 - .y))|add/length*100000|round/100000), cal_m1:[group_by((.m1*50|floor)/50)[] | {bin:((.[0].m1*50|floor)/50), n:length, p:(map(.m1)|add/length|r3), hit:(map(.y)|add/length|r3)}], cal_m0_on_same:[group_by((.m0*50|floor)/50)[] | select(length > 30) | {bin:((.[0].m0*50|floor)/50), n:length, p:(map(.m0)|add/length|r3), hit:(map(.y)|add/length|r3)}]}' S/j657a.jsonl > S/p8_calibration_card_p.json
```
Check: n 7,022; Brier m1 0.1008, m0 0.10091, a1 0.10092, model 0.10079.
