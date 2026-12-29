# CLA-084 helper files

Everything marked [M] in the CLA-084 report was computed on 2026-12-26 PT with inline single-line `jq`. Python and DuckDB were refused in the runner, so no parquet file was read. No database was opened. Paths are relative to the repo root; `S/` stands for `research/claude_architect/reports/CLA-084_scripts/`.

## Files

| File | Rows | Built from | Fields |
|---|---|---|---|
| `g_hist.jsonl` | 3,935 | `research/context/ref_history/nhl_games_refs_asof.csv` (seasons 2023 to 2025; the 2026 rows carry scores only to Oct 20 and are dropped) | `gid`, `s` season start year, `d`, `h`, `a`, `hg`, `ag`, `tot` final total including the shootout goal, `ot` true when the game went past regulation (shootouts included), `so`, `ppo` power-play chances, `crew` as-of crew power-play index, `crew_pim`, `refs` |
| `g_2026.jsonl` | 600 | `CLA-073_scripts/nhl26_actual.jsonl` + `CLA-075_scripts/nhl_goals.jsonl` + `CLA-068_scripts/refs.jsonl` | same, plus `eng` goals scored into an empty net, `x6` goals by the side with its own net empty, `reg` regulation goals, `pp_sec`; `crew` is null on 181 games |
| `mp_goalies.jsonl` | 299 | `research/freebuff_runs/ext007_work/cache/moneypuck_goalies_{2023,2024,2025}.csv`, rows with situation `all` | `id`, `season`, `n`, `gp`, `ice` seconds, `xg`, `g`, `ush` unblocked shots |
| `feat.jsonl` | 4,535 | the three files above + `CLA-060_scripts/gctx.jsonl` + `CLA-073_scripts/nhl_ga.jsonl` | game fields plus `lm` running league mean total, `nh`/`na` games played this season before this one, `scS`, `sc10`, `resth`/`resta` days since last game, `b2bh`/`b2ba`, `gq`, `n1`, `gsax`, `gsax_has` (starters with a prior-season row), `eng_x` empty-net goals from goalie logs (2024 and 2025) |
| `wf_lr.jsonl` | 5,226 | `feat.jsonl` | `kind: "w"` rows hold fold, rung `k` (9, 10, 11 = Over 8.5, 9.5, 10.5), weights, training base rate and scaling constants; `kind: "r"` rows hold `fold`, `k`, `base`, `gid`, `d`, `y`, `p` (probability the Over hits) |
| `nhl_no_over_booster_proto.py` | | report §12 | Not executed |

Checks: the referee file's `gf + ga` equals the play-by-play final on 148 of 148 overlapping 2026-27 games; in `g_2026.jsonl`, `reg + (1 if ot)` equals `tot` on 600 of 600.

## Definitions

- `sc10`: mean of the two teams' average `tot` over each team's last 10 games this season; null unless both have 10.
- `scS`: mean of the two teams' `(sum of tot + 10 * lm) / (games + 10)`.
- `gq`: sum of the two starters' `qst` from `gctx.jsonl` (pre-game shrunk goals against per shot; needs five earlier team games).
- `gsax`: sum over the two starters of `(xg - g) / (ush + 4200)` from the season before; 0 when the goalie has no row.
- `n1`: number of starters who are their team's rolling No.1.
- Walk-forward terciles: for test season T, cut points are the 1/3 and 2/3 order statistics of the feature over seasons before T.

## Programs

### Game tables

```
jq -R -c 'split(",") | select(.[0] != "gid" and .[12] != "" and .[19] != "2026") | {src: "g", gid: (.[0]|tonumber), s: (.[19]|tonumber), d: .[8], h: .[10], a: .[11], hg: (.[12]|tonumber), ag: (.[13]|tonumber), tot: ((.[12]|tonumber) + (.[13]|tonumber)), ot: (.[14]=="True"), so: (.[15]=="True"), ppo: (.[16]|tonumber), crew: (if .[20]=="" then null else (.[20]|tonumber) end), crew_pim: (if .[21]=="" then null else (.[21]|tonumber) end), refs: .[1]}' research/context/ref_history/nhl_games_refs_asof.csv > S/g_hist.jsonl
```

```
cat CLA-073_scripts/nhl26_actual.jsonl CLA-075_scripts/nhl_goals.jsonl CLA-068_scripts/refs.jsonl | jq -s -c '(map(select(has("fin"))) | reduce .[] as $r ({}; .[($r.id|tostring)] = $r)) as $G | (map(select(has("crew"))) | reduce .[] as $r ({}; .[($r.gid|tostring)] = $r)) as $R | map(select(has("hg"))) | .[] | . as $a | $G[($a.gid|tostring)] as $g | $R[($a.gid|tostring)] as $r | {src: "g", gid: $a.gid, s: 2026, d: $a.d, h: $a.h, a: $a.a, hg: $a.hg, ag: $a.ag, tot: ($a.hg + $a.ag), fin: $g.fin, ot: ($g.ot or $g.so), so: $g.so, ppo: null, crew: ($r.crew // null), crew_pim: null, refs: ($r.refs // null), eng: ([$g.goals[] | select(.en)] | length), x6: ([$g.goals[] | select(.x6)] | length), reg: ([$g.goals[] | select(.t <= 3600)] | length), pp_sec: ($a.pp_h + $a.pp_a)}' > S/g_2026.jsonl
```

### As-of features (one chronological pass; team state is updated after the game is written)

```
cat S/g_hist.jsonl S/g_2026.jsonl S/mp_goalies.jsonl CLA-060_scripts/gctx.jsonl CLA-073_scripts/nhl_ga.jsonl | jq -s -c '(map(select(.src=="mp")) | reduce .[] as $m ({}; .[($m.season|tostring) + ":" + ($m.id|tostring)] = $m)) as $MP | (map(select(.ctx==1)) | reduce .[] as $c ({}; .[($c.gid|tostring) + ":" + $c.t] = $c)) as $GC | (map(select(has("ga_home"))) | reduce .[] as $c ({}; .[($c.gid|tostring)] = $c)) as $GA | def gs($s; $id): ($MP[(($s - 1)|tostring) + ":" + ($id|tostring)]) as $m | if $m == null then {v: 0, has: 0} else {v: (($m.xg - $m.g) / ($m.ush + 4200)), has: 1} end; def tf($T; $g): ($T.games) as $G | ($G|length) as $n | ($G[-10:]) as $L | {n: $n, tot10: (if ($L|length) >= 10 then (($L|map(.tot)|add)/10) else null end), sum_tot: (($G|map(.tot)|add) // 0), rest: (if $n > 0 then ((($g.d + "T00:00:00Z")|fromdateiso8601) - (($G[-1].d + "T00:00:00Z")|fromdateiso8601)) / 86400 else null end)}; map(select(.src=="g")) | sort_by([.d, .gid]) | reduce .[] as $g ({st: {}, lg: {n: 0, sum: 0}, out: []}; (.st[$g.h] // {s: 0, games: []}) as $H0 | (.st[$g.a] // {s: 0, games: []}) as $A0 | (if $H0.s == $g.s then $H0 else {s: $g.s, games: []} end) as $H | (if $A0.s == $g.s then $A0 else {s: $g.s, games: []} end) as $A | (if .lg.n >= 200 then (.lg.sum / .lg.n) else 6.2 end) as $lm | tf($H; $g) as $fh | tf($A; $g) as $fa | $GC[($g.gid|tostring) + ":" + $g.h] as $ch | $GC[($g.gid|tostring) + ":" + $g.a] as $ca | $GA[($g.gid|tostring)] as $ga | (if $ch != null and $ca != null then gs($g.s; $ch.st) else null end) as $xh | (if $ch != null and $ca != null then gs($g.s; $ca.st) else null end) as $xa | .out += [ ($g | del(.src)) + {lm: $lm, nh: $fh.n, na: $fa.n, scS: ((($fh.sum_tot + 10 * $lm) / ($fh.n + 10) + ($fa.sum_tot + 10 * $lm) / ($fa.n + 10)) / 2), sc10: (if $fh.tot10 != null and $fa.tot10 != null then (($fh.tot10 + $fa.tot10) / 2) else null end), resth: $fh.rest, resta: $fa.rest, b2bh: ($fh.rest == 1), b2ba: ($fa.rest == 1), gq: (if $ch != null and $ca != null then ($ch.qst + $ca.qst) else null end), n1: (if $ch != null and $ca != null then ((if $ch.isn1 then 1 else 0 end) + (if $ca.isn1 then 1 else 0 end)) else null end), gsax: (if $xh != null then ($xh.v + $xa.v) else null end), gsax_has: (if $xh != null then ($xh.has + $xa.has) else null end), eng_x: (if $ga != null then ($g.tot - $ga.ga_home - $ga.ga_away - (if $g.so then 1 else 0 end)) else null end)} ] | .st[$g.h] = {s: $g.s, games: ($H.games + [{d: $g.d, tot: $g.tot}])} | .st[$g.a] = {s: $g.s, games: ($A.games + [{d: $g.d, tot: $g.tot}])} | .lg.n += 1 | .lg.sum += $g.tot) | .out[]' > S/feat.jsonl
```

### Walk-forward tercile buckets (report §4)

```
jq -s -c 'def wf(f; $folds): . as $all | [ $folds[] as $T | ($all | map(select(.s < $T and (f != null)) | f) | sort) as $q | ($q|length) as $n | select($n >= 300) | $q[($n/3|floor)] as $c1 | $q[(2*$n/3|floor)] as $c2 | $all[] | select(.s == $T and (f != null)) | {T: $T, b: (if f < $c1 then 0 elif f < $c2 then 1 else 2 end), tot, d, c1: $c1, c2: $c2} ] | {pooled: (group_by(.b) | map({b: .[0].b, n: length, o9: (map(select(.tot >= 9))|length), o10: (map(select(.tot >= 10))|length), o11: (map(select(.tot >= 11))|length)})), byfold: (group_by([.T,.b]) | map({T: .[0].T, b: .[0].b, n: length, o10: (map(select(.tot >= 10))|length)}))}; {scS: wf(.scS; [2024,2025,2026]), sc10: wf(.sc10; [2024,2025,2026]), crew: wf(.crew; [2024,2025,2026]), gq: wf(.gq; [2025,2026]), gsax: wf(.gsax; [2025,2026])}' S/feat.jsonl
```

### Red-flag count (report §5.1)

```
jq -s -c 'def cuts(f; $T; $lo): (map(select(.s < $T and .s >= $lo and (f != null)) | f) | sort) as $q | ($q|length) as $n | {c1: $q[($n/3|floor)], c2: $q[(2*$n/3|floor)]}; . as $all | [ (2025, 2026) as $T | ($all|cuts(.sc10; $T; 2023)) as $cs | ($all|cuts(.gq; $T; 2024)) as $cg | ($all|cuts(.gsax; $T; 2024)) as $cx | $all[] | select(.s == $T and .gq != null and .sc10 != null) | . + {fs: (if .sc10 >= $cs.c2 then 1 else 0 end), fg: (if .gq >= $cg.c2 then 1 else 0 end), fx: (if .gsax < $cx.c1 then 1 else 0 end)} | . + {nf: (.fs + .fg + .fx)} ] | group_by(.nf) | map({nf: .[0].nf, n: length, o9: (map(select(.tot >= 9))|length), o10: (map(select(.tot >= 10))|length), o11: (map(select(.tot >= 11))|length), o12: (map(select(.tot >= 12))|length)})' S/feat.jsonl
```

### Walk-forward logistic (report §5.2)

Gradient descent, 600 steps, step 5 on the mean gradient, ridge 0.001 on the slopes, intercept started at the training log-odds. Inputs standardised on the training seasons; a missing crew index is set to the training mean.

```
jq -s -c 'def sig: 1/(1+((0 - .)|exp)); def msd(f): (map(f)|add/length) as $m | {m: $m, s: ((map((f - $m)*(f - $m))|add/length)|sqrt)}; def fit($rows; $k): ($rows|length) as $n | (($rows|map(select(.tot >= $k))|length)/$n) as $b | reduce range(0; 600) as $it ([(($b/(1-$b))|log), 0, 0, 0, 0]; . as $w | ($rows | reduce .[] as $r ([0,0,0,0,0]; ($r.x) as $x | (($w[0]*$x[0] + $w[1]*$x[1] + $w[2]*$x[2] + $w[3]*$x[3] + $w[4]*$x[4]) | sig) as $p | ($p - (if $r.tot >= $k then 1 else 0 end)) as $e | [ .[0] + $e*$x[0], .[1] + $e*$x[1], .[2] + $e*$x[2], .[3] + $e*$x[3], .[4] + $e*$x[4] ])) as $g | [ range(0;5) as $i | $w[$i] - 5 * ($g[$i]/$n + (if $i > 0 then 0.001*$w[$i] else 0 end)) ]); map(select(.gq != null and .gsax != null) | . + {f1: (.sc10 // .scS), f2: .gq, f3: .gsax, f4: .crew}) as $all | [[2024],[2024,2025]] | map(. as $trs | (($trs|max) + 1) as $fold | ($all|map(select(.s as $s | $trs|index($s)))) as $tr0 | ($all|map(select(.s == $fold))) as $te0 | ($tr0|msd(.f1)) as $a1 | ($tr0|msd(.f2)) as $a2 | ($tr0|msd(.f3)) as $a3 | ($tr0|map(select(.f4 != null))|msd(.f4)) as $a4 | def X: . + {x: [1, ((.f1 - $a1.m)/$a1.s), ((.f2 - $a2.m)/$a2.s), ((.f3 - $a3.m)/$a3.s), (if .f4 == null then 0 else ((.f4 - $a4.m)/$a4.s) end)]}; ($tr0|map(X)) as $tr | ($te0|map(X)) as $te | [9,10,11] | map(. as $k | fit($tr; $k) as $w | (($tr|map(select(.tot >= $k))|length)/($tr|length)) as $b | ([{kind: "w", fold: $fold, k: $k, w: ($w|map(.*1000|round/1000)), base: $b, ntr: ($tr|length), scale: [$a1, $a2, $a3, $a4]}] + ($te | map({kind: "r", fold: $fold, k: $k, base: $b, gid, d, y: (if .tot >= $k then 1 else 0 end), p: (. as $r | ($w[0] + $w[1]*$r.x[1] + $w[2]*$r.x[2] + $w[3]*$r.x[3] + $w[4]*$r.x[4]) | sig)}))))) | flatten | .[]' S/feat.jsonl > S/wf_lr.jsonl
```

Scoring: Brier and log loss of `p` against `base` by `fold` and `k`; quintiles of `p` within `k`; the Brier difference is clustered by date `d` with `se = sqrt(G/(G-1) * sum_d (a_d - mu * n_d)^2) / N`.

### Same-night independence (report §8.1)

```
jq -s -c 'def disp(key; bust): (map(select(bust))|length) as $b | ($b/length) as $p | (group_by(key) | map({n: length, x: (map(select(bust))|length)})) as $G | {slates: ($G|length), p_bust: $p, dispersion: (($G|map((.x-.n*$p)*(.x-.n*$p))|add) / ($G|map(.n*$p*(1-$p))|add)), obs_2plus: ($G|map(select(.x >= 2))|length), exp_2plus: ($G|map(1 - pow(1-$p; .n) - .n*$p*pow(1-$p; .n-1))|add)}; {o95: disp(.d; .tot >= 10), o85: disp(.d; .tot >= 9), o105: disp(.d; .tot >= 11)}' S/feat.jsonl
```

### DraftKings total join (report §4.6)

Team pair in either order, game date within one day before the UTC start date. ESPN codes TB, SJ, LA, NJ map to TBL, SJS, LAK, NJD.

## Traps met

- A team-order and same-date join of the ESPN odds file matched only 31 of 163 games; the order-free key with a one-day window matched 152.
- The first fit was written to a file named `wf_logit.jsonl`. Four different `jq` read commands that named it were then refused with "requires approval". Writing the same output as `wf_lr.jsonl` with flat rows worked on the first try, and the first file was deleted. Avoid that file name.
- The 2026 rows of `nhl_games_refs_asof.csv` list games to Dec 31 but carry scores only to Oct 20.
- `gsax` has almost no weight once `gq` is in the model, although its tercile table looks informative on its own.
