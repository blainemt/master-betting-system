# CLA-463 scripts and extracts (current-gaps post-mortem)

Written Dec 27, 2026, 10:55–11:40 PM PT, by Claude Architect worker 6.

- Every number in the report came from a single-line inline `jq` program, run from the repo root with absolute output paths. The runner refuses `python3` and `duckdb`.
- `cla463_gap_shadow.py` was not executed.
- No SQLite database, network call, RFQ or order was used.
- Every input row is dated Dec 26, 2026 or earlier.

## Inputs (re-used extracts)

| Path (relative to `research/claude_architect/reports/`) | Built by |
|---|---|
| `CLA-453_scripts/legs453.jsonl` | 10,953 placed ticket-legs (Dec 3–26) with placement-time ask `a`, bid `b`, `w`, `mid`, `cp`, `p_engine`, `y`; see `CLA-453_scripts/README.md` stage 2 |
| `CLA-456_scripts/tk.jsonl`, `settle.jsonl` | 561-ticket table and settlement rows; see `CLA-456_scripts/README.md` P1–P2 |
| `CLA-264_scripts/panel_cls.jsonl` | Offered tracker legs with bid, ask, mid and outcome |
| `CLA-452_scripts/res_dabble_sport.json` | Dabble 16-leg slip legs by sport (re-used, not recomputed) |

`L` below is `/workspace/master-betting/research/claude_architect/reports/CLA-453_scripts/legs453.jsonl`, and `O` is `/workspace/master-betting/research/claude_architect/reports/CLA-463_scripts/`. Substitute the absolute paths before running; the runner refuses shell variables.

## Programs

**p1 (arm calibration):**
```
jq -s -c 'def arm($k): if $k=="ask" then .a elif $k=="mid" then .mid elif $k=="cp" then .cp elif $k=="pe" then .p_engine elif $k=="min_cp_mid" then ([.cp,.mid]|min) elif $k=="cap945" then ([.cp,0.945]|min) elif $k=="min_pe_mid" then ([.p_engine,.mid]|min) else null end; def st($k): (length) as $n | map(. + {p:arm($k)}) as $R | ($R|map(.y - .p)|add/$n) as $g | ($R|group_by(.game)|map(map(.y - .p - $g)|add)|map(.*.)|add|sqrt/$n) as $se | {arm:$k, n:$n, hit:(($R|map(.y)|add/$n)*1000|round/10), p:(($R|map(.p)|add/$n)*1000|round/10), gap_pp:($g*1000|round/10), se_pp:($se*1000|round/10), brier:(($R|map(pow(.y - .p;2))|add/$n)*100000|round/100000), ll:(($R|map(if .y==1 then (0 - ([.p,0.001]|max|log)) else (0 - ([1 - .p,0.001]|max|log)) end)|add/$n)*10000|round/10000)}; map(select(.a!=null and .mid!=null and .cp!=null and .p_engine!=null)) | sort_by(.ts) | unique_by(.tk+"|"+.sd) as $U | ["ask","mid","cp","pe","min_cp_mid","cap945","min_pe_mid"] as $A | {all:($A|map(. as $k | $U|st($k))), early:($A|map(. as $k | $U|map(select(.d<="2026-12-15"))|st($k))), late:($A|map(. as $k | $U|map(select(.d>"2026-12-15"))|st($k))), cp_eq_ask:($U|map(select(.cp==.a))|length), n:($U|length)}' L > O/p1_arm_calibration.json
```
Check values: n 3,867; `cp_eq_ask` 1,511; mid Brier 0.11741.

**p2 (paired Brier and 90%+ bands):** the same `arm` dispatcher, plus:
```
def pd($x;$z): (length) as $n | map(pow(.y - arm($x);2) - pow(.y - arm($z);2)) as $D | ($D|add/$n) as $m | (map(. as $r | {g:.game, v:(pow($r.y - ($r|arm($x));2) - pow($r.y - ($r|arm($z));2))})|group_by(.g)|map(map(.v - $m)|add)|map(.*.)|add|sqrt/$n) as $se | {cmp:($x+"-"+$z), n:$n, d:$m, se:$se, z:($m/$se)}
```
It is applied to the same unique set, all and late, and to the subsets `cp≥0.90`, `cp≥0.90 and mid<0.90`, `cp≥0.90 and mid≥0.90`, and `mid≥0.90`. Check values: ask − mid z 2.24; `min_cp_mid` − mid z 2.39.

**p3 (ticket joint calibration):**
```
jq -s -c 'def prod: reduce .[] as $x (1; . * $x); def arm($k): if $k=="ask" then .a elif $k=="mid" then .mid elif $k=="pe" then .p_engine elif $k=="min_pe_mid" then ([.p_engine,.mid]|min) elif $k=="mid_cap945" then ([.mid,0.945]|min) else null end; def agg: . as $X | (length) as $n | {tickets:$n, legs:(map(.n)|add), M:(map(.M)|add), clean:(map(select(.M==0))|length), le1:(map(select(.M<=1))|length), arms:(["ask","mid","pe","min_pe_mid","mid_cap945"]|map(. as $k | {arm:$k, E:($X|map(.arms[$k].E)|add*10|round/10), ratio_M_E:(($X|map(.M)|add)/($X|map(.arms[$k].E)|add)*1000|round/1000), disp:(($X|map(pow(.M - .arms[$k].E;2))|add)/($X|map(.arms[$k].V)|add)*1000|round/1000), Pclean:($X|map(.arms[$k].P)|add*1000|round/1000), Ple1:($X|map(.arms[$k].P + .arms[$k].P1)|add*1000|round/1000)}))}; group_by(.ticket) | map(. as $L | {tk:$L[0].ticket, d:($L|map(.d)|max), n:($L|length), M:($L|map(1 - .y)|add), ok:($L|all(.mid!=null and .p_engine!=null and .a!=null)), ng:($L|map(.game)|unique|length), maxg:($L|group_by(.game)|map(length)|max), ns:($L|map(.sport)|unique|length), arms:(["ask","mid","pe","min_pe_mid","mid_cap945"]|map(. as $k | {key:$k, value:(if ($L|all(.mid!=null and .p_engine!=null and .a!=null)) then {E:($L|map(1 - arm($k))|add), V:($L|map(arm($k)*(1 - arm($k)))|add), P:($L|map(arm($k))|prod), P1:(($L|map(arm($k))|prod) * ($L|map((1 - arm($k))/arm($k))|add))} else null end)})|from_entries)}) | . as $ALL | map(select(.ok)) as $T | {all:($T|agg), early:($T|map(select(.d<="2026-12-15"))|agg), late:($T|map(select(.d>"2026-12-15"))|agg), by_conc:($T|group_by(if .maxg>=4 then "g4plus" elif .maxg>=2 then "g2_3" else "g1" end)|map({k:(if .[0].maxg>=4 then "g4plus" elif .[0].maxg>=2 then "g2_3" else "g1" end)} + agg)), by_len:($T|group_by(if .n<=6 then "a_le6" elif .n<=12 then "b_7_12" elif .n<=24 then "c_13_24" else "d_25plus" end)|map({k:(if .[0].n<=6 then "a_le6" elif .[0].n<=12 then "b_7_12" elif .[0].n<=24 then "c_13_24" else "d_25plus" end)} + agg)), by_ns:($T|group_by(.ns)|map({k:.[0].ns} + agg)), dropped:(($ALL|length) - ($T|length))}' L > O/p3_ticket_joint_calibration.json
```
Check values: 223 tickets, 9,027 legs, 1,321 misses, 1 clean; E at ask 1,105.7 and at mid 1,270.5.

**p4 (two-sided drop rules):** group by ticket; keep tickets where every leg has `mid` and `a`. Rules:
- G2a: `cp≥0.90 and mid<0.90`
- G2b: `mid<0.90`
- G2c: `cp−mid≥0.05`
- G2d: `a−mid≥0.03`
- G4: NBA NO
- G1: NCAAB
- F: `PROT_FLOOR_YES and a<0.96`

For each ticket, compute:
- dropped misses and dropped hits (the passed winners)
- dropped expected misses at the mid
- rescued: some dropped leg missed and every kept leg hit
- expected rescued: `Π_keep mid − Π_all mid`
- tickets with at most one miss, before and after
- median Π(1/ask), before and after

Exact program:
```
jq -s -c 'def prod: reduce .[] as $x (1; . * $x); def drop($r): if $r=="G2a_model90_mid_lt90" then (.cp!=null and .cp>=0.90 and .mid<0.90) elif $r=="G2b_mid_lt90" then (.mid<0.90) elif $r=="G2c_model_over_mid_5c" then (.cp!=null and (.cp - .mid)>=0.05) elif $r=="G2d_ask_minus_mid_3c" then ((.a - .mid)>=0.03) elif $r=="G4_nba_no" then (.sport=="nba" and .sd=="no") elif $r=="G1_ncaab" then (.sport=="ncaab") elif $r=="F_prot_lt96" then (.cls=="PROT_FLOOR_YES" and .a<0.96) else false end; group_by(.ticket) | map(select(all(.mid!=null and .a!=null))) as $T | ["G2a_model90_mid_lt90","G2b_mid_lt90","G2c_model_over_mid_5c","G2d_ask_minus_mid_3c","G4_nba_no","G1_ncaab","F_prot_lt96"] | map(. as $r | ($T|map(. as $L | ($L|map(select(drop($r)))) as $D | ($L|map(select(drop($r)|not))) as $K | {nd:($D|length), nk:($K|length), dm:($D|map(1 - .y)|add // 0), km:($K|map(1 - .y)|add // 0), dE:($D|map(1 - .mid)|add // 0), dh:($D|map(.y)|add // 0), resc:(($D|length)>0 and ($K|length)>0 and ($K|all(.y==1)) and ($D|any(.y==0))), xr:(if ($K|length)>0 and ($D|length)>0 then (($K|map(.mid)|prod) - ($L|map(.mid)|prod)) else 0 end), le1_after:(($K|length)>0 and (($K|map(1 - .y)|add)<=1)), le1_before:(($L|map(1 - .y)|add)<=1), mult_keep:(if ($K|length)>0 then ($K|map(1/.a)|prod) else null end), mult_all:($L|map(1/.a)|prod)})) as $X | {rule:$r, tickets:($T|length), affected:($X|map(select(.nd>0))|length), legs_dropped:($X|map(.nd)|add), dropped_misses:($X|map(.dm)|add), dropped_hits_passed_winners:($X|map(.dh)|add), dropped_exp_miss_at_mid:($X|map(.dE)|add*10|round/10), dropped_gap_pp:(if ($X|map(.nd)|add)>0 then ((($X|map(.dE)|add) - ($X|map(.dm)|add))/($X|map(.nd)|add)*1000|round/10) else null end), rescued_obs:($X|map(select(.resc))|length), rescued_exp_mid:($X|map(.xr)|add*100|round/100), le1_before:($X|map(select(.le1_before))|length), le1_after:($X|map(select(.le1_after))|length), med_mult_all:($X|map(.mult_all)|sort|.[length/2|floor]|round), med_mult_keep:($X|map(select(.mult_keep!=null))|map(.mult_keep)|sort|.[length/2|floor]|round)})|.[]' L > O/p4_rule_counterfactuals.jsonl
```
Note: `dropped_gap_pp` is (expected − realized misses) ÷ legs, so a negative value means the dropped legs missed more than their mid implied.

**p5 (`cp − mid` bands):** unique legs with `a`, `mid` and `cp`. Band on `cp − mid` at −5, −2, +2 and +5c. `src = cp_is_ask` when `cp == a`. The game-clustered `st` is computed against the mid, by band, for model rows only (all, early and late), and for the ≥ +5c band by class and by sport.

**p6 (top-k truncation):**
```
jq -s -c 'def prod: reduce .[] as $x (1; . * $x); group_by(.ticket) | map(select(all(.mid!=null and .a!=null)) | unique_by(.tk+"|"+.sd) | sort_by(0 - .mid)) as $T | [3,4,5,6,8,10,12,16] | map(. as $k | ($T|map(select(length>=$k))|map(.[0:$k] | {c:(all(.y==1)), pm:(map(.mid)|prod), pa:(map(.a)|prod), mult:(map(1/.a)|prod), m1:((map(1 - .y)|add)<=1), d:(map(.d)|max)})) as $X | {k:$k, tickets:($X|length), clean:($X|map(select(.c))|length), exp_clean_mid:($X|map(.pm)|add*100|round/100), exp_clean_ask:($X|map(.pa)|add*100|round/100), med_mult:($X|map(.mult)|sort|.[length/2|floor]*100|round/100), gross_per_ticket_at_ask_fair:(($X|map(if .c then .mult else 0 end)|add)/($X|length)*1000|round/1000), ev_per_ticket_mid_at_ask_fair:(($X|map(.pm*.mult)|add)/($X|length)*1000|round/1000), late_tickets:($X|map(select(.d>"2026-12-15"))|length), late_clean:($X|map(select(.d>"2026-12-15" and .c))|length), late_exp_mid:($X|map(select(.d>"2026-12-15"))|map(.pm)|add*100|round/100)})|.[]' L > O/p6_topk_truncation.jsonl
```

**p7 (NBA NO slice):** unique NBA NO legs with `a` and `mid`. Game-clustered `st` against the mid and the ask, plus Brier, for all, early, late, mid bands (95, 90, 85, below 85), series and date.

**p8 (side × width and micro-price):** unique legs with `b ≥ 0.30`. Cells are `[sd, width bucket]`. λ_side = Σ(y − mid)·h ÷ Σh², with h the half-spread, fit on `d ≤ Dec 15`. The late window is scored by paired Brier of `clip(mid + λh, 0.01, 0.995)` against the mid. Check values: λ_YES −2.62, λ_NO +0.147.

**p9 (top-k unique legs):** the same truncation as p6 for k = 3, 6 and 10. Legs are then pooled with `unique_by(tk|sd)`, and hit − mid is computed with date-clustered SE. Check values: k = 3 gives 474 unique legs, +2.5 pp, z 3.30.

**p10 (passed and placed):**
```
cat L /workspace/master-betting/research/claude_architect/reports/CLA-264_scripts/panel_cls.jsonl | jq -c -n 'reduce inputs as $r ({P:{}, O:[]}; if ($r|has("ticket")) then .P[$r.tk+":"+$r.sd] = 1 else (if ($r.d <= "2026-12-26" and $r.mid != null and $r.y != null) then .O += [$r] else . end) end) | ...' > O/p10_passed_vs_placed.json
```
The `...` part is a band × placed `group_by` with the game-clustered `st` against the mid, using `.g` as the game key. This program uses the general `reduce inputs` join pattern.

**p11 (P-clean reliability):** p6's sets for k ∈ {2, 3, 4, 5, 6, 8, 10, 12, 16}, deduplicated by the sorted leg-key string (1,825 sets). Bins on Π mid. Each bin reports realized clean, Π mid, Π ask, the date-clustered gap and Brier.

**Dollars (report §2.3):**
```
cat CLA-456_scripts/settle.jsonl CLA-456_scripts/tk.jsonl | jq -s -c '(map(select(has("mk")))|reduce .[] as $s ({}; .[$s.mk|split("-")[0]] = $s)) as $S | map(select(has("nm"))) | map(. + {rev:($S[.tk].rev), mult:(if .price!=null and .price>0 then 1/.price else null end)}) | ...'
```
Check values: 561 tickets, $1,490.06 staked, $58.56 settlement revenue. December: 294 tickets, $667.30, 5 wins, $8.55.

## Traps

- `cp` equals the ask on 39% of unique legs (builder fallback). Separate true model rows before judging the model.
- Tracker-panel mids and placement mids differ in time. Joins between `panel_cls` and placed legs produce band-membership artifacts (report §6).
- Three December wins show $0 settlement revenue (cash-outs). Never read `won` as revenue.
- Inside a `map(...)` over a literal list, `.` is the list element. Bind the input first (`. as $X`) before referencing ticket rows.
