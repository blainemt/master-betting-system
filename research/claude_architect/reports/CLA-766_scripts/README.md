# CLA-766 scripts and extracts

Claude Architect, 2026-12-28. Research only. Inline `jq` with absolute paths; no SQLite database, `-wal`/`-shm`, parquet or protected app opened; no network call, order, RFQ, production edit, daemon action or git state change. Graded outcomes are dated 2026-12-26 or earlier (outcomes come from CLA-739's `placed_ticket_legs.jsonl`). Dec 27–28 rows were read for **metadata only** (model-file age and injury label at placement), never for results.

| File | Rows | What it is |
|---|---:|---|
| `fill_legs.jsonl` | all placed fill legs, slate ≤ Dec 26 | One row per leg of every `placed == true` fill row in `data/real_kalshi_combos.jsonl` (non-`leg_grades` rows). Fields: `t` combo ticker, `lab` ticket label, `ts` placement time (PT, first 19 chars of `ts_pt`), `d` slate date, `pl` placer, `mt`, `side`, `prot` (first ticker segment contains PROT), `sa`/`sb` side ask/bid at placement, `inj`, `ph`, `st`, `mp`, `kind`. |
| `twin_path.jsonl` | 2,638 | Every forward-tracker YES quote (pre- and post-tip) for the 974 standard twins in `CLA-739_scripts/twin_patterns.txt`. Fields `tk,t,tip,a,b,g`. Tracker stamps are hourly (see report §4). |
| `prot_asof_copies.jsonl` | 1,750 | Placed `*PROT` YES ticket-leg copies joined to the twin quote **at or before the placement second** (`aa,ab,age_min`), the next twin quote after placement (`na,nb,nlag`), the last pre-tip twin quote (`pa,pb,pt1`), tip, `lead_min` (tip − placement), `inplay`, outcome `y`. |
| `prot_asof_legs.jsonl` | 582 | Unique legs. Uses the first copy (by placement time) that has an as-of twin quote; `has_asof` false otherwise. `sa` = mean ask across copies; `am_c`, `lm_c`, `aw_c` = as-of mid, last pre-tip mid, as-of width in **integer cents** (CLA-718 float trap). |
| `prot_asof_moves.jsonl` | 296 | `has_asof` legs plus `pre_mv` (as-of mid − twin mid ≥ 60 min earlier) and `post_mv` (last pre-tip mid − as-of mid, pregame placements only), integer cents. |
| `q1_asof_cells.jsonl` | 23 | Output of the main cell program (report §2). |
| `multiple_testing_ledger.jsonl` | 6 | Looks per family (51 total). |

Game-clustered statistic (cluster = Kalshi event token `ev`):
```
def cl(f): length as $n | if $n < 2 then {n:$n} else (map(f)|add/$n) as $m | (group_by(.ev) | map(map(f - $m)|add) | map(.*.)|add|sqrt/$n) as $se | {pp:($m*1000|round/10), t:(if $se>0 then ($m/$se*100|round/100) else null end)} end;
```

Time handling: placement `ts_pt` and tracker `logged_at`/`tip` are all Pacific wall-clock strings; both are parsed as naive `...Z` with `fromdateiso8601`, so differences are exact and no `%z` parsing is involved. Dec 25 `ts_pt` values with a space and a trailing ` PT` are normalised with `sub(" ";"T")` and truncated to 19 characters.
