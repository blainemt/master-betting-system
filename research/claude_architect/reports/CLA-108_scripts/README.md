# CLA-108 helper files

Read-only against repo data; everything here was written by single-line `jq` programs (Python and DuckDB were refused in the runner). No database was opened. Run from the repo root.

## Files

| File | Rows | Content |
|---|---|---|
| `rb.jsonl` | 6,997 | Eligible running-back games 2020–2026 from `CLA-081_scripts/feat.jsonl`, flattened, plus `itt` (implied team total), `vb`, `vbf` |
| `wf100.jsonl` | 6 coefficient rows + 5,182 prediction rows | Walk-forward logistic for 100+ rushing yards. Test seasons 2022–2026, each fitted on earlier seasons only; fold `S = 2027` is the fit on all rows (used for live scoring and for the clustered errors) |
| `wf125.jsonl` | same | Same for 125+ |
| `stub16.jsonl` | 75 | Week 16 placeholder rows for backs on the 24 teams that had not played by Dec 26 (latest game in Weeks 13–15; Bucky Irving, Bijan Robinson and Chase Brown left out as absent) |
| `feat16.jsonl` | 52 | As-of features for those placeholders (CLA-081 builder, step P4, restricted to placeholder rows) |
| `kx16.jsonl` | 580 | Kalshi `KXNFLRSHYDS` bid and ask per rung, snapshot `data/raw/weekend_football/20261226T1820` (10:25 AM PT Dec 26) |

## Field guide (`rb.jsonl`)

`s`, `w`, `t` (season×100+week), `g`, `pid`, `nm`, `tm`, `opp`, `ry` (rush yards), `car`; `vol4`, `vol8` (carries per game, last 4 and 8); `m8`, `md8`, `mx8` (mean, median, max rush yards, last 8); `sh4` (share of team running-back carries, team's last 4 games); `sn1`, `snt` (last snap share; last minus mean of the three before); `eff`; `vac`, `vacf` (vacated share, any and fresh); `dopp`, `deff` (opponent running-back rush yards allowed per game and per carry, last 6); `fav` (spread, positive = favoured), `tot`, `itt = (tot + fav) / 2`; `vb = sh4 * vac / max(0.2, 1 - vac)`, `vbf` likewise with `vacf`.

## Prediction rows (`wf100.jsonl`, `wf125.jsonl`)

`kind: "p"`, `K` (rung), `y` (1 if `ry >= K`), `pb` (training base rate), `p0` (history only), `p1` (history + context, no inactive list), `p2` (adds vacated carries).

Coefficient rows: `kind: "coef"`, `S` (test season), `n` (training rows), `b0` (5 weights), `b1` (9), `b2` (11). Feature vector, in order:

```
[1, (vol4-10)/5, (m8-45)/25, (mx8-90)/35, (sh4-0.45)/0.25,
 snt/0.15, (dopp-92)/25, (itt-22)/4, fav/6, vb/0.15, vbf/0.15]
```

Null imputations: `snt` 0, `dopp` 92, `itt` 22, `fav` 0.

## P1. Table

```
jq -c 'select(.k == "RB" and .stub == 0) | .f as $f | {s, w, t, g, pid, nm, tm, opp, ry, car, vol4: $f.vol4, vol8: $f.vol8, m8: $f.m8, md8: $f.md8, mx8: $f.mx8, sh4: $f.sh4, sn1: $f.sn1, snt: $f.snt, eff: $f.eff, vac: $f.vac, vacf: $f.vacf, dopp: $f.dopp, deff: $f.deff, fav: $f.fav, tot: $f.tot, olc: $f.olc, home: $f.home, indoor: $f.indoor, itt: (if $f.tot == null or $f.fav == null then null else (($f.tot + $f.fav) / 2) end), vb: ($f.sh4 * $f.vac / ([0.2, 1 - $f.vac] | max)), vbf: ($f.sh4 * $f.vacf / ([0.2, 1 - $f.vac] | max))}' research/claude_architect/reports/CLA-081_scripts/feat.jsonl > research/claude_architect/reports/CLA-108_scripts/rb.jsonl
```

## P2. Walk-forward logistic (set `100 as $K` or `125 as $K`; 6 Newton steps for 100, 7 for 125; about 90 seconds each)

```
jq -s -c 'def nz($d): if . == null then $d else . end; def dot($a; $b): reduce range(0; ($a | length)) as $i (0; . + $a[$i] * $b[$i]); def sig: 1 / (1 + ((0 - .) | exp)); def solve($A; $b): ($A | length) as $n | reduce range(0; $n) as $i ([range(0; $n) | . as $r | $A[$r] + [$b[$r]]]; . as $M | ([range($i; $n)] | max_by($M[.][$i] | fabs)) as $p | ($M | .[$i] = $M[$p] | .[$p] = $M[$i]) as $M2 | $M2[$i][$i] as $d | ($M2[$i] | map(. / $d)) as $row | [range(0; $n) | . as $r | if $r == $i then $row else $M2[$r][$i] as $fct | [range(0; $n + 1) | . as $c | $M2[$r][$c] - $fct * $row[$c]] end]) | map(.[-1]); def vec: [1, ((.vol4 - 10) / 5), ((.m8 - 45) / 25), ((.mx8 - 90) / 35), ((.sh4 - 0.45) / 0.25), ((.snt | nz(0)) / 0.15), (((.dopp | nz(92)) - 92) / 25), (((.itt | nz(22)) - 22) / 4), ((.fav | nz(0)) / 6), (.vb / 0.15), (.vbf / 0.15)]; def newton($rows; $q; $init; $it): reduce range(0; $it) as $k ($init; . as $b | (reduce $rows[] as $r ({g: [range(0; $q) | 0], H: [range(0; $q) | [range(0; $q) | 0]]}; .g as $g | .H as $H | $r.v as $v | (dot($b; $v[0:$q]) | sig) as $pr | ($pr * (1 - $pr)) as $wt | ($r.y - $pr) as $e | {g: [range(0; $q) | $g[.] + $v[.] * $e], H: [range(0; $q) | . as $i | ($wt * $v[$i]) as $wi | $H[$i] as $Hi | [range(0; $q) | $Hi[.] + $wi * $v[.]]]})) as $S | ([range(0; $q) | . as $i | [range(0; $q) | . as $j | $S.H[$i][$j] + (if $i == $j then 0.01 else 0 end)]]) as $A | ([range(0; $q) | $S.g[.] - 0.01 * $b[.]]) as $gg | solve($A; $gg) as $d | [range(0; $q) | $b[.] + $d[.]]); 100 as $K | (map(. + {v: vec, y: (if .ry >= $K then 1 else 0 end)})) as $D | (2022, 2023, 2024, 2025, 2026, 2027) as $S | ($D | map(select(.s < $S))) as $tr | ($D | map(select(.s == $S))) as $te | (($tr | map(.y) | add) / ($tr | length)) as $base | (($base / (1 - $base)) | log) as $l0 | newton($tr; 5; ([$l0] + [range(1; 5) | 0]); 6) as $b0 | newton($tr; 9; ([$l0] + [range(1; 9) | 0]); 6) as $b1 | newton($tr; 11; ([$l0] + [range(1; 11) | 0]); 6) as $b2 | ({kind: "coef", K: $K, S: $S, n: ($tr | length), base: $base, b0: $b0, b1: $b1, b2: $b2}, ($te[] | {kind: "p", K: $K, s, w, t, g, pid, nm, tm, opp, ry, y, pb: $base, p0: (dot($b0; .v[0:5]) | sig), p1: (dot($b1; .v[0:9]) | sig), p2: (dot($b2; .v) | sig)}))' research/claude_architect/reports/CLA-108_scripts/rb.jsonl > research/claude_architect/reports/CLA-108_scripts/wf100.jsonl
```

Ridge penalty 0.01 on every weight; start at the training log-odds.

## Evaluation passes (definitions)

- Scores: joined to `CLA-081_scripts/preds.jsonl` (`mk == "ry"`, rung index 5 = 100, 6 = 125) on `g` + `pid`; Brier per arm; difference `[mean, SE]` with the season-week as cluster: `SE = sqrt(C/(C-1) * sum_c (S_c - n_c*m)^2) / N`.
- Calibration bins: lower edges 0, 0.02, 0.05, 0.10, 0.15, 0.20, 0.30, 0.45; expected calibration error is the n-weighted absolute gap over those bins.
- Tiers by `p2` at 100+: T0 below 0.03, T1 0.03–0.06, T2 0.06–0.12, T3 0.12–0.20, T4 0.20–0.30, T5 0.30 and above.
- Clustered errors for the all-rows fit: sandwich `H^-1 M H^-1` with `M` the sum over season-weeks of score outer products, times `C/(C-1)`; 143 clusters.
- Vacancy cell: `vac >= 0.3 and sh4 >= 0.25`. Override tested: `max(p2, cell rate in earlier seasons)`.
- Week 16 scoring: fold-2027 weights applied to `feat16.jsonl`; Kalshi key = team code (JAX to JAC, LA to LAR) + first initial + last name in capitals; 120+ and 130+ model values are log-odds interpolations between the 100+ and 125+ fits (0.8 and 1.2 of the gap).

## Known gaps

- `feat16.jsonl` treats every back who played in Weeks 13–15 as active except the three named above. Check `vac` against the inactive list before use.
- A returning teammate is not a feature. Braelon Allen (model 21.3%, Kalshi 10/15) is the largest open disagreement in the Week 16 table; he and Breece Hall both carried in Weeks 12, 14 and 15.
- Official results for the Dec 26–28 games are not on disk; grade `wk16` rows when the box scores land.
