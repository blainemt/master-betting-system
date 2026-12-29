# CLA-191 scripts: pricing, devigging and execution walk-forward

Everything here was produced with inline `jq` on 2026-12-27 (Python and DuckDB are refused in the
research runner). No SQLite file was opened. Programs must be pasted on one line.

## Files

| File | Rows | What it is |
|---|---|---|
| `mlb_nb_wf2.jsonl` | 77,976 | MLB walk-forward rung legs, test seasons 2022–2025 (8,664 games × 9 rungs). `s, d, g, L` (consensus closing total), `tp` (devigged over price rounded to 0.02), `ty` (`c2..c6` = final total <= floor(L)+j, the NO-over ceiling; `f2..f5` = final total >= ceil(L)-j, the YES-over floor), `y`, `pa` (line as mean), `pb` (line as median), `pc` (mean solved to reproduce the over price), `pd` (line-relative table by half/integer line), `pe` (same table by price tercile, 100 pseudo-games toward `pd`), `al` (alpha per arm), `mu` (mean per arm) |
| `mlb_nb_wf3.jsonl` | 77,976 | Same legs with `pa`, `pc` and two more arms: `pg` (mean = line + earlier-season mean of final minus line, `b` = 0.39–0.43 runs) and `ph` (price-anchored mean minus its earlier-season excess over the final score, `dl` = 0.08–0.12 runs). Built by P1 with those two lines added; no `g`, `L` or `tp` columns |
| `mlb_nb_wf.jsonl` | 77,976 | First run, same rows without `pe` |
| `nfl_nb_wf.jsonl` | 29,870 | NFL walk-forward rung legs, test seasons 2016–2026 (2,987 games × 10 rungs: offsets 7, 10, 14, 17, 21 each side). `pa, pb, pd` as above |
| `nba_ladder_inv.jsonl` | 3,780 | NBA outer-rung Kalshi legs (Dec 3–25) with `m` (own-side mid), `a` (ask), `cp` (production calibrated p), `pq` (mean solved from the near-50% rung price), `pa` (interpolated 50% line used as the mean), `muq, mua, fmean, al, k0p, lo, hi`, `y` |
| `cla191_pricing_audit_proto.py` | — | Python port of the arithmetic and the shadow row. **Never executed.** |

Inputs (all from earlier briefs, all jq-readable): `CLA-046_scripts/sbr_clean.jsonl` (MLB six-book closes,
2021-04-01 to 2025-08-16), `CLA-113_scripts/games_*.jsonl`, `CLA-053_scripts/nba_panel_box.jsonl`,
`CLA-174_scripts/panel_ft.jsonl` + `panel_dec26.jsonl`, `CLA-090_scripts/legs_fl.jsonl`,
`CLA-097_scripts/ft_micro.jsonl`, `CLA-114_scripts/ev.jsonl`, `CLA-057_scripts/dataset_a_dedup.jsonl`,
`CLA-111_scripts/wf_legs.jsonl`.

## Golden values

- MLB, line 8.5 at an even price, alpha 0.12: mean under price anchoring 9.027. NO over 14.5: 91.45 (line as mean), 88.99 (price anchored), 88.81 (table). YES over 3.5: 90.76, 92.35, 91.67.
- MLB legs rated 90%+: line-as-mean 17,784 legs, hit 91.34 vs 92.54 claimed; lower of the two anchors 12,912 legs, hit 92.36 vs 92.28.
- MLB NO-over ceilings rated 90%+ by line-as-mean: 9,758 legs, hit 89.95 vs 92.26 (gap -2.31, date-clustered SE 0.34).
- MLB arms G and H, legs rated 90%+: ceilings -0.43 (SE 0.40) and -0.62 (0.39); floors -1.00 (0.31) and -0.76 (0.30). Floor gaps swing about 1.5 pp between seasons, so quote a four-season SE for floors.
- NFL legs rated 90%+: line-as-mean 9,985 legs 93.36 vs 93.80; table 10,314 legs 93.37 vs 93.28.
- NBA outer rungs with mid 0.90+: NO 1,747 legs hit 93.70 (mid 93.36, `pq` 90.90, `pa` 92.24); YES 580 legs hit 92.76 (mid 92.90, `pq` 91.82, `pa` 90.38).
- Tight Kalshi quotes, NBA + NHL, mid 0.90–0.98: 4,183 legs, hit minus mid +0.20 (SE 0.41), minus ask -0.72, minus bid +1.12.
- MLB books: 4,673 games where some books moved off the consensus open and some did not; optimal weight on the moved-book mean 0.688 (SE 0.252).

## Shared definitions (prepend to the scoring programs)

```
def cl(f): (group_by(.d) | map({n: length, s: (map(f) | add)})) as $G | ($G | map(.n) | add) as $N | (($G | map(.s) | add) / $N) as $e | ($G | length) as $D | [($e * 10000 | round / 100), (if $D < 2 then null else (((($G | map((.s - .n * $e) | . * .) | add) * $D / ($D - 1)) | sqrt) / $N * 10000 | round / 100) end)];
def nbF($mu; $al; $K): (1 / $al) as $r | (($r / ($r + $mu)) | log | . * $r | exp) as $p0 | ($mu / ($r + $mu)) as $q | reduce range(0; $K) as $k ({p: $p0, c: $p0, F: [$p0]}; .p = (.p * ($k + $r) / ($k + 1) * $q) | .c += .p | .F += [.c]) | .F;
def pov($mu; $al; $L; $K): nbF($mu; $al; $K) as $F | ($L | floor) as $fl | if $L == $fl then (1 - $F[$fl]) / (1 - ($F[$fl] - $F[$fl - 1])) else 1 - $F[$fl] end;
def solve($al; $L; $tp; $K; $lo; $hi): reduce range(0; 22) as $i ({lo: $lo, hi: $hi}; ((.lo + .hi) / 2) as $m | if pov($m; $al; $L; $K) < $tp then .lo = $m else .hi = $m end) | (.lo + .hi) / 2;
def ll($t; $mu; $al): (1 / $al) as $r | (($t + $r) | lgamma) - ($r | lgamma) - (($t + 1) | lgamma) + $r * (($r / ($r + $mu)) | log) + $t * (($mu / ($r + $mu)) | log);
```

`cl` returns `[estimate x 100, date-clustered SE x 100]`; the Brier variant multiplies by 1,000,000 and
divides by 100 instead, so it prints units of 1e-4. A cell with one date returns a null SE (a plain
`D / (D - 1)` stops jq with "0 and 0 cannot be divided").

## P1. MLB walk-forward (`jq -s -c '<defs> <P1>' CLA-046_scripts/sbr_clean.jsonl > mlb_nb_wf2.jsonl`, about 40 s)

```
45 as $K | [0.03, 0.06, 0.09, 0.12, 0.16, 0.2] as $AL | [2, 3, 4, 5, 6] as $CO | [2, 3, 4, 5] as $FO | map(select(.tl != null and .tp != null and .t != null and .tl >= 5.5 and .tl <= 13 and .tp > 0.3 and .tp < 0.7) | {s, d, g: (.d + .a + .h), L: .tl, t, tp2: ((.tp * 50 | round) / 50)} | . + {k: ((.L | tostring) + "_" + (.tp2 | tostring)), ty: (if .L == (.L | floor) then "i" else "h" end), pt: (if .tp2 < 0.49 then "u" elif .tp2 <= 0.51 then "e" else "o" end)}) as $G | ($G | unique_by(.k) | map({k, L, tp2})) as $KS | ($G | map(.L) | unique) as $LS | ($AL | reduce .[] as $al ({}; .[($al | tostring)] = ($KS | reduce .[] as $x ({}; .[$x.k] = solve($al; $x.L; $x.tp2; $K; 3; 20))))) as $MC | ($AL | reduce .[] as $al ({}; .[($al | tostring)] = ($LS | reduce .[] as $L ({}; .[($L | tostring)] = solve($al; $L; 0.5; $K; 3; 20))))) as $MB | ($G | map(.s) | unique) as $S | range(1; $S | length) as $i | $S[$i] as $ts | ($G | map(select(.s < $ts))) as $TR | ($G | map(select(.s == $ts))) as $TE | ($AL | map(. as $al | {al: $al, a: ($TR | map(ll(.t; .L; $al)) | add), b: ($TR | map(ll(.t; $MB[($al | tostring)][(.L | tostring)]; $al)) | add), c: ($TR | map(ll(.t; $MC[($al | tostring)][.k]; $al)) | add)})) as $LL | ($LL | max_by(.a) | .al) as $aa | ($LL | max_by(.b) | .al) as $ab | ($LL | max_by(.c) | .al) as $ac | ($TR | group_by(.ty) | reduce .[] as $g ({}; .[$g[0].ty] = {c: ($CO | map(. as $j | ($g | map(if .t <= ((.L | floor) + $j) then 1 else 0 end) | add) / ($g | length))), f: ($FO | map(. as $j | ($g | map(if .t >= ((.L | ceil) - $j) then 1 else 0 end) | add) / ($g | length)))})) as $D | ($TR | group_by(.ty + .pt) | reduce .[] as $g ({}; .[$g[0].ty + $g[0].pt] = {n: ($g | length), c: ($CO | map(. as $j | ($g | map(if .t <= ((.L | floor) + $j) then 1 else 0 end) | add) / ($g | length))), f: ($FO | map(. as $j | ($g | map(if .t >= ((.L | ceil) - $j) then 1 else 0 end) | add) / ($g | length)))})) as $E | $TE[] | . as $r | ($E[$r.ty + $r.pt] // null) as $ec | nbF($r.L; $aa; $K) as $FA | nbF($MB[($ab | tostring)][($r.L | tostring)]; $ab; $K) as $FB | nbF($MC[($ac | tostring)][$r.k]; $ac; $K) as $FC | (($CO | to_entries[] | . as $e | (($r.L | floor) + $e.value) as $kk | {s: $r.s, d: $r.d, g: $r.g, L: $r.L, tp: $r.tp2, ty: ("c" + ($e.value | tostring)), y: (if $r.t <= $kk then 1 else 0 end), pa: $FA[$kk], pb: $FB[$kk], pc: $FC[$kk], pd: $D[$r.ty].c[$e.key], pe: (if $ec == null then $D[$r.ty].c[$e.key] else (($ec.n * $ec.c[$e.key] + 100 * $D[$r.ty].c[$e.key]) / ($ec.n + 100)) end), al: [$aa, $ab, $ac], mu: [$r.L, $MB[($ab | tostring)][($r.L | tostring)], $MC[($ac | tostring)][$r.k]]}), ($FO | to_entries[] | . as $e | (($r.L | ceil) - $e.value) as $kk | {s: $r.s, d: $r.d, g: $r.g, L: $r.L, tp: $r.tp2, ty: ("f" + ($e.value | tostring)), y: (if $r.t >= $kk then 1 else 0 end), pa: (1 - $FA[$kk - 1]), pb: (1 - $FB[$kk - 1]), pc: (1 - $FC[$kk - 1]), pd: $D[$r.ty].f[$e.key], pe: (if $ec == null then $D[$r.ty].f[$e.key] else (($ec.n * $ec.f[$e.key] + 100 * $D[$r.ty].f[$e.key]) / ($ec.n + 100)) end), al: [$aa, $ab, $ac], mu: [$r.L, $MB[($ab | tostring)][($r.L | tostring)], $MC[($ac | tostring)][$r.k]]}))
```

The game key `g` repeats on doubleheaders, so do not join on it; score the file as it stands.

## P2. NFL walk-forward (`CLA-113_scripts/games_nfl.jsonl > nfl_nb_wf.jsonl`)

Same as P1 with `140 as $K`, alpha grid `[0.02, 0.04, 0.06, 0.08, 0.1, 0.13]`, offsets `[7, 10, 14, 17, 21]`
on both sides, rows `{s: season (year, or year - 1 before August), d, g, L: (.tc * 2 | round) / 2, t: .ft}`
for closing totals 30–62, no price arm (`solve($al; $L; 0.5; $K; 20; 80)` only) and one pooled table.

## P3. NBA ladder inversion (`CLA-053_scripts/nba_panel_box.jsonl > nba_ladder_inv.jsonl`)

```
def lg: (. / (1 - .)) | log; def pge($F; $k): if $k <= 0 then 1 else 1 - $F[$k - 1] end; def solve2($al; $k; $p; $K; $hi): reduce range(0; 22) as $i ({lo: 0.05, hi: $hi}; ((.lo + .hi) / 2) as $m | if pge(nbF($m; $al; $K); $k) < $p then .lo = $m else .hi = $m end) | (.lo + .hi) / 2; map(select(.ask != null and .bid != null and .mean != null and .sd != null and .mean > 0.3 and .hit != null) | . + {m: ((.ask + .bid) / 2)} | . + {py: (if .side == "yes" then .m else 1 - .m end)}) | group_by(.gid + "_" + .player + "_" + .market) | map(select(length >= 3)) | .[] | . as $g | ($g | map(select(.py > 0.5)) | max_by(.thr)) as $lo | ($g | map(select(.py < 0.5)) | min_by(.thr)) as $hi | select($lo != null and $hi != null and $lo.thr < $hi.thr) | (if $g[0].market == "player_points" then 100 else 50 end) as $K | ([0.005, (($lo.sd * $lo.sd - $lo.mean) / ($lo.mean * $lo.mean))] | max) as $al | ($lo.thr + ($hi.thr - $lo.thr) * ($lo.py | lg) / (($lo.py | lg) - ($hi.py | lg))) as $ks | ($ks - 0.5) as $mua | select($mua > 0.2) | (if (($lo.py - 0.5) | fabs) <= (($hi.py - 0.5) | fabs) then $lo else $hi end) as $k0 | solve2($al; $k0.thr; $k0.py; $K; ($K * 0.6)) as $muq | nbF($mua; $al; $K) as $FA | nbF($muq; $al; $K) as $FQ | $g[] | select(.thr < $lo.thr or .thr > $hi.thr) | {d: .dt, gid, mk: .market, pl: .player, side, thr, y: .hit, m, a: .ask, cp, mp, pq: (pge($FQ; .thr) as $p | if .side == "yes" then $p else 1 - $p end), pa: (pge($FA; .thr) as $p | if .side == "yes" then $p else 1 - $p end), muq: $muq, mua: $mua, fmean: $lo.mean, al: $al, k0p: $k0.py, lo: $lo.thr, hi: $hi.thr}
```

## P4. Walk-forward cell shift against the mid (sides, move buckets)

Rows `{d, y, m, k}`; a cell's shift is the earlier-date mean of `y - m` shrunk by `n / (n + 200)`;
the first five dates are warm-up only.

```
def wf: group_by(.d) as $DG | foreach $DG[] as $g ({S: {}, i: 0, out: []}; .S as $S | .i as $i | .out = (if $i >= 5 then ($g | map(. + {q: ((.m + (($S[.k].s // 0) / (($S[.k].n // 0) + 200))) | if . > 0.995 then 0.995 elif . < 0.5 then 0.5 else . end)})) else [] end) | .S = (reduce $g[] as $r ($S; .[$r.k].s += ($r.y - $r.m) | .[$r.k].n += 1)) | .i += 1; .out[]);
```

Sides: `panel_ft.jsonl panel_dec26.jsonl`, rows with `0 <= a - b <= 0.05` and mid 0.90+, `k` = sport group + side.
Moves: `legs_fl.jsonl`, rows with last mid 0.90+, `m` = `lm`, `k` = sport group + bucket of `(lm - fm) * 100`
(`<= -3`, `<= -1`, `< 1`, `< 3`, else).

## P5. News split of NBA moves (`jq -s -c '…' CLA-090_scripts/legs_fl.jsonl CLA-114_scripts/ev.jsonl`)

```
def e8: (.[0:19] + "Z" | fromdateiso8601) + 28800; (map(select(has("ty") and .g != null)) | reduce .[] as $e ({}; .[$e.g] += [($e.d // $e.tseen)])) as $EV | map(select(has("tk") and .s == "nba" and .lm != null and .fm != null and .hit != null and .lm >= 0.8)) | map(. + {dl: ((.lm - .fm) * 100), d: (.tip[0:10]), news: ((.ft | e8) as $t0 | (.lt | e8) as $t1 | ((($EV[.gid] // []) | map(select(. >= $t0 and . <= $t1)) | length) > 0))})
```

then group by `news` and the move bucket and report `cl(.hit - .lm)` and `cl(.hit - .fm)`.

## P6. MLB moved-book test (`CLA-046_scripts/sbr_clean.jsonl`)

Effective total per book `e = line + (p_over - 0.5) / 0.105`; consensus open `eo` the same way from
`tol, top`; drop a book more than 1 run from the book median; keep games with 3+ books; a book "moved"
when `|e - eo| >= 0.15`. Compare the moved-book mean `emv`, the unmoved-book mean `eun` and the
equal-weight mean `eeq` against the final total on the 4,673 games where both groups exist;
`beta = sum((t - eun)(emv - eun)) / sum((emv - eun)^2)` with a date-clustered sandwich SE;
walk-forward: `beta` from earlier seasons, clipped to 0..1.

## Traps met

- `sbr_clean.jsonl` ends 2025-08-16 and has no per-book opens, so "moved" is measured against the consensus open.
- `tp` in that file is the devigged over price (checked: over rate 47.3 / 48.1 / 51.0% for prices 48.4 / 50.0 / 51.6).
- The Kalshi tracker has no own-side quote below 10c, so the longshot-YES cell of the taker-bias study cannot be scored directly; only its complement (NO at 90–98c) can.
- A single `&&` chain of `head`, `wc` and a `grep` whose pattern held backticks was refused; run them as separate calls.
