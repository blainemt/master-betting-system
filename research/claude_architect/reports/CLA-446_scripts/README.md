# CLA-446 scripts: MLB-03 post-mortem (barrel % and pull-air % vs park and wind)

Report: `../cla-446_failure_mode_and_post_mortem_review_barrel_and_pull_air_ball.md`.

Run 2026-12-27, 10:30 to about 11:00 PM PT, in the Claude Architect parallel runner (Worker 5). `python3` was refused ("requires approval"), so every pass below is an inline single-line `jq` program run from the repo root with absolute paths. No SQLite database was opened. No production file was edited.

`D` = `research/claude_architect/reports/CLA-446_scripts`, `S352` = `research/claude_architect/reports/CLA-352_scripts`, `S256` = `research/claude_architect/reports/CLA-256_scripts`, `S166` = `research/claude_architect/reports/CLA-166_scripts`. Type every path in full when re-running.

## Files

| File | Rows | What it is |
|---|---|---|
| `k_evt_2026.jsonl` | 28,034 | Decoded parquet columns 1 (`event_ticker`), 12 (`game_pk`), 26 (`date`), 25 (`pitcher`), 24 (`rung`) of `S166/kalshi_k_legs_2026_c.parquet`, with the row index `i`. |
| `k_evt_decode_checks.txt` | 1 | Per-column decode checks (dictionary length, page decompressed size, index bounds, nulls). All true. |
| `k_park_2026.jsonl` | 28,034 | `S256/k_legs_2026.jsonl` plus `ev`, `away`, `home`, `ok` (row-order key check), `nsp` (number of valid team splits). `ok` true and `nsp` = 1 on every row. |
| `res_a_flag_tables.jsonl` | 17 | Total-leg flag tables (wind, park, heat) on `S352/g352.jsonl`, 2024 + 2025 test seasons, against the CLA-121 market-only model M0. |
| `res_d_two_sided.jsonl` | 16 | Two-sided counterfactuals for the same rules: misses avoided, winners passed, net hits against an unflagged replacement, and the 2024-selected 2025 result. |
| `res_b_k_park_static.jsonl` | 5 | 2026 Kalshi strikeout legs by class: all, Coors (COL home), Sacramento (ATH home), the rest, and the four best and four worst home parks by excess. |
| `res_c_k_park_walkforward.json` | 1 | As-of park strikeout factor terciles (May to September 2026) by leg class. |
| `res_e_k_cells_clustered.jsonl` | 6 | Game-clustered and independent-null z for the Coors, Sacramento and all-park cells. |
| `res_f_k_park_tilt_wf.json` | 1 | Monthly walk-forward park tilt against the mid: fitted slope, Brier of mid and tilt per test month. |

## Programs (bodies exactly as run, one line each)

### Decode (background, about 5 minutes)

The CLA-256 decoder in `S256/README_parquet_decode.md` with two changes: the `dbl` function and every `"d"` column were dropped, and the final column list and row object were replaced by

```
[col(1; "s"), col(12; "i"), col(26; "s"), col(25; "i"), col(24; "i")] as $C | (($C | map({c, dictn, dict_ok, pages_ok, n: (.vals | length), nulls: (.vals | map(select(. == null)) | length)})) | stderr | empty), (range(0; 28034) as $i | {i: $i, ev: $C[0].vals[$i], game_pk: $C[1].vals[$i], date: $C[2].vals[$i], pitcher: $C[3].vals[$i], rung: $C[4].vals[$i]})
```

Command shape: `od -An -v -tu1 S166/kalshi_k_legs_2026_c.parquet | jq -s -c '<program>' > D/k_evt_2026.jsonl 2> D/k_evt_decode_checks.txt`.

### J: join park onto the strikeout legs

`cat D/k_evt_2026.jsonl S256/k_legs_2026.jsonl | jq -c -n '<J>' > D/k_park_2026.jsonl`

```
["AZ","ATH","ATL","BAL","BOS","CHC","CWS","CIN","CLE","COL","DET","HOU","KC","LAA","LAD","MIA","MIL","MIN","NYM","NYY","PHI","PIT","SD","SEA","SF","STL","TB","TEX","TOR","WSH"] as $T | reduce inputs as $r ({e: [], k: []}; if ($r|has("ev")) then .e += [$r] else .k += [$r] end) | . as $S | range(0; ($S.k|length)) as $i | $S.e[$i] as $e | $S.k[$i] as $k | ($e.ev | split("-")[1][11:]) as $t0 | (if ($t0|endswith("G1") or endswith("G2")) then $t0[0:(($t0|length) - 2)] else $t0 end) as $tm | ([range(2;4) as $L | select(($tm[0:$L] as $a | $T | index($a)) != null and ($tm[$L:] as $h | $T | index($h)) != null) | {away: $tm[0:$L], home: $tm[$L:]}]) as $sp | $k + {ev: $e.ev, ok: ($e.game_pk == $k.game_pk and $e.date == $k.date and $e.pitcher == $k.pitcher and $e.rung == $k.rung), away: ($sp[0].away // null), home: ($sp[0].home // null), nsp: ($sp|length)}
```

Event ticker layout: `KXMLBKS-<yy><MON><dd><hhmm><AWAY><HOME>[G1|G2]`, for example `KXMLBKS-26SEP271505CHCBOS` (CHC at BOS). The first run without the doubleheader strip left 171 rows unsplit.

### A: total-leg flag tables

`jq -c -s '<A>' S352/g352.jsonl > D/res_a_flag_tables.jsonl`

```
map(select(.pc != null)) as $G | def leg($r): if ($r|startswith("C")) then "C" else "F" end; def kk($r): ($r[1:2]|tonumber); def flag($r; $g): ($r|split("_")[1]) as $f | if $f == "out10" then $g.wc == "out10" elif $f == "in10" then $g.wc == "in10" elif $f == "outany" then ($g.wc == "out10" or $g.wc == "out_lt10") elif $f == "bay" then ($g.vn == "Oracle Park" or $g.vn == "Oakland Coliseum") elif $f == "roof" then $g.roof == true elif $f == "o10nb" then ($g.wc == "out10" and $g.vn != "Oracle Park" and $g.vn != "Oakland Coliseum") elif $f == "hot" then ($g.T >= 85 and $g.roof != true) elif $f == "coors" then $g.vn == "Coors Field" elif $f == "wrig" then $g.vn == "Wrigley Field" elif $f == "sutter" then $g.vn == "Sutter Health Park" else false end; def row($r; $g): kk($r) as $k | if leg($r) == "C" then {h: (if $g.tot > (($g.tl + $k)|floor) then 0 else 1 end), p: (1 - $g.pc[$k - 6])} else {h: (if $g.tot <= (($g.tl - $k)|floor) then 0 else 1 end), p: (1 - $g.pf[$k - 5])} end + {d: $g.d, y: $g.y, f: flag($r; $g)}; def summ(rows): (rows|length) as $n | if $n == 0 then {n: 0} else {n: $n, hit: ((rows|map(.h)|add)/$n*10000|round/100), pred: ((rows|map(.p)|add)/$n*10000|round/100), brier: ((rows|map((.h - .p)*(.h - .p))|add)/$n*100000|round/100000), z: ((rows|map(.h - .p)|add) / ((rows|group_by(.d)|map((map(.h - .p)|add) as $s | $s*$s)|add)|sqrt) * 100 | round / 100)} end; ["C7_out10","C8_out10","C9_out10","C8_outany","C8_o10nb","C8_bay","C8_roof","C8_hot","C8_coors","C8_wrig","C8_sutter","F6_in10","F5_in10","F6_hot","F6_coors","F6_wrig","F6_sutter"][] as $r | [$G[] | row($r; .)] as $R | {rule: $r, y24F: summ([$R[]|select(.y==2024 and .f)]), y25F: summ([$R[]|select(.y==2025 and .f)]), y25U: summ([$R[]|select(.y==2025 and (.f|not))]), allF: summ([$R[]|select(.f)]), allU: summ([$R[]|select(.f|not)])}
```

Rule names: `C<k>` = NO Over floor(close + k) + 0.5 (ceiling), `F<k>` = YES Over floor(close − k) + 0.5 (floor). `p` is M0 from CLA-121 (fit on earlier seasons only).

### D: two-sided counterfactuals

`jq -c '<D>' D/res_a_flag_tables.jsonl > D/res_d_two_sided.jsonl`

```
select(.allF.n > 0) | (.allF.n) as $n | {rule, nF: $n, misses_avoided: (($n*(100 - .allF.hit)/100)|round), winners_passed: (($n*.allF.hit/100)|round), net_hits_vs_unflagged_repl: (($n*(.allU.hit - .allF.hit)/100)*10|round/10), net_per_1000_pool_legs: ((($n*(.allU.hit - .allF.hit)/100) / ($n + .allU.n) * 1000)*100|round/100), wf_2024_excess: ((.y24F.hit - .y24F.pred)*100|round/100), wf_on_in_2025: ((.y24F.hit - .y24F.pred) < -1), net25_if_on: (if (.y24F.hit - .y24F.pred) < -1 then ((.y25F.n*(.y25U.hit - .y25F.hit)/100)*10|round/10) else 0 end), n25: .y25F.n}
```

`wf_2024_excess` is the 2024 flagged hit rate minus M0, in points (rounded to 0.01). A rule is switched on for 2025 when it is below −1 point.

### B: 2026 strikeout legs by park (static)

`jq -s -c '<B>' D/k_park_2026.jsonl > D/res_b_k_park_static.jsonl`

```
def cls: if .yes_ask_pre >= 0.9 then "F90" elif (1 - .yes_bid_pre) >= 0.9 then "C90" elif .yes_ask_pre >= 0.85 then "F85" elif (1 - .yes_bid_pre) >= 0.85 then "C85" elif .rung >= 8 then "RT" else "mid" end; def hp: if (cls|startswith("C")) then {h: (1 - .y), p: (1 - .mid)} else {h: .y, p: .mid} end; def summ(r): (r|length) as $n | if $n == 0 then null else {n: $n, hit: ((r|map(.h)|add)/$n*10000|round/100), mid: ((r|map(.p)|add)/$n*10000|round/100), z: ((r|map(.h - .p)|add) / (((r|group_by(.d)|map((map(.h - .p)|add) as $s | $s*$s)|add)|sqrt) + 0.000001) * 100 | round / 100)} end; map(. + {c: cls, d: .date} + hp) as $L | ["F90","C90","F85","C85","RT"][] as $c | [$L[]|select(.c == $c)] as $R | {c: $c, all: summ($R), COL: summ([$R[]|select(.home=="COL")]), ATH: summ([$R[]|select(.home=="ATH")]), nonCOLATH: summ([$R[]|select(.home!="COL" and .home!="ATH")]), byhome: ($R|group_by(.home)|map({k: .[0].home, n: length, ex: (((map(.h - .p)|add)/length)*1000|round/10)})|sort_by(.ex)|[.[0:4][], .[-4:][]])}
```

### C: as-of park factor terciles (walk-forward)

`jq -s -c '<C>' D/k_park_2026.jsonl > D/res_c_k_park_walkforward.json`

```
def cls: if .yes_ask_pre >= 0.9 then "F90" elif (1 - .yes_bid_pre) >= 0.9 then "C90" elif .yes_ask_pre >= 0.85 then "F85" elif (1 - .yes_bid_pre) >= 0.85 then "C85" else "x" end; . as $L | ($L|group_by(.game_pk*1000000 + .pitcher) | map({d: .[0].date, home: .[0].home, s: (map(.y - .mid)|add)})) as $P | ($P|map(.d)|unique) as $D | (reduce $D[] as $d ({}; . as $acc | .[$d] = ($P|map(select(.d < $d))|group_by(.home)|map({key: .[0].home, value: ((map(.s)|add) / (length + 60))})|from_entries))) as $F | [$L[] | select(.date >= "2026-05-01") | cls as $c | select($c != "x") | (if ($c|startswith("C")) then {h: (1 - .y), p: (1 - .mid)} else {h: .y, p: .mid} end) + {c: $c, d: .date, home: .home, pf: ($F[.date][.home] // 0)}] as $R | ($R|map(.pf)|sort) as $q | ($q[(($q|length)/3)|floor]) as $t1 | ($q[(2*($q|length)/3)|floor]) as $t2 | def summ(r): (r|length) as $n | if $n == 0 then null else {n: $n, hit: ((r|map(.h)|add)/$n*10000|round/100), mid: ((r|map(.p)|add)/$n*10000|round/100), z0: (((r|map(.h - .p)|add) / ((r|map(.p*(1 - .p))|add)|sqrt))*100|round/100), zd: ((r|map(.h - .p)|add) / (((r|group_by(.d)|map((map(.h - .p)|add) as $s | $s*$s)|add)|sqrt) + 0.000001) * 100 | round / 100)} end; {t1: ($t1*1000|round/1000), t2: ($t2*1000|round/1000), out: [["F90","C90","F85","C85"][] as $c | {c: $c, lo: summ([$R[]|select(.c==$c and .pf < $t1)]), md: summ([$R[]|select(.c==$c and .pf >= $t1 and .pf < $t2)]), hi: summ([$R[]|select(.c==$c and .pf >= $t2)])}]}
```

Park factor at date d = sum over strictly earlier pitcher-games at that home park of s / (n + 60), where s = sum over the pitcher-game's quoted rungs of (y − mid). The tercile cut points are pooled over the test window, which is a mild look-ahead on the cut points only (the factor itself is as-of); a fixed cut gives the same ordering.

### E: clustered cells

`jq -s -c '<E>' D/k_park_2026.jsonl > D/res_e_k_cells_clustered.jsonl`

```
def cls: if .yes_ask_pre >= 0.9 then "F90" elif (1 - .yes_bid_pre) >= 0.9 then "C90" elif .yes_ask_pre >= 0.85 then "F85" elif (1 - .yes_bid_pre) >= 0.85 then "C85" elif .rung >= 8 then "RT" else "x" end; def zg(r): (r|map(.h - .p)|add) / (((r|group_by(.game_pk)|map((map(.h - .p)|add) as $s | $s*$s)|add)|sqrt) + 0.000001); def zn(r): (r|map(.h - .p)|add) / ((r|map(.p*(1 - .p))|add)|sqrt); [.[] | cls as $c | select($c != "x") | (if ($c|startswith("C")) then {h: (1 - .y), p: (1 - .mid)} else {h: .y, p: .mid} end) + {c: $c, game_pk, home, pitcher}] as $R | [["F90","COL"],["C90","COL"],["C85","COL"],["RT","ATH"],["C90","ALL"],["F90","ALL"]][] as $q | [$R[]|select(.c == $q[0] and ($q[1] == "ALL" or .home == $q[1]))] as $S | {cell: $q, n: ($S|length), games: ($S|map(.game_pk)|unique|length), pitchers: ($S|map(.pitcher)|unique|length), ex_pts: ((($S|map(.h - .p)|add)/($S|length))*10000|round/100), z_game: (zg($S)*100|round/100), z_null_indep: (zn($S)*100|round/100)}
```

Trap: a cell where every leg hit (Coors F90, 47 of 47) has a realized-residual clustered SE that is far too small, so `z_game` = 5.67 there is meaningless; quote `z_null_indep` (2.16) instead.

### F: monthly walk-forward park tilt

`jq -s -c '<F>' D/k_park_2026.jsonl > D/res_f_k_park_tilt_wf.json`

```
def cls: if .yes_ask_pre >= 0.9 then "F90" elif (1 - .yes_bid_pre) >= 0.9 then "C90" elif .yes_ask_pre >= 0.85 then "F85" elif (1 - .yes_bid_pre) >= 0.85 then "C85" else "x" end; . as $L | ($L|group_by(.game_pk*1000000 + .pitcher) | map({d: .[0].date, home: .[0].home, s: (map(.y - .mid)|add)})) as $P | ($P|map(.d)|unique) as $D | (reduce $D[] as $d ({}; .[$d] = ($P|map(select(.d < $d))|group_by(.home)|map({key: .[0].home, value: ((map(.s)|add) / (length + 60))})|from_entries))) as $F | [$L[] | cls as $c | select($c != "x") | (if ($c|startswith("C")) then {h: (1 - .y), p: (1 - .mid), sg: -1} else {h: .y, p: .mid, sg: 1} end) + {c: $c, m: .date[0:7], x: ((if ($c|startswith("C")) then -1 else 1 end) * ($F[.date][.home] // 0))}] as $R | [["2026-05","2026-06","2026-07","2026-08","2026-09"][] as $m | [$R[]|select(.m < $m)] as $tr | [$R[]|select(.m == $m)] as $te | (($tr|map(.x*(.h - .p))|add) / ($tr|map(.x*.x)|add)) as $b | {m: $m, ntr: ($tr|length), nte: ($te|length), beta: ($b*1000|round/1000), brier_mid: (($te|map((.h - .p)*(.h - .p))|add)/($te|length)*1000000|round/1000000), brier_tilt: (($te|map(((.p + $b*.x) | if . > 0.995 then 0.995 elif . < 0.005 then 0.005 else . end) as $q | (.h - $q)*(.h - $q))|add)/($te|length)*1000000|round/1000000)}] | . as $M | {months: $M, total_delta_millionths: (($M|map((.brier_tilt - .brier_mid)*.nte)|add) / ($M|map(.nte)|add) * 1000000 | round), per_month_delta: ($M|map(((.brier_tilt - .brier_mid)*1000000)|round))}
```

### Ticket arithmetic

`jq -n -c '{geo_leg: (pow(0.0093; 1/9)*10000|round/10000), p_all9_at_0595: (pow(0.595;9)*100000|round/100000), p_ge6: ([range(6;10) as $k | (reduce range(0;$k) as $i (1; . * (9 - $i) / ($i + 1))) * pow(0.595;$k) * pow(0.405; 9 - $k)]|add*1000|round/1000)}'`

## Coverage facts found

- `S352/g352.jsonl` (and so CLA-352's rule tests) holds no Sutter Health Park game: `S167/wx.jsonl` and `S257/gw.jsonl` have its 81 games of 2025, but the closing-total join dropped all of them. 2025 also stops at 2025-08-16 (1,649 games).
- No MLB leg is present in `research/loss_autopsy/legs_all.jsonl`, `leg_misses.jsonl`, `legs_context.jsonl`, `legs_causal_tags.jsonl`, `research/forward_tracker/log.jsonl` or `results.jsonl` (grep count of `KXMLB` = 0 in each).
- `data/real_kalshi_combos.jsonl` holds one MLB ticket (`KXMVECROSSCATEGORY-S20262329A4453E6-68983F1FB46`, settled 2026-09-24 UTC); its leg grades and three counterfactual rows in `research/loss_autopsy/counterfactuals_all.jsonl` are the whole placed-MLB record. The `MLB` substring in the Nov 2 SAFE25 ticket id is part of a random ticker, not baseball.
