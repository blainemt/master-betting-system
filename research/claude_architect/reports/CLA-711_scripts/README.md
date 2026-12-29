# CLA-711 scripts: pass 2 on CLA-665 (live and sharp-market integration, harvest coverage)

Report: `../cla-711_implementation_prototype_follow_through_on_report_cla_665_li.md`. Claude Architect worker 8, Dec 28, 2026, 07:58 to about 08:20 AM PT.

**What ran and what did not.** Every number comes from inline single-line `jq` programs with absolute paths. `cla711_gate.jq` is the exact gate body that ran on the fixtures (`fx_batch.json` → `fx_out.json`) and on the placed-leg replay (`replay_batch.json` → `replay_out.json`). `cla711_gate.py` and `test_cla711_gate.py` are a stdlib Python port and its unittest file. **They have not been executed**, because the runner refuses `python3`. The tests assert equality with `fx_out.json`.

No SQLite database, network call, order, RFQ or production file was touched. Every graded row is dated Dec 26 or earlier.

`R` = `/workspace/master-betting/research/claude_architect/reports`.

## Inputs (read-only)

| File | Rows | Use |
|---|---:|---|
| `R/CLA-645_scripts/e645.jsonl` | 32,356 | Tracker legs (NBA/NCAAB/NHL, Dec 3–26): first and last pre-tip quote, tip, outcome. PT clock parsed as Z |
| `R/CLA-650_scripts/j650.jsonl` | 10,953 | Placed ticket-legs: placement `ts` (PT), lead, `mnow`, `m60`, `age` (minutes), `nq` |
| `R/CLA-665_scripts/asof_gq.jsonl` | 32,356 | CLA-665 as-of breadth (bsearch version), used for comparison |
| `R/CLA-665_scripts/pl665.jsonl` | 10,953 | CLA-665 placed join with end-of-day `gq` |

## Outputs and golden values

| File | Golden values |
|---|---|
| `b711.jsonl` | 32,356 rows. `g0`/`g1`/`gT`/`gE` = tickers first seen at or before the first quote, the last quote, tip and end of log. `g1` exceeds CLA-665 `gma` on 8,433 rows (never below); mean gap 3.83. Tier agreement with CLA-665 `gqa` is 28,223 |
| `q1_breadth_defs.json` | Screen n 7,734. LO against vs last mid: eod −4.3 (3.3) n 133; bsearch as-of +1.0 (3.6) n 123; fixed as-of −0.7 (3.5) n 122; as-of at first quote −1.3 (3.1) n 155 |
| `q2_listing_burst.json` | First-quote screen n 7,798. vs m0: none +0.8 (0.5) n 3,656; some +0.2 (0.6) n 2,642; burst 0.0 (0.9) n 1,500 |
| `pl711.jsonl` | 10,953 rows. `tp` = placement time on the e645 clock; `gP` = breadth at placement; `qP` = game-level tercile at placement (0 if under 3 listed peer games or no tracker data) |
| `q3_placed_asof.json` | 5,845 ticket-legs, 3,498 unique; LO/REST agreement 3,131. W665-1 at placement: LO +2.9 (5.1) n 73, REST −4.3 (3.2) n 256 |
| `q4_s572_and_wf.json` | S572-1 NBA rebound NO: eod LO +2.7 (2.0) n 579; as-of LO +2.3 (1.7) n 675. WF: 6,338 legs, 15 dates, Brier mid 0.07544; arms A +0.00010, B (burst) +0.00017, C (fixed as-of tier) +0.00010 |
| `fx_out.json` | 12 fixture legs: L1 REQUOTE (gmb 4, gq 2, growth 3.0); L2–L6, L10, L11 BLOCK; L7 REPRICE p 0.90; L8, L12 PASS; L9 HOLD; dabble16 INSUFFICIENT (3 legs, joint 0.8036) |
| `replay_out.json` | 4,245 unique placed legs. BLOCK 1,913, PASS 1,831, REQUOTE 501. dabble16 OK_16 (function check only, pooled dates) |
| `q5_replay_summary.json` | vs ask: BLOCK −3.4 (1.1), PASS +0.2 (0.8), REQUOTE +2.6 (1.4). Audit complete on 0 legs |

## Key programs

The tie-correct as-of count used everywhere in this brief: `def cnt($a; $t): ($a|sort|bsearch($t + 0.5)) as $i | (if $i < 0 then (-1 - $i) else $i + 1 end);`. Stamps are integers, so searching for `t + 0.5` never hits an element, and the insertion point is exactly the count of stamps `<= t`. CLA-665 used `bsearch(t)` and then `+1`. When several stamps equal `t`, that returns the index of one of them and undercounts.

Build `b711.jsonl` (the first version used `map(select(. <= $t))|length`, which is equivalent):
```
jq -s -c 'def cnt($a; $t): ($a | map(select(. <= $t)) | length); map((.l|split(":")) as $q | ($q[0]|split("-")) as $p | {l, s, mk, d, y, sd:$q[1], tk:$q[0], gt:$p[1], tip, t0, t1, a0, b0, a1, b1}) | (group_by(.gt) | map({key:.[0].gt, value:(group_by(.tk) | map(map(.t0)|min) | sort)}) | from_entries) as $F | map($F[.gt] as $a | . + {m0:((.a0+.b0)/2), m1:((.a1+.b1)/2), lead0:(((.tip-.t0)/60)|floor), lead1:(((.tip-.t1)/60)|floor), g0:cnt($a; .t0), g1:cnt($a; .t1), gT:cnt($a; .tip), gE:($a|length)}) | group_by(.s + .d) | map((map(.g1)|sort) as $v | ($v|length) as $n | (map(.g0)|sort) as $u | map(. + {q1:(if .g1 < $v[($n/3|floor)] then 1 elif .g1 < $v[(2*$n/3|floor)] then 2 else 3 end), q0:(if .g0 < $u[($n/3|floor)] then 1 elif .g0 < $u[(2*$n/3|floor)] then 2 else 3 end)})) | flatten | .[]' R/CLA-645_scripts/e645.jsonl > R/CLA-711_scripts/b711.jsonl
```

Screen (as in CLA-665): `.a0 - .b0 <= 0.0501 and .b0 >= 0.30 and .m0 >= 0.85 and .a0 <= 0.99 and .a1 - .b1 <= 0.0501 and .b1 >= 0.30`. Q2 drops the last-quote part. Cell helper `cl(f)`: the CLA-665 game-clustered SE with a binomial floor (copied verbatim). Burst bin: `g1/g0 − 1` < 0.05 none, < 0.20 some, else burst. Late bin: `gT/g1 − 1 ≥ 0.10`.

`pl711.jsonl`: `tp = (.ts[0:19] | sub(" "; "T") + "Z" | fromdateiso8601)`. All placement stamps are PT (`-08:00`, ` PT`, or blank on 181 rows), so `tp` sits on the e645 clock. Peers are the games of the same sport and date (from e645) with at least one ticker listed by `tp`. The full program is in the session log. It is the b711 builder plus a `has("ticket")` dispatch.

Replay batch: legs are `unique_by(tk:sd)` after `sort_by(tp)` (earliest placement). Mapping: `ticker=tk, now_ts=tp, tip_ts=tp+lead*60, bid=b, ask=a, steam60=mnow−m60, quote_age_min=age if nq>0`. Batch flags: `allow_live true`, `p_floor 0`. There are no first_mid, book or news inputs, so those checks are NOT_EVALUATED on every leg.

Gate: paste the body of `cla711_gate.jq` as the inline program (`jq -c '<body>' batch.json`). `jq -f` is refused in this runner.

Dabble unit test (ran): `jq -n -c 'def gate: <body>; def mk($n): …; [mk(17), mk(15), (mk(17) | .legs[3].tip_ts = 1799990000)] | map(gate)'`. Result: `OK_16` with 16 distinct entities and joint 0.6206; `INSUFFICIENT` with 15; `INSUFFICIENT` with 15 once one leg is in play.
