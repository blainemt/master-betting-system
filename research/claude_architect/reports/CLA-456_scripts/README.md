# CLA-456 scripts and extracts

Support files for `../cla-456_failure_mode_and_post_mortem_review_findings.md`. Everything was computed on Dec 27, 2026, between 10:42 and 10:53 PM PT, with single-line inline `jq`. The runner refuses `python3`, so the Python in report §8 was never executed. No database, network call, RFQ or order was used. Inputs:

- `../CLA-206_scripts/tl2.jsonl`: 561 graded tickets, Sep 23 – Dec 26.
- Settlement rows in `data/real_kalshi_combos.jsonl`.
- `../CLA-206_scripts/replay.jsonl`: sub-tick flags.

Nothing dated Dec 27 or later was read.

Paths below are relative to `research/claude_architect/reports/` unless absolute. Run the commands from the repo root using absolute paths; the runner refuses `cd` combined with a redirect.

## Files

| File | Rows | Content |
|---|---|---|
| `tk.jsonl` | 561 | One row per ticket: `n`, `ng`, `nm` (misses), `win`, `stake`, `ct` (contracts), `price`, `A` (ask product if all priced), `nadd`, `nprot`, `n97`, `miss[]` |
| `settle.jsonl` | 620 | Settlement rows: `mk` (ticket key; its first segment equals `tk`), `won`, `rev` |
| `near_miss_tickets.jsonl` | 89 | Tickets with 1 or 2 misses: each miss with class `cl`, stage, ask; `fx` notes which current rule would remove it (`fx = PROT_mandate_now` is **not** a hit-rate fix; see report §4.4) |
| `p3_rules_placebo.jsonl` | 7 | Rule counterfactuals on the 186 fully priced tickets: rescued observed and expected, payouts, value at ask, ask-matched placebo |
| `p4_conditional_kill.jsonl` | 9 | Conditional kill tests (tickets whose kept legs all hit) |
| `p5_unique_leg_classes.json` | 1 | Unique-leg calibration by class and by class × period |
| `wf_gate_rows.jsonl` | 14,490 | Ticket-legs with trailing class stats (`n_tr`, `g_tr`), `on`, `p_adj` |

## Programs

All are single-line; run from the repo root with absolute paths.

**P1, ticket table:**

```
jq -s -c 'group_by(.tk) | map(. as $L | ($L[0]) as $f | ($L|map(select(.y==0))) as $M | {tk:$f.tk, ts:$f.ts, d:($L|map(.d)|max), pd:($f.ts[0:10]), n:($L|length), ng:($L|map(.g)|unique|length), nm:($M|length), win:(($M|length)==0), stake:$f.stake, ct:$f.contracts, price:$f.price, priced:($L|all(.a!=null)), A:(if ($L|all(.a!=null)) then ($L|map(.a)|reduce .[] as $x (1; . * $x)) else null end), nadd:($L|map(select(.st=="added"))|length), nprot:($L|map(select(.c7=="prot_yes"))|length), n97:($L|map(select(.a!=null and .a>=0.97))|length), cw:($L|any(.sp=="cwbb")), sports:($L|map(.sp)|unique), miss:($M|map({m,s,a,k,st,c7,sp,rg}))}) | .[]' CLA-206_scripts/tl2.jsonl > CLA-456_scripts/tk.jsonl
```

**P2, settlement extract and join check.** Check value: 561 joined; `win == won` on all 561.

```
grep '"settlement"' data/real_kalshi_combos.jsonl | jq -c '{mk:(.ticker|split("-")|.[-2:]|join("-")), won, rev:.revenue, st:.settled_time}' > CLA-456_scripts/settle.jsonl
cat CLA-456_scripts/settle.jsonl CLA-456_scripts/tk.jsonl | jq -s -c '(map(select(has("mk")))|reduce .[] as $s ({}; .[$s.mk|split("-")[0]] = $s)) as $S | map(select(has("nm"))) | map(. + {sw:($S[.tk].won), rev:($S[.tk].rev)}) | {joined:(map(select(.sw!=null))|length), tab:(group_by([.win,.sw])|map({win:.[0].win,sw:.[0].sw,n:length}))}'
```

**P3, miss attribution:**

```
jq -s -c 'map(select(.win|not)) as $L | {losers:($L|length), misses:($L|map(.nm)|add), one:($L|map(select(.nm==1))|map(.miss[0]|{st,c7,sp})|{n:length, st:(group_by(.st)|map({(.[0].st):length})|add)}), allmiss:($L|map(.miss[])|{n:length, added:(map(select(.st=="added"))|length), hi97:(map(select(.a!=null and .a>=0.97))|length), prot96:(map(select(.c7=="prot_yes" and .a!=null and .a<0.96))|length), cbb:(map(select(.sp=="cbb"))|length), na:(map(select(.a==null))|length)})}' CLA-456_scripts/tk.jsonl
```

Check values: 551 losers; 3,094 misses; one-miss stages are added 22, first 9, solo 9. All-miss counts: added 1,921; 97c+ 17; `*PROT` < 96c 350; NCAAB 213; unpriced 892.

**P4, rule counts on all 561 tickets (R0–R5).** This is the same `drop($r)` dispatcher as P5 below, with outputs `tickets_affected`, `legs_dropped`, `dropped_misses`, `dropped_hits`, `wins_before`, `wins_after`. Check value: R1 gives 471 / 12,171 / 1,921 / 10,250 / 10 / 177.

**P5, priced counterfactual with expected rescues and ask-matched placebo, written to `p3_rules_placebo.jsonl`:**

```
jq -s -c 'def drop($r): if $r=="R1_same_game_added" then .st=="added" elif $r=="R1b_same_game_added_nonprot" then (.st=="added" and .c7!="prot_yes") elif $r=="R1c_same_game_added_90plus" then (.st=="added" and .a>=0.90) elif $r=="R2_ask_985" then (.a>=0.985) elif $r=="R2b_ask_97" then (.a>=0.97) elif $r=="R3_prot_lt96" then (.c7=="prot_yes" and .a<0.96) elif $r=="R4_ncaab" then .sp=="cbb" else false end; def prod: reduce .[] as $x (1; .*$x); def tick($p): if $p<0.01 then ((($p/0.0001)|ceil)*0.0001) else ((($p/0.001)|ceil)*0.001) end; def cost($p): $p*(1+0.07*(1-$p)); def ev($L; $K; $f): ($L|map(.a)|prod) as $A | ($K|map(.a)|prod) as $Ak | (if ($K|length)==0 then null elif $f.price>=$A then $Ak+($f.price-$A) else $Ak*($f.price/$A) end) as $p1 | (if $p1==null then null else ([tick($p1),0.99]|min) end) as $P1 | {Ak:$Ak, ct1:(if $P1==null then 0 else $f.contracts*cost($f.price)/cost($P1) end), w1:(($K|length)>0 and ($K|all(.y==1)))}; map(select(.sp!="cwbb")) | group_by(.tk) | map(select(all(.a!=null) and .[0].price!=null and .[0].price>0 and .[0].contracts!=null)) as $T | ["R1_same_game_added","R1b_same_game_added_nonprot","R1c_same_game_added_90plus","R2_ask_985","R2b_ask_97","R3_prot_lt96","R4_ncaab"] | map(. as $r | [$T[] | . as $L | ($L[0]) as $f | ($L|map(select(drop($r)|not))) as $K | ($L|map(select(drop($r)))) as $D | ($D|length) as $nd | (if $nd==0 then 0 else ($D|map(.a)|add/$nd) end) as $ma | ($K|sort_by((.a - $ma)|fabs)) as $Ks | ($Ks[0:$nd]) as $PD | ($Ks[$nd:] + $D) as $PK | ($L|map(.a)|prod) as $A | ($L|all(.y==1)) as $w0 | ev($L;$K;$f) as $e1 | ev($L;$PK;$f) as $e2 | {nd:$nd, stake:$f.stake, w0:$w0, A:$A, pay0:(if $w0 then $f.contracts else 0 end), ev0:($A*$f.contracts), r1:($e1.w1 and ($w0|not)), x1:($e1.Ak - $A), v1:($e1.Ak*(1-($D|map(.a)|prod))), pay1:(if $e1.w1 then $e1.ct1 else 0 end), ev1:($e1.Ak*$e1.ct1), r2:($e2.w1 and ($w0|not)), x2:($e2.Ak - $A), pay2:(if $e2.w1 then $e2.ct1 else 0 end), ev2:($e2.Ak*$e2.ct1), full:($nd>0 and ($K|length)>=$nd)}] | {rule:$r, tickets:length, affected:(map(select(.nd>0))|length), stake:(map(.stake)|add*100|round/100), rescued_obs:(map(select(.r1))|length), rescued_exp:(map(.x1)|add*100|round/100), rescued_sd:(map(.v1)|add|sqrt*100|round/100), pay_actual:(map(.pay0)|add*100|round/100), pay_rule:(map(.pay1)|add*100|round/100), ev_actual_at_ask:(map(.ev0)|add*100|round/100), ev_rule_at_ask:(map(.ev1)|add*100|round/100), placebo_rescued:(map(select(.r2))|length), placebo_rescued_exp:(map(.x2)|add*100|round/100), placebo_pay:(map(.pay2)|add*100|round/100), placebo_ev_at_ask:(map(.ev2)|add*100|round/100), placebo_full_match:(map(select(.full))|length)})|.[]' CLA-206_scripts/tl2.jsonl > CLA-456_scripts/p3_rules_placebo.jsonl
```

Note: `rescued_exp` is `Σ (A_keep − A)`, which equals `Σ A_keep·(1 − A_drop)`.

**P6, conditional kill test, written to `p4_conditional_kill.jsonl`.** The same dispatcher is extended with R1d (`added and a < 0.90`) and R2c (`a ≥ 0.97 and c7 == prop_yes`). Unlike P5, unpriced kept legs are allowed. The core:

```
[$T[] | . as $L | ($L|map(select(drop($r)|not))) as $K | ($L|map(select(drop($r)))) as $D | select(($D|length)>0 and ($K|length)>0 and ($D|all(.a!=null)) and ($K|all(.y==1))) | ($D|map(.a)|prod) as $Ad | {killed:(($D|all(.y==1))|not), p:(1-$Ad)}] | {killed_obs, killed_exp: Σp, z: (obs − Σp)/sqrt(Σ p(1−p))}
```

**P7, unique-leg classes, written to `p5_unique_leg_classes.json`.** Filter `sp != cwbb and a != null and 0.03 < a < 0.995`, then `sort_by(.ts) | unique_by([.m,.s])`. The `cls` definition is in report §7. Per cell, the date-clustered gap is `cs($r)`:

```
def cs($r): ($r|length) as $n | ($r|map(.y - .a)|add/$n) as $m | ($r|group_by(.d)|map(map(.y - .a - $m)|add)|map(.*.)|add) as $q | {n:$n, hit, ask, gap:$m, se:(($q|sqrt)/$n)}
```

**P8, near-miss ledger, written to `near_miss_tickets.jsonl`.** Group `tl2` by ticket and keep tickets with 1–2 misses. Classify each miss by `cls`: `ncaab`, `std_yes_prop`, `prot_lt96`, `prot_96plus`, `player_no_ceiling`, the `c7` value, or `*_unpriced`. Summaries: `group_by(.nm)`. Leg reuse: `group_by(.miss[0].m) | map(select(length>1))`.

**P9, walk-forward class gate rows, written to `wf_gate_rows.jsonl`:**

```
jq -s -c 'def cls: if .a>=0.97 and .c7=="prop_yes" then "std_yes_prop_97plus" elif .a>=0.97 and .c7=="prot_yes" then "prot_yes_97plus" elif .a>=0.97 then "other_97plus" elif .c7=="prot_yes" and .a<0.96 and .a>=0.85 then "prot_yes_85_96" elif .sp=="cbb" then "ncaab_lt97" elif .a>=0.90 and .st=="added" then "added_90_97" elif .a>=0.90 then "first_solo_90_97" elif .a>=0.80 and .st=="added" then "added_80_90" elif .a>=0.80 then "first_solo_80_90" else "lt80" end; map(select(.sp!="cwbb" and .a!=null and .a>0.03 and .a<0.995 and .ts!=null)) | map(. + {c:cls, td:.ts[0:10]}) as $R | ($R|sort_by(.ts)|unique_by([.m,.s])) as $U | ($R|map(.td)|unique) as $D | ($U|group_by(.c)|map({key:.[0].c, value:(. as $g | $D|map(. as $d | ($g|map(select(.td < $d))) as $p | {key:$d, value:{n:($p|length), g:(if ($p|length)>0 then ($p|map(.y - .a)|add/length) else 0 end)}})|from_entries)})|from_entries) as $TR | $R | map(($TR[.c][.td] // {n:0,g:0}) as $t | {tk, td, c, a, y, st, n_tr:$t.n, g_tr:$t.g, on:($t.n>=30 and $t.g<=(0 - 0.025)), p_adj:([[(.a + $t.g*$t.n/($t.n+200)), 0.01]|max, 0.995]|min)}) | .[]' /workspace/master-betting/research/claude_architect/reports/CLA-206_scripts/tl2.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-456_scripts/wf_gate_rows.jsonl
```

**P10, gate scoring on test rows with `td ≥ 2026-11-01`.** Brier with `p = a` against `p = p_adj`, overall and at 90c+. ON/OFF summaries by cell. Date-clustered Brier gain:

```
($R|map(select(.a>=0.90))|group_by(.td)|map({n:length, s:(map((.y - .a)*(.y - .a) - (.y - .p_adj)*(.y - .p_adj))|add)})) as $G | ($G|map(.n)|add) as $N | ($G|map(.s)|add/$N) as $m | {gain:$m, se:(($G|map((.s - $m*.n)*(.s - $m*.n))|add|sqrt)/$N)}
```

Ticket effect: group by `tk` and keep tickets with any ON leg. Then compute kept-all-hit, killed, `Σ A_keep(1 − A_drop)` and `Σ (1 − A_drop)` at the ask and at `p_adj`.

**P11, passed-winner cost.** Group `tl2` by ticket and keep `all(.y==1)` (10 winners; 5 have every leg priced and a fill price). Reprice each one under every rule with the P5 floor model; compare `pay0` (contracts) with `pay1`.

**P12, wins by fill-price bucket, from `tk.jsonl`.** Buckets at $0.20 / $0.04 / $0.01 / $0.002. For each bucket: tickets, wins, `Σ price` (price-implied wins), `Σ A` over priced tickets (ask-implied wins), stake, and the payout of winners.

## Check values

| Quantity | Value |
|---|---|
| Tickets / wins / stake | 561 / 10 / $1,490.06 |
| Misses per losing ticket | 1: 40, 2: 49, 3: 59, 4+: 403 |
| Priced tickets for dollar counterfactuals | 186 (stake $402.95, payout $50.51, value at ask $272.89) |
| Unique legs | 8,062 |
| Same-game added 90–97c, unique | n 1,627, +0.2 pp (SE 0.6) |
| Standard YES floor 97c+, unique | 42 of 47, −8.3 pp (SE 2.6) |
| `*PROT` YES 97c+, unique | 65 of 65 |
| R2b rescues obs / exp | 5 / 0.25; conditional 5 / 1.16 |
| Walk-forward Brier at 90c+ | 0.07783 → 0.07731; gain 0.00053 (SE 0.00026) |
| Tickets above 5x posted | 284, $973.21 staked, 0 wins, 4.41 price-implied |

## Traps met in this run

- **Voided legs are not in `tl2`.** A ticket wins exactly when its graded legs all hit; this was checked against settlements, 561 of 561.
- **Revenue is not payout.** Three Dec 15 winners have settlement revenue $0 (sold early). Value winners at contracts on both sides of a counterfactual, or the comparison is biased.
- **Shortening is not evidence.** Any rule that drops many legs "rescues" tickets mechanically. Always compare with `Σ A_keep(1 − A_drop)` and an ask-matched placebo.
- **Protected is not more accurate.** The PROT mandate is not a hit-rate fix for standard YES misses: protected and standard twins hit alike within games (CLA-394).
- **`ts` can be null.** A few `tl2` rows have null `ts`; filter them before using `ts` as an object key (jq error "Cannot use null (null) as object key").
- **A refused construct.** `{(.[0]):length}` inside a long program together with a `"team_"+.c7` string concatenation was refused as "brace with quote character"; `[.[0], length]` pairs work.
