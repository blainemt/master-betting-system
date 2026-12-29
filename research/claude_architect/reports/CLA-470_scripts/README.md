# CLA-470 scripts (B. Pricing, Devigging & Execution post-mortem)

Written December 27, 2026, about 11:06–11:45 PM PT, by Claude Architect worker 3.

- Every number in the report came from a single-line inline `jq` program, run from the repo root with absolute paths. `python3` was refused ("requires approval").
- `cla470_pricing_exec_shadow.py` was **not executed**.
- No SQLite database, network call, RFQ or order was used. Every input row is from a game on or before December 26, 2026.

In the programs below, `L` stands for `/workspace/master-betting/research/claude_architect/reports/CLA-453_scripts/legs453.jsonl` and `O` for this folder. Substitute absolute paths before running, because the runner refuses shell variables.

## Stages

**T1 `tickets470.jsonl` (277 tickets).** Group `L` by `.ticket`. Price per contract is `stake / contracts`. Each ticket also carries Π ask (missing asks treated as 1, flagged by `oka`), Π mid, Π bid, Π `p_engine`, class counts `cls`, `np96` (`PROT_FLOOR_YES` with ask < 0.96), `sum_lmid` and `E_mid`.
```
jq -s -c 'def prod: reduce .[] as $x (1; . * $x); group_by(.ticket) | map(. as $L | {tk:$L[0].ticket, tag:$L[0].tag, d:($L|map(.d)|max), ts:$L[0].ts, n:($L|length), M:($L|map(1 - .y)|add), stake:$L[0].stake, ct:$L[0].contracts, nst:($L|map(.stake)|unique|length), price:(if ($L[0].contracts // 0) > 0 then $L[0].stake/$L[0].contracts else null end), ok:($L|all(.a!=null and .mid!=null and .b!=null and .b>0)), oka:($L|all(.a!=null)), pa:($L|map(.a // 1)|prod), pm:(if ($L|all(.mid!=null)) then ($L|map(.mid)|prod) else null end), pb:(if ($L|all(.b!=null and .b>0)) then ($L|map(.b)|prod) else null end), pe:(if ($L|all(.p_engine!=null)) then ($L|map(.p_engine)|prod) else null end), nprot:($L|map(select(.cls=="PROT_FLOOR_YES"))|length), np96:($L|map(select(.cls=="PROT_FLOOR_YES" and .a!=null and .a<0.96))|length), nncaab:($L|map(select(.sport=="ncaab"))|length), cls:($L|group_by(.cls)|map({key:.[0].cls, value:length})|from_entries), sum_lmid:(if ($L|all(.mid!=null)) then ($L|map(.mid|log)|add) else null end), sum_lask:($L|map((.a // 1)|log)|add), E_mid:(if ($L|all(.mid!=null)) then ($L|map(1 - .mid)|add) else null end)})|.[]' L > O/tickets470.jsonl
```
Check values: 277 tickets; 0 with more than one stake value; 3 with no price; 223 `ok`; 232 `oka`; 4 clean; total stake $661.14.

**T2 `tickets470b.jsonl`.** The same grouping, using the book-state anchor `def moa: if .b != null and .b >= 0.30 then (.a + .b)/2 else .a end;`. Fields: `pmoa`, `sum_lmoa`, `E_moa`, `nempty` (legs with bid < 0.30 or missing), `np96`, `cls`. Check values: 229 priced tickets with every ask; 12 with an empty-book leg; stake-weighted EV at the anchor $0.419 per $1.

## Analysis passes (outputs in this folder)

| Output | What it does | Key check values |
|---|---|---|
| `p1_execution_efficiency.json` | T1, tickets with price, Π mid and every ask. Medians of paid, ask-fair and mid-fair multiples; stake-weighted `pm/price`. Grouped by length, by fair ticks at the mid (`pm/0.0001`) and by half of December | 223 tickets; EV at mid 0.409; at ask 0.645; < 1 tick 0.020 |
| `p2a_maker_markup_by_class.json` | OLS (Gauss-Jordan) of `ln(price) − sum_lmid` on [1, np96, prot ≥ 96, std YES, ceiling NO, tail NO, alt-spread NO, total floor YES, game line] for tickets with fair ticks ≥ 20 and ≥ 5. Uses the naive mid, so it is superseded by p2d | ≥ 5: 170 tickets, tail NO 0.0409, R² 0.338 |
| `p2b_markup_residual_vs_misses.json` | OLS of markup on [1, n, sum_lmid]; residual against M − E_mid; correlation and terciles | corr 0.009, t 0.113 |
| `p2c_markup_ols_hc0.json` | p2a at ≥ 5 ticks with HC0 SEs (explicit inverse) | prot_lt96 z 6.43 |
| `p2d_markup_ols_moa.json` | p2c on T2 (anchor `moa`): all, no-empty, late | const 0.4011 (SE 0.0809); game line −0.0624 |
| `p3_devig_arms_placed.json` | Unique legs (`sort_by(.ts) | unique_by(.tk+"|"+.sd)`) with b ≥ 0.30, a > b, `p_engine` and `cp`. Arms: ask, bid, mid, proportional `a/(a+1-b)`, power (40-step bisection on k), `pe`, `cp`. Game-clustered gaps and paired Brier | n 3,866; ask − mid z 2.49; cp − mid z 3.01 |
| `p4_booster_pricing.json` | Unique legs with a and mid. Booster and game-line classes by sport; tail NO by mid band; booster legs by `p_engine − mid` band | engine 5c+ over: 65 legs, mid 50.4, hit 93.8 |
| `p5_side_devig_walkforward.json` | For each test date from Dec 14, per side, choose proportional or mid by training Brier (≥ 200 legs); score paired against the mid | 3,150 legs, d −0.0002, z −1.29 |
| `p6_unanchored_quotes.json` | Unique legs by book state; no-bid legs by class; ticket drop of unanchored legs | 580 dropped, 516 hits, 3 rescued at 1x |
| `p7_class_by_book_state_ex_ncaab.json` | Unique legs with ask ≥ 0.80, NCAAB excluded, grouped by [class group, book state]; gap vs ask, game-clustered | std YES wide 46 at 65.2 vs 86.1 |
| `p8_book_state_anchor.json` | Unique legs with ask ≥ 0.80; arms ask, naive mid, anchor `moa`, `mid_book`; paired Brier | anchor − naive z −3.08; anchor − ask z −2.42 |
| `p9_ticket_skip_rules.json` | T1 priced tickets; rules E1 (fair ticks < 5), E2 (eff < 0.35), E3 (n > 24), E4 (n > 12); stake saved, revenue lost (`ct` of clean tickets), EV-at-mid forgone | E2: 100 skipped, $181.96, $0 lost |
| `p10_dabble_price_vs_model.json` | `CLA-055_scripts/legs_graded.jsonl`: hit, model p, 1/d, Brier for p, 1/d and the blend; by side, league, implied band | 315 legs; 0.2306 vs 0.2292 |
| `p11_class_realized_value.json` | One row per unique leg (first placement, `np` = number of placements), ask ≥ 0.80; hit vs ask by class group, NCAAB split out | tail NO 129 at 93.8 vs 87.2, z 3.1 |
| `p11b_class_value_vs_anchor.json` | Same as p11, against the anchor `moa`, with ln(Σ hit / Σ anchor) | tail NO +0.0816; prot_lt96 −0.047 |
| `p12_class_net_value_walkforward.json` | NCAAB excluded, test dates from Dec 16; class keep if trailing ln(hit/anchor) − β > 0 with n ≥ 30 (β fixed from p2d "all") | keep 1,249 at +1.5 (z 1.64); drop 1,219 at −1.3 |
| `p13_ticket_rebuild_model_priced.json` | For each ticket with a contract count and every ask: drop classes per rule N0–N3; price = exp(0.4011 + Σβ + Σ ln anchor); keep tickets with fair ticks ≥ 5; clean, rescued, revenue = stake / price | N1: 40 clean, $261.95 on $401.93 |

### Exact bodies of the main passes

**p1:**
```
jq -s -c 'def med: sort | if length==0 then null else .[length/2|floor] end; def r3: . * 1000 | round / 1000; def lb: if .<=6 then "a_le6" elif .<=12 then "b_7_12" elif .<=24 then "c_13_24" elif .<=40 then "d_25_40" else "e_41plus" end; def tb: if .<1 then "a_lt1" elif .<5 then "b_1_5" elif .<20 then "c_5_20" elif .<100 then "d_20_100" else "e_100plus" end; def agg: {t:length, legs:(map(.n)|add), clean:(map(select(.M==0))|length), stake:(map(.stake)|add|r3), rev:(map(select(.M==0)|.ct)|add // 0|r3), med_mult_paid:(map(1/.price)|med|round), med_mult_ask:(map(1/.pa)|med|round), med_mult_mid:(map(1/.pm)|med|round), med_eff_ask:(map(.pa/.price)|med|r3), med_eff_mid:(map(.pm/.price)|med|r3), ev_mid_per_usd:((map(.stake * .pm/.price)|add)/(map(.stake)|add)|r3), ev_ask_per_usd:((map(.stake * .pa/.price)|add)/(map(.stake)|add)|r3), exp_clean_mid:(map(.pm)|add|r3), exp_clean_ask:(map(.pa)|add|r3), med_paid_ticks:(map(.price/0.0001)|med|r3), med_fair_ticks_mid:(map(.pm/0.0001)|med|r3)}; map(select(.price!=null and .pm!=null and .oka)) as $T | {all:($T|agg), by_len:($T|group_by(.n|lb)|map({k:(.[0].n|lb)} + agg)), by_fair_ticks:($T|group_by(.pm/0.0001|tb)|map({k:(.[0].pm/0.0001|tb)} + agg)), by_half:($T|group_by(.d > "2026-12-15")|map({late:(.[0].d > "2026-12-15")} + agg)), clean_tickets:($T|map(select(.M==0))|map({tk,tag,d,n,stake,ct,mult_paid:(1/.price|round),mult_ask:(1/.pa|round),mult_mid:(1/.pm|round)}))}' O/tickets470.jsonl > O/p1_execution_efficiency.json
```

**p8:**
```
jq -s -c 'def bs(p): pow(.y - p; 2); def arm($k): if $k=="ask" then .a elif $k=="mid_naive" then (if .b != null and .b > 0 then (.a + .b)/2 else .a end) elif $k=="mid_book" then (if .b != null and .b >= 0.30 and (.a - .b) < 0.045 then (.a + .b)/2 elif .b != null and .b >= 0.30 then (.a/(.a + 1 - .b)) else .a end) elif $k=="mid_or_ask" then (if .b != null and .b >= 0.30 then (.a + .b)/2 else .a end) else null end; def st($k): (length) as $n | {arm:$k, n:$n, p:(map(arm($k))|add/$n*1000|round/10), hit:(map(.y)|add/$n*1000|round/10), brier:(map(bs(arm($k)))|add/$n*100000|round/100000)}; def pd($x; $z): (length) as $n | map({g:.game, v:(bs(arm($x)) - bs(arm($z)))}) as $D | ($D|map(.v)|add/$n) as $m | ($D|group_by(.g)|map(map(.v - $m)|add)|map(.*.)|add|sqrt/$n) as $se | {cmp:($x+" - "+$z), n:$n, d:($m*100000|round/100000), z:(if $se > 0 then ($m/$se*100|round/100) else null end)}; map(select(.a!=null and .a >= 0.80)) | sort_by(.ts) | unique_by(.tk+"|"+.sd) as $U | ["ask","mid_naive","mid_or_ask","mid_book"] as $A | {all:($A|map(. as $k | $U|st($k))), paired:[($U|pd("mid_naive";"ask")), ($U|pd("mid_or_ask";"mid_naive")), ($U|pd("mid_book";"mid_or_ask")), ($U|pd("mid_or_ask";"ask"))], empty_only:($A|map(. as $k | $U|map(select(.b != null and .b > 0 and .b < 0.30))|st($k))), late_paired:[($U|map(select(.d > "2026-12-15"))|pd("mid_or_ask";"mid_naive")), ($U|map(select(.d > "2026-12-15"))|pd("mid_book";"mid_or_ask"))]}' L > O/p8_book_state_anchor.json
```

**p9:**
```
jq -s -c 'def r2: . * 100 | round / 100; map(. + {fair_ticks_mid:(if .pm != null then .pm/0.0001 else null end), eff_mid:(if .pm != null and .price != null then .pm/.price else null end)}) as $T | {total:{t:($T|length), stake:($T|map(.stake // 0)|add|r2), clean:($T|map(select(.M==0))|map({tk,tag,d,n,stake,ct,price,pm,pa,oka}))}, rules:([{r:"E1_skip_fair_ticks_mid_lt5", f:"t5"}, {r:"E2_skip_eff_mid_lt035", f:"e35"}, {r:"E3_skip_len_gt24", f:"l24"}, {r:"E4_skip_len_gt12", f:"l12"}] | map(. as $R | ($T|map(select(.pm != null and .price != null))|map(. + {skip:(if $R.f=="t5" then .fair_ticks_mid < 5 elif $R.f=="e35" then .eff_mid < 0.35 elif $R.f=="l24" then .n > 24 else .n > 12 end)})) as $X | {rule:$R.r, priced:($X|length), skipped:($X|map(select(.skip))|length), stake_saved:($X|map(select(.skip)|.stake)|add // 0|r2), revenue_lost:($X|map(select(.skip and .M==0)|.ct)|add // 0|r2), ev_mid_lost:($X|map(select(.skip)|.stake * .eff_mid)|add // 0|r2), kept_stake:($X|map(select(.skip|not)|.stake)|add // 0|r2), kept_ev_mid:($X|map(select(.skip|not)|.stake * .eff_mid)|add // 0|r2), kept_le1:($X|map(select((.skip|not) and .M <= 1))|length), skipped_le1:($X|map(select(.skip and .M <= 1))|length)}))}' O/tickets470.jsonl > O/p9_ticket_skip_rules.json
```

The T2, p2d, p3, p5, p11b, p12 and p13 bodies are saved in `passes_extra.md`. Each is a single line that combines these helpers:
- `gj` / `inv`: Gauss-Jordan without pivoting. It is safe here because the class-count design matrix is full rank.
- `st` / `pd`: game-clustered gap and paired Brier.
- `pw`: power devig by bisection.

They can be rebuilt from the descriptions in the table plus these helpers.

## Traps met

- `legs453.mid` is the **naive** mid. It exists whenever bid > 0, including 1–29c bids, where it averages 50 on legs that hit 93%. Use the anchor `moa`.
- `stake / contracts` is the fill price including the fee. 48 tickets lack at least one leg ask (`U_*`, `D26LIVE_*`); 3 lack contracts.
- In jq, `{late: .[0].d > "x"}` fails to parse; wrap the comparison in parentheses. A clustered SE of 0 (a cell where every leg has the same value) divides by zero, so guard with `if $se > 0`.
- Ticket z values are not valid: tickets share legs. Use unique legs clustered by game for leg statistics, and counts or dollars for ticket statistics.
