# CLA-225 parquet decode (od + jq, no Python, no DuckDB)

Source: `research/matchup_features/cos061_tactical/nfl_tactical_features.parquet` (1,281,571 bytes, `parquet-cpp-arrow version 26.0.0`, one row group, 8,134 rows, 51 columns, every column snappy + `RLE_DICTIONARY`, one dictionary page and one v1 data page per column, no nulls in the 14 decoded columns).

All programs run from the repo root, each as a single line. `P` = the parquet path above, `D` = `research/claude_architect/reports/CLA-225_scripts` (type both in full; shell variables are refused in the runner).

## Files

| File | Rows | Content |
|---|---:|---|
| `pq_pages.jsonl` | 102 + 1 | Page index: `off` (header start), `hend` (first byte of the compressed body), `type` (2 dictionary, 0 data), `usz`, `csz`, `nv`, `enc`, `dl`, `col` (0-based schema index). Last row: `end_off` (= footer start) and `flen` |
| `tactical_box.jsonl` | 8,134 | One row per parquet row: `g` (gid), `pid`, `s`, `w`, `tm`, `opp`, `npr` (n_prior_p), `spr` (ta_nfl_team_spread), `tot` (ta_nfl_total_line), `ix` (tb_nfl_ix_rush_x_stacked_box), `dbox` (tb_nfl_opp_avg_box), `d8` (tb_nfl_opp_stacked_box_rate), `p8` (tb_nfl_p_ngs_8box_prior), `ryoe` (tb_nfl_p_ngs_ryoe_prior) |
| `legs225.jsonl` | 19,785 | `CLA-135_scripts/legs135.jsonl` leg rows for seasons 2023-2025 plus `d8, dbox, p8, ryoe, npr, spr` joined on `g` + `pid` (null when the player-game is not in the parquet) |

Schema index of the decoded columns: 0 gid, 1 pid, 2 season, 3 week, 5 team, 6 opp, 7 n_prior_p, 24 ta_nfl_team_spread, 25 ta_nfl_total_line, 31 tb_nfl_ix_rush_x_stacked_box, 34 tb_nfl_opp_avg_box, 39 tb_nfl_opp_stacked_box_rate, 44 tb_nfl_p_ngs_8box_prior, 46 tb_nfl_p_ngs_ryoe_prior. Column 4 is `date` (not decoded). The full order was confirmed from the footer `path_in_schema` (program D3).

## D1. Page index

Generic Thrift-compact struct parser (`pv`), then a walk from byte 4 until the bytes stop parsing as a page header.

```
od -An -v -tu1 P | jq -s -c '. as $b | def uvar($p): {p: $p, v: 0, m: 1, d: false} | until(.d; $b[.p] as $x | .v += ($x % 128) * .m | .m *= 128 | .p += 1 | .d = ($x < 128)) | [.p, .v]; def zz: if . % 2 == 0 then . / 2 else 0 - ((. + 1) / 2) end; def pv($p; $t): if $t == 1 then [$p, true] elif $t == 2 then [$p, false] elif $t == 3 then [$p + 1, $b[$p]] elif $t >= 4 and $t <= 6 then (uvar($p) | [.[0], (.[1] | zz)]) elif $t == 7 then [$p + 8, null] elif $t == 8 then (uvar($p) | [.[0] + .[1], .[1]]) elif $t == 9 or $t == 10 then ($b[$p] as $h | (if ($h / 16 | floor) == 15 then uvar($p + 1) else [$p + 1, ($h / 16 | floor)] end) as $sz | ($h % 16) as $et | reduce range(0; $sz[1]) as $i ([$sz[0], []]; pv(.[0]; $et) as $r | [$r[0], (.[1] + [$r[1]])])) elif $t == 12 then ({p: $p, f: 0, o: {}, d: false} | until(.d; $b[.p] as $h | if $h == 0 then .p += 1 | .d = true else (($h / 16) | floor) as $dl | ($h % 16) as $ft | (if $dl == 0 then (uvar(.p + 1) | [.[0], (.[1] | zz)]) else [.p + 1, .f + $dl] end) as $fh | pv($fh[0]; $ft) as $r | .p = $r[0] | .f = $fh[1] | .o[($fh[1] | tostring)] = $r[1] end) | [.p, .o]) else error("bad type") end; {off: 4, pages: [], d: false} | until(.d; .off as $o | (try pv($o; 12) catch null) as $r | if $r == null or (($r[1]["1"] | type) != "number") or (($r[1]["3"] | type) != "number") or (($r[1]["2"] | type) != "number") or $r[1]["3"] <= 0 or ($r[0] + $r[1]["3"]) > ($b | length) then .d = true else .pages += [{off: $o, hend: $r[0], type: $r[1]["1"], usz: $r[1]["2"], csz: $r[1]["3"], nv: (($r[1]["5"] // $r[1]["7"])["1"]), enc: (($r[1]["5"] // $r[1]["7"])["2"]), dl: ($r[1]["5"]["3"])}] | .off = $r[0] + $r[1]["3"] end) | . as $st | reduce $st.pages[] as $pg ({c: -1, out: []}; (if $pg.type == 2 then .c + 1 else .c end) as $c | .c = $c | .out += [$pg + {col: $c}]) | .out[], {end_off: $st.off, flen: ($b | length)}' > D/pq_pages.jsonl
```

## D2. Column decode

Reads the page index and the bytes in one stream (`cat pages - `), snappy-decompresses each page (`snap`), decodes the dictionary (`s` byte array, `i` int64, `d` double) and the RLE/bit-packed hybrid levels and indices (`hyb`). A per-column check row goes to stderr.

```
od -An -v -tu1 P | cat D/pq_pages.jsonl - | jq -s -c '(map(select(type == "object" and .off != null))) as $pg | (map(select(type == "number"))) as $b | def uv($a; $p): {p: $p, v: 0, m: 1, d: false} | until(.d; $a[.p] as $x | .v += ($x % 128) * .m | .m *= 128 | .p += 1 | .d = ($x < 128)) | [.p, .v]; def le4($a; $i): $a[$i] + 256 * $a[$i + 1] + 65536 * $a[$i + 2] + 16777216 * $a[$i + 3]; def le8($a; $i): le4($a; $i) + 4294967296 * le4($a; $i + 4); def dbl($a; $i): (($a[$i + 7] % 128) * 16 + (($a[$i + 6] / 16) | floor)) as $e | (($a[$i + 6] % 16) * 281474976710656 + $a[$i + 5] * 1099511627776 + $a[$i + 4] * 4294967296 + $a[$i + 3] * 16777216 + $a[$i + 2] * 65536 + $a[$i + 1] * 256 + $a[$i]) as $m | (if $a[$i + 7] >= 128 then (0 - 1) else 1 end) as $sg | if $e == 2047 then null elif $e == 0 then $sg * $m * pow(2; (0 - 1074)) else $sg * ($m + 4503599627370496) * pow(2; $e - 1075) end; def snap($s; $n): uv($b; $s) as $h | ({p: $h[0], ops: []} | until(.p >= $s + $n; $b[.p] as $t | ($t % 4) as $k | (($t / 4) | floor) as $u | if $k == 0 then (if $u < 60 then [1, $u + 1] elif $u == 60 then [2, $b[.p + 1] + 1] elif $u == 61 then [3, $b[.p + 1] + 256 * $b[.p + 2] + 1] elif $u == 62 then [4, $b[.p + 1] + 256 * $b[.p + 2] + 65536 * $b[.p + 3] + 1] else [5, le4($b; .p + 1) + 1] end) as $L | .ops += [[0, .p + $L[0], $L[1]]] | .p += $L[0] + $L[1] elif $k == 1 then .ops += [[1, (($u / 8) | floor) * 256 + $b[.p + 1], ($u % 8) + 4]] | .p += 2 elif $k == 2 then .ops += [[1, $b[.p + 1] + 256 * $b[.p + 2], $u + 1]] | .p += 3 else .ops += [[1, le4($b; .p + 1), $u + 1]] | .p += 5 end) | .ops) as $ops | reduce $ops[] as $op ([]; if $op[0] == 0 then . + $b[$op[1]:($op[1] + $op[2])] elif $op[1] >= $op[2] then length as $L | . + .[($L - $op[1]):($L - $op[1] + $op[2])] else reduce range(0; $op[2]) as $i (.; . + [.[length - $op[1]]]) end); def hyb($d; $s; $e; $bw; $max): ((($bw + 7) / 8) | floor) as $nb | pow(2; $bw) as $md | {p: $s, out: []} | until(.p >= $e or (.out | length) >= $max; uv($d; .p) as $h | if $h[1] % 2 == 0 then (reduce range(0; $nb) as $j (0; . + ($d[$h[0] + $j] * pow(256; $j)))) as $v | .out += [range(0; ($h[1] / 2)) | $v] | .p = $h[0] + $nb else ((($h[1] - 1) / 2) * 8) as $nv | $h[0] as $q | .out += [range(0; $nv) | (. * $bw) as $sb | (($sb / 8) | floor) as $bi | ($sb % 8) as $sh | (((($d[$q + $bi] // 0) + 256 * ($d[$q + $bi + 1] // 0) + 65536 * ($d[$q + $bi + 2] // 0)) / pow(2; $sh)) | floor) % $md] | .p = $q + (($nv * $bw) / 8) end) | .out[0:$max]; def col($c; $ty): $pg[2 * $c] as $dp | $pg[2 * $c + 1] as $vp | snap($dp.hend; $dp.csz) as $dd | snap($vp.hend; $vp.csz) as $vd | (if $ty == "s" then ({p: 0, out: []} | until(.p >= ($dd | length); le4($dd; .p) as $n | .out += [$dd[(.p + 4):(.p + 4 + $n)] | implode] | .p += 4 + $n) | .out) elif $ty == "i" then [range(0; $dp.nv) | le8($dd; . * 8)] else [range(0; $dp.nv) | dbl($dd; . * 8)] end) as $dict | le4($vd; 0) as $dl | hyb($vd; 4; 4 + $dl; 1; $vp.nv) as $defs | ($defs | add) as $nn | hyb($vd; 5 + $dl; ($vd | length); $vd[4 + $dl]; $nn) as $idx | {c: $c, ulen_ok: [(($dd | length) == $dp.usz), (($vd | length) == $vp.usz)], dictn: ($dict | length), dict_nv: $dp.nv, bw: $vd[4 + $dl], nn: $nn, nidx: ($idx | length), maxidx: ($idx | max), vals: (reduce $defs[] as $x ({k: 0, out: []}; if $x == 1 then .out += [$dict[$idx[.k]]] | .k += 1 else .out += [null] end) | .out)}; [col(0; "s"), col(1; "s"), col(2; "i"), col(3; "i"), col(5; "s"), col(6; "s"), col(7; "i"), col(24; "d"), col(25; "d"), col(31; "d"), col(34; "d"), col(39; "d"), col(44; "d"), col(46; "d")] as $C | (($C | map({c, ulen_ok, dictn, dict_nv, bw, nn, nidx, maxidx, n: (.vals | length)})) | stderr | empty), (range(0; $pg[1].nv) as $i | {g: $C[0].vals[$i], pid: $C[1].vals[$i], s: $C[2].vals[$i], w: $C[3].vals[$i], tm: $C[4].vals[$i], opp: $C[5].vals[$i], npr: $C[6].vals[$i], spr: $C[7].vals[$i], tot: $C[8].vals[$i], ix: $C[9].vals[$i], dbox: $C[10].vals[$i], d8: $C[11].vals[$i], p8: $C[12].vals[$i], ryoe: $C[13].vals[$i]})' > D/tactical_box.jsonl
```

Limits of this decoder: it assumes one dictionary page followed by one dictionary-encoded v1 data page per column (true for all 51 columns here: page index shows 51 pairs, encoding 8). A column with a PLAIN fallback page, several data pages, v2 pages, a second row group, an index wider than 16 bits or an int64 beyond 2^53 (the `date` column, negative ints) needs extra code. To decode any other double column, add `col(<index>; "d")`.

## D3. Footer cross-check

Same `pv` as D1 but type 8 keeps the bytes (`[.[0] + .[1], $b[.[0]:(.[0] + .[1])]]`), plus `le4`, `le8`, `dbl` from D2. Footer start = file length − 8 − little-endian uint32 at file length − 8. Reads `FileMetaData` field 4 (row groups) → field 1 (columns) → field 3 (`ColumnMetaData`): 1 type, 3 path, 4 codec, 5 num_values, 9 data page offset, 11 dictionary page offset, 12 statistics (3 null count, 5 max_value, 6 min_value).

Run as `od -An -v -tu1 P | jq -s -c '. as $b | <uvar, zz from D1> <le4, le8, dbl from D2> <pv from D1 with the type 8 change> <body>'` with this body:

```
length as $n | le4($b; $n - 8) as $fl | pv($n - 8 - $fl; 12) as $r | $r[1] as $fm | {footer_start: ($n - 8 - $fl), footer_len: $fl, parsed_to: $r[0], version: $fm["1"], num_rows: $fm["3"], nrg: ($fm["4"] | length), rg_rows: $fm["4"][0]["3"], created_by: ($fm["6"] | implode), ncols: ($fm["4"][0]["1"] | length)}, ($fm["4"][0]["1"] | to_entries[] | .key as $i | .value["3"] as $m | select([0, 1, 2, 3, 5, 6, 7, 24, 25, 31, 34, 39, 44, 46] | index($i) != null) | {i: $i, name: ($m["3"][0] | implode), type: $m["1"], codec: $m["4"], nv: $m["5"], dpo: $m["9"], dicto: $m["11"], nulls: $m["12"]["3"], min: (if $m["1"] == 5 then dbl($m["12"]["6"]; 0) elif $m["1"] == 2 then le8($m["12"]["6"]; 0) else ($m["12"]["6"] | implode) end), max: (if $m["1"] == 5 then dbl($m["12"]["5"]; 0) elif $m["1"] == 2 then le8($m["12"]["5"]; 0) else ($m["12"]["5"] | implode) end)})
```

Physical types: 2 = INT64, 5 = DOUBLE, 6 = BYTE_ARRAY. `le8` is only right for non-negative values, which holds for every INT64 column checked here.

## D4. Join to the CLA-135 legs

```
cat D/tactical_box.jsonl research/claude_architect/reports/CLA-135_scripts/legs135.jsonl | jq -c -n 'foreach inputs as $r ({lk: {}}; if ($r | has("d8")) then .lk[$r.g + "|" + $r.pid] = [$r.d8, $r.dbox, $r.p8, $r.ryoe, $r.npr, $r.spr] | .e = null else .e = $r end; select(.e != null and (.e | has("c")) and .e.s >= 2023 and .e.s <= 2025) | .lk[.e.g + "|" + .e.pid] as $m | .e + {d8: $m[0], dbox: $m[1], p8: $m[2], ryoe: $m[3], npr: $m[4], spr: $m[5]})' > D/legs225.jsonl
```

## Golden values

Structure
- 102 pages = 51 dictionary + 51 data; every data page `nv` 8,134, encoding 8; walk ends at byte 1,251,748, which equals the footer start computed from the trailer (footer length 29,815; parse ends at 1,281,563 = file length − 8).
- Footer: version 2, `num_rows` 8,134, 1 row group, 51 columns, codec 1 (snappy) and null count 0 on all 14 decoded columns; footer dictionary and data page offsets equal the walked offsets (gid 4 / 4,304; pid 6,119 / 9,484; d8 959,421 / 965,883).
- Per decoded column: decompressed length equals the header `usz` for both pages, dictionary entries equal header `nv`, 8,134 indices, largest index = dictionary size − 1. Dictionary sizes: gid 561, pid 597, season 3, week 18, team 32, opp 32, n_prior_p 18, spread 60, total 48, ix 1,427, avg box 988, stacked rate 805, NGS 8-box 1,034, RYOE 1,208.
- Decoded min and max equal the footer statistics exactly on all 14 columns: gid `2023_01_ARI_WAS`..`2025_18_WAS_PHI`; pid `00-0022942`..`00-0040784`; season 2023..2025; week 1..18; n_prior_p 0..17; spread −19.5..19.5; total 30..55.5; ix −0.23963728127201783..0.23402110072273535; avg box 5.719251336898396..7.354395604395604; stacked rate 0.026905829596412557..0.5549738219895288; NGS 8-box 5..44.47727272727272; RYOE −1.4430651890918735..3.6112375069743923.

Content
- Rows 8,134 = distinct (g, pid) 8,134; 561 games (2023: 173, 2024: 193, 2025: 195), 597 players, 32 teams. Rows by season 2,412 / 2,781 / 2,941. The table covers a subset of games and players (the builder's contract base), not the full schedule.
- First row: `2023_02_LV_BUF`, `00-0032392`, d8 0.22413793103448276 (= 13/58 = (7 + 30 × 0.20)/(28 + 30)), dbox 6.75, p8 20.
- `d8` is constant within (g, opp). Over 1,118 defence-games: mean 0.1357, min 0.0269, P10 0.0654, P25 0.0876, median 0.1250, P75 0.1787, P90 0.2041, max 0.5550; exactly 0.20 (no prior game that season, all of week 1) on 78 defence-games (570 rows).
- `dbox` defence-game mean 6.409 (row mean 6.408).
- `p8`: exactly 20.0 (no NGS prior) on 6,719 rows; the other 1,415 rows (112 players) have mean 21.40, min 5, P10 13.33, median 20.79, P90 30, max 44.48.
- `spr` equals `fav` of `legs135.jsonl` on 10,133 of 10,133 matched leg rows (same sign convention).

Join (`legs225.jsonl`): 19,785 leg rows, 10,133 matched (3,235 player-games, 1,798 matched).

| Class | 2023 rows / matched / p8 real | 2024 | 2025 |
|---|---|---|---|
| F87 | 231 / 136 / 129 | 313 / 202 / 197 | 292 / 201 / 196 |
| F75 | 360 / 210 / 200 | 395 / 256 / 245 | 391 / 264 / 253 |
| C90 | 2,495 / 994 / 613 | 2,693 / 1,326 / 839 | 2,543 / 1,406 / 823 |
| C97 | 1,204 / 404 / 182 | 1,260 / 550 / 300 | 1,138 / 588 / 287 |
| B100 | 1,091 / 535 / 413 | 1,091 / 622 / 480 | 1,053 / 641 / 486 |
| M50 | 1,091 / 535 / 413 | 1,091 / 622 / 480 | 1,053 / 641 / 486 |

"p8 real" = matched rows with `p8 != 20`. Matched rows with `d8 != 0.2`: F87 129 / 198 / 197; F75 203 / 250 / 256; C90 892 / 1,205 / 1,309; C97 351 / 494 / 543; B100 and M50 492 / 580 / 607.

## What the decoded fields are (from `build_nfl_tactical.py`, read not run)

- `d8` = (8+ box rushes faced + 30 × 0.20) / (rushes faced + 30) over the defence's previous up-to-6 games of the same season (`shift(1).rolling(6)`, grouped by team and season). Numerator is `n_defense_box.fillna(0) >= 8` on plays with `rush_attempt == 1`; the denominator is all such rushes, so an uncharted or zero box count is counted as "not stacked" instead of being dropped (the catalog definition drops them). The 0.20 shrink target is above the observed 0.136 mean, so early-season values are pulled high.
- `dbox` = (sum of `n_defense_box` + 30 × 6.65) / (count of non-null `n_defense_box` + 30), same window; zero-coded counts are not removed.
- `p8` = (sum of the player's previous up-to-6 NGS weekly `percent_attempts_gte_eight_defenders` values + 2 × 20) / (count + 2), unweighted by carries, in percent (0-100 scale, unlike `d8`). NGS season-total rows (week 0) are dropped by the builder.
- `ix` = `ryoe` × (`d8` − 0.20).
- No 2026 season rows exist in this file.
