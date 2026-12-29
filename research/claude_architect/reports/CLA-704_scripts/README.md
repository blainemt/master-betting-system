# CLA-704 scripts: start verification, in-play anchor floor, miss tags (pass 2 on CLA-671)

**What ran:** only `jq`. `python3` was refused in this session. The jq gate `gate704.jq` is the executed reference. `cla704_inplay_start_anchor.py` is a line-by-line Python port, and `test_cla704_inplay_start_anchor.py` asserts that the port matches the jq outputs. **The Python files were not executed.** Run:

```
python3 -m unittest discover -s /workspace/master-betting/research/claude_architect/reports/CLA-704_scripts -p "test_cla704*.py"
```

**Data rules.** No SQLite database, no `-wal`/`-shm` file and no parquet was opened. Outcomes are read only for Dec 1–26. The pool snapshots for Dec 27 and Dec 28 were read for prices, phase and start times only; no Dec 27+ result was read.

| File | Rows | What |
|---|---|---|
| `u704.jsonl` | 4,564 | `CLA-671_scripts/panel671.jsonl`: non-NCAAB (`sp != "cbb"`), one row per `src` and `ticker:side` at earliest placement (max lead). Reproduces CLA-671 A4: n 180, 20 games, −0.0599 vs ask, −0.0086 vs anchor |
| `poolsnap704.jsonl` | 24,577 | One row per leg per pool build, from the 88 `data/prewarm_pool/pool_2026*.json` snapshots (Dec 26 19:19 → Dec 28 04:31 PT). Fields: `gu` (build epoch, UTC), `tk`, `s`, `sp`, `gk`, `kind`, `prot`, `ph`, `su` (start epoch), `ss` (start_source), `a`, `b` |
| `poolgate704.jsonl` | 24,577 | As-of gate replay: `g0` (live_ticket at build time), `g15` (live_ticket at build + 15 min), `sh15` (shadow at +15 min), plus CLA-671-style `ip671_0/15` (in play from stamped `start_utc`) |
| `fixtures704.jsonl` | 18 | Unit-test inputs |
| `fixtures704_expected.jsonl` | 18 | jq gate outputs for the fixtures (the parity target for the Python test) |
| `gate704.jq` | — | Gate program; paste the body inline (`jq -f` is refused in the runner) |
| `cla704_inplay_start_anchor.py` | — | Python port: `gate704`, `asof_pool_inputs`, `trailing_h`, `to_shadow_row` |
| `test_cla704_inplay_start_anchor.py` | — | 13 tests: an 18-case parity test plus rule checks |
| `multiple_testing_ledger.jsonl` | 12 | Looks counted for this brief |

## Builds (commands as run; R = `/workspace/master-betting/research/claude_architect/reports`)

1. **u704**: `jq -s -c '[.[] | select(.sp != "cbb" and .lead != null)] | group_by(.src + "|" + .m + ":" + .s) | map(max_by(.lead)) | .[] | {src, d, tk, m, s, sp, ser, g, a, hit, lead, prot, kg, posted, nl, pm_pre, pm_age_min, pm_src, mnow}' R/CLA-671_scripts/panel671.jsonl > u704.jsonl`
2. **poolsnap704**: `cat data/prewarm_pool/pool_2026*.json | jq -c '.generated_pt as $g | ($g[0:19] + "Z" | fromdateiso8601) as $gl | ($g[19:22] | tonumber) as $off | ($gl - $off*3600) as $gu | .legs[] | {gen: $g, gu: $gu, tk: (.ticker // .market_ticker), s: (.side // "yes"), sp: .sport, ser: .series, gk: .game_key, kind, prot: .protected, ph: .phase, st: .start_utc, su: (if .start_utc then (.start_utc[0:19] + "Z" | fromdateiso8601) else null end), ss: .start_source, a: .side_ask, b: .side_bid, ps: .prob_source, sharp: (.sharp_p != null)}'`
3. **poolgate704**: the body of `gate704.jq` (with a reduced output object), followed by a `group_by(.gu) | reduce` that keeps `OC` (the earliest Odds API commence per game seen so far) and `AN` (the last pre-commence mid per leg from earlier builds). The full program is in the CLA-704 report, §6.2.

## Check values
- `fixtures704_expected.jsonl`: these case → reason pairs are asserted in the tests:
  - T05 → START_UNVERIFIED
  - T06 → PREGAME_ONLY
  - T08 → PREGAME_ONLY
  - T10 → BELOW_FLOOR (p_floor 0.84, chase 9)
  - T13 → PASS (p_floor 0.905)
  - T15 → PASS (p_floor 0.915)
  - T16 → BELOW_FLOOR
  - T18 → PASS (shift 3.0 h)
- `poolgate704` `g0` reasons:
  - PASS 15,581
  - BELOW_FLOOR 5,834
  - PREGAME_ONLY 2,551
  - START_UNVERIFIED 611
- Rows that the CLA-671 rule would pass as pregame but that were in play: 180. Excluding the 58 rows at minute 0, that leaves 122 rows (70 legs, 15 games), 19–172 min in.
