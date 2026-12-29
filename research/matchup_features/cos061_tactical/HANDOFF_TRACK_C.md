# CoS-061 Track C Feature Handoff (for Model Researcher)

**Producer:** Matchup Engineer | **Date:** 2026-12-23 12:00 PST | **Zero-Leakage Verified:** `mutation_test_max_diff == 0.0` on all 3 parquets

All feature tables are stored locally under `research/matchup_features/cos061_tactical/` (gitignored `*.parquet`, reproducible via `build_{nba,nhl,nfl}_tactical.py`). Column prefixes cleanly separate **Track A** (`ta_<sport>_*`, game-script / rotation / foul-trouble / blowout / score-effects) from **Track B** (`tb_<sport>_*`, tactical shot-profile / defensive-scheme / coverage / blitz / line-deployment & explicit `_ix_` interactions).

---

## 1. NBA — `research/matchup_features/cos061_tactical/nba_tactical_features.parquet`
- **Join key:** `(gid, pid)` (both `str`; matches `fs_nba_base.parquet` 100%)
- **Rows x Cols:** `79,105 x 60` (2023-24 .. 2025-26) | **Max null rate:** `0.000000`
- **Causality mutation proof:** Mutated all 15 games on `2026-04-12` (`min, pf, fga, tpa, fta, ast, oreb, dreb, margin, shot zones, quarter fouls` -> `999.0`); `mutation_test_max_diff = 0.0`.
- **Track A (`ta_nba_*`, 28 cols):** minutes volatility (`min_std10`, `min_cv10`), starter stability (`starter_rate10`, `starter_stab10`), coach rotation & starter-pull priors (`coach_rot10_prior`, `coach_top8share_prior`, `coach_bench_share_prior`, `coach_garbage_rate_prior`, `coach_pull_lead_prior`, `coach_pull_trail_prior`), pregame ESPN odds (`team_spread`, `abs_spread`), player blowout-vs-close minutes sensitivity (`blowout_min_diff15`, `lead_blowout_sens15`, `trail_blowout_sens15`), foul-trouble left-tail cascade (`p_pf36_15g`, `p_foul5_rate15`, `opp_foul_draw_15g`, `opp_early_foul_draw_15g`, `ref_pf_prior`, `ref_fta_prior`, `foul_cascade_3way`, `foul_cascade_ref`, `foul5_x_opp_early`), and spread x blowout/pull interactions.
- **Track B (`tb_nba_*`, 25 cols):** player 15g shrunk shot-zone & creation profile (`p_rim_share`, `p_rim_fg_pct`, `p_mid_share`, `p_3pa_share`, `p_fta_rate`, `p_ast_rate`, `p_oreb_rate`, `p_dreb_rate`), opponent 15g defensive scheme allowed (`opp_rim_rate_allowed`, `opp_rim_fg_allowed`, `opp_mid_rate_allowed`, `opp_3pa_rate_allowed`, `opp_ast_per_fgm_allowed`, `opp_blk_rate`, `opp_tov_forced`, `opp_fta_allowed`, `opp_oreb_allowed`), plus 8 explicit `tb_nba_ix_*` products.

## 2. NHL — `research/matchup_features/cos061_tactical/nhl_tactical_features.parquet`
- **Join key:** `(gid, pid)` (both `str`; matches `fs_nhl_contracts_features.parquet` & `nhl_raw.pkl`)
- **Rows x Cols:** `147,005 x 53` (2023-24 .. 2026-27) | **Max null rate:** `0.000000`
- **Causality mutation proof:** Mutated all 8 games on `2026-10-20` (`opportunity, pp_toi, shifts, points, sog, pp_points, PBP HD/xG/FO/goalie GA` -> `999.0`); `mutation_test_max_diff = 0.0`.
- **Track A (`ta_nhl_*`, 19 cols):** TOI volatility (`toi_std10`, `toi_cv10`, `shift_len_prior`), continuous PP-share & trend (`pp_share_prior10`, `pp_share_trend` — no static PP1 flag), prior EV TOI rank & home last-change top-line/pair flag (`ev_toi_rank_prior`, `home_last_change_top`), 2026-27 PBP O-zone faceoff share (`p_oz_fo_share_prior`), pregame ML/total & goalie-pull / 6v5 ENG scripts (`close_p_ml`, `fav_mag`, `close_tot`, `pull_secs_prior`, `opp_pull_secs_prior`, `opp_en_ga_prior`, `team_en_gf_prior`, `fav_x_opp_pull_secs`, `dog_x_own_pull_secs`, `top_x_eng_script`, `pp_share_x_opp_pk`).
- **Track B (`tb_nhl_*`, 25 cols):** player per-60 rates (`p_sog60_prior`, `p_pts60_prior`, `p_pp_pts_share_prior`, `ev_toi_share_prior`, 2026-27 PBP `p_hd60_prior`, `p_xg60_prior`), opponent defense & goalie quality (`opp_ga10`, `opp_sog_a10`, `opp_block_rate`, `opp_hits`, `opp_fo_pct`, `opp_ppg_against`, `opp_pens_taken_proxy`, `opp_backup`, `opp_g_q_prior`, 2026-27 PBP `opp_hd_a_prior`, `opp_xg_a_prior`, `opp_gsax_pbp_prior`), plus 7 explicit `tb_nhl_ix_*` products. Includes `has_pbp_2026` flag.

## 3. NFL — `research/matchup_features/cos061_tactical/nfl_tactical_features.parquet`
- **Join key:** `(gid, pid)` (`gid = nflverse game_id`, `pid = gsis_id`; matches `fs_nfl_contracts_features.parquet` 100%)
- **Rows x Cols:** `8,134 x 51` (unique player-games across 2023-2025, joins cleanly 1-to-many onto 41,038 contract rows) | **Max null rate:** `0.000000`
- **Causality mutation proof:** Mutated all 12 games in `2025 week 18` (`snap_pct, PBP targets/carries/air_yards/YAC/PROE, FTN blitz/box, NGS sep/cush/8box/RYOE` -> `999.0`); `mutation_test_max_diff = 0.0`.
- **Track A (`ta_nfl_*`, 18 cols):** team overall PROE prior (`team_proe_prior6`), pregame lines (`team_spread`, `abs_spread`, `total_line`), snap volatility (`snap_std5`, `snap_cv5`), situational role shares (`p_tgt_share_trail7`, `p_tgt_share_lead7`, `p_tgt_share_neutral`, `p_carry_share_lead7`, `p_carry_share_trail7`, `p_rz_touch_share`, `p_gl_carry_share`, `p_3rd4th_tgt_share`), plus 4 spread/total x game-script `ta_nfl_ix_*` interactions.
- **Track B (`tb_nfl_*`, 25 cols):** player target/rush tactical profile from PBP + FTN + NGS (`week > 0` only: `p_adot_prior`, `p_yac_per_rec_prior`, `p_short_tgt_share`, `p_deep_tgt_share`, `p_contested_rate`, `p_tgt_share_vs_blitz`, `p_ngs_sep_prior`, `p_ngs_cush_prior`, `p_ngs_8box_prior`, `p_ngs_ryoe_prior`), opponent defensive scheme priors (`opp_blitz_rate` via `n_blitzers >= 1`, `opp_pressure_rate`, `opp_sack_rate`, `opp_adot_allowed`, `opp_deep_allowed_rate`, `opp_yac_allowed`, `opp_stacked_box_rate`, `opp_avg_box`), plus 7 explicit `tb_nfl_ix_*` products.
