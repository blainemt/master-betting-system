# CLA-044 helper files

Everything here was produced with `jq`, `cat`, `strings` and `grep` only. Python, DuckDB, Node, `gunzip` and `jq -f` were refused in the headless worker, so each program was passed to `jq` inline. The `.jq` files hold the same program text for reuse where `jq -f` is allowed.

| File | What it is | How it was made |
|---|---|---|
| `q01_extract_game.jq` | One row per final game from an ESPN summary: teams, conference, score, box score, DraftKings open/close lines | `cat data/cbb/summaries/*.json \| jq -c -f q01_extract_game.jq > games_2027.jsonl` |
| `games_2027.jsonl` | 2,757 rows, 2026-11-01 to 2026-12-23 ET (2.8 MB) | output of q01 |
| `q02_enrich.jq` | Adds de-vigged probabilities, favourite side, residuals, conference tier, rest days, as-of tempo, time-zone shift | `jq -s -c -f q02_enrich.jq games_2027.jsonl > analysis_2027.jsonl` |
| `analysis_2027.jsonl` | 2,757 rows; every table in the report is a `group_by` over this file | output of q02 |
| `kenpom_summary27.jsonl` | 365 rows parsed from `data/_guardian_paid_feeds/kenpom/2026-12-26/summary27.csv` | `jq -R` over the CSV |
| `oddsapi_ncaab_close_events.jsonl` | 373 rows: `event_id`, `commence_time`, `snapshot_ts`, `home_team`, `away_team` | `strings` over the parquet **footers** of `event_odds/sport=ncaab/kind=close/*.parquet`. No price was read: the data pages are zstd-compressed |

Nothing here reads a SQLite database or writes outside this directory. The two `.jsonl` extracts are regenerable and can be deleted.

Known gaps:

- `q02_enrich.jq` is not the place for the KenPom alias map; the 29 aliases are listed in the report's Appendix A.
- `strings` cuts a name at a non-ASCII byte, so the Odds API name for San José State appears truncated in `oddsapi_ncaab_close_events.jsonl`.
- Time-zone index by venue state is coarse (split states take the majority zone).
