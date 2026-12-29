# CLA-255 zstd parquet decode (od + jq): status at 08:12 PST, 2026-12-27

**No JSONL table has been written yet.** The zstd frame decoder is written and checked on eight pages; the one full-file run was refused by the runner for command length before it started. The fix is to run it as two shorter stages (below). Stage 2 has not been run.

Paths: `S` = `research/freebuff_runs/fbq529_work/sc_agg`, `D` = `research/claude_architect/reports/CLA-255_scripts` (type both in full; shell variables are refused).

## What is on disk

| File | State |
|---|---|
| `pq_pages_pg_2023.jsonl` … `pq_pages_pg_2026.jsonl` | Page index per file (program D1 of `CLA-225_scripts/README_decode.md`, unchanged). Run and checked. |
| `decode_zstd_parquet.jq` | Stage 1 body: zstd frame decoder plus a driver that writes every page decompressed. Decoder part checked on eight pages; the driver line at the end is new and unrun. |
| `decode_parquet_layer.jq` | Stage 2 body: dictionary pages, definition levels, RLE/bit-packed indices, row output for the 23 `pg` columns. **Never run.** |
| `pg_2023.jsonl`, `pg_2023.check.json` | Empty or absent: left by the refused command. |

## Page structure (all four `pg` files, from the page index)

- 69 pages = 23 columns × (1 PLAIN dictionary page + 2 `RLE_DICTIONARY` v1 data pages of 20,000 and the remainder). Rows: 2023 20,629; 2024 20,693; 2025 20,868; 2026 20,800.
- Every page payload starts with the zstd magic `40 181 47 253`; incompressible pages are single raw blocks (compressed size = raw size + 10).
- Column order in the file (differs from the order the CLA-165 README lists): game_pk, pitcher, p_throws, pitches, velo_fb, whiff, swing, called, inzone, oz_called, oz_pitch, iz_pitch, iz_called, pa, k, bb, hbp, bbe, hard, barrel, xwoba, wden, game_date. Physical types: game_pk, pitcher, pitches INT64; the int8 columns INT32; velo_fb, xwoba, wden DOUBLE; p_throws, game_date strings (`YYYY-MM-DD`).
- Footer strings give game_date min `2023-03-30`, max `2023-10-01` for `pg_2023`.

## Check that was run (pg_2023, pages 0, 1, 2, 3, 6, 7, 66, 67)

Decompressed length equals the page header's uncompressed size on all eight (19,440; 18,968; 526; 6,904; 10; 2,758; 2,548; 527). Content reads correctly: game_pk dictionary starts 718767, 718768, 718769 (8-byte little-endian); p_throws dictionary is `R`, `L`; game_date dictionary starts `2023-03-30` and ends `2023-10-01`, matching the footer min and max. These pages cover raw-literal blocks, Huffman literals, predefined and FSE sequence tables and repeat offsets. The two largest pages (velo_fb and xwoba dictionaries, 80 KB and 101 KB, more than one block) were not in the test.

## Commands

Stage 1 (per file; paste the body of `decode_zstd_parquet.jq` as the program, about 11,600 characters, which is under the length at which the runner refused):

```
od -An -v -tu1 S/pg_2023.parquet | cat D/pq_pages_pg_2023.jsonl - | jq -s -c '<body of decode_zstd_parquet.jq>' > D/pg_2023.pages.jsonl
```

Then confirm every page: `jq -c '{col, type, nv, usz, ok}' D/pg_2023.pages.jsonl` should show `ok: true` on 69 rows.

Stage 2:

```
jq -s -c '<body of decode_parquet_layer.jq>' D/pg_2023.pages.jsonl > D/pg_2023.jsonl 2> D/pg_2023.check.json
```

`pg_2023.check.json` then holds one row per column: `dict_ok`, `pages_ok`, `n` (should equal the row count above), `nulls`.

## What failed

The single-call version (decoder + parquet layer, about 14,500 characters) returned "Parser aborted (timeout, resource limit, or over-length)". The eight-page test at about 11,600 characters ran. So the practical ceiling for one command here is between those two, lower than the 20,000 recorded earlier.

## Not started

`box_starters_*.parquet`, `kalshi_k_quotes.parquet`, `games_*.parquet`: no page index, no decode. Their name columns may hold non-ASCII bytes, which `implode` on raw bytes would garble; the `pg` files are ASCII only.

## Known limits of the decoder

- Stage 2 handles INT64 only when non-negative and below 2^53, index bit width up to 17, v1 data pages, one row group.
- zstd: no dictionary frames, no skippable frames, checksum ignored; offsets with up to 31 extra bits.
