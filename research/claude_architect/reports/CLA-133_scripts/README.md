# CLA-133 helper files and programs

Read-only against repo data; writes only into this folder. Run from the repo root. Every `jq` program is one line with no apostrophes, because the parallel runner refuses Python, DuckDB, `jq -f` and multi-line programs. Where Python is available, port these; the logic is the specification. Paths are relative to `research/claude_architect/reports/` unless they start with `research/` or `data/`.

## Inputs

- `CLA-066_scripts/pg.jsonl`: nflverse weekly player-game rows 2020–2026 (QB, RB, WR, TE with a pass attempt, target or carry).
- `CLA-118_scripts/j2.jsonl`: 9,366 eligible WR/TE player-games per market (receiving yards, receptions), test seasons 2022–2026, with the CLA-081 walk-forward rung probabilities `p0`, `p2` and outcomes `y`.
- `CLA-105_scripts/nfl_legs105.jsonl`: NFL tail-total and alternate-spread legs with walk-forward expected rates `p1`.
- `research/loss_autopsy/legs_all.jsonl`: placed-ticket ledger (real Kalshi legs, Dec 2026).

## Outputs

| File | Rows | Content |
|---|---:|---|
| `fr.jsonl` | 18,732 | One row per player-game and market: `mk` (`recy`, `rec`), `s`, `w`, `g`, `pid`, `nm`, `tm`, `k` (WR/TE), `x` actual, `y[0..6]`, `p0`, `p2`, `mu`, `tpsn`, `ns`, `tw` (as-of twins), `act` (same-game targets and shares; outcome, never a feature), `fz` (full-season shares including the game predicted; leak canary only) |
| `tc.jsonl` | 3,558 | One row per team-game with 4+ earlier team games: `top1`, `hhi`, `fr1`, `fr2`, `rbsh` over the last 8 team games |
| `e1_recy.jsonl`, `e1_rec.jsonl` | 72 each | Single add-on test: rung `k`, feature `f`, `n`, `hit`, `br_raw`, `br_rc`, `d1e4` (Brier gain × 10⁻⁴, positive = better), `se1e4`, `t`, fold coefficients `cs` |
| `e2_recy.jsonl`, `e2_rec.jsonl` | 60 each | Nested test after target share. Array: rung, feature, n, gain from `ts` (× 10⁻⁴), its t, gain from the feature beyond `ts`, SE, t, side accuracy % for base, base+`ts`, base+`ts`+feature, fold coefficients |
| `cells.jsonl` | 178 | Operating cells. Array: feature, cell, bucket (0/1/2 tercile, `T` top tenth, `A` all), n, hit, mean probability, gap, week-clustered SE, Brier |
| `fid_recy.jsonl`, `fid_rec.jsonl` | 25 each | Required-fidelity simulation. First row: signal table `[rho, corr with residual, added R² points]`. Then arrays: rung, rho, n, gain beyond `ts` (× 10⁻⁴), t, side accuracy before, after, count and hit rate of legs rated 0.90+ before, count and hit rate after |
| `real_legs.jsonl` | 137 | Unique placed Kalshi NFL receiving legs joined to the twins: `ticker`, `side`, `prot`, `mk`, `thr`, `result`, `ask`, `wk`, `m` (matches found), `nm`, `x`, `ts`, `fra`, `ays`, `lead`, `p2` |

Rungs by index: `recy` = 15, 25, 40, 50, 75, 100, 125 yards; `rec` = 2, 3, 4, 5, 6, 8, 10 receptions.

## Twin definitions (`tw`)

Window `H` = the player's last 8 regular-season games with a stat row, strictly before the game predicted, from the current or previous season; require 4+ games. For each window game the team sums are taken from all QB/RB/WR/TE rows of that team in that game.

- `ts` = Σ player targets / Σ team targets.
- `fra` = Σ player targets / Σ team WR+TE targets (running-back targets removed from the pool).
- `ays` = Σ player air yards / Σ team WR+TE air yards.
- `rbsh` = Σ team RB targets / Σ team targets.
- `tsmin`, `tssd` = minimum and SD of the single-game target share.
- `lead` = share of window games in which the player had the most targets on his team (ties count).
- `ts3` = target share over the last 3 window games; trend `tstr = ts3 − ts`.
- `n` = window games.

## B1. Twin table (`fr.jsonl`)

```
cat research/claude_architect/reports/CLA-066_scripts/pg.jsonl research/claude_architect/reports/CLA-118_scripts/j2.jsonl | jq -s -c 'def sm(f): map(f) | add // 0; def sd: if length == 0 then null else (add / length) as $m | (map((. - $m) * (. - $m)) | add / length | sqrt) end; (map(select(.st == "REG"))) as $PG | ($PG | group_by(.g + "|" + .tm) | map({key: (.[0].g + "|" + .[0].tm), value: {at: sm(.tgt), wt: (map(select(.pos == "WR" or .pos == "TE")) | sm(.tgt)), rb: (map(select(.pos == "RB")) | sm(.tgt)), ay: (map(select(.pos == "WR" or .pos == "TE")) | sm(.ray)), mx: (map(.tgt) | max)}}) | from_entries) as $TG | ($PG | map(select(.pos == "WR" or .pos == "TE")) | group_by(.pid) | map({key: .[0].pid, value: (map({t: (.s * 100 + .w), s, g, tm, tgt, ray}) | sort_by(.t))}) | from_entries) as $H | .[] | select(.kind == null and .mk != null) | . as $r | ($r.s * 100 + $r.w) as $t | ($H[$r.pid] // []) as $all | ($all | map(select(.t < $t and .s >= $r.s - 1)) | .[-8:] | map(. + {tg: $TG[.g + "|" + .tm]}) | map(select(.tg.at > 0 and .tg.wt > 0))) as $h | ($all | map(select(.s == $r.s)) | map(. + {tg: $TG[.g + "|" + .tm]})) as $fs | ($all | map(select(.t == $t)) | .[0]) as $c | $TG[$r.g + "|" + $r.tm] as $ctg | ($h | length) as $n | ($h | sm(.tgt)) as $pt | ($h | sm(.tg.at)) as $T | ($h | sm(.tg.wt)) as $W | ($h | sm(.tg.ay)) as $A | ($h[-3:]) as $h3 | {mk: $r.mk, s: $r.s, w: $r.w, g: $r.g, pid: $r.pid, nm: $r.nm, tm: $r.tm, k: $r.k, x: $r.x, y: $r.y, p0: $r.p0, p2: $r.p2, mu: $r.mu, tpsn: $r.e.tpsn, ns: $r.e.ns, tw: (if $n >= 4 and $T > 0 and $W > 0 then {n: $n, ts: ($pt / $T), fra: ($pt / $W), ays: (if $A > 0 then (($h | sm(.ray)) / $A) else null end), rbsh: (($h | sm(.tg.rb)) / $T), tsmin: ($h | map(.tgt / .tg.at) | min), tssd: ($h | map(.tgt / .tg.at) | sd), lead: (($h | map(select(.tgt == .tg.mx)) | length) / $n), ts3: (($h3 | sm(.tgt)) / ($h3 | sm(.tg.at)))} else null end), act: (if $c != null and $ctg != null and $ctg.at > 0 then {tgt: $c.tgt, ts: ($c.tgt / $ctg.at), fra: (if $ctg.wt > 0 then ($c.tgt / $ctg.wt) else null end), at: $ctg.at} else null end), fz: (if ($fs | sm(.tg.wt)) > 0 then {ts: (($fs | sm(.tgt)) / ($fs | sm(.tg.at))), fra: (($fs | sm(.tgt)) / ($fs | sm(.tg.wt)))} else null end)}' > research/claude_architect/reports/CLA-133_scripts/fr.jsonl
```

Point-in-time guard: the window is `select(.t < $t and .s >= $r.s - 1) | .[-8:]`. `act` and `fz` use the game predicted and are outcome / canary fields only. Check: 18,732 rows, 6 with a null `tw`, none with a null `act`.

## B2. Team concentration (`tc.jsonl`)

```
jq -s -c 'def sm(f): map(f) | add // 0; (map(select(.st == "REG" and .tgt > 0))) as $PG | ($PG | group_by(.tm) | map({key: .[0].tm, value: (group_by(.g) | map({g: .[0].g, t: (.[0].s * 100 + .[0].w), s: .[0].s, pl: map({pid, pos, tgt})}) | sort_by(.t))}) | from_entries) as $TH | $TH | to_entries[] | .key as $tm | .value as $gs | range(0; $gs | length) as $i | $gs[$i] as $cur | ($gs[0:$i] | map(select(.s >= $cur.s - 1)) | .[-8:]) as $h | select(($h | length) >= 4) | ($h | map(.pl[]) | group_by(.pid) | map({pos: .[0].pos, tgt: sm(.tgt)})) as $ag | ($ag | sm(.tgt)) as $T | ($ag | map(select(.pos == "WR" or .pos == "TE"))) as $wt | ($wt | sm(.tgt)) as $W | {g: $cur.g, tm: $tm, t: $cur.t, s: $cur.s, n: ($h | length), top1: (($ag | map(.tgt) | max) / $T), hhi: ($ag | map((.tgt / $T) * (.tgt / $T)) | add), fr1: (($wt | map(.tgt) | max) / $W), fr2: (($wt | map(.tgt) | sort | .[-2:] | add) / $W), rbsh: (($ag | map(select(.pos == "RB")) | sm(.tgt)) / $T)}' research/claude_architect/reports/CLA-066_scripts/pg.jsonl > research/claude_architect/reports/CLA-133_scripts/tc.jsonl
```

`fr1` = the leading WR/TE share of the team WR+TE target pool over the last 8 team games; `fr2` = the top two; `hhi` = Σ share² over all targets.

## T1. Persistence of next-game target share (report §4)

`jq -s` on `fr.jsonl`, rows `mk == "recy"` with non-null `tw` and `fz` (9,363). Part 1: Pearson correlations of each twin with `act.ts`. Part 2, for test seasons 2023–2026 and each position: OLS of `act.ts` on `tw.ts` over earlier seasons; residual `e`; each further feature standardised on the training rows and fitted by `c = Σ e·z / Σ z²`; out-of-sample change in squared error summed over rows, divided by the total sum of squares around the training mean (R² points); t from season-week clusters. Features: `fra`, `ays`, `lead`, `tsmin`, `tssd`, `tstr`, `rbsh`, `tpsn`, `fz.ts`.

## E1. Single add-on test (report §6.1)

The CLA-118 E1 program (`CLA-118_scripts/README.md`) with these changes: input `fr.jsonl`; rows need non-null `tw` and `fz`; the feature vector is `[.tw.ts, .tw.fra, .tw.ays, (1.5 * .tw.ts + 0.7 * .tw.ays), .tw.tsmin, .tw.tssd, .tw.lead, (.tw.ts3 - .tw.ts), .tw.rbsh, .fz.ts, .act.ts, .act.tgt]`, standardised within position on the training seasons; no validity mask. The last three are the leak canary and two oracles.

## E2. Nested test after target share (report §6.2)

Receiving yards shown; for receptions set `"rec"` and `[2,3,4,5,6,8]`.

```
jq -s -c 'def clipp: if . < 0.002 then 0.002 elif . > 0.998 then 0.998 else . end; def lgt: (. / (1 - .)) | log; def sg: 1 / (1 + ((0 - .) | exp)); def sq: . * .; def msd: (add / length) as $m | [$m, ((map((. - $m) * (. - $m)) | add / length) | sqrt)]; def fv: [.tw.ts, .tw.fra, .tw.ays, .tw.lead, .tw.tsmin, .tw.tssd, (.tw.ts3 - .tw.ts), .tw.rbsh, .tpsn, .fz.ts, .act.tgt]; def fit1($T; $fi): reduce range(0; 6) as $it (0; . as $c | ($T | reduce .[] as $r ([0, 0]; $r.v[$fi] as $x | (($r.o + $c * $x) | sg) as $p | [.[0] + ($r.y - $p) * $x, .[1] + $p * (1 - $p) * $x * $x])) as $g | $c + ($g[0] / ($g[1] + 0.000001))); ["ts","fra","ays","lead","tsmin","tssd","tstr","rbsh","tpsn","fz_ts","act_tgt"] as $FN | "recy" as $MK | [15,25,40,50,75,100] as $KS | (map(select(.mk == $MK and .tw != null and .fz != null))) as $D | [(2023, 2024, 2025, 2026) as $S | ($D | map(select(.s < $S))) as $tr0 | ($D | map(select(.s == $S))) as $te0 | (reduce ("WR", "TE") as $k ({}; .[$k] = ([range(0; 11)] | map(. as $i | $tr0 | map(select(.k == $k) | fv[$i]) | msd)))) as $MS | def std: . as $r | $MS[$r.k] as $ms | ($r | fv) as $f | [range(0; 11) | . as $i | (($f[$i] - $ms[$i][0]) / $ms[$i][1])]; ($tr0 | map({y, L: (.p2 | map(clipp | lgt)), v: std})) as $tr | ($te0 | map({w: (.s * 100 + .w), y, L: (.p2 | map(clipp | lgt)), v: std})) as $te | range(0; 6) as $j | (reduce range(0; 8) as $it ([0, 1]; . as $ab | ($tr | reduce .[] as $r ([0, 0, 0, 0, 0]; $r.L[$j] as $l | (($ab[0] + $ab[1] * $l) | sg) as $p | ($p * (1 - $p)) as $q | ($r.y[$j] - $p) as $e | [.[0] + $e, .[1] + $e * $l, .[2] + $q, .[3] + $q * $l, .[4] + $q * $l * $l])) as $g | (($g[2] * $g[4]) - ($g[3] * $g[3])) as $det | [$ab[0] + (($g[4] * $g[0] - $g[3] * $g[1]) / $det), $ab[1] + (($g[2] * $g[1] - $g[3] * $g[0]) / $det)])) as $ab | ($tr | map({o: ($ab[0] + $ab[1] * .L[$j]), y: .y[$j], v})) as $T0 | fit1($T0; 0) as $c0 | ($T0 | map({o: (.o + $c0 * .v[0]), y, v})) as $T | range(1; 11) as $fi | fit1($T; $fi) as $c | {S: $S, j: $j, fi: $fi, c: $c, wk: ($te | map(($ab[0] + $ab[1] * .L[$j]) as $o | ($o | sg) as $pb | (($o + $c0 * .v[0]) | sg) as $p1 | (($o + $c0 * .v[0] + $c * .v[$fi]) | sg) as $pf | .y[$j] as $y | {w, d: ((($p1 - $y) | sq) - (($pf - $y) | sq)), d0: ((($pb - $y) | sq) - (($p1 - $y) | sq)), a0: (if ($pb >= 0.5) == ($y == 1) then 1 else 0 end), a1: (if ($p1 >= 0.5) == ($y == 1) then 1 else 0 end), a2: (if ($pf >= 0.5) == ($y == 1) then 1 else 0 end)}) | group_by(.w) | map([length, (map(.d) | add), (map(.d0) | add), (map(.a0) | add), (map(.a1) | add), (map(.a2) | add)]))}] | group_by([.j, .fi]) | map(. as $G | ($G | map(.wk[])) as $W | ($W | map(.[0]) | add) as $N | ($W | length) as $C | (($W | map(.[1]) | add) / $N) as $m | (($W | map(.[2]) | add) / $N) as $m0 | ((($C / ($C - 1)) * ($W | map((.[1] - .[0] * $m) | . * .) | add) | sqrt) / $N) as $se | ((($C / ($C - 1)) * ($W | map((.[2] - .[0] * $m0) | . * .) | add) | sqrt) / $N) as $se0 | [$KS[$G[0].j], $FN[$G[0].fi], $N, ($m0 * 1000000 | round / 100), ($m0 / $se0 * 100 | round / 100), ($m * 1000000 | round / 100), ($se * 1000000 | round / 100), ($m / $se * 100 | round / 100), (($W | map(.[3]) | add) / $N * 10000 | round / 100), (($W | map(.[4]) | add) / $N * 10000 | round / 100), (($W | map(.[5]) | add) / $N * 10000 | round / 100), ($G | sort_by(.S) | map(.c * 1000 | round / 1000 | tostring) | join("/"))]) | .[]' research/claude_architect/reports/CLA-133_scripts/fr.jsonl > research/claude_architect/reports/CLA-133_scripts/e2_recy.jsonl
```

Method: per test season, a two-parameter recalibration of the baseline score on earlier seasons (Newton), then a one-coefficient fit of standardised `ts` with that score as offset, then a one-coefficient fit of each further feature with the `ts`-augmented score as offset. Standard errors cluster on season-week: `SE = sqrt(C/(C−1) · Σ_c (S_c − n_c·m)²) / N`.

## F1. Required-fidelity simulation (report §7)

E2 with the feature vector replaced by synthetic signals, rungs 0–3 only, and two extra columns. Before the folds:

```
(reduce ("WR", "TE") as $k ({}; ($D0 | map(select(.k == $k))) as $d | ($d | map(.tw.ts) | add / length) as $mx | ($d | map(.act.ts) | add / length) as $my | (($d | map((.tw.ts - $mx) * (.act.ts - $my)) | add) / ($d | map((.tw.ts - $mx) | sq) | add)) as $b | .[$k] = [($my - $b * $mx), $b])) as $AB | ($D0 | map(. + {e: (.act.ts - $AB[.k][0] - $AB[.k][1] * .tw.ts)})) as $D1 | ($D1 | length) as $NN | ([range(0; $NN) | . as $i | $D1[$i] + {z: $D1[(($i + 3571) % $NN)].e}]) as $D | def fv: . as $r | [$r.tw.ts] + ($RHO | map(. * $r.e + ((1 - . * .) | sqrt) * $r.z));
```

`e` is the part of the game's target share that the 8-game share does not explain; `z` is the same residual from an unrelated row 3,571 places away (correlation with `e` 0.012), used as noise. The signal `rho·e + sqrt(1 − rho²)·z` therefore reveals a fraction rho² of the unexplained share. `$RHO = [0.1, 0.15, 0.22, 0.32, 0.45, 0.71]`. A first version mixed `ts + λ·e` with no noise; that reveals `e` exactly to any two-parameter fit and was discarded.

## C1. Operating cells (report §6.3–6.5)

```
jq -s -c 'def r3: (. * 1000 | round / 1000); (map(select(.tw != null))) as $D | [ (2023, 2024, 2025, 2026) as $S | ("fra", "ays", "lead") as $ft | (reduce ("WR", "TE") as $k ({}; ($D | map(select(.mk == "recy" and .s < $S and .k == $k) | .tw[$ft]) | sort) as $v | .[$k] = [$v[(($v | length) / 3 | floor)], $v[(2 * ($v | length) / 3 | floor)], $v[(($v | length) * 0.9 | floor)]])) as $CUT | $D[] | select(.s == $S) | . as $r | $CUT[$r.k] as $c | ($r.tw[$ft]) as $v | (if $v < $c[0] then 0 elif $v < $c[1] then 1 else 2 end) as $b | (if $v >= $c[2] then 1 else 0 end) as $top | (if $r.mk == "recy" then ((if $r.p2[0] >= 0.9 then {cell: "F15", y: $r.y[0], p: $r.p2[0]} else empty end), ([range(0; 7) | select($r.p2[.] >= 0.9)] | if length > 0 then (max as $j | {cell: "FB_recy", y: $r.y[$j], p: $r.p2[$j]}) else empty end), (if (1 - $r.p2[4]) >= 0.9 then {cell: "C75", y: (1 - $r.y[4]), p: (1 - $r.p2[4])} else empty end), (if (1 - $r.p2[5]) >= 0.9 then {cell: "C100", y: (1 - $r.y[5]), p: (1 - $r.p2[5])} else empty end), ([range(0; 7) | select((1 - $r.p2[.]) >= 0.9)] | if length > 0 then (min as $j | {cell: "CT_recy", y: (1 - $r.y[$j]), p: (1 - $r.p2[$j])}) else empty end), (if $r.p2[5] >= 0.15 then {cell: "B100", y: $r.y[5], p: $r.p2[5]} else empty end), (if $r.p2[4] >= 0.3 then {cell: "B75", y: $r.y[4], p: $r.p2[4]} else empty end)) else ((if $r.p2[0] >= 0.9 then {cell: "F2", y: $r.y[0], p: $r.p2[0]} else empty end), ([range(0; 7) | select($r.p2[.] >= 0.9)] | if length > 0 then (max as $j | {cell: "FB_rec", y: $r.y[$j], p: $r.p2[$j]}) else empty end), (if (1 - $r.p2[4]) >= 0.9 then {cell: "C6", y: (1 - $r.y[4]), p: (1 - $r.p2[4])} else empty end), (if (1 - $r.p2[5]) >= 0.9 then {cell: "C8", y: (1 - $r.y[5]), p: (1 - $r.p2[5])} else empty end), ([range(0; 7) | select((1 - $r.p2[.]) >= 0.9)] | if length > 0 then (min as $j | {cell: "CT_rec", y: (1 - $r.y[$j]), p: (1 - $r.p2[$j])}) else empty end), (if $r.p2[5] >= 0.15 then {cell: "B8", y: $r.y[5], p: $r.p2[5]} else empty end), (if $r.p2[4] >= 0.3 then {cell: "B6", y: $r.y[4], p: $r.p2[4]} else empty end)) end) | . + {ft: $ft, b: $b, top: $top, w: ($r.s * 100 + $r.w)} ] | def agg: . as $G | length as $N | ((map(.y - .p) | add) / $N) as $m | (group_by(.w) | map([length, (map(.y - .p) | add)])) as $W | ($W | length) as $C | (if $C > 1 then ((($C / ($C - 1)) * ($W | map((.[1] - .[0] * $m) | . * .) | add) | sqrt) / $N) else null end) as $se | [$N, ((map(.y) | add) / $N | r3), ((map(.p) | add) / $N | r3), ($m | r3), (if $se != null then ($se | r3) else null end), ((map((.y - .p) * (.y - .p)) | add) / $N | (. * 10000 | round / 10000))]; (group_by([.ft, .cell, .b]) | map([.[0].ft, .[0].cell, (.[0].b | tostring)] + agg)), (map(select(.top == 1)) | group_by([.ft, .cell]) | map([.[0].ft, .[0].cell, "T"] + agg)), (map(select(.ft == "fra")) | group_by(.cell) | map(["all", .[0].cell, "A"] + agg)) | .[]' research/claude_architect/reports/CLA-133_scripts/fr.jsonl > research/claude_architect/reports/CLA-133_scripts/cells.jsonl
```

Cells: `F15` / `F2` = YES 15+ yards / 2+ receptions rated 0.90+; `FB_*` = the highest rung rated 0.90+; `C75`, `C100`, `C6`, `C8` = NO at that rung rated 0.90+; `CT_*` = the tightest NO rung rated 0.90+; `B100`, `B75`, `B8`, `B6` = breakout candidates (YES probability 0.15+ at 100 yards or 8 receptions, 0.30+ at 75 yards or 6 receptions). Tercile and top-tenth cuts come from earlier seasons, within position.

The air-yards ceiling follow-up (§6.4) repeats `C75`, `C100`, `CT_recy` with `hi = ays ≥ training 67th percentile`, split by season and position, plus a walk-forward haircut: for test seasons 2024–2026 the flagged cell's mean gap over earlier test seasons, shrunk with 100 pseudo-rows, is added to the probability.

## G1. Tail-total and spread legs (report §6.6)

`cat tc.jsonl CLA-105_scripts/nfl_legs105.jsonl | jq -s`. Keep legs with `s ≥ 2021`, `per != "P"`, non-null `p1`, and both teams present in `tc.jsonl`. Game features: mean and maximum of the two teams' `fr1`, mean `hhi`, mean `fr2`, mean `rbsh`. Family = first two characters of the class (`TC`, `TF`, `SF`, `SD`). For test seasons 2023–2026: offset = log-odds of `p1`, one-coefficient fit per standardised feature on earlier seasons (the `fit1` function above), Brier change clustered on season-week (`g[0:7]`). Cell table: legs with `p1 ≥ 0.90` by training-defined tercile of mean `fr1`.

## R1. Real placed legs (report §6.7)

```
grep -h -e "\"sport\": \"nfl\"" -e "\"s\":2026" research/loss_autopsy/legs_all.jsonl research/claude_architect/reports/CLA-133_scripts/fr.jsonl | jq -s -c 'def key: (split(" ") | map(select(test("^(Jr\\.?|Sr\\.?|II|III|IV|V)$") | not))) as $p | (($p[0][0:1] + $p[-1]) | ascii_upcase | gsub("[^A-Z]"; "")); (map(select(.tw != null and .s == 2026)) | map(. + {key: (.nm | key)})) as $F | (map(select(.sport == "nfl" and (.market | test("^KXNFLREC")))) | group_by(.ticker + "|" + .side) | map({ticker: .[0].ticker, side: .[0].side, market: .[0].market, result: .[0].result, ask: (map(.ask) | map(select(. != null)) | .[0]), calp: (map(.cal_p) | map(select(. != null)) | .[0]), nt: length})) as $L | $L[] | . as $l | ($l.ticker | split("-")) as $t | ($t[1][2:5]) as $mon | ($t[1][5:7] | tonumber) as $day | (if $mon == "SEP" then $day - 10 elif $mon == "OCT" then 20 + $day elif $mon == "NOV" then 51 + $day elif $mon == "DEC" then 81 + $day else 112 + $day end) as $dd | (($dd / 7 | floor) + 1) as $wk | ($t[2] | gsub("[0-9]"; "")) as $seg | (if ($l.market | test("YDS")) then "recy" else "rec" end) as $mk | ($F | map(select(.w == $wk and .mk == $mk and (.key as $k | ($seg | endswith($k)) and ((($seg | length) - ($k | length)) | . == 2 or . == 3))))) as $c | {ticker: $l.ticker, side: $l.side, prot: ($l.market | endswith("PROT")), mk: $mk, thr: ($t[3] | tonumber? // null), result: $l.result, ask: $l.ask, calp: $l.calp, nt: $l.nt, wk: $wk, m: ($c | length), nm: $c[0].nm, k: $c[0].k, x: $c[0].x, ts: $c[0].tw.ts, fra: $c[0].tw.fra, ays: $c[0].tw.ays, lead: $c[0].tw.lead, p2: $c[0].p2}' > research/claude_architect/reports/CLA-133_scripts/real_legs.jsonl
```

The week is derived from the ticker date (week 1 of 2026 starts Thursday September 10). The player is matched on first initial plus last name against the ticker's third segment with digits removed and a 2- or 3-letter team prefix. 97 of 137 legs matched one row each; on all 97 the ledger result agrees with the box-score value against the threshold. The 40 unmatched legs are running backs and receivers outside the CLA-118 eligible set.

## Runner notes

- Python, DuckDB and gzip readers were refused again; FTN charting files are outside the repo (`/workspace/nfl_cos050_051/raw`), so `read_thrown` was not read.
- A jq object literal whose values held nested `reduce` expressions failed with "unexpected ':'"; binding each `reduce` to a variable first and emitting arrays worked.
- Four heavy passes in parallel each finished in under a minute.
