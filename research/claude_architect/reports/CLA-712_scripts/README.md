# CLA-712 scripts (pass 2 on CLA-666; inline jq)

Report: `../cla-712_implementation_prototype_follow_through_on_report_cla_666_li.md`. This is research only. No SQLite file was opened, no RFQ or order was sent, no daemon was touched and no production code was edited.

What ran and what did not:
- `python3` needed approval in this runner, so every number comes from inline `jq`. The jq programs below were executed.
- `programs/stage_gate_v2.jq` and `programs/stage_gate_v2b.jq` were executed on e645 and on the fixtures.
- `cla712_thread_live_gate_v2.py` and `test_cla712_thread_live_gate_v2.py` were NOT executed.

Holdout: the only input is `CLA-645_scripts/e645.jsonl` (Dec 3–26 tips). No Dec 27+ result was read.

Paths are written out in full; the runner refuses shell variables. `R` below means `/workspace/master-betting/research/claude_architect/reports`.

## Files

| File | Rows | What |
|---|---:|---|
| `r712.jsonl` | 4,631 | Screen-time feature rows: clean first quote (width ≤ 5c, bid ≥ 0.30), first mid 0.90–0.99. Fields `e2` (drift ≤ −2c), `ea` (e2 or last book not clean), `wd` (screen width in cents), `ld` = ln(1 + lead h), `ga` = ln(1 + screen-to-submit h), `lv` (mid cents above 90), `gp` (model − mid in cents, clipped ±10), `no`, `nba`, `nhl`, `w` (tr = Dec 3–15, te = Dec 16–26) |
| `n2_requote_priority_wf.json` | 1 | Walk-forward logistic for `ea`: coefficients and z on tr; test AUC, Brier, top-25% cell, flag-rule cell, width-only cell |
| `shadow_v2_research.jsonl` | 32,356 | Stage v2 shadow rows (schema `cla712.thread_live_gate.v2`), product `research`, floor 0.90, submit at the last pre-tip quote, screen at the first quote |
| `n3_gate_v2_replay.json` | 1 | v2 replay over screen asks 0.90–0.99: cells by action, reason, sport × window, and re-quote priority |
| `n4_s666_1_robustness.json` | 1 | S666-1 at game level, date-clustered, excluding totals |
| `programs/stage_gate_v2.jq` | — | Stage v2 as run on e645 |
| `programs/stage_gate_v2b.jq` | — | v2 plus three guards: null tip → G0 BLOCK; negative quote age is not fresh; empty `book` list → `G6_NOT_EVALUATED`. Its e645 output is byte-identical to v2 (`cmp` printed IDENTICAL; the duplicate was deleted) |
| `fixtures/legs_fixture.jsonl` | 22 | Synthetic normalized legs covering every code path, including the Protas ticker, real *PROT series, float-trap widths and drifts, and NCAAB and soccer legs |
| `fixtures/expected_{research,kalshi,dabble}.jsonl` | 22 each | v2b jq output on the fixture (an `id` field is prepended) |
| `fixtures/expected_all_v2b.jsonl` | 66 | The three products in one file |
| `cla712_thread_live_gate_v2.py` | — | Python port of v2b, plus G5 news and G6 book gates, ticket summary and CLI. **Not executed** |
| `test_cla712_thread_live_gate_v2.py` | — | unittest: jq parity on all 66 fixture rows, spot checks, G5, G6 and ticket tests. **Not executed** |
| `desk_check_cla666_v1.md` | — | Defects in the CLA-666 v1 prototype, plus the production `leg_is_prot` Protas finding |

## Programs (verbatim, one line each)

**N0: reproduce the CLA-666 T2 ≤ −3c and T5 cells** (CLA-666 saved no README)
```
jq -s -c 'def r: (.*10000|round)/10000; def se: (map(.r)|add/length) as $u | (group_by(.g) | map((map(.r - $u)|add) as $s | $s*$s) | add | sqrt) / length; def cl: (.a0 - .b0) <= 0.0501 and .b0 >= 0.30 and (.a1 - .b1) <= 0.0501 and .b1 >= 0.30; [.[] | select(.a0 != null and .b0 != null and .a1 != null and .b1 != null) | select(cl) | . + {m0:((.a0+.b0)/2), m1:((.a1+.b1)/2), w:(if .d < "2026-12-16" then "tr" else "te" end)}] as $A | { t2_le3: ($A | map(select(.a0 >= 0.90 and .a0 <= 0.99 and (.m1 - .a0) <= -0.0299)) | {n:length, hit:(map(.y)|add/length|r), ya0:(map(.y - .a0)|add/length|r), ym1:(map(.y - .m1)|add/length|r), se:(map(. + {r:(.y - .m1)})|se|r)}), t5: ($A | map(select(.s == "ncaab" and .m0 >= 0.90 and .m0 <= 0.99 and .mp0 != null) | . + {gp:(.mp0 - .m0)} | . + {c:(if .gp <= -0.0199 then "dissent" elif .gp >= 0.0199 then "high" else "agree" end)}) | group_by([.w,.c]) | map({w:.[0].w, c:.[0].c, n:length, games:(map(.g)|unique|length), hit:(map(.y)|add/length|r), m1:(map(.m1)|add/length|r), ym1:(map(.y - .m1)|add/length|r), se:(map(. + {r:(.y - .m1)})|se|r)})) }' R/CLA-645_scripts/e645.jsonl
```

**N1: S666-1 by date, market, side and game**
```
jq -s -c 'def r: (.*10000|round)/10000; def cl: (.a0 - .b0) <= 0.0501 and .b0 >= 0.30 and (.a1 - .b1) <= 0.0501 and .b1 >= 0.30; [.[] | select(.s == "ncaab" and .a0 != null and .b0 != null and .a1 != null and .b1 != null and .mp0 != null) | select(cl) | . + {m0:((.a0+.b0)/2), m1:((.a1+.b1)/2)} | select(.m0 >= 0.90 and .m0 <= 0.99) | select((.mp0 - .m0) <= -0.0199)] as $D | { by_date: ($D | group_by(.d) | map({d:.[0].d, n:length, games:(map(.g)|unique|length), hit:(map(.y)|add/length|r), ym1:(map(.y - .m1)|add/length|r), miss:(map(1 - .y)|add), exp_miss:(map(1 - .m1)|add|r)})), by_mk: ($D | group_by(.mk) | map({mk:.[0].mk, n:length, hit:(map(.y)|add/length|r), ym1:(map(.y - .m1)|add/length|r)})), by_side: ($D | group_by(.l|split(":")|last) | map({side:(.[0].l|split(":")|last), n:length, ym1:(map(.y - .m1)|add/length|r)})), by_game_top: ($D | map(select(.d >= "2026-12-16")) | group_by(.g) | map({g:.[0].g, n:length, miss:(map(1 - .y)|add)}) | sort_by(-.miss) | .[0:8]) }' R/CLA-645_scripts/e645.jsonl
```

**N2 prep: build `r712.jsonl`**
```
jq -c 'select(.a0 != null and .b0 != null and .a1 != null and .b1 != null and .t0 != null and .t1 != null and .tip != null) | select((.a0 - .b0) <= 0.0501 and .b0 >= 0.30) | (((.a0 + .b0)/2)) as $m0 | select($m0 >= 0.8999 and $m0 <= 0.9901) | (((.a1 + .b1)/2)) as $m1 | (((.tip - .t0)/3600)) as $lh | (((.t1 - .t0)/3600)) as $gh | ((((.a1 - .b1) <= 0.0501) and (.b1 >= 0.30))) as $c1 | ((($m1 - $m0) <= -0.0199)) as $e2 | {l, s, mk, g, d, w:(if .d < "2026-12-16" then "tr" else "te" end), y, n, a0, b0, m0:$m0, a1, b1, m1:$m1, c1:$c1, e2:$e2, ea:($e2 or ($c1 == false)), lh:$lh, gh:$gh, wd:((((.a0 - .b0)*100)|round)), ld:(1 + $lh | log), ga:(1 + $gh | log), lv:(($m0 - 0.90)*100), gp:(if .mp0 == null then 0 else ([([((.mp0 - $m0)*100), 10]|min), -10]|max) end), gpn:(.mp0 == null), no:(if (.l|endswith(":no")) then 1 else 0 end), nba:(if .s == "nba" then 1 else 0 end), nhl:(if .s == "nhl" then 1 else 0 end)}' R/CLA-645_scripts/e645.jsonl > R/CLA-712_scripts/r712.jsonl
```

**N2: walk-forward logistic re-quote priority** (Newton, 10 iterations, fit on tr, scored on te)
```
jq -s -c 'def r: (.*10000|round)/10000; def sig: 1/(1+((0-.)|exp)); def xv: [1, .wd, .ld, .ga, .lv, .gp, .no, .nba, .nhl]; def dot($a;$b): reduce range(0;$a|length) as $i (0; . + $a[$i]*$b[$i]); def gj: length as $k | reduce range(0;$k) as $c (.; (.[$c][$c]) as $p | (.[$c]|map(./$p)) as $row | . as $M | [range(0;$k) as $q | if $q == $c then $row else ($M[$q][$c]) as $f | [range(0;$row|length) as $j | $M[$q][$j] - $f*$row[$j]] end]); def hess($X;$P): ($X[0]|length) as $k | [range(0;$k) as $i | [range(0;$k) as $j | reduce range(0;$X|length) as $q (0; . + $P[$q]*(1-$P[$q])*$X[$q][$i]*$X[$q][$j])]]; def fit($X;$Y): ($X[0]|length) as $k | reduce range(0;10) as $it ([range(0;$k)|0]; . as $b | ($X|map(. as $x | dot($x;$b)|sig)) as $P | [range(0;$k) as $i | reduce range(0;$X|length) as $q (0; . + ($Y[$q]-$P[$q])*$X[$q][$i])] as $g | hess($X;$P) as $H | ([range(0;$k) as $i | $H[$i] + [$g[$i]]] | gj | map(last)) as $d | [range(0;$k) as $i | $b[$i] + $d[$i]]); def cse: (map(.rr)|add/length) as $u | ((group_by(.g)|map((map(.rr - $u)|add) as $s | $s*$s)|add|sqrt)/length); def res(f): map(. + {rr:f}) | {v:(map(.rr)|add/length|r), se:(cse|r)}; def auc: sort_by(.p) | . as $S | (map(select(.ev == 1))|length) as $n1 | (length - $n1) as $n0 | ([range(0;length) as $i | if $S[$i].ev == 1 then $i+1 else 0 end]|add) as $sr | (($sr - $n1*($n1+1)/2)/($n1*$n0)); def grp(k): {k:k, n:length, ev:(map(.ev)|add), prec:((map(.ev)|add)/length|r), hit:(map(.y)|add/length|r), y_a0:res(.y - .a0), y_m0:res(.y - .m0), y_m1:res(.y - .m1)}; map(. + {ev:(if .ea then 1 else 0 end)}) as $A | ($A|map(select(.w == "tr"))) as $TR | ($A|map(select(.w == "te"))) as $TE | ($TR|map(xv)) as $X | ($TR|map(.ev)) as $Y | fit($X;$Y) as $b | ($X|map(. as $x | dot($x;$b)|sig)) as $P | (hess($X;$P) as $H | [range(0;$H|length) as $i | $H[$i] + [range(0;$H|length) as $j | if $i == $j then 1 else 0 end]] | gj | map(.[($H|length):])) as $V | ($TR|map(.ev)|add/length) as $base | ($TE|map(. as $o | . + {p:(($o|xv) as $x | dot($x;$b)|sig), fl:((.wd >= 4) or (.lh >= 12)), wide:(.wd >= 4)})) as $T | ($T|sort_by(-.p)) as $TS | (($T|length)/4|floor) as $q | ($T|map(.ev)|add) as $tev | {names:["int","wd","ld","ga","lv","gp","no","nba","nhl"], coef:($b|map(r)), z:([range(0;$b|length) as $i | ($b[$i]/($V[$i][$i]|sqrt))|r]), tr_n:($TR|length), tr_ev:($Y|add), te_n:($T|length), te_ev:$tev, auc_te:($T|auc|r), auc_te_width_only:($T|map(.p = .wd + 0.001*.lh)|auc|r), brier_model:($T|map((.ev - .p)*(.ev - .p))|add/length|r), brier_const:($T|map((.ev - $base)*(.ev - $base))|add/length|r), mean_p_te:($T|map(.p)|add/length|r), top25:($TS[0:$q]|grp("top25") + {recall:((map(.ev)|add)/$tev|r)}), rest75:($TS[$q:]|grp("rest75")), flags:($T|map(select(.fl))|grp("flag_wide_or_early") + {recall:((map(.ev)|add)/$tev|r)}), noflag:($T|map(select(.fl == false))|grp("noflag")), wide:($T|map(select(.wide))|grp("wide_only") + {recall:((map(.ev)|add)/$tev|r)})}' R/CLA-712_scripts/r712.jsonl > R/CLA-712_scripts/n2_requote_priority_wf.json
```

**N3: stage run.** Paste the body of `programs/stage_gate_v2.jq` inline:
```
jq -c '<body of programs/stage_gate_v2.jq>' R/CLA-645_scripts/e645.jsonl > R/CLA-712_scripts/shadow_v2_research.jsonl
```
For a fixture run, replace the final `select(.a0 != null and .a1 != null) | from645 | gate("research"; 0.90)` with `. as $o | (gate("research"; 0.90), gate("kalshi"; 0.90), gate("dabble"; 0.90)) | {id:$o.id} + .` and read `fixtures/legs_fixture.jsonl`.

**N3 summary** (the corrected second version; the first failed because `add/(map(..)|length)` ran the second map on the sum)
```
jq -s -c 'def r: (.*10000|round)/10000; def cse: (map(.rr)|add/length) as $u | ((group_by(.game_id)|map((map(.rr - $u)|add) as $s | $s*$s)|add|sqrt)/length); def res(f): map(. + {rr:f}) | {v:(map(.rr)|add/length|r), se:(cse|r)}; def cell(k): (map(select(.p_leg != null))) as $P | {k:k, n:length, games:(map(.game_id)|unique|length), hit:(map(.y)|add/length|r), ask_screen:(map(.ask_screen)|add/length|r), n_quoted:($P|length), p_leg:(if ($P|length) > 0 then (($P|map(.p_leg)|add)/($P|length)|r) else null end), y_ask_screen:res(.y - .ask_screen), y_p_leg:(if ($P|length) > 0 then ($P|res(.y - .p_leg)) else null end)}; map(select(.ask_screen != null and .ask_screen > 0.8999 and 0.9901 > .ask_screen)) as $S | {screen_pass_n:($S|length), by_action:($S|group_by(.action)|map(cell(.[0].action))), by_reason:([ ($S|map(select(.reasons|index(["G2_ONE_SIDED"])))|cell("G2_ONE_SIDED")), ($S|map(select(.reasons|index(["G2_WIDE"])))|cell("G2_WIDE")), ($S|map(select(.reasons|index(["G3_BELOW_FLOOR_ON_MID"])))|cell("G3_BELOW_FLOOR_ON_MID")), ($S|map(select(.reasons|index(["G4_DRIFT_AGAINST_LOGGED"])))|cell("G4_DRIFT_AGAINST")) ]), kept_by_sport_window:($S|map(select(.action == "KEEP" or .action == "FLAG"))|group_by([.sport, (.d > "2026-12-15")])|map(cell(.[0].sport + (if .[0].d > "2026-12-15" then "_te" else "_tr" end)))), kept_by_flags:($S|map(select(.action == "KEEP" or .action == "FLAG"))|group_by(.rq_priority)|map(cell("rq" + (.[0].rq_priority|tostring))))}' R/CLA-712_scripts/shadow_v2_research.jsonl > R/CLA-712_scripts/n3_gate_v2_replay.json
```

**N4: S666-1 robustness**
```
jq -s -c 'def r: (.*10000|round)/10000; def cl: (.a0 - .b0) < 0.0501 and .b0 > 0.2999 and (.a1 - .b1) < 0.0501 and .b1 > 0.2999; [.[] | select(.s == "ncaab" and .a0 != null and .b0 != null and .a1 != null and .b1 != null and .mp0 != null) | select(cl) | . + {m0:((.a0+.b0)/2), m1:((.a1+.b1)/2)} | select(.m0 > 0.8999 and 0.9901 > .m0) | . + {c:(if 0 > (.mp0 - .m0 + 0.0199) then "dissent" elif (.mp0 - .m0) > 0.0199 then "high" else "agree" end), w:(if .d > "2026-12-15" then "te" else "tr" end)}] as $A | {game_level:($A | group_by([.w,.c]) | map(group_by(.g) | map({y:(map(.y)|add/length), m1:(map(.m1)|add/length), w:.[0].w, c:.[0].c, d:.[0].d})) | map({w:.[0].w, c:.[0].c, games:length, ym1:(map(.y - .m1)|add/length|r), se_g:((map(.y - .m1)|add/length) as $u | (map((.y - .m1 - $u)*(.y - .m1 - $u))|add/length/length|sqrt)|r)})), date_clustered_te_dissent:($A | map(select(.w == "te" and .c == "dissent")) | (map(.y - .m1)|add/length) as $u | length as $n | {n:$n, v:($u|r), se_date:((group_by(.d)|map((map(.y - .m1 - $u)|add) as $s | $s*$s)|add|sqrt)/$n|r), dates:(map(.d)|unique|length)}), te_dissent_ex_totals:($A | map(select(.w == "te" and .c == "dissent" and .mk != "total")) | {n:length, games:(map(.g)|unique|length), ym1:(map(.y - .m1)|add/length|r)}), tr_totals_dissent:($A | map(select(.w == "tr" and .c == "dissent" and .mk == "total")) | {n:length, ym1:(if length > 0 then (map(.y - .m1)|add/length|r) else null end)})}' R/CLA-645_scripts/e645.jsonl > R/CLA-712_scripts/n4_s666_1_robustness.json
```

**N5: Kalshi scope and the Protas check** (printed, not saved)
```
jq -s -c 'def r: (.*10000|round)/10000; {kalshi_scope:(group_by([.sport, .leg_class, .is_prot]) | map({sport:.[0].sport, cls:.[0].leg_class, prot:.[0].is_prot, n:length, kalshi_block_reason:(if .[0].sport == "ncaab" then "G8_NCAAB_OFF_LIVE" elif .[0].leg_class == "prop_yes_floor" and (.[0].is_prot|not) then "G9_YES_PROP_NOT_PROT" elif .[0].leg_class == "prop_no_ceiling" then "G10_PLAYER_NO_CEILING" else "none" end)})), protas_series_check:(map(select(.ticker|test("PROTAS"))) | {n:length, is_prot_true:(map(select(.is_prot))|length)}), g0_block_lead_min:(map(select(.reasons|index(["G0_IN_PLAY_OR_TOO_LATE"]))) | {n:length, lead_min_max:(map(.lead_min)|max), lead_min_min:(map(.lead_min)|min)})}' R/CLA-712_scripts/shadow_v2_research.jsonl
```

## Check values

| Check | Value |
|---|---|
| N0 T2 ≤ −3c | n 676, hit 0.895, y − a0 −0.0448, y − m1 −0.0039, SE 0.0128. CLA-666 reported 640 / −4.6 / −0.4; the gap is legs at exactly −3c that a float threshold excludes or includes |
| N0 T5 te dissent | n 279 (139 games), y − m1 −0.0417, SE 0.0275. tr dissent n 103, +0.0035, SE 0.0184 |
| N1 | te dissent misses concentrate on Dec 16 (9 vs 3.4 expected), Dec 21 (11 vs 5.88) and Dec 22 (6 vs 3.36). Totals: n 103, −0.0872. Spread −0.012, moneyline +0.007 |
| N2 | tr 1,658 legs / 138 events; te 2,973 / 152. AUC te 0.7576 (width-only 0.6509). Brier 0.0465 vs constant 0.0495. Top 25%: recall 0.5592, y − m0 −0.0059 (SE 0.0114). Flag rule (wide ≥ 4c or lead ≥ 12 h): 826 of 2,973 legs, recall 0.5395, y − a0 −0.0226, y − m0 −0.0041 |
| N3 | 16,639 legs with screen ask 0.90–0.99. KEEP + FLAG 9,676 (2,815 + 6,861), hit ≈ 0.940, y − p_leg +0.5 / +0.1 pp. DROP 6,926, hit 0.843 vs screen ask 0.954 (−11.2 pp), y − p_leg +0.5. BLOCK 37 (G0) |
| N4 | Game-level te dissent −0.0171 (SE 0.02, 139 games); tr −0.0069 (SE 0.023). Date-clustered SE 0.0151 on only 7 dates (not reliable). te excluding totals: n 180, −0.0189 |
| N5 | Every e645 leg BLOCKs in kalshi mode (NBA/NHL props are standard twins or NO ceilings; NCAAB is off). 14 Protas legs, `is_prot` true on 0. 52 G0 rows have `lead_min` from −8.9 to −2,100 (e645 last quote after tip) |
| Fixtures | 66 jq rows (22 legs × 3 products); every expected action and reason checked by hand |
