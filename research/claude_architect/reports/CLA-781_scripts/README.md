# CLA-781 scripts: walk-forward validation of the G715 gate (pass 3)

Claude Architect worker 2, 2026-12-28, from 10:35 AM PT. Research and shadow prototype only.

- Every number came from inline single-line `jq` programs. `cla781_mid_select_shadow.py` is **unexecuted** (`python3` needs approval in this runner); its 4 unit tests have not been run.
- No SQLite database, `-wal`/`-shm`, parquet or protected app was opened. No network call, order or RFQ. No production file edited, no daemon touched, no git command.
- **Holdout:** `rows781.jsonl` keeps only tracker rows whose ticker game-date token is `26DECdd` with dd <= 26, *before* any result is joined. Settlements in `research/forward_tracker/results.jsonl` were joined only to those legs. No Dec 27+ outcome was read.

Paths: `LOG` = `research/forward_tracker/log.jsonl`, `RES` = `research/forward_tracker/results.jsonl`, `S` = this directory, `L758` = `research/claude_architect/reports/CLA-758_scripts/legs758.jsonl`. Type them in full (absolute) when pasting.

## Files

| File | Rows | What |
|---|---:|---|
| `rows781.jsonl` | 220,855 | Compact tracker quote rows `[leg, sport, market, side, threshold, tip, logged_at, ask, bid, model_p, model_generated, injury, event, cal_p]`, game dates Dec 3–26. Times are Pacific wall clock read as UTC (jq `mktime` ignores `%z`); only `-08:00` rows kept, so differences are exact |
| `legs781.jsonl` | 32,100 | One decision row per settled tracker leg: last quote at or before tip − 30 min (`q1`), last quote 60+ min before that (`q0`), first non-null injury label on the pre-decision path, outcome `y` |
| `g781.jsonl` | 32,100 | `legs781` + mid, width, quote age at decision, steam, class, G715 tracker-evaluable flags `R_*`, verdict `V` |
| `t1_class_verdict.json` | | Class × verdict at ask 85–99c (NHL verdict ignores the always-missing NHL injury label) |
| `t2_bands.json` | | Class × ask band (85–90, 90–95, 95–99), PASS vs not-PASS |
| `t3_walk_by_date.json` | | Per-date realized hit of ask ≥ 0.90 legs: all vs PASS vs not-PASS |
| `t4_rule_decomp.json` | | Each rule, width, quote-age and steam bucket at 90–99c |
| `t5_wide_by_date.json` | | Wide-quote block outcomes by date |
| `t6_select_mid_vs_ask.json` | | Pooled realized hit for selection on ask vs mid floors |
| `t7_select_paired_by_date.json` | | Per-date paired comparisons of selection rules (date-clustered t) |
| `f1_wf_width_cut.json` | | Walk-forward learned width cut vs fixed 5c / 2c / none |
| `f2_wf_offsets.json` | | Walk-forward class offsets on PASS legs vs mid (Brier) |
| `p1_prot_wf_cut.json` | | Placed `*PROT` YES legs: ask bands, per-date counts, walk-forward learned floor |
| `p2_clean_subticket.json` | | Complete placed tickets: counterfactual all-clean-legs subticket vs ask product |
| `cla781_mid_select_shadow.py` | | Shadow layer `cla781.mid_select_shadow.v1` (unexecuted) |
| `multiple_testing_ledger.jsonl` | 11 families | 152 cells |

## Programs

### X1 compact rows
```
jq -c 'def ep: sub("(?<x>[0-9]{2}:[0-9]{2}:[0-9]{2})(\\.[0-9]+)?-0(?<o>[78]):00";"\(.x)-0\(.o)00") | strptime("%Y-%m-%dT%H:%M:%S%z") | mktime; select(.ticker != null and .leg != null) | (.ticker|split("-")[1][0:7]) as $gd | select(($gd|test("^26DEC[0-9]{2}")) and (($gd[5:7]|tonumber) <= 26)) | select((.tip|test("-08:00")) and (.logged_at|test("-08:00"))) | [.leg, .sport, .market, .side, .threshold, (.tip|ep), (.logged_at|ep), .ask, .bid, .model_p, (if .model_generated == null then null else (.model_generated|sub("\\.[0-9]+";"")|sub("\\+00:00";"Z")|fromdateiso8601) end), .injury, (.ticker|split("-")[1]), .cal_p]' LOG > S/rows781.jsonl
```

### X2 decision row per leg (decision time D = tip − 1800 s)
```
cat S/rows781.jsonl RES | jq -n -c 'reduce inputs as $r ({P:{}, R:{}}; if ($r|type) == "array" then .P[$r[0]] += [$r] elif ($r.status == "finalized" and ($r.result == "yes" or $r.result == "no")) then .R[$r.ticker] = $r.result else . end) | . as $A | $A.P | to_entries[] | .key as $l | (.value|sort_by(.[6])) as $p | ($p[0]) as $f | ($l|split(":")) as $ks | ($A.R[$ks[0]]) as $res | select($res != null) | ($f[5] - 1800) as $D | ($p|map(select(.[6] <= $D))) as $pre | select(($pre|length) > 0) | ($pre[-1]) as $q1 | ($pre|map(select(.[6] <= ($q1[6] - 3600)))) as $old | {l: $l, s: $f[1], mk: $f[2], side: $f[3], thr: $f[4], g: $f[12], d: ("2026-12-" + ($f[12][5:7])), tip: $f[5], t1: $q1[6], a1: $q1[7], b1: $q1[8], mp1: $q1[9], mg1: $q1[10], inj1: $q1[11], cp1: $q1[13], t0: (if ($old|length) > 0 then $old[-1][6] else null end), a0: (if ($old|length) > 0 then $old[-1][7] else null end), b0: (if ($old|length) > 0 then $old[-1][8] else null end), injf: ($pre|map(.[11])|map(select(. != null))|first // null), nq: ($pre|length), y: (if $res == $ks[1] then 1 else 0 end)}' > S/legs781.jsonl
```

### X3 flags
```
jq -c '(if (.b1 != null and .b1 > 0 and .a1 != null) then ((.a1 + .b1)/2) else null end) as $m | (if (.b0 != null and .b0 > 0 and .a0 != null) then ((.a0 + .b0)/2) else null end) as $m0 | (.tip - 1800) as $D | ((.mk|test("^player_")) ) as $prop | . + {m: $m, w: (if $m == null then null else (((.a1 - .b1)*100)|round) end), qa: ((($D - .t1)/60)|round), st: (if ($m != null and $m0 != null) then ($m - $m0) else null end), prop: $prop, cls: (if $prop and .side == "yes" then "yes_floor" elif $prop then "no_ceiling" elif .mk == "total" then ("total_" + .side) elif .mk == "spread" then ("spread_" + .side) else "ml" end), news: (.injf != null and .inj1 != null and .injf != .inj1)} | . + {R_WIDE: (.w != null and .w > 5), R_NOQ: (.m == null), R_STALE: (.qa > 90), R_INJNE: (.prop and .inj1 == null), R_NEWS: .news, R_NCAAB: (.s == "ncaab"), steamb: (if .st == null then "NE" elif .st <= -0.02 then "DOWN" elif .st >= 0.02 then "UP" else "FLAT" end)} | . + {V: (if .R_WIDE then "BLOCK" elif (.R_NOQ or .R_STALE or .R_INJNE or .R_NEWS) then "HOLD" else "PASS" end)}' S/legs781.jsonl > S/g781.jsonl
```

### Shared cell definitions (T1, T2, T4)
`cz(f)`: mean of `y − f`, with a game-clustered SE (`group_by(.g)`, sum of centred residuals per game, root of the sum of squares over n). `cell`: n, games, dates, hit, mean ask, mean mid, `vask`/`vmid` = cz on ask/mid, Brier of mid and ask. Analysis verdict `V2` = BLOCK if width > 5c, HOLD if no mid, quote age > 90 min or injury label changed, else PASS (the NHL injury hold is dropped because the tracker never writes NHL labels).

### F1 learned width cut
Per group (props, NCAAB lines), ask 0.90–0.99. For each test date after 3 burn-in dates: on strictly earlier dates, pick the cut c ∈ {2,3,4,5,6,8,10,99} with the highest mean `y − ask` on kept legs, subject to keeping ≥ 50%. Score the test date. Per-date paired differences, date-clustered t.

### F2 offsets on PASS legs
Ask 0.85–0.99, PASS only. Expanding window, 3 burn-in dates. Class offset = Σ(y − m)/(n + 200) (and the same on ask) on earlier dates, clipped to [0.5, 0.995]. Per-date paired Brier difference against the mid.

### P1, P2
P1 over `L758`: unique placed legs (first copy by slate), `*PROT` YES, ask bands; walk-forward floor = smallest c in {0.88,…,0.98} whose earlier kept legs had ≥ 20 rows and mean `y − ask` ≥ 0 (else 0.98). P2: complete tickets (`rows == ticket_n_legs`), clean = not `blk`; subticket wins = all clean legs hit; expected = product of clean asks.

### T7 paired selection
Per date with ≥ 20 G715-PASS legs: hit(mid ≥ 0.90) − hit(ask ≥ 0.90 ∧ PASS), hit(PASS) − hit(ask ≥ 0.90), hit(mid ≥ 0.90) − hit(ask ≥ 0.90). Mean, date-clustered t, sign counts.
