# CLA-540 scripts: cross-sport transfer of velocity and spin decline (MLB-05)

Every number in the CLA-540 report came from single-line `jq` programs run from the repository root (Dec 28, 2026, 01:24–01:50 PT).
No Python was run. No SQLite database was opened. Nothing dated Dec 27, 2026 or later was used: the NFL rows drop 2026 week 16 and later, the NCAAB box extract filters `date < 2026-12-27`, and the NBA and NHL extracts end on Dec 25 and Dec 26.

## Files

| File | Rows | What it is |
|---|---|---|
| `nba_feat.jsonl` | 3,965 | NBA 2026-27 player-games (from `CLA-067_scripts/pg.jsonl`, games Oct 20 to Dec 25) that have 8 or more earlier games. As-of features: `rR`/`rB` = (rim attempts + FTA) per 36 over the last 3 games / the 10 games before those; `dR`/`dB` = the same for drives; `mR`/`mB` = minutes; `pL`/`mL`/`rbL` = last-10 means of points, minutes and rebounds; `ppm` = last-10 points per minute. The outcome columns are that game's box line. |
| `nba_legs.jsonl` | 10,313 | Kalshi NBA leg panel (`CLA-053_scripts/nba_panel_box.jsonl`, Dec 3–25), joined on `gid` + a letters-only lowercase name. `mp` = mid, `hit` = side result, `d` = `rR − rB`, `dd` = `dR − dB`. |
| `nhl_feat.jsonl` | 15,472 | NHL 2026-27 skater-games (from `CLA-068_scripts/games.jsonl`) with 8 or more earlier games. `aR`/`aB` = shot attempts (SOG + missed + blocked) per game over the last 3 / the 10 before those; `sR`/`sB` = SOG. |
| `nhl_join.jsonl` | 11,889 | `nhl_feat` joined to the production v3 SOG pmf (`CLA-068_scripts/joined.jsonl`: `sm` = mean, `sp` = pmf, `so` = realized SOG). |
| `nfl_feat.jsonl` | 11,440 | NFL regular-season player-games 2020 to 2026 week 15 (from `CLA-066_scripts/pg.jsonl`), within a season, row index 6 or later. QB: `nu/de` = air yards per attempt (games with 15+ attempts), output = passing yards, volume = attempts. RB: yards per carry (5+ carries), output = rushing yards, volume = carries. WR/TE: air yards per target (2+ targets), output = receiving yards, volume = targets. `xR`/`xB` = last 3 / the 8 before those; `oL`/`vL`/`eL` = last-8 output mean, volume mean and output per unit of volume. |
| `ncaab_pg540.jsonl` | 61,123 | NCAAB 2026-27 player boxes from `data/cbb/summaries/*.json` (date before Dec 27): min, pts, fga, 3pa, fta, reb. Same filter as CLA-509's `ncaab_pg.jsonl` (identical row count). |
| `ncaab_feat540.jsonl` | 17,291 | NCAAB player-games with 8 or more earlier games. `rR`/`rB` = (2PA + FTA) per 40 over the last 3 / the 10 before those; `x` = that game's value; `pL`/`mL`/`ppm` as for the NBA. |

## Shared helper definitions (paste ahead of the program body)

```
def r3: . * 1000 | round / 1000;
def ols(f; g): (map(f) | add / length) as $mx | (map(g) | add / length) as $my | (map((f - $mx) * (g - $my)) | add) as $sxy | (map((f - $mx) * (f - $mx)) | add) as $sxx | ($sxy / $sxx) as $b | (map(((g - $my) - $b * (f - $mx)) | . * .) | add / (length - 2)) as $s2 | {n: length, b: ($b | r3), z: ($b / (($s2 / $sxx) | sqrt) | r3)};
def ols2(y; a; b): length as $n | (map(y) | add / $n) as $my | (map(a) | add / $n) as $ma | (map(b) | add / $n) as $mb | (map((a - $ma) * (a - $ma)) | add) as $saa | (map((b - $mb) * (b - $mb)) | add) as $sbb | (map((a - $ma) * (b - $mb)) | add) as $sab | (map((a - $ma) * (y - $my)) | add) as $say | (map((b - $mb) * (y - $my)) | add) as $sby | ($saa * $sbb - $sab * $sab) as $det | (($sbb * $say - $sab * $sby) / $det) as $ba | (($saa * $sby - $sab * $say) / $det) as $bb | (map((y - $my - $ba * (a - $ma) - $bb * (b - $mb)) | . * .) | add / ($n - 3)) as $s2 | {n: $n, bR: ($ba | r3), zR: ($ba / (($s2 * $sbb / $det) | sqrt) | r3), bB: ($bb | r3), shareR: ($ba / ($ba + $bb) | r3)};
def lo: ([[., 0.01] | max, 0.99] | min) as $q | (($q / (1 - $q)) | log);
def sig: 1 / (1 + ((0 - .) | exp));
def fit: . as $A | (reduce range(0; 25) as $it (0; . as $b | ($A | map((.o + $b * .x | sig) as $p | {g: (.x * (.y - $p)), h: (.x * .x * $p * (1 - $p))})) as $T | $b + (($T | map(.g) | add) / ($T | map(.h) | add)))) as $b | ($A | map((.o + $b * .x | sig) as $p | {c: .c, g: (.x * (.y - $p)), h: (.x * .x * $p * (1 - $p))})) as $T | ($T | map(.h) | add) as $H | ($T | group_by(.c) | map(map(.g) | add | . * .) | add | sqrt / $H) as $se | {n: ($A | length), b: ($b | r3), z: ($b / $se | r3)};
```

`ols` uses an iid standard error (player-games are close to independent across players; it is not clustered). `fit` is a one-parameter offset logit (`y ~ logit(price) + b·x`) by Newton steps with a sandwich standard error clustered on `.c` (slate date for Kalshi legs, season-week for NFL). In the NBA leg pass the cluster key is `.dt`; replace `.c` with `.dt` in `fit` or map `c: .dt` first.

## Feature builds (exact bodies run)

NBA:
```
jq -c -s '[.[] | select(.status == "STATUS_FINAL") | . as $G | .players[] | select(.min != null and .min > 0) | {g: $G.id, d: $G.date, p: .id, n: .n, t: .t, st: .s, min, pts, reb, ast, rim, fta, drv, tpa}] | group_by(.p) | map(sort_by(.d) | . as $A | range(8; length) as $i | ($A[($i - 3):$i]) as $R | ($A[([$i - 13, 0] | max):($i - 3)]) as $B | ($A[([$i - 10, 0] | max):$i]) as $L | $A[$i] + {nb: ($B | length), rR: (($R | map(.rim + .fta) | add) / ([($R | map(.min) | add), 1] | max) * 36), rB: (($B | map(.rim + .fta) | add) / ([($B | map(.min) | add), 1] | max) * 36), dR: (($R | map(.drv) | add) / ([($R | map(.min) | add), 1] | max) * 36), dB: (($B | map(.drv) | add) / ([($B | map(.min) | add), 1] | max) * 36), mR: ($R | map(.min) | add / length), mB: ($B | map(.min) | add / length), pL: ($L | map(.pts) | add / length), rbL: ($L | map(.reb) | add / length), mL: ($L | map(.min) | add / length), ppm: (($L | map(.pts) | add) / ([($L | map(.min) | add), 1] | max)), rpm: (($L | map(.reb) | add) / ([($L | map(.min) | add), 1] | max))}) | .[]' research/claude_architect/reports/CLA-067_scripts/pg.jsonl > research/claude_architect/reports/CLA-540_scripts/nba_feat.jsonl
```

NHL:
```
jq -c -s '[.[] | . as $G | .P[] | {g: $G.id, d: $G.d, p, n, pos, s, a: (.s + .m + .b), pts: (.g + .a)}] | group_by(.p) | map(sort_by(.d) | . as $A | range(8; length) as $i | ($A[($i - 3):$i]) as $R | ($A[([$i - 13, 0] | max):($i - 3)]) as $B | $A[$i] + {nb: ($B | length), aR: ($R | map(.a) | add / length), aB: ($B | map(.a) | add / length), sR: ($R | map(.s) | add / length), sB: ($B | map(.s) | add / length), sL: ($A[([$i - 10, 0] | max):$i] | map(.s) | add / length)}) | .[]' research/claude_architect/reports/CLA-068_scripts/games.jsonl > research/claude_architect/reports/CLA-540_scripts/nhl_feat.jsonl
```

NHL join to the production pmf:
```
cat research/claude_architect/reports/CLA-540_scripts/nhl_feat.jsonl research/claude_architect/reports/CLA-068_scripts/joined.jsonl | jq -c -n 'reduce inputs as $r ({}; if ($r | has("aR")) then .f[($r.g | tostring) + "_" + ($r.p | tostring)] = $r else .j[($r.id | tostring) + "_" + ($r.p | tostring)] = {sm: $r.sm, sp: $r.sp, so: $r.s, dg: $r.dg} end) | .f as $F | .j | to_entries | map(select($F[.key] != null) | $F[.key] + .value) | .[]' > research/claude_architect/reports/CLA-540_scripts/nhl_join.jsonl
```

NBA leg join:
```
cat research/claude_architect/reports/CLA-540_scripts/nba_feat.jsonl research/claude_architect/reports/CLA-053_scripts/nba_panel_box.jsonl | jq -c -n 'def nk: ascii_downcase | gsub("[^a-z]"; ""); reduce inputs as $r ({}; if ($r | has("rR")) then .f[$r.g + "_" + ($r.n | nk)] = $r else .l += [$r] end) | .f as $F | .l | map(select(.mp != null and .hit != null) | (.gid + "_" + (.player | nk)) as $k | select($F[$k] != null) | {market, thr, side, mp, ask, hit, dt, gid, player, cp} + ($F[$k] | {rR, rB, dR, dB, mR, mB, nb, pL, mL, ppm, d: (.rR - .rB), dd: (.dR - .dB)})) | .[]' > research/claude_architect/reports/CLA-540_scripts/nba_legs.jsonl
```

NFL (note the `$A[$i] as $c` binding: without it `.nu` indexes the group array and the run fails):
```
jq -c -s '[.[] | select(.st == "REG" and (.pos == "QB" or .pos == "WR" or .pos == "TE" or .pos == "RB")) | select((.s == 2026 and .w >= 16) | not) | (if .pos == "QB" then {nu: .pay, de: .att, out: .py, vol: .att, ok: (.att >= 15)} elif .pos == "RB" then {nu: .ry, de: .car, out: .ry, vol: .car, ok: (.car >= 5)} else {nu: .ray, de: .tgt, out: .recy, vol: .tgt, ok: (.tgt >= 2)} end) as $m | select($m.ok) | {pid, nm, pos, s, w, g, tm, opp} + $m] | group_by([.pid, .s]) | map(sort_by(.w) | . as $A | range(6; length) as $i | $A[$i] as $c | ($A[($i - 3):$i]) as $R | ($A[([$i - 11, 0] | max):($i - 3)]) as $B | ($A[([$i - 8, 0] | max):$i]) as $L | $c + {nb: ($B | length), xR: (($R | map(.nu) | add) / ([($R | map(.de) | add), 1] | max)), xB: (($B | map(.nu) | add) / ([($B | map(.de) | add), 1] | max)), oL: ($L | map(.out) | add / length), vL: ($L | map(.vol) | add / length), eL: (($L | map(.out) | add) / ([($L | map(.de) | add), 1] | max)), x: ($c.nu / ([$c.de, 1] | max))}) | .[]' research/claude_architect/reports/CLA-066_scripts/pg.jsonl > research/claude_architect/reports/CLA-540_scripts/nfl_feat.jsonl
```

NCAAB box extract (background, about 2 minutes; CLA-509's program with PTS, FG, 3PT and FT attempts added):
```
cat data/cbb/summaries/*.json | jq -c 'select((.boxscore.players|length)==2) | (.header.competitions[0].date[0:10]) as $d | select($d < "2026-12-27") | (.header.id) as $g | [.boxscore.players[] | {t:.team.id, nm:(.statistics[0].names|join(",")), a:[.statistics[0].athletes[] | select((.stats|length)==13) | {p:.athlete.id, s:.starter, min:(.stats[0]|tonumber? // 0), pts:(.stats[1]|tonumber? // 0), fga:(.stats[2]|split("-")|.[1]|tonumber? // 0), tpa:(.stats[3]|split("-")|.[1]|tonumber? // 0), fta:(.stats[4]|split("-")|.[1]|tonumber? // 0), reb:(.stats[5]|tonumber? // 0)} | select(.min > 0)]} | . + {M:([.a[].min]|add)}] as $T | select(($T|length)==2 and $T[0].M > 150 and $T[1].M > 150 and $T[0].nm=="MIN,PTS,FG,3PT,FT,REB,AST,TO,STL,BLK,OREB,DREB,PF") | range(0;2) as $i | $T[$i] as $me | $me.a[] | {g:$g, d:$d, t:$me.t, p, s, min, pts, fga, tpa, fta, reb}' > research/claude_architect/reports/CLA-540_scripts/ncaab_pg540.jsonl
```

NCAAB features:
```
jq -c -s 'group_by(.p) | map(sort_by(.d) | . as $A | range(8; length) as $i | $A[$i] as $c | ($A[($i - 3):$i]) as $R | ($A[([$i - 13, 0] | max):($i - 3)]) as $B | ($A[([$i - 10, 0] | max):$i]) as $L | $c + {nb: ($B | length), rR: (($R | map(.fga - .tpa + .fta) | add) / ([($R | map(.min) | add), 1] | max) * 40), rB: (($B | map(.fga - .tpa + .fta) | add) / ([($B | map(.min) | add), 1] | max) * 40), mR: ($R | map(.min) | add / length), mB: ($B | map(.min) | add / length), pL: ($L | map(.pts) | add / length), mL: ($L | map(.min) | add / length), ppm: (($L | map(.pts) | add) / ([($L | map(.min) | add), 1] | max)), x: (if $c.min > 0 then ($c.fga - $c.tpa + $c.fta) / $c.min * 40 else null end)}) | .[]' research/claude_architect/reports/CLA-540_scripts/ncaab_pg540.jsonl > research/claude_architect/reports/CLA-540_scripts/ncaab_feat540.jsonl
```

## Analysis passes (bodies after the helper definitions)

P1 NBA persistence and mechanism (report sections 4.1 and 5.1), on `nba_feat.jsonl`:
```
[.[] | select(.mR >= 15 and .mB >= 15) | . + {d: (.rR - .rB), dd: (.dR - .dB)}] as $A | ($A | map(select(.min >= 15))) as $P | {persist_rimfta_naive: ($P | ols(.d; ((.rim + .fta) / .min * 36) - .rB)), rimfta: ($P | ols2((.rim + .fta) / .min * 36; .rR; .rB)), drives: ($P | ols2(.drv / .min * 36; .dR; .dB)), pts_res_on_d: ($A | ols(.d; .pts - .pL)), ppm_res_on_d: ($A | ols(.d; .pts - .ppm * .min)), min_res_on_d: ($A | ols(.d; .min - .mL)), reb_res_on_d: ($A | ols(.d; .reb - .rbL)), pts_res_on_dd: ($A | ols(.dd; .pts - .pL)), min_res_on_dd: ($A | ols(.dd; .min - .mL)), stars_pts: ($A | map(select(.pL >= 20)) | ols(.d; .pts - .pL)), stars_min: ($A | map(select(.pL >= 20)) | ols(.d; .min - .mL))}
```
(The original run split this over three calls; the bodies are the same.)

P2 NBA legs (section 6.1), on `nba_legs.jsonl`: rows with `mR >= 15 and mB >= 15`, `o = mp | lo`, `y = hit`, `x = d` for YES and `−d` for NO; `fit` pooled, by market, on `mp >= 0.85`; cells `hit − mp` for YES `mp >= 0.85` with `d <= −2.8` against the rest, NO `mp >= 0.85` with `d >= 2.8`, stars `pL >= 20`, points only, and halves split at Dec 15.

P3 NBA walk-forward Brier (section 6.1): fit `b` on `dt < 2026-12-15` (5,458 legs), apply to `dt >= 2026-12-15` (4,489), per-leg Brier difference against the mid, date-clustered SE.

P4 NHL persistence and mechanism (sections 4.2 and 5.2), on `nhl_join.jsonl` with `aB >= 1.5`: `ols2(.a; .aR; .aB)`, `ols2(.s; .sR; .sB)`, `ols(.aR - .aB; .s - .sm)` overall, forwards (`pos != "D"`) and D; `ols(.aR - .aB; .pts)`.

P5 NHL production-pmf floors (section 6.2): `P(SOG >= k) = 1 − sum(sp[0:k])` for k = 1, 2, 3; cells with `pk >= 0.85`, decliners `aR − aB <= −1.3` against the rest.

P6 NHL Kalshi points legs (section 6.2): `cat nhl_feat.jsonl CLA-511_scripts/nhl_legs511.jsonl | jq -s`, a lookup from `g_p` to `aR − aB`, mid = (ask + bid) / 2, `y = w`, `x` signed by side, `fit` clustered on date, cells NO `mid >= 0.85` by decline/gain at ±1.3.

P7 NFL persistence and mechanism (sections 4.3 and 5.3), on `nfl_feat.jsonl`, grouped by position (TE folded into WR): `ols2(.x; .xR; .xB)`, `ols(.d; .out - .oL)`, `ols(.d; .vol - .vL)`, `ols(.d; .out - .eL * .vol)`; for RB by era (2020–22 against 2023–26) and season; cells at YPC change ±1.5.

P8 NFL RB against CLA-081 walk-forward rungs (section 6.3): `cat nfl_feat.jsonl CLA-081_scripts/preds.jsonl | jq -s`, a lookup from `g + pid` to `xR − xB` for RBs, expand each `kind == "p"`, `mk == "ry"` row into 7 rungs (`ks[0..6]`, `y`, model `p2`), keep `0.02 < p2 < 0.98`, `fit` clustered on `s*100 + w`; season walk-forward Brier: fit `b` on seasons before Y, score Y = 2023 to 2026.

P9 NCAAB persistence and mechanism (sections 4.4 and 5.4), on `ncaab_feat540.jsonl` with `mR >= 15 and mB >= 15`: `ols2(.x; .rR; .rB)` on games with `min >= 15`; `ols(.dl; …)` for points, points per minute and minutes; halves split at Dec 10; cells at ±5 with the 10+ point floor for `pL >= 15`. Name the change `dl`, not `d`: `d` is the date and overwriting it broke the first run.

P10 MLB comparison (section 4.5), on `CLA-259_scripts/ev.jsonl`: per pitcher sorted by date, this start's velocity = the next row's `v_last` within a season; `ols2(.vnow; .v_base + .d3; .v_base)` on rows with `d3`, `v_base` and `vnow` present.

## Traps found in this run

- A naive change-on-change persistence regression (`next − base` on `recent − base`) is biased upward because both sides share the base window's noise. NBA rim pressure reads r 0.23 (z 12.6) that way, but most of it is that shared noise. Use the two-window regression and compare the recent window's weight share with its equal-weight share `3 / (3 + nb)`.
- In jq, `. + {d: …}` silently overwrites a date field called `d`; a later `.d[0:7]` then fails with "Cannot index number with object".
- `{early: .d < "x"}` fails to compile; write `{early: (.d < "x")}`.
