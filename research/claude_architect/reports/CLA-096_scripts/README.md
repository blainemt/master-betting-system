# CLA-096 scripts: notes for whoever reuses them

Written 2026-12-26 (second pass). The report is `../cla-096_reddit_alpha_catalog_testable_signals_for_the_6_core_sports.md`; section 11 lists each script and section 12 the verification log.

## Running

- From the repo root: `python3 research/claude_architect/reports/CLA-096_scripts/<script>.py`. Each script reads only CSV, JSON, JSONL or parquet files and prints JSON; the `bt_*` scripts also save `out_*.json` here.
- `bt_mlb_ump.py`, `peek_ump_parquet.py` and `peek_ump_parquet2.py` need pyarrow, which imports only when Python is run without `-I`.
- Python was allowed in the serial runner (prompt "frontier Chief Quant & Pre-Live Auditor"). The parallel runner has refused it in other briefs.

## Data that turned out to be readable

`research/freebuff_runs/fbq529_work/` (zstd parquet, read with pyarrow):

| File | Holds |
|---|---|
| `games_2023..2026.parquet` | One row per MLB game with the plate umpire (`hp_ump_id`) and scores |
| `box_starters_2023..2026.parquet` | Starter lines: strikeouts, walks, batters faced |
| `kalshi_k_quotes.parquet`, `kalshi_k_meta_mapped.parquet` | 2026 Kalshi strikeout quotes with results |

Earlier briefs (CLA-095, CLA-121) and the first draft of this one recorded the umpire history as unreadable. It is readable here.

## Results worth not re-deriving

- MLB outcome-level umpire index (6,878 games, 2024–2026): predicts walks (z 4.1) and runs against the close (−0.39 per unit, z −2.5, shuffled-umpire p 0.007, probably overstated). About +1 point on strikeout floors between extreme thirds (not significant), zero on NO ceilings, strikeout slope zero in 2026. Year-over-year r is 0.09 to 0.18, so box-score outcomes need a shrink constant of 230 to 390 games, not the 9 that suits pitch-level metrics.
- NFL observed wind of 10+ mph: NO Over close+17.5 runs +4.4 points, week-clustered z 3.4, and holds under closing-total, cold and outdoor-only controls.
- NBA YES floors on points and assists asked at 0.90–0.96: 88.1% hit against a 92.1% ask (336 legs, 102 games). z −3.2 by date, −1.9 by game. Not a wide-quote effect.
- NHL: a 2-minute ice-time jump adds nothing beyond the production pmf. That pmf under-predicts P(1+ point) by 2.6 points. No per-skater power-play time is on disk.

## Traps met here

- The first version of `bt_mlb_ump.py` used an uncentred umpire index (mean −0.19). Its Poisson Brier gains (z 3.3) were a level correction and vanished after centring on the as-of league mean. Check the index mean first.
- Cluster leg tests by game as well as by date; rungs on one player-game share an outcome.
- Run `verify_claims.py` before citing a thread id: two ids in the first draft did not contain the claim attributed to them.
- This note sits here because the runner's write guard allows writes only under `research/claude_architect/reports/`; the session memory folder could not be updated.
