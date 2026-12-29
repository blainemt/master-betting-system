# CLA-808 scripts: G766 v2 prototype (pass 3 on CLA-766)

Claude Architect Worker 8, 2026-12-28 11:58–12:35 PT. Research only. Inline `jq` with absolute paths (python3 refused in this runner, so the Python port and tests are **not executed**). No SQLite database, `-wal`/`-shm`, parquet or protected app opened; no network call, order, RFQ, production edit, daemon action or git state change. Graded outcomes are Dec 26 or earlier. Dec 27–28 rows are **quotes and pool metadata only** (no results read).

## Files

| File | Rows | What it is |
|---|---:|---|
| `pool_twin_presence.jsonl` | 105 | One row per prewarm pool build (Dec 26 19:19 → Dec 28 11:55): `*PROT` YES legs, how many have their standard twin inside the same pool (always 0), standard kinds present. |
| `twin_patterns_d2728.txt` | 834 | grep `-F -f` patterns for the standard twins of every `*PROT` YES leg in the Dec 27–28 pools. |
| `twin_path_d2728.jsonl` | 1,828 | Forward-tracker YES quotes for those twins (Dec 27: 329 tickers, 12 hourly stamps 06:08–17:11; Dec 28: 104 tickers, 6 stamps 06:21–11:11). Fields `tk,t,tip,a,b,g,ms`. |
| `cand_d2728.jsonl` | 17,194 | **Adapter A output**: normalised candidate rows (pool leg × build) in the stage input schema (see `g766v2.py` docstring). Twin = last tracker quote at or before build; `inj_ts` = latest ESPN NBA injury snapshot at or before build (NFL: none on disk → null). |
| `stage_g766v2.jq` | — | **The stage** (executed inline; body pasted verbatim). One input row → one `cla808.g766.v2` row. |
| `shadow_g766v2_d2728.jsonl` | 17,194 | Stage output on `cand_d2728.jsonl`. |
| `p1_shadow_summary_d2728.json` | 2 | Per-slate unique-leg summary (last pregame build per leg): verdicts, reasons, shadow flags, premium decomposition quantiles, twin and injury ages. |
| `prot_unique_graded.json` | 972 | Unique graded `*PROT` YES legs, ticker dates Dec 1–26, from `leg_grades` rows: `o` ∈ {hit, miss, s(=scalar)}, mean ask across copies, `ev` expiration text. |
| `scalar_tickets.jsonl` | 97 | Tickets (all legs dated Dec 1–26) containing a `scalar`-settled leg; all 97 lost on other misses. |
| `scalar_legs_asof.jsonl` | 16 | The 16 scalar `*PROT` YES legs joined to fill copies and CLA-766 twin path (no twin quotes for any). |
| `p2_prot_calibration_dec1_26.json`, `p2b_prot_calibration_ex_cancel.json` | — | `*PROT` YES calibration vs ask under three scalar conventions (dropped / twin view = 0 / EV view = ask), game-clustered t; p2b drops the 4 Cancelled legs. |
| `fixtures_cand.jsonl`, `fixtures_expected.jsonl` | 13 | Stage fixtures (every verdict path, Protas trap, future-stamp trap) and the executed jq outputs. |
| `g766v2.py`, `test_g766v2.py` | — | Pure-Python port and unittest (parity with `fixtures_expected.jsonl` + 14 rule tests). **Unexecuted.** |
| `multiple_testing_ledger.jsonl` | 4 | Looks this pass (15). |

## Programs (verbatim bodies, run inline)

**Pool twin presence**: `cat data/prewarm_pool/pool_2026*.json data/prewarm_pool/latest_pool.json | jq -c '(.legs // []) as $L | (reduce $L[] as $x ({}; .[($x.market_ticker // $x.ticker)] = 1)) as $S | [$L[]|select(((.series//"")|test("PROT")) and .side=="yes")] as $P | {g:.generated_pt, n:($L|length), prot:($P|length), twin_in_pool:([$P[]|(.market_ticker|split("-")) as $p | ([$p[0]|sub("PROT";"")] + $p[1:]|join("-")) | select($S[.]!=null)]|length), dd:((.dropped_detail//[])|length), std:(...)}'`

**Twin path**: `grep -h -F -f CLA-808_scripts/twin_patterns_d2728.txt research/forward_tracker/log.jsonl | jq -c 'select(.side=="yes" and .ask != null) | {tk:.ticker, t:(.logged_at[0:19]), tip:((.tip//"")[0:19]), a:.ask, b:.bid, g:.game_id, ms:.model_p}'`

**Adapter A** (pool + tracker → candidates): `cat twin_path_d2728.jsonl pool_20261227*.json pool_20261228*.json | jq -c -n 'def e(s): (s|tostring|.[0:19]+"Z"|fromdateiso8601); ([...injury snapshot PT stamps...]|map(e(.)+28800)) as $IS | reduce inputs as $r ({Q:{},C:[]}; if ($r|has("tk")) then .Q[$r.tk] += [{t:(e($r.t)+28800), a:$r.a, b:$r.b}] else . as $s | (e($r.generated_pt)+28800) as $now | ([$IS[]|select(. <= $now)]|last) as $injts | .C += [ $r.legs[]? | select(((.series//"")|test("PROT")) and .side=="yes") | ... | {stage:"B", build, now, leg, sport, series, player, rung, side, ask:.side_ask, bid:.side_bid, start, start_src:.start_source, phase, inj_label:.injury_status, inj_ts:(if .sport=="NBA" then $injts else null end), inj_changed:false, model_gen, model_p, twin_tk, twin_src:"tracker", twin:$tq} ] end) | .C[]'` (full body in the report, Appendix A). Snapshot stamps used: Dec 26 19:33; Dec 27 00:01, 11:16, 13:45, 14:45, 15:45, 16:15, 16:45 PT (`data/raw/nba_v2/injuries/`, file names = write times; `2026-12-28_T0001.json` was written Dec 27 00:01 and is the Dec 28 slate file).

**Time handling**: pool `generated_pt` and tracker `logged_at` are PT wall clock with `-08:00`; parsed as naive `Z` then +28,800 s → UTC epoch. `start_utc` and `model_generated` are UTC.

**Stage**: `stage_g766v2.jq` pasted inline over the candidate file. Fixtures: same body wrapped as `.fx as $fx | ( <body> ) | {fx:$fx} + .`.

## Defects found and fixed during the pass

1. **Injury look-ahead in adapter v1**: every build was stamped with the last snapshot (Dec 27 16:45 PT), so Dec 27 morning builds saw a future stamp, `inj_age_s` went negative and passed `≤ 1800`. Fixed in both places: adapter uses the last snapshot at or before the build, and the stage treats a negative age as `INJ_SOURCE_STALE` (fixture F08). Dec 27 PASS count moved 47 → 34.
2. **jq negative zero**: `excess_premium_c` prints `-0`; the Python test compares numerically.
3. **Python `round` is banker's rounding**; `p_ev` in the port uses `round()` and can differ from jq in the 4th decimal at exact halves. `p_ev` is shadow-only and not asserted.
4. Row count 17,049 → 17,194 between the two adapter runs because a new pool build (Dec 28 ~12:05) landed mid-run.
