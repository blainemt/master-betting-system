# CLA-157 helper files

Built 2026-12-27 PT with single-line inline `jq`. Python and DuckDB are refused in the research runner, so no parquet file was read and the Python prototype here was **not executed**. No database was opened, no production file was edited, no network call was made. `R/` stands for `research/claude_architect/reports/`, `S/` for `R/CLA-157_scripts/`.

## Files

| File | Rows | Built from | Content |
|---|---:|---|---|
| `zs_games.jsonl` | 600 | `research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json` | One row per 2026-27 NHL game (Sep 29 to Dec 22). `T` holds faceoff counts seen from the home side: `eO`/`eD`/`eN` at 5-on-5 (`situationCode` 1551), `xO`/`xD`/`xN` at any other strength. `P` holds one entry per skater who appeared in an event: `f5O`/`f5D`/`f5N` faceoffs taken at 5-on-5 by zone (own side), `fx*` the same at other strengths, and `5O0`, `5O1`, `5O2` (and `D`, `N`, and the `x` prefix for other strengths) = faceoffs after which the skater first appeared in an event within 0–10 s, 11–20 s, 21–40 s. Shootouts are dropped |
| `mp_all.jsonl` | 7,234 | `research/freebuff_runs/ext007_work/cache/moneypuck_skaters_{2023,2024,2025,2026}.csv` | MoneyPuck rows for situations `all` and `5on5`: `p`, `se` season start year, `pos`, `gp`, `toi` seconds, `sh` shifts, `s` shots on goal, `att`, `pts`, `g`, `oz`/`dz`/`nz`/`fly` shift starts, `cf`/`ca` on-ice attempts. The 2026 file is a snapshot written Dec 24 (most games played by any skater: 40) |
| `zs_feat.jsonl` | 21,600 | `zs_games.jsonl`, `mp_all.jsonl`, `R/CLA-150_scripts/hm.jsonl` | One row per skater-game with strictly prior-date sums. `z`: skater 5-on-5 counts (`o`, `dd`, `n` within 40 s; `o2`, `d2` within 20 s; `xo`, `xd` other strengths; `fo`, `fd` faceoffs taken). `pr`: prior-season MoneyPuck `[oz, dz, nz, gp]` for `all` and `5on5`. `t`/`ot`: team and opponent 5-on-5 faceoff sums (`o`, `dd`, `n`, `g` games, `xo`, `xd`). `R`/`RT`: this game's realised skater and team counts (never a feature) |
| `zs_idx.jsonl` | 21,600 | `zs_feat.jsonl` | The index. `pg` position group, `g` prior games, `n` = O + D, `rt` twin share minus the as-of position mean, `rp` prior-season share minus the position mean (null under 40 starts), `i30`/`i60`/`i120` the index at shrinkage 30, 60, 120, `ia` the all-strength version (shrinkage 60), `fo` centre faceoff share (needs 30 end-zone draws), `toz`/`ooz` team and opponent 5-on-5 offensive-zone faceoff share (needs 5 games), `tez`/`oez` end-zone faceoffs per game, `R`, `RT` |
| `legs157.jsonl` | 113,535 | `zs_idx.jsonl`, `R/CLA-150_scripts/legs150.jsonl` | Production rung legs (shots 1+ to 6+, points 1+ to 3+) with `py`, `y`, and the index fields `zi` (i30), `za`, `zn`, `zp`, `zt`, `zf` |
| `pl157.jsonl` | 12,861 | `zs_idx.jsonl`, `R/CLA-150_scripts/pl150.jsonl` | Player-games with production means `sm`, `pm`, outcomes `s`, `pts` and the index fields |
| `kl157.jsonl` | 2,136 | `pl157.jsonl`, `R/CLA-150_scripts/kl150.jsonl` | Graded real Kalshi `KXNHLPTS` legs (Dec 3 to 21) with ask, bid, `cp`, result `w`, the index and its tercile `zb` (cuts −0.0332 / +0.0574 learned on player-games before Dec 3) |
| `dab157.jsonl` | 451 | `pl157.jsonl`, `R/CLA-088_scripts/legs_u.jsonl` | Real Dabble NHL legs with the index tercile (cuts −0.0364 / +0.0538 learned before Nov 8) |
| `gm157.jsonl` | 600 | `zs_idx.jsonl`, `R/CLA-084_scripts/g_2026.jsonl` | One row per game: as-of team features, realised faceoff counts, final score, total |
| `espn_close.jsonl` | 157 | `data/raw/nhl_v2/espn/*.json` | Last pre-game DraftKings total and no-vig home moneyline per event |
| `ksp.jsonl` | 435 | `research/nhl/cos050_cos051_2026-12-22/kalshi_nhl_spread_2026_study.csv` | Game id, favourite and Kalshi moneyline mid for the favourite |
| `cla157_ozs_shadow.py` | | report section 10 | Prototype shadow builder. **Not executed.** Run `--selftest` first |

## Result files

| File | Report section |
|---|---|
| `res_V2_mp_persistence.json`, `res_V1b_twin_by_pos.json`, `res_V3_asof_validity.json` | 3 (twin validity, persistence, shrinkage choice) |
| `res_S1_season_partial.json`, `res_S2_season_oos.json` | 4 (season-level test on MoneyPuck) |
| `res_C1_count_ratio.json` | 5.1 |
| `res_L1_legs.json` | 5.2 to 5.4 (walk-forward tercile tables, both index versions) |
| `res_L2_variants.json` | 5.5, 5.6 |
| `res_L3_linear_tilt.json` | 5.7 |
| `res_K1_kalshi.json`, `res_K2_kalshi_robust.json` | 6 |
| `res_D1_dabble.json` | 7 |
| `res_G1_totals_margins.json`, `res_G2_market_control.json`, `res_G3_margin_control.json`, `res_G4_kalshi_ml_control.json` | 8 |

The first twin-validity pass (windows of 10, 20 and 40 seconds, all strengths, centre faceoffs) was printed and not saved; its numbers are in report section 3.2.

## Definitions

- Faceoff zone: the play-by-play `zoneCode` is written from the side of `eventOwnerTeamId` (the faceoff winner). For the other team `O` and `D` are swapped.
- Twin credit: after each faceoff, a skater is credited once, at the first event in which the skater is named (faceoff taker, shooter, scorer, assister, blocker, hitter, hittee, giveaway or takeaway player, penalty taker or drawer), provided the event is at most 40 seconds after the faceoff and before the next faceoff.
- Index: `n/(n+K) * rt + K/(n+K) * rp`, `K = 30`, `rp = 0` when the skater has no prior-season row.
- Position means are taken over the skaters playing on the same date, from their strictly prior-date sums (twin) or prior-season rows (prior).
- State update: a game enters skater and team sums only when the pass reaches a later date.
- Walk-forward blocks: Nov 8 to 21, Nov 22 to Dec 5, Dec 6 to 14, Dec 15 to 22. Tercile cuts and gap corrections for a block are learned on all rows dated before the block starts.
- Leg convention: `q` is the probability the leg wins (for a NO leg `1 - py`), `y` whether it won; gap = hit rate minus mean `q`.
- Date-clustered standard error of a mean: with per-date sums of deviations `a_d` from the overall mean, `se = sqrt(G / (G - 1) * sum(a_d^2)) / N`.
- Team codes: Kalshi and ESPN write `LA`, `NJ`, `SJ`, `TB` (ESPN also `UTAH`) where the league file has `LAK`, `NJD`, `SJS`, `TBL`, `UTA`.

## Build programs

Every program is one line with no apostrophes and was pasted inline (`jq -f` is refused).

### `zs_games.jsonl`

```
cat research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json | jq -c '.homeTeam.id as $hid | .homeTeam.abbrev as $h | .awayTeam.abbrev as $a | (.rosterSpots | reduce .[] as $r ({}; .[($r.playerId|tostring)] = (if $r.teamId == $hid then "h" else "a" end))) as $side | (.rosterSpots | reduce .[] as $r ({}; .[($r.playerId|tostring)] = $r.positionCode)) as $pos | def flip: if . == "O" then "D" elif . == "D" then "O" else . end; def tm: ((.periodDescriptor.number - 1) * 1200) + (.timeInPeriod | split(":") | (.[0]|tonumber) * 60 + (.[1]|tonumber)); [.plays[] | select(.periodDescriptor.periodType != "SO") | select(.details != null) | {k: .typeDescKey, t: tm, c: (.situationCode // "1551"), o: (if .details.eventOwnerTeamId == $hid then "h" else "a" end), z: (.details.zoneCode // "N"), ps: ([.details | (.winningPlayerId, .losingPlayerId, .shootingPlayerId, .scoringPlayerId, .assist1PlayerId, .assist2PlayerId, .blockingPlayerId, .hittingPlayerId, .hitteePlayerId, .playerId, .committedByPlayerId, .drawnByPlayerId)] | map(select(. != null) | tostring))}] as $E | (reduce $E[] as $e ({cur: null, seen: {}, P: {}, T: {}}; (if $e.k == "faceoff" then ((if $e.o == "h" then $e.z else ($e.z|flip) end) as $zh | .cur = {t: $e.t, zh: $zh, v: ($e.c == "1551")} | .seen = {} | .T[(if $e.c == "1551" then "e" else "x" end) + $zh] += 1 | reduce $e.ps[] as $pid (.; ($side[$pid]) as $sd | if $sd then (if $sd == "h" then $zh else ($zh|flip) end) as $z | .P[$pid]["f" + (if $e.c == "1551" then "5" else "x" end) + $z] += 1 else . end)) else . end) | if .cur != null then (($e.t - .cur.t) as $dt | if $dt <= 10 then 0 elif $dt <= 20 then 1 elif $dt <= 40 then 2 else 3 end) as $b | if $b < 3 then .cur as $c | reduce $e.ps[] as $pid (.; if (.seen[$pid] // false) then . else ($side[$pid]) as $sd | if $sd then (if $sd == "h" then $c.zh else ($c.zh|flip) end) as $z | .seen[$pid] = true | .P[$pid][(if $c.v then "5" else "x" end) + $z + ($b|tostring)] += 1 else . end end) else . end else . end)) as $S | {id, d: .gameDate, h: $h, a: $a, hg: .homeTeam.score, ag: .awayTeam.score, T: $S.T, P: ($S.P | to_entries | map({p: (.key|tonumber), sd: $side[.key], pos: $pos[.key]} + .value) | map(select(.pos != "G")))}' > S/zs_games.jsonl
```

### `zs_feat.jsonl`

```
cat S/mp_all.jsonl S/zs_games.jsonl R/CLA-150_scripts/hm.jsonl | jq -c -n '(reduce inputs as $r ({mp: {}, G: [], hm: {}}; if $r.se then (if $r.se == 2025 then .mp[($r.p|tostring)][$r.sit] = [$r.oz, $r.dz, $r.nz, $r.gp] else . end) elif $r.P then .G += [$r] else .hm[($r.id|tostring)] += [$r] end)) as $S | def v($o; $k): ($o[$k] // 0); def pc($q): {o: (v($q;"5O0") + v($q;"5O1") + v($q;"5O2")), dd: (v($q;"5D0") + v($q;"5D1") + v($q;"5D2")), n: (v($q;"5N0") + v($q;"5N1") + v($q;"5N2")), o2: (v($q;"5O0") + v($q;"5O1")), d2: (v($q;"5D0") + v($q;"5D1")), xo: (v($q;"xO0") + v($q;"xO1") + v($q;"xO2")), xd: (v($q;"xD0") + v($q;"xD1") + v($q;"xD2")), fo: v($q;"f5O"), fd: v($q;"f5D")}; def addc($a; $b): if $a == null then $b else ($a | .o += $b.o | .dd += $b.dd | .n += $b.n | .o2 += $b.o2 | .d2 += $b.d2 | .xo += $b.xo | .xd += $b.xd | .fo += $b.fo | .fd += $b.fd) end; foreach ($S.G | group_by(.d))[] as $day ({st: {pl: {}, tm: {}, gp: {}}, prev: null}; .prev = .st | .st = (reduce $day[] as $g (.st; (reduce $g.P[] as $q (.; .pl[($q.p|tostring)] = addc(.pl[($q.p|tostring)]; pc($q)))) | (reduce ($S.hm[($g.id|tostring)] // [])[] as $h (.; .gp[($h.p|tostring)] += 1)) | .tm[$g.h] = ((.tm[$g.h] // {o:0,dd:0,n:0,g:0,xo:0,xd:0}) | .o += v($g.T;"eO") | .dd += v($g.T;"eD") | .n += v($g.T;"eN") | .g += 1 | .xo += v($g.T;"xO") | .xd += v($g.T;"xD")) | .tm[$g.a] = ((.tm[$g.a] // {o:0,dd:0,n:0,g:0,xo:0,xd:0}) | .o += v($g.T;"eD") | .dd += v($g.T;"eO") | .n += v($g.T;"eN") | .g += 1 | .xo += v($g.T;"xD") | .xd += v($g.T;"xO")))); .prev as $P | $day[] as $g | ($g.P | reduce .[] as $q ({}; .[($q.p|tostring)] = $q)) as $GP | ($S.hm[($g.id|tostring)] // [])[] as $h | ($h.p|tostring) as $k | {id: $g.id, d: $g.d, p: $h.p, T: $h.T, O: $h.O, hm: $h.hm, pos: ($GP[$k].pos // null), g: ($P.gp[$k] // 0), z: $P.pl[$k], pr: $S.mp[$k], t: $P.tm[$h.T], ot: $P.tm[$h.O], R: (if $GP[$k] then pc($GP[$k]) else null end), RT: (if $h.hm == 1 then [v($g.T;"eO"), v($g.T;"eD"), v($g.T;"eN")] else [v($g.T;"eD"), v($g.T;"eO"), v($g.T;"eN")] end)})' > S/zs_feat.jsonl
```

### `zs_idx.jsonl`

```
jq -s -c '(reduce .[] as $r ({}; if $r.pos != null then .[($r.p|tostring)] = (if $r.pos == "D" then "D" else "F" end) else . end)) as $POS | group_by(.d) | map((map(. + {pg: ($POS[(.p|tostring)] // "F")})) as $rows | ($rows | group_by(.pg) | map({key: .[0].pg, value: {mt: ((map(.z.o // 0)|add) as $o | (map(.z.dd // 0)|add) as $dd | if $o + $dd > 0 then $o/($o+$dd) else 0.5 end), mta: ((map((.z.o // 0) + (.z.xo // 0))|add) as $o | (map((.z.dd // 0) + (.z.xd // 0))|add) as $dd | if $o + $dd > 0 then $o/($o+$dd) else 0.5 end), mp: (map(select(.pr["5on5"] != null) | .pr["5on5"]) | (map(.[0])|add) as $o | (map(.[1])|add) as $dd | $o/($o+$dd)), mpa: (map(select(.pr.all != null) | .pr.all) | (map(.[0])|add) as $o | (map(.[1])|add) as $dd | $o/($o+$dd))}}) | from_entries) as $M | $rows[] | ($M[.pg]) as $m | ((.z.o // 0) + (.z.dd // 0)) as $n | (if $n > 0 then (.z.o / $n) - $m.mt else 0 end) as $rt | (if .pr["5on5"] != null and (.pr["5on5"][0] + .pr["5on5"][1]) >= 40 then (.pr["5on5"][0] / (.pr["5on5"][0] + .pr["5on5"][1])) - $m.mp else null end) as $rp | ($n + (.z.xo // 0) + (.z.xd // 0)) as $na | (if $na > 0 then ((.z.o + .z.xo) / $na) - $m.mta else 0 end) as $rta | (if .pr.all != null and (.pr.all[0] + .pr.all[1]) >= 40 then (.pr.all[0] / (.pr.all[0] + .pr.all[1])) - $m.mpa else null end) as $rpa | def mix($K): ($n/($n+$K)) * $rt + ($K/($n+$K)) * ($rp // 0); def r4: (. * 10000 | round) / 10000; {id, d, p, T, O, hm, pg, g, n: $n, rt: ($rt|r4), rp: (if $rp == null then null else ($rp|r4) end), i30: (mix(30)|r4), i60: (mix(60)|r4), i120: (mix(120)|r4), ia: ((($na/($na+60)) * $rta + (60/($na+60)) * ($rpa // 0))|r4), fo: (if .z != null and (.z.fo + .z.fd) >= 30 then ((.z.fo / (.z.fo + .z.fd))|r4) else null end), toz: (if .t != null and .t.g >= 5 then ((.t.o/(.t.o+.t.dd))|r4) else null end), ooz: (if .ot != null and .ot.g >= 5 then ((.ot.o/(.ot.o+.ot.dd))|r4) else null end), tez: (if .t != null and .t.g >= 5 then (((.t.o+.t.dd)/.t.g)|r4) else null end), oez: (if .ot != null and .ot.g >= 5 then (((.ot.o+.ot.dd)/.ot.g)|r4) else null end), R: (if .R != null then [.R.o, .R.dd] else null end), RT}) | .[]' S/zs_feat.jsonl > S/zs_idx.jsonl
```

### Shared analysis functions

```
def terc($c): if . < $c[0] then 0 elif . < $c[1] then 1 else 2 end;
def clip: if . < 0.001 then 0.001 elif . > 0.999 then 0.999 else . end;
def cs(f): length as $n | if $n == 0 then [null, null] else ((map(f) | add) / $n) as $m | (group_by(.d) | map((map(f) | add) - length * $m)) as $dd | ($dd | length) as $C | [$m, (if $C > 1 then ((($dd | map(. * .) | add) * $C / ($C - 1) | sqrt) / $n) else null end)] end;
def wf($rows; f): [ (["2026-11-08","2026-11-21"],["2026-11-22","2026-12-05"],["2026-12-06","2026-12-14"],["2026-12-15","2026-12-22"]) as $B | ($rows | map(select(.d < $B[0]))) as $tr | ($rows | map(select(.d >= $B[0] and .d <= $B[1]))) as $te | select(($tr|length) >= 60 and ($te|length) > 0) | ($tr | map(f) | sort) as $q | ($q|length) as $n | [$q[($n/3|floor)], $q[(2*$n/3|floor)]] as $c | (($tr | map(.y - .q) | add) / $n) as $g0 | ([0,1,2] | map(. as $b | ($tr | map(select((f|terc($c)) == $b))) as $x | if ($x|length) >= 20 then (($x | map(.y - .q) | add) / ($x|length)) else $g0 end)) as $gt | $te[] | (f|terc($c)) as $b | . + {b: $b, blk: $B[0], a1: ((.q + $g0)|clip), a2: ((.q + $gt[$b])|clip)} ];
def pick(sel; $mode): group_by([.id, .p]) | map(map(select(sel)) | select(length > 0) | (if $mode == "max" then max_by(.k) else min_by(.k) end));
```

Leg regions (one leg per player-game): shots floor = highest rung with `py >= 0.90`; shots or points ceiling (a NO leg) = lowest rung with `py <= 0.10`; right tail = lowest rung with `0.03 <= py <= 0.25`; star points floor = points 1+ with `py >= 0.55`.

The continuous tilt of section 5.7 replaces the tercile correction with `a3 = clip(q + g0 + c * (f - mean_f))`, where `g0`, `c` and `mean_f` come from an ordinary least-squares fit of `y - q` on the index over the training rows.
