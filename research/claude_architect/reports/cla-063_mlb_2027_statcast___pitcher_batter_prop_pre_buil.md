# CLA-063: MLB 2027 Statcast and pitcher/batter prop pre-build — data plan, features and safe-leg candidates

**Worker:** Claude Architect, Worker 8. **Date:** 2026-12-26 (PT), 88 days before the listed Opening Day (Wed 2027-03-24 [V, `research/mlb_specialist/PLAN.md:3`]). **Type:** research and specification only. No production file was edited, no SQLite database was opened, no service was touched, no bet was placed, nothing was committed or pushed, and no network call was made.

**Relation to earlier reports.** CLA-014 is the MLB architecture and 34-task build schedule. CLA-031 covers hook risk and umpire zone. CLA-032 covers park, weather and bullpen fatigue for totals. CLA-070 audits the Statcast aggregator and gives exact formulas for six micro-features. This report is the **data layer under all four**: which public Statcast-type datasets to collect, which columns to keep, when each one is known, how to store it, how to keep look-ahead out, and which MLB legs are candidates for the high-probability ("safe") slots in parlays. Where an earlier report already has a formula or a job, this report cites it instead of repeating it.

## 0. Status: what was run and what was not

**Run in this session (all offline, read-only, `jq` on CSV and JSON):**

1. A full parse of the one-day Statcast file `research/mlb_specialist/samples/sc.csv` (2025-07-04, 15 games, 4,424 rows, 119 columns): per-column fill counts and byte shares, pitch mix by batter side, whiff by pitch type, contact rates, per-start and per-batter-game denominators, the share of plate appearances taken against the starter by time through the lineup, and reliever usage.
2. A new extract of 7,289 regular-season games from the cached Stats API schedules for 2023–2025 (`research/freebuff_runs/fbq530_work/raw/sched_202{3,4,5}.json`), used for two measurements that no earlier report has: **how often a starter has no usable prior Statcast sample** (cold-start coverage) and **how stable a one-season park run factor is**.
3. A per-season re-read of the MLB specialist's walk-forward calibration buckets (2024, 2025, 2026; 14,836 starts and about 155,000 batter-games) to rank safe-leg candidates with Wilson lower bounds, and a read of the Kalshi 2026 blind-trade results by series.

**Not run, and not claimed:**

- **No multi-season pitch-level analysis.** Statcast 2018–2026 is on Drive, not on the box (17 parts, 876,781,454 bytes [V, `git show HEAD:research/mlb_specialist/data/DRIVE_ARCHIVE.csv`, summed here]). Python and DuckDB are blocked in this runner, so no parquet was read.
- **No new model was fitted and no backtest was run.** Section 10 is a plan. Every multi-season hit rate in section 6 comes from models built by the MLB specialist on seasons that have now been examined many times (CLA-014 audit item A7). They are development evidence.
- **No web access.** Web tools are withheld in this runner by design, and a connected scraping tool was not used to get around that. Every statement about an outside endpoint or a `pybaseball` function that the repo does not itself verify is tagged [U].
- **No Dabble MLB line exists on disk** (the board is empty in the off-season), so Dabble candidates cannot be listed by line.

**Tags.** **[V]** read from a repo file in this session. **[S]** measured here from the one-day sample (one date; order-of-magnitude only). **[E]** computed here from the 2023–2025 schedule cache. **[W]** computed here from the specialist's walk-forward result files. **[D]** arithmetic from stated inputs. **[P]** proposal or prior. **[U]** outside fact from memory, not verified.

## 1. Summary

1. **Collect 17 datasets (§3.1); eight are already proven reachable by the specialist's scripts.** Three have a hard start date and no history on the box: spring-training pitch data (the Statcast puller's game-type filter is `R|F|D|L|W`, with no `S` [V, `scripts/pull_statcast.py:12`]), spring box scores, and timestamped snapshots of probables, lineups, officials and forecasts. A fourth gap is any data for pitchers with no prior MLB sample (item 3).
2. **Keep 72 of Statcast's 119 columns; drop 47.** On the sample day 8 columns are empty in every row, and the 72 kept columns hold 51.7% of the raw bytes [S]. Two of the dropped columns are **look-ahead by construction**: `pitcher_days_until_next_game` and `batter_days_until_next_game` are filled on 97.6% and 99.4% of rows [S] and encode the future. They must be removed at ingest, with a test that fails if they reappear (§3.2, §9).
3. **Cold start is not an Opening-week problem only.** Over 2024–2025, 21.1% of all starts were made by a pitcher with zero starts in the previous MLB season, rising from 8.6% in March to 29.4% in September. In April, 86.0% of starts came from a pitcher with fewer than five starts that season, and 32.4% were a first or second start [E]. Pitch-level features need a prior-season layer, a spring layer and a minor-league layer, or they are missing for about one start in five all year (§3.3).
4. **One start is mostly noise for every pitch-level rate.** Per-start binomial standard errors are 4.7 points for CSW, 6.3 for whiff per swing, 6.9 for chase, 8.6 for strikeouts per batter and 12.1 for hard-hit rate allowed. A batter needs about 37 games for a barrel rate with a 3-point standard error and about 95 for hard-hit rate [D on S]. All features are therefore stored as counts and shrunk; none is used raw (§4.1).
5. **Pitch mix is two mixes.** Starters threw sinkers on 23.3% of pitches to same-handed batters and 7.8% to opposite-handed; changeups and splitters 7.0% against 19.1% [S]. Mix, whiff and chase must be keyed by batter side before they are weighted by a lineup (§4.2).
6. **Bullpens take 40% of plate appearances, almost all from the third trip on.** Starters faced 96.4% of batters' second plate appearances, 55.6% of third and 3.0% of fourth [S]. A batter leg's last one or two trips are priced against relievers, so bullpen availability belongs in the batter feature set, not only in totals (§5.2).
7. **A one-season park run factor is weak.** Its year-to-year correlation across parks was 0.20 (2023→2024), 0.30 (2024→2025) and 0.13 (2023→2025), n = 28–30 [E]. A single season deserves a weight near 0.2–0.3; three pooled seasons about 0.4–0.6. Use multi-year, regressed, component factors by bat side (§4.7).
8. **Safe-leg candidates exist, and they are calibration-grade, not edge-grade.** The best-supported classes on three walk-forward seasons [W]:
   - "At least 2 strikeouts" rated 95%+: n = 6,249, predicted 97.10%, hit 96.86%, every season between 96.55% and 97.06%. About 11 per slate.
   - "Fewer than 9 strikeouts" and "fewer than 10" rated 95%+: hit 97.38% and 97.79%, each below its prediction in all three seasons (pooled −0.21 and −0.44 points).
   - "No home run" rated 90%+ (lineup-free model): n = 78,213, predicted 93.65%, hit 93.65%. About 140 per slate.
   - "Fewer than 3 hits": 96.11% on 98% of batter-games.
   On 2026 Kalshi prices, buying every NO-home-run contract cost 94.82c including the fee and paid 93.66c: −1.16c (SE 0.54c), the smallest loss of any MLB series tested [W]. Nothing here is a positive-expectation claim (§6).
9. **Earlier evidence says where Statcast work can and cannot help.** The existing pitch-level bundle cut strikeout log loss by 0.34% and left the 90%+ floor miss rate unchanged (5.43% before, 5.63% after) [V, CLA-070 §5.3]. So this pre-build ranks features by what they can do for lock legs: (i) exposure and early-exit vetoes, (ii) sorting of NO-home-run legs by batted-ball direction and park side, (iii) cold-start priors. Average-skill features come last (§4, §10).
10. **Cost is small.** The slim pitch table is about 60–75 MB per season; the whole plan fits in about 1.5 GB against 39 GB free [V, `df -h`, 16:10 PT]. One day of Statcast is one request of about 3 MB and 9 seconds [V, `PLAN.md:64`]. The scarce resources are calendar time for forward snapshots, which cannot be backfilled, and clean test data, which is only the 2027 season.

## 2. Starting point

### 2.1 What is on the box today [V unless tagged]

| Item | State |
|---|---|
| `research/mlb_specialist/scripts/` (11 pullers and builders) and `features/` (6 feature builders) | Present |
| `research/mlb_specialist/data/` | Empty folders only. The 380 MB of derived tables were offloaded to Drive on Dec 16 (CLA-014 B1) |
| Raw Statcast 2018–2026 | Drive only: 17 parts, 0.877 GB. Per season: 2018 97.6 MB, 2019 99.3, 2020 44.7, 2021 96.6, 2022 96.0, 2023 104.3, 2024 113.8, 2025 115.1, 2026 109.4 [D from the archive log]. Seasons 2021–2026 total 635 MB |
| One-day samples (`samples/`) | Statcast CSV, schedule, box score, park-factor page (HTML with embedded JSON), Open-Meteo, Chadwick |
| Old per-game Statcast aggregates 2023–2026 (`research/freebuff_runs/fbq529_work/sc_agg/`, `fbq530_work/`) | Present, lossy (no pitch type by batter, no count, no location, no spray; CLA-070 §3) |
| Stats API schedules 2023–2025 with probable pitchers, weather string, line score (`fbq530_work/raw/`) | Present, JSON, readable. No officials and no lineups in these files |
| Walk-forward results (`backtests/*.json`) | Present. Row-level predictions are not |
| Free disk | 39 GB (68% used). CLA-014 recorded 23 GB earlier the same day |

### 2.2 What earlier work already settled

These are inputs to this plan, not items to re-test (CLA-014 §1.2 "Do not retest" list applies):

- Pitch-level bundle on strikeouts: −0.0014 log loss; no measurable gain on 90%+ legs. Confirmed lineup: a further −0.0039, but the lineup in the tables is the realised one. Hook and bullpen bundle on outs: −0.0011, no repair of the lock-zone bias [V, CLA-070 §5.2–5.3].
- Against Kalshi 2026 the strikeout model ties the mid 3–6 hours out and trails at first pitch; outs trails clearly; batter models tie on tight markets. No taker or maker rule cleared 2 SE [V, `backtests/REPORT.md`].
- The existing aggregator has 11 defects and the weather inputs are after-the-fact [V, CLA-070 §3]. The existing feature code has 10 audit items including four leaks [V, CLA-014 §1.3].
- FBQ-530's "beats the market baseline" result came mostly from a mis-fitted baseline [V, CLA-032 §2]. No result from that family of scripts is used here.

## 3. Data plan

### 3.1 Datasets to collect before Opening Day

"PIT" = point-in-time status: whether the value as it stood before a past game can be recovered today. Priority: P0 blocks everything; P1 needed for launch features; P2 useful; P3 optional.

| # | Dataset | Source (repo evidence) | `pybaseball`-style equivalent [U] | Grain and history | PIT status | Role | Pri |
|---|---|---|---|---|---|---|---|
| D-01 | Statcast pitch level, MLB regular and postseason | Savant `statcast_search/csv`, one day per request, 25,000-row cap [V, `PLAN.md:64`]; archive on Drive | `statcast(start_dt, end_dt)` | Pitch; 2018–2026 held, about 727k rows per season | By game date. Values can be revised later (§9 S3) | Features and labels | P0 |
| D-02 | Statcast pitch level, spring training | Same endpoint with game type `S`. **Never pulled** [V] | `statcast()` covers spring dates | Pitch; only parks with tracking [U] | By game date | Opening-week ramp, velocity and new-pitch checks | P1 |
| D-03 | Statcast pitch level, Triple-A | Savant minor-league search [U: endpoint and coverage from 2023 not verified] | none known | Pitch; 2023–2026 if available | By game date | Priors for call-ups (21% of starts, §3.3) | P2 |
| D-04 | Stats API schedule | `schedule?hydrate=probablePitcher,lineups,officials,weather,venue,decisions` [V, verified Dec 8] | `schedule_and_record` is not a substitute | Game; all seasons | **Final values only.** Probables, lineups, officials and weather are overwritten | Labels, keys; forward snapshots (D-12) | P0 |
| D-05 | Stats API box score | `/game/{pk}/boxscore` [V] | none | Player-game; all seasons; 172 KB per game raw | Final | Labels (K, outs, BF, pitches, hits, TB, HR, R, RBI, BB), batting order, pitchers used | P0 |
| D-06 | Stats API live feed | `/game/{pk}/feed/live` [V; 864 KB per game] | none | Play and substitution events | Final | Pitching changes with inning and score, pinch hitters, challenge events [U whether exposed] | P1, parse and discard |
| D-07 | Stats API spring box scores | Box score with `game_type = S`; excluded everywhere today (CLA-014 A6) | none | Pitcher-game; 2018–2027 | Final | Spring pitch counts and innings ramp | P1 |
| D-08 | Venues | `/venues?hydrate=location,fieldInfo` [V]; manual coordinates for 4 neutral sites | none | Venue: lat/lon, elevation, roof type, dimensions | Static; date-stamp changes | Park model, wind geometry (centre-field azimuth is not in the API [U]; build a table by hand, CLA-032 §5.2) | P1 |
| D-09 | Savant park factors | Leaderboard page, embedded JSON, by year, by bat side, 1- and 3-year windows [V, `samples/pf.csv` is that page] | none | Venue-year-side-stat | **Use year Y−1 for season Y.** The window ending in Y contains Y | Park prior and cross-check of own factors | P1 |
| D-10 | Savant season leaderboards: catcher framing, sprint speed, outs above average, arm strength | Not tested in repo [U] | `statcast_catcher_framing`, `statcast_sprint_speed`, `statcast_outs_above_average` | Player-season | **No as-of history.** A pull today shows season totals | Prior-season finals only; forward snapshots from 2027 | P2 |
| D-11 | Savant arsenal and expected-stats leaderboards | Not tested [U] | `statcast_pitcher_pitch_arsenal`, `statcast_pitcher_expected_stats`, `statcast_batter_exitvelo_barrels` | Player-season | No as-of history | **Cross-check only.** Recompute everything from D-01 | P3 |
| D-12 | Forward snapshots: probables, lineups, officials, forecast weather, roof | Stats API and forecast endpoint polled on a schedule (CLA-014 §2.4) | none | Snapshot rows with `received_ts` | **Exists only from the day capture starts** | Makes lineup, umpire and weather features legal | P0, hard date |
| D-13 | Transactions and injured-list moves | Stats API transactions [U: endpoint shape not verified in repo] | none | Player-date | By transaction date | Return-from-injury flag, call-up flag, opener and role changes | P1 |
| D-14 | Managers by date | Stats API coaches endpoint is by team-season [V, catalog MLB-04]; mid-season changes need a hand table | none | Team-date | Static after the fact | Manager key for the hook hazard (CLA-070 §6.4) | P2 |
| D-15 | Chadwick register | GitHub raw [V] | `chadwick_register()` | Person | Static | ID map | P0 (small) |
| D-16 | Retrosheet game logs | `gl<year>.zip` [V]; 2026 not posted as of Dec 8 | none | Game | Final | Cross-check of labels | P3 |
| D-17 | Preseason projections and pitch-quality models (Steamer, ZiPS, Stuff+) | Not tested; the plan calls scraping fragile [V, `PLAN.md:74`] | `pitching_stats`, `batting_stats` | Player-season | Snapshot at pull only | Optional preseason prior; stamp the pull date | P3 |
| D-18 | Market data: Kalshi settled markets and candles, Odds API MLB, free closing lines | Covered by CLA-014 §2.3 and blockers B2–B4 | — | — | — | Prices. Out of scope here | — |

Rules that follow from the table:

1. **Recompute, do not download, anything that is a rate.** Every Savant leaderboard is season-to-date at the moment of the pull. A whiff rate or barrel rate taken from a leaderboard for a past season contains the whole season. The only legal historical source for such a rate is D-01 with an as-of cut.
2. **Tracking-only quantities have no legal history.** Framing runs, sprint speed and outs above average cannot be rebuilt from the pitch file. Use the previous season's final value as a preseason prior, and start timestamped weekly snapshots in 2027.
3. **Three datasets have a hard start date:** D-02 and D-07 (spring games happen once) and D-12 (snapshots cannot be backfilled). Everything else can be pulled late at the cost of schedule only.

### 3.2 Statcast column manifest [S]

The sample parses cleanly: 4,424 rows, 119 fields in every row, after stripping the byte-order mark from the header. Counts below are rows with a non-empty value.

**Keep: 72 columns in four tiers (51.7% of raw bytes).**

| Tier | Columns | Count | Share of raw bytes | Fill on the sample day |
|---|---|---:|---:|---|
| A. Keys and game state | `game_pk`, `game_date`, `game_type`, `game_year`, `at_bat_number`, `pitch_number`, `pitcher`, `batter`, `stand`, `p_throws`, `home_team`, `away_team`, `inning`, `inning_topbot`, `outs_when_up`, `balls`, `strikes`, `on_1b`, `on_2b`, `on_3b`, `home_score`, `away_score`, `bat_score`, `fld_score`, `fielder_2`, `n_thruorder_pitcher`, `n_priorpa_thisgame_player_at_bat` | 27 | 14.2% | 100%, except runners (present only when the base is occupied: 1,318 / 839 / 386 rows) |
| B. Pitch characteristics | `pitch_type`, `release_speed`, `release_spin_rate`, `spin_axis`, `release_extension`, `release_pos_x`, `release_pos_z`, `pfx_x`, `pfx_z`, `plate_x`, `plate_z`, `sz_top`, `sz_bot`, `zone`, `effective_speed`, `arm_angle`, `api_break_z_with_gravity`, `api_break_x_arm` | 18 | 22.6% | 4,401 of 4,424 (99.5%). The 23 missing rows are automatic balls and strikes (CLA-070 A1) |
| C. Outcome and contact | `description`, `events`, `type`, `bb_type`, `hc_x`, `hc_y`, `hit_distance_sc`, `launch_speed`, `launch_angle`, `launch_speed_angle`, `estimated_ba_using_speedangle`, `estimated_woba_using_speedangle`, `estimated_slg_using_speedangle`, `woba_value`, `woba_denom`, `babip_value`, `iso_value`, `hit_location`, `delta_run_exp` | 19 | 6.4% | `events` 1,159; `bb_type`, `hc_x`, `hc_y` 797; `launch_speed_angle` 796; `launch_speed` 1,467 (includes tracked fouls) |
| D. Bat tracking | `bat_speed`, `swing_length`, `attack_angle`, `attack_direction`, `swing_path_tilt`, `miss_distance`, `intercept_ball_minus_batter_pos_x_inches`, `intercept_ball_minus_batter_pos_y_inches` | 8 | 8.5% | `bat_speed` 2,084 rows = 98.4% of the day's 2,118 swings; `miss_distance` 471 (whiffs) |

**Drop: 47 columns.**

| Group | Columns | Reason |
|---|---|---|
| Empty in all 4,424 rows (8) | `spin_dir`, `spin_rate_deprecated`, `break_angle_deprecated`, `break_length_deprecated`, `tfs_deprecated`, `tfs_zulu_deprecated`, `umpire`, `sv_id` | No content. The plate umpire comes from D-04 |
| **Look-ahead (2)** | `pitcher_days_until_next_game` (4,318 rows filled), `batter_days_until_next_game` (4,397) | Future information. Never stored in the slim table |
| Post-pitch state and model outputs (9) | `post_away_score`, `post_home_score`, `post_bat_score`, `post_fld_score`, `delta_home_win_exp`, `home_win_exp`, `bat_win_exp`, `delta_pitcher_run_exp`, `hyper_speed` | Derivable from the next row, or a Savant model output that is refit over time |
| Recomputed from our own tables (6) | `pitcher_days_since_prev_game`, `batter_days_since_prev_game`, `age_pit`, `age_bat`, `age_pit_legacy`, `age_bat_legacy` | Savant's definition and scope are not documented in the repo; rest days must match the as-of game table |
| Redundant (13) | `des` (free text, 3.1% of bytes), `player_name`, `pitch_name`, `home_score_diff`, `bat_score_diff`, `api_break_x_batter_in`, `fielder_3` … `fielder_9` | Derivable or unused. `fielder_2` (catcher) is kept for framing |
| Trajectory fit (7) | `vx0`, `vy0`, `vz0`, `ax`, `ay`, `az`, `release_pos_y` | 20.4% of raw bytes. Needed only for custom movement models; restore from the raw archive if ever wanted |
| Positioning (2) | `if_fielding_alignment`, `of_fielding_alignment` | Shift rules changed in 2023; not in any planned feature |

Consequences:

- The current aggregator reads 12 columns (`scripts/agg_statcast.py:8`) [V]; the CLA-070 patch adds about 20. The slim table makes that choice once, so that no later feature needs another 1 GB restore.
- **Volume planning numbers** [S]: 295 rows, 77.3 plate appearances, 53.1 batted balls and 141 swings per game. A season is about 727,000 rows (726,773 in 2025 [V, `PLAN.md:128`]).
- Bat-tracking columns exist only from 2023 on [V, `PLAN.md:64`]; the newer swing-path fields are later still [U]. Features built on tier D must carry a first-valid date and may not be back-filled with zeros.

### 3.3 Cold-start coverage [E]

Method: 7,289 final regular-season games for 2023–2025, de-duplicated on game key (14 suspended games appear twice). Each game contributes two starts, keyed to the listed probable pitcher, which matched the actual starter in 99.8% of 2025 games [V, `PLAN.md:128`]. For each 2024 and 2025 start (n = 9,711) I counted the pitcher's earlier starts in the same season and his starts in the previous season. Openers count as starters, as in every other table in the repo.

| Month | Starts | First start of season | First or second start | Fewer than 5 earlier starts this season | Zero starts last season | Fewer than 10 last season | Fewer than 10 last season **and** fewer than 5 this season |
|---|---:|---:|---:|---:|---:|---:|---:|
| March | 244 | 96.7% | 100% | 100% | 8.6% | 20.5% | 20.5% |
| April | 1,575 | 10.8% | 32.4% | 86.0% | 14.0% | 29.0% | 26.8% |
| May | 1,639 | 4.8% | 9.2% | 22.0% | 17.3% | 32.2% | 13.7% |
| June | 1,595 | 4.6% | 8.5% | 17.5% | 21.2% | 35.9% | 13.3% |
| July | 1,473 | 4.3% | 7.7% | 15.1% | 22.3% | 37.3% | 12.2% |
| August | 1,668 | 3.8% | 6.6% | 14.8% | 24.8% | 40.2% | 12.1% |
| September | 1,517 | 3.3% | 6.3% | 14.0% | 29.4% | 44.0% | 13.2% |
| All | 9,711 | — | — | 30.1% | 21.1% | 36.0% | 15.4% |

Other facts from the same extract:

- 369 and 367 different pitchers were listed as a starter in 2024 and 2025. Only 122 and 117 made 20 or more starts. 109 and 110 made three or fewer (191 and 178 starts).
- Days between consecutive starts by the same pitcher (n = 8,975): 5 days 31.9%, 6 days 47.1%, 7–9 days 13.0%, 10–20 days 4.5%, more than 20 days 3.2%, 4 or fewer 0.2%. In the usual convention those are four and five days' rest. The 7.7% of starts after a gap of 10 days or more are the return-from-absence cases the hook model must flag.

Reading:

1. **A season-to-date Statcast feature is missing or thin for 86% of April starts.** At about 88 pitches per start [S], a 400-pitch shrinkage constant (the value in `starter_features_v2.py`, CLA-070 §4.1) is not matched until the fifth start. April features are prior-season features.
2. **The prior season is itself missing for one start in five.** That share grows through the year as call-ups and converted relievers enter rotations. Without D-03 (Triple-A) and relief-appearance data, those starts fall back to a league prior by role.
3. **About 15% of starts all season have neither layer** (fewer than 10 starts last season and fewer than 5 this season). FBQ-529's cold-start fold collapsed in exactly this situation (CLA-031 §2.2 D6). The plan in §4.9 treats these starts as a separate class with wider uncertainty, and §6.6 excludes them from safe legs at launch.

## 4. Feature definitions

### 4.0 Conventions

The conventions of CLA-070 §6 apply and are not repeated: features for a game on date D use games dated before D; untracked rows are excluded from pitch counts; counts are stored before rates; shrinkage is `shr(x, n; μ, m) = (x + m·μ) / (n + m)` with m fitted by beta-binomial likelihood on training seasons; recency weight is `w = 0.5^(days_ago / H)`. Decision times are 3 hours (primary) and 15 minutes (secondary) before first pitch.

Three additions for this pre-build:

- **Pitch classes.** Six families: four-seam `FF`; sinker `SI`; cutter `FC`; slider family `SL` (SL, ST, SV); curve `CU` (CU, KC); offspeed `CH` (CH, FS). Other types go to the nearest family by speed and movement.
- **Side.** `same` when `stand == p_throws`, else `opp`. Every pitcher rate is stored by side; every batter rate by pitcher hand.
- **Layer.** Each feature value records which prior layer carries most of its weight: `cur` (this season), `prev` (last MLB season), `spr` (spring), `mil` (Triple-A), `lg` (league by role). §3.3 shows the layer changes the meaning of the number.

### 4.1 How much one game tells you [S for denominators, D for errors]

Per start (30 starters): 87.6 tracked pitches, 43.2 swings, 44.4 takes, 42.4 out-of-zone pitches, 42.4 four-seamers and sinkers, 23.2 batters, 16.8 batted balls. Per batter-game with three or more plate appearances (n = 265): 15.8 pitches seen, 7.6 swings, 4.2 plate appearances, 2.9 batted balls.

| Pitcher rate | Level on the day | Denominator per start | SE from one start | Starts for an SE of 2 points |
|---|---:|---:|---:|---:|
| CSW per pitch | 27% | 87.6 | 4.7 pts | 5.6 |
| Whiff per swing | 22.3% | 43.2 | 6.3 | 10.0 |
| Chase (swings at out-of-zone pitches) | 28.7% | 42.4 | 6.9 | 12.1 |
| Strikeouts per batter | 22% | 23.2 | 8.6 | 18.5 |
| Barrels allowed per batted ball | 10.7% | 16.8 | 7.5 | 14.2 |
| Hard-hit (95+ mph) allowed per batted ball | 44.5% | 16.8 | 12.1 | 36.7 |

| Batter rate | Denominator per game | Games for an SE of 3 points |
|---|---:|---:|
| Whiff per swing | 7.6 swings | 25 |
| Chase | 7.6 out-of-zone pitches | 30 |
| Strikeouts per plate appearance | 4.2 | 46 |
| Barrels per batted ball | 2.9 | 37 |
| Hard-hit per batted ball | 2.9 | 95 |
| Home runs per plate appearance (SE of 1 point, at 3%) | 4.2 | 69 |

These are sampling errors only. How fast a rate becomes *informative* also depends on how much players truly differ, which one day cannot measure (CLA-070 §4.1 found a start's CSW to be nearly all noise). The table sets expectations: a "last start" value of any rate is a noise draw, a "last three starts" value is barely better, and batter contact rates need a quarter to half a season. Short windows are useful only as *change detectors* for things with small within-pitcher noise, which means velocity and pitch mix, not outcome rates.

### 4.2 Pitch mix (F-MIX)

Measured on the day, 30 starters, 2,627 tracked pitches [S]:

| Class | Share | To same-handed batters | To opposite-handed | Whiff per swing | Mean speed |
|---|---:|---:|---:|---:|---:|
| Four-seam | 34.7% | 29.5% | 37.9% | 15.4% | 93.7 |
| Sinker | 13.8% | 23.3% | 7.8% | 9.6% | 92.9 |
| Cutter | 7.5% | 8.2% | 7.1% | 23.5% | 89.6 |
| Slider family (SL 13.2, ST 5.3, SV 2.3) | 20.8% | 25.0% | 18.0% | 30–34% | 80–85 |
| Curve (CU 8.4, KC 0.4) | 8.8% | 6.9% | 10.0% | 33.3% (CU) | 79.5 |
| Changeup, splitter (CH 12.8, FS 1.6) | 14.4% | 7.0% | 19.1% | 25.1% (CH) | 85.7 |

Same-handed pitches n = 1,012; opposite-handed n = 1,615. Starters used 3 to 6 classes at 5% or more (mean 4.3). Whiff per swing differs by a factor of 3.5 between sinkers and sliders, so a mix change moves expected whiffs even when no pitch gets better.

```
u_p(c | side)   = shr( Σ w·n_c,side , Σ w·N_side ; μ = his previous-layer u(c | side), m₀ = 150 pitches )
mix_entropy_p   = − Σ_c u_p(c) · ln u_p(c)
mix_shift_p     = JS( u_last3(· | side) ‖ u_base(· | side) ), averaged over the two sides
                  JS = Jensen–Shannon divergence; base = the 10 starts before the last 3, else previous layer
new_pitch_flag  = any class with u_last3 ≥ 0.08 and u_base < 0.02
swstr_mix_x(p,L) = Σ_b ω_b · Σ_c u_p(c | side(p,b)) · ŝ(p,b,c)
                  ŝ = logistic( logit s_lg(c, side) + δ_p(c) + δ_b(c | hand_p) ), the CLA-070 §6.1–6.2 construction
                  with whiffs per pitch as the rate; ω_b = expected plate-appearance share of batter b
fb_share_p, secondary_share_p = class sums of u_p
```

- Inputs: table `pc` (pitcher-game × class × two-strike × side) and `bc` (batter-game × pitcher hand × class × two-strike), both from CLA-070 §7.
- `L` is the projected lineup unless a lineup snapshot is timestamped before the decision.
- Use: `swstr_mix_x` as a strikeout-rate input; `mix_shift` and `new_pitch_flag` as uncertainty wideners and as a reason to down-weight the previous layer. A large mix shift after a long gap is also an injury-return signal for §5.1.
- Expectation: small. The coarse three-group mix is already in the bundle that produced no lock-zone gain. The testable addition is the by-side mix weighted by the projected lineup's handedness.

### 4.3 Velocity and stuff trends (F-VEL)

CLA-070 §6.5 defines the between-start change `dv_last` by pitch type and the fade index. Additions:

```
for t in {FF, SI}, never pooled (aggregator defect A10):
  v_cur(p,t)     = recency-weighted mean release_speed this season (H = 30 days)
  v_prev(p,t)    = previous-season mean, same calendar window ± 15 days where available, else full season
  dv_yoy         = v_cur − v_prev            # usage-weighted over t
  dv_spring      = mean of last two tracked spring outings − v_prev      (layer spr; often missing)
  dext_last      = release_extension last start − base
  darm_last      = | arm_angle last start − base |                       # mechanics or injury marker
  dmove_last     = Euclidean change in (pfx_x, pfx_z) per class, usage-weighted
  dspin_last     = release_spin_rate last start − base
  velo_drop_flag = dv_last ≤ −θ or dv_yoy ≤ −θ′                          # θ, θ′ fitted in training seasons
```

- Noise is small here: a start has about 42 fastballs, so the mean speed of one start has a standard error near 0.2 mph if pitch-to-pitch SD is about 1.2 mph [D on P]. A 1 mph drop is five standard errors. This is the one family where a single-game window is a real measurement.
- Same-window comparison matters because league fastball speed rises through the season [U]; comparing April with the previous full-season mean would flag half the league.
- Use: a term in the early-exit model and a veto flag on strikeout and outs floors (§6.6). Not a strikeout-rate feature; the between-start trend is already in the v2 bundle.

### 4.4 Whiff, chase, zone and CSW (F-WHF)

Formulas for strict CSW, its called-strike and swinging-strike parts, and count-standardised chase by class are in CLA-070 §6.1–6.2. Added definitions so the set is complete:

```
zone_rate_p        = pitches with zone in 1..9 / tracked pitches
fps_p              = first pitches of a PA with type in {S, X} / PAs
whiff_sw_p(c,side) = swinging strikes / swings, by class and side
putaway_p          = strikeouts / pitches thrown with two strikes
z_contact_b(hand)  = contact on swings at zone 1..9 pitches / such swings
chase_b(c | hand)  = CLA-070 δ_b form
whiff_sw_b(c | hand), k_b(hand), bb_b(hand)
```

All standardised by two-strike state where swings are involved (two strikes raised chase by 18.3 points on the day, CLA-070 §4.2).

### 4.5 Contact quality: barrel, hard-hit, direction, bat speed (F-CON)

On the day: 796 batted balls with exit speed; 44.5% hard-hit; 10.7% barrels [S].

```
BBE          = rows with type == X and launch_speed present
barrel_b     = shr( Σ w·[launch_speed_angle == 6], Σ w·BBE ; μ = league by stand, m₀ = 100 )
hardhit_b    = shr( Σ w·[launch_speed ≥ 95], Σ w·BBE ; … )
ev90_b       = 90th percentile of launch_speed over the last 100 BBE (previous layer fills the gap)
air_b        = share of BBE with bb_type in {fly_ball, line_drive}
pull_air_b   = CLA-070 §6.3 (spray angle from hc_x, hc_y)
xcon_own(ls, la) = P(hit), E[total bases] and P(HR) on a batted ball from a speed-by-angle grid
                   fitted on seasons before the target season (replaces Savant's estimated_* columns, §9 S3)
xtb_con_b    = mean of xcon_own E[total bases] over his BBE, shrunk
bat_speed_b  = mean bat_speed over his fastest 90% of swings, last 150 swings   (tier D; first valid 2023)
fast_swing_b = share of swings at or above the league 75th percentile of bat_speed, previous season
(the same rates allowed by each pitcher, by batter side: barrel_a_p, hardhit_a_p, air_a_p, gb_a_p, pull_air_a_p)
```

- Exit-speed measures carry information faster than outcome rates because each batted ball gives a continuous reading; `ev90` and bat speed are the candidates for early-season power estimates [P]. Whether bat speed adds anything once exit speed is known is an ablation arm, not an assumption.
- Use: home-run and total-base legs, mainly to **sort NO-home-run legs** (§6.7 H2). The batter model already has barrel, hard-hit and exit speed at season level; direction (`pull_air`) and own expected values are the additions.

### 4.6 Platoon splits (F-PLT)

On the day, strikeouts per plate appearance were 20.2% same-handed (104 of 516) and 23.5% opposite-handed (150 of 638); whiff per swing 20.7% and 23.6%; hard-hit 45.8% and 43.3% [S]. The strikeout difference is 3.4 points with a standard error of 2.4, and it runs against the usual direction [U]. One day says nothing about platoon effects; a player-season says little more.

```
league effect:   λ(stat, bat side, pitcher hand) from the three seasons before the target season
individual:      r_b|hand = shr( x_b|hand , n_b|hand ; μ = r_b,all · λ ratio , m₀ fitted, start 150 PA )
lineup level:    opp_share(L, p) = Σ_b ω_b · [stand_b ≠ p_throws]     # switch hitters by their actual stand
pitcher:         k_p|side, bb_p|side, barrel_a_p|side with the same hierarchy
```

The existing code already shrinks batter splits toward the overall rate at 150 PA [V, `batter_features.py:46-51`]. The change is to shrink toward *overall rate times the league platoon ratio*, so that a player with no split sample gets the league split instead of none, and to fit m.

### 4.7 Park factors (F-PRK)

**Measured stability [E].** For each team-season I took total runs per game in home games divided by total runs per game in road games (7,289 games, 8.97 runs per game). Correlation of log factors across parks, same venue in both years:

| Seasons | Parks | r | SD of log factor |
|---|---:|---:|---|
| 2023 → 2024 | 30 | 0.20 | 0.105, 0.114 |
| 2024 → 2025 | 28 | 0.30 | 0.118, 0.111 |
| 2023 → 2025 | 28 | 0.13 | 0.107, 0.111 |

Two teams changed venue in 2025 and are excluded from the pairs. The 2025 extremes were 0.81 and 1.42. Each r has a standard error near 0.18, so the three values are consistent with one another and with a true value anywhere from about 0.1 to 0.5.

- The cause is sample size: 81 home and 81 road games give a log-ratio sampling SD near 0.08 [D, using a game-total SD of 4.3 runs from CLA-014 §6.2], against an observed spread of 0.11.
- Weight on k pooled seasons, by the Spearman–Brown formula `k·r / (1 + (k − 1)·r)`: 0.2–0.3 for one season, 0.43–0.56 for three, 0.56–0.68 for five [D]. A three-year factor should still be pulled roughly halfway to 1.0.
- Home/road run ratios are the noisiest way to estimate a park. Component factors from batted balls use far more events per season (about 53 batted balls per game against 9 runs).

```
PF_raw(v, stat, stand, y)  = [rate at venue v] / [rate for the same teams elsewhere], seasons y−3 .. y−1
PF*(v, stat, stand, y)     = exp( W_k · ln PF_raw ),  W_k from the formula above with r fitted per stat
stats                      = HR per air ball, 1B, 2B+3B, K, BB per PA; runs kept as a cross-check
PF_savant(v, stand, y−1)   = D-09, used as a second estimate and as the prior for own factors
new or altered park        = PF* = league prior from dimensions and elevation; W = 0; flag `park_new`
```

Direction-specific use (wind toward a batter's pull field, air density) is specified in CLA-032 §5 and CLA-070 §6.3.

### 4.8 Umpire tendencies (F-UMP)

CLA-070 §6.6 defines the borderline called-strike rate over expected, `ump_border_oe`, with a 2,000-take prior and a separate fit from 2026 (challenge system). Two outcome-level companions for the simulation's K and BB terms:

```
ump_k_oe(u)  = shr( Σ_games (K − Σ_PA k̂_PA), Σ BF ; μ = 0, m₀ = 2,000 BF )
ump_bb_oe(u) = same for walks
k̂_PA         = expected strikeout probability from the pitcher and batter as-of rates, so that the
               umpire is not credited with the pitchers he happened to see (CLA-031 §2.2 D4)
ump_known    = 1 only if an officials snapshot or the rotation rule gives the plate umpire before the decision
```

The plate umpire must come from the Stats API officials field (Savant's `umpire` is empty in all 4,424 sample rows [S]). The cached 2023–2025 schedules in the repo were pulled without officials, so the rotation rule's hit rate could not be measured here; it is CLA-014 task M14-05. Expected value is small and smaller after 2026 (CLA-031 §1).

### 4.9 Cold-start layers (F-COLD)

For each rate θ of pitcher p on date D, build a chain of priors and let shrinkage choose the weights:

```
θ_lg(role)                    league mean for his role (starter, opener, bulk), previous season
θ_mil  = shr(x_mil, n_mil ; μ = θ_lg + level_shift, m_mil)      Triple-A, translated by a fitted level shift
θ_prev = shr(x_prev, n_prev ; μ = θ_mil or θ_lg, m_prev)        previous MLB season, starts and relief separately
θ_spr  = shr(x_spr, n_spr ; μ = θ_prev, m_spr)                  spring, velocity and mix only
θ_cur  = shr(x_cur, n_cur ; μ = θ_spr or θ_prev, m_cur)         current season to D − 1
cold_class = 2 if n_prev_starts < 10 and n_cur_starts < 5; 1 if only one of the two; else 0
sigma_extra = fitted extra predictive SD on the logit scale by cold_class
```

- `cold_class = 2` covered 15.4% of 2024–2025 starts and 26.8% in April [E]; `n_prev_starts = 0` covered 21.1%.
- Relief-to-starter translations and the Triple-A level shift are fitted on pitchers who have both samples, in training seasons only.
- The purpose is honest uncertainty, not a better mean: a cold start gets a wider distribution, which lowers its floor probabilities and keeps it out of the 95%+ band unless the evidence is real.

### 4.10 Feature register

| Family | New tables needed | Valid from | Point-in-time requirement | Legs served | Prior evidence | Priority |
|---|---|---|---|---|---|---|
| F-COLD layers | `pitch` slim, D-02, D-03, D-13 | 2021 (2023 for Triple-A) | None beyond as-of | All pitcher floors | 21% of starts lack a previous-season sample [E]; FBQ-529 cold fold collapsed | 1 |
| F-HOOK, early exit (§5.1) | `hz`, `sp_app`, D-13, D-14 | 2018 | Probable starter snapshot | K and outs floors and ceilings | Outs lock-zone bias survives team-level hook features (CLA-070 §5.3) | 1 |
| F-CON direction and own expected values | `bb`, `pb`, `xcon_grid` | 2018 (2023 for bat tracking) | Forecast-vintage weather for the wind term | NO home run, total-base ceilings | Untested in directional form; +38.6-point one-day contrast (CLA-070 §4.3) | 1 |
| F-PEN (§5.2) | `rp_day`, `pchg` | 2018 | As-of only | Batter late plate appearances; starter leash; totals | Team-level version worth 0.24% of outs log loss | 2 |
| F-PRK | `park_own` | 2018 | Seasons before the target | Home run, total bases, hits | One-season r = 0.13–0.30 [E] | 2 |
| F-MIX by side × lineup | `pc`, `bc` | 2018 | Projected lineup | Strikeout rungs | Coarse version in the null bundle | 2 |
| F-VEL | `pc` | 2018 | As-of only | Veto on floors | Between-start trend already in bundle | 2 |
| F-PLT | `bc`, `pc` | 2018 | Projected lineup | Strikeouts, hits | Existing split shrink at 150 PA | 3 |
| F-WHF corrected | `pc`, `bc` | 2018 | As-of only | Strikeout rungs | Bundle: −0.0014 log loss, no lock-zone gain | 3 |
| F-UMP | `ug`, officials snapshots | 2018; refit from 2026 | Officials snapshot | Strikeouts, walks | No K edge (FBQ-529); smaller after 2026 | 3 |

## 5. Pitcher hook and bullpen usage features

### 5.1 Hook and exposure features (pregame)

The hazard model itself is specified twice already (CLA-014 §4.2, CLA-070 §6.4) and is not repeated. This is the list of pregame inputs it needs, with their source and status.

| Feature | Definition | Source | Status |
|---|---|---|---|
| `leash_p90`, `leash_last`, `max5_pit`, `n100_10` | 90th percentile, last, maximum of last 5, and count of 100+ pitch counts over the last 10 starts | Box score | Last three exist in v2 [V] |
| `ppa_p`, `p_per_out_p` | Pitches per plate appearance and per out, shrunk (m₀ = 300 PA) | `pitch` | New. Pitch cost differs by outcome: 4.77 per strikeout, 5.66 per walk, 3.34 otherwise (CLA-031 §4.1) |
| `rest_days`, `gap10_flag`, `starts_since_gap` | Days since last appearance; gap of 10+ days; starts since that gap | Own game table | New flags. 7.7% of starts follow a gap of 10+ days [E] |
| `il_return_flag`, `starts_since_il` | Activated from the injured list within his last three starts | D-13 | New |
| `season_start_no` | 1, 2, 3, 4+ this season | Own game table | New. 32.4% of April starts are a first or second start [E] |
| `spring_last_pit`, `spring_max_pit`, `days_since_spring` | Spring pitch counts | D-07 | New (CLA-014 §4.6) |
| `opener_flag`, `bulk_flag` | Median batters faced over prior five appearances ≤ 9; or listed starter with a habitual bulk follower | Box score | New |
| `early_exit_p` | Model probability of 9 or fewer batters faced | Hazard stage 1 | New. League rate of 9 or fewer **outs**: 9.2% in 2024 and 2025, 12.2% in 2026 (CLA-031 §4.2) |
| `p_reach_bf19`, `p_reach_bf22`, `p_reach_bf25`, `bf_pmf` | From the simulated hazard | `hz` | New (CLA-070 §6.4) |
| `tto3_own_p` | His own third-pass change in expected value on contact and strikeout rate, shrunk hard (m₀ = 400 third-pass PA) | `pitch` (`n_thruorder_pitcher`) | New. League effect is a steady trend, not a step (CLA-031 §2.3) |
| `mgr_hook3`, `mgr_hookall` | Manager deviation from the league hazard | `hz`, D-14 | New (CLA-070 §6.4) |
| `team_sp_pit_s`, `hook_tto3` and the other v3 team rates | Team-season hook tendencies | Box score | Exist [V] |
| `velo_drop_flag`, `darm_last`, `mix_shift` | §4.2, §4.3 | `pc` | New |
| `pen_fresh`, `pen_hi_lev_avail` | §5.2 | `rp_day` | Partly exists |
| `lead_prob`, `opp_tt` | Win probability and opponent implied total from the anchor line at decision time | Odds snapshot | Exists using the *closing* line (CLA-014 A4); needs a decision-time snapshot |

`n_thruorder_pitcher`, `at_bat_number`, `inning` and the score columns are **in-game** values. They build the risk set and the labels. They are never pregame features (§9 S12).

### 5.2 Bullpen usage features

Measured on the day [S]:

- Relievers threw 1,794 of 4,424 pitches (40.6%) and took 463 of 1,159 plate appearances (39.9%).
- Teams used 3.0 relievers per game (range 1 to 6) for 59.8 relief pitches (range 17 to 121).
- Share of plate appearances taken against the starter, by the batter's trip number in that game:

| Batter's plate appearance | n | Against the starter |
|---|---:|---:|
| First | 307 | 88.9% (the rest are substitutes entering late) |
| Second | 278 | 96.4% |
| Third | 266 | 55.6% |
| Fourth | 232 | 3.0% |
| Fifth | 68 | 0% |

So a starting batter's hits, total-base and home-run legs depend on the opposing starter for about two and a half trips and on the bullpen for one and a half to two and a half. The current batter features carry the opposing bullpen only as a season-to-date team average [V, `REPORT.md:137`].

**Table `rp_day`** (one row per reliever per team-date, built from box scores and the slim pitch table):

```
p1, p2, p3      pitches thrown on D−1, D−2, D−3
app3, app5      appearances in the last 3 and 5 days
b2b             pitched on both D−1 and D−2;   three_in_four
hi_lev_share_r  share of his last-30-day entries in inning ≥ 7 with |score difference| ≤ 2
q_r             shrunk K, BB, and expected total bases on contact, by batter side
avail_r         P(pitches today | team plays), logistic on (p1, p2, p3, b2b, three_in_four, role),
                fitted on training seasons; label = appeared
```

**Team composites** for team T on date D:

```
pen_pit_1d, pen_pit_3d, pen_rp_used_1d, pen_b2b_n        exist in v3 as team sums
pen_hi_lev_avail  = Σ_r avail_r · hi_lev_share_r
pen_q_avail(side) = Σ_r avail_r · exp_share_r · q_r(side) / Σ_r avail_r · exp_share_r
pen_lhp_share     = availability-weighted share of left-handed relief pitches
pen_depleted      = 1 if pen_hi_lev_avail is in the team's lowest decile of the previous 60 days
extras_1d, dh_today, bulk_needed                          schedule flags
```

**Uses.**

1. *Starter leash.* A depleted bullpen lowers the hazard of removal (term b9 in CLA-070 §6.4).
2. *Batter late trips.* `late_q(b) = Σ_{j ≥ 3} P(PA_j occurs) · P(reliever | j) · pen_q_avail(side_b)`, with `P(reliever | j)` from the table above re-estimated on full seasons and conditioned on the starter's `bf_pmf`. This replaces the season-average bullpen term.
3. *Totals and first-five against full game.* CLA-032 §5 and CLA-014 §6.4.

Expectation: modest. Bullpen fatigue as a mean effect on totals found nothing (FBQ-530, with the caveat in CLA-032 §2). The reason to build `rp_day` is that it costs little once box scores are parsed, and that the batter models have never had an availability-weighted bullpen term.

## 6. Safe-leg candidates

### 6.1 Definition

A **safe-leg candidate** is a leg class that meets four conditions on the walk-forward seasons:

1. Hit rate of at least 93% in the class, with at least 1,500 independent units (starts or batter-games) over three seasons.
2. Pooled gap (hit minus predicted) no worse than −0.7 points, and no single season worse than −1.0.
3. Wilson 95% lower bound at least the mean prediction minus 2 points (the blueprint rule, CLA-014 §7.2).
4. A known main failure mode that a pregame flag can plausibly screen.

"Safe" here means *high and calibrated hit probability*. It does not mean positive expected value. §6.4 shows what these legs cost.

All figures are [W]. Models: strikeouts, v2 without lineup features (pregame-legal); outs, v1 (no lineup features); batters, the projected-lineup model unless stated. Per-slate supply divides by 3 seasons and 184 game dates.

### 6.2 Pitcher legs

| Leg | Band | n | Per slate | Predicted | Hit | Gap | Gap by season (2024 / 2025 / 2026) | Wilson low | Status |
|---|---|---:|---:|---:|---:|---:|---|---:|---|
| **At least 2 strikeouts** (over 1.5) | 95–100 | 6,249 | 11.3 | 97.10% | 96.86% | −0.24 | −0.10 / −0.51 / −0.10 | 96.40% | **Candidate** |
| At least 2 strikeouts | 90–95 | 4,923 | 8.9 | 92.79% | 92.71% | −0.08 | −0.81 / +0.65 / −0.08 | 91.95% | Calibrated, but below the 93% rule |
| At least 3 strikeouts | 95–100 | 1,201 | 2.2 | 96.32% | 95.67% | −0.65 | −0.84 / −0.23 / −0.80 | 94.37% | Marginal; fails the n rule |
| At least 3 strikeouts | 90–95 | 3,036 | 5.5 | 92.45% | 91.44% | −1.01 | −0.07 / −1.55 / −1.47 | 90.39% | **Avoid** |
| **Fewer than 10 strikeouts** | 95–100 | 11,808 | 21.4 | 98.23% | 97.79% | −0.44 | −0.80 / −0.48 / −0.04 | 97.51% | Candidate with a 0.5-point shrink |
| **Fewer than 9 strikeouts** | 95–100 | 7,706 | 14.0 | 97.59% | 97.38% | −0.21 | −0.27 / −0.31 / −0.06 | 97.00% | **Candidate** |
| Fewer than 8 strikeouts | 95–100 | 3,408 | 6.2 | 96.92% | 96.74% | −0.18 | −0.18 / −0.71 / +0.39 | 96.09% | Candidate |
| Fewer than 9 strikeouts | 90–95 | 3,432 | 6.2 | 92.87% | 91.55% | −1.32 | −1.74 / −1.22 / −1.03 | 90.57% | **Avoid** |
| At least 10 outs (over 9.5) | 95–100 | 5,524 | 10.0 | 96.46% | 95.89% | −0.57 | −0.17 / −0.86 / −0.68 | 95.33% | Candidate with a 0.9-point shrink; see note |
| At least 11 outs | 95–100 | 3,621 | 6.6 | 96.35% | 95.78% | −0.57 | −0.37 / −0.51 / −0.90 | 95.08% | Same |
| At least 12 outs (over 11.5) | 95–100 | 1,842 | 3.3 | 96.22% | 95.98% | −0.24 | −1.79 / +0.56 / +0.71 | 94.98% | Unstable by season |
| Fewer than 19 outs (under 18.5) | 95–100 | 1,718 | 3.1 | 97.30% | 97.38% | +0.08 | −1.07 / +0.05 / +1.25 | 96.51% | Borderline (2024 at −1.07); regime-dependent |
| Fewer than 20 outs | 95–100 | 2,314 | 4.2 | 97.25% | 97.53% | +0.28 | −0.31 / +0.09 / +1.07 | 96.81% | Candidate |
| Fewer than 21 outs | 95–100 | 3,157 | 5.7 | 97.22% | 97.56% | +0.34 | −0.12 / +0.06 / +1.04 | 96.96% | Candidate |

Notes:

- **Buckets are folded.** The specialist's code scores `max(p, 1 − p)`, so a start rated 2% to reach 10 outs sits in the same 95–100 cell as a NO-side hit. For outs floors that inflates the hit rate; CLA-070 §5.3 estimates the "at least 10 outs" gap is nearer −0.86 than −0.70 once those starts are removed. Strikeout cells are not affected. The 0.9-point shrink on outs floors reflects this.
- **Over-confidence on strikeout lock legs is small and consistent.** Of the 15 season cells for the five strikeout rows in the 95–100 band, 14 are negative. The shrink is a calibration offset, not noise chasing.
- **The 90–95 band is worse than the 95–100 band for strikeouts.** Two of the three 90–95 rows shown are over-confident by 1.0 to 1.3 points, in two and three seasons respectively. The launch rule is therefore "95+ or not at all" for pitcher legs.
- **Outs ceilings improved through 2026** as starters were pulled earlier (CLA-031 §4.2). A leg that depends on a continuing trend is a regime bet; the Wilson bound uses all three seasons, and 2024 alone was 1.1 points over-confident.
- **Venue.** Kalshi's 2026 outs rungs sat at 30–70c, with no lock-zone rungs [V, `REPORT.md:87`]. Outs candidates matter only where a venue lists low or high outs lines.

### 6.3 Batter legs (NO side)

Two arms are shown because they answer different questions. **Lineup-free** is trained on every batter who appeared (about 51,800 a season, including substitutes with one trip) and uses no confirmed lineup or closing line. **Confirmed** is the v1 model on confirmed starters (about 44,500 a season); it uses the realised lineup slot and the closing total, so it is legal only at the close with a timestamped lineup (CLA-014 A3, A4). The band is NO rated 90% or higher; the result files hold deciles only, so a 95+ split is not available.

| Leg | Arm | n | Share of rows | Predicted | Hit | Gap | Gap by season | Wilson low | Status |
|---|---|---:|---:|---:|---:|---:|---|---:|---|
| **No home run** | Lineup-free | 78,213 | 50.3% | 93.65% | 93.65% | 0.00 | +0.17 / +0.05 / −0.22 | 93.48% | **Candidate** |
| No home run | Confirmed | 52,418 | 39.3% | 93.07% | 92.91% | −0.16 | — | — | Candidate |
| **Fewer than 3 hits** | Lineup-free | 152,442 | 98.1% | 96.03% | 96.11% | +0.08 | +0.20 / −0.11 / +0.14 | 96.01% | **Candidate** |
| Fewer than 3 hits | Confirmed | 129,829 | 97.3% | 95.47% | 95.48% | +0.01 | — | — | Candidate |
| **Fewer than 5 total bases** | Lineup-free | 133,130 | 85.7% | 94.78% | 94.88% | +0.10 | +0.24 / −0.05 / +0.12 | 94.76% | **Candidate** |
| Fewer than 5 total bases | Confirmed | 108,970 | 81.6% | 94.00% | 94.10% | +0.10 | — | — | Candidate |
| Fewer than 5 hits + runs + RBI | Lineup-free | 100,888 | 64.9% | 93.78% | 93.77% | −0.01 | +0.03 / −0.05 / −0.01 | 93.62% | Candidate |
| Fewer than 5 hits + runs + RBI | Confirmed | 73,618 | 55.2% | 92.92% | 92.78% | −0.14 | — | — | Candidate |
| Fewer than 4 total bases | Lineup-free | 50,613 | 32.6% | 93.02% | 93.03% | +0.01 | −0.03 / +0.23 / −0.15 | 92.80% | Borderline (93% rule) |
| Fewer than 4 total bases | Confirmed | 25,117 | 18.8% | 92.21% | 92.02% | −0.19 | — | — | Below 93% |
| Fewer than 2 hits | Lineup-free | 16,741 | 10.8% | 92.65% | 93.14% | +0.49 | +0.32 / +0.51 / +0.64 | 92.75% | Borderline |
| Fewer than 2 hits | Confirmed | 1,398 | 1.0% | 91.86% | 90.20% | −1.66 | — | — | **Avoid** |
| Fewer than 3 total bases | Confirmed | 3,048 | 2.3% | 91.63% | 90.45% | −1.18 | — | — | **Avoid** |
| Fewer than 4 hits + runs + RBI | Confirmed | 9,308 | 7.0% | 91.65% | 90.76% | −0.89 | — | — | **Avoid** |
| No hit; no total base; no hit, run or RBI | Lineup-free | 274–311 | 0.2% | 96.5–96.6% | 93.4–95.8% | −0.8 to −3.1 | 2026: −2.6 to −7.6 | — | **Avoid** |

Notes:

- **The two arms disagree exactly where the leg depends on a starter getting few trips.** "Fewer than 2 hits" is calibrated when the population includes substitutes and 1.7 points over-confident among confirmed starters. A Kalshi market exists mostly for expected starters, so the confirmed arm is the relevant one for that leg. This is the pattern §5.2's late-trip bullpen term and CLA-014's substitution hazard are meant to fix.
- **NO home run is the only batter leg that is calibrated in both arms, has large supply, and has a low-priced counterpart on the venue** (§6.4). About 140 batter-games per slate clear 90% in the lineup-free arm and about 95 in the confirmed arm.
- Per-season values for the confirmed arm were not extracted here; CLA-070's extract holds pooled values only.
- "Fewer than 2 home runs" hits 99.4% for everyone and is not listed: a rung at 1c carries no payout.
- A batter who does not appear settles as `scalar` on Kalshi [V, `backtests/kalshi_common.py:14` via CLA-031]. How a voided leg is treated inside a combo must be read from the venue rules before launch (CLA-014 M14-08).

### 6.4 What these legs cost on Kalshi (2026) [W, V]

Blind purchase of every listed rung at the last hourly candle before first pitch, ask plus the cent-rounded fee (`kalshi_edge2_batter_proj.json`, `kalshi_edge2_raw_v2nolu.json`):

| Series | Rungs | NO cost | NO hit | NO result per contract (SE) | YES result per contract (SE) |
|---|---:|---:|---:|---:|---:|
| Home runs | 1,940 | 94.82c | 93.66% | **−1.16c** (0.54) | −1.99c (0.53) |
| Hits | 1,827 | 74.79c | 71.05% | −3.74c (0.91) | −1.96c (0.91) |
| Total bases | 1,862 | 84.02c | 79.86% | −4.16c (0.90) | −3.26c (0.89) |
| Hits + runs + RBI | 1,964 | 73.08c | 65.89% | −7.20c (0.99) | −2.48c (0.99) |
| Strikeouts | 2,462 | 58.69c | 55.28% | −3.41c (0.88) | −2.34c (0.88) |

Lock-zone slices for strikeouts from the specialist's first test [V, CLA-031 §3.3]: YES asks of 90c or more hit 91.6% against a 92.7c mean ask (n = 237); NO sides the model rated 90%+ hit 91.2% at a cost of 95.1c (n = 363), a loss of 3.9c (SE 1.5c).

Reading:

- **No class is cheap.** Every blind slice loses at least the fee.
- **NO home run is the least expensive MLB exposure measured**: about 1.2c per contract, which is where gate-eligible legs in the other sports sit (CLA-014 summary item 8).
- **High-rung strikeout NO legs were the worst lock-zone slice** in a small sample. Combined with §6.2 (calibrated at 95+, over-confident at 90–95), strikeout ceilings should enter only at 95+ and only after the venue-side audit.
- **Policy gate.** Under the low-count NO rule every MLB NO series is quarantined until audited (CLA-014 §7.3). All NO candidates in §6.2–6.3 are blocked from ladder tickets until that audit is done. On day one the only admissible safe-leg class is "at least 2 strikeouts" at 95+.

### 6.5 Ticket arithmetic [D]

Probability that all legs hit if legs were independent, at the realised class hit rate:

| Leg class | Hit | 5 legs | 10 legs | 16 legs | 20 legs | 16-leg hit rate relative to the model's claim |
|---|---:|---:|---:|---:|---:|---:|
| At least 2 strikeouts, 95+ | 96.86% | 85.3% | 72.7% | 60.0% | 52.8% | 0.961 |
| Fewer than 9 strikeouts, 95+ | 97.38% | 87.6% | 76.7% | 65.4% | 58.8% | 0.966 |
| Fewer than 10 strikeouts, 95+ | 97.79% | 89.4% | 80.0% | 69.9% | 64.0% | 0.931 |
| Fewer than 3 hits | 96.11% | 82.0% | 67.2% | 53.0% | 45.2% | 1.013 |
| At least 10 outs, 95+ | 95.89% | 81.1% | 65.7% | 51.1% | 43.2% | 0.910 |
| No home run, 90+ | 93.65% | 72.0% | 51.9% | 35.0% | 26.9% | 1.000 |

The last column is `(hit / predicted)^16`. A quarter-point of over-confidence per leg costs 4% of a 16-leg ticket's hit rate; half a point costs 7–9%. This is why §6.6 applies a shrink and why §10 scores the lock zone separately from average log loss.

Independence is an assumption for legs from different games. Within a game it is false in known ways (CLA-014 §6.2: a starter's strikeout and outs overs correlate about +0.5; an early exit fails several legs at once).

### 6.6 Launch rules for MLB safe legs [P]

1. **Class.** Pitcher legs only at a model probability of 95% or more. Batter NO legs at 90% or more, only after the low-count NO audit.
2. **Shrink before the floor test.** Subtract 0.5 points from pitcher strikeout probabilities at 95+, and 0.9 from outs floors, until 30 slates of 2027 forward data replace these offsets.
3. **Exclusions for pitcher legs.**
   - `season_start_no ≤ 2` (32.4% of April starts), until the Opening-week study (CLA-014 M14-14) reports.
   - `cold_class = 2` (26.8% of April starts, 12–14% afterwards).
   - `opener_flag` or `bulk_flag`.
   - `gap10_flag` or `il_return_flag` within the last two starts.
   - `velo_drop_flag`, once its threshold is fitted (§10 B-05).
   - Probable starter not confirmed in a snapshot, or changed since the forecast was frozen.
4. **Exclusions for batter NO legs.** Lineup not confirmed in a snapshot; batter in the top decile of `pull_air_b` with forecast wind toward his pull field at a park in the top third for home runs to his side (once §10 B-04 fits it); doubleheader game with an unclear lineup.
5. **Structure.** One MLB leg per game and at most one per player while within-game dependence cells are priors (CLA-014 §6.5). No implication pairs. Outs legs follow the hook rule (CLA-014 §4.4): over 11.5 and under 18.5 are the robust rungs.
6. **Avoid list.** "At least 3 strikeouts" at 90–95; "fewer than 9 strikeouts" at 90–95; any batter "no hit", "no total base" or "no hit, run or RBI" leg; "fewer than 2 hits", "fewer than 3 total bases" and "fewer than 4 hits + runs + RBI" for confirmed starters; any YES "1+ hit" at 80%+ (about 60 a season, 2 points hot, CLA-014 §5.1).
7. **Posture.** Shadow and paper first (CLA-014 M14-34).

April supply under rules 1–3: about 11 "at least 2 strikeouts" legs clear 95% on an average full slate; the first-two-starts and cold-class exclusions remove between about a third and three-fifths of April starts (the two overlap by an amount not measured here), leaving roughly 5 to 8 per full slate [D].

### 6.7 What the Statcast features are for: four hypotheses with sizes

| # | Hypothesis | Baseline | Size worth having | Detectable on three seasons? |
|---|---|---|---|---|
| H1 | An early-exit flag (velocity drop, gap or injury return, short spring ramp, opener history) isolates a share of floor misses | "At least 2 strikeouts" at 95+ misses 3.14% | If the flag covers 10% of legs and holds 25% of the misses: flagged legs miss 7.8%, kept legs 2.6%, kept hit rate 97.4% | Yes. Difference in miss rate 5.2 points, SE 1.1 [D] |
| H2 | Batted-ball direction with park side and forecast wind sorts NO-home-run legs | 93.65% at 50.3% coverage, calibrated | +0.3 points at equal coverage, or equal hit rate at 5% more coverage (CLA-070 J4) | Borderline as two independent samples (SE 0.09 each; 80% power at about 0.35). Use the paired design on the legs the two arms disagree on |
| H3 | Layered priors keep April floors calibrated | Not measured: per-month calibration needs row-level predictions | April gap inside ±1 point on legs with `season_start_no ≤ 5` | Marginal: about 1,600 April starts a season |
| H4 | An availability-weighted bullpen term repairs confirmed-starter NO legs | "Fewer than 2 hits" −1.66 (SE 0.80); "fewer than 3 total bases" −1.18 (SE 0.53) | Gap inside ±0.5 | Marginal for hits (n = 1,398); yes for total-base rungs |

A general improvement in average log loss is **not** on this list. The existing bundle already showed that it can improve the average and leave the lock zone unchanged.

## 7. Collection schedule

### 7.1 Before Opening Day

Weeks run Sunday to Saturday. T−n is weeks before Opening Day (Wed Mar 24); if the date moves, keep the T-minus column. Stage letters match CLA-014 §8. Request rates are the specialist's: about one Savant request per 3 seconds and one Stats API request per second [V, `PLAN.md:61-64`].

| Id | Week (T−) | Dataset | Action | Volume and cost | Acceptance check |
|---|---|---|---|---|---|
| C-01 | Dec 27–Jan 2 (T−12), stage A | D-01 | Restore raw Statcast 2021–2026 from Drive into `sc_bronze/` | 12 parts, 635 MB [D from V] | Byte sizes equal `DRIVE_ARCHIVE.csv`; 2025 has 726,773 rows; no duplicate `(game_pk, at_bat_number, pitch_number)` |
| C-02 | same | D-01 | Build `sc_silver/pitch` for 2021–2026 with the §3.2 manifest | About 60–75 MB per season | 72 source columns plus derived flags; the two look-ahead columns absent; one-day counts of Appendix B reproduced for 2025-07-04 |
| C-03 | same | D-15, D-08 | Chadwick register; venues; hand-built centre-field azimuth table | Under 5 MB | Every 2021–2026 `pitcher` and `batter` id maps; every venue with a regular-season game has an azimuth or a `missing` flag |
| C-04 | Jan 3–9 (T−11), stage A | D-01 | Restore 2018–2020 for the hook hazard and park history only | 5 parts, 242 MB | Same as C-01. Rule-regime flag set for seasons before 2023 |
| C-05 | same | D-05 | Re-pull or restore box-score lines 2018–2026 (part of CLA-014 M14-01) | 9 seasons, about 6 MB as parquet | Pitches per pitcher-game in the box equal tracked plus untracked rows in `pitch` for 99% of pitcher-games |
| C-06 | same | D-07, D-02 | Spring training: box scores 2018–2026; Statcast with game type `S` for 2021–2026 | About 200 Savant day-requests (30–40 minutes) and a few thousand box requests [D on U game counts] | Rows per spring day reported; share of spring games with tracking reported, not assumed |
| C-07 | Jan 10–16 (T−10), stage B | Gold | Build `pc`, `bc`, `bb`, `pb`, `hz`, `ug` (CLA-070 J0) and `pchg`, `rp_day`, `sp_app` | Minutes per season | CLA-070 check block passes; `hz` has one terminal row per start; `pchg` pitching changes equal box-score pitcher order |
| C-08 | same | D-13, D-14 | Transactions 2021–2026; manager-by-date table | Small | Every injured-list stint for a pitcher with 5+ starts has start and end dates; each team-date has one manager |
| C-09 | Jan 17–30 (T−9, T−8), stage B | Feature store | Build `fs/starter` and `fs/batter` v0 with layers and `available_ts`; run leak tests §9.2 | — | All tests pass; coverage table reproduces §3.3 within 1 point for 2024–2025 |
| C-10 | same | D-09, D-10 | Savant park factors by year and bat side, 2018–2026; previous-season finals for framing, sprint speed, outs above average | About 30 page requests | Each file stamped with pull time and labelled "season final"; none joined to a game in the same season |
| C-11 | Jan 31–Feb 13 (T−7, T−6), stage B/C | D-03 | Probe Triple-A pitch data for one day; if it works, pull 2023–2026 | Unknown [U] | Probe result logged either way. If unavailable, `mil` layer is dropped and `cold_class` handling stands alone |
| C-12 | same | D-06 | Live feed for 2026 only, parsed for challenge events and non-boundary substitutions, then discarded | 2,469 games × 0.86 MB ≈ 2.1 GB transient; about 40 minutes | Counts of challenges per game reported; if the feed has no such events, close the item |
| C-13 | Feb 14–20 (T−5), stage C | D-12 | Forward snapshot service ready: probables, lineups, officials, forecast weather, roof (CLA-014 M14-27) | Own process, storage cap | Dry run against any live schedule day; `received_ts` on every row |
| C-14 | First spring game to Mar 20 (T−5 to T−1), stage D | D-02, D-07, D-12 | Nightly spring pulls; snapshots every 10–15 minutes on game days; weekly leaderboard snapshots begin | About 3 MB per day raw | Poll success ≥ 98% over 7 days; pitch-count ramp table per probable starter; velocity change against 2026 for every tracked starter |
| C-15 | Mar 21 (T−0.5) | All | Freeze: manifest with sha256, schema hash and builder commit; archive bronze to Drive | — | Re-run reproduces feature values bit for bit |

The first spring game is expected around Feb 20 [U]; C-13 must be working before it, because spring snapshots are the only rehearsal of D-12.

Pitching changes and pinch hitters are derived from the slim pitch table (a change of `pitcher` or `batter` identity within the at-bat order), so the 12.8 GB of live-feed JSON for 2021–2026 (14,800 games × 0.86 MB [D]) is not needed.

### 7.2 In season (daily)

Times are Pacific. "D" is the slate date.

| When | Job | Detail |
|---|---|---|
| 01:30 on D | Nightly pull of D−1 | One Savant request for the day (about 4,400 rows, 3 MB, 9 seconds [V]); box scores for D−1 (15 requests). Written to bronze with `pull_ts` |
| 01:45 | Revision pulls | Re-pull D−3 and D−8, diff against the first pull, append to `revision_log` (§9 S3) |
| 02:00 | Slim, gold and feature-store increments | `available_ts` = the `pull_ts` of the first pull that contained the game |
| 02:15 | Quality checks | Pitch counts against the box score; plate appearances per game between 60 and 110; share of untracked rows under 2%; no game on D−1 missing. A failed check blocks MLB forecasts for D and raises an alert |
| 06:00 | Early forecast | Probables snapshot; projected lineups; forecast weather vintage 1 |
| Every 10–15 min on game days | Snapshots | Probables, lineups (from 5 hours before first pitch), officials (from 4 hours), per CLA-014 §2.4 |
| T−3 h and T−15 min per game | Decision freezes | Features frozen with an inputs hash; any starter or lineup change after the freeze voids the forecast |
| Monday | Weekly | Leaderboard snapshots (D-10); recalibration offsets during the first six weeks (CLA-014 §7.1); cold-class and layer coverage report |
| First of month | Monthly | Compact daily files; bronze month to Drive; refit shrinkage constants only at pre-registered dates |

A late game that ends after the 01:30 pull is caught by the next night's pull and by the D−3 re-pull. Its `available_ts` is then a day later, and features for the following afternoon's games correctly exclude it.

## 8. Storage layout

Location follows the existing convention: `research/mlb_specialist/data/`, not git-tracked, zstd parquet at level 3, queried with in-memory DuckDB, no new database files [V, `PLAN.md:87`; CLA-014 §2.2].

```
research/mlb_specialist/data/
  sc_bronze/level={mlb|spring|aaa}/season=YYYY/part-*.parquet          raw 119 columns + pull_ts; immutable
  sc_bronze/level=mlb/season=2027/date=YYYY-MM-DD/pull=<UTC stamp>.parquet   one file per pull of a date
  sc_silver/pitch/level=…/season=YYYY/pitch.parquet                    72 columns typed + derived flags; sorted
  sc_silver/pitch/level=mlb/season=2027/month=MM/day-*.parquet         daily appends, compacted monthly
  sc_gold/{pc,bc,bb,pb,hz,ug}/season=YYYY/…                            CLA-070 §7 count tables
  sc_gold/{pchg,rp_day,sp_app,park_own,xcon_grid}/season=YYYY/…        this report (§4, §5)
  box/{bat,pit}/season=YYYY/…   games/season=YYYY/…                    as today
  fwd/{probables,lineups,officials,wx_forecast,roof,leaderboards}/date=YYYY-MM-DD/…   snapshot rows with received_ts
  ref/{venues,park_azimuth,managers_by_date,chadwick_people}.parquet   ref/transactions/season=YYYY/…
  fs/{starter,batter}/v=<version>/season=YYYY/…                        one row per unit per decision offset
  _manifest/{MANIFEST.md, files.parquet, revision_log.parquet, column_manifest.json}
```

**Slim pitch table.**

- Key `(game_pk, at_bat_number, pitch_number)`, asserted unique. Sorted by `(game_date, game_pk, at_bat_number, pitch_number)`. Row groups of about 128,000 rows, so a date-range read touches few groups.
- Types: ids `int32`; counts and small integers `int8`/`int16`; measurements `float32`; categoricals dictionary-encoded; `game_date` as a date.
- Derived once at build time: `tracked`, `side`, `cls`, `swing`, `whiff_strict`, `foul_tip`, `called`, `in_zone`, `out_zone`, `bbe`, `pa_end`, `sp_flag` (first pitcher for his team), `bf_idx` (the pitcher's batter number in the game), `pit_before_pa`, `spray_deg`, `pull`, `air`, plus `pull_ts` and `available_ts`.
- Not stored: the 47 dropped columns. They remain in bronze on Drive.

**Sizes [D].**

| Layer | Basis | Per season | Held locally | Total |
|---|---|---:|---|---:|
| Bronze | Drive part sizes; 2025 = 115.1 MB for 726,773 rows (158 bytes per row) | 96–115 MB | Only while building | 0.64 GB transient for 2021–2026 |
| Silver `pitch` | 51.7% of raw bytes kept [S]; float-heavy columns compress less well, so a range | 60–75 MB | 2021–2027 | about 0.5 GB |
| Gold | `pc`, `bc` 0.4–0.6 million rows each; `hz` about 113,000 (CLA-070 §7); `rp_day` about 50,000; `bb`, `pb` about 72,000 like today's batter-game table at 0.9 MB [V, manifest] | under 20 MB | 2018–2027 | about 0.2 GB |
| Feature store | Today's v2 starters are 16 MB and batters 88 MB for 2018–2026 [V, manifest]; two decision offsets and more columns roughly triple that | — | All | about 0.3 GB |
| Forward snapshots | Row-level parquet, about 0.5 MB per game day [P] | about 0.1 GB | 2027 | 0.1 GB |
| **Total** | | | | **about 1.5 GB** against 39 GB free |

**Retention and manifest.** Bronze is deleted locally after silver passes its checks and the Drive copy is size-verified; the scripts' 5 GB free-space guard stays [V, `pull_statcast.py:32`]. `files.parquet` holds, per file: sha256, rows, minimum and maximum `game_date`, schema hash, source `pull_ts`, builder commit. `column_manifest.json` is the §3.2 list; the slim builder refuses to run if the incoming header has a column that is in neither the keep list nor the drop list, so a new Savant column is a visible decision instead of a silent addition.

## 9. Leakage controls

### 9.1 Register

Items L1–L12 of CLA-006 and tests T1–T10 of CLA-014 §7.6 stand. The entries below are specific to Statcast-type data.

| # | Leak | Where it enters | Control |
|---|---|---|---|
| S1 | Season-to-date leaderboards used for past games | D-10, D-11, any `pybaseball` leaderboard call | Banned as historical features. Rates are recomputed from `pitch` with an as-of cut. Tracking-only values enter as previous-season finals or as timestamped forward snapshots |
| S2 | **Future-dated columns in the pitch file** | `pitcher_days_until_next_game`, `batter_days_until_next_game` (97.6% and 99.4% filled [S]) | Dropped at ingest. Test: the slim schema must not contain any column matching `until_next` |
| S3 | **Retroactive revisions** | Savant's `estimated_*` values, `pitch_type` labels and `launch_speed_angle` may be recomputed after the fact [U]; a 2027 pull of a 2024 game need not equal what was visible in 2024 | (i) Build `xcon_own` and pitch classes from physical columns with models fitted on earlier seasons. (ii) From 2027, keep every pull and measure the revision rate with the D−3 and D−8 re-pulls. (iii) Until measured, treat `estimated_*` as labels, not features |
| S4 | Availability later than game date | A West-coast night game is not in the data when an early forecast is made | `available_ts` per game = first `pull_ts` containing it; the as-of join uses `available_ts ≤ decision_ts`, not `game_date < D`. For history, impute `available_ts` as the nightly pull time on the day after the game |
| S5 | Park factors that contain the target season | Savant's window ending in year Y; own factors fitted on all seasons | Factor for season Y uses seasons ≤ Y−1 only |
| S6 | League constants over all seasons | Normalisers and shrinkage means (CLA-014 A5) | Previous-season league values; within a season, league rates to D−1 blended with the previous season |
| S7 | Hyper-parameters fitted on test data | Shrinkage constants, half-lives, veto thresholds, the Triple-A level shift, the expected-value grid | Fitted inside each training fold; stored with the fold id |
| S8 | Realised lineup, umpire, weather, roof | Stats API final values (CLA-014 A1–A3) | Legal only from `fwd/` snapshots with `received_ts ≤ decision_ts`. Otherwise projected lineup, `ump_known = 0`, forecast vintage or missing |
| S9 | Starter defined after the fact | "First pitcher of the game" as the unit; opener status from the game itself | Forecast is keyed to the probable starter in a snapshot. `opener_flag` uses prior appearances only. A changed starter voids the forecast in replay |
| S10 | Filters that use the outcome | Dropping rain-shortened games, short starts or injury exits from a test set | Label them; keep them in every test metric. A safe leg that fails because of a first-inning injury is a miss |
| S11 | Closing line as a pregame input | Team implied total and win probability (CLA-014 A4) | Anchor snapshot at or before the decision time |
| S12 | In-game columns used as pregame features | `n_thruorder_pitcher`, `at_bat_number`, `inning`, scores, `on_*b`, `outs_when_up` | Allowed only in risk sets and labels. The feature builder reads them only through aggregates dated before D |
| S13 | Bat-tracking back-fill | Tier D columns before their first valid date | `first_valid_date` per feature; nulls stay null; models get a missing indicator |
| S14 | Exposed test seasons | Every 2024–2026 outcome has been scored many times (CLA-014 A7) | §10: those seasons are development data; one pre-registered look per family; confirmation is forward |
| S15 | Survivor effect read as skill | Third-pass rates computed only on starters still in the game (CLA-070 §4.4) | Third-pass terms are estimated inside the hazard-plus-outcome model, never as a raw split |

### 9.2 Automated tests

| Test | Method | Passes when |
|---|---|---|
| TS1 Truncation | Build features for 200 random games twice: once from the full tables, once from tables cut at each game's `decision_ts` | Every value identical |
| TS2 Future shuffle | Permute all outcome columns in rows with `available_ts > decision_ts` | Every feature unchanged |
| TS3 Schema | Compare the slim schema with `column_manifest.json` | No dropped or unknown column present |
| TS4 Doubleheader | Fixture where game 1 has extreme values | Game 2 features unchanged unless game 1's `available_ts` precedes game 2's decision |
| TS5 Snapshot legality | For every lineup, umpire, weather and roof feature | A snapshot row with `received_ts ≤ decision_ts` exists, else the value is null |
| TS6 Season boundary | Park factors, league means, fitted constants | Maximum source season < target season |
| TS7 Fold hygiene | Each fitted constant carries a fold id | No test-season row in its fitting set |
| TS8 Revision drift (2027 only) | D−3 and D−8 re-pulls against first pulls | Report share of rows changed by column; alert above 1% for any feature input |
| TS9 Label parity | Strikeouts, outs, batters faced, hits, total bases, home runs from `pitch` against the box score | Equal for at least 99.5% of player-games; the rest listed |

TS1 and TS2 are the two that would have caught every leak in CLA-014 §1.3 mechanically.

## 10. Backtest plan

### 10.1 Design

- **Folds.** Test seasons 2024, 2025, 2026; train on 2021 through T−1 (2018–2020 added for the hook hazard and park history with a rule-regime term). This matches CLA-070 §9.
- **Status of the evidence.** All three test seasons are exposed. Results there decide what is built and what is dropped; they certify nothing. Clean confirmation, in order: the Odds API 2026 prop panel (one look, pre-registered, CLA-014 B4), then the 2027 season forward.
- **Arms.** Baseline B0 = strikeout v2 without lineup, outs v3 without lineup features, batter projected-lineup model, each re-fitted on the rebuilt tables with the leak fixes. Each job adds one family. The confirmed-lineup arm is reported separately and never mixed into a pregame claim.
- **Units.** Starts and batter-games, not rungs. Rungs of one start move together.
- **Metrics, in this order.**
  1. Lock zone: hit rate, mean prediction, gap and coverage for each §6 class, by season.
  2. Veto lift: miss rate of flagged legs divided by miss rate of kept legs.
  3. Sorting: hit rate at fixed coverage (for example the top 40% of batter-games by NO-home-run probability).
  4. Log loss and Brier over all rungs, as a guard rail.
  5. Kalshi 2026: hit minus ask plus fee for the legs each arm would select, order-level fee convention.
- **Inference.** Block bootstrap by game date, 2,000 draws, percentile 95% interval; paired between arms on the same units. A feature must have the same sign in all three seasons. One Benjamini–Hochberg family per module at q = 0.10; each confirmatory look logged in `research/model_continuous/LOOK_LEDGER.jsonl`.

### 10.2 Jobs

Ids B-xx are provisional; the queue owner assigns numbers. "J" refers to CLA-070 §9, "M14" to CLA-014 §8.

| Job | Question | Inputs | Gate to continue |
|---|---|---|---|
| B-00 | Data gates | C-01 to C-09 | Appendix B counts reproduced; TS1–TS7 and TS9 pass |
| B-01 | Re-fit B0 and save row-level predictions with dates (J1) | Feature store v0 | Log loss within 0.0005 of CLA-070 §5.2; the §6.2–6.3 tables reproduced within 0.2 points; **unfolded** buckets by side |
| B-02 | Cold start: do layers and `sigma_extra` keep floors calibrated in April and for `cold_class` 1–2? | F-COLD, D-02, D-07, D-03 if available | Lock-zone gap inside ±1 point for April and for `cold_class = 2`; coverage loss reported |
| B-03 | Hook hazard and early exit (J5, M14-09) with §5.1 inputs | `hz`, `sp_app`, `rp_day`, D-13, D-14 | Outs 95+ floor gap inside ±0.3 at rungs 10–12; simulated share of starts ending at 12, 15, 18 outs within 1.5 points per season |
| B-04 | NO-home-run sorting: direction, own expected values, park by side, forecast wind (J4) | `bb`, `pb`, `park_own`, `xcon_grid`, forecast vintages if obtainable | +0.3 points at equal coverage or +5% coverage at equal hit rate, paired interval excluding zero. If past forecasts cannot be obtained, run without wind and defer wind to 2027 |
| B-05 | Vetoes: `velo_drop_flag`, `gap10_flag`, `il_return_flag`, `opener_flag`, `mix_shift` (J6) | `pc`, D-13 | Flagged legs miss at least twice as often as kept legs on strikeout floors, interval excluding 1, same direction in three seasons |
| B-06 | Bullpen: availability model and late-trip term for batter legs | `rp_day`, `pchg` | Confirmed-starter "fewer than 3 total bases" gap inside ±0.5; no loss on NO home run |
| B-07 | Mix by side × projected lineup, corrected whiff and chase (J2, J3) | `pc`, `bc` | Strikeout log loss −0.0010 or better **and** floor miss rate not higher. Otherwise keep the corrected definitions for hygiene and stop |
| B-08 | Park factors: own regressed component factors against Savant previous-year factors | `park_own`, D-09 | Lower out-of-sample log loss on home-run and hit rungs in at least two of three seasons; else use Savant previous-year with the §4.7 weight |
| B-09 | Umpire (J7) | `ug`, officials | Strikeout log loss −0.0003 on 2026 alone; else park the family |
| B-10 | Safe-leg certification table | Survivors | §10.3 |
| B-11 | Forward shadow | 2027 | §10.4 |

Order: B-00, B-01, then B-03, B-04 and B-05 in parallel (the three first-priority families), then B-02 once spring data exists, then B-06 to B-09 as time allows. If the schedule slips, drop B-09, B-07 and B-08 in that order; do not drop B-00, B-01 or the forward capture.

### 10.3 Certification of safe-leg classes

For each class in §6.2–6.3, from B-01's row-level predictions:

1. Hit rate, prediction and gap by season and pooled, on **unfolded** YES and NO sides.
2. Date-clustered interval for the gap; Wilson lower bound on independent units; the four conditions of §6.1.
3. Selection shrink: hit rate of the top K legs per slate by probability, K = 5, 10, 15, against their mean prediction (CLA-002 §4.5).
4. Price screen on Kalshi 2026 legs in the class: hit minus ask plus fee, with the decision-time candle (CLA-014 T8).
5. Co-miss: share of slates on which two or more class legs miss together, against the independent expectation.
6. Output: one row per class with status `candidate`, `shadow` or `avoid`, and the offsets used in §6.6 rule 2.

### 10.4 Forward protocol for 2027

- Every forecast is written to the shadow file before first pitch with its inputs hash (schema in CLA-070 §8).
- **Sample needed [D].** A 95% Wilson half-width of 1.5 points on a 97% class needs about 500 legs; 1.0 point needs about 1,120. At 5–11 admissible strikeout floors per slate that is roughly 45–100 slates for 1.5 points, which is mid-May to early July, and most of the season for 1.0 point. NO home run at 95 or more legs per slate reaches 0.5 points (about 9,100 legs at 93.65%) in about 14 weeks if the audit admits it.
- **Stop rule.** A class is suspended if its cumulative forward gap is below −2 points after 200 legs or below −1.5 after 500.
- **Detection limits.** A veto with the H1 effect size (flagged legs missing three times as often) needs about 1,100 class legs forward to show at two standard errors [D]. Smaller effects will not be confirmed inside one season; they stay labelled as development results.

## 11. Risks, open questions and what was not verified

**Risks**

| Risk | Effect | Mitigation |
|---|---|---|
| Savant or the Stats API changes format, throttles or drops a field | Nightly pull breaks; silent schema drift | Unknown-column guard in the slim builder; TS3; bronze kept per pull; polite rates |
| Retroactive revisions are larger than assumed | Historical features differ from what was knowable | S3 controls; own expected-value grid; revision log from the first week |
| Spring tracking is patchy | `spr` layer thin; velocity checks missing for some starters | Report coverage in C-06; fall back to pitch counts from box scores, which exist for every spring game |
| Triple-A data is not obtainable | No `mil` layer for 21% of starts | `cold_class` exclusion and `sigma_extra` stand without it |
| 2027 differs from 2026 (starter length fell in 2026; second season of the challenge system; rule changes; a work stoppage [U]) | Offsets in §6.6 stale; calendar slides | Weekly recalibration for six weeks; T-minus schedule; shadow-first posture |
| The safe-leg tables come from exposed seasons and folded buckets | Hit rates optimistic, most for outs floors | B-01 unfolds them; shrink offsets; forward certification |
| NO legs remain quarantined | Day-one supply is 5–8 legs per slate | The low-count NO audit (CLA-014 M14-22) is the gating task for batter supply |
| Feature work absorbs the schedule and adds nothing to lock legs | Repeat of the v2 bundle result | §10 orders metrics lock-zone first and stops families that fail their gate |

**Open questions for the owner**

1. Restore now: 2021–2026 only (635 MB), or 2018–2026 (877 MB)? This report assumes the first for features and the second for the hook hazard.
2. Is a Drive restore by a research job acceptable, or must the Backup Bot do it (CLA-014 M14-01)?
3. May the forward snapshot service start at the first spring game, as its own process outside the recorder?
4. Which decision offsets does the placer need: 3 hours and 15 minutes, or others?

**Not verified in this work**

- Every [U] item: `pybaseball` function names; the Triple-A endpoint and its coverage; whether spring games carry tracking and at which parks; the transactions endpoint; whether the live feed exposes challenge events; whether Savant revises `estimated_*`, pitch types or barrel codes after the fact; first-valid dates of the swing-path columns; the first spring game date; the work-stoppage status noted in CLA-014 §0.1.
- No multi-season pitch-level number exists in this report. Every [S] value is one date in July 2025.
- The probable pitcher stands in for the actual starter in §3.3 (99.8% agreement in 2025 [V]); openers are counted as starters.
- The park correlation uses run ratios only and 28–30 parks per pair; component factors may be more or less stable.
- The safe-leg tables were not recomputed from row-level predictions (not on disk). Per-season values for the confirmed-lineup batter arm were not extracted. Date-clustered intervals could not be computed.
- Kalshi and Dabble MLB listings for 2027, and the venue's treatment of voided legs inside a combo.
- The repo's reference reports were read as written on Dec 26; CLA-014's line citations to production files were not re-opened.

## Appendix A: files written by this brief

- `research/claude_architect/reports/cla-063_mlb_2027_statcast___pitcher_batter_prop_pre_buil.md` (this report).
- `research/claude_architect/reports/CLA-063_scripts/README.md`: the `jq` programs used, in order.
- `research/claude_architect/reports/CLA-063_scripts/sc_fill.json`: non-empty count for each of the 119 Statcast columns on the sample day.
- `research/claude_architect/reports/CLA-063_scripts/sc_bytes.json`: raw byte share per column.
- `research/claude_architect/reports/CLA-063_scripts/games_pp.jsonl`: 7,303 rows (7,289 unique final regular-season games, 2023–2025) with probable pitchers, venue, scores and weather string.
- `research/claude_architect/reports/CLA-063_scripts/starts_2024_2025.json`: 9,711 starts with earlier same-season starts, previous-season starts and days since the last start.

Reused, not modified: `CLA-070_scripts/sc_slim.jsonl`, `wf_buckets.jsonl`, `r_batter_no_legs.jsonl`, `r_lockzone_per_rung.jsonl`.

## Appendix B: reference values for acceptance tests

One-day values are for 2025-07-04 and must be reproduced exactly by the slim builder (C-02). Multi-season values carry a tolerance.

| Quantity | Value | Tolerance |
|---|---:|---:|
| Rows; columns; rows that parse to 119 fields | 4,424; 119; 4,424 | exact |
| Tracked pitches (`pitch_type` and `zone` present) | 4,401 | exact |
| Columns empty in every row | 8 | exact |
| Rows with `pitcher_days_until_next_game`; `batter_days_until_next_game` | 4,318; 4,397 | exact (and absent from silver) |
| Rows with `bat_speed`; swings | 2,084; 2,118 | exact |
| Plate-appearance events; batted balls with `hc_x`; with exit speed | 1,159; 797; 796 | exact |
| Hard-hit and barrel share of batted balls with exit speed | 44.5%; 10.7% | 0.1 |
| Starters; their tracked pitches; mean per start | 30; 2,627; 87.6 | exact; 0.1 |
| Starter four-seam, sinker, changeup share | 34.7%; 13.8%; 12.8% | 0.1 |
| Sinker share to same- and opposite-handed batters | 23.3%; 7.8% | 0.1 |
| Share of plate appearances against the starter, trips 1 to 4 | 88.9%; 96.4%; 55.6%; 3.0% | 0.1 |
| Relief plate appearances; relievers per team-game | 463; 3.0 | exact; 0.1 |
| Unique final regular-season games 2023–2025 in the schedule cache | 7,289 | exact |
| 2024–2025 starts with a listed probable pitcher | 9,711 | exact |
| Share with zero previous-season starts; fewer than 10 | 21.1%; 36.0% | 1.0 |
| April share with fewer than 5 earlier starts; first or second start | 86.0%; 32.4% | 1.0 |
| Share of starts 10 or more days after the previous one | 7.7% | 0.5 |
| One-season park run factor, year-to-year r (2023→24, 2024→25, 2023→25) | 0.20; 0.30; 0.13 | 0.02 |
| "At least 2 strikeouts" 95+: n, predicted, hit | 6,249; 97.10%; 96.86% | 0.2 points after re-fit |
| "No home run" 90+, lineup-free: n, predicted, hit | 78,213; 93.65%; 93.65% | 0.2 points after re-fit |
| Kalshi 2026 NO home run, blind: cost, hit, result | 94.82c; 93.66%; −1.16c | exact from the result file |
