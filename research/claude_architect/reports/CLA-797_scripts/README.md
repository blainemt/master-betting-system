# CLA-797 scripts and outputs

Claude Architect Worker 8, 2026-12-28. Every number in the report comes from the single-line `jq` programs listed here, run with absolute paths. `python3` needed approval in this runner, so the Python port was written but **not executed**.

I opened no SQLite database, `-wal`/`-shm` file, parquet file or protected app. I made no network call, order or RFQ, and edited no production file.

`R` = `/workspace/master-betting/research/claude_architect/reports`, and `D` = `/workspace/master-betting/data`. Type both in full when pasting, because the runner refuses shell variables.

**Seal.** Outcomes are read only for tickers with the date token `26DEC25` or `26DEC26`.

## Files

| File | Rows | What |
|---|---:|---|
| `cf797_raw.jsonl` | 66 | `combo_fill` rows from `D/real_kalshi_combos.jsonl` with `slate_date` Dec 25–26, tagged `src797` |
| `rcpt_legs797.jsonl` | 1,679 | First receipt-only leg extract (superseded by `rl797_all`) |
| `rl797_all.jsonl` | 4,017 | Leg rows from fill rows and receipts: clock (`pu`, `psrc`), `u7`, `tspt`, quote, *PROT, injury status, leg start |
| `j797.jsonl` | 2,514 | Unique `combo\|ticker\|side`, joined to start (leg, same-game fill, ESPN schedule) and result |
| `p797.jsonl` | 2,426 | Graded panel (tokens Dec 25/26): sport, `isp`, mid, width, `lead_min`, NFL start fill, NBA teammate-news counts (`tm_after`, `tm_blind`, `tm_seen`, `tm_lag20`, `op_after`) |
| `out_t1_live_gates_dec25_26.json` | | Report §2 |
| `out_t2_news_timing_dec25_26.json` | | News cells at the leg level (earliest placement; superseded by t2b) |
| `out_t2b_news_timing_by_class.json` | | Report §3 (leg × news-class dedupe) |
| `out_t3_clock_injury_census.json` | | Report §1 and §4 |
| `asof_live_v2.jq` | | **The stage** (one line) |
| `fixtures797.jsonl`, `fixtures797_expected.jsonl`, `fixtures797_out.jsonl`, `test_result797.json` | | Unit tests: 19 of 19 pass |
| `overrides797.jsonl` | 3 | NFL kickoff override rows (nflverse `gameday`/`gametime` ET → UTC) |
| `replay797.jsonl` | 4,118 | Stage output on every Dec 25–26 fill row and receipt (leg and ticket rows; fills and receipts duplicate tickets, so de-duplicate by `c`) |
| `out_t4_replay_graded.json` | | Report §5.7 |
| `dabble797.jsonl` | 2 | `cla797.dabble16.v1` per slate |
| `cla797_asof_live_v2.py`, `test_cla797_asof_live_v2.py` | 507 / 124 lines | Python port and unittest (**unexecuted**) |
| `port_notes.md` | | Desk-check: 16 stage behaviours and defects |
| `multiple_testing_ledger.jsonl` | 7 | Tested families |

## How to run the stage

Paste the body of `asof_live_v2.jq` inline, because `jq -f` is refused here. Input rows are dispatched by key (`gtok`, `tms`, `tseen`, `legs`), so mix them in one stream:

```
cat R/CLA-797_scripts/overrides797.jsonl R/CLA-689_scripts/sched689.jsonl R/CLA-689_scripts/ev689c.jsonl R/CLA-797_scripts/cf797_raw.jsonl D/real_bets/2026-12-25_*.json D/real_bets/2026-12-26_*.json | jq -n -c '<body of asof_live_v2.jq>' > R/CLA-797_scripts/replay797.jsonl
```

For the fixtures, use `cat R/CLA-797_scripts/fixtures797.jsonl | jq -n -c '<body>' > R/CLA-797_scripts/fixtures797_out.jsonl`.

Where `python3` is allowed, run `cd R/CLA-797_scripts && python3 -m unittest test_cla797_asof_live_v2 -v`. Then diff `python3 cla797_asof_live_v2.py <same inputs>` against `replay797.jsonl`.

## Programs

### E1 fill rows
```
grep '"combo_fill"' D/real_kalshi_combos.jsonl | jq -c 'select((.slate_date // "") | test("2026-12-2[56]")) | . + {src797: "combo_fill"}' > R/CLA-797_scripts/cf797_raw.jsonl
```

### E2 leg rows with clock
```
cat R/CLA-797_scripts/cf797_raw.jsonl D/real_bets/2026-12-25_*.json D/real_bets/2026-12-26_*.json | jq -c 'def ts: if . == null or (type != "string") then null elif test("Z$") then (sub("\\.[0-9]+";"") | .[0:19] + "Z" | fromdateiso8601) elif test("-08:00$") then (sub("\\.[0-9]+";"") | .[0:19] + "Z" | fromdateiso8601 + 28800) else null end; def hx: explode | map(if . >= 97 then . - 87 elif . >= 65 then . - 55 else . - 48 end) | reduce .[] as $d (0; . * 16 + $d); (.src797 // "receipt") as $src | (.order.created_time? // null | ts) as $o | (.fills[0]?.created_time? // null | ts) as $f | ((.order_id // .order.order_id? // "") | gsub("-";"") | if length >= 12 then (.[0:12] | hx / 1000 | floor) else null end) as $u7 | (.ts_pt // null | ts) as $t | (if $o then [$o, "order.created_time"] elif $f then [$f, "fills0.created_time"] elif $t then [$t, "ts_pt"] else [null, "none"] end) as $P | (.ticker // .market_ticker) as $c | (.tag // null) as $tag | .legs[]? | (.side // "yes") as $s | ((.ticker // .market_ticker // "X-X") | tostring) as $tk | {src: $src, c: $c, tag: $tag, pu: $P[0], psrc: $P[1], u7: $u7, tspt: $t, tk: $tk, side: $s, sport: ((.sport // .league // "")|ascii_downcase), bid: (.side_bid // (if $s == "no" then (.no_bid // (if .yes_ask then 1 - .yes_ask else null end)) else .yes_bid end) // .bid // null), ask: (.side_ask // (if $s == "no" then .no_ask else .yes_ask end) // .ask // null), prot: (($tk|split("-")[0]|endswith("PROT")) or (.is_prot == true)), inj: (.injury_status // null), injd: (.injury_date // null), st: ((.tip // .start_time // .start_utc // null) | ts), team: (.team // null), player: (.player // null), qts: ((.quote_ts // .side_ask_ts_pt // null)|ts), live_leg: (.live // null)}' > R/CLA-797_scripts/rl797_all.jsonl
```

Clock check: `u7 − pu` was 0 on every row that has both, and `tspt − pu` ranged from −5 to +143 s.

### E3 join to start and result
```
cat R/CLA-689_scripts/sched689.jsonl R/CLA-797_scripts/rl797_all.jsonl /workspace/master-betting/research/loss_autopsy/legs_all.jsonl | jq -c -n 'def tm: {"UTAH":"UTA","GS":"GSW","NY":"NYK","SA":"SAS","NO":"NOP","WSH":"WAS"}[.] // .; def gtok: (split("-")[1] // ""); reduce inputs as $r ({S:{}, L:{}, G:{}, Y:{}}; if ($r|has("tms")) then .S[(($r.tip - 28800)|strftime("%y%b%d")|ascii_upcase) + ($r.tms|map(tm)|sort|join(""))] = $r.tip elif ($r|has("psrc")) then ($r.c + "|" + $r.tk + "|" + $r.side) as $k | (if (.L[$k] == null) or (.L[$k].pu == null and $r.pu != null) then .L[$k] = $r else . end) | (if $r.st != null then .G[$r.tk|gtok] = $r.st else . end) elif (($r.slate_date // "") == "2026-12-25" or ($r.slate_date // "") == "2026-12-26") and ($r.result == "hit" or $r.result == "miss" or $r.result == "void") and $r.combo != null then .Y[$r.combo + "|" + $r.ticker + "|" + $r.side] = {res: $r.result, slate: $r.slate_date, lsport: $r.sport, lead_h: ($r.lead_h // null)} else . end) | . as $D | .L | to_entries[] | .value as $x | ($x.tk|gtok) as $g | ($g | if length >= 13 and test("^26DEC2[56][A-Z]{6}") then (.[0:7] + ([.[7:10], .[10:13]]|sort|join(""))) else null end) as $nk | ($x.st // $D.G[$g] // (if $nk then $D.S[$nk] else null end)) as $start | (if $x.st then "leg" elif $D.G[$g] then "game_fill" elif ($nk and $D.S[$nk]) then "espn_sched" else "none" end) as $ss | ($D.Y[.key] // null) as $y | $x + {g: $g, start: $start, start_src: $ss, lead_min: (if $start and $x.pu then (($start - $x.pu)/60|floor) else null end), res: ($y.res // null), slate: ($y.slate // null), lead_h_ledger: ($y.lead_h // null), tok: ($g[0:7])}' > R/CLA-797_scripts/j797.jsonl
```

### E4 graded panel with news features
```
cat R/CLA-689_scripts/ev689c.jsonl R/CLA-797_scripts/j797.jsonl | jq -c -n 'def tm: {"UTAH":"UTA","GS":"GSW","NY":"NYK","SA":"SAS","NO":"NOP","WSH":"WAS"}[.] // .; def nfl: {"26DEC25BUFDEN": ("2026-12-25T21:30:00Z"|fromdateiso8601), "26DEC26CININD": ("2026-12-26T21:30:00Z"|fromdateiso8601), "26DEC26WASMIN": ("2026-12-27T01:00:00Z"|fromdateiso8601)}; def code: ascii_upcase | split(" ") | map(select(length > 0)) | (if length >= 2 then (.[0][0:1] + (.[1:]|join(""))) else (.[0] // "") end) | gsub("[^A-Z]";""); reduce inputs as $r ({E:[], L:[]}; if ($r|has("tseen")) then (if $r.g != null and $r.d != null and ([($r.fpm // 0), ($r.pmn // 0)]|max) >= 20 then .E += [{t: ($r.t|tm), d: $r.d, ts: $r.tseen, m: ([($r.fpm // 0), ($r.pmn // 0)]|max), nm: $r.nm, gk: ((($r.tip // 0) - 28800)|strftime("%y%b%d")|ascii_upcase)}] else . end) else .L += [$r] end) | .E as $E | .L[] | select(.res == "hit" or .res == "miss") | select(.tok == "26DEC25" or .tok == "26DEC26") | . as $x | ($x.tk|split("-")) as $p | ($p[0]) as $ser | (if ($ser|startswith("KXNBA")) then "nba" elif ($ser|startswith("KXNFL")) then "nfl" elif ($ser|startswith("KXNHL")) then "nhl" elif ($ser|test("NCAAF")) then "ncaaf" elif ($ser|test("NCAAMB|NCAAB")) then "ncaab" else ($x.sport // "") end) as $sp | (($ser|test("GAME$|SPREAD$|TOTAL$|TEAMTOTAL$|1H|2H|1Q|WINNER")|not) and (($p[2] // "")|test("^[A-Z]{2,4}[A-Z]+[0-9]+$"))) as $isp | (($x.start // (nfl[$x.g] // null))) as $st | (if $st and $x.pu then (($st - $x.pu)/60|floor) else null end) as $lead | (($p[2] // "")[0:3]) as $T | (if $isp then (($p[2] // "")|sub("[0-9]+$";"")|.[3:]) else null end) as $pc | ($x.g[0:7]) as $gd | ([$x.g[7:10], $x.g[10:13]]) as $GT | (if $sp == "nba" and $isp and $x.pu then [$E[] | select(.gk == $gd and (.t == $GT[0] or .t == $GT[1]))] else [] end) as $ge | {k: ($x.tk + ":" + $x.side), c: $x.c, tag: $x.tag, d: $x.slate, tok: $x.tok, sport: $sp, ser: $ser, g: $x.g, side: $x.side, isp: $isp, prot: $x.prot, a: $x.ask, b: $x.bid, mid: (if $x.bid != null and $x.bid > 0 and $x.ask != null then (($x.bid + $x.ask)/2) else null end), w_c: (if $x.bid != null and $x.ask != null then ((($x.ask - $x.bid)*100)|round) else null end), y: (if $x.res == "hit" then 1 else 0 end), pu: $x.pu, psrc: $x.psrc, start: $st, start_src: (if $x.start then $x.start_src elif nfl[$x.g] then "nflverse" else "none" end), lead_min: $lead, inj: $x.inj, team: (if $isp then $T else null end), pcode: $pc, tm_after: (if $isp then ([$ge[] | select(.t == $T and (.nm|code) != ($T + $pc)[3:] and .d > $x.pu and ($st == null or .d <= $st))]|length) else null end), tm_blind: (if $isp then ([$ge[] | select(.t == $T and (.nm|code) != $pc and .d <= ($x.pu - 1200) and .d > ($x.pu - 21600) and .ts > $x.pu)]|length) else null end), tm_seen: (if $isp then ([$ge[] | select(.t == $T and (.nm|code) != $pc and .d <= ($x.pu - 1200) and .d > ($x.pu - 21600) and .ts <= $x.pu)]|length) else null end), tm_lag20: (if $isp then ([$ge[] | select(.t == $T and (.nm|code) != $pc and .d <= $x.pu and .d > ($x.pu - 1200))]|length) else null end), op_after: (if $isp then ([$ge[] | select(.t != $T and .d > $x.pu and ($st == null or .d <= $st))]|length) else null end), ge_n: ($ge|length)}' > R/CLA-797_scripts/p797.jsonl
```

### T1 live gates (report §2)

The input is `p797.jsonl`, de-duplicated with `group_by(.k) | map(min_by(.pu // 9999999999))`. `legal` = not NCAAB, not (*PROT and YES and ask < 0.96), and not (player and YES and not *PROT). Cells use a game-clustered z of mean(y − ask) and mean(y − mid), plus Brier scores at the ask and at the mid. Output: `out_t1_live_gates_dec25_26.json`.

The program is the T1 call in the session log. Its pieces are the `zg`, `cell` and `legal` definitions from T2b, plus filters on `lead_min` (< 0, between −20 and 0, < −20, ≥ 0, null), `.a − .mid ≥ 0.0299`, the banned-class grouping, and the price bands.

### T2b news timing (report §3)
```
jq -s -c 'def r2: (. * 100 | round) / 100; def zg(f): length as $n | (map(f)|add/$n) as $m | (group_by(.g) | map(map(f - $m)|add) | map(. * .)|add|sqrt/$n) as $se | {pp: ($m*100|r2), se: ($se*100|r2), z: (if $se > 0 then ($m/$se|r2) else null end)}; def cell: if length == 0 then {n: 0} else {n: length, games: (map(.g)|unique|length), hit: (map(.y)|add/length*100|r2), ask: (map(.a)|add/length*100|r2), vs_ask: zg(.y - .a), vs_mid: (map(select(.mid != null)) | if length > 1 then zg(.y - .mid) else null end), miss: (map(1 - .y)|add), exp_miss_ask: (map(1 - .a)|add|r2)} end; def nk: if (.tm_blind // 0) > 0 then "BLIND_S767_1" elif (.tm_lag20 // 0) > 0 then "LAG_0_20" elif (.tm_after // 0) > 0 then "AFTER_PLACEMENT" elif (.tm_seen // 0) > 0 then "SEEN_20m_6h" else "NONE" end; def cls: (if .prot then "PROT" else "std" end) + "|" + .side; map(select(.sport == "nba" and .isp and .a != null and .pu != null and .lead_min != null and .lead_min >= 0)) | map(. + {nk: nk}) | group_by(.k + .nk) | map(min_by(.pu)) | . as $Q | {dedupe: "unique leg x news class, earliest placement in class", n: ($Q|length), by_cls_news: [($Q|group_by(cls + "|" + .nk))[] | {k: ((.[0]|cls) + "|" + .[0].nk)} + cell], no_unabsorbed: ($Q|map(select(.side == "no" and (.nk == "BLIND_S767_1" or .nk == "LAG_0_20")))|cell), legs: [$Q[] | select(.nk == "BLIND_S767_1" or .nk == "LAG_0_20") | {k, nk, a, mid, y, lead_min}]}' R/CLA-797_scripts/p797.jsonl > R/CLA-797_scripts/out_t2b_news_timing_by_class.json
```

**Pooled S767-1 tail.** The exact Poisson-binomial uses miss probabilities of 0.097 × 11 (CLA-767 mean ask 90.3) plus 0.09, 0.17 and 0.15 (the three Dec 26 legs). P(≥ 5) = 0.0113.

### T3 census (report §1 and §4)
```
jq -s -c 'def r2: (. * 100 | round) / 100; {clock_by_src: (group_by(.psrc)|map([.[0].psrc, length, (map(.tag)|unique)])), start_by_src: (group_by(.sport + "|" + .start_src)|map([.[0].sport, .[0].start_src, length])), inj_record_player_legs: (map(select(.isp))|group_by(.tag)|map({tag: .[0].tag, n: length, no_record: (map(select(.inj == null))|length), share_no_record: ((map(select(.inj == null))|length)/length*100|r2)})), inj_overall: (map(select(.isp)) | {n: length, no_record: (map(select(.inj == null))|length)}), inplay_by_tag: (map(select(.lead_min != null))|group_by(.tag)|map({tag: .[0].tag, n: length, inplay: (map(select(.lead_min < 0))|length), first20: (map(select(.lead_min < 0 and .lead_min >= -20))|length), min_lead: (map(.lead_min)|min)})|map(select(.inplay > 0)))}' R/CLA-797_scripts/p797.jsonl > R/CLA-797_scripts/out_t3_clock_injury_census.json
```

The Protected Picks count comes from `jq -c 'select(.schema == "cla797.asof_ticket.v2") | ...' replay797.jsonl`, with tickets de-duplicated by `c`. It gives 32 of 65 with `protected_picks == false`.

### Unit-test runner
```
cat R/CLA-797_scripts/fixtures797_out.jsonl R/CLA-797_scripts/fixtures797_expected.jsonl | jq -n -c 'reduce inputs as $r ({O: [], X: []}; if ($r|has("expect")) then .X += [$r] else .O += [$r] end) | . as $D | [$D.X[] | . as $x | ([$D.O[] | select(if $x.ticket then (.schema == "cla797.asof_ticket.v2" and .tag == $x.ticket) else (.leg_key == $x.key and ($x.c == null or .c == $x.c)) end)] | first) as $o | {t: $x.t, found: ($o != null), bad: (if $o == null then ["ROW_MISSING"] else [$x.expect | to_entries[] | select(($o[.key]) != .value) | (.key + " got " + ($o[.key]|tojson) + " want " + (.value|tojson))] end)}] | {tests: length, passed: (map(select(.bad == []))|length), failures: map(select(.bad != []))}' > R/CLA-797_scripts/test_result797.json
```

Result: `{"tests":19,"passed":19,"failures":[]}`.

### G1 grade the replay (report §5.7)

Stream `replay797.jsonl` and then `legs_all.jsonl` into `jq -n` with a `reduce` that does three things:
- keeps leg rows by `c|leg_key` (preferring a clocked row);
- keeps ticket rows by `c`;
- builds a result map `W[combo|ticker|side]` from Dec 25–26 graded legs with token 25/26, plus `W["T|"+combo] = ticket_won`.

Then de-duplicate graded legs by `leg_key` at the earliest `placed_utc`. Cells are by `g_final` and by first reason (G0 class, G1 block, G3b, G2/G4, `INJ_` + G3). Ticket counts give missed-only-on-BLOCK and missed-only-on-non-PASS. Output: `out_t4_replay_graded.json`. Ignore the date z in that file: two dates make it degenerate.

### D1 Dabble 16 selector
```
jq -s -c 'map(select(.schema == "cla797.asof_live.v2" and (.game[0:7] == "26DEC25" or .game[0:7] == "26DEC26"))) | group_by(.leg_key) | map(min_by(.placed_utc // 9999999999)) | group_by(.game[0:7]) | map(. as $A | ($A|map(select(.g_final == "PASS" and .p_leg != null and .phase == "PREGAME"))|sort_by([(0 - .p_leg), .leg_key])) as $C | (reduce $C[] as $x ({picked: [], pl: {}, gm: {}}; if (.picked|length) < 16 and ($x.player_key == null or .pl[$x.player_key] == null) and ((.gm[$x.game] // 0) < 3) then .picked += [$x] | (if $x.player_key != null then .pl[$x.player_key] = 1 else . end) | .gm[$x.game] = ((.gm[$x.game] // 0) + 1) else . end)) as $S | {schema: "cla797.dabble16.v1", date_token: $A[0].game[0:7], n_candidates: ($C|length), n_picked: ($S.picked|length), fill_ok: (($S.picked|length) == 16), rule: "PASS and PREGAME only; sort by p_leg desc; max 1 leg per player, 3 per game; exactly 16 or do not build", picked: ($S.picked|map({leg_key, p_leg, game, sport})), sum_p: (($S.picked|map(.p_leg)|add // 0) * 1000|round/1000), min_p: ($S.picked|map(.p_leg)|min), action: "NONE"}) | .[]' R/CLA-797_scripts/replay797.jsonl > R/CLA-797_scripts/dabble797.jsonl
```

To grade it, join on `ticker|side` against Dec 25–26 graded legs. Dec 25: 14 of 15 hit (expected 14.22). Dec 26: 15 of 16 hit (expected 14.71).

## Traps found this pass

- **jq `//` treats `false` as missing.** `protected_picks // null` turns an explicit false into null. Read booleans without `//` (fixture test T17).
- **`logged_at_pt` is the log write time, not the fill time.** It can be 11–19 minutes late (D26EVE) or about 3 hours late (ELYH3Y).
- **The UUIDv7 `order_id` time equals `order.created_time`** to the second on Dec 25–26 fills. Check that the version nibble (hex index 12) is 7.
- **Fill-row legs carry a tip on only 43% of rows,** so feed starts from the schedule, from override rows or from other legs of the same game.
- **The news-class dedupe counts a leg once per class.** De-duplicating by leg at the earliest placement hides the later waves, which were placed after the news: the S767-1 cell went from 3 to 0 that way.
