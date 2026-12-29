# CLA-129 helper files and programs

Read-only against repo data; writes only into this folder. Run from the repo root. Every `jq` program is one line with no apostrophes because the parallel runner refuses Python, DuckDB, `jq -f` and multi-line programs. The copies below were pasted from the session; they could not be re-run from this file (no `jq -f`). Where Python is available, port them; the logic is the specification. Paths are relative to `research/claude_architect/reports/` unless they start with `data/`.

## Inputs

- `CLA-066_scripts/pg.jsonl` — nflverse weekly player-game rows 2020–2026 (`st == "REG"` rows used; 35,822).
- `CLA-118_scripts/j2.jsonl` — 9,366 eligible WR/TE player-games per market with CLA-081 walk-forward rung probabilities (`p2`), outcomes (`y`), baseline mean (`mu`), `vol4`, opponent twins (`z`, includes `z.adot`).
- `CLA-081_scripts/gm.jsonl` — game table (closing spread `sp`, total `tot`, date `day`).
- `CLA-086_scripts/nfl_wf_legs.jsonl` — walk-forward tail-total and tail-spread legs (`c` class, `y`, `p1`).
- `CLA-088_scripts/legs_u.jsonl` — Dabble unique legs.
- `data/_guardian_paid_feeds/pff/2026-12-26/receiving_summary.csv` — PFF snapshot.

Not readable in this session: `/workspace/nfl_cos050_051/raw/ftn_charting_*.csv` (outside the allowed directory).

## Outputs

| File | Rows | Content |
|---|---:|---|
| `j3.jsonl` | 18,733 | Row 1: `{kind:"hdr", pi, pq, pt, xc}` (constants). Then every `j2.jsonl` row plus `c` = `{t8, t16, cr8, croe8, croe16, qcr, qcpoe, qa, tcx, dq, ecp, eco, f_croe, okqb}` |
| `e1_recy.jsonl`, `e1_rec.jsonl` | 66 each | Add-on test per rung `k` and feature `f`: `n`, `C` clusters, `hit`, `br_raw`, `br_rc` (recalibrated baseline Brier), `d1e4` (ΔBrier ×10⁻⁴, positive = better), `se1e4`, `t`, `cs` (fold coefficients 2023..2026) |
| `e1_volume_control.jsonl` | 48 | `[market, rung, test, n, d1e4, se1e4, t, fold coefficients]` for `vol4`, `eco`, `xrec` (= `vol4` × `cr8`), `ecp_after_vol4` |
| `e1_altk.jsonl` | 48 | Same layout for `croe16_k`, `croe8_k`, `hot_k`, `cr8_k` (shrinkage 234 WR / 92 TE) |
| `e2_region_addon.jsonl` | 24 | Add-on test on `F90` and `C90` legs: `br_raw`, `br_ic` (intercept-only recalibration), `d1e4`, `t`, `cs` |
| `cells.jsonl` | 60 | Key `market|region|feature`; `cells` = per tercile `[n, mean p, hit, gap, clustered SE of gap, Brier]`; `hl` = `[high − low residual, SE, t, raw hit difference]` |
| `cells_altk.jsonl` | 16 | Same for `hot_k`, `croe16_k`; cells are `[n, mean p, hit]`, `hl` = `[diff, SE, t]` |
| `cells_by_season.jsonl` | 72 | `[market, region, feature, season, n_low, hit_low, p_low, n_high, hit_high, p_high]`; rows with `"rung"` split `C90` by rung index; rows with `"okqb"` split `F90` by expected-starter flag (low-`ecp` third, then the rest) |
| `calib_bands.jsonl` | 16 | `[market, side, band, all, cold-cr8 third, rest]`, each `[n, mean p, hit, gap, SE, Brier]` |
| `pff_validity.json` | 1 | PFF snapshot descriptives, twin correlations, leak slopes `[slope per SD, SE, t, n]` |
| `tail_totals.jsonl` | 69 | `[class, feature, n, [[n, p, hit] × 3 terciles], high − low residual, SE, t]`; features `qs` (sum of both starters' `qcpoe`), `rs` (sum of `qcr`), `qmin` |

Region codes: `F90` YES at the highest rung with `p2 ≥ 0.90`; `F95` first rung with `p2 ≥ 0.95`; `C90` NO at the lowest rung index ≥ 2 with `p2 ≤ 0.10`; `B4` / `B5` YES at rung index 4 / 5 with `p2` in 0.10–0.45 / 0.08–0.45. Rungs by index: yards 15, 25, 40, 50, 75, 100, 125; receptions 2, 3, 4, 5, 6, 8, 10.

## B1. Feature build (`j3.jsonl`)

```
cat research/claude_architect/reports/CLA-066_scripts/pg.jsonl research/claude_architect/reports/CLA-118_scripts/j2.jsonl | jq -s -c 'def sm(f): map(f) | add // 0; (map(select(.st == "REG"))) as $PG | ($PG | group_by(.g + "|" + .tm) | map({key: (.[0].g + "|" + .[0].tm), value: {g: .[0].g, tm: .[0].tm, t: (.[0].s * 100 + .[0].w), s: .[0].s, att: sm(.att), cmp: sm(.cmp), tgt: sm(.tgt), rec: sm(.rec), qb: ((map(select(.att > 0)) | max_by(.att) | .pid) // null)}}) | from_entries) as $TGM | ([$TGM[]] | group_by(.tm) | map(sort_by(.t) | . as $a | [range(0; length) | . as $i | {key: ($a[$i].g + "|" + $a[$i].tm), value: (if $i > 0 then $a[$i - 1].qb else null end)}]) | add | from_entries) as $EQB | ($PG | map(select(.pos == "QB" and .att > 0)) | group_by(.pid) | map({key: .[0].pid, value: (map({t: (.s * 100 + .w), att, cmp, cpoe}) | sort_by(.t))}) | from_entries) as $QH | ($PG | map(select(.pos == "WR" or .pos == "TE") | {pid, pos, g, tm, s, t: (.s * 100 + .w), tgt, rec, ray})) as $RR | ($RR | group_by(.pid) | map({key: .[0].pid, value: sort_by(.t)}) | from_entries) as $RH | ($RR | map(select(.s <= 2021))) as $L | (reduce ("WR", "TE") as $k ({}; ($L | map(select(.pos == $k))) as $l | .[$k] = (($l | sm(.rec)) / ($l | sm(.tgt))))) as $PI | ($PG | map(select(.s <= 2021))) as $L2 | (($L2 | sm(.cmp)) / ($L2 | sm(.att))) as $PQ | (($L2 | sm(.rec)) / ($L2 | sm(.tgt))) as $PT | (reduce ("WR", "TE") as $k ({}; ($L | map(select(.pos == $k)) | group_by(.pid + "|" + (.s | tostring)) | map({w: sm(.tgt), r: sm(.rec), y: sm(.ray)}) | map(select(.w >= 30) | {w, c: (.r / .w), a: (.y / .w)})) as $ps | ($ps | sm(.w)) as $W | (($ps | sm(.w * .a)) / $W) as $ma | (($ps | sm(.w * .c)) / $W) as $mc | (($ps | sm(.w * (.a - $ma) * (.c - $mc))) / ($ps | sm(.w * (.a - $ma) * (.a - $ma)))) as $b | .[$k] = {a: ($mc - $b * $ma), b: $b, n: ($ps | length)})) as $XC | ({kind: "hdr", pi: $PI, pq: $PQ, pt: $PT, xc: $XC}), (.[] | select(.mk != null and .kind == null) | . as $r | ($r.s * 100 + $r.w) as $t | ($RH[$r.pid] // []) as $all | ($all | map(select(.t < $t and .s >= $r.s - 1))) as $hp | ($hp | .[-8:]) as $h8 | ($hp | .[-16:]) as $h16 | ($all | map(select(.s == $r.s))) as $fs | $PI[$r.k] as $pi | $XC[$r.k] as $xc | (if $r.k == "TE" then 195 else 47 end) as $kk | ($h8 | sm(.tgt)) as $t8 | ($h8 | sm(.rec)) as $r8 | ($h8 | sm(.ray)) as $a8 | ($h16 | sm(.tgt)) as $t16 | ($h16 | sm(.rec)) as $r16 | ($h16 | sm(.ray)) as $a16 | ($xc.a + $xc.b * (if $t8 > 0 then ($a8 / $t8) else 9 end)) as $x8 | ($xc.a + $xc.b * (if $t16 > 0 then ($a16 / $t16) else 9 end)) as $x16 | ($fs | sm(.tgt)) as $tf | ($fs | sm(.rec)) as $rf | ($fs | sm(.ray)) as $af | ($xc.a + $xc.b * (if $tf > 0 then ($af / $tf) else 9 end)) as $xf | $EQB[$r.g + "|" + $r.tm] as $eqb | ($QH[$eqb // "none"] // [] | map(select(.t < $t)) | .[-8:]) as $qh | ($qh | sm(.att)) as $qa | (if $qa >= 60 then ((($qh | sm(.cmp)) + 150 * $PQ) / ($qa + 150)) else null end) as $qcr | (if $qa >= 60 then (($qh | sm((.cpoe // 0) * .att)) / ($qa + 150)) else null end) as $qcpoe | ($h8 | map($TGM[.g + "|" + .tm] // empty)) as $wt | ((($wt | sm(.rec)) - $r8 + 150 * $PT) / (($wt | sm(.tgt)) - $t8 + 150)) as $tcx | ((($wt | sm(.cmp)) + 150 * $PQ) / (($wt | sm(.att)) + 150)) as $wcr | ($x8 + (($r16 - $t16 * $x16) / ($t16 + $kk)) + (if $qcr != null then ($qcr - $PQ) else 0 end)) as $ecp | $r + {c: {t8: $t8, t16: $t16, cr8: (($r8 + $kk * $pi) / ($t8 + $kk)), croe8: (($r8 - $t8 * $x8) / ($t8 + $kk)), croe16: (($r16 - $t16 * $x16) / ($t16 + $kk)), qcr: $qcr, qcpoe: $qcpoe, qa: $qa, tcx: $tcx, dq: (if $qcr != null then ($qcr - $wcr) else null end), ecp: $ecp, eco: ($r.vol4 * $ecp), f_croe: (($rf - $tf * $xf) / ($tf + $kk)), okqb: (if $eqb != null and $eqb == $TGM[$r.g + "|" + $r.tm].qb then 1 else 0 end)}})' > research/claude_architect/reports/CLA-129_scripts/j3.jsonl
```

Point-in-time guards: receiver window `select(.t < $t and .s >= $r.s - 1)`; quarterback window `select(.t < $t)` on the expected starter, who is the main passer of the team's previous game; league constants from 2020–2021. `f_croe` and `okqb` deliberately use the current game (canary and post-game label).

Rescaling to other shrinkage constants needs no rebuild: `croe16_k = croe16 · (t16 + k_old) / (t16 + k_new)`, same for `croe8` with `t8`; `hot_k = croe8_k − croe16_k`.

## R1. Split-half reliability (report §5.1)

By player-season on `pg.jsonl`: odd-week half vs even-week half. WR/TE with 50+ targets and 15+ in each half: correlation of catch rate, of depth of target, and of catch rate minus `b · aDOT` (pooled slope `b`). QB with 200+ attempts and 60+ in each half: completion rate and attempt-weighted CPOE. `k = n_half · (1 − r) / r`.

Trap: the first two attempts failed with a `jq` "INVALID_CHARACTER" error. The cause was an unbalanced parenthesis in `[A as $k | … | {…}), (…)]`; wrap the first generator in its own parentheses.

## E1. Walk-forward add-on test (report §5.3)

Receiving yards shown; for receptions set `"rec"` and `[2,3,4,5,6,8]`.

```
jq -s -c 'def clipp: if . < 0.002 then 0.002 elif . > 0.998 then 0.998 else . end; def lgt: (. / (1 - .)) | log; def sg: 1 / (1 + ((0 - .) | exp)); def msd: (add / length) as $m | [$m, ((map((. - $m) * (. - $m)) | add / length) | sqrt)]; ["cr8","croe8","croe16","qcr","qcpoe","tcx","dq","ecp","eco","f_croe","hot"] as $FN | "recy" as $MK | [15,25,40,50,75,100] as $KS | (map(select(.kind == null and .mk == $MK) | .c.hot = (.c.croe8 - .c.croe16))) as $D | [(2023, 2024, 2025, 2026) as $S | ($D | map(select(.s < $S))) as $tr0 | ($D | map(select(.s == $S))) as $te0 | (reduce ("WR", "TE") as $k ({}; .[$k] = ([range(0; 11)] | map($FN[.] as $f | $tr0 | map(select(.k == $k) | .c[$f] | select(. != null)) | msd)))) as $MS | def std: . as $r | $MS[$r.k] as $ms | [range(0; 11) | . as $i | $r.c[$FN[$i]] as $v | if $v == null then 0 else (($v - $ms[$i][0]) / $ms[$i][1]) end]; ($tr0 | map({y, L: (.p2 | map(clipp | lgt)), v: std})) as $tr | ($te0 | map({w: (.s * 100 + .w), y, p2, L: (.p2 | map(clipp | lgt)), v: std})) as $te | range(0; 6) as $j | (reduce range(0; 8) as $it ([0, 1]; . as $ab | ($tr | reduce .[] as $r ([0, 0, 0, 0, 0]; $r.L[$j] as $l | (($ab[0] + $ab[1] * $l) | sg) as $p | ($p * (1 - $p)) as $q | ($r.y[$j] - $p) as $e | [.[0] + $e, .[1] + $e * $l, .[2] + $q, .[3] + $q * $l, .[4] + $q * $l * $l])) as $g | (($g[2] * $g[4]) - ($g[3] * $g[3])) as $det | [$ab[0] + (($g[4] * $g[0] - $g[3] * $g[1]) / $det), $ab[1] + (($g[2] * $g[1] - $g[3] * $g[0]) / $det)])) as $ab | ($tr | map({o: ($ab[0] + $ab[1] * .L[$j]), y: .y[$j], v})) as $T | range(0; 11) as $fi | (reduce range(0; 6) as $it (0; . as $c | ($T | reduce .[] as $r ([0, 0]; $r.v[$fi] as $x | (($r.o + $c * $x) | sg) as $p | [.[0] + ($r.y - $p) * $x, .[1] + $p * (1 - $p) * $x * $x])) as $g | $c + ($g[0] / ($g[1] + 0.000001)))) as $c | {S: $S, j: $j, fi: $fi, c: $c, b: $ab[1], wk: ($te | map(($ab[0] + $ab[1] * .L[$j]) as $o | ($o | sg) as $pb | (($o + $c * .v[$fi]) | sg) as $pf | .y[$j] as $y | {w, d: ((($pb - $y) * ($pb - $y)) - (($pf - $y) * ($pf - $y))), bb: (($pb - $y) * ($pb - $y)), br: ((.p2[$j] - $y) * (.p2[$j] - $y)), y: $y}) | group_by(.w) | map([length, (map(.d) | add), (map(.bb) | add), (map(.br) | add), (map(.y) | add)]))}] | group_by([.j, .fi]) | map(. as $G | ($G | map(.wk[])) as $W | ($W | map(.[0]) | add) as $N | (($W | map(.[1]) | add) / $N) as $m | ($W | length) as $C | ((($C / ($C - 1)) * ($W | map((.[1] - .[0] * $m) | . * .) | add) | sqrt) / $N) as $se | {k: $KS[$G[0].j], f: $FN[$G[0].fi], n: $N, C: $C, hit: ((($W | map(.[4]) | add) / $N) * 10000 | round / 10000), br_raw: ((($W | map(.[3]) | add) / $N) * 100000 | round / 100000), br_rc: ((($W | map(.[2]) | add) / $N) * 100000 | round / 100000), d1e4: ($m * 1000000 | round / 100), se1e4: ($se * 1000000 | round / 100), t: (if $se > 0 then ($m / $se * 100 | round / 100) else null end), cs: ($G | sort_by(.S) | map(.c * 1000 | round / 1000))}) | .[]' research/claude_architect/reports/CLA-129_scripts/j3.jsonl > research/claude_architect/reports/CLA-129_scripts/e1_recy.jsonl
```

Method: Newton steps for the two-parameter recalibration of the baseline log-odds on training seasons, then a one-dimensional Newton fit of the feature coefficient with the recalibrated score as offset. `d` = Brier(recalibrated baseline) − Brier(with feature) on the test season. Cluster = season-week; `SE = sqrt(C/(C−1) · Σ_c (S_c − n_c·m)²) / N`.

Variants (same skeleton):
- **Volume control** (`e1_volume_control.jsonl`): features `[vol4, c.eco, vol4·c.cr8, c.ecp]`; for the fourth, first fit a coefficient on `vol4` and add it to the offset, then fit `ecp`; `d` is measured against the baseline-plus-`vol4` score.
- **Re-estimated shrinkage** (`e1_altk.jsonl`): features rescaled as in B1 with k 234 (WR) / 92 (TE).

## C1. Tercile cells (`cells.jsonl`, report §5.5–5.7)

```
jq -s -c 'def r4: (. * 10000 | round / 10000); ["croe16","qcpoe","ecp","hot","eco","cr8"] as $FN | (map(select(.kind == null) | .c.hot = (.c.croe8 - .c.croe16))) as $D | [("recy", "rec") as $MK | ($D | map(select(.mk == $MK))) as $M | (2023, 2024, 2025, 2026) as $S | ($M | map(select(.s < $S))) as $tr | (reduce ("WR", "TE") as $k ({}; .[$k] = ($FN | map(. as $f | ($tr | map(select(.k == $k) | .c[$f] | select(. != null)) | sort) as $v | ($v | length) as $n | [$v[($n / 3 | floor)], $v[(2 * $n / 3 | floor)]])))) as $CUT | $M[] | select(.s == $S) | . as $r | $CUT[$r.k] as $cut | ([range(0; 6)] | map(select($r.p2[.] >= 0.9)) | max) as $jf | ([range(2; 7)] | map(select($r.p2[.] <= 0.1)) | min) as $jc | ($FN | to_entries | map(.key as $i | $r.c[.value] as $v | if $v == null then null elif $v < $cut[$i][0] then 0 elif $v < $cut[$i][1] then 1 else 2 end)) as $b | {mk: $MK, wk: ($r.s * 100 + $r.w), b: $b, legs: [(if $jf != null then {rg: "F90", p: $r.p2[$jf], y: $r.y[$jf]} else empty end), (if $r.p2[0] >= 0.95 then {rg: "F95", p: $r.p2[0], y: $r.y[0]} else empty end), (if $jc != null then {rg: "C90", p: (1 - $r.p2[$jc]), y: (1 - $r.y[$jc])} else empty end), (if $r.p2[4] >= 0.1 and $r.p2[4] <= 0.45 then {rg: "B4", p: $r.p2[4], y: $r.y[4]} else empty end), (if $r.p2[5] >= 0.08 and $r.p2[5] <= 0.45 then {rg: "B5", p: $r.p2[5], y: $r.y[5]} else empty end)]}] | map(. as $x | $x.legs[] | . as $l | range(0; 6) as $fi | {key: ($x.mk + "|" + $l.rg + "|" + $FN[$fi]), b: $x.b[$fi], wk: $x.wk, p: $l.p, y: $l.y}) | group_by(.key) | map(. as $G | {key: $G[0].key, cells: ([0, 1, 2] | map(. as $b | ($G | map(select(.b == $b))) as $c | ($c | length) as $n | if $n < 2 then null else (($c | map(.y) | add) / $n) as $h | (($c | map(.p) | add) / $n) as $p | ($c | group_by(.wk) | map((map(.y - .p) | add) - length * ($h - $p))) as $cl | ($cl | length) as $C | [$n, ($p | r4), ($h | r4), (($h - $p) | r4), ((($cl | map(. * .) | add) * $C / ($C - 1) | sqrt) / $n | r4), (($c | map((.y - .p) * (.y - .p)) | add) / $n | r4)] end)), hl: (($G | map(select(.b == 2))) as $H | ($G | map(select(.b == 0))) as $O | if (($H | length) < 5 or ($O | length) < 5) then null else (($H | map(.y - .p) | add) / ($H | length)) as $mh | (($O | map(.y - .p) | add) / ($O | length)) as $mo | ($G | map(select(.b == 2 or .b == 0)) | group_by(.wk) | map(map(if .b == 2 then (.y - .p - $mh) / ($H | length) else (0 - (.y - .p - $mo) / ($O | length)) end) | add)) as $ci | ($ci | length) as $C | (($ci | map(. * .) | add) * $C / ($C - 1) | sqrt) as $se | [(($mh - $mo) | r4), ($se | r4), (($mh - $mo) / $se * 100 | round / 100), ((($H | map(.y) | add) / ($H | length) - ($O | map(.y) | add) / ($O | length)) | r4)] end)}) | .[]' research/claude_architect/reports/CLA-129_scripts/j3.jsonl > research/claude_architect/reports/CLA-129_scripts/cells.jsonl
```

Variants: `cells_altk.jsonl` (features rescaled first); depth-of-target cells (set `.c.adot = .z.adot`, feature list `["adot","croe8"]`; printed to screen, values in report §5.6–5.7); `cells_by_season.jsonl` (same leg construction, grouped by season, by rung index and by `c.okqb`); `calib_bands.jsonl` (every qualifying rung rather than one leg per player-game, banded on the rated probability, split on `cr8` below the training-season lower tercile).

## E2. Add-on test on 90%+ legs (`e2_region_addon.jsonl`, report §5.5–5.6)

Legs: one `F90` and one `C90` leg per player-game as in C1, with offset `L` = log-odds of the rated probability. Per fold: intercept-only recalibration `a0` (Newton, 8 steps); then a two-parameter Newton fit `[a, c]` on the standardized feature. `d` = Brier(sg(L + a0)) − Brier(sg(L + a + c·x)), week-clustered. `cs` are the fold coefficients on the leg's own side (for `C90`, positive means the NO side is more likely as the feature rises).

Depth control (printed to screen; report §5.6): same legs, tests `[adot]`, `[cr8]`, `[hot]`, `[croe16]`, `cr8` after `adot`, `hot` after `adot`, `adot` after `cr8`, `hot` after `cr8`. For an "after" test the base feature gets the two-parameter fit and the second feature a one-dimensional Newton fit on that offset.

## V1. PFF snapshot checks (`pff_validity.json`, report §5.2)

`cat receiving_summary.csv j3.jsonl pg.jsonl | jq -R -s`; lines starting with `{` are JSON, the rest CSV split on commas. Columns (0-based): 0 player, 2 position, 5 depth of target, 7 `caught_percent`, 9 contested receptions, 10 contested targets, 13 drops, 32 receptions, 38 targets. WR/TE with 40+ targets. Name key = lower-case letters only, generational suffix removed. Catchable lower bound = (receptions + drops) / targets. Twin correlations use each player's latest 2026 row in `j3.jsonl`. Leak slopes: 2026 WR rows joined on name key; OLS slope of `x − mu` on the feature standardized over the joined rows; sandwich SE with season-week clusters. Use `tonumber? // null` on PFF numbers.

## T1. Game tails (`tail_totals.jsonl`, report §5.8)

Team-game quarterback twins come from `j3.jsonl` (`c.qcpoe`, `c.qcr` are constant within a team-game). A game needs both. Away and home codes are parsed from the game id. Tercile cuts from seasons before the test season; contrast and clustering as in C1.

Controls for the spread classes (printed to screen): per class and fold, a two-parameter fit on the control (absolute closing spread, or `(total − 45) / 5`), then a one-dimensional fit of the standardized quarterback sum; 15 Newton steps for the first fit. Correlation of the quarterback sum with the closing total: 0.377.

## D1. Dabble join (report §5.9)

`cat CLA-088_scripts/legs_u.jsonl j3.jsonl CLA-081_scripts/gm.jsonl | jq -s`; Dabble rows with `lg == "nfl"` and a `stat` matching receptions or receiving yards (35 rows: `receptions` 29, `reception_yds` 5, `rush_rec_yds` 1), joined on name key + market + game date (`gm.day`). 27 join; 6 are graded.

## D2. Placed Kalshi NFL receiving legs (`kx_real_legs.json`, report §5.9)

`cat research/loss_autopsy/legs_all.jsonl j3.jsonl CLA-081_scripts/gm.jsonl | jq -s`; rows whose `ticker` matches `NFLREC` (229 rows, 137 unique by ticker + side). Ticker layout: `SERIES-YYMONDDAWAYHOME-TEAMINITIALLASTNAMEJERSEY-RUNG`. Parse the date from characters 0–6 of segment 2; strip digits from segment 3, then drop the team prefix (three letters if the game string starts or ends with them, else two). Join key = first initial + rest of the name (letters only, upper case, generational suffix dropped on both sides) + market + game date from `gm.day`. Outcome is regraded from the box (`x ≥ rung` for YES, `x < rung` for NO); it matched the ledger `result` on all 97 joined legs. Catch-heat third uses `hot_k` with the §7.1 cuts. For the ask, take the first row of a leg that has one (`ask` is null on many YES rows). Count player-games as well as legs: several rungs on one player in one game are one observation.

Unjoined: running backs (not in `j3.jsonl`) and Dec 25 players with no weekly row yet.

## Runner notes

- Blocked: any read under `/workspace/nfl_cos050_051/` ("may only read … from the allowed working directories"), `python3 -c`.
- Worked: five heavy `jq -s` passes in one turn; each add-on pass over 18.7k rows finished inside the default foreground window.
- `def` blocks may sit mid-pipeline after an `as $X |` binding and close over earlier variables.
