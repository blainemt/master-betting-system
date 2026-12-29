# CLA-223 — Implementation Prototype: First-Read Target Share (catalog item NFL-07)

Chief Quant & Pre-Live Auditor (Claude). Written December 27, 2026 (PT). Research, spec and prototype only: no production code, database, order, RFQ, daemon or git state was touched.

## Executive summary

1. **The real statistic still cannot be measured from this repository.** First-read share needs FTN's `read_thrown` label. No FTN file is in the repo; the specialist note places the files in a directory this runner may not read. The charted path is written and unit-tested on synthetic plays only.
2. **A working prototype runs today on a box-score stand-in.** It wrote 139 shadow rows for the 10 week-16 games still to kick off (79 usable, 54 outside the trained population, 6 with too little history). Every row is inert: `promoted=false`, `action=NONE`, 0.0 probability change, $0 stake change.
3. **What executed is jq, not Python.** The runner refused every `python3` call. The jq programs are the working prototype. A Python port and 19 test functions are saved beside them but were **not run**; their expected values are the jq outputs on the same fixtures.
4. **The stand-in does not beat the existing receiving model.** Walk-forward over 2023–2026 (7,427 player-games per market, 70 season-weeks): the target-share band lookup has higher Brier than the CLA-081 model at all 14 rungs (2+ receptions 0.1492 against 0.1446; 15+ yards 0.1569 against 0.1524).
5. **It is calibrated but cannot find a protected-grade floor.** Band-rated 90%+ floors hit 92.7% (1,870 legs, rated 92.6%) at 2+ receptions and 91.9% (1,581, rated 91.7%) at 15+ yards. The lookup never rates a leg above 93.9%, so it cannot identify the 96%+ legs a *PROT YES needs.
6. **The "first-read" twin is target share under another name.** Bands built on share of the WR+TE target pool give Brier 0.1494 and 0.1569 at the same two rungs. Nothing is gained.
7. **Seven flags were tested as written; none survives multiplicity.** Of 64 flag-by-cell tests, 4 valid ones reach |t| ≥ 2 (about 3 expected by chance). The strongest: NO 100+ receiving yards on wide receivers with 30%+ of air yards hit 90.1% against a rated 94.3% (413 legs, 4 of 4 seasons low). Its threshold came from an earlier look at the same data, so it stays a shadow flag with a forward test (§8).
8. **Never cap a probability with the lookup.** `min(model, band)` has worse Brier than the model alone in all six cells checked.
9. **Decision: shadow only, $0 stake impact, no gate, veto or probability change.** Promotion needs the charted file and the numeric tests in §8.
10. **Consumer caveat:** the Dabble 16-leg builder takes no NFL legs today (`DABBLE_SPORTS = ('nba', 'nhl')`), so its hook is dormant by design.

Files are in `research/claude_architect/reports/CLA-223_scripts/` (jq programs and field guide in `README.md`, Python port, tests, band table, shadow rows, walk-forward tables, fixtures).

---

## 1. What is on disk (verified)

| Source | Finding |
|---|---|
| FTN charting (`read_thrown`) | Not in the repository (`find` for any `*ftn*` file returns nothing). `research/nfl_specialist/cos061_nfl_track_a_b_specs_2026-12-23.md:15` lists `ftn_charting_{2023..2026}.csv` under `/workspace/nfl_cos050_051/raw` (29 columns, join key `nflverse_game_id` + `nflverse_play_id`, 2026 through week 15). Earlier briefs found reads there blocked; I did not retry. |
| Play-by-play archives (`*.csv.gz`) | Present, but no gzip reader or Python is permitted in this session. Not read. |
| `research/claude_architect/reports/CLA-066_scripts/pg.jsonl` | nflverse weekly player-games 2020–2026, through 4 of the 16 week-16 games. Source of every twin. |
| `research/claude_architect/reports/CLA-133_scripts/fr.jsonl` | 18,732 rows, one per WR/TE player-game and market (receptions, receiving yards; 2022–2026), with as-of twins, outcomes at seven rungs and the CLA-081 walk-forward probability `p2`. 18,726 rows have twins. Used as the test bed and to fit the band table. |
| `data/_guardian_backfill/2026-12-26/nfl/roster_weekly_2026.csv` | Week-16 roster status for 514 WR/TE rows (282 active). Used for the `ROSTER_NOT_ACTIVE` flag. |
| `research/claude_architect/reports/CLA-221_scripts/sched_2026w16.jsonl` and `CLA-218_scripts/shadow_nfl02_upcoming.jsonl` | Sibling extracts: week-16 schedule with kickoff times and final flags; ESPN event ids for the 10 remaining games. |
| `research/loss_autopsy/legs_all.jsonl` via `CLA-133_scripts/real_legs.jsonl` | 137 placed Kalshi NFL receiving legs (Dec 14–25), 97 joined to twins. |

The catalog row (`research/discovery/niche_micro_stats_catalog.md:45`) labels NFL-07 "FREE PUBLIC API". That describes the source, not this repository: the label is right, the file is simply not where this runner can read it.

---

## 2. Feature definitions

All constants sit at the top of `first_read_target_share.py` and inside program S1 of the README.

### 2.1 Window and timing (no look-ahead)

- **Week code** = season × 100 + week. A prediction for a game reads only rows with a smaller week code.
- **Window** = the player's last 8 regular-season games with a stat row, from this or the previous season, strictly before the game. Fewer than 4 usable games gives `NO_HISTORY`.
- **Team sums** come from every QB, RB, WR and TE row of the player's team in each window game.
- **Roster proxy:** a player gets a row when his latest stat row is with that team and falls in one of the team's last two games.
- **Kickoff guard:** no row is written for a game marked final or whose kickoff is not after the build time.

### 2.2 Charted tier (the real statistic; inactive until a file exists)

Each target is classed once:

| Class | Rule |
|---|---|
| `des` | `is_screen_pass = 1`, or `read_thrown = DES` |
| `fr` | `read_thrown = 1` and not a screen |
| `r2` | `read_thrown = 2` |
| `chk` | `read_thrown = CHK` |
| `sd` | `read_thrown = SD` |
| `unk` | anything else, including blank |

A screen is `des` whatever its read label says, so screens and checkdowns never count as first reads. The meanings of `DES` (designed) and `SD` (scramble drill) are taken from the catalog row; I could not check them against FTN's own documentation because web access is withheld in this runner.

Over the player's window games:

```
fr_share        = player fr targets / team fr targets
fr_rate         = player fr targets / player targets
read2_share     = player r2 targets / team r2 targets
checkdown_share = player chk targets / team chk targets
designed_share  = player des targets / team des targets
scramble_share  = player sd targets / team sd targets
charted_coverage= player targets with a known class / player targets
fr_per_route    = player fr targets / routes run        (null: no routes source on disk)
```

The tier switches to `charted` only when the team has at least 60 first-read targets in the window and the player's `charted_coverage` is at least 0.90.

### 2.3 Twin tier (what runs today)

| Field | Definition |
|---|---|
| `ts` | Σ player targets / Σ team targets |
| `fra_twin` | Σ player targets / Σ team WR+TE targets. Removing running-back targets strips most checkdowns and screens; this is the free stand-in for first-read share |
| `ays` | Σ player air yards / Σ team WR+TE air yards |
| `lead` | Share of window games in which the player had the most targets on his team (ties count) |
| `ts3`, `ts_trend` | Target share over the last 3 window games; `ts3 − ts` |
| `ts_cv` | SD of single-game target share / (`ts` + 0.0001) |
| `ts_min` | Lowest single-game target share |
| `team_rb_share` | Σ team RB targets / Σ team targets |
| `last4_targets_avg` | Targets in the last 4 window games / 4 |
| `ts_band` | 0–6 from cuts 0.10, 0.13, 0.16, 0.19, 0.22, 0.26 (a value on a cut goes up) |

**Trained population.** The band table was fitted on the CLA-081 eligible set: 4+ prior games and a last-four average of 3+ targets. A player below 3.0 gets status `OUT_OF_PANEL` and no probability.

### 2.4 Band lookup (`p_twin`)

For each market, position (WR, TE) and band:

```
p(rung) = (hits + 30 × position hit rate) / (rows + 30)
```

The shadow row publishes ten reference rates: YES at 2+, 3+, 4+ receptions and 15+, 25+, 40+ yards; NO at 6+, 8+ receptions and 75+, 100+ yards. The shipped table uses all 18,726 panel rows (through week code 202616, all games already final). Examples:

| Cell | Rows | 2+ rec YES | 15+ yds YES | 100+ yds NO |
|---|---:|---:|---:|---:|
| WR, share under 0.10 | 582 | 53.4% | 57.3% | 98.0% |
| WR, 0.16–0.19 | 1,059 | 78.2% | 77.8% | 93.6% |
| WR, 0.22–0.26 | 1,041 | 91.4% | 90.3% | 85.0% |
| WR, 0.26 and over | 1,173 | 93.9% | 92.9% | 75.9% |
| TE, 0.19–0.22 | 372 | 88.0% | 83.0% | 96.0% |
| TE, 0.26 and over | 95 | 93.4% | 90.0% | 90.5% |

These are base rates for context. They are not prices and must not cap or raise a leg (§5.6).

### 2.5 Flags (informational)

| Flag | Rule | Where the threshold came from |
|---|---|---|
| `FR_TWIN_ALPHA` | `fra_twin ≥ 0.274` and `lead ≥ 0.5` | Panel 75th percentile of pool share |
| `FR_TWIN_THIN_SHARE` | `ts < 0.10` | Panel 10th percentile |
| `FR_TWIN_VOLATILE` | `ts_cv ≥ 0.484` | Panel 75th percentile |
| `FR_TWIN_FADING` | `ts_trend ≤ −0.043` | Panel 10th percentile |
| `FR_TWIN_RISING` | `ts_trend ≥ 0.05` | Panel 90th percentile |
| `FR_TWIN_DEEP_ROLE` | WR and `ays ≥ 0.30` | CLA-133, which had already looked at outcomes |
| `FR_TWIN_SHORT_WINDOW` | fewer than 8 window games | Definition |
| `ROSTER_NOT_ACTIVE` | No week-16 roster row, status not `ACT`, or roster team differs | Definition |

The five percentile thresholds were read from the feature distribution of the whole panel (test seasons included) before any outcome was examined. That is a mild look-ahead on the feature scale, not on results. The deep-role threshold is in-sample.

---

## 3. The prototype

### 3.1 What ran

| Program (README) | Does | Output |
|---|---|---|
| R1 | Week-16 roster status | `roster_latest.jsonl` |
| B1 | Band table from the full panel | `band_table.json` (28 band cells, 4 position rows) |
| S1 | Twins, band, flags and shadow rows for games not yet kicked off | `shadow_nfl07_upcoming.jsonl` |
| C1 | Charted first-read shares from target-level rows | Fixture output only |
| W1–W4 | Walk-forward band probabilities, summary, flag tests, disagreement test | `wf_*.jsonl` |

### 3.2 Python reference port (not executed)

`first_read_target_share.py` (standard library only, 556 lines) mirrors S1, B1 and C1:

| Function | Purpose |
|---|---|
| `band`, `read_class`, `r4`, `kickoff_utc`, `player_key` | Primitives |
| `team_game_totals`, `player_histories`, `team_game_lists` | Tables from player-game rows |
| `twin_window`, `twin_features`, `twin_flags` | §2.1, §2.3, §2.5 |
| `build_band_table`, `p_twin` | §2.4; `max_week_code` gives a walk-forward table |
| `charted_features`, `charted_ok` | §2.2 |
| `make_shadow_row`, `validate_shadow_row`, `upcoming_shadow` | §4 |
| `main` | CLI: `band-table`, `shadow` (accepts `--charted-targets`) |

I could not run it. Treat it as a careful translation whose first run is still owed (ticket T2).

### 3.3 Unit-test examples

The fixtures were run through the jq programs, and the outputs matched values I had worked out by hand beforehand. The Python tests assert the same numbers.

**Twin fixture** (team AAA, weeks 1–8 feed a week-9 prediction; week-9 rows are a planted leak):

| Player | Setup | Expected and observed |
|---|---|---|
| W1 (WR) | 10 targets a game, 100 air yards | `ts` 80/191 = 0.4188; `fra_twin` 80/175 = 0.4571; `ays` 0.5079; `lead` 1.0; `ts3` 0.3704; trend −0.0485; band 6; flags ALPHA, FADING, DEEP_ROLE; 2+ receptions rate 0.939 (cell of 1,173) |
| W3 (WR) | 2 targets for five games, then 6 | `ts` 0.1466; `fra_twin` 0.16; trend +0.0756; `ts_cv` 0.4334; band 2; flag RISING |
| W2 (WR) | 5 targets; roster status `RES` | `ts` 0.2094; band 4; flag `ROSTER_NOT_ACTIVE` |
| T1 (TE) | 3 targets; roster row with another team | `ts` 0.1257; band 1; flag `ROSTER_NOT_ACTIVE` |
| N1 (WR) | 3 games only | `NO_HISTORY`, no probability |
| R1 (RB) | 2 targets | No row; his targets count in team sums only |

| Guard | Observed |
|---|---|
| No look-ahead | Week-9 rows (W1 cut to 1 target, W2 raised to 15) changed nothing; every row reads through week code 202608 |
| Final game | Skipped |
| Kickoff already passed | Skipped |
| Opponent with no history | No rows |

**Charted fixture** (four games; per game W1 has 6 first reads and 1 second read, W2 has 2 first, 2 second and 1 scramble drill, T1 has 1 first and 1 checkdown, R1 has 1 designed screen and 2 checkdowns; game 1 adds an R1 screen labelled read 1; game 4 adds one unlabelled W2 target):

| Player | Observed |
|---|---|
| Team | 36 first-read targets: the screen labelled read 1 was classed as designed |
| W1 | `fr_share` 24/36 = 0.6667; `fr_rate` 24/28 = 0.8571; `read2_share` 0.3333 |
| W2 | `fr_share` 0.2222; `fr_rate` 0.381; `scramble_share` 1.0; `charted_coverage` 20/21 = 0.9524 |
| T1 | `fr_share` 0.1111; `checkdown_share` 0.3333 |
| R1 | `fr_share` 0; `checkdown_share` 0.6667; `designed_share` 1.0 |

**Python-only tests** (written, not run): band edges at 0.10 and 0.26; nine validator rejections (`promoted=true`, `action=VETO`, non-zero `leg_adjust_pp` or `max_stake_change_usd`, `sport=SOCCER`, `status=BLOCK`, `mode=live`, an unknown flag, an extra key); NaN rejection; a probability on a `NO_HISTORY` row; shrinkage arithmetic `(9 + 30 × 0.80) / 40 = 0.825`; the 60-target charted minimum; row-for-row equality with the saved jq fixture output.

---

## 4. Shadow-output schema (`cla223.nfl07.v1`)

One JSON object per line, one row per WR/TE per team per scheduled game. 37 top-level keys.

| Field | Type | Meaning |
|---|---|---|
| `schema_version`, `feature_set`, `mode` | string | `cla223.nfl07.v1`, `nfl07_first_read_target_share`, `shadow` |
| `generated_at_utc` | string | Build time |
| `sport` | string | Always `NFL` |
| `game_id`, `season`, `week` | string, int, int | nflverse game id |
| `gameday`, `kickoff_et`, `kickoff_utc` | string | Schedule |
| `espn_event_id` | string or null | Key used by the pre-bet audit's context maps |
| `kalshi_teams` | string | Away + home in Kalshi codes (`JAX`→`JAC`, `LA`→`LAR`; mapping taken from CLA-218) |
| `team`, `opponent`, `home_away` | string | nflverse codes |
| `player_id`, `player_name`, `player_key`, `position` | string | GSIS id; name; letters-only lower-case key; `WR` or `TE` |
| `roster_status` | string or null | Latest weekly roster status (`ACT`, `RES`, `DEV`, ...) |
| `status` | string | `OK_CHARTED`, `OK_TWIN_ONLY`, `OUT_OF_PANEL`, `NO_HISTORY` |
| `first_read_tier` | string | `charted`, `twin_only`, `none` |
| `asof_through_week_code` | int | Latest week code read for this player |
| `window_games`, `window_targets`, `window_team_targets` | int | Window size |
| `features` | object | 21 fixed keys: 10 charted (null today) and 11 twin (§2.2–2.3) |
| `p_twin` | object or null | 10 reference rates (§2.4); null unless status is `OK_*` |
| `p_twin_cell_n` | int or null | Rows behind the band cell |
| `flags` | list | §2.5 |
| `applies_to` | list | `wr_te_receptions`, `wr_te_receiving_yards` |
| `promoted` | bool | Always `false` |
| `action` | string | Always `NONE` |
| `leg_adjust_pp` | number | Always 0 |
| `max_stake_change_usd` | number | Always 0 (dollars) |
| `notes` | string | Plain-language caveat |

Sample from today's file (features abridged):

```json
{"schema_version": "cla223.nfl07.v1", "feature_set": "nfl07_first_read_target_share", "mode": "shadow",
 "generated_at_utc": "2026-12-27T13:36:06Z", "sport": "NFL", "game_id": "2026_16_JAX_DAL",
 "season": 2026, "week": 16, "gameday": "2026-12-27", "kickoff_et": "20:20",
 "kickoff_utc": "2026-12-28T01:20:00Z", "espn_event_id": "401873154", "kalshi_teams": "JACDAL",
 "team": "DAL", "opponent": "JAX", "home_away": "home", "player_id": "00-0036358",
 "player_name": "CeeDee Lamb", "player_key": "ceedeelamb", "position": "WR", "roster_status": "ACT",
 "status": "OK_TWIN_ONLY", "first_read_tier": "twin_only", "asof_through_week_code": 202615,
 "window_games": 8, "window_targets": 87, "window_team_targets": 250,
 "features": {"fr_share": null, "fr_rate": null, "ts": 0.348, "fra_twin": 0.3884, "ays": 0.3712,
              "lead": 0.75, "ts_trend": -0.0605, "ts_cv": 0.2737, "last4_targets_avg": 8.75,
              "ts_band": 6, "...": "..."},
 "p_twin": {"rec2_yes": 0.939, "recy15_yes": 0.929, "rec6_no": 0.5423, "recy100_no": 0.7589, "...": "..."},
 "p_twin_cell_n": 1173, "flags": ["FR_TWIN_ALPHA", "FR_TWIN_FADING", "FR_TWIN_DEEP_ROLE"],
 "applies_to": ["wr_te_receptions", "wr_te_receiving_yards"], "promoted": false, "action": "NONE",
 "leg_adjust_pp": 0, "max_stake_change_usd": 0,
 "notes": "shadow only; twin is a box-score stand-in, not a charted first read"}
```

**Today's file** (built 05:36 PT; first kickoff 10:00 PT): 139 rows over 10 games (TB–ATL, CLE–BAL, LAC–MIA, ARI–NO, NE–NYJ, CAR–PIT, TEN–LV, SF–KC, JAX–DAL, NYG–DET).

| Count | Value |
|---|---:|
| `OK_TWIN_ONLY` / `OUT_OF_PANEL` / `NO_HISTORY` | 79 / 54 / 6 |
| Usable rows with an active roster status | 78 (56 WR, 22 TE) |
| `ROSTER_NOT_ACTIVE` | 5 |
| Among the 78: ALPHA / DEEP_ROLE / VOLATILE / RISING / SHORT_WINDOW / FADING / THIN | 17 / 18 / 20 / 12 / 7 / 6 / 4 |
| Among the 78: 2+ receptions rate 0.90+ / 15+ yards rate 0.90+ | 17 / 16 |
| Among the 78: NO 100+ yards rate 0.90+ | 54, of which 3 carry DEEP_ROLE |
| Rows breaking an inert-field rule | 0 |

### 4.1 How each consumer reads it

Line numbers were re-checked at about 05:33 PT on December 27 against the working tree.

| Consumer | Join | Contract while `promoted=false` |
|---|---|---|
| **Pre-bet audit** (`research/preflight/prebet_audit.py`) | `load_context` (line 736) keys context by sport and ESPN event; `_lookup_game_state` (line 767) matches a leg by its Kalshi game code. Use `espn_event_id` or `kalshi_teams`, then `player_name`. `KXNFLREC` and `KXNFLRECYDS` are in `PLAYER_PROP_SERIES` (lines 92–97). | Record `status`, `ts_band`, the matching `p_twin` rate and `flags` on the receipt. The status rank at line 76 (`PASS < UNVERIFIED < FLAG < BLOCK`) is not moved by this feed. A missing or stale file is not `UNVERIFIED`; the feed is optional. |
| **Kalshi parlay builder** | Same keys plus `player_id` or `player_name`. | Copy `flags` into leg metadata for the post-mortem. No change to leg set, rung, price or multiplier. Protected Picks stays on and every YES player prop stays a *PROT ticker; the schema has no field that could say otherwise, and `is_prot_leg` (line 232) is untouched. |
| **Dabble 16-leg builder** (`research/dabble_tracking/build_dabble16_v2.py`) | `norm(player_name)` (line 126) and `team`. Do not use `player_key`: it keeps suffixes that `norm()` drops. | Dormant: `DABBLE_SPORTS = ('nba', 'nhl')` (line 65). If NFL props return, log flags only. `N_LEGS = 16` (line 79) is never changed by this feed. |

Rules that hold after any future promotion:

- A flag may only **remove** a leg from consideration or mark it for the audit. It never adds a leg and never tightens a rung.
- If a removed leg leaves a Dabble slip short, the builder fills from its backups (`N_BACKUPS = 6`, line 80) so the slip is exactly 16 legs.
- If a safer ceiling rung is at its exposure cap, switch to a different player. This feed can rank the alternatives (prefer a high `recy100_no` with no `FR_TWIN_DEEP_ROLE`); it must not suggest a tighter rung on the same player.
- Stakes are in dollars and this feed's stake change is $0.

I did not trace the Kalshi combo path's own leg loader. The join keys above are the ones the audit already uses; builder-side wiring is a ticket (§10), not a verified fact.

---

## 5. Walk-forward backtest

### 5.1 Design

- **Rows:** WR/TE player-games in the CLA-081 eligible set with a twin window. Test seasons 2023, 2024, 2025, 2026 (1,951 / 1,939 / 1,903 / 1,634 player-games per market; 7,427 in all; 70 season-weeks).
- **Splits:** for test season S the band table uses seasons 2022 to S−1 only. Twins use games strictly before each game.
- **Control:** `p2`, the CLA-081 nested model's walk-forward probability. It is a model, not a market price. No quoted price enters this backtest.
- **Errors:** clustered on season-week.
- **Bias to keep in mind:** the weekly file has no row for a dressed player with no target, carry or pass, so every hit rate here is an upper bound.

### 5.2 Band lookup against the control

| Rung | Hit rate | Brier, band | Brier, control | Difference (SE) |
|---|---:|---:|---:|---:|
| 2+ receptions | 78.97% | 0.1492 | 0.1446 | +0.0046 (0.0009) |
| 3+ | 62.29% | 0.2028 | 0.1966 | +0.0062 (0.0011) |
| 4+ | 45.73% | 0.2130 | 0.2038 | +0.0092 (0.0011) |
| 5+ | 31.65% | 0.1863 | 0.1776 | +0.0087 (0.0010) |
| 6+ | 20.91% | 0.1460 | 0.1393 | +0.0067 (0.0009) |
| 8+ | 7.69% | 0.0663 | 0.0637 | +0.0026 (0.0005) |
| 10+ | 2.41% | 0.0229 | 0.0222 | +0.0007 (0.0002) |
| 15+ yards | 77.99% | 0.1569 | 0.1524 | +0.0045 (0.0010) |
| 25+ | 64.47% | 0.2023 | 0.1961 | +0.0063 (0.0011) |
| 40+ | 46.37% | 0.2185 | 0.2104 | +0.0081 (0.0011) |
| 50+ | 36.26% | 0.2026 | 0.1950 | +0.0076 (0.0010) |
| 75+ | 18.12% | 0.1338 | 0.1298 | +0.0040 (0.0007) |
| 100+ | 8.16% | 0.0696 | 0.0685 | +0.0012 (0.0004) |
| 125+ | 3.53% | 0.0330 | 0.0322 | +0.0007 (0.0002) |

Positive means the band lookup is worse. It is worse at every rung, by 3 to 9 standard errors.

The lookup is still far better than knowing only the position: a position-only rate gives Brier 0.1663 at 2+ receptions and 0.1718 at 15+ yards.

### 5.3 Legs rated 90% or better

| Set | Rated by | Legs | Hit rate | Mean rating |
|---|---|---:|---:|---:|
| YES 2+ receptions | Band | 1,870 | 92.67% | 92.55% |
| YES 2+ receptions | Control | 1,665 | 93.93% | 93.98% |
| YES 15+ yards | Band | 1,581 | 91.90% | 91.67% |
| YES 15+ yards | Control | 1,626 | 93.97% | 94.15% |
| NO 6+ receptions | Band | 1,271 | 96.22% | 94.09% |
| NO 6+ receptions | Control | 2,666 | 94.56% | 94.25% |
| NO 8+ receptions | Band | 4,758 | 96.41% | 95.92% |
| NO 8+ receptions | Control | 5,446 | 96.49% | 96.66% |
| NO 75+ yards | Band | 2,337 | 94.01% | 93.31% |
| NO 75+ yards | Control | 2,793 | 94.02% | 94.25% |
| NO 100+ yards | Band | 4,713 | 96.92% | 96.36% |
| NO 100+ yards | Control | 5,031 | 96.56% | 96.62% |

Reliability at 2+ receptions:

| Rating bin | Band: legs, hit, rated | Control: legs, hit, rated |
|---|---|---|
| under 0.50 | none | 250, 37.6%, 37.2% |
| 0.50–0.70 | 1,452, 57.1%, 61.4% | 1,713, 61.1%, 60.0% |
| 0.70–0.80 | 2,514, 74.9%, 74.6% | 1,668, 78.8%, 75.7% |
| 0.80–0.90 | 1,591, 89.3%, 86.7% | 2,131, 86.6%, 86.9% |
| 0.90–0.95 | 1,870, 92.7%, 92.6% | 867, 91.6%, 91.2% |
| 0.95 and over | none | 798, 96.5%, 97.0% |

The band lookup is calibrated to within 2.6 points in every populated bin above 0.70 (it runs 4.3 points high in the 0.50–0.70 bin). Its limit is resolution: its top cell is 93.9%, and the control's 0.95+ bin (798 legs at 96.5%) is exactly the set a protected YES floor needs. At 15+ yards the control's 0.95+ bin holds 804 legs at 94.8% against a 95.8% rating, so even the model runs about a point high there.

### 5.4 Pool share against target share

| Rung | Brier, target-share bands | Brier, pool-share bands |
|---|---:|---:|
| 2+ receptions | 0.14920 | 0.14942 |
| 4+ receptions | 0.21295 | 0.21346 |
| 6+ receptions | 0.14595 | 0.14610 |
| 15+ yards | 0.15694 | 0.15689 |
| 50+ yards | 0.20257 | 0.20263 |
| 100+ yards | 0.06964 | 0.06955 |

Across all 14 rungs the largest gap is 0.0010 (5+ receptions: 0.1863 against 0.1873, in favour of target share). CLA-133 measured a 0.989 correlation between the two and no added information; this confirms it at leg level. The shadow row carries `fra_twin` for the record, and the lookup is keyed on plain target share.

### 5.5 Flags as written

Cells are legs the control rates 0.90+ (and, for breakouts, YES at 0.15+). "Gap" is hit rate minus rating; the test statistic is the flagged gap minus the unflagged gap.

| Cell | Flag | Flagged: legs, hit, rated | Unflagged: legs, hit, rated | Difference (SE) | t |
|---|---|---|---|---:|---:|
| NO 100+ yards | DEEP_ROLE | 413, 90.07%, 94.25% | 4,618, 97.14%, 96.83% | −4.48 pp (1.53) | −2.93 |
| NO 75+ yards | DEEP_ROLE | 50, 80.00%, 93.01% | 2,743, 94.28%, 94.27% | −13.01 pp (6.03) | −2.16 |
| NO 6+ receptions | THIN_SHARE | 729, 97.39%, 95.84% | 1,937, 93.50%, 93.66% | +1.72 pp (0.73) | +2.36 |
| YES 100+ yards (breakout) | SHORT_WINDOW | 32, 9.38%, 22.74% | 1,328, 22.97%, 22.48% | −13.85 pp (5.27) | −2.63 |
| YES 2+ receptions | ALPHA | 1,108, 95.49%, 94.80% | 557, 90.84%, 92.35% | +2.19 pp (1.40) | +1.56 |
| YES 15+ yards | ALPHA | 1,137, 94.55%, 94.52% | 489, 92.64%, 93.32% | +0.71 pp (1.55) | +0.46 |
| YES 2+ receptions | FADING | 176, 93.18%, 94.22% | 1,489, 94.02%, 93.96% | −1.10 pp (1.75) | −0.63 |
| YES 15+ yards | FADING | 188, 92.02%, 94.09% | 1,438, 94.23%, 94.16% | −2.13 pp (1.99) | −1.07 |
| YES 15+ yards | VOLATILE | 41, 87.80%, 93.12% | 1,585, 94.13%, 94.18% | −5.26 pp (4.76) | −1.11 |
| NO 100+ yards | ALPHA | 201, 91.04%, 93.73% | 4,830, 96.79%, 96.74% | −2.74 pp (2.02) | −1.36 |
| YES 8+ receptions (breakout) | RISING | 192, 28.65%, 24.81% | 1,166, 22.73%, 24.65% | +5.76 pp (3.31) | +1.74 |

**Multiplicity.** 64 flag-by-cell tests ran (`wf_flags.jsonl`). Six reach |t| ≥ 2; two of those rest on 6 and 5 flagged legs and are discarded. That leaves 4 of 62, against about 3 expected by chance. The smallest p-value (about 0.003) times 62 is about 0.2. Nothing passes a Holm correction.

**Season stability of the two most interesting rows:**

| Season | DEEP_ROLE, NO 100+ yards: legs, hit, rated | Rest: legs, hit, rated | ALPHA, YES 2+ rec: legs, hit, rated | Rest: legs, hit, rated |
|---|---|---|---|---|
| 2023 | 110, 88.2%, 94.5% | 1,216, 97.1%, 97.1% | 297, 94.6%, 95.2% | 152, 89.5%, 92.2% |
| 2024 | 92, 89.1%, 93.9% | 1,212, 96.2%, 96.8% | 317, 98.1%, 94.4% | 131, 91.6%, 92.1% |
| 2025 | 119, 90.8%, 94.2% | 1,125, 97.4%, 96.7% | 293, 94.2%, 94.9% | 164, 92.1%, 92.8% |
| 2026 | 92, 92.4%, 94.3% | 1,065, 97.9%, 96.7% | 201, 94.5%, 94.9% | 110, 90.0%, 92.2% |

- **Deep role:** the flagged ceiling under-hits its rating in 4 of 4 seasons (by 6.3, 4.8, 3.5 and 2.0 points), shrinking each year. CLA-133 found the same pattern on the same rows, so this is a replication of method, not independent evidence. No real ask is in the test, and the standing finding is that asks out-predict box models.
- **Alpha:** flagged floors sit on their rating in 3 of 4 seasons; the difference comes mostly from non-alpha floors under-hitting by 0.5 to 2.7 points. Same sign in 4 of 4 seasons, not significant pooled.

### 5.6 Using the lookup as a second opinion

Legs the control rates 0.90+, split by whether the band-side rate is under 0.90:

| Cell | Band under 0.90: legs, hit, control rating | Band 0.90+: legs, hit, control rating | Difference (SE) | t |
|---|---|---|---:|---:|
| YES 2+ receptions | 403, 92.56%, 92.63% | 1,262, 94.37%, 94.42% | −0.02 pp (1.45) | −0.02 |
| YES 15+ yards | 457, 94.31%, 92.96% | 1,169, 93.84%, 94.62% | +2.13 pp (1.31) | +1.62 |
| NO 6+ receptions | 1,459, 92.60%, 93.28% | 1,207, 96.93%, 95.43% | −2.18 pp (0.71) | −3.06 |
| NO 8+ receptions | 954, 93.08%, 93.62% | 4,492, 97.22%, 97.30% | −0.46 pp (0.89) | −0.51 |
| NO 75+ yards | 813, 91.76%, 92.92% | 1,980, 94.95%, 94.80% | −1.31 pp (1.05) | −1.25 |
| NO 100+ yards | 681, 92.07%, 93.95% | 4,350, 97.26%, 97.04% | −2.11 pp (1.15) | −1.84 |

- On YES floors a disagreeing lookup tells you nothing.
- On NO ceilings the sign is consistent (4 of 4 negative) and one cell is significant: when both rate NO 6+ receptions at 0.90+, the leg hit 96.9% against the control's 95.4%. Twelve tests ran here; the one at t −3.06 is borderline after correction.
- **Capping is harmful.** Brier of `min(control, band)` against the control alone: 0.0580 vs 0.0564 (2+ receptions), 0.0588 vs 0.0567 (15+ yards), 0.0542 vs 0.0508 (NO 6+), 0.0342 vs 0.0332 (NO 8+), 0.0579 vs 0.0558 (NO 75+), 0.0332 vs 0.0326 (NO 100+). Worse in all six.

### 5.7 Placed Kalshi legs (December 14–25)

97 placed receiving legs joined to twins. Counts are legs; player-games in brackets.

| Side | Group | Legs | Hit | Mean ask where recorded |
|---|---|---:|---:|---:|
| YES | ALPHA | 8 (4) | 8 | 0.847 |
| YES | Not ALPHA | 38 (15) | 30 | 0.817 |
| NO | DEEP_ROLE | 6 (1) | 5 | 0.855 |
| NO | Not DEEP_ROLE | 45 (17) | 43 | 0.882 |
| NO | THIN_SHARE | 7 (2) | 7 | 0.863 |

All 8 YES misses here are non-alpha, but CLA-133 found that 8 of the ledger's 10 YES receiving misses came from one game (New England at Kansas City, December 21). Four alpha player-games and one deep-role player-game decide nothing.

### 5.8 What this means for each priority

| Priority | Reading |
|---|---|
| Protected star floors | No lift. The lookup tops out at 93.9% and the control's 0.95+ set is where protected floors live. The alpha flag points the right way (+2.2 points, t 1.56) but is not established. |
| Right-tail breakouts | Nothing significant at 8+ receptions or 100+ yards. A rising share is +5.8 points at 8+ receptions (t 1.74) on 192 legs. |
| Tail-total and spread boosters | Not re-run. CLA-133 tested team target concentration on those legs: 0 of 20 tests. |
| Dabble 16-leg accuracy | No bearing today: NFL props are off in the builder, and only 6 graded Dabble NFL receiving legs exist. |
| Combo multiplier efficiency | No bearing: the feed carries no price and a $0 stake change. |
| Pre-bet and post-mortem auditing | The practical use. Receipts can carry band, base rate and flags so that misses can later be tabulated by flag, which is how the deep-role and thin-share patterns get an honest forward test. |

---

## 6. Charted label contract (for the day the file is readable)

**Source.** nflverse FTN charting, one CSV per season. Needed columns: `nflverse_game_id`, `nflverse_play_id`, `read_thrown`, `is_screen_pass`. Useful later: `is_throw_away`, `is_catchable_ball`, `is_contested_ball`, `is_drop`.

**Join.** To play-by-play on game id and play id, keeping pass plays with a non-null `receiver_player_id`, no sack, no spike and no two-point try. Position comes from the weekly roster by GSIS id. The specialist note reports a 97.83% play match in 2023 and 100% in 2024–2026; I did not reproduce those figures.

**Target-row file** (JSONL, one row per charted target), which `--charted-targets` and program C1 read:

| Field | Type | Notes |
|---|---|---|
| `g`, `s`, `w` | string, int, int | nflverse game id, season, week |
| `play_id` | int | Unique within the game |
| `tm` | string | Possession team |
| `receiver_id` | string | GSIS id |
| `pos` | string | `WR`, `TE`, `RB`, ... |
| `read_thrown` | string | `1`, `2`, `CHK`, `SD`, `DES` or blank |
| `is_screen_pass` | 0 or 1 | A 1 forces class `des` |

**Checks before use.**

1. No duplicate game and play pair.
2. Every label is one of the six values; anything else is reported and classed `unk`.
3. At least 95% of each game's targets carry a known label.
4. Each pull stores its fetch time. A game may feed a prediction only if the pull that contains it finished before that kickoff. I do not know FTN's publication lag; it must be measured before any live use.
5. One snapshot joined to a whole season is a leak. CLA-118 and CLA-133 measured that a season-to-date share inflates apparent gains several-fold (+3.3 R² points and 23–53 × 10⁻⁴ Brier for a leaky target share).

**Not available:** first-read targets per route. Routes exist only in a 2025 participation file outside the repo and in a single PFF snapshot. `fr_per_route` stays null.

---

## 7. Decision

- **Keep NFL-07 in shadow.** $0 stake impact, no gate, no veto, no probability change, no rung change.
- **Do not use `p_twin` as a probability for selection or as a cap.** It is a base rate for receipts.
- **Do not build on the pool-share twin.** It is target share.
- **Carry two patterns into a forward test** (deep-role NO yardage ceilings; thin-share NO 6+ receptions), recorded through audit receipts, with the pass marks in §8.
- **The next real step is data access,** not modelling: get the FTN file readable inside the repo with fetch-time receipts, then run the charted tier through the CLA-133 harness.

---

## 8. Promotion criteria

All must hold. Until then `PROMOTED` stays `False`.

**A. Data**
1. FTN charting readable inside the repository for 2023–2026, each pull with a fetch time before the kickoffs it feeds.
2. At least 95% of targets labelled in each included game; zero duplicate plays.
3. The Python port's tests pass, and its output on the two fixtures equals the saved jq output.

**B. Feature**
4. `fr_share` correlates below 0.95 with 8-game target share (the pool-share twin is at 0.989).
5. Walk-forward, `fr_share` adds at least 1.0 R² point on next-game target share beyond the 8-game share. CLA-133's fidelity simulation puts visibility in leg Brier at 1–2 points and needs about 7 points to lift the 2+ reception 90% set from 93.2% to 95.0%.
6. The leak canary (a season-to-date version of the same feature) is reported beside every result.

**C. Legs (walk-forward by season, season-week clusters)**
7. At most 4 pre-registered features; Holm-adjusted p below 0.05.
8. On YES floors or NO ceilings: Brier change against the control plus target share with a 95% interval entirely below zero, and the same sign in every test season (at least 3).
9. Calibration at 0.90+ within ±1.0 pp on at least 1,500 legs.
10. A flagged-versus-unflagged gap of at least 3.0 pp with an interval excluding zero on at least 400 flagged legs.
11. On real quoted Kalshi legs: lower Brier than the fresh mid under the `min(model, mid)` rule on at least 300 legs from at least 30 games. Beating a base rate or the box model does not qualify.

**D. Forward test of the two twin patterns (pre-registered here)**
12. Deep role: from week 17 of 2026 on, at least 300 flagged player-games rated 0.90+ NO at 75+ or 100+ yards, hit rate at least 3.0 pp below unflagged with an interval excluding zero, and at least 150 quoted flagged legs hitting at least 2.0 pp under their ask.
13. Thin share: same form on NO 6+ receptions, direction reversed (flagged legs out-hit), at least 300 flagged player-games.
14. If neither mark is met by week 10 of the 2027 season, drop every `FR_TWIN_*` flag from the file.

**E. Rollout if A–C pass**
15. First four weeks: audit status `FLAG` at most (never `BLOCK`), veto-only, probability shading capped at 2.0 pp, stake change $0.
16. Kill rule: after 200 flagged legs, if flagged and unflagged hit rates are within 1.0 pp, retire the flag.
17. Standing rules unchanged: Protected Picks on, *PROT on every YES player prop, Dabble slips exactly 16 legs (refill from backups), switch player rather than tighten a capped ceiling rung, stakes in dollars, six core sports only.

---

## 9. Verified, hypothesised, not verified

**Verified in this session**
- No FTN file is in the repository.
- Programs S1, B1, C1 and W1–W4 ran; the fixture outputs equal the hand-computed values in §3.3.
- Every number in §5 comes from `wf_band.jsonl` and the tables beside it.
- The shadow file has 139 rows, 37 keys each, none breaking an inert-field rule.
- Consumer line numbers in §4.1.

**Hypothesised (my reading)**
- Removing running-back targets approximates removing checkdowns and screens. Untestable without the labels.
- The deep-role under-hit is a real profile effect that prices may already hold.
- A charted first-read share will correlate with target share at 0.9 or higher and so struggle to clear criterion 5.

**Not verified**
- The Python module and its tests (never executed).
- FTN label semantics, match rates and publication lag.
- Any comparison with a quoted price in the walk-forward.
- The Kalshi team-code map beyond the two exceptions inherited from CLA-218.
- The Kalshi combo builder's leg loader.
- 2026 data ends with 4 of 16 week-16 games; the December 26 games are not in the player file.

**Known weaknesses of the prototype**
- jq program S1 uses a fixed +5 hours for Eastern time, correct only in standard time. The Python port uses the time zone.
- A roster `ACT` status does not exclude game-day inactives.
- The tight-end top band has 95 rows and is not monotone at 75+ yards.
- Five flag thresholds use whole-panel percentiles; one is in-sample (§2.5).

---

## 10. Tickets

| # | Ticket | Owner | Done when |
|---|---|---|---|
| T1 | Bring `ftn_charting_{2023..2026}.csv` into the repo data tree with a fetch-time receipt per pull | Data | Program C1 runs on real targets and prints label coverage by season |
| T2 | Run the port's tests in a Python-enabled session; fix any difference from the jq fixture output | Research | 27 cases pass; `shadow` CLI reproduces today's 139 rows |
| T3 | Charted-tier walk-forward in the CLA-133 harness against criteria 4–11 | Research | Report with the leak canary beside each result |
| T4 | Nightly shadow build after the nflverse weekly refresh; audit receipts record `ts_band`, base rate and flags | Bet Placer (shadow hook only) | Receipts for one full week carry the fields; no status changes |
| T5 | Post-mortem table of placed NFL receiving legs by flag | Post-mortem | Weekly table with player-game counts |
| T6 | Forward test of criteria 12–13 | Research | Verdict at the stated sample sizes or the week-10 2027 sunset |
| T7 | Routes source for `fr_per_route` | Data | A per-game routes count with fetch times, or a documented "not available" |
