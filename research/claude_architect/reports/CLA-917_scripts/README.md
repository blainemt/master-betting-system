# CLA-917 scripts — arena official-scorer SOG bias (NHL-03), walk-forward pass 4

Research only. Built 2026-12-30 (04:43–05:10 AM PT) by Claude Architect worker 5. Every number came from inline `jq`. `cla917_rink_residual_shadow.py` was **written but never executed** (`python3` needs approval in this runner). No SQLite database was opened. No outcome dated 2026-12-27 or later was used: box files are filtered with `gameDate < "2026-12-27"` in the first extract.

`R = /workspace/master-betting/research/claude_architect/reports/CLA-917_scripts` (type full paths; this runner refuses shell variables).

## Files

| File | Rows | Built from | What it is |
|---|---|---|---|
| `box917.jsonl` | 17,712 | `data/raw/nhl_box/*.json` | Skater rows of 492 finished games before Dec 27: `g`, `d`, `st` (puck drop UTC), `H`, `A`, `hm`, `pid`, `sog`, `toi` |
| `boxp917.jsonl` | 17,712 | same | Same keys with `pts`, `gl`, `as` |
| `pred917.jsonl` | 18,871 | `data/predictions/nhl_2026-1*.json` | Production SOG forecast per skater: `pd` slate date, `gen` generation stamp, `g`, `pid`, `tm`, `m` mean, `pmf` (counts 0–5; the rest is tail mass) |
| `predp917.jsonl` | 18,871 | same | Points forecast: `pm` mean, `p0` = P(0 points), `p1` |
| `sk917.jsonl` | 13,220 | box917 + pred917 | Joined on `g` + `pid`. `pre` = forecast stamped before puck drop. With several versions, the latest pre-game one is kept (else the earliest). `y` = realized SOG |
| `skp917.jsonl` | 13,220 | boxp917 + predp917 | Same join for points (`y` = points, `m` = mean, `p0`) |
| `wf917.jsonl` | 13,112 | sk917 | Neutral sites removed. Adds strictly prior-date sums `[sum y, sum m, n]`: `ra` rink both benches, `rv` rink visitors, `rh` rink home skaters, `ta` skater's team all venues, `tr` team on the road, `lg` league |
| `legs917.jsonl` | 37,718 | wf917 | Scored legs, Nov 1–Dec 26, `pre` only. `w` train/test, `cls`, `k`, `hit`, `p` (probability under each of 18 variants), `ph` = offsets at K 2,500 for rink / visitors / team |
| `t1_omnibus_count.json` | | sk917 | Between-rink variance of shot-count errors; bench correlations; per-rink table |
| `t2_shared_recorder.json` | | sk917 | Travel and two-sided home-minus-road correlations; early (before Dec 1) to late persistence |
| `t3_walkforward.json` | | legs917 | Per window × class × variant: mean P, Brier, difference vs B1, game-clustered SE |
| `t4_buckets.json` | | legs917 | Rink-bucket hit rates, calibration bands, 90% set swaps, offset distribution |
| `t1b_omnibus_legs.jsonl` | | sk917 | Leg-level between-rink chi-square with binomial variance and game design effect |
| `t5_sensitivity.json` | | wf917 | Probability shift per 1% tilt, December legs |
| `t6_points_walkforward.json` | | skp917 | Points legs: walk-forward and buckets |

## Conventions

- Neutral ids removed everywhere: 2026020182, 2026020309, 2026020321, 2026020560, 2026020577.
- Windows: burn-in Oct 21–31; train Nov 1–30; test Dec 1–26.
- `rho = lg[0]/lg[1]`; `phi(s; K) = (s[0] − rho·s[1]) / (rho·s[1] + K)`; tilt `w_k = pmf_k · lambda^k`, tail mass weighted by `lambda^6.5`, renormalized.
- Variants: `B0` lambda 1; `B1` lambda rho; `RA<K>` rho·(1+phi(ra)); `RV<K>` rho·(1+phi(rv)); `TA<K>` rho·(1+phi(ta)); `TV<K>` rho·(1+phi(ta))·(1+phi(rv)); K ∈ 1000, 2500, 5000, 10000.
- Classes: `F90` 1+ SOG with production P ≥ 0.90; `F85` 0.85–0.90; `C90`/`C95` NO on the first rung k in 2..5 with NO probability ≥ 0.90 (below / at or above 0.95); `ALL` YES on k = 1..4.
- Clustered SE of a Brier difference: for game `g`, `D_g` = sum over its legs of the squared-error difference; `SE = sqrt(sum_g (D_g − n_g·mean)^2) / N`.

## Programs (as run; each is one inline jq call)

`NEU` below stands for `def neu: (.g == "2026020182" or .g == "2026020309" or .g == "2026020321" or .g == "2026020560" or .g == "2026020577");`

**Extracts**

```
cat data/raw/nhl_box/*.json | jq -c 'select(.gameDate < "2026-12-27") | select(.gameState == "OFF" or .gameState == "FINAL") | . as $g | ("homeTeam","awayTeam") as $side | ($g.playerByGameStats[$side] | (.forwards + .defense))[] | {g: ($g.id|tostring), d: $g.gameDate, st: $g.startTimeUTC, H: $g.homeTeam.abbrev, A: $g.awayTeam.abbrev, hm: ($side == "homeTeam"), pid: (.playerId|tostring), sog: .sog, toi: .toi}' > R/box917.jsonl

cat data/predictions/nhl_2026-1*.json | jq -c 'select(type == "object" and has("players")) | select(.date < "2026-12-27") | .date as $d | .generated as $gen | .players[] | select(.markets.player_shots_on_goal.pmf != null) | {pd: $d, gen: $gen, g: (.event_id|tostring), pid: (.athlete_id|tostring), tm: .team, m: ((.markets.player_shots_on_goal.mean * 10000 | round) / 10000), pmf: (.markets.player_shots_on_goal.pmf[0:6] | map((. * 100000 | round) / 100000)), va: .markets.player_shots_on_goal.vacated_adj}' > R/pred917.jsonl
```

**Join** (`sk917.jsonl`)

```
cat R/box917.jsonl R/pred917.jsonl | jq -n -c 'reduce inputs as $r ({b:{}, p:{}}; if ($r|has("sog")) then .b[$r.g + "|" + $r.pid] = $r else ($r.g + "|" + $r.pid) as $k | .p[$k] = ((.p[$k] // []) + [$r]) end) | .b as $b | .p | to_entries[] | .key as $k | $b[$k] as $x | select($x != null) | (.value | map(. + {pre: ((.gen[0:19] + "Z" | fromdateiso8601) < ($x.st | fromdateiso8601))})) as $c | (($c | map(select(.pre)) | sort_by(.gen) | last) // ($c | sort_by(.gen) | first)) as $f | {d: $x.d, g: $x.g, H: $x.H, A: $x.A, hm: $x.hm, pid: $x.pid, tm: $f.tm, y: $x.sog, toi: $x.toi, pre: $f.pre, nver: ($c|length), m: $f.m, pmf: $f.pmf}' > R/sk917.jsonl
```

**As-of sums** (`wf917.jsonl`)

```
jq -s -c 'NEU def bump($k; $r): .[$k] = ((.[$k] // [0,0,0]) | [.[0] + $r.y, .[1] + $r.m, .[2] + 1]); map(select(neu|not)) | group_by(.d) | reduce .[] as $day ({s: {}, out: []}; .s as $s | .out += [ $day[] | (if .hm then .H else .A end) as $t | . + {t: $t, ra: ($s["ra|" + .H] // [0,0,0]), rv: ($s["rv|" + .H] // [0,0,0]), rh: ($s["rh|" + .H] // [0,0,0]), ta: ($s["ta|" + $t] // [0,0,0]), tr: ($s["tr|" + $t] // [0,0,0]), lg: ($s["lg"] // [0,0,0])} ] | .s = (reduce $day[] as $r (.s; (if $r.hm then $r.H else $r.A end) as $t | bump("ra|" + $r.H; $r) | bump((if $r.hm then "rh|" else "rv|" end) + $r.H; $r) | bump("ta|" + $t; $r) | (if $r.hm then . else bump("tr|" + $t; $r) end) | bump("lg"; $r)))) | .out[]' R/sk917.jsonl > R/wf917.jsonl
```

**Legs** (`legs917.jsonl`)

```
jq -c 'def tilt($p; $lam): ($p | to_entries | map(.value * pow($lam; .key))) as $w | ((1 - ($p|add)) | if . < 0 then 0 else . end) as $t | (($w|add) + $t * pow($lam; 6.5)) as $z | $w | map(. / $z); def q($p; $k): 1 - ($p[0:$k] | add); def phi($s; $rho; $K): if $s[1] == 0 then 0 else ($s[0] - $rho * $s[1]) / ($rho * $s[1] + $K) end; select(.pre and .d >= "2026-11-01") | . as $r | (if .lg[1] > 0 then .lg[0] / .lg[1] else 1 end) as $rho | ([{k: "B0", l: 1}, {k: "B1", l: $rho}] + [ (1000, 2500, 5000, 10000) as $K | (phi($r.ra; $rho; $K)) as $a | (phi($r.rv; $rho; $K)) as $v | (phi($r.ta; $rho; $K)) as $t | {k: ("RA" + ($K|tostring)), l: ($rho * (1 + $a))}, {k: ("RV" + ($K|tostring)), l: ($rho * (1 + $v))}, {k: ("TA" + ($K|tostring)), l: ($rho * (1 + $t))}, {k: ("TV" + ($K|tostring)), l: ($rho * (1 + $t) * (1 + $v))} ]) as $vs | ($vs | map({k: .k, p: tilt($r.pmf; .l)})) as $tp | (q($r.pmf; 1)) as $q1 | ([range(2; 6)] | map(select((1 - q($r.pmf; .)) >= 0.90)) | first) as $kc | ( ([range(1; 5)] | map({cls: "ALL", k: ., yes: true})) + (if $q1 >= 0.90 then [{cls: "F90", k: 1, yes: true}] elif $q1 >= 0.85 then [{cls: "F85", k: 1, yes: true}] else [] end) + (if $kc != null then [{cls: (if (1 - q($r.pmf; $kc)) >= 0.95 then "C95" else "C90" end), k: $kc, yes: false}] else [] end) )[] | . as $leg | (if $leg.yes then (if $r.y >= $leg.k then 1 else 0 end) else (if $r.y < $leg.k then 1 else 0 end) end) as $hit | {w: (if $r.d < "2026-12-01" then "train" else "test" end), d: $r.d, g: $r.g, H: $r.H, hm: $r.hm, pid: $r.pid, cls: $leg.cls, k: $leg.k, hit: $hit, p: ($tp | map({key: .k, value: ((if $leg.yes then q(.p; $leg.k) else 1 - q(.p; $leg.k) end) * 100000 | round / 100000)}) | from_entries), ph: [phi($r.ra; $rho; 2500), phi($r.rv; $rho; 2500), phi($r.ta; $rho; 2500)]}' R/wf917.jsonl > R/legs917.jsonl
```

**Walk-forward table** (`t3_walkforward.json`)

```
jq -s -c 'group_by(.w + "|" + .cls) | map(. as $L | ($L|length) as $N | ($L[0].p | keys) as $vs | {w: $L[0].w, cls: $L[0].cls, n: $N, games: ($L | map(.g) | unique | length), hit: (($L | map(.hit) | add) / $N), v: ($vs | map(. as $v | ($L | map(.p[$v]) | add / $N) as $mp | ($L | map(pow(.p[$v] - .hit; 2)) | add / $N) as $br | ($L | group_by(.g) | map({n: length, D: (map(pow(.p[$v] - .hit; 2) - pow(.p["B1"] - .hit; 2)) | add)})) as $G | (($G | map(.D) | add) / $N) as $md | {key: $v, value: {mp: $mp, br: $br, d: $md, se: ((($G | map(pow(.D - .n * $md; 2)) | add) | sqrt) / $N)}}) | from_entries)})' R/legs917.jsonl > R/t3_walkforward.json
```

**Other passes** (same style; inputs and outputs in the table above)

- `t1_omnibus_count.json`: per game-side sums `Y`, `M`; per rink `dl = sum(Y − rho_side·M)/sum(M)` with game-cluster variance `v = G/(G−1) · sum((R_g − dl·M_g)^2)/sum(M)^2`; `Q = sum((dl − mean)^2 / v)`; `tau2 = var(dl) − mean(v)`. Groups: visitors at rink, home skaters at rink, the home team's skaters on the road, both benches pooled per game.
- `t2_shared_recorder.json`: per team `a1` (visitors at its rink), `a2` (hosts when it visits), `h` (own at home), `r` (own on road); `ddv = a1 − a2`, `ddh = h − r`, `e = (ddv + ddh)/2`; Pearson correlations over 32 teams; the same table on games before and from 2026-12-01.
- `t1b_omnibus_legs.jsonl`: per class and group, `c0` = mean (hit − p); per rink `d = sum(hit − p) − c0·n`, `V = sum p(1−p)`; `Q = sum d^2/V`; design effect = `sum_g d_g^2 / sum_g V_g`; `tau2 = (sum d^2 − deff·sum V) / sum n^2`.
- `t4_buckets.json`: buckets on `ph[0]` (rink) and `ph[1]` (visitors) at ±0.005; calibration bands on `p.B0`; swaps on `ALL` k = 1 legs at the 0.90 line.
- `t5_sensitivity.json`: `q(tilt(pmf; 1.01·rho)) − q(tilt(pmf; rho))` per class on December `pre` rows.
- `t6_points_walkforward.json`: the as-of sums and the leg stage in one `jq -s` call on `skp917.jsonl`; `P0' = P0^lambda`; classes `Y50`/`Y60`/`Y70` (YES 1+ point by production P) and `N80`/`N90` (NO point); variants `B0`, `B1`, `RA500`, `RA1000`, `RA2500`, `TA1000`.

## Traps met

- A cluster-variance chi-square is useless on small leg cells: a rink with no misses has near-zero estimated variance and `Q` explodes (first `t1b` run gave Q in the thousands). Use the binomial variance with a design effect.
- The production forecast level drifts: `rho` as-of was above 1.03 through November while November itself was level; the league-level fix helps December and hurts November. Always score rink variants against `B1`, not `B0`.
- 4,352 of 13,220 joined skater-games have a forecast stamped after puck drop. Score only `pre` rows.
- `data/predictions` holds `_rerun`, `.provenance` and `.prev_` files; the `has("players")` filter and the latest-pre-game rule handle them.
- The three-season goalie logs used by CLA-151/241 are gone from `research/nhl/goalie_features_cache` (only `.pkl` remains), and the CLA-151, CLA-241 `g241` and CLA-336 `legs336` extracts were removed. Season-to-season persistence cannot be rebuilt in this runner.

## Multiple-testing ledger

274 looks (report section 7), 0 promotions, 1 shadow lead (L-917-P, points 50–60% YES legs by rink points-error offset: December z −2.3, November z 0.0).
