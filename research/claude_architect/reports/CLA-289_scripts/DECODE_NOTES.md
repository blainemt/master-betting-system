# CLA-289: decode of `prior_ump_f3.parquet` (od + jq)

Source: `research/freebuff_runs/fbq822_work/audit_inputs/prior_ump_f3.parquet` (23,796 bytes, zstd codec 6, one row group, 19 columns, footer `num_rows` 102, footer null counts all 0). It is FBQ-822's prior-only (2023–2025 pooled) plate-umpire table used for its F3 2026 Kalshi strikeout panel. Decoded 2026-12-27 by a fork of Worker 5. No Python or DuckDB used. Nothing outside this folder was written.

## Outputs

| File | What |
|---|---|
| `pq_pages_prior_ump.jsonl` | Page index from program D1 of `CLA-225_scripts/README_decode.md` (unchanged): 37 pages + end marker (end_off 14209, file 23796) |
| `pq_pages_prior_ump_fixed.jsonl` | Same index with the column tags corrected (see trap below) |
| `prior_ump.pages.jsonl` | Stage 1: every page decompressed with the body of `CLA-255_scripts/decode_zstd_parquet.jq` pasted inline. 37 of 37 pages `ok: true` (decompressed length = header uncompressed size) |
| `prior_ump_f3.jsonl` | Stage 2: 102 rows, one per umpire, all 19 columns |
| `prior_ump_f3.check.json` | Stage 2 per-column check: `dict_ok` true, `pages_ok` [true], `n` 102, `nulls` 0 for all 19 columns |

## Commands

1. `od -An -v -tu1 P | jq -s -c '<D1 body>' > pq_pages_prior_ump.jsonl`
2. `jq -c 'select(.off != null) | if .off == 13896 then .col = 16 elif .col >= 16 then .col += 1 else . end' pq_pages_prior_ump.jsonl > pq_pages_prior_ump_fixed.jsonl`
3. `od -An -v -tu1 P | cat pq_pages_prior_ump_fixed.jsonl - | jq -s -c '<decode_zstd_parquet.jq body>' > prior_ump.pages.jsonl`
4. `jq -s -c '<decode_parquet_layer.jq body, modified>' prior_ump.pages.jsonl > prior_ump_f3.jsonl 2> prior_ump_f3.check.json`

Stage 2 changes against `CLA-255_scripts/decode_parquet_layer.jq`: column list and types for this file (`d` DOUBLE, `s` BYTE_ARRAY, `q` INT64, `b` BOOLEAN); byte strings decoded as UTF-8 (`u8`) instead of a bare `implode` (one name, "Alfonso Márquez", is non-ASCII and would otherwise garble); a `colb` reader for the PLAIN bit-packed boolean `qualified` page (definition levels, then LSB-first bits).

Footer cross-check: program D3 of `CLA-225_scripts/README_decode.md` with the type-8 change (num_rows 102, nrg 1, ncols 19, codec 6 on every column, data and dictionary page offsets equal to the page index).

## Trap

D1 numbers columns by counting dictionary pages. `qualified` is BOOLEAN PLAIN with no dictionary page, so D1 tags its data page (offset 13896) as a second data page of column 15 (`r_oz`), and the two string columns after it as 16 and 17. Step 2 retags them 16, 17 and 18. Check for a column without a dictionary in any file before you trust D1's column numbers.

## Checks against FBQ-822

- `research/freebuff_runs/fbq822_reddit_bum_umpire_skill_mlb_preds.csv`, F3 rows, column 20 `prior_ump_bum`: 88 distinct non-blank values (plus blank for games whose umpire is not in the table). **All 88 match `bum100_shrunk` to 1e-5; none match `bum100`.** Column 21 `prior_ump_tercile` agrees with `tercile_bum` for every matched value.
- So `prior_ump_bum` in the CSV is the shrunk BUM Raw (percent) from this table, and the CSV games can be joined to the umpire's SELL, CALL, accuracy and outside tilt through it.

## Summary (102 rows)

| Column | min | mean | max |
|---|---:|---:|---:|
| bum100_shrunk | −31.96 | −0.20 | 23.22 |
| sell100_shrunk | −10.17 | −0.17 | 9.10 |
| call100_shrunk | −1.506 | −0.014 | 1.347 |
| tilt_outside_shrunk | −13.35 | −0.20 | 9.04 |
| games_n | 1 | 70.3 | 98 |

Qualified: 91 of 102 (qualified mean bum100_shrunk +0.39). Terciles (`tercile_bum`): low 38, mid 31, high 33; unqualified umpires carry a tercile too.
