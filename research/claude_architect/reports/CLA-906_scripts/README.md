# CLA-906 extracts and programs

Built 2026-12-30 (04:03–04:23 PT) by Claude Architect worker 8. Every number came from inline one-line `jq` (`python3 -c` needs approval in this runner, so no Python ran). Paths are relative to `/workspace/master-betting`; `R` = `research/claude_architect/reports`. No SQLite database, no parquet and no network were used. All inputs end on or before 2026-12-25; nothing from Dec 27 onward was read.

## Files

| File | Rows | Content |
|---|---:|---|
| `tg906.jsonl` | 688 | Team-game table from `CLA-604_scripts/ph604.jsonl`: `g`, `d` (Pacific date), `t`, `o` (opponent), `ast` (sum of box assists), `fgm`/`fga`/`tpa` (sum of on-floor teammate makes/attempts ÷ 4, so lineup-derived) |
| `of906.jsonl` | 440 | As-of opponent allowance per team-game (both teams 8+ earlier games): `no`, `da`/`dm`/`dr` (opponent's assists, makes and assisted share allowed in earlier games), league `la`/`lm`/`lr` (all earlier games), shrunk logs `oa` (assists allowed), `ov` (makes allowed), `os` (assisted share allowed), own prior `ta`/`tm`, and tonight's realised `ast`/`fgm` (**never features**) |
| `oof906.jsonl` | 8 + 8,963 | Fold rows (`has("fold")`: weights `W` for β = 0, 0.5, 1, 2, train log-loss `LL`, selected index `js`), then out-of-fold rung rows: `kind` F (floor, `k <= m20 - 1`) or C (ceiling, `m20 + 2 <= k <= m20 + 9`), `y` = assists ≥ k, `ps` = P(assists ≥ k) under the four β, `oa`/`ov`/`os`, block `b` |

Checks: 688 team-games, 344 games, 18,084 assists (equals the box total in the CLA-140 README), 40.29 lineup-derived makes per team-game, assists / makes 0.652. `of906`: 440 rows, 35 dates, 2026-11-04 to 2026-12-25. The source extract has **no games** for Nov 18–30 and Dec 22–24, so as-of windows are stale across those gaps (not a leak).

## P1 `tg906.jsonl`

```
jq -s -c 'def ks($c; $re): ([$c | to_entries[] | select(.key | test($re)) | .value] | add) // 0; group_by(.g) | map(. as $G | ($G | map(.t) | unique) as $ts | select(($ts | length) == 2) | $ts[] as $t | (($ts - [$t])[0]) as $o | ($G | map(select(.t == $t))) as $R | {g: $G[0].g, d: $G[0].d, t: $t, o: $o, ast: ($R | map(.ast) | add), fgm: (($R | map(ks(.c; "^[12][3RMP]m$")) | add) / 4), fga: (($R | map(ks(.c; "^[12][3RMP]a$")) | add) / 4), tpa: (($R | map(ks(.c; "^[12]3a$")) | add) / 4)}) | .[]' R/CLA-604_scripts/ph604.jsonl > R/CLA-906_scripts/tg906.jsonl
```

## P2 `of906.jsonl`

```
jq -s -c '. as $A | $A[] | . as $r | ($A | map(select(.d < $r.d))) as $P | ($P | map(select(.o == $r.o))) as $D | ($P | map(select(.t == $r.t))) as $T | select(($D | length) >= 8 and ($T | length) >= 8) | ($D | length) as $n | ($P | map(.ast) | add / length) as $la | ($P | map(.fgm) | add / length) as $lm | ($D | map(.ast) | add) as $sa | ($D | map(.fgm) | add) as $sm | {g: $r.g, d: $r.d, t: $r.t, o: $r.o, no: $n, da: ($sa / $n), dm: ($sm / $n), dr: ($sa / $sm), la: $la, lm: $lm, lr: ($la / $lm), oa: ((($sa + 8 * $la) / ($n + 8) / $la) | log), ov: ((($sm + 8 * $lm) / ($n + 8) / $lm) | log), os: ((($sa + 8 * $la) / ($sm + 8 * $lm) / ($la / $lm)) | log), ta: ($T | map(.ast) | add / length), tm: ($T | map(.fgm) | add / length), ast: $r.ast, fgm: $r.fgm}' R/CLA-906_scripts/tg906.jsonl > R/CLA-906_scripts/of906.jsonl
```

`$D` = earlier team-games played **against** tonight's opponent (`.o == $r.o`, `.d < $r.d`), so `da` is what that defence has allowed. Standard deviations: `oa` 0.0431, `ov` 0.0326, `os` 0.0290. The z-scores in the report divide by the rounded constants 0.043, 0.0326 and 0.029.

## P3 `oof906.jsonl` (walk-forward rung fits)

Input `cat R/CLA-906_scripts/of906.jsonl R/CLA-604_scripts/f604.jsonl | jq -s -c`. Player rows need `mn20 >= 20`, `m20 >= 1` and an `of906` row for the same `g|t`. Five blocks of seven dates; block 0 (Nov 4–10) trains only; test blocks start Nov 11, Dec 1, Dec 8, Dec 16. Model per kind and β: logit P(assists ≥ k) = w0 + w1·z + w2·z², `z = (k − 0.5 − m′) / sqrt(m′ + 1)`, `m′ = m20 · exp(β · oa)`; 8 Newton steps, ridge 0.5 on w1 and w2, 0.01 on w0; 3×3 solve by cofactors. β selected per fold by training log-loss.

```
def sig: 1 / (1 + ((0 - .) | exp)); def clip($a; $b): if . < $a then $a elif . > $b then $b else . end; def lp($w; $z): (($w[0] + $w[1] * $z + $w[2] * $z * $z) | clip(-30; 30) | sig); def fit($rows; $j): reduce range(0; 8) as $it ([0, 0, 0]; . as $w | ($rows | reduce .[] as $r ({g: [0, 0, 0], h: [0, 0, 0, 0, 0, 0]}; ($r.zs[$j]) as $z | lp($w; $z) as $p | ($p * (1 - $p)) as $v | ($r.y - $p) as $e | .g[0] += $e | .g[1] += $e * $z | .g[2] += $e * $z * $z | .h[0] += $v | .h[1] += $v * $z | .h[2] += $v * $z * $z | .h[3] += $v * $z * $z | .h[4] += $v * $z * $z * $z | .h[5] += $v * $z * $z * $z * $z)) as $S | ($S.h[0] + 0.01) as $a | $S.h[1] as $b | $S.h[2] as $c | ($S.h[3] + 0.5) as $d | $S.h[4] as $e | ($S.h[5] + 0.5) as $f | $S.g[0] as $g0 | ($S.g[1] - 0.5 * $w[1]) as $g1 | ($S.g[2] - 0.5 * $w[2]) as $g2 | ($a * ($d * $f - $e * $e) - $b * ($b * $f - $c * $e) + $c * ($b * $e - $c * $d)) as $det | [($w[0] + (($d * $f - $e * $e) * $g0 + ($c * $e - $b * $f) * $g1 + ($b * $e - $c * $d) * $g2) / $det), ($w[1] + (($c * $e - $b * $f) * $g0 + ($a * $f - $c * $c) * $g1 + ($b * $c - $a * $e) * $g2) / $det), ($w[2] + (($b * $e - $c * $d) * $g0 + ($b * $c - $a * $e) * $g1 + ($a * $d - $b * $b) * $g2) / $det)]); def ll($rows; $w; $j): ($rows | map(lp($w; .zs[$j]) as $p | if .y == 1 then (0 - ($p | log)) else (0 - ((1 - $p) | log)) end) | add / length); [0, 0.5, 1, 2] as $B | (map(select(has("oa"))) | reduce .[] as $o ({}; .[$o.g + "|" + $o.t] = $o)) as $O | [.[] | select(has("m20")) | select(.mn20 >= 20 and .m20 >= 1) | . + {o: $O[.g + "|" + .t]} | select(.o != null)] as $R | ($R | map(.d) | unique) as $dates | ($dates | length) as $nd | (reduce range(0; $nd) as $i ({}; .[$dates[$i]] = (($i * 5 / $nd) | floor))) as $blk | ("F", "C") as $kind | [$R[] | . as $r | (2, 4, 6, 8, 10, 12, 14) as $k | select(if $kind == "F" then $k <= $r.m20 - 1 else ($k >= $r.m20 + 2 and $k <= $r.m20 + 9) end) | {g: $r.g, d: $r.d, id: $r.id, n: $r.n, t: $r.t, kind: $kind, k: $k, m20: $r.m20, mn20: $r.mn20, ast: $r.ast, y: (if $r.ast >= $k then 1 else 0 end), oa: $r.o.oa, ov: $r.o.ov, os: $r.o.os, b: $blk[$r.d], zs: [$B[] as $be | ($r.m20 * (($be * $r.o.oa) | exp)) as $m | (($k - 0.5 - $m) / (($m + 1) | sqrt))]}] as $L | range(1; 5) as $F | ($L | map(select(.b < $F))) as $tr | ($L | map(select(.b == $F))) as $te | [range(0; 4) as $j | fit($tr; $j)] as $W | [range(0; 4) as $j | ll($tr; $W[$j]; $j)] as $LL | ([range(0; 4)] | min_by($LL[.])) as $js | ({fold: $F, kind: $kind, ntr: ($tr | length), nte: ($te | length), W: $W, LL: $LL, js: $js}), ($te[] | . as $r | del(.zs) + {ps: [range(0; 4) as $j | lp($W[$j]; $r.zs[$j])], js: $js})
```

Fold rows (test legs): floors 420 / 313 / 365 / 422, selected β = 2 in all four folds (the grid edge); ceilings 1,969 / 1,531 / 1,773 / 2,170, selected β = 2, 1, 1, 1.

## Scoring helpers (used by P4–P9)

```
def cs(f): length as $n | ((map(f) | add) / $n) as $m | (group_by(.d) | map((map(f) | add) - length * $m)) as $dd | ($dd | length) as $C | [$m, (((($dd | map(. * .) | add) * $C / ($C - 1)) | sqrt) / $n)];
def slope(f; h): (map(f) | mean) as $mx | (map(h) | mean) as $my | (map((f - $mx) * (f - $mx)) | add) as $sxx | ((map((f - $mx) * (h - $my)) | add) / $sxx) as $b | (group_by(.d) | map(map((f - $mx) * ((h - $my) - $b * (f - $mx))) | add)) as $u | ($u | length) as $C | [$b, (((($u | map(. * .) | add) * $C / ($C - 1)) | sqrt) / $sxx)];
```

Both cluster by slate date. Leg-side fields: `h` = `y` for floors and `1 − y` for ceilings; `q[j]` = `ps[j]` for floors and `1 − ps[j]` for ceilings; signed allowance `so = s · oa / 0.043` with `s = +1` for floors/YES and `−1` for ceilings/NO, so a positive slope of `h − q` on `so` means "an opponent that allows more assists helps YES floors and hurts NO ceilings".

- **P4 (report §4.2–4.4):** `oof906` rows by kind and subset (`q[0] >= 0.90`; `0.90 <= q[0] < 0.97`; `0.80 <= q[0] < 0.90`): n, hit, mean `q[0]`, Brier per β and for the selected β, `cs` of Brier differences, `slope(.so; .h − .q[0])` (also on `sv`, `ss`), terciles of `so`. Fold slopes: same on `.b == 1..4`. Veto: `so < −1`.
- **P5 (§5.1):** `cat of906.jsonl CLA-604_scripts/ast_fl.jsonl | jq -s`; join on `gid|team`; `d = tip[0:10]`; subsets by `sd` and last mid `lm`; `slope(.so; .hit − .lm)` and terciles.
- **P6 (§5.2):** adds `CLA-604_scripts/f604.jsonl`; player join on game id + name key (lower case, common diacritics folded, non-letters dropped, suffix `jr|sr|ii|iii|iv` dropped, first initial + remaining tokens, upper case) against ticker segment 3 minus the three-letter team and trailing digits. One row per ticker in YES space: `py` = mid P(yes), `yy` = outcome, `z = (thr − 0.5 − m20) / sqrt(m20 + 1)`. OLS of `py`, `yy` and logit `py` on `[1, z, z²]`, then `slope(oa / 0.043; residual)`.
- **P7 (§6):** `cat of906.jsonl CLA-140_scripts/prot140.jsonl`; Kalshi→ESPN team map `WAS→WSH, NYK→NY, SAS→SA, GSW→GS, NOP→NO, UTA→UTAH`; join on slate date + team; graded = `res` hit or miss.
- **P8 (§7.1):** `f604` rows with `mn20 >= 20`, `m20 >= 2`; `e = (ast − m20) / sqrt(m20 + 1)` standardised over the sample (mean 0.0154, SD 0.9843); all pairs within a game, split same team / opposing; `cs` of the product.
- **P9 (§7.2):** model pairs from `oof906`: per player-game the floor leg and the ceiling leg with base `q` closest to 0.90 among `q >= 0.80`; pairs of different players on the same team-game (FF, CC unordered; FC ordered); `cs` of `(h_a − q_a)(h_b − q_b)` and of joint minus product. Kalshi pairs from `ast_fl`: same, with last mid in [0.80, 0.98] as `q`, grouped on `gid|team` and ticker player segment.

## Traps met

- `python3 -c` and a `grep` across six files in one call were held for approval; `jq`, `cat`, `ls`, `head`, `wc`, `date` and `mkdir -p` (own call) ran.
- `CLA-140_scripts/` now holds only the README, the Python port and `prot140.jsonl`; `ev140`, `pg140`, `feat140`, `legs140` and the CLA-053 and CLA-088 panels named in earlier reports are no longer on disk. `CLA-604_scripts/ph604.jsonl` and `f604.jsonl` are the surviving player-game sources.
- `ph604` has no own-shot fields, so team makes are rebuilt as on-floor teammate makes ÷ 4.
- Ceiling pairs show joint above product (+2.3 points) only because the base under-states ceiling hits in that selection; the covariance column is the dependence measure.
- The selected β sits on the grid edge for floors, so report the fixed β = 0.5 and β = 1 arms beside it.
