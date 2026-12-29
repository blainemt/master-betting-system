# CLA-156 scripts: NHL referee whistle rate, walk-forward validation

Built 2026-12-27 (PT) with single-line inline `jq`. Python and DuckDB are refused in the research runner, so no parquet file was read and `cla156_nhl_ref_whistle_shadow.py` was **not executed**. No database was opened, no production file was edited, no network call was made.

`R` = `research/claude_architect/reports`, `S` = this folder.

## Files

| File | Rows | Built from | Content |
|---|---:|---|---|
| `ref_grid.jsonl` | 31,488 | `R/CLA-084_scripts/feat.jsonl` (2023-24 to 2025-26) | As-of crew index for 8 settings (K 25/50/100/200 x season carry 0.6/1.0): `K`, `dec`, `gid`, `d`, `s`, `idx`, `nmin`, `e` (realised residual), `y` (PP chances per 60), `lg`; one `kind: "final"` row per setting |
| `nhl_ref.jsonl` | 4,354 + 1 | `R/CLA-148_scripts/nhl_g.jsonl`, overtime flag from `R/CLA-084_scripts/feat.jsonl` | Chosen setting (K 100, carry 0.6) for 2023-24 to Nov 28 2026: `gid`, `d`, `s`, `h`, `a`, `refs`, `idx`, `nmin`, `e`, `y`, `lg`. Last row (`kind: "final"`) holds every referee's `{n, s}` after Nov 28 2026 |
| `g26.jsonl` | 600 | `nhl_ref.jsonl`, `R/CLA-148_scripts/ctx_off.jsonl`, `R/CLA-120_scripts/gf26.jsonl` | One row per 2026-27 game to Dec 22: `tot`, `pen` (penalties of 2+ minutes, both teams), `pps` (power-play seconds, both teams), `ppsec_x`, and the index. `src` = `hist` (419 games to Nov 28, as-of index), `ctx` (76 December games, pregame crew scored with the frozen Nov 28 ratings; `pz` = production `pp_opp_z`, `fa`, `tip`), or null (105 games with no crew on disk) |
| `sk26.jsonl` | 12,861 | `R/CLA-068_scripts/feat.jsonl` + `joined.jsonl` | Skater-games with the production v3 pmfs (`sp` shots, `pp` points; `sm`, `pm` means), outcome (`s`, `pts`), power-play role, own-team (`ppj`) and opposing (`pkj`) power-play seconds in the game. Oct 21 to Dec 21, 361 games |
| `sk_all.jsonl` | 21,600 | `R/CLA-068_scripts/feat.jsonl` | All 600 games: `gid`, `d`, `p`, `T`, `role`, `pts`, `s`, `pps`, `gpp` (no model fields) |
| `legs26.jsonl` | 26,761 | `g26.jsonl` + `sk26.jsonl` | Tightest 90% legs under the production pmf: `fam` (`sog_floor` YES, `sog_ceil` NO, `pts_ceil` NO), `k`, `pc` (claimed probability), `y`, `role`, `z` (null when the crew is unrated), `ppm` (own-team power-play minutes, realised) |
| `cla156_nhl_ref_whistle_shadow.py` | | report section 13 | Unexecuted prototype of the rater and the shadow rows. Run `--selftest` first |

## Definitions

- `y` = power-play chances, both teams, times 60 / minutes; minutes = 60, or 63 for a game that went past regulation (assumption).
- `z` = `idx / 0.2102` (the index SD in 2025-26). A crew is rated when `nmin >= 10`.
- Role: prior-season power-play seconds per game `q` (needs 20 games) -> `pp1` at 150+, `pp2` at 45 to 150, else `none`. With no prior season: as-of power-play shot attempts per game `a` (needs 5 games) -> `pp1` at 0.8+, `pp2` at 0.25+.
- Tightest floor = highest rung `k >= 1` with `P(X >= k) >= 0.90`; tightest ceiling = lowest `k` with `P(X < k) >= 0.90`.
- Tercile cuts of `idx` (from 2025-26): -0.04185 and 0.12777.

## Programs

### Rater (K and carry fixed; the grid version wraps the same body in `[25,50,100,200][] as $K | [0.6,1][] as $dec`)

```
cat R/CLA-148_scripts/nhl_g.jsonl R/CLA-084_scripts/feat.jsonl | jq -s -c 'def z0: {n:0,s:0}; (map(select(has("lm"))) | reduce .[] as $f ({}; .[($f.gid|tostring)] = ($f.ot // false))) as $OT | map(select(.sp == "nhl" and (.refs|length) >= 2 and .w != null) | {gid: (.gid|tostring), d, s, h, a, refs, y: (.w * 60 / (if $OT[(.gid|tostring)] then 63 else 60 end))}) | sort_by([.d, .gid]) | group_by(.d) as $D | 100 as $K | 0.6 as $dec | (reduce $D[] as $G ({L:z0, T:{}, R:{}, P:null, cs:null, out:[]}; ($G[0].s) as $s | (if .cs != null and .cs != $s then (.P = (.L.s/.L.n) | .L = z0 | .T = {} | .R |= map_values({n: (.n*$dec), s: (.s*$dec)})) else . end) | .cs = $s | . as $st | (if $st.P == null then (if $st.L.n > 0 then ($st.L.s/$st.L.n) else ([$G[].y]|add/length) end) else (($st.L.s + 30*$st.P)/($st.L.n + 30)) end) as $lg | [$G[] | . as $g | (($st.T[$g.h] // z0) | .s/(.n+8)) as $th | (($st.T[$g.a] // z0) | .s/(.n+8)) as $ta | [$g.refs[] | ($st.R[.] // z0)] as $rr | {g: $g, dl: ($g.y - $lg), e: ($g.y - $lg - $th - $ta), idx: ($rr | map(.s/(.n+$K)) | add), nmin: ($rr | map(.n) | min)}] as $rows | reduce $rows[] as $r (.; .L.n += 1 | .L.s += $r.g.y | .T[$r.g.h] = ((.T[$r.g.h] // z0) | .n += 1 | .s += $r.dl) | .T[$r.g.a] = ((.T[$r.g.a] // z0) | .n += 1 | .s += $r.dl) | (reduce $r.g.refs[] as $ref (.; .R[$ref] = ((.R[$ref] // z0) | .n += 1 | .s += $r.e))) | .out += [{K: $K, gid: $r.g.gid, d: $r.g.d, s: $s, h: $r.g.h, a: $r.g.a, refs: $r.g.refs, idx: $r.idx, nmin: $r.nmin, e: $r.e, y: $r.g.y, lg: $lg}])) | (.out[]), {K: $K, kind: "final", R: .R, lg: (.L.s/.L.n)})' > S/nhl_ref.jsonl
```

### `g26.jsonl`

```
cat S/nhl_ref.jsonl R/CLA-148_scripts/ctx_off.jsonl R/CLA-120_scripts/gf26.jsonl | jq -s -c 'def nz: ascii_downcase | gsub("[^a-z]"; ""); def k2: if (.[0:2] == "NY") then .[0:3] else .[0:2] end; (map(select(.kind == "final" and has("K")))[0].R) as $R | (map(select(has("idx") and .s == 2026)) | reduce .[] as $r ({}; .[($r.gid|tostring)] = $r)) as $H | (map(select(.lg == "NHL")) | reduce .[] as $c ({}; (($c.k | split(":")) as $p | ($p[1] | split("@")) as $t | .[$p[2] + "|" + ($t[1]|k2) + "|" + ($t[0]|k2)] = $c))) as $C | map(select(.kind == null and has("tot") and has("xev"))) | .[] | . as $g | $H[($g.gid|tostring)] as $h | $C[$g.d + "|" + ($g.h|k2) + "|" + ($g.a|k2)] as $c | {gid: $g.gid, d: $g.d, h: $g.h, a: $g.a, tot: $g.tot, pen: ($g.R.pen_h + $g.R.pen_a), pps: ($g.R.pp_h + $g.R.pp_a), pp_h: $g.R.pp_h, pp_a: $g.R.pp_a, crew_hist: $g.crew, ppsec_x: $g.ppsec} + (if $h != null then {src: "hist", idx: $h.idx, nmin: $h.nmin, e: $h.e, y: $h.y} elif $c != null then ([$c.refs[] | nz | ($R[.] // {n:0,s:0})] as $rr | {src: "ctx", idx: ($rr | map(.s/(.n+100)) | add), nmin: ($rr | map(.n) | min), refs: $c.refs, pz: $c.hix.pp_opp_z, fa: $c.fa, tip: $c.tip}) else {src: null} end)' > S/g26.jsonl
```

### `legs26.jsonl`

```
cat S/g26.jsonl S/sk26.jsonl | jq -s -c 'def cdf: reduce .[] as $x ([]; . + [((.[-1] // 0) + $x)]); (map(select(has("pen"))) | reduce .[] as $g ({}; .[($g.gid|tostring)] = $g)) as $G | map(select(has("sp"))) | .[] | . as $r | $G[($r.gid|tostring)] as $g | select($g != null) | (if ($g.nmin // 0) >= 10 then ($g.idx/0.2102) else null end) as $z | ($r.sp|cdf) as $CS | ($r.pp|cdf) as $CP | ([range(1; ($CS|length)) | select((1 - $CS[. - 1]) >= 0.9)] | max) as $fk | ([range(1; ($CS|length)) | select($CS[. - 1] >= 0.9)] | min) as $ck | ([range(1; ($CP|length)) | select($CP[. - 1] >= 0.9)] | min) as $pk | {gid: $r.gid, d: $r.d, p: $r.p, role: $r.role, z: $z, src: $g.src, ppm: ($r.ppj/60)} as $base | (if $fk != null then ($base + {fam: "sog_floor", side: "yes", k: $fk, pc: (1 - $CS[$fk - 1]), y: (if $r.s >= $fk then 1 else 0 end)}) else empty end), (if $ck != null then ($base + {fam: "sog_ceil", side: "no", k: $ck, pc: $CS[$ck - 1], y: (if $r.s < $ck then 1 else 0 end)}) else empty end), (if $pk != null then ($base + {fam: "pts_ceil", side: "no", k: $pk, pc: $CP[$pk - 1], y: (if $r.pts < $pk then 1 else 0 end)}) else empty end)' > S/legs26.jsonl
```

### Shared functions (paste inside a `jq -s` program; cluster key `.gid`)

```
def cm(f): (map(f)|add/length) as $m | (group_by(.gid) | map((map(f - $m)|add) | .*.) | add) as $v | [$m, (($v|sqrt)/length)];
def sl(x; r): (map(x)|add/length) as $mx | (map(r)|add/length) as $mr | (map((x-$mx)*(x-$mx))|add) as $sxx | ((map((x-$mx)*(r-$mr))|add)/$sxx) as $b | (group_by(.gid) | map((map((x-$mx)*((r-$mr) - $b*(x-$mx)))|add) | .*.) | add) as $v | [$b, (($v|sqrt)/$sxx)];
def sig: 1/(1+((0 - .)|exp));
def fitc($rows; $lam): reduce range(0;25) as $i (0; . as $c | ($rows | map(((.l + $c*.x)|sig) as $p | {g: (.x*(.y - $p)), h: (.x*.x*$p*(1-$p))})) as $gh | $c + ((($gh|map(.g)|add) - $lam*$c) / (($gh|map(.h)|add) + $lam)));
```

## Report section to inputs

| Section | Inputs | Filter and method |
|---|---|---|
| 4 | `ref_grid.jsonl` | `nmin >= 10`; correlation, slope and `1 - MSE(e - idx)/MSE(e)` by setting and season |
| 5 | `nhl_ref.jsonl` + `R/CLA-120_scripts/st3.jsonl` (three seasons); `g26.jsonl` (2026-27) | `nmin >= 10`; `z` against power-play chances, power-play goals, penalties, power-play seconds, total goals |
| 6 | `g26.jsonl` + `sk26.jsonl`; `legs26.jsonl` | residual (outcome minus production mean) and leg outcome minus claim against realised power-play minutes, by role |
| 7 | `legs26.jsonl` | `z != null`; bucket tables, `sl(.z; .y - .pc)`; walk-forward `fitc` with penalty 2, test windows from Nov 1, Nov 15, Dec 8; placebo = 140 cyclic shifts of `z` over games in id order, step 2 |
| 8 | `g26.jsonl` + `sk26.jsonl`; `g26.jsonl` + `sk_all.jsonl` | events with model probability 0.03 to 0.25; raw first-unit rates on all 481 rated games by date block |
| 9 | `g26.jsonl` + `R/CLA-120_scripts/kl.jsonl` | `j`, rated crew, `ask - bid < 0.05`; join on `g` |
| 10 | `nhl_ref.jsonl` + `R/CLA-148_scripts/nhl_g.jsonl` + `g26.jsonl`; margins from `R/CLA-084_scripts/feat.jsonl` | base = training-season rate; `fitc` on earlier seasons |
| 12 | `g26.jsonl` + `R/CLA-088_scripts/legs_u.jsonl`; `legs26.jsonl` | Dabble: `lg == "nhl"`, graded; join on date + first two letters of the team code (three for the New York teams). Clustering: busts per game among `role != "none"` ceilings |

## Traps met

- `R/CLA-084_scripts/feat.jsonl` has no referee names for 2026-27; the rater must read `R/CLA-148_scripts/nhl_g.jsonl` to cover games 1 to 419.
- `R/CLA-120_scripts/gf26.jsonl` ends with its own `kind: "final"` row and its game rows carry a field named `R`; select this folder's state row with `.kind == "final" and has("K")`.
- Some production points pmfs are shorter than three entries; `1 - $CP[2]` then fails on null. Use `($CP[2] // 1)`.
- Slurping `R/CLA-068_scripts/feat.jsonl` together with `joined.jsonl` took over two minutes; slim it with a streaming `jq -c` pass first (`sk_all.jsonl`).
- A cell picked by threshold (`z >= 1`) looked like a 2.9-point shortfall; the slope through the same legs was flat and a held-out block reversed it. Print the slope, the terciles and a block table before reporting any threshold cell.
