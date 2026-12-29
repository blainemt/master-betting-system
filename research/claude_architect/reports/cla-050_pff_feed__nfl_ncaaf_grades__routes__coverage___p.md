# CLA-050 — PFF feed: NFL/NCAAF grades, routes, coverage and pressure feature blueprint for props and role shifts

- **Author:** Claude Architect (Worker 8), Sat 2026-12-26 PT. Research and specification only.
- **Guardrails kept:** no SQLite database opened, no production code edited, no daemon touched, no bet placed, nothing committed or pushed, no secrets read. Writes are this report and `CLA-050_scripts/README.md`.
- **Compute constraint:** Python, DuckDB and awk were denied in this session. Every measured number comes from inline `jq` over the raw CSVs (programs in `CLA-050_scripts/README.md`). No parquet was read. **The Python in §7 was written and not executed.**
- **Evidence labels:** **[M]** measured in this session · **[V]** read in this session · **[R]** reported by a repo document · **[C]** my arithmetic on stated inputs · **[H]** design proposal or hypothesis · **[P]** assumed parameter, to be fitted · **[U]** outside knowledge, not verified.

## 1. Summary

1. **PFF itself cannot be backtested yet.** There is one snapshot (`data/_guardian_paid_feeds/pff/2026-12-26/`, five season-to-date files, 3,224 rows) [V]. Any lift number for PFF features has to come from forward weekly captures. What can be measured today is the baseline those features must beat, and I measured it (§5.4, §6.1).
2. **The snapshot is a mid-week-16 capture, not a "weeks 1–15" file.** Receptions and receiving yards for 469 of 469 matched receivers equal nflverse totals *including* the four games of Dec 24–25 [M]. Eight teams are through week 16 and 24 are through week 15. The as-of key must therefore be per team, not per snapshot (§4).
3. **NCAAF has zero rows in the feed.** All five files carry 32 NFL team codes. §10 gives the contract a college export must meet and recommends not capturing it until a posted college prop market exists.
4. **Shrinkage constants are now measured, not assumed** (§5.1). Examples, as pseudo-counts: targets per route 52 routes (WR), catch rate 47 targets (WR) but 195 (TE), pass-rush win rate 93 rush snaps, pressure allowed 240–502 pass-block snaps, QB pressure rate faced 162 dropbacks. **Touchdowns per target shows no detectable between-player spread for WRs**, so anytime-TD pricing should come from volume and field position, not from a player "TD rate".
5. **Team totals built from PFF `team_name` are wrong for 6 of 32 teams** because traded quarterbacks carry all their dropbacks to the new team (ARZ, IND, LV too low; ATL, BLT, MIN too high) [M]. Route participation must use our own play-by-play denominator (§2.4).
6. **PFF targets are not official targets.** PFF charts 13,441 targets against 14,075 official for the same players (95.5%) [M]. Receptions and yards match exactly. Props settle on official stats, so PFF targets may be used only inside PFF-only ratios.
7. **Floor legs are a usage problem.** On 15,700 WR/TE player-games from 2020–2025, a 25+ receiving-yards leg hits 84.8% when the trailing four-game target mean is 8–10 and 59.9% when it is 4–6 [M]. The trailing mean is noisy (players at 10+ drop by 1.8 targets the next game). Route participation times a shrunk targets-per-route rate estimates expected targets with roughly one seventh of the error variance [C on P]. That is the one place PFF plausibly improves safe floor legs.
8. **Role shift is measurable and modest for receivers.** In 137 team-games where the top target earner (trailing mean ≥ 7.5) was absent, established WR/TE teammates gained about 0.6 targets each over their normal expectation. Together they absorbed about 29% of the vacated targets. Their 25+ yard floor rate rose 6.9 points (standard error 1.8) [M, C] (§6.1).
9. **Recommendation:** build the capture, reconciliation and weekly-delta layer now, because each uncaptured week is lost for good. Compute the features as shadow columns only. Run the three-stage backtest in §9. Nothing here changes the live posture: NFL props stay excluded (`nfl_props.exclude_all = true`) [R: CLA-012 §1].

Owner decisions are in §11.

## 2. What the feed contains

### 2.1 Inventory [V, M]

| File | Rows | Positions (top) | Exposure columns | Columns used in this spec |
|---|---:|---|---|---|
| `receiving_summary.csv` | 496 | WR 223, HB 126, TE 121, FB 12, QB 7 | `routes`, `targets`, `pass_plays` | `receptions`, `yards`, `touchdowns`, `avg_depth_of_target`, `yards_after_catch`, `contested_targets`, `drops`, `slot_snaps`, `wide_snaps`, `inline_snaps`, `pass_blocks`, `grades_pass_route` |
| `passing_summary.csv` | 96 | 76 QB plus punters and trick passers | `dropbacks`, `attempts`, `passing_snaps` | `def_gen_pressures`, `sacks`, `scrambles`, `turnover_worthy_plays`, `big_time_throws`, `avg_time_to_throw`, `completions`, `yards`, `grades_pass` |
| `offense_blocking.csv` | 988 | all offence; T, G, C are the role rows | `snap_counts_pass_block`, `snap_counts_run_block` | `pressures_allowed`, `sacks_allowed`, `grades_pass_block`, `grades_run_block`, `snap_counts_lt/lg/ce/rg/rt/te` |
| `pass_rush_summary.csv` | 835 | ED, DI, LB; also 115 CB and 147 S | `pass_rush_opp` | `pass_rush_wins`, `total_pressures`, `sacks`, `true_pass_set_*`, `grades_pass_rush_defense` |
| `defense_coverage_summary.csv` | 809 | CB 189, S 175, ED 174, LB 164, DI 94 | `snap_counts_coverage`, `targets` | `receptions`, `yards`, `yards_per_coverage_snap`, `forced_incompletes`, `missed_tackles`, `grades_coverage_defense`, `grades_run_defense`, `grades_tackle` |

No file has a season, week or date column. No CSV contains a quoted field, so a plain comma split is safe today [M]; the loader must still use a real CSV parser.

### 2.2 The snapshot's true information set [M]

The directory date is 2026-12-26 and the capture time is 09:25 PT. I joined PFF receivers to `data/raw/nfl_week_2026.csv` through the existing crosswalk and compared season totals.

| Check | Result |
|---|---|
| Skill rows (WR, TE, HB) in PFF | 470; all 470 mapped to a GSIS id; 469 found in the weekly file (Christian Kirk, SF, has no weekly row) |
| Receptions **and** yards equal nflverse through week-16-to-date | **469 of 469** |
| Equal through week 15 only | 0 |
| Players with a week-16 nflverse row | 75; all 75 match the total that includes week 16 |
| Week-16 games already inside the snapshot | `2026_16_HOU_PHI` (Thu Dec 24), `GB_CHI`, `BUF_DEN`, `LA_SEA` (Fri Dec 25) |
| Teams through week 16 (15 games) | BUF, CHI, DEN, GB, HST, LA, PHI, SEA |
| Teams through week 15 (14 games) | the other 24 |

Three consequences:

- PFF counting stats were current within about 13 hours of the Friday night game (it ended near 20:30 PT; capture was 09:25 PT the next day) [C].
- A feature built from this snapshot and joined to `2026_16_HOU_PHI` on "week 16" would contain that game's own outcome. A snapshot-level week label is unsafe.
- The exact-equality check doubles as a crosswalk test and as a "through game" detector. It is cheap and should run on every capture (§4, rule A2).

### 2.3 What is missing

| Missing export | Effect on this brief |
|---|---|
| `rushing_summary`, `run_defense_summary` | **No rusher-level PFF input.** Rushing-yards props get only `grades_run_block` and the HB receiving rows |
| Weekly (single-game) files | Game-level values must be derived as differences between consecutive snapshots (§4, rule A4) |
| Man/zone, pressured/clean, play-action, depth-of-target splits | No scheme split features (CLA-027 covers the man/zone case and found the same gap) |
| Receiving "scheme" and red-zone targets | Anytime-TD needs red-zone share from our own play-by-play |
| Any NCAAF file | No college features (§10) |

### 2.4 Hazards found in the rows [M]

| # | Hazard | Evidence | Rule |
|---|---|---|---|
| H1 | Traded players keep one row with the new `team_name` and all season counts | Josh Downs (KC) and Kirk Cousins (MIN) show 15 games on teams that have played 14 | Team for a game comes from our weekly roster, never from PFF `team_name` |
| H2 | Team denominators from `team_name` break | QB dropback sum ÷ largest OL `snap_counts_pass_play`: ARZ 0.38, IND 0.20, LV 0.35, ATL 1.72, BLT 1.59, MIN 1.54. The other 26 teams fall in 0.93–0.98 (e.g. CHI 573/606, HST 614/659, DET 497/509) | Team dropbacks come from nflverse play-by-play. Fallback: 0.95 × largest OL `snap_counts_pass_play`. Reject any team ratio outside [0.88, 1.02] |
| H3 | Receiver season lines mix quarterbacks | 18 of 32 teams have two or more QBs with ≥ 30 dropbacks; PHI has three near 180–193 each | Flag `qb_mix`; widen variance; prefer snapshot deltas from weeks started by the expected QB |
| H4 | PFF targets differ from official | 265 rows lower, 199 equal, 5 higher; total ratio 0.955 | PFF `targets` only in PFF-internal ratios (`targets/routes`). Official targets for anything joined to props |
| H5 | Position mixing | Coverage file has 174 ED and 94 DI rows; pass-rush file has CBs and safeties | Role filter before every aggregate (§5.2) |
| H6 | Blank grades | `grades_pass_block` blank on 161 receiving rows; `grades_run_block` blank on 49 blocking rows; `grades_pass_route` blank on 5 | Blank means "no qualifying snaps": weight 0, never 0.0 |
| H7 | Thin rows | 58 of 470 skill rows have fewer than 4 games | Shrinkage handles it; role tiers require ≥ 4 games |

## 3. ID crosswalk

### 3.1 State today

`research/matchup_features/cos100_paid_feeds/build_crosswalks.py` already maps PFF to nflverse: 1,904 of 1,904 PFF players are `mapped`, 1,871 by PFF id through `data/raw/nfl_v4/roster_weekly_2026.csv` and 33 by normalised name [M from `crosswalk_players_2026-12-26.csv`]. The 469-of-469 exact stat match in §2.2 is independent confirmation for the skill positions: a wrong identity would almost never reproduce both receptions and yards.

### 3.2 Contract

```
xw_player(pff_player_id PK, gsis_id, display_name, pos_pff, pos_group, match_method, xw_conf,
          stat_audit, valid_from, valid_to)
xw_team(pff_team PK, nflverse_team, franchise_id)        # ARZ→ARI, BLT→BAL, CLV→CLE, HST→HOU; LA stays LA
xw_roster_week(gsis_id, season, week, team)              # team of record for each game; from roster_weekly
xw_market(gsis_id, venue, market_player_key)             # Kalshi / sportsbook player strings → gsis_id
```

| Rule | Text |
|---|---|
| X1 | Match on PFF id first. Name matching is a fallback and needs equal position group, a team the player was rostered on this season, and a unique candidate |
| X2 | `xw_conf` = 1.0 for id matches, 0.9 for name matches. A name match is promoted to 1.0 only after `stat_audit = pass` |
| X3 | `stat_audit`: PFF `receptions` and `yards` (receivers), `completions` and `yards` (QBs) must equal the nflverse cumulative total at the team's through-game. Any mismatch quarantines the player's rows for that snapshot |
| X4 | Team at game time comes from `xw_roster_week`. PFF `team_name` is stored as `vendor_team_latest` and used for nothing else |
| X5 | A player absent from PFF is "below the vendor floor", not missing. Features fall to the position prior with weight 0 |
| X6 | Defensive and line players cannot be stat-audited from weekly box data. Audit them on `player_game_count ≤ team games` and on position group agreement only; keep `xw_conf` from X2 |
| X7 | `xw_market` is built from existing prop tables by exact normalised name plus team plus position. Unresolved or duplicate names produce no leg |

NCAAF: no crosswalk exists and none is specified beyond §10.

## 4. As-of rules (week-based)

Definitions: `S` a snapshot with `captured_at`; `K_g` kickoff of game `g`; `decision_ts = K_g − 60 min` unless the caller gives an earlier time; `through(t, S)` the last game of team `t` whose statistics are inside `S`.

| Rule | Text | Why |
|---|---|---|
| A1 Eligibility | `S` may feed game `g` only if `S.captured_at ≤ decision_ts` **and** `kickoff(through(t, S)) < K_g` for both teams | Capture time alone is not enough when a vendor restates late |
| A2 Through-game detection | For each team, find the largest week `w` such that every audited player on the roster satisfies X3 at week `w`. Store `through_week[t]`. No week satisfies it → team is `unreconciled` and its rows get weight 0 | §2.2: one snapshot holds two different information weeks |
| A3 No equality joins | Features join on `through_week[t] < week(g)`. A join on `(season, week)` equality is forbidden and has a test (§8 T05) | The earlier NFL panel stored unlagged same-game columns and inflated results by +17.14 pp [R: CLA-027 §2.1] |
| A4 Weekly deltas | Game value for week `w` = `S_after(w) − S_before(w)` on count columns, valid only if both snapshots reconcile, `player_game_count` rises by exactly 1 and no count falls. A falling count is logged as `restatement_event` and the delta is void | The feed is season-to-date only |
| A5 Grades are not additive | Season grades are stored as a dated series. No per-game grade is derived by subtraction. The grade used for game `g` is the value in the latest eligible snapshot | Vendor grade aggregation is not published [U] |
| A6 Grade settling | If the team's last game ended less than 36 hours before `S.captured_at`, counts are used from `S` but grades are taken from the previous snapshot [P] | Vendor grades are reviewed after first publication [U]. This snapshot's grades for the eight week-16 teams are under 36 hours old |
| A7 First-seen governs | Append-only. A backtest reads the value first captured before `decision_ts`, never a later restated one | CLA-006 L3 [R] |
| A8 Staleness | Snapshot age above 8 days: weight × `exp(−(age − 1)/8)`; above 24 days: weight 0 | CLA-010 E3 [R] |
| A9 Purchased history | Any PFF data obtained after the fact carries `revised_data = true` and may support outcome-only studies, never a price-relative claim | Cannot prove what was knowable at the time |
| A10 Team games | Team games played come from the schedule, not from `max(player_game_count)` | H1: KC shows 15 only because of a traded player |

Applied to this snapshot [C]:

| Game | Kickoff | May use 2026-12-26 snapshot? |
|---|---|---|
| `2026_16_HOU_PHI`, `GB_CHI`, `BUF_DEN`, `LA_SEA` | Dec 24–25 | **No.** Both teams' through-game is this game |
| `2026_16_CIN_IND`, `WAS_MIN` | Sat Dec 26 | Yes; both teams through week 15 |
| Sunday and Monday week-16 games | Dec 27–28 | Yes; both teams through week 15 |
| `2026_17_BAL_CIN` (Thu Dec 31) | Dec 31 | Only if no newer capture exists; it would miss both teams' week-16 games |
| Week 17, Jan 3 and later | Jan 3–4 | Age 8–9 days: at or past the decay point; a new capture is required |

Capture cadence request [H]: Tuesday 09:00 PT (week complete), Thursday 09:00 PT, Saturday 09:00 PT and Sunday 06:00 PT, each with manifest fields `season`, `through_week_by_team` and the five file hashes. The Tuesday file is the one the weekly deltas are built from.

## 5. Feature blueprint

### 5.1 Measured shrinkage constants [M]

For a rate `x/n`, the posterior is `(x + k·π) / (n + k)` with `π` the position mean. I estimated the between-player standard deviation `τ` by method of moments on the snapshot and set `k = π(1 − π)/τ² − 1`. `w` is the weight on the player's own data at the median exposure, `n/(n + k)`.

| Rate (numerator / exposure) | Group | Players | π | τ | k | Median n | w at median |
|---|---|---:|---:|---:|---:|---:|---:|
| Targets per route (`targets/routes`) | WR | 193 | 0.181 | 0.053 | 52 | 199 | 0.79 |
| | TE | 109 | 0.168 | 0.038 | 98 | 120 | 0.55 |
| | HB | 103 | 0.183 | 0.036 | 116 | 102 | 0.47 |
| Catch rate (`receptions/targets`) | WR | 175 | 0.647 | 0.069 | 47 | 35 | 0.43 |
| | TE | 96 | 0.741 | 0.031 | 195 | 23 | 0.11 |
| | HB | 97 | 0.830 | 0.028 | 183 | 16 | 0.08 |
| TD per target | WR | 175 | 0.053 | 0 | ∞ | 35 | 0 |
| | TE | 96 | 0.059 | 0.016 | 227 | 23 | 0.09 |
| Contested share of targets | WR | 175 | 0.206 | 0.057 | 50 | 35 | 0.41 |
| Pass-rush win rate (`pass_rush_wins/pass_rush_opp`) | ED | 165 | 0.119 | 0.033 | 93 | 181 | 0.66 |
| | DI | 196 | 0.085 | 0.029 | 92 | 151 | 0.62 |
| Pressure rate (`total_pressures/pass_rush_opp`) | ED | 165 | 0.122 | 0.028 | 134 | 181 | 0.57 |
| | DI | 196 | 0.081 | 0.020 | 180 | 151 | 0.46 |
| Pressure allowed (`pressures_allowed/snap_counts_pass_block`) | T | 98 | 0.058 | 0.015 | 240 | 457 | 0.66 |
| | G | 118 | 0.048 | 0.012 | 335 | 312 | 0.48 |
| | C | 45 | 0.032 | 0.008 | 502 | 498 | 0.50 |
| Targeted per coverage snap | CB | 156 | 0.137 | 0.018 | 361 | 297 | 0.45 |
| | S | 142 | 0.075 | 0.028 | 90 | 294 | 0.77 |
| | LB | 114 | 0.128 | 0.014 | 565 | 268 | 0.32 |
| Catch rate allowed | CB | 153 | 0.628 | 0.043 | 124 | 39 | 0.24 |
| | S | 125 | 0.712 | 0.046 | 96 | 20 | 0.17 |
| | LB | 113 | 0.794 | 0 | ∞ | 33 | 0 |
| QB pressure faced (`def_gen_pressures/dropbacks`) | QB | 61 | 0.361 | 0.038 | 162 | 193 | 0.54 |
| QB sack per pressure | QB | 54 | 0.178 | 0.040 | 91 | 118 | 0.56 |
| QB scramble per dropback | QB | 61 | 0.049 | 0.026 | 67 | 193 | 0.74 |
| QB turnover-worthy per passing snap | QB | 61 | 0.034 | 0.010 | 350 | 204 | 0.37 |
| QB completion rate | QB | 60 | 0.639 | 0.027 | 310 | 174 | 0.36 |
| QB interception per attempt | QB | 60 | 0.023 | 0.006 | 578 | 174 | 0.23 |
| QB TD per attempt | QB | 60 | 0.046 | 0.006 | 1,294 | 174 | 0.12 |

How to read it:

- **Role and style rates stabilise fast** (targets per route, scramble rate, pass-rush win rate). These are the features to trust.
- **Outcome-conversion rates barely stabilise in a season** (TD per target, TD per attempt, interceptions, catch rate for TEs and backs, catch rate allowed). They should sit near the position mean.
- **Coverage is a unit property more than a player property.** CB and LB target rates need 361–565 coverage snaps to be half signal. Safeties are the exception (k = 90), which reflects role (box against deep) rather than skill.
- These replace the assumed values in CLA-010 §4 (it used 150 for win rate, 250 for pressure allowed, 80 for catch rate, 600 for turnover-worthy plays) [R].

Limits: (a) one cross-section, so `τ` includes team, scheme and quarterback effects and is right only for "same player, same situation"; after a trade or QB change multiply `k` by 2 [P]. (b) The binomial assumption ignores game-to-game clustering, which makes `k` too small; treat the values as lower bounds. (c) Small groups (45 centres, 54–61 QBs) have wide error on `τ`. Ticket P50-03 re-estimates on every Tuesday snapshot and from split halves once deltas exist.

### 5.2 Features

Role filters: receivers `{WR, TE, HB}`; passers `QB`; pass blockers `{T, G, C}`; rushers `{ED, DI}` plus `LB` with `pass_rush_opp ≥ 50`; coverage `{CB, S, LB}`.
`post(x, n)` is the §5.1 posterior. `DB_t` is team dropbacks from our play-by-play over the games the player appeared in.

| Family | Feature | Formula | Channel |
|---|---|---|---|
| R1 | `rp` route participation | `routes / DB_t` | Role (exposure) |
| R2 | `tprr_post` | `post(targets, routes)` | Mean |
| R3 | `catch_post`, `ypr_post` | `post(receptions, targets)`; `yards/receptions` shrunk with `k = 30` receptions [P] | Mean |
| R4 | `adot_post` | `avg_depth_of_target` shrunk with `k = 25` targets [P, from CLA-010] | Variance |
| R5 | `align` | `(slot_snaps, wide_snaps, inline_snaps) / pass_plays` | Role, matchup |
| R6 | `blk_share` | `pass_blocks / pass_plays` | Role (TE, HB: routes lost to protection) |
| R7 | `contested_post`, `yac_share` | `post(contested_targets, targets)`; `yards_after_catch / yards` | Variance |
| Q1 | `qb_press_post` | `post(def_gen_pressures, dropbacks)` | Mean |
| Q2 | `qb_p2s_post` | `post(sacks, def_gen_pressures)` | Mean (sacks remove attempts) |
| Q3 | `qb_scr_post` | `post(scrambles, dropbacks)` | Mean (QB rush attempts; fewer targets) |
| Q4 | `qb_adot`, `qb_ttt`, `btt_rate`, `twp_post` | vendor fields; `post(turnover_worthy_plays, passing_snaps)` | Variance |
| P1 | `prwr_unit` | exposure-weighted mean of `post(pass_rush_wins, pass_rush_opp)` over expected active rushers; weight `pass_rush_opp / player_game_count` | Mean |
| P2 | `pra_unit` | sum of `post(pressures_allowed, snap_counts_pass_block)` over the five expected OL starters | Mean |
| P3 | `press_idx` | `logit(prwr_unit) − logit(lg) + ln(pra_unit / lg)` (CLA-010 §5.4) | Mean and variance |
| C1 | `cov_tgt_grp` | coverage-snap-weighted `post(targets, snap_counts_coverage)` by group CB / S / LB | Mean |
| C2 | `cov_ypcs_grp` | coverage-snap-weighted vendor `yards_per_coverage_snap` by group (do not recompute; CLA-010 §1.2) | Mean |
| C3 | `cov_tilt_i` | `wide·CB + slot·(CB + S)/2 + inline·(LB + S)/2` using receiver `align` and opponent C2, as a log ratio to league [H weights] | Mean |
| B1 | `runblk_unit` | `snap_counts_run_block`-weighted mean `grades_run_block` over expected starting OL and inline TE, z-scored across teams | Mean (rushing) |
| G1 | `grade_prior_i` | z-score of the role grade within position (`grades_pass_route`, `grades_pass`, `grades_pass_block`, `grades_coverage_defense`), used only to move the **prior** `π` for players with `w < 0.3`: `π_i = π_pos + β_g · z · τ`, `β_g = 0.3` [P] | Prior for thin samples |
| D1 | weekly deltas | `Δroutes`, `Δtargets`, `Δpass_rush_opp`, `Δsnap_counts_*` per rule A4 | Role shift (§6) |

Grades are opaque, ordinal and revised, so they never enter a probability directly. Their one use is G1: telling two thin-sample players apart before their counts can.

### 5.3 Mapping to props

`DB_exp` is expected team dropbacks from the market total and spread (existing game model). All floors are computed from a count model, not from a normal.

| Market | Model | PFF inputs | Where PFF helps | Expected size |
|---|---|---|---|---|
| Receptions floor (2+, 3+, 4+) | `T ~ NB(mean = rp·DB_exp·tprr_post, φ)`; receptions = binomial thinning at `catch_post` | R1, R2, R3, R6, C1 | Exposure certainty: `rp` separates a full-time role from a hot month | Largest (§5.4) |
| Receiving yards floor (15+, 25+, 40+) | Compound sum over receptions with per-catch mean `ypr_post` and spread `κ0 + κ1·adot_post` (CLA-010 §5.4) | R1–R4, R7, C2, C3 | Same exposure gain; aDOT sets how fat the low tail is | Large for floors; CLA-027 sized the shape effect at about 1 pp per rung [R] |
| Passing yards floor (150+, 175+, 200+) | `attempts = DB_exp·(1 − sack − scramble)`; yards = attempts × completion × yards per completion | Q1–Q4, P3 | Sack and scramble leakage; pressure matchup | Small mean effect; earlier pressure tests were null [R: CLA-027 §2.2] |
| Rushing yards floor (25+, 40+) | Carries from our own data; yards per carry prior tilted by `runblk_unit` | B1 only | Weak: no rusher file | Unknown; expect near zero until `rushing_summary` is captured |
| QB rushing yards | `DB_exp·qb_scr_post` plus designed runs from play-by-play | Q3, P3 | Scramble rate is the most stable QB trait in the table (k = 67) | Moderate |
| Anytime TD | `P = 1 − exp(−λ)`, `λ` = red-zone opportunities × league conversion; WR uses the position TD-per-target mean | R1, R2 for volume only | Tells us **not** to use player TD rate | Removes a noise input |
| Sacks (defender) | `DB_exp,opp · post(pressure rate) · conversion` | P1, Q2 of the opposing QB | Opposing QB sack-per-pressure is a real trait (k = 91) | Moderate |

Worked floor [C on P]: WR with `rp = 0.85`, `DB_exp = 38`, `tprr_post = 0.22`, `catch_post = 0.65`. Expected targets `0.85 × 38 × 0.22 = 7.1`; expected receptions 4.62. A Poisson model gives `P(receptions ≥ 3) = 1 − e^{−4.62}(1 + 4.62 + 10.67) = 0.840`.

Check against history [C on M]: players with a trailing mean of 6–8 targets averaged 6.48 targets. At a 0.66 catch rate [P] that is 4.28 expected receptions and a Poisson floor of 0.800. The measured rate was 0.747. **A Poisson count overstates receiver floors by about 5 points.** The count model needs overdispersion (`Var(T) ≈ 1.3–1.5 × mean` [P], to be fitted) before any floor is quoted. This is the same direction as the repo's known overconfidence above 80% [R: CLA-027 §2.2].

### 5.4 Baseline that PFF features must beat [M]

WR and TE, regular seasons 2020–2025, `data/raw/nfl_week_*.csv`. A row needs at least three earlier games that season and a gap of at most two weeks since the last one. `T4` is the mean of official targets over the previous four games played. Nothing from the current game enters `T4`.

| T4 bucket | n | Mean T4 | Targets this game | Change | Mean yards | 15+ yds | 25+ yds | 40+ yds | 2+ rec | 3+ rec | 4+ rec | TD |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0–2 | 3,478 | 0.96 | 1.42 | +0.46 | 10.5 | 25.8% | 14.0% | 6.6% | 22.7% | 10.1% | 4.5% | 7.3% |
| 2–4 | 3,674 | 2.82 | 3.10 | +0.28 | 23.6 | 54.4% | 37.6% | 20.8% | 54.7% | 32.1% | 17.3% | 13.6% |
| 4–6 | 3,019 | 4.84 | 4.97 | +0.13 | 38.2 | 75.0% | 59.9% | 40.8% | 76.8% | 57.7% | 39.4% | 22.3% |
| 6–8 | 2,216 | 6.80 | 6.48 | −0.32 | 52.5 | 86.6% | 74.8% | 57.9% | 88.1% | 74.7% | 57.7% | 26.9% |
| 8–10 | 1,148 | 8.77 | 7.84 | −0.93 | 63.1 | 92.8% | 84.8% | 69.3% | 93.0% | 83.4% | 71.8% | 34.0% |
| 10+ | 553 | 11.13 | 9.32 | −1.81 | 77.3 | 97.1% | 91.9% | 81.9% | 96.4% | 90.4% | 83.4% | 40.0% |

- Base rates are stable by season. For `T4 ≥ 6`, the 25+ yard rate was 80.6%, 79.9%, 78.6%, 80.5%, 81.7%, 80.0% across 2020–2025 (n = 620–698 each).
- A leg at 85% or better exists naturally only at 15+ yards or 2+ receptions with `T4 ≥ 6` (about 650 player-games a season), and at 25+ yards or 3+ receptions only with `T4 ≥ 10` (about 90 a season). The 8–10 bucket falls just short at those rungs (84.8% and 83.4%).
- The "Change" column is regression to the mean. It is the measurable footprint of noise in `T4`.
- Selection caveat: the weekly file has a row only when a player recorded a statistic. Healthy players with zero targets are missing, so the low buckets are biased upward. The high buckets are barely affected.

Why route participation should help [C on P]: a four-game target mean near 6.5 has a standard error of about `√(6.5 × 1.3 / 4) = 1.45` targets. The alternative, `routes per game × tprr_post`, for a receiver with 400 routes has `SE(tprr) = √(0.181 × 0.819 / 452) = 0.018`; at 30 routes a game that is 0.54 targets. Error variance falls by about 86%. Whether this turns into better floor selection depends on how much of the residual is true week-to-week role change, which is what §9 tests.

### 5.5 Role tiers in the snapshot [M, with caveat]

`rp` computed with the PFF QB dropback sum as denominator, on the 29 teams left after dropping ARZ, IND and LV. **ATL, BLT and MIN are still in this table with inflated denominators (H2), so their players are understated.** The table shows the size of the tiers, not final values.

| Position | `rp` tier | Players | Share of all targets | Targets/g | Yards/g | Rec/g | TD/g |
|---|---|---:|---:|---:|---:|---:|---:|
| WR | ≥ 0.80 | 33 | 24.6% | 7.21 | 65.2 | 4.72 | 0.41 |
| WR | 0.60–0.80 | 44 | 20.3% | 4.66 | 38.7 | 3.14 | 0.24 |
| WR | 0.30–0.60 | 52 | 11.5% | 2.80 | 24.1 | 1.76 | 0.13 |
| WR | < 0.30 | 49 | 3.6% | 1.05 | 7.8 | 0.64 | 0.06 |
| TE | ≥ 0.80 | 5 | 3.1% | 5.39 | 41.8 | 3.90 | 0.28 |
| TE | 0.60–0.80 | 17 | 8.2% | 4.49 | 36.3 | 3.34 | 0.26 |
| TE | 0.30–0.60 | 23 | 6.8% | 2.84 | 21.1 | 2.09 | 0.18 |
| TE | < 0.30 | 58 | 4.1% | 0.80 | 5.5 | 0.60 | 0.06 |
| HB | 0.30–0.60 | 39 | 10.6% | 2.93 | 18.4 | 2.49 | 0.10 |
| HB | < 0.30 | 54 | 5.5% | 1.38 | 7.9 | 1.11 | 0.03 |

Team shape: 9 teams have no receiver at `rp ≥ 0.80`, 6 have one, 10 have two, 4 have three. The top target share by team runs 15.3% to 37.8% (median 22.5%) across all 32 teams. Floor-leg eligibility [H]: `rp ≥ 0.60` for WRs and TEs, at least 4 games, and no open role-shift flag (§6).

## 6. Role-shift detection after injuries

### 6.1 Measured receiver redistribution [M, C]

A "star-out" team-game: a WR or TE whose trailing target mean was ≥ 7.5 and the highest on his team, with a game in the previous two weeks, has no stat row while his team plays. There were 137 such team-games in 2020–2025; the absent player's mean `T4` was 9.28. Teammates are WR/TE with their own `T4`.

| Teammate T4 | n | Change in targets (star out) | Change (normal) | Net gain | 25+ yds (star out) | 25+ yds (normal) | 3+ rec (star out) | 3+ rec (normal) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 0–2 | 206 | +1.15 | +0.46 | +0.69 | 20.4% | 14.0% | 16.0% | 10.1% |
| 2–4 | 226 | +0.87 | +0.28 | +0.59 | 45.1% | 37.6% | 41.2% | 32.1% |
| 4–6 | 140 | +0.39 | +0.13 | +0.26 | 65.7% | 59.9% | 65.0% | 57.7% |
| 6–8 | 84 | +0.29 | −0.32 | +0.61 | 83.3% | 74.8% | 78.6% | 74.7% |
| 8–10 | 25 | −1.08 | −0.93 | −0.15 | 76.0% | 84.8% | 76.0% | 83.4% |

- Net gains sum to about 365 targets over 137 team-games, or 2.7 per game: **29% of the 9.3 vacated targets** go to established WR/TE teammates. The rest goes to backs, to replacements with no history, or disappears with lower pass volume.
- Pooled over the first four buckets (n = 656) the 25+ yard floor rate rises **6.9 points, standard error 1.8** treating player-games as independent. About five teammates share each team-game, so the true error is larger; with a design effect of 1.5 [P] it is about 2.2.
- The gain is spread thinly and evenly. There is no measured "next man up gets everything" for receivers, unlike running backs, where the next back in 157 lead-back-out games went from 15% to 46% over 50 yards [R: CLA-012 summary 6].
- For floor legs this means a star-out week upgrades a 6–8 target teammate from a 75% leg to roughly an 83% leg. It does not create a safe leg from a part-time player.

### 6.2 Detector [H]

State per player, rebuilt at every reconciled snapshot: `rp_w` (weekly, from deltas), `rp_ewma` (half-life 3 games), `align_w`, `blk_share_w`, `tprr_post`, team role rank.

| Trigger | Condition | Source |
|---|---|---|
| S1 Announced vacancy | A player with `rp_ewma ≥ 0.60`, or carry share ≥ 0.40, or the expected QB, is Out, Doubtful or on IR at `decision_ts` | Injury capture, timestamped |
| S2 Observed jump | `|rp_w − rp_ewma| ≥ 0.20` with `Δroutes ≥ 15` | Snapshot deltas |
| S3 Alignment move | L1 distance between `align_w` and the trailing `align` ≥ 0.30 | Snapshot deltas |
| S4 Protection change | TE or HB `blk_share_w` moves by ≥ 0.15 | Snapshot deltas |
| S5 QB change | Expected starter differs from the QB with most `Δdropbacks` in the last snapshot | Depth chart plus deltas |
| S6 Line attrition | Two or more of five expected OL starters out | Injury capture; re-rate `pra_unit` and `runblk_unit` from the replacements' own posteriors |

Vacancy allocation for S1 (receivers):

```
V            = rp_out · DB_exp                                # routes vacated
cand_j       = same-team WR/TE/HB with rp_ewma_j < 0.95
a_j          ∝ (0.95 − rp_ewma_j) · sim(align_j, align_out) · depth_prior_j      # Σ a_j = 1
rp_j'        = min(0.95, rp_ewma_j + a_j · V / DB_exp)
E[T_j']      = rp_j' · DB_exp · tprr_post_j · (1 + γ_j)
γ_j          = target-rate lift for incumbents; calibrated so that established WR/TE gain
               0.26–0.69 targets and absorb 29% of the star's targets in total (§6.1)
Var(T_j')    multiplied by 1.25 for the first game after the trigger [P]
```

`sim` is 1 minus half the L1 distance between alignment vectors. `depth_prior` comes from the dated depth chart (`pos_rank`). The recipient keeps **his own** targets-per-route rate; inheriting the star's rate is the usual error.

Update rule after the first game in the new role: replace the allocation prior with the observed `rp_w` at weight 0.6 [P], then let the three-game EWMA take over. S2–S4 exist to catch the role change we did not predict; they fire one game late by construction.

What PFF adds beyond free data: nflverse gives snaps and targets but not routes. For TEs and backs, snaps do not separate a route from a pass block. `Δroutes` and `Δpass_blocks` do. For WRs the free pass-snap share is already close to `rp`, so the PFF gain there is small [H].

Gating: any open trigger on a player or his QB removes his legs from the "safe floor" pool for that game unless the leg clears the threshold with the widened variance.

## 7. Module skeleton (not executed)

Placement: `research/pff_features/` (new, research only; reads normalized parquet from `research/matchup_features/cos100_paid_feeds/normalized/<date>/`, writes only under its own `store/`).

```
research/pff_features/
  contracts.py      # column lists per file, role filters, K table (§5.1), tolerances
  crosswalk.py      # xw_player / xw_team / xw_roster_week loaders, stat_audit (X3)
  asof.py           # through_week detection (A2), eligibility (A1, A3), staleness (A8)
  deltas.py         # weekly deltas and restatement log (A4)
  shrink.py         # beta-binomial posterior, method-of-moments estimator
  denominators.py   # team dropbacks from play-by-play, OL fallback, H2 band check
  feat_receiving.py # R1–R7      feat_passing.py  # Q1–Q4
  feat_trench.py    # P1–P3, B1  feat_coverage.py # C1–C3
  role_shift.py     # triggers S1–S6, vacancy allocation
  props_map.py      # count models and floor probabilities (§5.3)
  build.py          # CLI: --season --week --decision-ts  → store/player_features/<season>/<week>.parquet
  tests/            # §8
```

```python
# contracts.py
K = {("tprr","WR"):52, ("tprr","TE"):98, ("tprr","HB"):116,
     ("catch","WR"):47, ("catch","TE"):195, ("catch","HB"):183,
     ("prwr","ED"):93, ("prwr","DI"):92, ("pr_allowed","T"):240, ("pr_allowed","G"):335,
     ("pr_allowed","C"):502, ("qb_press","QB"):162, ("qb_p2s","QB"):91, ("qb_scr","QB"):67}
PI = {("tprr","WR"):0.1812, ("catch","WR"):0.6470, ("prwr","ED"):0.1187, ("prwr","DI"):0.0847,
      ("pr_allowed","G"):0.0481, ("qb_press","QB"):0.3606}          # refreshed each snapshot
DENOM_BAND = (0.88, 1.02)          # QB dropback sum / max OL pass-play snaps
FORBIDDEN_PATH = (".db", "-wal", "-shm")

# shrink.py
def post(x: float, n: float, pi: float, k: float) -> tuple[float, float]:
    """Posterior mean and variance of a rate. n == 0 returns the prior."""
    m = (x + k * pi) / (n + k)
    return m, m * (1.0 - m) / (n + k + 1.0)

def mom_k(xs, ns, n_min):
    """Method-of-moments pseudo-count. Returns (pi, tau, k); k = inf when tau2 <= 0."""
    rows = [(x, n) for x, n in zip(xs, ns) if n >= n_min]
    N = sum(n for _, n in rows); X = sum(x for x, _ in rows); p = X / N; m = len(rows)
    ss = sum(n * (x / n - p) ** 2 for x, n in rows)
    tau2 = (ss - (m - 1) * p * (1 - p)) / (N - sum(n * n for _, n in rows) / N)
    return (p, 0.0, float("inf")) if tau2 <= 0 else (p, tau2 ** 0.5, p * (1 - p) / tau2 - 1)

# asof.py
@dataclass(frozen=True)
class Snapshot:
    date: str; captured_at_utc: datetime; through_week: dict[str, int | None]   # per nflverse team

def detect_through_week(pff_rec, weekly, xw, roster_week) -> dict[str, int | None]:
    """A2: largest week w at which every audited player of the team matches receptions and yards."""

def eligible(snap: Snapshot, game, decision_ts: datetime) -> bool:
    """A1 + A3. True only if captured before decision_ts and both teams' through_week < game.week."""
    if snap.captured_at_utc > decision_ts: return False
    return all(snap.through_week.get(t) is not None and snap.through_week[t] < game.week
               for t in (game.home, game.away))

def pick_snapshot(snaps: list[Snapshot], game, decision_ts) -> Snapshot | None:
    ok = [s for s in snaps if eligible(s, game, decision_ts)]
    return max(ok, key=lambda s: s.captured_at_utc) if ok else None

# deltas.py
COUNT_COLS = {"receiving": ["routes","targets","receptions","yards","touchdowns","slot_snaps",
                            "wide_snaps","inline_snaps","pass_blocks","pass_plays"], ...}
def weekly_delta(before, after, team_through_before, team_through_after):
    """A4. Returns (delta_df, restatements). Void when game_count step != 1 or any count falls."""

# denominators.py
def team_dropbacks(pbp, season, team, weeks) -> int: ...
def check_band(qb_sum, ol_max) -> bool: return DENOM_BAND[0] <= qb_sum / ol_max <= DENOM_BAND[1]

# role_shift.py
def triggers(state, injuries, depth, decision_ts) -> list[Trigger]: ...
def allocate_vacancy(out_player, candidates, db_exp, cap=0.95) -> dict[str, float]: ...

# props_map.py
def p_receptions_at_least(k, rp, db_exp, tprr, catch, phi) -> float: ...   # NB targets, binomial thinning
def p_rec_yards_at_least(y, rp, db_exp, tprr, catch, ypr, adot, kappa, phi) -> float: ...
```

`build.py` writes one row per `event_id × gsis_id × market × rung` with: feature values, `w` per feature, `snapshot_date`, `through_week_home/away`, `xw_conf`, open triggers, `lineage_sha` (hash of input file hashes) and `shadow = true`.

## 8. Tests

Golden values are from the 2026-12-26 snapshot [M, C].

| # | Test | Assertion |
|---|---|---|
| T01 | Header contract | Five files; data rows 496 / 96 / 988 / 835 / 809; every column named in §5.2 present |
| T02 | Parser | A row with a quoted comma parses to the header's field count (guards the `headshot_url` case in `nfl_week_*.csv`) |
| T03 | Crosswalk | 1,904 of 1,904 PFF players mapped; 1,871 by id; name matches carry `xw_conf = 0.9` until audited |
| T04 | Stat audit | 469 of 469 receivers equal on receptions and yards at through-game; a single altered yard quarantines that player |
| T05 | Leak | `eligible(snapshot 2026-12-26, 2026_16_HOU_PHI)` is False; `2026_16_CIN_IND` is True; an equality join on week raises |
| T06 | Through-week | BUF, CHI, DEN, GB, HOU, LA, PHI, SEA → 16; all others → 15; KC is 15 despite a 15-game row (Josh Downs) |
| T07 | Team games | `max(player_game_count)` is never used; Kirk Cousins (MIN, 15 games) raises a trade flag, not a team-games change |
| T08 | Denominator band | Ratios 0.38 (ARZ), 0.20 (IND), 0.35 (LV), 1.72 (ATL), 1.59 (BLT), 1.54 (MIN) fail; CHI 0.946 and HST 0.932 pass |
| T09 | Target identity | League PFF/official target ratio within [0.93, 0.98] (measured 0.955); receptions and yards ratio exactly 1 |
| T10 | Shrink goldens | Lamb targets per route `(150 + 52·0.1812)/(484 + 52) = 0.2974`; Lamb catch `(102 + 47·0.647)/(150 + 47) = 0.6721`; Campbell win rate `(24 + 92·0.0847)/(274 + 92) = 0.0869`; V. Miller `(18 + 93·0.1187)/(120 + 93) = 0.1363`; Stroud pressure `(243 + 162·0.3606)/(612 + 162) = 0.3894`; Thuney allowed `(26 + 335·0.0481)/(606 + 335) = 0.0448`. Tolerance 0.0005 |
| T11 | `mom_k` | Reproduces `k = 52 ± 1` for WR targets per route and `k = ∞` for WR TD per target |
| T12 | Blank handling | Blank grade → weight 0 and null value; never 0.0 |
| T13 | Delta validity | Synthetic pair: count falls → `restatement_event`, delta void; game count +2 → void; +1 with rising counts → valid |
| T14 | Append-only invariance | Features for week `w` are byte-identical before and after later snapshots are added |
| T15 | Vacancy conservation | `Σ_j (rp_j' − rp_j)·DB_exp ≤ V`; no `rp_j' > 0.95`; allocation weights sum to 1 |
| T16 | Monotonicity | Floor probability is non-decreasing in `rp`, `tprr`, `catch`; non-increasing in `phi` when the mean is above the rung |
| T17 | Overdispersion sanity | With fitted `phi`, predicted 3+ reception rate for the 6–8 bucket is within 2 pp of 74.7% |
| T18 | Path guard | Any input path ending `.db`, `-wal` or `-shm` raises before open |
| T19 | Staleness | Age 8 days → weight × `exp(−7/8) = 0.417`; age 25 days → 0 |

## 9. Backtest job spec: lift for safe floor legs

### 9.1 Design

| Stage | Question | Data | Can start |
|---|---|---|---|
| BT-0 Baseline | How good is a leak-free usage model without PFF? | `nfl_week_2020–2025`, snap counts, play-by-play | Now |
| BT-1 Value of information | Would route-level role data have improved floors? Proxy `rp` by pass-snap share from nflverse participation, WRs only | Participation files 2023–2025 (need restoring; CLA-027 §2.1 [R]) | After restore |
| BT-2 Forward PFF | Do real PFF features improve floors, and do they beat the ask? | Weekly PFF captures; Kalshi `KXNFLREC`, `KXNFLRECYDS` ladder export | Week 17 as rehearsal; 2027 season as the test |

Models: **M0** = count model with expected targets from `T4`, position-mean catch rate and yards per reception, fitted `phi`. **M1** = M0 with expected targets replaced by `rp · DB_exp · tprr_post` and PFF-shrunk catch and yards terms. **M2** = M1 plus the §6 role-shift allocation. Each step is one pre-registered comparison.

Leg universe: receiving yards 15+, 25+, 40+; receptions 2+, 3+, 4+; passing yards 150+, 175+, 200+; rushing yards 25+, 40+ (reported, not gated). "Safe" means model probability ≥ 0.85. Anytime TD is scored separately because its probabilities never reach the safe band (40% at best in §5.4).

Metrics, all clustered by game:

1. Paired Brier difference `Brier(M0) − Brier(M1)` on the union of legs either model rates ≥ 0.80. Primary.
2. Calibration in the 0.80–0.90 and 0.90+ bands: claimed minus realised, and slope.
3. Top-N precision per slate: hit rate of each model's five and ten highest-probability legs, one leg per player.
4. Survival of four-leg and eight-leg floor combinations drawn from distinct games.
5. BT-2 only: realised hit rate minus ask price after fees on legs with `model − ask ≥ 2 pp`.

### 9.2 Power [C]

- Safe-leg supply: buckets with `T4 ≥ 8` give 1,701 player-games in six seasons, about 284 a season; adding 6–8 at the 15+ and 2+ rungs gives about 650 a season.
- Comparing raw hit rates cannot work in one season: detecting 86% against 88% at 80% power needs `7.84 × (0.86·0.14 + 0.88·0.12) / 0.02² ≈ 4,430` legs per arm.
- The paired Brier test is far tighter. If the two models' probabilities differ by about 0.04 per leg [P], the per-leg paired difference has a standard deviation near `2 × 0.36 × 0.04 ≈ 0.03`. With 1,500 legs and a design effect of 1.5, the standard error is about 0.00095, so a Brier gain of 0.0027 is detectable at 2.8 standard errors. That is about two seasons of receiver floors, or one season if all three reception rungs and three yardage rungs count (they are correlated; the clustering handles it).
- BT-1 on 2023–2025 has roughly 3 × 650 = 1,950 safe-band player-games and can answer the direction question before 2027.
- Role-shift (M2) has about 23 star-out team-games a season (137 in six). It can be scored only pooled across seasons, in BT-0/BT-1.

### 9.3 Gates

| Gate | Pass condition | If it fails |
|---|---|---|
| G0 Data | ≥ 8 reconciled Tuesday snapshots; stat audit 100%; crosswalk ≥ 99%; zero A3 violations | Fix capture; no modelling |
| G1 Baseline honesty | M0 claimed-minus-realised within ±3 pp in both safe bands on 2024–2025 holdout | Fix `phi`; do not proceed |
| G2 Information value | BT-1 paired Brier gain > 0 with a 95% interval excluding 0 | Stop: PFF route data is unlikely to help floors; keep only the role-shift flags |
| G3 Forward outcome | BT-2 gain > 0 on ≥ 1,500 legs; safe-band calibration within ±3 pp | Keep in shadow |
| G4 Price | Hit rate minus ask ≥ +2 pp after fees on ≥ 300 legs with real asks | Calibration use only; no promotion |
| G5 Owner | Sign-off; NFL props exclusion lifted separately | — |

Kill rule: two consecutive four-week windows in BT-2 with safe-band realised rate more than 5 pp below claimed.

### 9.4 Job file

```yaml
job: pff_floor_lift_v1
owner: Freebuff            # review: NFL Specialist
mode: research_shadow      # writes no pick, no order
schedule: "Tue 10:30 PT weekly in season; BT-0/BT-1 once on demand"
inputs:
  pff_normalized: research/matchup_features/cos100_paid_feeds/normalized/<date>/pff__*.parquet
  crosswalk:      .../crosswalk_players_<date>.parquet
  weekly:         data/raw/nfl_week_{2020..2026}.csv
  snaps:          data/raw/nfl_v2/snap_counts_{2020..2026}.csv
  pbp:            data/_guardian_backfill/<date>/nfl/play_by_play_2026.csv.gz
  schedule:       data/raw/nfl_games.csv
  ladders:        <read-only export of KXNFLREC / KXNFLRECYDS quotes; never the live DB>
asof:
  decision_ts: kickoff - 60m
  rules: [A1, A2, A3, A4, A6, A7, A8]
split:
  scheme: walk_forward_by_week
  train: all weeks strictly before the test week; earlier seasons included
  frozen: [phi, kappa, K table, role-shift gamma]   # refit only at season boundaries
models: [M0, M1, M2]
legs:
  rec_yards: [15, 25, 40]
  receptions: [2, 3, 4]
  pass_yards: [150, 175, 200]
  rush_yards: [25, 40]
  safe_threshold: 0.85
metrics: [paired_brier, band_calibration, topN_precision, combo_survival, ask_relative]
cluster: game_id
bootstrap: 2000
leak_checks: [T05, T14, shuffled_future_snapshot]
outputs:
  - research/pff_features/store/backtest/<run_id>/legs.parquet
  - research/pff_features/store/backtest/<run_id>/REPORT.md
abort_if: [stat_audit < 1.0, any team unreconciled on > 2 slates, DENOM_BAND failures unhandled]
```

## 10. NCAAF

| Item | Position |
|---|---|
| Feed coverage | None. All rows are NFL [M] |
| Market | Kalshi lists no NCAAF player props; college prop work is research only [R: CLA-012 §1] |
| Season left | Bowls and playoff only, about 25–30 games [P]; no claim is possible |
| If a college export is added | Separate source directory `pff_ncaaf`; the same five summaries plus rushing; a new crosswalk to our college ids on name + team + position + class, with the X3 stat audit against box scores as the acceptance test |
| Shrinkage | Do not reuse §5.1. College talent spread is wider and schedules are 12–13 games with very uneven opponents. Re-estimate `k` per position with `mom_k`, and add an opponent adjustment before any cross-team comparison |
| Best first use | Role-shift only: opt-outs and portal departures change route participation overnight (CLA-029 covers attrition). The §6.2 allocation applies unchanged once `rp` exists |
| Recommendation | Do not capture or buy college PFF until a posted prop market with history exists. Keep `league` as a column in every table so the code path is ready |

## 11. Tickets and owner decisions

| ID | Owner | Size | Deliverable | Acceptance |
|---|---|---|---|---|
| P50-01 | Data Guardian | S | Capture cadence (Tue/Thu/Sat/Sun); manifest adds `season`, `through_week_by_team` | Four captures in week 17; manifest fields present |
| P50-02 | Freebuff | S | Port `CLA-050_scripts` queries to Python; confirm every [M] number here | Differences listed; none above rounding |
| P50-03 | Freebuff | M | `contracts.py`, `shrink.py`, `crosswalk.py`, `asof.py` with tests T01–T12, T18, T19 | Tests pass on the 2026-12-26 snapshot |
| P50-04 | Freebuff | M | `deltas.py`, `denominators.py`; tests T08, T13, T14 | First valid weekly delta after the second Tuesday capture |
| P50-05 | NFL Specialist | M | BT-0: fit `phi` and yardage spread; gate G1 | Safe-band calibration within ±3 pp on 2024–2025 |
| P50-06 | NFL Specialist | M | Restore participation files; run BT-1; gate G2 | One-page result with the paired Brier interval |
| P50-07 | Freebuff | M | `role_shift.py`; calibrate `γ` to §6.1; test T15 | Reproduces 29% absorption within 5 points on 2020–2025 |
| P50-08 | Data Guardian | S | Read-only export of Kalshi NFL receiving ladders for BT-2 | File with timestamps, asks and settlement |
| P50-09 | Owner + Data Guardian | S | Add `rushing_summary` and `run_defense_summary` to the PFF pull | Files in the next capture |
| P50-10 | NFL Specialist | L | BT-2 forward run through 2027; gates G3–G4 | Weekly shadow report |

Decisions for the owner:

1. Approve the four-times-weekly capture (P50-01). It costs nothing extra and the data cannot be recovered later.
2. Add the two rushing exports (P50-09). Without them PFF contributes almost nothing to rushing props.
3. Confirm that no college PFF capture is wanted for now (§10).
4. Confirm the safe-leg threshold of 0.85 and the rung list in §9.1.

## 12. Limits of this report

- No PFF feature was tested against outcomes or prices. §5.4 and §6.1 measure the baseline and the free-data role-shift effect only.
- Shrinkage constants come from one cross-section under a binomial assumption (§5.1 limits).
- The §5.5 tier table still includes three teams with inflated denominators.
- §5.4 and §6.1 inherit the "row exists only with a stat" selection in the weekly files; star-out weeks are inferred from missing rows, not from injury reports.
- The 2026 rows are whatever the repo files contain; I did not validate them against an outside source.
- No price data was opened, so nothing here is an edge claim. The Poisson-overstatement finding in §5.3 uses an assumed 0.66 catch rate.
- All Python in §7 is unexecuted and must pass §8 before use.
