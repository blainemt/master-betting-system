# CLA-186 scripts and reproduction

Every number in the CLA-186 report came from single-line `jq` programs pasted inline. The runner refused `python3` (both `-c` and a script file), so `cla186_conformal_shadow.py` was **never executed**. No database was opened and no parquet was read. Run from the repo root. `S` stands for `research/claude_architect/reports/CLA-186_scripts` and `R` for `research/claude_architect/reports`; type both in full where shell variables are refused.

## Files

| File | Rows | What it is |
|---|---:|---|
| `base.jsonl` | 26,977 | Tracked Kalshi legs Dec 3-26: `CLA-103_scripts/panel_trk.jsonl` (25,712, Dec 3-25) plus `CLA-173_scripts/dec26.jsonl` (1,265). Fields `d` slate date, `sp`, `fam`, `sd`, `a` last pregame ask, `m` mid, `c` production `cal_p`, `y`, `g` game id, `h` 1 = Dec 26 row |
| `wf_mid.jsonl` | 18,208 | Walk-forward test legs (Dec 10-26, mid >= 0.50, quote width <= 5c), score = mid. Adds `ct` mid in whole cents, `hb` mid in half cents, `cat` sport and side, gate thresholds in cents (`l90`, `l95` Wilson; `lc90`, `lc95` date-clustered; `ml90`, `ml95` per class, `mok` class has 3+ earlier dates), Venn-Abers bounds (`p0`, `p1` pooled; `q0`, `q1` per class), `ncat` class calibration legs |
| `wf_c.jsonl` | 8,977 | Same walk-forward with score = `cal_p` (test legs with `cal_p` >= 0.85); `p0`, `p1`, `q0`, `q1` |
| `wf_plc.jsonl` | 6,872 | Placed legs (`CLA-103_scripts/panel_plc.jsonl`), test dates Nov 8-Dec 25, score = ask. `cat` is `PROT_YES`, `YES_PROP`, `NO_PROP`, `LINE_yes`, `LINE_no`; thresholds `l90`, `lc90`, `l95`, `ml90`, `mok` |
| `wf_tails.jsonl` | 146,888 | Tail-booster test rows (date- or week-keyed sources of `CLA-183_scripts/tails.jsonl` and `tails_rt.jsonl`, q >= 0.90) with Venn-Abers bounds fit on earlier time blocks; `f` block 1-4 |
| `wf_tails_bb.jsonl` | 19,038 | Same for the NBA and NCAAB game-line sources after joining game dates from `CLA-073_scripts/nba27.jsonl` and `CLA-044_scripts/analysis_2027.jsonl`; `cl` is the date, `gid` the game |
| `cla186_conformal_shadow.py` | | Prototype of report section 8. **Not executed.** |

## Shared definitions (paste in front of the programs below)

```
def wl($k; $n; $z): if $n == 0 then 0 else ($k / $n) as $p | (($p + $z * $z / (2 * $n) - $z * ((($p * (1 - $p) / $n) + ($z * $z / (4 * $n * $n))) | sqrt)) / (1 + $z * $z / $n)) end;
def pav: reduce .[] as $p ([]; . + [{n: $p.n, k: $p.k, x0: $p.x, x1: $p.x}] | until((length < 2) or ((.[-2].k * .[-1].n) <= (.[-1].k * .[-2].n)); (.[-2] as $a | .[-1] as $b | .[0:-2] + [{n: ($a.n + $b.n), k: ($a.k + $b.k), x0: $a.x0, x1: $b.x1}])));
def at($x): (map(select(.x0 <= $x and .x1 >= $x)) | first) as $b | if $b == null then null else ($b.k / $b.n) end;
def hist: group_by(.hb) | map({x: .[0].hb, n: length, k: (map(.y) | add)});
def va($h; $x): (([$h[] | select(.x != $x)] + [(($h | map(select(.x == $x)) | first) // {x: $x, n: 0, k: 0})]) | sort_by(.x)) as $base | [($base | map(if .x == $x then .n += 1 else . end) | pav | at($x)), ($base | map(if .x == $x then (.n += 1 | .k += 1) else . end) | pav | at($x))];
def cumb: group_by(.d) | map({key: .[0].d, value: (. as $r | reduce range(80; 100) as $l ({}; .[($l | tostring)] = {n: ([$r[] | select(.ct >= $l)] | length), k: ([$r[] | select(.ct >= $l) | .y] | add // 0)}))}) | from_entries;
def ltt($cum; $ds; $tau; $mode): reduce range(97; 79; -1) as $l ({ok: true, lam: null}; if .ok then ([$ds[] | ($cum[.][($l | tostring)] // {n: 0, k: 0})] as $v | (($v | map(.n) | add) // 0) as $N | (($v | map(.k) | add) // 0) as $K | (if $N == 0 then 0 elif $mode == "iid" then wl($K; $N; 1.2816) else (($K / $N) as $p | ($v | length) as $D | ($p - 1.2816 * ((($D / ($D - 1)) * ($v | map((.k - $p * .n) | . * .) | add)) | sqrt) / $N)) end) as $lb | if $lb >= $tau then .lam = $l else .ok = false end) else . end) | .lam;
def cs(f): (map(f) | add / length) as $mu | (group_by(.d) | map((map(f) | add) - $mu * length)) as $r | {n: length, mu: $mu, se: (if ($r | length) > 1 then (((($r | length) / (($r | length) - 1)) * ($r | map(. * .) | add)) | sqrt) / length else null end)};
def pv: (.p1 / (1 - .p0 + .p1));
def qv: (.q1 / (1 - .q0 + .q1));
def topn($N): (sort_by(0 - .m)) as $s | if $N == 0 then 0 else $s[$N - 1].m as $v | ([$s[] | select(.m > $v)]) as $ab | ([$s[] | select(.m == $v)]) as $ti | ((($ab | map(.y) | add) // 0) + ($N - ($ab | length)) * (($ti | map(.y) | add) / ($ti | length))) end;
```

- `wl` is the one-sided Wilson lower bound (z = 1.2816, 90% one-sided).
- `pav` is pool-adjacent-violators on a histogram sorted by score; `va` returns the Venn-Abers pair `[p0, p1]` for score bin `$x` (isotonic fit with the test point added as a miss, then as a hit). The point value is `p1 / (1 - p0 + p1)`.
- `ltt` is the fixed-sequence gate: walk the threshold down from 97c in 1c steps and stop at the first threshold whose set (score >= threshold) fails `lower bound >= target`. `"iid"` uses Wilson, `"cl"` uses the date-clustered ratio-estimator bound.
- `cs` is a mean with a date-clustered standard error. `topn` is the expected hits of the top N legs by mid with ties shared.

## P1. Base panel

```
jq -c 'if has("mk") then {d, sp, fam: .mk, sd, a, m: (((.a + .b) * 500 | round) / 1000), c, y, g, h: 1} else select(.m != null) | {d, sp, fam, sd, a, m, c, y, g, h: 0} end' R/CLA-103_scripts/panel_trk.jsonl R/CLA-173_scripts/dec26.jsonl > S/base.jsonl
```

## P2. Walk-forward gate and Venn-Abers, score = mid (`jq -s -c '<defs> <P2>' S/base.jsonl > S/wf_mid.jsonl`)

```
(map(select((.a - .m) <= 0.0251 and .m >= 0.5) | . + {ct: ((.m * 100 + 0.000001) | floor), hb: ((.m * 200) | round), cat: (.sp + "|" + .sd)})) as $R | ($R | map(.d) | unique) as $D | ($R | cumb) as $CP | ($R | group_by(.cat) | map({key: .[0].cat, value: cumb}) | from_entries) as $CM | range(7; ($D | length)) as $i | $D[$i] as $td | $D[0:$i] as $ds | ($R | map(select(.d < $td))) as $cal | ($cal | hist) as $hp | ($cal | group_by(.cat) | map({key: .[0].cat, value: {n: length, h: hist}}) | from_entries) as $hm | ltt($CP; $ds; 0.90; "iid") as $l90 | ltt($CP; $ds; 0.95; "iid") as $l95 | ltt($CP; $ds; 0.90; "cl") as $lc90 | ltt($CP; $ds; 0.95; "cl") as $lc95 | ($R | map(select(.d == $td))) as $te | ($te | map(.hb) | unique | map({key: tostring, value: va($hp; .)}) | from_entries) as $vp | ($te | group_by(.cat) | map(.[0].cat as $c | ([$ds[] | select($CM[$c][.] != null)]) as $dc | {key: $c, value: {l90: (if ($dc | length) >= 3 then ltt($CM[$c]; $dc; 0.90; "iid") else null end), l95: (if ($dc | length) >= 3 then ltt($CM[$c]; $dc; 0.95; "iid") else null end), ok: (($dc | length) >= 3), va: (if (($hm[$c].n // 0) >= 300) then (map(.hb) | unique | map({key: tostring, value: va($hm[$c].h; .)}) | from_entries) else null end)}}) | from_entries) as $mm | $te[] | (.hb | tostring) as $hk | . + {l90: $l90, l95: $l95, lc90: $lc90, lc95: $lc95, mok: $mm[.cat].ok, ml90: $mm[.cat].l90, ml95: $mm[.cat].l95, p0: $vp[$hk][0], p1: $vp[$hk][1], q0: (($mm[.cat].va // $vp)[$hk][0]), q1: (($mm[.cat].va // $vp)[$hk][1]), ncat: ($hm[.cat].n // 0)}
```

`$CM` is built from all dates but `ltt` only ever reads the dates in `$ds` (strictly earlier than the test date), so nothing later than the test date enters a threshold.

Selection sets used in the report: naive `ct >= 90`; pooled gate `l90 != null and ct >= l90`; clustered gate with `lc90`; per-class gate `if mok then (ml90 != null and ct >= ml90) else (l90 != null and ct >= l90) end`; Venn-Abers lower bound `p0 >= 0.9` (pooled) or `q0 >= 0.9` (per class). Same with 95.

## P3. Score = `cal_p` (`wf_c.jsonl`)

P2 with `hb: ((.c * 200) | floor)`, the filter `.c >= 0.5`, test legs `.c >= 0.85`, and only the Venn-Abers part.

## P4. Placed legs (`wf_plc.jsonl`)

`ltt`, `cumb`, `wl` as above, then:

```
(map(select(.a >= 0.5 and .a < 1) | . + {m: .a, ct: ((.a * 100 + 0.000001) | floor), cat: (if .prot then "PROT_YES" elif (.fam | test("SPREAD|TOTAL|GAME|WIN")) then ("LINE_" + .sd) elif .sd == "yes" then "YES_PROP" else "NO_PROP" end)})) as $R | ($R | map(.d) | unique) as $D | ($R | cumb) as $CP | ($R | group_by(.cat) | map({key: .[0].cat, value: cumb}) | from_entries) as $CM | range(10; ($D | length)) as $i | $D[$i] as $td | $D[0:$i] as $ds | ltt($CP; $ds; 0.90; "iid") as $l90 | ltt($CP; $ds; 0.90; "cl") as $lc90 | ltt($CP; $ds; 0.95; "iid") as $l95 | ($R | map(select(.d == $td))) as $te | ($te | group_by(.cat) | map(.[0].cat as $c | ([$ds[] | select($CM[$c][.] != null)]) as $dc | {key: $c, value: {ok: (($dc | length) >= 3), l90: (if ($dc | length) >= 3 then ltt($CM[$c]; $dc; 0.90; "iid") else null end)}}) | from_entries) as $mm | $te[] | . + {l90: $l90, lc90: $lc90, l95: $l95, mok: $mm[.cat].ok, ml90: $mm[.cat].l90}
```

Class-certificate rule (report section 6.10): `def r2: (if (.mok and .ml90 != null and .ml90 <= 90) then (.ct >= 90) else (.ct >= 95) end);`

## P5. Tail boosters (`wf_tails.jsonl`, `wf_tails_bb.jsonl`)

Per source: sort the cluster keys, cut into five chronological blocks, test blocks 2-5 with a Venn-Abers fit on every row of the earlier blocks (0.5c bins of `q`), keep test rows with `q >= 0.9`.

```
group_by(.src) | map(select(.[0].cl | test("^20"))) | map(.[0].src as $s | (map(.cl) | unique) as $C | ($C | length) as $nc | [range(1; 5) as $f | ($C[(($nc * $f / 5) | floor)]) as $lo | (if $f == 4 then "~" else $C[(($nc * ($f + 1) / 5) | floor)] end) as $hi | (map(select(.cl < $lo)) | group_by((.q * 200) | floor) | map({x: ((.[0].q * 200) | floor), n: length, k: (map(.y) | add)})) as $h | (map(select(.cl >= $lo and .cl < $hi and .q >= 0.9))) as $te | ($te | map((.q * 200) | floor) | unique | map({key: tostring, value: va($h; .)}) | from_entries) as $v | $te[] | (((.q * 200) | floor) | tostring) as $k | {src: $s, cl, q, y, f: $f, ncal: ($h | map(.n) | add), p0: $v[$k][0], p1: $v[$k][1]}]) | flatten | .[]
```

For the game-id sources, first map `cl` to a date: `cat R/CLA-044_scripts/analysis_2027.jsonl R/CLA-073_scripts/nba27.jsonl R/CLA-183_scripts/tails.jsonl | jq -c -n '(reduce inputs as $r ({mp: {}, rows: []}; if ($r | has("src")) then (if ($r.cl | test("^40")) then .rows += [$r] else . end) elif ($r | has("day")) then .mp[$r.id] = $r.day else .mp[$r.id] = $r.d[0:10] end)) | .mp as $m | (.rows | map(. + {gid: .cl, cl: $m[.cl]})) | ...'` then the same block program. All 23,532 game-id rows found a date.

## P6. Dabble and Kelly

- Dabble: `R/CLA-111_scripts/wf_legs.jsonl`, rows with `pm`, `p` and `y`; Venn-Abers on `pm` in 2.5c bins, test dates from the fifth date on.
- Kelly: `R/CLA-101_scripts/tickets.jsonl`, tickets with `gc == true`, `nu == 0`, an ask on every leg and core sports only. `M = contracts / stake`, `Pa` = product of asks, `Pm` = product of `(ask - 0.01)`, `Pc` = product of logged `p`; Kelly fraction `(P * M - 1) / (M - 1)`.

## Golden values

| Check | Value |
|---|---|
| `base.jsonl` rows, dates | 26,977, 21 |
| `wf_mid.jsonl` rows, test dates | 18,208, 14 |
| Pooled gate thresholds, Dec 10 | `l90` 83, `l95` 94, `lc90` 84, `lc95` null |
| Pooled Venn-Abers at mid 0.965, Dec 10 | `p0` 0.963964, `p1` 0.966216 |
| Naive mid >= 0.90, test legs | 5,748 legs, 5,406 hits (94.05%) |
| Pooled gate at 0.90 | 10,470 legs, 90.52% |
| Brier, mid >= 0.90: mid, pooled Venn-Abers, per-class Venn-Abers | 0.05545, 0.05551, 0.05571 |
| Top-16 by mid, one leg per game | 203 of 209 |
| Placed `PROT_YES` at ask >= 0.90 | 264 legs, 87.50% against 93.25c |
| Tails, date-keyed sources | 146,888 test rows, Brier difference +0.00053 (SE 0.00011) |
| Kelly panel | 381 tickets, 7 wins, 14.00 expected at asks |

## Traps met

- A fixed-sequence gate that starts at 97c certifies nothing for a class with few legs at 97c+ (NBA YES and NHL NO here), whatever its hit rate lower down. Report per-class "no certificate" separately from "certificate failed".
- Venn-Abers on a scalar score is an isotonic map: it cannot re-rank legs, so any hit-rate change it shows comes from moving the cut, not from information. Always add the equal-count comparison (`topn`).
- `CLA-101_scripts/tickets.jsonl`: the `pnl` field sums to $57.66 more loss than payout minus stake on the 381-ticket panel (losing tickets whose recorded loss exceeds the recorded stake). Use `contracts` and `stake`.
- `CLA-183_scripts/tails.jsonl` keys the NBA and NCAAB game-line sources by ESPN game id, which is not chronological; join a date before any time split.
