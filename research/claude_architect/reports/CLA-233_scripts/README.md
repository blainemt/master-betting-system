# CLA-233 scripts: drives and paint touches (NBA-06), shadow prototype

Run from the repo root. Everything here reads JSON under `data/` and other reports' extracts and writes only into this folder. No SQLite, parquet or network source was opened.

Report: `../cla-233_implementation_prototype_drives_and_paint_touches.md`.

`python3` and `jq -f` are refused in the worker session. What that means for each file:

| File | Executed here? | How |
|---|---|---|
| `stage_a_drive_paint.jq`, `stage_b_asof.jq`, `stage_c_shadow.jq` | Yes, as inline one-line programs | Each file holds the one-line program body that was pasted between single quotes. The files themselves were not run with `jq -f`. They contain no apostrophes and no comments. |
| `tests/assertions.jq` | Yes, inline: 41 of 41 pass | same |
| `drive_paint_touches.py`, `test_drive_paint_touches.py` | **No** | Port of the three stages plus a validator, target builder and exact-tier loader (1,189 and 859 lines, 88 test methods; written by a helper agent, reviewed by reading only). The exact-tier loader is keyed by NBA Stats `PLAYER_ID` and needs an ESPN id crosswalk that is not on disk. Run `--selftest` and the unittest file first; both compare against the jq outputs in `tests/`. |

`OUT=research/claude_architect/reports/CLA-233_scripts` below (type the path out; shell variables are refused in the runner). One command of more than roughly 10,000 characters is refused ("Parser aborted"), so stage B and stage C cannot be chained in one call.

## Files

| File | Rows | Content |
|---|---:|---|
| `stage_a_pg.jsonl` | 7,578 | Stage A. One row per player with minutes in a completed game (344 games, slates 2026-10-20 to 2026-12-25): `g`, `dt` tip (UTC), `slate` (date of tip minus 10 h), `id`, `nm`, `t`, `opp`, `ha`, `pos`, `st`, `min`, `pts`, `fga`, `ftm`, `fta`, `reb`, `ast`, `c` player counts, `tm` own-team counts, `otm` opponent-team counts |
| `targets_2026-12-27.jsonl` | 424 | Slate targets from `data/raw/nba_v2/scoreboard/2026-12-27.json` + `data/predictions/nba_2026-12-27.json` (`tg: 1`, no `lt`) |
| `targets_legs.jsonl` | 1,340 | One target per (leg date, game, team, player) for every real Kalshi NBA leg in `CLA-053_scripts/nba_panel_box.jsonl` (`lt: 1`) |
| `targets_prot_all.jsonl` | 227 | One target per (date, game, ticker player segment) of the placed `*PROT` legs in `CLA-102_scripts/prot_yes_joined.jsonl` (`lt: 2`, with `seg`, `ncand`) |
| `targets_dabble.jsonl` | 475 | One target per (date, event, team, player) of the NBA rows of `CLA-088_scripts/legs_u.jsonl` (`lt: 3`) |
| `stage_b_asof.jsonl` | 9,569 | Stage B. 7,578 history rows (`tg: 0`, with `act`), 424 slate targets, 1,340 leg targets, 227 Protected targets |
| `stage_b_dabble.jsonl` | 475 | Stage B rows for the Dabble targets only (same program, output filtered with `select(.lt == 3)`) |
| `shadow_nba06_2026-12-27.jsonl` | 424 | Stage C. Schema `cla233.nba06.v1`, one row per player per scheduled game |
| `legs233.jsonl` | 13,215 | Every real Kalshi NBA leg joined to prototype features: `tk, sd, g, id, nm, t, opp, pos, mk, side, k, ask, bid, mid, w, cp, hit, mean, fpm, gms, min, pm, last, opp_gms, f, o, in143` |
| `prot233.jsonl` | 376 | Placed `*PROT` YES legs joined to features: `tk, sd, st, k, ask, res, p102, id, nm, gms, min, f, o` |
| `dabble233.jsonl` | 523 | NBA Dabble legs joined to features: `date, slip, player, stat, side, line, hit, result, pf, in16, id, gms, f` |
| `res_cells.jsonl` | 78 | 90%+ narrow legs by side x set (analysed / holdout / all) x feature tercile: n, hit, mid, ask, Brier, gap with date, player and game clustered SE |
| `res_s1_windows.json` | 1 | Flagged NO gap by time window, market, gate-allowed class, scoring-volume tercile, date; hi minus lo contrast |
| `res_wf_rules.jsonl` | 8 | Expanding walk-forward shift rules against the mid |
| `tests/fixture_summary.json` | 1 game | Synthetic ESPN summary, 25 plays, one play per classification branch |
| `tests/fixture_stage_a_rows.jsonl`, `tests/fixture_targets.jsonl` | 63 + 8 | Twelve synthetic games AAA vs BBB with constant per-game counts, and eight targets |
| `tests/out_stage_a.jsonl`, `out_stage_b.jsonl`, `out_stage_c.jsonl` | 6, 71, 8 | jq outputs on the fixtures; the goldens the Python tests compare against |

Count keys in `c`, `tm`, `otm`: `drv` / `drvm` field-goal attempts / makes whose play type contains "Driving"; `pfa` / `pfm` two-point attempts / makes in the lane box (17 <= x <= 33, -6 <= y <= 14); `ra` / `ram` two-point attempts / makes within 4.5 ft of (25, 1.5); `apa` assists on paint makes (credited to the passer); `trips` free-throw trips (first free throw "1 of N"); `sft` trips that follow a "Shooting Foul" play; `sftp2` those with the foul located in the lane box and 2 or 3 shots awarded.

## Run order

```
cat data/raw/nba_v2/summary/*.json | jq -c '<stage_a_drive_paint.jq body>' > $OUT/stage_a_pg.jsonl
cat data/raw/nba_v2/scoreboard/2026-12-27.json data/predictions/nba_2026-12-27.json $OUT/stage_a_pg.jsonl | jq -c -n '<slate target builder>' > $OUT/targets_2026-12-27.jsonl
cat $OUT/stage_a_pg.jsonl $OUT/targets_2026-12-27.jsonl $OUT/targets_legs.jsonl $OUT/targets_prot_all.jsonl | jq -s -c '<stage_b_asof.jq body>' > $OUT/stage_b_asof.jsonl
jq -s -c '<stage_c_shadow.jq body>' $OUT/stage_b_asof.jsonl > $OUT/shadow_nba06_2026-12-27.jsonl
cat $OUT/tests/fixture_summary.json | jq -c '<stage A>' > $OUT/tests/out_stage_a.jsonl
cat $OUT/tests/fixture_stage_a_rows.jsonl $OUT/tests/fixture_targets.jsonl | jq -s -c '<stage B>' > $OUT/tests/out_stage_b.jsonl
jq -s -c '<stage C>' $OUT/tests/out_stage_b.jsonl > $OUT/tests/out_stage_c.jsonl
cat $OUT/tests/out_stage_a.jsonl $OUT/tests/out_stage_b.jsonl $OUT/tests/out_stage_c.jsonl | jq -s -c '<tests/assertions.jq body>'
```

Stage A over all 344 summaries takes under a minute; stage B about ten seconds; stage C about one.

Slate target builder (dispatches on a field only one input has):

```
reduce inputs as $r ({ev: {}, pl: [], pos: {}, meta: null}; if ($r | has("events")) then reduce $r.events[] as $e (.; ($e.competitions[0].competitors | map({ab: .team.abbreviation, ha: .homeAway})) as $c | .ev[$e.id] = {tip: $e.date, teams: $c}) elif ($r | has("players")) then .meta = {generated: $r.generated, injuries_asof: $r.injuries_asof} | .pl = ($r.players | to_entries | map(.value | {id: .athlete_id, nm: .display, t: .team, g: .event_id, inj: .injury_effective_status, pm: .projected_minutes})) else .pos[$r.id] = {pos: $r.pos} end) | . as $S | $S.pl[] | . as $p | ($S.ev[$p.g]) as $e | select($e != null) | ($e.teams | map(.ab)) as $abs | {tg: 1, g: $p.g, dt: $e.tip, slate: (((($e.tip | .[0:16]) + ":00Z" | fromdateiso8601) - 36000) | todate | .[0:10]), id: $p.id, nm: $p.nm, t: $p.t, opp: ($abs | map(select(. != $p.t)) | .[0]), ha: ($e.teams | map(select(.ab == $p.t)) | .[0].ha), pos: ($S.pos[$p.id].pos // "F"), pos_known: ($S.pos[$p.id] != null), inj: $p.inj, pm: $p.pm, forecast_generated: $S.meta.generated}
```

Leg target builder (`cat $OUT/stage_a_pg.jsonl CLA-053_scripts/nba_panel_box.jsonl | jq -c -n`):

```
def nk: ascii_downcase | gsub("[^a-z]"; ""); reduce inputs as $r ({tn: {}, n: {}, tg: {}}; if ($r | has("ticker")) then ($r.dt + "|" + $r.gid + "|" + $r.team + "|" + ($r.player | nk)) as $k | .tg[$k] = {g: $r.gid, slate: $r.dt, nm: $r.player, t: $r.team, teams: $r.teams} else .tn[$r.t + "|" + ($r.nm | nk)] = {id: $r.id, pos: $r.pos} | .n[($r.nm | nk)] = {id: $r.id, pos: $r.pos} end) | . as $S | $S.tg[] | . as $x | ($x.teams | split("@")) as $ab | ($S.tn[$x.t + "|" + ($x.nm | nk)] // $S.n[($x.nm | nk)]) as $m | {tg: 1, lt: 1, g: $x.g, slate: $x.slate, id: ($m.id // null), nm: $x.nm, t: $x.t, opp: ($ab | map(select(. != $x.t)) | .[0]), ha: (if $ab[1] == $x.t then "home" else "away" end), pos: ($m.pos // "F"), pos_known: ($m != null)}
```

Protected target builder (`cat $OUT/stage_a_pg.jsonl CLA-102_scripts/prot_yes_joined.jsonl | jq -c -n`). A ticker's player segment is the Kalshi prefix plus a jersey number or a one- or two-letter code (`LACMSTRUSSF`), so the remainder test accepts both and the longest matching prefix wins:

```
def kt: {"GS": "GSW", "NY": "NYK", "SA": "SAS", "UTAH": "UTA", "NO": "NOP", "WSH": "WAS"} as $M | ($M[.] // .); def ek: {"GSW": "GS", "NYK": "NY", "SAS": "SA", "UTA": "UTAH", "NOP": "NO", "WAS": "WSH"} as $M | ($M[.] // .); def clean: (explode | map(select(. != 39 and . != 8217 and . != 46)) | implode) | ascii_downcase; def sfx: map(select(length > 0)) | map(select(. != "jr" and . != "sr" and . != "ii" and . != "iii" and . != "iv")); def kpfx($t): (clean | split(" ") | sfx) as $k | (($t | kt) + ((($k[0] | .[0:1]) + ($k[1:] | join(""))) | ascii_upcase | gsub("[^A-Z]"; ""))); reduce inputs as $r ({pf: {}, P: {}}; if ($r | has("tkr")) then .P[$r.sd + "|" + ($r.tkr | split("-")[1]) + "|" + ($r.tkr | split("-")[2])] = {sd: $r.sd, gm: ($r.tkr | split("-")[1] | .[7:]), seg: ($r.tkr | split("-")[2])} else .pf[($r.nm | kpfx($r.t))][$r.id] = {id: $r.id, nm: $r.nm, pos: $r.pos} end) | . as $S | ($S.pf | keys) as $K | $S.P[] | . as $p | ([$K[] | . as $k | select($p.seg | startswith($k)) | select(($p.seg | .[($k | length):]) | test("^([0-9]+|[A-Z]{1,2})?$"))] | sort_by(length) | last) as $best | (if $best == null then [] else ($S.pf[$best] | to_entries | map(.value)) end) as $c | ($p.seg | .[0:3]) as $kt | ($p.gm | .[0:3]) as $aw | ($p.gm | .[3:6]) as $hm | {tg: 1, lt: 2, g: ("PROT|" + $p.gm), slate: $p.sd, id: (if ($c | length) == 1 then $c[0].id else null end), nm: (if ($c | length) == 1 then $c[0].nm else null end), seg: $p.seg, ncand: ($c | length), t: ($kt | ek), opp: ((if $kt == $hm then $aw else $hm end) | ek), ha: (if $kt == $hm then "home" else "away" end), pos: (if ($c | length) == 1 then $c[0].pos else "F" end), pos_known: (($c | length) == 1)}
```

Leg join (`cat $OUT/stage_b_asof.jsonl CLA-053_scripts/nba_panel_box.jsonl CLA-143_scripts/legs143.jsonl | jq -c -n`); `in143` marks the legs CLA-143 had joined:

```
def nk: ascii_downcase | gsub("[^a-z]"; ""); reduce inputs as $r ({B: {}, in143: {}, legs: []}; if ($r | has("lt")) then (if $r.lt == 1 then .B[$r.slate + "|" + $r.g + "|" + $r.t + "|" + ($r.nm | nk)] = $r else . end) elif ($r | has("F")) then (if $r.F != null then .in143[$r.dt + "|" + $r.gid + "|" + $r.nk + "|" + $r.mk + "|" + ($r.thr | tostring) + "|" + $r.side] = 1 else . end) else .legs += [$r] end) | . as $S | $S.legs[] | . as $l | ($S.B[$l.dt + "|" + $l.gid + "|" + $l.team + "|" + ($l.player | nk)]) as $b | {tk: $l.ticker, sd: $l.dt, g: $l.gid, id: ($b.id // null), nm: $l.player, t: $l.team, opp: ($b.opp // null), pos: ($b.pos // null), mk: $l.market, side: $l.side, k: $l.thr, ask: $l.ask, bid: $l.bid, mid: (($l.ask + $l.bid) / 2), w: ($l.ask - $l.bid), cp: $l.cp, hit: $l.hit, mean: $l.mean, fpm: $l.fpm, gms: ($b.gms // 0), min: ($b.min // 0), pm: ($b.pm // null), last: ($b.last // null), opp_gms: ($b.opp_gms // 0), f: ($b.f // null), o: ($b.o // null), in143: (($S.in143[$l.dt + "|" + $l.gid + "|" + ($l.player | nk) + "|" + $l.market + "|" + ($l.thr | tostring) + "|" + $l.side] // 0) == 1)}
```

## Golden values (real data)

| Check | Value |
|---|---|
| Stage A rows / games / slates | 7,578 / 344 / 49 |
| Sums over player rows: driving attempts, paint attempts, shooting-foul trips, paint fouled misses, trips, paint assists | 12,451 / 28,586 / 6,980 / 4,567 / 8,880 / 9,141 |
| Per team-game (688): paint attempts, driving attempts, shooting-foul trips, all trips, paint makes | 41.55 / 18.10 / 10.15 / 12.91 / 23.51 |
| Parity with `CLA-143_scripts/feat143_all.jsonl` on 5,170 shared player rows | r = 1.000 and maximum absolute difference 0 for `drive36`, `paint36`, `sfd36`, `opa`; tercile flags agree on 5,170 of 5,170 |
| League rates per 36 before the Dec 27 slate (688 team-games) | drives 2.7148, paint touches 7.2283, shooting-foul trips 1.5218 |
| Tercile cuts recomputed on 2,079 rows before Dec 3 (5+ games, 18+ minutes) | `drive36` 1.940 / 3.081, `paint36` 5.996 / 8.324, `sfd36` 1.175 / 1.748, `opa` -0.0214 / +0.0262 |
| Shadow rows / games / keys per row / feature keys | 424 / 12 / 33 / 27 |
| Status counts | OK 19, OK_STALE 332, THIN_SAMPLE 41, NO_HISTORY 32 |
| Flag counts | DRIVER_HI 98, DRIVER_LO 135, PAINT_HI 90, PAINT_LO 133, FOULDRAW_HI 89, FOULDRAW_LO 142, S1_NO_CEILING_WATCH 89, OPP_PAINT_OPEN 106, OPP_PAINT_SHUT 123, STALE_PLAYER_WINDOW 353, STALE_OPP_WINDOW 354, TEAM_CHANGED 2, POS_DEFAULTED 32, LISTED_OUT 72 |
| Leg join | 13,215 of 13,215 legs matched to a player; 13,051 with 5+ earlier games; 10,532 were in CLA-143; holdout 2,519 (Dec 22: 357, Dec 23: 1,727, Dec 25: 435) |
| 90%+ legs under 5c wide | NO 2,328 (1,890 in CLA-143), YES 774 (613 in CLA-143) |
| Protected join | 227 of 227 targets resolved to one player; 375 of 376 legs with 5+ earlier games |
| Fixture assertions | 41 of 41 |

## Scoring helpers (input `legs233.jsonl`, `jq -s -c`)

Base filter for every real-leg table: `.w < 0.05 and .mid >= 0.9 and .f != null and .gms >= 5`. Terciles: `sfd36` 1.17 / 1.75, `drive36` 1.94 / 3.08, `paint36` 5.99 / 8.34, `sfd36_l10` 1.17 / 1.75, scoring-volume control `f.mup` 10.0859 / 14.6529. Holdout = `in143 | not`. Gate-allowed NO = assists, threes, points with `k >= 35`, rebounds with `k >= 16`.

```
def cs(f; kf): length as $n | ((map(f) | add) / $n) as $m | (group_by(kf) | map((map(f) | add) - length * $m)) as $d | ($d | length) as $C | {m: $m, se: (if $C > 1 then (((($d | map(. * .) | add) * $C / ($C - 1)) | sqrt) / $n) else null end), C: $C};
def cell: {n: length, hit: (map(.hit) | add / length), mid: (map(.mid) | add / length), ask: (map(.ask) | add / length), bm: (map((.hit - .mid) * (.hit - .mid)) | add / length), dd: cs(.hit - .mid; .sd), dp: cs(.hit - .mid; .id), dg: cs(.hit - .mid; .g)};
def lg: (. / (1 - .)) | log; def sg: 1 / (1 + ((0 - .) | exp));
def wf(fl): . as $A | (map(.sd) | unique) as $D | [range(0; ($D | length)) as $i | ($A | map(select(.sd < $D[$i] and fl))) as $tr | (if ($tr | length) >= 20 then (((($tr | map(.hit) | add) + 2) / (($tr | length) + 4)) | lg) - (($tr | map(.mid) | add / length) | lg) else 0 end) as $sh | $A[] | select(.sd == $D[$i]) | . as $l | (if fl then ((($l.mid | lg) + $sh) | sg) else $l.mid end) as $p | {sd: $l.sd, f: (if fl then 1 else 0 end), sh: $sh, hit: $l.hit, mid: $l.mid, p: $p}];
```

`wf` is the expanding rule: for each leg date the logit shift comes only from flagged legs on earlier dates (zero until 20 exist), with a 2-and-2 pseudo-count on the hit rate.

## Traps met

- jq `//` treats `false` as missing: `($r.pos_known // null)` turned `false` into `null` and `POS_DEFAULTED` never fired. The fixture (unknown player Z9) caught it; stage B now passes the value through.
- Compare arrays with `tojson`, not `==` on slices.
- After `cat a b | jq -s`, dispatch on a field only one file has (`lg_tg` for stage B rows, `tkr` for Protected legs, `seg` for Protected targets, `slip` for Dabble legs, `F` for the CLA-143 join).
- Protected ticker player segments end in a jersey number or a letter code. The first join, which needed a tracker leg for the same player and date and a digits-only remainder, left 46 legs unmatched; resolving the segment against every on-disk player fixed all but one.
- 16 Dabble targets have no team; they join on the name alone.
- The summary folder has no games for the Dec 22, 23, 24 and 26 slates, so 332 of today's 351 eligible rows are `OK_STALE`.
- `date` showed 19 minutes at the point the run felt 40 minutes old.
