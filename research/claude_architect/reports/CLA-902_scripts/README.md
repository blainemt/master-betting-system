# CLA-902 scripts: yards before contact (NFL-10), walk-forward validation pass 4

## (a) Run note

- Run 2026-12-30, about 03:58–04:45 PST, by Claude Architect worker 2. Report: `research/claude_architect/reports/cla-902_walk_forward_validation_yards_before_contact.md`.
- `python3 -c "print(1)"` needed approval in this runner and Python was not used. **Every number in the report came from the single-line `jq` programs in section (d)**, run with absolute paths.
- `ybc_pass4_shadow.py` is a standard-library prototype that has **never been executed**. Run `python3 ybc_pass4_shadow.py --selftest` first.
- No SQLite file was opened. No web source was used.
- Holdout guard (no game on or after 2026-12-27 is in any file here):
  - 2026 weekly rows come from `data/_guardian_backfill/2026-12-26/nfl/nfl_week_2026.csv` (file time 2026-12-26 10:28) and the build keeps `week < 17` only.
  - `in_j600.jsonl` is a copy of CLA-600 `j.jsonl`, which was already kickoff-guarded to games before Dec 27 (CLA-415 `kickoffs_2026.jsonl`; an unmatched game is dropped).
  - `in_moves594.jsonl` (CLA-594) drops games with an ET game day on or after 2026-12-27.
- The true yards-before-contact column (nflverse PFR `advstats_week_rush_{season}.csv`) is still not in the repo. A file-name search for `*advstats*` under `research/`, `data/_guardian_paid_feeds/` and `data/raw/nfl_v2/` returned nothing. Every feature here is a stand-in built from the weekly player files.

## (b) Inputs (read-only)

| File | Rows | Used for |
|---|---:|---|
| `data/raw/nfl_week_2020.csv` … `nfl_week_2025.csv` | — | Weekly player rows: `carries`, `rushing_yards`, `rushing_first_downs`, `rushing_10` (runs of 10+, includes 20+), `rushing_20` |
| `data/_guardian_backfill/2026-12-26/nfl/nfl_week_2026.csv` | — | Same columns for 2026 weeks 1–16 (first 45 header fields checked identical) |
| `in_j600.jsonl` (copy of `CLA-600_scripts/j.jsonl`) | 5,182 | RB games 2022–2026: CLA-081 M2 walk-forward rung probabilities `p` for rungs `ks = [25,40,50,60,75,100,125]`, outcomes `y`, the 8-game stand-in `nx`, `itt`, `qchg`, `lead`, closing `tl`/`sp`, final `sc`/`osc`, `gt` |
| `in_moves594.jsonl` (copy of `CLA-594_scripts/team_game_moves.jsonl`) | 1,596 | 2024–26 team-game implied team totals: `itt_e` (last snapshot at least 40 h before kickoff), `itt_b`, `itt_c` (close), `qchg` |
| `in_kx321.jsonl` (copy of `CLA-321_scripts/kx_rush_graded_legs.jsonl`) | 174 | Graded Kalshi rushing leg-sides; 99 have an ask, a game id and a hit/miss outcome |

Sibling extracts vanish from disk without notice (CLA-895 note), which is why the three inputs were copied in before anything was built on them.

## (c) Outputs

| File | Rows | Content |
|---|---:|---|
| `pg902.jsonl` | 9,270 | RB/FB player-games with at least one carry, 2020–2026 w16: `pid, nm, s, w, g, tm, opp, car, yds, fd, r10, r20`. The row count equals CLA-136's panel (9,270) |
| `feat902.jsonl` | 6,546 | As-of features for 2022–2026 rows (2020–21 are history only): `nxeb` (cross-season shrunk yards per non-explosive carry, K = 100, season weights 1 / 0.5 / 0.25), `wnc` (weighted non-explosive carries behind it), `nx16` (last 16 games across seasons, at least 60 carries), `nx8s` (same-season last 8 games, at least 30 carries; rebuild of CLA-136 `pl_nx8`), `ncar`, `gp` (earlier carries and games since 2020), `dnx16` (opposing defence's allowed non-explosive yards per carry to backs over its last 16 games, at least 8), `mu` (league prior from earlier seasons) |
| `j902.jsonl` | 1 + 5,182 | Row 1 `{kind:"cuts", C}`: per test season 2023–2026 and feature, `n, lo, hi, m, sd` from panel rows of earlier seasons. Then each `in_j600` row plus `nxeb, nx16, dnx16, ncar, gp, nx8s`, `mvi` (team `itt_c − itt_e`), `tlm` (game total move = both teams' `itt_c` minus both `itt_e`), `qchg2`, and for 2023+ `z` (as-of z-scores) and `q` (as-of terciles 0/1/2). **In this file `q` is the tercile object** |
| `legs902.jsonl` | 16,456 | One row per leg: `L` (class), `k` (rung), `q` (**rated probability of the leg side**), `h` (1 = leg hit), `g, wk, s, w, tm, pid`, `z` (with `mnx = z.nxeb + z.dnx16`), `t` (the tercile object), `tlm, mvi, qchg, itt, vol4, fav, nxnull, nxeb, gp, ncar`. Classes: `f80/f85/f90` = YES at the tightest rung with `p ≥ T`; `c90/c95` = NO at the lowest rung with `1 − p ≥ T`; `b075/b100/b125` = YES at 75 / 100 / 125 when `p ≥ 0.25 / 0.15 / 0.08` |
| `a0_baseline.jsonl` | 8 | Baseline calibration per class, all seasons and by season (`[n, hit, q, d, se]`, week-clustered), rung mix |
| `a1_slopes.jsonl` | 8 | 2023–26: residual slope per SD for `nxeb, nx16, dnx16, nx8, mnx` (`[n, points per SD, se, z]`, week-clustered), `nxeb`/`dnx16`/`mnx` slope by season, tercile cells `[n, hit, q, d, se]` |
| `a2_wf_nxeb.jsonl` | 8 | Walk-forward linear shift on raw `nxeb` (fit on seasons before S, score S = 2023…2026): Brier gain ×1e4 vs the raw baseline and vs an intercept-only recalibration (`[n, gain, t]`), gain and fitted slope by season |
| `a3_total_move_oos.jsonl` | 8 | 2024–26 cells for total drop ≥ 1.5 (`tl_dn15`), the rest, total up ≥ 1.5, team ITT drop ≥ 1.5 / ≥ 1.0, either drop; `[n, hits, hit, q, d, se]`; `tl_dn15` by season |
| `a4_coverage_and_cells.jsonl` | 8 | 2023–26: `nxeb` slope on legs the old stand-in could not rate (`blind`), on legs it could (`seen`), weeks 1–4 vs later; low/high cells of the old 8-game stand-in (`old_low`, `old_high`) and of `nxeb` |
| `a5_low_eff_veto.jsonl` | 8 | Low-efficiency cell (`t.nx == 0`) by season, mid cell, splits by rung ≥ 100 and by ITT, and a walk-forward tercile-cell shift (fit 2023…S−1, score S = 2024…2026) |
| `a6_boosters.json` | 1 | 1,020 regular-season games 2023–26: NO Over / NO Under at close ± 14 and ± 10 by run-efficiency environment `E` (both lead backs' `z.nxeb + z.dnx16`), correlations of `E` with the total residual |
| `a7_real_legs.json` | 1 | 99 graded Kalshi rushing leg-sides with an ask, by side and `nxeb` tercile: `[n, hits, hit, mean ask]` |
| `stage_feat902.jq`, `stage_legs902.jq` | — | The feature and leg stage program bodies (cannot be run with `jq -f` in this runner; paste inline) |
| `ybc_pass4_shadow.py` | — | Never-executed shadow tagger and schema `cla902.nfl10_wf4.v1` |

## (d) Programs, verbatim as run

**1. `pg902` build**
```
cat /workspace/master-betting/data/raw/nfl_week_2020.csv /workspace/master-betting/data/raw/nfl_week_2021.csv /workspace/master-betting/data/raw/nfl_week_2022.csv /workspace/master-betting/data/raw/nfl_week_2023.csv /workspace/master-betting/data/raw/nfl_week_2024.csv /workspace/master-betting/data/raw/nfl_week_2025.csv /workspace/master-betting/data/_guardian_backfill/2026-12-26/nfl/nfl_week_2026.csv | jq -R -c 'gsub("\"[^\"]*\"";"") | split(",") | select(.[3] == "RB" or .[3] == "FB") | select((.[32] | tonumber? // 0) > 0) | {pid: .[0], nm: .[2], s: (.[6] | tonumber), w: (.[7] | tonumber), g: .[9], tm: .[10], opp: .[11], car: (.[32] | tonumber), yds: (.[33] | tonumber? // 0), fd: (.[37] | tonumber? // 0), r10: (.[40] | tonumber? // 0), r20: (.[42] | tonumber? // 0)} | select(.s < 2026 or .w < 17)' > /workspace/master-betting/research/claude_architect/reports/CLA-902_scripts/pg902.jsonl
```
Row check:
```
jq -s -c '{n: length, by_s: (group_by(.s) | map([.[0].s, length, (map(.w) | max), (map(.car) | add), (map(.yds) | add)]))}' /workspace/master-betting/research/claude_architect/reports/CLA-902_scripts/pg902.jsonl
```

**2. `feat902` build** (body also in `stage_feat902.jq`)
```
jq -s -c 'def ny: (.yds - 10 * .r10 - 10 * .r20); def nc: (.car - .r10); def rat($a; $b): (if $b > 0 then ($a / $b) else null end); . as $A | (reduce $A[] as $r ({}; .[($r.s | tostring)] |= ((. // [0, 0]) | [.[0] + ($r | ny), .[1] + ($r | nc)]))) as $L | (reduce (2021, 2022, 2023, 2024, 2025, 2026) as $S ({}; .[($S | tostring)] = ([$L | to_entries[] | select((.key | tonumber) < $S) | .value] | ((map(.[0]) | add) / (map(.[1]) | add))))) as $MU | ($A | group_by(.g + "|" + .opp) | map({g: .[0].g, d: .[0].opp, s: .[0].s, w: .[0].w, ny: (map(ny) | add), nc: (map(nc) | add)})) as $DG | (reduce ($DG | group_by(.d)[] | sort_by([.s, .w]) | . as $a | range(0; length) as $i | {k: ($a[$i].g + "|" + $a[$i].d), v: ($a[([0, $i - 16] | max):$i] | if length < 8 then null else rat((map(.ny) | add); (map(.nc) | add)) end)}) as $e ({}; .[$e.k] = $e.v)) as $D | $A | group_by(.pid)[] | sort_by([.s, .w]) | . as $a | range(0; length) as $i | $a[$i] as $r | select($r.s > 2021) | $a[0:$i] as $h | ($MU[($r.s | tostring)]) as $mu | ($h | map((if .s == $r.s then 1 elif .s == $r.s - 1 then 0.5 else 0.25 end) as $wt | [$wt * ny, $wt * nc])) as $W | ($h[([0, $i - 16] | max):$i]) as $h16 | ($h | map(select(.s == $r.s))) as $hs | ($hs[([0, ($hs | length) - 8] | max):($hs | length)]) as $h8 | {g: $r.g, pid: $r.pid, s: $r.s, w: $r.w, nxeb: ((($W | map(.[0]) | add // 0) + 100 * $mu) / (($W | map(.[1]) | add // 0) + 100)), wnc: ($W | map(.[1]) | add // 0), nx16: (if ($h16 | map(.car) | add // 0) > 59 then rat(($h16 | map(ny) | add); ($h16 | map(nc) | add)) else null end), nx8s: (if ($h8 | map(.car) | add // 0) > 29 then rat(($h8 | map(ny) | add); ($h8 | map(nc) | add)) else null end), ncar: ($h | map(.car) | add // 0), gp: ($h | length), dnx16: $D[$r.g + "|" + $r.opp], mu: $mu}' /workspace/master-betting/research/claude_architect/reports/CLA-902_scripts/pg902.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-902_scripts/feat902.jsonl
```

**3. `j902` join** (features + CLA-594 moves onto the CLA-600 panel, as-of cuts and z-scores)
```
cat /workspace/master-betting/research/claude_architect/reports/CLA-902_scripts/feat902.jsonl /workspace/master-betting/research/claude_architect/reports/CLA-902_scripts/in_moves594.jsonl /workspace/master-betting/research/claude_architect/reports/CLA-902_scripts/in_j600.jsonl | jq -c -n 'def cuts($R; $S; f): ($R | map(select(.s < $S) | f | select(. != null)) | sort) as $v | ($v | length) as $n | (($v | add) / $n) as $m | {n: $n, lo: $v[($n / 3 | floor)], hi: $v[(2 * $n / 3 | floor)], m: $m, sd: ((($v | map((. - $m) * (. - $m)) | add) / $n) | sqrt)}; def zz($v; $c): (if $v == null then null else (($v - $c.m) / $c.sd) end); def ter($v; $c): (if $v == null then null elif $v < $c.lo then 0 elif $v > $c.hi then 2 else 1 end); (reduce inputs as $r ({F: {}, M: {}, R: []}; if ($r | has("nxeb")) then .F[$r.g + "|" + $r.pid] = $r elif ($r | has("itt_e")) then .M[$r.g + "|" + $r.tm] = $r else .R += [$r] end)) as $D | ($D.R | map(. as $r | ($D.F[$r.g + "|" + $r.pid]) as $f | ($D.M[$r.g + "|" + $r.tm]) as $m | ($D.M[$r.g + "|" + $r.opp]) as $o | $r + {nxeb: $f.nxeb, nx16: $f.nx16, dnx16: $f.dnx16, ncar: $f.ncar, gp: $f.gp, nx8s: $f.nx8s, mvi: (if $m == null or $m.itt_c == null or $m.itt_e == null then null else ($m.itt_c - $m.itt_e) end), tlm: (if $m == null or $o == null or $m.itt_c == null or $m.itt_e == null or $o.itt_c == null or $o.itt_e == null then null else ($m.itt_c + $o.itt_c - $m.itt_e - $o.itt_e) end), qchg2: $m.qchg})) as $J | (reduce (2023, 2024, 2025, 2026) as $S ({}; .[($S | tostring)] = {nxeb: cuts($J; $S; .nxeb), nx16: cuts($J; $S; .nx16), dnx16: cuts($J; $S; .dnx16), nx: cuts($J; $S; .nx)})) as $C | ({kind: "cuts", C: $C}), ($J[] | . as $r | ($C[($r.s | tostring)]) as $c | $r + (if $c == null then {} else {z: {nxeb: zz($r.nxeb; $c.nxeb), nx16: zz($r.nx16; $c.nx16), dnx16: zz($r.dnx16; $c.dnx16), nx: zz($r.nx; $c.nx)}, q: {nxeb: ter($r.nxeb; $c.nxeb), nx16: ter($r.nx16; $c.nx16), dnx16: ter($r.dnx16; $c.dnx16), nx: ter($r.nx; $c.nx)}} end))' > /workspace/master-betting/research/claude_architect/reports/CLA-902_scripts/j902.jsonl
```

**4. Coverage check** (cuts, coverage by season, replication of the earlier 8-game stat)
```
jq -s -c '.[0].C as $C | .[1:] as $J | {cuts: ($C | to_entries | map([.key, (.value.nxeb | [.n, .lo, .hi, .m, .sd]), (.value.dnx16 | [.n, .lo, .hi]), (.value.nx16 | [.n, .lo, .hi]), (.value.nx | [.n, .lo, .hi])])), n: ($J | length), cov: ($J | group_by(.s) | map([.[0].s, length, (map(select(.nxeb != null)) | length), (map(select(.nx16 != null)) | length), (map(select(.dnx16 != null)) | length), (map(select(.tlm != null)) | length), (map(select(.nx != null and .nx8s != null and ((.nx - .nx8s) | fabs) < 0.011)) | length), (map(select(.nx != null)) | length), (map(select(.nx == null and .nx16 != null)) | length)]))}' /workspace/master-betting/research/claude_architect/reports/CLA-902_scripts/j902.jsonl
```

**5. `legs902` build** (body also in `stage_legs902.jq`)
```
jq -c 'select(.kind == null) | . as $r | ([range(0; 7) | select($r.p[.] >= 0.8)] | max) as $i80 | ([range(0; 7) | select($r.p[.] >= 0.85)] | max) as $i85 | ([range(0; 7) | select($r.p[.] >= 0.9)] | max) as $i90 | ([range(0; 7) | select((1 - $r.p[.]) >= 0.9)] | min) as $c90 | ([range(0; 7) | select((1 - $r.p[.]) >= 0.95)] | min) as $c95 | {g: $r.g, wk: $r.wk, s: $r.s, w: $r.w, tm: $r.tm, pid: $r.pid, z: (if $r.z == null then null else ($r.z + {mnx: (if $r.z.nxeb == null or $r.z.dnx16 == null then null else ($r.z.nxeb + $r.z.dnx16) end)}) end), t: $r.q, tlm: $r.tlm, mvi: $r.mvi, qchg: $r.qchg, itt: $r.itt, vol4: $r.vol4, fav: $r.fav, nxnull: ($r.nx == null), nxeb: $r.nxeb, gp: $r.gp, ncar: $r.ncar} as $b | (if $i80 != null then ($b + {L: "f80", k: $r.ks[$i80], q: $r.p[$i80], h: $r.y[$i80]}) else empty end), (if $i85 != null then ($b + {L: "f85", k: $r.ks[$i85], q: $r.p[$i85], h: $r.y[$i85]}) else empty end), (if $i90 != null then ($b + {L: "f90", k: $r.ks[$i90], q: $r.p[$i90], h: $r.y[$i90]}) else empty end), (if $c90 != null then ($b + {L: "c90", k: $r.ks[$c90], q: (1 - $r.p[$c90]), h: (1 - $r.y[$c90])}) else empty end), (if $c95 != null then ($b + {L: "c95", k: $r.ks[$c95], q: (1 - $r.p[$c95]), h: (1 - $r.y[$c95])}) else empty end), (if $r.p[4] >= 0.25 then ($b + {L: "b075", k: 75, q: $r.p[4], h: $r.y[4]}) else empty end), (if $r.p[5] >= 0.15 then ($b + {L: "b100", k: 100, q: $r.p[5], h: $r.y[5]}) else empty end), (if $r.p[6] >= 0.08 then ($b + {L: "b125", k: 125, q: $r.p[6], h: $r.y[6]}) else empty end)' /workspace/master-betting/research/claude_architect/reports/CLA-902_scripts/j902.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-902_scripts/legs902.jsonl
```

**6. A0 baseline calibration**
```
jq -s -c 'def r1: (. * 1000 | round / 10); def r2: (. * 100 | round / 100); def cl: (length) as $N | if $N < 5 then {n: $N} else ((map(.h - .q) | add) / $N) as $m | (group_by(.wk) | map([length, (map(.h - .q) | add)])) as $G | ($G | length) as $C | ((($G | map((.[1] - .[0] * $m) | . * .) | add) * $C / ($C - 1) | sqrt) / $N) as $se | {n: $N, hit: ((map(.h) | add) / $N | r1), q: ((map(.q) | add) / $N | r1), d: ($m | r1), se: ($se | r1), br: ((map((.h - .q) * (.h - .q)) | add) / $N * 10000 | round / 10000)} end; group_by(.L) | map({L: .[0].L, all: cl, by_s: (group_by(.s) | map([.[0].s, (cl | [.n, .hit, .q, .d, .se])])), rungs: (group_by(.k) | map([.[0].k, length]))}) | .[]' /workspace/master-betting/research/claude_architect/reports/CLA-902_scripts/legs902.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-902_scripts/a0_baseline.jsonl
```

**7. A1 residual slopes and tercile cells (2023–26)**
```
jq -s -c 'def r1: (. * 1000 | round / 10); def r2: (. * 100 | round / 100); def cl: (length) as $N | if $N < 5 then {n: $N} else ((map(.h - .q) | add) / $N) as $m | (group_by(.wk) | map([length, (map(.h - .q) | add)])) as $G | ($G | length) as $C | ((($G | map((.[1] - .[0] * $m) | . * .) | add) * $C / ($C - 1) | sqrt) / $N) as $se | [$N, ((map(.h) | add) / $N | r1), ((map(.q) | add) / $N | r1), ($m | r1), ($se | r1)] end; def slope(f): map(select(f != null)) | (length) as $n | if $n < 30 then [$n] else ((map(f) | add) / $n) as $zb | ((map(.h - .q) | add) / $n) as $eb | (map((f - $zb) * (f - $zb)) | add) as $sxx | ((map((f - $zb) * (.h - .q - $eb)) | add) / $sxx) as $b | (group_by(.wk) | map(map((f - $zb) * (.h - .q - $eb - $b * (f - $zb))) | add) | map(. * .) | add | sqrt) as $num | [$n, ($b * 100 | r2), ($num / $sxx * 100 | r2), ($b / ($num / $sxx) | r2)] end; map(select(.s > 2022 and .z != null)) | group_by(.L) | map(. as $R | {L: .[0].L, sl: {nxeb: slope(.z.nxeb), nx16: slope(.z.nx16), dnx16: slope(.z.dnx16), nx8: slope(.z.nx), mnx: slope(.z.mnx)}, sl_s: ($R | group_by(.s) | map([.[0].s, (slope(.z.nxeb) | .[1]), (slope(.z.dnx16) | .[1]), (slope(.z.mnx) | .[1])])), ter: {nxeb: [(0, 1, 2) as $t | ($R | map(select(.t.nxeb == $t)) | cl)], dnx16: [(0, 1, 2) as $t | ($R | map(select(.t.dnx16 == $t)) | cl)], nx16: [(0, 1, 2) as $t | ($R | map(select(.t.nx16 == $t)) | cl)]}}) | .[]' /workspace/master-betting/research/claude_architect/reports/CLA-902_scripts/legs902.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-902_scripts/a1_slopes.jsonl
```

**8. A2 walk-forward linear shift on raw `nxeb`**
```
jq -s -c 'def r2: (. * 100 | round / 100); def cl(f): (length) as $N | (map(f) | add / $N) as $m | (group_by(.wk) | map([length, (map(f) | add)])) as $G | ($G | length) as $C | ((($G | map((.[1] - .[0] * $m) | . * .) | add) * $C / ($C - 1) | sqrt) / $N) as $se | [$N, ($m * 10000 | r2), ($m / $se | r2)]; def clamp: (if . < 0.01 then 0.01 elif . > 0.99 then 0.99 else . end); def wf($R; f): [(2023, 2024, 2025, 2026) as $S | ($R | map(select(.s < $S and (f != null)))) as $T | ($T | length) as $n | (($T | map(f) | add) / $n) as $xb | (($T | map(.h - .q) | add) / $n) as $a | ((($T | map((f - $xb) * (.h - .q - $a)) | add)) / ($T | map((f - $xb) * (f - $xb)) | add)) as $b | $R[] | select(.s == $S and (f != null)) | . as $l | (($l.q + $a) | clamp) as $q0 | (($l.q + $a + $b * (($l | f) - $xb)) | clamp) as $q1 | {s: $l.s, wk: $l.wk, g0: (($l.h - $l.q) * ($l.h - $l.q) - ($l.h - $q1) * ($l.h - $q1)), g1: (($l.h - $q0) * ($l.h - $q0) - ($l.h - $q1) * ($l.h - $q1)), b: $b}]; group_by(.L) | map(. as $R | {L: .[0].L, nxeb: (wf($R; .nxeb) | {vs_base: cl(.g0), vs_recal: cl(.g1), by_s: (group_by(.s) | map([.[0].s, length, ((map(.g1) | add) / length * 10000 | r2), (.[0].b * 100 | r2)]))})}) | .[]' /workspace/master-betting/research/claude_architect/reports/CLA-902_scripts/legs902.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-902_scripts/a2_wf_nxeb.jsonl
```
`vs_base` compares the shifted probability with the raw baseline; `vs_recal` compares it with an intercept-only recalibration fitted on the same earlier seasons, which isolates the feature. The fitted slope `b` in `by_s` is per unit of raw `nxeb` (yards), ×100.

**9. A3 total-drop flag, out of sample 2024–26**
```
jq -s -c 'def r1: (. * 1000 | round / 10); def cl: (length) as $N | if $N < 5 then [$N] else ((map(.h - .q) | add) / $N) as $m | (group_by(.wk) | map([length, (map(.h - .q) | add)])) as $G | ($G | length) as $C | ((($G | map((.[1] - .[0] * $m) | . * .) | add) * $C / ($C - 1) | sqrt) / $N) as $se | [$N, (map(.h) | add), ((map(.h) | add) / $N | r1), ((map(.q) | add) / $N | r1), ($m | r1), ($se | r1)] end; map(select(.s > 2023 and .tlm != null)) | group_by(.L) | map(. as $R | {L: .[0].L, tl_dn15: ($R | map(select(.tlm < (0 - 1.49))) | cl), tl_other: ($R | map(select(.tlm > (0 - 1.49))) | cl), tl_up15: ($R | map(select(.tlm > 1.49)) | cl), itt_dn15: ($R | map(select(.mvi < (0 - 1.49))) | cl), itt_dn10: ($R | map(select(.mvi < (0 - 0.99))) | cl), any_dn15: ($R | map(select(.tlm < (0 - 1.49) or .mvi < (0 - 1.49))) | cl), dn15_by_s: ($R | map(select(.tlm < (0 - 1.49))) | group_by(.s) | map([.[0].s, (cl | [.[0], .[2], .[3], .[4]])]))}) | .[]' /workspace/master-betting/research/claude_architect/reports/CLA-902_scripts/legs902.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-902_scripts/a3_total_move_oos.jsonl
```

**10. A4 coverage and cells**
```
jq -s -c 'def r1: (. * 1000 | round / 10); def r2: (. * 100 | round / 100); def cl: (length) as $N | if $N < 5 then [$N] else ((map(.h - .q) | add) / $N) as $m | (group_by(.wk) | map([length, (map(.h - .q) | add)])) as $G | ($G | length) as $C | ((($G | map((.[1] - .[0] * $m) | . * .) | add) * $C / ($C - 1) | sqrt) / $N) as $se | [$N, (map(.h) | add), ((map(.h) | add) / $N | r1), ((map(.q) | add) / $N | r1), ($m | r1), ($se | r1)] end; def slope(f): map(select(f != null)) | (length) as $n | if $n < 30 then [$n] else ((map(f) | add) / $n) as $zb | ((map(.h - .q) | add) / $n) as $eb | (map((f - $zb) * (f - $zb)) | add) as $sxx | ((map((f - $zb) * (.h - .q - $eb)) | add) / $sxx) as $b | (group_by(.wk) | map(map((f - $zb) * (.h - .q - $eb - $b * (f - $zb))) | add) | map(. * .) | add | sqrt) as $num | [$n, ($b * 100 | r2), ($num / $sxx * 100 | r2), ($b / ($num / $sxx) | r2)] end; map(select(.s > 2022 and .z != null)) | group_by(.L) | map(. as $R | {L: .[0].L, blind_slope: ($R | map(select(.nxnull)) | slope(.z.nxeb)), blind_ter: [(0, 1, 2) as $t | ($R | map(select(.nxnull and .t.nxeb == $t)) | cl)], seen_slope: ($R | map(select(.nxnull | not)) | slope(.z.nxeb)), early_slope: ($R | map(select(.w < 5)) | slope(.z.nxeb)), late_slope: ($R | map(select(.w > 4)) | slope(.z.nxeb)), old_low: ($R | map(select(.t.nx == 0)) | cl), old_high: ($R | map(select(.t.nx == 2)) | cl), eb_lowmid: ($R | map(select(.t.nxeb != null and .t.nxeb < 2)) | cl), eb_high: ($R | map(select(.t.nxeb == 2)) | cl), eb_lowmid_s: ($R | map(select(.t.nxeb != null and .t.nxeb < 2)) | group_by(.s) | map([.[0].s, (cl | [.[0], .[2], .[3], .[4]])])), eb_high_s: ($R | map(select(.t.nxeb == 2)) | group_by(.s) | map([.[0].s, (cl | [.[0], .[2], .[3], .[4]])]))}) | .[]' /workspace/master-betting/research/claude_architect/reports/CLA-902_scripts/legs902.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-902_scripts/a4_coverage_and_cells.jsonl
```

**11. A5 low-efficiency cells by season and walk-forward cell shift**
```
jq -s -c 'def r1: (. * 1000 | round / 10); def r2: (. * 100 | round / 100); def cl: (length) as $N | if $N < 5 then [$N] else ((map(.h - .q) | add) / $N) as $m | (group_by(.wk) | map([length, (map(.h - .q) | add)])) as $G | ($G | length) as $C | ((($G | map((.[1] - .[0] * $m) | . * .) | add) * $C / ($C - 1) | sqrt) / $N) as $se | [$N, (map(.h) | add), ((map(.h) | add) / $N | r1), ((map(.q) | add) / $N | r1), ($m | r1), ($se | r1)] end; def cg(f): (length) as $N | (map(f) | add / $N) as $m | (group_by(.wk) | map([length, (map(f) | add)])) as $G | ($G | length) as $C | ((($G | map((.[1] - .[0] * $m) | . * .) | add) * $C / ($C - 1) | sqrt) / $N) as $se | [$N, ($m * 10000 | r2), ($m / $se | r2)]; def clamp: (if . < 0.01 then 0.01 elif . > 0.99 then 0.99 else . end); def wfc($R): [(2024, 2025, 2026) as $S | ($R | map(select(.s < $S and .s > 2022 and .t.nx != null))) as $T | (($T | map(.h - .q) | add) / ($T | length)) as $a | ([(0, 1, 2) as $t | ($T | map(select(.t.nx == $t))) | (length) as $n | (((map(.h - .q) | add) / $n) - $a) * ($n / ($n + 100))]) as $sh | $R[] | select(.s == $S and .t.nx != null) | . as $l | (($l.q + $a) | clamp) as $q0 | (($l.q + $a + $sh[$l.t.nx]) | clamp) as $q1 | {s: $l.s, wk: $l.wk, g1: (($l.h - $q0) * ($l.h - $q0) - ($l.h - $q1) * ($l.h - $q1)), sh: $sh}]; map(select(.s > 2022 and .t != null)) | group_by(.L) | map(. as $R | {L: .[0].L, low_by_s: ($R | map(select(.t.nx == 0)) | group_by(.s) | map([.[0].s, (cl | [.[0], .[1], .[2], .[3], .[4]])])), mid: ($R | map(select(.t.nx == 1)) | cl), low_k100: ($R | map(select(.t.nx == 0 and .k > 99)) | cl), high_k100: ($R | map(select(.t.nx == 2 and .k > 99)) | cl), low_itt_lo: ($R | map(select(.t.nx == 0 and .itt < 20.01)) | cl), low_itt_hi: ($R | map(select(.t.nx == 0 and .itt > 20.01)) | cl), wf: (wfc($R) | {all: cg(.g1), by_s: (group_by(.s) | map([.[0].s, length, ((map(.g1) | add) / length * 10000 | r2), (.[0].sh | map(. * 1000 | round / 10))]))})}) | .[]' /workspace/master-betting/research/claude_architect/reports/CLA-902_scripts/legs902.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-902_scripts/a5_low_eff_veto.jsonl
```
The walk-forward fits a per-tercile shift (cell mean residual minus the overall mean, shrunk by n/(n+100)) on test-season legs of 2023…S−1 and scores season S. The gain is measured against the intercept-only recalibration.

**12. A6 tail-total boosters by run-efficiency environment**
```
jq -s -c 'def r1: (. * 1000 | round / 10); def r2: (. * 100 | round / 100); def rate(f): [length, (map(select(f)) | length), ((map(select(f)) | length) / length | r1)]; map(select(.kind == null and .lead == true and .z != null and .z.nxeb != null and .z.dnx16 != null and .gt == "REG")) | group_by(.g) | map(select(length == 2)) | map({g: .[0].g, s: .[0].s, wk: .[0].wk, E: (map(.z.nxeb + .z.dnx16) | add), d: (.[0].sc + .[0].osc - .[0].tl), m: ((.[0].sc - .[0].osc) + .[0].sp * (if .[0].home == 1 then 1 else -1 end)), tl: .[0].tl}) | . as $G | {games: length, E_sd: ((map(.E * .E) | add) / length | sqrt | r2), by_E: [("lo", "mid", "hi") as $b | ($G | map(select(if $b == "lo" then .E < (0 - 0.9) elif $b == "hi" then .E > 0.9 else (.E > (0 - 0.9) and .E < 0.9) end))) | {b: $b, no_over_p14: rate(.d < 13.9), no_under_m14: rate(.d > (0 - 13.9)), no_over_p10: rate(.d < 9.9), no_under_m10: rate(.d > (0 - 9.9)), mean_d: ((map(.d) | add) / length | r2)}], corr_E_d: (($G | map(.E) | add / length) as $eb | ($G | map(.d) | add / length) as $db | (($G | map((.E - $eb) * (.d - $db)) | add) / ((($G | map((.E - $eb) * (.E - $eb)) | add) * ($G | map((.d - $db) * (.d - $db)) | add)) | sqrt)) | r2), corr_E_absd: (($G | map(.E) | add / length) as $eb | ($G | map(.d | fabs) | add / length) as $db | (($G | map((.E - $eb) * ((.d | fabs) - $db)) | add) / ((($G | map((.E - $eb) * (.E - $eb)) | add) * ($G | map(((.d | fabs) - $db) * ((.d | fabs) - $db)) | add)) | sqrt)) | r2), by_s_hi_over: ($G | map(select(.E > 0.9)) | group_by(.s) | map([.[0].s, length, ((map(select(.d < 13.9)) | length) / length | r1)])), by_s_lo_over: ($G | map(select(.E < (0 - 0.9))) | group_by(.s) | map([.[0].s, length, ((map(select(.d < 13.9)) | length) / length | r1)]))}' /workspace/master-betting/research/claude_architect/reports/CLA-902_scripts/j902.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-902_scripts/a6_boosters.json
```
`E` cut points (±0.9) are fixed, not fitted. `E_sd` is the root mean square of `E`, not a centred SD. The `m` field (margin vs spread) is built and never used.

**13. A7 real graded Kalshi rushing legs**
```
cat /workspace/master-betting/research/claude_architect/reports/CLA-902_scripts/j902.jsonl /workspace/master-betting/research/claude_architect/reports/CLA-902_scripts/in_kx321.jsonl | jq -c -n 'def r1: (. * 1000 | round / 10); (reduce inputs as $r ({J: {}, K: []}; if ($r | has("tk")) then .K += [$r] elif ($r.kind == null) then .J[$r.g + "|" + $r.nm] = {t: $r.q, z: $r.z, nxeb: $r.nxeb, nxnull: ($r.nx == null)} else . end)) as $D | ($D.K | map(select(.g != null and .ask != null and (.outcome == "hit" or .outcome == "miss"))) | map(. + {f: $D.J[.g + "|" + .nm], h: (if .outcome == "hit" then 1 else 0 end)})) as $L | def ce: if length == 0 then [0] else [length, (map(.h) | add), ((map(.h) | add) / length | r1), ((map(.ask) | add) / length | r1)] end; {n: ($L | length), joined: ($L | map(select(.f != null)) | length), with_t: ($L | map(select(.f.t.nxeb != null)) | length), dates: ($L | map(.d) | unique), yes: {all: ($L | map(select(.side == "yes")) | ce), eb_lo: ($L | map(select(.side == "yes" and .f.t.nxeb == 0)) | ce), eb_mid: ($L | map(select(.side == "yes" and .f.t.nxeb == 1)) | ce), eb_hi: ($L | map(select(.side == "yes" and .f.t.nxeb == 2)) | ce), prot: ($L | map(select(.side == "yes" and .prot == true)) | ce)}, no: {all: ($L | map(select(.side == "no")) | ce), eb_lo: ($L | map(select(.side == "no" and .f.t.nxeb == 0)) | ce), eb_mid: ($L | map(select(.side == "no" and .f.t.nxeb == 1)) | ce), eb_hi: ($L | map(select(.side == "no" and .f.t.nxeb == 2)) | ce)}}' > /workspace/master-betting/research/claude_architect/reports/CLA-902_scripts/a7_real_legs.json
```

## (e) Golden values (copied from this session's outputs)

Builds
- `pg902`: n 9,270. By season (rows, max week, carries, yards): 2020 1,335 / 21 / 11,717 / 51,246; 2021 1,389 / 22 / 12,328 / 52,128; 2022 1,395 / 22 / 12,344 / 54,248; 2023 1,359 / 22 / 12,271 / 50,837; 2024 1,370 / 22 / 12,382 / 54,284; 2025 1,358 / 22 / 12,434 / 53,778; 2026 1,064 / 16 / 10,275 / 42,606.
- `feat902` 6,546 rows; `j902` 1 + 5,182; `legs902` 16,456.
- Replication: `nx8s` equals CLA-600 `nx` (within 0.011) on every row where `nx` exists: 689 / 723 / 747 / 713 / 518 for 2022–26.
- Coverage of `nxeb` on the panel: 1,056 of 1,092 (2022), 1,073 of 1,091, 1,071 of 1,091, 1,033 of 1,053, 839 of 855. `tlm` exists for 2024–26 only (1,091 / 1,053 / 855). Rows the old stand-in could not rate but `nx16` can: 277 / 262 / 248 / 251 / 261.
- As-of cuts for 2026: `nxeb` lo 3.3439, hi 3.5038, mean 3.4419, SD 0.2092 (n 4,233); `nx` lo 3.1463, hi 3.6471 (n 2,872); `dnx16` lo 3.2643, hi 3.5193; `nx16` lo 3.2397, hi 3.5926.

A0 (all seasons, `n / hit / rated / gap ± se`)
- f80 1,989 / 86.2 / 85.8 / +0.4 ± 0.7; f85 1,462 / 90.5 / 90.0 / +0.4 ± 0.7; f90 828 / 92.5 / 93.1 / −0.6 ± 0.9.
- c90 4,757 / 93.3 / 93.1 / +0.2 ± 0.4; c95 3,613 / 96.3 / 96.7 / −0.4 ± 0.3.
- b075 1,856 / 37.5 / 37.7; b100 1,171 / 23.2 / 23.0; b125 780 / 12.1 / 13.2.

A1 (2023–26, slope in points per SD ± se, z)
- b075 `nxeb` 2.15 ± 0.98 (2.2); b100 `nxeb` 2.19 ± 1.04 (2.1); b100 `nx8` 2.72 ± 1.16 (2.35); b125 `nxeb` 0.83 ± 0.90.
- c90 `nxeb` −0.69 ± 0.38 (−1.83); c90 `nx16` −0.79 ± 0.41 (−1.94); c95 `nxeb` 0.17 ± 0.39.
- f80 `nxeb` 0.70 ± 0.86; f85 `nxeb` 1.25 ± 0.90; f85 `nx16` 1.63 ± 0.82 (2.0); f90 `nxeb` 0.70 ± 1.36.
- `dnx16`: largest |z| 1.4 (f80). 40 slope tests, largest |z| 2.35.
- b100 `nxeb` slope by season: 3.05, 2.32, 2.29, 1.47. f90 `nxeb` by season: −2.82, 3.67, 3.26, −3.49.

A2 (walk-forward `nxeb` shift, gain ×1e4 vs recalibrated baseline, t)
- f80 −7.78 (t −3.5); f85 −1.45 (−0.7); f90 −5.70 (−1.14).
- c90 +0.23 (0.31); c95 −0.39 (−1.13).
- b075 +5.45 (1.56), by season +2.09 / +6.64 / +4.34 / +10.07; b100 +2.49 (0.40); b125 +0.63 (0.28).

A3 (2024–26, total drop ≥ 1.5: `n / hits / hit / rated / gap ± se`)
- f80 105 / 91 / 86.7 / 85.8 / +0.9 ± 3.8; f85 71 / 64 / 90.1 / 90.1 / 0.0 ± 3.2; f90 40 / 38 / 95.0 / 92.9 / +2.1 ± 3.5.
- f85 by season: 2024 19 legs −6.1; 2025 29 legs −1.0; 2026 23 legs +6.4.
- c90 223 / 211 / 94.6 / 93.2; c95 176 / 171 / 97.2 / 96.5.
- b100 54 / 9 / 16.7 / 23.9; b125 30 / 1 / 3.3 / 14.5; team ITT drop ≥ 1.0 on b125: 0 of 22.

A4
- `nxeb` slope on legs the old stand-in could not rate: b075 −0.30 ± 2.54; b100 −0.34 ± 2.12; f85 −4.95 ± 2.14 (z −2.31, wrong sign); c90 +0.37 ± 1.03.
- `nxeb` slope on legs it could rate: b075 2.39 (z 2.3); b100 2.44 (2.17); c90 −1.07 ± 0.35 (−3.01); c95 −0.01.
- Old stand-in low tercile, as-of cut: b075 106 of 377 (28.1 vs 33.8); b100 20 of 206 (9.7 vs 19.7); b125 3 of 90 (3.3 vs 11.0); c90 932 of 984 (94.7 vs 93.4); f85 215 of 245 (87.8 vs 89.6).
- Old stand-in high tercile: b100 112 of 372 (30.1 vs 26.6); f85 411 of 442 (93.0 vs 89.8); c90 592 of 638 (92.8 vs 93.3).

A5
- b100 low by season (hits of n, hit vs rated): 2023 12 of 94 (12.8 vs 19.3); 2024 6 of 42 (14.3 vs 20.4); 2025 2 of 41 (4.9 vs 20.6); 2026 0 of 29 (0 vs 18.9). Pooled 20 of 206.
- b125 low by season: 2 of 48, 1 of 18, 0 of 14, 0 of 10. b075 low: 51 of 171, 24 of 70, 17 of 76, 14 of 60.
- b100 low × ITT ≤ 20: 9 of 74 (12.2 vs 19.6); ITT > 20: 11 of 132 (8.3 vs 19.8).
- Walk-forward cell shift, gain ×1e4 (t): b100 +19.68 (2.72), by season +19.98 / −0.42 / +47.62; b075 +5.78 (1.38); b125 −7.19 (−1.07); c90 −0.20; c95 −0.81; f80 +2.49 (0.78); f85 +1.80 (0.52); f90 +0.61 (0.18).
- Floors low × ITT ≤ 20: f80 118 of 146 (80.8 vs 85.9); f85 67 of 82 (81.7 vs 89.9); f90 32 of 36.

A6
- 1,020 games; NO Over close+14 by `E` lo / mid / hi: 81.5 (243 of 298) / 87.0 (295 of 339) / 83.3 (319 of 383). NO Under close−14: 90.6 / 89.7 / 88.3.
- corr(`E`, total residual) −0.04; corr(`E`, |residual|) 0.01.

A7
- 99 legs, all joined. YES 28 of 34 (82.4 vs 78.2c ask); by `nxeb` tercile lo 10 of 10, mid 11 of 14, hi 7 of 10; protected YES 2 of 2.
- NO 51 of 65 (78.5 vs 86.0c); lo 18 of 21 (85.7 vs 81.7c), mid 24 of 28 (85.7 vs 89.6c), hi 9 of 16 (56.3 vs 85.4c).

## (f) Traps seen

- **Clustered SE on a near-all-miss cell is too small.** The week-clustered SE on the b100 low cell is 1.8 points, below the plain binomial SE at the rated probability (sqrt(0.197 × 0.803 / 206) = 2.8 points). Quote the binomial one. The same applies to b125 cells with 0–3 hits and to any all-hit floor cell.
- **`add / $N` inside a `def`** works only when it is piped from `map` (`map(f) | add / $N` parses as `map(f) | (add / $N)`). Written after anything else it divides the wrong thing. Elsewhere the programs wrap it as `((map(…) | add) / $N)`.
- **Two different "opens".** CLA-594's early snapshot is the last snapshot at least 40 h before kickoff, from a sparse archive. CLA-600's total-drop finding used the CLA-591 Tuesday open (2–8 days out). The A3 out-of-sample test therefore uses a shorter move window than the fit period.
- **`q` means two things.** In `j902.jsonl`, `q` is the tercile object. In `legs902.jsonl`, `q` is the rated probability and the tercile object is `t`.
- **Leg classes overlap.** f85 and f90 pick the same rung on 669 back-games, and c90 and c95 on 904. Pooling classes double-counts legs (the CLA-895 `YES_star` trap); test each class on its own.
- **`nxeb` with no history equals the league prior exactly**, which falls in the middle tercile. First-game backs are "mid" by construction. History starts in 2020, so the 0.25 weight reaches back no further.
- **`nx16` has no recency cap**: it uses the last 16 games with a carry however old they are.
- **`null < number` is true in jq.** The A3 `mvi` filters are safe only because rows are pre-filtered on `tlm != null`, and `tlm` cannot exist without `mvi`.
- Checked and clean: every one of the 5,182 ladders is monotone in the rung, so "largest index with `p ≥ T`" is the tightest qualifying rung; no A6 game pairs two backs from the same team (9 team-games have tied lead backs and drop out with the 24 games that do not have exactly two rows).
- Runner: `python3 -c` needed approval; `date; python3 …; ls …` in one call was refused as multiple operations; `jq -f` is refused, so the two `.jq` stage files must be pasted inline.
