# CLA-397 scripts: follow-through on CLA-371 ("Not done" leg-selection rules)

Claude Architect, Worker 7, 2026-12-27, 9:08 PM PT onward. Research only. No database, no network, no RFQ, no order, no production edit. No outcome for a game on or after Dec 27 was read. The Dec 28 20:56 prewarm pool supplies **prices only**.

`python3` was refused in this worker, so every number came from the inline `jq` programs below. Each ran from `/workspace/master-betting` and finished in seconds. `cla397_rules_patch.py` is an **unexecuted** Python port of the rule changes. Its test vectors come from these jq runs.

Inputs (all extracts saved by earlier briefs):
- `reports/CLA-268_scripts/stage1_legs_panel.jsonl` (tracker panel; `d26_res` rows dropped)
- `reports/CLA-361_scripts/tickets.jsonl` (162 placed tickets)
- `reports/CLA-088_scripts/legs_all.jsonl` (Dabble legs)
- `data/prewarm_pool/latest_pool.json` (generated 2026-12-27T20:56:04-08:00, Dec 27–28 slates, read-only, prices only)

## Outputs
- `c1_fwd_cells.jsonl`: 10,597 forward (Dec 15–26) panel legs with ask ≥ 80c. Each row carries strictly-prior cell history (`hist_n`, `hist_hit`, `hist_ask`, `e_shr`, `e_raw`) and the fixed-rule flag. The row count reproduces CLA-371: 4,601 admitted plus 5,996 rejected.
- `multiple_testing_ledger.jsonl`: F1–F10.

## Programs (run verbatim, single line each)

P1. Cell history (writes `c1_fwd_cells.jsonl`):
```
jq -s -c 'def band: if . < 0.80 then "lt80" elif . < 0.85 then "80" elif . < 0.90 then "85" elif . < 0.95 then "90" elif . < 0.98 then "95" else "98" end; def wb: if . <= 0.01 then "w1" elif . <= 0.03 then "w3" elif . <= 0.05 then "w5" else "w9" end; def eff($h; $a): ((($h/$a)|log) / ((1/$a)|log)); [.[] | select(.source != "d26_res" and .a != null and .b != null and (.y==0 or .y==1) and .a > 0 and .a < 1 and .b > 0 and .slate < "2026-12-27") | {slate, sport, cls, game, a, b, mid:((.a+.b)/2), w:((.a-.b)*10000|round/10000), y, player}] | map(. + {ck:(.sport+"|"+.cls+"|"+(.a|band)+"|"+(.w|wb))}) as $L | ($L|map(.slate)|unique) as $S | [ $S[] | select(. >= "2026-12-15") as $d | ($L | map(select(.slate < $d and .a >= 0.80)) | group_by(.ck) | map({key:.[0].ck, value:{n:length, h:(map(.y)|add), sa:(map(.a)|add), sm:(map(.mid)|add)}}) | from_entries) as $st | $L[] | select(.slate == $d and .a >= 0.80) | ($st[.ck]) as $s | . + {hist_n:($s.n // 0), hist_hit:(if $s then ($s.h/$s.n*10000|round/10000) else null end), hist_ask:(if $s then ($s.sa/$s.n*10000|round/10000) else null end), e_shr:(if $s != null and $s.n >= 100 then (eff(($s.h + 100*$s.sm/$s.n)/($s.n+100); $s.sa/$s.n)*1000|round/1000) else null end), e_raw:(if $s != null and $s.n >= 100 then (eff($s.h/$s.n; $s.sa/$s.n)*1000|round/1000) else null end), fixed:(.a >= 0.85 and .a < 0.95 and .w <= 0.03 and .mid >= 0.85)} ] | .[]' research/claude_architect/reports/CLA-268_scripts/stage1_legs_panel.jsonl > research/claude_architect/reports/CLA-397_scripts/c1_fwd_cells.jsonl
```

P2. Split of the CLA-371 veto (F1). The summary function `S` is shared by P2–P6, with the date key and outcome field changed per input:
```
jq -s -c 'def S: if length == 0 then {n:0} else (length) as $n | (map(.y)|add/$n) as $h | (map(.a)|add/$n) as $a | (group_by(.slate) | map({s:(map(.y - .a)|add), n:length})) as $g | ($g|length) as $D | ((map(.y - .a)|add)/$n) as $m | (($g | map(pow(.s - .n*$m; 2)) | add) * $D / ($D - 1) | sqrt / $n) as $se | {n:$n, days:$D, hit:($h*10000|round/10000), ask:($a*10000|round/10000), mid:((map(.mid)|add/$n)*10000|round/10000), hma_pp:(($h-$a)*10000|round/100), se_pp:($se*10000|round/100), brier_mid:((map(pow(.mid - .y;2))|add/$n)*100000|round/100000)} end; map(select(.fixed)) | {all:S, no_hist:(map(select(.hist_n < 100))|S), bad_hist:(map(select(.e_shr != null and .e_shr < (0 - 0.30)))|S), kept:(map(select(.e_shr != null and .e_shr >= (0 - 0.30)))|S), bad_by_cls:(map(select(.e_shr != null and .e_shr < (0 - 0.30))) | group_by(.sport+":"+.cls) | map({k:(.[0].sport+":"+.[0].cls)} + S)), nohist_by_cls:(map(select(.hist_n < 100)) | group_by(.sport+":"+.cls) | map({k:(.[0].sport+":"+.[0].cls)} + S)), bad_cells:(map(select(.e_shr != null and .e_shr < (0 - 0.30))) | group_by(.ck) | map({ck:.[0].ck, n:length, e_shr_first:.[0].e_shr, hist_n_first:.[0].hist_n}))}' research/claude_architect/reports/CLA-397_scripts/c1_fwd_cells.jsonl
```

P3. Placed core game-level legs by kind, sport and band (F2a, F2b). `kind` comes from the series prefix of `.k`: SPREAD, TEAMTOTAL, TOTAL or GAME. The program flattens `[.[] | .pd as $d | .legs[] | . + {pd:$d}] | unique_by(.pd+"|"+.k)`, keeps `.sp != "cbb"` and cls in {TAIL_NO, TEAM_YES, TOTAL_YES}, then applies `S` with `.pd` as the cluster. The full body is in the session transcript. To re-run it, paste P5's flatten into P2's `S` with `.slate` changed to `.pd`.

P4. Leave-one-day-out on totals NO (F3):
```
jq -s -c 'def kind: (.k|split("-")[0]) as $s | if ($s|test("SPREAD")) then "spread" elif ($s|test("TEAMTOTAL")) then "teamtotal" elif ($s|test("TOTAL")) then "total" elif ($s|test("GAME")) then "ml" else "prop" end; [.[] | .pd as $d | .legs[] | . + {pd:$d}] | unique_by(.pd+"|"+.k) | map(select(.sp != "cbb" and .cls=="TAIL_NO" and .s=="no") | . + {kd:kind}) | map(select(.kd=="total" or .kd=="teamtotal")) | . as $T | ($T|map(.pd)|unique) as $D | {n:length, by_date:(group_by(.pd)|map({d:.[0].pd, n:length, hit:(map(.y)|add), exp:((map(.a)|add)*10|round/10)})), lodo:($D | map(. as $x | ($T|map(select(.pd != $x))) | {drop:$x, n:length, hma_pp:(((map(.y - .a)|add)/length)*1000|round/10)})), by_band:(group_by(if .a < 0.85 then "lt85" elif .a < 0.95 then "85_94" else "95up" end) | map({k:(.[0].a | if . < 0.85 then "lt85" elif . < 0.95 then "85_94" else "95up" end), n:length, hit:((map(.y)|add/length)*1000|round/1000), ask:((map(.a)|add/length)*1000|round/1000)}))}' research/claude_architect/reports/CLA-361_scripts/tickets.jsonl
```

P5. Dabble era check (F5). The F4 grid and the F6 pooled split use the same flatten with other `select` arms:
```
jq -s -c 'def S: if length == 0 then {n:0} else (length) as $n | (map(.hit)|add/$n) as $h | (map(.q)|add/$n) as $a | (group_by(.date) | map({s:(map(.hit - .q)|add), n:length})) as $g | ($g|length) as $D | ((map(.hit - .q)|add)/$n) as $m | (if $D > 1 then (($g | map(pow(.s - .n*$m; 2)) | add) * $D / ($D - 1) | sqrt / $n) else null end) as $se | {n:$n, days:$D, hit:($h*1000|round/1000), q:($a*1000|round/1000), hmq_pp:(($h-$a)*1000|round/10), se_pp:(if $se then ($se*1000|round/10) else null end)} end; map(select(.size == 16 and .q != null and .pe != null and (.hit==0 or .hit==1))) | unique_by(.date+"|"+.player+"|"+.stat+"|"+(.line|tostring)+"|"+.side) | map(. + {gap:(.pe - .q), era:(if .date >= "2026-11-28" and .date <= "2026-12-07" then "w50" else "other" end)}) | {by_era:(group_by(.era)|map({era:.[0].era} + S)), w50_gap_gt3:(map(select(.era=="w50" and .gap > 0.03))|S), w50_gap_1to3:(map(select(.era=="w50" and .gap > 0.01 and .gap <= 0.03))|S), w50_gap_le1:(map(select(.era=="w50" and .gap <= 0.01))|S), other_gap_gt1:(map(select(.era=="other" and .gap > 0.01))|S), other_gap_le1:(map(select(.era=="other" and .gap <= 0.01))|S)}' research/claude_architect/reports/CLA-088_scripts/legs_all.jsonl
```

P6. Ticket miss attribution (F7):
```
jq -s -c 'def grp: if .sp == "cbb" then "NCAAB" elif .cls == "PROT_YES" and .a < 0.96 then "PROT_LT96" elif .cls == "PROT_YES" then "PROT_96UP" elif .cls == "PLAYER_NO" then "PLAYER_NO" elif .cls == "PLAYER_YES_STD" then "STD_YES" else "GAME_CORE" end; {tickets:length, stake:(map(.stake)|add*100|round/100), won:(map(select(.won))|length), payout:(map(select(.won)|.contracts)|add), exp_wins_ask:(map(.legs|map(.a)|reduce .[] as $x (1; . * $x))|add*1000|round/1000), by_grp:([.[] | .tk as $t | .legs[] | {t:$t, g:grp, a, y}] | group_by(.g) | map({g:.[0].g, ticket_legs:length, tickets_with:(map(.t)|unique|length), exp_miss:(map(1 - .a)|add*10|round/10), real_miss:(map(1 - .y)|add), excess_miss:((map((1 - .y) - (1 - .a))|add)*10|round/10)}))}' research/claude_architect/reports/CLA-361_scripts/tickets.jsonl
```

P7. Compliant-subset counterfactual (F8):
```
jq -s -c 'def ok: .sp != "cbb" and ((.cls == "PROT_YES" and .a >= 0.96) or .cls == "TAIL_NO" or .cls == "TEAM_YES" or .cls == "TOTAL_YES"); map({tk, pd, won, stake, all_n:(.legs|length), c:(.legs|map(select(ok)))} | . + {cn:(.c|length), cmult:(.c|map(1/.a)|reduce .[] as $x (1; . * $x)), call:(.c|all(.y == 1)), cexp:(.c|map(.a)|reduce .[] as $x (1; . * $x))}) | map(select(.cn > 0)) | {tickets_with_compliant:length, compliant_all_hit:(map(select(.call))|length), exp_all_hit_ask:(map(.cexp)|add*10|round/10), cmult_median:(map(.cmult)|sort|.[length/2|floor]*100|round/100), cmult_max:(map(.cmult)|max*10|round/10)}' research/claude_architect/reports/CLA-361_scripts/tickets.jsonl
```

P8. Dec 28 pool rung build (F9): see report §5.1. It does tiering by the CLA-371 vetoes and bands, then greedy kappa order with at most 1 game-level leg per game (strict), or 2 per game with asks of 95–97c allowed (relaxed).

P9. Rung-target arithmetic (F10):
```
echo '{}' | jq -c 'def qinv($q): if $q <= 3 then $q elif $q <= 5.43 then 3 + ($q - 3)/0.9 elif $q <= 6.3133 then 5.70 + ($q - 5.43)/0.73 elif $q <= 6.8963 then 6.91 + ($q - 6.3133)/0.53 else 8.01 + ($q - 6.8963)/0.42 end; [[100,118],[250,404],[500,2105]] | map(. as [$T,$P] | {T:$T, cla361_posted:$P, cla360_posted_for_fill_T:(qinv($T|log)|exp|round), cla371_posted_used:(qinv($P|log)|exp|round), legs_correct:([0.85,0.90,0.94] | map(($P|log)/((1/.)|log) | .*10|round/10)), legs_cla371:([0.85,0.90,0.94] | map(qinv($P|log)/((1/.)|log) | .*10|round/10))})'
```

## Golden values
- F1: no-history n 310, −2.49 pp; bad-history n 146, −0.97 pp; kept n 4,145, +0.35 pp. All 456 legs are NCAAB.
- F2a: totals NO n 89, hit .921 against ask .866.
- F5: era w50 gap > 3 pp: n 31, −11.3 pp.
- F7: PROT < 96c excess misses +42.7 on 30 tickets.
- F9: 6 BOOSTERs, 1.9x strict.
- F10: CLA-371 implied posted values 144x, 654x and 18,205x.
