# CLA-937 scripts and reproduction

Worker 4, Dec 30 2026, from 6:04 AM PT. Research only: no bets, no RFQs, no SQLite, no parquet, no production edits, no git.

- Every number in the report came from the inline single-line `jq` programs below. `python3 -c` needs approval in this runner, so `cla937_combo_lint.py` is **unexecuted**.
- **Holdout.** No result for a game dated Dec 27 or later was read. `placed_fwd*.jsonl` keep only slate, tag, timestamp, live flag, stake, placer, the `protected_picks` receipt field, and per leg the ticker, side and ask. Grade rows are never selected. The pool `watch_items` field is never read.
- Paths: `R/` = `/workspace/master-betting/research/claude_architect/reports/`, `S/` = `R/CLA-937_scripts/`, `G` = `R/CLA-781_scripts/g781.jsonl`, `POOL` = `R/CLA-883_scripts/s1_pool_legs215.jsonl`, `COMBOS` = `/workspace/master-betting/data/real_kalshi_combos.jsonl`, `LOG` = `/workspace/master-betting/research/forward_tracker/log.jsonl`. Type paths in full; shell variables are refused.

## Files

| File | Rows | What |
|---|---:|---|
| `wf937.jsonl` | 12,795 | Walk-forward test legs (dates 6 to 22 of the panel): `d,g,y,m,a,w,cls,ser,bd` plus `pg,pc,ps,pb` (global, class, series, series-band priors), `ns` training legs in the series cell, `os` series offset |
| `placed_fwd.jsonl` | 114 | Placement rows with any leg dated Dec 27+: `sd,tag,ts,L[{t,s,a}]` |
| `placed_fwd_meta.jsonl` | 114 | `sd,tag,ts,live,placed,pp,placer,stake,nl,ncaab,protno` |
| `twin_no_tickers.txt` | 160 | Standard twins of the protected NO contracts |
| `twin_no_quotes.jsonl` | 297 | `[ticker, logged_at, ask, bid, tip]` NO-side tracker quotes for those twins |
| `fwd_prot_anchor_registered.jsonl` | 2,103 | Registered sealed test rows, schema `cla937.fwd_prot_anchor.v1`, `y: null` |
| `multiple_testing_ledger.jsonl` | 8 | Families and cell counts |
| `cla937_combo_lint.py` | | Prototype of report section 11 (unexecuted) |

## Golden values

| Check | Value |
|---|---|
| A1 mid 90c+ | n 7,449; D 17; hit 0.9423; mid 0.9382; Brier mid 0.05385, glob 0.05384, cls 0.05394, ser 0.05393, serband 0.05391 |
| A1 date-paired t (mid 90c+) | glob −2.08; cls +0.96; ser +0.70; serband +0.25 |
| A2 persistence slope | mid 90c+ −0.10 (SE 0.42); all −0.25 (SE 0.33) |
| B1 all tight mid 90c+ | n 9,683; 929 games; hit 0.941; mid 0.938; gap +0.3 pp; z 0.97 |
| B3 ask 99c | n 1,049; 21 misses; gap to ask −1.0 pp; z −1.63 |
| C lint | 114 rows; 6,433 ticket-legs; L5 436 (160 contracts, 23 tickets); NCAAB 1,276; first NCAAB ticket 2026-12-29T09:13:04 PT |
| D price | 51 contracts, 19 games: +0.9c, SE 0.1c, t 9.42 vs twin ask; +1.6c, t 20.01 vs twin mid |
| E placed | PASS 1,340; FAIL_MID 561; FAIL_WIDTH 202 |
| E pool | protected rows at ask 90c+ 15,821; tight 14,268; pass 9,936. Lines 12,497; pass 10,470 |

## Programs as run

### A1 walk-forward rows (writes `wf937.jsonl`)
```
jq -s -c 'def cl: if . > 0.995 then 0.995 elif 0.5 > . then 0.5 else . end; def upd($k; $e): .[$k] = [((.[$k] // [0,0])[0] + $e), ((.[$k] // [0,0])[1] + 1)]; map(select(.m != null and .w != null and 5.5 > .w and .a1 > 0.8499 and 0.9951 > .a1) | {d, g, y, m, a: .a1, w, cls: (.s + "_" + .cls), ser: ((.l|split("-")[0]) + "_" + .side), bd: (if 0.9 > .m then "a" elif 0.95 > .m then "b" else "c" end)}) | group_by(.d) as $D | (reduce range(0; $D|length) as $i ({S: {}, out: []}; . as $st | (if $i > 4 then ($D[$i] | map(. as $r | ($st.S["G"] // [0,0]) as $g | ($st.S["C_" + $r.cls] // [0,0]) as $c | ($st.S["S_" + $r.ser] // [0,0]) as $s | ($st.S["B_" + $r.ser + $r.bd] // [0,0]) as $b | $r + {pg: (($r.m + $g[0]/($g[1] + 200))|cl), pc: (($r.m + $c[0]/($c[1] + 200))|cl), ps: (($r.m + $s[0]/($s[1] + 200))|cl), pb: (($r.m + $b[0]/($b[1] + 200))|cl), ns: $s[1], os: ($s[0]/($s[1] + 200))})) else [] end) as $rows | .out += $rows | .S |= (reduce $D[$i][] as $r (.; ($r.y - $r.m) as $e | upd("G"; $e) | upd("C_" + $r.cls; $e) | upd("S_" + $r.ser; $e) | upd("B_" + $r.ser + $r.bd; $e)))) | .out[])' G > S/wf937.jsonl
```

### A1 summary (date-paired Brier against the mid)
Over `wf937.jsonl` (the first run computed the same rows in memory). `summ` groups by date, sums squared errors for `m, pg, pc, ps, pb`; `pd(f)` = per-date `(f − m)/n`, mean over dates, t = mean / sqrt(var/D), count of dates with a negative difference. Scopes: all; `.m > 0.8999`; and that with `cls` equal to `nba_no_ceiling`, `nba_yes_floor`, `nhl_no_ceiling`, or starting with `ncaab`.

### A2 folds and persistence
```
jq -s -c 'def sq: . * .; def r5: . * 100000 | round / 100000; def fold: if "2026-12-15" > . then "F1_Dec08_14" elif "2026-12-20" > . then "F2_Dec15_19" elif "2026-12-24" > . then "F3_Dec20_23" else "F4_Dec24_26" end; def slope(f): (map(f * (.y - .m))|add) as $sxy | (map(f|sq)|add) as $sxx | ($sxy/$sxx) as $b | (group_by(.d) | map((map(f * ((.y - .m) - $b * f))|add)|sq) | add | sqrt / $sxx) as $se | {b: ($b*100|round/100), se: ($se*100|round/100), t_vs0: ($b/$se*100|round/100), t_vs1: (($b - 1)/$se*100|round/100)}; map(select(.m > 0.8999)) as $H | {folds: ($H | group_by(.d|fold) | map({fold: (.[0].d|fold), n: length, dates: (map(.d)|unique|length), hit: ((map(.y)|add)/length*10000|round/10000), mid: ((map(.m)|add)/length*10000|round/10000), b_mid: ((map((.y - .m)|sq)|add)/length|r5), b_ser: ((map((.y - .ps)|sq)|add)/length|r5), b_serband: ((map((.y - .pb)|sq)|add)/length|r5)})), persistence_mid90: ($H | slope(.os)), persistence_all: slope(.os)}' S/wf937.jsonl
```

### B1 class, band and class-band cells
```
jq -s -c 'def sq: . * .; def cell(f): length as $n | ((map(.y - f)|add)/$n) as $r | (group_by(.g) | map((map(.y - f - $r)|add)|sq) | add | sqrt / $n) as $se | {n: $n, games: (map(.g)|unique|length), hit: ((map(.y)|add)/$n*1000|round/1000), mid: ((map(.m)|add)/$n*1000|round/1000), ask: ((map(.a1)|add)/$n*1000|round/1000), gap_mid_pp: ($r*1000|round/10), z: (if $se > 0 then ($r/$se*100|round/100) else null end), brier_mid: ((map((.y - .m)|sq)|add)/$n*10000|round/10000)}; map(select(.m != null and .w != null and 5.5 > .w and .m > 0.8999 and 0.9951 > .a1) | . + {bd: (if 0.92 > .m then "a_90_92" elif 0.94 > .m then "b_92_94" elif 0.96 > .m then "c_94_96" elif 0.98 > .m then "d_96_98" else "e_98_99" end), k: (.s + "_" + .cls)}) | {by_class: (group_by(.k) | map({k: .[0].k} + cell(.m))), by_class_band: (group_by([.k, .bd]) | map({k: .[0].k, bd: .[0].bd} + cell(.m))), by_band: (group_by(.bd) | map({bd: .[0].bd} + cell(.m)))}' G
```
A cell in which every leg hit has a degenerate clustered SE; its z is not reported.

### B2 series by side and B3 ask cap
Same `cell`, key `(.l|split("-")[0]) + "_" + .side`. Ask cap: `select(.a1 > 0.9849)` with `cell(.a1)` and `cell(.m)`; complement `select(0.9851 > .a1)` with `cell(.a1)`; core = `.s != "ncaab"`.

### C1 placement extract
```
grep -h "combo_fill" COMBOS | jq -c 'select(.event == "combo_fill" and (.legs|type) == "array") | {sd: .slate_date, tag: (.tag // .label // "na"), ts: (.ts_pt // .logged_at_pt // .created_time // "na"), L: [.legs[] | select(type == "object") | {t: (.ticker // .market_ticker // "na"), s: (.side // "na"), a: (.side_ask // .ask // null)}]} | select(.L|any(.t|test("-26DEC(27|28|29|30|31)")))' > S/placed_fwd.jsonl
```
`placed_fwd_meta.jsonl` uses the same row filter and keeps `live, placed, protected_picks, placer[0:60], stake // requested_stake, legs|length`, a count of legs whose ticker starts `KXNCAAMB` or `KXNCAAWB`, and a count of legs matching `^KX[A-Z0-9]*PROT-` with side `no`.

### C2 lint
```
jq -s -c 'def fam: sub("^KX";"") | sub("PROT";"") | sub("^NCAAMB";"") | sub("^NCAAWB";"") | sub("^NCAAF";"") | sub("^NBA";"") | sub("^NFL";"") | sub("^NHL";"") | sub("^MLB";""); def kind: fam as $f | if ($f|test("TOTAL|SPREAD|WINMARGIN")) then "line" elif ($f == "GAME" or $f == "1H" or $f == "1Q" or $f == "1P") then "ml" else "prop" end; def sport: if test("^KXNBA") then "NBA" elif test("^KXNFL") then "NFL" elif test("^KXNHL") then "NHL" elif test("^KXNCAAF") then "NCAAF" elif test("^KXNCAAMB|^KXNCAAWB") then "NCAAB" elif test("^KXMLB") then "MLB" else "OTHER" end; [.[] | .sd as $sd | .L[] | (.t|split("-")[0]) as $ser | {sd: $sd, ser: $ser, sp: ($ser|sport), kd: ($ser|kind), prot: ($ser|test("PROT")), s: .s, a: .a}] | {legs: length, L2: (map(select(.sp == "OTHER"))|length), L3: (map(select((.ser == "KXNBAGAME" or .ser == "KXNBA1H" or .ser == "KXNBA1Q" or .ser == "KXNBARACE" or .ser == "KXNCAAWBGAME" or .ser == "KXNCAAMB1H" or .ser == "KXNCAAF" or .ser == "KXNCAAFFINALIST" or .ser == "KXNCAAFSF") and .s == "no"))|length), L4: (map(select(.kd == "prop" and (.prot|not) and .s == "yes"))|length), L5: (map(select(.prot and .s == "no"))|length), L6: (map(select(.sp == "NHL" and .kd == "prop" and .s == "yes"))|length), L7: (map(select(.sp == "NCAAB"))|length), series: (group_by(.ser + "|" + .s)|map([(.[0].ser + "|" + .[0].s), length]))}' S/placed_fwd.jsonl
```
L1 was read off the `series` list against `research/discovery/gb145_rfq_experiments/series_table.json`.

### C3 / E2 join of placed legs to the last pool quote (L8, L9, anchor arms; writes the registered file)
Pool `T` is true epoch; placement stamps are Pacific wall clock, so `tt` adds 28,800 s.
```
cat POOL S/placed_fwd.jsonl | jq -n -c 'def tt: ((.[0:19] + "Z") | fromdateiso8601) + 28800; (reduce inputs as $r ({Q: {}, P: []}; if ($r|has("gen")) then (reduce $r.L[] as $l (.; if ($l.k == "prot_prop") then .Q[$l.t] += [[$r.T, $l.a, $l.b, $l.w, $l.st, $l.ph]] else . end)) else .P += [$r.ts as $ts | $r.tag as $tag | $r.L[] | select(.a != null and (.t|test("^KX[A-Z0-9]*PROT-")) and .s == "yes") | {tag: $tag, ts: ($ts|tt), k: (.t + ":" + .s), a}] end)) as $A | $A.P[] | . as $p | ($A.Q[$p.k] // []) as $q | ($q|map(select($p.ts + 1 > .[0]))|last) as $b | select($b != null and 3601 > ($p.ts - $b[0]) and $p.a > 0.8999) | {schema: "cla937.fwd_prot_anchor.v1", tag: $p.tag, leg: $p.k, placed_epoch: $p.ts, ask_placed: $p.a, pool_age_min: ((($p.ts - $b[0])/60)|round), pool_ask: $b[1], pool_bid: $b[2], pool_w_c: (($b[3]*100)|round), own_mid: (if $b[2] != null then ((($b[1] + $b[2])/2*1000|round)/1000) else null end), started_at_placement: (if $b[4] != null then ($p.ts > $b[4]) else null end), arm: (if (($b[3]*100)|round) > 5 then "FAIL_WIDTH" elif ($b[2] == null or 0.8999 > (($b[1] + $b[2])/2)) then "FAIL_MID" else "PASS" end), y: null}' > S/fwd_prot_anchor_registered.jsonl
```
The count table in report 6.2 and 8.2 used the same join over all pool kinds with groups `prot_yes`, `prot_no`, `ncaab`, `line`, a 60-minute age cap, and no ask filter for L8 and L9.

### D1 twin NO quotes
```
jq -r -s '[.[] | .L[] | select((.t|test("^KX[A-Z0-9]*PROT-")) and .s == "no") | (.t|sub("PROT-";"-"))] | unique | .[]' S/placed_fwd.jsonl > S/twin_no_tickers.txt
grep -h -F -f S/twin_no_tickers.txt LOG | jq -c 'select(.side == "no" and .ask != null) | [.ticker, .logged_at, .ask, .bid, .tip]' > S/twin_no_quotes.jsonl
```

### D2 contract-level price test
```
cat S/twin_no_quotes.jsonl S/placed_fwd.jsonl | jq -n -c 'def tt: (.[0:19] + "Z") | fromdateiso8601; def sq: . * .; (reduce inputs as $r ({Q: {}, P: []}; if ($r|type) == "array" then .Q[$r[0]] += [[($r[1]|tt), $r[2], $r[3], ($r[4]|tt)]] else .P += [$r.ts as $ts | $r.L[] | select((.t|test("^KX[A-Z0-9]*PROT-")) and .s == "no" and .a != null) | {ts: ($ts|tt), t, a, tw: (.t|sub("PROT-";"-"))}] end)) as $A | [$A.P[] | . as $p | ($A.Q[$p.tw] // []) as $q | ($q|map(select($p.ts + 1 > .[0]))|sort_by(.[0])|last) as $b | select($b != null and $b[2] != null and $b[2] > 0 and $b[3] > $p.ts and 21601 > ($p.ts - $b[0])) | {t: $p.t, g: ($p.t|split("-")[1]), ser: ($p.t|split("-")[0]), d: ($p.a - $b[1]), dm: ($p.a - ($b[1] + $b[2])/2)}] | group_by(.t) | map(.[0]) | length as $n | ((map(.d)|add)/$n) as $mu | ((map(.dm)|add)/$n) as $mum | (group_by(.g)|map((map(.d - $mu)|add)|sq)|add|sqrt/$n) as $se | (group_by(.g)|map((map(.dm - $mum)|add)|sq)|add|sqrt/$n) as $sem | {n: $n, games: (map(.g)|unique|length), d_ask_c: ($mu*1000|round/10), se_c: ($se*1000|round/10), t_ask: ($mu/$se*100|round/100), d_mid_c: ($mum*1000|round/10), t_mid: ($mum/$sem*100|round/100)}'
```
Both stamps here are Pacific wall clock, so `tt` needs no offset. The ticket-leg cuts (140, 82) use the same join without the `group_by(.t)` step.

### E1 pool supply by build day
```
jq -s -c 'map(. as $S | {day: .gen[0:10], pre: (.L|map(select(.ph == "pregame" and (.st == null or .st > $S.T))))} | {day, prot_ask90: (.pre|map(select(.k == "prot_prop" and .a > 0.8999 and 0.9951 > .a))|length), prot_tight: (.pre|map(select(.k == "prot_prop" and .a > 0.8999 and 0.9951 > .a and 0.0501 > .w))|length), prot_ok: (.pre|map(select(.k == "prot_prop" and .a > 0.8999 and 0.9951 > .a and 0.0501 > .w and .m > 0.8999))|length), line_ask90: (.pre|map(select(.k != "prot_prop" and .sp != "NCAAB" and .a > 0.8999 and 0.9951 > .a))|length), line_ok: (.pre|map(select(.k != "prot_prop" and .sp != "NCAAB" and .a > 0.8999 and 0.9951 > .a and 0.0501 > .w and .m > 0.8999))|length)}) | group_by(.day) | map({day: .[0].day, snaps: length, prot_ask90: (map(.prot_ask90)|add), prot_tight: (map(.prot_tight)|add), prot_ok: (map(.prot_ok)|add), line_ask90: (map(.line_ask90)|add), line_ok: (map(.line_ok)|add)})' POOL
```
The NFL columns add `.sp == "NFL"` to the protected filters. The last-build ledger in report section 9 groups the final snapshot by `[.sp, .k, side]` with the same conditions.

## Traps met

- A placement row's collection ticker prefix (`KXMVECROSSCATEGORY-S2026…`) is the same whether `protected_picks` is true or false, so the receipt field cannot be confirmed from the ticker.
- `slate_date` Dec 26 rows can hold Dec 27+ legs (3 tickets here); filter on the ticker date token.
- The `blk` field in `s1_pool_legs215.jsonl` is CLA-801's research flag (protected 96c and 4c rule), not a production block.
- Grouping printed keys with `sort | uniq -c` on one row per ticket prints one line per ticket; count inside jq instead.
