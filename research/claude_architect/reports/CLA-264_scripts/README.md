# CLA-264 scripts and reproduction

Implementation prototype for "By series, Dec 26 (tight liquidity)". Run from the repo root.

**What ran.** Every number in the report came from `jq` programs pasted inline on one line. The research runner refused `python3`, DuckDB and `jq -f`, so:

- `cla264_stages.jq` holds the definitions that were executed (`classify`, `monitor_cells`, `pick`, `st`, `cdiff`), laid out over several lines for reading. To run one, join it to a single line and paste it in front of the stage body below.
- `cla264_series_tight.py` and `test_cla264_series_tight.py` are a Python port and its tests. **Neither was executed.** The tests read the same `tests/vectors.json` the jq run passed, and compare the port with the jq shadow file row by row.

No database was opened, no parquet was read, no order or RFQ was created.

Path shorthand (write it out in full when pasting): `S` = `research/claude_architect/reports/CLA-264_scripts`, `S174` = `research/claude_architect/reports/CLA-174_scripts`, `S213` = `research/claude_architect/reports/CLA-213_scripts`.

## Files

| File | What it is |
|---|---|
| `cla264_stages.jq` | Executed definitions, rule version `cla264-v1` |
| `cla264_series_tight.py` | Python port with a small CLI. Not executed |
| `test_cla264_series_tight.py` | `unittest` file for the port. Not executed |
| `tests/vectors.json` | 40 classifier vectors (input and expected fields). The jq classifier passes 40 of 40 |
| `stage_a_quotes_2026-12-26.jsonl` | 1,281 legs: last tracker quote before each start, Dec 26 slate |
| `stage_a_quotes_2026-12-27.jsonl` | 1,295 legs: last tracker quote at or before 8:15 AM PT Dec 27 |
| `panel_cls.jsonl` | 32,368 graded tracker legs, Dec 3–26, with quote class `qc`, width `w`, `mid`, `p`, entity key `ent` |
| `series_monitor_asof_2026-12-27.json` | Series-and-side monitor cells from dates before Dec 27 |
| `shadow_series_tight_2026-12-27.jsonl` | **Shadow output**, 1,295 leg rows, schema `cla264.series_tight.v1` |
| `series_table_2026-12-27.json` | By-series table built from the shadow rows |
| `picks_shadow_2026-12-27.json` | Picker output on the shadow rows (16-leg reference list, 8-leg one-per-game NO list). Shadow only |
| `fb_markets_20261226T1820.jsonl` | 2,116 raw Kalshi football ladder markets (NFL and NCAAF total, spread, team total) from the 10:20 AM PT Dec 26 snapshot |
| `shadow_fb_dec26_graded.jsonl` | 842 classified sides for the six Dec 26 football games, with outcome `y` |

## Stage A. As-of quotes from the tracker log

```
grep -h '"tip":"2026-12-27' research/forward_tracker/log.jsonl | jq -c 'select(.leg != null and .ask != null and .tip != null and .logged_at != null) | {leg, ticker, side, sport, market, player, team, threshold, event, game_id, teams, tip: .tip[0:19], t: .logged_at[0:19], ask, bid, model_p, cal_p, injury}' | jq -s -c 'map(select(.t <= "2026-12-27T08:15:00" and .t < .tip)) | group_by(.leg) | map((max_by(.t)) + {nq: length, first_t: (min_by(.t).t)}) | .[]' > S/stage_a_quotes_2026-12-27.jsonl
```

For Dec 26 the filter is `map(select(.t < .tip))` (last quote before each start). Times are Pacific wall-clock strings; both fields carry the same offset, so string comparison is safe. Check: all 1,265 legs of `S174/panel_dec26.jsonl` are in the Dec 26 file with the same ask, bid and quote time.

## Stage B. Classifier

Unit tests:

```
jq -c '<classify definitions> map(. as $v | ($v.in|classify) as $o | {id: $v.id, bad: [($v.exp|to_entries[]) | select($o[.key] != .value) | {k: .key, want: .value, got: $o[.key]}]}) | {n: length, pass: (map(select((.bad|length) == 0))|length), fail: map(select((.bad|length) > 0))}' S/tests/vectors.json
```

Result: `{"n":40,"pass":40,"fail":[]}`.

Panel classification (writes `panel_cls.jsonl`; the same class rule without the sport, size and start checks, which the panel cannot trigger):

```
jq -s -c 'def r4: (.*10000|round/10000); map(select(.a != null)) | map((.l|split(":")[0]|split("-")) as $tk | (.b != null and .b > 0) as $two | (if $two then (((.a - .b)*100)|round) else null end) as $w | (if $two then (((.a + .b)/2)|r4) else null end) as $mid | (if ($two|not) then "NO_BID" elif (.a < 0.7999 or .a > 0.9801) then "OUT_OF_BAND" elif .b < 0.2999 then "EMPTY_BOOK" elif $w >= 8 then "WIDE_BID_BACKED" elif $w >= 5 then "WIDE_5_7C" else "TIGHT" end) as $qc | {l, se, sd, sp, d, g, a, b, c, y, qc: $qc, w: $w, mid: $mid, p: $mid, ent: ($tk[1] + "|" + $tk[2]), lead: (.lead // null)}) | .[]' S174/panel_ft.jsonl S174/panel_dec26.jsonl > S/panel_cls.jsonl
```

## Stage C. Series monitor and shadow file

Monitor (writes `series_monitor_asof_2026-12-27.json`): `jq -s -c '<r4, monitor_cells> map(select(.qc == "TIGHT" and .d < "2026-12-27")) | {schema: "cla264.series_monitor.v1", asof_slate: "2026-12-27", train_first: (map(.d)|min), train_last: (map(.d)|max), rule: {min_legs: 300, min_dates: 5, z: 2, gap: 0.03}, cells: monitor_cells}' S/panel_cls.jsonl`

Shadow file (the monitor object is the first input, the quotes follow):

```
jq -s -c '<classify definitions> (.[0]) as $M | ("2026-12-27T08:15:00Z"|fromdateiso8601) as $now | .[1:] | map(. as $q | (((($q.tip + "Z")|fromdateiso8601) - $now)/60) as $lead | (($now - (($q.t + "Z")|fromdateiso8601))/60) as $age | ({ticker: $q.ticker, side: $q.side, ask: $q.ask, bid: $q.bid, model_p: $q.model_p, cal_p: $q.cal_p, lead_min: (($lead*10|round)/10)} | classify) as $c | $c + {slate_date: $q.tip[0:10], asof_ts: "2026-12-27T08:15:00-08:00", quote_ts: ($q.t + "-08:00"), start_ts: ($q.tip + "-08:00"), quote_age_min: (($age*10|round)/10), player: $q.player, team: $q.team, market: $q.market, threshold: $q.threshold, event: $q.event, game_id: $q.game_id, injury: $q.injury, series_monitor: (($M.cells[$c.series + "|" + $c.side]) // {status: "INSUFFICIENT", n: 0})}) | .[]' S/series_monitor_asof_2026-12-27.json S/stage_a_quotes_2026-12-27.jsonl > S/shadow_series_tight_2026-12-27.jsonl
```

By-series table: `group_by(.series)` over the shadow rows with counts of `quote_class == "TIGHT"` at ask floors 0.80, 0.85, 0.90, 0.95, by side, plus the other classes, `kalshi_parlay_ok`, `dabble_ref_ok` (see the field list in `series_table_2026-12-27.json`).

## Stage D. Picker

Unit tests (nine cases, generated in the program):

```
jq -c '<pick> def mk($n; $ng): [range(0; $n) | {ticker: ("T" + (if . < 10 then "0" else "" end) + tostring), side: "no", p_use: (0.98 - (. * 0.001)), entity_key: ("e" + tostring), game_key: ("g" + ((. % $ng)|tostring)), eligible: true}]; def c($t; $p; $e; $g): {ticker: $t, side: "no", p_use: $p, entity_key: $e, game_key: $g, eligible: true}; def o: {status, n, t: (.legs|map(.ticker)), s: (.skipped|map(.ticker + ":" + .why))}; {p1: ([c("A1"; 0.97; "e1"; "g1"), c("A2"; 0.96; "e1"; "g1"), c("B1"; 0.95; "e2"; "g1"), c("C1"; 0.94; "e3"; "g1"), c("D1"; 0.93; "e4"; "g2")] | pick(3; 2; false) | o), p2: ([(c("A1"; 0.98; "e1"; "g1") + {at_cap: true}), c("A2"; 0.95; "e1"; "g1"), c("B1"; 0.94; "e2"; "g1"), c("C1"; 0.93; "e3"; "g2")] | pick(2; 4; false) | o), p3: (mk(15; 5) | pick(16; 4; true) | {status, reason, n, nlegs: (.legs|length)}), p4: (mk(20; 5) | pick(16; 4; true) | {status, n, first: .legs[0].ticker, last: .legs[15].ticker}), p5: ([c("A1"; 0.97; "e1"; "g1"), c("B1"; 0.96; "e2"; "g1"), c("C1"; 0.95; "e3"; "g2")] | pick(2; 1; false) | o), p6: ([(c("X"; 0.99; "e0"; "g0") + {eligible: false}), c("A1"; 0.9; "e1"; "g1")] | pick(1; 1; false) | o), p7: ([c("B"; 0.95; "e2"; "g2"), c("A"; 0.95; "e1"; "g1")] | pick(1; 1; false) | o), p8: (mk(30; 3) | pick(16; 4; true) | {status, n}), p9: (mk(30; 6) | pick(16; 4; true) | {status, n, games: (.legs|group_by(.game_key)|map(length))})}' <<< 'null'
```

Expected and observed:

| Case | Result |
|---|---|
| p1 one per entity, two per game | legs A1, B1, D1; skipped `A2:entity_already_used`, `C1:game_cap` |
| p2 safest rung at its exposure cap | legs B1, C1; skipped `A1:exposure_cap`, `A2:cap_switch_entity` |
| p3 15 eligible legs, exactly 16 required | `NO_SLIP`, `eligible_legs_short`, no legs returned |
| p4 20 eligible legs | 16 legs, T00 to T15 |
| p5 one per game | legs A1, C1; skipped `B1:game_cap` |
| p6 ineligible row with the highest probability | ignored; leg A1 |
| p7 tie on probability | lower ticker first (A) |
| p8 30 legs in 3 games, 4 per game | `NO_SLIP` with 12 |
| p9 30 legs in 6 games | 16 legs, 3, 3, 3, 3, 2, 2 by game |

Dec 27 picks: `map(. + {eligible: .dabble_ref_ok}) | pick(16; 4; true)` and `map(. + {eligible: .kalshi_parlay_ok}) | pick(8; 1; false)` over the shadow rows.

## Stage E. Post-mortem and validation passes

All use `st(f)` and `cdiff(f; g)` from `cla264_stages.jq` on `panel_cls.jsonl`.

- V1 class table: `map(select(.qc != "OUT_OF_BAND" and .qc != "NO_BID")) | group_by([grp, .qc])`, with `st(.a)`, `st(.mid)`, `st(.c)`; `grp` is NCAAB against NBA + NHL.
- V1b blocks: TIGHT legs, `d < "2026-12-11"`, `< "2026-12-19"`, `< "2026-12-26"`, Dec 26. V3 reliability: mid under 0.85, 0.85–0.90, 0.90–0.95, 0.95+.
- V2 monitor walk-forward: for each date with at least five earlier dates, `monitor_cells` on earlier TIGHT legs, status attached to that date's legs, then `group_by(status) | st(.mid)`.
- V4 by series: `group_by([.se, .sd])` on TIGHT legs.
- V5 replay: `sim(f; el; k; maxg; exact)` groups by date, maps panel fields to picker fields (`ticker: .l, entity_key: .ent, game_key: .g`) and counts hits. Variants: ask with no class gate, ask with TIGHT, mid with TIGHT, `cal_p` with TIGHT; 16 legs with four per game and exactly 16; 8 NO legs with one per game.
- V6 top-rung correction: for each date, mean of `y − mid` by ask cent (95–98c) on earlier dates, shrunk by `n/(n + 200)`; `cdiff(.pa; .mid)` and the same replay.
- V7 protected YES legs: `S213/plc_q.jsonl`, `.prot and .s == "yes"`, ask 0.80–0.98, NBA and NFL, `group_by(.m) | map(min_by(.pt))`; bands 96c+, 90–95c, 80–89c; for each date with at least 100 earlier legs, band hit rate and mean `y − ask` from earlier dates; cap = `min(ask, band rate)`, offset = `ask + band mean`.
- V8 football ladders: `fb_markets_20261226T1820.jsonl`; each market gives a YES side (`yes_ask_dollars`, `yes_bid_dollars`, size `yes_ask_size_fp`) and a NO side (`no_ask_dollars`, `no_bid_dollars`, size `yes_bid_size_fp`); `lead_min` from the kickoff to the 18:20 UTC snapshot; graded with final scores from `data/raw/grading/espn_nfl_401873147.json` and `data/raw/cfb/summary/4018744{17,18,19,20,22}.json`; `st` clustered on the game code.

## Golden values

| Check | Value |
|---|---|
| Stage A, Dec 26 | 1,281 legs; 1,265 of 1,265 panel legs matched on ask, bid and time |
| Stage A, Dec 27 at 8:15 AM PT | 1,295 legs; five series; quotes 6:08–8:13 AM |
| `panel_cls.jsonl` | 32,368 rows: TIGHT 19,255; OUT_OF_BAND 11,243; WIDE_5_7C 1,241; WIDE_BID_BACKED 512; EMPTY_BOOK 114; NO_BID 3 |
| NBA + NHL TIGHT | n 11,153; hit 0.8793; ask 0.8852; mid 0.8768; Brier ask 0.1037, `cal_p` 0.1036, mid 0.1037 |
| NBA + NHL EMPTY_BOOK | n 96; hit 0.3854; ask 0.9302; mid 0.5048 |
| CLA-174 parity | 11,153 + 330 + 141 + 96 = 11,720 = 11,347 + 373 |
| Monitor walk-forward | 17 test dates; OK 12,623 legs, gap +0.0010 (SE 0.0027); WATCH_HIGH 540 legs, gap +0.0153 (SE 0.0242); WATCH_LOW 85 legs, gap +0.0136 |
| Replay, 16 legs | ask no gate 255, ask TIGHT 258, mid TIGHT 257, `cal_p` TIGHT 259, each of 272; 17 slips in 19 days |
| Replay, 8 NO legs one per game | ask no gate 119 of 132; mid TIGHT 125 of 132 |
| Top-rung correction | 14 dates; 1,188 legs; Brier difference −0.000009 (SE 0.000054) |
| Protected YES, in sample | 96c+ 66 of 66; 90–95c 247 of 289; 80–89c 278 of 345 |
| Protected YES, walk-forward | 444 legs; Brier ask 0.12419, cap 0.12279, offset 0.12132; offset − ask −0.00287 (SE 0.00080, 5 dates) |
| Football ladders | 842 sides; TIGHT 145 in 5 games, 109 hits, mid 0.8846; one per game 4 of 5; one per game and family 13 of 15 |
| Dec 27 shadow | 1,295 rows; TIGHT 845; WIDE_5_7C 8; OUT_OF_BAND 442; `kalshi_parlay_ok` 563; `dabble_ref_ok` 845 |

## Traps met

- A pipeline holding `jq --arg` followed by `&&` was refused; write the as-of time into the program and run the summary as its own call.
- The redirect target folder must exist before the first write; a refused `mkdir -p … &&` chain leaves it missing.
- Ladder rungs of one football game move together: 145 sides are five independent results. Cluster on the game, never on the side.
- `yes_prop_use_prot_twin` counts every YES prop row, in band or not; filter on `quote_class == "TIGHT"` before reading it as supply.
- `jq` `round` is half away from zero; the Python port uses `floor(abs(x) + 0.5)` to match.
