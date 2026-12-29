# CoS-071 / FBQ-458 Handoff — Strictly Causal 2026-27 F3 NBA Physicality Feature Backfill

- **Built:** 2026-12-25 00:29 PST
- **Owner:** Matchup Engineer (0 live wiring; 0 live DB touches; memory-lean `nice -n 15`)
- **Builder script:** `research/matchup_features/physicality/build_nba_physicality.py`
- **Outputs (gitignored `*.parquet`):**
  1. Unified full history + pre-tip slate: `research/matchup_features/physicality/nba_physicality.parquet` — **89,225 rows x 39 cols**, dates `2023-10-24 .. 2026-12-25`, seasons `{2023: 26309, 2024: 26231, 2025: 26565, 2026: 10120}`.
  2. Dedicated `2026-27` F3 + Dec 25 slice: `research/matchup_features/physicality/nba_physicality_2026_27.parquet` — **10,120 rows x 39 cols**, dates `2026-10-20 .. 2026-12-25` (**453** completed games through `2026-12-23` + **5** Dec 25 Christmas Day pre-tip games; Dec 24 had 0 NBA games).

## 1. Schema & Join Keys

- **Primary keys (both verified 100% unique):**
  - `(gid, pid)` — ESPN numeric game ID (`str`, e.g. `401909097`) + ESPN athlete ID (`str`). Backward-compatible with `2023-24 .. 2025-26` (`fs_parlay_legs.parquet` / `fs_nba_base.parquet`).
  - `(slate_date, pid)` — ET `slate_date` (`YYYY-MM-DD` string, `America/New_York`) + ESPN `pid`.
  - Fallback key: `(slate_date, player_norm)` (lowercase ASCII-stripped name matching `FBQ-410` `norm_name()`).
- **CRITICAL F3 Join Note for `FBQ-458` / `FBQ-463` / `FBQ-464` / Model Researcher:**
  - In `FBQ-410.build_f3_legs()`, `f3_nba["gid"]` is populated with Kalshi `game_key` (e.g. `NBA|26DEC25OKCMIN`), NOT ESPN numeric `gid`, whereas `f3_nba["date"]` is ET `slate_date` and `f3_nba["pid"]` is ESPN numeric `pid`.
  - Therefore, historical folds F1/F2 join on `(gid, pid)`, while **F3 real-Kalshi joins on `(slate_date, pid)`** (renaming `slate_date -> date`, with optional `(slate_date, player_norm)` fallback).
- **Metadata columns (13):** `gid`, `pid`, `player_name`, `player_norm`, `date` (`datetime64[us]`), `slate_date` (`YYYY-MM-DD`), `season` (`int64`: `2023..2026`), `season_label` (`2023-24..2026-27`), `team`, `opp` (30 ESPN team codes), `posg` (`G/F/C`), `is_pretip` (`0` completed / `1` Dec 25 pre-tip), `n_prior_p`.
- **Physicality feature columns (26, 0.00% null across all 89,225 rows):**
  - Player static bio z-scores: `nba_player_ht_z`, `nba_player_wt_z`, `nba_player_bmi_z`
  - Player strictly prior-only rates (`.shift(1)`, 15-game rolling, shrunk to fixed domain priors): `nba_p_rim_share_prior`, `nba_p_ftr_prior`, `nba_p_fta36_prior`, `nba_p_oreb36_prior`, `nba_p_pf36_prior`, `nba_p_contact_idx_prior`
  - Opponent strictly prior-only interior physicality & rim protection (453/453 `2026-27` games have full ESPN PBP shot-zone extraction matching `pull_espn.py`): `nba_opp_fc_wt_prior`, `nba_opp_fc_ht_prior`, `nba_opp_team_wt_prior`, `nba_opp_foul_rate_prior`, `nba_opp_fta_allow_rate_prior`, `nba_opp_dreb_pct_prior`, `nba_opp_blk_rate_prior`, `nba_opp_rim_fg_allow_prior`, `nba_opp_rim_freq_allow_prior`
  - Mismatch & interaction terms (including full-grid `opp_pos_wt_prior` fix from `f61694b2a`): `nba_weight_delta_pos`, `nba_team_fc_weight_delta`, `nba_phys_size_vs_opp_fc`, `nba_phys_rim_x_soft_rim`, `nba_phys_foul_draw_x_opp_fouls`, `nba_phys_oreb_x_opp_weak_dreb`, `nba_phys_contact_x_soft_interior`, `nba_phys_foul_trouble_risk`
  - Includes all 9 physicality columns loaded by `FBQ-458` (`nba_phys_size_vs_opp_fc`, `nba_phys_rim_x_soft_rim`, `nba_phys_oreb_x_opp_weak_dreb`, `nba_phys_contact_x_soft_interior`, `nba_p_rim_share_prior`, `nba_p_fta36_prior`, `nba_p_pf36_prior`, `nba_phys_foul_trouble_risk`, `nba_p_ftr_prior`).

## 2. Strict Zero-Leakage Verification

- `monotonic_date = True`, `unique_gid_pid = True`, `unique_slate_date_pid = True`, `first_game_prior_exact = True`.
- **Causality mutation tests** (corrupting `fta/fga/tpa/oreb/dreb/pf/pts/reb/blk = 999.0`, `min = 0.0` on target date and asserting exact equality across all rows `date <= target_date`):
  - **2025-26 (`2026-04-12`):** `79,105` rows checked -> `mutation_test_max_diff = 0.0`
  - **2026-27 (`2026-12-23`):** `89,048` rows checked -> `mutation_test_max_diff = 0.0`
- **Feature null rate:** `0.00%` (`0 / 2,319,850` feature cells null across full parquet; `0 / 263,120` null across `2026-27` slice).
- **2026-27 data completeness:** all 30 NBA teams have 28–33 completed games (`453` games, `2026-10-20 .. 2026-12-23`); all 453 games have full ESPN PBP shot-zone extraction (435 on-disk summaries + 18 Dec 22–23 summaries fetched from ESPN public API into gitignored `cache_espn_2026_27/`).

## 3. Exact FBQ-458 F3 & Dec 25 Christmas Day Slate Coverage

- **FBQ-458 F3 Real-Kalshi NBA panel (`quote_time_log` + `results.jsonl`, ET `slate_date`, 16 dates `2026-12-03..2026-12-23`, 104 games):**
  - **Before backfill (2023–25 only):** `0.00%` matched (100% train-mean imputed).
  - **After backfill — ALL F3 legs:** **26,842 / 26,842 = 100.00%** matched on `(slate_date, pid)` (and **100.00%** on `(slate_date, player_norm)`).
  - **After backfill — F3 high-band `[0.80, 0.99]`:** **8,429 / 8,429 = 100.00%** matched on `(slate_date, pid)`.
- **Dec 25, 2026 Christmas Day 5-Game Pre-Tip Slate (strictly `date < 2026-12-25` priors):**
  - **177 player rows, 5 games, all 10 teams:**
    - `401909097` (SA @ NY): 34 players, median `n_prior_p = 24`
    - `401909098` (MIA @ BOS): 34 players, median `n_prior_p = 26`
    - `401909099` (PHI @ LAL): 36 players, median `n_prior_p = 20`
    - `401909100` (OKC @ MIN): 36 players, median `n_prior_p = 20`
    - `401909101` (DEN @ GS): 37 players, median `n_prior_p = 24`
  - Cross-check vs `data/predictions/nba_2026-12-25.json`: **172 / 175 (98.29%)** matched on `norm_name` (3 apostrophe/spelling diffs: `De'Aaron Fox`, `De'Anthony Melton`, `Jakobi Gillespie`, all present by ESPN `pid`).
  - Cross-check vs Dec 25 live Kalshi NBA quotes (`snap_20261225T0530Z.parquet`): **70 / 71 (98.59%)** matched on `norm_name` (the 1 accent diff is `Nikola Jokić` vs `Nikola Jokic`, present by ESPN `pid`).
