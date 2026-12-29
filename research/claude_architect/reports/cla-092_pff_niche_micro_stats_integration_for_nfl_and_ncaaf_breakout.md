# CLA-092 — PFF niche micro-stats integration for NFL and NCAAF: breakouts, *PROT floors and role shifts

**Author:** Claude (Chief Quant and Pre-Live Auditor) · **Written:** Sat 2026-12-26, 7:47–8:30 PM PT · **Status:** research, prototype and specification only.

## 1. Executive summary

1. **The PFF capture is one NFL season-to-date snapshot: five files, 3,224 rows, captured 2026-12-26 09:25 PT. It has no NCAAF rows, no rushing file and no weekly files.** All five files pass their manifest hashes. No file carries a season, week or date column.
2. **A working prototype now turns that snapshot into per-player features and flags.** `CLA-092_scripts/pff_features.py` ran in this session and wrote features for 470 receivers, 76 quarterbacks and 32 team units, plus 443 shadow rows for the 28 games of Weeks 16–17 that had no score in the schedule file.
3. **Coverage of the players we would bet is complete for receivers and quarterbacks, and zero for rushing.** All 171 receivers with 3+ targets a game have a PFF row (160 with enough routes to use), and all 56 active quarterbacks. All 48 lead backs have a receiving row and none has a rushing row.
4. **Most PFF receiver efficiency columns duplicate free data.** Depth of target, yards after catch and catch rate correlate 0.97–0.998 with nflverse. What PFF adds is routes, alignment and pass-block share. The gap from free snap share is small for wide receivers (r = 0.94) and largest for tight ends and backs (r = 0.82 and 0.78).
5. **The leak risk is real and is handled in code.** Eight teams' rows already include their Week 16 game. The extractor detects each team's through-week by reconciling 469 of 469 receivers against official totals, and marks ineligible any game a team's rows already contain.
6. **A walk-forward test of the flag definitions on free-data analogs (2022–2026, 9,780 player-games) found no flag that improves floor-leg accuracy over the CLA-081 detector.** Floor legs rated 0.87 or better hit 91.2% (receiving yards, 2,873 legs) and 90.3% (receptions, 3,634 legs), within one point of the predicted rate. None of 16 floor contrasts reached two standard errors.
7. **The deep-volume breakout flag finds real breakouts but adds nothing to the detector.** Flagged receivers went 100+ yards 15.8% of the time against 7.7% for the rest; the detector already said 15.1%.
8. **One lead for shadow tracking:** receivers whose snap share jumped 15+ points beat the detector at 8+ receptions (7.9% actual against 6.0% predicted, z = 3.1). Six of 58 contrasts passed two standard errors where three are expected by chance, so this is a lead, not an edge.
9. **Recommendation:** wire the extractor as a shadow writer at **$0.00** stake, record every flag, veto nothing, and promote only through the gates in §11. PFF-only inputs cannot be validated until weekly captures accumulate, so the capture cadence is the one urgent item.

Decisions for Blaine are in §13.

---

## 2. Scope, rules kept and evidence labels

- **Scope:** NFL and NCAAF only, both inside the six core sports. Nothing here touches soccer, tennis, UFC or any other sport.
- **Guardrails kept:** no database opened; no production file edited; no daemon, recorder or port touched; no order, RFQ or cash-out; no commit or push; no secrets read. Writes are this report and files under `research/claude_architect/reports/CLA-092_scripts/`.
- **Standing rules carried into the design (§10.4):** every Kalshi parlay keeps Protected Picks on; every YES player prop stays on its *PROT ticker; a Dabble slip is exactly 16 legs; when a safer ceiling rung is at its exposure cap the builder switches to a different player and never takes a tighter rung; true hit probability and calibration rank ahead of quote EV; stakes are in dollars.
- **Tooling:** Python 3.13 with pandas ran in this session, so the prototype code in this report **was executed**. One chained shell command was refused by the permission layer; each script was then run as a single command.
- **Evidence labels:** **[M]** measured in this session · **[V]** read in this session · **[R]** reported by another repo document · **[H]** design proposal or hypothesis · **[P]** assumed parameter · **[U]** not verifiable from disk.

Inputs read: `research/discovery/niche_micro_stats_catalog.md`, the CLA-050 and CLA-066 reports and script notes, the CLA-081 extracts, `data/_guardian_paid_feeds/pff/2026-12-26/`, the CoS-100 crosswalk CSV, and the 2026-12-26 nflverse backfill (`nfl_week_2026.csv`, `nfl_games.csv`, `snap_counts_2026.csv`).

---

## 3. Inventory of the captured PFF files [M]

Directory: `data/_guardian_paid_feeds/pff/2026-12-26/`. Manifest: `captured_at_utc 2026-12-26T17:25:38`, 5 files, 3,224 data rows.

| File | Rows | Columns | Hash matches manifest | Positions (largest groups) | Games per row |
|---|---:|---:|---|---|---|
| `receiving_summary.csv` | 496 | 47 | yes | WR 223, HB 126, TE 121, FB 12, QB 7 | 1–15 |
| `passing_summary.csv` | 96 | 44 | yes | QB 76, WR 11, P 7, HB 2 | 1–15 |
| `offense_blocking.csv` | 988 | 31 | yes | WR 242, TE 142, HB 137, G 136, T 121, QB 76, C 57 | 1–15 |
| `pass_rush_summary.csv` | 835 | 34 | yes | DI 219, ED 195, LB 147, S 147, CB 115 | 1–15 |
| `defense_coverage_summary.csv` | 809 | 40 | yes | CB 189, S 175, ED 174, LB 164, DI 94 | 1–15 |

Facts that hold for all five files:

- 32 team codes, all NFL. **No college team appears anywhere.**
- No `season`, `week`, `date` or `game_id` column. The only timestamp is the manifest.
- No duplicated `player_id` within a file: a traded player has one row with his new team and his full-season counts.
- Every file is season-to-date. There is no single-game file.

**Blank cells (share of rows, columns with any blank):**

| File | Column: blank % |
|---|---|
| receiving | `grades_pass_block` 32.5, `contested_catch_rate` 31.3, `grades_hands_drop` 4.8, `yards_per_reception` 4.8, `yards_after_catch_per_reception` 4.8, `drop_rate` 3.8, `grades_hands_fumble` 3.8, `yprr` 1.6, `grades_pass_route` 1.0 |
| passing | `grades_run` 17.7, `pressure_to_sack_rate` 17.7, `drop_rate` 8.3, `accuracy_percent` 2.1, `avg_depth_of_target` 2.1 |
| blocking | `pbe` 29.6, `grades_pass_block` 29.0, `grades_run_block` 5.0, `non_spike_pass_block_percentage` 4.7, `pass_block_percent` 4.6 |
| pass rush | `true_pass_set_pass_rush_win_rate` 12.5, `true_pass_set_prp` 12.5, `true_pass_set_grades_pass_rush_defense` 11.7, `true_pass_set_pass_rush_percent` 2.9, `pass_rush_win_rate` 0.4, `prp` 0.4 |
| coverage | `coverage_snaps_per_reception` 24.4, `yards_per_reception` 24.4, `longest` 24.4, `avg_depth_of_target` 21.4, `catch_rate` 21.4, `coverage_snaps_per_target` 21.4, `forced_incompletion_rate` 21.4, `grades_pass_rush_defense` 16.3, `missed_tackle_rate` 10.4, `grades_tackle` 5.4, `grades_run_defense` 3.5 |

Every blank is a rate or grade with a zero denominator (no targets, no pass-block snaps, no true pass sets). Count columns are never blank. The extractor therefore computes its rates from counts and treats a blank as "no qualifying snaps", never as zero.

**Not captured** (confirmed absent from the directory [V]): `rushing_summary`, `run_defense_summary`, any weekly or single-game export, any split by man/zone, pressure, play-action or depth, any red-zone file, and any NCAAF file.

---

## 4. Field map: PFF column → CLA-050 feature → CLA-066 item → extractor column

Status key: **built** = computed by the prototype and written to an output file; **unit** = used inside a team-unit feature; **check** = used for an integrity test only; **held** = stored by the normalizer but used by no feature, with the reason given.

### 4.1 `receiving_summary.csv` (47 columns)

| PFF columns | CLA-050 family | CLA-066 / catalog item | Extractor column | Status |
|---|---|---|---|---|
| `player`, `player_id`, `position`, `team_name`, `franchise_id` | crosswalk X1–X4 | — | `gsis`, `xw_method`, `team_pff`, `team`, `multi_team` | built |
| `player_game_count` | A10 (never used as team games) | — | `player_game_count`, `thin` | built |
| `routes`, `pass_plays` | R1 route participation | NFL-11 route role | `rp`, `routes_pg` | built |
| `route_rate` | R1 (vendor version: routes ÷ own pass plays) | NFL-11 | `route_rate` | built (kept beside `rp`) |
| `targets` | R2 targets per route | NFL-11 `tprr` | `tprr_raw`, `tprr_post`, `w_tprr`, `off_tgt_ratio` | built |
| `receptions`, `yards` | R3; stat audit X3 | NFL-03 proxy | `catch_raw`, `catch_post`, `catch_rel`, `ypr_post`, `stat_audit` | built |
| `caught_percent`, `yards_per_reception` | R3 (vendor rates) | NFL-03 | recomputed from counts | check |
| `avg_depth_of_target` | R4 | CLA-066 `adot_rel` | `adot_post`, `pct_adot_post` | built |
| `yards_after_catch`, `yards_after_catch_per_reception` | R7 | — | `yac_per_rec`, `yac_share` | built |
| `contested_targets`, `contested_receptions`, `contested_catch_rate` | R7 | NFL-11 contested share | `contested_post` | built (targets only; catch rate too thin) |
| `drops`, `drop_rate` | — | NFL-03, NFL-11 | `drop_rate` (gate inside `brk_cold_catch`) | built |
| `slot_snaps`, `wide_snaps`, `inline_snaps` (+ `_rate` twins) | R5 alignment | NFL-11 | `align_slot`, `align_wide`, `align_inline`, `opp_cov_tilt_z` | built |
| `pass_blocks`, `pass_block_rate` | R6 block share | — | `blk_share`, `risk_blocker` | built |
| `yprr` | — | — | `yprr`, `yprr_post` | built |
| `grades_pass_route` | G1 grade prior | — | `grades_pass_route`, `pct_grades_pass_route` | built (prior use only) |
| `touchdowns` | TD per target: no between-player spread for WRs [R: CLA-050 §5.1] | — | — | held: use volume, not a TD rate |
| `avoided_tackles`, `first_downs`, `longest`, `epa`, `positive_epa_percent`, `targeted_qb_rating`, `interceptions`, `fumbles`, `penalties`, `declined_penalties`, `grades_offense`, `grades_pass_block`, `grades_hands_drop`, `grades_hands_fumble` | — | — | — | held: outcome-conversion or opaque grades with no tested use |

### 4.2 `passing_summary.csv` (44 columns)

| PFF columns | CLA-050 family | CLA-066 / catalog item | Extractor column | Status |
|---|---|---|---|---|
| `dropbacks`, `def_gen_pressures` | Q1 pressure faced | NFL-04 | `qb_press_post`, `risk_pressure_faced` | built |
| `sacks`, `pressure_to_sack_rate`, `sack_percent` | Q2 sack per pressure | NFL-04 `press_mismatch` | `qb_p2s_post`, `risk_sack_prone` | built |
| `scrambles` | Q3 scramble rate | NFL-06 (overall proxy only) | `qb_scr_post`, `brk_scrambler` | built |
| `turnover_worthy_plays`, `twp_rate`, `passing_snaps` | Q4 | — | `qb_twp_post` | built |
| `accuracy_percent`, `aimed_passes`, `attempts`, `thrown_aways`, `spikes`, `bats`, `hit_as_threw`, `completions`, `drops` | — | NFL-01 `pff_adj_incompletion` | `adj_incompletion`, `aimed_identity_ok` | built; **rejected as a leg adjuster** [R: CLA-066 §10] |
| `avg_time_to_throw`, `avg_depth_of_target`, `big_time_throws`, `btt_rate` | Q4 variance | NFL-04 `ttt_x_press` | `avg_time_to_throw`, `avg_depth_of_target`, `btt_rate` | built (stored; no flag) |
| `grades_pass` | G1 | — | `grades_pass` | built (prior use only) |
| `yards`, `ypa`, `completion_percent`, `touchdowns`, `interceptions`, `qb_rating`, `first_downs`, `epa`, `positive_epa_percent`, `drop_rate`, `grades_offense`, `grades_run`, `grades_hands_fumble`, `penalties`, `declined_penalties` | — | — | — | held: free data has the counts; conversion rates do not stabilise in a season [R: CLA-050 §5.1] |

`aimed_passes = attempts − thrown_aways − spikes − bats − hit_as_threw` holds for 76 of 76 quarterback rows [M], confirming the CLA-066 §3 definition audit.

### 4.3 `offense_blocking.csv` (31 columns)

| PFF columns | CLA-050 family | CLA-066 / catalog item | Extractor column | Status |
|---|---|---|---|---|
| `pressures_allowed`, `snap_counts_pass_block` | P2 pass-block unit | NFL-04 | `pra_unit_sum5`, `z_pra_unit_sum5`, `press_idx_z` | unit |
| `grades_run_block`, `snap_counts_run_block` | B1 run-block unit | NFL-10 context | `runblk_unit_grade` | unit |
| `snap_counts_pass_play` | H2 denominator band | — | `denom_ratio_qb_over_ol`, `denom_band_ok` | check |
| `snap_counts_lt/lg/ce/rg/rt/te` | S6 line attrition | — | — | held: needs the injury report and a second snapshot |
| `sacks_allowed`, `hits_allowed`, `hurries_allowed`, `pbe`, `grades_pass_block`, `pass_block_percent`, `non_spike_pass_block`, `non_spike_pass_block_percentage`, `block_percent`, `snap_counts_block`, `snap_counts_offense`, `grades_offense`, `penalties`, `declined_penalties` | — | — | — | held: components of `pressures_allowed`, or grades |

### 4.4 `pass_rush_summary.csv` (34 columns)

| PFF columns | CLA-050 family | CLA-066 / catalog item | Extractor column | Status |
|---|---|---|---|---|
| `pass_rush_wins`, `pass_rush_opp`, `player_game_count` | P1 pass-rush unit | NFL-04 | `prwr_unit`, `z_prwr_unit`, `press_idx_z` | unit |
| `total_pressures`, `sacks`, `hits`, `hurries`, `prp`, `pass_rush_win_rate`, `pass_rush_percent`, `snap_counts_pass_rush`, `snap_counts_pass_play`, `batted_passes` | P1 alternates | NFL-04 `def_pressure_rate` | — | held: `total_pressures ÷ pass_rush_opp` is the documented alternate, not yet wired |
| 13 `true_pass_set_*` columns | — | — | — | held: blank on 12% of rows; no tested use |
| `grades_pass_rush_defense`, `penalties`, `declined_penalties` | — | — | — | held |

### 4.5 `defense_coverage_summary.csv` (40 columns)

| PFF columns | CLA-050 family | CLA-066 / catalog item | Extractor column | Status |
|---|---|---|---|---|
| `targets`, `snap_counts_coverage` | C1 targeted rate by group | NFL-11 complement | `cov_tgt_per_snap_CB/S/LB` | unit |
| `yards`, `yards_per_coverage_snap` | C2 yards per coverage snap | — | `cov_ypcs_CB/S/LB`, `opp_cov_tilt_z` | unit |
| `receptions`, `catch_rate`, `forced_incompletes`, `forced_incompletion_rate`, `pass_break_ups`, `interceptions`, `dropped_ints`, `qb_rating_against`, `avg_depth_of_target`, `yards_after_catch`, `yards_per_reception`, `coverage_snaps_per_target`, `coverage_snaps_per_reception`, `coverage_percent`, `touchdowns`, `longest` | — | NFL-11 | — | held: catch rate allowed has near-zero between-player spread [R: CLA-050 §5.1] |
| `tackles`, `assists`, `stops`, `missed_tackles`, `missed_tackle_rate`, `grades_*` (6), `snap_counts_pass_play`, `penalties`, `declined_penalties` | — | — | — | held |

### 4.6 CLA-066 items the feed cannot serve

| Catalog item | Needed source | PFF snapshot offers |
|---|---|---|
| NFL-02 directional over/under throws | new charting | nothing |
| NFL-03 catchable targets | FTN `is_catchable_ball` | drops and catch rate only |
| NFL-05 blitz rate, NFL-07 first read | FTN | nothing |
| NFL-06 scrambles against man | participation labels | overall scramble rate only |
| NFL-08 red-zone snap share | participation | nothing |
| NFL-09 box counts, NFL-10 yards before contact | NGS, PFR | run-block grade only; no rusher file |

The niche catalog lists no NCAAF item [V]; a search of the file for NCAAF, CFB and "college football" returned nothing.

---

## 5. The prototype extractor

File: `research/claude_architect/reports/CLA-092_scripts/pff_features.py` (executed; about 560 lines). It reads CSV only, refuses any path ending `.db`, `.sqlite`, `-wal` or `-shm`, and writes only under its `--out-dir`.

### 5.1 Pipeline

| Step | What it does | Rule it implements |
|---|---|---|
| 1 | Loads the five CSVs, recomputes each SHA-256 against the manifest, writes `inventory.json` | integrity |
| 2 | Maps `player_id` to GSIS through the CoS-100 crosswalk | CLA-050 X1 |
| 3 | **Through-week audit.** For each team, finds the latest played week at which at least 90% of its receivers' PFF receptions and yards equal nflverse cumulative totals | CLA-050 A2, X3 |
| 4 | Builds each receiver's dropback denominator from nflverse team-weeks, scaled to PFF's dropback definition | CLA-050 H2 |
| 5 | Re-estimates shrinkage constants by method of moments and computes posterior rates | CLA-050 §5.1 |
| 6 | Joins the latest-game snap share from `snap_counts_2026.csv`, filtered to weeks at or before the team's through-week | role shift |
| 7 | Derives the team quarterback state from who threw | CLA-066 `new_pairing` proxy |
| 8 | Sets floor, breakout and role-shift flags | §5.4–5.6 |
| 9 | Builds team units and quarterback features | CLA-050 P1–P3, B1, C1–C2, Q1–Q4 |
| 10 | Writes one shadow row per upcoming game × player with as-of eligibility and staleness | CLA-050 A1, A3, A8 |

### 5.2 Denominator and audit results [M]

- **Stat audit:** 470 receiver rows (WR 223, HB 126, TE 121); 470 mapped to a GSIS id (459 by PFF id, 11 by name); **469 pass** the receptions-and-yards audit; 1 has no weekly row. This reproduces CLA-050's 469 of 469.
- **Through-week:** 16 for BUF, CHI, DEN, GB, HOU, LA, PHI, SEA; 15 for the other 24 teams. In every team the audit separates the weeks cleanly: for example CHI matches 15 of 15 receivers at Week 16 and 7 of 15 at Week 15.
- **Dropback scale:** PFF dropbacks ÷ nflverse (attempts + sacks) = 1.058 league-wide. The weekly file has no scramble column, so the extractor multiplies team (attempts + sacks) by this factor.
- **Route participation `rp`** = `routes ÷ (mean team dropbacks in the weeks the player has a stat row × player_game_count)`. No row is null and the maximum is 0.929. This denominator follows a traded player across teams, which the PFF `team_name` cannot do.
- **Team-label denominators still fail for six teams** (ARI, ATL, BAL, IND, LV, MIN), the same six CLA-050 found. The extractor reports the band check and does not use that denominator.
- **Shrinkage constants** re-estimated in code match CLA-050 to within one unit for all 16 shared cells (for example WR targets per route k = 52.4, TE catch rate k = 195.4, QB scramble rate k = 66.9). Two new cells: TE contested share k = 61 and HB contested share k = 277.

### 5.3 Receiver feature definitions

`post(x, n) = (x + k·π) / (n + k)` with `π` the position mean and `k` from §5.2. `pct_*` is the percentile within position among players with 100+ routes.

| Column | Formula | Channel |
|---|---|---|
| `rp` | §5.2 | exposure |
| `tprr_post`, `w_tprr` | `post(targets, routes)`; `routes / (routes + k)` | mean |
| `catch_post`, `catch_rel` | `post(receptions, targets)`; raw catch rate − position mean | mean; regression signal |
| `ypr_post` | `(yards + 30·π) / (receptions + 30)` [P] | mean |
| `adot_post` | target-weighted shrink with 25 targets [P] | variance |
| `yprr_post` | `(yards + 100·π) / (routes + 100)` [P] | mean |
| `contested_post`, `yac_per_rec`, `yac_share` | `post(contested_targets, targets)`; YAC ÷ receptions; YAC ÷ yards | variance |
| `align_slot/wide/inline`, `blk_share` | snaps ÷ `pass_plays`; `pass_blocks ÷ pass_plays` | role, matchup |
| `exp_tgt_pg_pff` | `routes_pg × tprr_post` (PFF-charted targets) | mean |
| `exp_rec_pg`, `exp_yds_pg` | `exp_tgt_pg_pff × catch_post`; `× ypr_post` | mean |
| `off_tgt_ratio` | official targets ÷ PFF targets | unit conversion |
| `sn_last`, `sn_prev3`, `sn_season`, `sn_trend` | latest-game offensive snap share; mean of the three before; season mean; `sn_last − sn_prev3` | role shift |
| `rp_now_est` | `min(1, sn_last × rp / sn_season)` | role shift |

`exp_*` are in PFF-target units at the team's season-average pass volume. They are ranking aids. They are not leg probabilities and must not be compared with a rung without the CLA-050 count model and its overdispersion term.

### 5.4 Breakout flags (right tail)

| Flag | Exact rule | Basis |
|---|---|---|
| `brk_deep_volume` | `pct_adot_post ≥ 0.70` and `pct_tprr_post ≥ 0.60` and `routes_pg ≥ 25` (WR), 20 (TE), 15 (HB) and not `thin` | [H]; tested by analog in §9 |
| `brk_cold_catch` | `targets ≥ 30` and `pct_catch_rel ≤ 0.10` and `drop_rate ≤` position median among 30+ target players | mirror of the CLA-066 catch-rate regression; [H] |
| `brk_role_up` | `sn_trend ≥ +0.15` or `rp_now_est − rp ≥ +0.15` | tested by analog in §9 |
| `brk_scrambler` (QB) | 100+ dropbacks and `qb_scr_post` in the top fifth | scramble rate is the most stable QB trait [R: CLA-050 §5.1] |

Counts in this snapshot [M]: `brk_deep_volume` 26, `brk_cold_catch` 2, `brk_role_up` 66, `brk_scrambler` 10. Examples of deep volume: Adonai Mitchell, Christian Watson, Davante Adams, Matthew Golden, Chris Olave, Jameson Williams, DeVonta Smith, DJ Moore.

How a breakout flag is meant to be used: as a **blow-up warning on a NO ceiling leg** and as a candidate list for the CLA-081 detector. It is not a reason to buy a YES tail rung. If a flagged player's safer (higher) ceiling rung is at its exposure cap, the builder switches to a different player; it does not take a tighter rung on the flagged one.

### 5.5 *PROT floor safety tier

For YES floors on receptions and receiving yards. Every such leg stays on its *PROT ticker; the tier only decides whether the player is offered to the floor pool at all.

| Input flag | Exact rule | Basis |
|---|---|---|
| `reconciled` | `stat_audit = pass` and the team has a through-week | CLA-050 X3 |
| `thin` | fewer than 4 games or fewer than 100 routes | CLA-050 H7 |
| `floor_role_ok` | WR or TE, `rp ≥ 0.60`, not thin, reconciled | CLA-050 §5.5 |
| `risk_hot_catch` | `targets ≥ 30` and `pct_catch_rel ≥ 0.90` | CLA-066 §5.4 lead |
| `risk_deep_role` | `targets ≥ 20` and `pct_adot_post ≥ 0.80` | CLA-066 §5.4 lead (yard floors) |
| `risk_blocker` | TE or HB with `blk_share ≥ 0.15` | CLA-050 S4 |
| `risk_new_pairing` | the team's last-game primary passer threw under 30% of its season attempts | proxy for CLA-066 §5.5 |
| `risk_multi_team` | more than one team this season, or PFF team ≠ team of record | CLA-050 H1 |
| `risk_snap_down` | `sn_trend ≤ −0.15` | role shift |
| `risk_absent_last` | no snap in the team's most recent game | role shift |

Tier: **X** if not reconciled or thin · **C** if `floor_role_ok` is false or two or more risks · **B** if exactly one risk · **A** if none.

Counts for the 344 WR and TE rows [M]: A 44, B 47, C 111, X 142. Among the 117 with `floor_role_ok`: hot catch 11, deep role 23, blocker 1, new pairing 23, multi-team 3, snap down 24, absent last 15.

Proposed shadow action by tier [H]: A → none; B → "would require the deeper rung or switch player"; C or X → "would veto floor, switch player". **§9 shows these tiers are not validated, so the actions are recorded and never applied.**

### 5.6 Role-shift flags

One snapshot gives no PFF week-over-week change, so the role-shift layer has two parts.

**Working now (free snap data rescaled by PFF routes per snap):**

| Flag | Rule | Non-thin count [M] |
|---|---|---:|
| `rs_snap_jump = up / down` | `sn_trend ≥ +0.15` / `≤ −0.15` | 27 / 49 |
| `rs_role_gap_flag = emerging / fading` | `rp_now_est − rp ≥ +0.15` / `≤ −0.15` | 32 / 41 |
| `risk_absent_last` | no snap in the team's latest game | 39 |
| `qb_last_primary`, `risk_new_pairing` | from the weekly file | 7 teams flagged: ARI, ATL, CLE, IND, JAX, NO, PIT |

The fading list is doing its job: it catches established receivers whose last game shows a collapse in playing time (for example Chris Godwin at a 16% snap share against a 76% season mean, Drake London at 28% against 85%). Both clear the role threshold on season-to-date PFF numbers (route participation 0.85 and 0.84); the two role-shift risks are what put them in tier C.

**Written but inactive until a second reconciled snapshot exists (`rs_delta_available = false`):** the CLA-050 triggers S2 (route participation jump from `Δroutes`), S3 (alignment move), S4 (block-share move) and S5 (quarterback change from `Δdropbacks`). Rule A4 applies: a delta is valid only when both snapshots reconcile, the game count rises by exactly one and no count falls.

**Not in this extractor:** S1 announced vacancy and S6 line attrition need the timestamped injury capture. CLA-091 owns the vacancy cascade; this layer supplies `rp`, `tprr_post` and alignment to it.

### 5.7 Quarterback and team-unit outputs [M]

- 76 quarterback rows, 46 with 100+ dropbacks. `risk_sack_prone` (top fifth of sacks per pressure) flags 10, including Baker Mayfield (0.255), Fernando Mendoza (0.253), Justin Herbert (0.230). `is_last_primary` marks whether each was his team's most recent primary passer.
- 19 teams have two or more quarterbacks with 30+ attempts, so season-to-date receiver lines on those teams mix passers.
- Team units across 32 teams: pass-rush win-rate unit 0.088 to 0.118 (median 0.101); five-starter pressure-allowed sum 0.200 to 0.284 (median 0.242); run-block grade 55.4 to 79.4; cornerback yards per coverage snap 0.78 to 1.25.
- `press_idx_z` = opponent `z_prwr_unit` + own `z_pra_unit_sum5`. `opp_cov_tilt_z` = `wide·z_CB + slot·(z_CB + z_S)/2 + inline·(z_LB + z_S)/2` on the opponent's yards per coverage snap. Both use the vendor team label and inherit its traded-player error (§8, L7).

---

## 6. Coverage and missingness [M]

**Against the players we would actually consider** (nflverse usage over each player's last four games through his team's through-week):

| Universe | Players | With a PFF row | With a usable PFF row |
|---|---:|---:|---:|
| WR, TE, RB with 3+ targets a game | 171 | 171 (100%) | 160 (93.6%) not thin |
| RB with 8+ carries a game | 48 | 48 receiving rows | **0 rushing rows** |
| QB with 15+ attempts a game | 56 | 56 (100%) | 46 of all 76 QB rows have 100+ dropbacks |

**Within the 470 receiver rows:**

| Item | Value |
|---|---|
| Thin rows (under 4 games or under 100 routes) | 216 of 470 (46%) |
| Usable rows | 254: WR 140, TE 62, HB 52 |
| `rp` tiers, usable WR | ≥ 0.80: 37 · 0.60–0.80: 54 · 0.30–0.60: 38 · < 0.30: 11 |
| `rp` tiers, usable TE | ≥ 0.80: 7 · 0.60–0.80: 19 · 0.30–0.60: 21 · < 0.30: 15 |
| `rp` tiers, usable HB | 0.60–0.80: 2 · 0.30–0.60: 41 · < 0.30: 9 |
| Multi-team rows | 19 |
| Snap-share join (name + team) | 253 of 254 usable rows (99.6%); 463 of 470 overall |
| Null rate of every built feature on usable rows | 0% except `sn_last`, `sn_trend` 0.4% |
| `sn_trend` null on all rows | 8.5% (fewer than three games with snaps) |

**By market:**

| Market | PFF support today |
|---|---|
| Receptions and receiving-yard floors | full feature set |
| Passing-yard and completion floors | quarterback pressure, sack and scramble rates; pass-rush and pass-block units |
| QB rushing yards | scramble rate only; designed runs need play-by-play |
| Rushing yards | run-block unit grade only. **No rusher-level input.** |
| Anytime touchdown | none worth using; volume only |
| Any NCAAF market | none |

---

## 7. What PFF adds beyond free data [M]

Same players, same through-week, 218 receivers with 100+ routes and 20+ official targets:

| PFF column | Free analog | Correlation |
|---|---|---:|
| `avg_depth_of_target` | nflverse air yards ÷ targets | 0.993 |
| YAC per reception | nflverse YAC ÷ receptions | 0.998 |
| catch rate (PFF targets) | receptions ÷ official targets | 0.973 |
| `rp` (WR, n = 123) | season offensive snap share | 0.940, mean gap 0.07 |
| `rp` (TE, n = 50) | season offensive snap share | 0.818, mean gap 0.10 |
| `rp` (HB, n = 44) | season offensive snap share | 0.781, mean gap 0.13 |

- PFF charts 95.6% as many targets as the official count on these players. Among players with 20+ PFF targets the official-to-PFF ratio has median 1.04 and ranges 0.94 to 1.21. Props settle on official stats, so `tprr_post` must stay inside PFF-only ratios or be converted with `off_tgt_ratio`.
- Pass-block share is the reason snap share misleads for some positions: wide receivers block on 0.3% of pass plays, tight ends on 11.9% (32% of them at 15% or more), backs on 22.6% (89% at 15% or more).

**Consequence:** for wide receivers PFF is close to a restatement of free data. Its distinct information is the route-versus-block split for tight ends and backs, alignment, contested targets and drops. Those are the columns no free-data backtest can vouch for.

---

## 8. Leakage risks and controls

| # | Risk | Evidence | Control in the prototype | Residual |
|---|---|---|---|---|
| L1 | One snapshot holds two information weeks | 8 teams reconcile at Week 16, 24 at Week 15 [M] | `through_week` per team; a game is eligible only if both teams' through-week is below the game week | none found |
| L2 | Capture time alone looks safe when it is not | the snapshot predates Week 17 kickoffs yet lacks the Week 16 game for 24 teams | `games_missing_from_snapshot` on every row; 189 of 254 Week 17 rows are marked `ok_but_missing_latest_game` | a fresh capture is needed before Week 17 |
| L3 | Rows written after kickoff passed off as forward records | this run wrote at 04:08 UTC Dec 27, after `2026_16_CIN_IND` and `2026_16_WAS_MIN` kicked off | `written_at_utc` and `written_before_decision`; 26 of 28 games are true forward records, those two are not | the grader must filter on the field |
| L4 | Free-data joins bringing in later games | a re-downloaded snap or weekly file will contain later weeks | every free-data read is filtered to `week ≤ through_week[team]` | the free file's own capture time is not yet stamped on the row |
| L5 | Traded players | 19 multi-team receiver rows; one row carries the whole season | `risk_multi_team`; denominator follows the weekly team; tier demotion | efficiency rates still mix two offences |
| L6 | Mixed quarterbacks inside a season line | 19 teams with two or more 30-attempt passers | `qb_mix`, `risk_new_pairing` | rates are not re-split by passer until deltas exist |
| L7 | Team units built on the vendor team label | six teams fail the denominator band | band check reported; units flagged | defenders and linemen cannot be stat-audited from box data |
| L8 | PFF targets are not official targets | ratio 0.956 | `off_tgt_ratio` stored; `exp_*` labelled as PFF units | — |
| L9 | Grades are revised after first publication | [U]; the 8 Week 16 teams' grades are under 36 hours old | grades feed percentiles for priors only, never a probability | apply CLA-050 rule A6 once two snapshots exist |
| L10 | Cut-points drawn from the full cross-section | percentiles use all 32 teams in the same snapshot | legitimate as-of, because every row predates the games it feeds | early-season snapshots will have few qualified players; require 60+ per position [P] |
| L11 | "Absent last game" confused with a zero-stat game | snap counts list everyone who played, weekly stats do not | the extractor uses snap counts for this flag | the §9 analog uses weekly rows and is weaker |
| L12 | Outcome and engine probability filled early | — | `p_base`, `p_shadow`, `outcome` are written null; only the grader fills `outcome` | needs the hook in §10 |

Applied to this snapshot: the four games of Dec 24–25 are ineligible; the 12 remaining Week 16 games are eligible with no missing game; Week 17 is eligible only for the eight through-16 teams without a gap. Staleness follows CLA-050 A8: full weight to 8 days, `exp(−(age − 1)/8)` after that, zero past 24 days. For the Week 17 rows the snapshot will be 5.3 to 9.3 days old at kickoff, and the weight falls as low as 0.35 for the latest games [M].

---

## 9. Walk-forward backtest of the flag definitions on free-data analogs

Script: `CLA-092_scripts/backtest_flag_analogs.py` (executed). Results: `out/backtest_flag_analogs.json`.

### 9.1 Why analogs, and what they can and cannot show

The PFF columns have one date, so they cannot be backtested. Section 7 shows that depth of target and catch rate have near-identical free analogs, and snap share stands in for route participation among wide receivers. The test below therefore covers the flags built on those inputs. **It says nothing about `rp`, `tprr_post`, `blk_share`, alignment, contested share or drops.**

### 9.2 Design

- **Rows:** 9,780 WR and TE player-games, seasons 2022–2026, 104 season-weeks, taken from the CLA-081 walk-forward predictions.
- **Baseline:** CLA-081 model M2. Each season's probabilities come from a model fitted on earlier seasons only [R: CLA-081 P5].
- **Features:** season-to-date sums over strictly earlier weeks of the same season (the shape a PFF season-to-date snapshot has).
- **Cut-points:** position percentiles from seasons before the test season only.
- **Analog flags:** `hot_catch` and `cold_catch` (30+ targets; top and bottom tenth of catch rate), `deep_role` (20+ targets; top fifth of depth), `deep_volume` (top 30% depth and top 40% targets per game, 4+ games), `snap_up` and `snap_down` (snap trend ±0.15), `new_pairing` (last-game primary passer under 30% of team attempts, 3+ team games), `absent_last`.
- **Floor leg:** one per player-game and market: the tightest of the three floor rungs (15, 25, 40 yards; 2, 3, 4 receptions) that M2 rates at 0.87 or better.
- **Breakout legs:** 100+ and 75+ yards, 8+ and 6+ receptions, and the relative rungs `1.5 × trailing median + 10` yards and `+ 2` receptions.
- **Metrics:** hit rate, mean predicted probability, Brier score, and the flagged-minus-rest difference in residual (actual − predicted) with standard errors clustered by season-week. The walk-forward adjustment shifts flagged legs in season S by the shrunk mean residual of flagged legs in earlier test seasons (50 pseudo-legs) and reports the change in Brier score on 2023–2026.

### 9.3 Floor legs

| Market | Legs | Hit rate | Mean predicted | Brier | Rung mix |
|---|---:|---:|---:|---:|---|
| Receiving yards | 2,873 | 91.2% | 90.4% | 0.0803 | 15+: 1,834 · 25+: 1,037 · 40+: 2 |
| Receptions | 3,634 | 90.3% | 90.1% | 0.0873 | 2+: 2,578 · 3+: 882 · 4+: 174 |

Calibration by predicted band:

| Market | 0.87–0.90 | 0.90–0.95 | 0.95+ |
|---|---|---|---|
| Receiving yards | n 1,222: predicted 87.9%, hit 88.8% | n 1,627: 92.2%, hit 93.0% | n 24: 95.4%, hit 87.5% |
| Receptions | n 1,608: predicted 89.0%, hit 88.4% | n 2,026: 91.0%, hit 91.8% | n 0 |

Risk flags on floor legs. "Residual gap" is (hit − predicted) for flagged legs minus the same for the rest, in percentage points, with its clustered standard error. Positive ΔBrier means the walk-forward adjustment made things worse.

| Flag | Market | Flagged n | Flagged hit | Rest hit | Residual gap (SE) | Walk-forward ΔBrier (SE) |
|---|---|---:|---:|---:|---:|---:|
| `hot_catch` | rec yards | 212 | 92.0% | 91.1% | +0.7 (2.0) | +0.00057 (0.00134) |
| `hot_catch` | receptions | 325 | 92.3% | 90.1% | +1.9 (1.6) | +0.00016 (0.00111) |
| `deep_role` | rec yards | 380 | 89.2% | 91.5% | −2.2 (1.6) | +0.00047 (0.00030) |
| `deep_role` | receptions | 318 | 90.6% | 90.3% | +0.6 (1.5) | +0.00025 (0.00051) |
| `snap_down` | rec yards | 211 | 92.4% | 91.1% | +1.6 (2.1) | −0.00039 (0.00054) |
| `snap_down` | receptions | 272 | 90.1% | 90.3% | −0.2 (1.8) | +0.00031 (0.00018) |
| `new_pairing` | rec yards | 245 | 89.0% | 91.4% | −2.2 (2.1) | +0.00048 (0.00075) |
| `new_pairing` | receptions | 341 | 90.3% | 90.3% | +0.2 (1.6) | +0.00055 (0.00039) |
| `absent_last` | rec yards | 93 | 87.1% | 91.3% | −3.7 (3.8) | +0.00192 (0.00094) |
| `absent_last` | receptions | 131 | 90.1% | 90.3% | +0.1 (2.6) | +0.00091 (0.00061) |
| `cold_catch` | rec yards | 142 | 89.4% | 91.2% | −1.2 (2.3) | +0.00021 (0.00032) |
| `cold_catch` | receptions | 127 | 87.4% | 90.4% | −2.6 (3.0) | +0.00048 (0.00154) |
| `deep_volume` | rec yards | 420 | 90.2% | 91.3% | −1.2 (1.5) | +0.00036 (0.00037) |
| `deep_volume` | receptions | 416 | 91.3% | 90.2% | +1.3 (1.6) | +0.00023 (0.00068) |
| `snap_up` | rec yards | 279 | 92.8% | 91.0% | +2.0 (1.6) | +0.00055 (0.00078) |
| `snap_up` | receptions | 380 | 92.9% | 90.0% | +3.0 (1.6) | −0.00042 (0.00078) |

Tier analog (A = no risk flag, B = one, C = two or more, using the five analog risks):

| Market | Tier A | Tier B | Tier C |
|---|---|---|---|
| Receiving yards | n 1,891: hit 91.6%, predicted 90.4% | n 842: 90.4%, 90.3% | n 140: 89.3%, 90.1% |
| Receptions | n 2,449: hit 90.3%, predicted 90.2% | n 1,011: 89.7%, 90.2% | n 174: 93.7%, 89.8% |

Reading it:

- **No floor flag is supported.** The largest of the 16 residual gaps is 1.9 standard errors (`snap_up`, receptions, in the safe direction). Fourteen of 16 walk-forward adjustments made the Brier score worse at the point estimate.
- **The tiers do not order receptions floors**, and on receiving-yard floors the A-to-C spread of 2.3 points sits inside its noise (tier C standard error 2.6).
- **Two CLA-066 leads do not carry over to this baseline.** CLA-066 found reception floors 2.9 points weaker after a hot catch-rate run and 2.5 points weaker for a new quarterback pairing, against order-statistic rungs. Against the CLA-081 detector with season-to-date definitions, the hot-catch gap is +1.9 (1.6), the opposite sign, and the new-pairing gap is +0.2 (1.6) on receptions and −2.2 (2.1) on receiving yards. The definitions differ (season-to-date here, trailing ten games there), so this weakens those leads without killing them.
- The detector's own floor calibration holds up on a second, independent pass: both markets within one point overall.

### 9.4 Breakout rungs

All 9,780 player-games per rung. Raw gap is flagged hit rate minus rest; residual gap is as in §9.3.

| Rung | Base hit / predicted / Brier | Flag | Flagged n | Flagged hit | Flagged predicted | Raw gap (SE) | Residual gap (SE) |
|---|---|---|---:|---:|---:|---:|---:|
| 100+ rec yards | 8.2% / 8.2% / 0.0688 | `deep_volume` | 589 | 15.8% | 15.1% | +8.1 (1.3) | +0.7 (1.2) |
| | | `snap_down` | 1,456 | 6.4% | 4.9% | −2.2 (0.7) | **+1.7 (0.7)** |
| | | `snap_up` | 1,390 | 7.3% | 6.5% | −1.1 (0.8) | +0.9 (0.8) |
| | | `hot_catch` | 538 | 11.9% | 10.9% | +3.9 (1.6) | +1.1 (1.5) |
| 75+ rec yards | 18.2% / 17.8% / 0.1303 | `deep_volume` | 589 | 30.9% | 29.8% | +13.5 (1.9) | +0.8 (1.9) |
| | | `snap_up` | 1,390 | 16.9% | 15.1% | −1.5 (1.0) | +1.7 (1.0) |
| 1.5 × median + 10 yards | 20.1% / 19.9% / 0.1501 | `snap_up` | 1,390 | 25.0% | 23.8% | +5.7 (1.2) | +1.2 (1.2) |
| | | `cold_catch` | 610 | 23.0% | 24.5% | +3.1 (1.8) | −1.9 (1.8) |
| 8+ receptions | 7.8% / 8.1% / 0.0649 | `snap_up` | 1,390 | 7.9% | 6.0% | +0.1 (0.8) | **+2.5 (0.8)** |
| | | `deep_role` | 1,217 | 3.7% | 5.3% | −4.7 (0.7) | **−1.6 (0.6)** |
| | | `snap_down` | 1,456 | 5.4% | 4.6% | −2.9 (0.7) | +1.2 (0.6) |
| 1.5 × median + 2 receptions | 7.6% / 7.6% / 0.0676 | `deep_volume` | 589 | 4.2% | 6.5% | −3.6 (1.1) | **−2.4 (1.0)** |
| | | `cold_catch` | 610 | 7.2% | 9.7% | −0.4 (1.1) | **−2.6 (1.1)** |

Reading it:

- **`deep_volume` is a strong descriptive marker and a useless adjustment.** Flagged receivers go 100+ at twice the base rate, but the detector already prices it, and the walk-forward shift worsened the Brier score at 100+ (+0.00090, SE 0.00040) and at 75+ (+0.00338, SE 0.00138).
- **`snap_up` is the one lead.** At 8+ receptions the detector under-predicts flagged players by 2.5 points (z = 3.1), with the same sign at 75+ yards (+1.7), 100+ yards (+0.9) and both relative rungs. The walk-forward shift helps at the point estimate (ΔBrier −0.00031, SE 0.00029) but does not clear zero.
- **`snap_down` players are slightly under-predicted in the yardage tail** (+1.7 points at 100+, z = 2.4). A one-game dip in playing time is often an in-game exit or a blowout, and the player returns to his role.
- **Deep-role and cold-catch receivers are over-predicted at high reception counts** (−1.6 to −2.6 points). That is useful for a NO on a receptions ceiling and argues against treating a cold catch rate as a breakout signal for receptions.
- **Multiplicity:** 58 residual contrasts were run (16 floor, 42 breakout). Six exceed two standard errors; about three would by chance. Nothing here is corrected for that.

### 9.5 Verdict by flag

| Flag | Verdict | Reason |
|---|---|---|
| Floor tier A/B/C as a veto | **Not supported; record only** | no ordering on receptions; receiving-yard spread inside noise |
| `risk_hot_catch`, `risk_new_pairing` | **Record only** | CLA-066 leads did not carry over |
| `risk_deep_role` | **Record only** | −2.2 (1.6) on yard floors, same sign as CLA-066, not significant |
| `risk_absent_last` | **Record only; re-test with snap counts** | −3.7 (3.8) on 93 legs; the analog is the weak version (L11) |
| `brk_deep_volume` | **Label only** | already priced by the detector |
| `brk_cold_catch` | **Drop as a breakout flag for receptions; keep as a NO-ceiling note** | over-predicted at high reception counts |
| `brk_role_up` / `rs_snap_jump = up` | **Shadow lead** | +2.5 at 8+ receptions, z = 3.1, consistent sign |
| `rs_snap_jump = down` | **Shadow lead (tail only)** | +1.7 at 100+ yards, z = 2.4 |
| `rp`, `tprr_post`, `blk_share`, alignment, contested, drops | **Untested** | no history |

No hit-rate or price edge is claimed. No historical prop price was read.

---

## 10. Shadow wiring

### 10.1 Placement and flow [H]

```
Data Guardian capture  →  data/_guardian_paid_feeds/pff/<date>/            (exists)
        │  Tue 09:00, Thu 09:00, Sat 09:00, Sun 06:00 PT; manifest adds season, through_week_by_team
        ▼
research/pff_features/build.py            (this prototype, moved and renamed)
        │  reads CSV only; append-only output keyed by snapshot date
        ▼
research/pff_features/store/<snapshot_date>/{receiver_features,qb_features,team_units}.parquet
research/pff_features/shadow/<slate_date>/player_rows.jsonl
        ▼
research/pff_features/leg_join.py         (new) joins candidate legs written by the engine, by gsis + game_id
        │  returns nothing to the engine
        ▼
research/pff_features/shadow/<slate_date>/legs.jsonl   →  grader fills outcome after settlement
```

Nothing in `models/`, the bet placer, the pre-placement gate or any daemon imports these modules. The hook is a separate research process that reads the engine's candidate-leg file after it is written.

### 10.2 Player-row schema (as written by the prototype)

| Field | Type | Note |
|---|---|---|
| `shadow`, `league`, `season`, `week`, `game_id` | bool, str, int, int, str | `league` is `NFL`; reserved for `NCAAF` |
| `kickoff_utc`, `decision_ts_utc` | ts | decision = kickoff − 60 min |
| `snapshot_date`, `captured_at_utc`, `snapshot_age_days`, `stale_weight` | str, ts, float, float | CLA-050 A8 |
| `written_at_utc`, `written_before_decision` | ts, bool | forward-record test (L3) |
| `through_week_team`, `through_week_opp`, `asof_eligible`, `asof_reason`, `games_missing_from_snapshot` | int, int, bool, str, int | CLA-050 A1–A3 |
| `team`, `opp`, `gsis`, `pff_player_id`, `player`, `position`, `xw_method`, `stat_audit` | str | identity and audit |
| `rp`, `tprr_post`, `w_tprr`, `catch_post`, `adot_post`, `yprr_post`, `blk_share` | float | §5.3 |
| `exp_tgt_pg_pff`, `exp_rec_pg`, `exp_yds_pg` | float | ranking aids, PFF units |
| `sn_last`, `sn_trend`, `rs_snap_jump`, `rs_role_gap_flag`, `qb_last_primary` | float, float, str, str, str | §5.6 |
| `opp_cov_tilt_z`, `press_idx_z` | float | §5.7 |
| `floor_tier`, `floor_risks[]`, `brk_flags[]` | str, list, list | §5.4–5.5 |
| `shadow_action` | str | `none`, `would_require_deeper_rung_or_switch_player`, `would_veto_floor_switch_player` |
| `p_base`, `p_shadow`, `outcome` | float | null in the player row |
| `lineage_sha` | str | hash of the five file hashes |

This run wrote 443 rows over 28 games: 189 for Week 16 and 254 for Week 17. Actions: none 74, deeper rung or switch 82, veto and switch 287 (the last group includes every tier C and X row).

### 10.3 Leg-row schema (to add in `leg_join.py`)

Extends the CLA-066 §7 schema so the two shadow layers can be read together.

| Field | Type | Note |
|---|---|---|
| all player-row fields | | joined on `gsis` + `game_id` |
| `venue`, `market`, `rung`, `side`, `ticker`, `is_prot_ticker` | str, str, float, str, str, bool | `is_prot_ticker` must be true on every Kalshi YES player prop |
| `leg_class` | str | `protected_floor`, `ceiling_no`, `more_less` |
| `p_base`, `p_base_src`, `p_base_ts` | float, str, ts | copied unchanged from the engine at decision time |
| `ask_cents`, `ask_ts` | int, ts | recorded for the price gate; not used for selection |
| `p_shadow` | float | `p_base` shifted by a frozen log-odds table; all shifts are zero until a flag is promoted |
| `stake_usd` | float | **0.00** for every shadow leg |
| `outcome`, `stat_actual`, `graded_ts`, `grade_src` | int, float, ts, str | official stat, filled by the grader only |

### 10.4 Operating constraints

The layer is advisory and changes no ticket. If any part of it is ever consumed:

- Protected Picks stays enabled on every Kalshi parlay.
- Every YES player prop stays on its *PROT ticker. A flag can remove a player from the floor pool; it can never move a leg to a standard ticker.
- A Dabble slip stays at exactly 16 legs. A vetoed leg is replaced by another player's leg, never dropped.
- If a safer ceiling rung is at its exposure cap, the replacement is a different player at his safe rung. The rung is not tightened on the same player.
- Selection ranks on calibrated hit probability. Quote EV is recorded and is not a ranking input.
- NFL props remain excluded from live play (`nfl_props.exclude_all = true`) [R: CLA-012 via CLA-050 and CLA-066]. Lifting that is a separate owner decision.

### 10.5 Weekly-delta builder (ready to write once two Tuesday captures exist)

```python
COUNT_COLS = ["routes", "targets", "receptions", "yards", "slot_snaps", "wide_snaps",
              "inline_snaps", "pass_blocks", "pass_plays", "contested_targets", "drops"]

def weekly_delta(before, after, tw_before, tw_after):
    """CLA-050 rule A4. One row per player whose team advanced exactly one game."""
    m = after.merge(before, on="player_id", suffixes=("", "_b"))
    step = m["team"].map(tw_after) - m["team"].map(tw_before)
    fell = (m[COUNT_COLS].to_numpy() < m[[c + "_b" for c in COUNT_COLS]].to_numpy()).any(axis=1)
    ok = (step == 1) & (m["player_game_count"] - m["player_game_count_b"]).isin([0, 1]) & ~fell
    d = m.loc[ok, ["player_id", "team"]].copy()
    for c in COUNT_COLS:
        d["d_" + c] = m.loc[ok, c] - m.loc[ok, c + "_b"]
    restatements = m.loc[fell, ["player_id"]]          # logged, delta void
    return d, restatements

# triggers on the delta (CLA-050 section 6.2)
rp_w        = d_routes / team_dropbacks_in_week
S2_jump     = (abs(rp_w - rp_ewma) >= 0.20) & (d_routes >= 15)
S3_align    = 0.5 * (abs(slot_w - slot) + abs(wide_w - wide) + abs(inline_w - inline)) >= 0.30
S4_protect  = position.isin(["TE", "HB"]) & (abs(blk_share_w - blk_share) >= 0.15)
```

This block is unexecuted: there is no second snapshot to run it on.

---

## 11. Promotion criteria

**Gate 0 — data (must hold before any scoring):** four captures a week; at least 8 reconciled Tuesday snapshots; stat audit 100% of audited receivers; crosswalk at 99% or better; zero rows with `asof_eligible = false` in a scored set; every scored row has `written_before_decision = true`.

**Gate 1 — a flag moves from "record" to "candidate" only if all hold:**

1. Residual gap against `p_base` at least 2 points with the date-clustered 95% interval excluding zero, on at least 500 flagged legs.
2. Walk-forward ΔBrier below zero with the 95% upper bound below zero, and better in at least 4 of 5 folds or slate-months.
3. Benjamini–Hochberg q below 0.10 across every flag × leg class declared for the job.
4. Same sign against a recalibrated closing price, not only against the detector.
5. Six or more forward slate-weeks in shadow with the sign held.

**Gate 2 — a continuous PFF feature (`rp`, `tprr_post`, `blk_share`) replaces a free input only if:** paired Brier gain over the free-input model above zero on at least 1,500 floor legs with the 95% interval excluding zero, and safe-band calibration within ±3 points [R: CLA-050 §9.3, gates G2–G3].

**Gate 3 — price:** realised hit rate minus ask at least +2 points after fees on 300 or more legs with recorded asks. Without it the feature may be used for calibration only.

**Gate 4 — owner sign-off**, with the NFL props exclusion lifted separately. First live size after promotion: **$1.00** per ticket for two slate-weeks.

**Kill rules:** the 95% interval of the residual gap lies on the wrong side of zero; feature coverage under 80% of candidate legs; any leak-check failure; two consecutive four-week windows with safe-band hit rate more than 5 points below predicted.

**What the sample sizes imply.** The detector yields about 575 receiving-yard and 727 reception floor legs a season at 0.87 or better. A single risk flag marks 3% to 13% of them, so about 20 to 75 flagged legs a season per market. Five hundred flagged legs for one flag is seven or more seasons of forward PFF data in one market, or about four with both markets pooled. The practical route is therefore Gate 2 (a continuous feature on all floor legs, reachable in one to two seasons) and the pooled tier contrast (B and C together are about a third of legs, roughly 430 a season across both markets).

**Applied today:** nothing is promoted. `snap_up` passes criterion 1 at one rung only (1,390 flagged, +2.5 points, z = 3.1), fails criterion 2 (interval includes zero), and criteria 3–5 are untested.

---

## 12. NCAAF

| Item | Position |
|---|---|
| Feed | **Zero NCAAF rows** in the capture [M] |
| Catalog | No NCAAF micro-stat is listed in `niche_micro_stats_catalog.md` [V] |
| Market | No posted college player-prop market with history; college prop work is research only [R: CLA-050 §10] |
| Season | Bowls and playoff only; too few games for any claim |
| Free data on disk | `data/raw/cfb/` (`games.jsonl`, `players.jsonl`, ESPN `summary/` box scores) [V]; no routes, alignment or pressure charting |

What would have to be true before the extractor runs on college data:

1. A separate capture directory, `data/_guardian_paid_feeds/pff_ncaaf/<date>/`, with the same five summaries plus rushing, and manifest fields `season` and `through_game_by_team`.
2. A new crosswalk on name + team + position + class, accepted only when the receptions-and-yards audit against ESPN box scores passes. The NFL crosswalk does not transfer.
3. Shrinkage constants re-estimated per position with `mom_k`. College talent spread is wider and schedules are 12–13 uneven games, so the NFL `k` table would under-shrink.
4. An opponent adjustment before any percentile: a top-fifth depth-of-target figure against a weak schedule is not the same signal.
5. Through-game detection by team, as in §5.2. College teams have idle weeks and conference title games, so a week label is even less safe than in the NFL.

Best first use if it is ever captured: role shift only. Opt-outs and portal departures change route participation overnight, and the §5.6 and §10.5 logic applies unchanged once `rp` exists. The extractor already writes a `league` column, so no schema change is needed.

**Recommendation:** do not capture or buy college PFF now. Revisit before the 2027 season if a college prop market is posted.

---

## 13. Tickets and owner decisions

| ID | Owner | Size | Deliverable | Acceptance |
|---|---|---|---|---|
| P92-01 | Data Guardian | S | Four PFF captures a week; manifest adds `season` and `through_week_by_team` | Present for Week 17 |
| P92-02 | Data Guardian | S | Add `rushing_summary` and `run_defense_summary` to the pull | Files in the next capture |
| P92-03 | Freebuff | S | Move `pff_features.py` to `research/pff_features/build.py`; add tests for the audit, path guard and band check | Reproduces 469 of 469 and the six band failures on the 2026-12-26 snapshot |
| P92-04 | Freebuff | M | `weekly_delta` and triggers S2–S5 (§10.5) | First valid delta after the second Tuesday capture |
| P92-05 | Freebuff | M | `leg_join.py` and the grader for the §10.3 schema | Legs for one slate joined and graded; every Kalshi YES prop row has `is_prot_ticker = true` |
| P92-06 | NFL Specialist | S | Re-test `absent_last` and `snap_up` with snap counts and real ladders | Table in the §9.3 format on 2022–2026 |
| P92-07 | NFL Specialist | M | Gate 2 test of `rp` and `blk_share` for tight ends and backs once 8 Tuesday snapshots exist | Paired Brier interval |
| P92-08 | Chief of Staff | S | Stamp the capture time of every free file the extractor reads (L4) | Field on each shadow row |

Decisions for Blaine:

1. **Approve the four-times-weekly capture now.** It is the only item with a deadline: a week that is not captured cannot be recovered, and Week 17 needs a fresh snapshot (189 of 254 rows would otherwise miss a game).
2. **Add the two rushing exports**, or accept that PFF contributes nothing to rushing props.
3. **Confirm shadow-only at $0.00** with the tier actions recorded and not applied.
4. **Confirm no college capture** for now.

---

## 14. Limits and what was not verified

- **No PFF-only feature was tested against outcomes.** §9 covers analog flags only.
- **No price was read.** Nothing here is an edge claim; the detector baseline is calibrated, not shown to beat a market.
- The floor and breakout thresholds in §5.4–5.5 are proposals. The percentile cut-points are relative to this snapshot's cross-section.
- The §9 analog for `absent_last` uses weekly stat rows, which omit zero-stat games; the extractor's version uses snap counts and is stronger.
- §9 intervals are unadjusted for 58 contrasts. Clusters are season-weeks.
- Team units use the vendor team label and inherit its traded-player error.
- The `new_pairing` proxy is a 30% attempt-share rule, not a depth chart.
- The 2026 rows are whatever the repo files contain. I did not check them against an outside source.
- Shrinkage constants come from one cross-section under a binomial assumption and are lower bounds [R: CLA-050 §5.1].
- The §10.5 delta code and the `leg_join.py` schema are unexecuted.
- Two of the 28 shadow games had kicked off before the rows were written and are not forward records.
- The CLA-081 predictions were reused as the baseline without re-deriving them.

---

## 15. Files

All under `research/claude_architect/reports/CLA-092_scripts/`:

| File | Content |
|---|---|
| `pff_features.py` | the prototype extractor (executed) |
| `backtest_flag_analogs.py` | the §9 walk-forward test (executed) |
| `README.md` | run commands and output notes |
| `out/inventory.json` | file, column, blank-rate and position inventory |
| `out/through_week.json` | per-team through-week audit |
| `out/receiver_features.csv` | 470 rows, 83 columns |
| `out/qb_features.csv` | 76 rows |
| `out/team_units.csv` | 32 rows |
| `out/shadow_rows.jsonl` | 443 rows, Weeks 16–17 |
| `out/summary.json` | coverage, concordance, flag counts, shrink constants |
| `out/backtest_flag_analogs.json` | every number in §9, plus cut-points by season |
