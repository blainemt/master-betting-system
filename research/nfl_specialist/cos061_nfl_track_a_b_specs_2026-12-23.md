# CoS-061 — NFL Domain Spec & Data Audit: Track A (game-script PROE & rotation trees) and Track B (coverage/pressure × target profile)

NFL Specialist, Wed Dec 23 2026 (PT). Read-only audit; no live DB opened, no tracked source touched. All inspection ran under `nice -n 15` with column projection. Working scripts and raw outputs: `/workspace/ns7_cos061/` (headers.txt, audit_out.txt, trackA*_out.txt, trackB*_out.txt). Every number below comes from those runs.

## 1. Data audit

### 1.1 On disk
Main cache for play-level data: `/workspace/nfl_cos050_051/raw/` (pulled Dec 22 21:34 PT).

| Dataset | Path | Coverage found | Notes |
|---|---|---|---|
| PBP | `/workspace/nfl_cos050_051/raw/play_by_play_{2023,2024,2025,2026}.csv.gz` | 2023–2025: weeks 1–22, 285 games each; 2026: weeks 1–15, 224 games. 372 columns | All requested PROE/situation columns present in every season: `pass_oe`, `xpass`, `pass`, `score_differential`, `wp`, `qtr`, `game_seconds_remaining`, `down`, `ydstogo`, `yardline_100`, `pass_location`, `pass_length`, `air_yards`, `yards_after_catch`, `qb_hit`, `sack`, `qb_scramble`, `qb_dropback`, `receiver_player_id`, `rusher_player_id`, `passer_player_id`, `posteam`, `defteam`, `drive`, `fixed_drive`, `fixed_drive_result`, `spread_line`, `total_line`. `pass_oe` null on 23.6–26.5% of all rows (non-scrimmage plays). |
| PBP team aggregates | `data/raw/nfl_v2/v3/pbp_teams.csv` (+ `pbp_seasons/pbp_teams_20{20..26}.csv`) | 2020–2026 | Only 8 cols: `game_id, posteam, defteam, epa, plays, pass_epa, pass_plays, qb_dropback`. No situation splits. |
| Participation | `/workspace/nfl_cos050_051/raw/pbp_participation_2025.csv` | **2025 only on disk** (45,184 rows, 285 games, weeks 1–22). 2023/2024 participation **not on disk** | 26 cols incl. `offense_formation`, `offense_personnel`, `defenders_in_box`, `defense_personnel`, `number_of_pass_rushers`, `offense_players`, `defense_players`, `n_offense`, `n_defense`, `ngs_air_yards`, `time_to_throw`, `was_pressure`, `route`, `defense_man_zone_type`, `defense_coverage_type`. Join to PBP on `nflverse_game_id`+`play_id`: 100% of 2025 scrimmage plays matched. On pass plays non-null: coverage type 99.92%, man/zone 99.92%, `was_pressure` 100%, `route` 90.62%, `time_to_throw` 92.98%, **`ngs_air_yards` 0% (column is entirely empty — use PBP `air_yards`)**. Coverage labels: COVER_3 5,414; COVER_2 4,537; COVER_1 4,422; COVER_4 1,985; COVER_6 1,075; 2_MAN 904; COVER_0 792; COVER_9 501; COMBO 69; BLOWN 23. Man 6,118 / zone 13,604 pass plays. |
| FTN charting | `/workspace/nfl_cos050_051/raw/ftn_charting_{2023,2024,2025,2026}.csv` | 2023–2025 weeks 1–22; 2026 weeks 1–15 (224 games). 29 cols | Has `n_blitzers`, `n_pass_rushers`, `n_defense_box`, `n_offense_backfield`, `is_play_action`, `is_screen_pass`, `is_rpo`, `is_motion`, `is_contested_ball`, `is_drop`, `is_throw_away`, `qb_location`, `starting_hash`, `read_thrown`, `is_catchable_ball`. **No `is_blitz` column — derive `n_blitzers >= 1`** (2025 n_blitzers: 0 → 40,768; 1 → 4,627; 2 → 1,645; 3 → 261; 4 → 15). Join key `nflverse_game_id`+`nflverse_play_id`, 0 duplicate keys. Match rate on scrimmage plays: 97.83% (2023), 100% (2024, 2025, 2026); on dropbacks 99.99%. |
| NextGen Stats | `/workspace/nfl_cos050_051/raw/ngs_{receiving,passing,rushing}.csv.gz` | Seasons 2016–2026; **2026 weeks 0–15 present in all three** | receiving: `avg_cushion`, `avg_separation`, `avg_intended_air_yards`, `percent_share_of_intended_air_yards` (100% non-null 2026 wk>0). passing: `avg_time_to_throw`, `aggressiveness`, `avg_intended_air_yards`. rushing: `efficiency`, `avg_time_to_los`, `rush_yards_over_expected_per_att`, and **`percent_attempts_gte_eight_defenders`** (the column is not named `..._in_box`). NGS `week = 0` rows are season totals — exclude them from lagged features. |
| Snap counts | `data/raw/nfl_v2/snap_counts_{2020..2026}.csv`; copies in cos050 raw for 2025/2026 | 2026 weeks 1–15 (20,917 rows) | Keyed by `pfr_player_id`; 100% of 2026 snap `pfr_player_id` map to `players.csv.pfr_id`. |
| Depth charts | `/workspace/nfl_cos050_051/raw/depth_charts_{2025,2026}.csv` | 2026: `dt` 2026-03-22T06:38:42Z → 2026-12-22T17:01:11Z, 360 distinct snapshots | Timestamped (`dt`), so as-of joins are possible: `pos_abb`, `pos_slot`, `pos_rank`, `gsis_id`, `espn_id`. |
| Injuries | `/workspace/nfl_cos050_051/raw/injuries_{2025,2026}.csv`; ESPN snapshots `data/raw/nfl_v4/injuries_current_*.json` (latest 20261223T1442Z = 06:42 PT) | 2026 weeks 1–15 | Weekly report; `report_status` ∈ Out/Doubtful/Questionable/null. No intra-week timestamp in the nflverse file — use ESPN snapshot file time for as-of. |
| Weekly rosters | `data/raw/nfl_v4/roster_weekly_2026.csv`; cos050 raw 2024–2026 | 2026 weeks 1–16 | `status` ∈ ACT/DEV/RES/INA/CUT/... |
| Schedules/lines | `data/raw/nfl_games.csv` | includes 2026 | `spread_line`, `total_line`, moneylines, `roof`, `temp`, `wind`, QB ids. These are closing lines: fine for historical labels, but for live decisions use a timestamped pregame snapshot < decision time. |
| Player weekly stats | `data/raw/nfl_week_{2020..2026}.csv` | — | 150 cols, player-week box stats; no play-level situation fields. |
| Players | `/workspace/nfl_cos050_051/raw/players.csv` | — | ID crosswalk `gsis_id`, `pfr_id`, `espn_id`, `pff_id`; height/weight. |

`data/raw/nfl_box` and `data/raw/nfl_factors` only hold `ARCHIVED_TO_DRIVE.md` (offloaded to Drive 2026-11-22).

### 1.2 nflverse release HEAD checks (curl -sIL, Dec 23 ~11:45 AM PT)
Base `https://github.com/nflverse/nflverse-data/releases/download/`

| Asset | HTTP | Size |
|---|---|---|
| pbp_participation/pbp_participation_2022.csv | 200 | 22,245,804 |
| pbp_participation/pbp_participation_2023.csv / .parquet | 200 | 49,967,956 / 4,700,238 |
| pbp_participation/pbp_participation_2024.csv / .parquet | 200 | 49,688,308 / 4,644,767 |
| pbp_participation/pbp_participation_2025.csv / .parquet | 200 | 49,094,943 / 4,741,443 |
| **pbp_participation/pbp_participation_2026.csv / .parquet** | **404 / 404** | — |
| ftn_charting/ftn_charting_2026.csv | 200 | 6,460,084 |
| nextgen_stats/ngs_{receiving,passing,rushing}.csv.gz | 200 | 1,059,271 / 629,708 / 353,566 |
| snap_counts/snap_counts_2026.csv | 200 | 1,885,759 |
| depth_charts/depth_charts_2026.csv | 200 | 90,513,771 |
| pbp/play_by_play_2026.csv.gz / .parquet | 200 | 15,653,502 / 17,783,696 |
| weekly_rosters/roster_weekly_2026.csv | 200 | 13,063,666 |
| injuries/injuries_2026.csv | 200 | 570,660 |

**2026 participation gap: confirmed.** Coverage shell, man/zone, `was_pressure`, `route` and personnel-on-field are unavailable for 2026 from nflverse. 2023/2024 participation is free and downloadable (parquet ≈ 4.7 MB each) if Tier 2 needs more than 2025.

Other free sources (HEAD only): Pro-Football-Reference `/years/2026/passing_advanced.htm`, `receiving_advanced.htm`, `defense_advanced.htm` → **403** each (not usable by plain fetch). ESPN scoreboard API → 200 (schedule/status only; no coverage charting).

**Free, reliable 2026 proxies:** FTN 2026 (`n_blitzers`, `n_pass_rushers`, `n_defense_box`, `is_contested_ball`, `is_screen_pass`, `is_play_action`), PBP 2026 (`air_yards`, `pass_location`, `qb_hit`, `sack`, EPA), NGS 2026 (cushion, separation, aDOT, time to throw, 8+ box share), snap counts, timestamped depth charts. **Not free/available for 2026:** true coverage shell, man/zone, route, slot-vs-wide alignment, NGS `was_pressure`.

### 1.3 Team codes and join keys
- Team codes are identical across PBP, snaps, NGS, depth charts and `nfl_games.csv`: 32 codes using **`LA`** and **`JAX`** (no `LAR`/`JAC`). Normalize any external `LAR→LA`, `JAC→JAX`, `WSH→WAS` before joining.
- PBP ↔ FTN: `game_id`=`nflverse_game_id`, `play_id`=`nflverse_play_id`. PBP ↔ participation: `game_id`=`nflverse_game_id`, `play_id`.
- Player IDs: PBP/NGS/depth/injuries/rosters use `gsis_id` (e.g. `00-0023459`); snaps use `pfr_player_id` → map via `players.csv.pfr_id → gsis_id`.
- NGS is weekly: join on `season, week, player_gsis_id`; use only weeks strictly before target week.

## 2. Track A — Game-script PROE & snap/rotation trees

### 2.1 Definitions
- Scrimmage play: `play_type ∈ {pass, run}` and `xpass` not null. Kneels/spikes are already separate `play_type`s.
- **PROE = `pass_oe` = (`pass` − `xpass`) × 100** (verified correlation 1.0). `pass` counts scrambles as passes (mean `pass` 0.605 vs `play_type=='pass'` 0.573).
- Score state from offense view: Trailing `score_differential <= -7`; Neutral `-6..+6`; Leading `>= +7`. Neutral-WP subset: `wp ∈ [0.20, 0.80]`; early-down = `down ∈ {1,2}`.
- Pregame script inputs (strictly before decision time): team spread `s_team` = `spread_line` if home else `−spread_line` (positive = favored; PBP and nfl_games spread agree on 100% of rows), team implied total = (`total_line` + `s_team`)/2.

### 2.2 Empirical check (2023–2026, 132,277 scrimmage plays)
Pass rate / xpass / PROE by state (pooled):

| State | plays | pass rate | xpass | PROE |
|---|---|---|---|---|
| Leading | 26,103 | 0.480 | 0.515 | −3.47 |
| Neutral | 66,712 | 0.562 | 0.604 | −4.17 |
| Trailing | 39,462 | 0.653 | 0.701 | −4.83 |

Same ordering every season (e.g. 2026: Leading 0.477, Neutral 0.559, Trailing 0.647). **Raw pass rate shifts ~17 points Trailing→Leading, but PROE shifts only ~1.4 points**: the script effect on play mix is mostly captured by `xpass` (situation), and team intent beyond situation barely moves with score. Early-down neutral-WP pass rates are flat across states (Leading 0.538, Neutral 0.517, Trailing 0.522).

Share of a team's plays in each state, by pregame team spread:

| Pregame spread | Leading | Neutral | Trailing | plays |
|---|---|---|---|---|
| dog 7+ | 0.065 | 0.446 | 0.489 | 19,688 |
| dog 3–6.5 | 0.125 | 0.491 | 0.384 | 37,868 |
| pick'em (−2.5..2.5) | 0.178 | 0.542 | 0.280 | 24,126 |
| fav 3–6.5 | 0.279 | 0.540 | 0.181 | 33,488 |
| fav 7+ | 0.376 | 0.479 | 0.144 | 17,107 |

Team plays per game: mean 61.3; correlation with team implied total 0.106, with game total 0.054, with team spread 0.092 (weak — pace/opponent pace matter more than lines).

RB carry share by state, role = lagged (leader in carries over prior games same season, prior season fallback):

| State | RB1 | RB2 | other (incl. QB runs) |
|---|---|---|---|
| Leading | 0.460 | 0.235 | 0.304 |
| Neutral | 0.512 | 0.221 | 0.268 |
| Trailing | 0.459 | 0.212 | 0.329 |

By situation (lagged role): early down RB1 0.519; goal line `yardline_100<=5` RB1 0.500; red zone 6–20 RB1 0.470; 3rd/4th down RB1 0.296, other 0.475.

Stability / out-of-sample (lagged = same team, prior games back to previous season; evaluated on team-games with ≥150 lagged plays):
- Lagged team pass rate → team-game pass rate: r = 0.201 (2023 0.183, 2024 0.285, 2025 0.167, 2026 0.150).
- Lagged team PROE → team-game PROE: r = 0.317 (2023 0.399, 2024 0.367, 2025 0.214, 2026 0.269); team-game level n = 2,064.
- Lagged state-conditional PROE → same-state PROE in the game (team-games with ≥8 plays in state): Trailing 0.150, Neutral 0.246, Leading 0.238, all states 0.241. Trailing decays by season (2026: 0.040).
- Lagged state pass rate → same-state pass rate: Trailing 0.076, Neutral 0.161, Leading 0.147.
- Split-half (odd vs even weeks, team-seasons with ≥40 plays per half): PROE all 0.744, Neutral 0.564, Leading 0.524, **Trailing 0.182**; pass rate all 0.488, Trailing 0.044.

**Read-out for builders:** team PROE is a real, moderately stable team trait overall and in Neutral/Leading states, but Trailing-state tendency is close to noise. Use overall lagged PROE plus state offsets estimated at league level (shrunk), not team-specific Trailing PROE. Model the script effect through state-conditional **pass rate / xpass** and state probabilities from the spread, not through state-conditional PROE.

### 2.3 Opportunity decomposition (hierarchical)
`E[player opportunities] = E[team plays] × Σ_s P(state s | s_team, total) × r(type | s, team, opp) × share(player | type, s, role, active roster)`

1. **Team plays:** lagged team plays/game and opponent plays/game allowed (shrunk to league mean), small adjustment for total and implied team total (weak correlations above).
2. **State probabilities:** empirical P(Trailing/Neutral/Leading | spread bucket) from the table in 2.2, fit on seasons/weeks strictly before target; optionally refine with total.
3. **State-conditional rates:** league state pass-rate/xpass profile + team lagged overall PROE (shrunk), applied as `pass_rate_team,s = xpass_s + PROE_team/100`; rush rate = 1 − pass rate (dropbacks incl. scrambles counted as pass).
4. **Role share | state & active roster:** player shares by opportunity type, lagged, renormalized over active players (2.5).

### 2.4 Backfield rotation tree and red-zone target tree
- **Early-down rusher** (`down ∈ {1,2}`, `yardline_100 > 5`): lagged share of team early-down carries.
- **Passing-down / 2-minute back** (`down ≥ 3`, or `half_seconds_remaining <= 120` with trailing/neutral): lagged share of RB targets and passing-down snaps.
- **Goal-line / red-zone back:** `yardline_100 <= 5` and `<= 20` carry shares separately (RB1 share 0.500 inside 5 vs 0.470 in 6–20, lagged roles).
- **Red-zone target tree:** player share of team targets with `yardline_100 <= 20`, split by `air_yards` (end-zone fades vs underneath), vs outside-RZ target share; TDs follow RZ opportunities, not season TD totals.
- Snap share: lagged `offense_pct` from snap counts as the exposure prior for each role.

### 2.5 Active roster / injury reallocation
- Active set at decision time: weekly roster `status == 'ACT'` for target week, overridden by latest injury report / ESPN pregame status with timestamp `< kickoff − 5m` (Out/Doubtful → inactive; Questionable stays with a snap-share discount to be fit OOS).
- If a starter is Out: promote next `pos_rank` at the same `pos_abb` from the latest depth-chart snapshot with `dt < decision_ts`; redistribute the inactive player's lagged share to remaining active players in proportion to their lagged shares in that role (fallback: depth-chart order).
- Never use the game-day inactive list for a decision made before it is released (~90 min before kickoff); it is only valid for decisions after release and before kickoff − 5m.

### 2.6 Zero-leakage rules (Track A)
- All team/player rolling or expanding rates: games with `(season, week) < (target_season, target_week)`; NGS `week = 0` rows excluded.
- Spread/total: timestamped pregame value with `ts < decision_ts <= kickoff − 5m`. Closing lines in `nfl_games.csv` are acceptable only for backtests of closing-time decisions.
- Injury/depth chart/roster: snapshot time `< decision_ts`. Depth charts carry `dt`; nflverse injuries are weekly with no timestamp, so use ESPN snapshot file times.
- In-game state labels (`score_differential`, `wp`) are for fitting conditional rates on past games only; for a target game they are never inputs.

## 3. Track B — Coverage/pressure × target-profile matchup

### 3.1 Tier 1 (live-ready 2023–2026 through 2026 Wk 15)
Defense features (lagged, opponent of the target receiver):
- Blitz/pressure: FTN `n_blitzers >= 1` rate, mean `n_pass_rushers`, share `n_pass_rushers >= 5`; PBP (`qb_hit` or `sack`) per dropback.
- Box/run fit: FTN mean `n_defense_box`, share `n_defense_box >= 8`; NGS rushing `percent_attempts_gte_eight_defenders` (team RB aggregate).
- Coverage-shell proxy: defense lagged deep-target rate allowed (`air_yards >= 15`), deep-outside rate (`air_yards >= 15` and `pass_location ∈ {left,right}`), short-middle rate (`air_yards <= 5` and `pass_location == 'middle'`), completion rate and EPA on deep targets, FTN `is_contested_ball` rate allowed.

Offense/receiver profile (lagged):
- QB: NGS `avg_time_to_throw`, `aggressiveness`; sack rate; quick-game rate (`air_yards <= 5`) and FTN `is_screen_pass` rate.
- Receiver: lagged aDOT (PBP `air_yards` per target), target-depth bucket short `<= 5` / intermediate `6–14` / deep `>= 15`, `pass_location` mix, NGS `avg_cushion`, `avg_separation`, `avg_intended_air_yards`, `percent_share_of_intended_air_yards`.
- RB: NGS `efficiency`, `rush_yards_over_expected_per_att`, `avg_time_to_los`, RB target share.

Interactions to build: defense blitz/pressure × receiver aDOT bucket; defense pressure × QB time-to-throw / quick-game; defense box × RB efficiency; shell proxy × receiver aDOT / deep share.

### 3.2 Tier 2 (historical validation, participation available)
- 2025 on disk; 2023–2024 downloadable free (parquet ≈ 4.7 MB each); 2026 = 404.
- Features: `defense_man_zone_type` (MAN/ZONE), `defense_coverage_type` (COVER_0/1/2/3/4/6, 2_MAN), `was_pressure`, `route`, `offense_formation`, personnel. Use them to test whether Tier 1 proxies reproduce true-coverage effects, then carry only the proxy version into 2026.

### 3.3 Empirical checks (lagged features, target-level outcomes, 2023–2026)
**Blitz/pressure × receiver aDOT (lagged defense blitz tercile × lagged receiver aDOT bucket; 53,339 targets):**
- Target EPA: low-aDOT receivers (≤6) 0.054 vs low-blitz D, 0.099 vs high-blitz D; high-aDOT receivers (>10) 0.211 vs low-blitz D, 0.178 vs high-blitz D. Direction matches the hypothesis (quick-game receivers relatively better vs blitz, deep receivers worse), magnitude ≈ 0.03–0.045 EPA/target. Not significance-tested.
- Deep-target share for high-aDOT receivers: 0.341 vs low-blitz D → 0.314 vs high-blitz D.
- Pressure proxy (lagged hit+sack rate) terciles: high-aDOT EPA 0.195 (low pressure D) vs 0.172 (high pressure D); low-aDOT 0.102 vs 0.076 (no quick-game benefit).
- Same-play description (not a pregame feature): blitzed targets completion 0.646 vs 0.688, contested 0.156 vs 0.144, air yards 8.01 vs 7.80.

**Shell proxy (lagged defense deep-target rate allowed, terciles; 63,901 targets):**
- Actual deep-target rate faced: 0.201 (low) → 0.218 (high); deep-outside 0.159 → 0.175; target air yards 7.64 → 8.15. Weak but monotone persistence.
- Lagged short-middle allowed → actual short-middle: 0.086 → 0.099.
- High-aDOT receivers: deep share 0.316 vs low-deep-allowed D → 0.339 vs high-deep-allowed D; completion 0.607 → 0.591; EPA 0.176 → 0.191 (non-monotone, mid tercile 0.221).

**Validation vs true coverage, 2025 participation (17,478 targets with labels):**

| Coverage | n | deep (air_yards>=15) | short (air_yards<=5) | comp | EPA |
|---|---|---|---|---|---|
| COVER_2 | 4,054 | 0.169 | 0.605 | 0.727 | 0.113 |
| COVER_1 | 3,910 | 0.265 | 0.431 | 0.592 | 0.156 |
| COVER_0 | 680 | 0.125 | 0.607 | 0.579 | 0.257 |

| Group | n | deep | short-middle | deep-outside | aDOT | comp | EPA |
|---|---|---|---|---|---|---|---|
| Two-high (COVER_2/4/6, 2_MAN) | 7,533 | 0.192 | 0.106 | 0.139 | 7.395 | 0.700 | 0.135 |
| One-high/zero (COVER_1/3/0) | 9,419 | 0.224 | 0.082 | 0.190 | 8.357 | 0.649 | 0.171 |
| MAN | 5,358 | 0.239 | 0.068 | 0.210 | 9.00 | 0.594 | 0.169 |
| ZONE | 12,120 | 0.198 | 0.106 | 0.149 | 7.46 | 0.706 | 0.148 |

Across 32 defenses (2025): two-high rate correlates −0.371 with deep-target rate allowed, −0.316 with deep-outside rate, −0.422 with aDOT allowed, −0.289 with contested rate, +0.032 with short-middle rate, −0.558 with man rate. So **deep / deep-outside / aDOT allowed are usable (weak-to-moderate) two-high proxies; short-middle rate is not**, and contested rate moves opposite to the brief's assumption at defense level. Pressure × route (2025, same-play): EPA drops under pressure on GO (0.375 → −0.011), IN/DIG (0.303 → −0.022), QUICK OUT (0.141 → −0.165), while SCREEN rises (−0.025 → 0.088).

**Status:** descriptive signals only. None has been tested out-of-sample as a predictive feature or against market prices. Before promotion: walk-forward by week, compare log loss/Brier against the market-implied probability on graded legs.

### 3.4 Join keys & leakage guards (Track B)
- PBP ↔ FTN: `game_id = nflverse_game_id`, `play_id = nflverse_play_id`. PBP ↔ participation: `game_id = nflverse_game_id`, `play_id`.
- Player: `gsis_id` everywhere except snaps (`pfr_player_id` → `players.csv`).
- Defense identity: `defteam` on the target play; receiver's team = `posteam`.
- All lagged defense, QB, receiver, NGS features use weeks strictly before target week (prior season allowed as shrinkage prior); NGS `week = 0` excluded.
- Same-play charting (blitz, coverage, pressure, route) describes past games only; never an input for the target game.
- Participation-based features must be flagged missing for 2026 rows; do not impute 2026 coverage labels.

## 4. Handoffs
- **Matchup Engineer:** Tier 1 feature list (3.1), rotation trees (2.4), reallocation rules (2.5), keys (1.3). Download 2023/2024 participation parquet if Tier 2 needs it.
- **Model Researcher:** evaluation plan — walk-forward, strictly lagged, compare vs market; Track A prior: use league state pass-rate profile + team overall PROE, not team Trailing PROE; Track B signals are small (≈0.03–0.045 EPA/target) and untested OOS.
