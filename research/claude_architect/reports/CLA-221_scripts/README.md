# CLA-221 scripts: NFL-05 opponent blitz rate and quarterback response (shadow prototype)

Written 2026-12-27 (PT). Research only. Report: `../cla-221_implementation_prototype_opponent_blitz_rate_and_qb_response.md`.

## What ran and what did not

- The research runner refused every Python call in this session (`python3 file.py` and `python3 -c`). **`nfl05_blitz_qb_response.py` and `test_nfl05_blitz_qb_response.py` were written but not executed.**
- Every number in the report, and every data file below, came from the single-line `jq` programs in this README. They implement the same definitions as the Python module, constant for constant.
- The test file carries the values the `jq` programs printed, so the first `python3 -m unittest test_nfl05_blitz_qb_response -v` is the cross-check of the port. `TestParityWithJq` rebuilds all 32 week-16 rows from the real extracts and compares them with `feat221_w16.jsonl` and `shadow_nfl05_2026w16.jsonl`.

## Files

| File | What it is |
|---|---|
| `nfl05_blitz_qb_response.py` | Prototype module and CLI (`build-week`, `validate`). Standard library only. Three tiers: `ftn`, `rush5`, `box_twin`. `PROMOTED = False` is a constant. Not executed here. |
| `test_nfl05_blitz_qb_response.py` | 28 unit tests in 6 classes. Not executed here. |
| `tests/fixture_ftn_dropbacks.jsonl` | 19 synthetic charted dropbacks, including blitzer counts of 52 and 63 and one row with more blitzers than rushers. |
| `tests/fixture_dtg_phi_2026.jsonl` | 15 real defence team-games (Philadelphia, 2026) from `CLA-131_scripts/dtg.jsonl`. |
| `tests/golden_feat_2026_16_HOU_PHI.jsonl` | The two `jq`-built feature rows for that game. |
| `sched221.jsonl` | 272 games of 2026 from `data/_guardian_backfill/2026-12-26/nfl/nfl_games.csv` (kickoff, ESPN id, closing spread and total, listed quarterbacks). |
| `qb_pg.jsonl` | 4,392 quarterback game rows, 2020 to week 16 of 2026 (from `CLA-066_scripts/pg.jsonl`). |
| `feat221_w16.jsonl` | 32 as-of feature rows for week 16 of 2026 (A2). |
| `shadow_nfl05_2026w16.jsonl` | **The shadow output**: 32 rows, schema `cla221.nfl05.v1`, generated 2026-12-27T13:36:00Z; 20 rows are pre-game (A3). |
| `nfl_legs_raw.jsonl` | 422 settled NFL ticket-legs from `research/loss_autopsy/legs_all.jsonl` (left by the first attempt of this brief; the extraction is A4a). |
| `legs221.jsonl` | 266 unique settled legs joined to the as-of buckets (A4). |
| `legs221_timing.jsonl` | The same 266 legs labelled `pre_game`, `in_game` or `unknown` by placement time against kickoff (A11). |
| `w16_feat.jsonl`, `placed_nfl_legs_shadow.jsonl`, `sched_2026.jsonl`, `sched_2026w16.jsonl`, `_probe.py` | Left by the first attempt of this brief (03:19 PT), which ended before writing a report. `feat221_w16.jsonl` and `legs221.jsonl` reproduce the first two exactly (maximum difference 0; 266 of 266 legs identical). Kept for that comparison only. |

Inputs reused from earlier briefs: `CLA-131_scripts/dtg.jsonl` (3,841 defence team-games), `CLA-131_scripts/bzf.jsonl` (historical as-of twins), `CLA-131_scripts/fl_cells.jsonl` (floor panel cell sums), `CLA-066_scripts/pg.jsonl`.

Paths below are shortened: `S/` = `research/claude_architect/reports/CLA-221_scripts/`, `R/` = `research/claude_architect/reports/`. Run from the repository root. Each program is one line with no apostrophes.

## A1. Schedule

```
grep -h "^2026_" data/_guardian_backfill/2026-12-26/nfl/nfl_games.csv | jq -R -c 'def nn: if . == "" or . == "NA" then null else tonumber end; split(",") | {g: .[0], s: (.[1] | tonumber), gt: .[2], w: (.[3] | tonumber), gameday: .[4], gametime_et: .[6], away: .[7], home: .[9], final: (.[8] != "" and .[8] != "NA"), away_score: (.[8] | nn), home_score: (.[10] | nn), espn: .[20], spread_line: (.[26] | nn), total_line: (.[29] | nn), away_qb_id: .[37], home_qb_id: .[38], away_qb_name: .[39], home_qb_name: .[40]}' > S/sched221.jsonl
```

## A2. As-of features for one scheduled week

Set the three leading constants. Inputs, in this order: `R/CLA-131_scripts/dtg.jsonl R/CLA-066_scripts/pg.jsonl R/CLA-131_scripts/bzf.jsonl S/sched221.jsonl`.

```
jq -s -c '202616 as $T | 2026 as $S | 16 as $W | (map(select(.o != null)) | map(. + {db: (.att + .osk)})) as $D | (map(select(.pid != null and .pos == "QB" and .att > 0)) | map(. + {t: (.s * 100 + .w)})) as $Q | (reduce (.[] | select(.bz16r != null and .tm != null)) as $x ({}; .[$x.g + "|" + $x.tm] = $x.bz16r)) as $BR | map(select(.away != null and .w == $W)) as $G | ($G | map(.away, .home)) as $TW | ($D | map(select(.s <= 2021))) as $P | (($P | map(.dbqh) | add) / ($P | map(.db) | add)) as $lgb | (($P | map(.qh) | add) / ($P | map(.db) | add)) as $lgp | ($D | map(select(.t < $T and ($S - .s) <= 1)) | group_by(.d) | map(sort_by(.t) | . as $a | ($a[-8:]) as $h8 | ($a[-16:]) as $h16 | {d: $a[0].d, n8: ($h8 | length), n16: ($h16 | length), db8: ($h8 | map(.db) | add), db16: ($h16 | map(.db) | add), dbqh8: ($h8 | map(.dbqh) | add), dbqh16: ($h16 | map(.dbqh) | add), qh8: ($h8 | map(.qh) | add), sk8: ($h8 | map(.sk) | add), last_t: $a[-1].t} | if .n8 >= 4 then . + {bz: ((.dbqh8 + 150 * $lgb) / (.db8 + 150)), bz16: ((.dbqh16 + 150 * $lgb) / (.db16 + 150)), pr: ((.qh8 + 150 * $lgp) / (.db8 + 150)), dsk: (.sk8 / .db8)} else . end)) as $DF | ($DF | map(select(.bz != null and (.d as $d | $TW | index($d) != null)))) as $V | ($V | length) as $n | ($V | map(. as $r | if $n < 8 then $r else $r + {bzr: (($V | map(select(.bz < $r.bz)) | length) / ($n - 1)), bz16r: (($V | map(select(.bz16 < $r.bz16)) | length) / ($n - 1)), prr: (($V | map(select(.pr < $r.pr)) | length) / ($n - 1))} end)) as $DR | (reduce $DR[] as $x ({}; .[$x.d] = $x)) as $DL | ($Q | map(select(.t < $T)) | group_by(.tm) | map((map(.t) | max) as $lt | (map(select(.t == $lt)) | max_by(.att)) | {key: .tm, value: {eqb: .pid, eqb_name: .nm, eqb_last_t: .t}}) | from_entries) as $EQ | ($Q | group_by(.pid) | map({key: .[0].pid, value: (sort_by(.t) | map({t, s, att, py, sk, car, k: (.g + "|" + .tm)}))}) | from_entries) as $QH | $G[] | . as $gm | ({tm: $gm.away, d: $gm.home, ha: "away", sq: $gm.away_qb_id, sqn: $gm.away_qb_name}, {tm: $gm.home, d: $gm.away, ha: "home", sq: $gm.home_qb_id, sqn: $gm.home_qb_name}) | . as $x | ($DL[$x.d] // {}) as $f | ($EQ[$x.tm] // {}) as $e | ($QH[$e.eqb // "none"] // [] | map(select(.t < $T and ($S - .s) <= 2 and .att >= 15)) | .[-24:] | map(. + {r: $BR[.k]}) | map(select(.r != null))) as $h | ($h | map(select(.r >= 0.667))) as $hi | ($h | map(select(.r < 0.667))) as $lo | (if (($hi | length) >= 2 and ($lo | length) >= 3) then (($hi | length) / (($hi | length) + 4)) as $sh | {r_ypd: ($sh * ((($hi | map(.py) | add) / ($hi | map(.att + .sk) | add)) - (($lo | map(.py) | add) / ($lo | map(.att + .sk) | add)))), r_sk: ($sh * ((($hi | map(.sk) | add) / ($hi | map(.att + .sk) | add)) - (($lo | map(.sk) | add) / ($lo | map(.att + .sk) | add)))), nh: ($hi | length), nl: ($lo | length)} else {nh: ($hi | length), nl: ($lo | length)} end) as $rf | {g: $gm.g, tm: $x.tm, d: $x.d, ha: $x.ha, sq: $x.sq, sqn: $x.sqn, gameday: $gm.gameday, gametime_et: $gm.gametime_et, final: $gm.final, spread_line: $gm.spread_line, total_line: $gm.total_line, lgb: $lgb, lgp: $lgp} + ($f | del(.d)) + $e + $rf' R/CLA-131_scripts/dtg.jsonl R/CLA-066_scripts/pg.jsonl R/CLA-131_scripts/bzf.jsonl S/sched221.jsonl > S/feat221_w16.jsonl
```

Notes:

- Ranks are taken among the defences **playing that week** (`$TW`), which is what the historical table `bzf.jsonl` does. The saved week-16 file was built with a version that ranked all 32 rated defences; all 32 play in week 16, so the two are the same computation there. The `$TW` version was checked on a bye week (A10).
- Point-in-time guards: defence rows `t < $T`; quarterback rows `t < $T`; each earlier quarterback game is tagged with the opponent rank known before that game; league priors use seasons 2020 and 2021 only.
- Result check against the first attempt's `w16_feat.jsonl`: 32 rows, maximum absolute difference 0 on six fields, 0 expected-quarterback mismatches.

## A3. Shadow rows

Inputs: `S/feat221_w16.jsonl S/sched221.jsonl`. The first constant is the generation time.

```
jq -s -c '"2026-12-27T13:36:00Z" as $now | ($now | fromdateiso8601) as $nowt | def kc: if . == "JAX" then "JAC" elif . == "LA" then "LAR" else . end; def tb: if . == null then null elif . < 0.3334 then "lo" elif . < 0.6667 then "mid" else "hi" end; def tg: if . == null then null elif . < 0.408 then "lo" elif . < 0.592 then "mid" else "hi" end; def rb: if . == null then null elif . <= (0 - 0.342) then "bad" elif . < 0.127 then "mid" else "good" end; (reduce (.[] | select(.away != null)) as $x ({}; .[$x.g] = $x)) as $SC | (map(select(.ha != null))) as $F | (reduce $F[] as $x ({}; if $x.bz16r != null then (.[$x.g].b += $x.bz16r | .[$x.g].p += $x.prr | .[$x.g].n += 1) else . end)) as $GP | $F[] | . as $x | $SC[$x.g] as $sc | (($x.gameday + "T" + $x.gametime_et + ":00Z" | fromdateiso8601) + 18000) as $ko | ($GP[$x.g]) as $gp | (if ($gp != null and $gp.n == 2) then {b: ($gp.b / 2), p: ($gp.p / 2)} else {b: null, p: null} end) as $gm | ($x.sq != null and $x.sq != "" and $x.eqb != null and $x.sq != $x.eqb) as $chg | ($x.bz16r | tb) as $bb | ($x.prr | tb) as $pb | (if $chg then null else ($x.r_ypd | rb) end) as $rbk | ([(if $bb == "hi" then "HI_BLITZ" elif $bb == "lo" then "LO_BLITZ" else empty end), (if $pb == "hi" then "HI_PRESSURE" elif $pb == "lo" then "LO_PRESSURE" else empty end), (if ($bb == "hi" and $rbk == "bad") then "HI_BLITZ_BAD_RESPONSE" else empty end), (if ($bb == "hi" and $rbk == "good") then "HI_BLITZ_GOOD_RESPONSE" else empty end), (if $chg then "QB_CHANGE" else empty end), (if ($gm.b | tg) == "hi" then "GAME_HI_BLITZ_PAIR" elif ($gm.b | tg) == "lo" then "GAME_LO_BLITZ_PAIR" else empty end), (if ($gm.p | tg) == "hi" then "GAME_HI_PRESSURE_PAIR" elif ($gm.p | tg) == "lo" then "GAME_LO_PRESSURE_PAIR" else empty end)]) as $flags | {schema_version: "cla221.nfl05.v1", feature_set: "nfl05_blitz_qb_response", generated_at_utc: $now, sport: "NFL", game_id: $x.g, season: 2026, week: 16, gameday: $x.gameday, gametime_et: $x.gametime_et, kickoff_utc: ($ko | todate), pregame: ($ko > $nowt), espn_event_id: $sc.espn, kalshi_teams: (($sc.away | kc) + ($sc.home | kc)), away_team: $sc.away, home_team: $sc.home, team: $x.tm, opponent: $x.d, home_away: $x.ha, tier: "box_twin", status: (if $x.bz16r == null then "NO_HISTORY" else "OK_TWIN" end), asof_cutoff_t: 202616, def_last_game_t: $x.last_t, expected_qb_id: $x.eqb, expected_qb_name: $x.eqb_name, expected_qb_last_t: $x.eqb_last_t, listed_qb_id: $x.sq, listed_qb_name: $x.sqn, qb_change: $chg, features: {def_dbhit_rate_8: $x.bz, def_dbhit_rate_16: $x.bz16, def_qbhit_rate_8: $x.pr, def_sack_rate_8: $x.dsk, def_games_8: $x.n8, def_games_16: $x.n16, def_dropbacks_8: $x.db8, def_dropbacks_16: $x.db16, def_blitz_rank: $x.bz16r, def_blitz_rank_8: $x.bzr, def_pressure_rank: $x.prr, qb_resp_ypd: (if $chg then null else $x.r_ypd end), qb_resp_sack: (if $chg then null else $x.r_sk end), qb_resp_games_hi: $x.nh, qb_resp_games_other: $x.nl, game_blitz_mean_rank: $gm.b, game_pressure_mean_rank: $gm.p, ftn_def_blitz_rate_16: null, ftn_def_rush5_rate_16: null, ftn_blitz_invalid_share: null, ftn_qb_ypd_vs_blitz: null, ftn_qb_sack_vs_blitz: null, ftn_qb_chk_shift: null, ftn_matchup_ypd_shift: null}, blitz_bucket: $bb, pressure_bucket: $pb, qb_resp_bucket: $rbk, game_blitz_bucket: ($gm.b | tg), game_pressure_bucket: ($gm.p | tg), flags: $flags, applies_to: ["qb_pass_yards", "qb_completions", "qb_pass_tds", "qb_interceptions", "qb_rush_yards", "rb_receptions", "rb_rec_yards", "wr_te_receptions", "wr_te_rec_yards", "def_sacks", "game_total", "alt_spread"], promoted: false, action: "NONE", leg_adjust_pp: 0, max_stake_change_usd: 0, notes: "shadow only; box twin is not a charted blitz rate"}' S/feat221_w16.jsonl S/sched221.jsonl > S/shadow_nfl05_2026w16.jsonl
```

The `+ 18000` is the December offset from Eastern time to UTC (five hours). The Python module handles daylight time; this one-liner is valid from the first Sunday of November to the second Sunday of March.

Contract check run on the output: 32 rows, 16 games, two rows per game, 20 pre-game rows, 0 rows breaking `promoted=false / action=NONE / leg_adjust_pp=0 / max_stake_change_usd=0`, 0 missing keys, 24 feature keys, 0 flag-bucket mismatches, 0 rows with a response under `QB_CHANGE`.

## A4. Placed December legs joined to the buckets

A4a (extraction, first attempt): rows of `research/loss_autopsy/legs_all.jsonl` with `"sport": "nfl"`, keeping `ticker, side, market, player, team, team_code, line, thr, ask, cal_p, model_p, result, date, placed, lead_h`. 422 rows.

```
cat S/sched221.jsonl R/CLA-131_scripts/bzf.jsonl S/nfl_legs_raw.jsonl | jq -n -c 'def kc: if . == "JAX" then "JAC" elif . == "LA" then "LAR" else . end; def tb: if . == null then null elif . < 0.3334 then "lo" elif . < 0.6667 then "mid" else "hi" end; def tg: if . == null then null elif . < 0.408 then "lo" elif . < 0.592 then "mid" else "hi" end; reduce inputs as $r ({G: {}, F: {}, GF: {}, L: {}}; if $r.away != null then .G[($r.away | kc) + ($r.home | kc)] = {g: $r.g, a: $r.away, h: $r.home, gameday: $r.gameday} elif ($r.ticker == null and $r.tm != null) then (if $r.s == 2026 then (.F[$r.g + "|" + $r.tm] = {br: $r.bz16r, pr: $r.prr, resp: $r.r_ypd, rsk: $r.r_sk} | (if $r.bz16r != null then (.GF[$r.g].b += $r.bz16r | .GF[$r.g].p += $r.prr | .GF[$r.g].n += 1) else . end)) else . end) elif $r.ticker != null then ($r.ticker + "|" + $r.side) as $k | (if (.L[$k] == null or (.L[$k].ask == null and $r.ask != null)) then .L[$k] = $r else . end) else . end) | . as $st | $st.L | to_entries[] | .value as $l | ($l.ticker | split("-")) as $p | ($p[1][7:]) as $code | $st.G[$code] as $gm | ($p[2] // "") as $seg | (if $gm == null then null elif ($seg | startswith($gm.a | kc)) then $gm.a elif ($seg | startswith($gm.h | kc)) then $gm.h else null end) as $tm | (if $gm == null or $tm == null then {} else ($st.F[$gm.g + "|" + $tm] // {}) end) as $f | (if $gm == null then null else $st.GF[$gm.g] end) as $gf | ($l.market) as $m | {ticker: $l.ticker, side: $l.side, market: $m, prot: ($m | endswith("PROT")), fam: (if ($m | startswith("KXNFLPASS")) then "qb" elif ($m | startswith("KXNFLREC")) then "recv" elif ($m | startswith("KXNFLRSH")) then "rush" elif ($m | startswith("KXNFLTD")) then "td" else "game" end), date: $l.date, gameday: ($gm.gameday // null), g: ($gm.g // null), tm: $tm, ask: $l.ask, cal_p: $l.cal_p, model_p: $l.model_p, result: $l.result, y: (if $l.result == "hit" then 1 else 0 end), bb: ($f.br | tb), pb: ($f.pr | tb), br: $f.br, pr: $f.pr, resp: $f.resp, gbb: (if ($gf != null and $gf.n == 2) then ($gf.b / 2 | tg) else null end), gpb: (if ($gf != null and $gf.n == 2) then ($gf.p / 2 | tg) else null end)}' > S/legs221.jsonl
```

One row per `ticker|side` (the copy with an ask is preferred). The game is found by the away+home string in Kalshi spelling, which is unique within a season. 266 legs, all matched to a game; 9 totals have no team; 0 date mismatches; every team leg has both buckets.

## A5. Leg statistics by bucket (report section 6.4)

```
jq -s -c 'def st: {n: length, hit: (if length > 0 then ((map(.y) | add) / length * 1000 | round / 10) else null end), np: (map(select(.ask != null)) | length), ask: (map(select(.ask != null)) | if length > 0 then ((map(.ask) | add) / length * 1000 | round / 10) else null end), hitp: (map(select(.ask != null)) | if length > 0 then ((map(.y) | add) / length * 1000 | round / 10) else null end), brier: (map(select(.ask != null)) | if length > 0 then ((map((.y - .ask) * (.y - .ask)) | add) / length * 10000 | round / 10000) else null end)}; def by(f): group_by(f) | map({k: (.[0] | f)} + st); (map(select(.fam != "game"))) as $P | {all: st, fam: by(.fam), props: ($P | st), props_pb: ($P | by(.pb)), props_bb: ($P | by(.bb)), prot: (map(select(.prot)) | st), prot_pb: (map(select(.prot)) | by(.pb)), prot_bb: (map(select(.prot)) | by(.bb)), game_gbb: (map(select(.fam == "game")) | by(.gbb)), game_gpb: (map(select(.fam == "game")) | by(.gpb)), hib_bad: ($P | map(select(.bb == "hi" and .resp != null and .resp <= (0 - 0.342))) | st), hib_other: ($P | map(select(.bb == "hi" and (.resp == null or .resp > (0 - 0.342)))) | st), games: (map(.g) | unique | length), dates: (map(.date) | unique | length)}' S/legs221.jsonl
```

Cluster view (one line per team-game): `jq -s -c 'map(select(.fam != "game")) | group_by(.g + "|" + .tm) | map({k: (.[0].g + "|" + .[0].tm), date: .[0].date, bb: .[0].bb, pb: .[0].pb, n: length, hit: (map(.y) | add), prot_n: (map(select(.prot)) | length), prot_hit: (map(select(.prot)) | map(.y) | add // 0)}) | sort_by(.date) | .[]' S/legs221.jsonl`

## A6. Forward split on priced prop legs (report section 6.5)

```
jq -s -c 'map(select(.ask != null and .fam != "game")) | (map(select(.date < "2026-12-25"))) as $tr | (map(select(.date >= "2026-12-25"))) as $te | (($tr | map(.y - .ask) | add) / (($tr | length) + 50)) as $hp | [("pb", "bb") as $ft | (reduce ("lo", "mid", "hi") as $b ({}; .[$b] = ((($tr | map(select(.[$ft] == $b) | (.y - .ask)) | add) // 0) / (($tr | map(select(.[$ft] == $b)) | length) + 50)))) as $hb | {ft: $ft, train: ($tr | length), test: ($te | length), test_hit: (($te | map(.y) | add) / ($te | length)), test_ask: (($te | map(.ask) | add) / ($te | length)), hp: $hp, hb: $hb, brier_ask: (($te | map((.y - .ask) * (.y - .ask)) | add) / ($te | length)), brier_pooled: (($te | map((.y - .ask - $hp) * (.y - .ask - $hp)) | add) / ($te | length)), brier_bucket: (($te | map((.y - .ask - $hb[.[$ft]]) * (.y - .ask - $hb[.[$ft]])) | add) / ($te | length))}]' S/legs221.jsonl
```

## A7. Hit rate, calibration and Brier by bucket on the floor panel (report section 6.2)

```
jq -s -c 'map(. + {s: (.wk / 100 | floor), parts: (.k | split("|"))}) | map(select(.parts[1] == "p90" and .s >= 2023)) | map(. + {grp: .parts[0], ft: .parts[2], bk: .parts[3]}) | (. + (map(select(.grp | startswith("rec_"))) | map(.grp = "REC_all")) + (map(.grp = "ALL"))) | map(select(.grp == "ALL" or .grp == "REC_all" or .grp == "py_QB" or .grp == "ry_RB")) | map(select(.ft == "all" or .ft == "bz16" or .ft == "pr" or .ft == "resp" or .ft == "ix")) | group_by(.grp + "|" + .ft + "|" + .bk)[] | . as $c | ($c | map(.n) | add) as $n | (($c | map(.d) | add) / $n) as $gap | ($c | group_by(.wk) | map({n: (map(.n) | add), d: (map(.d) | add)})) as $W | ($W | length) as $C | {k: ($c[0].grp + "|" + $c[0].ft + "|" + $c[0].bk), n: $n, wk: $C, p: ((($c | map(.s0) | add) / $n) * 10000 | round / 100), hit: (((($c | map(.s0) | add) + ($c | map(.d) | add)) / $n) * 10000 | round / 100), gap: ($gap * 10000 | round / 100), se: (if $C > 1 then (((($W | map((.d - .n * $gap) * (.d - .n * $gap)) | add) * $C / ($C - 1) | sqrt) / $n) * 10000 | round / 100) else null end), brier: ((($c | map(.q) | add) / $n) * 100000 | round / 100000)}' R/CLA-131_scripts/fl_cells.jsonl
```

Cell fields: `n` legs, `d` = Σ(y − p0), `q` = Σ(y − p0)², `s0` = Σp0, per cell and week. The standard error clusters on the week.

## A8. Walk-forward Brier: bucket haircut against one pooled haircut (report section 6.3)

```
jq -s -c 'map(. + {s: (.wk / 100 | floor), parts: (.k | split("|"))}) | map(select(.parts[1] == "p90")) | map(. + {gb: .parts[0], ft: .parts[2], bk: .parts[3]}) | (. + (map(select(.gb | startswith("rec_"))) | map(.gb = "REC_all")) + (map(.gb = "ALL"))) | map(select(.gb == "ALL" or .gb == "REC_all" or .gb == "py_QB" or .gb == "ry_RB")) | map(select(.ft == "bz16" or .ft == "pr" or .ft == "resp" or .ft == "ix")) | group_by(.gb + "|" + .ft)[] | . as $G | $G[0].gb as $gb | $G[0].ft as $ft | ($G | map(.bk) | unique) as $B | [ (2023, 2024, 2025, 2026) as $S | ($G | map(select(.s < $S))) as $tr | ($G | map(select(.s == $S))) as $te | ((($tr | map(.d) | add) // 0) / ((($tr | map(.n) | add) // 0) + 50)) as $hp | ($B | map(. as $b | {key: $b, value: ((($tr | map(select(.bk == $b) | .d) | add) // 0) / ((($tr | map(select(.bk == $b) | .n) | add) // 0) + 50))}) | from_entries) as $hb | $te[] | {wk, s, n, raw: .q, bp: (.q - 2 * $hp * .d + .n * $hp * $hp), bb: (.q - 2 * $hb[.bk] * .d + .n * $hb[.bk] * $hb[.bk])} ] as $W | ($W | map(.n) | add) as $N | ($W | group_by(.wk) | map({n: (map(.n) | add), x: (map(.bb - .bp) | add)})) as $CW | ($CW | length) as $C | (($CW | map(.x) | add) / $N) as $mx | ((($CW | map((.x - .n * $mx) * (.x - .n * $mx)) | add) * $C / ($C - 1) | sqrt) / $N) as $se | {gb: $gb, ft: $ft, N: $N, wk: $C, brier_raw: (($W | map(.raw) | add) / $N), brier_pooled: (($W | map(.bp) | add) / $N), brier_bucket: (($W | map(.bb) | add) / $N), dbr: $mx, se: $se, t: ($mx / $se), by_season: ($W | group_by(.s) | map([.[0].s, (map(.n) | add), ((map(.bb - .bp) | add) / (map(.n) | add))]))}' R/CLA-131_scripts/fl_cells.jsonl
```

For each test season the haircuts are fitted on all earlier seasons only (the panel starts in 2021), shrunk with 50 pseudo-legs. `dbr` = Brier(bucket haircut) − Brier(pooled haircut); negative is better.

## A9. Charted-tier unit examples on the synthetic fixture (executed)

```
jq -s -c 'def valid: (.n_blitzers >= 0 and .n_blitzers <= 8 and .n_pass_rushers >= 0 and .n_pass_rushers <= 11); def consistent: (.n_blitzers <= .n_pass_rushers); def ok: (valid and consistent); {games: (group_by(.game_id) | map({g: .[0].game_id, dropbacks: length, invalid: (map(select(valid | not)) | length), inconsistent: (map(select(valid and (consistent | not))) | length), valid: (map(select(ok)) | length), blitz: (map(select(ok and .n_blitzers >= 1)) | length), rush5: (map(select(ok and .n_pass_rushers >= 5)) | length)} | . + {invalid_share: (.invalid / .dropbacks), dropped: ((.invalid / .dropbacks) > 0.02)})), q1: (map(select(.passer_id == "q1" and ok)) | {b: (map(select(.n_blitzers >= 1)) | {n: length, yards: (map(.yards_gained) | add), sacks: (map(.sack) | add)}), o: (map(select(.n_blitzers == 0)) | {n: length, yards: (map(.yards_gained) | add), sacks: (map(.sack) | add)})}), shrunk_rate: ((46 + 150 * 0.27) / (150 + 150)), resp_ypd: ((60 / (60 + 60)) * (300 / 60 - 980 / 140)), matchup_yards: ((((46 + 150 * 0.27) / 300) - 0.27) * (0 - 1) * 38)}' S/tests/fixture_ftn_dropbacks.jsonl
```

Printed: game 1 `12 dropbacks, 2 invalid, 0 inconsistent, 10 valid, 4 blitz, 5 rush5, share 0.1667, dropped`; game 2 `7, 0, 1, 6, 3, 2, share 0, kept`; quarterback `q1` blitzed 4 dropbacks for 12 yards and 1 sack, not blitzed 6 for 43 and 0; shrunk rate 0.288333; response −1.0 yards per dropback; matchup shift −0.697 yards per game.

## A10. Bye-week parity and no-look-ahead check (executed)

A2 with `202610 as $T | 2026 as $S | 10 as $W`, compared row by row with the 2026 week-10 rows of `R/CLA-131_scripts/bzf.jsonl` (which were built by slicing each defence's history up to the game). Printed: `teams_playing 28, rows 28, found 28, maxdiff 0, eqb_same 28`. The seven compared fields are the three rates, the three ranks and the quarterback response.

## A11. Placement timing of the placed legs (report section 6.4)

```
cat S/sched221.jsonl S/nfl_legs_raw.jsonl | jq -n -c 'def kc: if . == "JAX" then "JAC" elif . == "LA" then "LAR" else . end; reduce inputs as $r ({G: {}, L: {}}; if $r.away != null then .G[($r.away | kc) + ($r.home | kc)] = ((($r.gameday + "T" + $r.gametime_et + ":00Z") | fromdateiso8601) + 18000) else ($r.ticker + "|" + $r.side) as $k | (if (.L[$k] == null or (.L[$k].ask == null and $r.ask != null)) then .L[$k] = $r else . end) end) | . as $st | $st.L | to_entries[] | .value as $l | ($st.G[($l.ticker | split("-"))[1][7:]]) as $ko | (if (($l.placed // "") | length) >= 19 then (($l.placed[0:19] + "Z" | fromdateiso8601) + 28800) else null end) as $pl | {ticker: $l.ticker, side: $l.side, timing: (if $pl == null then "unknown" elif $pl >= $ko then "in_game" else "pre_game" end), mins_before_kick: (if $pl == null then null else (($ko - $pl) / 60 | round) end), tm_seg: (($l.ticker | split("-"))[2] // ""), fam: (if ($l.market | test("SPREAD|TOTAL|GAME")) then "game" else "prop" end), prot: ($l.market | endswith("PROT")), date: $l.date, y: (if $l.result == "hit" then 1 else 0 end), ask: $l.ask}' > S/legs221_timing.jsonl
```

`placed` is Pacific wall time with a `-08:00` suffix (hence `+ 28800`); 130 legs carry a date only and `fromdateiso8601` fails on them without the length guard. Result: 51 in-game (35 hits), 85 pre-game (68 hits), 130 unknown (122 hits). Prop legs: 46, 65 and 112. CLA-217 counted 42 in-game legs with a different choice of copy per leg; this program keeps the priced copy.

## Golden values (2026-12-27)

- League priors, seasons 2020 and 2021: 1,107 defence team-games, 41,075 dropbacks, 484 defensive-back quarterback hits (0.011783 per dropback), 6,177 quarterback hits (0.150383).
- Philadelphia defence before week 16: 8 games, 262 dropbacks, 2 defensive-back hits, 43 hits, 24 sacks; `bz` 0.009144413782507726, `pr` 0.15912018625649268, 16-game `bz16` 0.006889448668198241 (rank 2 of 32).
- Legs: 422 ticket-legs, 266 unique, 220 priced, 223 player-prop legs in 10 team-game clusters.

## Traps

- `fl_cells.jsonl` has no pooled group; A7 and A8 build `ALL` and `REC_all` by relabelling rows.
- The placed-leg sample is four big clusters. Do not read its bucket hit rates as evidence (report section 6.4).
- The nflverse games file carries a listed quarterback for unplayed week-16 games. Five differ from the previous game's passer; the response is nulled for those rows.
- `jq` prints `0.0` as `0`; consumers must compare numerically.
