# Distilled Winning Traits & Promotion Candidates (GB-210 -> GB-209)

Extracted from elected **Parliament** genomes across all 18 sportxmarket societies. A trait is flagged as a **Promotion Candidate** ONLY if it maintained >= 70% cross-season sign stability across unseen eras and standardized |w| >= 0.02.

## 1. Cross-Sport Winning Trait Families

| Society | #1 Family | #2 Family | #3 Family | Top Cross-Season Stable Features (sign stability) |
|---|---|---|---|---|
| **NBA_ML** | `matchup_physicality` | `form_momentum` | `rest_travel_officials` | `f_d_l20_off_rtg` (+0.19, 100%), `f_d_l20_def_rtg` (-0.19, 90%), `f_h_l20_off_rtg` (+0.17, 100%), `f_h_l20_def_rtg` (-0.14, 100%) |
| **NBA_SPREAD** | `matchup_physicality` | `form_momentum` | `market_sharp` | `f_d_l10_fg3a_rate` (+0.10, 100%), `f_closing_total` (-0.07, 100%), `f_d_l10_def_rtg` (+0.06, 100%), `f_a_l10_fg3a_rate` (-0.05, 100%) |
| **NBA_TOTAL** | `matchup_physicality` | `form_momentum` | `rest_travel_officials` | `f_a_l5_pace` (+0.09, 100%), `f_h_l5_def_rtg` (+0.08, 100%), `f_h_l20_pace` (-0.08, 100%), `f_a_l10_def_rtg` (-0.07, 100%) |
| **NFL_SPREAD** | `form_momentum` | `matchup_physicality` | `rest_travel_officials` | `f_a_l8_margin` (+0.12, 100%), `f_epa_sum_a` (-0.08, 100%), `f_d_l8_margin` (-0.06, 100%), `f_h_l8_margin` (+0.05, 100%) |
| **NFL_TOTAL** | `form_momentum` | `matchup_physicality` | `market_sharp` | `f_a_l4_pts_for` (-0.08, 100%), `f_d_l4_cpoe` (+0.06, 100%), `f_epa_diff` (-0.06, 100%), `f_d_l8_pass_epa` (-0.05, 100%) |
| **NFL_ML** | `market_sharp` | `matchup_physicality` | `form_momentum` | `f_closing_spread` (+0.57, 100%), `f_d_l4_rush_epa` (-0.07, 100%), `f_a_l4_pass_epa` (-0.05, 100%), `f_h_l4_pass_epa` (+0.03, 100%) |
| **NHL_ML** | `matchup_physicality` | `rest_travel_officials` | `other` | `f_d_l20_xg_pct` (+0.22, 100%), `f_h_l20_xg_pct` (+0.13, 100%), `f_d_is_b2b` (-0.12, 100%), `f_xg_accel_d` (-0.09, 100%) |
| **NHL_TOTAL** | `matchup_physicality` | `rest_travel_officials` | `other` | `f_xg_sum` (+0.28, 100%), `f_a_l10_hd_shots_for` (-0.12, 100%), `f_h_l10_hd_shots_for` (-0.08, 100%), `f_a_l10_xg_for` (+0.08, 100%) |
| **NCAAB_SPREAD** | `matchup_physicality` | `rest_travel_officials` | `form_momentum` | `f_a_l10_efg_pct` (+0.11, 100%), `f_d_l10_orb_pct` (+0.07, 100%), `f_d_l10_efg_pct` (-0.06, 100%), `f_a_l10_def_rtg` (-0.05, 100%) |
| **NCAAB_TOTAL** | `matchup_physicality` | `form_momentum` | `market_sharp` | `f_closing_spread` (-0.08, 100%), `f_h_l10_efg_pct` (-0.05, 100%), `f_h_l5_off_rtg` (+0.05, 100%), `f_h_l5_margin` (+0.04, 100%) |
| **NCAAB_ML** | `matchup_physicality` | `minutes_role` | `form_momentum` | `f_d_l10_off_rtg` (+0.26, 100%), `f_a_games_played_prior` (-0.23, 100%), `f_d_games_played_prior` (+0.22, 100%), `f_form_accel_d` (-0.19, 100%) |
| **NCAAF_ML** | `form_momentum` | `rest_travel_officials` | `minutes_role` | `f_d_l8_margin` (+0.28, 100%), `f_a_conference_game` (-0.20, 100%), `f_h_conference_game` (-0.19, 100%), `f_d_l4_margin` (+0.11, 100%) |
| **NCAAF_SPREAD** | `form_momentum` | `rest_travel_officials` | `other` | `f_a_l8_margin` (+0.09, 100%), `f_d_l8_margin` (-0.09, 100%), `f_d_l4_win_pct` (+0.08, 100%), `f_h_l4_pts_for` (-0.07, 100%) |
| **MLB_ML** | `form_momentum` | `rest_travel_officials` | `minutes_role` | `f_d_l30_run_diff` (+0.20, 100%), `f_h_l30_run_diff` (+0.10, 100%), `f_a_l15_runs_against` (+0.05, 100%), `f_a_l30_run_diff` (-0.05, 100%) |
| **NBA_PROP_PTS** | `minutes_role` | `form_momentum` | `market_sharp` | `f_own_miss` (-0.33, 100%), `f_p_over_skew` (+0.15, 100%), `f_r_reb20` (+0.08, 100%), `f_r_reb5` (-0.07, 100%) |
| **NBA_PROP_REB** | `minutes_role` | `form_momentum` | `market_sharp` | `f_opp_miss` (+0.49, 100%), `f_own_miss` (+0.27, 80%), `f_p_over_skew` (+0.17, 100%), `f_stat_z` (+0.12, 100%) |
| **NBA_PROP_AST** | `form_momentum` | `market_sharp` | `minutes_role` | `f_own_miss` (-0.24, 100%), `f_r_usg_pm5` (+0.16, 100%), `f_p_over_soft` (+0.13, 100%), `f_stat_z` (+0.11, 100%) |
| **NBA_PROP_3PM** | `market_sharp` | `form_momentum` | `minutes_role` | `f_p_over_skew` (+0.23, 100%), `f_own_miss` (-0.14, 80%), `f_p_over_open` (+0.11, 100%), `f_p_over` (+0.10, 100%) |

## 2. Highest-Conviction Traits in NBA Player Props (Biggest Parliament Wins)

- **NBA_PROP_3PM** (Parl 100%=57.85%, 35%=64.54%, Alt89@20%=93.20%):
  - `f_p_over_skew` (`market_sharp`): weight +0.229, sign stability 100%
  - `f_own_miss` (`minutes_role`): weight -0.139, sign stability 80%
  - `f_p_over_open` (`market_sharp`): weight +0.106, sign stability 100%
  - `f_p_over` (`market_sharp`): weight +0.105, sign stability 100%
  - `f_r_fg3a10` (`form_momentum`): weight +0.088, sign stability 100%
  - `f_p_over_sharp` (`market_sharp`): weight +0.085, sign stability 100%
- **NBA_PROP_PTS** (Parl 100%=52.89%, 35%=54.72%, Alt89@20%=89.04%):
  - `f_own_miss` (`minutes_role`): weight -0.326, sign stability 100%
  - `f_p_over_skew` (`market_sharp`): weight +0.146, sign stability 100%
  - `f_r_reb20` (`form_momentum`): weight +0.076, sign stability 100%
  - `f_r_reb5` (`form_momentum`): weight -0.068, sign stability 100%
  - `f_p_fd_minus_dk` (`minutes_role`): weight -0.067, sign stability 100%
  - `f_r_fouls_pm10` (`form_momentum`): weight +0.066, sign stability 100%
- **NBA_PROP_AST** (Parl 100%=55.97%, 35%=59.98%, Alt89@20%=91.45%):
  - `f_own_miss` (`minutes_role`): weight -0.244, sign stability 100%
  - `f_r_usg_pm5` (`form_momentum`): weight +0.159, sign stability 100%
  - `f_p_over_soft` (`market_sharp`): weight +0.131, sign stability 100%
  - `f_stat_z` (`form_momentum`): weight +0.113, sign stability 100%
  - `f_p_over_skew` (`market_sharp`): weight +0.137, sign stability 80%
  - `f_stat_vs_line` (`market_sharp`): weight -0.099, sign stability 100%
- **NBA_PROP_REB** (Parl 100%=56.59%, 35%=60.73%, Alt89@20%=91.07%):
  - `f_opp_miss` (`minutes_role`): weight +0.494, sign stability 100%
  - `f_own_miss` (`minutes_role`): weight +0.266, sign stability 80%
  - `f_p_over_skew` (`market_sharp`): weight +0.168, sign stability 100%
  - `f_stat_z` (`form_momentum`): weight +0.120, sign stability 100%
  - `f_min_ewm10` (`minutes_role`): weight +0.083, sign stability 100%
  - `f_p_over_open` (`market_sharp`): weight +0.068, sign stability 100%

## 3. Architectural Lessons & Next Steps
1. **Sparse Niching Prevents High-Dimensional Overfitting:** On 102-feature NBA props, forcing 2,048 agents into 8 ideological niches and electing a 64-agent Parliament on unseen validation eras beat dense Logistic+MLP baselines by +0.91% to +2.84% OOS.
2. **Side-First Conviction Directly Predicts Alt-Line Survival:** Ranking legs by Parliament lean strength |p - 0.5| lifted ~0.89-implied alt-line hit rates to 91.1%-93.2% on NBA props (REB/AST/3PM) and 96.7%-99.3% on ML alts at 20% coverage.
3. **New Information Required for Closing Game Spreads/Totals:** Pure team rolling stats plateau around 50%-52% against closing spreads/totals. Next step: inject lineup/injury shock, sharp-vs-soft book divergence, opening-to-closing steam, and referee crew_z into NBA/NCAAB/NFL spreads & totals.
4. **Next GPU + Prepaid Runs:** (a) Promote Parliament sparse-niche ensemble into NBA prop research (GB-209) + add GBDT/CatBoost agent species; (b) verify Parliament picks on real OddsAPI 0.87-0.92 alternate lines; (c) add cheap Freebuff/DAEX LLM-persona Senators for pregame news/motivation voting.
