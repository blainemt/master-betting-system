# CLA-607 scripts: drives/paint touches × live, sharp-market and injury news

Report: `../cla-607_live_and_sharp_market_integration_drives_and_paint_touches.md`. Research only.

All programs below ran as inline one-line `jq`, using absolute paths (`R=/workspace/master-betting/research/claude_architect/reports`; type the path out, because shell variables are refused in the runner).

- `python3` is refused, so `cla607_drive_live_gate.py` was **not executed**.
- No SQLite database was opened.
- No outcome for a game on or after 2026-12-26 was used.

## Inputs reused

| Input | Source |
|---|---|
| Tracker quotes | CLA-114 `ft.jsonl` |
| ESPN status events | CLA-114 `ev.jsonl` |
| Legs with as-of drive/paint features | CLA-233 `legs233.jsonl` |
| Per-game box counts | CLA-233 `stage_a_pg.jsonl` |
| DraftKings open/close | CLA-113 `games_nba.jsonl` |
| Home team map | CLA-602 `gm.jsonl` |
| Play-by-play | `data/raw/nba_v2/summary/*.json` |

## Files

| File | Rows | Notes |
|---|---:|---|
| `mv607.jsonl` | 11,238 | Per NBA non-rebound contract and side: `ml`, `al`, `wl`, `tl`, `me`, `te`, `pmn`, `inj` |
| `j607.jsonl` | 9,466 | `mv607` × `legs233` on ticker + side |
| `j607b.jsonl` | 9,466 | Plus teammate and opponent absences: `nout`, `vdrv`, `vpfa`, `vpts`, `tm_pre_q`, `nopp`, `oreb`, `odrv`, `op_pre_q` |
| `j607c.jsonl` | 8,551 | Width ≤ 5c, plus `dt3`, `hh`, `mk2`, `ohi`, `vhi` |
| `half607.jsonl` | 7,578 | Per player-game half splits `h: {p1, p2, a1, a2, d1, d2, pa1, pa2, f1, f2, tr1}`, plus box `min`, `pts`, `ast`, `pfb` |
| `ht607.jsonl` | 4,670 | Halftime leg panel (points and assists legs × `half607`) |
| `res_a1_steam_by_drive.json` | | Report §3.1 |
| `res_b1_news_cells.json` | | Report §3.3, leg cells |
| `res_b2_mechanism.json` | | Report §3.3, teammate box mechanism |
| `res_b4_opp_mechanism.json` | | Report §3.3, opponent box mechanism |
| `res_c1_halftime_fit.json` | | Report §4.1 |
| `res_c2_halftime_eval.json` | | Report §4.2 |
| `res_d1_dk_moves.json` | | Report §3.2 |
| `res_e1_staleness.json` | | Report §0 and §5 G0/G1 |

The §3.4 split and walk-forward outputs were printed to the console, not saved. The programs are below, so re-run them to regenerate.

## Programs (as run)

P1 `mv607`:
```
jq -c 'select(.s == "nba" and .m != "player_rebounds" and .t < .tip)' $R/CLA-114_scripts/ft.jsonl | jq -s -c 'group_by(.tk + .sd) | map(sort_by(.t)) | map({tk: .[0].tk, g: .[0].g, m: .[0].m, pl: .[0].pl, tm: .[0].tm, k: .[0].thr, sd: .[0].sd, tip: .[0].tip, nq: length, ml: ((.[-1].a + .[-1].b) / 2), al: .[-1].a, wl: (.[-1].a - .[-1].b), tl: ((.[0].tip - .[-1].t) / 60 | floor), inj: .[-1].inj, pmn: .[-1].pmn, cpl: .[-1].cp, mpl: .[-1].mp, e: (map(select(.t >= .tip - 21600)) | .[0]), pmn0: .[0].pmn} | . + {me: (if .e then ((.e.a + .e.b) / 2) else null end), te: (if .e then ((.tip - .e.t) / 60 | floor) else null end), pmne: (if .e then .e.pmn else null end)} | del(.e)) | .[]' > $R/CLA-607_scripts/mv607.jsonl
```

P2 `half607`. This is a pass over the summaries; it runs in under a minute in the background.
- Points come from `scoringPlay` / `scoreValue` credited to `participants[0]`.
- Assists go to `participants[1]` on non-free-throw scoring plays.
- Drives are shooting plays whose type contains "Driving".
- Lane attempts are 2PA with 17 ≤ x ≤ 33 and −6 ≤ y ≤ 14.
- Fouls are types containing "Foul", excluding Technical and Flagrant, credited to `participants[0]`.
- Halves: periods 1–2 are the first half; period 3 and later, including overtime, are the second.
```
cat /workspace/master-betting/data/raw/nba_v2/summary/*.json | jq -c '. as $s | ($s.header.id) as $g | ($s.header.competitions[0]) as $cmp | select(($cmp.status.type.completed // false) == true) | ($cmp.date) as $dt | ($cmp.competitors | reduce .[] as $x ({}; .[$x.team.id] = $x.team.abbreviation)) as $AB | def z: {p1: 0, p2: 0, d1: 0, d2: 0, pa1: 0, pa2: 0, a1: 0, a2: 0, f1: 0, f2: 0, tr1: 0}; (reduce ($s.plays // [])[] as $e ({}; ($e.period.number // 0) as $q | (if $q <= 2 then "1" else "2" end) as $h | ($e.type.text // "") as $tt | ($e.participants[0].athlete.id // null) as $id | if $id == null then . else (if ($e.scoringPlay == true) then .[$id] = ((.[$id] // z) | .["p" + $h] += ($e.scoreValue // 0)) else . end) | (if ($e.scoringPlay == true and ($e.participants[1].athlete.id // null) != null and ($tt | test("Free Throw") | not)) then ($e.participants[1].athlete.id) as $a | .[$a] = ((.[$a] // z) | .["a" + $h] += 1) else . end) | (if ($e.shootingPlay == true and ($tt | test("Free Throw") | not) and ($tt | test("Driving"))) then .[$id] = ((.[$id] // z) | .["d" + $h] += 1) else . end) | (if ($e.shootingPlay == true and ($tt | test("Free Throw") | not) and ($e.pointsAttempted != 3) and (($e.coordinate.x // -99) >= 17) and (($e.coordinate.x // -99) <= 33) and (($e.coordinate.y // -99) >= -6) and (($e.coordinate.y // -99) <= 14)) then .[$id] = ((.[$id] // z) | .["pa" + $h] += 1) else . end) | (if (($tt | test("Foul")) and ($tt | test("Technical|Flagrant") | not)) then .[$id] = ((.[$id] // z) | .["f" + $h] += 1) else . end) | (if ($h == "1" and ($tt | test("Free Throw - 1 of"))) then .[$id] = ((.[$id] // z) | .tr1 += 1) else . end) end)) as $C | ($s.boxscore.players // [])[] | . as $tb | ($tb.team.abbreviation) as $t | ($tb.statistics[0]) as $st | ($st.keys | index("minutes")) as $im | ($st.keys | index("points")) as $ip | ($st.keys | index("assists")) as $ia | ($st.keys | index("fouls")) as $if | $st.athletes[] | select((.stats | length) > 0) | (.stats[$im] | tonumber? // 0) as $min | select($min > 0) | {g: $g, dt: $dt, id: .athlete.id, nm: .athlete.displayName, t: $t, min: $min, pts: (.stats[$ip] | tonumber? // 0), ast: (.stats[$ia] | tonumber? // 0), pfb: (if $if then (.stats[$if] | tonumber? // 0) else null end), h: ($C[.athlete.id] // z)}' > $R/CLA-607_scripts/half607.jsonl
```
Validation: the point split matches the box on 7,576 of 7,578 player-games, assists on 7,545 and fouls on 6,508.

P3 `j607`:
```
cat $R/CLA-607_scripts/mv607.jsonl $R/CLA-233_scripts/legs233.jsonl | jq -c -n 'reduce inputs as $r ({M: {}, L: []}; if ($r | has("nq")) then .M[$r.tk + "|" + $r.sd] = $r else .L += [$r] end) | . as $S | $S.L[] | . as $l | ($S.M[$l.tk + "|" + $l.side]) as $m | select($m != null and $l.f != null) | $l + {ml: $m.ml, al: $m.al, wl: $m.wl, tl: $m.tl, me: $m.me, te: $m.te, inj: $m.inj, pmn: $m.pmn, pmne: $m.pmne, tip: $m.tip, nq: $m.nq}' > $R/CLA-607_scripts/j607.jsonl
```

P4 `j607b`. An Out is kept when its stamp is before tip and the player's realised minutes are 0. Prior means use stage A games with slate before the tip date minus 10 h.
```
cat $R/CLA-114_scripts/ev.jsonl $R/CLA-233_scripts/stage_a_pg.jsonl $R/CLA-607_scripts/j607.jsonl | jq -c -n 'reduce inputs as $r ({O: [], H: {}, L: []}; if ($r | has("tseen")) then (if (($r.to // "") | startswith("Out")) and $r.min == 0 and $r.d < $r.tip then .O += [$r] else . end) elif ($r | has("c")) then .H[$r.id] += [{s: $r.slate, drv: $r.c.drv, pfa: $r.c.pfa, reb: $r.reb, pts: $r.pts, min: $r.min}] else .L += [$r] end) | . as $S | ($S.O | group_by(.id + "_" + .g) | map(min_by(.d)) | map(. as $o | (($o.tip - 36000) | todate | .[0:10]) as $sl | (($S.H[$o.id] // []) | map(select(.s < $sl))) as $pr | ($pr | length) as $n | $o + {prn: $n, pdrv: (if $n > 0 then ($pr | map(.drv) | add / $n) else 0 end), ppfa: (if $n > 0 then ($pr | map(.pfa) | add / $n) else 0 end), preb: (if $n > 0 then ($pr | map(.reb) | add / $n) else 0 end), ppts: (if $n > 0 then ($pr | map(.pts) | add / $n) else 0 end)}) | reduce .[] as $o ({}; .[$o.g + "_" + $o.t] += [$o])) as $OG | $S.L[] | . as $l | (($OG[$l.g + "_" + $l.t] // []) | map(select(.id != $l.id and .b10 >= 20))) as $tm | (($OG[$l.g + "_" + ($l.opp // "")] // []) | map(select(.b10 >= 20))) as $op | ($l.tip - $l.tl * 60) as $tq | $l + {nout: ($tm | length), vdrv: ($tm | map(.pdrv) | add // 0), vpfa: ($tm | map(.ppfa) | add // 0), vpts: ($tm | map(.ppts) | add // 0), tm_pre_q: ($tm | map(select(.d < $tq)) | length), nopp: ($op | length), oreb: ($op | map(.preb) | add // 0), odrv: ($op | map(.pdrv) | add // 0), op_pre_q: ($op | map(select(.d < $tq)) | length)}' > $R/CLA-607_scripts/j607b.jsonl
```

P5 `j607c` (row prep):
```
jq -c 'select(.wl <= 0.05) | . + {dt3: (if .f.drive36 < 2.1368 then "lo" elif .f.drive36 < 3.4643 then "mid" else "hi" end), hh: (if .sd > "2026-12-14" then "B" else "A" end), mk2: (.mk | sub("player_"; "")), ohi: (.nopp > 0 and .oreb >= 8), vhi: (.nout > 0 and .vdrv >= 4)}' $R/CLA-607_scripts/j607b.jsonl > $R/CLA-607_scripts/j607c.jsonl
```

These helpers are shared by every cell program. They give the game-clustered SE of the residual against the last mid:
```
def cse(f): (map(f) | add / length) as $m | (group_by(.g) | map(map(f - $m) | add) | map(. * .) | add | sqrt) / length; def st: {n: length, gm: (map(.g)|unique|length), hit: (map(.hit)|add/length*1000|round/10), ml: (map(.ml)|add/length*1000|round/10), rl: (map(.hit - .ml)|add/length*1000|round/10), se: (cse(.hit - .ml)*1000|round/10)};
```

A1 steam cells (on `j607.jsonl`). The tercile cuts are computed from the leg drive36 distribution: c1 = 2.1368, c2 = 3.4643.
```
(map(.f.drive36) | sort) as $D | ($D[(($D|length)/3|floor)]) as $c1 | ($D[(($D|length)*2/3|floor)]) as $c2 | map(select(.me != null and .wl <= 0.05)) | map(. + {dt3: ..., b: (if (.ml - .me) <= -0.02 then "dn2" elif (.ml - .me) >= 0.02 then "up2" else "flat" end), mk2: ...}) | {c1, c2, all: st, cells: (group_by(.mk2 + "_" + .side) | map({k, all: st, by_move: (group_by(.b) | map({b} + st + {by_dt: (group_by(.dt3) | map({d, n, rl, se}))}))}))}
```

B1 news cells (on `j607b.jsonl`, width ≤ 5c, threes excluded). The buckets are:
- `vb`: v0 = no teammate out; vlo = vacated drives under 4; vhi = 4 or more.
- `ob`: o0 = no opponent out; olo = opponent rebounds out under 8; ohi = 8 or more.

Each bucket reports `st` for all legs and for `dt3 == "hi"`.

B2 and B4 box mechanism (inputs `ev.jsonl` + `stage_a_pg.jsonl`):
- Keep player-games with slate ≥ 2026-11-15, at least 8 prior games (last 20 used), and prior mean minutes ≥ 20.
- Report the realised minus prior mean for drives, minutes, points and assists, bucketed by the vacated-drive sum (teammates) or the absent-rebound sum (opponents, `$x.opp`).
- These are the same programs as P4 with the per-player-game body shown in the report.

B3 walk-forward (on `j607c.jsonl`):
```
def wf(flag): map(. + {fl: flag}) | (map(select(.hh == "A" and .fl))) as $tr | ($tr | map(.hit - .ml) | add / length) as $raw | ($raw * ($tr|length) / (($tr|length) + 100)) as $sh | map(select(.hh == "B")) | map(. + {p2: (if .fl then ([0.995, (.ml + $sh)] | min) else .ml end)}) | map(. + {gain: (pow(.hit - .ml; 2) - pow(.hit - .p2; 2))}) | (group_by(.g) | map(map(.gain) | add)) as $gs | ($gs | add / length) as $mg | ($gs | map(pow(. - $mg; 2)) | add / (length - 1) | sqrt) as $sd | {ntr, raw, shift, nte, te_games, brier_mid, brier_new, t: ($mg / ($sd / ($gs|length|sqrt)))};
```
It was applied to:
- assists YES with `.ohi`;
- assists NO with `.vhi`;
- assists YES with `.vhi`;
- points YES with `.ohi and .dt3 == "hi"`;
- assists YES with `.me != null and (.ml - .me) <= -0.02`.

C0 `ht607`:
```
cat $R/CLA-607_scripts/half607.jsonl $R/CLA-607_scripts/j607c.jsonl | jq -c -n 'reduce inputs as $r ({H: {}, L: []}; if ($r | has("h")) and ($r | has("pfb")) then .H[$r.g + "_" + $r.id] = $r else (if $r.mk2 != "threes" then .L += [$r] else . end) end) | . as $S | $S.L[] | . as $l | ($S.H[$l.g + "_" + ($l.id // "")]) as $h | select($h != null) | {g: $l.g, id: $l.id, nm: $l.nm, sd: $l.sd, hh: $l.hh, mk2: $l.mk2, side: $l.side, k: $l.k, hit: $l.hit, ml: $l.ml, mean: $l.mean, fpm: $l.fpm, drive36: $l.f.drive36, dt3: $l.dt3, pts: $h.pts, ast: $h.ast, min: $h.min, p1: $h.h.p1, p2: $h.h.p2, a1: $h.h.a1, a2: $h.h.a2, d1: $h.h.d1, d2: $h.h.d2, pa1: $h.h.pa1, f1: $h.h.f1, tr1: $h.h.tr1}' > $R/CLA-607_scripts/ht607.jsonl
```
Checked semantics: YES hit iff stat ≥ k, and NO hit iff stat < k, on every row. `mean` is the leg's own stat forecast.

C1 halftime OLS:
- Run per market on `unique_by(.g + .id)` rows, separately for A, B and pooled.
- `y = s2 − 0.5·mean·fa`, `x1 = s1 − 0.5·mean`, `x2 = d1 − 0.5·drive36·fpm/36`, with `fa = 0.8` if `f1 ≥ 3`.
- Solved by two-regressor Frisch–Waugh on centred data; SE(b2) = sqrt(σ̂² · Saa / det).

C2 halftime evaluation:
- Coefficients from window A, hard-coded:
  - points: int1 0.071, b1-only 0.126; int2 0.061, b1 0.110, b2 0.204;
  - assists: int1 −0.027, b1-only 0.0736; int2 −0.038, b1 0.0818, b2 0.116.
- φ: points 2.9, assists 1.22.
- `p_yes = 1 − Φ((need − 0.5 − μ₂)/sqrt(φ μ₂))`, with need = k − s1 and Φ from Abramowitz–Stegun 26.2.17.
- Scored on legs live at half (s1 < k), grouped by `hh`.

D1 DK moves:
```
cat $R/CLA-602_scripts/gm.jsonl $R/CLA-113_scripts/games_nba.jsonl $R/CLA-607_scripts/j607c.jsonl | jq -s -c '...'
```
- Home team = text after `@` in `gm`.
- `dtot = tc − to`.
- `dsp` = the player team's spread close minus open, with the sign flipped for the away team (negative = became a bigger favourite).

E1 staleness (on `j607c.jsonl`):
- `stale_tm`: `nout > 0 and tm_pre_q < nout`.
- Age buckets on `tl`: ≤ 30, ≤ 120, ≤ 360 and > 360 minutes.

## Traps met

- The first version of the B3 split program failed to compile with "unexpected ':'" and INVALID_CHARACTER (cause not isolated). Writing a row-prep file (`j607c`) and running small programs fixed it.
- The `half607` foul count is approximate (86% box match), so do not use it as a hard foul-trouble gate.
- `tl` is the age of the tracker's *last* quote before tip. The tracker stops quoting players with news, so long ages are partly a selected sample.
