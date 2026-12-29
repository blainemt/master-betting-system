# CLA-224 — Implementation prototype: red-zone snap share (catalog NFL-08)

**Author:** Claude Architect, Worker 6 · **Date:** 2026-12-27 (PT) · **Sport:** NFL only · **Status:** shadow prototype, $0 stake impact

**Files:** `research/claude_architect/reports/CLA-224_scripts/` (pipeline programs and golden values in its `README.md`)

---

## 1. Summary

1. **A working pipeline exists and ran today.** It reads ESPN play text and the weekly snap counts, builds a strictly-prior feature row per player per game, and writes a shadow file the three consumers can read. Today's file holds 289 player rows for the 10 week-16 games that had not kicked off at 13:37 UTC.
2. **The exact feature could not be computed in this session, and cannot be computed for 2026 by anyone yet.** True red-zone snap share needs nflverse participation data. The 2023–2025 files are on disk but this runner refuses every parquet, gzip and Python call; the 2026 file is not published. The prototype therefore emits a labelled **estimate** built from red-zone carries and targets plus whole-game snap share, which is the stand-in the catalog itself prescribes for 2026. The exact computation is written and fixture-tested, not run on real data.
3. **The Python port was not executed.** The executed prototype is the jq pipeline. `rz_snap_share.py` and its 28 pytest cases mirror it and assert its outputs, but Python was refused here, so the first pytest run is still owed.
4. **Red-zone information adds nothing measurable to touchdown legs.** On 655 walk-forward test rows from 2026 (49 games), the estimated red-zone snap share moved Brier by −0.0006 [−0.0018, +0.0007]. Plain whole-game snap share did better on the same rows (−0.0014 [−0.0031, +0.0004]). The red-zone part of the estimate changes sign between running backs and receivers and made the NO-touchdown cell significantly worse.
5. **Whole-game snap share has a stable sign and no Brier gain.** Over four test seasons (14,513 rows, 82 season-weeks) more snaps went with more touchdowns than the baseline expected in every fold, yet Brier moved by −0.00003 [−0.00024, +0.00018].
6. **One useful by-product: a larger, calibrated pool of NO-touchdown legs.** Adding snap share raises the count of legs rated 90%+ to stay out of the end zone from 341 to 923. Those 923 hit 91.7% against 91.3% predicted. One of four seasons (2024) fell to 89.2%, and there are no historical prices to test it against.
7. **Against the few real prices available, the market looks right.** On the two games that settled after a saved Kalshi quote snapshot, NO-touchdown legs asked at 90c or more hit 13 of 14 (92.9%) at a mean ask of 93.4c.
8. **Decision: ship as a shadow feed only.** `promoted=false`, `action=NONE`, 0.0 pp, $0.00 on every row. Promotion needs the exact data, a fidelity check of the estimate, and about 750 priced legs (section 7).

Brier score is the mean squared error of a probability; lower is better. Bracketed ranges are 95% intervals clustered on season-week or on game, as stated.

---

## 2. Feature definitions

### 2.1 Exact red-zone snap share (participation tier)

For a player and a target game, over that team's previous games of the same season (at most 6, at least 2):

```
zone snaps(player)  = offensive scrimmage plays with yardline_100 <= Y where the player is in offense_players
zone snaps(team)    = offensive scrimmage plays with yardline_100 <= Y that have a participation record
game_snap_share     = all snaps(player) / all snaps(team)
zone_snap_share     = (zone snaps(player) + K * game_snap_share) / (zone snaps(team) + K)
```

Y is 20, 10 and 5 yards from the goal line; K is 15, 8 and 5 plays. K pulls a thin sample toward the player's whole-game share. Scrimmage plays are `play_type` run or pass, without kneel-downs, spikes and two-point tries. A play with no participation record is dropped from both the numerator and the denominator. Output fields: `rz_snap_share`, `i10_snap_share`, `i5_snap_share`.

Sources: `research/nfl_specialist/ns9_cos028/raw/pbp_participation_{2023,2024,2025}.parquet` joined to `play_by_play_{season}.csv.gz` on game and play id. Neither file type is readable in this runner.

### 2.2 What is measurable today (play-text tier)

| Input | Source | Coverage |
|---|---|---|
| Red-zone carries and targets per player | ESPN play text, `data/raw/grading/espn_nfl_*.json` and two backfill folders | 95 games of 2026: weeks 8 and 10–14 nearly complete, week 15 one game, week 16 six games, nothing before week 7 |
| Whole-game offensive snap share | `data/raw/nfl_v2/snap_counts_2020..2026.csv` | 46,786 skill-position rows, 2020 through week 16 of 2026 |
| Player ids and positions | weekly stat file (CLA-134 extract `pgt.jsonl`) | 2020–2026 |

Per player, over the same window of 6 covered team games:

```
opp_share      = (carries + targets) / team named carries and targets
rz_opp_share   = (red-zone carries + targets + 15 * opp_share) / (team red-zone named opportunities + 15)
i10_opp_share, i5_opp_share: same with K = 8 and 5
rz_conc        = rz_opp_share / opp_share          (red-zone concentration; 1.0 = same role inside the 20)
snap_share_l4  = mean offensive snap share over the last 4 games the player appeared in for that team
```

### 2.3 Estimated red-zone snap share (the stand-in)

```
rz_snap_share_est = clip( snap_share_l4 * rz_conc ^ 0.5 , 0, 1 )
i5_snap_share_est = clip( snap_share_l4 * i5_conc ^ 0.5 , 0, 1 )
```

The idea: a player is seen in play text only when he gets the ball. If his chances per snap were the same inside and outside the red zone, his red-zone snap share would be his whole-game snap share times his concentration (exponent 1). That assumption is too strong, because targets shift toward tight ends and backs near the goal line while the same receivers stay on the field. The exponent 0.5 is a prior halfway between "ignore the red-zone history" (0) and "trust it fully" (1). **It is not fitted.** Fitting it needs the exact shares of section 2.1. The estimate clips at 1.0 on 122 of 2,373 rows.

### 2.4 Flags (informational; thresholds set in advance, not tuned)

| Flag | Rule |
|---|---|
| `LOW_SNAP_SHARE` | `snap_share_l4` < 0.35 with at least 2 snap games |
| `HIGH_SNAP_SHARE` | `snap_share_l4` ≥ 0.80 |
| `RZ_ROLE_CONCENTRATED` | `rz_conc` ≥ 1.25 and at least 4 red-zone opportunities in the window |
| `RZ_ROLE_THIN` | `rz_conc` ≤ 0.75 and at least 15 opportunities overall |
| `GOAL_LINE_ROLE` | at least 3 opportunities inside the 5 and `i5_opp_share` ≥ 0.25 |
| `STALE_WINDOW` | last covered play-text week is older than the previous week |
| `THIN_WINDOW` | fewer than 4 covered team games |

### 2.5 Point-in-time rules

- A row for a game in week W reads only team games and snap rows with week < W. The fixture check `t20` shows the week-3 row is identical with and without the week-3 game in the input.
- No row is written for a game whose kickoff is at or before the build time.
- The touchdown baseline is fitted on earlier seasons only; the snap-share offset on earlier seasons or earlier weeks only.

---

## 3. Prototype

### 3.1 What ran

| Piece | Ran here? | Evidence |
|---|---|---|
| jq pipeline: play-text extraction, id join, snap table, as-of builder, quote join, shadow builder, backtests | Yes | golden values in the scripts `README.md` |
| 24 fixture checks on that pipeline | Yes, 24 of 24 true | section 3.3 |
| `rz_snap_share.py` (523 lines) and `test_rz_snap_share.py` (22 test functions, 28 cases) | **No** | `python3 -c`, `python3 <file>` and `python3 -m pytest` were each refused |
| Exact tier on real participation data | **No** | no parquet or gzip reader allowed |

The Python module is a port of the jq programs, function for function. Its tests compare against the jq outputs saved in `tests/expected_*`, so the first run doubles as a cross-check of two implementations. Until it passes, treat the module as a specification.

### 3.2 Pipeline

| Step | Program | Output | Rows |
|---|---|---|---:|
| 1. Play text → zone counts per team and name | P1 (`parse_espn_summary`) | `espn_rz_raw.jsonl` | 192 |
| 2. Names → player ids | P3 (`attach_ids`) | `rz_tg.jsonl` | 190 |
| 3. Snap counts → skill-position snap rows | S0 | `sn.jsonl` | 46,786 |
| 4. Strictly-prior features per target game | F2 (`asof_proxy_rows`) | `rzsnap_asof.jsonl` | 2,407 |
| 5. Kalshi touchdown quotes, joined and graded | Q1, Q2 | `td_quotes_joined.jsonl` | 527 |
| 6. Shadow rows for games not yet kicked off | shadow builder (`make_shadow_row`) | `shadow_nfl08_2026w16.jsonl` | 289 |
| Exact tier (not run on real data) | X1 (`zone_counts_from_participation`, `exact_asof`) | — | — |

Python-only helpers: `twin`, `td_snap_adjust`, `flags_for`, `validate_shadow_row`, `rank_alternatives`, `twin_fidelity`, `load_participation_plays` (needs pandas and pyarrow).

### 3.3 Unit-test examples

All 24 jq checks returned true. The pytest file asserts the same facts plus the validator cases.

| Checks | Example | Expected |
|---|---|---|
| `t01`–`t09` parser | "(Shotgun) O.Lineman reported in as eligible.  J.Smith left guard for 1 yard, TOUCHDOWN." at the 1 | rusher is J.Smith, not the lineman; counted inside the 20, 10 and 5; one touchdown |
| | carries from exactly the 20 and exactly the 10 | inside the 20 but not the 10; inside the 10 but not the 5 |
| | sack at the 4; incomplete pass with no target | team red-zone play with no named player; counted as an unnamed throw |
| | "K.O'Neil", "A.St. Clair", "Direct snap to J.Smith." | names parsed whole |
| `t10`–`t13` exact tier | 5 valid plays over two games; a kneel-down, a no-play, a two-point try and a play without participation | team counts 5 / 3 / 2 / 1; player shares 15/18, 14/18, 10/18; the target game is not read |
| `t14` offset | baseline 0.10, snap share 0.2 | 0.084407 |
| `t15`–`t19` as-of values | 20 of 100 opportunities, 5 of 10 in the red zone, snap shares 0.5 and 0.7 | `opp_share` 0.20, `rz_opp_share` 0.32, concentration 1.6, estimate 0.6 × √1.6 = 0.758947 |
| `t20` no look-ahead | week-3 row with and without the week-3 game and snap row | identical |
| `t21`–`t24` | week 4 uses week 3; one prior game gives no row; a name with no id gets no row but stays in team totals; "John Smith Jr." joins to `johnsmith` | all true |
| pytest only | `promoted=true`, `action=VETO`, non-zero adjustment, non-zero dollars, `sport=SOCCER`, `status=BLOCK`, an extra key, an unknown flag, an exact share on a proxy row | each raises `ValueError` |
| pytest only | exposure-cap helper with one capped player, one stale row, one unscored row | returns the other players in order; never the capped one |

### 3.4 Data quality

- On the 186 team-games that also have weekly rows, play-text carries are 5,065 against 5,125 official (98.8%) and targets 5,614 against 5,653 (99.3%). Kneel-downs are official carries and are not typed as rushes.
- 1,699 scrimmage plays started inside the 20. 1,569 have a named runner or target; 1,531 of those carry a player id. Of the other 38, 37 are in the two December 26 games, which the weekly file does not hold yet; in covered games the match is 1,531 of 1,532.
- Snap share was found for 2,373 of 2,407 feature rows (98.6%); the misses are 34 running-back rows.
- **Correction to CLA-134:** its note that carries reconcile "5,125 = 5,125" compared 188 play-text team-games with 186 official ones. On matching rows the play text is 60 carries short. The conclusion (the parse is sound) stands.

---

## 4. Shadow-output schema `cla224.nfl08.v1`

One JSON object per line, one row per player per scheduled game, 34 keys in fixed order.

| Field | Type | Meaning |
|---|---|---|
| `schema_version` | string | `cla224.nfl08.v1` |
| `generated_at_utc` | string | build time |
| `sport` | string | always `NFL` |
| `game_id`, `season`, `week` | string, int, int | nflverse game id |
| `team`, `opponent`, `away_team`, `home_team` | string | nflverse team codes |
| `espn_event_id`, `kalshi_teams` | string or null | join keys the pre-bet audit already uses (`kalshi_teams` is away + home in Kalshi codes) |
| `gameday`, `gametime_et`, `kickoff_utc` | string | schedule |
| `player_id`, `player_name`, `player_short`, `position` | string | GSIS id, full name, play-text name, QB/RB/FB/WR/TE |
| `tier` | string | `participation`, `playtext_proxy` or `none` |
| `status` | string | `OK_EXACT`, `OK_PROXY`, `OK_PROXY_STALE`, `THIN_WINDOW`, `NO_SNAP_HISTORY` |
| `asof_through_week`, `snap_through_week`, `window_games` | int | freshness of each input |
| `features` | object, 22 keys | section 2 fields; `rz_snap_share`, `i10_snap_share`, `i5_snap_share` are null unless `tier = participation` |
| `td_shadow` | object | `p_td_base` (CLA-134 touchdown baseline), `p_td_snap` (with the snap offset), `no_td_p_snap`, `implied_team_total`, `prior_games`; null when the player has under 4 prior games or under 2 opportunities per game |
| `market` | object or null | `td1_ticker`, `td1_yes_bid`, `td1_yes_ask`, `td1_no_ask`, `td1_no_mid`, `quote_fetched_at`, when a quote file was supplied |
| `flags` | list | section 2.4 |
| `applies_to` | list | leg families the row would bear on if promoted |
| `promoted` | bool | always `false` |
| `action` | string | always `NONE` |
| `leg_adjust_pp` | float | always `0.0` |
| `max_stake_change_usd` | float | always `0.0` (dollars) |
| `notes` | string | plain-language caveat |

Sample (from today's file, features abridged):

```json
{"schema_version": "cla224.nfl08.v1", "generated_at_utc": "2026-12-27T13:37:02Z", "sport": "NFL",
 "game_id": "2026_16_TB_ATL", "season": 2026, "week": 16, "team": "TB", "opponent": "ATL",
 "espn_event_id": "401873146", "kalshi_teams": "TBATL", "kickoff_utc": "2026-12-27T18:00:00Z",
 "player_id": "00-0039361", "player_name": "Bucky Irving", "player_short": "B.Irving", "position": "RB",
 "tier": "playtext_proxy", "status": "OK_PROXY_STALE", "asof_through_week": 14, "window_games": 5,
 "features": {"snap_share_l4": 0.735, "opp_all": 117, "opp_rz": 28, "opp_i5": 7, "opp_share": 0.3861,
              "rz_opp_share": 0.5199, "rz_conc": 1.3464, "rz_snap_share_est": 0.8528,
              "rz_snap_share": null, "...": "..."},
 "td_shadow": {"p_td_base": 0.6318, "p_td_snap": 0.6464, "no_td_p_snap": 0.3536,
               "implied_team_total": 21.75, "prior_games": 8},
 "market": null, "flags": ["RZ_ROLE_CONCENTRATED", "GOAL_LINE_ROLE", "STALE_WINDOW"],
 "promoted": false, "action": "NONE", "leg_adjust_pp": 0.0, "max_stake_change_usd": 0.0,
 "notes": "shadow only; proxy from play-text opportunities and whole-game snaps, not measured red-zone snaps"}
```

**Today's file:** 289 rows, 10 games, 20 teams. Status: 26 `OK_PROXY`, 260 `OK_PROXY_STALE`, 3 `NO_SNAP_HISTORY`. Flags: 99 low snap share, 54 high snap share, 37 thin red-zone role, 34 concentrated, 17 goal-line. 188 rows carry a quote (fetched 19 hours before the build, so for illustration only) and 185 a touchdown probability. A validation pass found no row with a non-inert field, a past kickoff or a wrong key count.

The stale count is a data gap, not a design choice: only one week-15 game has a saved ESPN summary, so only its two teams (SF, LAC) are current.

### 4.1 How each consumer reads it

Line numbers refer to the working tree at 05:45 PT on December 27. Both files had no uncommitted changes; last commit `d56fdf33e`, December 26 18:48 PT.

| Consumer | Join | Contract while `promoted=false` |
|---|---|---|
| **Pre-bet audit** (`research/preflight/prebet_audit.py`, 1,567 lines) | `_lookup_game_state` (lines 767–779) matches a leg by the away+home string in its Kalshi game code: use `kalshi_teams`. Then match the player by the code after the team in the ticker, which equals the upper-case letters of `player_short` (`KXNFLTD-…-SFCMCCAFFREY23-1` → `CMCCAFFREY`). `KXNFLTD`, `KXNFLANYTD` and `KXNFL2TD` are already in `PLAYER_PROP_SERIES` (lines 92–97). | Write `tier`, `status`, `flags`, `snap_share_l4` and `no_td_p_snap` into the receipt as context. Do not change the leg's status: the rank at line 76 (`PASS` 0, `UNVERIFIED` 1, `FLAG` 2, `BLOCK` 3) must not be touched by this feed. A missing or stale file is not `UNVERIFIED`; the feed is optional. |
| **Kalshi parlay builder** | same two keys | Copy `flags` and `no_td_p_snap` into the ticket's leg metadata for the post-mortem. No change to leg set, rung, price or multiplier. Protected Picks stays on and every YES player prop stays a *PROT ticker; the schema has no field that could express otherwise, and `is_prot_leg` (line 232) is unaffected. |
| **Dabble 16-leg builder** (`research/dabble_tracking/build_dabble16_v2.py`, 1,335 lines) | player name through its `norm()` (line 126) and team | Dormant. `DABBLE_SPORTS = ('nba', 'nhl')` with the comment "NFL props off (CoS-028)" (line 65), so no NFL leg reaches a slip. If NFL props return, log flags only. `N_LEGS = 16` (line 79) is never changed by this feed. |
| **Post-mortem** | `game_id` + `player_id`, or ticker | For each settled touchdown leg, record the row's flags and `no_td_p_snap` beside the outcome. This is the log that feeds promotion test P4. |

I did not trace the Kalshi combo path's own leg loader. The join keys above are the ones the audit uses; builder-side wiring is a ticket (T6, section 8), not a verified fact.

### 4.2 Rules that hold after any future promotion

- A flag may only remove a leg from consideration or mark it for the audit. It never adds a leg and never tightens a rung.
- If a removed leg leaves a Dabble slip short, the builder fills from its backups (`N_BACKUPS = 6`, line 80) so the slip is exactly 16 legs.
- If a safer ceiling rung is at its exposure cap, the builder switches to a different player. `rank_alternatives(rows, game_id, exclude_player_ids)` returns the other players in that game ordered by shadow NO probability, skipping stale and unscored rows. It never proposes a tighter rung on the capped player.
- Stakes are in dollars and this feed's stake change is $0.00.
- Scope is the six core sports; this feed is NFL only and the validator rejects any other `sport`.

---

## 5. Walk-forward backtests

### 5.1 Design

- **Legs.** Anytime-touchdown outcomes for RB, WR and TE player-games with at least 2 opportunities per game over their last four. The baseline probability is the CLA-134 walk-forward logistic (prior touchdowns, carries, targets, yards, implied team total, position), refitted each season on earlier seasons only. Its Brier on these rows is 0.1698.
- **Test of a feature x.** Fit `a` and `c` in `logit(q) = logit(p) + a + c·x` on earlier data, score q on the next block. Multi-season test: blocks are seasons 2023–2026, cluster is season-week. 2026 test: blocks are weeks 13–16, cluster is game.
- **NO-touchdown legs** are rows where the model gives at most 10% to a touchdown, so the NO side is rated 90% or better. A NO leg hits when the player does not score.
- **Prices.** No historical Kalshi touchdown quotes are on disk. The one saved snapshot (551 markets, December 26 18:25 UTC) covers two games that have since settled.

### 5.2 Whole-game snap share, 2023–2026

x = `snap_share_l4` − 0.6. Rows: 18,617 player-games 2022–2026, 18,357 with snap history, 14,513 in the four test seasons.

| Group | Test rows | Brier, baseline | Brier, with snap share | Change [95%] | c by test season (2023 → 2026) |
|---|---:|---:|---:|---|---|
| All | 14,513 | 0.16982 | 0.16980 | −0.00003 [−0.00024, +0.00018] | 0.31, 0.52, 0.46, 0.47 |
| RB | 4,577 | 0.18381 | 0.18430 | +0.00049 [−0.00001, +0.00100] | 0.56, 0.83, 0.36, 0.21 |
| WR | 6,917 | 0.16797 | 0.16765 | −0.00032 [−0.00069, +0.00005] | 0.32, 0.59, 0.71, 0.79 |
| TE | 3,019 | 0.15286 | 0.15261 | −0.00024 [−0.00077, +0.00028] | 0.54, 0.68, 0.71, 0.83 |

The coefficient is positive in all 16 fits, so the baseline under-weights playing time. The gain is too small to register on Brier, and for running backs it is slightly negative. Across all rows the touchdown rate was 24.5%; the baseline predicted 23.8% and the snap version 23.4%, so the offset also drifts the mean a little the wrong way.

### 5.3 NO-touchdown legs rated 90% or better

| Pool | Legs | Season-weeks | Predicted NO | Hit | Residual | z |
|---|---:|---:|---:|---:|---:|---:|
| Baseline rates NO ≥ 90% | 341 | 72 | 90.87% | 93.26% | +2.39 | 1.92 |
| — of those, snap share < 0.35 | 264 | 71 | 90.97% | 94.32% | +3.35 | 2.64 |
| — of those, snap share ≥ 0.35 | 77 | 41 | 90.53% | 89.61% | −0.92 | −0.25 |
| Snap version rates NO ≥ 90% | 923 | 78 | 91.34% | 91.66% | +0.32 | 0.34 |
| — added by snap share (baseline said 88.99%) | 585 | 77 | 90.80% | 90.60% | −0.20 | −0.16 |
| Snap version rates NO ≥ 92% | 205 | 68 | 92.85% | 92.20% | −0.65 | −0.37 |

Inside the baseline's own cell, Brier moved 0.06364 → 0.06312 (−0.00052 [−0.00125, +0.00020]). The mean snap share in the 923-leg pool is 0.23: these are backups and rotation players.

Calibration by predicted NO probability (all groups):

| Predicted NO | Baseline: legs, predicted, hit | Snap version: legs, predicted, hit |
|---|---|---|
| 80–90% | 6,825 · 84.65% · 85.14% | 6,490 · 85.06% · 84.48% |
| 90–93% | 332 · 90.80% · 93.07% | 850 · 91.14% · 91.53% |
| 93–96% | 9 · 93.36% · 100% | 73 · 93.64% · 93.15% |
| 96%+ | none | none |

Stability of the 923-leg pool:

| Split | Legs | Predicted NO | Hit |
|---|---:|---:|---:|
| 2023 | 272 | 91.22% | 91.54% |
| 2024 | 305 | 91.46% | **89.18%** |
| 2025 | 195 | 91.34% | 93.85% |
| 2026 | 151 | 91.29% | 94.04% |
| RB | 529 | 91.60% | 90.93% |
| WR | 291 | 91.05% | 92.44% |
| TE | 103 | 90.83% | 93.20% |

Reading: snap share turns an under-confident 341-leg cell into a calibrated 923-leg cell. That is a real improvement in **coverage at the same accuracy**, not in accuracy. Neither model reaches 96%, one season dips under 90%, and the z of 2.64 for the low-snap split is one of several cuts I looked at. Fitting the offset per position was worse for receivers (435 legs predicted 91.2%, hit 89.0%), so the shadow file uses the pooled fit.

### 5.4 Red-zone features and the estimate, 2026

1,017 player-games (86 games) join a feature row to a touchdown baseline; 655 are in test weeks 13–16 (49 games). Baseline Brier 0.17847.

| Feature | Brier | Change [95%] | c by test week (13 → 16) | Change in the NO 85%+ cell (153 legs) |
|---|---:|---|---|---|
| ln red-zone concentration | 0.17807 | −0.00040 [−0.00131, +0.00051] | −0.02, −0.01, −0.24, −0.21 | **+0.00134 [+0.00044, +0.00224]** |
| ln inside-5 concentration | 0.17777 | −0.00069 [−0.00188, +0.00049] | −0.05, −0.10, −0.21, −0.17 | **+0.00241 [+0.00087, +0.00395]** |
| Estimated red-zone snap share | 0.17792 | −0.00055 [−0.00175, +0.00066] | 0.35, 0.54, 0.34, 0.28 | −0.00028 [−0.00126, +0.00070] |
| Estimated inside-5 snap share | 0.17820 | −0.00027 [−0.00091, +0.00037] | 0.18, 0.21, −0.03, −0.07 | +0.00029 [−0.00039, +0.00096] |
| Whole-game snap share | **0.17709** | −0.00137 [−0.00314, +0.00039] | 0.48, 0.61, 0.71, 0.66 | +0.00005 [−0.00128, +0.00139] |
| Estimate minus snap share | 0.17798 | −0.00048 [−0.00132, +0.00035] | −0.17, +0.11, −0.80, −0.91 | **+0.00100 [+0.00019, +0.00182]** |

- Nothing is significant on all rows. The best single input is whole-game snap share; multiplying it by red-zone concentration makes it worse (0.17792 against 0.17709).
- The pure red-zone terms significantly worsen the NO 85%+ cell, the part of the range these legs live in. That cell was already calibrated (predicted 87.55%, hit 87.58%).
- Running backs (189 test rows): every feature raised Brier, by +0.0033 to +0.0061. Receivers and tight ends (466): −0.0015 for snap share to +0.0010 for the inside-5 estimate.
- The concentration coefficient is positive for running backs and negative for receivers and tight ends in every fold. This repeats the CLA-134 sign reversal with a second, independent construction.

### 5.5 Does the estimate track red-zone usage at all?

Target: the player's share of his team's red-zone carries and targets in the next game (852 player-games, weighted by the team's red-zone opportunities).

| Group | Player-games | r, overall opportunity share | r, past red-zone share | r, snap share | r, estimate | Partial r, red-zone share given overall | Partial r, snap share given overall |
|---|---:|---:|---:|---:|---:|---:|---:|
| All | 852 | 0.638 | 0.626 | 0.170 | 0.196 | 0.092 | −0.102 |
| RB | 227 | 0.596 | 0.585 | 0.579 | 0.574 | 0.071 | 0.134 |
| WR/TE | 625 | 0.304 | 0.248 | 0.250 | 0.199 | 0.002 | 0.061 |

Inside the 5, for running backs (183): overall share 0.511, snap share 0.535, partial r for snap share 0.199. For receivers and tight ends (516) nothing exceeds 0.16.

A player's overall share of the ball predicts his red-zone share as well as his own red-zone history does. Past red-zone usage adds a partial correlation under 0.1. Snap share adds a little for running backs near the goal line and nothing elsewhere. This is why the estimate cannot beat plain snap share: its red-zone ingredient is mostly noise at a six-game window.

### 5.6 Against real prices

**Two settled games** (CIN–IND and WAS–MIN, December 26; quotes taken 3 to 6.5 hours before kickoff; every quote under 5c wide; 88 player markets graded from play text):

| Cell | Legs | NO mid | NO ask | Hit |
|---|---:|---:|---:|---:|
| NO 1+ touchdown, all | 39 | 78.2% | 78.7c | 76.9% |
| — NO ask ≥ 90c | 14 | 92.8% | 93.4c | 92.9% (13 of 14) |
| — snap share < 0.35 | 10 | 88.0% | 88.5c | 90.0% |
| — snap share 0.35–0.60 | 10 | 82.3% | 82.8c | 90.0% |
| — snap share ≥ 0.60 | 16 | 68.5% | 69.0c | 62.5% |
| NO 2+ or 3+ touchdowns, all | 49 | 96.5% | 97.0c | 98.0% |
| — NO ask ≥ 95c | 40 | 98.4% | 99.0c | 100% |

The market already prices snap share: NO asks fall from 88.5c to 69.0c as snap share rises. Fourteen legs cannot show an edge either way.

**Placed legs.** The ledger holds 30 unique player touchdown legs from three games (December 17, 21, 25); all 30 join to a feature row. NO 1+: 20 legs, 17 hits (85.0%), mean ask 84.9c. NO 2+ or 3+: 8 legs, 7 hits, mean ask 87.8c. Two *PROT YES legs, both hit. **Twelve of the 30 were placed after kickoff** and four more have no timing, so most of these asks are in-game prices and cannot be set against a pre-game feature. The legs not marked in-game give NO 1+ 7 of 9 at a mean ask of 86.3c. The three NO 1+ misses were a backup back with a 22% snap share and two tight ends near 60%; no flag separates them. I take nothing from this set beyond the join working on real tickers.

**Today.** Of the 289 shadow rows, 139 have both a quote and a touchdown probability. On the 138 with a tight quote the model's NO averages 75.9% against a 75.1% mid, with a mean absolute gap of 5.0 points. Among legs asked at 90c or more the model is **lower than the ask on 24 of 24** (model 87.7%, mid 92.4%, ask 93.5c). The model tops out near 93% and the market does not, so under the standing rule of rating a leg at the lower of model and mid, none of the 24 would count as a 90% leg today. Their outcomes will be the first rows of the P4 log.

### 5.7 What this means for each priority

| Priority | Finding |
|---|---|
| Protected star floors (*PROT YES) | No use. No touchdown YES leg is near 90% (the most likely scorer on this slate is asked at 75c, the next two at 64c), and CLA-134 found red-zone role moved no yardage or reception floor (32 contrasts, largest t 1.69). |
| Right-tail breakouts and NO ceilings | The only candidate. `LOW_SNAP_SHARE` widens the NO-touchdown pool at unchanged accuracy (section 5.3). `GOAL_LINE_ROLE` marks backs who can break a NO 2+ leg, on 8 placed legs with one miss: no evidence yet. |
| Tail-total and spread boosters | Not applicable; this is a player feature. The team red-zone "finishing" stand-in was tested in CLA-134 and stayed in shadow. |
| Dabble 16-leg accuracy | Dormant: NFL props are switched off in the builder. |
| Combo multiplier efficiency | A NO-touchdown leg at 93.5c multiplies a ticket by about 1.07. Even if the pool were promoted it would be a filler leg, not a multiplier source. |
| Pre-bet and post-mortem auditing | The practical use today: context on every NFL touchdown leg (snap share, staleness, goal-line role) and a log that accumulates priced outcomes. |

---

## 6. Limits

- **The headline feature is not measured.** Every red-zone number here comes from who got the ball, not who was on the field. The null in 5.4 is a null for the stand-in. Exact snaps could still carry information the stand-in lacks, most plausibly for tight ends and goal-line backs.
- **The Python port is unexecuted.**
- **One season, half covered.** The 2026 test has 655 rows in 49 games, and the play text starts in week 7.
- **Week 15 is missing**, so 90% of today's rows rest on data through week 14.
- **No price history.** The only priced outcomes are 88 markets in two games.
- **Touchdown grading from play text** credits the runner or the target. Return and fumble-recovery touchdowns are not counted, which can only make a NO leg look like a hit when it was a miss. It is rare and would be fixed by grading from the weekly file once those games are published.
- **Snap share is "when active".** An inactive player has no snap row; his last four appearances are used, however old within the season.
- **The baseline is simple.** Production touchdown pricing, if any exists, was not available to compare against.

---

## 7. Promotion criteria

All must hold. Until then `PROMOTED` stays `False` in code and the validator rejects any row that says otherwise.

| # | Test | Threshold | Today |
|---|---|---|---|
| P0 | Python port runs | `pytest` passes 28 of 28 and the port reproduces `rzsnap_asof.jsonl` row for row | not run |
| P1 | Exact shares computed | `rz_snap_share` and `i5_snap_share` for 2023–2025 from participation, coverage of scrimmage plays ≥ 95% | not run |
| P2 | Does the exact share say anything new? | partial r of next-game exact red-zone snap share on prior exact share, given prior whole-game snap share, ≥ 0.20 for at least one position. Below 0.10 for all positions: retire NFL-08 as redundant with snap share | unknown |
| P3 | Is the stand-in faithful? | Pearson r between `rz_snap_share_est` and the exact share ≥ 0.85 on 2023–2025 player-games, after fitting the exponent on earlier seasons. Otherwise the 2026 feed carries snap share only | unknown; exponent is a prior |
| P4 | Leg-level gain against prices | on ≥ 750 priced NO-touchdown legs with quotes under 5c wide, over ≥ 10 slates: Brier better than the fresh mid with the upper 95% bound below 0 (clustered on game), and hit rate minus ask ≥ +1.0 point with its lower bound above 0 | 14 legs |
| P5 | Calibration by season | 90%+ pool within ±1.5 points of predicted in every season with ≥ 150 legs, and no season under 90.0% | fails: 2024 at 89.18% |
| P6 | Multiple testing | any flag-by-leg-class effect needs \|z\| ≥ 2.98 (18 tests) | best is 2.64 |
| P7 | Freshness | `asof_through_week` = week − 1 on ≥ 90% of rows for two straight slates | 9% (26 of 289) |
| P8 | Non-interference | after promotion a flag can only remove a leg or annotate it; Protected Picks on, *PROT on every YES prop, Dabble slip exactly 16, switch player instead of tightening a rung | by construction |

Sample size for P4: at a 92% hit rate the standard error on 750 legs is 1.0 point, enough to see a 2-point gap at two standard errors. Today's slate offers 56 tight-quoted NO legs between 90c and 97c, so 750 is roughly 13 full slates: realistically the 2027 season.

If P2 fails, the correct outcome is to keep `LOW_SNAP_SHARE` as a snap-share flag under its own name and drop the red-zone fields.

---

## 8. Tickets

| # | Ticket | Why |
|---|---|---|
| T1 | Run `pytest` on `test_rz_snap_share.py` in an environment that allows Python; fix any divergence from `tests/expected_*` | closes P0 |
| T2 | Run `load_participation_plays` + `zone_counts_from_participation` + `exact_asof` on 2023–2025; compute P2 and P3 with `twin_fidelity` | the question this brief could not answer |
| T3 | Backfill ESPN NFL summaries for week 15 (15 games) and schedule the pull after each slate | removes `STALE_WINDOW` from 260 rows |
| T4 | Save one `KXNFLTD` quote snapshot about an hour before each kickoff window and grade it the next day | builds the P4 sample; one snapshot exists |
| T5 | Wire the audit to read the file as optional context (section 4.1); no status change | makes the log visible on receipts |
| T6 | Trace the Kalshi combo builder's leg loader and confirm the join keys | unverified here |

---

## 9. Reproduction

Everything is in `CLA-224_scripts/README.md`: the one-line jq programs, the file table, the golden values and the traps. In short:

1. P1 and P3 (from the CLA-134 README) build `espn_rz_raw.jsonl` and `rz_tg.jsonl`.
2. S0 builds `sn.jsonl`; F2 builds `rzsnap_asof.jsonl`.
3. Q1 and Q2 build the quote tables; the shadow builder writes `shadow_nfl08_2026w16.jsonl`.
4. E-A, the cell pass, E-B and the persistence pass produce the tables in section 5.
5. Fixture checks: run P1, F2 and X1 on `tests/fixture_*` and compare with `tests/expected_*`.

Constraints that shaped the work: no Python, DuckDB, parquet or gzip reader; no database opened; no production file edited; no bet, RFQ, commit or push. The inputs beyond raw data are the CLA-134 extracts (`pgt.jsonl`, `tdpred.jsonl`), the CLA-221 schedule extracts and the CLA-218 shadow file (for ESPN event ids).
