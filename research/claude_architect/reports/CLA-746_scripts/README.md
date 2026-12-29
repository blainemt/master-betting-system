# CLA-746 scripts — failure-mode review of the CLA-702 v3 gate on placed tickets

All programs ran inline with `jq` 1.7 (python3 is refused in this runner). Inputs are read-only:
`reports/CLA-453_scripts/legs453.jsonl` (stake, tag, placer) and `reports/CLA-737_scripts/in737.jsonl`
(placement bid/ask, `lead_rec` minutes to tip, outcome). All rows are Dec 3–26, 2026 slates. No Dec 27+ outcome was read.
Paths below are relative to `research/claude_architect/reports/`; the runs used absolute paths.

| File | Rows | Built by |
|---|---:|---|
| `p746_raw.jsonl` | 10,953 ticket-legs | P0 |
| `p746.jsonl` | 10,953 | P1 (v3 flags + first-fire verdict `v`) |
| `q1_v3_first_fire.json` | — | Q1 |
| `q2_marginal_sole.json` | — | Q2 |
| `q3_prot_band.json` | — | Q3 |
| `q4_ticket_variants.json` | — | Q4 |
| `q5_tip_backfill.json` | — | Q5 |
| `q6_v3_supply_placed.json` | — | Q6 |
| `q7_keep_floor_supply.json` | — | Q7 |
| `q8_booster_unique.json` | — | Q8 |
| `q9_unique_first_fire.json` | — | Q9 |
| `desk_check_gate702.md` | — | fork desk-check of `CLA-702_scripts/gate702.py` |

## P0 — join stake/tag onto the placed-leg rows

```
cat CLA-453_scripts/legs453.jsonl CLA-737_scripts/in737.jsonl | jq -c -n 'reduce inputs as $r ({m:{},rows:[]}; if ($r|has("tk")) then .m[$r.ticket] = {stake:$r.stake, tag:$r.tag} else .rows += [$r] end) | .m as $m | .rows[] | {t:.ticket, d, g:.game, c:.cls0, s:.sport, tk:.ticker, sd:.side, a:.a_rec, b:.b_rec, lead:.lead_rec, tp, y, stake:$m[.ticket].stake, tag:$m[.ticket].tag}' > CLA-746_scripts/p746_raw.jsonl
```

## P1 — v3 Kalshi rule order (stage B order, R10/R9/R6/R7 not evaluable on records)

Floor proxy `fl` = the ticket's minimum ask in cents, floored to 5c (ticket records do not store Blaine's floor).

```
jq -s -c 'group_by(.t) | map( (map(select(.a != null) | .a*100 | round) | min) as $mn | (if $mn == null then null else (($mn/5)|floor)*5 end) as $fl | map(. + {fl:$fl})) | .[][] | (if .a != null then (.a*100|round) else null end) as $ac | (if .b != null then (.b*100|round) else null end) as $bc | . + {ac:$ac, bc:$bc, wc:(if $ac != null and $bc != null then $ac - $bc else null end), m2:(if $ac != null and $bc != null then $ac + $bc else null end)} | . as $x | {f_tip:($x.lead == null), f_live:($x.lead != null and ($x.lead > 0 | not)), f_ncaab:($x.s == "ncaab"), f_std:($x.c == "STD_PROP_YES"), f_pno:($x.c == "PROP_CEILING_NO"), f_book:($x.ac == null or $x.bc == null or (30 > ($x.bc // 0)) or (($x.wc // 0) > 5)), f_prot:($x.c == "PROT_FLOOR_YES" and $x.ac != null and (96 > ($x.ac // 0))), f_gt98:($x.ac != null and (($x.ac // 0) > 98)), f_mid:($x.m2 != null and $x.fl != null and ((2 * ($x.fl // 0)) > ($x.m2 // 0)))} as $f | $x + $f + {v:(if $f.f_tip then "R0a_HOLD_TIP" elif $f.f_live then "R0_BLOCK_LIVE" elif $f.f_ncaab then "R0n_NCAAB" elif $f.f_std then "R11a_NOT_PROT" elif $f.f_pno then "R11b_PLAYER_NO" elif $f.f_book then "R1a_BOOK" elif $f.f_prot then "R5_PROT96" elif $f.f_gt98 then "R12_GT98" elif $f.f_mid then "R1b_MID" else "KEEP" end)}' CLA-746_scripts/p746_raw.jsonl > CLA-746_scripts/p746.jsonl
```

## Shared helpers used in Q1–Q9

```
def se(f): (map(f) | add / length) as $mu | (group_by(.g) | map(map(f - $mu) | add) | map(. * .) | add | sqrt) / length;
```
Game-clustered SE of the mean of `f` (cluster = Kalshi game code). Every gap is mean(y − p) in pp.

## Q1 — first-fire verdict cells (ticket-leg weighted)

```
jq -s -c 'def se(f): ...; def cell: (map(select(.a != null))) as $P | {n:length, priced:($P|length), uniq:(map(.tk + .sd)|unique|length), games:(map(.g)|unique|length), hit:((map(.y)|add)/length*1000|round/10), ask:(if ($P|length) > 0 then ($P|map(.a)|add/length*1000|round/10) else null end), gap_ask:(if ($P|length) > 0 then ($P|map(.y - .a)|add/length*1000|round/10) else null end), se_ask:(if ($P|length) > 1 then ($P|se(.y - .a)*1000|round/10) else null end), gap_mid:(($P|map(select(.m2 != null))) as $M | if ($M|length) > 0 then ($M|map(.y - .m2/200)|add/length*1000|round/10) else null end), miss:(map(1 - .y)|add), xs_miss:(if ($P|length) > 0 then ($P|map(.a - .y)|add*10|round/10) else null end), tr_gap:(($P|map(select("2026-12-17" > .d))) as $T | if ($T|length) > 0 then [($T|length), ($T|map(.y - .a)|add/length*1000|round/10)] else null end), te_gap:(($P|map(select(.d > "2026-12-16"))) as $T | if ($T|length) > 0 then [($T|length), ($T|map(.y - .a)|add/length*1000|round/10)] else null end)}; {all:cell, by_v:(group_by(.v) | map({v:.[0].v} + cell))}' CLA-746_scripts/p746.jsonl > CLA-746_scripts/q1_v3_first_fire.json
```

## Q2 — marginal (any flag) and sole-flag cells, with log-multiplier and EV drag

`logmult` = Σ ln(1/ask). `drag` = ln(hit) − mean ln(ask), in pp of log-EV per leg.

```
jq -s -c 'def se(f): ...; def cell: (map(select(.a != null))) as $P | {n:length, priced:($P|length), win:(map(.y)|add), loss:(map(1 - .y)|add), hit:((map(.y)|add)/length*1000|round/10), ask:(...), gap_ask:(...), se:(...), xs_miss:(...), logmult:(if ($P|length) > 0 then ($P|map(1/.a|log)|add*10|round/10) else null end), drag:(if ($P|length) > 0 then ((($P|map(.y)|add)/($P|length)) as $h | ($P|map(.a|log)|add/length) as $la | (if $h > 0 then (($h|log) - $la)*1000|round/10 else null end)) else null end)}; ["f_tip","f_live","f_ncaab","f_std","f_pno","f_book","f_prot","f_gt98","f_mid"] as $F | . as $A | {marginal:($F|map(. as $k | {flag:$k} + ($A|map(select(.[$k]))|cell))), sole:($F|map(. as $k | {flag:$k} + ($A|map(select(.[$k] and ([.f_tip,.f_live,.f_ncaab,.f_std,.f_pno,.f_book,.f_prot,.f_gt98,.f_mid]|map(select(.))|length) == 1))|cell))), none:($A|map(select([.f_tip,.f_live,.f_ncaab,.f_std,.f_pno,.f_book,.f_prot,.f_gt98,.f_mid]|any|not))|cell)}' CLA-746_scripts/p746.jsonl > CLA-746_scripts/q2_marginal_sole.json
```
(`...` = the same expressions as Q1; the executed call carried them in full.)

## Q3 — *PROT YES band by ask bucket, phase, clean book, unique contract

```
jq -s -c 'def se(f): ...; def cell: {n:length, uniq:(map(.tk)|unique|length), games:(map(.g)|unique|length), hit:(...), ask:(...), gap:(map(.y - .a)|add/length*1000|round/10), se:(if length > 1 then (se(.y - .a)*1000|round/10) else null end), gap_mid:(...)}; def bk: if 90 > .ac then "a_le89" elif 94 > .ac then "b_90_93" elif 96 > .ac then "c_94_95" elif 98 > .ac then "d_96_97" else "e_98p" end; map(select(.c == "PROT_FLOOR_YES" and .a != null)) | map(. + {bk:bk, ph:(if .lead == null then "tip_unk" elif (.lead > 0) then "pre" else "live" end)}) as $R | {all_by_bk:($R|group_by(.bk)|map({bk:.[0].bk} + cell)), pre_by_bk:($R|map(select(.ph == "pre"))|group_by(.bk)|map({bk:.[0].bk} + cell)), pre_clean_by_bk:($R|map(select(.ph == "pre" and (.f_book|not)))|group_by(.bk)|map({bk:.[0].bk} + cell)), pre_clean_uniq_by_bk:($R|map(select(.ph == "pre" and (.f_book|not)))|sort_by(.tp)|group_by(.tk)|map(.[0])|group_by(.bk)|map({bk:.[0].bk} + cell)), by_phase_lt96:($R|map(select(96 > .ac))|group_by(.ph)|map({ph:.[0].ph} + cell))}' CLA-746_scripts/p746.jsonl > CLA-746_scripts/q3_prot_band.json
```

## Q4 — ticket counterfactual variants (232 fully priced tickets)

```
jq -s -c 'def keepv($v): if $v == "V1_standing" then ((.f_live or .f_ncaab or .f_std or .f_pno or .f_prot)|not) elif $v == "V2_v3" then (.v == "KEEP") elif $v == "V3_v3_no_R0a" then ((.f_live or .f_ncaab or .f_std or .f_pno or .f_book or .f_prot or .f_gt98 or .f_mid)|not) elif $v == "V4_v3_yesonly_book" then ((.f_tip or .f_live or .f_ncaab or .f_std or .f_pno or (.f_book and (.c == "PROT_FLOOR_YES" or .c == "STD_PROP_YES" or .a == null)) or .f_prot or .f_gt98 or .f_mid)|not) else true end; group_by(.t) | map(select(all(.a != null))) as $T | ["V0_actual","V1_standing","V2_v3","V3_v3_no_R0a","V4_v3_yesonly_book"] | map(. as $v | ($T | map(. as $k | ($k|map(select(keepv($v)))) as $S | {stake:$k[0].stake, n:($S|length), win:($S|map(.y)|min // 1), pa:($S|map(.a)|reduce .[] as $x (1; . * $x)), lost_actual:(($k|map(.y)|min) == 0)} ) | map(select(.n > 0))) as $R | {variant:$v, tickets:($R|length), mean_legs:(...), med_mult:($R|map(1/.pa)|sort|.[(length/2|floor)]|.*10|round/10), ge50x:($R|map(select((1/.pa) > 49.99))|length), exp_wins:($R|map(.pa)|add*100|round/100), wins:($R|map(.win)|add), ae:(...), stake:(...), pnl_fair:($R|map(.stake * (.win/.pa - 1))|add*100|round/100), rescued:($R|map(select(.win == 1 and .lost_actual))|length), rescued_stake:(...), rescued_mult_med:(...)})' CLA-746_scripts/p746.jsonl > CLA-746_scripts/q4_ticket_variants.json
```

## Q5 — tip backfill from same-game legs (game code → median of tp + 60·lead)

```
jq -s -c 'def se(f): ...; (map(select(.lead != null)) | group_by(.g) | map({key:.[0].g, value:(map(.tp + 60 * .lead) | sort | {med:.[(length/2|floor)], spread:(.[length-1] - .[0])})}) | from_entries) as $TIP | map(. + {tipg:$TIP[.g].med, tspread:$TIP[.g].spread}) | map(select(.f_tip)) as $U | {tip_unknown:($U|length), game_has_tip:($U|map(select(.tipg != null))|length), spread_gt30min:(...), by_d:(...), imputed:(...), no_tip_sports:(...)}' CLA-746_scripts/p746.jsonl > CLA-746_scripts/q5_tip_backfill.json
```

## Q6/Q7 — v3 KEEP supply per slate; KEEP ask bands; supply at 85c/90c floors

```
jq -s -c 'map(select(.v == "KEEP")) | group_by(.d) | map({d:.[0].d, legs:length, uniq:(map(.tk)|unique|length), games:(map(.g)|unique|length), cls:(map(.c)|unique), logmult_uniq:(map({tk, a})|unique_by(.tk)|map(1/.a|log)|add), maxmult:(map({tk, a})|unique_by(.tk)|map(1/.a)|reduce .[] as $x (1; . * $x)*10|round/10)}) | {slates:length, per_slate:., med_uniq:(...), max_mult_any:(...), ge50:(map(select(.maxmult > 49.99))|length)}' CLA-746_scripts/p746.jsonl > CLA-746_scripts/q6_v3_supply_placed.json
```
Q7 adds `floors:([85, 90] | map(. as $f | ($K|map(select(.ac > ($f - 1)))) as $S | {...per_slate_maxmult...}))` and ask bands.

## Q8 — booster classes (TAIL_TOTAL_NO, ALT_SPREAD_NO), unique contract, first placement

`map(select((.c == "TAIL_TOTAL_NO" or .c == "ALT_SPREAD_NO") and .a != null)) | sort_by(.tp) | unique_by(.tk)` then cells by verdict group × (ask ≥ 90c), window, class, sport.

## Q9 — first-fire cells on unique contracts (first placement) with Brier(ask) and Brier(mid)

`map(select(.a != null)) | sort_by(.tp) | unique_by(.tk + .sd)` then the Q1 cell plus `brier_ask`, `brier_mid_m` (`m2/200` = mid), by verdict, KEEP by window and KEEP by ask band.

## Proposed v3.1 deltas (spec, not run as a stage)

See report §7. Fixtures for a stage are not built in this pass; `desk_check_gate702.md` lists defects to fix in the v3 port first.
