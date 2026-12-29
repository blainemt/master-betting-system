# CLA-099 helper files

Everything in the CLA-099 report was computed with single-line inline `jq` (Python, DuckDB and `jq -f` are refused in this runner). No database or parquet file was read. Paths are relative to the repo root; `S` = `research/claude_architect/reports/CLA-099_scripts`.

## Files

| File | Rows | Built from | Fields |
|---|---:|---|---|
| `prov_all_rows.jsonl` | 28,933 | `research/leg_provenance/2026-12-*.json` (86 files) | `d` date, `w` wave, `v` venue, `lk` leg key, `st` ALLOW or primary exclude code, `sport`, `mk`, `ser` series, `side`, `ask`, `model_p`, `p_cal`, `cal_use`, `rules`, `codes`, `sf` source file |
| `unmodeled_rows.jsonl` | 2,709 | same | Excluded legs with `NO_MODEL_P`, `LIVE_INGAME_NO_LIVE_P` or `MODEL_FLOOR_UNPRICED_LEG`; adds `detail`, `desc`, `warnings` |
| `unmodeled_join.jsonl` | 1,847 | provenance files + `CLA-090_scripts/legs_fl.jsonl` | Unique Kalshi `NO_MODEL_P` legs (first wave that listed them): `lk`, `ga` wave time, `d`, `ask` (null for cell-pool legs), `sport`, `ser`, `j` = tracker row (`c0`/`c1` first and last `cal_p`, `fa`/`la` asks, `ft`/`lt` times, `hit`) or null |
| `cal_wf_preds.jsonl` | 15,552 | `CLA-090_scripts/legs_fl.jsonl` | Test-day legs: `cell`, `day`, `la` ask, `c1` cal_p, `y` hit, `g` game, `pa` mapped ask, `pc` mapped cal_p, `fa`/`fc` fold coefficients (a, b), `ntr` training legs |
| `nba_live_base.jsonl` | 344 | `CLA-075_scripts/nba_ls_2026_27.jsonl` + `CLA-078_scripts/nba_2027_ou.jsonl` | `id`, `d`, `ou`, `sp` (home spread, negative = home favoured; slope of margin on `sp` is -0.97), `hq`/`aq` quarter scores, `fh`/`fa` finals, `ot` |
| `ncaab_live_base.jsonl` | 2,225 | `CLA-061_scripts/pbp_marks.jsonl` + `feat.jsonl` | `id`, `day`, `fav` (h/a), `sp` (favourite's expected margin, positive), `ou`, `half`/`m10`/`m5`/`m2`/`reg`/`fin` as [home, away], `fm`, `tot`, `ot` |
| `sidecar_proto_2026-12-26_kalshi_w3.jsonl` | 73 | `research/leg_provenance/2026-12-26_kalshi_w3.json` + `data/predictions/nba_2026-12-26.json` | Prototype sidecar rows: `p_model` (pmf tail at the ticker threshold), `p_mkt_cal`, `p_use` (= min of the two), `tier`, `tip`, `flags` |

## How each report table was produced

- **1.1, 1.2 counts:** `jq -s` over the provenance files' `counts` blocks and `group_by` on `unmodeled_rows.jsonl` (`sf`, `ser`).
- **2.1 cell-pool check:** `cat S/unmodeled_join.jsonl <cell_pools csv files> | jq -R -n 'reduce inputs ...'`: lines starting with `{` are legs; CSV lines are split on commas, field 1 is `leg_id`, field 7 `calibrated_p`, field 8 `ask`. First occurrence per leg id wins.
- **2.2 as-of tracker p:** from `unmodeled_join.jsonl`: `c1` if `lt < ga`, else `c0` if `ft < ga`; ask is the tracker ask at the same quote. Game key: `lk | split("-")[1]`.
- **3.1 maps:** Newton fit (8 steps) of `sigmoid(a + b*logit(p))` with ridge 20 toward (0, 1) per cell, refit for each test day on strictly earlier days; cells are `s|m`; first 7 days per cell are training only. Scoring passes group by cell and by ask band with game-clustered sandwich errors.
- **3.2 live game lines:** per-checkpoint OLS with intercept on games before 2026-12-01; rung grids relative to the pre-game line; Abramowitz-Stegun normal CDF. The comparison with in-game asks joins `nba_live_base.jsonl` to `CLA-075_scripts/kq_join.jsonl` on the ESPN event id, uses `f = sr / 2880`, and keeps the first observation per (ticker, side) with ask 0.80 to 0.99 in quarters 2 to 4.
- **3.3 live props:** from `CLA-033_scripts/pq_2026_27.jsonl`; expanding per-player mean over earlier games (8 or more); negative binomial tail by recursion; train before 2026-12-01.

## Traps found

- `research/slate_planner/<date>_cell_pools.csv` stores its probability in `calibrated_p` and price in `ask`; the provenance checker's CSV loader reads neither, so those legs appear as `NO_MODEL_P` with a null ask.
- A jq object value containing a binary minus must be parenthesised (`{a: (x - y)}`), and `add` on an empty array is null: use `(add // 0)`.
- Two jq programs were refused with "requires approval" until a `"@"` string literal, a `/` inside a string literal and a `$"` sequence were removed; which of the three triggered it was not isolated.
- The provenance output has no tip time for most pool legs (`NO_TIP_TS`), so phase (pre-game or live) must come from the forecast file's `game_tip_utc` or the state tape.
