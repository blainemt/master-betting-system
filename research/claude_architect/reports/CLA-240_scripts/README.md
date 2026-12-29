# CLA-240 scripts: opponent shot-blocking rate (NHL-02), shadow prototype

Run from the repo root. Everything here reads JSON under `data/`, `research/nhl/` and other reports' extracts, and writes only into this folder. No SQLite database, parquet file or network source was opened. No production file was edited.

Report: `../cla-240_implementation_prototype_opponent_shot_blocking_rate.md`.

`python3` and `jq -f` are refused in the worker session. What that means for each file:

| File | Executed here? | How |
|---|---|---|
| `stage_a_block_events.jq`, `stage_b_asof.jq`, `stage_c_shadow.jq` | Yes, as inline one-line programs | Each file holds the program body that was pasted between single quotes. The files themselves were not run with `jq -f`. They contain no apostrophes and no comments |
| `tests/assertions.jq` | Yes, inline: 36 of 36 pass (`tests/assertions_result.json`) | same |
| `opp_block_rate.py`, `test_opp_block_rate.py` | **No** | Python port of the three stages, the box and target builders and a row validator (704 and 474 lines, 49 `test_` methods), written by a helper agent and reviewed by outline only. Run `python3 opp_block_rate.py --selftest` and `python3 -m unittest test_opp_block_rate` in a Python session first; both compare against the jq outputs in `tests/` |

Saved-program check: each `.jq` file has the same md5 as the text that was executed (newlines stripped on both sides): stage A `bcf04a2b157f6794e70035a454c5f7ae`, stage B `c69cb9bbd9aceb816d3abc60aabefc0f`, stage C `8ffb57b3399cfdecafdc5a0077a80e71`. Check with `tr -d '\n' < stage_a_block_events.jq | md5sum`.

Places where the Python port may differ from the jq (from the helper's notes; none is exercised by the fixtures):

- Row order. jq `to_entries` keeps insertion order, so `td` rows follow the order teams were first seen and `P` follows the roster sheet. The port does the same; the tests compare parsed rows in file order.
- jq evaluates `null <= 2` as true, so a play with no period number counts toward `p12_`. The port mirrors that.
- `r4` must round halves away from zero like jq `round`; Python's built-in `round` does not.
- A target with a null team or opponent raises in jq and returns "no history" in Python.
- `build_targets` takes the forward-day dates as a parameter (default December 26) where the jq builder hard-codes them.
- The validator adds two rules that follow from stage C: `opp_def` is null exactly when the status is `NO_OPP_HISTORY`, and `FORECAST_MISSING` is set exactly when `sog` is null.

`OUT` below stands for `research/claude_architect/reports/CLA-240_scripts` (type the path out; shell variables are refused in the runner). Keep one command under about 10,000 characters.

## Files

| File | Rows | Content |
|---|---:|---|
| `stage_a_games.jsonl` | 600 | Stage A. One row per 2026-27 NHL game (Sep 29 to Dec 22): `g`, `d`, `start`, `h`, `a`, `hg`, `ag`, `unk`, `H` / `A` (the home / away shooters' counts keyed `<group>_<type>`), `P` (one entry per dressed skater: `id`, `nm`, `t`, `pos`, `s`, `m`, `b`, `tb`, `bm`) |
| `box_lite.jsonl` | 493 | Compact box rows from `data/raw/nhl_box/*.json` (Oct 16 to Dec 26): team shots on goal, per-player `sog`, `pts`, `gl`, `as`, `blk`. Stage B uses only the games that have no play-by-play (the 11 games of Dec 26) |
| `targets_2026-12-27.jsonl`, `targets_2026-12-26.jsonl` | 323, 491 | One row per forecast player per scheduled game, from `data/raw/nhl_v2/schedule/<date>.json` + `data/predictions/nhl_<date>.json`: `tg: 1`, `lt` (1 = Dec 26 forward day), ids, team, opponent, home/away, start, forecast time, production shots pmf `sp` and points pmf `pp` |
| `stage_b_asof.jsonl` | 4,655 | Stage B. `k: "td"` 2,641 team-date rows (every team's defence features before each date), `k: "def"` 1,200 defence-game rows with the as-of features `f` and the game's realised counts `r`, `k: "pl"` 814 target rows with `own` (player sums) and `of` (opponent features) |
| `shadow_nhl02_2026-12-27.jsonl` | 323 | Stage C. Schema `cla240.nhl02.v1`, one row per player per scheduled game, today's slate |
| `shadow_nhl02_2026-12-26.jsonl` | 491 | Same for the Dec 26 forward day |
| `legs240.jsonl` | 59,916 | Model-side shots legs, rungs 1+ to 6+: `src` (`replay` = Nov 9 to Dec 21, 9,592 player-games from `CLA-150_scripts/pl150.jsonl`; `fwd` = Dec 26, 394 dressed players graded from the box), `pp` production probability the rung is reached, `pt` after the K = 600 tilt, `pc` after the K = 1200 tilt, `y`, `lab` (0 low, 1 mid, 2 high block), `idx`, `sfa` |
| `ft_dec26.jsonl` | 299 | Last pre-game tracker row for each Dec 26 `KXNHLPTS` leg (from `research/forward_tracker/log.jsonl`) |
| `kl240.jsonl` | 2,435 | Tracked Kalshi points legs with prototype features: 2,136 graded legs of Dec 3 to 21 (from `CLA-150_scripts/kl150.jsonl`, `i150` is that file's index) and 299 legs of Dec 26 graded here from box points (`w` null for 7 players who did not dress) |
| `placed240.jsonl` | 742 | Placed NHL points, goals and assists legs at 85c to 99c, Oct 29 to Dec 26 (from `CLA-212_scripts/legs_depth.jsonl`), team and opponent parsed from the ticker, prototype features |
| `res_parity_cla150.json`, `res_box_reconcile.json`, `res_validity.json`, `res_model_side.jsonl`, `res_kalshi_tracked.json`, `res_placed.json`, `res_dabble.json` | | Saved outputs of the analysis passes quoted in the report |
| `tests/fixture_pbp.json` | 1 game | Synthetic play-by-play, 12 plays, one per classification branch |
| `tests/fixture_stage_a_rows.jsonl`, `tests/fixture_targets.jsonl` | 14 + 8 | Twelve synthetic games AAA vs BBB with constant counts, two box rows (one a duplicate of a play-by-play game), eight targets |
| `tests/out_stage_a.jsonl`, `out_stage_b.jsonl`, `out_stage_c.jsonl` | 1, 58, 8 | jq outputs on the fixtures; the goldens the Python tests compare against |

Count keys in `H` / `A`: types `s` shot on goal or goal, `m` missed, `b` blocked by an opponent, `tb` blocked by a teammate. Groups: strength `ev`, `pp`, `sh`, `ot` (either net empty); shooter position `F`, `D`, `G`; even-strength score state `evL` (shooter leading), `evT`, `evR`; `p12` periods 1 and 2. Player keys: `s`, `m`, `b`, `tb` as a shooter, `bm` opponent attempts this player blocked.

## Run order

```
cat research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json | jq -c '<stage_a_block_events.jq body>' > OUT/stage_a_games.jsonl
cat data/raw/nhl_box/*.json | jq -c '<box builder below>' > OUT/box_lite.jsonl
cat data/raw/nhl_v2/schedule/2026-12-27.json data/predictions/nhl_2026-12-27.json | jq -c -n '<target builder below>' > OUT/targets_2026-12-27.jsonl
cat OUT/stage_a_games.jsonl OUT/box_lite.jsonl OUT/targets_2026-12-26.jsonl OUT/targets_2026-12-27.jsonl | jq -s -c '<stage_b_asof.jq body>' > OUT/stage_b_asof.jsonl
jq -c '<stage_c_shadow.jq body>' OUT/stage_b_asof.jsonl | jq -c 'select(.slate_date == "2026-12-27")' > OUT/shadow_nhl02_2026-12-27.jsonl
cat OUT/tests/fixture_pbp.json | jq -c '<stage A>' > OUT/tests/out_stage_a.jsonl
jq -s -c '<stage B>' OUT/tests/fixture_stage_a_rows.jsonl OUT/tests/fixture_targets.jsonl > OUT/tests/out_stage_b.jsonl
jq -c '<stage C>' OUT/tests/out_stage_b.jsonl > OUT/tests/out_stage_c.jsonl
cat OUT/tests/out_stage_a.jsonl OUT/tests/out_stage_b.jsonl OUT/tests/out_stage_c.jsonl | jq -s -c '<tests/assertions.jq body>'
```

Stage A over 600 games takes under a minute, stage B about ten seconds, stage C about one.

Box builder:

```
def tm($side; $ab): ([$side.forwards[], $side.defense[]] | map({id: (.playerId | tostring), bn: .name.default, t: $ab, pos: (if .position == "D" then "D" else "F" end), sog: (.sog // 0), pts: (.points // 0), gl: (.goals // 0), as: (.assists // 0), blk: (.blockedShots // 0), toi: .toi})); select(.gameState == "OFF" or .gameState == "FINAL") | {gb: 1, g: (.id | tostring), d: .gameDate, start: .startTimeUTC, h: .homeTeam.abbrev, a: .awayTeam.abbrev, hg: .homeTeam.score, ag: .awayTeam.score, hsog: .homeTeam.sog, asog: .awayTeam.sog, P: (tm(.playerByGameStats.homeTeam; .homeTeam.abbrev) + tm(.playerByGameStats.awayTeam; .awayTeam.abbrev))}
```

Target builder (dispatches on a field only one input has):

```
def kt: {"LA": "LAK", "NJ": "NJD", "SJ": "SJS", "TB": "TBL", "UTAH": "UTA"} as $M | ($M[.] // .); reduce inputs as $r ({ev: {}, pl: [], meta: null}; if ($r | has("gameWeek")) then reduce ($r.gameWeek[] | .date as $dd | .games[] | . + {dd: $dd}) as $e (.; .ev[($e.id | tostring)] = {d: $e.dd, start: $e.startTimeUTC, h: $e.homeTeam.abbrev, a: $e.awayTeam.abbrev}) else .meta = {generated: $r.generated, date: $r.date} | .pl = ($r.players | to_entries | map(.value)) end) | . as $S | $S.pl[] | . as $p | ($S.ev[($p.event_id | tostring)]) as $e | select($e != null) | ($p.team | kt) as $t | ($p.markets.player_shots_on_goal) as $sg | ($p.markets.player_points) as $pt | {tg: 1, lt: (if $e.d == "2026-12-26" then 1 else 0 end), d: $e.d, g: ($p.event_id | tostring), id: ($p.athlete_id | tostring), nm: $p.display, t: $t, opp: (if $e.h == $t then $e.a else $e.h end), ha: (if $e.h == $t then "home" elif $e.a == $t then "away" else null end), start: $e.start, pgen: $S.meta.generated, fa: ($sg.features_asof // null), sm: ($sg.mean // null), sp: ($sg.pmf // null), pp: ($pt.pmf // null)}
```

Tracker extract for one slate (last row logged before the start time, per leg):

```
grep -h "KXNHLPTS-26DEC26" research/forward_tracker/log.jsonl | jq -c 'select(.logged_at < .tip) | {l: .leg, tk: .ticker, sd: .side, th: .threshold, pl: .player, tm: .team, g: .teams, tip: .tip, la: .logged_at, mp: .model_p, cp: .cal_p, ask: .ask, bid: .bid}' | jq -s -c 'group_by(.l) | map(max_by(.la)) | .[]'
```

Placed-leg ticker parse (team and opponent from `KXNHLPTS-26DEC03BUFCGY-BUFJDOAN91-2`): split the six trailing characters of the game segment at 2 or 3 so that both halves are Kalshi team codes, take the half the player segment starts with as the team, map `LA`, `NJ`, `SJ`, `TB` to league codes. 742 of 742 legs resolved.

## Definitions

- Attempt: `shot-on-goal`, `goal`, `missed-shot` or `blocked-shot`, shootout plays dropped. Shooting side: the roster team of `shootingPlayerId` (else `scoringPlayerId`), never the event owner.
- Opponent block: a `blocked-shot` whose `details.reason` is not `teammate-blocked`. Teammate blocks stay in the attempt denominator.
- Block index of defence T before a date: `((bk + K * b_lg) / (af + K)) / b_lg`, `b_lg = lg.bk / lg.af`, all sums from strictly earlier dates. `idx` uses K = 600 (the CLA-150 value, which the frozen cuts refer to), `idx_cal` K = 1200 (best out-of-sample log loss, calibration slope 0.93 to 0.97).
- Variants: `idx_ev` even strength (K = 500), `idx_D` / `idx_F` by shooter position (250 / 400), `idx_l10` last ten games (300).
- Shots-allowed index: `((sf + sfb + 10 * s_lg) / (n + nb + 10)) / s_lg`, with box-only games included (`nb`, `sfb`). Attempts-allowed index `afa` the same on attempts, play-by-play games only.
- Labels (frozen at the CLA-150 cuts): `low_block` `idx < 0.981`, `high_block` `idx >= 1.027`. S1 `leaky_low_block`: `idx < 0.981 and sfa >= 1.020`.
- Tilt for a shooter: `F = (1 - b * idx - m) / (1 - b - m)`, position priors `(b, m)` = (0.2205, 0.2690) forwards, (0.365, 0.2261) defencemen. Tilted pmf `p'(x) = p(x) * F^x / Z`. `sog_tilt` uses `idx`, `sog_tilt_cal` uses `idx_cal`.
- Status: `NO_OPP_HISTORY` (no state), `THIN_OPP_SAMPLE` (under 10 play-by-play games; sums logged, no label or tilt), `OK_STALE` (the opponent has a later game known only from the box), `OK`.

## Golden values (real data)

| Check | Value |
|---|---|
| Stage A games / player rows / unknown shooters | 600 / 21,620 / 0 |
| Shots on goal, misses, opponent blocks, teammate blocks | 32,948 / 17,106 / 16,470 / 1,485 |
| Blocks credited to a roster blocker | 16,466 |
| `H` / `A` maps identical to `CLA-150_scripts/tg150.jsonl` | 600 of 600 games |
| Stage B defence sums identical to `CLA-150_scripts/gf150.jsonl` | 1,200 of 1,200 defence-games; index maximum absolute difference 0 on 1,168 |
| Box against play-by-play, 964 team-games | blocks identical on 932, within one on 960 (13,031 against 13,064); team shots identical on 915, never off by more than 2 |
| Stage B rows | 2,641 `td`, 1,200 `def`, 814 `pl` |
| League block share before Dec 27 | 0.24217 |
| Team index range before Dec 27 (K = 600 / K = 1200) | 0.895 to 1.103 / 0.915 to 1.083 |
| Shadow rows Dec 27 / games / top-level keys | 323 / 7 / 25 |
| Status Dec 27 | OK 206, OK_STALE 117 |
| Flags Dec 27 | HIGH_BLOCK_OPP 138, LOW_BLOCK_OPP 141, S1_LEAKY_LOW_BLOCK 95, STALE_OPP_WINDOW 117, STALE_PLAYER_WINDOW 90, NO_PLAYER_HISTORY 7, POS_DEFAULTED 7 |
| Shadow rows Dec 26 | 491, all OK |
| Fixture assertions | 36 of 36 |

## Scoring helpers

Date- or game-clustered mean and standard error (`kf` is the cluster key):

```
def cs(f; kf): length as $n | if $n == 0 then {m: null, se: null} else ((map(f) | add) / $n) as $m | (group_by(kf) | map((map(f) | add) - length * $m)) as $dd | ($dd | length) as $C | {m: $m, se: (if $C > 1 then ((($dd | map(. * .) | add) * $C / ($C - 1) | sqrt) / $n) else null end)} end;
```

Model-side bands on `legs240.jsonl` (`q` is the probability the leg wins): YES floor `pp >= 0.9`; NO ceiling `0.9 <= 1 - pp < 0.97` and `1 - pp >= 0.97`; YES mid `0.6 <= pp < 0.9`; NO mid `0.6 <= 1 - pp < 0.9`; YES tail `0.03 <= pp < 0.25`. Replay rows cluster by date, forward rows by game.

Real-leg base filter on `kl240.jsonl`: `.w != null and .lab != null and .sd == "no" and .ask >= 0.9 and .ask < 1`; game key `d + "|" + sorted(tm, opp)`. Expanding shift rule: for each date the logit shift for flagged legs is `logit((hits + 2) / (n + 4)) - logit(mean mid)` over flagged legs on earlier dates, zero until 20 exist.

## Traps met

- An assertion of mine expected ten attempts in the fixture game; the true count is nine (the unknown-shooter play is not an attempt for either side). The stage was right and the assertion was wrong.
- `reduce (["h","H"], ["a","A"])[] as $s` iterates the strings, not the pairs. Drop the `[]`.
- `kl150.jsonl` rows carry a ticker in `k`, and stage B rows carry the row kind in `k`. Dispatch on `.k == "td"` first, then on fields only one file has (`gb`, `tk`, `bi`, `tg`).
- The play-by-play folder ends Dec 22. The league was off Dec 23 to 25, so only the 11 games of Dec 26 are box-only today; 117 of 323 rows on the Dec 27 slate are `OK_STALE`.
- The box credits blocks to the blocker and matches the opponent-block count (teammate blocks are not credited), but it has no missed shots, so it cannot update the attempt denominator.
- Seven forecast players on the Dec 27 slate have never appeared on a 2026-27 roster sheet; they default to forward priors and carry `POS_DEFAULTED`.
- `date` showed 18 minutes at the point the run felt 40 minutes old.
