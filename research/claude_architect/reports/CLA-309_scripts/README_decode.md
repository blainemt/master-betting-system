# CLA-309 decode of the AFL-25 legs.parquet (od + jq, no Python)

Source `P` = `research/agent37_fleet/jobs/afl25_highprob_corrected/legs.parquet` (1,027,498 bytes, `parquet-cpp-arrow version 26.0.0`, footer version 2, 1 row group, 50,375 rows, 31 columns, all snappy). `D` = `research/claude_architect/reports/CLA-309_scripts`. Every program was run from absolute paths as one line (shell variables are refused in this runner; type the paths in full).

## Files

| File | Content |
|---|---|
| `pq_pages.jsonl` | 125 page rows + 1 trailer row (`end_off` 1,012,363 = footer start, `flen` 1,027,498). Fields `off, hend, type (2 dict, 0 data v1), usz, csz, nv, enc (0 PLAIN, 8 RLE_DICTIONARY), dl, col` |
| `cols_a.jsonl`, `cols_b.jsonl`, `cols_c.jsonl` | One line per column: `{c, dict_ok, pages_ok, n, nnull, vals:[50,375 values]}`. a = cols 0,1,3,4,5,6,7,12-20; b = 8-11, 21-30; c = 2 (ticker) |
| `footer_stats.jsonl` | Footer `FileMetaData` summary + per-column type, codec, num_values, null count, min/max statistics |
| `legs.jsonl` | 50,375 rows in file order, all 31 columns under their original names; NaN/null -> `null` |
| `decode_check.json` | Row count, per-column non-null/min/max vs footer (`match`), fee/cost/profit identity checks, sport counts, date range |

## Page structure

Every column = 1 PLAIN dictionary page + 3 v1 data pages of 20,000 / 20,000 / 10,375 values, encoding RLE_DICTIONARY, except **col 2 `ticker`**: dictionary (29,142 entries) + RLE_DICTIONARY pages of 20,000 and 9,216, then **PLAIN fallback** pages of 20,000 and 1,159 (dictionary overflow). The decoder handles both.

## D1. Page index

Program D1 of `CLA-225_scripts/README_decode.md` unchanged except the `nv`/`enc` lookup also tries header field 8 (`($r[1]["5"] // $r[1]["7"] // $r[1]["8"])`), output to `D/pq_pages.jsonl`.

## D2. Column decode (generic body)

```
od -An -v -tu1 P | cat D/pq_pages.jsonl - | jq -s -c '(map(select(type == "object" and .off != null))) as $allpg | (map(select(type == "number"))) as $b | def uv($a; $p): {p: $p, v: 0, m: 1, d: false} | until(.d; $a[.p] as $x | .v += ($x % 128) * .m | .m *= 128 | .p += 1 | .d = ($x < 128)) | [.p, .v]; def le4($a; $i): $a[$i] + 256 * $a[$i + 1] + 65536 * $a[$i + 2] + 16777216 * $a[$i + 3]; def dbl($a; $i): (($a[$i + 7] % 128) * 16 + (($a[$i + 6] / 16) | floor)) as $e | (($a[$i + 6] % 16) * 281474976710656 + $a[$i + 5] * 1099511627776 + $a[$i + 4] * 4294967296 + $a[$i + 3] * 16777216 + $a[$i + 2] * 65536 + $a[$i + 1] * 256 + $a[$i]) as $m | (if $a[$i + 7] >= 128 then (0 - 1) else 1 end) as $sg | if $e == 2047 then null elif $e == 0 then $sg * $m * pow(2; (0 - 1074)) else $sg * ($m + 4503599627370496) * pow(2; $e - 1075) end; def snap($s; $n): uv($b; $s) as $h | ({p: $h[0], ops: []} | until(.p >= $s + $n; $b[.p] as $t | ($t % 4) as $k | (($t / 4) | floor) as $u | if $k == 0 then (if $u < 60 then [1, $u + 1] elif $u == 60 then [2, $b[.p + 1] + 1] elif $u == 61 then [3, $b[.p + 1] + 256 * $b[.p + 2] + 1] elif $u == 62 then [4, $b[.p + 1] + 256 * $b[.p + 2] + 65536 * $b[.p + 3] + 1] else [5, le4($b; .p + 1) + 1] end) as $L | .ops += [[0, .p + $L[0], $L[1]]] | .p += $L[0] + $L[1] elif $k == 1 then .ops += [[1, (($u / 8) | floor) * 256 + $b[.p + 1], ($u % 8) + 4]] | .p += 2 elif $k == 2 then .ops += [[1, $b[.p + 1] + 256 * $b[.p + 2], $u + 1]] | .p += 3 else .ops += [[1, le4($b; .p + 1), $u + 1]] | .p += 5 end) | .ops) as $ops | reduce $ops[] as $op ([]; if $op[0] == 0 then . + $b[$op[1]:($op[1] + $op[2])] elif $op[1] >= $op[2] then length as $L | . + .[($L - $op[1]):($L - $op[1] + $op[2])] else reduce range(0; $op[2]) as $i (.; . + [.[length - $op[1]]]) end); def hyb($d; $s; $e; $bw; $max): ((($bw + 7) / 8) | floor) as $nb | pow(2; $bw) as $md | {p: $s, out: []} | until(.p >= $e or (.out | length) >= $max; uv($d; .p) as $h | if $h[1] % 2 == 0 then (reduce range(0; $nb) as $j (0; . + ($d[$h[0] + $j] * pow(256; $j)))) as $v | .out += [range(0; ($h[1] / 2)) | $v] | .p = $h[0] + $nb else ((($h[1] - 1) / 2) * 8) as $nv | $h[0] as $q | .out += [range(0; $nv) | (. * $bw) as $sb | (($sb / 8) | floor) as $bi | ($sb % 8) as $sh | (((($d[$q + $bi] // 0) + 256 * ($d[$q + $bi + 1] // 0) + 65536 * ($d[$q + $bi + 2] // 0)) / pow(2; $sh)) | floor) % $md] | .p = $q + (($nv * $bw) / 8) end) | .out[0:$max]; def u8: if any(.[]; . >= 128) then (reduce .[] as $x ({o: [], c: 0, n: 0}; if .n > 0 then .c = .c * 64 + ($x % 64) | .n -= 1 | (if .n == 0 then .o += [.c] else . end) elif $x < 128 then .o += [$x] elif $x >= 240 then .c = $x % 8 | .n = 3 elif $x >= 224 then .c = $x % 16 | .n = 2 else .c = $x % 32 | .n = 1 end) | .o | implode) else implode end; def sarr($a; $s; $k): {p: $s, out: []} | until((.out | length) >= $k; le4($a; .p) as $n | .out += [$a[(.p + 4):(.p + 4 + $n)] | u8] | .p += 4 + $n) | .out; def darr($a; $s; $k): [range(0; $k) | dbl($a; $s + . * 8)]; def colv($c; $ty): ($allpg | map(select(.col == $c))) as $pg | $pg[0] as $dp | snap($dp.hend; $dp.csz) as $dd | (if $ty == "s" then sarr($dd; 0; $dp.nv) else darr($dd; 0; $dp.nv) end) as $dict | [$pg[1:][] as $vp | snap($vp.hend; $vp.csz) as $vd | le4($vd; 0) as $dl | hyb($vd; 4; 4 + $dl; 1; $vp.nv) as $defs | (($defs | add) // 0) as $nn | (if $vp.enc == 8 then (hyb($vd; 5 + $dl; ($vd | length); $vd[4 + $dl]; $nn) | map($dict[.])) elif $ty == "s" then sarr($vd; 4 + $dl; $nn) else darr($vd; 4 + $dl; $nn) end) as $vals | {ok: ((($vd | length) == $vp.usz) and (($vals | length) == $nn) and (($defs | length) == $vp.nv)), v: (reduce $defs[] as $x ({k: 0, out: []}; if $x == 1 then .out += [$vals[.k]] | .k += 1 else .out += [null] end) | .out)}] as $P | {c: $c, dict_ok: (($dd | length) == $dp.usz and ($dict | length) == $dp.nv), pages_ok: ($P | map(.ok) | all), n: ($P | map(.v | length) | add), nnull: ($P | map(.v[] | select(. == null)) | length), vals: ($P | map(.v) | add)}; <TAIL>' > D/cols_X.jsonl
```

Tails:
- `cols_a.jsonl`: `([0, "s"], [1, "s"], [3, "s"], [4, "s"], [5, "d"], [6, "d"], [7, "d"], [12, "d"], [13, "d"], [14, "d"], [15, "d"], [16, "d"], [17, "d"], [18, "d"], [19, "d"], [20, "d"]) as $q | colv($q[0]; $q[1])`
- `cols_b.jsonl`: `([8, "s"], [9, "s"], [10, "s"], [11, "s"], [21, "d"], [22, "d"], [23, "d"], [24, "d"], [25, "d"], [26, "d"], [27, "d"], [28, "d"], [29, "d"], [30, "d"]) as $q | colv($q[0]; $q[1])`
- `cols_c.jsonl`: the same body with `dbl`/`darr` removed and a string-only `colv($c)` (dictionary via `sarr`, PLAIN pages via `sarr`), tail `colv(2)`. The generic body with `colv(2; "s")` is equivalent.

Each of the three runs took a few minutes in the foreground.

## D3. Row assembly

```
cat D/cols_a.jsonl D/cols_b.jsonl D/cols_c.jsonl | jq -s -c '["sport","date","ticker","side","family","ask","bid","hit","game","leg_type","player","team","steam","pre_spread","starter_rate10","is_b2b","min_mean10","minutes_cv_last_10","floor_gap","prior_10g_hit_rate","injury_listed","lead_min","open_home","close_home","team_open","team_close","dominant","dominance","fee","cost","profit"] as $N | (reduce .[] as $r ({}; .[$r.c | tostring] = $r.vals)) as $V | range(0; 50375) as $i | reduce range(0; 31) as $c ({}; .[$N[$c]] = $V[$c | tostring][$i])' > D/legs.jsonl
```

## D4. Footer statistics

CLA-225 D3 program (type-8 fields keep bytes), body changed to print all 31 columns and guard absent statistics: `... {i, name, type, codec, nv, nulls: $m["12"]["3"], min: (if $m["12"]["6"] == null then null elif $m["1"] == 5 then dbl($m["12"]["6"]; 0) else ($m["12"]["6"] | implode) end), max: (same with field 5)}` > `D/footer_stats.jsonl`.

## D5. Checks

```
cat D/footer_stats.jsonl D/legs.jsonl | jq -s -c '(map(select(has("i")))) as $F | (map(select(has("ticker")))) as $L | {rows: ($L | length), footer_rows: (.[0].num_rows), cols: [$F[] as $f | ($L | map(.[$f.name]) | map(select(. != null))) as $v | {name: $f.name, nonnull: ($v | length), footer_nonnull: ($f.nv - $f.nulls), min: ($v | min), max: ($v | max), footer_min: $f.min, footer_max: $f.max, match: ((($v | length) == ($f.nv - $f.nulls)) and (($v | min) == $f.min) and (($v | max) == $f.max))}], fee_formula: {max_abs_dev_fee_vs_007p1mp: ($L | map(((.fee - 0.07 * .ask * (1 - .ask)) | fabs)) | max), max_abs_dev_cost_vs_ask_plus_fee: ($L | map(((.cost - .ask - .fee) | fabs)) | max), max_abs_dev_profit_vs_hit_minus_cost: ($L | map(((.profit - .hit + .cost) | fabs)) | max), rows_fee_rounded_to_cent: ($L | map(select(((.fee * 100) - ((.fee * 100) | round) | fabs) < 0.000001)) | length)}, hit_values: ($L | map(.hit) | unique), sports: ($L | group_by(.sport) | map({(.[0].sport): length}) | add), date_min: ($L | map(.date) | min), date_max: ($L | map(.date) | max)}' > D/decode_check.json
```

## Golden values

- 50,375 rows = footer `num_rows`; 1 row group; all 31 columns: decoded non-null count, min and max equal the footer statistics exactly (`decode_check.json`, every `match` true). All dictionary and page decompressed lengths equal the header `usz`.
- Sports: NBA 13,616; NCAAB 17,631; NCAAF 10,991; NFL 5,910; NHL 2,227 (no MLB). Dates 2025-11-03 .. 2026-12-26. `hit` takes only 0 and 1.
- ask 0.85 .. 0.95; fee 0.003325 .. 0.008925; cost 0.858925 .. 0.953325; profit -0.953325 .. 0.141075.
- **Fee column is the unrounded proportional fee**: `fee == 0.07*ask*(1-ask)` exactly on all rows (max abs deviation 0), no row is rounded to a cent; `cost == ask + fee` (5e-17) and `profit == hit - cost` (0) on all rows. So AFL-25 charges 0.33-0.89c per contract, not the 1c per-contract ceiling a one-contract order pays.
- Null counts: steam 44,870; pre_spread 32,234; starter_rate10 44,155; is_b2b 37,804; min_mean10 43,114; minutes_cv_last_10 38,274; floor_gap and prior_10g_hit_rate 38,190; injury_listed 44,391; open_home, close_home, dominance 28,650; team_open, team_close, dominant 36,449; all other columns 0. NaN and null are both written as `null`.
- First two rows are the two sides of one NCAAB moneyline (`AMER` NO and `WAKE` YES, both 0.95, both hit): the same outcome appears as two contracts.
