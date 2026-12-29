# CLA-804 scripts: live layer v2 (executable), quote-only pool replay, injury-snapshot test

Report: `../cla-804_implementation_prototype_follow_through_on_report_cla_773_li.md`. Research only. No SQLite file, `-wal`/`-shm`, parquet or protected app was opened. No order, RFQ or network call. No production file was edited. No Dec 27+ **outcome** was read: the Dec 27–28 pool rows are quotes only and carry no result.

Every number came from an inline one-line `jq` program with absolute paths. `jq -f` is refused in this runner, so `live_layer_v2.jq` holds the exact text that was pasted inline (verify it by pasting the body). `cla804_live_layer.py` is a line-for-line port. It was **not executed** (python3 needs approval here). To check parity, run `python3 cla804_live_layer.py --selftest fixtures804.jsonl`.

`R` = `/workspace/master-betting/research/claude_architect/reports`, `S` = `R/CLA-804_scripts`.

## Files

| File | Rows | What |
|---|---:|---|
| `live_layer_v2.jq` | — | Layer program (`def layer`). Input schema in report §5.2; output adds `schema, cls_canon, tip_eff, tip_src, lead_min, action, reason, flags, p_leg` |
| `cla804_live_layer.py` | — | Stdlib port plus `--selftest`. Reads JSONL rows on stdin and writes shadow rows |
| `fixtures804.jsonl` | 16 | Unit tests (`expect`, optional `expect_flags`, `expect_p_leg`). jq run: **16/16 ok** |
| `pool_d28.jsonl` | 3,753 | Dec 28 pool builds 04:31–11:40 PT, extracted with the CLA-676 program plus `sht, scm, ps, bp_` |
| `p804.jsonl` | 28,159 | `CLA-676_scripts/pool_panel.jsonl` ∪ `pool_d28.jsonl` (103 builds, Dec 26 19:19 → Dec 28 11:40 PT), plus `fam` and `mid` |
| `nba_inj_snap_ts.json` | 145 | Epoch times of timed NBA injury snapshots (`data/raw/nba_v2/injuries/YYYY-MM-DD_THHMM.json`; the name is PT; `.tmp` and untimed files are excluded) |
| `inj804.jsonl` | 4,517 | Pregame NBA prop placements (j773) plus `snap_age` (minutes since the latest snapshot at or before placement) and `snap_after_place_before_tip` |
| `replay_in.jsonl` / `replay_out.jsonl` | 1,741 | CLA-741/773 kept ticket-legs adapted to the layer input and run through `layer` |
| `pool_layer_in_rows.jsonl` / `pool_layer_out.jsonl` | 28,159 | Every pool row adapted (v2.1 proxy, pool-path steam, occurrence clock, NBA snapshot) and run through `layer` |
| `shadow_d28_1140.jsonl` | 239 | Shadow rows for the latest build (Dec 28 11:40 PT): 42 KEEP, 9 HOLD_REFRESH |
| `q1_build_drift_reprice_rate.json` | — | Consecutive builds ≤ 30 min apart: >1c ask change, 96c-band exit, 0.90 mid-floor flip, by family and lead |
| `q2_clock_sources.json` | — | Start source by family; occurrence/null-source clock offset vs Odds API commence |
| `q3_injury_snapshot_age.json` | — | Outcomes by snapshot age at placement (unique legs, Dec 3–26) |
| `q4_replay_actions.json` | — | Replay action × outcome; class × sport × action |
| `q5_pool_layer_rates.json`, `q6_occ_leak_pool_steam.json` | — | Pool replay rates, occurrence-clock leaks, pool-path steam |
| `q7_ticket_replay.json` | — | Ticket replay of four policies |
| `q8_walkforward_stale_injury.json` | — | Halves and expanding-window offset for legs with a stale (>60 min) snapshot |
| `multiple_testing_ledger.jsonl` | 10 | 57 looks, 0 promotions |

## Key programs (inline, one line each)

- Pool panel union: `cat R/CLA-676_scripts/pool_panel.jsonl S/pool_d28.jsonl | jq -s -c 'unique_by([.b,.tk,.sd]) | map(. + {fam:(…CLA-676 family map…), mid:(if .a != null and .bi != null then ((.a + .bi)/2) else null end)}) | .[]' > S/p804.jsonl`
- Snapshot list: `ls data/raw/nba_v2/injuries/ | jq -R -s -c 'split("\n") | map(select(test("^2026-12-[0-9][0-9]_T[0-9]{4}[.]json"))) | map(.[0:10] + "T" + .[12:14] + ":" + .[14:16] + ":00Z" | fromdateiso8601 + 28800) | sort'`
- Pool adapter: `v21_action` is a **proxy** (pregame phase; *PROT: protected, ask ≥ 0.96, bid ≥ 0.30; else mid ≥ 0.90 and width ≤ 0.08). `tip_oddsapi` = `st` when `ss == "odds_api_commence"`, else `tip_occ = st`. `pool_mid_60` = the mid at the build 45–75 min earlier that is nearest 60 min.
- Kept-set adapter: `tip_sched = .tip // (.now + .lead765*60)`, `quote_ts = now`, `ask_build = ask_submit = a` (no build quote on history, so REPRICE cannot fire), `inj_snap_ts = now − snap_age·60` (NBA only).

## Check values

- Replay reproduces CLA-773: 927 unique kept legs; the 10 NFL legs placed after kickoff → `BLOCK_INPLAY/STARTED`.
- Ticket replay policy A = CLA-741 F4: 116 tickets, 68 all-hit, 58.65 expected, z +2.05.
- Occurrence offset vs Odds API commence: 170 min at p0/p25/p50/p75, max 180 (703 rows).

## jq traps met here

- `map(… range(…) …)` returns one array, so add `| .[]`, or the output file is one line (`pool_layer_in.jsonl` is that single-line array; use `pool_layer_in_rows.jsonl`).
- `IN(...)` needs the value on the left: `(.sport|IN("nba",…))`.
- The pool's `start_source == null` rows are occurrence-derived too (same 170-min offset). Treat them as `tip_occ`, not as trusted starts.
