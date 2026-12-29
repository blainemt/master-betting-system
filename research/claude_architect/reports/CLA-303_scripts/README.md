# CLA-303 scripts and reproduction

Follow-through on CLA-264 (by-series tight-liquidity prototype). Run every command from the repository root, one program per call.

**What ran.** Every number came from `jq` programs pasted inline on one line. The research runner refused `python3`, DuckDB and `jq -f` on Dec 27, so each `.jq` file here is the text of a program that ran, saved for reading and re-pasting. Files with two lines hold a two-stage pipe: line 1 is the first `jq`, line 2 the second.

**What did not run.** `cla303_series_tight_v2.py`, `test_cla303_series_tight_v2.py`, `cla264_series_tight_v1_1.py` and `test_cla264_series_tight_v1_1.py` are Python ports and tests. None has been executed. The fixture tests below ran under `jq`.

No database was opened, no order or RFQ was created, no production file was changed. No result for a game dated Dec 27 2026 or later was read: the Dec 27 files hold pre-game quotes only and are ungraded.

Path shorthand (write it out in full when pasting): `S` = `research/claude_architect/reports/CLA-303_scripts`, `S264` = `research/claude_architect/reports/CLA-264_scripts`, `S298`, `S297`, `S213`, `S261`, `S262` likewise.

## Files

| File | What it is |
|---|---|
| `stage_a2_pool_rows.jq` | Stage A2: prewarm pool snapshot to one row per leg (own bid and ask, start, `start_source`) |
| `stage_c2_build_v2.jq` | Stage C2: classify pool rows, start-time rule, twin resolver, rung ranks. Saved text carries the null-start guard added at 2:45 PM PT (see Traps) and, from the second pass at 3:08 PM PT, rung ranks sorted on the mid and an empty-slate guard (see Second pass) |
| `stage_c3_evidence_tier.jq` | Stage C3: `evidence_tier` per row |
| `stage_d2_picks_v2.jq` | Stage D2 as first run: reproduces `picks_shadow_v2_2026-12-27.json` byte for byte |
| `stage_d2_picks_v2_1.jq` | Stage D2 v2.1 (second pass): the same picker restricted to rows whose `is_safest_rung` is not false. Use this one |
| `tests/v2_rank_fixture_in.jsonl`, `tests/v2_rank_fixture_out.jsonl`, `tests/v2_rank_results.json` | Second pass: two-rung Protected ladder, corrected stage output, and the four rank and picker cases with before and after results |
| `verify/` | Second pass: re-run outputs that were compared with the saved files, `picks_safest_filter.json` (v2.1 picker on the Dec 27 file) and `stage_c2_build_v2_before_rank_fix.jq` |
| `summary_v2.jq` | Counts behind `res_v2_summary.json` |
| `bt_asof_join_classify.jq`, `bt_buildtime_class.jq`, `bt_buildtime_replay.jq` | Build-time panel, class tables and picker replay |
| `bt_prot_twin_graded.jq`, `bt_prot_twin_wf.jq` | Protected YES placed legs against ask, standard-twin mid and band offset |
| `bt_placed_bidask_class.jq` | Quote classes on the 405 placed legs that have a bid (CLA-297 extract) |
| `bt_schema_agreement.jq`, `bt_safest_rung_agreement.jq` | Agreement with the CLA-261 and CLA-262 Dec 27 shadow files |
| `audit_pool_start_vs_tracker.jq`, `audit_pool_phase_dec26.jq`, `audit_pool_start_source.jq`, `audit_pool_dec26_extract.jq` | Pool start-time audit |
| `pool_dec27_0805.jsonl` | 588 pool rows from the 8:05 AM PT Dec 27 snapshot (stage A2 output) |
| `shadow_series_tight_v2_2026-12-27.jsonl` | **Shadow output**, 1,883 rows, schema `cla303.series_tight.v2`, ungraded |
| `series_table_v2_2026-12-27.json`, `picks_shadow_v2_2026-12-27.json` | By-series table and pick lists (ungraded). The series-table program is `series_table_v2.jq`, run as `jq -s -c '<program>'` over the v2 shadow file |
| `asof_panel_cls.jsonl` | 29,139 graded tracker legs at one slate build time (30 and 180 minutes before the first start), Dec 3–26 |
| `pool_dec26_last_pregame.jsonl` | 91 Dec 26 pool legs the pool called pre-game; most were in play (see Traps). Not a holdout |
| `res_*.json` | Saved outputs of the passes above |
| `tests/v2_fixture_in.jsonl`, `tests/v2_expected.json` | 17 fixture rows and 17 hand-derived expectation rows (241 field checks) |
| `tests/v2_fixture_out.jsonl`, `tests/v2_fixture_out_guarded.jsonl`, `tests/v2_fixture_picks.json`, `tests/v2_results.json`, `tests/v1_vectors_on_c2_classify.json` | Test outputs |
| `tests/v2_nullstart_fixture_in.jsonl` | Null-start fixture written by the main thread |
| `port_deskcheck.md`, `cla264_series_tight_v1_1.py`, `test_cla264_series_tight_v1_1.py` | Desk-check of the CLA-264 port and the corrected copy. Not executed |
| `cla303_series_tight_v2.py`, `test_cla303_series_tight_v2.py` | Python port of the v2 stages and its tests. Not executed |

## Commands

`<name.jq>` means: paste the one-line text of that file between the single quotes.

Stage A2, pool rows:

```
jq -c '<stage_a2_pool_rows.jq>' data/prewarm_pool/pool_20261227T0805.json > S/pool_dec27_0805.jsonl
```

Stage C2, v2 build (tracker rows carry `schema`, pool rows carry `kind`; the as-of time 2026-12-27T16:15:00Z is written into the program):

```
cat S264/shadow_series_tight_2026-12-27.jsonl S/pool_dec27_0805.jsonl | jq -s -c '<stage_c2_build_v2.jq>' > S/shadow_series_tight_v2_2026-12-27.jsonl
```

Stage C3, evidence tier (run to a temporary file, then move it over the shadow file):

```
jq -c '<stage_c3_evidence_tier.jq>' S/shadow_series_tight_v2_2026-12-27.jsonl
```

Stage D2 and summary:

```
jq -s -c '<stage_d2_picks_v2.jq>' S/shadow_series_tight_v2_2026-12-27.jsonl > S/picks_shadow_v2_2026-12-27.json
jq -s -c '<summary_v2.jq>' S/shadow_series_tight_v2_2026-12-27.jsonl > S/res_v2_summary.json
```

Build-time panel and replay:

```
cat S264/panel_cls.jsonl S298/asof_quotes.jsonl | jq -c -n '<bt_asof_join_classify.jq>' > S/asof_panel_cls.jsonl
jq -s -c '<bt_buildtime_class.jq>' S/asof_panel_cls.jsonl
jq -s -c '<bt_buildtime_replay.jq>' S/asof_panel_cls.jsonl > S/res_buildtime_replay.json
```

Protected YES legs:

```
jq -s -c '<bt_prot_twin_graded.jq>' S213/plc_q.jsonl > S/res_prot_twin_graded.json
jq -s -c '<bt_prot_twin_wf.jq>' S213/plc_q.jsonl > S/res_prot_twin_wf.json
jq -s -c '<bt_placed_bidask_class.jq>' S297/graded_bidask_legs.jsonl
```

Schema agreement:

```
cat S261/shadow_legs_20261227.jsonl S262/shadow_legs_20261227.jsonl S264/shadow_series_tight_2026-12-27.jsonl | jq -c -n '<bt_schema_agreement.jq>'
cat S262/shadow_legs_20261227.jsonl S/shadow_series_tight_v2_2026-12-27.jsonl | jq -c -n '<bt_safest_rung_agreement.jq>'
```

Pool start-time audit:

```
cat data/prewarm_pool/pool_20261226T*.json | jq -c '<audit_pool_dec26_extract.jq line 1>' | jq -s -c '<line 2>' > S/pool_dec26_last_pregame.jsonl
cat S264/stage_a_quotes_2026-12-26.jsonl S264/stage_a_quotes_2026-12-27.jsonl S/pool_dec26_last_pregame.jsonl S/pool_dec27_0805.jsonl | jq -c -n '<audit_pool_start_vs_tracker.jq>'
cat data/prewarm_pool/pool_20261226T19*.json data/prewarm_pool/pool_20261226T2[01]*.json | jq -c '<audit_pool_phase_dec26.jq>'
cat data/prewarm_pool/pool_20261227T*.json | jq -c '<audit_pool_start_source.jq>'
```

(The start-versus-tracker pass was run on an earlier `pool_dec27_0805.jsonl` that still carried `lead_min`; the field it prints from that column, `minlead`, is not used.)

Fixture tests:

```
jq -s -c '<stage_c2_build_v2.jq>' S/tests/v2_fixture_in.jsonl | jq -c '<stage_c3_evidence_tier.jq>' > S/tests/v2_fixture_out.jsonl
cat S/tests/v2_fixture_out.jsonl S/tests/v2_expected.json | jq -s -c '(map(select(type == "array"))|.[0]) as $E | (map(select(type == "object")) | reduce .[] as $r ({}; .[$r.ticker + ":" + $r.side] = $r)) as $R | [$E[] | . as $e | ($R[$e.key]) as $row | {id: $e.id, checks: ((($e.exp // {})|length) + (($e.contains // {})|length) + (($e.lacks // {})|length)), bad: ((if $row == null then [{k: "row"}] else [] end) + [(($e.exp // {})|to_entries[]) | . as $kv | ($row|getpath($kv.key|split("."))) as $got | select($got != $kv.value) | {k: $kv.key, want: $kv.value, got: $got}] + [(($e.contains // {})|to_entries[]) | . as $kv | select(any((($row[$kv.key]) // [])[]; . == $kv.value)|not) | {k: $kv.key}] + [(($e.lacks // {})|to_entries[]) | . as $kv | select(any((($row[$kv.key]) // [])[]; . == $kv.value)) | {k: $kv.key}])}] | {n: length, field_checks: (map(.checks)|add), pass: (map(select((.bad|length) == 0))|length), fail: map(select((.bad|length) > 0))}'
```

The 40 CLA-264 classifier vectors use the command in `S264/README.md` with the definitions of `stage_c2_build_v2.jq` up to and including `classify`.

Python, for someone with an interpreter:

```
python3 research/claude_architect/reports/CLA-303_scripts/cla303_series_tight_v2.py selftest
python3 research/claude_architect/reports/CLA-303_scripts/test_cla303_series_tight_v2.py
python3 research/claude_architect/reports/CLA-303_scripts/test_cla264_series_tight_v1_1.py
```

## Golden values

| Check | Value |
|---|---|
| Fixture tests, stage C2 + C3 | 17 expectation rows, 241 field checks, 17 pass; same result on the null-guarded text |
| CLA-264 vectors on the C2 `classify` | 40 of 40 |
| v2 shadow file | 1,883 rows = 1,295 tracker + 588 pool |
| `start_src` | tracker 1,679; odds_api 193; unverified 11 |
| Pool rows with a tracker start | 384, every one with a start difference of +10 minutes |
| Pool rows by family and class | PROT YES: 334 TIGHT, 118 WIDE_5_7C, 9 WIDE_BID_BACKED, 4 OUT_OF_BAND. SPREAD NO: 58 TIGHT, 6 WIDE_5_7C. TEAM_TOTAL NO: 16, 1, 1 and 1 OUT_OF_BAND. TEAM_TOTAL YES: 22 TIGHT, 8 OUT_OF_BAND. TOTAL NO: 7 TIGHT. MONEYLINE YES: 3 TIGHT |
| PROT YES in band | 461 = 334 TIGHT + 118 WIDE_5_7C + 9 WIDE_BID_BACKED; widths 1c 5, 2c 34, 3c 144, 4c 151, 5c 61, 6c 33, 7c 24, 8c 9 |
| PROT ask minus standard-twin mid | mean 1.8c (80–89c), 1.8c (90–95c), 2.1c (96–98c); own mid minus twin mid −0.05c and +0.06c |
| Tight standard YES props (281) | protected twin found 249 = 206 TIGHT + 42 WIDE_5_7C + 1 OUT_OF_BAND; 32 not in the pool |
| `kalshi_parlay_ok` | 1,000 = 563 tracker + 334 PROT YES + 55 SPREAD NO + 16 TEAM_TOTAL NO + 22 TEAM_TOTAL YES + 7 TOTAL NO + 3 MONEYLINE YES; shadow-ok 688 |
| Build-time panel, 30 minutes | 16,945 legs, 19 dates; TIGHT 10,772: hit 0.8785, mid 0.8763, ask 0.8851; Brier mid 0.1042, ask 0.1043, `cal_p` 0.1041; EMPTY_BOOK 95 legs: hit 0.3789, ask 0.9292 |
| Build-time panel, 180 minutes | 12,194 legs, 15 dates; TIGHT 7,529: hit 0.8783, mid 0.8753; EMPTY_BOOK 46 legs: hit 0.2609 |
| Replay, 30 minutes, 16 legs | ask any class 258, ask TIGHT 262, mid TIGHT 264, `cal_p` TIGHT 260, each of 272; 17 slips in 19 days |
| Replay, 30 minutes, 8 NO one per game | ask any class 120, mid TIGHT 124, ask TIGHT 121, each of 132 |
| Replay, 180 minutes | 16 legs: 198 of 208, 185, 184, 184 of 192. 8 NO legs: 94 of 103, 87 of 96, 86 of 96 |
| Protected YES with a twin quote | 700 unique placed legs, 290 with a standard-twin quote, 30 games: hit 0.8621, ask 0.9017, twin mid 0.8786; Brier ask 0.1184, twin mid 0.1177, v1 offset in sample 0.1163 |
| Protected YES walk-forward | 444 legs, 33 games: Brier ask 0.1242, offset 0.1213, difference −0.00287 (game-clustered SE 0.00183). 273 legs with a twin quote, 24 games: ask 0.1120, twin mid 0.1117, offset 0.1102 |
| Placed legs with a bid (Dec 25–26) | 405 legs; PROT YES TIGHT 37 legs hit 0.8649 against mid 0.8734; PROT YES WIDE_5_7C 24 legs hit 0.875 against mid 0.8533 |
| Schema agreement, Dec 27 | 1,295 legs; patterns (CLA-261, CLA-262, CLA-264) N-N 445, Y-N 287, YYY 563; the 287 are 279 out of band and 8 at 5–7c |
| Safest-rung agreement with CLA-262 | 563 of 563 on rank and on the safest flag |
| Dec 26 pool phase audit | legs labelled pre-game after their game had started: 34, 29 and 30 at 19:19, 19:20 and 19:22; 6 at 19:27; 0 at 19:28; 5 at 19:45; 0 afterwards |
| Dec 27 pool start source | 8:05 AM: 577 `odds_api_commence`, 11 unreliable (all Dec 28 games); one unreliable leg per snapshot from 9:44 AM |

## Traps

- Before 19:27 PT on Dec 26 the pool's `start_utc` was Kalshi's `occurrence_datetime`, which is about three hours after the real start, so games in play were labelled `pregame`. The builder now overwrites it with the Odds API start (`start_source`), but a leg whose game is missing from that feed still keeps the Kalshi time and the `pregame` label. Stage C2 never trusts the label: it needs a tracker start or an `odds_api_commence` start, and blocks the row otherwise.
- The first stage C2 text stopped with a jq error on a pool row whose `start` is null. The saved file is guarded; the Dec 27 file was built before the guard and has no null start. The guarded text was re-run on the Dec 27 inputs and its output is byte-identical to the saved shadow file (`cmp`), and the 17-row fixture output is byte-identical before and after. Two null-start cases pass on the guarded text. Details in `tests/v2_results.json` and `tests/v2_nullstart_results.json`.
- Stage C2 hardcodes the as-of time, month 12 in `slate_date` and the Pacific standard offset. The Python port takes the as-of as an argument and reads the month from the ticker.
- A row blocked for its start time keeps `quote_class` TIGHT and so keeps a `rung_rank`. Filter on `kalshi_parlay_ok`, not on the class.
- The `twin` object carries the twin's quote, not its blocks. Read the twin's own row before using it.
- Placements after the start exist on most dates in `S213/plc_q.jsonl` (95 legs on Dec 26), so a ticket placed in play is not by itself an error; this layer has no calibration evidence for in-play quotes and fails them.
- Cluster Protected YES legs on the game. The band offset's advantage over the ask is z −3.6 clustered on 5 dates and z −1.6 clustered on 33 games.
- Holdout: results for games dated Dec 27 2026 or later stay unopened. The v2 shadow file, series table and pick lists are forecasts only.
- Runner: one program per call, no `cd`, absolute paths, nothing over about 9,000 characters, no apostrophes or `#` inside the jq text.

## Second pass (Dec 27, 2:55 to 3:25 PM PT)

A second run of the brief re-ran the saved programs and checked what the first run left open. `python3` was refused again, so everything below ran as inline `jq`. Outputs are in `verify/`.

**Reproduction**

| Program | Compared with | Result |
|---|---|---|
| `stage_a2_pool_rows.jq` | `pool_dec27_0805.jsonl` | byte-identical (`cmp`) |
| `stage_c2_build_v2.jq` piped into `stage_c3_evidence_tier.jq`, first-run text and corrected text | `shadow_series_tight_v2_2026-12-27.jsonl` | byte-identical with both texts |
| `summary_v2.jq`, `series_table_v2.jq`, `stage_d2_picks_v2.jq` | `res_v2_summary.json`, `series_table_v2_2026-12-27.json`, `picks_shadow_v2_2026-12-27.json` | byte-identical |
| `bt_asof_join_classify.jq` | `asof_panel_cls.jsonl` | byte-identical |
| `bt_buildtime_replay.jq`, `bt_prot_twin_graded.jq`, `bt_prot_twin_wf.jq` | `res_buildtime_replay.json`, `res_prot_twin_graded.json`, `res_prot_twin_wf.json` | byte-identical |
| `bt_buildtime_class.jq`, `bt_placed_bidask_class.jq`, `audit_pool_phase_dec26.jq`, the two agreement passes | the golden values above | same values |
| Fixture checker | `tests/v2_expected.json` | 17 rows, 241 field checks, 17 pass |
| `audit_pool_start_source.jq` over every Dec 27 snapshot | | 28 snapshots, 8:05 AM to 2:51 PM PT; every unverified pre-game leg is in a Dec 28 game |

Not re-run: `audit_pool_start_vs_tracker.jq` and `audit_pool_dec26_extract.jq`.

**Defects fixed in `stage_c2_build_v2.jq`.** Cases and before-and-after results are in `tests/v2_rank_results.json`.

- Rung ranks were sorted on `[0 - p_use, ticker]`. The Protected band offset steps from 4.6c to 6.8c at a 90c ask, so `p_use` is not monotone along a Protected YES ladder and the riskier rung could take rank 1. The sort key is now `[0 - mid, ticker]`.
- With no tight row, `add` over an empty list gave null and `from_entries` stopped with "Cannot iterate over null". The rank table now uses `(add // [])`.

Neither changes the Dec 27 file: every Protected ladder in that pool has one row, and `p_use` equals `mid` on every other tight row.

**Picker v2.1.** `stage_d2_picks_v2_1.jq` adds `and .is_safest_rung != false` to the candidate filter in `pick`. A capped safest rung then blocks the player, and a tighter rung can never take the slot.

```
jq -s -c '<stage_c2_build_v2.jq>' S/tests/v2_rank_fixture_in.jsonl | jq -c '<stage_c3_evidence_tier.jq>' > S/tests/v2_rank_fixture_out.jsonl
jq -s -c '<stage_d2_picks_v2_1.jq>' S/shadow_series_tight_v2_2026-12-27.jsonl > S/verify/picks_safest_filter.json
```

**Golden values added**

| Check | Value |
|---|---|
| Rank fixture | 8+ rung at 0.89/0.86: mid 0.875, `p_use` 0.844, rank 2. 6+ rung at 0.91/0.88: mid 0.895, `p_use` 0.842, rank 1, safest |
| Pickers on the rank fixture | saved picker takes the 8+ rung; v2.1 takes the 6+ rung; v2.1 with `at_cap` on the 6+ rung takes nothing |
| Slate with one out-of-band row | builds; `rung_rank`, `ladder_rungs`, `is_safest_rung` all null |
| v2.1 picker on the Dec 27 file | same legs and products as the saved lists; `n_skipped` 0, 0, 0, 6, 0 against 0, 1, 1, 6, 1 |
| v2.1 picker on the 17-row fixture | same legs as `tests/v2_fixture_picks.json` in all five lists |
| Protected ladders in the Dec 27 pool | 465 ladders, 465 rows; 334 tight, each alone on its ladder |
| Tight rows where `p_use` differs from `mid` | 312, all Protected YES under 96c |
| Tight ladders with two or more rungs | tracker 89 (88 with two, 1 with three); lines 24 with two; Protected none |
| Rows with `is_safest_rung` true and `kalshi_parlay_ok` false | 278 = 274 `yes_prop_use_prot_twin` + 1 `yes_prop_no_prot_series` + 3 `start_time_unverified` |
| Dec 26 evening placement times (combo ledger and `data/real_bets`) | 6:36, 6:43, 6:50 (three), 8:08 (three), 8:15 and 9:09 PM PT; none between 6:51 and 8:07 PM |
| Late-wave tickets at 8:08 to 8:15 PM PT Dec 26 | four tickets of 25, 16, 15 and 21 legs, all in MEMLAC, UTALA, VANCGY and VGKSJ; none in DETCHI or PHXDAL |

**Placer trace.** `research/live_snipe/fast_parlay_placer.py` (1,116 lines at 3:05 PM PT): `phase` is read only by `count_live_games` (lines 514 to 525); line 925 uses that count to switch late-slate mode, which caps the legs per rung (lines 927 and 528 to 536). A keyword search of the file found no start-time test. The pre-bet audit it calls at line 713 was not read. `research/live_snipe/prewarm_pool.py` was still 1,290 lines, with the start and phase logic at lines 253, 266 and 1163 to 1167.

**Python.** `cla303_series_tight_v2.py` and its test file were read in full against the `jq` (no logic difference found), then changed to follow the two fixes, with four new tests in `RankAndPickerFix`. Still not executed.
