# CLA-755 scripts: cross-sport transfer of the CLA-723 leg-selection rules (pass 2)

Runner: Claude Architect worker 2, 2026-12-28, 09:14–09:45 PT. `python3` is not runnable in this runner, so every number comes from inline single-line `jq` programs run with absolute paths. `R=/workspace/master-betting/research/claude_architect/reports`. Every input is dated Dec 26 or earlier, or comes from finished past seasons. The Dec 27+ holdout stays sealed: NFL 2026 week ≥ 16 is dropped, and placed legs filter out `26DEC2[789]|26DEC3` tickers (the CLA-748 sealed-ticker trap).

## Shared stats definition (pasted into C1–C6)

```
def st: length as $n | if $n==0 then {n:0} else ([.[]|.y-.p]|add) as $sr | (group_by(.g)|map([.[]|.y-.p]|add|.*.)|add) as $vg | {n:$n, games:(map(.g)|unique|length), hit:(map(.y)|add/$n*1000|round/10), p:(map(.p)|add/$n*1000|round/10), gap:(100*$sr/$n*10|round/10), se:(($vg|sqrt)/$n*1000|round/10), brier:(map((.y-.p)*(.y-.p))|add/$n*100000|round/100000)} end;
```

`gap` = hit − p in pp; `se` is clustered by `.g` (game for C1–C4 and C6, date for C5). C5 labels the count `dates`.

## Outputs

| File | Test | Input |
|---|---|---|
| `c1_ncaab_line_ladder.json` | NCAAB spread/total rung ladders: safest vs tighter rung calibration at the tight last mid, rung cost, switch availability | `$R/CLA-687_scripts/lp687.jsonl` (ncaab rows) |
| `c2_nfl_rung_ladder.json` | NFL receptions / receiving yards / rushing yards rung ladders on walk-forward model probabilities (`p2`), Kalshi-like strikes | `$R/CLA-081_scripts/preds.jsonl` (kind p, 2022 to 2026 wk 15) |
| `c3_placed_rung_stacking.json` | Placed unique legs: stems (date, sport, player, stat, side) carrying ≥ 2 rungs across tickets, by sport | `research/loss_autopsy/legs_all.jsonl` |
| `c4_mlb_k_ladder.json` | MLB starter K ladders 3+ to 10+: walk-forward empirical P(K ≥ k │ as-of mean bucket), trained on earlier seasons, tested 2024 and 2025 | `$R/CLA-748_scripts/mlb_resid.jsonl` |
| `c5_total_strike_ladder.json` | Six-sport game-total strike ladders (Kalshi step: NBA 2, NCAAB 4, NFL 3, NCAAF 3, MLB 1, NHL 1), first half of dates trains the residual CDF, second half tests; band < 98c | `$R/CLA-550_scripts/a3_games_unified.jsonl` |
| `c5b_total_strike_ladder_97cap.json` | Same with the BOOSTER_ADMIT cap (p ≤ 0.97). **Use these numbers.** | same |
| `c6_width_rescreen_by_class.json` | Width / spread tax per class (NBA props, NHL props, NCAAB ML/spread/total), re-screen pass-through by class, NCAAB split-half | `lp687.jsonl` |
| `c7_nfl_yes96_supply.json`, `c7_mlb_yes96_supply.json` | YES floors at 96–98c (the `*PROT` price band): calibration and supply per slate | `preds.jsonl`, `mlb_resid.jsonl` |
| `multiple_testing_ledger.jsonl` | 213 looks, 0 promoted | |
| `xsport_rungs_755.py` | Unexecuted Python port of rules v755 and schema `cla755.xsport_rungs.v1`, with a unittest | |

## Programs (verbatim, `<st>` = shared definition above)

### C1 (NCAAB line ladder)

```
jq -s -c '<st> map(select(.s=="ncaab" and .mk != "moneyline" and .bl > 0 and (.al - .bl) <= 0.0501 and .al < 0.98) | .p = (.hl/200) | (.l|split(":")[0]|split("-")) as $t | .stem = ([.d, $t[0], $t[1], ($t[2]|gsub("[0-9]";"")), .sd]|join("|"))) | group_by(.stem) | map(sort_by(-.p) | to_entries | map(.value + {rk:(.key+1), nr:length})) | add | map(.band = (if .p >= 0.95 then "95-98" elif .p >= 0.90 then "90-95" elif .p >= 0.85 then "85-90" else "lt85" end)) | {calib:(map(select(.band != "lt85")) | group_by([.mk,.sd,.band,(if .rk==1 then "safest" else "tighter" end)]) | map({k:(.[0]|[.mk,.sd,.band,(if .rk==1 then "safest" else "tighter" end)]|join("/"))} + st)), cost:(group_by(.stem) | map(select(.[0].rk==1)) | map(select(length >= 2 and (map(select(.rk==1))[0].p) >= 0.90)) | map({mk:.[0].mk, sd:.[0].sd, p1:(map(select(.rk==1))[0].p), p2:(map(select(.rk==2))[0].p)}) | group_by([.mk,.sd]) | map({k:(.[0].mk+"/"+.[0].sd), stems:length, p1:(map(.p1)|add/length*1000|round/10), p2:(map(.p2)|add/length*1000|round/10), p2ge90:(map(select(.p2 >= 0.90))|length)})), avail:(map(select(.rk==1 and .p >= 0.90)) | group_by([.d,.sd]) | map(length) | {cells:length, mean:(add/length*10|round/10), min:min})}' $R/CLA-687_scripts/lp687.jsonl
```

Note: the `nr:length` field inside `to_entries | map(...)` evaluates to 2 (the entry object's key count). C1 never reads `nr`, so its results are unaffected; C3 had the same bug in its first run and was re-run with `length as $n` (below).

### C2 (NFL rung ladder)

```
grep '"kind":"p"' $R/CLA-081_scripts/preds.jsonl | jq -c -n '<st> [inputs | select(.s >= 2022 and ((.s==2026 and .w >= 16)|not))] | map(. as $r | (if .mk=="rec" then [0,1,2,3,4,5,6] elif .mk=="recy" then [1,3,4,5,6] else [0,2,4,5,6] end) as $I | (["no","yes"][]) as $sd | ($I | map({p:(if $sd=="yes" then $r.p2[.] else 1 - $r.p2[.] end), y:(if $sd=="yes" then $r.y[.] else 1 - $r.y[.] end), k:$r.ks[.]}) | map(select(.p < 0.98)) | sort_by(-.p)) as $L | select(($L|length) >= 1) | {mk:$r.mk, sd:$sd, s:$r.s, w:$r.w, g:$r.g, pid:$r.pid, L:$L}) | . as $R | {calib:([$R[] | . as $x | .L | to_entries[] | select(.value.p >= 0.85) | .value + {g:$x.g, mk:$x.mk, sd:$x.sd, h:(if $x.s <= 2024 then "H1" else "H2" end), rk:(if .key==0 then "safest" else "tighter" end), band:(if .value.p >= 0.95 then "95-98" elif .value.p >= 0.90 then "90-95" else "85-90" end)}] | group_by([.mk,.sd,.rk]) | map({k:(.[0]|[.mk,.sd,.rk]|join("/"))} + st + {H1:(map(select(.h=="H1"))|st|.gap), H2:(map(select(.h=="H2"))|st|.gap)})), cost:($R | map(select(.L[0].p >= 0.90 and (.L|length) >= 2)) | group_by([.mk,.sd]) | map({k:(.[0].mk+"/"+.[0].sd), stems:length, p1:(map(.L[0].p)|add/length*1000|round/10), p2:(map(.L[1].p)|add/length*1000|round/10), p2ge90:(map(select(.L[1].p >= 0.90))|length), p2ge85:(map(select(.L[1].p >= 0.85))|length)})), avail:($R | map(select(.L[0].p >= 0.90)) | group_by([.s,.w,.sd]) | map({sd:.[0].sd, n:(map(.pid)|unique|length), gm:(map(.g)|unique|length)}) | group_by(.sd) | map({sd:.[0].sd, slates:length, mean_players:(map(.n)|add/length*10|round/10), min:(map(.n)|min), mean_games:(map(.gm)|add/length*10|round/10)}))}'
```

Strike sets (index into `ks`): receptions 2,3,4,5,6,8,10; receiving yards 25,50,75,100,125; rushing yards 25,50,75,100,125. Index 7 (the book line) is excluded.

### C3 (placed rung stacking, corrected run)

```
jq -s -c '<st> map(select(.date < "2026-12-27" and (.ticker|test("26DEC2[789]|26DEC3")|not) and (.result=="hit" or .result=="miss") and .ask != null and .player != null and (.thr|type)=="number")) | map(.y = (if .result=="hit" then 1 else 0 end) | .p = .ask | .g = (.event_id // (.ticker|split("-")[1])) | .lg = (.ticker+":"+.side) | .stem = ([.date, .sport, .player, .stat, .side]|join("|"))) | group_by(.lg) | map(.[0] + {copies:length, tk:(map(.combo)|unique)}) | group_by(.stem) | map(length as $n | (map(.tk)|add|unique|length) as $nt | sort_by(if .side=="no" then -.thr else .thr end) | to_entries | map(.value + {rk:(.key+1), nr:$n, ntk:$nt})) | add | {by_sport:(...), calib:(map(select(.nr >= 2)) | group_by([.sport,.side,(if .rk==1 then "safest" else "tighter" end)]) | ...), single:(map(select(.nr == 1)) | group_by([.sport,.side]) | ...), tighter_all:(map(select(.rk >= 2)) | st), safest_multi_all:(map(select(.nr >= 2 and .rk == 1)) | st)}' research/loss_autopsy/legs_all.jsonl
```

(`...` = the same `{k, copies} + st` object pattern as in C1; the full body is in the session log.) The safest rung is the highest threshold for NO and the lowest for YES.

### C4 (MLB K ladder)

```
jq -s -c '<st> . as $A | [ (2024,2025) as $Y | ($A|map(select(.y < $Y))|group_by(.mk*2|round)|map(select(length >= 40) | {key:(.[0].mk*2|round|tostring), value:(. as $G | [range(0;16)] | map(. as $k | ($G|map(select(.k >= $k))|length)/($G|length)))})|from_entries) as $T | $A[] | select(.y==$Y) | . as $r | $T[(.mk*2|round|tostring)] as $c | select($c != null) | (["no","yes"][]) as $sd | ([range(3;11)] | map({k:., p:(if $sd=="yes" then $c[.] else 1 - $c[.] end), y:(if $sd=="yes" then (if $r.k >= . then 1 else 0 end) else (if $r.k < . then 1 else 0 end) end)}) | map(select(.p < 0.98)) | sort_by(-.p)) as $L | select(($L|length) >= 1) | {sd:$sd, Y:$Y, d:$r.d, g:$r.pk, pid:$r.pid, L:$L} ] | . as $R | {rows:length, calib:(...), cost:(...), avail:(...)}' $R/CLA-748_scripts/mlb_resid.jsonl
```

The training table uses only seasons before the test season (2023 → 2024; 2023–24 → 2025); `mk` is the as-of same-season mean K over ≥ 3 earlier starts.

### C5 / C5b (six-sport total strike ladders)

```
jq -s -c '<st> def ltc($A; $x): (($A|bsearch($x - 0.25)) as $b | if $b < 0 then (-1 - $b) else $b end); group_by(.sp) | map(.[0].sp as $sp | ({nba:2,ncaab:4,nfl:3,ncaaf:3,mlb:1,nhl:1}[$sp]) as $s | map(.L0 = (if .L == null then 6 else .L end)) | sort_by(.d) | (.[(length/2|floor)].d) as $cut | (map(select(.d < $cut)) | map(.T - .L0) | sort) as $A | ($A|length) as $na | map(select(.d >= $cut)) | map(. as $g | (["no","yes"][]) as $sd | ([range(-25;26)] | map((($g.L0|floor) + .*$s) as $K | (1 - ltc($A; $K - $g.L0)/$na) as $pge | {K:$K, p:(if $sd=="yes" then $pge else 1 - $pge end), y:(if $sd=="yes" then (if $g.T >= $K then 1 else 0 end) else (if $g.T < $K then 1 else 0 end) end)}) | map(select(.p <= 0.97 and .p >= 0.5)) | sort_by(-.p)) as $L | select(($L|length) >= 2) | {sp:$sp, sd:$sd, g:$g.d, L:$L})) | add | ...' $R/CLA-550_scripts/a3_games_unified.jsonl
```

C5 uses `.p < 0.98`; C5b uses `.p <= 0.97`. Residuals sit on a 0.5 grid, so `bsearch(x − 0.25)` never finds an element and the insertion point is the exact count below x (avoids the CLA-711 tie trap). NHL has no close line in this table, so `L0 = 6` (a constant-line stand-in, labelled crude).

### C6 (width and re-screen by class)

```
jq -s -c '<st> map(select(.bl > 0 and (.al - .bl) <= 0.0501 and .al < 0.98 and (.hl/200) >= 0.85) | .p = (.hl/200) | .w = ((.al - .bl)*100|round) | .cls = (if .s=="ncaab" then .mk else .s + "_props" end) | .h = (if .d < "2026-12-15" then "H1" else "H2" end)) | {width:(...), wshare:(group_by(.cls) | map({cls:.[0].cls, n:length, w1:((map(select(.w<=1))|length)/length*1000|round/10), wmean:(map(.w)|add/length*100|round/100), tax_mean:((map((.al|log) - (.p|log))|add/length)*10000|round/10000)})), rescreen:(map(select(.n >= 2 and (.hf/200) >= 0.85)) | map(.dm = (.hl - .hf)) | map(.mv = (if .dm <= -4 then "fell2c" elif .dm >= 4 then "rose2c" else "flat" end)) | group_by([.cls,.mv]) | map({k:(.[0].cls+"/"+.[0].mv), first:(...), gap_first:(...), brier_first:(...), brier_last:(...)} + st)), halves:(map(select(.s=="ncaab")) | group_by([.mk,.h]) | map({k:(.[0].mk+"/"+.[0].h)} + st))}' $R/CLA-687_scripts/lp687.jsonl
```

### C7 (YES 96–98c supply)

NFL: per player-game-market, the highest model `p2` rung in [0.96, 0.98) on the Kalshi-like strike set; per week, per game and by market. MLB: per start, the highest walk-forward P(K ≥ k) in [0.96, 0.98); per date.

## Golden values (for checking a re-run)

- C1 cost: spread NO 1,025 stems, p1 94.2, p2 88.2, p2ge90 353; total NO 497 / 93.0 / 90.1 / 301.
- C2 cost: rec NO 9,151 stems, 95.2 → 85.7; ry YES 825, 93.2 → 72.1, p2ge90 0.
- C3 by sport: NFL 23 of 56 stems multi-rung; NBA 74 of 1,932; NHL 14 of 705; NCAAB 20 of 533.
- C4: rows 15,392; NO cost 95.5 → 90.8 (p2ge90 5,667 of 7,031).
- C5b: NHL NO step 2.9 pp; MLB YES step 4.6 pp, p2ge90 44.2%.
- C7: NFL 1,073 legs, hit 96.4 vs 97.2; MLB 477, 94.3 vs 96.4.
