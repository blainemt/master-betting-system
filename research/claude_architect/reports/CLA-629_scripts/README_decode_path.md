# CLA-629: decode of Kalshi strikeout-leg price-path columns (od + jq)

Source: `research/claude_architect/reports/CLA-166_scripts/kalshi_k_legs_2026_c.parquet` (28,034 rows, 1 row group, snappy, same file CLA-256 decoded).
Output: `research/claude_architect/reports/CLA-629_scripts/k_path_2026.jsonl` (one row per parquet row, file order, `i` = 0-based row index; newest date first).
Per-column decode checks (stderr): `k_path_decode_checks.txt`.

## Command

The CLA-256 program verbatim (see `CLA-256_scripts/README_parquet_decode.md`, section "Command"), with only the final column list and output object changed to:

```
[col(26; "s"), col(12; "i"), col(25; "i"), col(24; "i"), col(35; "i"), col(15; "d"), col(16; "d"), col(13; "d"), col(14; "d"), col(17; "d"), col(18; "d"), col(19; "d"), col(20; "d"), col(21; "i"), col(22; "d")] as $C
| (($C | map({c, dictn, dict_ok, pages_ok, bw, n: (.vals | length), nulls: (.vals | map(select(. == null)) | length)})) | stderr | empty),
  (range(0; 28034) as $i | {i: $i, date: $C[0].vals[$i], game_pk: $C[1].vals[$i], pitcher: $C[2].vals[$i], rung: $C[3].vals[$i], y: $C[4].vals[$i],
   yes_bid_pre: $C[5].vals[$i], yes_ask_pre: $C[6].vals[$i], tip_ts: $C[7].vals[$i], quote_ts: $C[8].vals[$i],
   min_yes_ask_pre: $C[9].vals[$i], min_yes_bid_pre: $C[10].vals[$i], yes_ask_60m: $C[11].vals[$i], yes_ask_6h: $C[12].vals[$i],
   n_pre_candles: $C[13].vals[$i], yes_bid_6h: $C[14].vals[$i]})
```

invoked as (one line, absolute paths, run in background):

```
od -An -v -tu1 /workspace/master-betting/research/claude_architect/reports/CLA-166_scripts/kalshi_k_legs_2026_c.parquet | jq -s -c '<CLA-256 program with the column list above>' > /workspace/master-betting/research/claude_architect/reports/CLA-629_scripts/k_path_2026.jsonl 2> /workspace/master-betting/research/claude_architect/reports/CLA-629_scripts/k_path_decode_checks.txt
```

Column types from the pandas footer: `tip_ts`, `quote_ts`, `min_yes_*_pre`, `yes_ask_60m`, `yes_ask_6h`, `yes_bid_6h` float64; `n_pre_candles` int64.

## Checks (all passed, 2026-12-28)

- Every column: dictionary length equals header size and count, both data pages decompress to header size, RLE_DICTIONARY encoding, index count equals non-null count, max index below dictionary size (`k_path_decode_checks.txt`).
- 28,034 rows; `i` runs 0..28033 in order. Row-by-row equality with `CLA-256_scripts/k_legs_2026.jsonl` on date, game_pk, pitcher, rung, y, yes_bid_pre, yes_ask_pre: 0 mismatches.
- Nulls (from definition levels): yes_ask_60m 46, yes_ask_6h 870, yes_bid_6h 870, all other decoded columns 0. Footer statistics null counts were not separately parsed.
- Ranges: tip_ts 1774483500..1790536200 and quote_ts 1774483200..1790535600 (Unix seconds, integer valued); tip_ts minus quote_ts 5 to 555 minutes, median 15; min_yes_ask_pre 0.01..0.99; min_yes_bid_pre 0..0.93; yes_ask_60m 0.02..0.99; yes_ask_6h 0.01..0.99; yes_bid_6h 0..0.96; n_pre_candles 1..44 (int). yes_ask_pre is never below min_yes_ask_pre.
- Decode wall time about 9 minutes in the background.
