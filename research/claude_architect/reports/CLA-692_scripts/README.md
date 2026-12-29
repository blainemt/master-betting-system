# CLA-692 scripts: walk-forward validation of CLA-649 source-status gates (pass 2)

Every number in the report came from one-line inline `jq` programs (`python3` was refused in this runner). No SQLite database was opened, and no result for a game on or after Dec 27, 2026 was read. `R` = `/workspace/master-betting/research/claude_architect/reports` and `S` = `R/CLA-692_scripts`. Type both in full when pasting, because the runner refuses shell variables.

Inputs: `R/CLA-645_scripts/e645.jsonl` (Dec 3–26 tracked legs), `R/CLA-641_scripts/tl_lead.jsonl` (Dec 1–25 placed ticket-legs with lead), `R/CLA-685_scripts/pl685.jsonl` (placed standard legs with the tracker mid at fill).

## A0 tracked-leg flags → `a692.jsonl`
```
jq -c 'select(.y != null and .d <= "2026-12-26" and .a1 != null and .b1 != null and .a0 != null) | (.l|split(":")|last) as $sd | (if (.mk|test("^player")) then (if $sd=="yes" then "FLOOR_YES" else "NO_CEIL" end) elif .mk=="total" then ("TAIL_TOTAL_"+($sd|ascii_upcase)) elif .mk=="spread" then "SPREAD" else "ML" end) as $cl | {l, s, g, d, y, sd:$sd, cl:$cl, a0, b0, a1, b1, m1:((.a1+.b1)/2), w1:(((.a1-.b1)*100)|round), g3:(((.a1-.b1)>0.0501) or (.b1<0.30)), dr:(((.a1-.a0)*100)|round), g5:((((.a1-.a0)*100)|round) <= -4), age:(if .mg1==null then null else ((.t1-.mg1)/60|round) end), lead1:((.tip-.t1)/60|round), nq:.n, h:(if .d <= "2026-12-14" then "H1" else "H2" end)}' R/CLA-645_scripts/e645.jsonl > S/a692.jsonl
```

## Q1 fixed-rule gate cells → `q1_gate_cells.jsonl`
```
jq -s -c 'def r3: .*1000|round/1000; def se(f): (map(f)|add/length) as $mu | (group_by(.g)|map(map(f-$mu)|add|.*.)|add|sqrt)/length; def st: if length==0 then null else {n:length, gm:(map(.g)|unique|length), hit:(map(.y)|add/length|r3), a:(map(.a1)|add/length|r3), r:(map(.y-.a1)|add/length|r3), se:(se(.y-.a1)|r3), br:(map((.a1-.y)*(.a1-.y))|add/length*10000|round/10000)} end; map(select(.a1>=0.90 and .a1<=0.99)) | map(. + {f_g3:.g3, f_g5:.g5, f_age:((.age // 0) > 360), f_lead:(.lead1 > 180), f_nq:(.nq <= 1), f_any:(.g3 or .g5)}) as $R | ["f_g3","f_g5","f_age","f_lead","f_nq","f_any"][] as $f | (($R|map(. + {cl:"ALL"})) + $R) | group_by(.cl)[] | . as $C | {gate:$f, cl:$C[0].cl, flag:($C|map(select(.[$f]))|st), pass:($C|map(select(.[$f]|not))|st), flagH2:($C|map(select(.[$f] and .h=="H2"))|st)}' S/a692.jsonl > S/q1_gate_cells.jsonl
```

## W1 walk-forward adoption rows → `wf_rows.jsonl`
Expanding window. Test dates are Dec 10 onward. Adopt if training (flag − pass) residual t ≤ −2 with ≥ 30 legs per side and game-clustered SE.
```
jq -s -c 'def se(f): (map(f)|add/length) as $mu | (group_by(.g)|map(map(f-$mu)|add|.*.)|add|sqrt)/length; map(select(.a1>=0.90 and .a1<=0.99)) | map(. + {f_g3:.g3, f_g5:.g5, f_age:((.age // 0) > 360), f_lead:(.lead1 > 180), f_nq:(.nq <= 1), e:(.y-.a1)}) as $R | ($R|map(.d)|unique|map(select(. >= "2026-12-10"))) as $D | ["f_g3","f_g5","f_age","f_lead","f_nq"][] as $f | ($R|map(.cl)|unique)[] as $cl | ($R|map(select(.cl==$cl))) as $C | $D[] as $d | ($C|map(select(.d==$d))) as $te | select(($te|length)>0) | ($C|map(select(.d<$d))) as $tr | ($tr|map(select(.[$f]))) as $tf | ($tr|map(select(.[$f]|not))) as $tp | (if ($tf|length) >= 30 and ($tp|length) >= 30 then ((($tf|map(.e)|add/length) - ($tp|map(.e)|add/length)) as $df | ((($tf|se(.e))*($tf|se(.e)) + ($tp|se(.e))*($tp|se(.e)))|sqrt) as $s | {df:$df, t:(if $s>0 then $df/$s else 0 end)}) else {df:null, t:null} end) as $T | $te[] | {f:$f, cl:$cl, d, g, y, a1, e, fl:.[$f], ad:(($T.t // 0) <= -2), ttr:$T.t}' S/a692.jsonl > S/wf_rows.jsonl
```

## W2 walk-forward summary → `q2_wf_summary.jsonl`
```
jq -s -c 'def r3: .*1000|round/1000; def se(f): if length<2 then 0 else (map(f)|add/length) as $mu | (group_by(.g)|map(map(f-$mu)|add|.*.)|add|sqrt)/length end; def dd($A): ($A|map(select(.fl))) as $F | ($A|map(select(.fl|not))) as $P | if ($F|length)<5 then null else (($F|map(.e)|add/length) - ($P|map(.e)|add/length)) as $df | ((($F|se(.e))*($F|se(.e)) + ($P|se(.e))*($P|se(.e)))|sqrt) as $s | {nf:($F|length), df:($df|r3), t:(if $s>0 then ($df/$s*100|round/100) else null end)} end; def br: map((.a1-.y)*(.a1-.y))|add/length; (. + map(. + {cl:"ALL"})) | group_by([.f,.cl]) | map(. as $A | ($A|map(select((.ad and .fl)|not))) as $K | {f:$A[0].f, cl:$A[0].cl, n:length, dates_adopt:($A|map(select(.ad))|map(.d)|unique|length), dates:($A|map(.d)|unique|length), fixed:dd($A), wf_adopted:dd($A|map(select(.ad))), drop:(length - ($K|length)), hit_all:($A|map(.y)|add/length|r3), hit_kept:($K|map(.y)|add/length|r3), a_all:($A|map(.a1)|add/length|r3), a_kept:($K|map(.a1)|add/length|r3), br_all:($A|br*10000|round/10000), br_kept:($K|br*10000|round/10000)}) | .[]' S/wf_rows.jsonl > S/q2_wf_summary.jsonl
```
Golden: G3 ALL fixed Δ −0.079, t −4.80; WF adopted nf 337, Δ −0.087, t −3.60; G5 ALL fixed +0.003, t +0.29.

## P0 placed panel → `pl692.jsonl`
```
jq -s -c 'def cls: if (.ser|test("PROT")) and .s=="yes" then "PROT_YES" elif (.ser|test("TOTAL")) then "TOTAL_"+(.s|ascii_upcase) elif (.ser|test("SPREAD")) then "SPREAD" elif (.ser|test("GAME")) then "ML" elif .s=="no" then "NO_CEIL" else "YES_PROP" end; map(select(.hit != null and .lead != null and .a != null and .a >= 0.85 and .a <= 0.99 and .d <= "2026-12-26")) | map(. + {c:cls, live:(.lead < 0)}) | group_by(.m + "|" + .s + "|" + (.live|tostring)) | map(.[0] + {nt:length}) | .[] | {m, s, sp, g, d, a, y:.hit, c, live, lead, nt, p96:(.c=="PROT_YES" and .a < 0.96), e:(.hit - .a)}' R/CLA-641_scripts/tl_lead.jsonl > S/pl692.jsonl
```

## P1 placed cells → `q3_placed_cells.jsonl`; P2 phase walk-forward → `q4_placed_phase_wf.json`
P1 groups ask ≥ 0.90 unique legs by class into pre, live, liveH2, preH2, prot_lt96_pre and prot_ge96_pre, using the same `st` as Q1 on fields `a`, `y`, `e`. P2:
```
jq -s -c 'def r3: .*1000|round/1000; def se(f): if length<2 then 0 else (map(f)|add/length) as $mu | (group_by(.g)|map(map(f-$mu)|add|.*.)|add|sqrt)/length end; def dd($F;$P): if ($F|length)<10 or ($P|length)<10 then null else (($F|map(.e)|add/length) - ($P|map(.e)|add/length)) as $df | ((($F|se(.e))*($F|se(.e)) + ($P|se(.e))*($P|se(.e)))|sqrt) as $s | {nf:($F|length), np:($P|length), df:($df|r3), t:(if $s>0 then ($df/$s*100|round/100) else null end)} end; map(select(.a >= 0.90)) as $R | ($R|map(.d)|unique|map(select(. >= "2026-12-08"))) as $D | [ $D[] as $d | ($R|map(select(.d < $d))) as $tr | ($R|map(select(.d == $d))) as $te | dd($tr|map(select(.live)); $tr|map(select(.live|not))) as $T | {d:$d, ttr:($T.t), adopt:((($T.t) // 0) <= -2), te:$te} ] as $W | {dates:($W|map({d, ttr, adopt, nte:(.te|length), nlive:(.te|map(select(.live))|length)})), forward_fixed:dd([$W[].te[]|select(.live)]; [$W[].te[]|select(.live|not)]), forward_adopted:dd([$W[]|select(.adopt)|.te[]|select(.live)]; [$W[]|select(.adopt)|.te[]|select(.live|not)])}' S/pl692.jsonl > S/q4_placed_phase_wf.json
```
Golden: forward_fixed nf 249, np 1,576, Δ −0.034, t −1.62; forward_adopted null.

## E1 equal-count replay (printed, report §4)
Per date, K = the count of legs with a two-sided mid ≥ 0.90. U = top K by ask; B = G3-unflagged, top K by ask; C = the mid-floor set. The program prints n, hit, a1, m1, Brier(mid), 10·ln(hit/ask) and per-class hit. The paired version computes per-date hit rates and reports the mean and SE of C − U and B − U across 22 dates. Golden: C − U +0.006 (SE 0.003, 15 better / 6 worse).

## D1 Dabble-style 16-pick → `q6_dabble16.json`
```
jq -s -c 'def r3: .*1000|round/1000; def pick16(f; ok): map(select(ok)) | group_by(.g) | map(sort_by(-(f))|.[0]) | sort_by(-(f)) | .[0:16]; map(select(.a1 >= 0.80 and .a1 <= 0.99)) | group_by(.d) | map(. as $X | {d:$X[0].d, U:($X|pick16(.a1; .a1 >= 0.80 and .a1 <= 0.97)), B:($X|pick16(.a1; .a1 >= 0.80 and .a1 <= 0.97 and (.g3|not))), C:($X|pick16(.m1; .m1 >= 0.80 and .m1 <= 0.97 and .b1 >= 0.30)), C2:($X|pick16(.m1; .m1 >= 0.80 and .m1 <= 0.97 and (.g3|not)))}) | map(select((.U|length)==16 and (.B|length)==16 and (.C|length)==16 and (.C2|length)==16)) | . as $S | {slates:length, pols:(["U","B","C","C2"] | map(. as $p | {pol:$p, hits:([$S[]|.[$p]|map(.y)|add]|add), legs:(16*($S|length)), mean_p:([$S[]|.[$p][]|(if $p=="U" or $p=="B" then .a1 else .m1 end)]|add/length|r3), mean_m1:([$S[]|.[$p][]|.m1]|add/length|r3), sweeps:([$S[]|.[$p]|map(.y)|add|select(.==16)]|length), le14:([$S[]|.[$p]|map(.y)|add|select(.<=14)]|length), per_slate:[$S[]|.[$p]|map(.y)|add]}))}' S/a692.jsonl > S/q6_dabble16.json
```
Golden: 19 slates; U 288, C 296 of 304; sweeps 7 vs 12.

## C1 calibration bins → `q7_calibration_bins.json`
2¢ bins (`floor(p·50)`) on 0.90 ≤ p < 0.99 for: U by ask, U by mid, C by mid, B by ask, and C in H2 only. ECE = Σ n·|p̄ − hit| / N. Golden: ECE 0.014 / 0.004 / 0.004 / 0.008 / 0.007.

## V2 shadow prototype → `shadow_v2_dec03_26.jsonl`
```
jq -c '((.a1+.b1)/2) as $mid | (.b1 < 0.30) as $os | ((.a1-.b1) > 0.0501) as $wide | (if $os then "BLOCK_ONESIDED" elif $mid < 0.90 then (if .a1 >= 0.90 then "DROP_MID_BELOW_FLOOR" else "BELOW_FLOOR" end) else "PASS" end) as $act | {schema:"cla692.source_status.v2", leg:.l, sport:.s, cls:.cl, game:.g, date:.d, ask:.a1, bid:.b1, width_c:.w1, one_sided:$os, wide:$wide, mid:$mid, leg_p:(if $os then null else $mid end), floor:0.90, floor_basis:"mid", drift_c:.dr, drift_note:(if .dr <= -4 then "REQUOTE_ABSORBED" else null end), tel:{model_age_min:.age, last_quote_lead_min:.lead1, n_quotes:.nq}, action:$act, y:.y}' S/a692.jsonl > S/shadow_v2_dec03_26.jsonl
```
Golden (ask 0.90–0.99): PASS 10,423 at hit 0.939; DROP_MID_BELOW_FLOOR 2,032 at 0.899; BLOCK_ONESIDED 121 at 0.521. `cla692_source_status_v2.py` is an unexecuted Python port of this row function. Its first test should reproduce these counts.
