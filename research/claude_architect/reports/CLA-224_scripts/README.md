# CLA-224 scripts: NFL-08 red-zone snap share (shadow prototype)

Written 2026-12-27 (PT). Research only. Report: `../cla-224_implementation_prototype_red_zone_snap_share.md`.

## What ran and what did not

| Piece | Ran in this session? |
|---|---|
| jq pipeline below (extraction, id join, snap table, as-of builder, shadow builder, backtests) | **Yes.** Every number in the report comes from it. |
| 24 fixture checks (`t01`–`t24`) on the jq pipeline | **Yes, 24 of 24 true.** |
| `rz_snap_share.py`, `test_rz_snap_share.py` | **No.** The runner refused `python3 -c`, `python3 <file>` and `python3 -m pytest`. The module is a port of the jq programs; its tests assert the jq outputs saved in `tests/expected_*`. Run pytest once before relying on it. |
| Exact red-zone snap share from participation (2023–2025 parquet + `.csv.gz`) | **No.** No parquet or gzip reader is allowed here. The logic is tested on a fixture only (`t10`–`t13`). |

The runner also refuses shell variables, `jq -f` and multi-line programs, so each program is one line with no
apostrophes and full paths. `$D` below stands for `research/claude_architect/reports/CLA-224_scripts`; write it out when running.

## Files

| File | Rows | Content |
|---|---:|---|
| `espn_rz_raw.jsonl` | 192 | P1 output: per game-team zone play counts and per-name carries/targets by zone, from ESPN play text |
| `rz_tg.jsonl` | 190 | the same de-duplicated and joined to GSIS ids (`pid`, `pos`), with `erz`/`e10`/`e5` named opportunities by zone |
| `sn.jsonl` | 46,786 | QB/RB/FB/WR/TE offensive snap rows 2020–2026: `g, s, w, tm, nk, pos, os, op` |
| `rzsnap_asof.jsonl` | 2,407 | **the feature table**: one row per target game, team and player (2026 weeks 9–16), strictly prior inputs; field guide below |
| `wf_td_snap.jsonl` | 5 | walk-forward test of snap share on touchdown legs, 2023–2026 (all, RB, WR, TE) |
| `wf_td_snap_cells.json` | 1 | cluster-robust NO-touchdown cell statistics (by season, position, pool) |
| `wf_td_rz2026.jsonl` | 19 | 2026 walk-forward test of six red-zone and twin features, three groups |
| `td_quotes.jsonl` | 551 | Kalshi `KXNFLTD` quotes fetched 2026-12-26 18:25 UTC (12 events) |
| `td_quotes_joined.jsonl` | 527 | player markets joined to as-of rows; the two settled games carry `td` and `graded` |
| `shadow_nfl08_2026w16.jsonl` | 289 | shadow rows, schema `cla224.nfl08.v1`, for the 10 games not kicked off at 2026-12-27 13:37 UTC |
| `rz_snap_share.py`, `test_rz_snap_share.py` | | Python port and pytest file (not executed) |
| `tests/fixture_*.json(l)` | | three synthetic fixtures |
| `tests/expected_*.json(l)` | | jq outputs on the fixtures; the Python tests compare against them |

`rzsnap_asof.jsonl` fields under `z`: `ng` covered team games in the window (max 6), `lastw` last covered week, `gp` games
with an opportunity, `Tall`/`Trz`/`T10`/`T5` team named opportunities (all, inside 20/10/5), `pall`/`prz`/`p10`/`p5` the
player's, `ash` overall share, `rzs`/`s10`/`s5` shrunk zone shares, `conc` = `rzs/ash`, `conc5` = `s5/ash`, `sn4` mean
offensive snap share over the last four games played for that team, `sn_n`, `sn1`, `sn_lastw`, `rz_snap_est` and
`i5_snap_est` the twin (`sn4 * sqrt(conc)`, clipped to 0–1).

## Golden values (2026-12-27 run)

- Play text: 95 games, 190 team-games (weeks 7:2, 8:26, 9:6, 10:26, 11:26, 12:32, 13:28, 14:30, 15:2, 16:12).
- On the 186 team-games with weekly rows: carries 5,065 vs 5,125 official (98.8%), targets 5,614 vs 5,653 (99.3%).
- Scrimmage plays inside the 20: 1,699. Named red-zone opportunities: 1,569; 1,531 carry a player id. Inside the 5: 427; 415 with an id.
- As-of rows 2,407; snap share found for 2,373; twin clipped at 1.0 on 122.
- Snap test: 18,617 RB/WR/TE touchdown rows 2022–2026, 18,357 with snap history, 14,513 test rows in 82 season-weeks.
  Brier 0.16982 → 0.16980. NO-touchdown cell (baseline NO 90%+): 341 legs, predicted 90.87%, hit 93.26%.
- 2026 test: 1,017 joined rows in 86 games; 655 test rows (weeks 13–16) in 49 games; baseline Brier 0.17847.
- Quotes: 551 markets, 527 player markets, 497 joined, 88 graded.
- Shadow: 289 rows, 20 teams, statuses `OK_PROXY` 26, `OK_PROXY_STALE` 260, `NO_SNAP_HISTORY` 3; 34 keys per row.

## Traps

- **Week 15 play text is missing** (one game of sixteen in `data/raw/grading`). 260 of 289 shadow rows are stale by a week.
- The CLA-134 note "carries 5,125 = 5,125" compared play-text carries on 188 team-games with official carries on 186.
  On matching rows the play text is 60 short (kneel-downs are official carries).
- The two December 26 games are not in the weekly file, so their names have no `pid`. Grade them by name key, not by id.
- `capture` on a D/ST ticker (`...-KCKCDST-1`) returns nothing; wrap it in `[ ... ?] | .[0]` and skip nulls.
- A jq check that indexed `$W["K.O'Neil"]` was refused by the runner. Select with `test("^K\\.O.Neil")` instead.
- `date` inside a parallel batch prints the batch start. The session took about 25 minutes and 40 turns.

## Pipeline

### P1 and P3 (unchanged from CLA-134)

`espn_rz_raw.jsonl` and `rz_tg.jsonl` are built with programs P1 and P3 of `../CLA-134_scripts/README.md`, with the
output paths changed to this folder and `pgt.jsonl` read from `../CLA-134_scripts/`.

### S0. Snap rows

```
cat data/raw/nfl_v2/snap_counts_2020.csv data/raw/nfl_v2/snap_counts_2021.csv data/raw/nfl_v2/snap_counts_2022.csv data/raw/nfl_v2/snap_counts_2023.csv data/raw/nfl_v2/snap_counts_2024.csv data/raw/nfl_v2/snap_counts_2025.csv data/raw/nfl_v2/snap_counts_2026.csv | jq -R -c 'def nk: ascii_downcase | gsub("[^a-z]"; "") | sub("(jr|sr|iii|ii|iv)$"; ""); split(",") | select(.[0] != "game_id") | select(.[7] == "QB" or .[7] == "RB" or .[7] == "FB" or .[7] == "WR" or .[7] == "TE") | select((.[10] | tonumber) > 0) | {src: "sn", g: .[0], s: (.[2] | tonumber), gt: .[3], w: (.[4] | tonumber), tm: .[8], nk: (.[5] | nk), pos: .[7], os: (.[10] | tonumber), op: (.[11] | tonumber)}' > $D/sn.jsonl
```

### F2. As-of feature builder (the core)

Inputs are dispatched by a field only one file has: `gid` (team-games), `pid` + `nm` (weekly rows), `src == "sn"`, `gameday` (schedule).

```
grep -h "\"s\":2026" research/claude_architect/reports/CLA-134_scripts/pgt.jsonl $D/sn.jsonl | cat $D/rz_tg.jsonl - research/claude_architect/reports/CLA-221_scripts/sched_2026.jsonl | jq -s -c 'def nk: ascii_downcase | gsub("[^a-z]"; "") | sub("(jr|sr|iii|ii|iv)$"; ""); def clip01: if . < 0 then 0 elif . > 1 then 1 else . end; (map(select(.gid != null))) as $E | (reduce (.[] | select(.pid != null and .nm != null)) as $r ({}; .[$r.pid] = {nk: ($r.nm | nk), nm: $r.nm})) as $PN | (reduce (.[] | select(.src == "sn")) as $r ({}; .[$r.tm + "|" + $r.nk] |= ((. // []) + [{w: $r.w, op: $r.op, os: $r.os}]))) as $SN | ($E | group_by(.tm) | map({key: .[0].tm, value: sort_by(.w)}) | from_entries) as $TH | .[] | select(.gameday != null and .w <= 16) | . as $gm | ($gm.away, $gm.home) as $tm | (($TH[$tm] // []) | map(select(.w < $gm.w)) | .[-6:]) as $h | select(($h | length) >= 2) | ($h | map(.erz) | add) as $Trz | ($h | map(.e10) | add) as $T10 | ($h | map(.e5) | add) as $T5 | ($h | map(.ecar + .etgt) | add) as $Tall | ($h | map(.pls[] | select(.pid != null)) | group_by(.pid) | map({pid: .[0].pid, n: .[0].n, pos: .[0].pos, gp: length, pall: (map(.car + .tgt) | add), prz: (map(.rzc + .rzt) | add), p10: (map(.xc + .xt) | add), p5: (map(.vc + .vt) | add)}))[] as $p | $PN[$p.pid] as $nm | ((if $nm then ($SN[$tm + "|" + $nm.nk] // []) else [] end) | map(select(.w < $gm.w)) | sort_by(.w) | .[-4:]) as $sh | (if ($sh | length) > 0 then (($sh | map(.op) | add) / ($sh | length)) else null end) as $sn4 | ($p.pall / $Tall) as $ash | (($p.prz + 15 * $ash) / ($Trz + 15)) as $rzs | (($p.p10 + 8 * $ash) / ($T10 + 8)) as $s10 | (($p.p5 + 5 * $ash) / ($T5 + 5)) as $s5 | {g: $gm.g, w: $gm.w, gameday: $gm.gameday, tm: $tm, opp: (if $tm == $gm.away then $gm.home else $gm.away end), pid: $p.pid, sn: $p.n, nm: ($nm.nm // null), pos: $p.pos, z: {ng: ($h | length), lastw: $h[-1].w, gp: $p.gp, Tall: $Tall, Trz: $Trz, T10: $T10, T5: $T5, pall: $p.pall, prz: $p.prz, p10: $p.p10, p5: $p.p5, ash: $ash, rzs: $rzs, s10: $s10, s5: $s5, conc: ($rzs / $ash), conc5: ($s5 / $ash), sn4: $sn4, sn_n: ($sh | length), sn1: ($sh[-1].op // null), sn_lastw: ($sh[-1].w // null), rz_snap_est: (if $sn4 != null then (($sn4 * (($rzs / $ash) | sqrt)) | clip01) else null end), i5_snap_est: (if $sn4 != null then (($sn4 * (($s5 / $ash) | sqrt)) | clip01) else null end)}}' > $D/rzsnap_asof.jsonl
```

### X1. Exact tier on a JSONL export (reference for the participation join)

Input: play-by-play rows already joined to participation, **pre-filtered to the window** (earlier games of one team).

```
jq -s -c '[.[] | select(.play_type == "run" or .play_type == "pass") | select((.qb_kneel // 0) != 1 and (.qb_spike // 0) != 1 and (.two_point_attempt // 0) != 1) | select(.yardline_100 != null and .posteam != null and .offense_players != null and .offense_players != "")] as $P | ($P | length) as $Tall | ($P | map(select(.yardline_100 <= 20)) | length) as $Trz | ($P | map(select(.yardline_100 <= 10)) | length) as $T10 | ($P | map(select(.yardline_100 <= 5)) | length) as $T5 | [$P[] | . as $p | ($p.offense_players | split(";") | map(gsub("\\s"; "")) | map(select(length > 0)))[] as $id | {id: $id, y: $p.yardline_100}] | group_by(.id) | map({player_id: .[0].id, all: length, rz: (map(select(.y <= 20)) | length), i10: (map(select(.y <= 10)) | length), i5: (map(select(.y <= 5)) | length)} | (.all / $Tall) as $gs | . + {team_all: $Tall, team_rz: $Trz, team_i10: $T10, team_i5: $T5, game_snap_share: $gs, rz_snap_share: ((.rz + 15 * $gs) / ($Trz + 15)), i10_snap_share: ((.i10 + 8 * $gs) / ($T10 + 8)), i5_snap_share: ((.i5 + 5 * $gs) / ($T5 + 5))})' window_plays.jsonl
```

### Q1. Kalshi touchdown quotes

```
jq -c '.fetched_at as $ft | .data.events[] | .event_ticker as $ev | .markets[] | {src: "q", ev: $ev, ticker, sub: .yes_sub_title, yb: ((.yes_bid_dollars // "0") | tonumber), ya: ((.yes_ask_dollars // "1") | tonumber), na: ((.no_ask_dollars // "1") | tonumber), status, ft: $ft}' data/raw/weekend_football/20261226T1820/ce511473c69a4c0442e6730ffdceb357ce69802c1afecdb6968beb20e9b12036.json > $D/td_quotes.jsonl
```

Q2 (join and grade) parses the ticker with
`capture("^KXNFLTD-26DEC(?<dd>[0-9]{2})(?<gm>[A-Z]+)-(?<pc>[A-Z]+)(?<num>[0-9]+)-(?<th>[0-9]+)")`; the team is the first
three letters of `pc` when the game code starts or ends with them, else the first two (`JAC` → `JAX`, `LAR` → `LA`);
the name key is the rest of `pc`, matched to the upper-case letters of the play-text short name for week 16. A graded
row has `td` = touchdowns credited to that name in the play text of the settled game (rusher or target; returns are not counted).

## Backtests (definitions)

Shared: `lgt` = log-odds, `sig` = logistic. `fit2` fits `[a, c]` in `sig(lgt(p) + a + c * x)` by eight Newton steps
(text in `../CLA-134_scripts/README.md`, E2). Brier change `d = (y - q)^2 - (y - p)^2`, with
`SE = sqrt(C/(C-1) * sum_c (S_c - n_c * mean)^2) / N` over clusters `c`.

**E-A, snap share on touchdown legs (`wf_td_snap.jsonl`).** Rows: `kind: "p"` rows of `../CLA-134_scripts/tdpred.jsonl`
for RB/WR/TE (the baseline `p` is itself walk-forward by season). `sn4` = mean `op` over the player's last four snap
rows with `t < s*100 + w` and season `>= s - 1`; rows with fewer than two are dropped. `x = sn4 - 0.6`. For test season
S in 2023..2026, fit on rows with season < S. Cluster = season-week. Cells: NO-touchdown legs are rows with `p <= 0.10`
(baseline) or `q <= 0.10` (augmented); a NO leg hits when `y = 0`.

**Cells (`wf_td_snap_cells.json`).** Same fit, group ALL. Residual `e = pp - y` (NO hit minus NO predicted), cluster
`z = mean / SE` with `SE = sqrt(C/(C-1) * sum_c (S_c - n_c * mean)^2) / N`.

**E-B, 2026 red-zone and twin features (`wf_td_rz2026.jsonl`).** Rows: `rzsnap_asof.jsonl` (snap share present,
RB/WR/TE) joined to the 2026 `tdpred` rows on `g + "|" + pid`. Features: `lconc = ln(conc)`, `lconc5 = ln(conc5)`,
`rzest = rz_snap_est - 0.6`, `i5est = i5_snap_est - 0.6`, `sn4 = sn4 - 0.6`, `tilt_est = rz_snap_est - sn4`.
Test weeks 13–16, fit on earlier weeks. Cluster = game. `no85` is the cell `p <= 0.15`.

**Persistence.** Rows: as-of rows whose target game is covered, with `erz >= 3` in that game and the player holding at
least one opportunity in it. Target = the player's share of the team's named red-zone opportunities in the target game,
weight = `erz`. Weighted Pearson correlations and first-order partial correlations.

## Fixture checks (all true on 2026-12-27)

| Check | Fixture | What it proves |
|---|---|---|
| `t01`–`t09` | `fixture_espn_summary.json` | `WSH` → `WAS`; zone counts (11, 9, 5, 3 plays; 4 red-zone rushes; 1 unnamed throw); eligible-lineman trap; direct snap; apostrophe and `St.` names; boundaries at exactly 20 and 10 yards; sack counted as a team play with no name; interception target |
| `t10`–`t13` | `fixture_participation.jsonl` | exact tier: kneel, no-play, two-point try and plays without participation are dropped; `"a; c"` is split and trimmed; shares 15/18, 14/18, 10/18; the target game is not read |
| `t14` | calculator | snap offset: 0.10 at snap share 0.2 → 0.084407; at 0.6 → 0.100027 |
| `t15`–`t24` | `fixture_asof.jsonl` | window sums; shrunk shares 0.32, 4.6/13, 0.375; twin 0.758947 and 0.821584; **no look-ahead** (week-3 rows identical with and without the week-3 game and snaps); week 4 does use week 3; minimum two games; unmatched name has no row but stays in team totals; `Jr.` name join |

To rerun a check, run P1 / F2 / X1 on the fixture and compare with `tests/expected_*`.
