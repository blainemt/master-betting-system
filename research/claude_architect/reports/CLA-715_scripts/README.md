# CLA-715 scripts: as-of-placement replay of the CLA-660 niche-repo live/sharp gate

Claude Architect worker 6, 2026-12-28, from 08:03 AM PT. Research and shadow prototype only.

- `python3` needed approval in this runner and `jq -f` is refused, so every number in the report comes from the inline single-line `jq` programs below, run exactly as shown. `g715_gate.jq` is the same gate program text, saved for reading. `cla715_niche_live_gate.py` is a line-by-line Python port with a `unittest` suite that reads the same fixtures. The port has **not been executed**.
- No SQLite database, `-wal`/`-shm` file, parquet file or protected app was opened. No network call, order or RFQ. No production file edited, no daemon touched, no git command.
- Holdout: every graded row comes from `research/loss_autopsy/legs_all.jsonl` slates Dec 1–25 (quoted legs Dec 3–23). `shadow_cla715_dec28.jsonl` is built from tracker **quote fields only** (no `result` field read or written).

`R` = `/workspace/master-betting/research/claude_architect/reports`, `S` = `R/CLA-715_scripts`, `LOG` = `/workspace/master-betting/research/forward_tracker/log.jsonl`. Type them in full when pasting (the runner refuses shell variables).

## Files

| File | Rows | What |
|---|---:|---|
| `placed_leg_patterns.txt` | 4,572 | `"leg":"TICKER:side"` grep keys for every non-NFL placed leg |
| `placed_paths.jsonl` | 16,293 | Tracker quote rows for those legs (ask, bid, model_p, model_generated, injury label). `t`/`tip` are Pacific wall clock read as UTC (add 28,800 s for true epoch); `mg` is true UTC |
| `placed_asof.jsonl` | 7,358 | One row per graded placed ticket-leg (NBA, NHL, NCAAB): placement time, ask paid, result, ticket fields, plus the last tracker quote **at or before placement** (`q1`) and the last quote 60+ min before that (`q0`) |
| `placed_gate_input.jsonl` | 7,358 | Same rows normalised to `cla715.gate_input.v1` |
| `placed_gate_out.jsonl` | 7,358 | G715 output, schema `cla715.niche_live_gate.v2`, outcome in `ctx.y` |
| `q1_rules.json`, `q1u_rules_unique.json` | | Hard-rule blocks on ticket-legs and on unique legs |
| `q2_soft.json` | | Soft signals (steam, model EV class, quote age, model age, S660-1) on ticket-legs, 80–99c |
| `q3_nba_evu.json` | | NBA `REPO_EV_USABLE` stress test on unique legs + walk-forward offset |
| `q4_tickets.json`, `tickets715.json` | 131 tickets | Ticket win rate vs ask product by block count and overclaim tercile |
| `q5_calibration.json` | 3,663 unique legs | Calibration bands, rule-clean vs blocked |
| `q6_ticket_misses.json` | 190 tickets | Excess misses per ticket split into blocked and clean legs |
| `dec28_paths.jsonl`, `shadow_cla715_dec28.jsonl` | 1,268 / 975 | Dec 28 forward quote paths and G715 shadow rows (no outcomes) |
| `g715_fixtures.jsonl`, `g715_fixture_out.jsonl` | 16 | Unit-test cases (input + expected fields) and the gate output on them: **16/16 pass** |
| `g715_gate.jq` | | Gate program text |
| `cla715_niche_live_gate.py` | | Python port + `unittest` (unexecuted) |
| `multiple_testing_ledger.jsonl` | 7 families | This brief's tested arms |

## Programs (one line each, exactly as run)

### E1 placed-leg keys and tracker paths
```
jq -r 'select(.sport != "nfl" and .ticker != null and .side != null) | "\"leg\":\"" + .ticker + ":" + .side + "\""' /workspace/master-betting/research/loss_autopsy/legs_all.jsonl | sort -u > S/placed_leg_patterns.txt
```
```
grep -h -F -f S/placed_leg_patterns.txt LOG | jq -c '{l: .leg, s: .sport, mk: .market, g: .game_id, tip: (.tip|sub("(?<x>[0-9]{2}:[0-9]{2}:[0-9]{2})-08:00";"\(.x)-0800")|strptime("%Y-%m-%dT%H:%M:%S%z")|mktime), t: (.logged_at|sub("(?<x>[0-9]{2}:[0-9]{2}:[0-9]{2})-08:00";"\(.x)-0800")|strptime("%Y-%m-%dT%H:%M:%S%z")|mktime), a: .ask, b: .bid, mp: .model_p, mg: (if .model_generated == null then null else (.model_generated|sub("\\.[0-9]+";"")|sub("\\+00:00";"Z")|fromdateiso8601) end), inj: .injury, pm: .proj_min}' > S/placed_paths.jsonl
```
Timezone check: jq `strptime` + `mktime` ignores `%z`, so `t` and `tip` are wall clock as UTC (first row: logged 22:36:55 PT → `t` prints 22:36:55Z). Every tracker row in this extract is `-08:00`, so differences are exact and the true epoch is `t + 28800`.

### E2 as-of-placement join
```
cat S/placed_paths.jsonl /workspace/master-betting/research/loss_autopsy/legs_all.jsonl | jq -n -c 'def ep: sub("(?<x>[0-9]{2}:[0-9]{2}:[0-9]{2})(\\.[0-9]+)?-08:00";"\(.x)-0800")|strptime("%Y-%m-%dT%H:%M:%S%z")|mktime; reduce inputs as $r ({P:{}, R:[]}; if ($r|has("mg")) then .P[$r.l] += [$r] elif ($r|has("combo")) then (if ($r.sport != "nfl" and ($r.result == "hit" or $r.result == "miss") and ($r.placed|type) == "string" and ($r.placed|test("T[0-9]{2}:[0-9]{2}:[0-9]{2}(\\.[0-9]+)?-08:00"))) then .R += [$r] else . end) else . end) | . as $A | $A.R[] | (.ticker + ":" + .side) as $k | (.placed|ep) as $pt | (($A.P[$k] // []) | sort_by(.t)) as $path | ($path | map(select($pt >= .t))) as $pre | ($pre|last) as $q1 | (if $q1 == null then null else ($pre | map(select($q1.t - 3600 >= .t)) | last) end) as $q0 | ($pre|first) as $qf | {c: .combo, d: .slate_date, s: (if .sport == "cbb" then "ncaab" else .sport end), l: $k, mk: .market, side, cls: ((if (.player != null) then "prop_" else "line_" end) + .side), prot: ((.ticker|test("PROT")) ), a: .ask, y: (if .result == "hit" then 1 else 0 end), tw: .ticket_won, tn: .ticket_n_legs, pt: $pt, inj_entry: .injury_at_entry, mp_t: .model_p, np: ($pre|length), npath: ($path|length), tip: ($path[0].tip // null), g: ($path[0].g // .event_id), q1t: $q1.t, a1: $q1.a, b1: $q1.b, mp1: $q1.mp, mg1: $q1.mg, inj1: $q1.inj, pm1: $q1.pm, q0t: $q0.t, a0: $q0.a, b0: $q0.b, injf: $qf.inj, pmf: $qf.pm}' > S/placed_asof.jsonl
```
Coverage: 7,358 graded ticket-legs on 195 tickets; 3,873 have a pre-placement quote (NBA 2,232, NCAAB 956, NHL 685), 3,427 also a quote 60+ min earlier. Median quote age at placement 61 min (tracker logs about hourly). 232 legs were placed after tip.

### E3 normalise to `cla715.gate_input.v1`
```
jq -c '{leg: .l, sport: .s, market: .mk, side: .side, is_prop: (.cls|startswith("prop")), is_prot: .prot, now: (.pt + 28800), tip: (if .tip != null then .tip + 28800 else null end), ask: .a1, bid: .b1, ask_submit: .a, quote_t: (if .q1t != null then .q1t + 28800 else null end), mid_prev: (if (.b0 != null and .b0 > 0 and .a0 != null) then ((.a0 + .b0)/2) else null end), mid_prev_t: (if .q0t != null then .q0t + 28800 else null end), model_p: .mp1, model_t: .mg1, inj_first: .injf, inj_now: .inj1, inj_change_t: null, book_t: null, book_move: null, ctx: {c, d, g, cls, y, a, tw, tn, has_q: (.q1t != null)}}' S/placed_asof.jsonl > S/placed_gate_input.jsonl
```

### G715 gate
`jq -c '<body of g715_gate.jq>' S/placed_gate_input.jsonl > S/placed_gate_out.jsonl`. The same body is used for the fixtures and the Dec 28 seed.

### T1 unit tests
```
jq -c '.input + {ctx: {case: .case}}' S/g715_fixtures.jsonl | jq -c '<g715_gate.jq body>' > S/g715_fixture_out.jsonl
cat S/g715_fixtures.jsonl S/g715_fixture_out.jsonl | jq -n -c 'reduce inputs as $r ({E:{}, O:{}}; if ($r|has("expect")) then .E[$r.case] = $r.expect else .O[$r.ctx.case] = $r end) | . as $A | [$A.E | to_entries[] | .key as $c | .value as $e | ($A.O[$c]) as $o | {case: $c, fails: [$e | to_entries[] | .key as $k | .value as $v | (if ($o|has($k)) then $o[$k] elif ($o.flags|has($k)) then $o.flags[$k] else "MISSING" end) as $got | (if ($v|type) == "number" and ($got|type) == "number" then ((($v - $got)|fabs) > 0.000001) else ($v != $got) end) as $bad | select($bad) | {k: $k, want: $v, got: $got}]}] | {cases: length, passed: (map(select(.fails|length == 0))|length), failures: map(select(.fails|length > 0))}'
```
Result: `{"cases":16,"passed":16,"failures":[]}`.

### Q1u hard-rule blocks on unique legs (game cluster = ticker event segment)
```
jq -s -c 'def r4: (. * 10000 | round) / 10000; def cl(f): length as $n | (map(f)|add/$n) as $m | (group_by(.leg|split("-")[1]) | map(map(f - $m)|add) | map(. * .)|add|sqrt/$n) as $se | {m: ($m*100|r4), z: (if $se > 0 then (($m/$se)*100|round)/100 else null end)}; def cell: {n: length, games: (map(.leg|split("-")[1])|unique|length), dates: (map(.ctx.d)|unique|length), hit: (map(.ctx.y)|add/length|r4), ask: (map(.ctx.a)|add/length|r4), r_ask_pp: cl(.ctx.y - .ctx.a)}; map(select(.ctx.a != null and .ctx.y != null)) | . as $T | group_by(.leg) | map(.[0]) | . as $A | {ticket_legs: ($T|length), unique: length, rules: ([["BLOCK_PROT_YES_UNDER_96C","BLOCK_YES_PROP_WITHOUT_PROT","BLOCK_IN_PLAY_ON_PREGAME_TICKET","BLOCK_LIVE_EXCLUDED_SPORT","EXCLUDE_WIDE_QUOTE"][] as $k | {k: $k} + ($A|map(select(.holds|index($k)))|cell)]), clean: ($A|map(select(([.holds[]|select(startswith("BLOCK") or startswith("EXCLUDE"))]|length) == 0))|cell), clean_q: ($A|map(select(.mid != null and ([.holds[]|select(startswith("BLOCK") or startswith("EXCLUDE"))]|length) == 0))|cell + {mid: (map(.mid)|add/length|r4)}), s660_u: ($A|map(select(.flags.S660_1_VETO_SHADOW))|cell), q_by_date: ($A|group_by(.ctx.d)|map([.[0].ctx.d, length, (map(select(.mid != null))|length)]))}' S/placed_gate_out.jsonl > S/q1u_rules_unique.json
```
(`q1_rules.json` is the ticket-leg version clustered on `ctx.g`. Its `*PROT` row shows `games: 1` because `*PROT` legs have no tracker path and so no `g`. Use `q1u` for `*PROT`.)

### Q2 soft signals (ticket-legs, ask 0.80–0.99, quoted)
```
jq -s -c 'def r4: (. * 10000 | round) / 10000; def cl(f): length as $n | (map(f)|add/$n) as $m | (group_by(.leg|split("-")[1]) | map(map(f - $m)|add) | map(. * .)|add|sqrt/$n) as $se | {m: ($m|r4), z: (if $se > 0 then (($m/$se)*100|round)/100 else null end)}; def cell: {n: length, games: (map(.leg|split("-")[1])|unique|length), dates: (map(.ctx.d)|unique|length), hit: (map(.ctx.y)|add/length|r4), ask: (map(.ctx.a)|add/length|r4), mid: (map(.mid)|add/length|r4), r_ask: cl(.ctx.y - .ctx.a), r_mid: cl(.ctx.y - .mid)}; def grp(f): group_by(f) | map({k: (.[0]|f)} + cell); def evk: if .flags.REPO_EV_USABLE then "EV_usable" elif .flags.REPO_EV_INFO then "EV_unusable" elif .model_gap_c == null then "no_model" else "noEV" end; def qak: if .quote_age_min == null then "na" elif 30 >= .quote_age_min then "le30" elif 90 >= .quote_age_min then "30_90" else "gt90" end; def mak: if .model_age_min == null then "na" elif 60 > .model_age_min then "lt60" elif 720 > .model_age_min then "60_720" else "ge720" end; def h: if "2026-12-15" > .ctx.d then "H1" else "H2" end; map(select(.ctx.a != null and .ctx.y != null and .mid != null and .ctx.a >= 0.80 and 0.99 >= .ctx.a)) | map(. + {rc: (([.holds[]|select(startswith("BLOCK") or startswith("EXCLUDE"))]|length) == 0)}) | . as $A | {all_q: ($A|cell), clean_q: ($A|map(select(.rc))|cell), steam_all: ($A|grp(.sport + "|" + .steam)), steam_clean: ($A|map(select(.rc))|grp(.steam)), ev_all: ($A|grp(.sport + "|" + evk)), ev_clean: ($A|map(select(.rc))|grp(evk)), ev_half: ($A|grp(h + "|" + evk)), qage_clean: ($A|map(select(.rc))|grp(qak)), mage_all: ($A|grp(mak)), s660: ($A|map(select(.flags.S660_1_VETO_SHADOW))|cell), nba_down_8090: ($A|map(select(.sport == "nba" and .steam == "DOWN" and .mid >= 0.80 and 0.90 > .mid))|cell)}' S/placed_gate_out.jsonl > S/q2_soft.json
```

### Q3 NBA usable-EV stress (unique legs; walk-forward offset on the ask, first 4 dates burn-in, ridge 0.5)
```
jq -s -c 'def r4: (. * 10000 | round) / 10000; def r5: (. * 100000 | round) / 100000; def clip: if . > 0.99 then 0.99 elif 0.01 > . then 0.01 else . end; def zc(f; k): length as $n | (map(f)|add/$n) as $m | (group_by(k) | map(map(f - $m)|add) | map(. * .)|add|sqrt/$n) as $se | {m: ($m|r5), z: (if $se > 0 then (($m/$se)*100|round)/100 else null end)}; def cell: {n: length, games: (map(.leg|split("-")[1])|unique|length), dates: (map(.ctx.d)|unique|length), hit: (map(.ctx.y)|add/length|r4), ask: (map(.ctx.a)|add/length|r4), mid: (map(.mid)|add/length|r4), r_ask_g: zc(.ctx.y - .ctx.a; .leg|split("-")[1]), r_ask_d: zc(.ctx.y - .ctx.a; .ctx.d), r_mid_d: zc(.ctx.y - .mid; .ctx.d)}; def evk: if .flags.REPO_EV_USABLE then "EVu" elif .flags.REPO_EV_INFO then "EVx" elif .model_gap_c == null then "nm" else "noEV" end; map(select(.ctx.a != null and .ctx.y != null and .mid != null and .ctx.a >= 0.80 and 0.99 >= .ctx.a and .sport == "nba")) | group_by(.leg) | map(.[0]) | . as $U | {uniq_by_ev: ($U|group_by(evk)|map({k: (.[0]|evk)} + cell)), evu_half: ($U|map(select(evk == "EVu"))|group_by(if "2026-12-15" > .ctx.d then "H1" else "H2" end)|map({k: (if "2026-12-15" > .[0].ctx.d then "H1" else "H2" end)} + cell)), evu_cls: ($U|map(select(evk == "EVu"))|group_by(.ctx.cls)|map({k: .[0].ctx.cls} + cell)), evu_by_date: ($U|map(select(evk == "EVu"))|group_by(.ctx.d)|map([.[0].ctx.d, length, (map(.ctx.y - .ctx.a)|add|r4)])), wf: ($U|map(. + {x: (if evk == "EVu" then (.model_gap_c/100) else 0 end)}) | . as $R | ($R|map(.ctx.d)|unique) as $D | [$D[4:][] as $d | ($R|map(select($d > .ctx.d))) as $T | ((($T|map(.x * (.ctx.y - .ctx.a))|add) // 0) / ((($T|map(.x * .x)|add) // 0) + 0.5)) as $b | $R|map(select(.ctx.d == $d))|map(. + {b: $b, db: (pow(((.ctx.a + $b * .x)|clip) - .ctx.y; 2) - pow(.ctx.a - .ctx.y; 2))})[]] as $P | {n: ($P|length), test_dates: ($D[4:]|length), dB: ($P|zc(.db; .ctx.d)), b_first: ($P|first|.b|r5), b_last: ($P|last|.b|r5)})}' S/placed_gate_out.jsonl > S/q3_nba_evu.json
```

### Q4 tickets (only tickets whose every leg is in `placed_asof`, i.e. no NFL or void legs)
```
cat S/placed_gate_out.jsonl S/placed_asof.jsonl | jq -n -c 'reduce inputs as $r ({T:{}}; if ($r|has("schema")) then .T[$r.ctx.c].blk += (if ([$r.holds[]|select(startswith("BLOCK") or startswith("EXCLUDE"))]|length) > 0 then 1 else 0 end) | .T[$r.ctx.c].s660 += (if $r.flags.S660_1_VETO_SHADOW then 1 else 0 end) | .T[$r.ctx.c].steamdn += (if $r.steam == "DOWN" then 1 else 0 end) else .T[$r.c].n += 1 | .T[$r.c].tn = $r.tn | .T[$r.c].tw = $r.tw | .T[$r.c].d = $r.d | .T[$r.c].na += (if $r.a == null then 1 else 0 end) | .T[$r.c].lpa += (if $r.a != null and $r.a > 0 then ($r.a|log) else 0 end) | .T[$r.c].oc += (if ($r.mp_t != null and $r.mp_t > 0 and $r.a != null and $r.a > 0) then (($r.mp_t / $r.a)|log) else 0 end) | .T[$r.c].noc += (if ($r.mp_t != null and $r.mp_t > 0) then 1 else 0 end) end) | [.T | to_entries[] | .value + {c: .key}] | map(select(.n == .tn and .n > 0 and (.na // 0) == 0)) | map(. + {pa: (.lpa|exp), ocx: (.oc|exp)})' > S/tickets715.json
jq -c 'def r4: (. * 10000 | round) / 10000; def cell: {n: length, won: (map(select(.tw))|length), win: (map(if .tw then 1 else 0 end)|add/length|r4), exp_ask: (map(.pa)|add/length|r4), legs: (map(.n)|add/length|r4), ocx: (map(.ocx)|add/length|r4)}; {all: cell, by_blk: (group_by(if .blk == 0 then "0" elif .blk == 1 then "1" else "2+" end)|map({k: (if .[0].blk == 0 then "0" elif .[0].blk == 1 then "1" else "2+" end)} + cell)), by_ocx: (sort_by(.ocx) | [.[0:(length/3|floor)], .[(length/3|floor):(2*length/3|floor)], .[(2*length/3|floor):]] | map(cell + {ocx_lo: (map(.ocx)|min|r4), ocx_hi: (map(.ocx)|max|r4)})), by_half_blk: (group_by((if "2026-12-15" > .d then "H1" else "H2" end) + "|" + (if .blk == 0 then "clean" else "blocked" end))|map({k: ((if "2026-12-15" > .[0].d then "H1" else "H2" end) + "|" + (if .[0].blk == 0 then "clean" else "blocked" end))} + cell))}' S/tickets715.json > S/q4_tickets.json
```

### Q5 calibration bands (unique legs, ask 0.80–0.99)
```
jq -s -c 'def r4: (. * 10000 | round) / 10000; def r5: (. * 100000 | round) / 100000; map(select(.ctx.a != null and .ctx.y != null and .ctx.a >= 0.80 and 0.99 >= .ctx.a)) | map(. + {rc: (([.holds[]|select(startswith("BLOCK") or startswith("EXCLUDE"))]|length) == 0)}) | group_by(.leg) | map(.[0]) | . as $U | def calib: group_by(if .ctx.a >= 0.96 then "e96_99" elif .ctx.a >= 0.90 then "d90_95" elif .ctx.a >= 0.85 then "c85_89" else "b80_84" end) | map({band: (.[0].ctx.a | if . >= 0.96 then "96_99" elif . >= 0.90 then "90_95" elif . >= 0.85 then "85_89" else "80_84" end), n: length, games: (map(.leg|split("-")[1])|unique|length), hit: (map(.ctx.y)|add/length|r4), ask: (map(.ctx.a)|add/length|r4), gap_pp: (((map(.ctx.y)|add/length) - (map(.ctx.a)|add/length))*100|r4), brier_ask: (map(pow(.ctx.a - .ctx.y;2))|add/length|r5), nq: (map(select(.mid != null))|length), hit_q: (map(select(.mid != null)|.ctx.y)|if length > 0 then add/length|r4 else null end), mid_q: (map(select(.mid != null)|.mid)|if length > 0 then add/length|r4 else null end)}); def ece: (map((.ctx.y - .ctx.a))|add/length) as $b | {n: length, brier_ask: (map(pow(.ctx.a - .ctx.y;2))|add/length|r5), bias_pp: ($b*100|r4)}; {unique_legs: ($U|length), clean: ($U|map(select(.rc))|calib), clean_tot: ($U|map(select(.rc))|ece), blocked: ($U|map(select(.rc|not))|calib), blocked_tot: ($U|map(select(.rc|not))|ece)}' S/placed_gate_out.jsonl > S/q5_calibration.json
```

### Q6 excess misses per ticket
```
jq -s -c 'def r4: (. * 10000 | round) / 10000; map(select(.ctx.a != null and .ctx.y != null)) | map(. + {rc: (([.holds[]|select(startswith("BLOCK") or startswith("EXCLUDE"))]|length) == 0)}) | group_by(.ctx.c) | map({c: .[0].ctx.c, n: length, miss: (map(1 - .ctx.y)|add), exp_miss: (map(1 - .ctx.a)|add), miss_blk: (map(select(.rc|not)|1 - .ctx.y)|add // 0), exp_blk: (map(select(.rc|not)|1 - .ctx.a)|add // 0), miss_cln: (map(select(.rc)|1 - .ctx.y)|add // 0), exp_cln: (map(select(.rc)|1 - .ctx.a)|add // 0), nblk: (map(select(.rc|not))|length)}) | {tickets: length, legs: (map(.n)|add), miss: (map(.miss)|add), exp_miss: (map(.exp_miss)|add|r4), blocked_legs: (map(.nblk)|add), miss_blk: (map(.miss_blk)|add), exp_blk: (map(.exp_blk)|add|r4), miss_cln: (map(.miss_cln)|add), exp_cln: (map(.exp_cln)|add|r4), tickets_where_all_misses_blocked: (map(select(.miss > 0 and .miss == .miss_blk))|length), tickets_with_miss: (map(select(.miss > 0))|length), tickets_with_clean_miss: (map(select(.miss_cln > 0))|length)}' S/placed_gate_out.jsonl > S/q6_ticket_misses.json
```

### F1 Dec 28 forward seed (quote fields only)
```
grep -h -F '"tip":"2026-12-28' LOG | jq -c 'select(.sport == "nba" or .sport == "nhl" or .sport == "ncaab" or .sport == "nfl" or .sport == "ncaaf" or .sport == "mlb") | {l: .leg, s: .sport, mk: .market, pl: .player, tip: ((.tip|sub("(?<x>[0-9]{2}:[0-9]{2}:[0-9]{2})-08:00";"\(.x)-0800")|strptime("%Y-%m-%dT%H:%M:%S%z")|mktime) + 28800), t: ((.logged_at|sub("(?<x>[0-9]{2}:[0-9]{2}:[0-9]{2})-08:00";"\(.x)-0800")|strptime("%Y-%m-%dT%H:%M:%S%z")|mktime) + 28800), a: .ask, b: .bid, mp: .model_p, mg: (if .model_generated == null then null else (.model_generated|sub("\\.[0-9]+";"")|sub("\\+00:00";"Z")|fromdateiso8601) end), inj: .injury}' > S/dec28_paths.jsonl
jq -s -c 'group_by(.l) | map(sort_by(.t)) | .[] | last as $q1 | (map(select($q1.t - 3600 >= .t))|last) as $q0 | first as $qf | {leg: $q1.l, sport: $q1.s, market: $q1.mk, side: ($q1.l|split(":")|last), is_prop: ($q1.pl != null), is_prot: ($q1.l|test("PROT")), now: $q1.t, tip: $q1.tip, ask: $q1.a, bid: $q1.b, ask_submit: $q1.a, quote_t: $q1.t, mid_prev: (if ($q0 != null and $q0.b != null and $q0.b > 0 and $q0.a != null) then (($q0.a + $q0.b)/2) else null end), mid_prev_t: ($q0.t // null), model_p: $q1.mp, model_t: $q1.mg, inj_first: $qf.inj, inj_now: $q1.inj, inj_change_t: null, book_t: null, book_move: null, ctx: {slate: "2026-12-28", asof: "last tracker quote", n_quotes: length}}' S/dec28_paths.jsonl | jq -c '<g715_gate.jq body>' > S/shadow_cla715_dec28.jsonl
```
Seed summary: 975 legs (NBA 450, NCAAB 388, NHL 137); verdict BLOCK 564, HOLD_REQUOTE 121, PASS 290; 127 PASS legs in the 85–99c band; steam NOT_EVALUATED on all 975 (the tracker had only about 1.3 quotes per leg by 07:20 PT); REPO_EV_USABLE 447; S660-1 0; rows with an outcome field 0.
