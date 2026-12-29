# CLA-660 scripts: Live and sharp-market integration of "Niche open models / repos"

Claude Architect worker 3, 2026-12-28, from about 06:38 AM PT. Research only.

- Every number in the report comes from the single-line inline `jq` programs below, run exactly as shown. `python3` needed approval in this runner and `jq -f` is refused, so `cla660_niche_live_gate.py` is an **unexecuted** port of the gate logic.
- No SQLite database, `-wal`/`-shm` file, parquet file or protected app was opened. No order or RFQ was created. No production file was edited. No network call.
- Holdout: every graded row is on a start date of 2026-12-26 or earlier. `shadow_cla660_dec27.jsonl` is built from `CLA-645_scripts/e645_raw.jsonl` rows for Dec 27 starts, which carry **no outcome field**. No Dec 27+ result was read.

`R` = `/workspace/master-betting/research/claude_architect/reports`, `S` = `R/CLA-660_scripts`. Type both in full when pasting (the runner refuses shell variables).

## Inputs reused (all written by earlier briefs)

| File | Rows | Used for |
|---|---:|---|
| `R/CLA-645_scripts/e645.jsonl` | 32,356 | First and last pre-tip tracker quote per leg (ask, bid, cal_p, raw `model_p`, model snapshot time) + result `y`, Dec 3–26 |
| `R/CLA-645_scripts/e645_raw.jsonl` | 34,356 | Same without outcomes; Dec 27 rows feed the forward shadow seed |
| `R/CLA-638_scripts/path.jsonl` | 32,773 | First/last ESPN injury label (`injF`, `injL`) and projected minutes (`pmF`, `pmL`) per leg |
| `R/CLA-638_scripts/dk_join.jsonl` | 12,653 | NBA prop and NCAAB total legs joined to DraftKings open→close total move (`dk` = FOR / FLAT / AGAINST the leg) |
| `R/CLA-638_scripts/live_sides.jsonl` | 9,241 | In-game Kalshi NBA spread/total rung sides, ask 80–98c, Dec 9–13, with mid and outcome |
| `R/CLA-644_scripts/j644.jsonl` | 7,272 | Placed legs with class, ask, result, placement minutes to tip (`hz`, negative = in play) |

## Outputs

| File | What |
|---|---|
| `r660.jsonl` | 32,188 prepared legs: `m0`, `m1` first/last mid, `w1` last width (c), `st` = m1 − m0, `dt` minutes between first and last quote, `ld` lead of last quote, `gap0`/`gap1` = raw model − mid at first/last quote, `mage` model age at last quote (min), `cls` |
| `r660i.jsonl` | `r660.jsonl` + injury labels and projected minutes |
| `p1_ev_x_steam.json` | EV (model ≥ mid + 2c) × Kalshi steam cells; "confirmation" cells (EV at first quote × later steam) |
| `p2_wf_offsets.json` | 15 walk-forward offset arms (5 features × NBA/NHL/NCAAB) |
| `p3_news_model_age.json` | NBA EV × injury-label transition, × projected-minutes change, × model age |
| `p4_live_isotonic.json` | Walk-forward isotonic (PAV) on in-game Kalshi mids vs raw mid |
| `p5_block_x_phase.json` | ryanfrigo category auto-block × placement phase on placed legs |
| `p6_top16.json`, `p6b_top16_cap2.json` | Top-16 slate ranking arms (one per game; then two per game, one per player) |
| `p7_dk_x_ev.json`, `p7b_wf_dk.json` | DraftKings move × EV cells and 6 walk-forward arms |
| `p8_class_split.json` | NBA/NHL prop YES vs NO × EV × adverse steam |
| `p9_prot_phase.json` | `*PROT` YES placed legs by ask band × phase |
| `p10_split_half.json`, `p11_nba_down_detail.json`, `p12_date_cluster.json` | Stability checks on the two in-sample leads |
| `shadow_cla660_dec27.jsonl` | 1,583 forward shadow rows, schema `cla660.niche_live.v1`, no outcomes |
| `multiple_testing_ledger.jsonl` | Every tested arm/cell family |
| `cla660_niche_live_gate.py` | Unexecuted Python port of the gate |

## Programs (exactly as run, one line each)

### P0 row prep
```
jq -c 'select(.mp1 != null and .mp0 != null and .a1 != null and .b1 != null and .b1 > 0 and .a0 != null and .b0 != null and .b0 > 0) | ((.a1+.b1)/2) as $m1 | ((.a0+.b0)/2) as $m0 | (.l|split(":")|last) as $sd | {l, s, mk, sd: $sd, g, d, y, m0: $m0, m1: $m1, a1, w1: (((.a1 - .b1)*100)|round), st: ($m1 - $m0), dt: (((.t1 - .t0)/60)|round), ld: (((.tip - .t1)/60)|round), mp0, mp1, c1, gap0: (.mp0 - $m0), gap1: (.mp1 - $m1), mage: (if .mg1 == null then null else (((.t1 - .mg1)/60)|round) end), nmg, cls: ((if (.mk|startswith("player")) then "prop_" else "line_" end) + $sd)}' R/CLA-645_scripts/e645.jsonl > S/r660.jsonl
```
Side check (model_p is side-oriented): mean `mp1` by sport|side tracks the mean side mid (NBA no 0.819 vs 0.828; NBA yes 0.778 vs 0.809; NCAAB no 0.870 vs 0.861).

### P0b injury join
```
cat R/CLA-638_scripts/path.jsonl S/r660.jsonl | jq -n -c 'reduce inputs as $r ({P:{}, R:[]}; if ($r|has("gap1")) then .R += [$r] elif ($r|has("injF")) then .P[$r.l] = [$r.injF, $r.injL, $r.pmF, $r.pmL] else . end) | . as $A | $A.R[] | . + {injF: ($A.P[.l][0]), injL: ($A.P[.l][1]), pmF: ($A.P[.l][2]), pmL: ($A.P[.l][3])}' > S/r660i.jsonl
```

### P1 EV × Kalshi steam
Band: last mid 0.80–0.99, last width ≤ 5c, at least 60 min between first and last quote. `cl(f)` = mean and game-clustered z.
```
jq -s -c 'def r4: (. * 10000 | round) / 10000; def cl(f): length as $n | (map(f)|add/$n) as $m | (group_by(.g) | map(map(f - $m)|add) | map(. * .)|add|sqrt/$n) as $se | {m: ($m|r4), z: (if $se > 0 then (($m/$se)*100|round)/100 else null end)}; def sb: if .st >= 0.02 then "up" elif 0 - 0.02 >= .st then "down" else "flat" end; def cell: {n: length, hit: (map(.y)|add/length|r4), m1: (map(.m1)|add/length|r4), r_mid: cl(.y - .m1), r_ask: cl(.y - .a1), dB_model: cl(pow(.mp1 - .y; 2) - pow(.m1 - .y; 2)), oc: (map((.mp1/.m1)|log)|add/length|r4)}; map(select(.m1 >= 0.80 and 0.99 >= .m1 and 5 >= .w1 and .dt >= 60)) | . as $A | {ev_x_steam: ($A | group_by(.s + "|" + (if .gap1 >= 0.02 then "EV" else "noEV" end) + "|" + sb) | map({k: (.[0].s + "|" + (if .[0].gap1 >= 0.02 then "EV" else "noEV" end) + "|" + (.[0]|sb))} + cell)), confirm: ($A | map(select(.gap0 >= 0.02)) | group_by(.s + "|" + sb) | map({k: (.[0].s + "|gap0EV|" + (.[0]|sb))} + cell))}' S/r660.jsonl > S/p1_ev_x_steam.json
```

### P2 walk-forward offsets (15 arms)
`b = Σx(y − m1) / (Σx² + 0.5)` on strictly earlier dates (first 5 dates burn-in), `p = clip(m1 + b·x, 0.01, 0.99)`, ΔBrier vs `m1`, game-clustered.
```
jq -s -c 'def r5: (. * 100000 | round) / 100000; def clip: if . > 0.99 then 0.99 elif 0.01 > . then 0.01 else . end; def xv($a): if $a == "A1_gap1" then .gap1 elif $a == "A2_steam" then .st elif $a == "A3_gap1_down" then (if 0 - 0.02 >= .st then .gap1 else 0 end) elif $a == "A4_gap1_up" then (if .st >= 0.02 then .gap1 else 0 end) else (if .st >= 0.02 then .gap0 else 0 end) end; map(select(.m1 >= 0.80 and 0.99 >= .m1 and 5 >= .w1 and .dt >= 60)) | . as $A | ($A|map(.d)|unique) as $D | [["nba","nhl","ncaab"][] as $s | ["A1_gap1","A2_steam","A3_gap1_down","A4_gap1_up","A5_gap0_up"][] as $a | ($A|map(select(.s == $s))|map(. + {x: xv($a)})) as $R | [$D[5:][] as $d | ($R|map(select($d > .d))) as $T | ((($T|map(.x * (.y - .m1))|add) // 0) / ((($T|map(.x * .x)|add) // 0) + 0.5)) as $b | $R|map(select(.d == $d))|map(. + {b: $b, db: (pow(((.m1 + $b * .x)|clip) - .y; 2) - pow(.m1 - .y; 2))})[]] as $P | ($P|length) as $n | (if $n > 0 then ($P|map(.db)|add/$n) else 0 end) as $m | (if $n > 0 then ($P|group_by(.g)|map(map(.db - $m)|add)|map(. * .)|add|sqrt/$n) else 0 end) as $se | {s: $s, arm: $a, n: $n, dB: ($m|r5), z: (if $se > 0 then (($m/$se)*100|round)/100 else null end), b_last: ($P|last|.b|r5), b_first: ($P|first|.b|r5)}]' S/r660.jsonl > S/p2_wf_offsets.json
```

### P3 injury news, minutes change, model age (NBA)
```
jq -s -c 'def r4: (. * 10000 | round) / 10000; def cl(f): length as $n | (map(f)|add/$n) as $m | (group_by(.g) | map(map(f - $m)|add) | map(. * .)|add|sqrt/$n) as $se | {m: ($m|r4), z: (if $se > 0 then (($m/$se)*100|round)/100 else null end)}; def cell: {n: length, hit: (map(.y)|add/length|r4), m1: (map(.m1)|add/length|r4), gap1: (map(.gap1)|add/length|r4), r_mid: cl(.y - .m1), dB_model: cl(pow(.mp1 - .y; 2) - pow(.m1 - .y; 2))}; def ev: if .gap1 >= 0.02 then "EV" else "noEV" end; def news: if .injF == .injL then (if .injL == "Not listed" then "clean" else "listed_same" end) else "news" end; def pmc: if (.pmF == null or .pmL == null) then "na" elif ((.pmL - .pmF)|fabs) >= 2 then "min_moved" else "min_same" end; def ag: if .mage == null then "na" elif 60 > .mage then "lt60" elif 180 > .mage then "60_180" elif 720 > .mage then "180_720" else "ge720" end; map(select(.s == "nba" and .m1 >= 0.80 and 0.99 >= .m1 and 5 >= .w1)) | . as $A | {news: ($A|group_by(news + "|" + ev)|map({k: ((.[0]|news) + "|" + (.[0]|ev))} + cell)), mins: ($A|group_by(pmc + "|" + ev)|map({k: ((.[0]|pmc) + "|" + (.[0]|ev))} + cell)), mage: ($A|group_by(ag + "|" + ev)|map({k: ((.[0]|ag) + "|" + (.[0]|ev))} + cell))}' S/r660i.jsonl > S/p3_news_model_age.json
```

### P4 walk-forward isotonic on in-game mids
PAV on 1c mid bins of strictly earlier dates; test dates Dec 11, 12, 13; step lookup (block with the largest `lo` at or below the bin, else the first block).
```
jq -s -c 'def r5: (. * 100000 | round) / 100000; def fix: if length > 1 and ((.[length-2].s/.[length-2].n) > (.[length-1].s/.[length-1].n)) then (.[0:length-2] + [{lo: .[length-2].lo, hi: .[length-1].hi, s: (.[length-2].s + .[length-1].s), n: (.[length-2].n + .[length-1].n)}]) | fix else . end; def pav: reduce .[] as $b ([]; (. + [$b]) | fix); def fitiso: group_by(.k) | map({lo: .[0].k, hi: .[0].k, s: (map(.y)|add), n: length}) | pav; def look($B): .k as $k | (($B|map(select($k >= .lo))|last) // ($B|first)) | (.s/.n); map(. + {d: ((.t - 28800)|todate|.[0:10]), k: ((.mid * 100)|round)}) | . as $A | [["2026-12-11","2026-12-12","2026-12-13"][] as $d | ($A|map(select($d > .d))|fitiso) as $B | $A|map(select(.d == $d))|map(. + {pi: look($B), nblk: ($B|length)})[]] as $P | ($P|length) as $n | ($P|map(pow(.pi - .y; 2) - pow(.mid - .y; 2))) as $db | ($db|add/$n) as $m | ($P|map(. + {db: (pow(.pi - .y; 2) - pow(.mid - .y; 2))})|group_by(.g)|map(map(.db - $m)|add)|map(. * .)|add|sqrt/$n) as $se | {n: $n, games: ($P|map(.g)|unique|length), brier_mid: ($P|map(pow(.mid - .y; 2))|add/$n|r5), brier_iso: ($P|map(pow(.pi - .y; 2))|add/$n|r5), dB: ($m|r5), z: (($m/$se)*100|round/100), by_band: ($P|group_by(if .mid >= 0.95 then "95+" elif .mid >= 0.90 then "90_95" elif .mid >= 0.85 then "85_90" else "80_85" end)|map({band: (if .[0].mid >= 0.95 then "95+" elif .[0].mid >= 0.90 then "90_95" elif .[0].mid >= 0.85 then "85_90" else "80_85" end), n: length, hit: (map(.y)|add/length|r5), mid: (map(.mid)|add/length|r5), iso: (map(.pi)|add/length|r5), dB: (map(pow(.pi - .y; 2) - pow(.mid - .y; 2))|add/length|r5)})), by_mkt: ($P|group_by(.m)|map({m: .[0].m, n: length, dB: (map(pow(.pi - .y; 2) - pow(.mid - .y; 2))|add/length|r5)}))}' R/CLA-638_scripts/live_sides.jsonl > S/p4_live_isotonic.json
```

### P5 category auto-block × phase (placed legs, NCAAB excluded, ask 0.80–0.99)
Cell = sport|class; record from strictly earlier dates; blocked if ≥ 30 earlier legs and mean (y − ask) < −2 pp.
```
jq -s -c 'def r4: (. * 10000 | round) / 10000; def cl(f): length as $n | (map(f)|add/$n) as $m | (group_by(.gk) | map(map(f - $m)|add) | map(. * .)|add|sqrt/$n) as $se | {m: ($m|r4), z: (if $se > 0 then (($m/$se)*100|round)/100 else null end)}; map(select(.sp != "ncaab" and .a != null and .y != null and .a >= 0.80 and 0.99 >= .a)) | [group_by(.sp + "|" + .cls)[] | . as $C | ($C|map(.d)|unique)[] as $d | ($C|map(select($d > .d))) as $T | ($T|length) as $np | (if $np > 0 then ($T|map(.y - .a)|add/$np) else 0 end) as $rec | $C | map(select(.d == $d)) | map(. + {np: $np, blk: ($np >= 30 and (0 - 0.02) > $rec), ph: (if .hz == null then "nostamp" elif 0 > .hz then "inplay" else "pre" end)})[]] | group_by((.blk|tostring) + "|" + .ph) | map({k: ((.[0].blk|tostring) + "|" + .[0].ph), n: length, games: (map(.gk)|unique|length), hit: (map(.y)|add/length|r4), a: (map(.a)|add/length|r4), r_ask: cl(.y - .a)})' R/CLA-644_scripts/j644.jsonl > S/p5_block_x_phase.json
```

### P6b top-16 slates (NBA + NHL, band 0.80–0.99, width ≤ 5c; at most 2 legs per game and 1 per player-entity)
(`p6_top16.json` is the same program with one leg per game and no entity key; only 5 slates qualified.)
```
jq -s -c 'def r4: (. * 10000 | round) / 10000; def sc($k): if $k == "mid_last" then .m1 elif $k == "mid_first" then .m0 elif $k == "model" then .mp1 elif $k == "ev_blend" then (.m1 + 0.5 * .gap1) elif $k == "mid_no_down" then (if 0 - 0.02 >= .st then 0 else .m1 end) else (.m1 - (if .gap1 >= 0.02 then 0.02 else 0 end)) end; map(select(.s != "ncaab" and .m1 >= 0.80 and 0.99 >= .m1 and 5 >= .w1)) | group_by(.d) | map(select(length >= 40)) as $G | [["mid_last","mid_first","model","ev_blend","mid_no_down","ev_penalty"][] as $k | ($G | map(map(. + {sc: sc($k), ent: (.l|split("-")|.[0:3]|join("-"))}) | sort_by(0 - .sc) | reduce .[] as $r ({g: {}, e: {}, out: []}; if (.out|length) >= 16 or (.g[$r.g] // 0) >= 2 or .e[$r.ent] then . else .g[$r.g] = ((.g[$r.g] // 0) + 1) | .e[$r.ent] = true | .out += [$r] end) | .out | select(length == 16) | {h: (map(.y)|add), p: (map(.m1)|add/16), pr: (map(.m1)|reduce .[] as $x (1; . * $x))})) as $S | {score: $k, slates: ($S|length), leg_hit: ($S|map(.h)|add/(16 * ($S|length))|r4), mean_mid: ($S|map(.p)|add/($S|length)|r4), perfect: ($S|map(select(.h == 16))|length), exp_perfect: ($S|map(.pr)|add|r4), le1miss: ($S|map(select(.h >= 15))|length)}]' S/r660.jsonl > S/p6b_top16_cap2.json
```

### P7 DraftKings move × EV (cells) and P7b walk-forward
```
cat R/CLA-638_scripts/dk_join.jsonl S/r660.jsonl | jq -n -c 'def r4: (. * 10000 | round) / 10000; def cl(f): length as $n | (map(f)|add/$n) as $m | (group_by(.g) | map(map(f - $m)|add) | map(. * .)|add|sqrt/$n) as $se | {m: ($m|r4), z: (if $se > 0 then (($m/$se)*100|round)/100 else null end)}; reduce inputs as $r ({K:{}, R:[]}; if ($r|has("dk")) then .K[$r.l] = $r.dk elif ($r|has("gap1")) then .R += [$r] else . end) | . as $A | [$A.R[] | select($A.K[.l] != null) | . + {dk: $A.K[.l]}] | map(select(.m1 >= 0.80 and 0.99 >= .m1 and 5 >= .w1)) | group_by(.s + "|" + .dk + "|" + (if .gap1 >= 0.02 then "EV" else "noEV" end)) | map({k: (.[0].s + "|" + .[0].dk + "|" + (if .[0].gap1 >= 0.02 then "EV" else "noEV" end)), n: length, hit: (map(.y)|add/length|r4), m1: (map(.m1)|add/length|r4), r_mid: cl(.y - .m1), dB_model: cl(pow(.mp1 - .y; 2) - pow(.m1 - .y; 2))})' > S/p7_dk_x_ev.json
```
```
cat R/CLA-638_scripts/dk_join.jsonl S/r660.jsonl | jq -n -c 'def r5: (. * 100000 | round) / 100000; def clip: if . > 0.99 then 0.99 elif 0.01 > . then 0.01 else . end; reduce inputs as $r ({K:{}, R:[]}; if ($r|has("dk")) then .K[$r.l] = $r.dk elif ($r|has("gap1")) then .R += [$r] else . end) | . as $A | [$A.R[] | select($A.K[.l] != null) | . + {dk: $A.K[.l]}] | map(select(.m1 >= 0.80 and 0.99 >= .m1 and 5 >= .w1)) | . as $All | [["nba","ncaab"][] as $s | ["B1_gap1_dkFOR","B2_gap1_dkAGAINST","B3_dk_sign"][] as $a | ($All|map(select(.s == $s))|map(. + {x: (if $a == "B1_gap1_dkFOR" then (if .dk == "FOR" then .gap1 else 0 end) elif $a == "B2_gap1_dkAGAINST" then (if .dk == "AGAINST" then .gap1 else 0 end) else (if .dk == "FOR" then 1 elif .dk == "AGAINST" then -1 else 0 end) end)})) as $R | ($R|map(.d)|unique) as $D | [$D[5:][] as $d | ($R|map(select($d > .d))) as $T | ((($T|map(.x * (.y - .m1))|add) // 0) / ((($T|map(.x * .x)|add) // 0) + 0.5)) as $b | $R|map(select(.d == $d))|map(. + {b: $b, db: (pow(((.m1 + $b * .x)|clip) - .y; 2) - pow(.m1 - .y; 2))})[]] as $P | ($P|length) as $n | ($P|map(.db)|add/$n) as $m | ($P|group_by(.g)|map(map(.db - $m)|add)|map(. * .)|add|sqrt/$n) as $se | {s: $s, arm: $a, n: $n, dB: ($m|r5), z: (if $se > 0 then (($m/$se)*100|round)/100 else null end), b_first: ($P|first|.b|r5), b_last: ($P|last|.b|r5)}]' > S/p7b_wf_dk.json
```

### P8 class split, P9 `*PROT` by phase
```
jq -s -c 'def r4: (. * 10000 | round) / 10000; def cl(f): length as $n | (map(f)|add/$n) as $m | (group_by(.g) | map(map(f - $m)|add) | map(. * .)|add|sqrt/$n) as $se | {m: ($m|r4), z: (if $se > 0 then (($m/$se)*100|round)/100 else null end)}; def k: .s + "|" + .cls + "|" + (if .gap1 >= 0.02 then "EV" else "noEV" end) + "|" + (if 0 - 0.02 >= .st then "down" else "notdown" end); map(select(.s != "ncaab" and .m1 >= 0.80 and 0.99 >= .m1 and 5 >= .w1 and .dt >= 60)) | group_by(k) | map({k: (.[0]|k), n: length, hit: (map(.y)|add/length|r4), m1: (map(.m1)|add/length|r4), r_mid: cl(.y - .m1), oc: (map((.mp1/.m1)|log)|add/length|r4)})' S/r660.jsonl > S/p8_class_split.json
```
```
jq -s -c 'def r4: (. * 10000 | round) / 10000; map(select(.cls == "prot_floor_yes" and .a != null and .y != null)) | group_by((if .a >= 0.96 then "96+" elif .a >= 0.90 then "90_95" else "lt90" end) + "|" + (if .hz == null then "nostamp" elif 0 > .hz then "inplay" else "pre" end)) | map({k: ((if .[0].a >= 0.96 then "96+" elif .[0].a >= 0.90 then "90_95" else "lt90" end) + "|" + (if .[0].hz == null then "nostamp" elif 0 > .[0].hz then "inplay" else "pre" end)), n: length, games: (map(.gk)|unique|length), hit: (map(.y)|add/length|r4), a: (map(.a)|add/length|r4), steamFH_down: (map(select(.fm != null and .hm != null and (0 - 0.02) >= (.hm - .fm)))|length)})' R/CLA-644_scripts/j644.jsonl > S/p9_prot_phase.json
```

### P10–P12 stability checks
```
jq -s -c 'def r4: (. * 10000 | round) / 10000; def cl(f): length as $n | (map(f)|add/$n) as $m | (group_by(.g) | map(map(f - $m)|add) | map(. * .)|add|sqrt/$n) as $se | {n: $n, m: ($m|r4), z: (if $se > 0 then (($m/$se)*100|round)/100 else null end)}; map(select(.s != "ncaab" and .m1 >= 0.80 and 0.99 >= .m1 and 5 >= .w1 and .dt >= 60)) | map(. + {h: (if "2026-12-15" > .d then "H1" else "H2" end)}) | {nba_down: (map(select(.s == "nba" and (0 - 0.02) >= .st)) | group_by(.h + "|" + (if .gap1 >= 0.02 then "EV" else "noEV" end)) | map({k: (.[0].h + "|" + (if .[0].gap1 >= 0.02 then "EV" else "noEV" end))} + cl(.y - .m1))), nhl: (map(select(.s == "nhl")) | group_by(.h + "|" + (if .gap1 >= 0.02 then "EV" else "noEV" end)) | map({k: (.[0].h + "|" + (if .[0].gap1 >= 0.02 then "EV" else "noEV" end)), dates: (map(.d)|unique|length)} + cl(.y - .m1))), nhl_dates: (map(select(.s == "nhl"))|map(.d)|unique)}' S/r660.jsonl > S/p10_split_half.json
```
```
jq -s -c 'def r4: (. * 10000 | round) / 10000; def cl(f): length as $n | (map(f)|add/$n) as $m | (group_by(.g) | map(map(f - $m)|add) | map(. * .)|add|sqrt/$n) as $se | {n: $n, hit: (map(.y)|add/$n|r4), m1: (map(.m1)|add/$n|r4), m: ($m|r4), z: (if $se > 0 then (($m/$se)*100|round)/100 else null end)}; map(select(.s == "nba" and .m1 >= 0.80 and 0.99 >= .m1 and 5 >= .w1 and .dt >= 60 and (0 - 0.02) >= .st)) | {by_band: (group_by((if .m1 >= 0.90 then "90+" else "80_90" end) + "|" + (if .gap1 >= 0.02 then "EV" else "noEV" end)) | map({k: ((if .[0].m1 >= 0.90 then "90+" else "80_90" end) + "|" + (if .[0].gap1 >= 0.02 then "EV" else "noEV" end))} + cl(.y - .m1))), by_size: (group_by((if (0 - 0.04) >= .st then "ge4c" else "2_4c" end) + "|" + (if .gap1 >= 0.02 then "EV" else "noEV" end)) | map({k: ((if (0 - 0.04) >= .[0].st then "ge4c" else "2_4c" end) + "|" + (if .[0].gap1 >= 0.02 then "EV" else "noEV" end))} + cl(.y - .m1))), by_gap_sign: (group_by(if .gap1 >= 0.02 then "EV" elif .gap1 >= 0 then "g0_2" else "neg" end) | map({k: (.[0] | if .gap1 >= 0.02 then "EV" elif .gap1 >= 0 then "g0_2" else "neg" end)} + cl(.y - .m1))), by_date_veto: (map(select(0.02 > .gap1)) | group_by(.d) | map([.[0].d, length, (map(.y - .m1)|add|r4)]))}' S/r660.jsonl > S/p11_nba_down_detail.json
```
```
jq -s -c 'def r4: (. * 10000 | round) / 10000; def dcl(f): length as $n | (map(f)|add/$n) as $m | (group_by(.d) | map(map(f - $m)|add) | map(. * .)|add|sqrt/$n) as $se | {n: $n, dates: (map(.d)|unique|length), m: ($m|r4), z_date: (if $se > 0 then (($m/$se)*100|round)/100 else null end)}; map(select(.s == "nba" and .m1 >= 0.80 and 0.99 >= .m1 and 5 >= .w1 and .dt >= 60 and (0 - 0.02) >= .st)) | {veto_all: (map(select(0.02 > .gap1)) | dcl(.y - .m1)), veto_80_90: (map(select(0.02 > .gap1 and 0.90 > .m1)) | dcl(.y - .m1)), ev_down: (map(select(.gap1 >= 0.02)) | dcl(.y - .m1)), veto_ex_dec10_12: (map(select(0.02 > .gap1 and .d != "2026-12-10" and .d != "2026-12-12")) | dcl(.y - .m1))}' S/r660.jsonl > S/p12_date_cluster.json
```

### P13 forward shadow seed (Dec 27 starts, no outcomes)
```
jq -c 'select(.tip != null and ((.tip - 28800)|todate|.[0:10]) >= "2026-12-27" and .a1 != null and .b1 != null and .b1 > 0 and .a0 != null and .b0 != null and .b0 > 0) | ((.a1+.b1)/2) as $m1 | ((.a0+.b0)/2) as $m0 | (.l|split(":")|last) as $sd | (((.a1 - .b1)*100)|round) as $w | ($m1 - $m0) as $st | (((.t1 - .t0)/60)|round) as $dt | (((.tip - .t1)/60)|round) as $ld | (if .mp1 == null then null else (.mp1 - $m1) end) as $gap | (if .mg1 == null then null else (((.t1 - .mg1)/60)|round) end) as $mage | {schema: "cla660.niche_live.v1", leg: .l, sport: .s, market: .mk, side: $sd, slate: ((.tip - 28800)|todate|.[0:10]), lead_min_last_quote: $ld, ask: .a1, bid: .b1, width_c: $w, mid_first: $m0, mid_last: $m1, steam_c: (($st*100)|round), steam_window_min: $dt, model_p: .mp1, model_gap_c: (if $gap == null then null else (($gap*100*10)|round/10) end), model_age_min: $mage, overclaim_log: (if .mp1 == null or .mp1 <= 0 then null else ((.mp1/$m1)|log * 10000 | round / 10000) end), p_leg: $m1, flags: {WIDE_QUOTE: ($w > 5), STEAM_NOT_EVALUATED: (60 > $dt), ADVERSE_STEAM: ($dt >= 60 and (0 - 0.02) >= $st), REPO_EV_INFO: ($gap != null and $gap >= 0.02), S660_1_VETO_SHADOW: (.s == "nba" and $dt >= 60 and (0 - 0.02) >= $st and $m1 >= 0.80 and 0.90 > $m1 and $gap != null and 0.02 > $gap and 5 >= $w), MODEL_STALE: ($mage != null and $mage >= 720), REQUOTE_STALE_LAST_QUOTE: ($ld > 90)}, selection_effect: "none_shadow_only"}' R/CLA-645_scripts/e645_raw.jsonl > S/shadow_cla660_dec27.jsonl
```
Summary: 1,583 rows (NBA 1,420, NHL 163); 661 in the 0.85–0.99 band with width ≤ 5c; flags ADVERSE_STEAM 182, MODEL_STALE 104, REPO_EV_INFO 467, REQUOTE_STALE_LAST_QUOTE 666, S660_1_VETO_SHADOW 22, STEAM_NOT_EVALUATED 162, WIDE_QUOTE 72; mean overclaim in band −0.028.
