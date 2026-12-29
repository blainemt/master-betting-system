# CLA-233 — Implementation Prototype: Drives and Paint Touches (NBA-06)

**Author:** Claude Architect, Worker 6 · **Date:** 2026-12-27 (run 06:17–06:55 PT) · **Sport scope:** NBA only. The statistic has no counterpart in NFL, NHL, NCAAF or MLB, and the NCAAB rim-attempt analogue was already tested and rejected in CLA-143. Nothing outside the six core sports was read.
**Status:** research / shadow prototype. No production file edited, no database opened, no bet, RFQ, commit or push.
**Evidence tags:** [V] produced by a program run in this session · [R] read from an earlier report, not re-run · [U] unverified.

---

## 0. Verdict

**A working pipeline exists, ran today, and writes a shadow file the three consumers can read. It should ship as a log-only feed. Nothing in it should change a leg, a rung, a price or a stake.**

1. **What was built.** Three jq stages turn ESPN play-by-play into (A) drive, paint and shooting-foul counts per player-game, (B) strictly-prior features for any target date, and (C) shadow rows under schema `cla233.nba06.v1`. Today's file has 424 player rows for the 12 games of the December 27 slate [V].
2. **What ran and what did not.** The jq stages ran on all 344 games on disk and on synthetic fixtures; 41 of 41 fixture assertions pass [V]. The Python port (`drive_paint_touches.py`, 1,189 lines, with an 859-line unittest file of 88 test methods) was **written but never executed**: `python3` is refused in this runner. A helper agent wrote it from the jq programs; I read its three stage functions and the validator against the jq and found no difference in logic, but reading is not running. Run its self-test before relying on it.
3. **The true statistic is still not on disk.** NBA tracking drives, touches and paint touches are absent (`data/raw/nba_tracking/` holds an archive notice) and web access is withheld. The prototype computes the play-by-play twin from CLA-143: drives that end in a shot, and paint shots plus paint shooting fouls. It carries null placeholders and a loader contract for the real fields.
4. **The prototype reproduces the earlier study exactly.** On the 5,170 player rows it shares with CLA-143, every core feature matches with a maximum absolute difference of 0. The 90%+ leg counts match too (1,890 NO, 613 YES) [V].
5. **It covers every real leg.** A date-based join reaches all 13,215 Kalshi NBA legs of Dec 3–25, 13,051 of them with five or more earlier games. CLA-143 reached 10,532. The 2,519 added legs (Dec 22, 23 and 25) had never been scored against these flags, so they are a clean holdout. Placed `*PROT` legs go from 218 matched to 375 of 376, and graded Dabble legs from 249 to 392 [V].
6. **The pre-registered flag does not hold on the holdout.** Flag S1 says a 90%+ NO ceiling on a top-tercile foul-drawer hits at least 3 points under its mid, and a bottom-tercile one does not. On the holdout the flagged legs ran 1.1 ± 1.8 points under the mid and the bottom tercile ran 0.9 ± 2.7 under: no separation. The flagged-minus-unflagged gap by window is −5.1, −1.7, −0.6 points [V].
7. **No rule built from earlier dates beats the mid.** Eight expanding walk-forward shift rules were scored on real 90%+ legs. The S1 rule moves Brier from 0.058574 to 0.058586 (+0.000012 ± 0.000248). None improves it [V].
8. **Protected floors and Dabble: no ordering by flag.** 192 placed `*PROT` legs at 90c+ hit 87.0% against a 93.3% mean ask, and the drive, paint and foul-drawing terciles do not sort that shortfall. Dabble cells hold 16 to 53 legs each [V].
9. **No forward data exists yet.** No box score or graded tracker leg after December 25 is on disk. The S1 forward test has 0 of its required legs [V].
10. **One data problem needs an owner.** ESPN summaries are missing for the December 22, 23, 24 and 26 slates. 332 of today's 351 eligible rows are marked `OK_STALE` for that reason [V].

**Decision:** ship the feed as shadow only (`promoted=false`, `action=NONE`, 0.0 pp, $0.00 on every row). Keep S1 as a watch flag under the CLA-143 forward test, and add an interim futility look (section 9).

---

## 1. Scope, inputs and limits

**Tools.** `python3`, DuckDB and `jq -f` are refused in this runner. Every number below comes from single-line inline `jq` programs. The programs are saved as `.jq` files and in `CLA-233_scripts/README.md`.

| Source | Content | Size [V] |
|---|---|---|
| `data/raw/nba_v2/summary/*.json` | ESPN summaries 2026-27: play-by-play (shot type, shot coordinates, foul type and location), box score | 344 completed games, 49 slates, Oct 20 – Dec 25 |
| `data/raw/nba_v2/scoreboard/2026-12-27.json` | Today's schedule | 12 games |
| `data/predictions/nba_2026-12-27.json` | Production forecast file (built 08:01 UTC): players, teams, injury status, projected minutes | 424 players |
| `CLA-053_scripts/nba_panel_box.jsonl` | Real Kalshi NBA legs: last pre-tip ask and bid, result | 13,215 legs, 17 dates, four markets |
| `CLA-143_scripts/feat143_all.jsonl`, `legs143.jsonl` | The earlier walk-forward study's feature rows and its leg join | 5,170 player rows; 10,532 joined legs |
| `CLA-102_scripts/prot_yes_joined.jsonl` | Placed `*PROT` YES legs, Dec 21–25 | 376 legs (5 void) |
| `CLA-088_scripts/legs_u.jsonl` | Dabble slip legs with grades and model probability | 523 NBA rows, 476 graded |

**Standing rules.** Protected Picks stays on for every Kalshi parlay and `*PROT` stays mandatory on every YES player prop. Dabble slips stay at exactly 16 legs. When a safer ceiling rung is at its exposure cap, the answer is a different player, not a tighter rung. Hit probability and calibration come first; quote EV ranks nothing here. The schema has no field that could express a departure from any of these.

**Limits that bound every claim.**
- One partial season. 17 real-leg dates, of which the holdout has 3. With 3 date clusters a date-clustered error is close to meaningless, so holdout cells also show player- and game-clustered errors.
- About 100 cells and 8 rules were computed in this session with no multiplicity correction.
- The twin is not the tracking statistic. It sees only drives that end in a shot and paint touches that end in a shot or a shooting foul. Tracking counts every drive, about 2.5 times as many [R].
- Real-leg rows are tracked quotes, many rungs per player-game sharing one outcome. Only clustered errors mean anything.
- The holdout legs were on disk when CLA-143 ran. They are untouched by that study's analysis, and the flag cuts were frozen on rows dated before December 3, but they are not forward data and do not count toward promotion.

---

## 2. Feature definitions

### 2.1 Stage A — counts per player-game

Field-goal plays are those with `shootingPlay == true`, a type that does not contain "Free Throw", and a credited shooter. ESPN half-court coordinates are in feet; the hoop sits at about (25, 1.5).

| Count | Rule |
|---|---|
| `drv`, `drvm` | Attempts and makes whose play type contains "Driving" |
| `pfa`, `pfm` | Two-point attempts and makes with 17 ≤ x ≤ 33 and −6 ≤ y ≤ 14 (the lane, baseline to free-throw line) |
| `ra`, `ram` | Two-point attempts and makes within 4.5 ft of the hoop (inclusive) |
| `apa` | Assists on paint makes, credited to the passer |
| `trips` | Free-throw trips: a play typed "Free Throw - 1 of N" with a credited shooter |
| `sft` | Trips that follow a "Shooting Foul" play. That play lists only the fouler, so the drawn foul goes to the shooter of the next "1 of N" free throw |
| `sftp2` | Those trips where the foul was located in the lane and N ≥ 2: a fouled miss in the paint, which leaves no field-goal attempt in the log |

Paint-touch twin = `pfa + sftp2`. Each row also carries the same ten counts for the player's team (`tm`) and the opponent (`otm`).

Checks on real data [V]: 688 team-games average 41.55 paint attempts, 18.10 driving attempts and 10.15 shooting-foul trips out of 12.91 trips. These equal the CLA-143 figures (41.6, 18.1, 10.1 of 12.9) [R].

### 2.2 Stage B — as-of features

**Slate date** = calendar date of (tip time in UTC minus 10 hours). **As-of rule:** a row on slate *S* uses only games on slates strictly earlier than *S*. All rows of a slate are emitted before the state is updated, and target rows never update it.

Notation: Σ is the player's sum over earlier games; L is the league sum over earlier team-games; LM = 240 × league team-games (player-minutes).

| Field | Formula | Catalog item it stands for |
|---|---|---|
| `drive36` | (Σdrv + 100·L.drv/LM) / (Σmin + 100) × 36 | Drives per 36 |
| `paint36` | (Σ(pfa + sftp2) + 100·(L.pfa + L.sftp2)/LM) / (Σmin + 100) × 36 | Paint touches per 36 |
| `sfd36` | (Σsft + 100·L.sft/LM) / (Σmin + 100) × 36 | Shooting fouls drawn per 36 |
| `dfr` | (Σsft + 30·L.sft/(L.pfa + L.sft)) / (Σpfa + Σsft + 30) | Foul-drawing frequency on rim attacks |
| `ppd` | (2·Σdrvm + 20·(2·L.drvm/L.drv)) / (Σdrv + 20) | Points per driving shot |
| `rim36`, `apa36` | same form as `drive36` on `ra`, `apa` | — |
| `pshare` | (Σpfa + 9.4) / (Σfga + 20) | Paint share of attempts |
| `drive36_l10`, `paint36_l10`, `sfd36_l10` | same forms over the last 10 games only | Recency variant (untested in CLA-143) |
| `mup` | (Σpts + 100·L.pts/LM) / (Σmin + 100) × pm, with pm = ½·mean(last 5 minutes) + ½·mean(minutes) | Scoring-volume control |
| `opa`, `odrv`, `osf` | ln of the opponent's paint attempts, driving attempts, shooting-foul trips allowed per game over the league rate, 5-game shrink; null under 5 opponent games | Opponent allowance |
| `opm` | ln of the opponent's paint FG% allowed over the league rate | — |

League rates before today's slate [V]: 2.71 driving shots, 7.23 paint touches and 1.52 shooting-foul trips per 36 player-minutes.

### 2.3 Stage C — status, terciles and flags

| Status | Rule |
|---|---|
| `NO_HISTORY` | no earlier game on disk |
| `THIN_SAMPLE` | fewer than 5 earlier games (the CLA-143 rule the cuts were frozen under) |
| `OK_STALE` | otherwise, if the player's or the opponent's last on-disk game is more than 3 days before the slate |
| `OK` | otherwise |

Cuts are the CLA-143 values, frozen there on rows dated before December 3 with 18+ projected minutes. Recomputed here on 2,079 such rows they come out at 1.940 / 3.081, 5.996 / 8.324 and 1.175 / 1.748 [V]. The opponent cuts are new and were taken from the same pre-December-3 rows.

| Flag | Rule | Note |
|---|---|---|
| `DRIVER_HI` / `DRIVER_LO` | `drive36` ≥ 3.08 / < 1.94 | player flags need status `OK` or `OK_STALE` |
| `PAINT_HI` / `PAINT_LO` | `paint36` ≥ 8.34 / < 5.99 | |
| `FOULDRAW_HI` / `FOULDRAW_LO` | `sfd36` ≥ 1.75 / < 1.17 | |
| `S1_NO_CEILING_WATCH` | same condition as `FOULDRAW_HI` | the CLA-143 pre-registered flag; it applies only when the candidate leg is a NO ceiling |
| `OPP_PAINT_OPEN` / `OPP_PAINT_SHUT` | `opa` ≥ +0.0262 / < −0.0214 | opponent-level, set on any status |
| `STALE_PLAYER_WINDOW`, `STALE_OPP_WINDOW` | last on-disk game more than 3 days old | |
| `TEAM_CHANGED` | forecast team differs from the team of the player's last on-disk game | |
| `POS_DEFAULTED` | no on-disk game, position set to F | |
| `LISTED_OUT` | forecast injury status is Out | |

Flags are evaluated on unrounded values; the row stores four decimals.

---

## 3. The prototype

All files are in `research/claude_architect/reports/CLA-233_scripts/`.

```
ESPN summaries ──stage_a_drive_paint.jq──► stage_a_pg.jsonl (7,578 player-games)
scoreboard + forecast file ──────────────► targets_<slate>.jsonl (424)
           both ──stage_b_asof.jq────────► stage_b_asof.jsonl (history rows + targets)
                  stage_c_shadow.jq──────► shadow_nba06_<slate>.jsonl (cla233.nba06.v1)
```

| Component | Ran here? | Check |
|---|---|---|
| Stage A, B, C jq programs on real data | Yes | golden values in the scripts README |
| Same programs on synthetic fixtures | Yes | 41 of 41 assertions (`tests/assertions.jq`) |
| Backtest passes (section 6) | Yes | programs and filters in the README |
| `drive_paint_touches.py` (stages, validator, target builder, exact-tier loader) | **No** | `--selftest` compares with the jq goldens |
| `test_drive_paint_touches.py` | **No** | |
| Exact tier on real NBA Stats data | **No** | no data; fixture only, inside the unexecuted Python tests |

Core logic (the same in jq and in the port):

```
rows = sort_stable(stage_a_rows + targets, key=slate)
state = {players: {}, teams: {}, league: {}}
for slate_group in group_by_slate(rows):
    for r in slate_group:                       # history rows and targets alike
        emit(features(r, state))                # state holds earlier slates only
    for r in slate_group if r is not a target:  # update after the whole slate is emitted
        state.players[r.id] += r.counts, r.minutes, r.points; keep last 10 and last 5 games
        state.league        += player-level sums (points, driving makes, paint fouled misses)
    for each (game, team) among those rows:
        state.teams[t] += own paint / drive / foul counts and the opponent's (allowed)
        state.league   += team-level sums; team-games += 1
```

Python entry point, once Python is available:

```
python3 research/claude_architect/reports/CLA-233_scripts/drive_paint_touches.py --selftest
python3 research/claude_architect/reports/CLA-233_scripts/drive_paint_touches.py \
  --summaries 'data/raw/nba_v2/summary/*.json' \
  --scoreboard data/raw/nba_v2/scoreboard/2026-12-27.json \
  --predictions data/predictions/nba_2026-12-27.json \
  --out research/claude_architect/reports/CLA-233_scripts/shadow_nba06_2026-12-27.py.jsonl
```

The script is specified to refuse an output path outside `research/claude_architect/reports/`, to refuse any `.db`, `-wal` or `-shm` input, and to call `validate_row` on every row before writing.

---

## 4. Unit tests

### 4.1 Fixtures

| Fixture | Content | Purpose |
|---|---|---|
| `tests/fixture_summary.json` | One synthetic game, 25 plays, tip 00:30 UTC | one play per classification branch; a did-not-play row and a zero-minute row |
| `tests/fixture_stage_a_rows.jsonl` | 12 games AAA vs BBB with constant per-game counts (63 rows) | every expected value can be derived by hand |
| `tests/fixture_targets.jsonl` | 8 targets | high driver, listed-Out big, low-usage forward, opposing guard, a traded 3-game player, an unknown player, a stale target 12 days on, and a target on a game slate (leak guard) |

### 4.2 Assertions executed against the jq pipeline [V]

41 of 41 pass. Examples with the hand-derived expectation:

| Test | Expectation |
|---|---|
| A03 driver | a made driving layup, a missed driving floater in the lane and a paint shooting foul with two shots: counts `[2,1,2,1,1,1,0,1,1,1]` in the order `drv, drvm, pfa, pfm, ra, ram, apa, sft, sftp2, trips` |
| A04 exclusions | a three-pointer plotted inside the lane box is not a paint attempt; a bonus trip after a personal foul is a trip but not a shooting-foul trip; a technical free throw is ignored; an assist on a non-paint make is not a paint assist |
| A05 and-one | a made layup plus one free throw counts a shooting-foul trip but not a fouled miss; a blocked driving layup still counts as a drive and a paint attempt |
| A07 edges | (17, 14) is inside the lane; x = 33.5 is outside; a shooting foul with no coordinate is not a paint foul |
| A08 rim radius | a tip at (25, 6) is exactly 4.5 ft out and counts |
| B05 `drive36` | 12 games: (72 + 100·120/5760) / 460 × 36 = 5.7978 |
| B07 opponent allowance | ln((240/17)/12) = +0.1625 for players facing BBB; ln((168/17)/12) = −0.1942 for players facing AAA |
| B08 leak guard | a target on the slate of game 12 sees 11 games and 330 minutes |
| B09 last-ten window | (60 + 100·120/5760) / 400 × 36 = 5.5875 |
| B10 targets do not update state | a target 12 days later still sees 12 games; history minutes sum to 1,710 |
| C06 just under the cut | `sfd36` 1.7227 → middle tercile, no `FOULDRAW_HI` |
| C07 thin sample | 3-game traded player: `THIN_SAMPLE`, terciles null, flags `OPP_PAINT_OPEN, STALE_PLAYER_WINDOW, TEAM_CHANGED` |
| C08 unknown player | `NO_HISTORY`, tier `none`, flags `OPP_PAINT_OPEN, POS_DEFAULTED`; "Zed O'Neal-Nine Jr." on AAA → `player_key` `zed oneal nine`, Kalshi prefix `AAAZONEALNINE` |
| C02 inert fields | every row: `promoted=false`, `action=NONE`, 0 adjustment, 0 dollars, 33 keys, 27 feature keys |

**The fixtures caught a real defect.** The first stage B wrote `pos_known: ($r.pos_known // null)`. jq's `//` treats `false` as missing, so an unknown player's `false` became `null` and `POS_DEFAULTED` never fired, on the fixture or on the 32 unknown players in today's file. Stage B now passes the value through, both outputs were regenerated, and the flag appears on 32 rows [V].

### 4.3 Python test file (not executed)

`test_drive_paint_touches.py` restates the assertions above, checks equality with the three jq golden files, and adds: a rounded-cut test (an unrounded `sfd36` of 1.74996 stores as 1.75 and must not raise `FOULDRAW_HI`); validator rejections (`promoted=true`, `action=VETO`, non-zero adjustment, non-zero dollars, `sport=SOCCER`, unknown flag, extra key, an exact field on a twin row, a player flag on a thin row, S1 without `FOULDRAW_HI`); exact-tier cases; parity with `stage_a_pg.jsonl` on a real game and validation of all 424 rows of today's file. None of this has run.

The file holds 88 test methods in seven classes (stage A, stage B, stage C, validator, exact tier, targets and guards, real data). The port is 1,189 lines, imports only the standard library, has no SQLite import, and refuses any path ending in `.db`, `-wal`, `-shm`, `.sqlite` or `.sqlite3`.

Known places where the port can differ from the jq programs, all on malformed input that the 344 games on disk do not contain [U until run]:

| Case | jq | Python port |
|---|---|---|
| Box-score cell that is not a number | `tonumber? // 0` | a regex decides whether the text is a number, else 0 |
| Play with no team id, or a game with one team block | error | team `"NA"`, opponent null |
| A logarithm of zero (needs a league sum of zero, so only on a near-empty history) | `log` gives −infinity | `math.log` raises |
| Tercile flags that disagree with the stored tercile | not checked | the validator rejects the row |

The first run in a Python session should diff the Python shadow file against `shadow_nba06_2026-12-27.jsonl` (T1) before anything reads the Python output.

---

## 5. Shadow-output schema `cla233.nba06.v1`

One JSON object per line, one row per player per scheduled game, 33 keys in fixed order.

| Field | Type | Meaning |
|---|---|---|
| `schema_version` | string | `cla233.nba06.v1` |
| `generated_at_utc` | string | build time |
| `sport` | string | always `NBA` |
| `slate_date`, `espn_event_id`, `tip_utc` | string | schedule |
| `team`, `opponent`, `home_away` | string | ESPN codes (`GS`, `NY`, `SA`, `UTAH`, `NO`, `WSH`) |
| `kalshi_teams` | string | away + home in Kalshi codes (`OKCHOU`), as in the ticker's game segment |
| `player_id`, `player_name` | string | ESPN athlete id and display name |
| `player_key` | string | lower case; periods and apostrophes removed; hyphen to space; `jr/sr/ii/iii/iv` dropped |
| `kalshi_player_prefix` | string | Kalshi team + first initial + surname, upper case; the ticker's player segment is this plus a jersey number or a letter code |
| `position` | string | ESPN G / F / C |
| `tier` | string | `pbp_twin`, `tracking_exact` or `none` |
| `status` | string | section 2.3 |
| `asof_last_player_slate`, `asof_last_opp_slate`, `days_since_player_game`, `days_since_opp_game`, `games_prior`, `minutes_prior` | string / int | freshness and depth of each input |
| `features` | object, 27 keys | `drive36, paint36, sfd36, rim36, apa36, dfr, ppd, pshare, drive36_l10, paint36_l10, sfd36_l10, score_mean_ctrl, lg_drive36, lg_paint36, lg_sfd36, opp_paint_allow, opp_drive_allow, opp_sfoul_allow, opp_paint_fg_allow, opp_games_prior, n_drive_shots_prior, n_paint_touch_prior, n_sfoul_trips_prior` and four `*_exact` keys that are null unless `tier = tracking_exact` |
| `terciles` | object | `drive`, `paint`, `fouldraw`: 0, 1, 2, or null when the status is thin |
| `context` | object | `injury_status`, `projected_minutes`, `forecast_generated` copied from the forecast file |
| `flags` | list | section 2.3 |
| `applies_to` | list | `KXNBAPTS`, `KXNBAPTSPROT`, `KXNBAAST`, `KXNBAASTPROT`, `KXNBAREB`, `KXNBAREBPROT`, `KXNBA3PT`, `KXNBAPRA` and seven Dabble points / assists markets |
| `promoted` | bool | always `false` |
| `action` | string | always `NONE` |
| `leg_adjust_pp` | float | always `0.0` |
| `max_stake_change_usd` | float | always `0.0` (dollars) |
| `notes` | string | plain-language caveat |

Sample row from today's file (features abridged):

```json
{"schema_version": "cla233.nba06.v1", "generated_at_utc": "2026-12-27T14:36:08Z", "sport": "NBA",
 "slate_date": "2026-12-27", "espn_event_id": "401910195", "tip_utc": "2026-12-27T20:30Z",
 "team": "OKC", "opponent": "HOU", "home_away": "away", "kalshi_teams": "OKCHOU",
 "player_id": "4278073", "player_name": "Shai Gilgeous-Alexander", "player_key": "shai gilgeous alexander",
 "kalshi_player_prefix": "OKCSGILGEOUSALEXANDER", "position": "G", "tier": "pbp_twin", "status": "OK_STALE",
 "asof_last_player_slate": "2026-12-25", "asof_last_opp_slate": "2026-12-20",
 "days_since_player_game": 2, "days_since_opp_game": 7, "games_prior": 22, "minutes_prior": 747,
 "features": {"drive36": 4.6558, "paint36": 11.5641, "sfd36": 3.0274, "dfr": 0.2382, "ppd": 0.9997,
              "sfd36_l10": 3.1174, "score_mean_ctrl": 29.1547, "lg_drive36": 2.7148,
              "opp_paint_allow": -0.0258, "n_drive_shots_prior": 102, "n_paint_touch_prior": 252,
              "drives_per36_exact": null, "...": "..."},
 "terciles": {"drive": 2, "paint": 2, "fouldraw": 2},
 "context": {"injury_status": "Out", "projected_minutes": 35.3549},
 "flags": ["DRIVER_HI", "PAINT_HI", "FOULDRAW_HI", "S1_NO_CEILING_WATCH", "OPP_PAINT_SHUT",
           "STALE_OPP_WINDOW", "LISTED_OUT"],
 "promoted": false, "action": "NONE", "leg_adjust_pp": 0.0, "max_stake_change_usd": 0.0}
```

**Today's file [V]:** 424 rows, 12 games, 24 teams, no duplicate (game, player), no non-inert field, S1 present exactly where `FOULDRAW_HI` is, no player flag on a thin row.

| Status | Rows | | Flag | Rows |
|---|---:|---|---|---:|
| `OK` | 19 | | `DRIVER_HI` / `DRIVER_LO` | 98 / 135 |
| `OK_STALE` | 332 | | `PAINT_HI` / `PAINT_LO` | 90 / 133 |
| `THIN_SAMPLE` | 41 | | `FOULDRAW_HI` (= `S1_NO_CEILING_WATCH`) / `FOULDRAW_LO` | 89 / 142 |
| `NO_HISTORY` | 32 | | `OPP_PAINT_OPEN` / `OPP_PAINT_SHUT` | 106 / 123 |
| | | | `STALE_PLAYER_WINDOW` / `STALE_OPP_WINDOW` | 353 / 354 |
| | | | `TEAM_CHANGED` / `POS_DEFAULTED` / `LISTED_OUT` | 2 / 32 / 72 |

Of the 308 eligible players not listed Out, 76 carry the S1 watch flag and 82 are high drivers. Highest foul-drawing rates among them: Antetokounmpo 4.69, Avdija 4.24, Doncic 3.73, Embiid 3.61, Brandon Williams 3.49, Wembanyama 3.31. Highest driving rates: Morant 7.03, Jaren Jackson Jr. 7.01, Brandon Williams 6.99, Acuff 6.80, Garland 6.27, Mitchell 6.04. `OPP_PAINT_OPEN` is set for players of six teams (largest: Golden State against Minnesota, +0.078) and `OPP_PAINT_SHUT` for seven (largest: Brooklyn against New York, −0.118).

**Staleness is a data gap, not a design choice.** 171 rows have a last on-disk game 6 days back and 66 rows 7 days back; only 39 rows are 2 days back.

### 5.1 How each consumer reads it

Line numbers refer to the working tree as read at 06:39 PT on December 27 (`prebet_audit.py` 1,567 lines, `build_dabble16_v2.py` 1,335 lines).

| Consumer | Join | Contract while `promoted=false` |
|---|---|---|
| **Pre-bet audit** (`research/preflight/prebet_audit.py`) | Match the game by `kalshi_teams` against the ticker's game segment after the 7-character date. Match the player when the ticker's third segment starts with `kalshi_player_prefix` and the remainder is a number or a one- or two-letter code. `KXNBAPTS`, `KXNBAAST`, `KXNBAREB`, `KXNBA3PT` and `KXNBAPRA` are in `PLAYER_PROP_SERIES` (lines 92–93); the `PROT` suffix is recognised by `is_prot_leg` (line 232). | Copy `tier`, `status`, `flags`, `terciles`, `drive36`, `paint36`, `sfd36` into the receipt as context. Do not change the leg's status. A missing or stale file is not a reason to mark a leg unverified; the feed is optional. |
| **Kalshi parlay builder** | same two keys | Copy `flags` into the ticket's leg metadata for the post-mortem. No change to the leg set, rung, price or multiplier. Protected Picks stays on and every YES player prop stays a `*PROT` ticker. |
| **Dabble 16-leg builder** (`research/dabble_tracking/build_dabble16_v2.py`) | `player_key` against `norm(player)` (line 126) plus team; NBA markets are listed at lines 84–87 | Log flags only. `N_LEGS = 16` (line 79) is never changed by this feed. |
| **Post-mortem** | ticker, or `espn_event_id` + `player_id` | Record the row's flags beside each settled leg. This log is the sample for the forward test in section 9. |

Reader pseudocode for the pre-bet audit:

```
row = shadow.get((game_segment, longest prefix match on the player segment))
if row is None: return                      # optional feed; never blocks
ctx = {k: row[k] for k in ("tier", "status", "flags", "terciles")}
ctx.update({k: row["features"][k] for k in ("drive36", "paint36", "sfd36")})
mid = (bid + ask) / 2
ctx["s1_applies"] = (leg.side == "no" and "S1_NO_CEILING_WATCH" in row["flags"]
                     and bid is not None and ask - bid < 0.05 and mid >= 0.90)
receipt["context"]["cla233"] = ctx          # label only; status, p, stake unchanged
```

Join-key evidence [V]: the name + team join resolved all 1,340 (date, player) targets of the real-leg panel and all 475 Dabble targets. The prefix rule resolved all 227 Protected ticker segments to exactly one player, including the letter-coded ones (`LACMSTRUSSF`, `OKCKWILLIAMSSF`).

I did not trace the builders' own leg loaders. The keys above are the ones the tickers and `norm()` imply; builder-side wiring is a ticket (section 10), not a verified fact.

**Interaction with the placement gate.** The BP-87 gate refuses NBA points NO below 35+ and rebounds NO below 16+ [R]. This feed neither loosens nor tightens that. Section 6.5 reports NO results for all rungs and for the gate-allowed classes.

---

## 6. Walk-forward backtest of the prototype's flags

**Design.** Every feature is built by stage B from slates strictly before the leg's slate. Cuts were frozen in CLA-143 on rows dated before December 3. Real Kalshi legs are scored against the last pre-tip mid. The 90%+ set is: quote under 5c wide, mid ≥ 0.90, five or more earlier games. Gaps are hit rate minus mean mid in points; ± is the date-clustered standard error unless stated.

### 6.1 Parity with CLA-143 [V]

| Check | Result |
|---|---|
| Shared player rows | 5,170 of 5,170 |
| `drive36`, `paint36`, `sfd36`, `opa`: correlation / maximum absolute difference | 1.000 / 0 |
| `FOULDRAW_HI` and `DRIVER_HI` agreement | 5,170 of 5,170 |
| 90%+ legs in the CLA-143 join | NO 1,890 and YES 613, the counts CLA-143 reported |

The prototype also emits 1,909 rows CLA-143 dropped (players or teams under 5 games) and can target any date.

### 6.2 Does the twin predict itself? [V]

2,220 player-games with 10+ earlier games and 20+ minutes (308 players, 32 slates). Correlation of the as-of rate with the same game's realised rate per 36:

| Twin | Season to date | Last 10 games | Expected count vs realised count |
|---|---:|---:|---:|
| Driving shots | 0.657 | 0.647 | 0.670 |
| Paint touches | 0.708 | 0.702 | 0.716 |
| Shooting-foul trips | 0.519 | 0.505 | 0.573 |

The last-10 variant correlates 0.97–0.98 with the season rate and predicts slightly worse. Recency adds nothing, which closes the one variant CLA-143 left untested. Opponent allowance against the player's residual: 0.08 (paint), 0.04 (drives), 0.05 (foul trips). The opponent half of the topic has almost nothing to work with, as CLA-143 found [R].

### 6.3 The bar: the mid on 90%+ legs [V]

| Side | Set | Legs | Dates | Hit | Mean mid | Mean ask | Brier (mid) | Brier (ask) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| NO | analysed in CLA-143 | 1,890 | 15 | 94.0% | 93.4% | 94.3% | 0.0565 | 0.0564 |
| NO | holdout | 438 | 3 | 92.7% | 93.4% | 94.4% | 0.0677 | 0.0683 |
| NO | all | 2,328 | 17 | 93.7% | 93.4% | 94.3% | 0.0586 | 0.0587 |
| YES | analysed in CLA-143 | 613 | 15 | 92.3% | 92.4% | 93.2% | 0.0708 | 0.0709 |
| YES | holdout | 161 | 3 | 91.9% | 92.7% | 93.6% | 0.0742 | 0.0742 |
| YES | all | 774 | 17 | 92.2% | 92.5% | 93.3% | 0.0715 | 0.0716 |

The mid is calibrated on both sides over all 17 dates (NO +0.3 ± 0.7, YES −0.2 ± 0.7).

### 6.4 S1 and its neighbours on NO ceilings: analysed legs against the holdout [V]

Each cell: legs, hit rate, gap to the mid. Holdout cells add the player-clustered error in brackets because 3 dates cannot carry a date-clustered one.

| Feature | Set | Low tercile | Middle | High tercile |
|---|---|---|---|---|
| `sfd36` (S1) | analysed | 780, 95.5%, **+1.9 ± 1.1** | 495, 94.1%, +0.8 ± 0.9 | 615, 91.9%, **−1.5 ± 1.2** |
| | holdout | 189, 92.6%, **−0.9 ± 2.7** [2.5] | 96, 93.8%, +0.5 ± 1.2 [2.8] | 153, 92.2%, **−1.1 ± 1.8** [2.1] |
| | all | 969, 94.9%, +1.4 ± 1.1 | 591, 94.1%, +0.7 ± 0.8 | 768, 91.9%, −1.4 ± 1.0 |
| `drive36` | analysed | 664, 95.5%, +1.8 ± 0.8 | 574, 94.1%, +0.6 ± 1.1 | 652, 92.3%, −0.8 ± 1.1 |
| | holdout | 179, 91.6%, −2.0 ± 2.7 [2.6] | 120, 94.2%, +0.9 ± 1.8 [2.7] | 139, 92.8%, −0.2 ± 2.0 [2.1] |
| | all | 843, 94.7%, +1.0 ± 1.0 | 694, 94.1%, +0.7 ± 0.9 | 791, 92.4%, −0.7 ± 1.0 |
| `paint36` | analysed | 756, 95.4%, +1.7 ± 0.9 | 558, 93.4%, +0.1 ± 1.5 | 576, 92.7%, −0.7 ± 0.7 |
| | holdout | 190, 93.7%, +0.1 ± 2.4 [2.3] | 116, 91.4%, −1.8 ± 0.9 [3.0] | 132, 92.4%, −0.8 ± 2.8 [2.3] |
| | all | 946, 95.0%, +1.4 ± 0.9 | 674, 93.0%, −0.2 ± 1.3 | 708, 92.7%, −0.7 ± 0.7 |
| `sfd36_l10` | analysed | 767, +2.3 ± 1.1 | 566, +0.3 ± 0.7 | 557, −1.8 ± 1.1 |
| | holdout | 188, −0.9 ± 2.8 [2.5] | 121, −1.7 ± 1.4 [2.7] | 129, **+0.6 ± 1.6** [2.0] |

Readings:

- **S1 asks for two things and the holdout delivers neither.** The flagged class should run at least 3 points under its mid; it ran 1.1 under. The bottom tercile should not run under; it ran 0.9 under. The separation between them is 0.3 points on the holdout against 3.4 on the analysed legs.
- **Most of the analysed-set gradient was the low tercile beating its price** (+1.9), not the high tercile missing it (−1.5). On the holdout the low tercile's advantage is gone on all four features.
- **The driving-rate and last-10 versions reverse** on the holdout (low tercile worse than high).
- The holdout is small. Its player-clustered errors are 2 to 3 points, so it cannot reject a true −1.5. What it does is fail to add any support.

### 6.5 Stability of the S1 gap [V]

By window, NO ceilings by `sfd36` tercile:

| Window | Low | Middle | High | High minus low |
|---|---|---|---|---:|
| Dec 3–13 (10 dates) | 434, 94.7%, +1.2 ± 1.8 | 277, +0.6 ± 1.0 | 316, 89.6%, **−3.9 ± 1.0** | −5.1 |
| Dec 16–21 (4 dates) | 318, 96.5%, +2.8 ± 0.9 | 209, +0.8 ± 1.8 | 283, 94.3%, **+1.1 ± 1.7** | −1.7 |
| Dec 22–25 (3 dates) | 217, 93.1%, −0.4 ± 2.8 | 105, +1.1 ± 1.9 | 169, 92.3%, **−1.0 ± 1.7** | −0.6 |

Pooled over 17 dates the high-minus-low contrast is −2.8 ± 1.1 points (z = −2.5). That number is carried by the first ten dates and shrinks in each later window. The flagged gap is negative on 10 of the 17 dates.

By market (all dates): points low +0.8 ± 1.8 (247 legs), high −3.1 ± 2.4 (165); assists +2.3 ± 1.2 (183), −2.7 ± 2.5 (182); rebounds +2.1 ± 1.4 (240), −0.6 ± 1.4 (195); threes +0.7 ± 1.6 (299), +0.1 ± 1.3 (226). The sign holds in three of four markets and no single market reaches z = −2.

Gate-allowed NO classes (assists, threes, points 35+, rebounds 16+):

| Set | Low | Middle | High |
|---|---|---|---|
| All 17 dates | 483, 94.8%, +1.4 ± 1.3 | 298, +0.5 ± 1.0 | 427, 91.1%, −2.3 ± 1.3 |
| Holdout | 82, 92.7%, −0.6 ± 2.7 | 49, −1.6 ± 1.2 | 82, 92.7%, −1.0 ± 3.6 |

Scoring-volume control (terciles of the scoring mean): in the low-volume tercile the high foul-drawers run −3.3 ± 3.0 (110 legs), in the middle +1.1 ± 2.0 (174), in the high −1.9 ± 0.9 (484). Not monotone in volume and not consistent in sign.

In dollars: over all 17 dates a flagged leg bought at a $0.942 ask settled at $1.00 on 91.9% of legs, a return of −$2.44 per $100 of that leg's cost. The bottom tercile returned +$0.48 per $100 and all 90%+ NO legs −$0.66. On the holdout the flagged class returned −$2.30 per $100 and the bottom tercile −$2.00: the flag did not sort them.

### 6.6 Does a rule built only from earlier dates beat the mid? [V]

Expanding rule: for each leg date, flagged legs get a logit shift fitted on flagged legs from earlier dates only (zero until 20 exist). Brier is over every 90%+ leg on that side.

| Rule | Legs / flagged | Brier (mid) | Brier (rule) | Difference ± SE | Flagged legs: hit / mid / rule |
|---|---|---:|---:|---|---|
| S1: NO, `sfd36` ≥ 1.75 | 2,328 / 768 | 0.058574 | 0.058586 | +0.000012 ± 0.000248 | 91.8% / 93.3% / 89.8% |
| NO, `drive36` ≥ 3.08 | 2,328 / 791 | 0.058574 | 0.058722 | +0.000147 ± 0.000224 | 92.3% / 93.1% / 89.9% |
| NO, `sfd36_l10` ≥ 1.75 | 2,328 / 686 | 0.058574 | 0.058568 | −0.000006 ± 0.000233 | 91.9% / 93.3% / 89.6% |
| NO, `sfd36` < 1.17 (upward) | 2,328 / 969 | 0.058574 | 0.058726 | +0.000152 ± 0.000202 | 95.0% / 93.6% / 94.7% |
| S1 on gate-allowed NO | 1,208 / 427 | 0.062014 | 0.062194 | +0.000180 ± 0.000618 | 91.3% / 93.4% / 88.7% |
| YES, `sfd36` < 1.17 (upward) | 774 / 202 | 0.071466 | 0.071587 | +0.000121 ± 0.000088 | 94.7% / 92.6% / 93.2% |
| YES, `sfd36` ≥ 1.75 | 774 / 368 | 0.071466 | 0.071978 | +0.000512 ± 0.000617 | 90.8% / 92.5% / 89.8% |
| YES, `paint36` ≥ 8.34 | 774 / 336 | 0.071466 | 0.071611 | +0.000145 ± 0.000368 | 89.9% / 92.5% / 89.9% |

Seven of eight rules score worse than the mid and the eighth is better by 0.000006 with an error forty times that. The S1 rule over-corrects: it prices its flagged legs at 89.8% and they hit 91.8%. Its fitted shift decays from −0.84 logits on December 5 to −0.26 on December 25 as later dates dilute the early effect.

One side effect is worth stating so it is not misread later. The S1 rule pushes most flagged legs under 90%, and the legs that remain at 90%+ hit 94.5% (1,923 legs) against 93.7% for the full set. That 0.8-point lift is the same −1.4 ± 1.0 flagged gap seen from the other side. It is not separate evidence.

### 6.7 YES floors and placed `*PROT` legs [V]

Tracker YES floors at 90%+ (774 legs, no `*PROT` tickers in this panel):

| Feature | Low tercile | Middle | High tercile |
|---|---|---|---|
| `sfd36`, all dates | 202, 94.6%, +2.0 ± 1.2 | 204, −0.8 ± 1.8 | 368, 91.3%, −1.2 ± 1.5 |
| `sfd36`, holdout | 43, 90.7%, −1.6 [4.3] | 41, +2.2 [3.2] | 77, 90.9%, −1.8 [3.1] |
| `paint36`, all dates | 167, 95.2%, +2.7 ± 1.3 | 271, +0.2 ± 1.3 | 336, 90.5%, −2.0 ± 1.5 |
| `paint36`, holdout | 48, +1.3 [3.4] | 52, +1.6 [3.2] | 61, 88.5%, −4.4 [3.8] |
| `drive36`, all dates | 151, +1.0 ± 1.4 | 200, −1.1 ± 2.1 | 423, 92.2%, −0.2 ± 1.0 |

The one cell that agrees across both sets is YES floors on high paint-touch players (−1.5 analysed, −4.4 holdout, −2.0 ± 1.5 pooled). It is z = −1.4, one of about 100 cells, and its walk-forward rule does not beat the mid (table above). It is not registered as a hypothesis; the shadow log will show whether it persists.

Placed `*PROT` YES legs, Dec 21, 22, 23 and 25. 375 of 376 join; 370 are graded with features. All: 84.1% hit against an 88.8% mean ask. At 90c+: 192 legs, 87.0% against 93.3%.

| Feature | Tercile | Legs | Hit | Mean ask | Legs at 90c+ | Hit | Mean ask |
|---|---|---:|---:|---:|---:|---:|---:|
| `sfd36` | Low | 107 | 83.2% | 88.0% | 49 | 79.6% | 93.3% |
| | Middle | 94 | 89.4% | 89.5% | 51 | 92.2% | 94.1% |
| | High | 169 | 81.7% | 89.0% | 92 | 88.0% | 93.0% |
| `drive36` | Low | 108 | 83.3% | 88.3% | 53 | 88.7% | 93.8% |
| | Middle | 98 | 82.7% | 87.9% | 40 | 82.5% | 93.2% |
| | High | 164 | 85.4% | 89.7% | 99 | 87.9% | 93.2% |
| `paint36` | Low | 94 | 81.9% | 87.0% | 37 | 86.5% | 93.3% |
| | Middle | 113 | 85.8% | 89.4% | 65 | 84.6% | 93.6% |
| | High | 163 | 84.0% | 89.5% | 90 | 88.9% | 93.1% |

No ordering by tercile on any feature. Two dates carry 314 of the 370 legs, so this is descriptive. Only 32 of the 90c+ legs are points floors (6, 6 and 20 by `sfd36` tercile). The Protected shortfall is the wide-quote problem earlier briefs traced [R]; drive features do not sort it. Note the paint-touch high tercile is the best cell here (88.9%), the opposite of the tracker-panel cell above.

### 6.8 Dabble [V]

523 NBA rows, 476 graded; 392 graded legs join with five or more earlier games (CLA-143: 249), over 28 dates. Overall they hit 64.5% against a 64.7% mean model probability. Role-stat legs (points, assists, rebounds and combinations), 181 legs:

| Side | Feature | Low | Middle | High |
|---|---|---|---|---|
| Less | `sfd36` | 33, 48.5% | 37, 48.6% | 53, 64.2% |
| | `drive36` | 39, 48.7% | 34, 58.8% | 50, 58.0% |
| | `paint36` | 31, 61.3% | 44, 43.2% | 48, 62.5% |
| More | `sfd36` | 23, 60.9% | 19, 73.7% | 16, 56.3% |
| | `drive36` | 17, 64.7% | 22, 59.1% | 19, 68.4% |
| | `paint36` | 17, 47.1% | 21, 76.2% | 20, 65.0% |

Cell errors are 7 to 12 points. Nothing can be read in either direction, with 45 more legs than CLA-143 had. A 16-leg slip cannot be improved by a feature whose effect is not visible at 2,300 Kalshi legs.

### 6.9 What this adds to CLA-143

1. A pipeline that runs for any target date, with tests, instead of a one-off extract.
2. Exact parity with the earlier features.
3. 2,683 more real legs with features, 157 more placed Protected legs and 143 more Dabble legs.
4. A holdout read of S1 that does not support it, and a window table showing the pooled contrast (z = −2.5) is an early-December effect.
5. A walk-forward rule test for S1 and seven neighbours: none beats the mid.
6. The recency variant, tested: no gain.

---

## 7. What this means for each priority

| Priority | Finding | Action |
|---|---|---|
| Protected star floors | No flag sorts placed `*PROT` legs (370 legs) or tracker YES floors (774). The mid is calibrated. | None. Log flags beside each `*PROT` leg. |
| Right-tail breakouts | Not re-tested; CLA-143 found 1 of 51 cells [R]. The twin persists at 0.66–0.71 and is priced. | None. |
| Tail-total and alt-spread boosters | Not re-tested; CLA-143 found 0 of 32 cells in NBA and NCAAB [R]. The feed is player-level and carries no game-level field. | None. |
| Dabble 16-leg accuracy | 181 role-stat legs, no pattern. | Log only. Slips stay at 16 legs. |
| Combo multiplier efficiency | No leg class is re-priced, so no multiplier changes. | None. |
| Pre-bet audit | A readable row per player with status, freshness and flags. | Wire as optional context (ticket T4). |
| Post-mortem | The same row joined at settlement. | Wire (ticket T5); it is the S1 forward sample. |
| Exposure-cap switches | If S1 were ever confirmed, its only permitted use is ordering replacement players: non-driver first. It never tightens a rung. | Inactive. |

---

## 8. Exact tier: contract for the real tracking fields

Catalog item NBA-06 names NBA Stats `leaguedashptstats` with `PtMeasureType=Drives` and `PtMeasureType=Possessions`, and `boxscoreplayertrackv3` touches (`research/discovery/niche_micro_stats_catalog.md:60`). None is on disk and every probe in the catalog audit timed out [R].

| Shadow field | Source field [U] | Rule |
|---|---|---|
| `drives_per36_exact` | `DRIVES`, `MIN` | Σ drives / Σ minutes × 36 |
| `paint_touches_per36_exact` | `PAINT_TOUCHES`, `MIN` | Σ paint touches / Σ minutes × 36 |
| `drive_foul_pct_exact` | `DRIVE_PF`, `DRIVES` | fouls drawn on drives / drives |
| `pts_per_drive_exact` | `DRIVE_PTS`, `DRIVES` | points / drives |

The source field names come from memory of the `nba_api` schema and are unverified [U]. The loader in the Python port rejects any snapshot whose `DateTo` is on or after the slate date, fills the four fields, sets `tier = tracking_exact`, and leaves flags and the inert fields untouched. **One gap blocks it even after the data arrives:** the loader keys rows by the NBA Stats `PLAYER_ID`, while every shadow row is keyed by the ESPN athlete id. No crosswalk between the two exists on disk, so the collector ticket must deliver one (name plus team plus date is the fallback join, with the usual suffix and accent traps). A single season-to-date snapshot must never be used for backtesting: earlier briefs measured that kind of leak at 4x or more on other vendor feeds [R]. Collect one request per date with `DateTo` = the day before, and start the backtest from the first collected date.

Expectation, so nobody over-invests: the twin already correlates 0.82 with a vendor rim-creation grade [R], persists at 0.66–0.71, and adds nothing to a calibrated mid. The exact fields would have to carry information the twin does not (drives that end in a pass or a turnover) to change any result here.

---

## 9. Promotion criteria

**The feed itself** (from prototype to scheduled shadow job). All must hold:

1. `drive_paint_touches.py --selftest` and the unittest file pass in a Python session, and the Python shadow file for one real slate equals the jq file on every field except `generated_at_utc`.
2. Freshness: at least 90% of eligible rows have status `OK` on five consecutive slates. Today it is 19 of 351, because four slates of summaries are missing.
3. Join coverage: at least 98% of tracked Kalshi NBA player legs and placed `*PROT` legs resolve to a row (today 100% and 99.7% on history).
4. `validate_row` passes on every row; no non-inert field ever appears.

**S1** (unchanged from CLA-143 §8.4; data logged from December 27 onward only). All must hold:

1. At least 30 new slate dates, 600+ flagged and 600+ unflagged 90%+ NO legs with quotes under 5c wide.
2. Flagged hit minus mid ≤ −3.0 points with date-clustered z ≤ −2.5; unflagged ≥ −0.5.
3. Same sign in both halves of the forward window and in at least three of the four markets.
4. Survives the scoring-volume control.
5. Walk-forward Brier against the mid is lower with z ≤ −2.
6. Holds on gate-allowed classes alone.

Kill rule from CLA-143: after 30 dates, if the flagged gap is above −1.0 point, retire the flag.

**Added here: an interim futility look.** At 15 forward dates with 300+ flagged legs, retire S1 if the flagged gap is at or above zero, or if the bottom tercile's gap is below the flagged gap. Reason: the gap has shrunk in each window and the holdout shows no separation, so 30 dates of logging should not be spent on a flag that is already flat halfway.

Sizing [V]: the panel holds about 45 flagged 90%+ NO legs per date (768 over 17 dates), so 600 legs arrive in about 14 dates and the 30-date floor binds. At 30 dates the flagged gap's standard error is about 0.8 points. A true −3.0 would pass at z ≈ −3.8. The pooled estimate here, −1.4, would give z ≈ −1.8 and fail. That is the intended outcome for an effect that small.

**If S1 is ever promoted**, its only permitted action is a preference order between otherwise equal NO ceilings, or between replacement players when an exposure cap forces a switch. It never tightens a rung, never removes Protected, never overrides BP-87, and never changes a stake.

**Any YES-floor use** needs the same six tests on `*PROT` legs with 400+ legs per tercile. The panel has 192 placed `*PROT` legs at 90c+ in total.

---

## 10. Tickets

| ID | Work | Owner | Done when |
|---|---|---|---|
| T1 | Run `--selftest` and the unittest file in a Python-enabled session; fix any mismatch against the jq goldens | Research | all pass; criterion 1 of section 9 |
| T2 | Backfill ESPN summaries for the Dec 22, 23, 24 and 26 slates | Data | `OK` share of eligible rows ≥ 90% |
| T3 | Schedule stages A–C nightly after summaries are final, and once more two hours before first tip against the latest forecast file; write `shadow_nba06_<slate>.jsonl` | Bet Placer / infra | file present daily, validator clean |
| T4 | Pre-bet audit copies the row into the receipt as optional context (section 5.1) | Pre-bet audit owner | receipt shows `cla233` context; no status change |
| T5 | Post-mortem joins settled legs to the row and logs mid, width, side, flags, result | Loss-autopsy owner | forward sample accumulates for section 9 |
| T6 | Dabble builder logs flags per leg; no selection change | Dabble owner | flags in the slip manifest |
| T7 | Exact tier: daily NBA Stats collector with `DateTo` = previous day (design in CLA-067 §7–§9 [R]), plus an NBA Stats `PLAYER_ID` to ESPN athlete id crosswalk | Data | first dated snapshot and the crosswalk on disk |

---

## 11. Traps met

- jq's `//` treats `false` as missing. `($r.pos_known // null)` silently disabled a flag. The fixture's unknown player caught it.
- Protected ticker player segments end in a jersey number or a letter code. The first join, which needed a tracker leg for the same player and date and a digits-only remainder, left 46 legs unmatched; resolving the segment against every on-disk player fixed all but one.
- A pooled contrast at z = −2.5 looked like support for S1. Split by window it is −5.1, −1.7, −0.6. Split any pooled gradient by time before reporting it.
- The lift in the kept 90%+ set after a shift rule is the flagged gap restated, not new evidence.
- With 3 holdout dates the date-clustered error is unstable (it ranges from 0.9 to 2.8 points across neighbouring cells). Player and game clusters are shown beside it.
- Summaries are missing for four recent slates, so nearly every as-of window built today is 6 to 7 days old.
- One command over roughly 10,000 characters is refused, so stage B and stage C run as separate calls.

---

## 12. Files

All under `research/claude_architect/reports/CLA-233_scripts/`.

| File | Content |
|---|---|
| `stage_a_drive_paint.jq`, `stage_b_asof.jq`, `stage_c_shadow.jq` | The three stage programs as executed (one line each) |
| `stage_a_pg.jsonl` | 7,578 player-game rows with drive, paint, rim, foul-trip and paint-assist counts, plus team and opponent totals |
| `stage_b_asof.jsonl`, `stage_b_dabble.jsonl` | Strictly-prior feature rows: history, slate targets, leg targets, Protected targets; Dabble targets |
| `shadow_nba06_2026-12-27.jsonl` | Today's shadow file, 424 rows |
| `targets_2026-12-27.jsonl`, `targets_legs.jsonl`, `targets_prot_all.jsonl`, `targets_dabble.jsonl` | Target rows for each join |
| `legs233.jsonl`, `prot233.jsonl`, `dabble233.jsonl` | Real Kalshi legs, placed Protected legs and Dabble legs joined to features |
| `res_cells.jsonl`, `res_s1_windows.json`, `res_wf_rules.jsonl` | Backtest results |
| `tests/fixture_*.json*`, `tests/out_stage_*.jsonl`, `tests/assertions.jq` | Fixtures, jq goldens, the 41 assertions |
| `drive_paint_touches.py`, `test_drive_paint_touches.py` | Python port and unittest file, **never executed** |
| `README.md` | Field guide, run order, builder and join programs, golden values, scoring helpers |
