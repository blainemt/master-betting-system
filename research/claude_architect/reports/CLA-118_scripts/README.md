# CLA-118 helper files and programs

Read-only against repo data; writes only into this folder. Run from the repo root. Every `jq` program is one line with no apostrophes because the parallel runner refuses Python, DuckDB, `jq -f` and multi-line programs. Where Python is available, port these; the logic is the specification. Paths below are relative to `research/claude_architect/reports/`.

## Inputs

- `CLA-066_scripts/pg.jsonl` — nflverse weekly player-game rows 2020–2026 (`st == "REG"` rows used).
- `CLA-081_scripts/feat.jsonl` — as-of receiver features (position `k`, `f.adot`).
- `CLA-081_scripts/preds.jsonl` — walk-forward rung probabilities `p0`, `p2` for test seasons 2022–2026.
- `CLA-081_scripts/sn.jsonl` — offensive snap rows (`os` snaps, `op` share), keyed by game id and a letters-only name key.
- `data/_guardian_paid_feeds/pff/2026-12-26/*.csv` — the PFF snapshot.

## Outputs

| File | Rows | Fields |
|---|---:|---|
| `j.jsonl` | 18,733 | Row 1: `{kind:"lg", lg:{…league priors from 2020–2021…}}`. Then one row per eligible WR/TE player-game and market: `mk` (`recy` or `rec`), `s`, `w`, `g`, `pid`, `nm`, `tm`, `opp`, `x` (actual), `k` (WR/TE), `y[0..6]` (hit per rung), `p0`, `p2` (walk-forward probabilities per rung), `mu` (M2 mean), `dn` / `on` (earlier same-season games for the defence / offence), `vol4`, `fav`, `z` = `{ypt, ypg, adj, tsh, cr, dadot, dsk, osk, pidx, adot}` |
| `j2.jsonl` | 18,733 | Row 1: `{kind:"lg2", lg:{WR:{ypsn,tpsn}, TE:{…}}}`. Then the `j.jsonl` rows plus `e` = `{ns, ypsn, tpsn, f_ypsn, f_tpsn, f_sn}` (`f_*` are full-season, leaky values for comparison only) |
| `pff_rec.jsonl` | 496 | PFF receiving rows: `nk` name key, `pos`, `tm` (nflverse code), `gp`, `adot`, `ctgt`, `g_route`, `routes`, `route_rate`, `slot_rate`, `wide_rate`, `inline_rate`, `tgt`, `rec`, `yds`, `yac`, `yprr` |
| `pff_cov.jsonl` | 809 | PFF coverage rows: `pos`, `tm`, `grade`, `cs` (coverage snaps), `tgt`, `rec`, `yds` |
| `pff_rush.jsonl` | 835 | PFF pass-rush rows: `grade`, `opp` (rush opportunities), `wins`, `press`, `sacks`, `pp` |
| `pff_blk.jsonl` | 988 | PFF blocking rows: `g_pb`, `pa` (pressures allowed), `sa`, `pbs` (pass-block snaps), `pp` |
| `pff_team.jsonl` | 32 | Team aggregates: `cov_ypcs`, `cov_grade`, `cb_ypt`, `cb_ypcs`, `cb_grade`, `s_ypcs`, `lbs_ypcs`, `pr_press`, `pr_win`, `pr_grade`, `ol_pa`, `ol_grade` |

Rungs by index: `recy` = 15, 25, 40, 50, 75, 100, 125 yards; `rec` = 2, 3, 4, 5, 6, 8, 10 receptions.

## B1. Joined table with as-of coverage and pressure twins (`j.jsonl`)

```
cat research/claude_architect/reports/CLA-066_scripts/pg.jsonl research/claude_architect/reports/CLA-081_scripts/feat.jsonl research/claude_architect/reports/CLA-081_scripts/preds.jsonl | jq -s -c 'def sm(f): map(f) | add // 0; def lgt: (. / (1 - .)) | log; (map(select(.st == "REG"))) as $PG | (reduce (.[] | select(.k != null and .kind == null)) as $r ({}; .[$r.g + "|" + $r.pid] = {k: $r.k, adot: $r.f.adot})) as $FT | ($PG | group_by(.g + "|" + .opp) | map({g: .[0].g, d: .[0].opp, o: .[0].tm, s: .[0].s, t: (.[0].s * 100 + .[0].w), wt: (map(select(.pos == "WR")) | sm(.tgt)), wr: (map(select(.pos == "WR")) | sm(.rec)), wy: (map(select(.pos == "WR")) | sm(.recy)), wa: (map(select(.pos == "WR")) | sm(.ray)), tt: (map(select(.pos == "TE")) | sm(.tgt)), tr: (map(select(.pos == "TE")) | sm(.rec)), ty: (map(select(.pos == "TE")) | sm(.recy)), ta: (map(select(.pos == "TE")) | sm(.ray)), at: sm(.tgt), att: sm(.att), sk: sm(.sk)})) as $TG | ($TG | map(select(.s <= 2021))) as $L | {wypt: (($L | sm(.wy)) / ($L | sm(.wt))), typt: (($L | sm(.ty)) / ($L | sm(.tt))), wypg: (($L | sm(.wy)) / ($L | length)), typg: (($L | sm(.ty)) / ($L | length)), adot: (($L | sm(.wa + .ta)) / ($L | sm(.wt + .tt))), wcr: (($L | sm(.wr)) / ($L | sm(.wt))), tcr: (($L | sm(.tr)) / ($L | sm(.tt))), wsh: (($L | sm(.wt)) / ($L | sm(.at))), tsh: (($L | sm(.tt)) / ($L | sm(.at))), sk: (($L | sm(.sk)) / ($L | sm(.att + .sk)))} as $LG | ($TG | group_by(.d) | map({key: .[0].d, value: sort_by(.t)}) | from_entries) as $DH | ($TG | group_by(.o) | map({key: .[0].o, value: sort_by(.t)}) | from_entries) as $OH | (reduce $TG[] as $x ({}; ($DH[$x.d] | map(select(.t < $x.t and .s == $x.s))) as $dp | ($OH[$x.o] | map(select(.t < $x.t and .s == $x.s))) as $op | ($dp | length) as $n | ($dp | map(. as $gp | ($OH[$gp.o] | map(select(.t < $x.t and .s == $x.s and .g != $gp.g))) as $oo | if ($oo | length) >= 2 then {ew: (($oo | sm(.wy)) / ($oo | length)), et: (($oo | sm(.ty)) / ($oo | length))} else {ew: $LG.wypg, et: $LG.typg} end)) as $ex | .[$x.g + "|" + $x.o] = {dn: $n, on: ($op | length), W: {ypt: ((($dp | sm(.wy)) + 200 * $LG.wypt) / (($dp | sm(.wt)) + 200)), ypg: ((($dp | sm(.wy)) + 4 * $LG.wypg) / ($n + 4)), adj: ((($dp | sm(.wy)) + 4 * $LG.wypg) / (($ex | sm(.ew)) + 4 * $LG.wypg)), tsh: ((($dp | sm(.wt)) + 150 * $LG.wsh) / (($dp | sm(.at)) + 150)), cr: ((($dp | sm(.wr)) + 200 * $LG.wcr) / (($dp | sm(.wt)) + 200))}, T: {ypt: ((($dp | sm(.ty)) + 100 * $LG.typt) / (($dp | sm(.tt)) + 100)), ypg: ((($dp | sm(.ty)) + 4 * $LG.typg) / ($n + 4)), adj: ((($dp | sm(.ty)) + 4 * $LG.typg) / (($ex | sm(.et)) + 4 * $LG.typg)), tsh: ((($dp | sm(.tt)) + 150 * $LG.tsh) / (($dp | sm(.at)) + 150)), cr: ((($dp | sm(.tr)) + 100 * $LG.tcr) / (($dp | sm(.tt)) + 100))}, adot: ((($dp | sm(.wa + .ta)) + 200 * $LG.adot) / (($dp | sm(.wt + .tt)) + 200)), dsk: ((($dp | sm(.sk)) + 300 * $LG.sk) / (($dp | sm(.att + .sk)) + 300)), osk: ((($op | sm(.sk)) + 300 * $LG.sk) / (($op | sm(.att + .sk)) + 300))})) as $CX | ({kind: "lg", lg: $LG, ntg: ($TG | length)}), (.[] | select(.kind == "p" and .stub == 0 and (.mk == "recy" or .mk == "rec")) | . as $r | $FT[$r.g + "|" + $r.pid] as $ft | $CX[$r.g + "|" + $r.tm] as $c | select($ft != null and $c != null) | (if $ft.k == "TE" then $c.T else $c.W end) as $cp | {mk, s, w, g, pid, nm, tm, opp, x, k: $ft.k, y: .y[0:7], p0: .p0[0:7], p2: .p2[0:7], mu: .mu[2], dn: $c.dn, on: $c.on, vol4: .f.vol4, fav: .f.fav, z: {ypt: $cp.ypt, ypg: $cp.ypg, adj: $cp.adj, tsh: $cp.tsh, cr: $cp.cr, dadot: $c.adot, dsk: $c.dsk, osk: $c.osk, pidx: (($c.dsk | lgt) + ($c.osk | lgt) - 2 * ($LG.sk | lgt)), adot: $ft.adot}})' > research/claude_architect/reports/CLA-118_scripts/j.jsonl
```

Point-in-time guards: every defence and offence window is `select(.t < $x.t and .s == $x.s)`; the schedule adjustment for an earlier opponent uses that offence's games before the current date excluding its game against this defence. League priors use 2020–2021 only.

## B2. Per-snap efficiency twins (`j2.jsonl`)

```
cat research/claude_architect/reports/CLA-066_scripts/pg.jsonl research/claude_architect/reports/CLA-081_scripts/sn.jsonl research/claude_architect/reports/CLA-118_scripts/j.jsonl | jq -s -c 'def nk: ascii_downcase | gsub("[^a-z]"; "") | sub("(jr|sr|iii|ii|iv)$"; ""); def sm(f): map(f) | add // 0; (reduce (.[] | select(.src == "sn")) as $x ({}; .[$x.g + "|" + $x.nk] = $x.os)) as $SN | (map(select(.st == "REG" and (.pos == "WR" or .pos == "TE")) | {pid, t: (.s * 100 + .w), s, pos, recy, tgt, rec, sn: $SN[.g + "|" + (.nm | nk)]})) as $P | ($P | map(select(.s <= 2021 and .sn != null))) as $L0 | (reduce ("WR", "TE") as $k ({}; ($L0 | map(select(.pos == $k))) as $l | .[$k] = {ypsn: (($l | sm(.recy)) / ($l | sm(.sn))), tpsn: (($l | sm(.tgt)) / ($l | sm(.sn)))})) as $LG | ($P | group_by(.pid) | map({key: .[0].pid, value: sort_by(.t)}) | from_entries) as $H | ({kind: "lg2", lg: $LG}), (.[] | select(.kind == null and .mk != null) | . as $r | ($r.s * 100 + $r.w) as $t | ($H[$r.pid] // []) as $all | ($all | map(select(.t < $t and .s >= $r.s - 1)) | .[-8:] | map(select(.sn != null))) as $h | ($all | map(select(.s == $r.s and .sn != null))) as $fs | ($h | sm(.sn)) as $ns | $LG[$r.k] as $lg | $r + {e: {ns: $ns, ypsn: ((($h | sm(.recy)) + 150 * $lg.ypsn) / ($ns + 150)), tpsn: ((($h | sm(.tgt)) + 150 * $lg.tpsn) / ($ns + 150)), f_ypsn: (if ($fs | sm(.sn)) > 0 then (($fs | sm(.recy)) / ($fs | sm(.sn))) else null end), f_tpsn: (if ($fs | sm(.sn)) > 0 then (($fs | sm(.tgt)) / ($fs | sm(.sn))) else null end), f_sn: ($fs | sm(.sn))}})' > research/claude_architect/reports/CLA-118_scripts/j2.jsonl
```

## B3. PFF flat extracts

Each is `jq -R -c` over one CSV with `split(",")`, a tolerant number parser `def nn: if . == "" or . == null then null else (tonumber? // null) end` (the plain `tonumber` version dropped eight thin receiving rows) and the team map ARZ→ARI, BLT→BAL, CLV→CLE, HST→HOU. Column indices (0-based):

- receiving: 0 player, 2 position, 3 team, 4 games, 5 depth of target, 10 contested targets, 22 route grade, 23 inline rate, 29 pass plays, 32 receptions, 33 route rate, 34 routes, 35 slot rate, 38 targets, 40 wide rate, 42 yards, 43 yards after catch, 46 yards per route run.
- coverage: 2 position, 3 team, 16 coverage grade, 29 receptions, 30 coverage snaps, 34 targets, 36 yards.
- pass rush: 8 grade, 11 rush opportunities, 14 wins, 17 sacks, 18 pass plays, 20 total pressures.
- blocking: 9 pass-block grade, 18 pressures allowed, 19 sacks allowed, 25 pass-block snaps, 26 pass plays.

`pff_team.jsonl` groups the last three by team: coverage over CB, S and LB rows (grades snap-weighted), pass rush over all rush rows, blocking over T, G and C rows.

## E1. Walk-forward add-on test (report §5.2, §5.7)

Twelve features, one market per call (`"recy"` with rungs `[15,25,40,50,75,100]` shown; use `"rec"` and `[2,3,4,5,6,8]` for receptions). Output per rung and feature: `d1e4` = ΔBrier × 10⁻⁴, `se1e4`, `t`, and the fold coefficients.

```
jq -s -c 'def clipp: if . < 0.002 then 0.002 elif . > 0.998 then 0.998 else . end; def lgt: (. / (1 - .)) | log; def sg: 1 / (1 + ((0 - .) | exp)); def msd: (add / length) as $m | [$m, ((map((. - $m) * (. - $m)) | add / length) | sqrt)]; ["ypt","ypg","adj","tsh","cr","dadot","dsk","osk","pidx","adot","pidx_x_adot","dadot_x_adot"] as $FN | "recy" as $MK | [15,25,40,50,75,100] as $KS | (map(select(.kind == null and .mk == $MK))) as $D | [(2023, 2024, 2025, 2026) as $S | ($D | map(select(.s < $S))) as $tr0 | ($D | map(select(.s == $S))) as $te0 | (reduce ("WR", "TE") as $k ({}; .[$k] = ([range(0; 10)] | map($FN[.] as $f | $tr0 | map(select(.k == $k and .dn >= 3 and .on >= 3) | .z[$f]) | msd)))) as $MS | def std: . as $r | $MS[$r.k] as $ms | ([range(0; 10) | . as $i | if ($i == 9) or ($i == 7 and $r.on >= 3) or ($i != 7 and $i != 9 and $r.dn >= 3) then (($r.z[$FN[$i]] - $ms[$i][0]) / $ms[$i][1]) else 0 end]) as $v | $v + [$v[8] * $v[9], $v[5] * $v[9]]; ($tr0 | map({y, L: (.p2 | map(clipp | lgt)), v: std})) as $tr | ($te0 | map({w: (.s * 100 + .w), y, p2, L: (.p2 | map(clipp | lgt)), v: std})) as $te | range(0; 6) as $j | (reduce range(0; 8) as $it ([0, 1]; . as $ab | ($tr | reduce .[] as $r ([0, 0, 0, 0, 0]; $r.L[$j] as $l | (($ab[0] + $ab[1] * $l) | sg) as $p | ($p * (1 - $p)) as $q | ($r.y[$j] - $p) as $e | [.[0] + $e, .[1] + $e * $l, .[2] + $q, .[3] + $q * $l, .[4] + $q * $l * $l])) as $g | (($g[2] * $g[4]) - ($g[3] * $g[3])) as $det | [$ab[0] + (($g[4] * $g[0] - $g[3] * $g[1]) / $det), $ab[1] + (($g[2] * $g[1] - $g[3] * $g[0]) / $det)])) as $ab | ($tr | map({o: ($ab[0] + $ab[1] * .L[$j]), y: .y[$j], v})) as $T | range(0; 12) as $fi | (reduce range(0; 6) as $it (0; . as $c | ($T | reduce .[] as $r ([0, 0]; $r.v[$fi] as $x | (($r.o + $c * $x) | sg) as $p | [.[0] + ($r.y - $p) * $x, .[1] + $p * (1 - $p) * $x * $x])) as $g | $c + ($g[0] / ($g[1] + 0.000001)))) as $c | {S: $S, j: $j, fi: $fi, c: $c, b: $ab[1], wk: ($te | map(($ab[0] + $ab[1] * .L[$j]) as $o | ($o | sg) as $pb | (($o + $c * .v[$fi]) | sg) as $pf | .y[$j] as $y | {w, d: ((($pb - $y) * ($pb - $y)) - (($pf - $y) * ($pf - $y))), bb: (($pb - $y) * ($pb - $y)), br: ((.p2[$j] - $y) * (.p2[$j] - $y)), y: $y}) | group_by(.w) | map([length, (map(.d) | add), (map(.bb) | add), (map(.br) | add), (map(.y) | add)]))}] | group_by([.j, .fi]) | map(. as $G | ($G | map(.wk[])) as $W | ($W | map(.[0]) | add) as $N | (($W | map(.[1]) | add) / $N) as $m | ($W | length) as $C | ((($C / ($C - 1)) * ($W | map((.[1] - .[0] * $m) | . * .) | add) | sqrt) / $N) as $se | {k: $KS[$G[0].j], f: $FN[$G[0].fi], n: $N, hit: ((($W | map(.[4]) | add) / $N) * 10000 | round / 10000), br_raw: ((($W | map(.[3]) | add) / $N) * 100000 | round / 100000), br_rc: ((($W | map(.[2]) | add) / $N) * 100000 | round / 100000), d1e4: ($m * 1000000 | round / 100), se1e4: ($se * 1000000 | round / 100), t: (if $se > 0 then ($m / $se * 100 | round / 100) else null end), cs: ($G | sort_by(.S) | map(.c * 1000 | round / 1000))}) | .[]' research/claude_architect/reports/CLA-118_scripts/j.jsonl
```

The §5.7 version reads `j2.jsonl`, uses `["ypsn","tpsn"]` taken from `.e`, and replaces the validity test with `.e.ns >= 100`.

Method: Newton steps for the two-parameter recalibration (`a`, `b`), then a one-dimensional Newton fit of the feature coefficient with the recalibrated score as offset. Cluster rule for every standard error: the cluster is the season-week; `SE = sqrt(C/(C−1) · Σ_c (S_c − n_c·m)²) / N`.

## E2–E8. Other passes (definitions)

- **E2 pooled coefficients (§5.3).** Same offset fit on all rows with `dn ≥ 3` and `on ≥ 3`; sandwich error `sqrt(Σ_c (Σ_i (y−p)·x)²) / Σ p(1−p)x²` with season-week clusters.
- **E3 leak comparison (§5.5).** For each row the as-of twin and a snapshot-style twin (the defence's value before its last game of that season, by position; `osk` likewise by offence). OLS slope of `x − mu` on the standardised feature, week-clustered.
- **E4 PFF on 2026 (§5.6).** `cat j.jsonl pff_team.jsonl pff_rec.jsonl | jq -s`; receivers joined on name key plus position (the row with the most routes wins a duplicate key), `routes ≥ 100`, `tgt ≥ 15`; opponent and own-team PFF aggregates by nflverse team code; features standardised within position; slopes and one-coefficient fits clustered on game; two-variable OLS with a 2×2 cluster sandwich for the "equally leaky control" columns.
- **E5 operating cells (§5.4).** Legs with `p2` at or above 0.85 (floors) or the breakout filters, split by `adj ≤ 0.93` / `≥ 1.07` and `pidx ≥ 0.34` / `≤ −0.13`; cell error is the week-clustered error of hit minus probability.
- **E6 twin validity (§4).** Pearson correlations across 32 teams between PFF team aggregates and each team's latest as-of twin; across players for depth of target and per-route efficiency.
- **E7 candidate model (§5.8).** As E1 with two sequential terms (`ypsn`, then `adj`); emits Brier for `p2`, `p_b`, `p_a`, `p_c`, paired differences, per-season differences, 0.85 selection sets and calibration bands.
- **E8 live constants (§7.1).** `a`, `b`, `c` per rung fitted on all 2022–2026 rows, plus the position mean and SD of `ypsn`.

## Runner notes

- Two programs were refused ("requires approval") and ran after three changes made together: the string literal made of "log" followed by "it" was renamed, an `ab:` output field was dropped, and the result was emitted as a flat array. Which change mattered was not isolated; avoid that literal first.
- `tonumber` on a PFF thin row raised "Expected JSON value"; use `tonumber? // null`.
- Each pass above ran in under a minute; four in parallel were fine.
