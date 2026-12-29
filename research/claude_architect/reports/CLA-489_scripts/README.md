# CLA-489 scripts: follow-through on CLA-460 (gap context)

Written Dec 27, 2026, from 11:30 PM PT, by Claude Architect worker 6.

- Every program ran as inline single-line `jq` from `/workspace/master-betting`, with absolute input paths. `L` = `research/claude_architect/reports/CLA-453_scripts/legs453.jsonl`, `T` = `research/claude_architect/reports/CLA-274_scripts/panel_trk26.jsonl`, `F` = `research/claude_architect/reports/CLA-181_scripts/fills_sp.jsonl`, `S` = this folder.
- No SQLite database was opened. Every graded row is from a game dated Dec 26 or earlier. Close quotes are the last tracker row strictly before tip.
- `cla489_followthrough_audit.py` was **not executed** (python3 was unavailable in this runner).

## Outputs and check values

| File | What | Check values |
|---|---|---|
| `close489.jsonl` | Last pre-tip tracker quote per placed leg (`l` = tk:sd) | built from CLA-465 `trk_rows.jsonl` |
| `legs489_close.jsonl` | Placed unique legs with an ask, joined to the close | 2,621 rows; hit 86.5, placement anchor 86.3, close mid 86.0 |
| `shadow_cla489_dec26_legs.jsonl` | Schema `cla489.gap_leg.v2`, Dec 26 | 1,548 rows, 34 tickets, 395 unique; G2 231, G3 88, G4 690, G5 39 (27 unique, 88.9 vs 83.4) |
| `multiple_testing_ledger.jsonl` | 12 tested rules or versions | |

## Shared definitions

- Two-sided: `qc` in TIGHT, WIDE_5_7C, WIDE_BID_BACKED. Anchor `an` = mid if two-sided, else the ask.
- Unique legs: `sort_by(.ts) | unique_by(.tk+"|"+.sd)`.
- Game-clustered z: `(Σ_g Σ(y−p)) / sqrt(Σ_g (Σ(y−p))²)`.
- Straddle (G5 at 80c): `a >= 0.80 and an < 0.80`.

## Programs (verbatim, single line each)

P1 (placement-weighted, non-exclusive, at ask and anchor):
```
jq -s -c 'def r1: (.*10|round/10); def ex: {n:length, miss:(map(select(.y==0))|length), xs_ask:((map(select(.y==0))|length) - (map(1 - .a)|add)|r1), xs_anchor:((map(select(.y==0))|length) - (map(1 - .an)|add)|r1)}; map(select(.a != null)) | map(. + {pm:(.cp // .p_engine), two:(.qc=="TIGHT" or .qc=="WIDE_5_7C" or .qc=="WIDE_BID_BACKED")}) | map(. + {an:(if .two then .mid else .a end), f0:(((.tag // "")|test("^D26_80_(500|1000)X")) and .a < 0.799), f1:(.sport=="ncaab"), f2:(.prot_below_96==true and .sd=="yes"), f3:((.pm - .a) >= 0.0199), f4:(.qc=="WIDE_5_7C" or .qc=="WIDE_BID_BACKED")}) | map(. + {k:([(if .f0 then "F0" else empty end),(if .f1 then "F1" else empty end),(if .f2 then "F2" else empty end),(if .f3 then "F3" else empty end),(if .f4 then "F4" else empty end)]|join("+")|if .=="" then "none" else . end)}) | . as $L | {total:($L|ex), nonexclusive:(["f0","f1","f2","f3","f4"] | map(. as $f | {f:$f} + ($L|map(select(.[$f]))|ex))), combos:($L|group_by(.k)|map({k:.[0].k} + ex)|sort_by(-.n))}' L
```
Check: total 9,481 / 1,374 / +219.0 / +120.7.

P1u (unique legs, clustered z, Brier):
```
jq -s -c 'def r1: (.*10|round/10); def r2: (.*100|round/100); def ex: (group_by(.game)|map(map(.y - .an)|add)) as $g | {n:length, hit:(map(.y)|add/length*100|r1), anchor:(map(.an)|add/length*100|r1), ask:(map(.a)|add/length*100|r1), xs_anchor:((map(select(.y==0))|length) - (map(1 - .an)|add)|r1), z_anchor:((($g|add)/(($g|map(.*.)|add)|sqrt))|r2), brier_anchor:(map((.y - .an)*(.y - .an))|add/length*100000|round/100000), brier_ask:(map((.y - .a)*(.y - .a))|add/length*100000|round/100000)}; map(select(.a != null)) | sort_by(.ts) | unique_by(.tk+"|"+.sd) | map(. + {pm:(.cp // .p_engine), two:(.qc=="TIGHT" or .qc=="WIDE_5_7C" or .qc=="WIDE_BID_BACKED")}) | map(. + {an:(if .two then .mid else .a end), f0:(((.tag // "")|test("^D26_80_(500|1000)X")) and .a < 0.799), f1:(.sport=="ncaab"), f2:(.prot_below_96==true and .sd=="yes"), f3:((.pm - .a) >= 0.0199), f4:(.qc=="WIDE_5_7C" or .qc=="WIDE_BID_BACKED")}) | map(. + {none:((.f0 or .f1 or .f2 or .f3 or .f4)|not), gap:(.f0 or .f1 or .f3)}) | . as $L | {total:($L|ex), fam:(["f0","f1","f2","f3","f4","gap","none"] | map(. as $f | {f:$f} + ($L|map(select(.[$f]))|ex))), gap_not_f2:({f:"gap_not_f2"} + ($L|map(select(.gap and (.f2|not)))|ex)), f2_not_gap:({f:"f2_not_gap"} + ($L|map(select(.f2 and (.gap|not)))|ex))}' L
```
Check: total 4,751, +11.6, z −0.39.

P2 (claim ratio by ticket):
```
jq -s -c 'def r2: (.*100|round/100); map(. + {pm:(.cp // .p_engine), two:(.qc=="TIGHT" or .qc=="WIDE_5_7C" or .qc=="WIDE_BID_BACKED")}) | map(. + {an:(if .a == null then null elif .two then .mid else .a end)}) | group_by(.ticket) | map(select(all(.[]; .y != null))) | map({ticket:.[0].ticket, tag:.[0].tag, d:.[0].d, n:length, priced:(all(.[]; .an != null and .pm != null)), miss:(map(select(.y==0))|length), stake:.[0].stake, payout:.[0].contracts, lr:(if all(.[]; .an != null and .pm != null and .an > 0) then (map((.pm|log) - (.an|log))|add) else null end), xm:(if all(.[]; .an != null) then (map(1 - .an)|add) else null end), pa:(if all(.[]; .an != null) then (map(.an|log)|add|exp) else null end), pmc:(if all(.[]; .pm != null) then (map(.pm|log)|add|exp) else null end)}) | . as $T | {tickets:length, priced:(map(select(.priced))|length), clean:(map(select(.miss==0))|length), by_ratio:(map(select(.priced)) | map(. + {rb:(.lr|exp| if . < 0.67 then "a_lt067" elif . <= 1.5 then "b_067_15" elif . <= 3 then "c_15_3" else "d_gt3" end)}) | group_by(.rb) | map({rb:.[0].rb, tickets:length, legs:(map(.n)|add), miss:(map(.miss)|add), xm_anchor:(map(.xm)|add|r2), miss_per_leg_minus_exp:(((map(.miss)|add) - (map(.xm)|add))/(map(.n)|add)*1000|round/1000), sum_pclean_anchor:(map(.pa)|add|r2), sum_pclean_model:(map(.pmc)|add|r2), clean:(map(select(.miss==0))|length), t_stat:((map(.miss - .xm)) as $e | ($e|add) / (($e|map(.*.)|add)|sqrt) | r2)}))}' L
```

P3 (placed unique legs by anchor bin and half):
```
jq -s -c 'def r1: (.*1000|round/10); def r2: (.*100|round/100); map(select(.a != null)) | sort_by(.ts) | unique_by(.tk+"|"+.sd) | map(. + {two:(.qc=="TIGHT" or .qc=="WIDE_5_7C" or .qc=="WIDE_BID_BACKED")}) | map(. + {an:(if .two then .mid else .a end), h:(if .d < "2026-12-17" then "h1" else "h2" end)}) | map(. + {bin:(.an | if . < 0.80 then "a_lt80" elif . < 0.85 then "b_80_85" elif . < 0.90 then "c_85_90" elif . < 0.95 then "d_90_95" else "e_95p" end)}) | group_by([.h,.bin]) | map((group_by(.game)|map(map(.y - .an)|add)) as $g | {h:.[0].h, bin:.[0].bin, n:length, games:($g|length), hit:(map(.y)|add/length|r1), anchor:(map(.an)|add/length|r1), ask:(map(.a)|add/length|r1), z:((($g|add)/(($g|map(.*.)|add)|sqrt))|r2), brier_anchor:(map((.y - .an)*(.y - .an))|add/length*100000|round/100000)})' L
```

P4 (universe by mid bin, sport, half):
```
jq -s -c 'def r1: (.*1000|round/10); def r2: (.*100|round/100); map(select(.a >= 0.80 and .a <= 0.98 and .y != null and .m != null and .b != null and .b > 0)) | map(. + {h:(if .d < "2026-12-17" then "h1" else "h2" end), bin:(.m | if . < 0.85 then "b_80_85" elif . < 0.90 then "c_85_90" elif . < 0.95 then "d_90_95" else "e_95p" end)}) | group_by([.sp,.h,.bin]) | map((group_by(.g)|map(map(.y - .m)|add)) as $g | {sp:.[0].sp, h:.[0].h, bin:.[0].bin, n:length, hit:(map(.y)|add/length|r1), mid:(map(.m)|add/length|r1), z:((($g|add)/(($g|map(.*.)|add)|sqrt))|r2)})' T
```

P5 (NHL universe by family and week): same `st` with game key `.g` on `T`, grouped by `[.fam,.wk]` with weeks split at Dec 10, 17 and 22.

P7 (near-miss tickets by family):
```
jq -s -c 'def r1: (.*10|round/10); map(. + {pm:(.cp // .p_engine), two:(.qc=="TIGHT" or .qc=="WIDE_5_7C" or .qc=="WIDE_BID_BACKED")}) | map(. + {fam:(if .a == null then "UNPRICED" elif (((.tag // "")|test("^D26_80_(500|1000)X")) and .a < 0.799) then "F0" elif .sport=="ncaab" then "F1" elif (.prot_below_96==true and .sd=="yes") then "F2" elif ((.pm // 0) - .a) >= 0.0199 then "F3" elif (.qc=="WIDE_5_7C" or .qc=="WIDE_BID_BACKED") then "F4" else "F5" end)}) | group_by(.ticket) | map(select(all(.[]; .y != null))) | map({ticket:.[0].ticket, tag:.[0].tag, d:.[0].d, n:length, miss:(map(select(.y==0))|length), stake:.[0].stake, payout:.[0].contracts, mf:(map(select(.y==0)|.fam)), mcls:(map(select(.y==0)|.cls))}) | {tickets:length, stake:(map(.stake)|add|r1), dist:(group_by(if .miss>=4 then 4 else .miss end)|map({miss:(.[0].miss|if .>=4 then "4+" else . end), tickets:length, stake:(map(.stake)|add|r1), payout_if_won:(map(.payout)|add|r1)})), one_miss:(map(select(.miss==1)) | {tickets:length, by_fam:(group_by(.mf[0])|map({fam:.[0].mf[0], tickets:length, stake:(map(.stake)|add|r1), payout:(map(.payout)|add|r1), tags:(map(.tag))})), by_cls:(group_by(.mcls[0])|map({cls:.[0].mcls[0], tickets:length, payout:(map(.payout)|add|r1)}))}), two_miss:(map(select(.miss==2)) | {tickets:length, payout:(map(.payout)|add|r1), fam_pairs:(map(.mf|sort|join("+"))|group_by(.)|map({k:.[0],n:length}))})}' L
```
Trap: `contracts` is the payout if held. Three of the four clean tickets were cashed out early (CLA-465); never book them at that value.

P8 (anchor < 80c breakdown): unique legs, `select(.an < 0.80)`, grouped by class, sport, anchor source and class × half (see report §5.1).

P9 (straddle detail, two-sided unique legs):
```
jq -s -c 'def r1: (.*1000|round/10); def r2: (.*100|round/100); def st: (group_by(.game)|map(map(.y - .mid)|add)) as $g | {n:length, games:($g|length), hit:(map(.y)|add/length|r1), mid:(map(.mid)|add/length|r1), ask:(map(.a)|add/length|r1), bid:(map(.b)|add/length|r1), z_mid:((($g|add)/(($g|map(.*.)|add)|sqrt))|r2), brier_mid:(map((.y - .mid)*(.y - .mid))|add/length*100000|round/100000), brier_ask:(map((.y - .a)*(.y - .a))|add/length*100000|round/100000), brier_bid:(map((.y - .b)*(.y - .b))|add/length*100000|round/100000)}; map(select(.a != null and .mid != null and .b != null and .b > 0)) | sort_by(.ts) | unique_by(.tk+"|"+.sd) | map(select(.qc=="TIGHT" or .qc=="WIDE_5_7C" or .qc=="WIDE_BID_BACKED")) | map(. + {h:(if .d < "2026-12-17" then "h1" else "h2" end), ab:(if .a >= 0.80 and .mid < 0.80 then "straddle" elif .mid < 0.80 then "both_lt80" else "mid_ge80" end)}) | {by_ab:(group_by(.ab)|map({ab:.[0].ab} + st)), straddle_half:(map(select(.ab=="straddle"))|group_by(.h)|map({h:.[0].h} + st)), straddle_qc:(map(select(.ab=="straddle"))|group_by(.qc)|map({qc:.[0].qc} + st)), straddle_cls:(map(select(.ab=="straddle"))|group_by(.cls)|map({cls:.[0].cls} + st)), wide_all_by_qc:(group_by(.qc)|map({qc:.[0].qc} + st))}' L
```
Check: straddle 222 legs, 83 games, hit 72.1, mid 78.7, z −1.84.

P10 (universe by width and straddle):
```
jq -s -c 'def r1: (.*1000|round/10); def r2: (.*100|round/100); def st: (group_by(.g)|map(map(.y - .m)|add)) as $g | {n:length, games:($g|length), hit:(map(.y)|add/length|r1), mid:(map(.m)|add/length|r1), bid:(map(.b)|add/length|r1), ask:(map(.a)|add/length|r1), z_mid:((($g|add)/(($g|map(.*.)|add)|sqrt))|r2), brier_mid:(map((.y - .m)*(.y - .m))|add/length*100000|round/100000), brier_bid:(map((.y - .b)*(.y - .b))|add/length*100000|round/100000), brier_ask:(map((.y - .a)*(.y - .a))|add/length*100000|round/100000)}; map(select(.a >= 0.75 and .a <= 0.98 and .y != null and .m != null and .b != null and .b > 0.30)) | map(. + {wb:(((.a - .b)*100|round) | if . <= 2 then "w0_2" elif . <= 4 then "w3_4" elif . <= 7 then "w5_7" else "w8p" end), h:(if .d < "2026-12-17" then "h1" else "h2" end), straddle:(.a >= 0.80 and .m < 0.80)}) | {by_width:(group_by(.wb)|map({wb:.[0].wb} + st)), by_sp_width:(group_by([.sp,.wb])|map({sp:.[0].sp, wb:.[0].wb} + st)), width_half:(map(select(.wb >= "w5"))|group_by([.wb,.h])|map({wb:.[0].wb,h:.[0].h} + st)), straddle:(map(select(.straddle))|st), straddle_by_sp:(map(select(.straddle))|group_by(.sp)|map({sp:.[0].sp} + st))}' T
```

P11 (ticket counterfactuals, rules R6 and R9–R14):
```
jq -s -c 'def r1: (.*1000|round/10); def r2: (.*100|round/100); map(select(.a != null)) | map(. + {pm:(.cp // .p_engine), two:(.qc=="TIGHT" or .qc=="WIDE_5_7C" or .qc=="WIDE_BID_BACKED")}) | map(. + {an:(if .two then .mid else .a end), fl:([(.tag // "") | capture("_(?<f>[789][05])(_|X|$)") | .f | tonumber / 100] | first)}) | map(. + {R6:(.prot_below_96 == true and .sd=="yes"), R9:(.an < 0.80), R10:(.a >= 0.80 and .an < 0.80), R11:((.fl != null) and (.an < .fl - 0.001)), R12:((.fl != null) and (.a < .fl - 0.001))}) | map(. + {R13:(.R6 or .R10), R14:(.R6 or .R9)}) | . as $L | ["R6","R9","R10","R11","R12","R13","R14"] | map(. as $r | ($L | map(select(.[$r]))) as $D | ($D | sort_by(.ts) | unique_by(.tk+"|"+.sd)) as $U | ($L | group_by(.ticket)) as $T | ($U|group_by(.game)|map(map(.y - .an)|add)) as $g | {rule:$r, placements:($D|length), uniq:($U|length), uniq_hit:(if ($U|length)>0 then ($U|map(.y)|add/length|r1) else null end), uniq_anchor:(if ($U|length)>0 then ($U|map(.an)|add/length|r1) else null end), z_anchor:(if ($U|length)>0 then (($g|add)/(($g|map(.*.)|add)|sqrt))|r2 else null end), uniq_miss:($U|map(select(.y==0))|length), uniq_win_lost:($U|map(select(.y==1))|length), tix_touched:($T|map(select(any(.[]; .[$r])))|length), rescued:($T|map(select(any(.[]; .y==0) and all(.[]; (.y==1) or .[$r])))|length), rescued_mult_left:($T|map(select(any(.[]; .y==0) and all(.[]; (.y==1) or .[$r]))) | map(map(select(.[$r]|not)) | map(-(.a|log))|add // 0 | exp | . * 10 | round / 10)), exp_clean_anchor_before:($T|map(map(.an|log)|add|exp)|add|r2), exp_clean_anchor_after:($T|map(map(select(.[$r]|not)|.an|log)|add // 0|exp)|add|r2), one_miss_after:($T|map(select((map(select((.y==0) and (.[$r]|not)))|length)==1))|length)})' L
```
Note: the `group_by(.ticket)` here spans legs with an ask only (tickets with unpriced legs are partly represented), as in CLA-460 pass B.

P12 (close extract, join and comparison):
```
jq -s -c 'map(select(.tip != null and .t != null and .a != null and .b != null and (.t[0:19] < .tip[0:19]) and (.t[19:] == .tip[19:]))) | group_by(.l) | map(max_by(.t) | {l, ct:.t, tip, ca:.a, cb:.b}) | .[]' research/claude_architect/reports/CLA-465_scripts/trk_rows.jsonl > S/close489.jsonl
cat S/close489.jsonl L | jq -c -n 'reduce inputs as $r ({C:{}, L:[]}; if ($r|has("ct")) then .C[$r.l] = $r else .L += [$r] end) | .C as $C | .L | map(select(.a != null)) | sort_by(.ts) | unique_by(.tk+"|"+.sd) | map(. + {c:$C[.tk+":"+.sd]}) | map(select(.c != null and .c.cb > 0)) | map(. + {two:(.qc=="TIGHT" or .qc=="WIDE_5_7C" or .qc=="WIDE_BID_BACKED"), cm:((.c.ca + .c.cb)/2), cw:((.c.ca - .c.cb)*100|round)}) | map(. + {an:(if .two then .mid else .a end)}) | map({tk, sd, d, game, sport, cls, qc, tag, y, a, b, mid, an, two, cp, mp, p_engine, prot_below_96, ca:.c.ca, cb:.c.cb, cm, cw, ct:.c.ct, tip:.c.tip, ts}) | .[]' > S/legs489_close.jsonl
```
The comparison program is the `st` with `z_place` and `z_close` in report §5.3. Trap: guard empty groups with `if length == 0 then {n:0} else … end`. Protected markets are not in the tracker, so `prot96` is empty.

P13 (straddle by date):
```
jq -s -c 'def r1: (.*1000|round/10); map(select(.a != null)) | sort_by(.ts) | unique_by(.tk+"|"+.sd) | map(. + {two:(.qc=="TIGHT" or .qc=="WIDE_5_7C" or .qc=="WIDE_BID_BACKED")}) | map(. + {an:(if .two then .mid else .a end)}) | map(select(.a >= 0.80 and .an < 0.80)) | (group_by(.d)|map({d:.[0].d, n:length, hit:(map(.y)|add/length|r1), anchor:(map(.an)|add/length|r1), diff:((map(.y - .an)|add)*10|round/10)})) as $D | {by_date:$D, dates:($D|length), dates_neg:($D|map(select(.diff < 0))|length), date_t:(($D|map(.diff/.n)) as $x | ($x|length) as $k | ($x|add/$k) as $mu | {mean_pp:($mu*1000|round/10), se_pp:((($x|map((. - $mu)*(. - $mu))|add)/($k-1)/$k|sqrt)*1000|round/10)})}' L
```
Check: 13 dates, 10 negative, mean −5.8 pp, SE 2.3. Trap: `(...)*10|round/10` inside an object value needs its own parentheses.

P14 (RFQ residual cells, date-clustered):
```
jq -s -c 'def r3: (.*1000|round/1000); def cell: (group_by(.date)|map(map(.res)|add/length)) as $dm | ($dm|length) as $D | ($dm|add/$D) as $mu | {n:length, dates:$D, mean:(map(.res)|add/length|r3), date_mean:($mu|r3), date_se:(if $D>1 then (($dm|map((. - $mu)*(. - $mu))|add)/($D-1)/$D|sqrt|r3) else null end)}; map(select(.date >= "2026-12-01" and .P != null and .A != null and .A > 0)) | map(. + {fair:(1/.A)}) | map(. + {res:(if .fair < 25 then .lm else .lm - (-0.541 + 0.203*(.fair|log)) end), single:(.nsp==1), stack:(.lpg > 6), pb:(if .prot == 0 then "p0" elif .prot < 0.5 then "plow" else "phigh" end), nb:(if .n <= 12 then "n_le12" elif .n <= 24 then "n13_24" else "n25p" end), fb:(if .fair < 25 then "f_lt25" elif .fair < 100 then "f25_99" elif .fair < 400 then "f100_399" else "f400p" end)}) | map(select(.fair >= 25)) | {all:cell, single_vs:(group_by(.single)|map({single:.[0].single} + cell)), single_by_sps:(map(select(.single))|group_by(.sps)|map({sps:.[0].sps} + cell)), single_by_prot:(group_by([.single,.pb])|map({single:.[0].single, pb:.[0].pb} + cell)), single_by_n:(group_by([.single,.nb])|map({single:.[0].single, nb:.[0].nb} + cell)), single_by_fair:(group_by([.single,.fb])|map({single:.[0].single, fb:.[0].fb} + cell)), single_by_stack:(group_by([.single,.stack])|map({single:.[0].single, stack:.[0].stack} + cell)), single_dates:(map(select(.single))|group_by(.date)|map({d:.[0].date, n:length, m:(map(.res)|add/length|r3)}))}' F
```
Fair needed for a posted target T: `F = (T / exp(0.541 + c))^(1/0.797)`, c = single-sport credit (0.25 conservative, 0.33 contrast).

P15 (Dabble model vs anchor):
```
jq -s -c 'def r1: (.*1000|round/10); def st: {n:length, slates:(map(.slate)|unique|length), hit:(map(.y)|add/length|r1), model:(map(.p_model)|add/length|r1), anchor:(map(.p_anchor // .p_model)|add/length|r1), brier_model:(map((.y - .p_model)*(.y - .p_model))|add/length*100000|round/100000), brier_anchor:(map((.y - (.p_anchor // .p_model))*(.y - (.p_anchor // .p_model)))|add/length*100000|round/100000)}; map(select(.y != null and .p_model != null)) | {all:st, n_priced:(map(select(.p_anchor != null))|length), slate_range:([map(.slate)|min, max]), by_sport:(group_by(.sport)|map({sp:.[0].sport} + st)), priced_by_gap:(map(select(.p_anchor != null)) | map(. + {gb:((.p_model - .p_anchor)*100 | if . <= -2 then "a_le_m2" elif . < 2 then "b_agree" elif . < 5 then "c_2_5" else "d_5p" end)}) | group_by(.gb) | map({gb:.[0].gb} + st)), model_80p:(map(select(.p_model >= 0.80))|st), model_80p_priced:(map(select(.p_model >= 0.80 and .p_anchor != null))|st)}' research/claude_architect/reports/CLA-274_scripts/dabble_gap_legs_graded.jsonl
```
Note: the "all" and by-sport anchor columns fall back to the model on unpriced legs; use the priced rows for anchor claims.

Shadow file:
```
jq -s -c 'map(select(.d == "2026-12-26" and .a != null)) | map(. + {pm:(.cp // .p_engine), two:(.qc=="TIGHT" or .qc=="WIDE_5_7C" or .qc=="WIDE_BID_BACKED")}) | map(. + {p_anchor:(if .two then .mid else .a end), fl:([(.tag // "") | capture("_(?<f>[789][05])(_|X|$)") | .f | tonumber / 100] | first)}) | map(. + {floor_eff:(if .fl != null then .fl else 0.80 end)}) | map({schema:"cla489.gap_leg.v2", d, ticket, tag, tk, sd, sport, cls, qc, ask:.a, bid:.b, mid, width_c:(if .b != null then ((.a - .b)*100|round) else null end), p_model:.pm, p_anchor, anchor_src:(if .two then "mid" else "ask" end), floor_eff, G2_model_over_2c:((.pm - .p_anchor) >= 0.0199), G3_floor_on_proxy:(.a < .floor_eff - 0.001), G5_floor_on_anchor:((.a >= .floor_eff - 0.001) and (.p_anchor < .floor_eff - 0.001)), G4_prot_lt96_ref:((.prot_below_96 == true) and (.sd=="yes")), y}) | .[]' L > S/shadow_cla489_dec26_legs.jsonl
```
Trap: G3 here uses the 0.80 default on untagged tickets, so it counts 88 rows against CLA-460's 48. Production G3 must use the floor Blaine actually requested.

## Runner traps seen this session

- `cd …;` chains and `2>&1` were refused; run single commands with absolute paths.
- jq `--argjson` was refused inside a compound command; bind with `. as $L` instead.
