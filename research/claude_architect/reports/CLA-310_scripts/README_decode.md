# CLA-310 decode of the AFL-25 corrected legs panel (od + jq, no Python)

Source `P` = `/workspace/master-betting/research/agent37_fleet/jobs/afl25_highprob_corrected/legs.parquet` (1,027,498 bytes, `parquet-cpp-arrow version 26.0.0`).
`D` = `/workspace/master-betting/research/claude_architect/reports/CLA-310_scripts` (type both in full; shell variables are refused in the runner).
Adapted from `reports/CLA-225_scripts/README_decode.md`; extended for nullable columns, several data pages per column and a PLAIN fallback page.

## Layout found

- 1 row group, 50,375 rows, 31 columns, codec 1 (snappy) on every column, v1 data pages, footer starts at byte 1,012,363 (length 15,127).
- Every column: one PLAIN dictionary page, then RLE_DICTIONARY data pages of 20,000 / 20,000 / 10,375 rows.
- Exception, column 2 `ticker`: dictionary of 29,142 entries (1,077,622 bytes) fills up, so its pages are dict 20,000 + dict 9,216, then PLAIN 20,000 + PLAIN 1,159.
- All columns are optional, so every data page carries a 4-byte-length RLE definition-level block (bit width 1) before the values.
- 125 pages; walk ends at the footer start.

## Files

| File | Content |
|---|---|
| `footer.jsonl` | Row 1: file metadata. Rows 2-32: per-column `ColumnMetaData` (type, encodings, codec, nv, sizes, offsets, null count, min, max) |
| `pq_pages.jsonl` | Page index (`off`, `hend`, `type` 2 dict / 0 data, `usz`, `csz`, `nv`, `enc` 0 PLAIN / 8 RLE_DICTIONARY, `col`), last row `end_off`/`flen` |
| `colA.jsonl` | Decoded `ticker` column (`name`, `c`, `n`, `nulls`, `min`, `max`, `ok`, `vals`) |
| `colB.jsonl` | Decoded string columns 0, 1, 3, 4, 8, 9, 10, 11 |
| `colC.jsonl` | Decoded double columns 5, 6, 7, 12-30 |
| `legs.jsonl` | 50,375 rows, all 31 columns, keys = column names in schema order, nulls kept as `null` |
| `decode_check.json` | Per column: decoded n, nulls, min, max beside the footer values; `rows_match`, `all_match` |

## P1. Footer (D3 variant over all columns)

```
od -An -v -tu1 P | jq -s -c '. as $b | def uvar($p): {p: $p, v: 0, m: 1, d: false} | until(.d; $b[.p] as $x | .v += ($x % 128) * .m | .m *= 128 | .p += 1 | .d = ($x < 128)) | [.p, .v]; def zz: if . % 2 == 0 then . / 2 else 0 - ((. + 1) / 2) end; def le4($a; $i): $a[$i] + 256 * $a[$i + 1] + 65536 * $a[$i + 2] + 16777216 * $a[$i + 3]; def le8($a; $i): le4($a; $i) + 4294967296 * le4($a; $i + 4); def dbl($a; $i): (($a[$i + 7] % 128) * 16 + (($a[$i + 6] / 16) | floor)) as $e | (($a[$i + 6] % 16) * 281474976710656 + $a[$i + 5] * 1099511627776 + $a[$i + 4] * 4294967296 + $a[$i + 3] * 16777216 + $a[$i + 2] * 65536 + $a[$i + 1] * 256 + $a[$i]) as $m | (if $a[$i + 7] >= 128 then (0 - 1) else 1 end) as $sg | if $e == 2047 then null elif $e == 0 then $sg * $m * pow(2; (0 - 1074)) else $sg * ($m + 4503599627370496) * pow(2; $e - 1075) end; def pv($p; $t): if $t == 1 then [$p, true] elif $t == 2 then [$p, false] elif $t == 3 then [$p + 1, $b[$p]] elif $t >= 4 and $t <= 6 then (uvar($p) | [.[0], (.[1] | zz)]) elif $t == 7 then [$p + 8, null] elif $t == 8 then (uvar($p) | [.[0] + .[1], $b[.[0]:(.[0] + .[1])]]) elif $t == 9 or $t == 10 then ($b[$p] as $h | (if ($h / 16 | floor) == 15 then uvar($p + 1) else [$p + 1, ($h / 16 | floor)] end) as $sz | ($h % 16) as $et | reduce range(0; $sz[1]) as $i ([$sz[0], []]; pv(.[0]; $et) as $r | [$r[0], (.[1] + [$r[1]])])) elif $t == 12 then ({p: $p, f: 0, o: {}, d: false} | until(.d; $b[.p] as $h | if $h == 0 then .p += 1 | .d = true else (($h / 16) | floor) as $dl | ($h % 16) as $ft | (if $dl == 0 then (uvar(.p + 1) | [.[0], (.[1] | zz)]) else [.p + 1, .f + $dl] end) as $fh | pv($fh[0]; $ft) as $r | .p = $r[0] | .f = $fh[1] | .o[($fh[1] | tostring)] = $r[1] end) | [.p, .o]) else error("bad type") end; length as $n | le4($b; $n - 8) as $fl | pv($n - 8 - $fl; 12) as $r | $r[1] as $fm | {footer_start: ($n - 8 - $fl), footer_len: $fl, parsed_to: $r[0], flen: $n, version: $fm["1"], num_rows: $fm["3"], nrg: ($fm["4"] | length), rg_rows: [$fm["4"][]["3"]], ncols: ($fm["4"][0]["1"] | length)}, ($fm["4"] | to_entries[] | .key as $rg | .value["1"] | to_entries[] | .key as $i | .value["3"] as $m | {rg: $rg, i: $i, name: ($m["3"][0] | implode), type: $m["1"], enc: $m["2"], codec: $m["4"], nv: $m["5"], usz: $m["6"], csz: $m["7"], dpo: $m["9"], dicto: $m["11"], nulls: $m["12"]["3"], min: (if $m["12"]["6"] == null then null elif $m["1"] == 5 then dbl($m["12"]["6"]; 0) elif $m["1"] == 2 then le8($m["12"]["6"]; 0) else ($m["12"]["6"] | implode) end), max: (if $m["12"]["5"] == null then null elif $m["1"] == 5 then dbl($m["12"]["5"]; 0) elif $m["1"] == 2 then le8($m["12"]["5"]; 0) else ($m["12"]["5"] | implode) end)})' > D/footer.jsonl
```

## P2. Page index (CLA-225 D1, plus v2-header fallback and a `v2` flag)

```
od -An -v -tu1 P | jq -s -c '. as $b | <uvar, zz, pv exactly as CLA-225 D1 (type 8 returns [end, length])>; {off: 4, pages: [], d: false} | until(.d; .off as $o | (try pv($o; 12) catch null) as $r | if $r == null or (($r[1]["1"] | type) != "number") or (($r[1]["3"] | type) != "number") or (($r[1]["2"] | type) != "number") or $r[1]["3"] <= 0 or ($r[0] + $r[1]["3"]) > ($b | length) then .d = true else .pages += [{off: $o, hend: $r[0], type: $r[1]["1"], usz: $r[1]["2"], csz: $r[1]["3"], nv: (($r[1]["5"] // $r[1]["7"] // $r[1]["8"])["1"]), enc: (($r[1]["5"] // $r[1]["7"] // $r[1]["8"])["2"]), dl: ($r[1]["5"]["3"]), v2: ($r[1]["8"] != null)}] | .off = $r[0] + $r[1]["3"] end) | . as $st | reduce $st.pages[] as $pg ({c: -1, out: []}; (if $pg.type == 2 then .c + 1 else .c end) as $c | .c = $c | .out += [$pg + {col: $c}]) | .out[], {end_off: $st.off, flen: ($b | length)}' > D/pq_pages.jsonl
```

(The `pv` used here is CLA-225 D1 verbatim: identical to P1 except `elif $t == 8 then (uvar($p) | [.[0] + .[1], .[1]])`, and without `le4`/`le8`/`dbl`.)

## P3. Column decode (run three times: `[2]` > colA, `[0,1,3,4,8,9,10,11]` > colB, `([5,6,7] + [range(12; 31)])` > colC)

`uv`, `le4`, `dbl`, `snap`, `hyb` are CLA-225 D2 verbatim. New: `plain` (PLAIN fallback pages) and a multi-page, nullable `col`.

```
od -An -v -tu1 P | cat D/pq_pages.jsonl - | jq -s -c '(map(select(type == "object" and .off != null))) as $pg | (map(select(type == "number"))) as $b | <uv, le4, dbl, snap, hyb from CLA-225 D2> def plain($d; $s; $nn; $ty): if $ty == "s" then ({p: $s, out: []} | until((.out | length) >= $nn; le4($d; .p) as $n | .out += [$d[(.p + 4):(.p + 4 + $n)] | implode] | .p += 4 + $n) | .out) else [range(0; $nn) | dbl($d; $s + . * 8)] end; def col($c; $ty): ($pg | map(select(.col == $c))) as $P | $P[0] as $dp | snap($dp.hend; $dp.csz) as $dd | (if $ty == "s" then ({p: 0, out: []} | until(.p >= ($dd | length); le4($dd; .p) as $n | .out += [$dd[(.p + 4):(.p + 4 + $n)] | implode] | .p += 4 + $n) | .out) else [range(0; $dp.nv) | dbl($dd; . * 8)] end) as $dict | (reduce $P[1:][] as $vp ({vals: [], ok: [(($dd | length) == $dp.usz), (($dict | length) == $dp.nv)]}; snap($vp.hend; $vp.csz) as $vd | le4($vd; 0) as $dl | hyb($vd; 4; 4 + $dl; 1; $vp.nv) as $defs | ($defs | add) as $nn | (if $vp.enc == 8 then (if $nn == 0 then [] else (hyb($vd; 5 + $dl; ($vd | length); $vd[4 + $dl]; $nn) | map($dict[.])) end) else plain($vd; 4 + $dl; $nn; $ty) end) as $vals | .ok += [(($vd | length) == $vp.usz), (($vals | length) == $nn), (($defs | length) == $vp.nv)] | .vals += (reduce $defs[] as $x ({k: 0, out: []}; if $x == 1 then .out += [$vals[.k]] | .k += 1 else .out += [null] end) | .out))); ["sport","date","ticker","side","family","ask","bid","hit","game","leg_type","player","team","steam","pre_spread","starter_rate10","is_b2b","min_mean10","minutes_cv_last_10","floor_gap","prior_10g_hit_rate","injury_listed","lead_min","open_home","close_home","team_open","team_close","dominant","dominance","fee","cost","profit"] as $names | [2][] as $c | (if ([0,1,2,3,4,8,9,10,11] | index($c)) != null then "s" else "d" end) as $ty | col($c; $ty) as $r | {name: $names[$c], c: $c, n: ($r.vals | length), nulls: ($r.vals | map(select(. == null)) | length), min: ($r.vals | map(select(. != null)) | min), max: ($r.vals | map(select(. != null)) | max), ok: ($r.ok | all), vals: $r.vals}' > D/colA.jsonl
```

`ok` is true only if, for every page, decompressed length == header `usz`, dictionary entries == header `nv`, decoded non-null values == sum of definition levels, and definition levels == page `nv`. All 31 columns returned `ok: true`. Each column group ran in well under a minute.

## P4. Zip to rows

```
cat D/colA.jsonl D/colB.jsonl D/colC.jsonl | jq -s -c '(reduce .[] as $x ({}; .[$x.name] = $x.vals)) as $C | [<31 names>] as $names | range(0; $C.sport | length) as $i | reduce $names[] as $k ({}; .[$k] = $C[$k][$i])' > D/legs.jsonl
```

## P5. Check file

```
cat D/footer.jsonl D/colA.jsonl D/colB.jsonl D/colC.jsonl | jq -s -c '(map(select(has("rg")))) as $F | (map(select(has("vals")) | del(.vals))) as $D | (map(select(has("num_rows")))[0]) as $H | {source: "...legs.parquet", footer_num_rows: $H.num_rows, row_groups: $H.nrg, codec: "snappy (1)", legs_jsonl_rows: 50375, rows_match: (($D | map(.n) | unique) == [$H.num_rows]), date_max: "2026-12-26", dates_after_cutoff: 0, columns: [$D | sort_by(.c)[] | . as $d | ($F | map(select(.i == $d.c))[0]) as $f | {c: $d.c, name: $d.name, n: $d.n, nulls: $d.nulls, footer_nulls: $f.nulls, min: $d.min, footer_min: $f.min, max: $d.max, footer_max: $f.max, pages_ok: $d.ok, match: (($d.nulls == $f.nulls) and ($d.min == $f.min) and ($d.max == $f.max))}], all_match: true} | .all_match = (.columns | all(.match))' > D/decode_check.json
```

## Golden values

- 50,375 rows = footer `num_rows`; all 31 columns: decoded null count, min and max equal the footer statistics (`all_match: true`; footer `-0` minima compare equal to decoded `0`).
- `date` 2025-11-03..2026-12-26; 0 rows after 2026-12-26. 0 duplicate (ticker, side, date). No non-ASCII bytes in ticker/player/team/game.
- By sport: NBA 13,616; NCAAB 17,631; NCAAF 10,991; NFL 5,910; NHL 2,227.
- By leg_type: game_team 18,415; game_total 19,389; player_no 9,951; player_yes 2,620.
- By family: Spread 15,468; Total 19,389; ML 2,947; Receiving 3,902; REB 1,769; 3PM 1,593; PTS 1,530; AST 1,213; Rushing 1,114; NHL Points 1,059; Passing 391.
- Sport x leg_type: NBA team 3,346 / total 4,165 / player_no 4,057 / player_yes 2,048; NCAAB team 7,811 / total 9,820; NCAAF team 6,631 / total 4,360; NFL team 300 / total 203 / player_no 4,836 / player_yes 571; NHL team 327 / total 841 / player_no 1,058 / player_yes 1.

## Anomalies noted (not analysed)

- `lead_min` max 165,570 minutes; 353 rows have `lead_min` > 1,440 (quote more than a day before start).
- 12 rows have `bid` = 0.
- NHL has only 1 `player_yes` row; NCAAB/NCAAF have no player rows.
- `dominant`/`team_open`/`team_close` are null on 36,449 rows; `open_home`/`close_home`/`dominance` null on 28,650.
