# CLA-202 helper files

Report: `../cla-202_walk_forward_validation_top_120_scored_threads.md`. Written 2026-12-27.

Every number tagged [M] in the report came from the inline `jq` programs below (Python and DuckDB are refused in the parallel runner). No SQLite database was opened. The Python in report section 8.4 has **not been executed**.

`R` = `research/claude_architect/reports`. Each program is one line when run; run from the repo root as `jq -s -c '<program>' <file>`.

## Files

| File | Rows | Content |
|---|---|---|
| `labels.psv` | 120 | `rank|thread id|scope|type|outcome|briefs` for the 120 rows of `research/discovery/reddit_alpha/catalog.md:503-626`. Scope: S6, GEN, XS, PM, OFF. Type: CLAIM, METHOD, METRIC, TOOL, NONE. Outcome: RULE, LEAD, NULL, NEW, NODATA, NOLEG, EXCL. Labels are judgment |
| `labels.jsonl` | 120 | Same, as `{r, id, sc, ty, oc, ref}` |

## Shared definitions

```
def cse(k; f): (group_by(k) | map({n:length, s:(map(f)|add)})) as $g | ($g|map(.n)|add) as $n | (($g|map(.s)|add)/$n) as $mu | ($g|length) as $D | (if $D>1 then (((($g|map((.s - .n*$mu)|.*.)|add) * $D/($D-1))|sqrt)/$n) else null end);
def phi: . as $z | (if $z<0 then (0-$z) else $z end) as $x | (1/(1+0.2316419*$x)) as $t | (((0-($x*$x)/2)|exp)/2.5066282746) as $pdf | (1 - $pdf*(0.319381530*$t - 0.356563782*$t*$t + 1.781477937*$t*$t*$t - 1.821255978*$t*$t*$t*$t + 1.330274429*$t*$t*$t*$t*$t)) as $c | (if $z<0 then (1-$c) else $c end);
```

`cse` is the cluster-robust standard error of a mean (clusters `k`, row value `f`). `phi` is the normal CDF.

## P1. Agreement cells (report 4.1) — `R/CLA-103_scripts/panel_trk.jsonl`

```
<cse> map(select(.c!=null and .m!=null)) | map(. + {cell:(if .c>=0.9 and .m>=0.9 then "both" elif .c>=0.9 then "model_only" elif .m>=0.9 then "mid_only" else "neither" end), w:(if .d<="2026-12-14" then "W1" else "W2" end)}) | map(select(.cell!="neither")) | group_by([.sp,.cell,.w]) | map({k:(.[0]|[.sp,.cell,.w]|join("/")), n:length, hit:((map(.y)|add)/length), c:((map(.c)|add)/length), m:((map(.m)|add)/length), bc:((map((.y-.c)|.*.)|add)/length), bm:((map((.y-.m)|.*.)|add)/length), gap_m_se:cse(.d; .y - .m)}) | .[]
```

Check: `ncaab/model_only/W1` n 707, hit 0.825, c 0.931, m 0.837. `nba/both/W2` n 1541, hit 0.938.

Rule summary: select `.c>=0.9`, `.m>=0.9`, or both, group by `.sp`. Check: NCAAB 4,638 / 4,821 / 3,510 legs at 91.6 / 94.3 / 94.6%.

Dec 26 holdout: same cell program on `R/CLA-188_scripts/dv_rows.jsonl` with `select(.d=="2026-12-26")`, clustered on `.g`. Check: `nba/both` n 254, hit 0.933; no NCAAB rows.

## P2. Track-record confidence gate (report 4.2, Test A) — `panel_trk.jsonl`

```
<phi> <cse> def bk($p): (if $p>=0.88 then "A_conf_pos" elif $p<=0.12 then "C_conf_neg" else "B_between" end); (map(select(.a>=0.85 and .m!=null)) | map(. + {r:(.y - .m), cell:([.sp,.fam,.sd,(if .a<0.9 then "85" elif .a<0.95 then "90" else "95" end)]|join("/"))})) as $rows | [ ("2026-12-09","2026-12-13","2026-12-17","2026-12-21") as $T | ($T[8:10]|tonumber) as $t | ($rows | map(select(.d > $T and ((.d[8:10]|tonumber) <= ($t+4)))) | group_by(.cell) | map({key:.[0].cell, value:{n:length, s:(map(.r)|add)}}) | from_entries) as $te | ($rows | map(select(.d <= $T)) | group_by(.cell))[] | select(length>=100) | .[0].cell as $c | select(($te[$c]|.n?) != null and $te[$c].n >= 20) | length as $n | ((map(.r)|add)/$n) as $mu | ((((map(.r*.r)|add)/$n - $mu*$mu)/$n)|sqrt) as $si | cse(.d; .r) as $sd | {T:$T, c:$c, n:$n, mu:$mu, pi:(if $si>0 then (($mu/$si)|phi) else 0.5 end), pd:(if ($sd!=null and $sd>0) then (($mu/$sd)|phi) else 0.5 end), tn:$te[$c].n, ts:$te[$c].s} ] as $cf | ("pi","pd") as $w | $cf | group_by(bk(.[$w])) | map({w:$w, bucket:bk(.[0][$w]), cellfolds:length, train_n:(map(.n)|add), train_gap:((map(.mu*.n)|add)/(map(.n)|add)), test_n:(map(.tn)|add), test_gap:((map(.ts)|add)/(map(.tn)|add)), share_pos:((map(select(.ts>0))|length)/length)}) | .[]
```

`r:(.y - .m)` scores against the mid; replace with `(.y - .a)` for the ask. The test standard error clusters on cell-fold (`{n: tn, s: ts}`).

Check (mid, `pi`): 7 / 83 / 6 cell-folds; test gap −0.0170 / +0.0022 / +0.0069. Check (ask, `pi`): 4 / 68 / 24; −0.0377 / −0.0095 / −0.0056.

## P3. Class table and error clustering (report 4.2 Test B, section 5) — `R/CLA-103_scripts/panel_plc.jsonl`

```
<cse> <phi> def summ: length as $n | ((map(.y - .a)|add)/$n) as $mu | ((((map((.y - .a)|.*.)|add)/$n - $mu*$mu)/$n)|sqrt) as $si | {n:$n, D:(map(.d)|unique|length), G:(map(.g)|unique|length), hit:((map(.y)|add)/$n), ask:((map(.a)|add)/$n), gap:$mu, se_iid:$si, se_date:cse(.d; .y - .a), se_game:cse(.g; .y - .a)}; map(select(.a!=null and .a>=0.9)) | map(. + {cls:(.fam|ascii_upcase|if test("TOTAL") then "LINE" elif test("SPREAD") then "LINE" elif test("GAME|MONEYLINE|WINNER") then "LINE" else "PROP" end)}) | {all:summ, prot_yes:(map(select(.prot==true))|summ), std_yes_prop:(map(select(.prot!=true and .sd=="yes" and .cls=="PROP"))|summ), no_prop:(map(select(.sd=="no" and .cls=="PROP"))|summ), lines_ex_ncaab:(map(select(.cls=="LINE" and .sp!="ncaab"))|summ), totals_ex_ncaab:(map(select((.fam|ascii_upcase|test("TOTAL")) and .sp!="ncaab"))|summ), lines_ncaab:(map(select(.cls=="LINE" and .sp=="ncaab"))|summ), a97:(map(select(.a>=0.97))|summ)}
```

Check: `all` n 2998, gap −0.0064, se_iid 0.0048, se_game 0.0055. `prot_yes` n 264, hit 0.875. `no_prop` n 1607, gap +0.0018.

Protected floors on matched dates: filter YES props at 0.90+, take the set of dates with `prot==true`, and group standard YES legs into same dates / other December / before December. Check: 264 / 42 / 261 / 357 legs at 87.5 / 90.5 / 90.4 / 94.1%.

Ticket-leg rows: `R/CLA-177_scripts/tl.jsonl`, `select(.a!=null and .a>=0.9 and (.o=="hit" or .o=="miss"))`, `y = (.o=="hit")`, leg key `.m+"|"+.s+"|"+.d`; `cse` on leg key, `.g`, `.d`. Check: 5,292 rows, 3,061 legs, gap −0.0140, SE 0.0038 / 0.0068 / 0.0082 / 0.0066 (independent / leg / game / date); copies per leg 1.71 (hits), 1.91 (misses).

## P4. Closing-line value (report 4.3) — `R/CLA-090_scripts/legs_fl.jsonl`

Fields: `fa`, `fm` first ask and mid; `lm` last pre-game mid; `hit`; date is `.tip[0:10]` (moneyline and spread rows have no `d`).

Move buckets (Test A) and sport totals (Test B):

```
<cse> map(select(.fa!=null and .lm!=null and .fa>=0.9)) | map(. + {d:(.tip[0:10]), b:(((.lm - .fm)*1000|round) as $v | if $v<=(0-30) then "1_dn3+" elif $v<=(0-10) then "2_dn1to3" elif $v<10 then "3_flat" elif $v<30 then "4_up1to3" else "5_up3+" end)}) | (group_by([.s,.b]) | map(length as $n | {k:(.[0]|[.s,.b]|join("/")), n:$n, fa:((map(.fa)|add)/$n), lm:((map(.lm)|add)/$n), hit:((map(.hit)|add)/$n), se:cse(.d; .hit - .lm), hit_fa:((map(.hit - .fa)|add)/$n), clv:((map(.lm - .fa)|add)/$n)})), (group_by(.s) | map(length as $n | {k:("SD/"+.[0].s), n:$n, se_res_date:cse(.d; .hit - .fa), se_clv_date:cse(.d; .lm - .fa)})) | .[]
```

Check: `nba/3_flat` n 1876, lm 0.926, hit 0.929. `SD/nba` n 3731, se_res_date 0.0044, se_clv_date 0.0013.

Cell persistence (Test C): cells `[.s,.m,.sd,band(.fa)]` with `.fa>=0.85`, W1 `d<="2026-12-14"`, at least 50 legs per window; per cell `R1, C1, R2, C2` = mean `hit - fa` and mean `lm - fa` in each window; weighted (by W2 legs) correlations and RMSE of each predictor of `R2`. Check: 33 cells; RMSE 2.40 (zero), 2.09 (pooled W1 record), 2.36 (cell record), 2.01 (cell closing-line value), 1.85 (W2 closing-line value); noise floor 2.28; corr(C1, C2) 0.868.

## P5. Dabble agreement cells (report 4.4) — `R/CLA-111_scripts/wf_legs.jsonl`

`select(.a!=null and .pm!=null)`, cells at 0.70 on anchor `a` and raw model `pm`. Check: both 89 legs, hit 0.831; model only 32 legs, hit 0.563.

## P6. Census and triage score (report 3) — `labels.jsonl` and `research/discovery/reddit_alpha/posts.jsonl`

Band counts: `group_by` rank band on `labels.jsonl`. Check: outcome totals RULE 10, LEAD 1, NULL 14, NEW 6, NODATA 11, NOLEG 59, EXCL 19.

Triage score: `cat labels.jsonl posts.jsonl | jq -s -c '...'`, dispatching on `has("oc")` against `has("alpha_score")`; the score is the sum in report section 8.3 (regexes written with doubled backslashes inside the jq string). Check: top 40 by catalog score holds 21 leg-mappable rows, top 40 by the alternative 25; late-half top 15: 6 against 9.

## Traps met

- The catalog heading is a table, not a hypothesis; CLA-096 had already tested most of its content with Python. Start from `R/CLA-096_scripts/README.md` and the CLA-200 scorecard.
- A date-clustered error from 5 or 12 dates came out smaller than the independent error (protected floors, NCAAB lines). Use the game-clustered figure.
- Ticket-leg rows are not independent picks: errors computed on rows are too small by a factor of about two.
- "Predict zero" is a weak baseline for a record against the ask; the pooled half-spread (about −1.5 to −2 pp) is the fair constant.
