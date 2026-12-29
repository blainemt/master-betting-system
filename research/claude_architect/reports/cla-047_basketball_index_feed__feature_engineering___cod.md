# CLA-047: Basketball Index feed — feature-engineering and code-integration blueprint

- **Author:** Claude Architect (Worker 7). Research and spec only, 2026-12-26.
- **Scope:** the three Basketball Index (BBI) CSVs under `data/_guardian_paid_feeds/bball_index/2026-12-26/`, and how to turn them into leak-free features for NBA floor legs.
- **Terms.** A *floor leg* is a YES on a low player threshold priced at roughly 80–95% (for example 10+ points for a 22-point scorer). *Blow-up* means that leg loses; `P(bust) = 1 − P(floor)`. *PRA* is points + rebounds + assists. The *market baseline* is the recalibrated market probability defined in §10.2.
- **Evidence tags:** **[V]** read in a repo file this session. **[C]** computed this session with `jq` on the raw files (executed, reproducible with Appendix A). **[R]** reported by another repo document, not re-run. **[H]** design proposal or hypothesis. **[P]** assumed value. **[U]** outside fact from memory, not verified.
- **What I could not do.** Python, DuckDB and `awk` were blocked in this worker's sandbox. So: no parquet was opened, **no outcome data was read, and the Python in §8 was not executed.** Normalized column names are derived from the naming rule in `build_crosswalks.py:63-66` and checked only by column count. Nothing here is evidence of edge. No database was opened, no production file was edited, nothing was pushed.

## Executive summary

1. **The feed is one snapshot of season-to-date talent and role descriptors: 3 files, 505 players, 22 metrics each with a percentile companion, captured 2026-12-26 09:25 PT.** The first slate it may touch is 2026-12-27. It has no game logs, so the real feed cannot be backtested on any earlier game (§1, §3).
2. **The join to our naming is solved, and I verified it end to end.** All 505 rows map to an ESPN athlete id in the dated crosswalk. Against our own Dec 26 projection file, 267 of 286 players join by `athlete_id`; the 19 misses have no BBI row at all (12 are listed Out). No player the incumbent model rates as a floor candidate is missing or under 200 minutes (§2).
3. **Two things the brief asks for are not in the capture: usage and rebounding.** There is no usage column and no rebounding metric of any kind. I give proxy formulas from role labels and rim metrics, and list the pages to add (§1.4, §6.4).
4. **Seven schema facts change the design. The first, fourth and fifth correct or resolve points in CLA-010** (§1.3):
   - The `… pct` columns are a vendor reference-population scale, not ranks within the file. Their means run from 42 to 74 instead of 50. `Φ⁻¹(pct)` is therefore biased; features must be re-standardised inside each snapshot.
   - Letter grades are fixed bins of `pct` and add no information.
   - `LEBRON WAR pct` grows through the season (league leader is at 94%). Never use it.
   - In multi-team labels such as `LAC/DEN`, the last token is the current team in 14 of 14 rows. CLA-010 listed this as unknown.
   - `Matchup Difficulty` and `Guarded O-LEBRON` are the same signal (r = 0.96). Keep one.
   - `Self-Created Shot Making Efficiency` is inflated at low minutes (r = −0.49 with minutes). Shrink it hard.
   - Files have CRLF line endings, `-` for missing values, and quoted thousands (`"1,035"`).
5. **Blueprint delivered:** column dictionary (§1.2), crosswalk rules (§2), as-of rules (§3), cadence (§4), transforms (§5), 48 features in six families with formulas, target legs and tail direction (§6), a module skeleton with caching (§8), 32 unit tests with golden values from real rows (§9), and a Freebuff job brief in the five-section queue format (§10).
6. **Expected value, stated honestly.** Almost everything in this feed is a mean descriptor that the market already prices. The one channel that could plausibly move a floor probability by more than the fee is **dispersion by shot profile**: a rim-heavy scorer and a three-point-dependent scorer with the same mean differ by about 4 pp at an 85% floor in my arithmetic (+2.3 pp and −1.8 pp against league mix; shot mixes assumed). BBI contributes the role label that serves as the prior; the shot mix itself should come from our own box scores (§7).
7. **Floor legs are the wrong place to estimate that effect and the right place to use it.** Points floor legs from rim-class and perimeter-class players are rare (about 0.1 and 0.4 per game on the Dec 26 slate). A 4 pp gap between the classes needs about 1,900 legs per class; the season has roughly 100 and 300 left. The job in §10 therefore estimates dispersion on **all** lined player-games (a few hundred to a few thousand per class suffice) and treats floor-leg calibration as the downstream check. Multi-season evidence needs either proxies from our own box scores or a one-time capture of prior-season final tables (§10.4, decision D1).
8. **Decisions for the owner** (§12): approve the prior-season capture; add rebounding, shooting and usage pages; move the capture to 06:15 PT or earlier; accept that leg-level calibration this season can only detect gaps of about 3.5–4 pp.

---

## 1. What was captured

### 1.1 Inventory [V]

| File | Rows | Columns | SHA-256 (first 12) | Sorted by |
|---|---:|---:|---|---|
| `lebron_2026-12-26.csv` | 505 | 21 | `89631891a93c` | `LEBRON` |
| `offensive_grades_2026-12-26.csv` | 505 | 29 | `7bb8b50230de` | `Offensive Talent Grade pct` |
| `defensive_grades_2026-12-26.csv` | 505 | 29 | `797a3dc2a337` | `Defensive Talent Grade pct` |

Both manifests agree: `captured_at_utc = 2026-12-26T17:25:38Z` (09:25 PT), `append_only: true`, one snapshot date. The manifest carries no source URL, filter settings or vendor as-of time.

Normalized copies exist as `research/matchup_features/cos100_paid_feeds/normalized/2026-12-26/bball_index__{lebron,offensive_grades,defensive_grades}.parquet` (42, 50 and 50 columns [R, `RUN_2026-12-26.md`]). Those counts equal 24 metadata columns plus the vendor columns minus the three identity headers (`player`, `team`, `season`): 18, 26, 26 [C]. So the rule-derived names below should be right, but ticket C47-02 must assert them.

### 1.2 Column dictionary

Normalized name = `v_` + header lower-cased, `%`→`_pct`, `+`→`_plus`, other punctuation → `_`. Every metric has a companion `<header> pct` column (`v_…_pct`), omitted from the tables. Statistics are over all 505 rows [C]. Vendor meanings are [U]: they are my recollection of BBI's glossary and no formula below depends on them.

**Identity columns (the same nine in all three files; zero mismatches across files [C])**

| Header | Normalized | Type | Observed | Use |
|---|---|---|---|---|
| `rank` | `v_rank` | int | 1–505; differs by file | Ignore. It is the file's sort order |
| `team` | `vendor_team`, `team`, `teams` | text | 30 single codes; 14 rows `A/B` | Where the stats were earned. Not the current team (§2.3) |
| `player` | `entity_name` | text | 505 distinct, with diacritics | Display only. Never a join key |
| `off_archetype` | `v_off_archetype` | category | 7 values (§1.3 F8) | Prior group; on-ball flag; size |
| `role_line` | `v_role_line` | text | `<offensive role> • <defensive role>`; 60 combinations | Split on ` • ` into two categories |
| `player_url` | `v_player_url` | text | `/nba/player/<ID>?season=2026-27` | Vendor id = the 6-character `P…` token (505 of 505 match `^P[A-Z0-9]{5}$`) |
| `season` | `season` | text | `2026-27` only | Season guard |
| `age` | `v_age` | int | 19–42, median 25 | Optional prior covariate |
| `min` | `v_min` | int | 1–1,064, median 410; quoted with a comma at ≥ 1,000 (18 rows) | Exposure `n` for shrinkage; differencing |

**`lebron` metrics**

| Header | Normalized | Range (median) | SD | Missing | Meaning [U] | Use |
|---|---|---|---:|---:|---|---|
| `LEBRON` | `v_lebron` | −3.94 to +8.58 (−0.30) | 1.28 | 0 | Impact per 100 possessions, box-prior regularised | Team strength, minutes security |
| `O-LEBRON` | `v_o_lebron` | −3.50 to +5.38 (−0.36) | 1.21 | 0 | Offensive part | Team offence |
| `D-LEBRON` | `v_d_lebron` | −2.78 to +3.22 (+0.05) | 0.87 | 0 | Defensive part | Opponent defence |
| `LEBRON WAR (Wins Added)` | `v_lebron_war_wins_added` | −0.7 to 6.3 (0.4) | 0.83 | 0 | Cumulative wins above replacement | Drift alarm only (F3) |
| `Offensive Talent Grade` | `v_offensive_talent_grade` | letter | — | 0 | Composite offensive talent | Use `pct` only |
| `Defensive Talent Grade` | `v_defensive_talent_grade` | letter | — | 0 | Composite defensive talent | Use `pct` only |

**`offensive_grades` metrics** (also repeats `Offensive Talent Grade` and `O-LEBRON`, identical to the `lebron` file in all 505 rows [C])

| Header | Normalized | Range (median) | SD | Missing | Meaning [U] | Use |
|---|---|---|---:|---:|---|---|
| `Playmaking Talent` | `v_playmaking_talent` | letter | — | 15 | Passing and creation-for-others talent | Assists |
| `Finishing Talent` | `v_finishing_talent` | letter | — | 0 | Converting at the rim | Points, dependence index |
| `Overall Shot Creation` | `v_overall_shot_creation` | −2.00 to 3.25 (−0.62) | 0.90 | 0 | Volume of self-created shots. Floored at −2 (12 rows sit exactly there) | Usage proxy |
| `Rim Shot Making` | `v_rim_shot_making` | −2.25 to 4.29 (0.00) | 0.56 | 22 | Rim accuracy vs expectation | Points efficiency |
| `Rim Shot Creation` | `v_rim_shot_creation` | −1.92 to 2.26 (−0.44) | 0.81 | 22 | Volume of self-created rim attempts | Rim pressure, free throws |
| `Passing Creation Volume` | `v_passing_creation_volume` | −2.00 to 3.14 (−0.65) | 0.95 | 0 | Volume of shots created for others | Assists |
| `On-Ball Gravity` | `v_on_ball_gravity` | −2.00 to 10.93 (−0.03) | 0.93 | 0 | Defensive attention drawn on the ball. Heavy right tail (11 rows above 3) | Cap before use |
| `Self-Created Shot Making Efficiency` | `v_self_created_shot_making_efficiency` | −3.02 to 3.01 (+0.41) | 0.77 | 28 | Efficiency on self-created shots | Noisy; heavy shrink |

**`defensive_grades` metrics** (also repeats `Defensive Talent Grade` and `D-LEBRON`, identical in all rows [C])

| Header | Normalized | Range (median) | SD | Missing | Meaning [U] | Use |
|---|---|---|---:|---:|---|---|
| `Rim Protection` | `v_rim_protection` | letter | — | 0 | Rim contest quality | Opponent rim defence |
| `Rim Deterrence` | `v_rim_deterrence` | −2.94 to 2.59 (0.00) | 0.85 | 0 | Reduction in opponent rim attempts | Opponent rim defence; paint presence |
| `Matchup Difficulty` | `v_matchup_difficulty` | −2.15 to 3.34 (−0.30) | 0.86 | 1 | Offensive quality of the players he guards | Picks the opponent's stopper |
| `Help Defense Talent` | `v_help_defense_talent` | letter | — | 11 | Help and rotation quality | Opponent help defence |
| `Perimeter Isolation Defense` | `v_perimeter_isolation_defense` | letter | — | 0 | On-ball perimeter defence | Stopper quality |
| `Defensive Playmaking` | `v_defensive_playmaking` | 1.89 to 6.91 (3.37) | 0.69 | 1 | Steals, blocks, deflections per 75 possessions (scale is consistent with a count rate) | Opponent turnover pressure |
| `Post Defense` | `v_post_defense` | −2.16 to 3.25 (−0.29) | 0.87 | 66 | Post-up defence | Bigs only |
| `Guarded O-LEBRON` | `v_guarded_o_lebron` | −1.55 to +1.26 (−0.03) | 0.34 | 1 | Mean O-LEBRON of players guarded | Duplicate of `Matchup Difficulty` (F6) |

### 1.3 Verified structural facts [C unless marked]

| # | Fact | Evidence | Consequence |
|---|---|---|---|
| F1 | **`pct` is a fixed vendor reference scale, not a rank within the file** | For all 15 numeric metrics, `pct` is monotone in the value (0 inversions), yet mean `pct` is far from 50: `LEBRON` 58.5, `On-Ball Gravity` 63.8, `Self-Created Shot Making Efficiency` 73.8, `LEBRON WAR` 42.4 | `Φ⁻¹(pct/100)`, as written in CLA-010 §5.1, has a non-zero mean that differs by metric. Standardise within the snapshot instead (§5) |
| F2 | **Letter grade is a deterministic bin of `pct`** | Same cut-offs in all 7 grade columns, no overlap: A+ ≥ 97, A ≥ 90, A− ≥ 80, B+ ≥ 74, B ≥ 67, B− ≥ 60, C+ ≥ 53, C ≥ 46, C− ≥ 40, D+ ≥ 34, D ≥ 26, D− ≥ 20, F below 20 | Drop the letter columns from features. Use the bins as a daily drift test |
| F3 | **`LEBRON WAR` is cumulative, and its `pct` is on a full-season scale** | `WAR ≈ min × (0.0015375 + 0.00062342 × LEBRON)`: 477 of 505 rows within 0.05, 504 within 0.1 (the exception is the league leader, off by 0.28). Implied replacement level −2.47, 33.4 points per win. Highest `WAR pct` is 94% | `WAR` is redundant with `LEBRON × min`. `WAR pct` rises all season; never a feature |
| F4 | `LEBRON = O-LEBRON + D-LEBRON` | Max absolute difference 0.01 over 505 rows | Golden test; store two of the three |
| F5 | **Multi-team label order is chronological** | 14 rows have `A/B`. In all 14 the crosswalk's independent current team equals the last token (`LAC/DEN` → DEN, `DEN/LAC` → LAC) | Resolves CLA-010 S2. Still take the current team from our roster (§2.3) |
| F6 | **`Matchup Difficulty` ≈ `Guarded O-LEBRON`** | r = 0.96 among the 256 players with ≥ 400 minutes | Use `Matchup Difficulty`; keep the other as a fallback when it is missing |
| F7 | **Creation metrics are one factor; making metrics are another** | r(Shot Creation, Rim Shot Creation) 0.83; (Shot Creation, On-Ball Gravity) 0.72; (Shot Creation, Passing Creation Volume) 0.73. But r(Rim Shot Creation, Rim Shot Making) 0.07 and r(Shot Creation, Self-Created Efficiency) 0.03 | "Creation vs finishing" is a real two-axis split in this data. Do not enter four creation columns as if independent |
| F8 | **`Low Minute` means under 100 minutes, exactly** | 112 rows, max 99 minutes; every other archetype has min ≥ 105. Other archetypes: Off-Ball Wing 157, On-Ball Guard 103, Off-Ball Big 69, On-Ball Wing 40, On-Ball Big 15, Off-Ball Guard 9 | Those 112 rows have no offensive role; fall back to the defensive role, then league |
| F9 | Role vocabulary | Offensive (13): Shot Creator 90, Movement Shooter 88, Stationary Shooter 56, Roll + Cut Big 45, Primary Ball Handler 41, Stretch Big 20, Secondary Ball Handler 16, Off Screen Shooter 14, Athletic Finisher 12, Post Scorer 4, Versatile Big 4, Slasher 3, Low Minute 112. Defensive (7): Helper 124, Chaser 102, Point of Attack 102, Anchor Big 79, Wing Stopper 39, Low Activity 36, Mobile Big 22 | Collapse small groups before using them as priors (§5.3) |
| F10 | One row has no defensive role | Donte DiVincenzo, 24 minutes, `role_line = "Low Minute"`, three defensive metrics `-` | The split on ` • ` must tolerate one token |
| F11 | Missing values are `-` (value) with an empty `pct` | 73 rows have at least one; 66 of them are Low Minute. `Post Defense` is missing up to 206 minutes; the others only below 63 minutes | Missing → `w = 0`, never zero-filled |
| F12 | **`Self-Created Shot Making Efficiency` is biased upward at low minutes** | r = −0.49 with minutes over all rows; mean `pct` 73.8 overall, 60.9 at ≥ 500 minutes | Prior strength 600 minutes; do not use below 200 minutes |
| F13 | File format | CRLF line endings; UTF-8 names with diacritics; only `min` is ever quoted | A naive `split(",")` or `\n` parser breaks. `csv.DictReader(newline="")` and `parse_number` already cope |
| F14 | **Minutes reconcile to the schedule** | `Σ min` = 220,309 = 459.0 games × 480. CLA-010 counted 456 games played from CTG `W+L` [R]. The 1,429 extra minutes equal about 29 overtime periods, a normal rate [U] | `min` is total minutes including garbage time and overtime, through Dec 25. This is the through-game check of §3 |
| F15 | Team-level spread exists | Minutes-weighted team mean × 5: `LEBRON` −6.8 (SAC) to +6.7 (BOS), SD 3.9; `D-LEBRON` −4.2 (MIL) to +4.3 (BOS), SD 2.25 points per 100 | Team sums behave like net ratings. Sizes the opponent-defence channel (§7) |

### 1.4 Not in the capture

| Wanted by the brief | Status | What to do |
|---|---|---|
| Usage | **No usage column.** | Proxy with `Overall Shot Creation` and creation share (§6.1). True usage from CTG `Usage` or our box scores |
| Rebounding role | **No rebounding metric at all.** | Proxy with size, `Anchor Big`, `Rim Deterrence` (§6.4). Request BBI's rebounding talent pages |
| Shot profile (rim / mid / three share) | Absent | Role label as prior; own 2PA/3PA/FTA from box scores |
| Three-point talent, off-ball movement, screening | Absent (also noted in CLA-010 §1.3) | Request pages |
| Who guards whom | Absent | Approximate with `Matchup Difficulty` ranking (§6.5) |
| Per-game or dated values | Absent | Snapshot differencing, forward only |
| Prior seasons | Absent, but the URL carries `?season=` | One-time capture of season finals (D1) |

## 2. Crosswalk to our naming

### 2.1 Keys

| Layer | Key | Example | Source |
|---|---|---|---|
| Vendor | `vendor_entity_id` | `PVDSJ6` | Regex `/nba/player/([^/?#]+)` on `player_url` (`build_crosswalks.py:492-494`) |
| Canonical | `canonical_id` = ESPN athlete id | `4683935` | `crosswalk_players_<date>.{csv,parquet}` |
| Our projection files | `athlete_id` (same ESPN id); dictionary key is the normalised name | `players["jaren jackson"].athlete_id` | `data/predictions/nba_<date>.json` |
| Team | ESPN code in `team`; three-letter in `team_3` | BBI `GSW` → `GS` | `crosswalk_teams_<date>` |

Team codes that differ from BBI's: `GSW→GS`, `NOP→NO`, `NYK→NY`, `SAS→SA`, `UTA→UTAH`, `WAS→WSH`. The other 24 are identical [V].

Our name key is the lower-cased name with diacritics folded, apostrophes and periods removed and generational suffixes dropped. That is what `player_name()` does in `build_crosswalks.py:43-46`. Examples from the real join [C]: `Jaren Jackson Jr.` → `jaren jackson`; `T.J. McConnell` → `tj mcconnell`; `Day'Ron Sharpe` → `dayron sharpe`; `Nikola Vučević` → `nikola vucevic`.

### 2.2 Verified coverage [C]

| Check | Result |
|---|---|
| BBI rows with `mapping_status = mapped` | 505 of 505, all by `normalized_name`; 505 distinct canonical ids |
| Same vendor ids in all three files | 505 / 505 / 505 |
| Our Dec 26 projection file (286 players, 16 teams) joined by `athlete_id` | **267 matched (93.4%)** |
| The 19 unmatched | No BBI row: 12 listed Out, 2 Questionable, 5 Not listed. Examples: Bradley Beal, Dereck Lively II, Jonathan Isaac, Shaedon Sharpe, Mark Williams. Their highest model probability for any floor rung is 0.19, so none is a floor candidate |
| Matched names that differ from a plain lower-case comparison | 25 of 267 (9.4%): suffixes, initials, apostrophes, diacritics |
| Team disagreement | 1: Zeke Nnaji is `LAC` in our file and `DEN` in BBI |
| Model floor candidates (§7.1) with under 200 BBI minutes | 0 |

Reading: a plain name join would lose about 9% of players, and the id join loses none who have played. The unmatched players are absent because BBI has no minutes for them, which is the "below floor" case, not a mapping failure.

### 2.3 Rules

1. **Join on `canonical_id` only.** Names are for display and for the crosswalk builder.
2. Only `mapping_status == 'mapped'` rows feed features. Others stay in the player layer with `w = 0` and a flag.
3. **Current team comes from our roster or projection file at `decision_ts`, never from `vendor_team`.** The Nnaji row shows why: BBI's label lags a trade until the player logs minutes.
4. For multi-team rows the last token is the newest team (F5). Use it only to sanity-check rule 3. BBI gives one combined row per player, so player-skill features use it as is; no stint weighting is possible.
5. The crosswalk is valid for one day (`valid_from`, `valid_to`). Rebuild it daily. **Carry the mapping forward by `vendor_entity_id`**, which is stable, so that a name change on our side does not orphan a player. Send new vendor ids to review; never guess.
6. A player in our slate with no BBI row gets the group prior, `w = 0`, and `bbi_absent = 1`. Do not carry an older snapshot's row forward (`as_of_join_helper.py:65`).
7. Check at ingest: 3 files share one id set; ids are unique; shared columns are equal across files. Abort otherwise.

## 3. As-of and leak-free join rules

BBI values are season-to-date aggregates of the games already played. A snapshot taken after a game contains that game. The rules below are the CLA-010 §2.3 rules applied to this feed, plus four that are specific to it.

| # | Rule | Definition |
|---|---|---|
| A1 | Strict eligibility (default) | Use snapshot `s` for event `e` only if `as_of_date(s) < slate_date_et(e)` and `captured_at_utc(s) < start_utc(e)` and `captured_at_utc(s) ≤ decision_ts`. This is `as_of_join_helper.asof_join` [V] |
| A2 | Latest eligible snapshot only | One snapshot per dataset. An entity absent from it is treated as absent |
| A3 | All three files from the same capture | Never mix `lebron` from day `d` with grades from day `d−1`. The loader checks one `captured_at_utc` |
| A4 | Through-game check | For each team, `Σ min` over current-roster rows ÷ 240 should equal our games played (plus overtime) through the day before capture. If the vendor total is short by one game, mark the snapshot `through = d−2` for that team; if it is long, the snapshot already contains a game we think is in the future: abort (F14 shows the check works at league level) |
| A5 | Target exclusion | No feature for event `e` may come from a snapshot whose through-game is `e` or later |
| A6 | Staleness | Age 1–3 days: full weight. Beyond that multiply the effective minutes by `exp(−(age − 3)/3)`; at 9 days or more set them to 0. This is gentler than CLA-010 E3 on purpose, because BBI values move about 3% per game (§4) |
| A7 | Restatement | Append-only. If `min` falls between snapshots, or a value changes for a team that did not play, log a `restatement_event`. A backtest uses the first-seen value |
| A8 | **No current-season page for past dates** | The Dec 26 snapshot must never be joined to a game on or before Dec 26. Its `min`, `LEBRON`, grades and even the role labels are functions of those games' outcomes |
| A9 | **Prior-season finals are allowed for later seasons only** | A season-`S−1` final table may feed season-`S` games. Label every such row `revised_data = 1`, because the vendor refits LEBRON and may restate history [U] |
| A10 | **Standardisation constants come from the same snapshot** | Means, SDs, caps and regression slopes of §5 are computed inside the eligible snapshot. Shrinkage strengths `k`, ridge penalties and calibrators are fitted on earlier slates only |
| A11 | **Expected minutes and availability are point-in-time** | Team and opponent sums use expected minutes and injury status as of `decision_ts` (CLA-011 §6). Never the box score of the target game |
| A12 | Same-day tier (optional, separate feature version) | Allow `as_of_date == slate_date_et` when `captured_at_utc + 30 min ≤ decision_ts`. See §4 for why this adds little for BBI |

Worked check [V]: the Dec 26 capture at 17:25Z has `qualifies_for_target_date_ge = 2026-12-27`. Under A1 it joins nothing on the Dec 26 slate. Under A12 it could join Dec 26 games whose decision time is 17:55Z or later, but not the day's early games.

Required leak tests are in §9 (T17–T22): a poison test, a mutation test and a future-snapshot test.

## 4. Refresh cadence

| Item | Recommendation | Reason |
|---|---|---|
| Capture time | Daily, **06:15 PT or earlier**, all three pages in one session | The Dec 26 capture (09:25 PT) came after a noon-ET tip. An early capture keeps A12 usable and precedes every tip |
| Second capture | Not needed | Values move slowly (below) |
| Manifest additions | `season`, `vendor_asof` if the page shows one, page filters, source path without secrets | Today these are inferred (CLA-010 S12) |
| Normalise and crosswalk | Immediately after capture; `build_crosswalks.py` refuses to overwrite a date | Existing behaviour [V] |
| Player layer (L1) | Once per snapshot | Depends only on the three files |
| Team layer (L2) | Recompute whenever the injury edition or expected minutes change | Depends on availability |
| Leg features (L4) | At each `decision_ts` | Cheap; cached by key (§8.2) |
| Shrinkage `k` table | Monthly, on earlier slates | CLA-010 §4.3 |

How fast do values move? A season-to-date mean after `G` games gives the next game a weight of `1/(G+1)`: about 3% at 30 games [C]. Yesterday's snapshot is therefore almost as good as today's for the values themselves, and the strict rule A1 costs little. Daily capture still matters for three reasons: (i) differencing `min` between consecutive snapshots is the only way to get per-game minutes volatility from this feed, and a missed day is lost for good; (ii) archetype and role flips are events worth timestamping; (iii) restatements can only be detected day over day.

Ingest validation, in order (any failure aborts and leaves the previous snapshot in force, subject to A6): SHA-256 and row count against the manifest; header equals `csv_schema.json`; 505 ± 60 rows; one id set across files; F2 grade bins; F4 identity; F3 WAR formula within 0.1 for at least 98% of rows; `min` non-decreasing against the previous snapshot for at least 99% of players; league `Σ min` within 2% of 480 × games played.

## 5. Transforms shared by all features

Notation: `x` is a parsed vendor value, `p` its `pct`, `n` the player's `min`.

### 5.1 Standardise inside the snapshot

Qualified set `Q` = rows with `n ≥ 200` (341 rows on Dec 26 [C]).

```
zs(x)  = clip( (x − mean_Q(x)) / sd_Q(x), −4, 4 )                 # numeric metrics
zp(p)  = Φ⁻¹( clip(p/100, 0.005, 0.995) )                         # grade-only metrics have no raw value
zg(p)  = clip( (zp(p) − mean_Q(zp)) / sd_Q(zp), −4, 4 )
```

`On-Ball Gravity` is first capped at the 99th percentile of `Q` (5.01 on Dec 26; one row is at 10.93). Constants on Dec 26, for golden tests [C]:

| Metric | mean_Q | sd_Q | Metric | mean_Q | sd_Q |
|---|---:|---:|---|---:|---:|
| Overall Shot Creation | −0.244 | 0.923 | Rim Deterrence | 0.013 | 0.948 |
| Rim Shot Creation | −0.177 | 0.817 | Matchup Difficulty | −0.045 | 0.947 |
| Rim Shot Making | 0.013 | 0.649 | Defensive Playmaking | 3.419 | 0.770 |
| Passing Creation Volume | −0.109 | 0.966 | Post Defense | −0.110 | 0.933 |
| On-Ball Gravity (uncapped) | 0.342 | 1.101 | O-LEBRON | −0.156 | 1.426 |
| Self-Created Efficiency | 0.092 | 0.822 | D-LEBRON | 0.039 | 1.006 |

LEBRON-family columns are clipped at ±8 instead of ±4, because the league leader sits well beyond 4 SD and team sums must not lose him. They are shrunk in z units and converted back to points per 100 possessions (`mean_Q + sd_Q · post`) before being summed into team ratings.

### 5.2 Shrink toward a role prior

```
w     = n_eff / (n_eff + k_m)            n_eff = n × staleness factor (A6); w = 0 if x is missing
post  = w · zs(x) + (1 − w) · π_g        π_g = leave-one-out mean of zs over the player's prior group, within Q
V     = τ² · (1 − w)                     τ² = 1 in z units to start [P]
```

Starting `k_m` in minutes, all [P] until ticket C47-05 fits them:

| Metric class | `k_m` | Why |
|---|---:|---|
| `LEBRON`, `O-LEBRON`, `D-LEBRON` | 150 | Already regularised by the vendor's box prior [U]; a second heavy shrink double-counts |
| Volume metrics: Shot Creation, Rim Shot Creation, Passing Creation Volume, Rim Deterrence, Matchup Difficulty, Defensive Playmaking | 250 | Role and volume stabilise fast |
| Efficiency metrics: Rim Shot Making, Post Defense | 600 | Rate-on-a-subset; noisier |
| Self-Created Shot Making Efficiency | 600, and `w = 0` below 200 minutes | F12 |
| Grade-only `pct` metrics | 400 | CLA-010 §4.4 default |

### 5.3 Prior groups

| Group key | Members (count of 505) |
|---|---|
| `CREATOR` | Shot Creator, Primary Ball Handler (131) |
| `SECONDARY` | Secondary Ball Handler, Slasher (19) |
| `SHOOTER` | Movement Shooter, Off Screen Shooter, Stationary Shooter (158) |
| `STRETCH_BIG` | Stretch Big, Versatile Big (24) |
| `INTERIOR_BIG` | Roll + Cut Big, Post Scorer, Athletic Finisher (61) |
| `LOW_MINUTE` | No offensive role (112) → use the defensive group, then 0 |

Defensive groups are the seven vendor roles unchanged (smallest is Mobile Big, 22). The **shot class** used for dispersion (§6.2) is a second collapse of the offensive role: `RIM` = Roll + Cut Big, Athletic Finisher, Post Scorer, Slasher; `PERIM` = the three shooter roles and Stretch Big; `MIXED` = everything else.

## 6. Feature formulas

Conventions. `m_` features act on the mean, `disp_` features on dispersion, `g_` are categorical keys (the CLA-010 §5 convention; `v_` is taken by vendor columns). `e_i` is player `i`'s expected minutes tonight from the minutes model at `decision_ts`. `A(T)` is the set of team `T`'s players not ruled Out. `s_i = e_i / Σ_{j∈A(T)} e_j`. `post(·)` is §5.2. Every feature enters a model with prior coefficient 0. Every row carries `bbi_w` (the shrink weight) and `bbi_absent`.

Direction columns give the expected sign on the **floor probability** when the feature rises. All directions are [H].

### 6.1 Role and usage (R)

| ID | Feature | Formula | Legs | P(floor) |
|---|---|---|---|---|
| R1 | `g_bbi_off_group` | §5.3 group from the first `role_line` token | all | group intercept |
| R2 | `g_bbi_def_group` | second `role_line` token | REB | group intercept |
| R3 | `g_bbi_onball`, `g_bbi_size` | `off_archetype` split on `-Ball `: `On`/`Off`, and `Guard`/`Wing`/`Big` | all | — |
| R4 | `m_bbi_creation` | `post(zs(Overall Shot Creation))` | PTS, PRA | ↑ |
| R5 | `m_bbi_creation_share` | `e_i·L_i / Σ_{j∈A(T)} e_j·L_j`, with load `L = max(Overall Shot Creation + 2, 0)` | PTS, PRA | ↑ |
| R6 | `disp_bbi_creation_hhi` | `Σ_{j∈A(T)} share_j²` (team level) | PTS of the top creator | ↑ for him, ↓ for others |
| R7 | `m_bbi_vacated_creation` | `share_i` computed over `A(T)` minus `share_i` computed over the full roster | PTS, PRA | ↑ |
| R8 | `disp_bbi_role_new` | 1 if `off_archetype` or the offensive role changed within the last 10 snapshots | all | ↓ |
| R9 | `disp_bbi_min_vol` | SD of per-game `Δmin` over the last 10 team games, from consecutive snapshots (min 5) | all | ↓ |
| R10 | `disp_bbi_unc` | `1 − w` of R4 | all | ↓ |

The load `L` uses the observed floor of the metric (−2, see §1.2) as its zero, which gives a positive scale without knowing the vendor's units. Worked example with season minutes in place of `e` [C]: Lakers, 17 rows, `Σ e·L` = 14,585. Luka Dončić: 898 × (2.67 + 2) = 4,194, share **0.288**. Austin Reaves: share 0.216. If Reaves is Out, Dončić's share becomes 0.288 / (1 − 0.216) = 0.367, so R7 = +0.079. Across teams the HHI runs from 0.105 (IND) to 0.175 (NYK, Brunson share 0.360); median 0.124.

R8 and R9 need at least two snapshots and are empty until Dec 28.

### 6.2 Shot creation versus finishing (S)

| ID | Feature | Formula | Legs | P(floor) |
|---|---|---|---|---|
| S1 | `m_bbi_rim_creation` | `post(zs(Rim Shot Creation))` | PTS | ↑ |
| S2 | `m_bbi_rim_making` | `post(zs(Rim Shot Making))`, `k = 600` | PTS | ↑ |
| S3 | `m_bbi_finishing` | `post(zg(Finishing Talent pct))` | PTS | ↑ |
| S4 | `m_bbi_self_eff` | `post(zs(Self-Created Shot Making Efficiency))`, `k = 600` | PTS | ↑ (weak) |
| S5 | `m_bbi_dependence` | `S3 − R4`. Positive: a finisher fed by others. Negative: a self-creator | PTS | interacts with R7 and M3 |
| S6 | `disp_bbi_rim_lean` | `zs( Rim Shot Creation − (a + b·Overall Shot Creation) )`, `a, b` refitted on `Q` each snapshot | PTS | ↑ |
| S7 | `g_bbi_shot_class` | `RIM` / `MIXED` / `PERIM` from §5.3 | PTS, PRA | RIM ↑, PERIM ↓ |

On Dec 26 the S6 regression is `b = 0.734`, `a = 0.002` (n = 341) [C]. S6 is the part of rim creation not explained by overall creation: a positive value marks a driver, a negative value a jump-shot creator.

Why S5 matters for blow-ups: a dependent finisher loses shots when his creator sits (use `S5 × 1[top creator Out]`), while a self-creator is exposed to the opponent's stopper (use `−S5 × M3`). Why S7 matters: per-shot points variance is 1.00 for a rim-heavy mix and 1.80 for a three-heavy mix against a league 1.42 (§7.2). S7 is the prior; replace it with the player's own shot mix once he has 150 field-goal attempts in our box scores.

### 6.3 Playmaking (P)

| ID | Feature | Formula | Legs | P(floor) |
|---|---|---|---|---|
| P1 | `m_bbi_playmaking` | `post(zg(Playmaking Talent pct))` | AST, PRA | ↑ |
| P2 | `m_bbi_pass_volume` | `post(zs(Passing Creation Volume))` | AST, PRA | ↑ |
| P3 | `m_bbi_pass_share` | as R5 with `L = max(Passing Creation Volume + 2, 0)` | AST | ↑ |
| P4 | `m_bbi_gravity` | `post(zs(min(On-Ball Gravity, cap)))` | AST; PTS of teammates | ↑ |
| P5 | `m_bbi_finishers_around` | `Σ_{j∈A(T), j≠i} s_j · S3_j` | AST | ↑ |
| P6 | `m_bbi_vacated_pass` | as R7 with pass shares | AST | ↑ |
| P7 | `m_bbi_finishers_lost` | `Σ_{j Out} (m̄_j/240) · max(S3_j, 0)`, `m̄_j` = season minutes per team game | AST | ↓ |

P1 and P2 correlate at 0.73 (F7); use P2 for volume and P1 only as its fallback. Lakers example [C]: Dončić's pass share is 0.236 and Reaves's 0.201. Team pass-share HHI runs from 0.102 (GSW) to 0.190 (SAC).

### 6.4 Rebounding role (B) — proxies only

The capture has no rebounding metric (§1.4). These features describe who is likely to be near the rim. They are the weakest family here and should not be expected to beat the player's own rebound share from box scores.

| ID | Feature | Formula | Legs | P(floor) |
|---|---|---|---|---|
| B1 | `g_bbi_big` | 1 if `g_bbi_size = Big` or defensive role is Anchor Big or Mobile Big | REB | ↑ |
| B2 | `m_bbi_anchor` | 1 if defensive role is Anchor Big | REB | ↑ |
| B3 | `m_bbi_rim_presence` | `post(zs(Rim Deterrence))` | REB | ↑ |
| B4 | `m_bbi_stretch` | 1 if offensive role is Stretch Big | REB (offensive boards) | ↓ |
| B5 | `m_bbi_reb_competition` | `Σ_{j∈A(T), j≠i} (e_j/48) · B1_j` | REB | ↓ |
| B6 | `m_bbi_reb_vacancy` | `Σ_{j Out} (m̄_j/48) · B1_j` | REB | ↑ |
| B7 | `m_bbi_opp_perim_lean` | opponent's `Σ s_d · 1[shot class = PERIM]` | REB of bigs | ↓ (weak) |

Support from the Dec 26 slate [C]: of the 21 players the incumbent model gives at least 85% for 4+ rebounds, 11 are Anchor Bigs by defensive role, and 9 are Roll + Cut Bigs by offensive role (the two sets overlap). The role labels do locate the rebound floor legs.

### 6.5 Matchup difficulty (M): the defence the player faces

Opponent sums use the opponent's available players `d` and their expected minutes.

| ID | Feature | Formula | Legs | P(floor) |
|---|---|---|---|---|
| M1 | `m_bbi_opp_d_lebron` | `Σ_d (e_d/48) · post(D-LEBRON_d)`, in points per 100 | PTS, PRA | ↓ |
| M2 | `m_bbi_opp_rim` | `Σ_d s_d · post(zs(Rim Deterrence_d))`; variant with `zg(Rim Protection pct)` | PTS of drivers and bigs | ↓ |
| M3 | `m_bbi_opp_stopper` | mean of `post(zg(Perimeter Isolation Defense pct))` over the opponent's two highest-`Matchup Difficulty` expected starters | PTS of creators | ↓ |
| M4 | `m_bbi_opp_def_playmaking` | `Σ_d s_d · post(zs(Defensive Playmaking_d))` | AST | ↓ |
| M5 | `m_bbi_opp_post` | max over opponent bigs with `e_d ≥ 15` of `post(zs(Post Defense_d))` | PTS of INTERIOR_BIG | ↓ |
| M6 | `m_bbi_rim_exposure` | `max(S1_i, 0) × M2` | PTS | ↓ |
| M7 | `m_bbi_iso_exposure` | `max(R4_i, 0) × M3` | PTS | ↓ |
| M8 | `m_bbi_pass_exposure` | `max(P2_i, 0) × M4` | AST | ↓ |
| M9 | `disp_bbi_mismatch` | `abs(S1_i − M2) + abs(R4_i − M3)` | PTS | ↓ |
| M10 | `disp_bbi_def_burden` | `post(zs(Matchup Difficulty_i)) × max over opponents of R4_d` | all (foul and fatigue risk) | ↓ |

M3 uses `Matchup Difficulty` to guess who takes the hardest assignment, because the feed has no who-guards-whom table. The defensive-role means support that reading [C]: `Matchup Difficulty` averages +0.87 for Point of Attack and +0.85 for Wing Stopper, against −0.69 for Anchor Big and −1.06 for Low Activity.

Team-level spread, minutes-weighted, 30 teams [C]: M1 SD 2.25 points per 100; `Rim Deterrence` SD 0.30 (CHI −0.76 to NYK +0.49); `Perimeter Isolation Defense pct` SD 5.4; `Defensive Playmaking` 3.08 to 3.90.

### 6.6 Offensive and defensive impact (I)

| ID | Feature | Formula | Legs | P(floor) |
|---|---|---|---|---|
| I1 | `m_bbi_team_lebron` | `Σ_{i∈A(T)} (e_i/48) · post(LEBRON_i)`; O- and D- versions likewise | context | — |
| I2 | `m_bbi_margin_gap` | `(I1_T − I1_opp) · poss/100 + hca − market_margin` | all | ↑ if the team is better than priced and the leg belongs to a starter in a close game |
| I3 | `m_bbi_lineup_shock` | `Σ_i (Δe_i/48) · post(LEBRON_i)`, `Δe` = change in expected minutes since the market anchor was read | all | sign of the shock |
| I4 | `disp_bbi_blowout` | `Φ((−20 − μ_m)/13) + 1 − Φ((20 − μ_m)/13)`, `μ_m` = market margin + I3 | starters' floors | ↓ |
| I5 | `disp_bbi_min_security` | `post(zs(LEBRON_i))` minus the mean of the same over same-size teammates with `e_j ≥ 10` | all | ↑ |
| I6 | `disp_bbi_team_unc` | `Σ_i (e_i/48)² · V(LEBRON_i)` | context | ↓ |
| I7 | `m_bbi_o_lebron`, `m_bbi_d_lebron` | `post(zs(·))` per player | PTS/AST; own foul risk | weak |

I2 and I3 are zero-information unless availability changed after the market anchor, exactly as in CLA-010 §5.1. In I4 the margin SD of 13 is [P]; where the Odds API alt-spread ladder exists, use its `blowout_p` (CLA-041) and let BBI contribute only through I3. `poss` and `hca` come from the repo's own models.

### 6.7 Feature-to-leg map

`++` strong prior belief, `+` plausible, `·` not applicable. "Bust risk" is the direction of `P(bust)` when the feature rises.

| Feature | PTS floor | REB floor | AST floor | PRA floor | Channel | Bust risk |
|---|:-:|:-:|:-:|:-:|---|---|
| R5 creation share, R7 vacated creation | ++ | · | + | ++ | mean | falls |
| R6 creation HHI (top creator) | + | · | · | + | dispersion | falls |
| R8 new role, R9 minutes volatility | ++ | ++ | ++ | ++ | dispersion | rises |
| S7 shot class = PERIM | ++ | · | · | + | dispersion | rises |
| S7 shot class = RIM, S6 rim lean | ++ | + | · | + | dispersion | falls |
| S5 dependence × creator Out | + | · | · | + | mean | rises |
| P3 pass share, P6 vacated pass | · | · | ++ | + | mean | falls |
| P5 finishers around / P7 finishers lost | · | · | + | + | mean | falls / rises |
| B2 anchor, B3 rim presence | · | + | · | + | mean | falls |
| B5 rebound competition / B6 vacancy | · | + | · | + | mean | rises / falls |
| M1 opponent D-LEBRON | + | · | + | + | mean | rises |
| M6, M7 exposure terms | + | · | · | + | mean | rises |
| M8 pass exposure | · | · | + | + | mean | rises |
| M9 mismatch, M10 defensive burden | + | + | + | + | dispersion | rises |
| I4 blowout | + | + | + | + | dispersion (minutes) | rises |
| I5 minutes security | + | + | + | + | dispersion (minutes) | falls |

For PRA, apply the points, rebounds and assists features together; the PRA leg is less sensitive to any one of them because the three components partly offset.

## 7. How large can each channel be?

### 7.1 Where the floor legs are [C]

This table joins BBI roles to the incumbent model's own probabilities in `data/predictions/nba_2026-12-26.json` (228 joined players not listed Out, 8 games). It is a mechanics and coverage check only: the Dec 26 snapshot is not eligible for Dec 26 games (A1), and no outcome was used. A "candidate" is a player whose model probability for the rung is at least 85%.

| `off_archetype` | Players | PTS 10+ | REB 4+ | AST 2+ | AST 4+ |
|---|---:|---:|---:|---:|---:|
| On-Ball Guard | 41 | 4 | 0 | 19 | 5 |
| On-Ball Wing | 22 | 6 | 5 | 4 | 1 |
| On-Ball Big | 9 | 1 | 3 | 0 | 0 |
| Off-Ball Wing | 72 | 3 | 2 | 1 | 0 |
| Off-Ball Big | 33 | 0 | 11 | 1 | 0 |
| Off-Ball Guard | 5 | 0 | 0 | 0 | 0 |
| Low Minute | 46 | 0 | 0 | 0 | 0 |
| **Total** | **228** | **14** | **21** | **25** | **6** |

By role: of the 14 points candidates, 8 are Shot Creators; by shot class 10 are `MIXED`, 3 `PERIM`, 1 `RIM`. Of the 25 assist candidates, 14 are Primary Ball Handlers and 8 Shot Creators. Of the 21 rebound candidates, 11 are Anchor Bigs. No candidate has fewer than 200 BBI minutes, so the low-minute shrinkage problem does not touch floor legs.

### 7.2 Probability effect at an 85% floor

From CLA-010 §3.2: `Δp ≈ φ(z)·(Δμ/σ − z·ln k)`, where `k` is the SD multiplier. At `p = 0.85`, `z = 1.036`, `φ(z) = 0.233`, `z·φ(z) = 0.242`. Reference player: 22 points, SD 8 [P].

| Channel | Arithmetic | Δp at an 85% floor | Is it already in the price? |
|---|---|---:|---|
| **Shot class (S7), dispersion** | Per-shot variance: rim-heavy mix 80/15/5 (rim/mid/three) gives 1.004; three-heavy mix 15/10/75 gives 1.802; league 1.420 [R, CLA-010 §6.1]. Accuracies 65/43/36% [P]. With 60% of a player's points variance coming from field goals [P], `k` = 0.908 and 1.078 | **+2.3 pp (RIM), −1.8 pp (PERIM)** | Unknown. The incumbent model uses one residual shape for all players (CLA-011 D5), so it cannot see this |
| Opponent defence (M1), mean | Team SD 2.25 per 100 = 2.0% of 115 [P] → 0.43 points → 0.054σ per SD | −1.3 pp per SD; −2.4 pp at the extremes (±4.3) | Yes, mostly. Totals, spreads and prop lines carry opponent strength |
| Vacated creation (R7), mean | Lakers example: share 0.288 → 0.367 (+27%). With elasticity 0.3 [P], +8% mean = +1.8 points = 0.23σ | about +5 pp | Yes, within minutes of the news (CLA-011 §4 lists the failed attempts). Value only against a stale quote |
| Rim and stopper exposure (M6, M7) | Team `Rim Deterrence` runs from about −0.8 to +0.5 SD of the player scale | Not sized: needs outcomes | Partly |
| Minutes channels (R9, I4, I5) | Owned by CLA-011 Module A and CLA-021 | Not sized here | Partly |
| Low-minute uncertainty (R10) | No floor candidate under 200 minutes | 0 for floor legs | n/a |

Reading:

- The mean channels are either small or priced. Expect coefficients near zero against the market, as for the related features rejected before (CLA-006 §1.2 [R]).
- **Shot-class dispersion is the only item whose size clears fee plus half-spread (about 1.7 pp [R, CLA-010 §6.1]) without relying on stale quotes.** It rests on three assumptions I could not check: the shot mixes, the 60% field-goal share of variance, and that the market does not already price it. §10 tests exactly this.
- For this channel BBI supplies the *prior class* for players with thin samples. The measured shot mix should come from our own box scores. A feed that sells three-point and rim frequency by player would be better still; it is not in the capture.

## 8. Python module skeleton

Proposed path: `research/dispersion_engine/fusion/bbi.py`, beside the CLA-010 fusion modules. It reads normalized parquet only and writes only under its own `store/`. **Not executed in this session**; ticket C47-03 must run it against the §9 golden values before anyone relies on it.

### 8.1 Code

```python
# research/dispersion_engine/fusion/bbi.py        SKELETON - not executed in CLA-047
from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

FEATURE_VERSION = "bbi-0.1"
REPO = Path("/workspace/master-betting")
NORM_ROOT = REPO / "research/matchup_features/cos100_paid_feeds/normalized"
STORE = REPO / "research/dispersion_engine/fusion/store/bbi"
DATASETS = ("lebron", "offensive_grades", "defensive_grades")
QUAL_MIN = 200                                   # qualified set Q (section 5.1)
META = ["vendor_entity_id", "canonical_id", "mapping_status", "captured_at_utc", "content_sha256"]
SHARED = ["v_off_archetype", "v_role_line", "v_age", "v_min"]
K_MINUTES = {                                    # prior strength per metric (section 5.2), all [P]
    "v_lebron": 150, "v_o_lebron": 150, "v_d_lebron": 150,
    "v_overall_shot_creation": 250, "v_rim_shot_creation": 250, "v_passing_creation_volume": 250,
    "v_on_ball_gravity": 250, "v_rim_deterrence": 250, "v_matchup_difficulty": 250,
    "v_defensive_playmaking": 250, "v_rim_shot_making": 600, "v_post_defense": 600,
    "v_self_created_shot_making_efficiency": 600,
    "v_playmaking_talent_pct": 400, "v_finishing_talent_pct": 400, "v_rim_protection_pct": 400,
    "v_help_defense_talent_pct": 400, "v_perimeter_isolation_defense_pct": 400,
}
GRADE_ONLY = {c for c in K_MINUTES if c.endswith("_pct")}
OFF_GROUP = {
    "Shot Creator": "CREATOR", "Primary Ball Handler": "CREATOR",
    "Secondary Ball Handler": "SECONDARY", "Slasher": "SECONDARY",
    "Movement Shooter": "SHOOTER", "Off Screen Shooter": "SHOOTER", "Stationary Shooter": "SHOOTER",
    "Stretch Big": "STRETCH_BIG", "Versatile Big": "STRETCH_BIG",
    "Roll + Cut Big": "INTERIOR_BIG", "Post Scorer": "INTERIOR_BIG", "Athletic Finisher": "INTERIOR_BIG",
}                                                # "Low Minute" is deliberately absent -> NaN -> defensive group
SHOT_CLASS = {
    "Roll + Cut Big": "RIM", "Athletic Finisher": "RIM", "Post Scorer": "RIM", "Slasher": "RIM",
    "Movement Shooter": "PERIM", "Off Screen Shooter": "PERIM", "Stationary Shooter": "PERIM",
    "Stretch Big": "PERIM", "Shot Creator": "MIXED", "Primary Ball Handler": "MIXED",
    "Secondary Ball Handler": "MIXED", "Versatile Big": "MIXED",
}
GRADE_BINS = [(97, "A+"), (90, "A"), (80, "A-"), (74, "B+"), (67, "B"), (60, "B-"), (53, "C+"),
              (46, "C"), (40, "C-"), (34, "D+"), (26, "D"), (20, "D-"), (0, "F")]


class SnapshotError(ValueError):
    """A snapshot failed an ingest check. The caller keeps the previous snapshot (rule A6)."""


@dataclass(frozen=True)
class Snapshot:
    as_of_date: str
    captured_at_utc: pd.Timestamp
    sha: tuple                      # content_sha256 of the three raw files, in DATASETS order
    players: pd.DataFrame           # one row per vendor_entity_id, three files merged


def grade_from_pct(pct):
    if pct is None or pd.isna(pct):
        return None
    return next(g for lo, g in GRADE_BINS if pct >= lo)


@lru_cache(maxsize=8)
def load_snapshot(as_of_date: str, root: str = str(NORM_ROOT)) -> Snapshot:
    """Read the three normalized parquets of one date, check them, merge on vendor_entity_id."""
    frames = {d: pd.read_parquet(Path(root) / as_of_date / f"bball_index__{d}.parquet") for d in DATASETS}
    for d, f in frames.items():
        missing = set(META + SHARED) - set(f.columns)
        if missing:
            raise SnapshotError(f"{d}: missing columns {sorted(missing)}")
        if f["vendor_entity_id"].isna().any() or f["vendor_entity_id"].duplicated().any():
            raise SnapshotError(f"{d}: vendor ids missing or duplicated")
    caps = {str(f["captured_at_utc"].iloc[0]) for f in frames.values()}
    ids = [frozenset(f["vendor_entity_id"]) for f in frames.values()]
    if len(caps) != 1 or ids[0] != ids[1] or ids[0] != ids[2]:
        raise SnapshotError("files are not one capture of one player set")           # rule A3
    base = frames["lebron"].set_index("vendor_entity_id")
    for d in ("offensive_grades", "defensive_grades"):
        other = frames[d].set_index("vendor_entity_id").reindex(base.index)
        for c in SHARED:
            same = (base[c] == other[c]) | (base[c].isna() & other[c].isna())
            if not same.fillna(False).all():
                raise SnapshotError(f"{d}: shared column {c} disagrees with lebron")
        new = [c for c in other.columns if c.startswith("v_") and c not in base.columns]
        base = base.join(other[new])
    players = base.reset_index()
    validate(players)
    sha = tuple(str(frames[d]["content_sha256"].iloc[0]) for d in DATASETS)
    return Snapshot(as_of_date, pd.Timestamp(caps.pop()), sha, players)


def validate(p: pd.DataFrame) -> None:
    """Ingest checks: row count, F4 identity, F3 WAR drift alarm, F2 grade bins. Raises SnapshotError."""
    if not 445 <= len(p) <= 565:
        raise SnapshotError(f"row count {len(p)} outside 505 +/- 60")
    gap = (p["v_lebron"] - p["v_o_lebron"] - p["v_d_lebron"]).abs().max()
    if gap > 0.011:
        raise SnapshotError(f"LEBRON != O + D (max gap {gap:.3f})")
    war = p["v_min"] * (0.0015375 + 0.00062342 * p["v_lebron"])
    if ((war - p["v_lebron_war_wins_added"]).abs() <= 0.1).mean() < 0.98:
        raise SnapshotError("WAR formula drifted")
    for col in ("v_offensive_talent_grade", "v_defensive_talent_grade"):
        if (p[col] != p[col + "_pct"].map(grade_from_pct)).fillna(True).any():
            raise SnapshotError(f"grade bins changed for {col}")


def add_roles(p: pd.DataFrame) -> pd.DataFrame:
    """Categorical keys of section 5.3. Tolerates a one-token role_line (F10). Unknown labels -> NaN + log."""
    out = p.copy()
    parts = out["v_role_line"].fillna("").str.split(" • ", n=1, expand=True).reindex(columns=[0, 1])
    out["off_role"], out["def_role"] = parts[0].replace("", pd.NA), parts[1]
    arch = out["v_off_archetype"].fillna("")
    out["g_bbi_onball"] = arch.str.startswith("On-Ball").where(arch.str.contains("-Ball "))
    out["g_bbi_size"] = arch.str.extract(r"(Guard|Wing|Big)$", expand=False)
    out["g_bbi_off_group"] = out["off_role"].map(OFF_GROUP)
    out["g_bbi_def_group"] = out["def_role"]
    out["g_bbi_shot_class"] = out["off_role"].map(SHOT_CLASS)
    return out


def standardise(p: pd.DataFrame):
    """Add z_<metric>; constants come from the qualified set of this same snapshot (rule A10)."""
    out, consts = p.copy(), {}
    q = out["v_min"] >= QUAL_MIN
    cap = float(out.loc[q, "v_on_ball_gravity"].quantile(0.99))
    out["v_on_ball_gravity"] = out["v_on_ball_gravity"].clip(upper=cap)
    consts["on_ball_gravity_cap"] = cap
    for col in K_MINUTES:
        x = out[col]
        if col in GRADE_ONLY:
            x = pd.Series(norm.ppf((x / 100.0).clip(0.005, 0.995)), index=out.index)
        mu, sd = float(x[q].mean()), float(x[q].std(ddof=1))
        lim = 8.0 if "lebron" in col else 4.0
        consts[col] = (mu, sd)
        out["z_" + col[2:]] = ((x - mu) / sd).clip(-lim, lim)
    return out, consts


def _loo_group_mean(z: pd.Series, g: pd.Series) -> pd.Series:
    """Mean of z over the other members of the player's group. NaN if there is no other member."""
    total, count = z.groupby(g).transform("sum"), z.groupby(g).transform("count")
    others = count - z.notna().astype(float)
    return (total - z.fillna(0.0)) / others.where(others > 0)


def shrink(p: pd.DataFrame, k_table: dict, stale: float = 1.0, tau2: float = 1.0) -> pd.DataFrame:
    """post_<m>, w_<m>, var_<m>. Prior: leave-one-out offensive-group mean, then defensive group, then 0."""
    out = p.copy()
    q = out["v_min"] >= QUAL_MIN
    n_eff = out["v_min"].fillna(0.0) * stale
    for col, k in k_table.items():
        m = col[2:]
        z = out["z_" + m]
        zq = z.where(q)
        prior = _loo_group_mean(zq, out["g_bbi_off_group"])
        prior = prior.fillna(_loo_group_mean(zq, out["g_bbi_def_group"])).fillna(0.0)
        w = (n_eff / (n_eff + k)).where(z.notna(), 0.0)
        if m == "self_created_shot_making_efficiency":
            w = w.where(q, 0.0)                                                      # F12
        out["w_" + m], out["post_" + m], out["var_" + m] = w, w * z.fillna(0.0) + (1 - w) * prior, tau2 * (1 - w)
    return out


def player_layer(snap: Snapshot, k_table: dict | None = None, stale: float = 1.0) -> pd.DataFrame:
    """L1: one row per player with g_ keys, z_, post_, w_, var_, loads and pts_ (LEBRON back in points/100)."""
    k_table = k_table or K_MINUTES
    path = STORE / "L1" / snap.as_of_date / (_cache_key("L1", snap.sha, FEATURE_VERSION, k_table, stale) + ".parquet")
    if path.exists():
        return pd.read_parquet(path)
    p, consts = standardise(add_roles(snap.players))
    p = shrink(p, k_table, stale)
    for c in ("v_lebron", "v_o_lebron", "v_d_lebron"):
        mu, sd = consts[c]
        p["pts_" + c[2:]] = mu + sd * p["post_" + c[2:]]
    p["creation_load"] = (p["v_overall_shot_creation"] + 2.0).clip(lower=0.0)       # R5
    p["pass_load"] = (p["v_passing_creation_volume"] + 2.0).clip(lower=0.0)         # P3
    p["bbi_mapped"] = p["mapping_status"].eq("mapped")
    _atomic_write(p, path, meta={"consts": consts, "sha": snap.sha, "version": FEATURE_VERSION})
    return p


def team_layer(l1: pd.DataFrame, minutes: pd.DataFrame) -> pd.DataFrame:
    """L2: one row per (event_id, team).

    minutes columns: event_id, team, canonical_id, exp_min, is_out, season_mpg - all as of decision_ts (A11).
    Team membership comes from this frame, never from vendor_team (section 2.3 rule 3).
    Per team, over players with is_out == False and s = exp_min / sum(exp_min):
      cov_frac      = sum of s over players that have a mapped BBI row
      team_lebron   = sum(exp_min/48 * pts_lebron); team_o_lebron, team_d_lebron likewise        (I1, M1)
      rim, def_playmaking = sum(s * post_rim_deterrence), sum(s * post_defensive_playmaking)      (M2, M4)
      stopper       = mean post_perimeter_isolation_defense_pct of the 2 highest v_matchup_difficulty
                      among the 5 highest exp_min                                                 (M3)
      post_def      = max post_post_defense over bigs with exp_min >= 15                          (M5)
      creation_hhi, pass_hhi = sum(share^2), share = exp_min*load / sum(exp_min*load)             (R6)
      perim_lean    = sum(s * [g_bbi_shot_class == "PERIM"])                                      (B7)
      team_unc      = sum((exp_min/48)^2 * var_lebron * sd_Q^2)                                   (I6)
    Players without a BBI row enter with the mean of the rows below QUAL_MIN and var = tau2.
    If cov_frac < 0.6 every aggregate is NaN and bbi_team_prior = 1.
    """
    raise NotImplementedError


def leg_features(targets: pd.DataFrame, l1: pd.DataFrame, l2: pd.DataFrame, minutes: pd.DataFrame) -> pd.DataFrame:
    """L4: one row per (event_id, canonical_id, stat) with every section 6 column.

    targets columns: event_id, canonical_id, team, opp_team, stat in {PTS, REB, AST, PRA}, start_utc,
                     decision_ts, slate_date_et.
    Player columns: left join l1 on canonical_id. No row -> bbi_absent = 1, post = group prior, w = 0.
    Own-team and opponent columns: l2 on (event_id, team) and (event_id, opp_team).
    Shares (R5, P3), vacated terms (R7, P6), competition and vacancy (B5, B6, P7) come from `minutes`.
    Lineage columns: as_of_date, captured_at_utc, sha, FEATURE_VERSION, k-table hash, eligibility mode.
    Only columns in the schema allow-list are emitted (test T31).
    """
    raise NotImplementedError


def eligible_date(slate_date_et: str, start_utc, decision_ts, mode: str = "strict", root: Path = NORM_ROOT):
    """Latest snapshot date allowed for this event under A1 (strict) or A12 (same_day); None if there is none."""
    for d in sorted((x.name for x in Path(root).iterdir() if x.is_dir()), reverse=True):   # newest first
        if d > slate_date_et or not (Path(root) / d / "bball_index__lebron.parquet").is_file():
            continue
        cap = load_snapshot(d, str(root)).captured_at_utc
        same_day = mode == "same_day" and d == slate_date_et and cap + pd.Timedelta(minutes=30) <= decision_ts
        if (d < slate_date_et or same_day) and cap < start_utc and cap <= decision_ts:
            return d
    return None


def staleness(as_of_date: str, slate_date_et: str) -> float:
    """Rule A6: 1 up to 3 days old, exp(-(age-3)/3) after that, 0 from 9 days."""
    age = (pd.Timestamp(slate_date_et) - pd.Timestamp(as_of_date)).days
    return 0.0 if age >= 9 else 1.0 if age <= 3 else float(np.exp(-(age - 3) / 3.0))


def build(targets: pd.DataFrame, minutes: pd.DataFrame, mode: str = "strict") -> pd.DataFrame:
    """Entry point: pick the eligible snapshot per event, build or load L1, L2, L4."""
    out = []
    for (slate, start, dec), t in targets.groupby(["slate_date_et", "start_utc", "decision_ts"]):
        d = eligible_date(slate, start, dec, mode)
        if d is None:
            out.append(t.assign(bbi_absent=1, bbi_as_of_date=None))                  # prior-only rows
            continue
        snap = load_snapshot(d)
        mins = minutes[minutes["event_id"].isin(t["event_id"])]
        key = _cache_key("L4", snap.sha, FEATURE_VERSION, _frame_hash(t), _frame_hash(mins), mode)
        path = STORE / "L4" / slate / (key + ".parquet")
        if not path.exists():
            l1 = player_layer(snap, stale=staleness(d, slate))
            _atomic_write(leg_features(t, l1, team_layer(l1, mins), mins), path,
                          meta={"as_of_date": d, "sha": snap.sha, "mode": mode, "version": FEATURE_VERSION})
        out.append(pd.read_parquet(path))
    return pd.concat(out, ignore_index=True)


def _cache_key(*parts) -> str:
    return hashlib.sha256(json.dumps(parts, sort_keys=True, default=str).encode()).hexdigest()[:16]


def _frame_hash(df: pd.DataFrame) -> str:
    cols = sorted(df.columns)
    h = pd.util.hash_pandas_object(df[cols].sort_values(cols).reset_index(drop=True), index=False)
    return hashlib.sha256(h.values.tobytes()).hexdigest()


def _atomic_write(df: pd.DataFrame, path: Path, meta: dict) -> None:
    """Write once, under STORE only. Never overwrite. Temp file + os.replace."""
    path = Path(path).resolve()
    if STORE.resolve() not in path.parents:
        raise ValueError(f"refusing to write outside {STORE}")
    if path.exists():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(f".{os.getpid()}.tmp")
    df.to_parquet(tmp, index=False)
    os.replace(tmp, path)
    path.with_suffix(".meta.json").write_text(json.dumps(meta, sort_keys=True, default=str))
```

### 8.2 Inputs, outputs and caching

| Function | Input | Output | Cache |
|---|---|---|---|
| `load_snapshot` | `as_of_date` | `Snapshot` (505-row merged frame, capture time, 3 hashes) | In-process `lru_cache`, 8 dates |
| `player_layer` (L1) | `Snapshot`, `k` table, staleness factor | One row per player: `g_`, `z_`, `post_`, `w_`, `var_`, loads | Parquet under `store/bbi/L1/<as_of_date>/<key>.parquet`. Key = hash of the three file hashes, `FEATURE_VERSION`, `k` table, staleness |
| `team_layer` (L2) | L1 + point-in-time `minutes` frame | One row per event × team | Not cached alone; it changes with every injury edition and is cheap |
| `leg_features` (L4) | targets, L1, L2, `minutes` | One row per event × player × stat, §6 columns + lineage | Parquet under `store/bbi/L4/<slate>/<key>.parquet`. Key adds hashes of the targets and minutes frames and the mode |
| `build` | targets, `minutes`, mode | Concatenated L4 | Reads L4 if the key exists |

Properties to keep: raw captures are append-only and hashed, so a cache entry can never go stale: new content produces a new key. Nothing is overwritten. The module imports nothing from the app, recorder, gate or placer, opens no database, and takes expected minutes and availability as an argument instead of fetching them, which keeps A11 testable.

## 9. Unit-test plan

Fixtures: (a) the three real Dec 26 files, read-only, for golden values; (b) small synthetic frames under `tmp_path` for failure cases. Golden values are [C] from this session. Tolerances in brackets.

| # | Test | Expected |
|---|---|---|
| T1 | `parse_number` | `"1,035"` → 1035; `+5.36` → 5.36; `100%` → 100; `-0.00` → 0.0; `-` → NaN |
| T2 | CRLF | Last header is `Defensive Talent Grade pct` with no `\r`; 505 rows per file |
| T3 | Vendor id | `/nba/player/PVDSJ6?season=2026-27` → `PVDSJ6`; all 505 match `^P[A-Z0-9]{5}$` |
| T4 | Three-file join | One id set; shared columns equal. Changing one `min` in a copy of the defensive file raises `SnapshotError` |
| T5 | F4 identity | Wembanyama 5.36 + 3.22 = 8.58; real file max gap 0.01. A fixture with gap 0.05 raises |
| T6 | F3 WAR alarm | Antetokounmpo: 923 × (0.0015375 + 0.00062342 × 4.99) = 4.29 against 4.3. Real file: 504 of 505 within 0.1 |
| T7 | F2 grade bins | 97 → A+, 96 → A, 80 → A−, 79 → B+, 74 → B+, 73 → B, 53 → C+, 52 → C, 26 → D, 25 → D−, 20 → D−, 19 → F. All 7 grade columns of the real files agree |
| T8 | F1 monotone | For each of the 15 numeric metrics, sorting by value gives non-decreasing `pct` |
| T9 | Missing | `-` → NaN, never 0. Real counts: Post Defense 66, Self-Created Efficiency 28, Rim Shot Making 22, Rim Shot Creation 22, Playmaking 15, Help Defense 11 |
| T10 | Roles | `Shot Creator • Anchor Big` → (Shot Creator, Anchor Big); `Low Minute` → (Low Minute, NaN). Real file: 13 offensive, 7 defensive labels. Every non-Low-Minute label is a key of `OFF_GROUP` and `SHOT_CLASS`; a new vendor label fails the test |
| T11 | Archetype | `On-Ball Big` → on-ball True, size Big. `Low Minute` → both null. Real file: 112 Low Minute rows, max 99 minutes |
| T12 | Team source | Vendor `LAC/DEN` → latest token DEN. A player whose vendor team is DEN and roster team is LAC (the Nnaji case) is aggregated under LAC |
| T13 | Standardise | Real file: 341 qualified rows; Overall Shot Creation mean −0.244, SD 0.923 [0.002]; Dončić z = (2.67 + 0.244) / 0.923 = 3.157 [0.01] |
| T14 | Gravity cap | Ty Jerome's 10.93 is capped to the 99th percentile of the qualified set, between 4.7 and 5.1 |
| T15 | Shrink | z = 2.0, n = 250, k = 250, prior 0.4 → w = 0.5, post = 1.2, var = 0.5. Missing value → w = 0, post = prior, var = 1 |
| T16 | Prior | Group z = (1, 2, 3) → leave-one-out priors (2.5, 2.0, 1.5). Single-member group falls back to the defensive group. Self-Created Efficiency under 200 minutes → w = 0 |
| T17 | Strict | Snapshot dated the slate date is not joined |
| T18 | Capture time | Capture at or after `start_utc`, or after `decision_ts`, is not joined |
| T19 | Same-day buffer | Capture 10 minutes before the decision is not joined; 31 minutes before is |
| T20 | Poison | Perturb every value in snapshots dated on or after the slate → L4 output byte-identical |
| T21 | Mutation | Change the target game's box-score minutes and stats → L4 output byte-identical |
| T22 | Mixed capture | `lebron` from day `d` with grades from `d−1` raises `SnapshotError` |
| T23 | Staleness | Ages 1, 3, 4, 6, 9 days → 1, 1, 0.717, 0.368, 0 [0.001] |
| T24 | Through-game | Team `Σ min` = 240 × 31 when our schedule says 30 games → abort. 240 × 29 → flag `through = d−2` |
| T25 | Creation share | Lakers with season minutes as `exp_min`: `Σ e·L` = 14,585.27; Dončić 0.288, Reaves 0.216; Reaves Out → Dončić 0.367 [0.001]; shares sum to 1 |
| T26 | HHI | Same weights: NYK 0.175, IND 0.105 [0.001] |
| T27 | Team sums | With `k = 0` and season minutes rescaled so each team's `exp_min` sums to 240: `team_d_lebron` = +4.30 (BOS), −4.23 (MIL) [0.02]. This equals 5 × the minutes-weighted mean D-LEBRON |
| T28 | Coverage | Team with 55% of expected minutes lacking BBI rows → aggregates NaN, `bbi_team_prior = 1`. Absent player → `bbi_absent = 1`, w = 0, post = prior, not 0 |
| T29 | Rim lean | Real file regression: slope 0.734, intercept 0.002 [0.005], n = 341 |
| T30 | Cache | Same inputs → same key and no recompute (assert with a call counter). A different file hash or `FEATURE_VERSION` → a different key. `_atomic_write` refuses a path outside `STORE` and never overwrites |
| T31 | Allow-list | An unexpected `v_` column is ignored and logged; a missing expected column raises |
| T32 | Projection join | Against `data/predictions/nba_2026-12-26.json`: 267 of 286 `athlete_id` values join; no duplicates |

T1–T12 and T32 are ingest tests and should also run daily as drift alarms. T17–T22 are the leak gate.

## 10. Freebuff backtest job: incremental calibration lift over the market baseline

### 10.1 Design problem

`HARNESS_CONTRACT.md` requires full multi-season walk-forward folds as the primary window [V]. The real feed has one day of history and cannot be backdated (A8). Floor legs are also a low-power place to *estimate* a role effect (§10.4). The job resolves both with two estimands and four stages.

**Estimands**

- **E1, distribution level (primary).** On every player-game with a market main line, does adding BBI terms to a market-anchored count distribution improve the out-of-sample count log score? This uses all the data and has the power.
- **E2, leg level (the calibration the engine uses).** On floor legs with a real market quote, does the model with BBI terms beat the recalibrated market?

**Stages**

| Stage | Feature source | Window | What it can show | Label |
|---|---|---|---|---|
| S0 plumbing | Real Dec 26 snapshot | none (no outcomes) | §9 tests pass; coverage per slate | — |
| SP proxy | Box-score proxies of the §6 families, built point-in-time from our own data | 2023-24 → 2024-25; 2023-24..2024-25 → 2025-26; 2026-27 to date | Whether the feature *families* add anything to the market. Says nothing about BBI's own numbers | `PROXY` |
| SF prior-season finals | BBI final tables of season `S−1` feeding season `S` (needs decision D1) | same folds | Whether BBI's role and talent descriptors add anything | `REVISED_DATA` |
| SL live forward | Daily snapshots, strict eligibility, spec frozen first | slates from 2026-12-27 | The only test of the live feed | — |
| SR retro kill-screen (optional) | Dec 26 snapshot on Oct–Dec 2026 games | never gate-eligible | One inference only: a feature with no lift *even with future information* is dropped from SL. A positive result means nothing | `LOOKAHEAD` |

Proxies for SP: shot class from trailing three-point-attempt share and free-throw rate; creation share from trailing share of team `FGA + 0.44·FTA + TOV`; pass share from trailing assist share; big flag from position and trailing rebound share; opponent defence from trailing points allowed per possession. All trailing windows end before the target game.

### 10.2 Market baseline and lift, defined

Let `q` be the market probability of the leg's side at the decision time: Kalshi mid where the leg is a Kalshi market, otherwise the median proportional no-vig probability across at least two books (CLA-041 §3 definition [R]).

```
M0   (market baseline)      logit p = a[stat, band] + c[stat] · logit(q)            fitted on earlier slates only
M1   (market + BBI)         M0 + γ[group] + β' f                                    f = standardised section 6 features, ridge
M0+  (market + incumbent)   M0 + d · logit(p_incumbent)
M1+  (all three)            M0+ + γ[group] + β' f
```

- **Incremental calibration lift** = paired difference `LL(M1) − LL(M0)` on test folds (negative is better), with ΔBrier, ECE (10 bins) and the calibration gap `mean(y) − mean(p)` per stat × band × group.
- `M1+ − M0+` answers the engine's question: does BBI add anything once the incumbent projection is already in?
- M0 is the *recalibrated* market on purpose. Beating raw `q` can be done by fixing its favourite-longshot bias alone and proves nothing about the feed.

For E1 the baseline is a negative-binomial count distribution whose mean is solved from the book's main line and no-vig over probability, with dispersion pooled by stat and fitted on earlier slates (the CLA-010 §3.3 baseline applied to players). The challenger adds BBI terms: `log α_i = γ0 + γ1·log μ_i + γ[shot class] + β_V' v_i` and `log μ_i = log μ_mkt,i + δ' m_i`.

### 10.3 Queue brief (copy-ready; register through `queue_lock.py`, validate with `validate_queue_brief.py --strict`)

```text
FBQ-<next>: Basketball Index role and matchup features - incremental calibration lift over the market
baseline on NBA floor legs. Spec: research/claude_architect/reports/cla-047_basketball_index_feed__feature_engineering___cod.md

## Objective / Hypothesis
Measure whether the section 6 feature families add calibration over the market baseline for NBA player
points, rebounds, assists and PRA. Pre-registered hypotheses (all others are exploratory):
  H1 (points, dispersion): with the market-anchored mean held fixed, the fitted dispersion differs by shot
     class, PERIM > MIXED > RIM, and the count log score improves over the pooled-dispersion baseline.
  H2 (rebounds, mean): the market residual of rebounds rises with rebound vacancy (B6) and falls with
     rebound competition (B5).
  H3 (assists, mean): the market residual of assists rises with pass share (P3) and falls with finishers
     lost (P7).
Null expectation: no lift. Related mean features were rejected before (CLA-006 section 1.2).

## Data & Fixed Split
Stages S0, SP, SL always; SF only if prior-season BBI finals have been captured; SR optional.
Folds (strict chronological, frozen_evaluator check-split must pass): train 2023-24 -> test 2024-25;
train 2023-24..2024-25 -> test 2025-26; 2026-27 to date as a third test block with the 2025-26 fit frozen.
SL: slates from 2026-12-27, features from research/dispersion_engine/fusion/bbi.py build(mode="strict").
Exclude 2026-11-28 and 2026-11-29. ET slate dates. Decision time T = tip - 30 min; sensitivity T - 6 h.
Outcomes and lines: confirm paths in step 0 and list them in the report (candidates named by earlier
specs: research/freebuff_runs/fs_nba_base.parquet, the Odds API historical prop tables of CLA-041, the
December 2026 Kalshi real-ask ledger). Use an explicit column allow-list; never min_actual, margin_actual
or pace_game. Availability and expected minutes strictly as of T (CLA-011 section 6).
E1 rows: every player-game with a main prop line from at least two books.
E2 rows: fixed ladder PTS 10/15/20/25/30+, REB 4/6/8/10/12+, AST 2/4/6/8/10+, PRA where quoted; keep legs
with market q in [0.75, 0.97] on the YES side. Report NO-side ceiling legs separately, not in the gate.
Models: M0, M1, M0+, M1+ of spec section 10.2; ridge penalty and all standardisation fitted on earlier
slates only. Write PREREG.md (hypotheses, features, folds, gates) and log its sha256 before any scoring.

## Output Artifacts
research/freebuff_runs/fbq<NNN>_bbi_lift/: PREREG.md; coverage.csv (per slate: legs, joined, bbi_absent,
team cov_frac); preds_<stage>.parquet with columns outcome, date, p_market, p_model, p_close, fee_type,
split, gid, plus stat, line, side, stage, variant, off_group, shot_class, bbi_w, bbi_absent;
e1_scores.csv (count log score, CRPS, PIT deciles, fitted gamma by shot class with CI, per fold);
metrics.json (per stage x variant x stat x band x group: n, clusters, LL, Brier, ECE, gap, Wilson CI,
paired deltas with game-cluster and date-cluster bootstrap CI, B = 2000); report.md.
Every variant, including discards and crashes, goes through frozen_evaluator.py eval/log so that
experiment_log.jsonl counts it. Finish with verify_study_evidence.py and blind_recompute.py.

## Pass/Fail Gate
G0 data: section 9 tests T1-T32 pass; SL coverage of E2 legs >= 95%.
G1 leak: T17-T22 pass; check-split clean; SR rows never enter a gate.
G2 E1: count log score of the challenger better than the pooled baseline with 95% CI excluding 0 under
   both clusterings on each full-season fold, same sign on 2026-27; gamma[PERIM] - gamma[RIM] > 0 with CI
   excluding 0 (H1).
G3 E2 lift: LL(M1) - LL(M0) < 0 with CI upper bound < 0 under both clusterings on each full-season fold;
   LL(M1+) - LL(M0+) CI upper bound <= +0.0005.
G4 E2 calibration: every stat x band x group cell with n >= 500 has abs(gap) <= 2 pp under M1, and no
   cell that passes under M0 fails under M1.
G5 multiplicity: Benjamini-Hochberg q <= 0.05 over every variant in experiment_log.jsonl.
G6 forward: SL reproduces the G2 sign once each shot class has >= 1,100 lined player-games; E2 cells are
   labelled TOO SHORT below the sample sizes of spec section 10.4.
Verdicts: PROMOTE_CANDIDATE (G0-G5 on SF or SL), PROXY_ONLY (passes on SP only: supports buying or
capturing more data, no claim about the feed), NO_LIFT, TOO_SHORT. No ROI or edge claim from this study;
money at real asks with the exact fee is a separate brief.

## Hard Limits
Research only. Never open master.db, odds_hist.db, pm.db, snapshots.db or WAL files. No production
edits, no daemon restarts, no orders or RFQs, no git push. Write only under the study folder and
research/dispersion_engine/fusion/store/. nice -n 15 with OMP/OPENBLAS/MKL/NUMEXPR threads capped at 2.
Fixed seeds. Never join the 2026-12-26 snapshot, or any later one, to a game on or before its own date
outside stage SR, and label every SR row LOOKAHEAD.
```

### 10.4 Power [C on P]

**E2, leg level.** For a calibration gap `δ` in one group of floor legs at `p = 0.85`, 80% power, two-sided 5%, design effect 1.5 (about six floor legs per game, intra-game correlation 0.1 [P]):

```
n = (1.96 + 0.84)² · p(1 − p) · 1.5 / δ²  =  1.50 / δ²        two-group difference: double it
```

| Gap δ | Legs, one group | Legs per group, two-group contrast |
|---:|---:|---:|
| 2 pp | 3,750 | 7,500 |
| 3 pp | 1,670 | 3,330 |
| 4 pp | 940 | 1,870 |

Supply, scaled from the single Dec 26 slate of §7.1 to the 774 games left (CLA-010 §7 [R]). One slate is a thin basis, so treat these as rough:

| Cell (one rung) | Per game | Rest of season | Smallest gap detectable |
|---|---:|---:|---|
| Assists 2+, Primary Ball Handlers | 1.75 | about 1,350 | about 3.5 pp |
| Rebounds 4+, Anchor Bigs | 1.4 | about 1,060 | about 4 pp |
| Points 10+, `PERIM` | 0.4 | about 290 | none useful |
| Points 10+, `RIM` | 0.1 | about 100 | none useful |

Adding rungs raises the counts but rungs of one player-game are strongly correlated, so effective sample grows much less. Even two full prior seasons (2,460 games) give only about 310 `RIM` points legs at this rung. **H1 cannot be tested on floor legs alone, in any window.**

**E1, distribution level.** The information on a log-SD parameter is about 2 per observation (CLA-010 §7), so a contrast between two classes needs `n ≈ 7.84 / b²` player-games per class, where `b` is the difference in log SD.

| Case | `b` | Player-games per class |
|---|---:|---:|
| Market ignores shot profile entirely (§7.2: `ln(1.078/0.908)`) | 0.172 | about 270 |
| Market prices half of it | 0.086 | about 1,060 |
| Market prices three quarters | 0.043 | about 4,200 |

Count data and repeated games by the same player inflate these by a factor I put at 2–4 [P]; the analysis must include a player random effect, because a class effect is a between-player effect (about 60 `RIM`-class and 180 `PERIM`-class players in this snapshot). Even so, E1 is reachable: thousands of lined player-games per class per season on the proxy stage, and several hundred per class per month forward.

## 11. Work orders

IDs are provisional. Rules for all: additive files only under `research/dispersion_engine/fusion/` and the study folder; no database; fixed seeds; tests use `tmp_path`.

| Pri | ID | Tier | Deliverable | Acceptance |
|---|---|---|---|---|
| P0 | C47-01 | Owner + Data Guardian | Decisions D1–D3 below; manifest gains `season`, `vendor_asof`, page filters | Written list of pages added; first 06:15 PT capture recorded |
| P0 | C47-02 | OpenCode | `fusion/bbi_schema.py`: allow-list of the normalized names in §1.2, asserted against parquet metadata; ingest tests T1–T12, T32 | Every name resolves or the run aborts; this report's [C] values confirmed or corrected in a note |
| P0 | C47-03 | OpenCode | `fusion/bbi.py` L1 path: load, validate, roles, standardise, shrink; T13–T16, T29 | Golden values pass on the real Dec 26 files |
| P0 | C47-04 | OpenCode | Eligibility, staleness, through-game check; T17–T24 | Leak gate passes; a capture after tip is never joined |
| P1 | C47-05 | OpenCode | L2 and L4: `team_layer`, `leg_features`, cache; T25–T28, T30, T31 | Lakers, NYK, IND, BOS, MIL golden values pass |
| P1 | C47-06 | OpenCode | Snapshot differencing of `min` for R8 and R9 (shared with CLA-010 C10-05) | Negative increment logs a restatement; no window with fewer than 2 snapshots |
| P1 | C47-07 | Freebuff | The §10.3 job, stages S0 and SP first | PREREG hash precedes scoring; verifier and blind recompute pass |
| P2 | C47-08 | Freebuff | Fit the `k` table once 15 snapshots exist: regress each metric's later value on its earlier value by minutes band | `k` per metric with a range; refuses fewer than 30 players per band |
| P2 | C47-09 | Freebuff | Stage SF, if D1 is approved | Rows labelled `REVISED_DATA`; rookies handled as `bbi_absent` |

C47-06 is time-critical in the same way as capture: minutes volatility exists only for days on which two consecutive snapshots exist.

## 12. Decisions, unverified items and risks

**Owner decisions**

| # | Decision | Why it matters |
|---|---|---|
| D1 | One-time capture of the three pages for seasons 2023-24, 2024-25 and 2025-26 (the URL carries `?season=`), subject to the vendor's terms (CLA-006 B4 is still open) | The only route to a multi-season test of BBI's own numbers (stage SF) |
| D2 | Add pages to the daily capture: rebounding talent, shooting and three-point talent, any usage or shot-frequency table, team and positional matchup tables | Usage and rebounding are requested by this brief and absent from the capture. Each day not captured is lost |
| D3 | Move the capture to 06:15 PT or earlier and record the vendor's as-of time | Keeps the same-day tier usable; makes the information set explicit |
| D4 | Confirm `research/dispersion_engine/fusion/bbi.py` as the module's home | CLA-010 proposed the directory; it does not exist yet [R] |
| D5 | Accept that leg-level calibration this season can detect only gaps of about 3.5–4 pp, and that the dispersion test (E1) is the primary evidence | Sets expectations before the job runs |

**Not verified in this work**

- No parquet was opened. Normalized names follow the naming rule and match on column count only.
- The Python in §8 was never run. It was written against pandas semantics from memory.
- No outcome, line or price data was read. Every probability effect in §7 is arithmetic on assumed inputs: shot mixes, accuracies, the 60% field-goal share of variance, a 22-point scorer with SD 8, elasticity 0.3, margin SD 13, league rating 115, design effect 1.5.
- Vendor metric definitions, the vendor's update time, and whether historical seasons are restated.
- The 456-games figure and the 774-games-left figure are quoted from CLA-010.
- The paths of the market and outcome tables named in §10.3.
- Supply rates in §10.4 come from one slate.

**Main risks**

1. **The honest prior is no lift.** The feed describes talent and role, which books and Kalshi already price. Shot-class dispersion is the one new angle, and the market may price that too.
2. **Double counting.** The incumbent projection already encodes scoring, assist and rebound rates. Always report `M1+ − M0+`, not only `M1 − M0`.
3. **Proxy drift.** Stage SP tests our proxies, not BBI. A `PROXY_ONLY` verdict supports buying or capturing data; it is not evidence about the feed.
4. **Vendor changes.** A silent redefinition or re-basing of the percentile scale would shift features. T6–T8 run daily to catch this, and §5.1 standardisation removes dependence on the vendor's reference population.
5. **Role labels move.** Archetype and role are season-to-date classifications and will flip for players near a boundary. R8 turns that into a feature, but group priors will be noisy early in a season.
6. **Many cells.** Four stats, several bands, six groups and 48 features invite false positives. Keep the three pre-registered hypotheses and count every variant.

## Appendix A. Reproducing the [C] values

`jq -f` and `--slurpfile` were blocked in this sandbox, so the programs were passed inline. The per-column profile is saved as `research/claude_architect/reports/CLA-047_scripts/q01_profile.jq`:

```bash
sed 's/"\([0-9]*\),\([0-9]*\)"/\1\2/g' data/_guardian_paid_feeds/bball_index/2026-12-26/lebron_2026-12-26.csv \
  | jq -R -s -f research/claude_architect/reports/CLA-047_scripts/q01_profile.jq
```

The saved program strips the CRLF endings itself. The joined analyses all start from the same loader, with the three files concatenated on stdin after the same `sed`:

```jq
def num: if . == null then null else (gsub("[%+,]"; "") | (try tonumber catch null)) end;
gsub("\r"; "") | split("\n") | map(select(length > 0)) | map(split(","))
| reduce .[] as $r ({tabs: []};
    if $r[0] == "rank" then .tabs += [{h: $r, rows: []}] else .tabs[-1].rows += [$r] end)
| .tabs | map(. as $t | $t.rows | map(. as $r
    | reduce range(0; $t.h | length) as $i ({}; .[$t.h[$i]] = $r[$i])
    | .id = (.player_url | capture("/nba/player/(?<id>[^?]+)").id)))
```

That yields one array of row objects per file, keyed by vendor id. Each number in this report is then a short expression over those arrays:

| Value | Expression |
|---|---|
| Percentile monotonicity (F1) | sort by value; count positions where the value rises and `pct` falls |
| WAR formula (F3) | least squares of `WAR` on `min` and `min × LEBRON`, no intercept |
| Team sums (F15, T27) | group by the last token of `team`; `Σ min·x / Σ min`, times 5 for LEBRON columns |
| Correlations (F6, F7) | Pearson, rows with `min ≥ 400` (256 rows) |
| Standardisation constants (§5.1) | mean and SD (n − 1) over rows with `min ≥ 200` (341 rows) |
| Creation share and HHI (T25, T26) | `min × (Overall Shot Creation + 2)` over the team total |
| Projection join (§2.2, §7.1) | crosswalk CSV columns 8 and 13 (vendor id, canonical id) against `players[*].athlete_id`; `P(Y ≥ k) = 1 − Σ pmf[0..k−1]` |

The module in §8 replaces all of this; ticket C47-02 should reproduce the table above with pandas and record any difference.

