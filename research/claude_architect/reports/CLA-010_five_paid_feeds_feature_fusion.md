# CLA-010: Five-paid-feed feature fusion and cross-sport tail-distribution pipeline (architecture spec)

## Executive summary

1. **The five feeds are live as one snapshot (2026-12-26, 25 CSVs, 9,484 rows). The first slate they may touch is 2026-12-27.** Nothing here can be backtested on earlier games. Every result this season is forward-only (§2).
2. **Most feed signal is a mean shift the market already prices. The variance channel is small, and I sized it from the actual rows:**
   - NBA shot mix moves per-shot scoring SD by −3.6% (New Orleans) to +3.2% (Boston) against league average. That is about ±2.3% of game-total SD when the two most extreme offences meet (§6.1).
   - NCAAB 3PA rate moves per-shot SD by ±2.5% between the 10th and 90th percentile teams, about ±1.4% of game-total SD when both teams sit there (§6.2).
   - NHL goalie identity and goalie-talent uncertainty add under 1% to total-goals SD. Goalie quality is a mean variable (§6.3).
   - CLA-006 §6.1 needs about a 5% SD change to pay the fee and 10% for a 2.3 pp move. **No single feed feature reaches 5% in a typical game.** Only tempo does (−4.4% / +5.7% at the 10th/90th percentile pairings), and tempo is already encoded in the market total.
3. **Therefore the dispersion baseline must scale with the market line** (`σ ∝ √total`, NB with mean anchored). A feed feature earns a dispersion coefficient only if it beats that baseline, not a constant-σ one (§3.3).
4. **Mean and variance are put on one scale:** `Δp ≈ φ(z)·(Δμ/σ − z·ln k)`. At an 85c rung a 5% SD compression is worth the same as a mean shift of 0.052σ (about 0.9 points on an NBA or NCAAB total) (§3.2).
5. **Shrinkage is not optional.** Half of PFF receivers have ≤ 15 targets and half of pass rushers ≤ 32 rush snaps. Goalie GAR per shot needs about 1,500 even-strength unblocked shots (plausible range 900–4,800) before it is half signal; the median starter has about 650, so 70% shrinkage (§4.3).
6. **NCAAF has no feed coverage.** PFF files hold 32 NFL teams only; KenPom is basketball. The NCAAF spec is a prior-only model with hooks (§5.5).
7. **Several features CLA-006 asked for are not in the captured exports:** player shot location (CTG), screen navigation and three-point talent (Basketball Index), goalie GSAx and team tables (Evolving-Hockey), man/zone and weekly grades (PFF), dated archive and games played (KenPom). §1.3 lists the capture gaps.
8. **Power:** detecting a feature that moves SD by 5% per standard deviation needs about 1,570 independent games; 10% needs about 390. Only NCAAB gets there this season. NFL (about 57 games left) and NCAAF are too short for any test. The shot-mix effects in point 2 are under 1% per feature SD and would need over 40,000 games, so their coefficients are **fixed at the arithmetic value, not estimated**; only the composite model is tested (§7).
9. **Deliverable:** exact formulas with the real column names (§5), join rules (§2), mean/variance separation (§3), shrinkage (§4), and 14 copy-ready tickets with reference code and hand-verified golden values (§8–§9).

---

- **Author:** Claude Architect (Worker 5). Spec only, 2026-12-26.
- **Method:** read the 25 raw CSV headers and sample rows, three CTG league tables and the Evolving-Hockey goalie table in full, the manifest, and the Matchup Engineer's CoS-100 outputs (`SNAPSHOT_SCHEMA.md`, `RUN_2026-12-26.md`, `summary.json`, `as_of_join_helper.py`). Column quantiles came from `cut | sort | sed` on the raw CSVs.
- **Not done:** Python, DuckDB and awk were denied by this worker's sandbox. **No script was executed.** All arithmetic marked [C] was done by hand from rows quoted in this report and should be reproduced by ticket C10-02 before anyone relies on it. The file `CLA-010_scripts/q00_schema_profile.py` was written and never run. No parquet was opened, so normalized column names are derived from the naming rule in `build_crosswalks.py:63-66`, not read from the files.
- **Rule notes:** no database opened, no production file edited, no network call. Shell commands were run with the working directory inside `data/_guardian_paid_feeds/` (read-only).
- **Labels:** **[V]** read in this repo; **[C]** computed here by hand; **[H]** design proposal; **[P]** assumed value; **[U]** outside fact from memory, not verified.

## 1. What was actually captured

### 1.1 Inventory [V]

Source: `data/_guardian_paid_feeds/manifest_2026-12-26.json`; all files stamped `captured_at_utc = 2026-12-26T17:25:38Z` (09:25 PT). One snapshot date exists.

| Feed | File (dataset) | Rows | Entity | Exposure column | Notes |
|---|---|---:|---|---|---|
| CTG | `league_four_factors` | 30 + Average | team (city name) | `W`,`L` | Pts/Poss, eFG%, TOV%, ORB%, FT Rate, offence and defence, each with rank |
| CTG | `league_summary` | 30 + Average | team | `W`,`L` | Point diff, Exp W, offence/defence rating, **last-2-weeks** block |
| CTG | `league_{offense,defense}_shooting_frequency` | 30 + Average | team | none | Shot share: Rim, Short Mid, Long Mid, All Mid, Corner Three, Non Corner, All Three |
| CTG | `league_{offense,defense}_shooting_accuracy` | 30 + Average | team | none | FG% in the same zones |
| CTG | `players_offensive_overview` | 389 | player × team stint | `MIN`,`MPG` | Usage, PSA, AST%, AST:Usg, TOV%, each with positional rank |
| CTG | `players_onoff_efficiency` | 389 | player × team stint | `MIN` | **On-minus-off differences** in the four factors, both ends |
| BBall Index | `lebron` | 505 | player | `min` | LEBRON, O-/D-LEBRON, WAR, talent grades |
| BBall Index | `offensive_grades` | 505 | player | `min` | Playmaking, Finishing, Shot Creation, Rim Shot Making/Creation, Passing Creation Volume, On-Ball Gravity, Self-Created Shot Making Efficiency |
| BBall Index | `defensive_grades` | 505 | player | `min` | Rim Protection, Rim Deterrence, Matchup Difficulty, Help Defense, Perimeter Isolation Defense, Defensive Playmaking, Post Defense, Guarded O-LEBRON |
| Evolving-Hockey | `EH_gar_sk_stats_regular` | 759 | skater × team stint | `GP`,`TOI_All` | GAR components (EVO, EVD, PPO, SHD, Take, Draw), WAR, SPAR |
| Evolving-Hockey | `EH_gar_gl_stats_regular` | 77 | goalie × team stint | `GP`,`TOI_EV`,`FA_EV`,`FA_SH` | EVD_GAR, SHD_GAR. **No GSAx, shots or saves** |
| Evolving-Hockey | `EH_rapm_sk_stats_ev_regular` | 755 | skater × team stint | `TOI` (EV) | RAPM per 60 at even strength: G, xG, Corsi for/against |
| PFF | `passing_summary` | 96 | player | `dropbacks`,`attempts` | 76 QB rows plus punters and trick passers |
| PFF | `receiving_summary` | 496 | player | `routes`,`targets` | aDOT, catch%, YPRR, alignment rates, contested, YAC |
| PFF | `offense_blocking` | 988 | player | `snap_counts_pass_block` | PBE, pressures/sacks/hits/hurries allowed, snaps by OL slot |
| PFF | `pass_rush_summary` | 835 | player | `pass_rush_opp` | Win rate, PRP, pressures, plus `true_pass_set_*` block |
| PFF | `defense_coverage_summary` | 809 | player | `snap_counts_coverage`,`targets` | Yards/coverage snap, catch rate, forced incompletions, missed tackles |
| KenPom | `summary27` | 365 | team | **none** | Tempo, OE, DE raw and adjusted, AdjEM |
| KenPom | `offense27`, `defense27` | 365 | team | none | eFG, TO%, OR%, FT rate. **Identical column names in both files** |
| KenPom | `misc27` | 365 | team | none | 2P/3P/FT%, 3PA rate, assist, steal, block rates, own and opponent. `DFP` is `NULL` in all 365 rows |
| KenPom | `pointdist27` | 365 | team | none | Share of points from FT / 2P / 3P, offence and defence |
| KenPom | `height27` | 365 | team | none | Height, experience, bench minutes, continuity |

### 1.2 Schema facts that change the design [V unless marked]

| # | Fact | Consequence |
|---|---|---|
| S1 | **PFF files carry no season, week or date column, and no date in the filename.** `OPEN_ITEMS.md:1855` says "Wks 1–16"; the manifest does not. Max `player_game_count` is 15 (6 QBs at 15, 7 at 14) | As-of lineage comes only from the directory date. Manifest must add `season`, `week_range` (C10-01) |
| S2 | **Traded players are represented three different ways.** CTG and Evolving-Hockey: one row per team stint (CTG has 5 such players, e.g. Jordan Poole; EH has 11 duplicated skater names and Nico Daws twice among goalies). BBall Index: one row with `team` = `A/B` (14 rows, e.g. `LAC/DEN`; both `NOP/BKN` and `BKN/NOP` occur, so order meaning is unknown). PFF: one row, one `team_name`, no duplicate `player_id` in any file | Join rules differ per feed (§2.4). PFF team totals built from `team_name` are contaminated by pre-trade snaps |
| S3 | **Vendor row floors differ.** CTG players: min `MIN` 104 (389 rows). BBall Index: min 1 minute (505 rows; 112 rows are archetype `Low Minute`). EH skaters: min `TOI_All` 50.2 | A player absent from CTG is "below the floor", not "missing". Handle as a low-sample prior case (§4.4) |
| S4 | **PFF samples are tiny for half the rows.** Targets: median 15, 75th pct 41, max 150. Routes: median 104. Pass-rush snaps: median 32, 75th pct 135. Coverage snaps: median 45. QB dropbacks: median 72 | Raw PFF rates are noise for most rows; shrink (§4) and apply per-position role filters |
| S5 | **PFF tables mix positions.** Blocking has 242 WR, 137 HB, 76 QB rows; pass rush has 115 CB and 147 S; passing has 7 punters | Filter by position before any aggregation |
| S6 | CTG league tables key on city name (`LA Clippers`), CTG player tables on abbreviations (`LAC`). EH uses dotted codes (`L.A`, `N.J`, `S.J`, `T.B`). PFF uses `BLT`, `HST`, `ARZ`, `CLV`, `LA` | Crosswalk already resolves these: 100% team and player match in `RUN_2026-12-26.md` |
| S7 | CTG and BBall Index store percentages as strings (`53.9%`), signed strings (`+11.3`), and letter grades (`A+`). At least one BBall Index `min` cell is a quoted value starting `"1`, consistent with a thousands separator | Existing `parse_number` strips `%`, `+`, commas. Use the `… pct` percentile columns, never letter grades |
| S8 | CTG on/off values are differences, not levels (Booker `Diff −16.7`) | Never treat as a rating. Team-context feature only, and stint-specific |
| S9 | KenPom has no games-played, date or conference column; `Season` is the ending year (2027) | Sample size for shrinkage must come from `data/cbb/schedule_2027.parquet` |
| S10 | EH RAPM `xGA/60` is signed so that negative is good: Ekblad `xGF/60 0.064`, `xGA/60 −0.052`, `xG±/60 0.116` = 0.064 − (−0.052) [C] | Sign test in C10-02 |
| S11 | EH GAR is above **replacement**, not average. Unweighted mean of `EVD_GAR/FA_EV` over the 54 goalies with `FA_EV ≥ 400` is +0.0059 goals per unblocked shot [C] | Centre on the league mean before use (§5.3) |
| S12 | Manifest has no source URL, filter settings or vendor as-of time. "Garbage time filtered" for CTG is asserted in `OPEN_ITEMS.md:1855` only | C10-01. Until fixed, `filter_context` is an assumption |

Vendor formulas confirmed on quoted rows [C]:

| Field | Formula that reproduces the vendor value | Rows checked |
|---|---|---|
| PFF `pbe` | `100·(1 − (sacks_allowed + 0.5·(hits_allowed + hurries_allowed)) / non_spike_pass_block)` | Thuney 97.6, D. Wright 97.9, Dotson 97.6 |
| PFF `prp` | `100·(sacks + 0.5·(hits + hurries)) / pass_rush_opp` | Campbell 6.4, V. Miller 9.2, C. Jordan 3.7 |
| PFF `pass_rush_win_rate` | `100·pass_rush_wins / pass_rush_opp` | 24/274 = 8.8; 18/120 = 15.0; 9/176 = 5.1 |
| PFF `total_pressures`, `pressures_allowed` | `sacks + hits + hurries` (and the `_allowed` analogue) | Campbell 33; Thuney 26 |
| PFF `yprr`, `caught_percent`, `route_rate`, `slot_rate` | `yards/routes`; `receptions/targets`; `routes/pass_plays`; `slot_snaps/pass_plays` | Lamb 2.81, 68.0, 91.5, 34.6; Chase 2.58; Smith-Njigba 3.93 |
| PFF `drop_rate` | `100·drops / (receptions + drops)` | Lamb 3/105 = 2.9 |
| PFF `sack_percent`, `pressure_to_sack_rate`, `twp_rate` | `sacks/dropbacks`; `sacks/def_gen_pressures`; `turnover_worthy_plays/passing_snaps` | Stroud 4.9, 12.3, 2.0; Cousins 4.7, 13.8, 3.4; Love 5.5, 14.8, 4.1 |
| PFF `yards_per_coverage_snap` | **Does not equal** `yards/snap_counts_coverage` (Miller 76/20 = 3.8 vs 4.2 reported). It equals `yards / (coverage_snaps_per_target × targets)` | Miller, C. Jordan. Use the vendor field; do not recompute |
| PFF `btt_rate` | Denominator not recovered (38 throws gives 6.4 for Stroud, 6.8 for Love) | Use vendor field only |
| EH `GAR` | `EVO + EVD + PPO + SHD + Take + Draw` (skaters); `EVD + SHD + Take + Draw` (goalies) | Ekblad 3.3; Hill 7.2 |
| EH `WAR` | ≈ `GAR / 6.5` | Hill 7.2/1.1, Sorokin 22.2/3.4, Hofer 24.3/3.8 |
| KenPom point shares | From `FG3Rate`, `FG3Pct`, `FG2Pct`, `FTRate`, `FTPct`: Abilene Christian gives 32.32 / 45.73 / 21.95 against `Off_3/Off_2/Off_1` = 32.33 / 45.73 / 21.94 | Confirms `FG3Rate = 3PA/FGA`, `FTRate = FTA/FGA` |
| CTG zone table | Rim/All Mid/All Three frequency × accuracy for the Average row gives eFG 54.3%, equal to that row's `Loc eFG%`, not its `eFG%` (53.9%) | The zone table does not decompose `eFG%` exactly. Treat as approximate |

### 1.3 Requested by CLA-006 but not in the captured exports

| Feed | Missing | Effect |
|---|---|---|
| CTG | Player shot frequency/accuracy by zone; lineup tables; pace or possession counts | The CLA-006 §6.4 "player corner-3 share × opponent allowed share" feature cannot be built. Team-level only |
| BBall Index | Three-point shooting talent, openness, screen navigation, who-guards-whom | Defensive matchup features limited to the 8 defensive columns in §1.1 |
| Evolving-Hockey | GSAx, shots, saves; team tables; power-play RAPM; line combinations; game logs | Goalie quality must be built from `EVD_GAR/FA_EV`; team strength from skater aggregation |
| PFF | Weekly grades; rushing and run-defence summaries; man/zone splits; pressured vs clean QB splits; any NCAAF file | No coverage-scheme feature; no rushing features; no NCAAF |
| KenPom | Dated archive; games played; player tables; home-court and game predictions | No historical backtest; sample size from our schedule file |

Owner decision: whether to add these pages to the daily capture (ticket C10-01). Each day not captured is lost (CLA-006 §4).

## 2. Data contract, crosswalk and as-of rules

### 2.1 Layers

```
raw (Data Guardian, append-only)            data/_guardian_paid_feeds/<source>/<date>/
normalized (Matchup Engineer, exists)       research/matchup_features/cos100_paid_feeds/normalized/<date>/<source>__<dataset>.parquet
                                            + crosswalk_players_<date>.parquet, crosswalk_teams_<date>.parquet
fusion (this spec, new)                     research/dispersion_engine/fusion/store/<layer>/<league>/<as_of_date>.parquet
    L1 entity_posterior   one row per entity × metric: raw, n, prior, k, w, post_mean, post_var, flags
    L2 team_state         one row per team: aggregated M and V inputs, coverage fraction
    L3 game_features      one row per event_id × decision_ts: m_* and v_* columns, anchors, lineage hash
    L4 player_features    one row per event_id × player × stat
```

`research/dispersion_engine/` is the placement CLA-006 §3 chose; it does not exist yet [V]. The fusion layer reads normalized parquet only, never raw CSV, and never writes outside its own `store/`.

Normalized columns are `v_` + the vendor header lower-cased, with `%`→`_pct`, `±`→`_diff`, `+`→`_plus`, other punctuation → `_` (`build_crosswalks.py:63-66` [V]). Examples used below: `v_all_three`, `v_offense_tov_pct`, `v_xgf_60`, `v_xg_diff_60`, `v_o_lebron`, `v_rim_deterrence_pct`, `v_adjtempo`, `v_fg3rate`. **C10-02 must assert every name used in §5 against the parquet schema and fail loudly on a miss.**

### 2.2 Keys

| League | Canonical id (from crosswalk) | Event key |
|---|---|---|
| NBA | ESPN athlete id; ESPN team code (`GS`, `NY`, `SA`, `UTAH`), `team_3` for three-letter | `event_id` from `events_xref` (CLA-006 §4.2) |
| NCAAB | ESPN team id (365/365 mapped) | same |
| NHL | NHL player id; NHL team code | same |
| NFL | nflverse GSIS id (1,871 by PFF id, 33 by name); nflverse team | same |
| NCAAF | none (no feed) | same |

Rules:

1. Join on `canonical_id` and `event_id`. Never on names or date strings.
2. Only `mapping_status == 'mapped'` rows enter a feature. Ambiguous or unmapped rows are kept in L1 with `w = 0`.
3. The crosswalk is dated (`valid_from`, `valid_to`). Use the crosswalk with the same `as_of_date` as the feature snapshot.
4. **Current team comes from our roster source as of `decision_ts`, never from the vendor team label** (S2). Vendor labels describe where the stats were earned.

### 2.3 Eligibility (who may see which snapshot)

The existing helper `as_of_join_helper.asof_join` enforces [V]:

```
as_of_date < slate_date_et(target)          # strict: yesterday's capture at the latest
captured_at_utc < start_utc
captured_at_utc <= decision_ts
latest eligible snapshot per (source, dataset); entities absent from it are not carried forward
```

Keep this as the default (`eligibility = 'strict'`). Two additions [H]:

| Rule | Definition | Why |
|---|---|---|
| E1 `same_day` tier | Allow `as_of_date == slate_date_et` when `captured_at_utc + 30 min ≤ decision_ts` and `< start_utc`. Separate feature version, separate evaluation | Strict mode drops last night's game for a team on a back-to-back. The 06:15 PT routine precedes every tip; the Dec 26 capture (09:25 PT) did not precede noon-ET tips, so the first day is strict-only |
| E2 `through_game` reconciliation | For each team in each snapshot, find the latest own game such that vendor exposure matches ours: CTG `W+L`, EH `GP`, PFF `player_game_count`, BBall Index and CTG minutes against box-score minutes within 2%. Store `through_event_id` | Vendors update overnight at unknown times. A 06:15 PT capture may or may not include the late West-coast game. This makes the snapshot's information set explicit and catches a stale vendor page |
| E3 Staleness cap | If the latest eligible snapshot is older than `A_max` (CTG, BBall Index, EH, KenPom: 3 days; PFF: 8 days), multiply `w` by `exp(−(age − 1)/A_max)`; beyond `3·A_max` set `w = 0` | A capture outage must degrade to the prior, not freeze a stale value |
| E4 Restatement | Append-only. If a count falls between snapshots for a team that did not play, or changes without a game, log `restatement_event`. First-seen value governs any backtest (CLA-006 L3) | PFF grade review, EH model refits |
| E5 Target exclusion | No feature for event `e` may use a snapshot whose `through_event_id` is `e` or later | CLA-006 L4, L8 |

### 2.4 Stint and trade handling

| Feed | Representation | Player-skill features | Team-context features |
|---|---|---|---|
| CTG | Row per stint | Minutes-weighted combination across stints | Current-team stint only (on/off). If the current stint has `MIN < 150`, `w = 0` |
| EH | Row per stint | TOI-weighted (RAPM) or summed (GAR) across stints | n/a |
| BBall Index | One combined row | Use as is | Not available |
| PFF | One combined row, one `team_name` | Use as is | Build team aggregates from **current roster × player rows**, not by grouping on `team_name` |

### 2.5 Snapshot differencing (how daily season-to-date files become a time series)

For an additive count `c` and consecutive eligible snapshots `t−1`, `t`: `Δc_t = c_t − c_{t−1}`. Rolling windows are sums of `Δc`.

- **Usable:** every PFF count (targets, routes, receptions, yards, pressures, snaps); EH `TOI`, `GP`, `FA`, GAR components; CTG and BBall Index minutes.
- **Not usable on short windows:** vendor rates rounded to one decimal. Recovering a window rate as `(n_t r_t − n_{t−1} r_{t−1})/Δn` has rounding error up to `h·(n_t + n_{t−1})/Δn` with `h = 0.05` [C]. For a player at 1,000 minutes and one 35-minute game that is ±2.8 percentage points of usage, which is useless. Require `Δn ≥ h·(n_t + n_{t−1})/ε`; for ε = 0.5 points that is about 200 minutes.
- KenPom values are unrounded but have no denominators; recompute windows from `data/cbb/team_box_2027.parquet` instead.
- Differencing also yields forward-only **minutes, TOI, target and snap volatility** (rolling SD of per-game `Δ`), which are the exposure-uncertainty inputs in §5.

## 3. Separating mean shift from variance compression

### 3.1 Model

For an outcome `Y` (game total, margin, team total, player stat) at `decision_ts`:

```
η_i      = g(μ_mkt,i) + Σ_j δ_j · m⊥_ij                 # mean. μ_mkt solved from the sharp main line (CLA-006 §6.2)
log φ_i  = a_{sport,family} + o_i + Σ_k β_k · v⊥_ik      # dispersion. o_i is the line-implied offset (§3.3)
Y_i ~ D(μ_i = g⁻¹(η_i), φ_i)                             # family per §3.4
p_rung   = E_θ[ P(Y ≥ r | μ_i, φ_i, θ) ]                 # θ = shrunk feed parameters, integrated (§4.5)
```

Definitions:

- **Mean shift (M channel):** `δ·m⊥`. A signed quantity that changes the expected value. Default prior `δ = 0` with a strong ridge, because the market owns the mean.
- **Variance compression / expansion (V channel):** `k_i = σ_i/σ_base,i = exp(β·v⊥_i)` for location-scale families; for NB, `k_i² = (μ + α_i μ²)/(μ + α_base μ²)`. `k < 1` is compression.
- Where no market line exists (some NCAAB and NCAAF games), `μ_mkt` is replaced by the internal mean model and the row is labelled `anchor = internal`. Such rows are never pooled with market-anchored rows in evaluation.

### 3.2 One scale for both channels [C]

For a rung with fair probability `p`, `z = Φ⁻¹(p)`:

```
Δp ≈ φ(z) · ( Δμ/σ  −  z · ln k )
```

| p | z | φ(z) | z·φ(z) | Δp for k = 0.95 | Mean shift equal to k = 0.95 |
|---:|---:|---:|---:|---:|---:|
| 0.80 | 0.842 | 0.280 | 0.236 | +1.2 pp | 0.043σ |
| 0.85 | 1.036 | 0.233 | 0.242 | +1.2 pp | 0.053σ |
| 0.90 | 1.282 | 0.175 | 0.225 | +1.2 pp | 0.066σ |
| 0.93 | 1.476 | 0.134 | 0.198 | +1.0 pp | 0.076σ |

The k = 0.95 column reproduces CLA-006 §6.1. With σ = 18 (NBA total [P]) a 5% compression at an 85c rung equals 0.95 points of mean; with σ = 2.3 (NHL total [P]) it equals 0.12 goals. **Use this to rank features: convert each feature's plausible range into `Δμ/σ` and `ln k`, and drop anything whose combined |Δp| is under 1 pp at its 90th percentile.**

### 3.3 The offset: what the line already says about variance

A count-like total has variance that rises with its mean. A slow NCAAB game has a low total and a small SD without any feed. So:

```
o_i (totals, team totals) = 0.5 · ln( total_line_i / median_total )
o_i (margins)             = 0.5 · ln( total_line_i / median_total ) + c · |spread_i|     # c fitted, earlier slates only
o_i (NB player counts)    = 0   (the NB variance function μ + αμ² already carries it)
```

**Baseline A1′ = market-anchored mean + offset + constant `a`.** Feed features must beat A1′. Beating constant-σ (CLA-006's A1) is necessary but proves nothing new, because tempo alone does that.

### 3.4 Orthogonalisation and the allocation rule

1. **Each raw metric gets at most one signed column in M and one transformed column in V.** V transforms are exposure-like or symmetric: shares of high-variance events (3PA share, aDOT), absolute mismatch `|x_off − x_def|`, concentration, volatility of exposure, posterior variance. The same signed column never enters both.
2. **Residualise on the anchor.** Using earlier slates only (cross-fitted), regress each `m` and `v` on `[1, g(μ_mkt), |spread|, ln total_line]` and keep the residual `m⊥`, `v⊥`. This removes whatever the line already encodes and guarantees `Cov(v⊥, μ_mkt) = 0` in training, so a dispersion coefficient cannot be a disguised mean error.
3. **Score diagnostics on held-out slates:**
   - mean score `s_μ = (y − μ)/√Var`; dispersion score `s_φ = (y − μ)²/Var − 1`.
   - A feature placed in V whose residual correlates with `s_μ` (|t| > 2) is moved to M or dropped.
   - CLA-006 §6.2 sign test: a mean error moves YES and NO gaps in opposite directions; a dispersion error moves them the same way.
   - PIT histogram: slope means mean error; U or ∩ shape means dispersion error.
4. **Families:** Student-t location-scale for margins and totals (ν fitted per sport, fixed across features); NB2 for player counts with a minutes/TOI/snap mixture; attempts × beta-binomial makes for threes; Poisson with a shared-pace latent for NHL goals; hurdle + compound yardage for NFL (§5.4).

### 3.5 Channel allocation of every feed block

| Feed block | M (mean) | V (dispersion) | Expected size |
|---|---|---|---|
| CTG four factors, ratings | Team strength vs market | none | Mean; market has it |
| CTG shot frequency × accuracy | Expected eFG | `ln k_shot` (§5.1) | V about ±2.3% SD at the extremes |
| CTG last-2-weeks block | Recency delta | `|recent − season|` instability | Small; test only |
| CTG player usage, PSA, TOV% | Player points/assist rate | Usage concentration (team HHI) | Mean mostly |
| CTG on/off | Lineup-change mean shift | none | Mean; noisy |
| BBall Index LEBRON family | Injury-adjusted team rating | Posterior variance from low minutes | Mean |
| BBall Index offence × defence grades | Matchup tilt on player rates | `|mismatch|` | Unknown; rejected as means before (CLA-006 §1.2) |
| BBall Index archetype, role | Prior group for shrinkage | Group-level dispersion intercept | Structural |
| EH RAPM xGF/xGA, CF/CA | Team goal rates | Shot-volume pace (sum of CF, CA) | Mean; pace in line |
| EH goalie GAR per shot | Goals-against shift | Starter-uncertainty mixture | V < 1% SD (§6.3) |
| EH PPO/SHD, Take/Draw GAR | Special-teams goal rate | Penalty volume | Small |
| PFF pass rush × pass block | Sacks, pressure rate | Pressure → sack/turnover → yardage tails | Unknown; rejected as mean before |
| PFF receiving (aDOT, YPRR, alignment) | Target share, yards per route | aDOT → per-catch variance | Structural, large per player |
| PFF passing (TWP, BTT, P2S) | INT and sack rates | Big-play share | Unknown |
| PFF coverage | Yards allowed by position group | none | Mean; noisy |
| KenPom AdjOE/AdjDE/AdjTempo | Internal mean where no market | Tempo (absorbed by offset) | Mean |
| KenPom 3PA rate, point distribution | none | `ln k_shot` | V ≤ ±1.4% SD at 10/90th pct |
| KenPom TO%, OR%, FT rate | Efficiency | Possession-outcome variance | Small |
| KenPom experience, continuity, bench | none | Parameter-uncertainty modifier | Scout #400 reported experience null (`OPEN_ITEMS.md:1864`) |

## 4. Missing data and shrinkage

### 4.1 Estimator

For entity `i`, metric `m`, observed value `x` on exposure `n`:

```
w_i      = n_eff,i / (n_eff,i + k_m)             n_eff = n · stale_decay (E3)
post_i   = w_i · x_i + (1 − w_i) · π_i           π_i = prior mean (4.2)
V_i      = τ_m² · (1 − w_i)                      posterior variance; equals τ_m² when x is missing
```

`k_m = σ₁²/τ_m²`: per-unit noise variance over true between-entity variance. Binomial rates use the beta-binomial form `post = (successes + k·π)/(n + k)`, which is the same estimator.

### 4.2 Prior hierarchy

1. Same entity, prior-season final. **Not captured today.** BBall Index player URLs carry a `season=` parameter [V], which suggests prior seasons are addressable; the owner should confirm and capture 2025-26 finals once (C10-01). Final tables of a finished season are point-in-time safe.
2. Group mean from the same snapshot: BBall Index `off_archetype` × defensive role (second token of `role_line`); PFF `position`; EH `Position` (C/L/R/D/G); CTG `Pos`.
3. League mean: CTG `Average` row; exposure-weighted mean elsewhere.

Group means are computed leaving the entity out, and from the same eligible snapshot only.

### 4.3 Estimating `k` from one snapshot, with the goalie example worked [C]

Method of moments on a cross-section: `τ̂² = s_x² − σ₁² · mean(1/n)`, `k̂ = σ₁²/τ̂²`.

Goalies with `FA_EV ≥ 400` (54 rows), `x = EVD_GAR / FA_EV`:

| Quantity | Value |
|---|---|
| Mean of `x` | +0.0059 goals per unblocked shot |
| SD of `x` | 0.0111 (variance 1.22 × 10⁻⁴) |
| Per-shot noise variance σ₁² | 0.0525 [P: goal probability ≈ 0.058 per unblocked EV shot, slightly reduced because the stat is relative to expected goals] |
| `mean(1/n)` | ≈ 1/600 [C, approximate] → noise variance 0.88 × 10⁻⁴ |
| τ̂² | 0.35 × 10⁻⁴, so τ̂ ≈ 0.0059 goals per shot ≈ 0.20 goals per game at 33.6 EV unblocked shots per game |
| `k̂` | **≈ 1,500 shots.** Sampling error of `s²` with 54 rows gives a range of about 900 to 4,800 |
| `w` at the median starter (650 shots) | 0.30 |

Example: Ullmark raw 18.1/686 = 0.0264; `w = 686/2186 = 0.314`; posterior 0.0059 + 0.314 × 0.0205 = **0.0123**. The raw table overstates his edge over an average goalie by a factor of three.

When a second snapshot exists, replace the assumed σ₁² with the split-window estimate: `σ̂₁² = mean over entities of n_a n_b (x_a − x_b)² / (n_a + n_b)` on two disjoint windows from §2.5. Re-estimate `k` monthly on earlier slates only.

### 4.4 Starting values

All [P] except the goalie row. They are placeholders so the pipeline runs on day one; C10-04 replaces them and must not report any model result before it does.

| Metric | Exposure | Start `k` | Basis |
|---|---|---:|---|
| EH goalie `EVD_GAR/FA_EV` | `FA_EV` | 1,500 | §4.3 [C] |
| EH RAPM coefficients | EV TOI | 0 above 200 min; `w = TOI/200` below | RAPM is already ridge-shrunk by the vendor; a second shrink double-counts |
| EH skater GAR per 60 | `TOI_All` | 600 min | [P] |
| CTG usage | `MIN` | 150 min | [P] |
| CTG PSA, TOV% | `MIN` | 500 min | [P] |
| CTG on/off differences | `MIN` | 1,500 min | [P]; on/off is very noisy |
| CTG team zone accuracy (three, mid) | games `W+L` | 40 games | [P] |
| CTG team zone frequency | games | 8 games | [P]; shot mix stabilises fast |
| BBall Index percentiles | `min` | 400 min | [P] |
| PFF `pass_rush_win_rate` | `pass_rush_opp` | 150 | [P] |
| PFF pressures allowed rate | `snap_counts_pass_block` | 250 | [P] |
| PFF catch rate | `targets` | 80 | [P] |
| PFF aDOT | `targets` | 25 | [P] |
| PFF YPRR | `routes` | 250 | [P] |
| PFF `pressure_to_sack_rate` | `def_gen_pressures` | 200 | [P] |
| PFF `twp_rate` | `passing_snaps` | 600 | [P] |
| PFF coverage yards per snap | coverage snaps | 400 | [P] |
| KenPom 3PA rate (own) | games | 5 | [P] |
| KenPom opponent 3P% | games | 60 | [P]; mostly noise |
| KenPom AdjOE/AdjDE | games | none | Already prior-blended by the vendor early in the season [U] |

### 4.5 Missing cases

| Case | Treatment |
|---|---|
| Entity absent because below the vendor floor (S3) | `w = 0`, `post = π_group`, `V = τ²`, flag `below_floor` |
| Entity unmapped or ambiguous | Same, flag `unmapped`. Never guess |
| Blank or `NULL` cell (PFF: 270 of 496 receiving rows and 341 of 988 blocking rows have at least one) | Metric-level `w = 0` |
| Rate with zero denominator | `w = 0` |
| Feed outage | E3 decay, then `w = 0` |
| Whole feed absent for the league (NCAAF) | All feed columns at prior; `feed_coverage = 0`; model reduces to A1′ |
| Team aggregate with partial coverage | `T = Σ s_i · post_i`, `Var(T) = Σ s_i² · V_i`, `cov_frac = Σ_{observed} s_i / Σ s_i`. If `cov_frac < 0.6` the aggregate is set to prior and flagged |

**Missing means wider, not neutral.** The posterior variance feeds the tail: for a mean-type parameter θ, `σ_tot² = σ² + (∂μ/∂θ)² · V_θ` (delta method), or sample θ inside the simulation (Blueprint Layer 2). Every imputed column also carries a 0/1 flag that the model may use.

## 5. Feature formulas by sport

Notation: `post(x)` is the §4.1 posterior mean; `V(x)` its posterior variance; `z(pct) = Φ⁻¹(clip(pct/100, 0.005, 0.995))`; `OR(a, b, l) = σ(logit a + logit b − logit l)` is the odds-ratio matchup of an offence rate `a`, a defence-allowed rate `b` and the league rate `l`. All inputs come from the latest eligible snapshot (§2.3). Feature names are prefixed `m_` (mean) or `v_` (dispersion). Source columns are written here by vendor header for readability. **In stored parquet the dispersion features use the prefix `disp_`** (`v_ln_k_shot` below is column `disp_ln_k_shot`), because the normalized layer already uses `v_` for vendor columns.

### 5.1 NBA (Cleaning the Glass + Basketball Index)

**Team shot mix (CTG league shooting tables).** Zones `z ∈ {rim, mid, three}` from `Rim`, `All Mid`, `All Three`, renormalised to sum to 1.

```
f_z^match(A vs B) ∝ post(f_z^off,A) · post(f_z^def,B) / f_z^lg          # renormalise over z
a_z^match         = OR( post(a_z^off,A), post(a_z^def,B), a_z^lg )       # accuracy tables
makes2 = f_rim·a_rim + f_mid·a_mid ;  makes3 = f_three·a_three
m_efg_match_A   = (2·makes2 + 3·makes3) / 2 − lg                          # M
shotvar_A       = 4·makes2 + 9·makes3 − (2·makes2 + 3·makes3)²            # points² per FGA
v_ln_k_shot     = 0.5 · ln( (shotvar_A + shotvar_B) / (2 · shotvar_lg) )  # V, structural (see §7)
```

The five-zone split (short/long mid, corner/non-corner three) is used only inside `a_z^match`: compute accuracy in five zones, then aggregate to three with matchup frequencies. League values come from the `Average` row.

**Team four factors (CTG `league_four_factors`).**

```
m_tov_match_A = OR(OFFENSE: TOV%_A, DEFENSE: TOV%_B, lg) − lg
m_orb_match_A = OR(OFFENSE: ORB%_A, DEFENSE: ORB%_B, lg) − lg       # DEFENSE: ORB% is opponent ORB% allowed
m_ftr_match_A = OFFENSE: FT Rate_A · DEFENSE: FT Rate_B / lg − lg
v_ft_share    = mean over both teams of m_ftr_match              # more points at the line → lower per-point variance
m_recent_A    = (LAST 2 WEEKS: Offense − Offense) − (LAST 2 WEEKS: Defense − Defense)   # shrink k = 20 games
v_instab_A    = | m_recent_A |
```

Pace is not in the captured CTG files (§1.3). Take expected possessions from the market total and the repo's PBP pace.

**Player scoring rate (CTG `players_offensive_overview`).**

```
ppp_i          = post(Usage_i)/100 · (1 − post(TOV%_i)/100) · post(PSA_i)/100     # points per team play while on court
m_pts_rate_i   = ppp_i · plays_per_min_team                                          # points per minute
m_ast_rate_i   = post(AST%_i)/100 · teammate_fgm_per_min
v_usage_hhi_T  = Σ_{i in expected rotation} (share_i)²,  share_i = Usage_i·E[min_i] / Σ_j Usage_j·E[min_j]
```

Check on a quoted row [C]: Adebayo `Usage 21.7%`, `TOV% 9.5%`, `PSA 121.4` gives `ppp = 0.217 × 0.905 × 1.214 = 0.238`. At 2.05 team plays per minute [P] and 32.8 MPG that is 16.0 points per game. CTG's exact definitions of usage and PSA are [U]; C10-05 must validate `m_pts_rate` against box-score points before use (target: correlation ≥ 0.95, slope within 5% of 1).

**Exposure uncertainty (from §2.5 differencing; forward-only).**

```
v_min_vol_i = SD of per-game ΔMIN_i over the last 10 team games (min 5)       # the best screen in the repo's 3PT study
m_min_exp_i = mean of the same, adjusted by the injury state (CLA-003)
```

**Impact and availability (BBall Index `lebron`).**

```
m_team_lebron_T  = Σ_i (E[min_i]/48) · post(LEBRON_i)                 # per 100 possessions; O- and D- versions likewise
m_lineup_shock_T = Σ_i (ΔE[min_i]/48) · post(LEBRON_i)                # when availability changes after the anchor quote
v_team_lebron_T  = Σ_i (E[min_i]/48)² · V(LEBRON_i) + Σ_i post(LEBRON_i)² · Var(min_i)/48²
```

`m_lineup_shock` is the only M feature with a timing argument: it is non-zero only when the injury state changed after the market anchor was read. Otherwise the market mean already contains it.

**Matchup tilts (BBall Index grades; all [H], enter with prior coefficient 0).**

| Feature | Formula | Target |
|---|---|---|
| `m_rim_tilt_i` | `z(Rim Shot Creation pct_i) − Σ_{d∈B} s_d · z(Rim Deterrence pct_d)` | Points, FTA of drivers |
| `m_iso_tilt_i` | `z(Self-Created Shot Making Efficiency pct_i) − mean of z(Perimeter Isolation Defense pct)` over B's two highest `Matchup Difficulty pct` defenders | Points of creators |
| `m_post_tilt_i` | `z(Finishing Talent pct_i) − max_{d∈B bigs} z(Post Defense pct_d)` | Points of bigs |
| `m_pass_tilt_i` | `z(Passing Creation Volume pct_i) − mean_B z(Defensive Playmaking pct)` | Assists |
| `m_assigned_def_i` | `mean over B's expected starters of z(Guarded O-LEBRON pct)` | Stars only |
| `v_mismatch_i` | `|m_rim_tilt_i| + |m_iso_tilt_i|` | Dispersion of points |

`s_d` is the defender's expected minute share. Use `… pct` columns only (S7). `off_archetype` and the two tokens of `role_line` (split on ` • `) define the prior groups of §4.2 and a group-level dispersion intercept in the player NB model. The 112 `Low Minute` rows have no offensive archetype and fall back to the defensive role, then league.

### 5.2 NCAAB (KenPom)

```
T̄, Ē            = mean AdjTempo, mean AdjOE over the 365 rows of the same snapshot
poss_exp        = AdjTempo_A · AdjTempo_B / T̄
ppp_A           = AdjOE_A · AdjDE_B / Ē                         # points per 100 possessions
mu_total_int    = poss_exp · (ppp_A + ppp_B) / 100
mu_margin_int   = poss_exp · (ppp_A − ppp_B) / 100 + hca        # hca from the repo model; not in the feed
m_total_gap     = mu_total_int − market_total                   # M, prior coefficient 0
m_margin_gap    = mu_margin_int − market_margin
```

With the snapshot medians (AdjTempo 68.1, AdjOE 107.4) an average game is 68.1 × 2 × 1.074 = 146 points [C], a sane level.

```
f3_A   = post(FG3Rate_A)/100 · post(OppFG3Rate_B)/100 / f̄3            # misc27; clip to [0.15, 0.65]
p3_A   = OR( post(FG3Pct_A)/100, post(OppFG3Pct_B)/100, p̄3 )          # k = 60 games on the defensive side
p2_A   = OR( post(FG2Pct_A)/100, post(OppFG2Pct_B)/100, p̄2 )
shotvar_A   = 9·f3·p3 + 4·(1−f3)·p2 − (3·f3·p3 + 2·(1−f3)·p2)²
v_ln_k_shot = 0.5 · ln( (shotvar_A + shotvar_B) / (2·shotvar_lg) )    # V, structural
v_ft_share  = (Off_1_A + Def_1_B + Off_1_B + Def_1_A)/4 − lg          # pointdist27: share of points from FT
m_to_match_A = OR(TOPct_off,A, TOPct_def,B, lg) ;  m_or_match_A likewise (offense27 / defense27)
v_tempo_resid = ln(poss_exp) − E[ln(poss_exp) | ln market_total]      # tempo left after the §3.3 offset
v_param_T    = k_r / (n_games_T + k_r)                                 # n_games from data/cbb/schedule_2027.parquet
v_continuity = −z(Continuity) , v_exp = −z(Exp) , v_bench = z(Bench)   # height27; uncertainty modifiers, prior 0
```

`offense27` and `defense27` share column names; prefix them `off_` / `def_` at load. Golden test for the misc/offense/pointdist identity is in §9.2.

### 5.3 NHL (Evolving-Hockey)

```
s_i        = expected EV on-ice share of skater i (Σ_i s_i ≈ 5); from ΔTOI over the last 10 GP, else TOI/GP
dXGF_T     = Σ_{i∈T} s_i · xGF/60_i        dXGA_T = Σ_{i∈T} s_i · xGA/60_i      # RAPM file; negative xGA is good (S10)
dCF_T, dCA_T likewise from CF/60, CA/60
xg60_A     = xg60_lg + dXGF_A + dXGA_B                                           # A's EV expected goals per 60 against B
fa_A       = (T_EV/60) · fa60_lg · (1 + (dCF_A + dCA_B)/cf60_lg)                 # unblocked shots A is expected to take
q_g        = post(EVD_GAR_g / FA_EV_g) − league mean                             # goals saved per unblocked shot vs average (S11)
λ_A,EV(g)  = (T_EV/60) · xg60_A − q_g · fa_A                                     # g = B's goalie
m_goalie_A = − Σ_g P(g starts) · q_g · fa_A                                       # M
m_st_A     = (Σ PPO_GAR_A / Σ TOI_All_A − Σ SHD_GAR_B / Σ TOI_All_B) · 60        # special teams, prior 0
v_start_mix = Σ_g P(g starts) · (λ_A,EV(g) − λ̄_A,EV)²                            # V; small (§6.3)
v_goalie_unc = fa_A² · V(q_g)
v_pace      = (dCF_A + dCA_A + dCF_B + dCA_B) / cf60_lg                           # shot-volume pace; mostly in the total
m_skater_i  = post(EVO_GAR_i / TOI_All_i · 60), post(PPO_GAR_i / TOI_All_i · 60)  # player points legs
```

`P(g starts)` comes from the timestamped goalie confirmation capture (CLA-006 L7); before confirmation use the repo's starter model. League constants (`xg60_lg`, `fa60_lg`, `cf60_lg`, `T_EV`) come from our own PBP, as the EH exports carry impacts, not levels.

### 5.4 NFL (PFF)

Role filters first (S5): rushers = `position ∈ {ED, DI, LB}`; pass blockers = `{T, G, C}`; passers = `QB`; coverage groups = `CB`, `S`, `LB`. Team sets come from the current roster and the injury report at `decision_ts` (§2.4).

```
prwr_i   = (pass_rush_wins_i + k·π_pos) / (pass_rush_opp_i + k)                  # beta-binomial post
e_i      = pass_rush_opp_i / player_game_count_i                                  # expected rush snaps per game
PRWR_D   = Σ_{i active} e_i · prwr_i / Σ e_i
pra_j    = (pressures_allowed_j + k·π_pos) / (snap_counts_pass_block_j + k)
PRA_O    = Σ_{j ∈ 5 expected OL starters} pra_j
press_idx   = logit(PRWR_D) − logit(PRWR_lg) + ln(PRA_O / PRA_lg)
pr_qb       = post(def_gen_pressures / dropbacks)                                 # Stroud: 243/612 = 39.7% [C]
π_press     = σ( logit(pr_qb) + b · press_idx )                                   # b fitted; start 0.5 [P]
m_sacks     = dropbacks_exp · π_press · post(pressure_to_sack_rate)/100
m_twp       = passing_snaps_exp · post(twp_rate)/100 · (1 + c·(π_press − pr_lg))  # c fitted; start 0
v_press     = π_press − pr_lg                                                     # V for passing and receiving yards
v_bigplay_qb = z(btt_rate) + z(avg_depth_of_target)                               # vendor fields only (§1.2)
```

Receivers:

```
tgt_share_i = Δtargets_i / Σ_{current roster} Δtargets     (window from §2.5; season totals for traded players are flagged)
tprr_i      = post(targets_i / routes_i)
c_i         = post(caught_percent_i)/100 ;  μ_c,i = post(yards_per_reception_i) ;  adot_i = post(avg_depth_of_target_i)
σ_c,i       = κ0 + κ1 · adot_i                              # κ fitted on nflverse play-by-play, earlier seasons only
per-target:  E[X] = c·μ_c ;  Var(X) = c·(σ_c² + μ_c²) − c²·μ_c²
Var(Y_i)    = E[T_i]·Var(X) + Var(T_i)·(c·μ_c)²             # T_i = targets; NB with exposure = routes
def_ypcs_i  = wide_rate_i·Y_CB(B) + slot_rate_i·(Y_CB(B)+Y_S(B))/2 + inline_rate_i·(Y_LB(B)+Y_S(B))/2     # [H] weights
m_cov_tilt_i = ln( def_ypcs_i / lg )                        # Y_group = coverage-snap-weighted post(yards_per_coverage_snap)
```

Worked size on a quoted row [C on P]: Lamb, 150 targets in 14 games (10.7 per game), `c = 0.68`, `μ_c = 13.4`. With `σ_c = μ_c` [P] and `Var(T) = 1.3·E[T]` [P]: `Var(X) = 161`, `Var(Y) = 10.7 × 161 + 13.9 × 83.0 = 2,879`, SD 54 yards on a mean of 97. Raising `σ_c` by 10% raises game SD by 4.6%. So a per-catch spread difference of about 11% between receivers of equal mean clears the 5% line. **Receiving yards is the one market where a feed column (aDOT) can plausibly move dispersion enough**, because yardage is a compound sum of a few lumpy events. It is untestable this season (§7).

Not buildable from the captured files: man/zone splits, rushing, run defence, pressured/clean QB splits (§1.3).

### 5.5 NCAAF (no feed)

| Item | Rule |
|---|---|
| Feed coverage | None. All PFF rows are NFL (32 `team_name` values); KenPom is basketball |
| Model today | A1′ only: market-anchored mean, key-number margin pmf (CLA-002 §4.7), dispersion offset from §3.3, constant `a` by |spread| bucket fitted on prior seasons' closes |
| Feature columns | Same names as §5.4 with `league = 'NCAAF'`, all at prior, `feed_coverage = 0`, `V = τ²` |
| Dispersion prior | Coefficients on standardised drivers (§5.6) start at the NFL posterior mean with variance doubled, once NFL has one. Until then 0 |
| If PFF college exports are added | Separate source directory `pff_ncaaf`; separate crosswalk to ESPN college ids; team count (~134) and thin samples mean `k` values at least 2× NFL |
| Claim allowed | None. Bowl and playoff games left are about 25–30 [P] |

### 5.6 Cross-sport drivers

Each V feature maps to one of six drivers. Features are z-scored within sport on training slates. Coefficients are fitted with partial pooling `β_{sport,d} ~ N(β_d, ω²)`, so a thin sport borrows sign and rough size. Pooling is a prior, not evidence.

| Driver | NBA | NCAAB | NHL | NFL / NCAAF |
|---|---|---|---|---|
| D1 Event count | possessions (line offset) | `poss_exp` (offset) | `v_pace` | plays, dropbacks (offset) |
| D2 Outcome lumpiness | `v_ln_k_shot`, `v_ft_share` | `v_ln_k_shot`, `v_ft_share` | PP share (`m_st`) | `adot`, `v_bigplay_qb` |
| D3 Exposure uncertainty | `v_min_vol` | minutes from box scores | TOI volatility | target and snap volatility |
| D4 Parameter uncertainty | `v_team_lebron` | `v_param` | `v_goalie_unc` | `V(·)` of all PFF rates |
| D5 Identity uncertainty | late scratches | none | `v_start_mix` | QB start probability |
| D6 Script feedback | |spread| blowout mixture (CoS-085C) | |spread| | empty net | pass rate when trailing |

## 6. How large can each channel be? (from the captured rows)

### 6.1 NBA shot mix [C]

Per-FGA points variance from `Rim / All Mid / All Three` frequency × accuracy:

| Team | 3PA share | Mean pts/FGA | Variance | SD | vs league |
|---|---:|---:|---:|---:|---:|
| Boston | 46.3% | 1.104 | 1.513 | 1.230 | +3.2% |
| Charlotte | 46.6% | 1.043 | 1.489 | 1.220 | +2.4% |
| League average | 39.7% | 1.086 | 1.420 | 1.192 | 0 |
| Oklahoma City | 33.0% | 1.077 | 1.355 | 1.164 | −2.3% |
| New Orleans | 31.3% | 1.024 | 1.320 | 1.149 | −3.6% |

Translation to a game total: at 89 FGA per team [P], field-goal outcomes give a per-team SD of √(89 × 1.42) = 11.2 points, in line with the Blueprint's 11–12. Two teams give 15.9, which is 78% of the variance of an 18-point total SD [P, CLA-006 §5.3]. So a per-shot SD change of ε on both teams moves total SD by 0.78ε:

- Boston vs Charlotte: +2.2%. New Orleans vs Oklahoma City: −2.3%. One extreme team against an average one: about ±1.3%.
- Probability effect at an 85c rung (§3.2): about 0.5 pp. Fee plus half-spread is about 1.7 pp.

**Verdict:** shot mix is real, structural and too small to trade alone. It belongs in the model as a fixed-coefficient term.

### 6.2 NCAAB tempo and 3PA rate [C]

Quantiles over 365 teams in the snapshot:

| Metric | min | 10% | 50% | 90% | max |
|---|---:|---:|---:|---:|---:|
| `AdjTempo` | 61.2 | 65.2 | 68.1 | 72.0 | 77.9 |
| `FG3Rate` (3PA/FGA, %) | 26.9 | 33.8 | 40.8 | 47.8 | 54.0 |
| `OppFG3Rate` | 30.1 | 35.4 | 40.7 | 46.5 | 65.0 |
| `FG3Pct` | 23.0 | 28.3 | 33.2 | 37.7 | 42.8 |
| `FG2Pct` | 39.0 | 45.2 | 51.7 | 58.3 | 68.1 |
| `TOPct` (offence) | 12.2 | 14.8 | 17.7 | 21.3 | 29.5 |
| `FTRate` (offence) | 16.6 | 27.2 | 35.3 | 43.7 | 58.9 |

| Channel | Pairing | Effect on total SD |
|---|---|---:|
| Tempo, `√(poss_exp / median)` | both at 10% / both at 90% | −4.4% / +5.7% |
| Tempo | both at min / both at max | −10.1% / +14.3% |
| 3PA rate, per-shot SD (at median 2P% 51.7, 3P% 33.2) | one team at 10% / 90% | −2.5% / +2.5% |
| 3PA rate, per-shot SD | one team at min / max | −5.0% / +4.6% |
| 3PA rate, game total (FG share 0.56 at 58 FGA per team and SD 17 [P]) | both at 10% / 90% | −1.4% / +1.4% |
| 3PA rate, game total | both at min / max | −2.8% / +2.6% |

**Reading:** CLA-006 §6.3 quoted "about 6%" for a 0.30 → 0.45 3PA-rate move. That is a per-shot figure and is confirmed here (−4% to +1.5%). On the game total it is roughly half. Tempo is the only channel that crosses 5%, and the market total already moves with tempo. After the §3.3 offset, what is left for the feed is `v_tempo_resid` plus about ±1.4% from shot mix.

### 6.3 NHL goalies [C on stated assumptions]

- True-talent SD between goalies: about 0.20 goals per game at even strength (§4.3).
- **Mean:** a typical starter-to-backup gap is √2 × 0.20 ≈ 0.28 goals. At total SD 2.3 [P] that is `Δμ/σ = 0.12`, or about 2.8 pp at an 85c rung. Large enough to matter, and already priced once the starter is confirmed (CLA-006 §1.2: goalie quality null against Kalshi).
- **Variance:** with a 50/50 unconfirmed starter, mixture variance is 0.25 × 0.28² = 0.020 goals². Posterior uncertainty of one goalie's talent adds 0.028. For both teams together that is about 0.09 against a Poisson variance of about 6.2 [P]: **+0.8% of SD.**

**Verdict:** goalie features are M only. `v_start_mix` and `v_goalie_unc` stay in the schema for completeness with structural coefficients and should never be the subject of a standalone test.

### 6.4 NFL

No outcome file was read. The only sized quantity is the compound-variance example in §5.4: aDOT-driven per-catch spread is the single feed-derived dispersion lever that can plausibly exceed 5%. Pressure → sack/turnover effects are unsized.

## 7. Power and timeline [C; game counts marked]

For a location-scale model the information on a log-σ coefficient is 2 per observation, so for a standardised feature with effect `b` (log SD per feature SD), 80% power at two-sided 5%:

```
n ≈ (1.96 + 0.84)² / (2·b²) = 3.92 / b²        (× 1.375 under Student-t with ν = 8)
```

| Effect `b` | Games needed (normal) |
|---:|---:|
| 0.10 | 390 |
| 0.05 | 1,570 |
| 0.03 | 4,360 |
| 0.01 | 39,200 |

| Sport | Games left this season | Smallest detectable `b` | Comment |
|---|---:|---:|---|
| NBA | 774 [C: 1,230 − 456 played, from CTG `W+L`] | 0.071 | Player legs: about 16 per game; at intra-game correlation 0.1 [P] effective n ≈ 4,950, `b` ≈ 0.028 |
| NHL | ≈ 730 [P] | 0.073 | |
| NCAAB | ≈ 3,500 [P] | 0.033 | Only sport that reaches `b = 0.05` |
| NFL | ≈ 57 [P] | 0.26 | Too short |
| NCAAF | ≈ 25–30 [P] | 0.37 | Too short, and no feed |

Now compare with §6. The per-feature-SD effect of shot mix on a game total is about 0.009 in the NBA and 0.008 in NCAAB [C: per-shot SD spread ÷ √2 × FG share]. Detecting that needs over 40,000 games. **These coefficients cannot be estimated. They must be fixed at their arithmetic value** (`v_ln_k_shot` enters with coefficient equal to the FG share of variance, 0.78 NBA and 0.56 NCAAB, both [P] to be re-derived in C10-08), and the test is whether the *composite* structural model beats A1′ on log score.

Estimated (free) dispersion coefficients are reserved for features that could plausibly reach `b ≥ 0.03`: minutes/TOI/target volatility, |spread| script terms, residual tempo, `v_param`, and NFL aDOT in 2027.

## 8. Implementation tickets (Freebuff / OpenCode)

IDs are provisional (`C10-`). Rules for every ticket: additive files under `research/dispersion_engine/fusion/` only; read normalized parquet with in-memory DuckDB or pandas; no database file; no import from the app, recorder, gate or placer; fixed seeds; tests use `tmp_path`; run with `nice -n 15` and the thread caps from `SNAPSHOT_SCHEMA.md` §7.

| Pri | ID | Tier | Size | Deliverable | Acceptance |
|---|---|---|---|---|---|
| P0 | C10-01 | Owner + Data Guardian | S | Manifest adds per file: `season`, `week_range` (PFF), `filters` (CTG garbage time on/off, minute floors), `source_url` without secrets. Decide on the §1.3 extra pages and one-off 2025-26 finals | Validator warning count for URL/season/filters is 0; written list of added datasets |
| P0 | C10-02 | OpenCode | S | `fusion/schema.py`: column allow-list per dataset with the names used in §5; `qa/golden.py` reproducing §1.2 and §9.2 | Every name resolves in parquet metadata or the run aborts; all golden values pass; this report's hand arithmetic is confirmed or corrected in a note |
| P0 | C10-03 | OpenCode | M | `fusion/asof.py`: wrapper over `asof_join` adding E1–E5; `through_event_id` reconciliation; stint rules of §2.4 | Leak tests L1–L6 of §9.1; a snapshot captured after tip is never joined; traded-player fixtures for all four representations |
| P0 | C10-04 | Freebuff | M | `fusion/shrink.py`: `eb_shrink`, `mom_k`, split-window `σ₁²`; a `k` table per metric written to `store/k_table/<as_of_date>.json` | Reproduces goalie `k` within the §4.3 range; refuses to emit a `k` from fewer than 30 entities; `k` fitted on earlier slates only |
| P0 | C10-05 | OpenCode | M | `fusion/diff.py`: snapshot differencing, restatement log, rolling windows, exposure volatility | Negative increment → `restatement_event`; rounding-error guard of §2.5 enforced; no window uses fewer than 2 snapshots |
| P1 | C10-06 | OpenCode | M | `fusion/nba.py` (§5.1) → L1/L2/L3/L4 parquet | Golden shot-variance rows; `m_pts_rate` validation against box scores (r ≥ 0.95, slope 0.95–1.05) or the feature is withheld |
| P1 | C10-07 | OpenCode | M | `fusion/ncaab.py` (§5.2) | KenPom identity test; `mu_total_int` mean within 3 points of the mean market total on the first 200 lined games, reported either way |
| P1 | C10-08 | Freebuff | L | `disp/fit.py`: A1′ baseline (§3.3), structural terms, free terms, orthogonalisation (§3.4), score diagnostics | On synthetic data with a planted mean shift and a planted dispersion effect, each is recovered in the right channel and not the other (§9.3); FG-share constants re-derived from own box scores |
| P1 | C10-09 | Freebuff | L | NCAAB V1: composite structural model vs A1′ on totals and margins, forward from 2026-12-27; PREREG first | PREREG hash precedes scoring; ≥ 1,570 lined games before any verdict; result logged either way |
| P2 | C10-10 | OpenCode | M | `fusion/nhl.py` (§5.3) | RAPM sign test (S10); goalie centring test (S11); starter mixture sums to 1 |
| P2 | C10-11 | Freebuff | L | NBA player V1: `v_min_vol`, role-group dispersion, `v_usage_hhi` added to CoS-085C | Reproduces CoS-085C scores before adding terms (CLA-006 C6-08); V1 verdict against A1′ |
| P2 | C10-12 | OpenCode | M | `fusion/nfl.py` (§5.4), capture-only this season | Role filters; team aggregates from current roster; PBE/PRP golden rows |
| P3 | C10-13 | Freebuff | L | NFL receiving-yards compound model, fit `κ0, κ1` on prior-season play-by-play; test in 2027 | "Revised-data" label on any historical PFF use (CLA-006 §4.4) |
| P3 | C10-14 | OpenCode | S | `fusion/ncaaf.py` hooks (§5.5) | With no feed rows the output equals A1′ exactly; `feed_coverage = 0` |

Order: C10-01 to C10-05 together. C10-05 is time-critical in the same way as capture: volatility features only exist for days on which two consecutive snapshots exist.

### 8.1 Reference code (not executed in this session; C10-02 must run it)

```python
# research/dispersion_engine/fusion/core.py
from __future__ import annotations
import math
import numpy as np
import pandas as pd
from scipy.stats import norm


def eb_shrink(x, n, prior, k, tau2=None):
    """Posterior mean, weight and (if tau2 given) posterior variance. Missing x or n<=0 -> prior, w=0."""
    x = np.asarray(x, float); n = np.asarray(n, float); prior = np.asarray(prior, float)
    n = np.where(np.isfinite(n) & (n > 0), n, 0.0)
    w = np.where(np.isfinite(x), n / (n + k), 0.0)
    post = w * np.nan_to_num(x, nan=0.0) + (1.0 - w) * prior
    var = None if tau2 is None else tau2 * (1.0 - w)
    return post, w, var


def mom_k(x, n, sigma1_sq, min_entities=30):
    """Method-of-moments prior strength k = sigma1^2 / tau^2 from one cross-section."""
    x = np.asarray(x, float); n = np.asarray(n, float)
    ok = np.isfinite(x) & np.isfinite(n) & (n > 0)
    if ok.sum() < min_entities:
        raise ValueError("too few entities for a k estimate")
    tau2 = x[ok].var(ddof=1) - sigma1_sq * np.mean(1.0 / n[ok])
    return (sigma1_sq / tau2 if tau2 > 0 else math.inf), tau2


def odds_ratio_match(p_off, p_def, p_lg, eps=1e-4):
    lg = lambda p: np.log(np.clip(p, eps, 1 - eps) / (1 - np.clip(p, eps, 1 - eps)))
    return 1.0 / (1.0 + np.exp(-(lg(p_off) + lg(p_def) - lg(p_lg))))


def shot_variance(f_rim, f_mid, f_three, a_rim, a_mid, a_three):
    """Points^2 per FGA. Frequencies are renormalised; accuracies are fractions. NCAAB: f_rim=1-f3, f_mid=0."""
    tot = f_rim + f_mid + f_three
    makes2 = (f_rim * a_rim + f_mid * a_mid) / tot
    makes3 = f_three * a_three / tot
    return 4 * makes2 + 9 * makes3 - (2 * makes2 + 3 * makes3) ** 2


def dp_rung(p, dmu_over_sigma=0.0, k=1.0):
    """Change in a rung's probability for a mean shift (in SD units) and an SD multiplier k (normal family)."""
    z = norm.ppf(p)
    return norm.cdf((z + dmu_over_sigma) / k) - p


def diff_counts(cur: pd.DataFrame, prev: pd.DataFrame, key: list[str], count_cols: list[str]) -> pd.DataFrame:
    """Per-interval increments of additive season-to-date counts; flags vendor restatements."""
    m = cur[key + count_cols].merge(prev[key + count_cols], on=key, how="left", suffixes=("", "_prev"))
    out = m[key].copy()
    for c in count_cols:
        d = m[c] - m[c + "_prev"]
        out["d_" + c] = d
        out["restated_" + c] = d < 0
    return out


def pff_pbe(sacks, hits, hurries, non_spike_pass_block):
    return 100.0 * (1.0 - (sacks + 0.5 * (hits + hurries)) / non_spike_pass_block)


def pff_prp(sacks, hits, hurries, pass_rush_opp):
    return 100.0 * (sacks + 0.5 * (hits + hurries)) / pass_rush_opp


def recv_yards_var(e_targets, var_targets, catch, ypr, sd_ypr):
    """Compound variance of receiving yards (section 5.4)."""
    var_x = catch * (sd_ypr ** 2 + ypr ** 2) - (catch * ypr) ** 2
    return e_targets * var_x + var_targets * (catch * ypr) ** 2
```

Dispersion fit (C10-08), objective only:

```
minimise over (a, β_free, δ; ν fixed)   Σ_i −log t_ν( (y_i − μ_i)/σ_i ) + log σ_i  +  λ_β‖β_free‖² + λ_δ‖δ‖²
μ_i     = μ_mkt,i + δ' m⊥_i
log σ_i = a + o_i + c_struct' v_struct,i + β_free' v⊥_i          # c_struct fixed, not fitted
fit on slates < d; score slate d; expanding window; λ chosen on earlier slates only
```

## 9. Tests and gates

### 9.1 Leak tests

| # | Test | Pass condition |
|---|---|---|
| L1 | Snapshot `as_of_date == slate` in strict mode | Not joined |
| L2 | `captured_at_utc ≥ start_utc`, or `> decision_ts` | Not joined |
| L3 | Same-day tier with capture 10 minutes before decision | Not joined (30-minute buffer) |
| L4 | `through_event_id` equals the target event | Run aborts |
| L5 | Perturb every feed value in snapshots after `decision_ts` | L3/L4 outputs byte-identical |
| L6 | Re-ingest a restated file | Old rows unchanged; `restatement_event` logged; first-seen value used |
| L7 | Prior group mean | Computed without the entity itself and from the same snapshot |
| L8 | `k`, `κ`, ridge λ, orthogonalisation regressions | Fitted on slates strictly earlier than the scored slate |
| L9 | Feature allow-list | Any column not in `schema.py` raises; no pattern selection (CLA-006 L4) |
| L10 | Entity missing | `w = 0`, `V = τ²`, flag set; never zero-filled |

### 9.2 Golden values (hand-computed here from quoted rows; tolerance in brackets)

| Function | Input | Expected |
|---|---|---|
| `pff_pbe` | Thuney: 2, 1, 23, 572 | 97.6 [0.05] |
| `pff_prp` | Campbell: 2, 9, 22, 274 | 6.4 [0.05] |
| win rate | Campbell 24/274; Miller 18/120 | 8.8; 15.0 [0.05] |
| YPRR | Lamb 1362/484; Smith-Njigba 1734/441 | 2.81; 3.93 [0.005] |
| sack %, P2S | Stroud 30/612; 30/243 | 4.9; 12.3 [0.05] |
| EH identity | Ekblad `xGF/60 − xGA/60` | 0.116 [0.002] |
| EH GAR sum | Hill 6.2 + 0.6 + 0.1 + 0.3 | 7.2 [0.05] |
| KenPom point shares | Abilene Christian from misc27 + offense27 | 32.3 / 45.7 / 21.9 vs pointdist27 [0.1] |
| `shot_variance` | League: 31.1/29.2/39.7 at 65.5/43.0/35.9 | 1.420 [0.002] |
| `shot_variance` | Boston: 24.9/28.9/46.3 at 67.0/42.6/37.7 | 1.513 [0.002] |
| `shot_variance` | New Orleans: 42.5/26.2/31.3 at 59.8/37.4/34.1 | 1.320 [0.002] |
| `dp_rung` | p = 0.85, k = 0.90 | +0.025 [0.001] |
| `eb_shrink` | Ullmark: x = 0.02638, n = 686, prior 0.0059, k = 1500 | 0.0123, w = 0.314 [0.0002] |
| `recv_yards_var` | 10.7, 13.9, 0.68, 13.4, 13.4 | 2,879 [5] |

### 9.3 Channel-separation test (synthetic)

Simulate 5,000 games with `y = μ + 0.5·m + σ·exp(0.08·v)·ε`, `m ⟂ v`. Pass if the fit returns `δ̂` within 2 SE of 0.5, `β̂` within 2 SE of 0.08, and, when `m` is deliberately offered only as a V feature, the `s_μ` diagnostic of §3.4 flags it (|t| > 2) and the fitted V coefficient on `m⊥` is within 2 SE of 0.

### 9.4 Gates

CLA-006 §8 applies unchanged (G0 data, G2 dispersion V1, G3 beats Kalshi mid forward, G4 money, G5 owner wiring). Additions for this spec:

| Gate | Requirement | On failure |
|---|---|---|
| G0a | C10-02 golden values pass; `k` table present; `cov_frac` and `feed_coverage` reported per slate | No metric is computed |
| G2a | Baseline is A1′ (line-scaled), never constant σ | Result void |
| G2b | Pre-registered families, one each: NCAAB totals (composite V); NBA player PTS and 3PM (exposure volatility V); NHL totals (M: goalie, only when status changed after the anchor); NFL receiving yards (2027) | Anything else is exploratory |
| G2c | Minimum sample from §7 for the claimed effect size | Label TOO SHORT |
| G2d | §3.2 screen: feature's 90th-percentile `|Δp|` ≥ 1 pp | Feature is structural-only or dropped |

## 10. Decisions needed and open unknowns

**Owner decisions**

1. Add the §1.3 pages and one-off prior-season finals to the capture, subject to each vendor's terms (CLA-006 B4 is still open).
2. Allow the `same_day` eligibility tier (E1) to be evaluated alongside strict.
3. Confirm `research/dispersion_engine/` as the home for fusion code.

**Not verified in this work**

- Any parquet content or schema; normalized names are inferred from the naming rule.
- Every number marked [C] was computed by hand because no interpreter could run. C10-02 reproduces them.
- CTG garbage-time filter state, PFF week range, and all vendor metric definitions (usage, PSA, LEBRON components, GAR baselines).
- Every `k` in §4.4 except the goalie estimate, and the noise variance inside that estimate.
- FG shares of variance (0.78, 0.56), FGA per team, total SDs, NHL Poisson variance, games remaining in NHL/NCAAB/NFL/NCAAF.
- No outcome data was read. Nothing here is evidence of edge.

**Main risks**

- The honest prior is that these feeds add little against the Kalshi mid: related mean features were rejected before (CLA-006 §1.2; CoS-095B "do not promote", 0 of 48 groups passed), and §6 shows the dispersion channel is small.
- Daily season-to-date snapshots give thin time resolution; differenced features are only as good as capture continuity.
- Vendor restatements and silent definition changes; the golden tests of §9.2 double as drift alarms and should run daily.
- Many sport × family cells invite false positives. Keep the four pre-registered families of G2b.
