# CLA-740 scripts and extracts

Support files for `../cla-740_failure_mode_and_post_mortem_review_follow_through_on_report.md`. Computed Dec 28, 2026, 08:47–09:05 PT with single-line inline `jq`; `python3` is refused in this runner. No database, parquet file, network call, RFQ or order was used.

Holdout: only games on or before Dec 26 are used. Any ticket holding a leg whose ticker date token is 26DEC27 or later is removed when `tk740.jsonl` is built. The exception is `q4_dec25_26_tickets.jsonl`, which was built from an earlier version of the table and still includes D26LATE_BIG_PROT_5 with its sealed legs counted; ignore that row.

Run every program from any directory; all paths are absolute. `R=/workspace/master-betting/research/claude_architect/reports` below is shorthand only. The runner refuses shell variables in redirects, so type the full path.

## Inputs

- `R/CLA-732_scripts/pl732.jsonl` (10,202 placed ticket-legs Dec 1–26; 44 of them are sealed, see report §9.1)
- `R/CLA-732_scripts/tix732.jsonl` (265 tickets: stake, payout `ct`, held `win`)
- `data/real_bets/2026-12-2[56]_*.json` (39 receipts)
- `research/preflight/receipts/2026-12-26/*.json` (26 audits of 5 tickets)

## Build order and programs

1. `rb.jsonl`: receipt fields.
```
cat /workspace/master-betting/data/real_bets/2026-12-2[56]_*.json | jq -s -c 'map({tag:(.tag // .ticket), mve:(.mve // .market_ticker // .ticker), ts:.ts_pt, own:.owner_requested, n:(.n_legs // (.legs|length)), post:.posted_mult, fair:.fair_mult, fb:.fair_basis, fill:(.fill_multiple // .filled_mult), tgt:.target_multiple, ffr:(.fill_over_fair // .under_target_exception.fill_over_fair), ut:(.under_target // null), utx:(.under_target_exception != null), pv:(.prebet_audit_verdict // null), st:(.stake // .all_in), dec:.decision, live:.live}) | .[]' > R/CLA-740_scripts/rb.jsonl
```
   Trap: the two BOWL20 receipts store `mve` as an object. Skip non-string keys when joining.

2. `tk740.jsonl`: ticket table, with sealed tickets removed. `ap` = Π ask, `fm` = ct/stake, `r` = fm·ap = fill/posted.
```
cat R/CLA-732_scripts/tix732.jsonl R/CLA-732_scripts/pl732.jsonl | jq -n -c 'reduce inputs as $r ({}; if ($r|has("L")) then .[$r.tk].st = $r.stake | .[$r.tk].ct = $r.ct | .[$r.tk].win = $r.win | .[$r.tk].tw = $r.tw | .[$r.tk].d = $r.d else .[$r.tk].legs += [{l:$r.l, a:$r.a, y:$r.y, s:$r.s, cls:$r.cls, prot:$r.prot, mp:$r.mp_t, cal:$r.cal, reuse:$r.reuse, pt:$r.pt, tip:$r.tip, a1:$r.a1, b1:$r.b1, side:$r.side, pl:$r.pl}] | .[$r.tk].c = $r.c end) | to_entries | map(.value + {tk:.key}) | map(select(.legs != null)) | map(select(.legs | map(.l | test("26DEC2[7-9]|26DEC3")) | any | not)) | map(. as $t | ($t.legs|map(select(.a==null))|length) as $na | ($t.legs|map(.a // 1)|reduce .[] as $x (1; . * $x)) as $ap | $t + {n:($t.legs|length), nmiss:($t.legs|map(select(.y==0))|length), na:$na, ap:$ap, fm:(if ($t.st != null and $t.ct != null and $t.st > 0) then ($t.ct/$t.st) else null end)} | . + {r:(if (.fm != null and .na == 0) then (.fm * .ap) else null end)}) | .[]' > R/CLA-740_scripts/tk740.jsonl
```
   Check: 264 tickets, 10,157 legs, 0 sealed, 2 held wins, max date 2026-12-26.

3. `q1_shortfill_tickets.json`: ticket bands by r and EV at ask.
```
jq -s -c '{bands:(map(select(.r!=null)) | map(. + {b:(if .r < 0.3 then "a<0.30" elif .r < 0.5 then "b0.30-0.50" elif .r < 0.6 then "c0.50-0.60" elif .r < 0.8 then "d0.60-0.80" else "e>=0.80" end)}) | group_by(.b) | map({b:.[0].b, t:length, legs:(map(.n)|add), miss:(map(.nmiss)|add), exp_miss:(map(.legs|map(1 - .a)|add)|add|.*10|round/10), gap_copies_pp:(((map(.legs|map(.y - .a)|add)|add) / (map(.n)|add))*1000|round/10), held_win:(map(select(.win))|length), exp_win:(map(.ap)|add|.*100|round/100), stake:(map(.st // 0)|add|.*100|round/100), ev_at_ask:(map((.st // 0) * (.r - 1))|add|.*100|round/100), med_n:(map(.n)|sort|.[length/2|floor])})), grp:(map(select(.r!=null and .st!=null)) | map(. + {g:(if .r < 0.5 then "short" else "ok" end)}) | group_by(.g) | map({g:.[0].g, t:length, stake:(map(.st)|add|.*100|round/100), ev_at_ask:(map(.st * (.r - 1))|add|.*100|round/100), mean_r:((map(.r)|add)/length*1000|round/1000), held_wins:(map(select(.win))|length), exp_wins:(map(.ap)|add|.*100|round/100)}))}' R/CLA-740_scripts/tk740.jsonl
```

4. `q1b_shortfill_legs.jsonl`: unique-leg gap by period and short/ok group (dedupe by leg, keeping the lowest r).
```
jq -s -c 'map(select(.r!=null)) | map(. as $t | .legs[] | . + {r:$t.r, d:$t.d}) | map(. + {g:(if .r < 0.5 then "short" else "ok" end), per:(if .d < "2026-12-12" then "p1" elif .d < "2026-12-23" then "p2" else "p3" end)}) | map(select(.a != null)) | (group_by([.per, .g]) + group_by(.g)) | map((group_by(.l) | map(min_by(.r))) as $u | {per:(if (map(.per)|unique|length) > 1 then "all" else .[0].per end), g:.[0].g, copies:length, uniq:($u|length), hit:(($u|map(.y)|add)/($u|length)*1000|round/10), ask:(($u|map(.a)|add)/($u|length)*1000|round/10), gap_pp:((($u|map(.y - .a)|add)/($u|length))*1000|round/10), z:((($u|map(.y - .a)|add)) / ($u|map(.a*(1-.a))|add|sqrt) *100|round/100), brier_ask:(($u|map((.a - .y)*(.a - .y))|add)/($u|length)*10000|round/10000)}) | .[]' R/CLA-740_scripts/tk740.jsonl
```

5. `q2_leg_rules.json`: 10 leg-drop rules with two-sided ticket counts. `sh` = (tickets that day carrying the leg) / (tickets that day).
```
jq -s -c 'def R($k): if $k == "nomp" then (.mp == null) elif $k == "gap8" then (.mp != null and .mp - .a > 0.0799) elif $k == "ask80" then (0.80 > .a) elif $k == "prot96" then (.prot and .side == "yes" and 0.96 > .a) elif $k == "no90" then (.side == "no" and .cls == "prop_no" and 0.90 > .a) elif $k == "share50" then (.side == "no" and 0.95 > .a and .sh > 0.5) elif $k == "early3h" then (.tip != null and .pt != null and (.cls|startswith("prop")) and (.tip - .pt) > 10800) elif $k == "early6h" then (.tip != null and .pt != null and (.cls|startswith("prop")) and (.tip - .pt) > 21600) elif $k == "wide4" then (.a1 != null and .b1 != null and (.a1 - .b1) > 0.0401) elif $k == "ncaab" then (.s == "ncaab") else false end; def st($u): {u:($u|length), gap:(if ($u|length) > 0 then (($u|map(.y - .a)|add)/($u|length)*1000|round/10) else null end), z:(if ($u|length) > 0 then (($u|map(.y - .a)|add)/($u|map(.a*(1-.a))|add|sqrt)*100|round/100) else null end), brier:(if ($u|length) > 0 then (($u|map((.a - .y)*(.a - .y))|add)/($u|length)*10000|round/10000) else null end), miss:($u|map(select(.y==0))|length), xmiss:($u|map(1 - .a)|add // 0|.*10|round/10)}; [.[] | . as $t | .legs[] | . + {tk:$t.tk, d:$t.d, win:$t.win}] as $L | ($L | group_by(.d) | map({key:.[0].d, value:(map(.tk)|unique|length)}) | from_entries) as $T | ($L | group_by([.d,.l]) | map({key:([.[0].d, .[0].l]|join("|")), value:length}) | from_entries) as $C | ($L | map(. + {sh:($C[([.d, .l]|join("|"))] / $T[.d])}) | map(select(.a != null))) as $A | ($A | group_by(.tk)) as $TK | ["nomp","gap8","ask80","prot96","no90","share50","early3h","early6h","wide4","ncaab"] | map(. as $k | ($A|map(select(R($k)))) as $D | ($A|map(select(R($k)|not))) as $K | {k:$k, copies:($D|length), drop:st($D|group_by(.l)|map(.[0])), keep:st($K|group_by(.l)|map(.[0])), miss_copies_removed:($D|map(select(.y==0))|length), all_miss_copies:($A|map(select(.y==0))|length), rescued:($TK|map(select((map(select(.y==0))|length) > 0 and (map(select(.y==0 and (R($k)|not)))|length) == 0))|length), tickets_touched:($TK|map(select(map(select(R($k)))|length > 0))|length), winners_touched:($TK|map(select(.[0].win and (map(select(R($k)))|length > 0)))|length), one_short_after:($TK|map(select((map(select(.y==0 and (R($k)|not)))|length) == 1))|length)})' R/CLA-740_scripts/tk740.jsonl > R/CLA-740_scripts/q2_leg_rules.json
```

6. `q3_stack_period.json`: base = drop `prot96` ∪ `ncaab`; incremental rules on the residual; stability by period. This is the same `R` and `st` as step 5, plus `unprotyes` (`.cls == "prop_yes" and (.prot|not)`), with `$A` extended by `per` and then:
```
... ($A | map(select((R("prot96") or R("ncaab"))|not))) as $B | {base_remaining:st($B|group_by(.l)|map(.[0])), base_by_period:($B|group_by(.per)|map({per:.[0].per} + st(group_by(.l)|map(.[0])))), incremental:(["nomp","gap8","ask80","no90","share50","early3h","wide4","unprotyes"] | map(. as $k | {k:$k, drop:st($B|map(select(R($k)))|group_by(.l)|map(.[0])), keep:st($B|map(select(R($k)|not))|group_by(.l)|map(.[0]))})), by_period:(["prot96","ncaab","nomp","share50","wide4","gap8","unprotyes","early3h"] | map(. as $k | {k:$k, p:($A|map(select(R($k)))|group_by(.per)|map({per:.[0].per} + st(group_by(.l)|map(.[0]))))}))}
```

7. `pf26_legs.jsonl` and the audit join (report §4.6).
```
cat /workspace/master-betting/research/preflight/receipts/2026-12-26/*.json | jq -s -c 'group_by(.ticket_id) | map(max_by(.audited_at_pt)) | map(. as $r | ($r.legs | to_entries | map(.key as $i | .value as $g | {t:$r.ticket_id, at:$r.audited_at_pt, i:$i, l:([($g.ticker // $g.market_ticker), ($g.side // "yes")]|join(":")), ask:($g.side_ask // $g.ask), chk:([$r.blocks[]? | select(.leg_index == $i) | .check]|unique), fl:([$r.flags[]? | select(.leg_index == $i) | .check]|unique)}))) | .[] | .[]' > R/CLA-740_scripts/pf26_legs.jsonl
cat R/CLA-740_scripts/pf26_legs.jsonl R/CLA-732_scripts/pl732.jsonl | jq -n -c 'reduce inputs as $r ({p:{}, f:[]}; if ($r|has("chk")) then .f += [$r] elif ($r.d == "2026-12-26" or $r.d == "2026-12-25") then .p[$r.l] = {y:$r.y, a:$r.a} else . end) | .p as $P | .f | map(. + {sealed:(.l|test("26DEC2[7-9]")), y:($P[.l].y), a:($P[.l].a)}) | map(select((.sealed|not) and .y != null and .a != null)) | {n:length, by_check:([.[] | . as $x | (if (.chk|length) == 0 then ["none"] else .chk end)[] | {c:., y:$x.y, a:$x.a, l:$x.l}] | group_by(.c) | map((group_by(.l)|map(.[0])) as $u | {c:.[0].c, u:($u|length), miss:($u|map(select(.y==0))|length), hit:(($u|map(.y)|add)/($u|length)*1000|round/10), ask:(($u|map(.a)|add)/($u|length)*1000|round/10), z:(($u|map(.y - .a)|add)/($u|map(.a*(1-.a))|add|sqrt)*100|round/100)}))}'
```
   Audit legs carry no ask, so the ask comes from `pl732`. 46 of 123 audited legs are sealed (26DEC27) and are excluded.

8. `q5_base_ticket_cf.json` (drop counterfactual) and `q7_swap_expected_wins.json` (swap). Class gaps: −0.057 for `prot96`, −0.030 for NCAAB, +0.005 for the rest. The walk-forward `g2` uses −0.069 (the Dec 12–22 `prot96` estimate) for Dec 23–26 tickets. Each leg's probability is clipped at 0.999.
```
jq -s -c 'def g: if (.prot and .side == "yes" and 0.96 > .a) then -0.057 elif .s == "ncaab" then -0.030 else 0.005 end; def g2($d): if (.prot and .side == "yes" and 0.96 > .a) then (if $d < "2026-12-23" then -0.057 else -0.069 end) elif .s == "ncaab" then -0.029 else 0.005 end; map(select(.na == 0)) | map(. as $t | {d, n, win, p_ask:.ap, p_true:($t.legs|map(.a + g)|map(if . > 0.999 then 0.999 else . end)|reduce .[] as $x (1; . * $x)), p_swap:($t.legs|map(.a + 0.005)|map(if . > 0.999 then 0.999 else . end)|reduce .[] as $x (1; . * $x)), p_true_wf:($t.legs|map(.a + g2($t.d))|map(if . > 0.999 then 0.999 else . end)|reduce .[] as $x (1; . * $x)), k:($t.legs|map(select(g != 0.005))|length)}) | {all:{t:length, held:(map(select(.win))|length), e_ask:(map(.p_ask)|add*100|round/100), e_true:(map(.p_true)|add*100|round/100), e_swap:(map(.p_swap)|add*100|round/100)}, p3:(map(select(.d >= "2026-12-23")) | {t:length, held:(map(select(.win))|length), e_ask:(map(.p_ask)|add*100|round/100), e_true_wf:(map(.p_true_wf)|add*100|round/100), e_swap:(map(.p_swap)|add*100|round/100), mean_k:((map(.k)|add)/length*10|round/10)}), by_k:(group_by(if .k == 0 then 0 elif .k > 9 then 10 else 1 end) | map({kb:(.[0].k|if . == 0 then "0" elif . > 9 then "10+" else "1-9" end), t:length, held:(map(select(.win))|length), e_true:(map(.p_true)|add*100|round/100), e_swap:(map(.p_swap)|add*100|round/100)}))}' R/CLA-740_scripts/tk740.jsonl
```

9. `q6_share_sweep.json`: residual NO legs under 95c, `sh > h` for h in {0.15, 0.20, 0.25, 0.30, 0.40, 0.50}, split train (Dec 1–22) / test (Dec 23–26). This is the same `$T`/`$C` construction as step 5, with `per` defined as `train_p1p2`/`test_p3` and `map(select(B|not))` applied before the sweep.

10. `q8_dispersion.json`: residual unique legs grouped by game token (`.l|split("-")|.[1]`). φ = Σ(m−E)² / ΣV over games and over tickets. The pair counts compare observed both-miss pairs with Σ(1−a_i)(1−a_j), split by same or opposite side.

11. `q9_residual_clean_subtickets.json`: for each ticket's kept legs, observed all-hit vs Π ask, by kept-leg count band.

12. `q10_haircut_by_size.json`, `q11_haircut_wf.json`: median r and count with r < 0.5, by leg-count band and by posted band (1/ap), split train/test. EV per $1 = Σ st(r−1) / Σ st.

13. `q12_near_dup_pairs.json`: same-day ticket pairs Dec 21–26, Jaccard over leg ids. `shared_miss` counts misses on ticket a that are also on b.
```
cat R/CLA-740_scripts/rb.jsonl R/CLA-740_scripts/tk740.jsonl | jq -n -c 'reduce inputs as $r ({rb:{}, t:[]}; if ($r|has("mve")) then (if ($r.mve|type) == "string" then .rb[$r.mve] = $r.tag else . end) else .t += [$r] end) | .rb as $RB | .t | map(select(.d >= "2026-12-21")) | map({tag:($RB[(.c // "x")] // .tk[5:12]), d, L:(.legs|map(.l)), m:(.legs|map(select(.y==0))|map(.l))}) | . as $T | [range(0; length) as $i | range($i+1; length) as $j | select($T[$i].d == $T[$j].d) | ($T[$i].L - ($T[$i].L - $T[$j].L) | length) as $in | ([$T[$i].L[], $T[$j].L[]]|unique|length) as $un | {a:$T[$i].tag, b:$T[$j].tag, d:$T[$i].d, J:($in/$un*100|round/100), na:($T[$i].L|length), nb:($T[$j].L|length), shared_miss:($T[$i].m - ($T[$i].m - $T[$j].m) | length)} | select(.J >= 0.6)] | {pairs_ge60:length, ge90:(map(select(.J >= 0.9))|length), list:(sort_by(-.J)|.[0:25])}'
```

## Check values

| Item | Value |
|---|---|
| Tickets / legs | 264 / 10,157 |
| Held wins | 2 |
| Short tickets | 76, $132.68 staked, EV at ask −$93.77 |
| Other tickets | 165, $310.23 staked, EV at ask −$64.64 |
| `prot96` drop | 642 unique legs, 116 misses vs 79.2 expected, z −4.47 |
| Residual after base | 3,767 unique legs, +0.5 pp, z +0.97 |
| Expected held wins | 8.55 at ask, 7.96 class-corrected, 9.33 with swaps |
| Same-day pairs, Dec 21–26 | 33 with J ≥ 0.6, 5 with J ≥ 0.9 |

## jq traps hit in this run

- A receipt `mve` that is an object breaks `.rb[$r.mve] = …` with "Cannot index object with object".
- `pl732.jsonl` is not holdout-clean: filter on the ticker date token, not on `d`.
