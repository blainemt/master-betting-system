# Batch 10 player simulation report (batch10_v1)

- Script SHA-256: b2d8f6e51350f8cffcd187883fe291b4456883a83eeef43c22d260c28d39b354
- GPU: NVIDIA RTX 2000 Ada Generation (CUDA used: True); smoke: False; runtime 304.0 s
- Holdout rule: all inputs filtered and asserted date < 2026-12-27; forward window 2026-12-18..2026-12-26
- Simulation trials (CUDA, real legs/tickets): 339,343,917 (trials per game 29,557)

## Date ranges
- panel_NBA: 2023-10-24 .. 2026-12-26 (26077 rows)
- panel_NHL: 2023-10-10 .. 2026-12-26 (163637 rows)
- combo_legs: 2026-09-23 .. 2026-12-26 (17851 rows)
- legs_all: 2026-12-01 .. 2026-12-25 (8440 rows)
- ticket_export: 2026-09-23 .. 2026-12-26 (18519 rows)

## Features (past-only)
prior_games, play_rate5, play_rate_all, min_mean5, min_mean10, min_sd10, min_trend, missed_prev, consec_played, days_since_played, rest_days, b2b, spread_team, home

all features computed from strictly earlier dates of the same player/team; teammate absences not used (no reliable pregame source for the Protected window)

## Coverage
- dedup_legs: 10203
- prop_legs: 6501
- protected_legs_graded: 937
- protected_prop_legs: 780
- protected_mapped_to_player: 741
- protected_with_box: 741
- protected_busts: 161
- protected_bust_causes: {"normal_shortfall": 52, "unknown_no_box": 49, "blowout": 33, "reduced_minutes": 27}
- nonprotected_prop_bust_causes: {"unknown_no_box": 347, "normal_shortfall": 318, "blowout": 59, "reduced_minutes": 49}
- map_methods: {"box_jersey_name": 2101, "box_team_jersey": 1918, "panel_name": 131}
- note_batch08: Batch 08 had postgame explanations for 9 of 131 Protected busts (122 unknown).
- protected_busts_with_explanation: 112

## Walk-forward folds
### wf1 (wf) 2026-11-20 .. 2026-11-28: 227 test prop legs, 227 scored by simulation
- NBA: train_rows=18189, train_max_date=2026-11-19, target_player_games=788, games_simulated=31, dispersion_var_over_mean={"pts": 2.5, "reb": 1.691, "ast": 1.492, "tpm": 1.195, "pra": 2.322}, secs=9.7000, game_overlap_train_test=0, play_rate_actual=0.8185, play_rate_pred=0.9955, play_brier=0.1790, minutes_mae_median_pred=5.9680, minutes_mae_prior10=5.4259, minutes_80pct_interval_coverage=0.6961
- all_mapped_props: n=227 hit=0.8767 ask=0.8690 sim_p=0.8109 logloss sim/market=0.4497/0.3607 brier sim/market=0.1319/0.1054
- nonprotected: n=227 hit=0.8767 ask=0.8690 sim_p=0.8109 logloss sim/market=0.4497/0.3607 brier sim/market=0.1319/0.1054

### wf2 (wf) 2026-11-29 .. 2026-12-03: 664 test prop legs, 664 scored by simulation
- NBA: train_rows=19551, train_max_date=2026-11-28, target_player_games=847, games_simulated=33, dispersion_var_over_mean={"pts": 2.511, "reb": 1.694, "ast": 1.496, "tpm": 1.201, "pra": 2.325}, secs=7.6000, game_overlap_train_test=0, play_rate_actual=0.8040, play_rate_pred=0.8282, play_brier=0.0989, minutes_mae_median_pred=4.3195, minutes_mae_prior10=4.7764, minutes_80pct_interval_coverage=0.8311
- all_mapped_props: n=663 hit=0.8235 ask=0.8174 sim_p=0.7766 logloss sim/market=0.4571/0.4278 brier sim/market=0.1452/0.1338
- nonprotected: n=663 hit=0.8235 ask=0.8174 sim_p=0.7766 logloss sim/market=0.4571/0.4278 brier sim/market=0.1452/0.1338

### wf3 (wf) 2026-12-08 .. 2026-12-12: 569 test prop legs, 569 scored by simulation
- NBA: train_rows=20907, train_max_date=2026-12-07, target_player_games=625, games_simulated=24, dispersion_var_over_mean={"pts": 2.537, "reb": 1.701, "ast": 1.498, "tpm": 1.208, "pra": 2.339}, secs=7.4000, game_overlap_train_test=0, play_rate_actual=0.8368, play_rate_pred=0.8194, play_brier=0.0993, minutes_mae_median_pred=4.2770, minutes_mae_prior10=4.6743, minutes_80pct_interval_coverage=0.8260
- all_mapped_props: n=565 hit=0.8867 ask=0.8878 sim_p=0.8586 logloss sim/market=0.3604/0.3426 brier sim/market=0.1044/0.0982
- nonprotected: n=565 hit=0.8867 ask=0.8878 sim_p=0.8586 logloss sim/market=0.3604/0.3426 brier sim/market=0.1044/0.0982

### wf4 (wf) 2026-12-14 .. 2026-12-17: 619 test prop legs, 604 scored by simulation
- NBA: train_rows=21668, train_max_date=2026-12-13, target_player_games=648, games_simulated=25, dispersion_var_over_mean={"pts": 2.544, "reb": 1.703, "ast": 1.493, "tpm": 1.208, "pra": 2.344}, secs=8.2000, game_overlap_train_test=0, play_rate_actual=0.8503, play_rate_pred=0.8219, play_brier=0.0918, minutes_mae_median_pred=4.7227, minutes_mae_prior10=4.9535, minutes_80pct_interval_coverage=0.8022
- NHL: train_rows=157066, train_max_date=2026-12-13, target_player_games=432, games_simulated=12, dispersion_var_over_mean={"goals": 1.013, "ast": 1.002, "pts": 1.048, "sog": 1.22}, secs=16.0000, game_overlap_train_test=0, play_rate_actual=1.0000, play_rate_pred=1.0000, play_brier=0.0000, minutes_mae_median_pred=1.8386, minutes_mae_prior10=1.8207, minutes_80pct_interval_coverage=0.8380
- all_mapped_props: n=458 hit=0.8843 ask=0.8745 sim_p=0.7950 logloss sim/market=0.4588/0.3404 brier sim/market=0.1443/0.0979
- nonprotected: n=458 hit=0.8843 ask=0.8745 sim_p=0.7950 logloss sim/market=0.4588/0.3404 brier sim/market=0.1443/0.0979

### forward (forward) 2026-12-18 .. 2026-12-26: 2071 test prop legs, 2070 scored by simulation
- NBA: train_rows=22407, train_max_date=2026-12-17, target_player_games=1555, games_simulated=61, dispersion_var_over_mean={"pts": 2.547, "reb": 1.702, "ast": 1.503, "tpm": 1.219, "pra": 2.341}, secs=8.7000, game_overlap_train_test=0, play_rate_actual=0.8450, play_rate_pred=0.8443, play_brier=0.0919, minutes_mae_median_pred=4.7304, minutes_mae_prior10=4.8827, minutes_80pct_interval_coverage=0.8014
- NHL: train_rows=158067, train_max_date=2026-12-17, target_player_games=612, games_simulated=17, dispersion_var_over_mean={"goals": 1.013, "ast": 1.002, "pts": 1.049, "sog": 1.219}, secs=17.2000, game_overlap_train_test=0, play_rate_actual=1.0000, play_rate_pred=1.0000, play_brier=0.0000, minutes_mae_median_pred=1.9307, minutes_mae_prior10=1.9533, minutes_80pct_interval_coverage=0.7925
- all_mapped_props: n=1808 hit=0.8761 ask=0.8920 sim_p=0.8203 logloss sim/market=0.4026/0.3585 brier sim/market=0.1220/0.1053
- protected: n=619 hit=0.8465 ask=0.8894 sim_p=0.7719 logloss sim/market=0.4584/0.4156 brier sim/market=0.1426/0.1270
- nonprotected: n=1189 hit=0.8915 ask=0.8933 sim_p=0.8456 logloss sim/market=0.3735/0.3288 brier sim/market=0.1112/0.0940

## Single-leg paper strategies (Kalshi fee 0.07*P*(1-P) included)
- S1_prot_model_edge_ge_0: wf: n=0, baseline_all_n=0, baseline_all_mean_pnl=NA, frac_of_slice_selected=NA | forward: n=27, wins=21, losses=6, mean_pnl=-0.0616, hit=0.7778, t_min_cluster=-2.0468, df=4, baseline_all_n=619, baseline_all_mean_pnl=-0.0495, frac_of_slice_selected=0.0436
- S2_prot_model_edge_ge_3c: wf: n=0, baseline_all_n=0, baseline_all_mean_pnl=NA, frac_of_slice_selected=NA | forward: n=27, wins=21, losses=6, mean_pnl=-0.0616, hit=0.7778, t_min_cluster=-2.0468, df=4, baseline_all_n=619, baseline_all_mean_pnl=-0.0495, frac_of_slice_selected=0.0436
- S3_prot_skip_model_neg_edge: wf: n=0, baseline_all_n=0, baseline_all_mean_pnl=NA, frac_of_slice_selected=NA, frac_skipped=NA | forward: n=619, wins=21, losses=6, mean_pnl=-0.0027, hit=0.8465, t_min_cluster=-2.6721, df=4, baseline_all_n=619, baseline_all_mean_pnl=-0.0495, frac_of_slice_selected=1.0000, frac_skipped=0.9564
- S4_nonprot_props_model_edge_ge_3c: wf: n=600, wins=503, losses=97, mean_pnl=-0.0015, hit=0.8383, t_min_cluster=-0.0924, df=14, baseline_all_n=1913, baseline_all_mean_pnl=-0.0029, frac_of_slice_selected=0.3136 | forward: n=377, wins=333, losses=44, mean_pnl=0.0049, hit=0.8833, t_min_cluster=0.2608, df=5, baseline_all_n=1189, baseline_all_mean_pnl=-0.0082, frac_of_slice_selected=0.3171
- S5_all_props_model_edge_ge_3c: wf: n=600, wins=503, losses=97, mean_pnl=-0.0015, hit=0.8383, t_min_cluster=-0.0924, df=14, baseline_all_n=1913, baseline_all_mean_pnl=-0.0029, frac_of_slice_selected=0.3136 | forward: n=404, wins=354, losses=50, mean_pnl=0.0004, hit=0.8762, t_min_cluster=0.0213, df=5, baseline_all_n=1808, baseline_all_mean_pnl=-0.0224, frac_of_slice_selected=0.2235

## Parlay paper strategies
Paper parlays are priced as the product of the real leg asks (approximation; no recorded combo price for constructed tickets). Real combos use the recorded fill multiplier (cost = 1/multiplier) when present in the ticket export.
- P1_2leg_all_legs_model_edge_ge_0: wf: n=254, wins=180, losses=74, mean_pnl=-0.0011, hit=0.7087, mean_cost=0.6958, t_min_cluster=-0.0449, df=10, baseline_n=1912, baseline_mean_pnl=-0.0029, baseline_hit=0.7484 | forward: n=171, wins=132, losses=39, mean_pnl=0.0066, hit=0.7719, mean_cost=0.7529, t_min_cluster=0.1828, df=4, baseline_n=1803, baseline_mean_pnl=-0.0358, baseline_hit=0.7715
- P2_3leg_all_legs_model_edge_ge_0: wf: n=140, wins=82, losses=58, mean_pnl=-0.0145, hit=0.5857, mean_cost=0.5843, t_min_cluster=-0.4073, df=8, baseline_n=1897, baseline_mean_pnl=-0.0032, baseline_hit=0.6494 | forward: n=93, wins=65, losses=28, mean_pnl=0.0354, hit=0.6989, mean_cost=0.6486, t_min_cluster=0.7207, df=4, baseline_n=1797, baseline_mean_pnl=-0.0404, baseline_hit=0.6850
- P3_4leg_all_legs_model_edge_ge_0: wf: n=92, wins=47, losses=45, mean_pnl=0.0055, hit=0.5109, mean_cost=0.4889, t_min_cluster=0.0899, df=7, baseline_n=1882, baseline_mean_pnl=-0.0033, baseline_hit=0.5648 | forward: n=57, wins=37, losses=20, mean_pnl=0.0742, hit=0.6491, mean_cost=0.5588, t_min_cluster=0.9239, df=4, baseline_n=1791, baseline_mean_pnl=-0.0417, baseline_hit=0.6103
- P4_3leg_no_protected: wf: n=1897, wins=1232, losses=665, mean_pnl=-0.0032, hit=0.6494, mean_cost=0.6377, t_min_cluster=-0.2050, df=14, baseline_n=1897, baseline_mean_pnl=-0.0032, baseline_hit=0.6494 | forward: n=1133, wins=825, losses=308, mean_pnl=-0.0014, hit=0.7282, mean_cost=0.7159, t_min_cluster=-0.0998, df=5, baseline_n=1797, baseline_mean_pnl=-0.0404, baseline_hit=0.6850
- P5_3leg_replace_protected_with_nonprotected_same_game: wf: n=0, baseline_n=0, baseline_mean_pnl=NA, baseline_hit=NA | forward: n=614, wins=379, losses=235, mean_pnl=-0.0095, hit=0.6173, mean_cost=0.6112, t_min_cluster=-0.1583, df=4, baseline_n=664, baseline_mean_pnl=-0.1070, baseline_hit=0.6114

Paper ticket summary: {"2leg": {"n": 3715, "hit_rate": 0.7596231493943473, "mean_product_asks": 0.7667046298788696, "n_joint_simulated": 3697, "mean_joint_sim_p": 0.6735685606909131, "mean_indep_sim_p": 0.6702840469820305, "same_game_share": 0.7986541049798116}, "3leg": {"n": 3694, "hit_rate": 0.6667569030860856, "mean_product_asks": 0.6736778435300487, "n_joint_simulated": 3674, "mean_joint_sim_p": 0.5610640478323082, "mean_indep_sim_p": 0.5555397139037905, "same_game_share": 0.9653492149431511}, "4leg": {"n": 3673, "hit_rate": 0.5869861148924584, "mean_product_asks": 0.593295962501021, "n_joint_simulated": 3651, "mean_joint_sim_p": 0.47008385557605864, "mean_indep_sim_p": 0.4631460716342106, "same_game_share": 0.987748434522189}}

## Real Kalshi combos
{
 "n_real_combos": 533,
 "hit_rate": 0.01876172607879925,
 "n_with_recorded_price": 533,
 "mean_recorded_cost": 0.03419743597789877,
 "hit_rate_recorded_price_subset": 0.01876172607879925,
 "mean_product_asks": 0.037370702799137775,
 "n_with_2plus_modeled_legs": 256,
 "modeled_subset": {
  "n": 256,
  "hit_rate": 0.01953125,
  "mean_joint_sim_p_modeled_legs": 0.08605410511814665,
  "mean_indep_sim_p_modeled_legs": 0.08481117335092664,
  "note": "joint/indep probabilities cover only the modeled prop legs of each combo; other legs are excluded, so these exceed the full-combo probability"
 },
 "combos_with_protected": {
  "n": 89,
  "hit_rate": 0.0
 },
 "all_legs_modeled": {
  "n": 45,
  "hit_rate": 0.044444444444444446,
  "mean_joint_sim_p": 0.05910003589009356,
  "mean_indep_sim_p": 0.05787457395337883,
  "mean_product_asks": 0.09013910691998696,
  "mean_recorded_cost": 0.09292691101439736
 }
}

## Promotion gate
Gate: {"forward_n_min": 50, "forward_wins_min": 3, "forward_losses_min": 3, "wf_cluster_t_min": 2.0, "forward_cluster_t_min": 3.0, "bonferroni_p_max": 0.05, "bh_q_max": 0.05, "positive_ev_after_kalshi_fee": true, "real_market_asks_only": true, "ncaab_never_promote": true}
Tests (Bonferroni family): 10; PROMOTE 0, SHADOW 0, REJECT 10
- S1_prot_model_edge_ge_0: REJECT p=0.9450 bonf=1.0000 bh=0.9722 reasons=forward_n<50,wf_cluster_t<2,forward_cluster_t<3,ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05
- S2_prot_model_edge_ge_3c: REJECT p=0.9450 bonf=1.0000 bh=0.9722 reasons=forward_n<50,wf_cluster_t<2,forward_cluster_t<3,ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05
- S3_prot_skip_model_neg_edge: REJECT p=0.9722 bonf=1.0000 bh=0.9722 reasons=wf_cluster_t<2,forward_cluster_t<3,ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05
- S4_nonprot_props_model_edge_ge_3c: REJECT p=0.4023 bonf=1.0000 bh=0.7987 reasons=wf_cluster_t<2,forward_cluster_t<3,bonferroni>=0.05,bh_q>=0.05
- S5_all_props_model_edge_ge_3c: REJECT p=0.4919 bonf=1.0000 bh=0.7987 reasons=wf_cluster_t<2,forward_cluster_t<3,bonferroni>=0.05,bh_q>=0.05
- P1_2leg_all_legs_model_edge_ge_0: REJECT p=0.4319 bonf=1.0000 bh=0.7987 reasons=wf_cluster_t<2,forward_cluster_t<3,bonferroni>=0.05,bh_q>=0.05
- P2_3leg_all_legs_model_edge_ge_0: REJECT p=0.2555 bonf=1.0000 bh=0.7987 reasons=wf_cluster_t<2,forward_cluster_t<3,bonferroni>=0.05,bh_q>=0.05
- P3_4leg_all_legs_model_edge_ge_0: REJECT p=0.2039 bonf=1.0000 bh=0.7987 reasons=wf_cluster_t<2,forward_cluster_t<3,bonferroni>=0.05,bh_q>=0.05
- P4_3leg_no_protected: REJECT p=0.5378 bonf=1.0000 bh=0.7987 reasons=wf_cluster_t<2,forward_cluster_t<3,ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05
- P5_3leg_replace_protected_with_nonprotected_same_game: REJECT p=0.5591 bonf=1.0000 bh=0.7987 reasons=wf_cluster_t<2,forward_cluster_t<3,ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05

Research/paper only. No bets placed.
