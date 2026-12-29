# CLA-131 helper commands

Read-only against repo data; every output lands in this folder. Run from the repo root, in order. Each `jq` program is one line with no apostrophes, because the parallel runner refuses `jq -f`, multi-line programs, Python, DuckDB and gzip readers. Where Python is available, port these to pandas; the logic is the specification. `cla131_blitz_qb_response_proto.py` is the FTN version and was **not executed**.

Inputs: `data/raw/nfl_week_2020..2025.csv`, `data/_guardian_backfill/2026-12-26/nfl/nfl_week_2026.csv`, `reports/CLA-066_scripts/pg.jsonl`, `reports/CLA-105_scripts/{fl105,ceil105,nfl_legs105,g105}.jsonl`, `reports/CLA-081_scripts/preds.jsonl`, `reports/CLA-118_scripts/{pff_rush,pff_team}.jsonl`, `research/loss_autopsy/legs_all.jsonl`.

Paths below are shortened: `S/` = `research/claude_architect/reports/CLA-131_scripts/`, `R/` = `research/claude_architect/reports/`. Type them in full when running.

## Field guide

- `def_pg.jsonl`: `pid, pos, pg` (position group DL/LB/DB), `s, w, st, g, tm` (defence), `opp`, `sk, qh, tfl, pd, it`.
- `dtg.jsonl`: one row per defence team-game: `g, d` (defence), `o` (offence), `s, w, st, t` (= s·100 + w), `qh, sk, tfl, pd, it` (team totals), `dbqh, dbsk` (defensive backs only), `att, osk, cmp, py, pay` (the offence's passing line; dropbacks = `att + osk`).
- `bzf.jsonl`: one row per game and offence team: `g, tm` (offence), `d` (defence faced), `s, w, st, t`, `bz` (8-game DB-hit twin), `bz16`, `pr` (8-game all-hit twin), `dsk` (8-game sack rate), `bzr, bz16r, prr` (within-week ranks, 0–1), `qb` (actual primary passer), `eqb` (expected = previous team game), `r_ypd, r_sk, r_car` (quarterback response: yards, sacks, carries), `nh, nl` (prior games against high-blitz and other defences).
- `*_cells.jsonl`: `k` = group|band-or-rung|feature|bucket, `wk`, `n`, and either `d` (Σ(y − p)), `q` (Σ(y − p)²), `s0` (Σp) or, for ceilings, `h` (hits).
- `wf_*.jsonl`: `src, gb` (group), `ft` (feature), `N` (test legs 2023–2026), `wk` (week clusters), `dbr` (ΔBrier; negative is better), `se`, `t`.

Traps met here: `g105.jsonl` rows carry a field `d` (the game date) and `bzf.jsonl` rows carry `d` (the defence), so tell the files apart by `tm` (only `bzf`) and `c` (only leg rows). The nflverse position `LB` mixes edge rushers with off-ball linebackers, so only the `DB` group is a clean blitz signature. Kalshi tickers use `JAC` (nflverse `JAX`) and `LAR` (not mapped by P13).

## P1. Defensive player-game extract

```
cat data/raw/nfl_week_2020.csv data/raw/nfl_week_2021.csv data/raw/nfl_week_2022.csv data/raw/nfl_week_2023.csv data/raw/nfl_week_2024.csv data/raw/nfl_week_2025.csv data/_guardian_backfill/2026-12-26/nfl/nfl_week_2026.csv | jq -R -c 'def n(i): (.[i] | if . == "" or . == "NA" or . == null then 0 else tonumber end); gsub("\"[^\"]*\"";"") | split(",") | select(.[0] != "player_id") | select(n(70) > 0 or n(72) > 0 or n(67) > 0 or n(75) > 0 or n(73) > 0) | {pid:.[0], pos:.[3], pg:.[4], s:n(6), w:n(7), st:.[8], g:.[9], tm:.[10], opp:.[11], sk:n(70), qh:n(72), tfl:n(67), pd:n(75), it:n(73)}' > S/def_pg.jsonl
```

Zero-based columns: 70 `def_sacks`, 72 `def_qb_hits`, 67 `def_tackles_for_loss`, 75 `def_pass_defended`, 73 `def_interceptions`.

## P2. Defence team-game table

```
cat S/def_pg.jsonl R/CLA-066_scripts/pg.jsonl | jq -n -c 'reduce inputs as $r ({}; if $r.qh != null then ($r.g + "|" + $r.tm) as $k | .[$k].g = $r.g | .[$k].d = $r.tm | .[$k].o = $r.opp | .[$k].s = $r.s | .[$k].w = $r.w | .[$k].st = $r.st | .[$k].qh += $r.qh | .[$k].sk += $r.sk | .[$k].tfl += $r.tfl | .[$k].pd += $r.pd | .[$k].it += $r.it | (if $r.pg == "DB" then (.[$k].dbqh += $r.qh | .[$k].dbsk += $r.sk) else . end) elif ($r.att != null and ($r.att > 0 or $r.sk > 0)) then ($r.g + "|" + $r.opp) as $k | .[$k].att += $r.att | .[$k].osk += $r.sk | .[$k].cmp += $r.cmp | .[$k].py += $r.py | .[$k].pay += $r.pay else . end) | to_entries[] | .value | select(.d != null and .att != null) | . + {t: (.s * 100 + .w), dbqh: (.dbqh // 0), dbsk: (.dbsk // 0)}' > S/dtg.jsonl
```

## P3. As-of twins, ranks and quarterback response

```
jq -s -c '(map(select(.d != null)) | map(. + {db: (.att + .osk)})) as $D | (map(select(.pid != null and .pos == "QB" and .att > 0)) | map(. + {t: (.s * 100 + .w)})) as $Q | ($D | map(select(.s <= 2021))) as $P | (($P | map(.dbqh) | add) / ($P | map(.db) | add)) as $lgb | (($P | map(.qh) | add) / ($P | map(.db) | add)) as $lgp | ($D | group_by(.d) | map(sort_by(.t) | . as $a | [range(0; length) | . as $i | $a[$i] as $c | ($a[0:$i] | map(select($c.s - .s <= 1))) as $h | ($h | .[-8:]) as $h8 | ($h | .[-16:]) as $h16 | $c + (if ($h8 | length) >= 4 then {bz: ((($h8 | map(.dbqh) | add) + 150 * $lgb) / (($h8 | map(.db) | add) + 150)), pr: ((($h8 | map(.qh) | add) + 150 * $lgp) / (($h8 | map(.db) | add) + 150)), bz16: ((($h16 | map(.dbqh) | add) + 150 * $lgb) / (($h16 | map(.db) | add) + 150)), dsk: (($h8 | map(.sk) | add) / ($h8 | map(.db) | add)), nw: ($h16 | length)} else {} end)]) | add) as $DF | ($DF | group_by(.t) | map((map(select(.bz != null) | .bz) | sort) as $sb | (map(select(.bz != null) | .bz16) | sort) as $s16 | (map(select(.bz != null) | .pr) | sort) as $sp | ($sb | length) as $n | map(. as $r | if ($r.bz == null or $n < 8) then $r else $r + {bzr: (($sb | map(select(. < $r.bz)) | length) / ($n - 1)), bz16r: (($s16 | map(select(. < $r.bz16)) | length) / ($n - 1)), prr: (($sp | map(select(. < $r.pr)) | length) / ($n - 1))} end)) | add) as $DR | (reduce $DR[] as $x ({}; .[$x.g + "|" + $x.o] = {bzr: $x.bzr, bz16r: $x.bz16r, prr: $x.prr})) as $BR | ($Q | group_by(.g + "|" + .tm) | map({g: .[0].g, tm: .[0].tm, t: .[0].t, qb: (max_by(.att).pid)})) as $TG | (reduce ($TG | group_by(.tm) | map(sort_by(.t) | . as $a | range(0; length) | . as $i | $a[$i] + {eqb: (if $i > 0 then $a[$i - 1].qb else null end)}) | .[]) as $x ({}; .[$x.g + "|" + $x.tm] = {qb: $x.qb, eqb: $x.eqb})) as $EQ | ($Q | group_by(.pid) | map({key: .[0].pid, value: (sort_by(.t) | map({t, s, att, py, sk, car, cmp, k: (.g + "|" + .tm)}))}) | from_entries) as $QH | $DR[] | . as $x | ($EQ[$x.g + "|" + $x.o] // {}) as $e | ($QH[$e.eqb // "none"] // [] | map(select(.t < $x.t and ($x.s - .s) <= 2 and .att >= 15)) | .[-24:] | map(. + {r: ($BR[.k].bz16r)}) | map(select(.r != null))) as $h | ($h | map(select(.r >= 0.667))) as $hi | ($h | map(select(.r < 0.667))) as $lo | (if (($hi | length) >= 2 and ($lo | length) >= 3) then (($hi | length) / (($hi | length) + 4)) as $sh | {r_ypd: ($sh * ((($hi | map(.py) | add) / ($hi | map(.att + .sk) | add)) - (($lo | map(.py) | add) / ($lo | map(.att + .sk) | add)))), r_sk: ($sh * ((($hi | map(.sk) | add) / ($hi | map(.att + .sk) | add)) - (($lo | map(.sk) | add) / ($lo | map(.att + .sk) | add)))), r_car: ($sh * ((($hi | map(.car) | add) / ($hi | length)) - (($lo | map(.car) | add) / ($lo | length)))), nh: ($hi | length), nl: ($lo | length)} else {} end) as $rf | {g: $x.g, tm: $x.o, d: $x.d, s: $x.s, w: $x.w, st: $x.st, t: $x.t, bz: $x.bz, bz16: $x.bz16, pr: $x.pr, dsk: $x.dsk, bzr: $x.bzr, bz16r: $x.bz16r, prr: $x.prr, qb: $e.qb, eqb: $e.eqb} + $rf' S/dtg.jsonl R/CLA-066_scripts/pg.jsonl > S/bzf.jsonl
```

Point-in-time guards: the defence window is `$a[0:$i]` (excludes game `$i`); every quarterback lookup is `select(.t < $x.t ...)`; each prior quarterback game is tagged with the opponent rank that was itself computed before that game; ranks are cross-sectional inside one week.

## P4. Floors joined to the features (cell-week sums)

```
cat S/bzf.jsonl R/CLA-105_scripts/fl105.jsonl | jq -n -c 'def tb: if . == null then null elif . < 0.3334 then "lo" elif . < 0.6667 then "mid" else "hi" end; reduce inputs as $r ({L: {}, C: {}}; if $r.d != null then .L[$r.g + "|" + $r.tm] = {a: $r.bzr, b: $r.bz16r, p: $r.prr, y: $r.r_ypd} elif $r.p0 == null then . else (.L[$r.g + "|" + $r.tm]) as $f | (($r.s * 100 + $r.w) | tostring) as $wk | ($r.m + "_" + $r.pos + "|" + (if $r.p0 >= 0.9 then "p90" else "lt90" end)) as $gb | (if ($f == null or $f.a == null) then [["nocov", "x"]] else [["all", "all"], ["bz", ($f.a | tb)], ["bz16", ($f.b | tb)], ["pr", ($f.p | tb)], ["resp", (if $f.y == null then null elif $f.y <= (0 - 0.342) then "bad" elif $f.y < 0.127 then "mid" else "good" end)], ["ix", (if $f.y == null then null elif $f.b < 0.6667 then "rest" elif $f.y <= (0 - 0.342) then "hiBZ_bad" elif $f.y < 0.127 then "hiBZ_mid" else "hiBZ_good" end)]] end) as $fl | reduce ($fl[] | select(.[1] != null)) as $fb (.; ($gb + "|" + $fb[0] + "|" + $fb[1]) as $k | .C[$k][$wk].n += 1 | .C[$k][$wk].d += ($r.y - $r.p0) | .C[$k][$wk].q += (($r.y - $r.p0) * ($r.y - $r.p0)) | .C[$k][$wk].s0 += $r.p0) end) | .C | to_entries[] | .key as $k | .value | to_entries[] | {k: $k, wk: (.key | tonumber), n: .value.n, d: .value.d, q: .value.q, s0: .value.s0}' > S/fl_cells.jsonl
```

About 90 seconds; run it in the background.

## P5. Floors with extreme flags (`fl_cells_x.jsonl`)

Same skeleton as P4. Differences: the lookup also stores `k: $r.r_sk` and `ok` (1 when `eqb == qb`); rows are kept when `m == "py"` or `p0 >= 0.9`; the feature list is

```
[["bzX", (if $f.b >= 0.9 then "top10" elif $f.b <= 0.1 then "bot10" else "rest" end)], ["prX", (if $f.p >= 0.9 then "top10" elif $f.p <= 0.1 then "bot10" else "rest" end)], ["dbl", (if ($f.b >= 0.6667 and $f.p >= 0.6667) then "both_hi" elif ($f.b < 0.3334 and $f.p < 0.3334) then "both_lo" else "rest" end)], ["rsk", (if $f.k == null then null elif $f.b < 0.6667 then "rest" elif $f.k >= 0.0043 then "hiBZ_skbad" elif $f.k <= (0 - 0.0056) then "hiBZ_skgood" else "hiBZ_skmid" end)], ["qbok", (if $f.ok == 1 then "same_qb" else "new_qb" end)]]
```

and each row is written under its own group and under `ALL|p90` or `ALL|lt90`. `qbok` uses the actual starter and is a yardstick, not a feature.

## P6. Ceilings and breakouts (`ce_cells.jsonl`)

Same lookup and feature list as P4, over `R/CLA-105_scripts/ceil105.jsonl` (rows with `md > 0`). For each row and feature bucket it writes four cells keyed `m_pos|c|feature|bucket` with `h` = 1 when the outcome stays under the rung:

```
reduce (["1.5", (if $r.v < 1.5 * $r.md then 1 else 0 end)], ["2", (if $r.v < 2 * $r.md then 1 else 0 end)], ["2.5", (if $r.v < 2.5 * $r.md then 1 else 0 end)], ["A", (if $r.v < $ab then 1 else 0 end)]) as $c (.; ($gb + "|" + $c[0] + "|" + $fb[0] + "|" + $fb[1]) as $k | .C[$k][$wk].n += 1 | .C[$k][$wk].h += $c[1])
```

`$ab` is the absolute rung: 300 for `py`, 8 for `rec`, 100 otherwise.

## P7. Game tail legs (`gm_cells.jsonl`)

```
cat S/bzf.jsonl R/CLA-105_scripts/nfl_legs105.jsonl | jq -n -c 'def tg: if . == null then null elif . < 0.408 then "lo" elif . < 0.592 then "mid" else "hi" end; reduce inputs as $r ({L: {}, C: {}}; if $r.d != null then (if $r.bz16r == null then . else .L[$r.g].b += $r.bz16r | .L[$r.g].p += $r.prr | .L[$r.g].n += 1 end) elif ($r.p0 == null or $r.s < 2021) then . else (.L[$r.g]) as $f | (($r.s * 100 + ($r.g[5:7] | tonumber)) | tostring) as $wk | (if ($f == null or $f.n != 2) then [["nocov", "x"]] else [["all", "all"], ["gbz", ($f.b / 2 | tg)], ["gpr", ($f.p / 2 | tg)]] end) as $fl | reduce $fl[] as $fb (.; reduce ($r.c, ($r.c[0:2] + "*|" + (if $r.p0 >= 0.9 then "p90" else "lt90" end))) as $cc (.; ($cc + "|" + $fb[0] + "|" + $fb[1]) as $k | .C[$k][$wk].n += 1 | .C[$k][$wk].d += ($r.y - $r.p0) | .C[$k][$wk].q += (($r.y - $r.p0) * ($r.y - $r.p0)) | .C[$k][$wk].s0 += $r.p0)) end) | .C | to_entries[] | .key as $k | .value | to_entries[] | {k: $k, wk: (.key | tonumber), n: .value.n, d: .value.d, q: .value.q, s0: .value.s0}' > S/gm_cells.jsonl
```

Closing-total control (report 5.6): add `R/CLA-105_scripts/g105.jsonl` between the two files, branch on `$r.tm != null` (feature row), `$r.c == null` (game row: store `tl` for seasons 2021+), else leg row with `p0 >= 0.9`; key = family + total band (`< 42`, `42–46`, `> 46`) + `gpr_`/`gbz_` bucket; print n, mean `p0`, hit, gap and the week-clustered SE.

## P8. Model rungs (`md_cells.jsonl`)

```
cat S/bzf.jsonl R/CLA-081_scripts/preds.jsonl | jq -n -c 'def tb: if . == null then null elif . < 0.3334 then "lo" elif . < 0.6667 then "mid" else "hi" end; reduce inputs as $r ({L: {}, C: {}}; if $r.d != null then .L[$r.g + "|" + $r.tm] = {a: $r.bzr, b: $r.bz16r, p: $r.prr, y: $r.r_ypd} elif $r.kind != "p" then . else (.L[$r.g + "|" + $r.tm]) as $f | if ($f == null or $f.a == null) then . else (($r.s * 100 + $r.w) | tostring) as $wk | [["all", "all"], ["bz16", ($f.b | tb)], ["pr", ($f.p | tb)], ["ix", (if $f.y == null then null elif $f.b < 0.6667 then "rest" elif $f.y <= (0 - 0.342) then "hiBZ_bad" elif $f.y < 0.127 then "hiBZ_mid" else "hiBZ_good" end)]] as $fl | reduce range(0; 7) as $i (.; ($r.p2[$i]) as $p | ($r.y[$i]) as $y | (if $p >= 0.9 then "yes90" elif $p <= 0.1 then "no90" else "mid" end) as $band | reduce ($fl[] | select(.[1] != null)) as $fb (.; reduce (($r.mk + "|" + $band), ($r.mk + "|k" + ($r.ks[$i] | tostring))) as $g2 (.; ($g2 + "|" + $fb[0] + "|" + $fb[1]) as $k | .C[$k][$wk].n += 1 | .C[$k][$wk].d += ($y - $p) | .C[$k][$wk].q += (($y - $p) * ($y - $p)) | .C[$k][$wk].s0 += $p))) end end) | .C | to_entries[] | .key as $k | .value | to_entries[] | {k: $k, wk: (.key | tonumber), n: .value.n, d: .value.d, q: .value.q, s0: .value.s0}' > S/md_cells.jsonl
```

The first seven rungs of each row are the fixed ladder; the eighth is player-specific and is skipped.

## P9. Walk-forward test rows (floors, extremes, game legs, model rungs)

Run once per cells file, changing the `src` label and the output name (`wf_fl`, `wf_flx`, `wf_gm`, `wf_md`). For `fl_cells.jsonl` insert `| (. + (map(select(.parts[1] == "p90")) | map(.gb = "ALL|p90")))` after the feature filter to add the pooled 90%+ group; for `fl_cells_x.jsonl` also drop `qbok`.

```
jq -s -c 'map(. + {s: (.wk / 100 | floor), parts: (.k | split("|"))}) | map(. + {gb: (.parts[0:-2] | join("|")), ft: .parts[-2], bk: .parts[-1]}) | map(select(.ft != "all" and .ft != "nocov")) | group_by(.gb + "|" + .ft)[] | . as $G | $G[0].gb as $gb | $G[0].ft as $ft | ($G | map(.bk) | unique) as $B | [ (2023, 2024, 2025, 2026) as $S | ($G | map(select(.s < $S))) as $tr | ($G | map(select(.s == $S))) as $te | ((($tr | map(.d) | add) // 0) / ((($tr | map(.n) | add) // 0) + 50)) as $hp | ($B | map(. as $b | {key: $b, value: ((($tr | map(select(.bk == $b) | .d) | add) // 0) / ((($tr | map(select(.bk == $b) | .n) | add) // 0) + 50))}) | from_entries) as $hb | $te[] | {wk, n, x: ((0 - 2 * $hb[.bk] * .d + .n * $hb[.bk] * $hb[.bk]) - (0 - 2 * $hp * .d + .n * $hp * $hp))} ] as $W | select(($W | length) > 0) | ($W | map(.n) | add) as $N | ($W | group_by(.wk) | map({n: (map(.n) | add), x: (map(.x) | add)})) as $CW | ($CW | length) as $C | select($C > 5) | (($CW | map(.x) | add) / $N) as $mx | ((($CW | map((.x - .n * $mx) * (.x - .n * $mx)) | add) * $C / ($C - 1) | sqrt) / $N) as $se | {src: "game_legs", gb: $gb, ft: $ft, N: $N, wk: $C, dbr: $mx, se: $se, t: (if $se > 0 then $mx / $se else null end)}' S/gm_cells.jsonl > S/wf_gm.jsonl
```

`$hp` is the pooled haircut (all buckets of the feature together), `$hb` the bucket haircut; `x` is the row's change in summed squared error, so `dbr` is Brier(bucket) − Brier(pooled). Bucket tables in the report come from the same grouping: per bucket `n`, `Σs0/n` (mean p), `Σs0/n + Σd/n` (hit), gap `Σd/n`, and SE `sqrt(C/(C−1) · Σ_w (d_w − n_w·gap)²)/n` over weeks.

## P10. Walk-forward test rows for ceilings

```
jq -s -c 'map(. + {s: (.wk / 100 | floor), parts: (.k | split("|"))}) | map(. + {gc: (.parts[0] + "|" + .parts[1]), ft: .parts[2], bk: .parts[3]}) | group_by(.gc)[] | . as $A | $A[0].gc as $gc | ($A | map(select(.ft == "all"))) as $ALL | select(($ALL | map(.n) | add) >= 1500) | (reduce (2023, 2024, 2025, 2026) as $S ({}; .[$S | tostring] = (($ALL | map(select(.s < $S) | .h) | add) / ($ALL | map(select(.s < $S) | .n) | add)))) as $P0 | ($A | map(select(.ft != "all" and .ft != "nocov")) | group_by(.ft)[]) as $G | $G[0].ft as $ft | ($G | map(.bk) | unique) as $B | [ (2023, 2024, 2025, 2026) as $S | $P0[$S | tostring] as $p0 | ($G | map(select(.s < $S))) as $tr | ($B | map(. as $b | {key: $b, value: (((($tr | map(select(.bk == $b) | .h) | add) // 0) + 50 * $p0) / ((($tr | map(select(.bk == $b) | .n) | add) // 0) + 50))}) | from_entries) as $pb | $G[] | select(.s == $S) | . + {p0: $p0, pb: $pb[.bk]} | . + {x: ((.h * (1 - .pb) * (1 - .pb) + (.n - .h) * .pb * .pb) - (.h * (1 - .p0) * (1 - .p0) + (.n - .h) * .p0 * .p0))} ] as $W | ($W | map(.n) | add) as $N | ($W | group_by(.wk) | map({n: (map(.n) | add), x: (map(.x) | add)})) as $CW | ($CW | length) as $C | (($CW | map(.x) | add) / $N) as $mx | ((($CW | map((.x - .n * $mx) * (.x - .n * $mx)) | add) * $C / ($C - 1) | sqrt) / $N) as $se | {src: "ceilings", gb: $gc, ft: $ft, N: $N, wk: $C, dbr: $mx, se: $se, t: (if $se > 0 then $mx / $se else null end)}' S/ce_cells.jsonl > S/wf_ce.jsonl
```

## P11. Count of tests (report 5.1)

```
cat S/wf_fl.jsonl S/wf_flx.jsonl S/wf_gm.jsonl S/wf_md.jsonl S/wf_ce.jsonl | jq -s -c 'map(select(.t != null)) | {tests: length, by_src: (group_by(.src) | map({src: .[0].src, tests: length, better_2se: (map(select(.t <= -1.96)) | length), worse_2se: (map(select(.t >= 1.96)) | length), median_dbr: (map(.dbr) | sort | .[(length / 2 | floor)])})), better_2se: (map(select(.t <= -1.96)))}'
```

Result: 414 tests; 1 better at 2 SE (`ry|k40`, `bz16`), 50 worse.

## P12. Twin against the PFF snapshot (same-date validity check only)

```
jq -s -c 'def corr: (map(.[0]) | add / length) as $mx | (map(.[1]) | add / length) as $my | ((map((.[0] - $mx) * (.[1] - $my)) | add) / ((map((.[0] - $mx) * (.[0] - $mx)) | add | sqrt) * (map((.[1] - $my) * (.[1] - $my)) | add | sqrt))); (map(select(.d != null and .s == 2026)) | group_by(.d) | map({key: .[0].d, value: {dbqh: (map(.dbqh) | add), qh: (map(.qh) | add), db: (map(.att + .osk) | add)}}) | from_entries) as $B | (map(select(.src == "rush")) | group_by(.tm) | map({key: .[0].tm, value: {dbr: (map(select(.pos == "CB" or .pos == "S") | .opp) | add), lbr: (map(select(.pos == "LB") | .opp) | add), all: (map(.opp) | add), press: (map(.press) | add)}}) | from_entries) as $R | (map(select(.pr_pp != null)) | map({key: .tm, value: .pr_pp}) | from_entries) as $T | [$B | keys[] | select($R[.] != null and $T[.] != null)] as $K | {teams: ($K | length), r_db: ($K | map([$B[.].dbqh / $B[.].db, $R[.].dbr / $R[.].all]) | corr), r_nondl: ($K | map([$B[.].dbqh / $B[.].db, ($R[.].dbr + $R[.].lbr) / $R[.].all]) | corr), r_rushers: ($K | map([$B[.].dbqh / $B[.].db, $R[.].all / $T[.]]) | corr), r_qh_press: ($K | map([$B[.].qh / $B[.].db, $R[.].press / $T[.]]) | corr), r_qh_rushers: ($K | map([$B[.].qh / $B[.].db, $R[.].all / $T[.]]) | corr)}' S/dtg.jsonl R/CLA-118_scripts/pff_rush.jsonl R/CLA-118_scripts/pff_team.jsonl
```

Result: 32 teams; 0.568, 0.299, 0.140, 0.753, 0.430. Split-half persistence (first 8 against next 8 games of a team-season, 224 team-seasons): 0.317 for the DB-hit rate, 0.307 for the all-hit rate.

## P13. Real December legs (report 5.8)

`grep -h` the rows with `"sport": "nfl"` from `research/loss_autopsy/legs_all.jsonl`, `cat` them after `bzf.jsonl` and `g105.jsonl`, and in one `jq -n` reduce: store features by game and offence team, store 2026 game ids by date and home team, keep one row per `ticker|side` (prefer the copy with an ask). Parse the ticker as `SERIES-YYMMMDD<AWAY><HOME>-<TEAM><PLAYER><NUMBER>-<RUNG>`, resolve the two team codes by trying every pair from the 32-code list, map `JAC` to `JAX`, look up the game by date and home team, and attach `bz16r` and `prr`. 223 unique settled legs, 126 matched. Legs whose game code uses `LAR` were not matched.
