# CLA-415 scripts: NFL-10 (yards before contact) failure-mode and post-mortem review

Every program below ran as written: inline single-line `jq`, run from the repo root, December 27, 2026, 9:37–10:00 PM PT. `python3` was refused in this runner, so `nfl10_postmortem_lint.py` has **never been executed**. Its acceptance counts are listed in its docstring.

R = `/workspace/master-betting`. S = `R/research/claude_architect/reports/CLA-415_scripts`. Write paths out in full when you run these, because shell variables are refused in the runner.

**Seal.** Tickets come from `CLA-407_scripts/nfl_tickets_dedup.jsonl`, which keeps only tickets whose largest ticker date token is below 261227. The panel stage drops 2026 games dated 2026-12-27 or later before any outcome is emitted.

## Files

| File | Rows | What |
|---|---|---|
| `kickoffs_2026.jsonl` | 272 | 2026 NFL kickoffs (Kalshi team code, ET day, UTC kickoff, nflverse game id) |
| `rush_ticket_legs.jsonl` | 3,608 | Every leg of the 84 graded tickets that carry a `KXNFLRSHYDS*` leg. Each has timing (from UUIDv7 order id against kickoff); rushing legs also carry the YBC-proxy join (`eff`, `cell`, `nx`, `st`, `fav`, `pm`, `x`, `won`) |
| `floor85_legs.jsonl` | 1,462 | One floor leg per back-game (tightest CLA-081 M2 rung with p ≥ 0.85), 2022–2026, sealed at Dec 26, with `eff`, `cell`, `st`, team result |
| `nfl10_postmortem_lint.py` | — | Lint, counterfactual and shadow-row prototype (unexecuted) |

## Stage 1: kickoffs

```
grep -E '^2026_' data/_guardian_backfill/2026-12-26/nfl/nfl_games.csv | cut -d, -f1,5,7,8,10 | jq -R -c 'split(",") | {g:.[0], day:.[1], tm:.[2], away:.[3], home:.[4]} | select(.tm != "" and .tm != "NA") | {code:((({"JAX":"JAC","LA":"LAR"}[.away] // .away)) + (({"JAX":"JAC","LA":"LAR"}[.home] // .home))), day:.day, ko_utc:(((.day + "T" + .tm + ":00Z") | fromdateiso8601) + 18000), g}' > S/kickoffs_2026.jsonl
```

## Stage 2: ticket-leg table

```
cat R/research/claude_architect/reports/CLA-321_scripts/kx_rush_graded_legs.jsonl R/research/claude_architect/reports/CLA-407_scripts/fills_slim.jsonl R/research/claude_architect/reports/CLA-407_scripts/order_times.jsonl S/kickoffs_2026.jsonl R/research/claude_architect/reports/CLA-407_scripts/nfl_tickets_dedup.jsonl | jq -c -n 'def dayof: tostring | "20" + .[0:2] + "-" + .[2:4] + "-" + .[4:6]; reduce inputs as $r ({K:{},F:{},O:{},KO:{},T:[]}; if ($r|has("cell")) then .K[$r.tk+"|"+$r.side]=$r elif ($r|has("mult")) then .F[$r.combo]=$r elif ($r|has("oid")) then .O[$r.combo]=$r elif ($r|has("ko_utc")) then .KO[$r.code+"|"+$r.day]=$r.ko_utc elif ($r|has("legs")) then (if any($r.legs[]; .t|test("RSHYDS")) then .T += [$r] else . end) else . end) | . as $S | .T[] | . as $tk | ($S.F[$tk.combo] // {}) as $f | ($S.O[$tk.combo].ms // null) as $ms | $tk.legs[] | . as $l | ($l.t|test("RSHYDS")) as $isr | (($l.t|split("-")[1] // "")[7:]) as $code | (if $l.d == null then null else $S.KO[$code + "|" + ($l.d|dayof)] end) as $ko | {combo:$tk.combo, tag:($tk.tag // $f.tag), stake:($tk.stake // $f.stake), mult:$f.mult, pp:$f.pp, tres:$tk.tres, tnm:$tk.nmiss, tn:$tk.n, t:$l.t, s:$l.s, ser:$l.ser, o:$l.o, ask:$l.ask, d:$l.d, nfl:($l.t|test("^KXNFL")), isr:$isr, prot:($l.ser|test("PROT")), ko:$ko, placed:(if $ms == null then null else ($ms/1000|floor) end), lead_h:(if $ko == null or $ms == null then null else ((($ko - $ms/1000)/360|round)/10) end), timing:(if (($tk.tag // $f.tag // "")|test("LIVE")) then "LIVE" elif $ko == null or $ms == null then "UNK" elif ($ms/1000) < $ko then "PRE" else "LIVE" end)} + (if $isr then ($S.K[$l.t+"|"+$l.s] // {}) as $k | {thr:($l.t|split("-")|last|tonumber), nm:$k.nm, eff:$k.eff, cell:$k.cell, fav:$k.fav, nx:$k.nx, st:$k.st, pm:$k.pm, x:$k.x, won:$k.won, w:$k.w} else {} end)' > S/rush_ticket_legs.jsonl
```

Golden values: 3,608 rows. Of the 296 rushing ticket-legs, timing is PRE 236, LIVE 29, UNK 31; 246 have a YBC-proxy join (`eff` not null, including `thin`).

## Stage 3: floor-leg panel

```
cat S/kickoffs_2026.jsonl R/research/claude_architect/reports/CLA-321_scripts/rpg.jsonl | jq -c -n 'reduce inputs as $r ({D:{},R:[]}; if ($r|has("ko_utc")) then .D[$r.g]=$r.day else .R += [$r] end) | . as $S | .R[] | select(.s < 2026 or (($S.D[.g] // "2026-12-31") < "2026-12-27")) | . as $r | ([range(0; (.p|length))] | map(select($r.p[.] >= 0.85)) | last) as $i | select($i != null) | {g, s, w, nm, tm, thr:.ks[$i], p:.p[$i], y:.y[$i], x, nx, st, fav, won:(if .sc > .osc then 1 else 0 end), eff:(if .nx == null then "thin" elif .nx < 3.31 then "low" elif .nx < 3.83 then "mid" else "high" end), dog:(.fav != null and .fav <= -3.5), favd:(.fav != null and .fav >= 3.5)} | . + {cell:((if .eff=="low" then "L" else "N" end) + (if .dog then "D" else "N" end))}' > S/floor85_legs.jsonl
```

A 2026 game missing from the kickoff map defaults to "2026-12-31" and is therefore dropped, which errs on the side of the seal.

## Analysis passes (report section in brackets)

**A1. Ticket overview [§2].**
```
jq -s -c 'map(select(.o=="hit" or .o=="miss")) | group_by(.combo) | {tickets:length, won:(map(select(.[0].tres=="yes"))|length), med_legs:(map(length)|sort|.[length/2|floor]), with_rush_miss:(map(select(any(.[]; .isr and .o=="miss")))|length), rush_only_miss:(map(select((map(select(.o=="miss"))|length) > 0 and all(.[]|select(.o=="miss"); .isr)))|length), total_misses:(map(map(select(.o=="miss"))|length)|add), rush_misses:(map(map(select(.isr and .o=="miss"))|length)|add), rush_legs:(map(map(select(.isr))|length)|add), legs:(map(length)|add), stake:(map(.[0].stake // 0)|add), staked_n:(map(select(.[0].stake!=null))|length)}' S/rush_ticket_legs.jsonl
```
In the run, the miss-distribution `group_by` labelled each bucket by its first value. Read the buckets as 0, 1, 2, 3, 4, 5–9 and 10+.

**A2. Removal counterfactuals R0–R12 [§4].**
```
jq -s -c 'def rm($nm): .isr and (if $nm=="R0_all_rush" then true elif $nm=="R1_low_eff_yes" then (.s=="yes" and .eff=="low") elif $nm=="R2_LD_cell_yes" then (.s=="yes" and .cell=="LD") elif $nm=="R3_dog35_yes" then (.s=="yes" and .fav != null and .fav <= -3.5) elif $nm=="R4_std_series_yes" then (.s=="yes" and (.prot|not)) elif $nm=="R5_rush_no_ceiling" then (.s=="no") elif $nm=="R6_live_rush" then (.timing=="LIVE") elif $nm=="R7_yes_rung40plus" then (.s=="yes" and .thr >= 40) elif $nm=="R8_yes_ask_u85" then (.s=="yes" and .ask != null and .ask < 0.85) elif $nm=="R9_prot_yes_u96" then (.s=="yes" and .prot and .ask != null and .ask < 0.96) elif $nm=="R10_stuff20_yes" then (.s=="yes" and .st != null and .st >= 0.20) elif $nm=="R11_low_or_dog_yes" then (.s=="yes" and (.eff=="low" or (.fav != null and .fav <= -3.5))) elif $nm=="R12_no_on_high_eff" then (.s=="no" and .eff=="high") else false end); map(select(.o=="hit" or .o=="miss")) | group_by(.combo) as $T | ["R0_all_rush","R1_low_eff_yes","R2_LD_cell_yes","R3_dog35_yes","R4_std_series_yes","R5_rush_no_ceiling","R6_live_rush","R7_yes_rung40plus","R8_yes_ask_u85","R9_prot_yes_u96","R10_stuff20_yes","R11_low_or_dog_yes","R12_no_on_high_eff"] | map(. as $nm | ($T | map(. as $L | ($L|map(select(rm($nm)))) as $r | {tnm:($L|map(select(.o=="miss"))|length), n:($r|length), mi:($r|map(select(.o=="miss"))|length), hi:($r|map(select(.o=="hit"))|length), ml:($r|map(select(.ask != null and .ask > 0)|1/.ask)|reduce .[] as $x (1; . * $x))}) | map(select(.n > 0))) as $A | {rule:$nm, tickets:($A|length), legs:($A|map(.n)|add // 0), misses_rm:($A|map(.mi)|add // 0), hits_rm:($A|map(.hi)|add // 0), saved:($A|map(select(.tnm > 0 and .mi == .tnm))|length), one_from_save:($A|map(select(.tnm - .mi == 1))|length), med_mult_cost:($A|map(.ml)|sort|if length>0 then (.[length/2|floor]*100|round/100) else null end)})|.[]' S/rush_ticket_legs.jsonl
```

**A3. R13–R16 [§4].** Same shape as A2, with one difference. Player props are detected by the third ticker segment matching `^[A-Z]{4,}[0-9]+`, and R13/R14 apply to every sport's player legs on these tickets:
```
def pp: ((.t|split("-")[2] // "") | test("^[A-Z]{4,}[0-9]+$")); R13 = (.s=="no" and pp); R14 = R13 or (.isr and .s=="yes" and (.prot|not)); R15 = (.isr and .s=="no" and .st != null and .st < 0.15); R16 = (.isr and .s=="no" and (.st == null or .st < 0.20))
```

**A4. Unique-leg calibration [§3.1–3.3].** The table program is in the session log. In outline: `unique_by(.t+"|"+.s)` over graded rushing legs, then `summ` per group. `summ` gives n, hit rate, the number with an ask, mean ask, hit-minus-ask, a game-clustered SE (cluster = ticker segment 2) and Brier against the ask. Groups: side; side × `eff`; side × stuff bucket; side × spread bucket; side × team result; side × timing; YES × PROT. Rung bands are a second pass with `thr` cuts of 15, 30 and 50 for YES and 50 and 90 for NO. `unique_by` keeps the first ticket's timing for a leg that appears on several tickets.

**A5. Season walk-forward [§5.2].**
```
jq -s -c '. as $A | def clamp: if . < 0.01 then 0.01 elif . > 0.995 then 0.995 else . end; def key($v): if $v=="cell" then .cell elif $v=="eff" then .eff elif $v=="spread" then (if .dog then "dog" elif .favd then "fav" else "close" end) else "all" end; [ "all","eff","spread","cell" ] | map(. as $v | [2023,2024,2025,2026] | map(. as $S | ($A|map(select(.s < $S))|group_by(key($v))|map({k:(.[0]|key($v)), sh:(map(.y - .p)|add/length)})|reduce .[] as $c ({}; .[$c.k]=$c.sh)) as $SH | ($A|map(select(.s == $S))|map(. + {pa:((.p + ($SH[key($v)] // 0))|clamp)})) as $T | ($T|map(((.y - .pa)|.*.) - ((.y - .p)|.*.))) as $dd | ($dd|add/length) as $m | ($T|group_by(.w)|map((map(((.y - .pa)|.*.) - ((.y - .p)|.*.) - $m)|add)|.*.)|add|sqrt/($T|length)) as $se | {S:$S, n:($T|length), b_raw:($T|map((.y - .p)|.*.)|add/length*10000|round/10000), dB:($m*100000|round/100000), se:($se*100000|round/100000)}) | {v:$v, folds:., pooled_dB:((map(.dB*.n)|add)/(map(.n)|add)*100000|round/100000)}) | .[]' S/floor85_legs.jsonl
```
The week cluster here is the week number pooled across seasons within a fold. Since each fold is one season, that equals clustering by week.

**A6. Within-2026 stuff walk-forward [§5.3].**
```
jq -s -c 'def b: if .st >= 0.20 then "veto" elif .st < 0.15 then "clean" else "mid" end; def clamp: if . < 0.5 then 0.5 elif . > 0.995 then 0.995 else . end; map(select(.s==2026 and .st != null)) as $A | [range(6;17)] | map(. as $w | ($A|map(select(.w < $w))) as $tr | ($tr|group_by(b)|map({k:(.[0]|b), sh:((map(.y - .p)|add)/(length + 20))})|reduce .[] as $c ({}; .[$c.k]=$c.sh)) as $SH | $A|map(select(.w == $w))|map(. + {pa:((.p + ($SH[b] // 0))|clamp), sh:($SH[b] // 0)})) | add as $T | ($T|map(((.y - .pa)|.*.) - ((.y - .p)|.*.))) as $dd | ($dd|add/length) as $m | {n:($T|length), b_raw:($T|map((.y - .p)|.*.)|add/length*10000|round/10000), b_adj:($T|map((.y - .pa)|.*.)|add/length*10000|round/10000), dB:($m*100000|round/100000), se_wk:(($T|group_by(.w)|map((map(((.y - .pa)|.*.) - ((.y - .p)|.*.) - $m)|add)|.*.)|add|sqrt)/($T|length)*100000|round/100000), se_pl:(($T|group_by(.nm)|map((map(((.y - .pa)|.*.) - ((.y - .p)|.*.) - $m)|add)|.*.)|add|sqrt)/($T|length)*100000|round/100000), by_b:($T|group_by(b)|map({b:(.[0]|b), n:length, hr:(map(.y)|add/length*1000|round/10), p:(map(.p)|add/length*1000|round/10), pa:(map(.pa)|add/length*1000|round/10), players:(map(.nm)|unique|length)}))}' S/floor85_legs.jsonl
```

**A7. Swap pool in bet weeks [§4.1].** Restrict `floor85_legs` to `s == 2026` and `w` in {5, 7, 8, 9, 11, 12, 13, 15, 16}. Then split into three pools: NN with `st` null or under 0.20; LD or `st` ≥ 0.20; and the rest. Report n, hit rate and mean p for each.

**A8. Same-team coupling [§4.2].** Per ticket, pair each matched rushing YES leg with any `KXNFL(GAME|SPREAD)` YES leg on the same game whose team suffix shares the first two letters of the rushing player code. This is a crude team match: 6 unique pairs.

## Traps

1. `rush_ticket_legs.jsonl` counts a leg once per ticket. Use `unique_by(.t+"|"+.s)` for leg-level rates.
2. `stake` is null on 67 of 84 tickets, and `mult` is null on most of them. Dollar counterfactuals are not possible from these files.
3. The CLA-321 name join leaves quarterback rushing legs unmatched (`nm` null).
4. Cut points 3.31 and 3.83 come from 2022–2025, so the fixed-cut cells in 2023–2025 carry slight look-ahead. 2026 is clean.
5. Never print `leg_grades` rows by tag grep without a ticker-date guard (CLA-396).
