# CLA-785 scripts: walk-forward validation of the CLA-755 cross-sport leg rules (pass 3)

Runner: Claude Architect worker 5, 2026-12-28, from 10:46 PT. `python3` is not runnable in this runner, so every number comes from inline single-line `jq` programs with absolute paths. `w785_wave_tagger.py` is an **unexecuted** Python port.

Abbreviation used below: `R=/workspace/master-betting/research/claude_architect/reports`. The programs are copied verbatim with the full absolute paths they ran with.

## Sealed holdout and leakage filters

- Placed legs (`research/loss_autopsy/legs_all.jsonl`): `.date < "2026-12-27"` **and** the ticker must not match `26DEC2[789]|26DEC3`. Rows dated before Dec 27 can carry Dec 27+ tickers (the CLA-748 trap). Only `hit`/`miss` rows with a non-null ask are kept.
- Six-sport game table (`CLA-550_scripts/a3_games_unified.jsonl`): NFL rows with `d >= "2026-12-24"` are dropped (the 2026 week 16 holdout trap). No other sport has rows on Dec 27 or later (NCAAF max Dec 26, NBA Dec 25, NCAAB Dec 23, NHL Dec 22, MLB 2025).
- Tracker quotes (`CLA-687_scripts/lp687.jsonl`): Dec 3–26 only, as frozen by CLA-687.
- Dabble (`CLA-055_scripts/legs_graded.jsonl`): `.date < "2026-12-27"` (all rows are Nov 28 to Dec 11).
- Weekly folds on Dec data: F1 Dec 1–7, F2 Dec 8–14, F3 Dec 15–21, F4 Dec 22–26.
- The wave rules (R1 tighter rung, R2 stem over cap) use only that date's ticket composition, which is known at build time. No outcome enters a flag.

## Shared stats definition `st` (pasted into W1, W1b, W4, W5, W6, W6b, W7)

```
def st: length as $n | if $n==0 then {n:0} else ([.[]|.y-.p]|add) as $sr | (group_by(.g)|map([.[]|.y-.p]|add|.*.)|add) as $vg | {n:$n, g:(map(.g)|unique|length), hit:(map(.y)|add/$n*1000|round/10), p:(map(.p)|add/$n*1000|round/10), gap:(100*$sr/$n*10|round/10), se:(($vg|sqrt)/$n*1000|round/10), brier:(map((.y-.p)*(.y-.p))|add/$n*100000|round/100000)} end;
```

`gap` is hit − p in pp, and `se` is clustered by `.g`. The cluster is the event for placed legs (W1, W1b, W4), the game for tracker legs (W5, W7), and the **date** for the game-table ladders (W6, W6b; in those outputs `g` counts dates).

## Outputs

| File | Contents | Input |
|---|---|---|
| `e785.jsonl` | 9,790 placed ticket-leg rows (254 tickets) with fold, class, parsed strike `k`, entity, base series, stem | `research/loss_autopsy/legs_all.jsonl` |
| `t785_tagged_legs.jsonl` | 5,032 unique legs (date × ticker:side) with rung rank `rk`, rungs `nr`, stem tickets `ntk`, wave cap, ticket list `cs`, flags `r1`/`r2` | `e785.jsonl` |
| `tk785_tickets.jsonl` | 254 tickets: won, legs, misses, Π ask (`ex`), any R1/R2, NCAAB present, number flagged, stems | `e785.jsonl` + `t785_tagged_legs.jsonl` |
| `w1_wave_tagger_legs.json` | W1: flagged vs clean legs overall, by fold, by class at 90c+, R1 by class; multi-rung stems by sport | `e785.jsonl` |
| `w1b_nocbb_and_nesting.json` | W1b: the same with NCAAB excluded, by sport and fold; safest vs next rung ask/hit and both-miss counts (nesting) | `t785_tagged_legs.jsonl` |
| `w4_class_band_fold.json` | W4: placed legs at 85c+ by class × ask band (85–90, 90–96, 96+) × fold; `*PROT` vs unprotected YES by sport; NCAAB-excluded 90c+ | `t785_tagged_legs.jsonl` |
| `w5_rescreen_folds.json` | W5: first vs last tight mid Brier by class × move × fold; walk-forward NCAAB faller offset (S755-2) | `lp687.jsonl` |
| `w6_rolling_cdf_seasonal.json` | W6: NFL, MLB and NHL total ladders, expanding vs rolling residual CDF, admitted band 0.90–0.97, by season | `a3_games_unified.jsonl` |
| `w6b_expanding_cdf_inseason.json` | W6b: NBA, NCAAB and NCAAF total ladders, weekly expanding in-season CDF (≥ 100 training games) | `a3_games_unified.jsonl` |
| `w7_kappa_terciles.json` | W7: κ = ln(ask)/ln(mid) terciles at 90c+ tight books, hit − mid, by fold | `lp687.jsonl` |
| `multiple_testing_ledger.jsonl` | 287 looks across 10 families, 0 promoted | |
| `w785_wave_tagger.py` | Unexecuted port of the extract builder, wave tagger and pre-bet audit (`cla785.wave_audit.v1`), with 5 unittests | |

The ticket-level summary, the single-miss and kill-share pass, and the Dabble pass were printed to the console only. Their programs are below, so they can be re-run.

## CLA-755 C3 defect corrected here

CLA-755's C3 (placed rung stacking) kept only legs with a numeric `thr`. In `legs_all.jsonl`, `thr` is null for about 90% of `*PROT` legs (for example `KXNBAREBPROT` has 87 numeric of 853) and for about half of the NFL legs (`KXNFLREC` no 36 of 68, `KXNFLRECYDSPROT` 12 of 87). C3 therefore silently dropped most protected floors and half the NFL legs.

This pass makes two changes:
- It parses the strike from the ticker's last segment, taking its digits: `…-CHIMBUZELIS14-2` gives 2, `…-MEM7` gives 7, and `…-CHI` gives 0.
- It merges `*PROT` and non-PROT series of the same stat into one stem (`base` = market with `PROT` removed), because rungs of one player-stat are nested outcomes whatever the series.

Multi-rung stems after the fix (CLA-755 C3 in brackets):

| Sport | Multi-rung stems / stems | CLA-755 C3 |
|---|---|---|
| NFL | 58 of 198 | 23 of 56 |
| NBA | 260 of 3,017 | 74 of 1,932 |
| NHL | 33 of 782 | 14 of 705 |
| NCAAB (game lines included) | 151 of 414 | 20 of 533 |
| NCAAF | 0 of 12 | n/a |

The stem definitions also differ. Here a stem is `date|sport|event|entity|base|side`, and game lines are included: totals use the entity `GAME`, while spreads and moneylines use the team letters. C3 used `date|sport|player|stat|side` with props only. The NCAAB count therefore rises mostly because game lines are now included.

## Programs (verbatim, as they ran successfully)

### Extract build → `e785.jsonl`

```
jq -c 'select(.date < "2026-12-27" and (.ticker|test("26DEC2[789]|26DEC3")|not) and (.result=="hit" or .result=="miss") and .ask != null) | (.ticker|split("-")) as $s | (.market|sub("PROT";"")) as $b | (if ($s|length)==4 then "prop" elif ($b|test("TEAMTOTAL")) then "teamtotal" elif ($b|test("TOTAL")) then "total" elif ($b|test("SPREAD")) then "spread" elif ($b|test("GAME|ML")) then "ml" else "other" end) as $kind | (if ($s|length)==4 then $s[2] elif $kind=="total" then "GAME" else ($s[2]|gsub("[0-9]";"")) end) as $ent | (($s|last|gsub("[^0-9]";"")) as $dg | if $dg=="" then 0 else ($dg|tonumber) end) as $k | {d:.date, f:(if .date < "2026-12-08" then "F1" elif .date < "2026-12-15" then "F2" elif .date < "2026-12-22" then "F3" else "F4" end), sp:.sport, mk:.market, base:$b, prot:(.market|endswith("PROT")), kind:$kind, sd:.side, ent:$ent, k:$k, ev:$s[1], t:.ticker, lg:(.ticker+":"+.side), y:(if .result=="hit" then 1 else 0 end), a:.ask, c:.combo, tag:.tag, tw:.ticket_won, tn:.ticket_n_legs, cls:(if $kind=="prop" then (if .side=="yes" then (if (.market|endswith("PROT")) then "prot_yes" else "yes_unprot" end) else "no_ceiling" end) elif $kind=="total" then "total_"+.side elif $kind=="teamtotal" then "teamtotal" else $kind end), stem:([.date,.sport,$s[1],$ent,$b,.side]|join("|"))}' /workspace/master-betting/research/loss_autopsy/legs_all.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-785_scripts/e785.jsonl
```

### Wave tagger → `t785_tagged_legs.jsonl`

```
jq -s -c 'group_by(.d) | map((map(.c)|unique|length) as $nt | (if $nt >= 2 then ([1, ($nt/2|floor)]|max) else 99 end) as $cap | group_by(.stem) | map((map(.k)|unique) as $K | (map(.c)|unique|length) as $ntk | (.[0].sd) as $sd | ($K | if $sd=="no" then sort|reverse else sort end) as $Ko | group_by(.lg) | map(.[0].k as $kk | .[0] + {copies:length, cs:(map(.c)|unique), nr:($K|length), rk:(($Ko|index([$kk]))+1), ntk:$ntk, cap:$cap, nt:$nt})) | add) | add | map(. + {p:.a, g:.ev, r1:(.rk >= 2), r2:(.ntk > .cap)}) | .[]' /workspace/master-betting/research/claude_architect/reports/CLA-785_scripts/e785.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-785_scripts/t785_tagged_legs.jsonl
```

### W1 → `w1_wave_tagger_legs.json`

This is the fixed version. The first run failed because `$Ko|index([.[0].k])` evaluated `.[0].k` against `$Ko`; the fix binds `.[0].k as $kk` first.

```
jq -s -c 'def st: length as $n | if $n==0 then {n:0} else ([.[]|.y-.p]|add) as $sr | (group_by(.g)|map([.[]|.y-.p]|add|.*.)|add) as $vg | {n:$n, g:(map(.g)|unique|length), hit:(map(.y)|add/$n*1000|round/10), p:(map(.p)|add/$n*1000|round/10), gap:(100*$sr/$n*10|round/10), se:(($vg|sqrt)/$n*1000|round/10), brier:(map((.y-.p)*(.y-.p))|add/$n*100000|round/100000)} end; group_by(.d) | map((map(.c)|unique|length) as $nt | (if $nt >= 2 then ([1, ($nt/2|floor)]|max) else 99 end) as $cap | group_by(.stem) | map((map(.k)|unique) as $K | (map(.c)|unique|length) as $ntk | (.[0].sd) as $sd | ($K | if $sd=="no" then sort|reverse else sort end) as $Ko | group_by(.lg) | map(.[0].k as $kk | .[0] + {copies:length, nr:($K|length), rk:(($Ko|index([$kk]))+1), ntk:$ntk, cap:$cap, nt:$nt})) | add) | add | map(. + {p:.a, g:.ev, r1:(.rk >= 2), r2:(.ntk > .cap), b90:(.a >= 0.90)}) | {unique_legs:length, r1:(map(select(.r1))|length), r2:(map(select(.r2))|length), multi_stems_by_sport:(map(select(.rk==1)) | group_by(.sp) | map({sp:.[0].sp, stems:length, multi:(map(select(.nr >= 2))|length), over_cap:(map(select(.r2))|length)})), by_flag:(group_by([(if .r1 then "R1" elif .r2 then "R2only" else "clean" end)]) | map({k:(.[0]|if .r1 then "R1" elif .r2 then "R2only" else "clean" end)} + st)), by_fold_flag:(group_by([.f, (.r1 or .r2)]) | map({k:(.[0].f + "/" + (if (.[0].r1 or .[0].r2) then "flag" else "clean" end))} + st)), by_cls_flag_90:(map(select(.b90)) | group_by([.cls, (.r1 or .r2)]) | map({k:(.[0].cls + "/" + (if (.[0].r1 or .[0].r2) then "flag" else "clean" end))} + st)), r1_by_cls:(map(select(.r1)) | group_by(.cls) | map({k:.[0].cls} + st))}' /workspace/master-betting/research/claude_architect/reports/CLA-785_scripts/e785.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-785_scripts/w1_wave_tagger_legs.json
```

### Ticket join → `tk785_tickets.jsonl`

```
cat /workspace/master-betting/research/claude_architect/reports/CLA-785_scripts/e785.jsonl /workspace/master-betting/research/claude_architect/reports/CLA-785_scripts/t785_tagged_legs.jsonl | jq -n -c 'reduce inputs as $r ({tw:{}, L:[]}; if ($r|has("cs")) then .L += [$r | {d, f, sp, lg, stem, k, a, y, r1, r2, cls, cs}] else .tw[$r.c] = {tw:$r.tw, d:$r.d, f:$r.f, tn:$r.tn} end) | .tw as $T | [.L[] | . as $l | .cs[] | {c:., d:$l.d, f:$l.f, sp:$l.sp, lg:$l.lg, stem:$l.stem, k:$l.k, a:$l.a, y:$l.y, r1:$l.r1, r2:$l.r2, cls:$l.cls}] | group_by(.c) | map({c:.[0].c, d:.[0].d, f:.[0].f, won:$T[.[0].c].tw, tn:$T[.[0].c].tn, nl:length, miss:(map(select(.y==0))|length), ex:(map(.a)|reduce .[] as $x (1; . * $x)), r1:(map(.r1)|any), r2:(map(.r2)|any), cbb:(map(.sp=="cbb")|any), nflag:(map(select(.r1 or .r2))|length), stems:(map(.stem)|unique), legs:(map(.lg))}) | .[]' > /workspace/master-betting/research/claude_architect/reports/CLA-785_scripts/tk785_tickets.jsonl
```

### W1c ticket summary (console)

```
jq -s -c 'def tt: length as $n | {n:$n, won:(map(select(.won==true))|length), exp:(map(.ex)|add*100|round/100), nl:(map(.nl)|add/$n*10|round/10), miss1:(map(select(.miss==1))|length), ex_mean:(map(.ex)|add/$n*10000|round/100)}; {all:tt, consistency:(map(select((.miss==0) != (.won==true)))|length), by_flag:(group_by(.r1 or .r2)|map({flag:(.[0].r1 or .[0].r2)} + tt)), by_flag_nocbb:(map(select(.cbb|not))|group_by(.r1 or .r2)|map({flag:(.[0].r1 or .[0].r2)} + tt)), by_fold_flag:(group_by([.f, (.r1 or .r2)])|map({k:(.[0].f + "/" + ((.[0].r1 or .[0].r2)|tostring))} + tt)), nflag_dist:(group_by(.nflag)|map([.[0].nflag, length]))}' /workspace/master-betting/research/claude_architect/reports/CLA-785_scripts/tk785_tickets.jsonl
```

Result: 254 tickets, 6 won against Σ Π ask 9.46. Clean tickets: 40, 1 won against 5.38 expected. Flagged tickets: 214, 5 won against 4.08. NCAAB excluded: clean 35 (1 won against 4.09), flagged 117 (5 against 2.82). Consistency: 5 tickets where `miss==0` disagrees with `ticket_won`, all from void or unfinalized legs that the extract drops.

### W1d single-miss attribution and stem kill share (console)

```
jq -s -c '[.[] | . as $l | .cs[] | {c:., d:$l.d, f:$l.f, sp:$l.sp, stem:$l.stem, a:$l.a, y:$l.y, fl:($l.r1 or $l.r2), r1:$l.r1, nt:$l.nt}] | . as $A | {single_miss:(group_by(.c) | map(select((map(select(.y==0))|length)==1)) | map(map(select(.y==0))[0]) | {n:length, flagged:(map(select(.fl))|length), r1:(map(select(.r1))|length), flagged_cbb:(map(select(.fl and .sp=="cbb"))|length), by_fold:(group_by(.f)|map([.[0].f, length, (map(select(.fl))|length)]))}), kill:($A | group_by(.d) | map(.[0].nt as $nt | .[0].d as $d | (map(.c)|unique|length) as $ntk | group_by(.stem) | map({stem:.[0].stem, killed:(map(select(.y==0)|.c)|unique|length), carried:(map(.c)|unique|length)}) | {d:$d, nt:$nt, max_kill_share:((map(.killed)|max)/$nt*100|round), max_carry_share:((map(.carried)|max)/$nt*100|round), stems_kill_gt50:(map(select(.killed > $nt/2))|length)}) | {dates:length, dates_with_stem_killing_gt50:(map(select(.stems_kill_gt50 > 0))|length), rows:.})}' /workspace/master-betting/research/claude_architect/reports/CLA-785_scripts/t785_tagged_legs.jsonl
```

### W1b → `w1b_nocbb_and_nesting.json`

```
jq -s -c 'def st: length as $n | if $n==0 then {n:0} else ([.[]|.y-.p]|add) as $sr | (group_by(.g)|map([.[]|.y-.p]|add|.*.)|add) as $vg | {n:$n, g:(map(.g)|unique|length), hit:(map(.y)|add/$n*1000|round/10), p:(map(.p)|add/$n*1000|round/10), gap:(100*$sr/$n*10|round/10), se:(($vg|sqrt)/$n*1000|round/10), brier:(map((.y-.p)*(.y-.p))|add/$n*100000|round/100000)} end; map(select(.sp != "cbb")) | map(.fl = (.r1 or .r2)) | {nocbb_flag:(group_by(.fl)|map({fl:.[0].fl} + st)), nocbb_r1r2:(group_by([.r1,.r2])|map({k:([.[0].r1,.[0].r2]|tostring)} + st)), nocbb_fold:(group_by([.f,.fl])|map({k:(.[0].f+"/"+(.[0].fl|tostring))} + st)), nocbb_sport_flag:(group_by([.sp,.fl])|map({k:(.[0].sp+"/"+(.[0].fl|tostring))} + st)), step:(map(select(.nr >= 2)) | group_by(.stem) | map({sp:.[0].sp, cls:.[0].cls, a1:(map(select(.rk==1))[0].a), a2:(map(select(.rk==2))[0].a), y1:(map(select(.rk==1))[0].y), y2:(map(select(.rk==2))[0].y)}) | map(select(.a1 != null and .a2 != null)) | group_by(.sp) | map({sp:.[0].sp, stems:length, a1:(map(.a1)|add/length*1000|round/10), a2:(map(.a2)|add/length*1000|round/10), y1:(map(.y1)|add/length*1000|round/10), y2:(map(.y2)|add/length*1000|round/10), both_miss:(map(select(.y1==0 and .y2==0))|length), safest_miss:(map(select(.y1==0))|length), tighter_miss:(map(select(.y2==0))|length)}))}' /workspace/master-betting/research/claude_architect/reports/CLA-785_scripts/t785_tagged_legs.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-785_scripts/w1b_nocbb_and_nesting.json
```

### W4 → `w4_class_band_fold.json`

```
jq -s -c 'def st: length as $n | if $n==0 then {n:0} else ([.[]|.y-.p]|add) as $sr | (group_by(.g)|map([.[]|.y-.p]|add|.*.)|add) as $vg | {n:$n, g:(map(.g)|unique|length), hit:(map(.y)|add/$n*1000|round/10), p:(map(.p)|add/$n*1000|round/10), gap:(100*$sr/$n*10|round/10), se:(($vg|sqrt)/$n*1000|round/10), brier:(map((.y-.p)*(.y-.p))|add/$n*100000|round/100000)} end; map(select(.a >= 0.85)) | map(.band = (if .a >= 0.96 then "96+" elif .a >= 0.90 then "90-96" else "85-90" end)) | {cls_band:(group_by([.cls,.band]) | map({k:(.[0].cls+"/"+.[0].band)} + st)), cls_band_fold:(map(select(.cls=="prot_yes" or .cls=="yes_unprot" or .cls=="no_ceiling" or .cls=="total_no")) | group_by([.cls,.band,.f]) | map({k:(.[0].cls+"/"+.[0].band+"/"+.[0].f)} + st)), sport_prot:(map(select(.cls=="prot_yes" or .cls=="yes_unprot")) | group_by([.sp,.cls,(.band=="96+")]) | map({k:(.[0].sp+"/"+.[0].cls+"/"+(if .[0].band=="96+" then "96+" else "lt96" end))} + st)), nocbb_90:(map(select(.sp != "cbb" and .a >= 0.90)) | group_by(.cls) | map({k:.[0].cls} + st))}' /workspace/master-betting/research/claude_architect/reports/CLA-785_scripts/t785_tagged_legs.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-785_scripts/w4_class_band_fold.json
```

### W5 → `w5_rescreen_folds.json`

```
jq -s -c 'def st: length as $n | if $n==0 then {n:0} else ([.[]|.y-.p]|add) as $sr | (group_by(.g)|map([.[]|.y-.p]|add|.*.)|add) as $vg | {n:$n, g:(map(.g)|unique|length), hit:(map(.y)|add/$n*1000|round/10), p:(map(.p)|add/$n*1000|round/10), gap:(100*$sr/$n*10|round/10), se:(($vg|sqrt)/$n*1000|round/10), brier:(map((.y-.p)*(.y-.p))|add/$n*100000|round/100000)} end; map(select(.bl > 0 and (.al - .bl) <= 0.0501 and .al < 0.98 and .n >= 2 and (.hf/200) >= 0.85)) | map(.f = (if .d < "2026-12-08" then "F1" elif .d < "2026-12-15" then "F2" elif .d < "2026-12-22" then "F3" else "F4" end) | .cls = (if .s=="ncaab" then .mk else .s + "_props" end) | .pf = (.hf/200) | .p = (.hl/200) | .dm = (.hl - .hf) | .mv = (if .dm <= -4 then "fell" elif .dm >= 4 then "rose" else "flat" end)) | {fold_cls:(map(select(.mv != "flat")) | group_by([.cls,.mv,.f]) | map({k:(.[0].cls+"/"+.[0].mv+"/"+.[0].f), n:length, brier_first:(map((.y-.pf)*(.y-.pf))|add/length*100000|round/100000), brier_last:(map((.y-.p)*(.y-.p))|add/length*100000|round/100000), hit:(map(.y)|add/length*1000|round/10), first:(map(.pf)|add/length*1000|round/10), last:(map(.p)|add/length*1000|round/10)})), wf_offset:(map(select(.s=="ncaab" and .mv=="fell")) as $N | ["F2","F3","F4"] | map(. as $F | ($N|map(select(.f < $F))) as $tr | ($N|map(select(.f == $F))) as $te | (($tr|map(.y - .p)|add)/($tr|length)) as $off | {fold:$F, ntr:($tr|length), nte:($te|length), off:($off*1000|round/10), brier_mid:($te|map((.y-.p)*(.y-.p))|add/length*100000|round/100000), brier_off:($te|map(((.p+$off)|if . > 0.995 then 0.995 else . end) as $q | (.y-$q)*(.y-$q))|add/length*100000|round/100000)}))}' /workspace/master-betting/research/claude_architect/reports/CLA-687_scripts/lp687.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-785_scripts/w5_rescreen_folds.json
```

### W6 → `w6_rolling_cdf_seasonal.json` (background, about 2 minutes)

```
jq -s -c 'def st: length as $n | if $n==0 then {n:0} else ([.[]|.y-.p]|add) as $sr | (group_by(.g)|map([.[]|.y-.p]|add|.*.)|add) as $vg | {n:$n, g:(map(.g)|unique|length), hit:(map(.y)|add/$n*1000|round/10), p:(map(.p)|add/$n*1000|round/10), gap:(100*$sr/$n*10|round/10), se:(($vg|sqrt)/$n*1000|round/10), brier:(map((.y-.p)*(.y-.p))|add/$n*100000|round/100000)} end; def cge($A; $x): ($A|length) - (($A|bsearch($x - 0.25)) | if . < 0 then (-1 - .) else . end); map(select(.sp=="nfl" or .sp=="mlb" or .sp=="nhl") | select((.sp=="nfl" and .d >= "2026-12-24")|not)) | map(.ss = ((.d[0:4]|tonumber) - (if .sp != "mlb" and .d[5:7] < "08" then 1 else 0 end)) | .x = (if .sp=="nhl" then .T else (.T - .L) end) | .base = (if .sp=="nhl" then 0 else .L end)) | group_by(.sp) | map(.[0].sp as $sp | ({nfl:3, mlb:1, nhl:1}[$sp]) as $s | . as $G | ($G|map(.ss)|unique) as $SS | [ $SS[] as $S | select(($sp=="nfl" and $S >= 2013) or ($sp=="mlb" and $S >= 2024) or ($sp=="nhl" and $S >= 2024)) | (["exp","roll"][]) as $sch | ($G | map(select(.ss < $S and ($sch=="exp" or .ss >= ($S - (if $sp=="nfl" then 3 else 1 end))))) | map(.x) | sort) as $A | ($A|length) as $na | $G[] | select(.ss == $S) | . as $g | (["no","yes"][]) as $sd | ([range(-25;26)] | map((($g.base|floor) + .*$s) as $K | (if $sp=="nhl" then $K else ($K - $g.base) end) as $xk | (cge($A; $xk)/$na) as $pge | {K:$K, p:(if $sd=="yes" then $pge else 1 - $pge end), y:(if $sd=="yes" then (if $g.T >= $K then 1 else 0 end) else (if $g.T < $K then 1 else 0 end) end)}) | map(select(.p <= 0.97 and .p >= 0.90)) | sort_by(-.p)) as $L | select(($L|length) >= 1) | {sp:$sp, S:$S, sch:$sch, sd:$sd, g:$g.d, L:$L} ] | . as $R | {sp:$sp, cells:($R | group_by([.sch,.sd]) | map({k:(.[0].sch+"/"+.[0].sd), safest:(map(.L[0] + {g:.g})|st), all_admitted:(map(. as $r | .L[] | . + {g:$r.g})|st)})), by_season_yes_exp:($R | map(select(.sch=="exp")) | group_by([.sd,.S]) | map({k:(.[0].sd+"/"+(.[0].S|tostring))} + (map(.L[0] + {g:.g})|st|{n,gap,se})))})' /workspace/master-betting/research/claude_architect/reports/CLA-550_scripts/a3_games_unified.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-785_scripts/w6_rolling_cdf_seasonal.json
```

The training windows:
- **NFL:** the season is the year, minus 1 for January to July. It tests 2013–2026. The expanding scheme trains on all prior seasons from 2010; the rolling scheme trains on the prior 3.
- **MLB:** it tests 2024 and 2025 (2025 runs only to Aug 16). Expanding uses all prior seasons; rolling uses the prior 1.
- **NHL:** there is no close line in this table, so the model is the unconditional CDF of the total T. It tests the 2024, 2025 and 2026 seasons. Expanding uses all prior seasons; rolling uses the prior 1.

Despite its name, `by_season_yes_exp` holds both sides.

### W6b → `w6b_expanding_cdf_inseason.json` (background)

```
jq -s -c 'def st: length as $n | if $n==0 then {n:0} else ([.[]|.y-.p]|add) as $sr | (group_by(.g)|map([.[]|.y-.p]|add|.*.)|add) as $vg | {n:$n, g:(map(.g)|unique|length), hit:(map(.y)|add/$n*1000|round/10), p:(map(.p)|add/$n*1000|round/10), gap:(100*$sr/$n*10|round/10), se:(($vg|sqrt)/$n*1000|round/10), brier:(map((.y-.p)*(.y-.p))|add/$n*100000|round/100000)} end; def cge($A; $x): ($A|length) - (($A|bsearch($x - 0.25)) | if . < 0 then (-1 - .) else . end); map(select(.sp=="nba" or .sp=="ncaab" or .sp=="ncaaf")) | map(.x = (.T - .L) | .wk = ((.d + "T00:00:00Z" | fromdateiso8601) / 604800 | floor)) | group_by(.sp) | map(.[0].sp as $sp | ({nba:2, ncaab:4, ncaaf:3}[$sp]) as $s | . as $G | [ ($G|map(.wk)|unique)[] as $W | ($G | map(select(.wk < $W)) | map(.x) | sort) as $A | ($A|length) as $na | select($na >= 100) | $G[] | select(.wk == $W) | . as $g | (["no","yes"][]) as $sd | ([range(-25;26)] | map((($g.L|floor) + .*$s) as $K | (cge($A; $K - $g.L)/$na) as $pge | {K:$K, p:(if $sd=="yes" then $pge else 1 - $pge end), y:(if $sd=="yes" then (if $g.T >= $K then 1 else 0 end) else (if $g.T < $K then 1 else 0 end) end)}) | map(select(.p <= 0.97 and .p >= 0.90)) | sort_by(-.p)) as $L | select(($L|length) >= 1) | {sd:$sd, g:$g.d, L:$L} ] | {sp:$sp, cells:(group_by(.sd) | map({k:.[0].sd, safest:(map(.L[0] + {g:.g})|st), all_admitted:(map(. as $r | .L[] | . + {g:$r.g})|st)}))})' /workspace/master-betting/research/claude_architect/reports/CLA-550_scripts/a3_games_unified.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-785_scripts/w6b_expanding_cdf_inseason.json
```

### W7 → `w7_kappa_terciles.json`

```
jq -s -c 'def st: length as $n | if $n==0 then {n:0} else ([.[]|.y-.p]|add) as $sr | (group_by(.g)|map([.[]|.y-.p]|add|.*.)|add) as $vg | {n:$n, g:(map(.g)|unique|length), hit:(map(.y)|add/$n*1000|round/10), p:(map(.p)|add/$n*1000|round/10), gap:(100*$sr/$n*10|round/10), se:(($vg|sqrt)/$n*1000|round/10), brier:(map((.y-.p)*(.y-.p))|add/$n*100000|round/100000)} end; map(select(.bl > 0 and (.al - .bl) <= 0.0501 and .al < 0.98 and (.hl/200) >= 0.90)) | map(.f = (if .d < "2026-12-08" then "F1" elif .d < "2026-12-15" then "F2" elif .d < "2026-12-22" then "F3" else "F4" end) | .cls = (if .s=="ncaab" then "ncaab_lines" else .s + "_props" end) | .p = (.hl/200) | .kap = ((.al|log)/(.p|log))) | group_by(.cls) | map(.[0].cls as $c | (map(.kap)|sort) as $K | ($K[(length/3|floor)]) as $t1 | ($K[(2*length/3|floor)]) as $t2 | map(.kt = (if .kap < $t1 then "k_lo" elif .kap < $t2 then "k_mid" else "k_hi" end)) | {cls:$c, t1:($t1*1000|round/1000), t2:($t2*1000|round/1000), terc:(group_by(.kt)|map({k:.[0].kt} + st)), fold_hi_minus_lo:(group_by(.f)|map(.[0].f as $f | (map(select(.kt=="k_hi"))|st) as $h | (map(select(.kt=="k_lo"))|st) as $l | {f:$f, hi_gap:$h.gap, lo_gap:$l.gap, nh:$h.n, nl:$l.n}))})' /workspace/master-betting/research/claude_architect/reports/CLA-687_scripts/lp687.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-785_scripts/w7_kappa_terciles.json
```

### W8 Dabble pass (console)

This is the fixed version. The first run failed to parse `early:.[0].date < "…"`, which needs parentheses.

```
jq -s -c 'map(select(.date < "2026-12-27")) | {slips:(map(.slip_id)|unique|length), legs:length, per_slip:(group_by(.slip_id)|map(length)|group_by(.)|map([.[0],length])), sameplayer:(group_by(.slip_id) | map(group_by(.player) | map(select(length >= 2))) | add | {pairs:length, both_hit:(map(select(all(.[]; .hit==1)))|length), any_miss:(map(select(any(.[]; .hit==0)))|length), both_miss:(map(select(all(.[]; .hit==0)))|length), exp_both_miss:(map(reduce .[] as $l (1; . * (1 - $l.p)))|add*100|round/100), exp_any_miss:(map(1 - reduce .[] as $l (1; . * $l.p))|add*100|round/100)}), calib:(group_by(if .p >= 0.9 then "90+" elif .p >= 0.8 then "80-90" else "lt80" end) | map({b:(.[0].p|if . >= 0.9 then "90+" elif . >= 0.8 then "80-90" else "lt80" end), n:length, hit:(map(.hit)|add/length*1000|round/10), p:(map(.p)|add/length*1000|round/10)})), by_half:(group_by(.date < "2026-12-05") | map({early:(.[0].date < "2026-12-05"), n:length, hit:(map(.hit)|add/length*1000|round/10), p:(map(.p)|add/length*1000|round/10), slips:(map(.slip_id)|unique|length)}))}' /workspace/master-betting/research/claude_architect/reports/CLA-055_scripts/legs_graded.jsonl
```

Result: 44 slips and 704 legs. Only 34 slips have 16 legs; the others have 14, 15, 18, 19 or 20. There was 1 same-player pair, and it hit. By model band, 90c+ hit 92.3 against p 92.3 (n 13), 80–90 hit 55.6 against 84.7 (n 27), and under 80 hit 58.4 against 59.1 (n 664).

### Ledger max |z| program

```
jq -c '[.. | objects | select(has("gap") and has("se") and has("n")) | select(.se > 0 and .n >= 20) | (.gap/.se) | if 0 > . then (0 - .) else . end] | {cells:length, max:(max*100|round/100)}' <each w*.json>
```

## Golden values (for checking a re-run)

- W1: unique legs 5,032; R1 609; R2 144.
  - By flag: R1 gap −2.5 (SE 2.0); R2-only −5.5 (3.3); clean −0.4 (0.6).
  - By fold, flagged legs: F1 +0.3, F2 −10.2, F3 −10.5, F4 +2.1.
- W1b (NCAAB excluded): flagged gap −1.0 (SE 2.1, n 455); clean −0.3 (0.7, n 3,943).
  - Nesting: in every stem whose safest rung missed, the tighter rung also missed. NBA 10 of 10, NFL 6 of 6, NHL 3 of 3.
  - Safest → next ask: NBA 91.9 → 81.7, NFL 90.9 → 82.8, NHL 89.0 → 75.6.
- Tickets: 254, of which 214 are flagged (any R1 or R2). 6 won in total.
- Single-miss tickets: 21, and **0** of their misses are flagged legs.
- Kill share: on 5 of 17 dates, a single stem killed more than 50% of the wave's tickets.
- W4:
  - `*PROT` YES at 96c+: 85 legs, hit 100 against an ask of 97.6 (+2.4, SE 0.5).
  - `*PROT` YES at 90–96: −7.2 (SE 2.7), with F3 −7.3 and F4 −7.2.
  - `*PROT` YES at 85–90: −3.3 (SE 2.4).
  - NO ceilings at 90–96: +0.5 (SE 0.9, n 1,046).
- W5: the NCAAB walk-forward faller offset changes Brier by +0.00059 (F2), −0.00002 (F3) and −0.00159 (F4), which is null.
- W6:
  - NFL expanding YES safest +0.3 (SE 0.3); rolling +0.2.
  - MLB expanding YES safest +2.0 (SE 0.3); by season 2024 +3.0 (0.4) and 2025 +0.5 (0.5); rolling +1.5.
  - NHL expanding NO safest +0.1 (SE 0.4).
- W6b: NBA in-season YES safest +2.8 (SE 0.8, 34 dates); NCAAB −0.1 / +0.4; NCAAF −0.1 / +1.9.
- W7: low-κ legs have higher mids (NBA 93.8 against 91.9 for high κ). hit − mid by κ tercile ranges from −0.3 to +2.1, so κ carries no accuracy signal.

## Desk-check notes on the jq stages (known caveats)

1. **The wave is the date**, not date × tag. R2's cap therefore counts every ticket placed that day. A date that had several waves gets a looser cap than a per-wave cap would give.
2. **The R2 cap** is `max(1, floor(nt/2))` when `nt ≥ 2`, and 99 for a single-ticket date. With 3 tickets the cap is 1, so a stem on 2 of 3 tickets (67%) is flagged, which matches "≤ 50%". With 2 tickets, a stem on both is flagged.
3. **Total stems are split by side.** YES Over K and NO Over K′ on the same game are separate stems. They are dependent but not nested on one side, so R1 does not catch an Over/Under bracket.
4. **The ticket `ex` (Π ask) leaves out void and unfinalized legs.** That overstates ex slightly for 5 tickets. 13 ledger combos drop out entirely (267 → 254) because every leg is void or unfinalized or has a null ask.
5. **W6 NHL uses the unconditional total T**, with no line. It is unclear whether this table's T includes the shootout goal; Kalshi KXNHLTOTAL counts it (CLA-585). Shootout games may therefore be misgraded at the strike that equals regulation-plus-OT goals + 1.
   - The NHL `exp/yes` cell is absent because no expanding-CDF YES rung fell inside 0.90–0.97. It is not missing data.
6. **W7 tercile cut points use the whole sample (all folds).** This is descriptive, not a selection rule. A forward κ rule would need cut points from earlier folds.
7. **W6 and W6b cluster the SE by date.** For NFL and MLB, many games share a date, so the SE is conservative relative to game clustering. For W6b NBA there are only 34 dates.
8. **W8 Dabble bands are model-p bands** on historical slips, not a v755 rule test. The 80–90 cell (n 27, z ≈ −4.2, unclustered) is a stale slip-builder probability.
