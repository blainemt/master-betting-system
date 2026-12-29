# CLA-003: Leak-free injury decay, return ramps, composite stats and regime shifts (architecture spec)

## Executive summary

1. **Build this as the availability and playing-time input layer of our own model, not as a source of edge against the close.** Fifteen prior studies in this repo tested injury ramps, teammate-out cascades, injury-news repricing, change-points and role hazards; none found an executable edge, and the only promoted results were two calibration-only fixes in NHL (§1.1). The value here is honest tails at decision time, before the market has finished absorbing the news.
2. **Why it still matters:** a 14% minutes cut (the measured ≥10-game star-return effect) turns a 91% "15+ points" leg into an 82% leg, and a 26-minute cap turns it into 72% (computed, §1.2). That is the same failure the blueprint records for Nov 4 (`research/MODEL_BLUEPRINT.md:6`).
3. **Return ramps last longer than five games.** The repo's own Games 1–8 minutes series fits an exponential recovery with a half-life of 3.0 games; only 61% of the first-game deficit is closed by Game 5 (§1.2). The ramp model is therefore a parametric curve with hierarchical shrinkage over sport, position, injury type and absence length, reported for Games 1–5 and continued beyond.
4. **Injury type is not in any local historical table.** The 884,284-row official NBA snapshot table has status and timestamps but its parser discarded the reason text (`gh011_common.py:111-141`). Phase 1 is a re-parse that keeps it. NHL, NFL, MLB and college have no point-in-time injury history locally before 2026-12-08.
5. **"Decay before a designation" cannot be a feature as stated.** Looking back from a future designation is look-ahead. The leak-free form is a prospective latent-injury burden built only from designations already published, plus the playing-through effect of a tag that is active at decision time (§4).
6. **The six composite stats have no definition anywhere in `research/` or `docs/`.** The only place all six names occur is this brief (`research/claude_architect/queue.json:80`). §6 gives **proposed** definitions: OSI Opportunity Share Index, TML Trailing Minutes Load, GTS Game-script Tilt Score, FDD Form Drift Divergence, DIM Depletion Impact Multiplier, STTR Stabilized True-Talent Rate. The names are my reading and need the owner's confirmation.
7. **Regime detection is three tiers:** a soft Bayesian online change-point predictive whose change hazard depends on pregame-known events (returns, trades, teammate absences); a CUSUM watchlist calibrated by run length; and rare hard flags controlled for false discovery rate with e-values. After a shift, the new-regime prior comes from the cause (ramp curve, depletion multiplier, role prior), not from a blank slate (§7).
8. **Leakage controls are a separate module with tests that must pass before any metric counts:** as-of joins on publication time, ET slate dates from timezone-aware starts, a feature allow-list, and a "future-poison" invariance test (§3).
9. **Three defects found while reading** (§1.4): a stale loop variable corrupts `player_norm` in `injury_official_events.csv` (210 players collapse to 21 keys); ESPN injury comments contain in-game and post-game text; several panel tables hold same-game realized columns next to features.
10. **Not verified:** no database was opened and no pickle was loaded; every prior marked [P] is unestimated; NFL, MLB and college injury sources are named from general knowledge, not from files in this repo (§12).

---

- **Author:** Claude (Chief Quant & Pre-Live Auditor), spec only, 2026-12-26 (PT). No production file was edited.
- **Method:** source and report review with line citations; schema-only reads of four derived parquet files and two derived CSVs; closed-form and seeded-simulation checks of the detection math (numpy/scipy, no repo data loaded for those). No database, recorder, service, trading API, secret or environment variable was touched.
- **Labels:** **[V]** verified in code, a report or a derived file in this repo; **[C]** computed in this session; **[H]** hypothesis or design proposal; **[P]** unverified prior.

## 0. Definitions and notation

- **Decision time `T`:** the moment a leg would be priced and placed. Backtests replay a fixed grid: tip − 24 h, − 6 h, − 75 min (the CoS-089 injury refresh, per `CLA-002_copula_correlation_spec.md:420`), − 15 min.
- **ET slate date:** date in America/New_York of (scheduled start − 6 hours), the CLA-002 definition (`CLA-002...md:26`). Freebuff studies use the plain ET date of `game_start_utc` (`gh021_injury_news_repricing_halflife.md:48`). The two differ only for starts between 00:00 and 05:59 ET; test P0-T2 lists every disagreement.
- **`available_ts`:** the earliest time a record could have been known to us. For official NBA editions it is the PDF header time plus a publication lag; for ESPN snapshots it is our capture time.
- **Point-in-time (PIT) state** of player *i* for game *g* at `T`: the last record with `available_ts ≤ T`.
- **Absence spell:** a maximal run of consecutive team games in which the player did not play. `a_tg` = its length in team games, `a_days` in days.
- **Return index `k`:** 1 for the first game played after a spell, 2 for the second game played, and so on. `tg_since_return` counts team games instead.
- **M × U × E:** a counting stat is modelled as playing time × opportunity per unit time × efficiency per opportunity. NBA: minutes × usage × points per used possession. NHL: TOI × shot attempts per 60 × conversion. NFL: snaps × touches per snap × yards per touch.
- **Baseline `B`:** the player's pre-spell level of a metric, from games strictly before the spell (§5.1).
- **Folds** (harness standard, `research/freebuff_runs/HARNESS_CONTRACT.md:82-84`): F1 train 2023-24 → test 2024-25; F2 train 2023-24..2024-25 → test 2025-26; F3 = 2026-27 to date, with Dec 2026 real asks as a secondary forward check.

## 1. What the repo's evidence already says

### 1.1 Prior studies and their design consequences [V]

All line numbers are in `research/freebuff_runs/MASTER_FINDINGS.md`.

| Study (lines) | What was tested | Result | Consequence here |
|---|---|---|---|
| FBQ-551 (4049-4054) | NBA first 1–3 games back after ≥5-game absence; star NO, bench YES | No edge. Star-return minutes −0.64 (CI −1.77 to +0.46), usage −0.003 | Short absences carry almost no ramp. Usage is unchanged |
| FBQ-576 (4204-4209) | Same, absence ≥10 team games | No edge. Star-return minutes **−4.56** (CI −5.23 to −3.87), usage +0.001. F3 real asks ROI −4.9% | The ramp is a minutes effect and depends on absence length. The close already prices it |
| FBQ-701 (5232-5237) | Return-to-play ramp, all player-games back after ≥3 missed team games | No edge. Mean minutes Games 1–8: 12.5, 14.9, 16.3, 17.8, 18.9, 19.5, 20.4, 21.0 vs 23.0 | The curve is smooth and long. The population mixes fringe players with injured regulars (§5.5) |
| FBQ-227 (1841-1846) | Multi-game confirmed-absence cascades vs close | No edge. "First-game-return stratum is thin (~210 rows/fold) and selected on playing" | Selection on playing must be modelled, not ignored |
| FBQ-014, FBQ-198, FBQ-345 (253-258, 1658-1663, 2748-2753) | Teammate-out redistribution | No edge. Shifts are real (NBA points +1.87, NFL receiving yards +8.01) and the close moves with them | Redistribution is a required model input and not an edge |
| GH-011 (1541-1546) | Late-scratch hazard on high-probability legs | No edge. Late-to-out legs hit 0.810 vs 0.901 overall | Listed players are a fragility class; a hard flip does not help |
| GH-021 (3626-3631) | Injury-news repricing half-life | No executable edge. Out news moves the YES price −3.5 pp within 15 minutes | Stale-quote capture after news is not available to a taker |
| FBQ-067 (580-585) | Bayesian online change-point on minutes and TOI, used as a hard gate | No edge. 84 NBA flags in all seasons, 0 NHL at posterior 0.5. "Online flags are sparse and noisy for injuries" | Do not gate on the posterior. Use the soft predictive, and inform the hazard with injury and lineup events |
| FBQ-092, FBQ-106 (699-704, 829-834) | Discrete hazard of role persistence inside a market-offset logit | **Calibration-only fix in NHL**: Brier −0.00059, CI below 0, negative in all three test seasons. Nothing in NBA | An event-informed hazard is the one regime idea with out-of-sample support |
| FBQ-043 (420-425) | Rolling, exponentially weighted, season-reset and CUSUM windows for calibration maps | No window beats expanding isotonic | Do not use regime logic on calibrators |
| FBQ-439, FBQ-486 (3351-3356, 3812-3817) | Schedule density, altitude, post-injury ramp, whistle sweeps (1,576 and 4,666 tests) | 0 Holm survivors | Schedule load is a covariate, not a signal |

Design consequence: the stated prior for every market-facing test in §8 is **no gain against the closing line** [H]. Adoption is judged on component accuracy and on tail calibration of our own probabilities in the affected strata.

### 1.2 Computed facts that set the design [C]

1. **Ramp half-life.** Deficits to the 23.0 baseline in the FBQ-701 series are 10.5, 8.1, 6.7, 5.2, 4.1, 3.5, 2.6, 2.0. A log-linear fit gives a ratio of 0.793 per game, half-life 2.99 games, time constant 4.31 games, maximum fit error 0.21 minutes. Share of the Game-1 deficit closed: 61% by Game 5, 81% by Game 8.
2. **Tail sensitivity.** For a scorer with mean 24 points at 34 minutes and SD 7.5 (negative binomial), with the mean scaled by minutes:

| Scenario | Mean | P(10+) | P(15+) | P(20+) |
|---|---|---|---|---|
| Baseline 34.0 min | 24.0 | 0.989 | 0.911 | 0.708 |
| −0.64 min (FBQ-551) | 23.5 | 0.988 | 0.902 | 0.688 |
| −4.56 min (FBQ-576) | 20.8 | 0.972 | 0.825 | 0.544 |
| Cap at 26 min | 18.4 | 0.944 | 0.720 | 0.394 |
| Cap at 22 min | 15.5 | 0.877 | 0.543 | 0.218 |

3. **CUSUM run lengths** on standardized residuals, reference value 0.5: threshold 4 gives an average run length of 168 games with no change (simulated 167.8 ± 3.7; Siegmund approximation 169) and detects a 1 SD shift in 8.4 games; threshold 5 gives 470 (476.5 ± 10.3; 469) and 10.4 games. A 2 SD shift is detected in 3.4 and 4.0 games.
4. **False alarms scale with streams.** 2,000 monitored streams at a run length of 465 produce 4.3 false alarms per slate; 300 streams produce 0.65.
5. **Hard-flag power.** With e-value flags at a 10% false discovery rate over 300 streams, a sustained 2 SD shift is flagged after about 7 games and a 1.5 SD shift after about 14. In simulation (10% of streams shifted 2 SD for the last 8 of 20 games) the realised false discovery proportion was 0.5% and power 0.79; with 12 shifted games, power 0.95.
6. **Sample size.** Detecting a 1.0-minute mean difference at SD 6 needs 566 player-games per arm unpaired; 0.64 minutes needs 1,380. FBQ-576 had 202 and 320 severe star-return legs per fold, which is why cell estimates must be pooled hierarchically.
7. **UTC slicing misdates most NBA games.** 7:00 PM EST is 00:00 UTC the next day, so every NBA game tipping at 7 PM ET or later in standard time has a UTC date one day ahead of its ET slate date.

### 1.3 What point-in-time injury data exists [V]

| Source | Coverage | Fields | Gap |
|---|---|---|---|
| `research/freebuff_runs/gh011_work/gh011_injury_snapshots.parquet` | NBA official editions, 884,284 rows, 2023-10-24 to 2026-12-16 | `report_utc, game_date, tip_utc, matchup, team, player, status, fetch_date, slot, url` (schema read this session) | **No reason column.** Slots fetched: 11:00–23:00 ET on game day plus 17:00 the day before (`gh011_fetch_snapshots.py:99-106`), hourly before 2025-12-22 and half-hourly after (`:33-39`) |
| `research/freebuff_runs/gh021_work/events.parquet` | 54,016 first-seen status events, 831 players, 503 ET dates (`gh021_injury_news_repricing_halflife.md:19-28`) | Transition class, `minutes_to_tip` (p10/p50/p90 = 60 / 1,470 / 1,620) | Inherits the missing reason |
| `research/availability/snapshots/<PT date>/nba_official/*.pdf(.txt)` | 16 dates from 2026-12-08 | Full text including reason, e.g. "Injury/Illness - Low Back Spasms" (`.../2026-12-25/nba_official/Injury-Report_2026-12-25_01_00PM.pdf.txt:5`) | Short history |
| `research/availability/snapshots/<PT date>/{nba,nhl,ncaab}_inj_<HHMM>PT.json` | ESPN injuries from 2026-12-08, capture time in the file name (`auto_pass.py:143-144`) | Status, team, ESPN item date, short comment (`auto_pass.py:103-115`) | Unofficial; comment text is unsafe (§1.4) |
| `research/freebuff_runs/injury_espn_events.csv`, `injury_official_events.csv` | 1,308 and 614 events, 2026-12-08 to 2026-12-17 and 2026-12-16 | Transitions with lead time to tip | `player_norm` is corrupt in the official file (§1.4) |
| `data/raw/nba_injury_pdf/` | Holds only `ARCHIVED_TO_DRIVE.md` | — | Raw PDFs are off-box |

No local point-in-time injury history was found for NHL, NFL, MLB, NCAAB or NCAAF before 2026-12-08. FBQ-345 says the same: "official/ESPN events start 2026-12-08" (line 2749).

### 1.4 Defects found while reading [V]

| # | File:line | Defect | Effect | Fix |
|---|---|---|---|---|
| D1 | `research/freebuff_runs/injury_parse_official.py:181`, `:200` | `'player_norm': pn` uses the loop variable left over from lines 159-162, so every event in an edition gets the last parsed player's name | In `injury_official_events.csv`, 210 distinct players map to 21 distinct `player_norm` values (first data row: "Jerome, Ty" → "richie saunders"). Any join on that column is wrong. `injury_lag_e3.py:424` recomputes the key from `player` and is unaffected; the other nine scripts that reference the file were not traced | Use `key[2]` |
| D2 | `research/availability/2026-12-25.md:8`, `:140` | ESPN short comments carry in-game and post-game facts ("won't return to Friday's game… He finished with three points") | A text feature from an ESPN snapshot captured after tip leaks the outcome | Gate ESPN text by capture time < tip; never parse it for same-game features |
| D3 | `research/availability/2026-12-25.md:38` | ESPN status read `Out` while the official report read Probable | ESPN status is not a substitute for the official state | Official governs; ESPN is a fallback with its own source flag (already the live rule, `auto_pass.py:445-453`) |
| D4 | `research/freebuff_runs/gh011_common.py:111-141` | The parser takes the token before the status as the player and never stores the tokens after it | The reason (injury type) is lost for the whole 2023–26 history | Phase 1 re-parse |
| D5 | `research/availability/auto_pass.py:368-372` | Edition rows are indexed by normalized name only | Two players with the same normalized name on different teams overwrite each other | Key on (team, name) |
| D6 | `fs_nba_base.parquet`, `fs_nhl_dataset.parquet` (schemas) | Same-game realized columns sit beside features: `min, pts, actual, min_actual, margin_actual, pace_game, t_blowout_game` and `y_*, cur_toi, cur_pp_toi` (meaning inferred from names, not verified) | Selecting features by pattern can pull in labels | Feature allow-list per table (§3.3 L7) |

## 2. Architecture

```
                 ┌──────────── Module P: point-in-time layer (§3) ────────────┐
 raw editions →  │ pit_injury_editions → pit_state(i,g,T) → absence spells    │
 box scores  →   │ time keys (ET slate, available_ts) · allow-lists · tests   │
                 └───────┬───────────────┬──────────────────┬─────────────────┘
                         │               │                  │
              Module D (§4)      Module R (§5)       Module C (§6)
              injury decay       return ramp k=1..5+  OSI TML GTS FDD DIM STTR
              active tag,        P(play), M, U, E     strictly-prior composites
              lingering kernel   hierarchical EB
                         │               │                  │
                         └───────┬───────┴──────────┬───────┘
                                 │                  │
                        Module S (§7): regime detection and prior adaptation
                        soft BOCPD predictive · CUSUM watchlist · e-BH flags
                                 │
                 per player-game: distribution of M, U, E + fragility flags
                                 │
        Blueprint Layer 1 inputs → Layer 2 simulation → Layer 3 certification by stratum
                                 └→ CLA-002 poison score (marginal fragility term)
```

Each module emits distributions, not point adjustments, because the blueprint requires parameter uncertainty to be sampled in the simulation (`research/MODEL_BLUEPRINT.md:22`). Nothing here places, sizes or selects bets.

## 3. Module P: point-in-time layer and leakage controls

### 3.1 Time keys

```
slate_date_et(start_utc) = (start_utc.tz_convert("America/New_York") − 6h).date()
available_ts(official NBA edition) = max(report_utc, first_capture_utc if captured live) + pub_lag
available_ts(ESPN snapshot)        = capture time parsed from the file name (PT → UTC via zoneinfo)
```

- `pub_lag` defaults to 10 minutes [P]; run sensitivities at 0 and 30. The header time is the edition's nominal time, and the legacy hourly URLs carry a header about 30 minutes after the label (`gh011_fetch_snapshots.py:39`).
- Dates are never obtained by slicing a UTC string. Ordering of "prior games" uses `start_utc`, not dates.
- The live watcher names snapshot folders by PT date (`auto_pass.py:21-25`) while official editions are named by ET date. Any loader must convert through timestamps, not folder names.

### 3.2 PIT injury state

```
pit_state(i, g, T) → {status, reason_raw, category, edition_ts, available_ts,
                      edition_age_min, source, report_due}
```

- `status ∈ {Out, Doubtful, Questionable, Probable, Available, NotListed, UnknownPreReport}`.
- `report_due` is true once the player's team has appeared for game *g* in any edition with `available_ts ≤ T`. Before that, an unlisted player is `UnknownPreReport`, not healthy.
- `edition_age_min = T − available_ts` of the newest edition overall. Above a per-sport limit (NBA 90 minutes on game day [P]) the state is `stale` and downstream consumers fail closed, in line with the standing order that a leg which cannot be injury-checked is never placed (`BLAINE_STANDING_ORDERS.md:201`).
- `category` and `reason_raw` are those of the edition in force at `T`. A later, more accurate diagnosis is never back-filled.

### 3.3 Leak catalogue

| # | Leak | Concrete scenario | Control | Test |
|---|---|---|---|---|
| L1 | UTC date slicing | Report keyed by ET `game_date` joined to a box score keyed by `utc[:10]`: Monday's game picks up Tuesday's report | `slate_date_et` only | P0-T2, lint P0-T5 |
| L2 | Report published after decision | The 5:30 PM ET edition used for a 4:00 PM ET decision | As-of join on `available_ts ≤ T` | P0-T3 future-poison |
| L3 | Diagnosis hindsight | "Knee soreness" at `T` later becomes "meniscus tear"; training uses the final label | Category as listed at `T` | P1-T4 |
| L4 | Post-game text | ESPN comment with the box line (D2) | No same-game text features; capture time < tip | P0-T3 |
| L5 | Selection on playing | Training set defined as "played ≥ 1 minute" in the return game | Rows defined by pregame state; two-part model (§5.3) | P2-T3 |
| L6 | Look-back from a future designation | "Games before the injury was listed" used as a feature | Prospective features only (§4.5) | P4-T2 negative control |
| L7 | Same-game columns | `min_actual`, `pace_game`, `cur_toi` used as inputs (D6) | Allow-list; anything named `actual`, `y_`, `cur_`, `_game` is denied unless whitelisted | P0-T4 |
| L8 | Full-sample hyperparameters | Shrinkage constants, ramp curves or z-score scales fit on all seasons | Everything fit with `fit_through < D`; artifacts stamped | P0-T6 |
| L9 | Season-level labels | End-of-season position, role or "starter" tags; season averages | Role from the prior 10 team games; season-to-date only | P0-T4 |
| L10 | Trade and roster hindsight | Current team from an athlete file applied to an old game | Team as of the game from box rows | P2-T1 |
| L11 | Closing-line features | Close used as an input to a T − 6 h prediction | Quotes with timestamp ≤ `T` as features; close only as a benchmark | Schema check |
| L12 | Unfinished games | A late West Coast game still in progress feeds "last game" features for an early decision | Features only from games with `final_ts < T` | P0-T3 |
| L13 | Known absence length during the absence | "Will miss 10 games" attached to game 2 of the spell | `a_tg` is used only at and after the return | P2-T2 |
| L14 | Format change | Edition cadence moved from hourly to half-hourly on 2025-12-22 | Lead-time features bucketed; era indicator | P1-T5 |
| L15 | Excluded dates | 2026-11-28 and 11-29 | Kept out of fits, as in `CLA-002...md:424` | Fit manifest |

### 3.4 Survivorship and selection

1. **Returners only.** Ramps are observed only for players who came back. That is the right conditioning for a pregame forecast of a player expected to play, provided rows are defined by pregame state and the play/no-play step is modelled.
2. **Lines exist only for players expected to play.** A panel built from closing props is conditional on the book keeping a line up. FBQ-551, FBQ-576 and FBQ-701 all report "DNP excluded = 0", so those panels cannot measure scratch risk. Scratch risk comes from PIT status joined to box participation.
3. **Composition.** "Missed ≥3 team games" includes two-way players, assignments and healthy scratches. Ramps are within-player ratios to a pre-spell baseline, restricted to rotation players by prior role, and split by absence cause.
4. **Baseline regression.** Players are often hurt after heavy-load or depressed stretches. The baseline is a 20-game exponentially weighted level shrunk to the season-to-date level, not the last few games, and it drops an exit game (last pre-spell game under 60% of baseline minutes).
5. **Censored ramps.** Sequences cut short by re-injury or season end stay in the fit for the games observed. Dropping them biases the curve upward. Report a sensitivity that imputes the censored games at the cell's 25th percentile.
6. **Conservative timestamps.** The historical table fetched a subset of slots, so recorded first-seen times are at or after true publication. That loses information and cannot leak.
7. **Roster survivorship.** Player universes are built from box rows as of each date, not from a current roster file.

### 3.5 Injury taxonomy [H]

One canonical record per listing: `body_region × nature × side × cause_class`.

| Field | Values |
|---|---|
| `cause_class` | injury, illness, management_rest, reconditioning, personal, suspension, assignment (G League, two-way, AHL, minors, practice squad), not_with_team, coach_decision, unknown |
| `body_region` | head, neck_back, shoulder, elbow_forearm, wrist_hand, core, hip_groin, thigh, knee, lower_leg_achilles, ankle, foot, general, undisclosed_upper, undisclosed_lower, none |
| `nature` | sprain, strain, contusion, soreness, spasm, fracture, tear, surgery, tendinopathy, concussion, illness, management, unknown |
| `side` | L, R, none |
| `category` (model cell) | 12 groups: head · back · upper_limb · core_hip · thigh_soft_tissue · knee · lower_leg · ankle_foot · illness · management_rest · surgery_longterm · other_unknown |

The parser is a fixed, ordered regular-expression table with unit fixtures taken from strings already on disk: "right elbow injury management", "left abdominal injury management", "right ACL repair/surgery", "left patellar tendon repair/surgery", "left thumb sprain", "illness", "personal reasons", "not with team" (`research/availability/2026-12-25.md:35-38`), "Low Back Spasms". NHL keeps `undisclosed_upper` and `undisclosed_lower` because teams disclose nothing finer.

### 3.6 Sources and coverage by sport

| Sport | PIT status source | Injury type | History | Treatment |
|---|---|---|---|---|
| NBA | Official report editions | Reason text after re-parse | 2023-24 on, once Phase 1 runs | Full model |
| NHL | ESPN snapshots; team announcements | Upper / lower / illness | From 2026-12-08 | Absence and ramp from box participation for all seasons; type-specific cells start at priors |
| NFL | Practice reports and game statuses, inactives 90 minutes before kickoff [P] | Body part [P] | Not found locally (`data/raw/nfl_v2/` holds snap counts only) | Phase 1b acquires a timestamped source; until then absence-length ramps from snap counts |
| MLB | Injured-list transactions, rehab assignments [P] | Body part [P] | None locally; season not started | Spec only; pitch-count ramp for starters is the natural target |
| NCAAB, NCAAF | ESPN snapshots; conference availability reports [P] | Sparse | From 2026-12-08 | Sport-level priors with doubled variance; fail closed |

## 4. Module D: pre-existing injury decay

### 4.1 Three clocks

| Clock | Meaning | Knowable at `T`? | Use |
|---|---|---|---|
| Active | A designation is in force at `T` and the player is expected to play (Probable, Questionable, Available with a reason) | Yes | Feature |
| Lingering | A designation cleared *d* days ago | Yes | Feature with a decay kernel |
| Pre-designation | The games before a designation first appears | **No** | Descriptive event study only; prospective proxy in §4.5 |

### 4.2 Features (all as of `T`)

| Feature | Definition |
|---|---|
| `act_c` | 1 if `pit_state.category = c` and status ∈ {Probable, Questionable, Available} |
| `act_status` | The status itself, ordinal |
| `lin_c` | `exp(−d_c / λ_{s,c})`, with `d_c` days since the last listing in category *c* cleared; 0 if never |
| `rec_c` | Number of distinct listing spells in category *c* in the prior 365 days |
| `LIB` | Latent injury burden, §4.5 |
| `first_seen_lead_min` | Minutes from the first listing for this game to tip, bucketed |
| `status_path` | Last transition class: upgrade, downgrade, new, unchanged |
| Controls | Rest days, back-to-back, TML, age, role, home/away |

### 4.3 Model form

For metric family *m* ∈ {M, U, E} and sport *s*, the target is the residual of the realized value against the base projection that does not know injury state:

```
r_m(i,g) = y_m(i,g) − ŷ_m^base(i,g)          # log scale for M and U; logit or log for E

r_m = Σ_c [ β_act[s,c,m]·act_c + β_lin[s,c,m]·lin_c + β_rec[s,c,m]·min(rec_c, 3) ]
      + β_stat[s,m]·act_status + γ[s,m]·controls + u_i + ε
```

Partial pooling, fit in-fold:

```
β[s,c,m]      ~ Normal(β[s,region(c),m], τ1²)
β[s,region,m] ~ Normal(β[s,m], τ2²)
β[s,m]        ~ Normal(0, τ0²)
u_i           ~ Normal(0, σ_u²)
```

- Version 1 is ridge regression with group penalties set by method of moments (numpy only). Version 2 is a mixed model. Both must agree in sign and within 30% in magnitude on cells with n ≥ 200, or the cell reverts to its parent.
- `λ_{s,c}` is chosen in-fold from {3, 7, 14, 30, 60, 120} days by out-of-fold residual error, one value per category group, shrunk to the sport median when the cell has fewer than 300 lingering player-games.
- Dispersion: the same design is fit to squared standardized residuals, so an active tag can widen the distribution without moving the mean.

### 4.4 Priors

All `β` are centred on **zero**. Initial scale [P]: 95% prior interval of ±5% of baseline for M and U, ±3% for E. Sign expectations are hypotheses to test, not priors [H]:

| Category | Expected direction |
|---|---|
| ankle_foot, knee, lower_leg | Minutes down; drives, rebounds, skating or route volume down |
| upper_limb on the shooting or throwing side | Efficiency down, volume flat |
| back, core_hip | Minutes variance and early-exit risk up |
| illness | One-game dip in minutes and efficiency, `λ` about 3 days |
| management_rest | Play probability down on back-to-backs; no effect when playing |
| reconditioning | Treated as an explicit ramp tag and passed to Module R |

### 4.5 Prospective latent-injury burden [H]

The brief asks for decay "before an injury designation". An event study aligned on the future designation date is valid as description and is run once for diagnosis. It is not a feature. The prospective substitute uses only published history:

```
LIB(i,T) = Σ_{listing spells e with available_ts ≤ T}  sev(status_e) · w_c(e) · exp(−Δdays_e / λ_{s,c(e)})

sev: Out 1.00, Doubtful 0.80, Questionable 0.50, Probable 0.25, Available-with-reason 0.15   [P]
```

Auxiliary prospective signals, each computed from games strictly before `T`: an in-game early exit in the last game (minutes under 60% of baseline with no blowout), FDD on volume below −1.5, TML above its 90th percentile, and a same-category recurrence. Their coefficients are fit in the §4.3 regression.

Negative control (test P4-T2): LIB at `T` must not predict residuals of games played before the earliest `available_ts` it contains.

### 4.6 Outputs

Per player-game and metric family: mean shift, variance multiplier, and the contributing cells with their shrinkage weights, so a reader can see whether an adjustment came from the player's cell or from the sport prior.

## 5. Module R: Games 1–5 return ramps

### 5.1 Spells, baselines and indices

- A spell is built from box participation. Its cause comes from the PIT status at each missed game's tip. Where no PIT record exists (most history outside the NBA), cause is `unknown` and only absence length is used.
- Absence buckets: NBA and NHL 1–2, 3–5, 6–9, 10–24, 25+ team games; NFL 1, 2–3, 4–8, 9+ games; MLB by injured-list length [P].
- Baseline `B_m`: exponentially weighted mean of the last 20 pre-spell games (half-life 10), shrunk to the season-to-date mean with 5 pseudo-games, excluding the exit game.
- A row exists for every game in which the player's pregame state at `T` says he may play (status not Out), for `k = 1..8`. Games 1–5 are the reported window; 6–8 are fit so the curve's tail is estimated and not assumed.
- Ramp-complete flag: two consecutive past games at or above 95% of `B_M`. After that the row leaves the ramp population.

### 5.2 Targets

| Sport | M | U | E |
|---|---|---|---|
| NBA | Minutes | (FGA + 0.44·FTA + TOV) per minute; OSI | Points per used possession; STTR components |
| NHL | TOI; power-play TOI share | Shot attempts per 60; OSI | Shots on goal per attempt; shooting % via STTR |
| NFL | Snap share | Targets and carries per snap; OSI | Yards per target, per carry |
| MLB | Pitch count (starters); plate appearances | Lineup slot | Velocity, strikeout and walk rates [P] |

### 5.3 Model

**Step 1, play probability.**

```
logit P(play | T) = a_s + a_status[S_T] + a_ret·1[k≤5]·exp(−(k−1)/τ_p)
                    + a_b2b·B2B + a_c[category] + a_load·TML + a_lead[first_seen_lead bucket]
```

`a_c` is partially pooled as in §4.3. This step produces the scratch probability that prop panels cannot (§3.4).

**Step 2, level given play.** With cell θ = (sport, position group, category, absence bucket):

```
log(Y_m / B_m) = −A_m[θ]·exp(−(k−1)/τ_m[θ]) + γ·controls + u_i + ε
ε ~ Student-t(ν=5, scale σ_{s,m}·sqrt(v_m[θ](k))),    v(k) = 1 + V[θ]·exp(−(k−1)/τ_v)
```

**Step 3, hierarchy.** Empirical-Bayes nested shrinkage, estimated separately for each `k`, then smoothed:

```
chain:  (s) ← (s, a) ← (s, a, c) ← (s, a, c, pos)
δ̂_child,k = w·ȳ_child,k + (1 − w)·δ̂_parent,k,     w = n / (n + κ_level)
κ_level   = σ²_within / τ²_level,   τ̂²_level = max(0, Var(ȳ_children) − mean(σ²_within / n_children))
(A, τ)[θ] = weighted least-squares fit of −A·exp(−(k−1)/τ) to δ̂_θ,1..8, weights n_θ,k
```

Absence length sits above injury type in the chain because the repo's evidence is about length (FBQ-551 vs FBQ-576) and type history is missing. Reorder once Phase 1 shows type explains more variance.

A player's own earlier ramps enter as a deviation shrunk with 3 pseudo-spells [P].

**Step 4, restriction mixture (version 2).** With probability `w_θ(k)` minutes come from a capped component `min(M*, cap)`, `cap ~ Normal(c_θ·B_M, s²)`, fit by EM. This captures the truncated upper tail that a mean shift misses and matters more for overs than for unders. Version 1 uses the variance multiplier only. Promote version 2 only if it improves the 0.9-quantile pinball loss in both folds.

### 5.4 Initial priors [P unless marked]

| Quantity | NBA | NHL | NFL | College |
|---|---|---|---|---|
| `A_M` by absence bucket | 0.00, 0.02, 0.04, **0.18**, 0.25 | 0.00, 0.02, 0.04, 0.08, 0.12 | 0.05, 0.12, 0.20, 0.25 | Parent sport, variance ×2 |
| `τ_M` (games) | 4.3 [C, from the FBQ-701 series] | 2 | 1.5 | Parent sport |
| `A_U` | 0, SD 0.02 [V: usage delta −0.003 and +0.001] | 0 | 0 | 0 |
| `A_E` | 0.02, SD 0.03 | 0.02 | 0.03 | Parent sport |
| `V` (variance inflation at k = 1) | 0.5 | 0.3 | 0.5 | 1.0 |

The NBA 10–24 bucket is anchored to FBQ-576: `A = 0.18` and `τ = 4.3` give a Games 1–3 mean log deficit of 0.145, which is 13.5% of baseline [C]. The measured −4.56 minutes is 13.8% of a 33-minute star baseline; the 33 is my assumption, since the study reports the delta and not the base. Every value is replaced by its in-fold estimate as soon as the cell has data; the table only defines behaviour on day one and in empty cells.

### 5.5 Survivorship handling specific to ramps

- The FBQ-701 series (12.5 → 21.0 against 23.0) compares returning player-games with all player-games. It is a replication target for the builder (test P2-T4) and not an effect size. The model uses within-player ratios.
- The play step and the level step are fit on the same row definition, so their product is the unconditional distribution.
- Settlement of a scratched player's leg differs by venue. CLA-002 treats Kalshi as a loss (`CLA-002...md:423`); GH-021 describes a scalar settle near the ask (line 3629). The consumer takes `dnp_settle ∈ {loss, void, scalar}` per market from the rulebook. This spec does not resolve it.

### 5.6 Outputs

`ramp_k, P_play, mean and scale multipliers for M, U, E, cell path, shrinkage weights, ramp_complete`, plus the fragility flag `return_window = (k ≤ 5 and not ramp_complete)`.

## 6. Module C: composite stats OSI, TML, GTS, FDD, DIM, STTR

### 6.0 Search result and naming

Searched `research/` and `docs/` with ripgrep for each acronym as a whole word (markdown, Python, text, JSON, YAML), and for phrase forms. Result [V]:

- `docs/`: zero matches.
- `research/`: all six appear together only in `research/claude_architect/queue.json:80`, the text of this brief. Other hits are unrelated strings: "GTS" in a GitHub listing (`research/discovery/github_scout/2026-12-21.md:151`), "DIM" and "TML" inside Kalshi and feed JSON payloads, a city-name file, and vendored library metadata.
- The owner's directive that may be the origin asks for new stats without naming any: "maybe make new stats as you see fit… Be very creative and intuitive" (`BLAINE_STANDING_ORDERS.md:474`).

**Everything in §6.1–6.6 is PROPOSED.** The expansions are chosen so that the six stats cover the M × U × E decomposition and the regime layer without overlap. If the owner meant different stats, the formulas stand on their own and only the names need remapping.

Common rules: every input is from games with `final_ts < T`; every normalizing constant is fit in-fold; every stat carries `n_eff` and a cold-start flag; each has a hand-computed fixture test.

| Stat | Component | One-line meaning |
|---|---|---|
| OSI | U | Share of the team's scoring opportunities the player takes |
| TML | M, play probability | Recent workload against the player's own chronic workload |
| GTS | M, U | Expected opportunity tilt from the pregame game script |
| FDD | Regime | How far recent results sit from what the model predicted |
| DIM | U, M | Opportunity multiplier from the teammates who are out at `T` |
| STTR | E | Regressed efficiency: the player's rate after stabilization |

### 6.1 OSI — Opportunity Share Index (proposed)

```
NBA:  o(i,g) = FGA + 0.44·FTA + TOV
      osi_raw = o(i,g)·(TeamMin/5) / ( Min(i,g)·Σ_team o )          # usage rate
NHL:  osi_raw = iCF(i,g) / Σ_team iCF                               # share of team shot attempts
NFL:  osi_raw = (carries + ω·targets) / (team_carries + ω·team_targets)
      ω = league mean yards per target ÷ yards per carry, fit in-fold
MLB:  osi_raw = E[PA | lineup slot] / (team PA / 9)                 [P]

OSI(i,T) = 100 · [ (Σ_g w_g·osi_raw + κ·π_role) / (Σ_g w_g + κ) ] / π_role
w_g = 0.5^(games_ago / H),  H = 10 NBA, 12 NHL, 4 NFL [P];  κ = 5 games [P]
```

`π_role` is the in-fold mean for the player's sport, position group and role tier. 100 is average for the role. Inputs: box rows; `icf` and `on_cf` exist in `fs_nhl_dataset.parquet`, `target_share` and `wopr` in `fs_nfl_dataset.parquet` (schemas read; past-game values only). Use: the U baseline; multiplied by DIM.

### 6.2 TML — Trailing Minutes Load (proposed)

```
L(i,d) = playing-time load on ET slate date d (minutes, TOI, snaps, pitches); 0 on off days
acute   = Σ_{d = T−7 .. T−1} L
chronic = (7/21) · Σ_{d = T−28 .. T−8} L          # uncoupled: excludes the acute week
TML(i,T) = acute / chronic
```

Undefined, with `tml_cold = 1`, when `chronic` is under 25% of the player's season-to-date weekly load; that state is itself the return-from-absence case. The uncoupled form avoids the built-in correlation of the standard acute-to-chronic ratio. Use: covariate in play probability and in §4.5. It is a load descriptor, not an injury predictor; FBQ-439 found no signal in schedule density against the market.

### 6.3 GTS — Game-script Tilt Score (proposed)

```
states z ∈ {big win, win, close, loss, big loss},  cut points at ±b1_s, ±b2_s (NBA 8 and 18 points [P])
P(z | T) from margin ~ Normal(−spread_T, σ_s²),   σ_NBA = 11.5 (blueprint :17), σ_NFL = 13.5 [P]
ρ(i,z)  = shrunk ratio of the player's opportunity (minutes × usage, or NFL touches) in past games
          that ended in state z to his past close games; κ = 10 games toward the role-level ratio
GTS(i,g) = Σ_z P(z | T) · log ρ(i,z)
GTS_var  = Σ_z P(z | T) · (log ρ(i,z) − GTS)²
```

Past games are classified by their final margins, which are history at `T`. The current game contributes only its pregame spread and total, taken from quotes time-stamped before `T`. Use: `exp(GTS)` multiplies projected opportunity; `GTS_var` feeds the blowout feedback the blueprint asks for. FBQ-088 and FBQ-108 found no edge in blowout regimes, so this is an input only.

### 6.4 FDD — Form Drift Divergence (proposed)

```
z(i,t) = standardized one-step-ahead residual of metric m (randomized PIT for counts, §7.1)
FDD_L(i,T; m) = (1/√L) · Σ_{j=1..L} z(i, t−j)            L ∈ {5, 10}
```

Under a correct model FDD is approximately standard normal. Report it separately for volume (`FDD_vol`: minutes, OSI) and efficiency (`FDD_eff`), because the two call for opposite actions: a volume drift tends to persist, an efficiency drift tends to regress. Use: the first-tier screen in §7.2 and a feature in §4.5.

### 6.5 DIM — Depletion Impact Multiplier (proposed)

```
p_out(j,T)  = P(teammate j does not play | PIT status, lead time), fit in-fold from status → played
vac(j)      = p_out(j,T) · m̄_j · OSI_j                    # expected vacated opportunity-minutes
r(i←j)      = m̄_i·OSI_i·a(pos_i, pos_j) / Σ_{active l} m̄_l·OSI_l·a(pos_l, pos_j)
DIM(i,g)    = clip( 1 + η_s · Σ_j vac(j)·r(i←j) / (m̄_i·OSI_i),  0.80, 1.60 )
```

`a` is a positional adjacency kernel (same 1.0, adjacent 0.6, other 0.3 [P], fit in-fold). `η_s` is the fraction of vacated opportunity absorbed by incumbents. A player-pair deviation from with/without splits is added with 15 pseudo-games of shrinkage. A returning star gives teammates a DIM below their recent level; that unwinding follows the star's ramp curve. Initial `p_out` values before fitting [P]: Out 1.00, Doubtful 0.90, Questionable 0.50, Probable 0.10, Available 0.03. Use: mean shift in U and M for decisions made before the close. Not to be retested as an edge against the close (§8.6).

### 6.6 STTR — Stabilized True-Talent Rate (proposed)

```
Binomial rates (3P%, FT%, shooting %, catch rate, K%):
  STTR = (s_w + κ_m·π_0) / (n_w + κ_m)
  s_w, n_w = successes and trials from prior games, weighted 0.999^days
  π_0  = in-fold mean for sport, position and role (prior season, age-adjusted where available)
  κ_m  = n̄·(1 − r)/r, with r the split-half reliability at n̄ trials in the training seasons
  sd   = sqrt( STTR·(1 − STTR) / (n_w + κ_m + 1) )

Continuous per-opportunity rates (yards per target, points per shot):
  STTR = (n_w·x̄_w/σ² + μ_0/τ²) / (n_w/σ² + 1/τ²)

Luck gap:  LG = recent raw rate (last L trials) − STTR
```

Use: the E baseline; `sd` is the parameter uncertainty sampled in simulation; `LG` is the expected regression and the denominator for efficiency-family FDD. `κ_m` is estimated, never asserted: no stabilization constant is quoted here.

### 6.7 Composition

```
M̂ = B_M · exp( ramp_M + decay_M + GTS + regime_M ) · P_play-conditional
Û = (OSI/100)·π_role · DIM · exp( ramp_U + decay_U + regime_U )
Ê = STTR · exp( ramp_E + decay_E )
stat mean = M̂ · Û · Ê,   with each factor sampled from its posterior in the simulation
```

## 7. Module S: regime-shift detection and prior adaptation

### 7.1 Streams and residuals

A stream is (entity, metric): players × {minutes or TOI or snap share, OSI, attempt rate, efficiency}; teams × {pace, offensive and defensive efficiency, shot mix}. Each game yields a one-step-ahead standardized residual from the model state frozen before that game:

```
continuous:  z = (x − μ_pred) / σ_pred, winsorized at ±3
counts:      u ~ Uniform( F(x−1), F(x) ) with a fixed seed,  z = Φ⁻¹(u)      # randomized PIT
```

Families: **volume** (M, U) and **efficiency** (E). They get different hazards and different adaptation rules.

### 7.2 Three tiers

| Tier | Method | Controls | Action | How it is validated |
|---|---|---|---|---|
| A, soft, always on | Bayesian online change-point predictive with event-dependent hazard (§7.3) | None needed | Re-weights history in every forecast | Proper scores, walk-forward |
| B, watchlist | Two-sided CUSUM, `k = 0.5`, `h = 5`; FDD screen | Average run length ≈ 470 games [C] | Variance inflation ×1.25 [P] for 5 games; listed in the daily availability note | Run length on shuffled residuals |
| C, hard flag | e-values with the e-BH procedure at α = 0.10 across the slate's candidate streams (§7.4) | False discovery rate | Eligibility: the leg cannot sit in a certified 97%+ bucket until 5 post-flag games; post-flag data may be used at full weight | Simulated and placebo false discovery |

```
CUSUM:  C⁺_t = max(0, C⁺_{t−1} + z_t − k),  C⁻_t = max(0, C⁻_{t−1} − z_t − k);  alarm if either > h
```

`h` is re-calibrated per sport and family on training folds by shuffling residual order within player-season, which removes real shifts and keeps the marginal distribution. FBQ-067's result (84 flags in three seasons) is why Tier A carries the adaptation and Tiers B and C are deliberately rare.

### 7.3 Change-point predictive with event-dependent hazard

Run length `r_t` = games since the last change. Standard recursion, with the hazard a function of pregame-known events:

```
H_t = σ( a_{s,fam} + b·c_t )
c_t (known before game t): return with k = 1 and absence bucket; team change; head-coach change;
     |Δ log DIM| ≥ 0.10 since the last game; confirmed starter change; first game of a season; layoff ≥ 10 days

growth:        P(r_t = r+1, x_1:t) = P(r_{t−1} = r, x_1:t−1) · π(x_t | r) · (1 − H_t)
change:        P(r_t = 0,   x_1:t) = Σ_r P(r_{t−1} = r, x_1:t−1) · π0_type(x_t) · H_t
forecast:      p(x_{t+1} | D_t, c_{t+1}) = H_{t+1}·π0_type(x_{t+1})
                                          + (1 − H_{t+1})·Σ_r P(r_t = r | D_t)·π(x_{t+1} | r, D_t)
```

- Segment model: normal with normal-inverse-gamma prior on residual-scale data (Student-t predictive); gamma-Poisson with exposure for counts; beta-binomial for rates. Within a segment, sufficient statistics are discounted by 0.98 per game to allow slow drift.
- Because `c_{t+1}` is known before the game, the forecast shifts weight to the new-regime prior **before** any post-change observation. This is what connects the ramp model to regime detection: at a return, `π0_type` is the ramp distribution.
- Base hazards: NBA minutes 0.02; NHL TOI 0.002–0.005; NHL power-play TOI 0.002 [V, tuned in FBQ-067, line 582]. Efficiency streams 0.002 [P]. Event coefficients are fit as a logistic hazard in-fold, following FBQ-092. Starting multipliers [P]: return after ≥10 games 0.50; trade 0.80; coach change 0.30; DIM jump 0.40; new season 0.25.
- Run lengths are truncated at 150 and pruned below 1e-6 mass.

### 7.4 Multiple-testing control for hard flags

Per stream, an e-value that is valid whenever the model's one-step predictive is calibrated:

```
LR_δ(z) = ½·exp(δz − δ²/2) + ½·exp(−δz − δ²/2)
e_L     = Π_{j=1..L} mean_{δ ∈ {0.5, 1, 1.5, 2}} LR_δ(z_{t−j+1})
e       = mean_{L ∈ {3, 5, 10, 20}} e_L

e-BH over m streams at level α:  sort e descending;  k* = max{ k : e_(k) ≥ m / (α·k) };  flag the top k*
```

- e-BH controls the false discovery rate at α under any dependence between streams, which matters because teammates' residuals are correlated. It stays valid when the test is repeated every slate.
- `m` is the set of streams for players in that slate's candidate leg pool, fixed before the e-values are computed. That keeps `m` near 100–300 and the single-flag threshold near 1,000–3,000 [C].
- Null calibration: on training folds with shuffled residuals the mean e-value must be ≤ 1.05. If it is higher, inflate `σ_pred` for that sport and family until it is not. In simulation the null mean was 1.001 [C].
- The guarantee is per slate, not cumulative over time.
- Study-level multiplicity (variants tried) is separate and goes through `frozen_evaluator.py` with Benjamini-Hochberg, as the harness requires.

### 7.5 Adapting priors after a shift

| Cause known at `T` | New-regime prior mean | Prior strength | Old data |
|---|---|---|---|
| Return from absence | `B·exp(−A_θ·e^{−(k−1)/τ_θ})` from Module R | `min(n_eff of the ramp cell, 5)` pseudo-games | Pre-spell baseline retained as `B`; ramp decays back to it |
| Teammate out or back | `B·DIM` | 3 | Kept; DIM is multiplicative |
| Trade or new team | Blend of own baseline and the role vacated at the new team (DIM logic) | 2 | Efficiency kept; volume down-weighted |
| Coach or scheme change (team streams) | League mean for the new coach's prior teams if known, else team baseline | 3 | Down-weighted by run-length posterior |
| Unexplained | `B + ρ_fam·(recent L-game mean − B)` | 2 | Weight of the game *j* back = `P(r_t ≥ j | D_t)` |

- `ρ_fam` is the persistence coefficient, fit in-fold by regressing the next-10-game mean on the pre- and post-shift levels at past detections. Starting values [P]: volume 0.8, efficiency 0.2.
- **Two-key rule for efficiency:** an efficiency stream is not adapted upward unless a volume or role shift, or a cause in `c_t`, accompanies it. Otherwise it shrinks to STTR.
- **Cap:** regime logic alone may move a projected mean by at most 25% in log terms per slate unless Tier C has flagged the stream.
- **Uncertainty:** the simulation draws the level from the run-length mixture, so a recent change widens the tails automatically. This is the mechanism that keeps a post-shift leg out of the 97%+ bucket.

### 7.6 Progression and regression

| Pattern | Model | Stat that carries it |
|---|---|---|
| Slow progression or decline (development, aging) | In-segment discount 0.98; age-curve prior on `π_0` | STTR prior mean; OSI |
| Abrupt role change | Change-point with event hazard | Tier A; FDD_vol |
| Transient hot or cold stretch | Shrinkage to stabilized rate | STTR, luck gap, FDD_eff |
| Team-level shift | Same machinery on team streams; rating process variance scaled by `1 + ψ·P(r_t ≤ 3)` | Team ratings in Layer 1 |

## 8. Validation protocol

### 8.1 Splits and time rules

1. Folds F1, F2, F3 as in §0. Hyperparameters (shrinkage constants, kernels, ramp curves, hazard coefficients, thresholds) are frozen at each fold boundary. States (baselines, weighted sums, run-length posteriors) update online through the test season from past games only.
2. Unit of time is the ET slate date; a game group never straddles train and test (`frozen_evaluator.py` enforces this, `HARNESS_CONTRACT.md` §6).
3. Each metric is reported per decision-grid point (§0), because injury information improves sharply toward tip.
4. 2026-11-28 and 11-29 stay out of fits.
5. A pre-registration file is committed before any test-fold scoring; one look at each test fold.

### 8.2 Leak tests (run first; a failure voids every metric)

| Test | Procedure | Pass |
|---|---|---|
| Future-poison | Replace every record with `available_ts > T` or `final_ts ≥ T` by garbage; recompute features at `T` | Identical to 1e-12 |
| Shift | Recompute at `T − 24 h`; compare with a rebuild from a data set truncated at `T − 24 h` | Identical |
| Placebo returns | Give healthy rotation players fake spells of the same length distribution | Ramp `A` within ±0.01 of 0 |
| Negative control | Regress pre-information residuals on LIB (§4.5) | Coefficient CI covers 0 |
| Allow-list | Scan feature matrices for denied name patterns and for any column with correlation > 0.98 to a label | None |
| Date lint | Search new modules for `[:10]` on timestamps and naive `datetime.utcnow().date()` | None |

### 8.3 Arms

| Arm | Content |
|---|---|
| B0 | Current exponentially weighted projection, no injury or regime logic |
| B1 | B0 + flat "return game" and "listed" dummies |
| B2 | B0 + FBQ-092 additive survival hazard (the existing calibration fix) |
| R | B0 + Module R |
| D | B0 + Module D |
| S | B0 + Module S, Tier A only |
| Full | R + D + S + composites |

### 8.4 Metrics

- **Component level** (primary for adoption): minutes CRPS and pinball loss at the 0.1, 0.5, 0.9 quantiles; PIT histogram by `k` and cell; Brier score of `P_play`; log score of U and E. Strata: return window `k = 1..5`; active designation; first 10 games after a Tier A change mass above 0.5; everything else (must not get worse).
- **Probability level:** Brier, log-loss and tail reliability (p ≥ 0.80) of leg probabilities in the same strata, with and without each module.
- **Market benchmark:** the same legs against the vig-free quote at `T` and against the close. Reported, not gated for adoption.
- **Detection:** median delay on labelled events (returns after ≥10 games, trades, coach changes); alarms per 1,000 stream-games on shuffled residuals; realised false discovery proportion on placebo streams.
- **Inference:** paired bootstrap clustered by game and by ET date, B = 2,000; Benjamini-Hochberg over every registered variant.

### 8.5 Gates

| Gate | Requirement |
|---|---|
| G0 leak | All of §8.2 |
| G1 component | Module arm beats B1 on minutes CRPS in its stratum, both clustered CI upper bounds below 0, in F1 **and** F2; no degradation outside the stratum beyond +0.2% |
| G2 play probability | `P_play` Brier below the status-frequency baseline in F1 and F2; reliability slope in [0.9, 1.1] |
| G3 tail calibration | In the affected strata, reliability gap for p ≥ 0.80 shrinks and the Wilson lower bound for each bucket is within 2 points of claimed p (blueprint rule, `MODEL_BLUEPRINT.md:26`) |
| G4 regime | Tier A log score beats B0 and is not worse than B2 in F1 and F2; Tier B run length within 15% of target; Tier C placebo false discovery ≤ 10% |
| G5 composites | Each stat: fixture test passes; adds to component log score when dropped in (leave-one-out) or is marked "descriptive only" |
| G6 edge claim (optional, separate) | Only with real asks, exact fees, ≥ 15 ET dates, and the three CoS-064 guardrails (`research/freebuff_runs/CHECKLIST.md:7`) |

Status path on passing G0–G5: `UNWIRED → SHADOW_PAPER` through the closed-loop ledger. Live wiring is a separate owner-approved change.

### 8.6 Do not retest

Star NO or bench YES in return games against the close; teammate-out redistribution against the close; a hard change-point gate at a posterior threshold; rolling or CUSUM windows for calibration maps; taker capture after injury news; a hazard flip for late scratches; schedule-density sweeps. All are logged negatives (§1.1).

### 8.7 Power

Return-window rows are scarce per cell: about 200–320 severe star-return legs per fold. Pooled over all rotation players and absence buckets the population is in the thousands, which supports the sport and absence-length levels of the hierarchy; injury-type and position cells will mostly sit near their parents until more history accrues. Expect G1 to be decidable for NBA minutes and NHL TOI, and undecidable for efficiency effects.

## 9. Data inputs (names only; no database is to be opened)

Existence by directory listing or schema read; contents as described by the cited code and reports.

| Artifact | Described content | Use |
|---|---|---|
| `research/freebuff_runs/gh011_work/gh011_injury_snapshots.parquet` | Official NBA editions, status only | PIT status history; reconciliation target |
| `research/freebuff_runs/gh011_fetch_snapshots.py`, `gh011_common.py` | Public-PDF fetcher and parser | Base for the Phase 1 re-parse |
| `research/availability/snapshots/**` | Live-era PDFs with text, ESPN snapshots, scoreboards | Reason fixtures; NHL and NCAAB status from 2026-12-08 |
| `data/nba_factors/player_features.pkl`, `team_games.pkl`; `data/raw/nba_v2/box/*.json`, `data/raw/nba_box/*.json` | NBA player-game and team-game history (paths from `research/freebuff_runs/fbq576_env_nba_severe_absence_10g_coach_ramp_usage_retention.py:103-106`) | Spells, baselines, composites |
| `data/raw/nhl_box/*.json`; `research/freebuff_runs/fs_nhl_dataset.parquet` | NHL player-games with TOI, power-play share, shot attempts | Same, NHL |
| `data/raw/nfl_v2/snap_counts_*.csv`; `data/raw/nfl_week_*.csv`; `research/freebuff_runs/fs_nfl_dataset.parquet` | NFL snaps, weekly stats, shares | Same, NFL |
| `research/freebuff_runs/fs_nba_base.parquet`, `fs_parlay_legs.parquet` | Leg panels with vig-free fair, line, outcome | Probability-level scoring |
| `research/model_continuous/quote_time_log/log/snap_*.parquet`; `research/forward_tracker/results.jsonl` | Timestamped Kalshi quotes from 2026-12-03 and results | F3 |
| `data/raw/lineups/{rotowire,dailyfaceoff}` | Lineup captures (listing only) | Starter-change events for `c_t`; contents not inspected |

Gaps: NBA reason text before 2026-12-08; any PIT injury history for NHL, NFL, MLB and college; coach identifiers (FBQ-576 notes none exist locally); the paid matchup feeds' local paths were not located.

## 10. Interfaces [H]

New package under `research/injury_regime/` (research code, not production).

```python
# pit/timekeys.py
def slate_date_et(start_utc) -> date
def available_ts(record, source, pub_lag_min=10) -> Timestamp

# pit/state.py
def pit_state(player_key, game_id, T) -> PitState           # §3.2
def absence_spells(box_rows, pit_editions) -> DataFrame     # spell_id, a_tg, a_days, cause, category
def return_index(player_key, game_id, T) -> ReturnIdx       # k, tg_since_return, ramp_complete

# pit/taxonomy.py
def parse_reason(reason_raw, sport) -> InjuryTag            # body_region, nature, side, cause_class, category

# decay/model.py
def fit_decay(rows, fit_through) -> DecayArtifact
def decay_adjust(player_key, game_id, T, artifact) -> dict  # mean shift, variance multiplier per family

# ramp/model.py
def fit_ramp(rows, fit_through) -> RampArtifact             # A, tau, V per cell with parents and kappas
def ramp_predict(player_key, game_id, T, artifact) -> dict  # P_play, multipliers, cell path

# composites/{osi,tml,gts,fdd,dim,sttr}.py
def compute(player_key, game_id, T, ctx) -> CompositeValue  # value, n_eff, cold_start, inputs_hash

# regime/{cusum,bocpd,ebh}.py
def update(stream_state, z, events) -> StreamState
def predictive(stream_state, events_next, new_regime_prior) -> Mixture
def slate_flags(e_values: dict, alpha=0.10) -> set

# eval/leak_tests.py, eval/score.py
def future_poison(feature_fn, T) -> bool
def score_arm(preds, arm, fold) -> dict                     # wraps frozen_evaluator
```

Every artifact carries `fit_through`, `fold`, `code_sha`, `inputs_sha` and `n` per cell. Every feature row carries `T` and the `available_ts` of the newest record it used.

## 11. Implementation plan with acceptance tests

Each phase is one queue brief with the five required sections (`validate_queue_brief.py`), registered through `queue_lock.py`, variants logged through `frozen_evaluator.py`. OpenCode builds the modules; Freebuff runs fetches, backfills and sweeps. Keep to the three-session Freebuff cap (`CHECKLIST.md:3-5`).

| Phase | Owner | Deliverable | Acceptance tests |
|---|---|---|---|
| **P0** PIT core | OpenCode | `pit/timekeys.py`, `pit/state.py`, `eval/leak_tests.py` | **T1** `slate_date_et(tip_utc) == game_date` for 100% of rows in the gh011 table (GH-021 reports 100%). **T2** Every game where the −6 h rule and plain ET date differ is listed. **T3** Future-poison and shift tests pass on 1,000 random (player, game, `T`). **T4** Allow-list rejects `min_actual`, `pace_game`, `cur_toi`, `y_points`. **T5** Date lint clean. **T6** Artifact loader refuses `fit_through ≥ D` |
| **P1** NBA re-parse with reason | Freebuff | `pit_injury_editions.parquet` with `reason_raw` and taxonomy fields; D1 and D5 fixes in the new code only | **T1** Row count within 1% of 884,284 on (report_utc, player, game_date, status). **T2** GH-021's 54,016 events reproduced within 0.5% when reason is ignored. **T3** ≥ 95% of rows with a non-empty reason map to a category other than `other_unknown`. **T4** Reason is the as-of string: a fixture player whose reason changes across editions returns the earlier string at the earlier `T`. **T5** Era indicator set at 2025-12-22. **T6** Distinct name keys ≥ 98% of distinct players (D1 regression) |
| **P1b** Other sports' sources | Freebuff | Inventory of timestamped NFL, NHL, MLB, college sources with licence and timestamp semantics | **T1** For each source: a statement of whether `available_ts` is publication time or last-modified time, with 20 spot checks. No source enters the model without it |
| **P2** Spells and return index | OpenCode | `absence_spells`, `return_index` for NBA, NHL, NFL | **T1** Team as of game matches box rows for 100% of traded-player fixtures. **T2** `a_tg` is null on every row inside a spell. **T3** Row counts by pregame state reconcile with box participation; rows with status Out and minutes > 0 are listed. **T4** With FBQ-701's population definition, Games 1–8 mean minutes reproduce 12.5 … 21.0 within ±0.5 and the baseline 23.0 within ±0.5. **T5** With FBQ-576's definition, severe star-return delta falls inside [−5.23, −3.87] |
| **P3** Ramp model | OpenCode, then Freebuff | `fit_ramp`, `ramp_predict`, play-probability model | **T1** Synthetic data with known `A` and `τ`: recovered within 15% for cells with n ≥ 200. **T2** A cell with n = 5 and κ = 20 gets weight 0.20 on its own mean. **T3** Placebo `A` within ±0.01. **T4** Gates G1 and G2 on F1 and F2 |
| **P4** Decay model | OpenCode, then Freebuff | `fit_decay`, LIB | **T1** With zero listings, all adjustments are exactly 0. **T2** Negative control passes. **T3** Chosen `λ` per category is stable across F1 and F2 within one grid step, else the sport median is used. **T4** Gate G1 on the active-designation stratum |
| **P5** Composites | OpenCode | Six modules with fixtures | **T1** Hand-computed fixtures match to 1e-9. **T2** Future-poison passes for each. **T3** OSI sums to the team total within 2% before shrinkage; DIM equals 1.000 when no teammate is listed; TML is null with the cold flag after a 28-day absence; STTR equals `π_0` at zero trials; FDD has mean 0 ± 0.05 and SD 1 ± 0.1 on shuffled residuals. **T4** Gate G5 |
| **P6** Regime | OpenCode, then Freebuff | CUSUM, change-point filter, e-BH flags | **T1** Simulated CUSUM run length 470 ± 10% at (0.5, 5) and 168 ± 10% at (0.5, 4). **T2** e-BH on the Appendix B scenario: false discovery proportion ≤ 0.10, power ≥ 0.70 at 8 shifted games and ≥ 0.90 at 12. **T3** Null mean e-value ≤ 1.05 on shuffled residuals. **T4** Synthetic 2 SD step at game 30: `P(r ≤ 5) > 0.5` within 5 games; with event hazard 0.5 at the step, first post-change log score beats the constant-hazard filter. **T5** With constant hazard 0.02 and a 0.5 posterior threshold, the NBA flag count is of the same order as FBQ-067's 84. **T6** Gate G4 |
| **P7** Integration | Freebuff | Full-arm scoring, report, metrics JSON | **T1** G0–G5 evaluated per sport. **T2** `verify_study_evidence.py` PASS and `blind_recompute.py` PROMOTE_OK. **T3** Deterministic rerun; under 60 s per slate. **T4** Report ends with "Why it missed" and "Next hypothesis" where a gate fails (`CHECKLIST.md:2`) |

Order and dependencies: P0 → P1 and P2 in parallel → P3 and P5 → P4 and P6 → P7. P1b runs alongside and blocks only the non-NBA type-specific cells.

## 12. Risks, open questions, and what was not verified

**Not verified**

- No database was opened. `player_features.pkl` and `team_games.pkl` were not loaded; their columns are known only through the scripts that read them.
- Column meanings in the four parquet schemas are inferred from names. In particular whether `cur_toi`, `min` and similar are same-game values (D6) needs a one-line check by the data owner.
- The NBA PDFs are assumed immutable per edition URL, and the 10-minute publication lag is a guess. P1b's spot-check method should be applied to the NBA source as well.
- Which of the nine other scripts that reference `injury_official_events.csv` joined on the corrupt `player_norm` was not traced. They include FBQ-008, FBQ-014, FBQ-198, FBQ-345, FBQ-346, FBQ-348, XRES-010 and XRES-017; their injury-labelled strata for December 2026 should be treated as suspect until checked.
- NFL, MLB and college injury sources, and the NBA "reconditioning" tag, are from general knowledge. No file in this repo confirms their formats.
- Every value marked [P], including all of §5.4 except the two anchored entries, the severity weights, `p_out` by status, hazard multipliers and persistence coefficients.
- The e-BH guarantee assumes calibrated one-step predictives. The simulation used independent Gaussian residuals; real residuals are heavy-tailed and autocorrelated, which is why test P6-T3 exists.
- Two shell commands were refused by the sandbox (a loop with a variable; a directory change outside the workspace). Both were re-run in an allowed form; nothing was skipped.

**Open questions for the owner**

1. Are the six stat names in §6 the intended ones? If the names came from a specific source, point to it and the definitions will be remapped.
2. How does each venue settle a leg when the player does not play (§5.5)? The play-probability output is only useful once this is fixed per market.
3. Is restoring the archived NBA PDFs from Drive preferred over re-fetching them from the public URLs for Phase 1?

**Risks**

- **Thin cells.** Injury-type × position cells will sit at their parents for a long time. The design degrades to an absence-length model, which the evidence supports, but the "by injury type" promise is mostly a prior until history accrues.
- **Adoption without edge.** The expected outcome is better minutes forecasts and tail calibration in a small share of legs, with no measurable gain against the close. That is still worth building because those legs are where tickets die, but it should be presented that way.
- **Over-adaptation.** Regime logic can chase noise. The two-key rule, the 25% cap and proper-score gating are the guards; Tier C is intentionally conservative.
- **Feed staleness.** A stale official feed makes "not listed" look healthy. `report_due` and `edition_age_min` exist to prevent that and must fail closed.

## Appendix A: formulas

```
Ramp:          log(Y/B) = −A·exp(−(k−1)/τ);   half-life = τ·ln 2;   share closed by game k = 1 − exp(−(k−1)/τ)
EB shrink:     δ̂ = (n·ȳ + κ·δ_parent)/(n + κ),  κ = σ²_within/τ²_between
Stabilization: κ = n̄·(1 − r)/r  from split-half reliability r at n̄ trials
Siegmund ARL:  one-sided ARL(Δ) ≈ (exp(−2Δb) + 2Δb − 1)/(2Δ²),  Δ = shift − k,  b = h + 1.166;
               two-sided ARL0 = one-sided/2
e-BH:          flag top k*,  k* = max{k : e_(k) ≥ m/(α·k)};  FDR ≤ α·m0/m under any dependence
Run-length weight of the observation j games back:  P(r_t ≥ j | D_t)
```

## Appendix B: numeric reference values for acceptance tests [C]

| Item | Value |
|---|---|
| FBQ-701 deficits fit | ratio 0.793 per game; half-life 2.99; τ 4.31; A₀ 10.48 min; max error 0.21 min |
| Deficit closed | 61.0% by Game 5; 81.0% by Game 8 |
| NB tail, mean 24, SD 7.5 | P(15+): 0.911 at 34.0 min; 0.902 at 33.36; 0.825 at 29.44; 0.720 at 26; 0.543 at 22 |
| CUSUM (0.5, 4) | ARL0 167.8 ± 3.7 (sim), 169.0 (Siegmund); delay 8.36 at 1 SD, 3.36 at 2 SD |
| CUSUM (0.5, 5) | ARL0 476.5 ± 10.3 (sim), 469.1 (Siegmund); delay 10.39 at 1 SD, 3.97 at 2 SD |
| False alarms per slate | 2,000 streams: 4.30 at ARL 465, 11.83 at 169; 300 streams: 0.65 and 1.78 |
| e-BH single-flag threshold, α = 0.10 | m = 100: 1,000; m = 300: 3,000; m = 2,000: 20,000 |
| Games to cross (m = 300) | 1 SD: 65; 1.5 SD: 14; 2 SD: 7; 3 SD: 4 |
| e-BH simulation | m = 300, 30 shifted by 2 SD, windows {3, 5, 10, 20}, δ grid {0.5, 1, 1.5, 2}, 400 reps, seed 20261226: 8 shifted games → FDP 0.0046, power 0.789; 12 → FDP 0.0057, power 0.954 |
| Null mean of mixture LR | 1.001 |
| Sample size, SD 6 min | 1.0 min: 566 per arm; 2.0 min: 142; 0.64 min: 1,380 |
| EB weight | n = 5, κ = 20 → 0.200; n = 30 → 0.600; n = 200 → 0.909 |

## Appendix C: initial priors [P]

| Parameter | Value | Replaced by |
|---|---|---|
| `pub_lag` | 10 min | P1b spot checks |
| Stale limit, NBA game day | 90 min | Edition cadence audit |
| Decay `β` scale | ±5% (M, U), ±3% (E) at 95% | In-fold method of moments |
| `λ` grid | 3, 7, 14, 30, 60, 120 days | In-fold selection |
| Severity weights | 1.00, 0.80, 0.50, 0.25, 0.15 | §4.3 fit |
| Ramp `A_M`, `τ_M`, `V` | §5.4 | In-fold cell estimates |
| `p_out` by status | 1.00, 0.90, 0.50, 0.10, 0.03 | Status → played frequencies by lead-time bucket |
| OSI half-life and κ | 10, 12, 4 games; κ = 5 | In-fold tuning |
| GTS cut points and σ | NBA 8 and 18 points, σ 11.5; NFL σ 13.5 | In-fold margin fit |
| DIM adjacency and bounds | 1.0, 0.6, 0.3; [0.80, 1.60] | In-fold fit |
| Hazard multipliers | return 0.50, trade 0.80, coach 0.30, DIM jump 0.40, season 0.25 | Logistic hazard fit |
| Persistence `ρ` | volume 0.8, efficiency 0.2 | Regression at past detections |
| Tier B variance inflation | ×1.25 for 5 games | Reliability in the watchlist stratum |
