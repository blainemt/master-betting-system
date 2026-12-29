# CLA-805 scripts: implementation prototype, follow-through on CLA-769 (pass 3)

Claude Architect worker 7, 2026-12-28, 11:46 AM to about 12:20 PM PT. Research, spec and shadow prototype only.

- No SQLite database, `-wal`/`-shm`, parquet or protected app was opened. There was no network call, order or RFQ. No production file was edited, no daemon was touched and no git command was run.
- **Holdout:** every graded row comes from `CLA-781_scripts/g781.jsonl` (games dated Dec 3–26) or `CLA-769_scripts/p9_model_join.jsonl` (Dec 3–26). The Dec 28 files (`d28_*`) hold **quotes only**: tracker rows and pool snapshots, with no result joined. No Dec 27+ outcome was read.
- `python3` needed approval in this runner and was not run. Every number comes from inline single-line `jq`. `cla805_live_steam_audit.py` and its 12 tests are **unexecuted**. Its gate logic was replayed in jq on fixtures F1–F8, and all 8 match (`jq_replay_fixtures.jsonl`).

Paths: `G` = `research/claude_architect/reports/CLA-781_scripts/g781.jsonl`, `S` = this directory, `P9` = `research/claude_architect/reports/CLA-769_scripts/p9_model_join.jsonl`, `POOL` = `data/prewarm_pool/`. Use absolute paths when pasting.

## Files

| File | What |
|---|---|
| `cla805_live_steam_audit.py` | Shadow layer `cla805.live_steam_audit.v1`: features, strict mirror, actions, Dabble order, post-mortem `selection_alarm` (unexecuted) |
| `test_cla805_live_steam_audit.py` | 12 unit tests (unexecuted; F1–F8 replayed in jq) |
| `fixtures805.jsonl`, `jq_replay_fixtures.jsonl` | Fixtures and jq replay output (8/8 `pass: true`) |
| `u1_universe_grid.json` | Universe: steam (AGAINST ≤ −2c / FLAT / WITH ≥ +2c) × model gap (M5 ≥ +5c / NEAR / L5 ≤ −5c), core (NBA+NHL) vs NCAAB |
| `u2_cell_robust.json` | S769-1 universe cell by class, half, threshold grid (core and all sports), raw model age |
| `u3_model_age.json` | Same, with the corrected model age (+480 min UTC offset; see trap below) |
| `u4_rank_topk.json` | Per-date top-K (20, 50) by production blend vs `min(model, mid)` vs mid, core, mid ≥ 0.80 |
| `u5_brier_wf_weight.json` | Brier of mid, model, min, average; walk-forward learned weight `p = mid + w(model − mid)` |
| `u6_placed_vs_universe.json` | The 30 placed S769-1 legs located in the universe; universe cell placed vs not placed |
| `u7_rank_k_sweep.json` | K ∈ {10, 30, 40, 50, 75, 100} sweep with halves |
| `d28_tracker_quotes.jsonl` | 3,218 Dec 28 tracker quote rows `{l,t,a,b,mp}`, **no results** |
| `d28_shadow_inputs.json`, `d28_shadow_rows.jsonl` | Today's 11:40:44 AM PT pool (239 legs) vs the 10:05:57 snapshot; schema rows, `y: null` |
| `multiple_testing_ledger.jsonl` | 94 cells in 7 families; 268 cumulative in the lineage; 0 survivors |

## Traps found

- **Model-age clock offset.** In `g781`, `t1` is Pacific wall clock read as UTC, but `mg1` (`model_generated`) is true UTC. `t1 − mg1` is therefore 480 minutes too small, which is why the raw p50 is −453 min. Add 480. The corrected model age is p10 8 min, p50 27 min, p90 1,271 min.
- **The tracker cannot see the pool.** Dec 28 tracker tickers are standard NBA props (`KXNBAPTS/REB/AST/3PT`), NHL points and NCAAB. The pool uses `*PROT` series and NBA/NHL/NFL/NCAAF team markets, so a direct join finds 0 of 239 legs. The standard twin (`sub("PROT-";"-")`) joins 101 of 148 `*PROT` legs. The pool-snapshot screen covers 223 of 239.
- `jq` `sort_by(0 - .x)` is used for descending sorts. Ties keep input order, which follows the g781 file order.

## Programs (as run; one line each)

Shared definitions used by U1, U2, U3 and U6 (paste them in front):
```
def dt: (group_by(.d)|map(map(.y - .m)|add)) as $a | ($a|length) as $k | ($a|add/$k) as $mu | (if $k > 1 then (($a|map((. - $mu)*(. - $mu))|add)/($k - 1)) else 0 end) as $var | (if $var > 0 then ($mu/(($var/$k)|sqrt)*100|round/100) else null end); def cell: (length) as $n | if $n == 0 then {n:0} else (map(.y - .m)|add) as $s | (group_by(.g)|map(map(.y - .m)|add)|map(. * .)|add) as $v | {n:$n, g:(map(.g)|unique|length), dd:(map(.d)|unique|length), hit:((map(.y)|add)/$n*1000|round/10), mid:((map(.m)|add)/$n*1000|round/10), gap:($s/$n*1000|round/10), z:(if $v > 0 then ($s/($v|sqrt)*100|round/100) else null end), dt:dt} end;
```

Universe filter, used everywhere:
```
map(select(.m != null and .b1 >= 0.30 and .w <= 8 and .m >= 0.70 and .st != null and .mp1 != null)) | map(. + {sc: (.st*100|round), gp: ((.mp1 - .m)*1000|round), grp: (if .s == "ncaab" then "ncaab" else "core" end)})
```
The steam window in g781 is the mid at `q1` (last quote at or before tip − 30 min) minus the mid at `q0` (last quote 60+ min before `q1`; median gap 120 min, p10 60, p90 307). The model is `mp1`, the production `model_p` on the `q1` row.

- **U1:** `jq -s -c '<defs> <filter> | map(. + {sb: (if .sc <= -2 then "AGAINST" elif .sc >= 2 then "WITH" else "FLAT" end), gb: (if .gp >= 50 then "M5" elif .gp <= -50 then "L5" else "NEAR" end)}) | group_by(.grp)|map({grp: .[0].grp, cells: (group_by(.sb + "|" + .gb)|map({k: (.[0].sb + "|" + .[0].gb)} + cell))})' G > S/u1_universe_grid.json`
- **U2/U3:** same filter, then `map(select(.sc <= -2 and .gp >= 50))` grouped by `.grp + "|" + .s + "|" + .cls`, by half (`d` day ≤ 14), by the threshold pairs `[[1,50],[2,0],[2,30],[2,50],[2,80],[3,50],[4,50],[2,100]]`, and by model age `((t1 − mg1)/60) + 480` in buckets ≤ 60, 61–360 and > 360 min.
- **U4/U7:** `jq -s -c 'map(select(.m != null and .b1 >= 0.30 and .w <= 8 and .m >= 0.80 and .mp1 != null and .s != "ncaab")) | map(. + {sb: (0.5*.mp1 + 0.5*.a1), smin: ([.mp1, .m]|min)}) | group_by(.d) | map(select(length >= 60))`. Then, per date, sort by `0 - .sb`, `0 - .smin` and `0 - .m`, take `.[0:K]`, and sum `y` and `m`. The paired t is taken over dates.
- **U5:** mid, model, min and average Brier per group. Walk-forward: for each date i ≥ 3, pick w in {−0.5, −0.4, …, 0.5} minimising Brier of `clip(m + w(mp1 − m), 0.01, 0.995)` on dates before i, then score date i. The paired t is taken over per-date per-leg ΔBrier against the mid.
- **U6:** `cat P9 G | jq -n -c 'reduce inputs as $r ({P:{}, U:[]}; if ($r|has("leg")) then .P[$r.leg] = $r else .U += [$r] end) | …'`. This keys the placed legs on `leg` and the universe rows on `l`. `pS` marks a placed leg as S769-1 by its own placement-time `sc`/`mp`/`p`.
- **D28 inputs:** `grep -h "26DEC28" research/forward_tracker/log.jsonl | jq -c 'select(.leg != null and .ask != null and .bid != null) | {l: .leg, t: .logged_at[0:19], a: .ask, b: .bid, mp: .model_p}' > S/d28_tracker_quotes.jsonl`. This takes quotes only; `results.jsonl` was not read.
- **D28 shadow rows:** `cat POOL/pool_20261228T1005.json POOL/latest_pool.json S/d28_tracker_quotes.jsonl | jq -n -c '…'`. This is the same logic as the fixture replay. The screen is the 10:05:57 snapshot (95 min before the 11:40:44 build). If the snapshot lacks the leg, the screen falls back to the standard-twin tracker quote at or before 10:05:57.
- **Fixture replay:** `jq -c '<cents and valid-mid defs> … | . + {pass: (.got == $f.expect)}' S/fixtures805.jsonl`. The replay covers `act`, `shadow`, `steam_c`, `steam_source` and `s769_1`. The informational flags `STEAM_NOT_EVALUATED` and `BEST_P_ABOVE_MID_5C` are only in the D28 program.

Cents rounding (CLA-718 float trap): `def c: if . >= 0 then ((. * 100 + 0.5)|floor) else (0 - (((0 - .) * 100 + 0.5)|floor)) end;`
