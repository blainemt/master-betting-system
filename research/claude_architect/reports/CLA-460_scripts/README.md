# CLA-460 scripts: gap-context failure-mode and post-mortem review

Written Dec 27, 2026, 10:52–11:20 PM PT, by Claude Architect worker 2.

- Every program ran as inline single-line `jq` from `/workspace/master-betting`. `python3 -c` needed approval, so `cla460_gap_audit.py` was **not executed**; it is a port of pass K and pass N plus the pass J fit.
- No SQLite database was opened. No Dec 27+ results were used: every input is graded on `d <= 2026-12-26` (legs453 ends Dec 26; panel_trk26 ends Dec 26; fills_sp ends Dec 26).
- Inputs (all built by earlier briefs, read-only here):
  - `../CLA-453_scripts/legs453.jsonl` — 10,953 graded placed legs, Dec 3–26, with placement ask/bid/mid, `mp` (raw model_p, Dec 3–16 only), `cp` (cal_p, often clipped to the ask), `p_engine` (never above the ask), quote class `qc`.
  - `../CLA-274_scripts/panel_trk26.jsonl` — 26,977 graded tracker legs Dec 3–26 (NBA, NCAAB, NHL) with ask `a`, bid `b`, mid `m`, cal `c`, result `y`, game `g`.
  - `../CLA-181_scripts/fills_sp.jsonl` — 227 priced combo fills (223 in December) with price `P`, product of asks `A`, `lm = ln(P/A)`, legs `n`, sports `nsp`, legs per game `lpg`.

## Outputs and check values

| File | What | Check values |
|---|---|---|
| `pA_gap_bands.json` | Unique placed legs by (cal_p // p_engine) − ask band, all and by sport; NCAAB model 0.90+ | all bands n 778 / 3,634 / 204 / 135; NCAAB 0.90+ 153 legs hit 87.6 vs ask 92.0 vs model 93.4 |
| `pB_rule_counterfactuals.json` | Rules R1–R8 (drop legs) on 232 tickets | R1 rescued 4; R6 26; R7 36; R8 38; exp clean at ask 5.83 before |
| `pC_drift_universe.json` | Tracker ask ≥ 0.90 by sport × week; two-sided cal vs ask | NCAAB mkt_over 2,603 hit 93.2 cal 86.0; model_over 732 hit 93.0 cal 97.4 |
| `pD_rfq_markup.json` | Fill efficiency A/P by fair bucket × window, legs, sports, Protected share | 400x+ median eff 0.55 (Dec 1–16), 0.40 (Dec 17–26) |
| `pE_floor_on_proxy.json`, `pE2_floor_on_proxy_all_tags.json` | Legs whose ask is under the ticket tag floor | 17 floor-tagged tickets; 48 placements below floor, all on `D26_80_*`; 26 unique hit 73.1 vs ask 76.5 vs model 83.6 |
| `pF_miss_attribution.json` | Missed placements and excess over ask by first-matching family | 9,481 placements, 1,374 missed, 1,155 expected at ask |
| `pG_universe_model_over.json` | Tracker two-sided legs 80–98c by (cal − mid) band, by sport and half | NCAAB 5c+ over 1,125 hit 85.8 mid 86.3 cal 94.5; NHL 2–5c 436 hit 87.8 mid 84.3 (z_mid 1.91) |
| `pH_placed_over_halves.json` | Placed (cal_p // p_engine) over ask by half and NCAAB | |
| `pI_blend_weight_wf.json` | w* in p = mid + w (cal − mid), fit Dec 3–16, scored Dec 17–26 | NCAAB w −0.044; NBA 1.15 (test-only 0.38); NHL 0.99 |
| `pJ_rfq_residuals.json`, `pJ2_rfq_nsp_lpg_cells.json` | ln(P/A) = a + b ln F fit on Dec 1–16; residual cells with SE | a −0.541, b 0.203; MAE Dec 17–26 0.354 vs product 0.731; single-sport −0.29 / −0.24 |
| `pL_raw_model_bands.json` | Unique placed legs with raw `mp`, by mp − ask band | 5c+ over 282 hit 75.9 ask 79.0 model 87.4 |
| `pM_raw_model_veto_tickets.json` | Raw-model-over veto ticket counterfactual | V (2c) rescued 24, leftovers mostly under 5x |
| `shadow_cla460_dec26_legs.jsonl` | Schema `cla460.gap_leg.v1`, Dec 26 placed legs | 1,548 rows, 34 tickets, 395 unique; G2 231, G3 48, G4 690 |
| `pN_dec26_ticket_audit.json` | Dec 26 ticket audit (anchor vs model) | 0 clean; Σ p_clean anchor 0.581, model 0.869; misses 216 vs 179.3 |

## Shared definitions

- Unique legs: `sort_by(.ts) | unique_by(.tk+"|"+.sd)`.
- Game-clustered z of hit − ask: `(Σ_g Σ(y−a)) / sqrt(Σ_g (Σ(y−a))²)`.
- Anchor: `mid` if `qc` is TIGHT, WIDE_5_7C or WIDE_BID_BACKED, else the ask.
- Families for pass F (first match wins): F0 `D26_80_(500|1000)X` with ask < 0.799; F1 NCAAB; F2 Protected YES under 96c; F3 (cal_p // p_engine) − ask ≥ 0.0199; F4 standard wide 5c+; F5 other.

## Programs (verbatim, single line each)

Pass A:
```
jq -s -c 'def r1: (. * 1000 | round / 10); def st: (length) as $n | (map(.y)|add/$n) as $h | (map(.a)|add/$n) as $a | (map(.pm)|add/$n) as $m | (group_by(.game) | map(map(.y - .a)|add)) as $g | {n:$n, games:($g|length), hit:($h|r1), ask:($a|r1), mid:((map(.mid // .a)|add/$n)|r1), model:($m|r1), gap_ask:(($h-$a)|r1), z:((($g|add)/(($g|map(.*.)|add)|sqrt)) * 100 | round / 100), br_ask:((map((.y - .a)*(.y - .a))|add/$n)*100000|round/100000), br_mid:((map((.y - (.mid // .a))*(.y - (.mid // .a)))|add/$n)*100000|round/100000), br_model:((map((.y - .pm)*(.y - .pm))|add/$n)*100000|round/100000)}; map(select(.a != null)) | sort_by(.ts) | unique_by(.tk+"|"+.sd) | map(. + {pm: (.cp // .p_engine)}) | map(. + {gb: ((.pm - .a)*100 | if . <= -2 then "a_le_m2" elif . < 2 then "b_m2_p2" elif . < 5 then "c_p2_p5" else "d_p5plus" end)}) | {all: (group_by(.gb)|map({gb:.[0].gb} + st)), by_sport: (group_by([.sport,.gb]) | map(select(length >= 20)) | map({sp:.[0].sport, gb:.[0].gb} + st)), ncaab90: (map(select(.sport=="ncaab" and .pm >= 0.90)) | group_by(.gb)|map({gb:.[0].gb} + st)), ncaab90_all: (map(select(.sport=="ncaab" and .pm >= 0.90)) | st)}' research/claude_architect/reports/CLA-453_scripts/legs453.jsonl
```
Note: the `mid` column in pass A falls back to the ask and uses one-sided quotes; use the anchor in pass K for mid claims.

Pass B:
```
jq -s -c 'def r1: (. * 1000 | round / 10); map(select(.a != null)) | map(. + {pm: (.cp // .p_engine)}) | map(. + {R1: (.sport=="ncaab" and ([.pm, .a]|min) < 0.90), R2: ((.pm - .a) >= 0.0499), R3: ((.pm - .a) >= 0.0199), R5: (.sport=="ncaab"), R6: (.prot_below_96 == true and .sd=="yes")}) | map(. + {R4: (.R1 or .R2), R7: (.R5 or .R6), R8: (.R5 or .R6 or .R2)}) | . as $L | ["R1","R2","R3","R4","R5","R6","R7","R8"] | map(. as $r | ($L | map(select(.[$r]))) as $D | ($D | sort_by(.ts) | unique_by(.tk+"|"+.sd)) as $U | ($L | group_by(.ticket)) as $T | {rule:$r, placements:($D|length), uniq:($U|length), uniq_hit:(if ($U|length)>0 then ($U|map(.y)|add/length|r1) else null end), uniq_ask:(if ($U|length)>0 then ($U|map(.a)|add/length|r1) else null end), uniq_model:(if ($U|length)>0 then ($U|map(.pm)|add/length|r1) else null end), uniq_missed:($U|map(select(.y==0))|length), uniq_winners_lost:($U|map(select(.y==1))|length), missed_placements:($D|map(select(.y==0))|length), tickets:($T|length), tix_touched:($T|map(select(any(.[]; .[$r])))|length), clean_before:($T|map(select(all(.[]; .y==1)))|length), rescued:($T|map(select(any(.[]; .y==0) and all(.[]; (.y==1) or .[$r])))|length), rescued_legs_left_med:($T|map(select(any(.[]; .y==0) and all(.[]; (.y==1) or .[$r]))) | map(map(select(.[$r]|not))|length) | sort | if length>0 then .[length/2|floor] else null end), rescued_mult_left:($T|map(select(any(.[]; .y==0) and all(.[]; (.y==1) or .[$r]))) | map(map(select(.[$r]|not)) | map(-(.a|log))|add // 0 | exp | . * 10 | round / 10)), exp_clean_ask_before:($T|map(map(.a|log)|add|exp)|add*100|round/100), exp_clean_ask_after:($T|map(map(select(.[$r]|not)|.a|log)|add // 0|exp)|add*100|round/100), one_miss_before:($T|map(select((map(select(.y==0))|length)<=1))|length), one_miss_after:($T|map(select((map(select((.y==0) and (.[$r]|not)))|length)<=1))|length)})' research/claude_architect/reports/CLA-453_scripts/legs453.jsonl
```

Pass F:
```
jq -s -c 'def r1: (. * 1000 | round / 10); map(select(.a != null)) | map(. + {pm: (.cp // .p_engine)}) | map(. + {fam: (if ((.tag // "")|test("^D26_80_(500|1000)X")) and .a < 0.799 then "F0_floor_on_model" elif .sport=="ncaab" then "F1_ncaab" elif (.prot_below_96 == true and .sd=="yes") then "F2_prot_lt96" elif (.pm - .a) >= 0.0199 then "F3_model_over_ask_2c" elif (.qc=="WIDE_5_7C" or .qc=="WIDE_BID_BACKED") then "F4_std_wide" else "F5_other" end)}) | (length) as $N | (map(select(.y==0))|length) as $M | (map(1 - .a)|add) as $E | {placements:$N, missed:$M, exp_missed_ask:($E|round), fam: (group_by(.fam) | map({fam:.[0].fam, placements:length, missed:(map(select(.y==0))|length), exp_miss_ask:((map(1 - .a)|add)*10|round/10), excess:(((map(select(.y==0))|length) - (map(1 - .a)|add))*10|round/10), share_missed:(((map(select(.y==0))|length)/$M)|r1), uniq:(sort_by(.ts)|unique_by(.tk+"|"+.sd)|length), uniq_hit:(sort_by(.ts)|unique_by(.tk+"|"+.sd)|map(.y)|add/length|r1), uniq_ask:(sort_by(.ts)|unique_by(.tk+"|"+.sd)|map(.a)|add/length|r1)}))}' research/claude_architect/reports/CLA-453_scripts/legs453.jsonl
```

Pass G:
```
jq -s -c 'def r1: (. * 1000 | round / 10); def st: (length) as $n | (group_by(.g) | map(map(.y - .a)|add)) as $ga | (group_by(.g) | map(map(.y - .m)|add)) as $gm | {n:$n, games:($ga|length), hit:(map(.y)|add/$n|r1), ask:(map(.a)|add/$n|r1), mid:(map(.m)|add/$n|r1), cal:(map(.c)|add/$n|r1), z_ask:((($ga|add)/(($ga|map(.*.)|add)|sqrt))*100|round/100), z_mid:((($gm|add)/(($gm|map(.*.)|add)|sqrt))*100|round/100)}; map(select(.a >= 0.80 and .a <= 0.98 and .c != null and .y != null and .m != null and .b != null and .b > 0)) | map(. + {h: (if .d < "2026-12-17" then "h1_d03_16" else "h2_d17_26" end), cg: ((.c - .m)*100 | if . <= -2 then "a_mkt_over" elif . < 2 then "b_agree" elif . < 5 then "c_model_2_5" else "d_model_5p" end)}) | {by_sport_cg: (group_by([.sp,.cg]) | map({sp:.[0].sp, cg:.[0].cg} + st)), by_sport_cg_half: (group_by([.sp,.cg,.h]) | map(select(.[0].cg >= "c")) | map({sp:.[0].sp, cg:.[0].cg, h:.[0].h} + st))}' research/claude_architect/reports/CLA-274_scripts/panel_trk26.jsonl
```

Pass I:
```
jq -s -c 'def r5: (. * 100000 | round / 100000); def wstar: ((map((.y - .m)*(.c - .m))|add) / (map((.c - .m)*(.c - .m))|add)); def br($w): (map((.y - (.m + $w*(.c - .m))) as $e | $e*$e)|add/length); map(select(.a >= 0.80 and .a <= 0.98 and .c != null and .y != null and .m != null and .b != null and .b > 0)) | group_by(.sp) | map(. as $S | ($S|map(select(.d < "2026-12-17"))) as $T | ($S|map(select(.d >= "2026-12-17"))) as $V | ($T|wstar) as $w1 | ([$w1,0,1]|map(if . < 0 then 0 elif . > 1 then 1 else . end)) as $ww | {sp:$S[0].sp, n_train:($T|length), n_test:($V|length), w_train:($w1*1000|round/1000), w_full:(($S|wstar)*1000|round/1000), w_test_only:(($V|wstar)*1000|round/1000), test_brier_mid:($V|br(0)|r5), test_brier_model:($V|br(1)|r5), test_brier_wtrain:($V|br($ww[0])|r5), test_brier_ask:($V|map((.y - .a)*(.y - .a))|add/length|r5)})' research/claude_architect/reports/CLA-274_scripts/panel_trk26.jsonl
```

Pass J (fit) and J2 (cells): see the report, section 6; J2 uses the fixed coefficients `-0.541 + 0.203*ln(1/A)`:
```
jq -s -c 'def r3: (. * 1000 | round / 1000); map(select(.date >= "2026-12-01" and .P != null and .A != null and .A > 0 and .F != null)) | map(. + {x: ((1/.A)|log), h: (if .date < "2026-12-17" then "h1" else "h2" end)}) | (map(select(.h=="h1"))) as $T | ($T|length) as $n | ($T|map(.x)|add/$n) as $mx | ($T|map(.lm)|add/$n) as $my | (($T|map((.x - $mx)*(.lm - $my))|add)/($T|map((.x - $mx)*(.x - $mx))|add)) as $b | ($my - $b*$mx) as $a | map(. + {res: (.lm - ($a + $b*.x))}) | {a:($a|r3), b:($b|r3), n_h1:$n, mae_h2_fit:(map(select(.h=="h2"))|map(.res|fabs)|add/length|r3), mae_h2_product:(map(select(.h=="h2"))|map(.lm|fabs)|add/length|r3)}' research/claude_architect/reports/CLA-181_scripts/fills_sp.jsonl
```

Pass K (shadow legs, Dec 26):
```
jq -s -c 'map(select(.d == "2026-12-26" and .a != null)) | map(. + {pm: (.cp // .p_engine), two: (.qc=="TIGHT" or .qc=="WIDE_5_7C" or .qc=="WIDE_BID_BACKED")}) | map(. + {p_anchor: (if .two then .mid else .a end), anchor_src: (if .two then "mid" else "ask" end)}) | map(. + {w_model: (if .sport=="nhl" then 0.5 elif .sport=="nba" then 0.25 else 0 end)}) | map(. + {p_blend: (.p_anchor + .w_model*(.pm - .p_anchor)), fl: ([(.tag // "") | capture("_(?<f>[789][05])_") | .f | tonumber / 100] | first)}) | map({schema:"cla460.gap_leg.v1", d, ticket, tag, tk, sd, sport, cls, qc, ask:.a, bid:.b, mid, p_model:.pm, p_engine, p_anchor, anchor_src, w_model, p_blend:(.p_blend*10000|round/10000), gap_model_minus_anchor:((.pm - .p_anchor)*1000|round/1000), G1_ncaab:(.sport=="ncaab"), G2_model_over_2c:((.pm - .p_anchor) >= 0.0199), G3_floor_on_proxy:((.fl != null) and (.a < .fl - 0.001)), G4_prot_lt96_ref:((.prot_below_96 == true) and (.sd=="yes")), y}) | .[]' research/claude_architect/reports/CLA-453_scripts/legs453.jsonl > research/claude_architect/reports/CLA-460_scripts/shadow_cla460_dec26_legs.jsonl
```
Trap: a bare `capture(...)` that does not match yields empty and silently deletes the row; the first version kept only 353 of 1,548 rows. Wrap it as `[capture(...)|...] | first`.

Pass N (ticket audit): `group_by(.ticket)` over the shadow file; `p_clean_anchor = exp(Σ ln p_anchor)`, `p_clean_model = exp(Σ ln p_model)`, `ratio = model/anchor`.

Other traps:
- `p_engine` in legs453 is never 2c above the ask (it is ask-capped) and `cp` equals the ask on 1,549 of 3,799 unique legs, so "model over ask" bands built on them are censored. Raw `mp` exists only for Dec 3–16 (2,725 unique legs); pass L uses it.
- `python3 -c` needed approval; no Python ran.
