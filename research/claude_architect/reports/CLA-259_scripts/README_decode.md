# CLA-259: decode of `pg_2023..2026.parquet` (zstd) with od + jq

Executed 2026-12-27, 08:14 to 08:24 PST, in the parallel runner (Python, DuckDB and `jq -f` refused). All four seasons decoded and checked.

Paths: `S` = `research/freebuff_runs/fbq529_work/sc_agg`, `D5` = `research/claude_architect/reports/CLA-255_scripts`, `D` = `research/claude_architect/reports/CLA-259_scripts` (type each in full; shell variables are refused).

## Outputs

| File | Rows | Content |
|---|---|---|
| `pg_velo_2023.jsonl` | 20,629 | one row per pitcher-game (starters and relievers) |
| `pg_velo_2024.jsonl` | 20,693 | same |
| `pg_velo_2025.jsonl` | 20,868 | same |
| `pg_velo_2026.jsonl` | 20,800 | same |
| `pg_<season>.pages.jsonl` | 24 each | stage-1 output: decompressed pages of the eight columns (`d` = byte array) |
| `pg_velo_<season>.check.json` | 1 each | stage-2 per-column check (dictionary size, page flags, bit width, row count, nulls) |
| `decode_stage1_zstd.jq`, `decode_stage2_layer.jq` | | program bodies exactly as run |

Row keys: `game_pk` (col 0), `pitcher` (col 1), `pitches` (col 3), `velo_fb` (col 4, mean release speed over four-seamers and sinkers; null when the pitcher threw neither), `pa` (col 13), `k` (col 14), `bb` (col 15), `date` (col 22, `YYYY-MM-DD`). Row order is the parquet order (oldest date first). The file has no starter flag and no team; join to a starts table on `game_pk` + `pitcher`.

## Commands (one line each; paste the file body as the program)

Stage 1, per season (about 10,000 characters; ran in well under a minute per file, four in parallel):

```
od -An -v -tu1 S/pg_2026.parquet | cat D5/pq_pages_pg_2026.jsonl - | jq -s -c '<body of decode_stage1_zstd.jq>' > D/pg_2026.pages.jsonl
```

Stage 2, per season (about 3,400 characters; a few seconds):

```
jq -s -c '<body of decode_stage2_layer.jq>' D/pg_2026.pages.jsonl > D/pg_velo_2026.jsonl 2> D/pg_velo_2026.check.json
```

The page index files `D5/pq_pages_pg_<season>.jsonl` are CLA-255's (program D1 of `CLA-225_scripts/README_decode.md`); they were read, not rebuilt.

## Changes from CLA-255's versions

- Stage 1 (`D5/decode_zstd_parquet.jq`): decoder unchanged. The driver line at the end gained a column filter, `select(.col as $c | any((0, 1, 3, 4, 13, 14, 15, 22); . == $c))`, so 24 of 69 pages are decompressed. The driver had not been run before; it ran without a fix.
- Stage 2 (`D5/decode_parquet_layer.jq`): decoding functions unchanged. The column list is cut to the eight columns through an index list `$CI`, the output key for col 22 is `date` instead of `game_date`, and the check row also reports `dictn` and `bw`. It had not been run before; it ran without a fix.

## Checks (all passed, every season)

- Stage 1: 24 of 24 pages per file have decompressed length equal to the page header's uncompressed size. This includes the `velo_fb` dictionary page, which CLA-255's eight-page test had not covered (2023: 80,200 bytes, 10,025 values; 2024: 79,344, 9,918; 2025: 80,072, 10,009; 2026: 81,488, 10,186).
- Stage 2: for all eight columns, dictionary entry count equals the header count, both data pages pass (index count equals non-null count, definition-level count equals the page value count, largest index below the dictionary size), and the row count equals CLA-255's README.

| Season | Rows | `velo_fb` nulls | `velo_fb` min / max / mean (unweighted over pitcher-games) | Dates | Date min / max | Games | Pitchers | `k` > `pa` rows | Duplicate `game_pk`+`pitcher` |
|---|---|---|---|---|---|---|---|---|---|
| 2023 | 20,629 | 526 | 73.92 / 103.69 / 94.26 | 182 | 2023-03-30 / 2023-10-01 | 2,430 | 863 | 0 | 0 |
| 2024 | 20,693 | 498 | 80.40 / 102.37 / 94.27 | 185 | 2024-03-20 / 2024-09-30 | 2,429 | 855 | 0 | 0 |
| 2025 | 20,868 | 582 | 77.70 / 102.83 / 94.52 | 184 | 2025-03-18 / 2025-09-28 | 2,430 | 873 | 0 | 0 |
| 2026 | 20,800 | 485 | 76.50 / 103.75 / 94.65 | 184 | 2026-03-25 / 2026-09-27 | 2,429 | 868 | 0 | 0 |

No nulls in any of the other seven columns. Means are over every appearance, relievers included, so they sit above a starter-only mean.

- Independent value check on `velo_fb`: for 2025-07-04, the mean `release_speed` over FF and SI pitches per pitcher-game was rebuilt from the pitch file `CLA-070_scripts/sc_slim.jsonl`. All 118 pitcher-games with such pitches match the decoded value; largest absolute difference 4.3e-14 mph. (121 decoded rows on that day.)
- Join to `CLA-258_scripts/out/qh_starts.jsonl` (starter box lines) on `game_pk` + `pitcher_id`:

| Season | Starts in that table | Matched | `k` equal | `date` equal | `pitches` equal to its `pit` | `bf` − `pa`: −2 / −1 / 0 / +1 | Matched starts with null `velo_fb` |
|---|---|---|---|---|---|---|---|
| 2023 | 4,782 | 4,782 | 4,782 | 4,782 | 4,251 | 1 / 157 / 4,620 / 4 | 7 |
| 2024 | 4,790 | 4,789 | 4,789 | 4,789 | 4,462 | 3 / 194 / 4,590 / 2 | 7 |
| 2025 | 4,800 | 4,799 | 4,799 | 4,799 | 4,490 | 3 / 176 / 4,614 / 6 | 2 |
| 2026 | 4,802 | 4,801 | 4,801 | 4,801 | 4,551 | 3 / 173 / 4,624 / 1 | 4 |

One start per season in 2024, 2025 and 2026 has no row in the pitch aggregate. `pa` is the Statcast event count and runs one above the box `bf` on about 4% of starts; the Statcast pitch count differs from the box pitch count on 5–11% of starts (size of the difference not tabulated).

## Limits

- Only the eight columns above were decoded. The other 15 (`p_throws`, whiff, swing, called, zone counts, hbp, bbe, hard, barrel, xwoba, wden) decode the same way by widening the stage-1 filter and the `$N` / `$CI` / `$TY` lists in stage 2; `xwoba` has the largest dictionary page and was not tried.
- Stage 2 handles non-negative INT64 below 2^53, index bit width up to 17, v1 data pages, one row group. zstd: no dictionary frames, no skippable frames, checksum ignored.
- `box_starters_*.parquet`, `games_*.parquet`, `kalshi_k_quotes.parquet` were not touched.
