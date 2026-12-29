# CLA-475 scripts: niche open models / repos post-mortem

Written Dec 27, 2026, 11:12 PM PT onward, by Claude Architect worker 8.

- Every number in the report came from single-line inline `jq`. `python3 -c` needed approval, so **no Python ran**. `cla475_niche_repo_postmortem.py` is an unexecuted port of stage 1, pass 2 and pass 6, and its parity with the jq outputs is unverified.
- No SQLite database was opened. No Dec 27+ results were used: inputs are `CLA-467_scripts/rows467.jsonl` (placed legs, tickers `26DEC26` or earlier), `CLA-467_scripts/tickets467.jsonl`, `CLA-286_scripts/s4_trk_flags.jsonl` (tracked Dec 3–26) and `CLA-055_scripts/legs_graded.jsonl` (Dabble, Nov 28–Dec 11).

## Files

| File | What |
|---|---|
| `rows475.jsonl` | Stage 1: the 10,953 rows of `rows467.jsonl` plus `gap` (= `mdl − a`), `iso` (walk-forward pooled PAV of `y` on `mdl`, fit on placed unique legs from earlier dates, 1c bins, needs 200+ training legs), `ig` (= `iso − a`), `np` (as-of count of earlier unique placed legs in the `sport|cls` cell), `lm` (last tracked mid from `s4_trk_flags.jsonl`), `clv` (= `lm − a`), `nf` (flags N1–N7) |
| `p1_calibration.json` | Unique-leg calibration by model-gap and iso-gap band, Brier comparisons (date-clustered z) |
| `p2_ticket_cf.json` | Ticket counterfactuals for R1, S1, N1–N7 and S1+N1…N7, with the exact random-drop null |
| `p3_flags_clv.json` | Per-flag leg calibration (all, ask ≥ 0.90, non-`*PROT`), N4/N5 by class, ask-based CLV bands |
| `p4_walkforward.json` | Date-by-date activation of each flag (n ≥ 50, gap ≤ −3 pp, game-clustered z ≤ −2 on earlier dates) and the test-date result |
| `p5_clv_mid_to_mid.json`, `p5b_clv_tight.json` | Mid-to-mid CLV bands (placement mid → last tracked mid) and the tight-quote check |
| `p6_ticket_ev_gate.json` | Ticket EV gate: ∏ model × fill multiplier ≥ 1 (OctagonAI-style edge gate / half-Kelly precondition), ∏ iso, ∏ mid |
| `p7_class_cuts.json` | `*PROT` YES by 96c and iso sign; tail-total NO and ceiling NO by model gap; Brier by sport |
| `p8_dabble.json` | Dabble legs by model-over-no-vig gap; 16-leg slips |
| `multiple_testing_ledger.jsonl` | 12 families, 87 cells, 0 promotions |
| `cla475_niche_repo_postmortem.py` | Unexecuted Python port (audit-only) |

## Stage 1 (rows475.jsonl), run verbatim

```
cat research/claude_architect/reports/CLA-286_scripts/s4_trk_flags.jsonl research/claude_architect/reports/CLA-467_scripts/rows467.jsonl | jq -c -n 'def pav: reduce .[] as $p ([]; . + [{s:$p.s, n:$p.n, lo:$p.x}] | until((length < 2) or ((.[-2].s/.[-2].n) < (.[-1].s/.[-1].n)); .[:-2] + [{s:(.[-2].s+.[-1].s), n:(.[-2].n+.[-1].n), lo:.[-2].lo}])); def isop($B; $x): if ($B|length)==0 then null else (($B | map(select(.lo <= $x)) | last) // $B[0]) | .s/.n end; reduce inputs as $r ({C:{}, R:[]}; if ($r|has("fam")) then .C[$r.tk+"|"+$r.sd] = {lm:$r.lm, la:$r.la, fa:$r.fa} else .R += [$r] end) | .C as $C | .R as $R | ($R | map(select(.a != null)) | sort_by(.ts) | unique_by(.tk+"|"+.sd)) as $U | ($R|map(.d)|unique) as $D | (reduce $D[] as $d ({}; .[$d] = ($U | map(select(.d < $d and .mdl != null)) | group_by((.mdl*100)|floor) | map({x:(((.[0].mdl*100)|floor)/100), s:(map(.y)|add), n:length}) | sort_by(.x) | pav))) as $ISO | (reduce $D[] as $d ({}; .[$d] = ($U | map(select(.d < $d)) | group_by(.sport+"|"+.cls) | map({key:(.[0].sport+"|"+.[0].cls), value:length}) | from_entries))) as $NP | $R[] | . as $r | ($ISO[$r.d]) as $B | (if $r.mdl != null and ($B|length) > 0 and (($B|map(.n)|add) >= 200) then isop($B; $r.mdl) else null end) as $iso | ($C[$r.tk+"|"+$r.sd]) as $c | (($NP[$r.d][$r.sport+"|"+$r.cls]) // 0) as $np | (if $r.mdl != null and $r.a != null then $r.mdl - $r.a else null end) as $gap | (if $iso != null and $r.a != null then $iso - $r.a else null end) as $ig | (if $c != null and $c.lm != null and $r.a != null then ($c.lm - $r.a) else null end) as $clv | . + {gap:$gap, iso:$iso, ig:$ig, np:$np, lm:($c.lm // null), clv:$clv, nf:[ (if $gap != null and $r.a >= 0.80 and $gap >= 0.02 then "N1_gap2" else empty end), (if $gap != null and $r.a >= 0.80 and $gap >= 0.05 then "N2_gap5" else empty end), (if $ig != null and $ig <= -0.02 then "N3_iso_neg" else empty end), (if $ig != null and $ig >= 0.02 then "N4_iso_pos" else empty end), (if $np < 30 and $r.cls != "PROT_FLOOR_YES" then "N5_new_cat" else empty end), (if $clv != null and $clv <= -0.02 then "N6_clv_neg_oracle" else empty end), (if $gap != null and $gap <= -0.02 then "N7_model_under" else empty end) ]}' > /workspace/master-betting/research/claude_architect/reports/CLA-475_scripts/rows475.jsonl
```

Check: 10,953 rows; 4,724 unique (tk|sd) legs with an ask after `unique_by` then filter, 4,751 with filter then `unique_by` (the report uses the second); iso on 3,773, CLV on 2,429; first iso date Dec 4.

## Pass 2 (p2_ticket_cf.json)

Same body as `CLA-467_scripts/passes_E_L_W.jq.txt` pass E, with the flag list per row replaced by `.f + .nf` and the rule list `R1_prot96, S1_standing, N1…N7, S1+N1…S1+N7`. Rescued = ticket had ≥ 1 miss and every miss is flagged; null = Σ over tickets of C(L−m, k−m)/C(L, k) (expected rescues when the same k legs are dropped at random).

## Other passes

Each is one `jq -s -c` program over `rows475.jsonl` (pass 5b and 6 join `s4_trk_flags.jsonl` / `tickets467.jsonl` with `cat a b | jq -n 'reduce inputs …'`, dispatching on `fam` / `fillmult`). The game-clustered z is Σ_g r_g / sqrt(Σ_g r_g²) with r = y − ask summed per game; Brier z is the same over dates on the per-leg Brier difference.

## Traps met

- `NEW_CATEGORY` (N5) fires on every leg of the first date (Dec 3, no earlier cells), so 42 of its 43 "rescues" empty the whole ticket. Any port must skip dates with no history.
- jq: `{k: .x >= 1}` is a syntax error; write `{k: (.x >= 1)}`.
- `s4_trk_flags.jsonl` covers player props only (ceiling NO and standard YES), so CLV is missing for `*PROT`, game lines and boosters.
